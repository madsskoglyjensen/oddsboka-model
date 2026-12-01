# Oddsboka: morgenkjøring (metode v2.1)

Dette er instruksen den daglige morgenkjøringen følger, fra første til siste linje. Oddsboka er SJs paper trading-prosjekt
for fotballbets: fiktiv bankroll i USD, aldri ekte penger. Målet er å teste over tid om modellen er lønnsom.
Endres bare etter avtale med SJ (sist endret 1. des 2026: NT-odds via scripts/nt_odds.py, innsats regnet på skarp pris,
liganavnet «La Liga»).

## FASTE REGLER
- Bare paper trading. Ingen ekte spill, innlogging eller betaling noe sted.
- Dashboardet er eneste output: ingen e-post, push eller meldinger. Skriv alt til databasen.
- Database: artifactet https://claude.ai/artifact/B5QpUXS568brJm3bcUh715 via ArtifactData-verktøyet (last det med ToolSearch "select:ArtifactData" hvis det ikke er lastet). Les et dokument før du skriver til det, og pin hver skriving med if_version. Bruk batch når du skriver flere dokumenter.
- Låste felt endres aldri etter låsing: odds, nt_odds, own_p, own_p_raw, p_mkt, p_model, p_sharp, nt_min_odds, stake_*, selection, locked_at, reasoning. Senere kjøringer legger bare til nye felt.
- Finner du ikke NT-odds for en kamp, dropp kampen og skriv det i data_gaps. Dikt aldri opp odds, resultater eller tall.
- Bets skrives presist med lagnavn, f.eks. "Manchester City vinner hjemme mot Sunderland".
- All tekst i databasen på norsk bokmål. Tidssone Europe/Oslo. Logg start og slutt. locked_at er klokkeslettet du faktisk skriver dokumentet (kjør `date` rett før), ikke et anslag.
- Liganavn skrives alltid slik: Premier League, La Liga, Serie A, Bundesliga, Ligue 1, Championship, League One, 2. Bundesliga, Serie B, Champions League, Europa League, Conference League. (Aldri «LaLiga».)
- Ikke bruk Firecrawl (betalt, SJ vil ikke betale).

## KILDER FOR ODDS
- NT-odds: kjør `python3 scripts/nt_odds.py --hours 40 > nt.json` i repo-mappen (etter steg 3a). Skriptet leser Norsk Tippings offentlige Oddsen-side i headless nettleser og gir én linje per kamp med league, home, away, kickoff og nt {h, d, a, o, u} (o/u = over/under 2,5) for de ni ligaene og europacupene. Siste linje på stderr starter med "OK:". Legg til `--landslag` for landslagskamper (steg 6B). Lagnavnene er NTs; match dem mot kampene med sunn fornuft og kontroller avsparkstid.
  Bare hvis skriptet feiler: les https://www.norsk-tipping.no/sport/oddsen/sportsbook/ i headless nettleser (denne adressen har ingen cookie-dialog), og skriv feilen i errors.
- Skarp pris: pinnacle.com/en/soccer/<liga>/matchups/ i headless nettleser (amerikansk format → desimal), ellers Betfair Exchange eller OddsPortal. Kontroller hjemme/borte-rekkefølgen.
- Nyheter, resultater og sluttodds: WebSearch og WebFetch.

## STEG 0: LES TILSTANDEN
Les config/active, siste bankroll_history, alle bets og coupons med status "open", model/backtest (bare feltet generated) og model/live (bare feltet selection). Les også siste landslag_bankroll og alle landslag_bets med status "open" (se steg 6B).
LIVE-VALG: Er model/live.selection.status "aktiv", har live-kappløpet tatt over fra backtesten (forskeren regner det ut hver søndag, SJ har godkjent det). Bruk da selection.edge_min i stedet for bet_rule.edge_min og selection.staking_spec i stedet for predictions.staking_spec, sett staking_rule = selection.id, og skriv "live-valg: " + selection.name i run_log. Alle andre statuser: følg predictions.json som vanlig.

