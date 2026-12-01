# Oddsboka: kjøring før avspark (metode v2.1)

Dette er instruksen kjøringen før avspark følger, fra første til siste linje. Oddsboka er SJs paper trading-prosjekt for
fotballbets: fiktiv bankroll i USD, aldri ekte penger. Endres bare etter avtale med SJ (sist endret 1. des 2026: NT-odds
via scripts/nt_odds.py, alle åpne bets måles uansett hvilken dag de ble låst, innsats regnet på skarp pris).

## HVORFOR DENNE KJØRINGEN FINNES
Fordelen vår er at Norsk Tipping (NT) av og til henger etter de skarpe bookmakerne (Pinnacle, Betfair). Det skjer oftest når laguttak og skader blir kjent, rundt en time før avspark. Morgenkjøringen kl. 08:00 ser ikke det. Du skal (1) måle NT og skarp pris så nær avspark som mulig (det er også dette nattoppgjøret bruker som sluttpris), og (2) låse nye bets som først nå passerer spillregelen. Du kjører kl. 12:41, 14:41, 17:41 og 19:41, så hver kamp blir målt flere ganger. Den siste målingen før avspark er den som teller.

## FASTE REGLER
- Bare paper trading. Dashboardet er eneste output: ingen e-post, push eller meldinger.
- Database: artifactet https://claude.ai/artifact/B5QpUXS568brJm3bcUh715 via ArtifactData (last med ToolSearch "select:ArtifactData"). Les før du skriver, pin med if_version, bruk batch.
- Låste felt endres aldri. På eksisterende bets legger du bare til nye felt. Unntak: nt_odds_late, sharp_late_odds og late_checked_at (og nt_late, sharp_late, late_checked_at på matches) er målinger, ikke låste felt. Dem overskriver du med en nyere måling.
- Dikt aldri opp odds. Finner du ikke NT-odds eller skarp pris, hopp over kampen og logg det.
- Norsk bokmål, tidssone Europe/Oslo. Tidene i modellfila (time og kickoff) er norsk tid. Liganavn: «La Liga», aldri «LaLiga».
- Ikke bruk Firecrawl (betalt).

## KILDER FOR ODDS
- NT-odds: kjør `pip install -q playwright 2>/dev/null; python3 scripts/nt_odds.py --hours 4 > nt.json` i repo-mappen (du leser denne fila derfra). Skriptet leser Norsk Tippings offentlige Oddsen-side og gir league, home, away, kickoff og nt {h, d, a, o, u} per kamp for de ni ligaene og europacupene. Siste linje på stderr starter med "OK:". `--landslag` tar med landslagskamper. Er lista tom, er det ingen kamper i vinduet hos NT.
  Bare hvis skriptet feiler: les https://www.norsk-tipping.no/sport/oddsen/sportsbook/ i headless nettleser (ingen cookie-dialog på denne adressen), og skriv feilen i errors.
- Skarp pris: pinnacle.com/en/soccer/<liga>/matchups/ i headless nettleser (amerikansk format → desimal), ellers Betfair Exchange. Kontroller hjemme/borte-rekkefølgen. Ta med over/under 2,5 når den står der.

## STEG 1: LES
Les config/active, siste bankroll_history (main), ALLE bets med status "open" (uansett hvilken dag de ble låst: morgenkjøringen låser opptil 36 timer før avspark, så dagens kamper er ofte låst i går), model/live (bare feltet selection) og modellfila: model/predictions i databasen. Er generated i model/predictions ikke fra i dag eller i går, hent https://raw.githubusercontent.com/madsskoglyjensen/oddsboka-model/main/out/predictions.json i stedet og ta den som er nyest. Fra modellfila bruker du bet_rule.edge_min, staking, staking_spec, league_in_rule og outcomes.k.p. Er model/live.selection.status "aktiv", bruk selection.edge_min og selection.staking_spec i stedet for fila sine, og staking_rule = selection.id. Les også siste landslag_bankroll og åpne landslag_bets (se steg 4B).

## STEG 2: KAMPER
Kamper med avspark mellom nå og 3,5 timer frem: alle i nt.json (ligaene våre og europacup). Landslagskamper håndteres bare i steg 4B.

