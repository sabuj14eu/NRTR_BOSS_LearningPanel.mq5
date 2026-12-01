# Testing

Run everything with:

```
./run_tests.sh        # needs python3 and g++ (C++17); about 7 min (the forex sections are the long part)
```

## What was run, and what it proves

MetaQuotes' compiler (MetaEditor) only runs on Windows/Wine and could not be downloaded in
the build environment. The EA was therefore verified like this:

0. **Twins** (`tools/derive_crypto_ea.py --check`, `tools/check_forex_engine.py`): the crypto EA is
   the derivation of the metal EA; the forex EA's engine block is byte-identical to the metal
   EA's apart from the asset detector (its asset layer is its own file).
1. **Safety scan** (`tests/check_safety_ea.py`): pure ASCII; none of 30 forbidden
   identifiers (network, files, DLLs, async/`CTrade` order paths, stop orders); the required
   guards present (`InpAllowRealAccount` as a bool input, the Algo Trading switch honoured,
   `NqRiskGate`, `NqLotFor`); **exactly one `OrderSend` call site**; no literal lot size
   anywhere.
2. **Surrogate compile of the whole file.** `tests/mql2cpp.py` rewrites *syntax only*
   (`input` → `const`, `T &a[]` → `std::vector<T>&`, `#property` removed). The **real
   `.mq5` text** is compiled with `g++ -Wall -Wextra -Werror` against a simulated terminal
   (`tests/mt5_sim_ea.h`: in-memory positions, pending orders, deal history, account, and a
   matching engine that fills limits and stops bar by bar, SL first).
3. **Engine tests** run the engine block of the real source on crafted and synthetic data.
4. **Whole-EA tests** run `OnInit → OnTick → OnTimer → OnDeinit` on the simulated terminal
   and read the panel, arrows and orders back.

**What this does NOT prove:** that MetaEditor accepts every MQL5-specific construct, and how
it behaves on a real broker feed. **Press F7 in MetaEditor and do the manual checks below
before relying on it.** If F7 reports anything, send the exact message.

## Results (2026-12-01, metal 1.13.0 / crypto 1.6.3 / forex 1.2.2 / Pine twin 18.12-mt5.5)

```
CRYPTO TWIN:      derived files match; engine block identical apart from the asset detector; studies block identical
FOREX EA:         engine block identical to the metal EA apart from the asset detector; studies block identical
-- NRTR_QML_MetalScalper.mq5 (v1.13.0) --
EA SAFETY SCAN: PASS
EA FULL FILE (g++ -Wall -Wextra -Werror): 0 errors, 0 warnings
EA ENGINE TESTS:  122 checks passed, 0 failed   (the engine block is unchanged apart from the detector: copper)
EA TESTS:         470 checks passed, 0 failed   (V1 new: the 1.13.0 evidence filters, the plan-kind
                  defaults, range position + the edge gate, journal fields)
                    (A1-A15 + A10 and M1-M9 as before, with the three MH15 PLUS gates
                  relaxed in the A sections; S1-S10 new: the day forecast, the ladder, Elliott, Wolfe, Fibonacci /
                  VWAP / profile, the table, ADR ROOM end to end, the ladder end to end, the study vote, copper)
                  The same binary built with -fsanitize=address,undefined -D_GLIBCXX_ASSERTIONS (every array
                  index bounds-checked, as MT5 does at run time): 418 passed, no report
-- NRTR_QML_CryptoScalper.mq5 (v1.6.3) --
EA SAFETY SCAN: PASS
EA FULL FILE (g++ -Wall -Wextra -Werror): 0 errors, 0 warnings
CRYPTO EA TESTS:  341 checks passed, 0 failed   (the metal sections re-run on a BTC-sized market + an LTC 3-digit
                  spec, plus the 8 crypto sections; C8 = MH15 PLUS ON by default with a BTC / ETH / LTC ladder)
-- NRTR_QML_ForexScalper.mq5 (v1.2.2) --
EA SAFETY SCAN: PASS
EA FULL FILE (g++ -Wall -Wextra -Werror): 0 errors, 0 warnings
FOREX EA TESTS:   370 checks passed, 0 failed   (A / F sections as before with the two MH15 PLUS gates relaxed;
                  F11-F13 new: the table without a ladder, ADR ROOM end to end, the study vote)
                  The same binary built with -fsanitize=address,undefined -D_GLIBCXX_ASSERTIONS: 343 passed, no report
-- BrotherSniperULTIMATE_v18_MT5.mq5 (18.12-mt5.5, the Pine twin: click-to-fold tables B11, layout B12, asset name B13) --
EA SAFETY SCAN: PASS
EA FULL FILE (g++ -Wall -Wextra -Werror): 0 errors, 0 warnings
BS18 EA TESTS:    102 checks passed, 0 failed  (B12 new: on a 1750 x 739 chart no table covers another, the 55-row
                  main dashboard fits the height, the layout follows the folds, the tables are recreated on top
                  every bar. B11: each of the five tables folds to its first row on a click
                  and unfolds on the next; other rows do nothing; no order is sent by a click; also clean under
                  -fsanitize=address,undefined -D_GLIBCXX_ASSERTIONS)
MetaEditor F7:    NOT RUN (not available in the build environment) - for ALL FOUR files
```

Previous runs: 2026-10-17 (metal 1.10.0 / crypto 1.4.0): engine 122, EA 297, crypto 334, forex 316, BS18 86;
2026-10-07 (metal 1.9.4 / crypto 1.3.4): engine 122, EA 247, crypto 284, forex 316, BS18 86; all 0 failed.