## STEG 1: OPPGJØR AV DET NATTEN IKKE TOK
For hvert bet med status "open" og avspark mer enn 2,5 timer siden: finn sluttresultat (FotMob eller Sofascore; blokkerer de, ESPN-scoreboard, BetExplorer eller Flashscore). Kampen må være markert ferdig, og resultatet bekreftet av to uavhengige kilder. Legg til status ("won", "lost" eller "void"), result (f.eks. "2–1") og settled_at.
Sluttodds og CLV, samme regler som nattoppgjøret:
- closing_nt_odds = nt_odds_late for utfallet vi spilte (siste måling fra kjøringen før avspark), ellers null.
- closing_sharp_odds {h, d, a} i denne rekkefølgen: (1) Pinnacle-, ellers Betfair Exchange-sluttodds fra en offentlig kilde etter kampen (closing_source "pinnacle_slutt"/"betfair_slutt"); (2) sharp_late_odds hvis late_checked_at er maks 4 timer før avspark (closing_source "pinnacle_sen (N min før avspark)"); (3) markedssnitt for 1X2 fra BetExplorer eller Flashscore (closing_source "markedssnitt").
- clv = odds × p_close − 1, der p_close er closing_sharp_odds uten margin for utfallet vi spilte. Ingen sluttodds: clv null og årsak i data_gaps.
Kuponger og kombo: "won" hvis alle ben vant, "lost" hvis ett tapte, "void"-ben teller som odds 1; skriv pnl og settled_at. Usikkert resultat: la stå åpen og noter i data_gaps. Gjør det samme for åpne landslag_bets (felt: status, result, settled_at, closing_nt_odds, closing_sharp_odds, closing_source, clv, pnl).

## STEG 2: BANKROLL
Skriv bankroll_history/{dagens dato} = {date, main, flat, all, coupon, open_exposure}:
- main = 100 + pnl av stake_main på oppgjorte singler + pnl av kombo-kuponger (kind "kombo").
- flat = 100 + pnl av stake_flat. all = 100 + pnl av stake_all. coupon = 100 + pnl av høyrisiko-kuponger (kind "hoyrisiko").
- open_exposure = sum av åpne stake_main og kombo-innsatser.
pnl: vunnet = innsats × (odds − 1), tapt = −innsats, void = 0.
Landslagssporet teller ALDRI her. Det har egen bankroll: skriv landslag_bankroll/{dagens dato} = {date, bankroll, open_exposure, n_settled}, der bankroll = 100 + sum pnl av oppgjorte landslag_bets og open_exposure = sum stake på åpne landslag_bets.

## STEG 3: LAG MODELLFILA SELV OG OPPDATER DASHBOARDETS MODELLDATA
GitHub sine planlagte jobber er upålitelige, så du bygger dagens modellfil selv.
a) Repoet er allerede klonet (du leser denne fila derfra). Kjør `bash scripts/build_daily.sh` i mappen. Det tar 3–5 minutter: skriptet installerer avhengighetene, henter ferske resultater og kampliste fra football-data.co.uk og lager out/predictions.json, out/model_viz.json og out/dashboard.json. Siste linje skal starte med "OK:". Bruk den lokale out/predictions.json i resten av kjøringen.
   Feiler bygget: hent https://raw.githubusercontent.com/madsskoglyjensen/oddsboka-model/main/out/predictions.json i stedet og skriv feilmeldingen i errors. Er den også eldre enn 36 timer eller utilgjengelig: bruk reserveplanen nederst, sett method_version "2.1-reserve" og skriv det i data_gaps.