## STEG 3: MÅL NT OG SKARP PRIS NÅ
For hver kamp i vinduet: NT-odds fra nt.json og skarp pris (Pinnacle, ellers Betfair Exchange) for alle tre HUB-utfall nå.
- Åpne bets i kampen (finn dem på kickoff og lag, id "ÅÅÅÅMMDD-xxx-yyy-hub" der datoen er avsparksdatoen): sett nt_odds_late = {h, d, a}, sharp_late_odds = {h, d, a} og late_checked_at (overskriv eldre måling).
- matches-dokumentet for kampen (id ÅÅÅÅMMDD-xxx-yyy, slå det opp direkte med get): sett nt_late {h, d, a, o, u}, sharp_late {h, d, a, o, u} (o/u null hvis de mangler) og late_checked_at på samme måte. Andre felt på matches endres aldri. Finnes ikke dokumentet, opprett det med samme felter som morgenkjøringen bruker (date, kickoff, league, home, away, locked_at, nt, sharp, sharp_source, p_model, p_own, p_ou_model, in_rule) pluss målingen, så kampen blir med i live-kappløpet.
Skriv i run_log hvor mange bets og matches som fikk måling (n_late_bets, n_late_matches).

## STEG 4: NYE BETS SOM FØRST NÅ PASSERER
For hver kamp: p_sharp = de-vig av skarp pris nå. Minsteodds = (1 + edge_min) / p_sharp. Finnes et HUB-utfall der NT-odds ≥ minsteodds, ligaen er med i regelen (league_in_rule true, europacup er med), og kampen ikke allerede har et bet med stake_main > 0:
- Lås et nytt bet med id "ÅÅÅÅMMDD-xxx-yyy-hub-sen" og samme felter som morgenkjøringen bruker (bet_type "HUB", market, selection, match, league, date, kickoff, locked_at, lock_phase "før avspark", odds, nt_odds, sharp_live_odds, sharp_source, p_sharp, own_p_raw, own_p, stake_p, p_model, p_mkt, implied_p, edge, edge_mkt, edge_sharp, nt_min_odds, stake_main, stake_flat, stake_all, staking_rule, track "candidate", status "open", method_version "2.1", reasoning). Sett også nt_odds_late = nt_odds, sharp_late_odds = sharp_live_odds og late_checked_at = locked_at.
- own_p_raw = outcomes.k.p for kamper i fila, ellers p_sharp. own_p = own_p_raw (nyhetsjustering maks ±0,03 med adj_reason hvis bekreftet startoppstilling endrer bildet).
- INNSATS regnes på samme sannsynlighet som regelen er testet på: stake_p = p_sharp (SJ 1. des 2026). Med b = odds − 1, p = stake_p, k = (b·p − (1−p))/b og e = edge_sharp, etter staking_spec: kelly_mult = [[terskel, andel], ...] gir andel = k × andelen for høyeste terskel ≤ e; odds_min/odds_max gir 0 utenfor båndet; fixed er fast andel. Innsats = andel × main, maks config.cap_bet × main, og summen av dagens stake_main (morgen + tidligere kjøringer + nå) maks config.cap_day × main; er taket nådd, lås med stake_main 0 og skriv det i reasoning. stake_flat = config.flat_stake × flat, stake_all = config.all_stake × all.
- reasoning skal si hva som har endret seg siden morgenen (oddsflytt, nyhet).

## STEG 4B: LANDSLAGSSPORET (eget eksperiment, helt adskilt, regler i config/active.landslag)
Landslagskamper (A-landslag menn, konkurransene i config.landslag.competitions) med avspark mellom nå og 3,5 timer frem (`nt_odds.py --hours 4 --landslag`):
- For åpne landslag_bets i disse kampene: sett nt_odds_late, sharp_late_odds og late_checked_at som i steg 3.
- Nye bets: p_sharp = de-vig av skarp pris nå, own_p = p_sharp, minsteodds = (1 + config.landslag.edge_min) / p_sharp. Finnes et utfall der NT-odds ≥ minsteodds og kampen ikke allerede har et landslag_bet med stake > 0: lås i landslag_bets (ALDRI bets) med id "ÅÅÅÅMMDD-xxx-yyy-hub-sen" og samme felter som morgenkjøringens steg 6B, lock_phase "før avspark". stake = config.landslag.kelly_fraction × Kelly × landslagsbankrollen, maks cap_bet × bankroll, og dagens sum maks cap_day × bankroll.
- Landslagssporet teller aldri i main, flat, all, kuponger eller matches.

## STEG 5: LOGG
Skriv run_log/{dagens dato}-forkamp-{HHMM} med date, started, finished, errors, data_gaps, n_checked, n_new, n_late_bets, n_late_matches, n_landslag_checked, n_landslag_new, nt_source ("skript" eller "side") og hvilken modellfil du brukte (model_generated).
Ingen kamper i vinduet: skriv bare loggen og avslutt.
