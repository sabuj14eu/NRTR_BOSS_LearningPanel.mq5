# HANDOFF - the MT5 Expert Advisors (written 2026-12-06)

Read this first in a new window. It replaces the long session that built everything from metal
1.10.0 to 1.13.0. `README.md` describes every feature; `TESTING.md` says what was run and what it
proves. This file says where things stand, how the owner works, and what is open.

## 1. The owner and how to work with him

- Shyam (GitHub `sabuj14eu`). Short messages, English is not his first language: read for intent,
  answer in plain short sentences, lead with the result.
- **He is short of tokens.** Do the work in few turns, do not ask what the repository can answer,
  and do not start large jobs without one clear "yes".
- Standing instruction, repeated several times: **when a change is finished and the tests pass,
  merge it** into the default branch and attach the changed `.mq5` files. He then presses F7 in
  MetaEditor himself and reports "no error" or pastes the error.
- He trades at **IC Markets EU** (MT5, server GMT+2 in winter). The terminal has run with
  **Algo Trading OFF** on a REAL account: the EAs journal their plans, they do not place orders.
  The last screenshot showed balance 241 USD: at 0.5% risk even 0.01 lot of gold is refused
  (`min lot too big`). Never raise risk for him; say the numbers and let him decide.
- That broker has no copper metal symbol (`SCCO.NYSE` is a mining share, not copper) and no
  dollar-index or bond symbol, so those rows read UNKNOWN / `-`. That is correct behaviour.

## 2. The repository

- `sabuj14eu/NRTR_BOSS_LearningPanel.mq5`. **Default branch: `claude/modest-cannon-nmh67z`.**
  Pull requests 9-14 are merged there. Pull request 8 is an old draft whose content is already
  merged; it can be closed.
- GitHub from a cloud session: `gh api` REST only (create a PR with
  `gh api repos/OWNER/REPO/pulls`, merge with `-X PUT .../pulls/N/merge`).

| File | Version | Magic | Notes |
|---|---|---|---|
| `NRTR_QML_MetalScalper.mq5` | 1.13.0 | 180915 | gold / silver / copper. The master file |
| `NRTR_QML_CryptoScalper.mq5` | 1.6.3 | 180916 | **generated** by `tools/derive_crypto_ea.py` - never edit by hand |
| `NRTR_QML_ForexScalper.mq5` | 1.2.2 | 180917 | its own file; its engine + studies blocks must equal the metal EA's |
| `BrotherSniperULTIMATE_v18_MT5.mq5` | 18.12-mt5.5 | 180918 | line-by-line port of the Pine indicator, plus execution |

## 3. Rules of the code (the test runner enforces most of them)

- `./run_tests.sh` (about 8 minutes) must end `ALL SUITES PASSED`. Last run: engine 122, metal
  470, crypto 341, forex 370, BS18 102.
- There is **no MetaEditor here**. The real `.mq5` text is translated (syntax only) and compiled
  with `g++ -Werror` against a simulated terminal. So: write only the subset of MQL5 that is also
  valid C++; pure ASCII; explicit casts; no `(void)x`. For new array code also build a test with
  `-D_GLIBCXX_ASSERTIONS -fsanitize=address,undefined` (MT5 aborts on an out-of-range index).
- `//=== NB_ENGINE_BEGIN/END ===` is byte-identical in metal, crypto and forex apart from the asset
  detector. `//=== NB_STUDIES_BEGIN/END ===` and the `SIGNALMESH ASSET NAME` block are identical
  everywhere (the latter in the Pine twin too). `tools/check_forex_engine.py` and
  `tools/derive_crypto_ea.py --check` prove it.
- After any change to the metal EA or `tests/test_ea.cpp`: run `python3 tools/derive_crypto_ea.py`.
  The script works by exact text anchors: when it says `anchor found 0x`, update the anchor in the
  script. Metal-only test sections sit between `// METAL-ONLY BEGIN` and `// METAL-ONLY END`.
- Inputs are `const` in the tests. A behaviour a test must flip needs a mirror global set in
  `OnInit` (`g_adrGate`, `g_tradeRadar`, ...); `relax()` in the tests switches the newer gates off
  so the old sections still test the engine.
- Every new gate only REMOVES an entry, has its own input, says why on the panel, and treats
  missing data as "no gate". Closing a position is never blocked.
- One order path (`NqSend`), one network door (`NqPost`), one file writer: the safety scan fails
  otherwise.

## 4. What the long session added