b) Skriv predictions.json du bruker til databasen som model/predictions (set med file_path, pin if_version hvis dokumentet finnes), så kjøringene før avspark bruker nøyaktig samme fil. Skriv i run_log hvilken kilde fila kom fra ("lokal" eller "github") i feltet model_source.
c) dashboard.json (den lokale hvis bygget lyktes, ellers fra GitHub raw): er generated nyere enn generated i model/backtest (eller dokumentet mangler), skriv fila til model/backtest med set og file_path (pin if_version hvis dokumentet finnes).
Fila har alltid: bet_rule (gjeldende spillregel og edge_min), staking, staking_spec, leagues_in_rule og fixtures (tom liste i landslagspauser). Per kamp: league, league_in_rule, date, time og kickoff (norsk tid), home, away (navn som hos football-data.co.uk, f.eks. "Man United", "Nott'm Forest"), fixture_source og outcomes h/d/a med p, p_rule, nt_min_odds, avg_odds og sharp_odds.

## STEG 4: KANDIDATER OG LÅSING (bare HUB)
Kjør nt_odds.py (se KILDER). Ta med kamper med avspark fra nå og 36 timer frem som ikke allerede har et bet: alle kamper i predictions.json, pluss europacup (Champions League, Europa League, Conference League), pluss kamper i de ni ligaene som står i nt.json, men mangler i predictions.json (football-data oppdaterer kamplista bare et par ganger i uka). Landslagskamper håndteres bare i steg 6B, aldri her.

For hver kamp:
1. NT-odds fra nt.json: nt_odds = {h, d, a}, og NT over/under 2,5 (o, u) til live-kappløpet (ikke til spill).
2. Skarp pris live: HUB-odds hos Pinnacle (ellers Betfair Exchange): sharp_live_odds = {h, d, a}, sharp_source. p_sharp = de-vig av de tre (1/odds delt på summen). Ta også skarp over/under 2,5 hvis den finnes.
2b. RESERVEKAMPER (ligakamper som manglet i predictions.json): når skarp pris er hentet for dem, skriv data/extra_fixtures.json i repo-mappen, en JSON-liste med {league, date, time (norsk tid, "HH:MM"), home, away, sharp {h, d, a}, sharp_o25, sharp_u25} (o/u bare hvis du har dem; lagnavn som hos NT er greit). Kjør `bash scripts/add_extra.sh`. Siste linje starter med "OK:". Kampene står da i out/predictions.json med fixture_source "morgenkjøringen" og vanlige outcomes; skriv den oppdaterte fila til model/predictions igjen (set med file_path, pin if_version) og behandle kampene som modellkamper i resten av steget. Kamper i extra_issues (lagnavn ikke funnet eller skarp pris mangler) behandles etter reserveplanen, og står i data_gaps. Skriv n_extra (antall reservekamper med modell) i run_log.
3. Sannsynlighet:
   - Kamper i predictions.json: p_model = outcomes.k.p. own_p_raw = p_model.
   - Europacup: own_p_raw = p_sharp (ingen egen modell for cup ennå).
   Nyhetssjekk: bare vesentlige, verifiserte nyheter som kom etter at modellfila ble laget (bekreftet startoppstilling, nøkkelspiller ute). Da kan own_p justeres maks ±0,03 med adj_reason. Ellers own_p = own_p_raw. Aldri juster på form, H2H eller magefølelse.
4. Minsteodds per utfall: nt_min_odds = (1 + edge_min) / p_sharp hvis skarp pris ble funnet, der edge_min er selection.edge_min ved aktivt live-valg og ellers bet_rule.edge_min. Uten skarp pris: outcomes.k.nt_min_odds fra fila, ganget med (1 + edge_min) / (1 + bet_rule.edge_min) (europacup uten skarp pris: ingen minsteodds).
5. Velg utfallet med høyest NT-odds / nt_min_odds. odds = NT-oddsen for det. p_mkt = NT-sannsynlighet uten margin for utfallet. implied_p = 1/odds. edge = own_p − 1/odds. edge_mkt = own_p − p_mkt. edge_sharp = odds × p_sharp − 1.
6. SPILLREGEL: stake_main > 0 bare når odds ≥ nt_min_odds og ligaen er med i regelen (league_in_rule er true; europacup er med).
   INNSATS regnes på samme sannsynlighet som regelen er testet på: stake_p = p_sharp når skarp pris ble funnet (SJ 1. des 2026), ellers own_p (og da kreves også edge > 0). Skriv stake_p på bettet.
   Innsats etter predictions.staking_spec (valgt av modellen hver søndag), eller selection.staking_spec ved aktivt live-valg. Med b = odds − 1, p = stake_p, k = (b·p − (1−p))/b og e = edge_sharp:
   - kelly_mult = [[terskel, andel], ...]: andel = k × andelen for høyeste terskel ≤ e (ingen terskel ≤ e gir 0).
   - kelly_mult_per_edge og kelly_mult_max: andel = k × min(kelly_mult_max, e × kelly_mult_per_edge).
   - odds_min og odds_max: odds utenfor båndet gir 0.
   - fixed: fast andel. fixed_tiers: fast andel for høyeste terskel ≤ e. edge_mult: andel = e × edge_mult.
   Innsats = andel × main. Skriv staking_rule = predictions.staking (eller selection.id ved aktivt live-valg). Tak: maks config.cap_bet × main per bet. Overstiger dagens sum config.cap_day × main, skaler alle dagens innsatser ned proporsjonalt.