### MH15 PLUS (metal 1.11.0; `tests/test_ea.cpp`, sections S1-S10)

The studies are a second pure block (`NB_STUDIES_BEGIN` .. `NB_STUDIES_END`), written like the engine
(closed bars, causal, the MQL5 subset that is valid C++) and required to be the same text in the crypto
twin. The existing A sections run with `relax()`, which now also switches the three new gates off; the
simulated broker serves no daily bars unless a section loads them, so the forecast is UNKNOWN there and
gates nothing - which is itself the tested behaviour for a broker without the data.

| # | Case | Result |
|---|---|---|
| S1 | Day forecast: ADR = the mean range of the last 14 **completed** days (the forming day and an older huge day are not in it); today = the closed bars since the broker day started; top / bottom; the snap onto the 4h swing or the previous day's extreme (nearest wins, outside the tolerance nothing moves); FRESH / MOVING UP / MOVING DOWN / NEAR FULL / DONE / EXPANSION; ADR FULL with its side and the hypothetical fade levels; 13 days, no bar of today, a series that is not daily, no intraday bar = UNKNOWN with the reason | PASS |
| S2 | Ladder: the score by hand (in / out of session, the move capped at 60, no room past the ADR), ranks with a tie and with a row that has no data, server minute -> New York minute on an EET and a GMT broker, the MH15 sessions | PASS |
| S3 | Elliott on a hand-built impulse: UNKNOWN until the wave-2 pivot is confirmed; waves 1-2 = PARTIAL, no setup; the first close beyond wave 1 TRIGGERS the wave-3 setup (SL, T1, T2, horizon); target 2 reached = no vote; wave 4 = not a setup; wave 5 beyond the wave-3 end = do not add late (against a buy only); five waves = COMPLETE and a setup against the impulse; A after a finished five; **the count at every bar is the same with and without the bars after it (no lookahead)**; a 10% wave 2, wave 4 inside wave 1 and a bar through the start are refused; the bearish mirror; a trigger in the first 120 bars is not a setup | PASS |
| S4 | Wolfe on a hand-built wedge: DEVELOPING with its zone before point 5 is confirmed (never a vote); CONFIRMED on the confirming bar with entry, SL = point 5 - 0.5 ATR, TP1 / TP2 = point 4 and the EPA, the apex and the expiry by hand; TP2 reached and stopped = no vote; the bearish mirror; point 5 off the line and an apex too far = not confirmed | PASS |
| S5 | Fibonacci extension (levels, reached, INVALIDATED on a close beyond C, the three pivots before a newest one that went beyond A); anchored VWAP and its band by hand; the volume profile's POC / VAH / VAL by hand; one run of all studies; the two context votes | PASS |
| S6 | The table on a simulated broker: no daily bars = UNKNOWN and no gate; with daily bars the ADR, today's high / low, top / bottom match a recomputation from the broker's bars; three ladder rows, a metal the broker lacks = UNKNOWN; one row = no ladder gate; the top / bottom lines on the chart; the ADR ROOM gate on the live forecast (a target beyond the top blocked, one that fits not, the mirror, EXPANSION and gate off stand down); fold / unfold; telemetry `mh15` | PASS |
| S7 | **ADR ROOM end to end** (one simulated day, a small ADR so the day fills it): without the gate 18 of 38 opening requests had a first target outside the forecast range and orders rested outside it for 398 order-minutes; with the gate **0 of 28** and **0** resting, 71 blocks named on the table - the gate only removed entries | PASS |
| S8 | **The ladder end to end**: silver and copper found by the chart's spelling (`XAUUSD.m` -> `XAGUSD.m`), each row its own ADR and day; score per row, ranks 1-2-3, GO TRADE named on the table; #3 and 10+ points under the best = stands aside, a near tie or #2 does not; over a simulated day gold stood aside for 620 of 2861 minutes and **no order was opened in them**; #2 of 2 = no block; a broker that answers a daily request with M15 bars = refused, UNKNOWN | PASS |
| S9 | The study vote: context alone (-2 from the VWAPs and the value area) never blocks; a live Elliott setup against + the VWAPs = blocked, voters named, the other side untouched; the setup alone (-1) does not block; a live Wolfe for the entry offsets it; gate off and master switch off = nothing | PASS |
| S10 | Copper: the spellings (XCUUSD, COPPER, #Copper.m, COPPER-C, HGCOPPER, HG, HG.c, HG_Z6), HGKD / HKDUSD / a non-dollar quote refused, gold and silver as before; the EA starts on a 4-digit copper chart, the title, its ladder row, telemetry `metal: COPPER` | PASS |

**Forex 1.1.0 (`tests/test_ea_forex.cpp`, F11-F13).** The forex EA has the day forecast, the pattern
studies and two gates (ADR ROOM, STUDY VOTE); it has **no ladder**. F11: no daily bars = UNKNOWN and no
gate; with daily bars the ADR, today's high / low and top / bottom match a recomputation; the table has
8 rows and no ladder / GO TRADE row; the gate on the live forecast; fold; telemetry `mh15` without a
ladder. F12 (ADR ROOM end to end on EURUSD): without the gate 20 of 40 opening requests had a first
target outside the forecast range and orders rested outside it for 430 order-minutes; with the gate
**0 of 26** and **0** resting, 71 blocks. F13: context alone never blocks; a live Elliott setup against
+ the VWAPs blocks and names the voters; gate off / master switch off = nothing.

**Candle integrity (metal G1-G2, forex FG1-FG2).** G1 (pure): 14 minutes is not a hole; Wednesday
10:00-10:50 and a missing mid-session hour = DATA GAP; Friday-Monday on an EET and a GMT broker =
WEEKEND; a break across or within two hours of the rollover = DAILY CLOSE; ten hours around it = LONG
CLOSE; the scan's from / to / candles-since / recovery and the weekend counted apart. G2 (end to end,
a 50-minute hole punched into M1 / M5 / M15): valid before; DATA GAP with the hole's exact times on
the first candle after it; the gate's reason names it; the studies do not vote and the table says
why; telemetry `candles`; 50 minutes after the candles came back the gate was still closed and
nothing had been opened; after an hour of candles every timeframe is valid again while the hole,
still inside the M15 window, keeps the studies silent; guard off = shown only; **a one-hour daily
close across the rollover never blocked** and is named `DAILY CLOSE ... (legitimate)`.