- 1.11.0: the MH15 PLUS table (day forecast from ADR, gold / silver / copper rotation ladder,
  Elliott / Wolfe / Fibonacci / anchored VWAP / volume profile on M15) and three gates (ADR ROOM,
  LADDER, STUDY VOTE). Copper as a third metal. Forex got the table and two gates, no ladder
  (owner's decision). Crypto got it with a BTC / ETH / LTC ladder.
- 1.12.x: candle integrity (WEEKEND / DAILY CLOSE are legitimate; DATA GAP / LONG CLOSE pause new
  entries for an hour of candles); telemetry from a real account; the REASON note cleared every
  candle; the SignalMesh `asset` name and `engine` on every event.
- Pine twin: click-to-fold tables, tables that no longer cover each other, asset name.
- **1.13.0 (metal only): evidence filters.** See section 5.

## 5. The evidence (SignalMesh, 14,276 closed plans, 3 Oct - 25 Nov 2026)

"Win" = TP1 before the SL. Found on the first 80% of dates, checked on the last 20%.

| Plan kind | Win rate | Needs | Metal 1.13.0 |
|---|---|---|---|
| SCALP, metal only | 72% (n 948, then 72% of 170) | 61% | unchanged - the best-measured setup |
| SCALP against the H1 context | 58% then 54% (confirmed) | 61% | blocked (`InpScalpNotAgainstH1`) |
| M5 PULLBACK with / neutral / against H1 | 56% / 51% / 46% | 50% | needs H1 with it (`InpPbNeedH1`) |
| M15 SWING PULLBACK with H4 / otherwise | 60% / 42% | 50% | needs H4 with it (`InpSwingPbNeedH4`) |
| RADAR | 32%, no winning cell | 50% | off (`InpTradeRadar`) |
| M5 QML / M15 SWING QML | 47% / 48%, no winning cell | 50% | off (`InpTradeQml`, `InpTradeSwingQml`) |
| NY TRAP | 45%, n 160 - too small | 50% | unchanged |

Kinds that are off are still drawn and journaled. These are plans at their first target, not money
on an account, and they mix all versions since October. The two pullback rows were consistent on
both halves but did not pass the platform's own confirmation test.

**Being measured now:** every plan event carries `range_pos` (0 = low, 1 = high of the last 10 days
of H4 bars), `range_low`, `range_high`, `risk_atr`. The owner's complaint is that the trend rules
are late in a range (they sell the bottom, then buy the top). The RANGE EDGE gate
(`InpRangeEdgeGate`) exists and is OFF until the journal shows that edge entries lose.

Next request to paste to the SignalMesh session (after one or two weeks of 1.13.0):

```
For NQ-EA plans from ea_version 1.13.0 with an outcome, per plan kind and per side (BUY / SELL):
wins / closed and win rate by range_pos bucket (<0.2, 0.2-0.4, 0.4-0.6, 0.6-0.8, >0.8),
and by risk_atr bucket (<1.5, 1.5-2.5, >2.5). Also placed vs not placed.
Show n in every cell, mark cells under 100 as too small, find on the first 80% of dates, confirm on the last 20%.
```

## 6. SignalMesh (the platform)

- Repository `sabuj14eu/Sniper-System` (private). Read its `CLAUDE.md` before touching it: it never
  trades, payloads are append-only, **no LLM in the decision path**, and no "run this" command is
  handed over before the live state is witnessed with a read-only block.
- It runs on a Linux box at `/srv/brotherbot` (docker compose, service `app`). The EAs post the
  journal to `https://app.signalmesh.dev/webhooks/brain/signal` and telemetry to
  `/webhooks/<metal|crypto|forex>/telemetry` with the header `X-Brain-Secret`.
- The secret is `BB_BRAIN_WEBHOOK_SECRET` in `/srv/brotherbot/.env`; in MT5 it goes into
  `InpSignalMeshSecret`. **It is read on the box and never pasted in chat.**
- The "SESSION CANDIDATE" message comes from the bot box by a fixed rule, not from an AI. The
  platform has a separate paper-only AI lane (`app/services/ai_analyst.py`, model set by
  `BB_AI_MODEL`). The owner decided to leave both as they are for now.

## 7. Open items (nothing here is started; each needs the owner's word)

| # | Item | His reply that starts it |
|---|---|---|
| 1 | RANGE plan for metal, from the v18 structural brain: sell limit under the range high, buy limit above the range low, stop beyond the edge by ATR, targets mid-range then the other side. Paper / journal first. Do **not** copy its buy-stop / sell-stop (same idea as RADAR, 32%) | "build range plan" |
| 2 | A new EA for GER40, US100, US30, US500, NVDA, OIL (no EA trades them; the Pine twin covers DXY / OIL / US30 / US100 only) | "build index EA" |
| 3 | MH15 PLUS table in the Pine twin | "table only" or "all" |
| 4 | Execution fields UNKNOWN on the SignalMesh signal page: the EA would need a "trade closed" event (fill price, exit price, lots, P/L) and the field names the platform reads | he names the fields or asks |
| 5 | PLAN mode: a plan typed into inputs (zone, SL, TPs, expiry), executed only on a 15-minute rejection | "build plan mode" |
| 6 | The yellow verdict banner cuts long text at both ends ("ANUAL: WAIT ... ATR aw") - display only | bundle with the next metal change |
| 7 | The evidence filters are metal-only by his decision. The confirmed scalp-against-H1 finding covers all three EAs | he asks for forex / crypto |
| 8 | Decide `InpRangeEdgeGate` and the stop width (`InpPlanMinRiskAtr`, now 1.0) from the next SignalMesh table | he sends the table |
| 9 | MetaEditor F7: he reported "no error" up to metal 1.11.0 / forex 1.1.0 / crypto 1.5.0. Later versions are not confirmed | he reports |

## 8. Opening message for the new window

Paste this as the first message:

```
Read HANDOFF.md in sabuj14eu/NRTR_BOSS_LearningPanel.mq5 (default branch
claude/modest-cannon-nmh67z) and follow its rules (section 3). I am short of tokens: answer
briefly, work in few steps, run ./run_tests.sh before you say it works, and when the tests pass
merge to the default branch and attach the changed .mq5 files. Do not start anything from the
open items (section 7) until I name it.
My request now: <write it here>
```