7. stake_flat = config.flat_stake × flat for bets som passerer regelen, ellers 0. stake_all = config.all_stake × all for alle kandidater (kontrollspor).
8. reasoning: 2–4 setninger: sannsynlighet, NT-odds mot minsteodds, skarp pris, eventuell nyhet, og hvorfor det ble spill eller ikke.

Dokument-id: "ÅÅÅÅMMDD-xxx-yyy-hub" (avsparksdato, tre bokstaver per lag). Felter: bet_type "HUB", market "HUB", selection, match ("Hjemmelag – Bortelag"), league, date (dagens dato), kickoff (ISO med tidssone), locked_at, lock_phase "morgen", odds, nt_odds, odds_source "NT", sharp_live_odds, sharp_source, p_sharp, own_p_raw, own_p, stake_p, p_model, p_mkt, implied_p, edge, edge_mkt, edge_sharp, nt_min_odds, avg_odds, adj_reason, stake_main, stake_flat, stake_all, staking_rule, track, status "open", method_version "2.1", reasoning.
Over/under og BTTS låses ikke som egne bets, men over/under-oddsene logges i matches til live-kappløpet.

## STEG 4B: LIVE-KAPPLØPET (matches)
For hver kamp du vurderte i steg 4, også de uten spill: skriv matches/{ÅÅÅÅMMDD-xxx-yyy} (samme id som bettet uten "-hub"). Finnes dokumentet, ikke endre det. Felter: date, kickoff, league, home, away, locked_at, nt {h, d, a, o, u} (o/u = NT over/under 2,5 fra nt.json, null hvis mangler), sharp {h, d, a, o, u} (skarp pris, null hvis mangler), sharp_source, p_model {h, d, a} (outcomes.k.p fra modellfila, null for cup), p_own {h, d, a} (own_model.p_h, p_d, p_a, null for cup), p_ou_model (over25.p_model, null for cup), in_rule (league_in_rule, true for cup). Dashboardet regner selv ut hva hver strategi i kappløpet ville spilt, så her skal det bare stå rådata, låst før avspark. Bruk batch. Landslagskamper skrives aldri til matches.

SAFE: merk nøyaktig ett bet per dag med track "safe": kandidaten med odds mellom config.safe_odds_min og safe_odds_max og høyest edge_sharp. Alle andre får track "candidate". Safe får bare stake_main hvis den passerer spillregelen.

## STEG 5: KOMBO (hovedbankrollen)
Bare fra singler med stake_main > 0, ulike kamper, maks config.combo_max_legs ben og config.combo_max_per_day per dag. combo_p = produktet av stake_p, total_odds = produktet av odds. Innsats = config.combo_kelly_fraction × Kelly på combo_p og total_odds, maks config.combo_cap × main. Lagre i coupons med kind "kombo", date, leg_ids, total_odds, combo_p, stake, locked_at, status "open".

