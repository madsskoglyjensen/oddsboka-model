#!/usr/bin/env python3
"""Leser Norsk Tippings odds (HUB og over/under 2,5) for ligaene våre, rett fra dataene den offentlige Oddsen-siden selv laster.

Åpner https://www.norsk-tipping.no/sport/oddsen/sportsbook/ i headless nettleser (ingen innlogging, ingen cookie-dialog
på denne adressen) og henter de samme dataene siden viser. Ett rolig kall om gangen. Bare lesing.

  python3 scripts/nt_odds.py                 # kamper de neste 40 timene, med over/under
  python3 scripts/nt_odds.py --hours 4       # kamper med avspark innen 4 timer
  python3 scripts/nt_odds.py --no-ou         # bare HUB (raskere)
  python3 scripts/nt_odds.py --landslag      # tar også med turneringer under «Internasjonal» (landslag)
Skriver JSON til stdout: [{league, tournament, home, away, kickoff, nt: {h, d, a, o, u}, nt_event}], og en linje på stderr
som starter med "OK:". o og u er null når markedet ikke finnes. Feiler den, les oddsene fra siden slik som før.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone

URL = "https://www.norsk-tipping.no/sport/oddsen/sportsbook/"
JS = """async (cid) => { const r = await fetch('/sport/oddsen/sportsbook/services/content/get', {method: 'POST',
  headers: {'content-type': 'application/json'}, body: JSON.stringify({contentId: cid, clientContext: {language: 'NO'}})});
  return await r.text(); }"""
# land hos NT -> {turneringsnavn hos NT: vårt liganavn}
LEAGUES = {
    "England": {"England Premier League": "Premier League", "Premier League": "Premier League", "Championship": "Championship",
                "League One": "League One"},
    "Spania": {"La Liga": "La Liga", "LaLiga": "La Liga"},
    "Tyskland": {"Bundesliga": "Bundesliga", "2. Bundesliga": "2. Bundesliga"},
    "Italia": {"Serie A": "Serie A", "Italia Serie A": "Serie A", "Serie B": "Serie B"},
    "Frankrike": {"Ligue 1": "Ligue 1"},
}
CUPS = {"champions league": "Champions League", "europa league": "Europa League", "conference league": "Conference League"}
CUP_SKIP = ("kvinner", "women", "u19", "u-19", "youth", "vinner", "spesial", "afc", "caf", "concacaf", "ofc", "asia")


def price(sel: dict) -> float | None:
    try:
        return round(1 + float(sel["currentpriceup"]) / float(sel["currentpricedown"]), 2)
    except Exception:  # noqa: BLE001
        return None


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=40)
    ap.add_argument("--no-ou", action="store_true")
    ap.add_argument("--landslag", action="store_true")
    a = ap.parse_args()
    from playwright.async_api import async_playwright

    now = datetime.now(timezone.utc)
    end = now + timedelta(hours=a.hours)
    out, seen, notes = [], set(), []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(locale="nb-NO")).new_page()
        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(2500)

        async def get(typ: str, cid: str) -> dict:
            await pg.wait_for_timeout(250)
            return (json.loads(await pg.evaluate(JS, {"type": typ, "id": cid})) or {}).get("data") or {}

        top = await get("boNavigationList", "1355/top")
        foot = None

        def find(n):
            nonlocal foot
            if n.get("name") == "Fotball" and "SPORT" in (n.get("idfwbonavigationtypes") or []):
                foot = n.get("idfwbonavigation")
            for c in n.get("bonavigationnodes") or []:
                if not foot:
                    find(c)
        find(top)
        if not foot:
            print("FEIL: fant ikke Fotball i menyen", file=sys.stderr)
            return 1
        sport = await get("boNavigationList", f"1355/{foot}")
        targets = []  # (liganavn, turneringsnavn, node-id)
        for c in sport.get("bonavigationnodes") or []:
            cn = c.get("name")
            want = LEAGUES.get(cn)
            cups = cn in ("Internasjonale klubbkamper", "Europa")  # NT flytter europacupene mellom disse
            nat = a.landslag and cn == "Internasjonal"
            if not (want or cups or nat):
                continue
            C = await get("boNavigationList", f"1355/{c['idfwbonavigation']}")
            for t in C.get("bonavigationnodes") or []:
                tn = t.get("name") or ""
                if "TOURNAMENT" not in (t.get("idfwbonavigationtypes") or []):
                    continue
                if want and tn in want:
                    targets.append((want[tn], tn, t["idfwbonavigation"]))
                elif cups and not any(s in tn.lower() for s in CUP_SKIP):
                    for k, v in CUPS.items():
                        if k in tn.lower():
                            targets.append((v, tn, t["idfwbonavigation"]))
                elif nat and not any(s in tn.lower() for s in ("kvinner", "women", "u17", "u19", "u20", "u21", "u23", "vinner")):
                    targets.append((tn, tn, t["idfwbonavigation"]))
        for lg, tn, nid in targets:
            node = await get("boNavigationList", f"1355/{nid}")
            for mg in node.get("marketgroups") or []:
                if mg.get("idfwmarketgrouptype") != "MATCHESCOUPON":
                    continue
                eg = await get("eventGroup", mg["idfwmarketgroup"])
                for ev in eg.get("events") or []:
                    try:
                        ko = datetime.fromisoformat(ev["tsstart"])
                    except Exception:  # noqa: BLE001
                        continue
                    if not (now < ko <= end) or ev["idfoevent"] in seen:
                        continue
                    hub = next((m for m in ev.get("markets") or [] if m.get("name") == "HUB"), None)
                    if not hub:
                        continue
                    pr = {s.get("hadvalue"): price(s) for s in hub.get("selections") or []}
                    if not all(pr.get(k) for k in "HDA"):
                        continue
                    seen.add(ev["idfoevent"])
                    out.append({"league": lg, "tournament": tn, "home": ev.get("participantname_home"),
                                "away": ev.get("participantname_away"), "kickoff": ko.isoformat(),
                                "nt": {"h": pr["H"], "d": pr["D"], "a": pr["A"], "o": None, "u": None}, "nt_event": ev["idfoevent"]})
        if not a.no_ou:
            for r in out:
                try:
                    ev = await get("event", r["nt_event"])
                    for m in ev.get("markets") or []:
                        if m.get("idfomarketlinetype") == "TOTAL" and str(m.get("line")) == "2.5" \
                                and (m.get("name") or "").lower().startswith("totalt antall mål over/under"):
                            for s in m.get("selections") or []:
                                k = "o" if (s.get("name") or "").lower().startswith("over") else "u"
                                r["nt"][k] = price(s)
                except Exception as e:  # noqa: BLE001
                    notes.append(f"o/u feilet for {r['home']} – {r['away']}: {e}")
        await b.close()
    out.sort(key=lambda r: (r["kickoff"], r["league"]))
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    n_ou = sum(1 for r in out if r["nt"]["o"])
    print(f"\nOK: {len(out)} kamper fra NT innen {a.hours:g} t, {n_ou} med over/under 2,5, lest {datetime.now().astimezone().isoformat(timespec='minutes')}."
          + (" Merknader: " + "; ".join(notes) if notes else ""), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