What these do **not** show: that the gates improve the account. The numbers above are from a synthetic
random market; they prove the gates remove exactly the entries they describe and nothing else.

### Forex EA (`tests/test_ea_forex.cpp`)

Sections A1-A15 and A10 are the metal sections on a EURUSD-like market ($1.0850, 5 digits,
tick value 1.00 per point, 0.2 pip spread) and a USDJPY-like spec (3 digits, tick value 0.66),
with the forex gates switched off by `relax()` so the engine's own behaviour is checked as on
the metal EA; the panel has 14 engine rows (PAIR PROFILE, H4 / H1, STRENGTH, MACRO VOTE, NEWS,
SESSION, VOL REGIME + 7); the telemetry carries `asset_class: forex`, `pair_class`, `base`,
`quote`, `strength`, `news`, `session`, `htf`, `smart_exit`, `portfolio`. The simulated terminal
grew an economic calendar (`CalendarValueHistory` / `CalendarEventById` / `CalendarCountryById`,
a LONG_MIN "no value" sentinel, a LOW filler event so a working calendar is never empty), extra
symbols by name (the majors, oil, gold, bonds, the index), H1 / H4 series, `MQL_TESTER` and
`TRADE_ACTION_SLTP`.

| # | Case | Result |
|---|---|---|
| F1 | Pair detector: EURUSD / USDJPY.m / #GBPJPY / EUR/USD / mEURUSDmicro / AUDUSD-STD / USDTRY / EURPLN / USDZAR.i read into MAJOR / CROSS / EXOTIC with base and quote; XAUUSD, BTCUSD, US500, USDX, USDOLLAR, USOIL refused; the broker's base / profit when the name says nothing; a forced class overrides the class but never invents the currencies | PASS |
| F2 | Profile and pips: MAJOR raw with pip 0.0001 = 10.00 USD/lot on the row; the spread cap is 0.15 x ATR(M5) in points, 0.2 pip passes, one point over blocks; USDJPY pip 0.01; USDTRY = EXOTIC: half the risk money, buffers x1.5, impulse x1.25, radar plans not tradable, no market order over 600 bars, the row says `radar off  scalp off` | PASS |
| F3 | The clock: GMT+3 in summer gives NY 16:30-23:00, London 10:00, Asia 01:00, rollover 00:00 and the NY SESSION line says AUTO; EURUSD's home = London + NY (05:00 = Asia: HOME bit; 12:00 London and 17:00 NY: open); 23:50 = ROLLOVER bit; Friday 22:30 = FRIDAY STOP, 19:00 open; Monday 00:30 = the first hour; Saturday and Sunday = WEEKEND; guards off = nothing; USDJPY home = Asia + NY; a GMT+0 broker: NY 13:30, London 07:00, rollover 21:00, the week opens Sunday 21:00 (21:30 = first hour, 20:00 = weekend), Friday 19:30 = FRIDAY STOP; a GMT-4 broker: NY 09:30, Asia 18:00 -> 03:00 held as a wrap by the gate (19:00 and 01:00 = Asia, 05:00 = London), the SESSION row shows the true Asia open | PASS |
| F4 | News guard: a working calendar with no HIGH event = CLEAR, nothing gated; a HIGH USD event 20 min ahead = NEWS GUARD naming it, the resting order pulled with the reason; a GBP event is not this pair's business, an EUR presser is (TOP TIER); a plain HIGH 50 min away is outside the 30-min window and named as next, FOMC 50 min away is inside the 60-min window; MODERATE gates only with the input; 40 min after a release = clear, 20 min after = still inside; the calendar's own reading votes (USD POSITIVE 1 h ago = -1 for a EURUSD BUY, an EUR POSITIVE cancels it, older than 4 h = nothing); a +0.5R position is banked when a window opens while the losing one keeps its SL; an event added between candles is found by the 60-s timer re-read; a FAILED calendar call = NEWS UNKNOWN with the error code (5402), the gate closed and no order of any kind over 186 candles; an empty answer = UNKNOWN too; `InpNewsUnknownBlocks = false` trades blind and says so; the Strategy Tester = N/A, not gated | PASS |
| F5 | Currency strength: all seven majors served = 7 pairs; every strength equals the mean of the signed moves in ATR units recomputed by hand, diff = base - quote, the grade by the two thresholds, the row; a broker without the majors = the pair alone (1 pair). Witnesses on USDCAD: oil found by AUTO, no gold (no AUD), no bond / index at the broker; oil BULLISH = -1 for a BUY and +1 for a SELL; a bond price up = -1 for a USD-base BUY, a yield up = +1; AUTO bond kind from the name; gold votes nothing on USDCAD; a witness the broker lacks = NO DATA on the row, no vote. The vote on EURUSD: strength EUR<USD STRONG (-2) + DXY BULLISH (-1) = BUY -3 / SELL +3 with the voters named; a BUY blocked, a SELL not; M15 + M5 with the trade override it (a radar break needs 9); M15 against = no override; a WEAK vote blocks nothing; gate off blocks nothing and the row says so | PASS |
| F6 | Session tilt: NY leans SELL - a BUY pullback with M15 and M5 against it is blocked (`AGAINST THE NY TILT (SELL)`), a SELL never; M15 + M5 with it and macro 0 = strong, allowed; M5 CHOP = a pullback not confirmed, a reversal plan needs the M15 context only; a radar break needs score 8; the macro vote against = not strong; Asia leans BUY; London no lean; tilt off = nothing. Every journal line carries `engine: NQ-FOREX`, `pair_class`, `base`, `quote`, `session`, `tilt`, `with_tilt`, `h4_ctx`, `m5_break` | PASS |
| F7 | Smart exit: the regime agreed then flipped with +0.3R = banked with the reason (the verdict said so first); under water = cut at -0.30R before the SL; a scalp under water keeps its own flip rule; a reversal plan whose regime never agreed is left alone and the verdict says why; +0.8R with the regime intact = one SLTP request moving the SL to entry + 0.1R, never loosened or repeated, `HOLD ... SL locked`; an M1 turn with +0.6R = banked, with +0.3R kept; smart exit off = the plan position is left to the human | PASS |
| F8 | The Friday stop: the resting order pulled, the +0.2R BUY banked, the losing SELL kept, with the reasons. The portfolio: two USD longs on other charts = USD +2 (they do not take this chart's slot); a EURUSD SELL (a third USD long) is blocked by `EXPOSURE`, a BUY is not; three positions across pairs = `PORTFOLIO FULL` closes the gate; the SESSION row shows `portfolio 3 pos USD+3` | PASS |
| F9 | Higher timeframes on a 40-day market: 400 H1 and 200+ H4 bars, EMA200 ready, the `H4 / H1` row; BOS / CHoCH / BREAK classification; H4 and H1 context vote 1 each and cancel when opposed; a fresh H1 CHoCH down = -1 for a BUY, an old one nothing; no H1 / H4 at the broker = NO DATA, no vote, everything else runs | PASS |

### Metal v1.9 layer + the 1.10.0 exit discipline (`tests/test_ea.cpp`, sections M1-M9; the crypto twin runs them too)

The panel has 12 engine rows (H4 / H1, MACRO VOTE, NEWS (USD), WEEK / SMART, VOL REGIME + 7;
13 on crypto with COIN PROFILE); the telemetry carries `htf`, `witnesses`, `macro`, `news`,
`session`, `portfolio`, `smart_exit`. The A sections run with `relax()` (clock guards, macro
gate, smart exit, profit lock and the structural cut off) so the engine's behaviour is checked as
before; the M sections switch each rule on in words.

| # | Case | Result |
|---|---|---|
| M1 | News guard (USD): CLEAR with no HIGH event; a HIGH USD event 20 min ahead = NEWS GUARD naming it, the resting order pulled; GBP and EUR events are not the metal's business, a USD presser is TOP TIER; windows, MODERATE, the release vote (USD POSITIVE = metal down = -1 for a BUY, a NEGATIVE release cancels it, older than 4 h nothing), banking +0.5R when a window opens, the timer re-read, a failed calendar call = UNKNOWN with error 5402 and no order over 186 candles, an empty answer = UNKNOWN, `InpNewsUnknownBlocks = false`, the tester = N/A | PASS |
| M2 (rewritten 1.10.0) | Smart exit on hand-planted positions (no plan record, so R falls back to the SL distance): an agreed-then-flipped regime at +0.30R is **kept** (verdict `you decide - +0.30R is under the lock threshold +0.70R`, panel note `SMART EXIT held`); -0.30R under water is kept (`under water: no cut below the lock threshold`); +0.01R is kept (no money threshold); the explicit STRUCTURAL CUT on closes -0.30R with its own name and never touches +0.30R; a scalp keeps its own flip rule; a reversal plan whose regime never agreed is left alone even at +0.9R; the +0.7R PROFIT LOCK by one SLTP request, logged with rule, R and threshold, never loosened or repeated; the M1 turn at +0.6R kept, at +0.9R banked and named; smart exit off + lock on = locked, not banked; lock off + smart exit on = banked above the threshold with no SL moved | PASS |
| M3 | The Friday stop: order pulled, +0.2R BUY banked, losing SELL kept; the portfolio: positions on other charts counted, two = `PORTFOLIO FULL` closes the gate, the WEEK / SMART row shows it | PASS |
| M4 | H1 / H4 on a 40-day gold market: EMA200 ready, the row, BOS / CHoCH / BREAK classification, the context voters, a fresh H1 CHoCH, no H1 / H4 = NO DATA and no vote | PASS |
| M6 (F10 on forex) | Compact board: a detail line exactly for the slots that hold a plan, broker rows only as many as there are; a click on the desk header folds the desk to its header (a click on a split piece unfolds), a click on the title folds the board to its banner and a refresh keeps it, a click elsewhere does nothing; the SL guard (1.10.0): a BUY position with neither stop nor TP is HAND-MANAGED (the TP is not the EA's) and gets the disaster stop alone by one SLTP request, logged `SL MISSING (HAND-MANAGED)`; the same position carrying the EA's TP gets its SL back with the plain reason and stays the EA's own; one whose price is already beyond the stop is closed with the reason | PASS |
| M7 (new) | The R yardstick on a plan-backed position: R = +0.80R on the plan's risk before the lock; the PROFIT LOCK moves the SL to entry + 0.1R and keeps the TP; **after the lock R still reads +0.80R** (the regression that read +8.00R before 1.10.0); HOLD shows `(+0.80R) ... SL locked`; the lock's stop is recorded as the EA's own; a second candle repeats nothing; the regime flips -> banked with `at +0.80R - above the lock threshold +0.70R`; the same flip at +0.30R is held; a -0.90R loser with the regime intact: the EA sends nothing (`HOLD ... (-0.90R)`) and the broker's SL closes it (deal reason `sl`) | PASS |
| M8 (new) | HAND-MANAGED: first sight records the plan's SL / TP as the EA's own; a widened stop = HAND-MANAGED, logged with both pairs, one journal event `hand_managed` with `expected_sl` / `expected_tp`; at +0.8R no lock; the verdict and the broker row say HAND-MANAGED; a regime flip = no smart exit; a news window banks the EA's own position and skips the hand-managed one; the Friday flat leaves it; a removed TP = hand-managed and never restored, then a missing SL brings the disaster stop back with the TP untouched; a scalp whose TP was moved is not time-stopped while the EA's own stale scalp is; after a restart a position at the lock's stop, or carrying the other TP, is the EA's own, a stop that is neither the plan's nor the lock's is the human's | PASS |
| M9 (new) | Trade sessions: with every family LONDON-only and the clock on ASIA nothing is placed and the note names `OUTSIDE ITS TRADE SESSIONS (now ASIA, allowed LONDON)`; on LONDON the orders are placed; the clock moving to NY pulls nothing (a resting order may fill in the next session); ALL places in OFF time too; the mask names; the WEEK / SMART row shows `trade: swing ALL / M5 ASIA+LONDON / scalp ALL` only while a mask is restricted; every journal line carries `"session"` and a fresh event names the session in force; on the silver market (the gold market always has a plan order waiting) scalps fire with ALL and a mask excluding every session they fired in opens none | PASS |
| M5 | The week's edges and the rollover on the server clock: Friday 22:30 = FRIDAY STOP, 19:00 open, 23:50 = rollover, Monday 00:30 = first hour, Saturday = weekend, guards off = nothing | PASS |

The crypto twin's C4 / C6 keep their meaning: the lead is a voter of weight 2, so a lead
against a weak break is -2 = blocked, and the coin's own A+ structure (M15 + M5 + radar score 9)
overrides it.

### Crypto twin (`tools/derive_crypto_ea.py`, `tests/test_ea_crypto.cpp`)

Step 0 of `run_tests.sh` re-derives the crypto EA and its test from the metal twins and
fails if the committed files differ, then strips the asset detector (and its defines and the
one reason string) from both engine blocks and requires the rest to be **byte-identical**.
So the 98 engine checks cover the crypto engine too, and a change to the metal EA reaches
the crypto EA only by running the script, never by hand.

| # | Case | Result |
|---|---|---|
| A1-A15 | The metal whole-EA sections on a BTC-sized market ($61,500, ~0.05 % per M1 bar, 1 coin per lot, tick value 0.01) and an LTC 3-digit spec: scalps, plans, one slot, REAL account, Algo switch, manual items untouched, daily cap, spread guard ($200 spread over 0.15 x ATR blocks), regime flip, restart identity, stale feed, `CRYPTO ONLY` on EURUSD, arrows, panel (9 rows: COIN PROFILE + VOL REGIME + 7), verdict, journal, telemetry (`source: NRTR_QML_CryptoScalper`, `ea_version: 1.1.5`), volatility regime, spike guard + EXIT WARNING | PASS |
| C1 | Coin detector: BTC spellings (BTCUSD, #BTCUSD.m, XBTUSD, BITCOIN, btcusdt), ETH / LTC spellings incl. `ETH/USD` and LITECOIN, altcoins by ticker (SOL, DOGE, #XRPUSD.c, ADA); forex, metals, a non-dollar quote (ETHEUR), ETHW and an unknown coin refused; `InpCoinClass` forces the class | PASS |
| C2 | Specialist profile: BTC raw risk and buffers; ETH buffers x1.25 at full risk; ALT half the risk money, buffers x1.5, impulse x1.25, radar plans not tradable; the COIN PROFILE panel row says so | PASS |
| C3 | Spread cap in ATR: the cap equals 0.15 x ATR(M5) in points, a 600-point BTC spread passes, one point over the cap is SPREAD TOO WIDE | PASS |
| C4 | BTC-lead filter: no BTC symbol at the broker = no lead (nothing invented); `#ETHUSD.m` finds `#BTCUSD.m` and reads its M15 NRTR; lead BEARISH blocks a weak UP break and not a DOWN one (and the mirror); no reading blocks nothing; BTC itself has no lead; the panel names the lead and its M15 reading; a lead typed by hand that the broker cannot serve is shown as `lead BTC (NO DATA - no lead filter)` and blocks nothing | PASS |
| C5 | Journal: every line carries `engine: NQ-CRYPTO` and `coin: BTC` beside the unchanged platform keys and `signal_id: NQ:BTCUSD:...` | PASS |
| C6 | Lead override (graded, not a master switch): lead BEARISH (-2 in the vote), own radar score 8 blocked, 9 and 10 allowed when the coin's own M15 context and M5 regime agree; own M15 against or M5 not on side = no override however high the score; lead agreeing = nothing to override | PASS |

### EA engine tests (`tests/test_ea_engine.cpp`)

| # | Case | Result |
|---|---|---|
| E01 | M5 regime: NRTR + confirmed structure → BULL/BEAR, else CHOP with the reason; M15 context | PASS |
| E02 | Bias arrow: score = 2·higher + NRTR + body + EMA side; an arrow only when |score| ≥ 3; hit = +0.5 ATR reached before −0.5 ATR within 5 candles (both in one = miss), unresolved not counted; newest arrow unresolved | PASS |
| E03 | Auto lot: risk / loss-per-lot, floored to the step; min lot too risky → 0 (no trade); volMax clamp; silver tick value 5 | PASS |
| E04 | Risk gate bits (real account, autotrading, spread, daily cap at and inside the limit, max open, max trades, session incl. overnight) | PASS |
| E05 | Bearish QML on crafted bars: created on the neck-break close (never before), SELL LIMIT = left shoulder, SL = head + 0.2 ATR, TP1 1R / TP2 2R, keyed by head time; filled on the shoulder touch, reached TP1; a gap through shoulder and head = fill and stop on the same bar | PASS |
| E06 | Bullish QML mirror | PASS |
| E07 | Synthetic 6-day market (34 pullback + 35 QML plans, 94 scalp signals): every plan obeys its geometry and regime, fills/expiries match the bars, one live plan per kind+side; every scalp signal is the first candle of an aligned episode with SL 1.5 ATR5 / TP 1.0 ATR5, judged SL-first then time stop; BUY/SELL state only while a signal is young; WAIT always has a reason | PASS |
| E08 | No repaint: 12 cut points over 8640 M1 bars, silver spec; all past states, arrows, signals and plans equal the full run (an arrow's verdict may resolve within its 5-candle horizon, never change once resolved) | PASS |
| E09 | Freshness (M1 4 min old = stale), metal detection, every reason/gate bit named, stale named first | PASS |
| E12 | Impulse radar on a crafted rise under the previous-day high: every component measured (compression 2, proximity 2, momentum 1, M15 1, efficiency ≥ 1), READY at score ≥ 7 within 1 ATR arms a BUY STOP at level + 0.15 ATR with SL below and TP1 above; 2+ ATR away is FAR; an earlier plan at a passed level is dropped; the break bar fills the stop and TP1 follows; a spike that closes back below the level is a FALSE BREAK; falling pressure cancels an unfilled plan; nearest active levels per bar are causal | PASS |
| E11 | Session levels on two crafted days: previous-day high/low active all day, Asia / London / pre-NY / NY highs and lows become active when their session ends; exactly one BREAKOUT per level on the first M5 close through it; day VWAP = running mean of typical price under constant volume, reset at midnight | PASS |
| E13 | The clock: 2026 US / EU daylight instants to the second, the October gap where they differ; sessions on the server clock for GMT+3 summer (the former hard-coded defaults come out exactly), GMT+2 winter, GMT+0, GMT+5:30, GMT-4 (Asia clamped for the day-bound levels, the true 18:00 -> 03:00 window kept and `NqInWindow` holds the wrap); the week's position for an EET and a UTC broker | PASS |
| E14 | The risk floor: a 1.80 stop with ATR 3.26 becomes 3.26 (BUY and SELL sides), a wider stop is untouched, 0 = off; on a crafted bearish QML whose head is 0.3 above the shoulder the plan's entry stays at the shoulder, the stop is at least one ATR away and TP1 / TP2 are 1R / 2R of the widened R | PASS |
| E10 | NY trap state machine on a crafted server day: pre-NY range, sweep, return, plan armed only on the confirmation bar (SELL LIMIT at the swept high, SL beyond the extreme), filled and TP1; sweep + return without confirmation is not a trade; an unfilled plan expires at the session end; next day starts fresh; distance in ATR units | PASS |

### Whole-EA tests (`tests/test_ea.cpp`, gold-like and silver-like synthetic markets)

| # | Case | Result |
|---|---|---|
| A1 | Demo account: every scalp maps to an engine signal (side, SL, TP, magic, symbol); lot within the risk allowance; one order per signal; scalps are the lowest priority (none while a plan order waits); exits by SL/TP; engine table + board | PASS |
| A2 | Plans over five days (80 orders placed, 5 limit + 12 stop fills; QML, pullback, NY trap, swing and radar kinds all placed; radar orders are STOP orders beyond their level, everything else a limit): each order matches an ACTIVE plan of an enabled kind (entry, SL, TP1, side); a plan never has two orders nor an order beside its own position (this caught a real bug); every order risks ≤ 0.5 % at the SL; **one slot**: never two positions and no waiting order while a position is open (caught a same-tick scalp-after-limit bug); fills at the plan entry with the plan's SL/TP carried into the position or its exit | PASS |
| A3 | REAL account trades (default); Algo Trading off: nothing sent, banner `ALGO TRADING OFF - WATCH ONLY`; a manual position and a foreign-magic order on the symbol are never modified, closed or cancelled, do not block the bot, and are listed as untouched | PASS |
| A4 | Daily loss cap: no new entries, a stale scalp still closed by the time stop; spread 500: no entries; terminal autotrading off: no entries | PASS |
| A5 | Regime flip closes an open scalp against the new M5 regime on the next closed candle, logged with the reason | PASS |
| A6 | Restart on the same day: same plans/signals, 378 panel + chart objects identical, no request sent, no duplicate orders afterwards | PASS |
| A7 | Frozen feed: banner DATA STALE, nothing sent. EURUSD: nothing at all | PASS |
| A8 | Arrows exactly on the candles with a strong one-sided vote, the wide white live one with its NEXT label when the vote is strong; 50 candles later every past arrow unchanged; hit-rate row shows % and n | PASS |
| A9 | Panel: the engine rows; SPLIT layout = the INFORMATION DESK block below the trading board and centred (`bgI`), the engine table inside it, `h1` reads INFORMATION DESK; MT5 draws at most 63 characters of a label, so no piece exceeds 63 and a longer text is split at spaces into side-by-side pieces with nothing lost, stale pieces removed; no key twice, every row has a value; board with TYPE/SIDE/ENTRY/SL/TP SENT/DIST/STATUS for 7 plan slots (incl. RADAR UP / DOWN), two RADAR score lines, a permanent SCALP M1 row whose live levels equal ask ∓ 1.5 / ± 1.0 ATR5 with TRIGGER NOW or the WAIT reason, LEVELS (with VWAP) and BREAK lines, level lines and the VWAP polyline on the chart, + 6 broker rows, NY session / pre-NY range / sweep-trap / slot lines, LAST UPDATE; a planted broker order and position appear as rows within one refresh with ticket, kind, NEAR and RUNNING; slot line reads TAKEN | PASS |
| A11 | The verdict: no position → WAIT / PRICE NEAR / SCALP; a planted position with the regime → `HOLD #ticket`; against it → `EXIT #ticket - REGIME FLIPPED (you decide)` and the bot leaves it (InpPlanCloseOnFlip=false); a level within 0.5 ATR → `PRICE NEAR` banner and a NEAR marker object on the chart | PASS |
| A12 | Journal: 172 events over the run, one JSON line each in `NQ_events_XAUUSD.jsonl` with the platform fields, first event of every plan is `armed`, at most one terminal event per plan, placed / filled / closed / cancelled all occur, statuses map to pending / executed / closed+win / closed+loss and never `approved`; one POST per line to the configured URL with `X-Brain-Secret` and JSON content type; the secret never appears in the log or a payload; with the platform down 14 events are written to the file and queued, then drained in order once it answers | PASS |
| A13 | Telemetry (ANALYSIS ONLY): with the journal off and the telemetry URL set, exactly one snapshot per closed M1 candle (30 over 30 bars) to the telemetry URL, JSON, `X-Brain-Secret` in the header; the snapshot opens with `system: NQ-EA, kind: telemetry, mode: ANALYSIS_ONLY`, is balanced JSON and carries the label, source, version, symbol, metal, account mode, both clocks with `server_offset_sec` = 10800 on a +3 h simulated broker, candles with server stamps and EA-clock ages, m15 / m5 / m1 sections with reason arrays, the OBSERVED EA STATE block, scalp row, radar, NY, plans, account and record; no `event` key and no platform status vocabulary at the top level; the M1 age is under 60 s; without a new candle the timer sends one snapshot per 60 s, not one per tick; the secret never appears in the log; on a REAL account with demo-only on nothing is sent and the log says why once; with demo-only off the snapshot says `account_mode: real` | PASS |
| A14 | Volatility regime: a class once the 24 h average exists and the VOL REGIME row shows the ratio; ATR(M5) at 0.3x the average = DEAD (gate bit), 1.0x = NORMAL (open), 1.8x = EXPANSION (open, stronger confirmation instead), 3.0x = EXTREME (gate bit, waiting for fresh structure); back to NORMAL with no new M5 swing = still closed; the gate names the regime after the engine's own reasons; stepping on, the first confirmed M5 swing after the extreme bar reopens the gate and it was closed every tick until then | PASS |
| A15 | Spike guard: a normal hour spans a few ATR(M5) (so the ATR alone cannot define a spike); a crafted 15-ATR up-spike with the close 60 % back arms the warning; a 7.5-ATR hour does not; every plan kind in the spike's direction is blocked (pullback, radar, QML, NY trap), plans against the spike are not; a planted BUY with the regime still bullish reads `EXIT WARNING BUY #4343 - SPIKE REVERSAL ... 60% ... you decide` with the chart label `NQEA_A_WARN`; a SELL gets no warning; a bearish regime outranks it (plain `EXIT BUY - REGIME FLIPPED`) and the label is removed; spike gone = nothing armed. On the quiet synthetic markets the guard never fires (0 of 2861 ticks) | PASS |
| A10 | Silver (3 digits, tick value 5): SL/TP on the 0.001 grid, lots from the real tick value; with every order rejected: rejections logged, a rejected scalp is not re-sent for the same trigger | PASS |

## Manual checks in MT5 (10 minutes)

1. **Compile:** MetaEditor → open the file → **F7**. Expect `0 errors, 0 warnings`.
2. **Switch:** attach the EA to XAUUSD M1; with Algo Trading off the banner must read
   `ALGO TRADING OFF - WATCH ONLY` and nothing may be sent; turn it on and the footer must
   read `GATE OPEN`.
3. **Restart:** note the plan lines, the last scalp marker and the `RECORD` row; close and
   reopen MT5 the same day; they must be identical and no order must be duplicated.
4. **Arrows:** watch one M1 candle close: the big white `NEXT` arrow must turn into a small
   green or red one and a new white `NEXT` arrow must appear on the new candle.
5. Optional: attach to EURUSD. It must show **GOLD / SILVER / COPPER ONLY**.
9. **v1.11.0 (MH15 PLUS):** on a gold chart the `MH15 PLUS` table must appear above the information
   desk with three ladder rows. `DAY FORECAST` must read `ADR n (14 d)  used n% ...  top ... / bottom ...`;
   check the ADR against the terminal's own figure (it is the broker's server day, so it can differ
   a little from TradingView's 17:00 New York day) and that the pink `ADR TOP` / `ADR BOTTOM` lines
   sit at today's low + ADR / high - ADR. The SILVER and COPPER rows must show your broker's symbols
   with a state and a score; `UNKNOWN - not on this broker` means AUTO did not find the name: type it
   in `InpLadderSym2` / `InpLadderSym3`. `UNKNOWN - ADR needs 14 completed days` means the daily
   history is still loading: open a D1 chart of that metal once. Attach the EA to the copper chart:
   the title must read `COPPER  -  NRTR QML SCALPER`; if the banner says `SPREAD TOO WIDE`, set
   `InpMaxSpreadPoints` for that chart. When a gate removes an entry the `LAST BLOCK` row and the
   REASON line must say which one and why (`ADR ROOM: ...`, `LADDER: ...`, `STUDIES AGAINST ...`).
   Click the table's header: it must fold to one line.
6. **v1.9:** the `H4 / H1`, `MACRO VOTE`, `NEWS (USD)` and `WEEK / SMART` rows must be filled: `NEWS (USD)` must read `clear - next ...` or `GUARD - ...` with a time that matches the terminal's calendar window (View > Toolbox > Calendar); `UNKNOWN` = no calendar at this broker (set `InpNewsUnknownBlocks = false` to trade without it); `MACRO VOTE` names the dollar-index and bond symbols it found (`NO DATA` = the broker lacks the symbol, type it into the input if you know its name).
8. **v1.10.0:** on a DEMO chart with a position of the EA's own: drag its SL by hand; within one
   closed M1 candle the broker row must read `HAND-MANAGED  #ticket`, the banner `HAND-MANAGED BUY
   #ticket ... the EA leaves it to you`, the Experts log one `NQ HAND-MANAGED: ...` line with both
   SL / TP pairs, and the position must never be locked, banked or time-stopped afterwards. Remove
   its SL entirely: the plan's stop must come back with `SL MISSING (HAND-MANAGED)` and the TP
   untouched. On the EA's own position watch one PROFIT LOCK: the log line must read `PROFIT LOCK:
   ... at +0.7xR reached the threshold +0.70R` and the HOLD banner must keep showing ~+0.7R, not
   +7R. The WEEK / SMART row must show no `trade:` text with every session mask at ALL. **Re-save
   every `.set` file** (an old one restores TP1 and the structural cut).
7. **v1.7:** the `VOL REGIME` row must read `NORMAL  ATR5 1.0x its 24h avg` (or DEAD /
   EXPANSION / EXTREME with its consequence) once the chart has a day of M5 history; on a
   news spike the row must add `SPIKE UP/DOWN n ATR (x normal), n% back` and, with a
   position in the spike direction once half of it is given back, the banner must flash
   `EXIT WARNING ... SPIKE REVERSAL`. **Both files must be recompiled (F7).**

### The forex EA (same 10 minutes)

0. **v1.1.0:** the `MH15 PLUS` table must appear above the information desk with `DAY FORECAST`,
   `ADR ROOM`, `ELLIOTT M15`, `WOLFE M15`, `FIB EXTENSION`, `VWAP / PROFILE`, `STUDY VOTE` and
   `LAST BLOCK` - and **no ladder rows**. `UNKNOWN - ADR needs 14 completed days` = the daily history
   is still loading (open a D1 chart of the pair once).

1. **Compile** `NRTR_QML_ForexScalper.mq5` with **F7**. Expect `0 errors, 0 warnings`. The file
   uses the MQL5 calendar API (`CalendarValueHistory`, `CalendarEventById`,
   `CalendarCountryById`), `MQL_TESTER` and `TRADE_ACTION_SLTP`; if F7 names one of them, send
   the exact message.
2. Attach to EURUSD M1: the title must read `EUR/USD MAJOR  -  NRTR QML FOREX SCALPER`, the
   `PAIR PROFILE` row `MAJOR  EUR/USD   pip 0.00010 = 10.00 USD/lot ...` with the live spread in
   pips, the `STRENGTH` row `n pairs` where n is how many of the seven majors your broker serves,
   the `MACRO VOTE` row the witnesses it found (`-` = not for this pair, `NO DATA` = the broker
   has no such symbol).
3. `NEWS` must read `clear - next HIGH ...` or `GUARD - ...` with a time that matches the
   terminal's own calendar window (View > Toolbox > Calendar). `UNKNOWN` = no calendar at this
   broker: the EA will not trade until you set `InpNewsUnknownBlocks = false`.
4. `SESSION` must show `AUTO  server GMT+n` and the NY open where your broker's clock puts it;
   outside EURUSD's home sessions (Asia) the gate must read `OUTSIDE HOME SESSION`.
5. Attach to USDJPY: pip 0.01; to USDTRY: `EXOTIC ... radar off  scalp off`; to XAUUSD: **FOREX ONLY**.
6. **The clock on all three EAs:** the `NY SESSION` line must say `clock AUTO  server GMT+n  NY
   DST on/off  EU DST on/off`, and the NY open it shows must be 09:30 New York on your broker's
   clock. **All three files must be recompiled (F7).**

### The crypto twin (same 10 minutes)

1. **Compile** `NRTR_QML_CryptoScalper.mq5` with **F7**. Expect `0 errors, 0 warnings`.
2. Attach to BTCUSD M1: the title must read `BTC  -  NRTR QML CRYPTO SCALPER` and the
   `COIN PROFILE` row `BTC   risk x1.00   SL buf x1.00   spread <= 0.15 ATR   lead none`.
3. Attach to ETHUSD (or any altcoin) M1: the row must name the class (`ETH` / `ALT`) and
   the lead (`lead BTCUSD` in your broker's spelling) - if your broker has no BTC symbol it
   must say `lead none`, never invent one.
4. Attach to a coin AUTO does not know (`CRYPTO ONLY` banner): set `InpCoinClass = ALT` and
   it must trade with the ALT profile (half risk, radar off).
5. Attach to XAUUSD: it must show **CRYPTO ONLY** and send nothing.