## STEG 6: HØYRISIKO-KUPONG (eget spor)
Én 4- eller 5-ling per dag med nok kamper, gjerne spredt over flere dager. HUB-ben med NT-odds 1,40–2,60 og høyest edge_sharp. Benene lagres som bets hvis de ikke finnes (track "candidate", stake 0). Innsats = config.coupon_stake × coupon-bankrollen. Lagre i coupons med kind "hoyrisiko", date, leg_ids, total_odds, combo_p, stake, locked_at, status "open". Landslagskamper brukes aldri som ben.

## STEG 6B: LANDSLAGSSPORET (eget eksperiment, helt adskilt)
Regler står i config/active.landslag (godkjent av SJ 9. nov 2026). Kort:
- Kamper: A-landslag for menn med avspark fra nå og 36 timer frem i konkurransene i config.landslag.competitions (Nations League, EM-/VM-kvalifisering i UEFA, vennskapskamper). Ikke U21 eller kvinnelandslag. NT-odds: `python3 scripts/nt_odds.py --hours 40 --landslag`.
- For hver kamp: NT-odds {h, d, a} og skarp pris {h, d, a} (Pinnacle, ellers Betfair Exchange). Mangler en av dem: dropp kampen og skriv det i data_gaps.
- p_sharp = de-vig av skarp pris. own_p = p_sharp (ingen modell, ingen nyhetsjustering). nt_min_odds = (1 + config.landslag.edge_min) / p_sharp per utfall. Velg utfallet med høyest NT-odds / nt_min_odds. edge_sharp = odds × p_sharp − 1.
- stake > 0 bare når odds ≥ nt_min_odds. Da stake = config.landslag.kelly_fraction × k × landslagsbankrollen, der k = (b·p − (1−p))/b med b = odds − 1 og p = own_p. Maks cap_bet × bankroll per bet, og skaler ned proporsjonalt hvis dagens sum overstiger cap_day × bankroll. Ellers stake = 0 (kampen logges likevel, så vi kan måle NT mot skarp pris).
- Skriv til samlingen landslag_bets (ALDRI bets) med id "ÅÅÅÅMMDD-xxx-yyy-hub". Felter: bet_type "HUB", selection (presist med lagnavn), match, competition, date, kickoff, locked_at, lock_phase "morgen", odds, nt_odds, sharp_live_odds, sharp_source, p_sharp, own_p, implied_p, edge_sharp, nt_min_odds, stake, track "landslag", status "open", method_version "landslag-1", reasoning (2–3 setninger).
- Landslag_bets brukes aldri i kombo, høyrisiko, safe, matches, bankroll_history eller rapportenes kjernetall.

## STEG 7: SØNDAG
Skriv reports/{ÅÅÅÅ}-U{uke}: ukens tall per spor, snitt CLV (viktigste tall, og hvor mange bets som hadde hver closing_source), treff mot forventet, hvor mange bets som passerte regelen, NT-forsinkelse (snitt av odds / sharp_live_odds for utfallet, per liga), og hva søndagens læring endret (fra champion.json og tuning.json i repoet, og nt_calibration_used / nt_bands_shadow i metrics.json). Felt: week, content, proposals (liste), author "morgenkjøring". Har landslagssporet oppgjorte bets denne uka, legg til et eget avsnitt «Landslag (eget spor)» til slutt med n, pnl, snitt CLV og bankroll, holdt adskilt fra de andre tallene.

## STEG 8: LOGG
Skriv run_log/{dagens dato} = {date, started, finished, errors, data_gaps, model_generated, model_source, nt_source ("skript" eller "side"), n_candidates, n_staked, n_extra, n_landslag, n_landslag_staked}. Ingen klubbkamper (f.eks. landslagspause): bare bankroll, steg 3, steg 6B og run_log.

## RESERVEPLAN (modellfila mangler eller er for gammel, eller en kamp står i extra_issues)
Kampene behandles som europacup i steg 4 (own_p_raw = p_sharp, minsteodds fra skarp pris live, innsats ¼ Kelly). Uten skarp pris: ingen stake_main eller stake_flat.
