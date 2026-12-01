#!/usr/bin/env python3
"""Derive the CRYPTO twin from the METAL EA.

NRTR_QML_CryptoScalper.mq5 is NRTR_QML_MetalScalper.mq5 with (1) the asset
detector swapped for a coin-class detector (BTC / ETH / LTC / ALT), (2) a
per-class specialist profile (risk multiplier <= 1, SL-buffer and min-impulse
multipliers >= 1, a spread cap in ATR, radar on/off), (3) the spread cap
expressed as x ATR(M5) because crypto spreads are hundreds of points, and
(4) the macro filter turned into a graded BTC-LEAD filter (alts follow BTC:
a break BTC points against is blocked unless the coin's OWN structure is A+).
Everything else - the engine, the volatility regime, the spike guard, the
one-slot rule, the risk gate, the journal, the panel - is the same text.

The ENGINE block stays byte-identical apart from the detector + its defines,
and `run_tests.sh` proves it. The committed crypto files must equal this
derivation (`--check`), so a change to the metal EA is carried over by
running this script, never by hand-editing the twin.

usage: derive_crypto_ea.py            write the two files
       derive_crypto_ea.py --check    compare against the committed files
"""
import re
import sys

METAL = "NRTR_QML_MetalScalper.mq5"
CRYPTO = "NRTR_QML_CryptoScalper.mq5"
TEST_METAL = "tests/test_ea.cpp"
TEST_CRYPTO = "tests/test_ea_crypto.cpp"


def rep(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        raise SystemExit(f"anchor found {n}x, expected {count}: {old[:80]!r}")
    return text.replace(old, new)


def rep_re(text, pat, new, count=1, flags=0):
    n = len(re.findall(pat, text, flags))
    if n != count:
        raise SystemExit(f"regex found {n}x, expected {count}: {pat[:80]!r}")
    return re.sub(pat, new, text, flags=flags)


HEADER = '''//+------------------------------------------------------------------+
//|                                      NRTR_QML_CryptoScalper.mq5  |
//|    BTC / ETH / LTC / ALTCOIN scalp + pending-order EA  (MT5)      |
//|                                                                  |
//|  The CRYPTO TWIN of NRTR_QML_MetalScalper.mq5: the same engine,  |
//|  the same one-slot rule, the same risk gate, the same journal,   |
//|  derived mechanically by tools/derive_crypto_ea.py. Only the     |
//|  asset side differs:                                             |
//|   * COIN CLASS: BTC, ETH, LTC or ALT (any other coin), detected   |
//|     from the symbol name or forced with InpCoinClass.            |
//|   * SPECIALIST PROFILE per class: risk multiplier (<= 1, never    |
//|     widens), SL-buffer and min-impulse multipliers (>= 1), a     |
//|     spread cap in ATR, radar on/off. Shown on the panel.         |
//|   * SPREAD CAP = x ATR(M5), not points: a BTC spread is hundreds  |
//|     of points, an altcoin's a handful - points mean nothing here. |
//|   * BTC-LEAD FILTER: the alts follow BTC. A radar break that      |
//|     BTC's M15 NRTR points against is blocked. The lead symbol is |
//|     the broker's BTC symbol, found automatically.                 |
//|   * 24/7: crypto never closes, so the session clock only shapes  |
//|     the levels (Asia / London / NY), it never stops the bot.     |
//|     v1.3.4: the WEEKEND IS OPEN (InpWeekendTrading, default   |
//|     on); the Friday stop and the week-open guard default to 0.  |
//|   * v1.4.0 (with metal 1.10.0): R on the plan's recorded risk, |
//|     PROFIT LOCK its own switch, SMART EXIT above the threshold |
//|     only, HAND-MANAGED positions, TP2 default, journal session,|
//|     named-session masks (default ALL: nothing changes).        |
//|   * v1.5.0 (with metal 1.11.0): the MH15 PLUS studies (day     |
//|     forecast, a BTC / ETH / LTC rotation ladder, the pattern   |
//|     studies) are carried over and are OFF by default here      |
//|     (InpStudies): nothing changes until you switch them on.    |
//|   * v1.6.0 (with metal 1.12.0): CANDLE INTEGRITY (a hole in    |
//|     the candles is named; a DATA GAP closes the gate until an  |
//|     hour of candles is back). The MH15 PLUS studies are ON by  |
//|     default now, and telemetry is sent from a REAL account too.|
//|                                                                  |
//|  M15 = CONTEXT ONLY        (EMA200 + NRTR: shades, never gates)  |
//|   M5 = REGIME + STRUCTURE  (NRTR + confirmed HH/HL or LH/LL)     |
//|         -> BULLISH / BEARISH / CHOP-UNKNOWN                      |
//|   M1 = ENTRY TRIGGER       (NRTR realign + CLOSED candle)        |
//|         -> BUY / SELL / WAIT                                     |
//|   RISK ENGINE  -> AUTO LOT  -> MT5                               |
//|                                                                  |
//|  Supported symbols: BTC (BTCUSD / XBTUSD), ETH, LTC and any      |
//|  altcoin quoted in USD / USDT / USDC / BUSD, any broker prefix   |
//|  or suffix. A coin AUTO does not know: set InpCoinClass = ALT.   |
//|  Personal tool. No Telegram, no DLL. Network = the two optional  |
//|  SignalMesh POSTs (journal, telemetry), both off by default.     |
//+------------------------------------------------------------------+
#property copyright   "Personal use - demo trading tool"
#property version     "1.63"
#property description "BTC/ETH/LTC/altcoins: M15 context, M5 regime+structure, M1 trigger, risk engine, auto lot."
#property description "Auto scalp + QML/pullback/NY-trap/radar pending plans, coin-class specialist profile, BTC-lead filter."
#property description "The MT5 Algo Trading button is the on/off switch. Only orders with this EA magic are ever touched."
#property strict
'''

DETECTOR = '''//--- BTC / ETH / LTC / altcoins only. Broker prefixes/suffixes are fine
//    (BTCUSD.m, #ETHUSD, LTCUSDT, SOL/USD). The quote must be a dollar: USD,
//    USDT, USDC or BUSD. forced = NQ_COIN_BTC/ETH/LTC/ALT skips the name test
//    (the user vouches for the symbol with InpCoinClass); NQ_COIN_NONE = detect.
// true when the (upper-case, prefix-stripped) name starts with the ticker and a
// dollar quote or a separator follows, or the base currency IS the ticker
bool NqNameIs(string u, string b, string tk)
{
   if(b == tk)
      return true;
   if(StringFind(u, tk) != 0)
      return false;
   string rest = StringSubstr(u, StringLen(tk));
   if(rest == "" || StringFind(rest, "USD") == 0 || StringFind(rest, "BUSD") == 0)
      return true;
   ushort ch = StringGetCharacter(rest, 0);
   return !(ch >= 'A' && ch <= 'Z');
}

int NqCoinOf(string name, string base, string profitCcy, int forced)
{
   if(forced == NQ_COIN_BTC || forced == NQ_COIN_ETH || forced == NQ_COIN_LTC || forced == NQ_COIN_ALT)
      return forced;
   string u = name;
   StringToUpper(u);
   int len = StringLen(u);
   int p = 0;
   while(p < len)
   {
      ushort ch = StringGetCharacter(u, p);
      if(ch >= 'A' && ch <= 'Z')
         break;
      p++;
   }
   if(p > 0)
      u = StringSubstr(u, p);
   string b = base;
   StringToUpper(b);
   string q = profitCcy;
   StringToUpper(q);
   if(q != "" && q != "USD" && q != "USDT" && q != "USDC" && q != "BUSD")
      return NQ_COIN_NONE;
   if(NqNameIs(u, b, "BTC") || NqNameIs(u, b, "XBT") || StringFind(u, "BITCOIN") == 0)
      return NQ_COIN_BTC;
   if(NqNameIs(u, b, "ETH") || StringFind(u, "ETHEREUM") == 0)
      return NQ_COIN_ETH;
   if(NqNameIs(u, b, "LTC") || StringFind(u, "LITECOIN") == 0)
      return NQ_COIN_LTC;
   // altcoins spelled out by the broker (IC Markets and others name some coins in words)
   string words = "RIPPLE,SOLANA,CARDANO,DOGECOIN,BINANCE,POLKADOT,CHAINLINK,AVALANCHE,POLYGON,STELLAR,TRON,UNISWAP,COSMOS,"
                  "BITCOINCASH,MONERO,ZCASH,HEDERA,ALGORAND,FILECOIN,APTOS,ARBITRUM,OPTIMISM,SHIBA,PEPE,";
   int wa = 0;
   while(wa < StringLen(words))
   {
      int we = StringFind(words, ",", wa);
      if(we < 0)
         break;
      string w = StringSubstr(words, wa, we - wa);
      if(StringFind(u, w) == 0)
         return NQ_COIN_ALT;
      wa = we + 1;
   }
   // altcoins: a known ticker at the start of the name (dollar quote after it) or as the base
   // (LNK = Chainlink at IC Markets; brokers abbreviate some tickers their own way)
   string alts = "XRP,SOL,ADA,DOGE,BNB,DOT,LINK,LNK,AVAX,MATIC,POL,BCH,XLM,TRX,UNI,ATOM,NEAR,ETC,SHIB,PEPE,APT,ARB,OP,SUI,TON,"
                 "FIL,AAVE,ALGO,EOS,XMR,DASH,ZEC,HBAR,ICP,VET,SAND,MANA,AXS,GRT,INJ,SEI,TIA,RNDR,RENDER,FET,KAS,WIF,BONK,"
                 "FLOKI,IMX,STX,MKR,LDO,CRV,RUNE,THETA,XTZ,NEO,QNT,KSM,EGLD,FLOW,MINA,ROSE,GALA,ENJ,CHZ,ONE,ZIL,IOTA,MIOTA,"
                 "DYDX,GMX,PENDLE,JUP,ENA,ONDO,WLD,TAO,ORDI,PYTH,JTO,STRK,BLUR,CFX,KAVA,COMP,SNX,SUSHI,YFI,1INCH,BAT,ZRX,"
                 "ANKR,STORJ,SKL,CELO,QTUM,ICX,ONT,WAVES,DGB,LRC,RVN,HNT,AR,CAKE,LUNA,LUNC,APE,BSV,XEM,NANO,OMG,ZEN,DCR,"
                 "BTT,HOT,SXP,TRB,BAND,OCEAN,NMR,AUDIO,CTSI,MASK,GLM,LPT,AGIX,WOO,JASMY,ASTR,BEAM,NEXO,TWT,OKB,CRO,LEO,KCS";
   int pos = 0;
   int n = StringLen(alts);
   while(pos < n)
   {
      int comma = StringFind(alts, ",", pos);
      if(comma < 0)
         comma = n;
      string tk = StringSubstr(alts, pos, comma - pos);
      if(tk != "" && NqNameIs(u, b, tk))
         return NQ_COIN_ALT;
      pos = comma + 1;
   }
   return NQ_COIN_NONE;
}

'''

PROFILE_FUNCS = '''
//+------------------------------------------------------------------+
//| COIN SPECIALIST PROFILE. The class decides how careful the bot is |
//| with this coin. Multipliers only ever REDUCE risk (<= 1) and only |
//| ever WIDEN buffers (>= 1); the panel shows the profile in force.   |
//+------------------------------------------------------------------+
void NqSetProfile()
{
   g_coinName = "NONE";
   g_profRisk = 1.0;
   g_profBuf = 1.0;
   g_profImp = 1.0;
   g_profSpread = 0.20;
   g_profRadar = true;
   if(g_coin == NQ_COIN_BTC)
   {
      g_coinName = "BTC";          // the lead: deepest book, tightest spread, trends cleanly
      g_profSpread = 0.15;
   }
   if(g_coin == NQ_COIN_ETH)
   {
      g_coinName = "ETH";          // higher beta than BTC: wicks run further past a level
      g_profBuf = 1.25;
      g_profSpread = 0.20;
   }
   if(g_coin == NQ_COIN_LTC)
   {
      g_coinName = "LTC";          // thinner book: wider stops, more impulse asked, less risk
      g_profRisk = 0.75;
      g_profBuf = 1.5;
      g_profImp = 1.25;
      g_profSpread = 0.25;
   }
   if(g_coin == NQ_COIN_ALT)
   {
      g_coinName = "ALT";          // anything else: half risk, widest buffers, no breakout stops
      g_profRisk = 0.5;
      g_profBuf = 1.5;
      g_profImp = 1.25;
      g_profSpread = 0.30;
      g_profRadar = false;
   }
   if(!InpSpecialist)
   {
      g_profRisk = 1.0;            // raw inputs; the ATR spread cap stays (points are meaningless here)
      g_profBuf = 1.0;
      g_profImp = 1.0;
      g_profRadar = true;
   }
}

// the lead symbol: the input when given ("-" = none), else the broker's BTC
// symbol spelled like this one (ETHUSD.m -> BTCUSD.m, #SOLUSDT -> #BTCUSDT);
// none for BTC itself. A symbol the broker does not have = no lead filter.
string NqResolveLead()
{
   if(InpMacroSymbol == "-")
      return "";
   if(InpMacroSymbol != "")
      return InpMacroSymbol;
   if(g_coin == NQ_COIN_BTC || g_coin == NQ_COIN_NONE)
      return "";
   string u = g_sym;
   StringToUpper(u);
   int len = StringLen(u);
   int a = 0;
   while(a < len)
   {
      ushort ch = StringGetCharacter(u, a);
      if(ch >= 'A' && ch <= 'Z')
         break;
      a++;
   }
   int q = StringFind(u, "USD", a);
   if(a >= len || q <= a)
      return "";
   string cand = StringSubstr(g_sym, 0, a) + "BTC" + StringSubstr(g_sym, q);
   if(cand == g_sym || !SymbolSelect(cand, true))
      return "";
   return cand;
}

// radar only: the alts follow BTC, so a break the lead's M15 NRTR points AGAINST
// is blocked (an INVERSE lead, DXY-like, blocks when it points the SAME way).
// NOT a master switch: a coin's OWN A+ structure overrides it - the radar score
// at least InpMacroOverrideScore AND its own M15 context AND its own M5 regime on
// the side of the trade. v1.3: the lead is a voter of weight 2 in the MACRO VOTE
// (with the bond, the USD news, H4 / H1); this is the vote's verdict for a break.
bool NqLeadBlocks(int planDir, int score)
{
   string w = "";
   return NqMacroBlocks(planDir, score, true, w);
}

// the spread cap in points: the input when set, else x ATR(M5) (a BTC spread
// is hundreds of points and an altcoin's a handful - a fixed point cap is
// meaningless across the class, an ATR fraction is the same test for every coin)
int NqMaxSpreadPts()
{
   if(InpMaxSpreadPoints > 0)
      return InpMaxSpreadPoints;
   double frac = (InpMaxSpreadAtr > 0.0) ? InpMaxSpreadAtr : g_profSpread;
   if(!g_ready || g_s1.n < 1 || g_point <= 0.0)
      return 0;
   int k5 = g_s1.map[g_s1.n - 1];
   double atr5 = (k5 >= 0 && k5 < g_s5.n) ? g_s5.atr[k5] : 0.0;
   if(atr5 <= 0.0)
      return 0;
   int pts = (int)MathRound(frac * atr5 / g_point);
   return (pts < 1) ? 1 : pts;
}
'''


PEERS = '''//--- LADDER PEERS BEGIN (asset layer: the three rows of the rotation ladder)
#define NQ_LADDER_ROWS 3
string NqPeerName(int k)
{
   if(k == 0)
      return "BTC";
   if(k == 1)
      return "ETH";
   return "LTC";
}

// AUTO candidates of a row (tried with this chart's prefix / suffix first, then bare)
string NqPeerCsv(int k)
{
   if(k == 0)
      return "BTCUSDT,BTCUSD,XBTUSD,BITCOIN,Bitcoin";
   if(k == 1)
      return "ETHUSDT,ETHUSD,ETHEREUM,Ethereum";
   return "LTCUSDT,LTCUSD,LITECOIN,Litecoin";
}

// this chart's row on the ladder (-1 = not on it: an altcoin is not ranked, so the ladder never gates it)
int NqPeerRow()
{
   return (g_coin >= NQ_COIN_BTC && g_coin <= NQ_COIN_LTC) ? (g_coin - 1) : -1;
}

// crypto trades round the clock: the session factor is always 1
bool NqPeerInSession(int nyMin)
{
   return true;
}

// the coin class is forced with InpCoinClass: nothing to adopt here
void NqPeerAdopt()
{
}
//--- LADDER PEERS END
'''


def derive_ea(m: str) -> str:
    t = m
    # 1. header
    i = t.index("#property strict\n") + len("#property strict\n")
    t = HEADER + t[i:]
    # 2. asset defines
    t = rep_re(t, r"// supported metals\n#define NQ_METAL_NONE\s+0\n#define NQ_METAL_GOLD\s+1\n#define NQ_METAL_SILVER\s+2\n#define NQ_METAL_COPPER\s+3\n",
               "// supported coin classes (the specialist profile follows the class)\n"
               "#define NQ_COIN_NONE 0\n#define NQ_COIN_BTC  1\n#define NQ_COIN_ETH  2\n#define NQ_COIN_LTC  3\n#define NQ_COIN_ALT  4\n")
    # 3. detector (inside the engine block: pure, tested)
    a = t.index("//--- Gold / Silver / Copper only. Broker prefixes/suffixes are fine")
    b = t.index("//--- text helpers")
    t = t[:a] + DETECTOR + t[b:]
    # 4. reason text
    t = rep(t, 'case NQ_R_UNSUPPORTED:     return "GOLD / SILVER / COPPER ONLY";',
            'case NQ_R_UNSUPPORTED:     return "CRYPTO ONLY - BTC / ETH / LTC / ALTCOIN (set InpCoinClass)";')
    # 5. enum for the input
    t = rep(t, "enum ENUM_NQ_CORNER\n{\n   NQ_TOP_LEFT = 0,     // Top left\n   NQ_BOTTOM_LEFT = 2   // Bottom left\n};\n",
            "enum ENUM_NQ_CORNER\n{\n   NQ_TOP_LEFT = 0,     // Top left\n   NQ_BOTTOM_LEFT = 2   // Bottom left\n};\n\n"
            "enum ENUM_NQ_COIN\n{\n"
            "   NQ_COIN_AUTO_SEL = 0,   // AUTO: detect from the symbol name\n"
            "   NQ_COIN_BTC_SEL  = 1,   // BTC specialist\n"
            "   NQ_COIN_ETH_SEL  = 2,   // ETH specialist\n"
            "   NQ_COIN_LTC_SEL  = 3,   // LTC specialist\n"
            "   NQ_COIN_ALT_SEL  = 4    // ALTCOIN specialist (any other coin)\n};\n")
    # 6. inputs
    t = rep_re(t, r"(input int\s+InpHistoryDays\s+= 8;\s+// History used \(days\)\n)",
               r"\1"
               'input group "Coin specialist (BTC / ETH / LTC / ALT - the profile follows the class)"\n'
               "input ENUM_NQ_COIN   InpCoinClass        = NQ_COIN_AUTO_SEL; // Coin class: AUTO detects it; set ALT to trade a coin AUTO does not know\n"
               "input bool           InpSpecialist       = true;        // Apply the class profile (risk x, SL buffers x, min impulse x, radar on/off); false = raw inputs\n"
               "")
    t = rep(t, 'input string         InpMacroSymbol      = "";          // Dollar index witness; empty = AUTO (USDX / DXY / USDOLLAR ...), "-" = off\n',
               'input string         InpMacroSymbol      = "";          // BTC-lead symbol (votes double); empty = AUTO (the broker\'s BTC symbol for ETH/LTC/ALT, none for BTC); "-" = off\n'
               'input bool           InpMacroInverse     = false;       // The lead moves INVERSELY (e.g. DXY): its vote is flipped\n')
    t = rep_re(t, r'input int\s+InpMaxSpreadPoints\s+= 50;\s+// Max spread \(points\)\n',
               'input int            InpMaxSpreadPoints  = 0;           // Max spread (points); 0 = the ATR rule below (crypto spreads are hundreds of points)\n'
               'input double         InpMaxSpreadAtr     = 0.0;         // Max spread as x ATR(M5); 0 = the class profile (BTC 0.15, ETH 0.20, LTC 0.25, ALT 0.30)\n')
    t = rep_re(t, r'(input int\s+InpMagic\s+= )180915;', r"\g<1>180916;")
    t = rep(t, "METAL ANALYSIS page", "CRYPTO ANALYSIS page", count=t.count("METAL ANALYSIS page"))
    t = rep(t, "webhooks/metal/telemetry", "webhooks/crypto/telemetry", count=t.count("webhooks/metal/telemetry"))
    t = rep(t, "METAL ANALYSIS", "CRYPTO ANALYSIS", count=t.count("METAL ANALYSIS"))
    t = rep(t, "/webhooks/crypto/telemetry so the METAL     |", "/webhooks/crypto/telemetry so the CRYPTO    |")
    # 7. globals
    t = rep(t, "int      g_metal;\n",
            "int      g_coin;\n"
            "string   g_coinName;   // BTC / ETH / LTC / ALT\n"
            "double   g_profRisk;   // class profile: risk multiplier (<= 1, never widens)\n"
            "double   g_profBuf;    // SL-buffer multiplier (>= 1)\n"
            "double   g_profImp;    // pullback min-impulse multiplier (>= 1)\n"
            "double   g_profSpread; // spread cap as x ATR(M5)\n"
            "bool     g_profRadar;  // radar (breakout STOP) plans allowed for this class\n")
    t = rep(t, 'string NqJsonI(string key, long val);\n',
            'string NqJsonI(string key, long val);\n'
            'void   NqSetProfile();\nstring NqResolveLead();\nint    NqMaxSpreadPts();\n')
    t = rep(t, "bool   NqMacroBlocks(int dir, int score, bool isRadar, string &why);\n", "bool   NqMacroBlocks(int dir, int score, bool isRadar, string &why);\nbool   NqLeadBlocks(int planDir, int score);\n")
    # 8. OnInit
    t = rep(t, "InpMaxTradesPerDay < 0 || InpMaxSpreadPoints < 0 ||",
            "InpMaxTradesPerDay < 0 || InpMaxSpreadPoints < 0 || InpMaxSpreadAtr < 0.0 ||")
    t = rep(t, "   g_metal = NqMetalOf(g_sym, SymbolInfoString(g_sym, SYMBOL_CURRENCY_BASE),\n"
               "                       SymbolInfoString(g_sym, SYMBOL_CURRENCY_PROFIT));\n   NqReadSpec();\n",
            "   g_coin = NqCoinOf(g_sym, SymbolInfoString(g_sym, SYMBOL_CURRENCY_BASE),\n"
            "                     SymbolInfoString(g_sym, SYMBOL_CURRENCY_PROFIT), (int)InpCoinClass);\n"
            "   NqSetProfile();\n   NqReadSpec();\n")
    t = rep(t, '   g_macroSym = NqResolveWitness(InpMacroSymbol, "USDX,DXY,USDOLLAR,DX,USDIDX,USIDX,DOLLAR,USDINDEX,USDOLLARINDEX", true);\n',
            '   g_macroSym = NqResolveLead();   // the BTC lead takes the macro slot (DXY is not a crypto witness)\n')
    t = rep(t, '   v += NqWitnessVote(d, "DXY", g_macroSym, g_macroDir, -1, 1, why);\n',
            '   v += NqWitnessVote(d, "lead", g_macroSym, g_macroDir, InpMacroInverse ? -1 : 1, 2, why);   // the alts follow BTC: the lead counts double\n')
    t = rep(t, "   g_P.qmlSlBufAtr = InpQmlSlBufAtr;\n", "   g_P.qmlSlBufAtr = InpQmlSlBufAtr * g_profBuf;      // class profile: wider, never tighter\n")
    t = rep(t, "   g_P.pbMinImpulseAtr = InpPbMinImpulseAtr;\n", "   g_P.pbMinImpulseAtr = InpPbMinImpulseAtr * g_profImp;\n")
    t = rep(t, "   g_P.pbSlBufAtr = InpPbSlBufAtr;\n", "   g_P.pbSlBufAtr = InpPbSlBufAtr * g_profBuf;\n")
    # 9. risk money
    t = rep(t, "   g_riskMoney = NqRiskMoney(g_balance, InpRiskPct);\n",
            "   g_riskMoney = NqRiskMoney(g_balance, InpRiskPct * g_profRisk);   // the class never widens risk\n")
    # 10. spread cap
    t = rep(t, "   g_gate = NqRiskGate(InpScalpAuto || InpPendingAuto, g_isDemo, InpAllowRealAccount, tradeAllowed,\n"
               "                       g_spreadPts, InpMaxSpreadPoints, dayTotal,",
            "   int maxSpr = NqMaxSpreadPts();\n"
            "   g_gate = NqRiskGate(InpScalpAuto || InpPendingAuto, g_isDemo, InpAllowRealAccount, tradeAllowed,\n"
            "                       g_spreadPts, maxSpr, dayTotal,")
    # 11. lead symbol
    t = rep(t, "// the dollar-index witness: the M15 NRTR direction of the resolved symbol\n",
            "// the lead witness: the M15 NRTR direction of the lead symbol (BTC for the alts)\n")
    t = rep(t, "      return g_tradeRadar;\n", "      return g_tradeRadar && g_profRadar;   // the class profile can switch breakout stops off\n")
    # 12. journal + telemetry
    t = rep(t, '              NqJsonS("ea_version", NQ_EA_VERSION) + "," + NqJsonS("symbol", g_sym) + "," +\n'
               '              NqJsonS("h4_ctx",',
            '              NqJsonS("ea_version", NQ_EA_VERSION) + "," + NqJsonS("symbol", g_sym) + "," +\n'
            '              NqJsonS("engine", "NQ-CRYPTO") + "," + NqJsonS("coin", g_coinName) + "," +\n'
            '              NqJsonS("h4_ctx",')
    t = rep(t, '   string metal = (g_metal == NQ_METAL_GOLD) ? "GOLD" : ((g_metal == NQ_METAL_SILVER) ? "SILVER" : ((g_metal == NQ_METAL_COPPER) ? "COPPER" : "NONE"));\n', "")
    t = rep(t, 'NqJsonS("source", "NRTR_QML_MetalScalper")', 'NqJsonS("source", "NRTR_QML_CryptoScalper")')
    t = rep(t, 'NqJsonS("symbol", g_sym) + "," + NqJsonS("metal", metal) + "," +',
            'NqJsonS("symbol", g_sym) + "," + NqJsonS("asset_class", "crypto") + "," + NqJsonS("coin", g_coinName) + "," +\n'
            '              NqJsonB("specialist", InpSpecialist) + "," + NqJsonN("prof_risk", g_profRisk, 2) + "," + NqJsonN("prof_buf", g_profBuf, 2) + "," +\n'
            '              NqJsonN("prof_imp", g_profImp, 2) + "," + NqJsonN("prof_spread_atr", (InpMaxSpreadAtr > 0.0) ? InpMaxSpreadAtr : g_profSpread, 2) + "," +\n'
            '              NqJsonB("prof_radar", g_profRadar) + "," + NqJsonS("lead_symbol", g_macroSym) + "," +\n'
            '              NqJsonS("lead_dir", (g_macroDir == 0) ? "" : NqDirText(g_macroDir)) + "," +')
    # 13. verdict / panel texts
    t = rep(t, 'NqSymDot() + "  GOLD / SILVER / COPPER ONLY"', 'NqSymDot() + "  CRYPTO ONLY  (BTC / ETH / LTC / ALT - set InpCoinClass)"', count=2)
    t = rep(t, "   color cMetal = (g_metal == NQ_METAL_SILVER) ? NQ_RGB(200, 206, 214) : ((g_metal == NQ_METAL_COPPER) ? NQ_RGB(205, 127, 50) : NQ_RGB(212, 175, 55));\n",
            "   color cMetal = NQ_RGB(247, 147, 26);          // BTC orange\n"
            "   if(g_coin == NQ_COIN_ETH)\n      cMetal = NQ_RGB(140, 160, 255);\n"
            "   if(g_coin == NQ_COIN_LTC)\n      cMetal = NQ_RGB(190, 198, 210);\n"
            "   if(g_coin == NQ_COIN_ALT)\n      cMetal = NQ_RGB(60, 210, 190);\n")
    t = rep(t, '   string title = "NRTR QML METAL SCALPER";\n'
               '   if(g_metal == NQ_METAL_GOLD)\n      title = "GOLD  -  NRTR QML SCALPER";\n'
               '   if(g_metal == NQ_METAL_SILVER)\n      title = "SILVER  -  NRTR QML SCALPER";\n'
               '   if(g_metal == NQ_METAL_COPPER)\n      title = "COPPER  -  NRTR QML SCALPER";\n',
            '   string title = "NRTR QML CRYPTO SCALPER";\n'
            '   if(g_coin == NQ_COIN_BTC)\n      title = "BTC  -  NRTR QML CRYPTO SCALPER";\n'
            '   if(g_coin == NQ_COIN_ETH)\n      title = "ETH  -  NRTR QML CRYPTO SCALPER";\n'
            '   if(g_coin == NQ_COIN_LTC)\n      title = "LTC  -  NRTR QML CRYPTO SCALPER";\n'
            '   if(g_coin == NQ_COIN_ALT)\n      title = "ALTCOIN  -  NRTR QML CRYPTO SCALPER";\n')
    t = rep(t, '   title = title + "   v" + NQ_EA_VERSION;', '   title = title + "   v" + NQ_EA_VERSION;')
    t = rep(t, "   int rowsTop = 12;\n", "   int rowsTop = 13;\n")
    t = rep(t, '   string volT = "---";\n',
            '   string sprT = (InpMaxSpreadPoints > 0) ? (IntegerToString(InpMaxSpreadPoints) + " pts")\n'
            '                 : (DoubleToString((InpMaxSpreadAtr > 0.0) ? InpMaxSpreadAtr : g_profSpread, 2) + " ATR");\n'
            '   string profT = g_coinName + (InpSpecialist ? "" : " (profile off)") + "   risk x" + DoubleToString(g_profRisk, 2) +\n'
            '                  "   SL buf x" + DoubleToString(g_profBuf, 2) + "   spread <= " + sprT + (g_profRadar ? "" : "   radar off") +\n'
            '                  ((g_macroSym == "") ? "   lead none" : ("   lead " + g_macroSym + ((g_macroDir == 0) ? " (NO DATA - no lead filter)" : (" " + NqDirText(g_macroDir)))));\n'
            '   NqRow("e0", kx, vx, yr, "COIN PROFILE", profT, (g_coin == NQ_COIN_NONE) ? cDim : cMetal, cKey, fs);\n'
            '   yr += rh;\n'
            '   string volT = "---";\n')
    # 14. version + helper functions (after NqReadAccount's spread read block: append before NqEvaluate's doc comment)
    t = rep(t, '#define NQ_EA_VERSION "1.13.0"', '#define NQ_EA_VERSION "1.6.3"')
    # 14b. v1.3.4 - the weekend is OPEN: crypto never closes, so the metal's WEEKEND block must not
    #      apply; the Friday stop and the week-open guard are off unless the operator sets them
    #      (a broker that closes crypto at the weekend). Nothing else of the week logic changes.
    t = rep(t, 'input group "Week edges + rollover (from the AUTO clock: the week opens / closes at 17:00 New York)"\n',
            'input group "Week edges + rollover (crypto trades 24/7: the WEEKEND IS OPEN; Friday / Monday guards are off unless you set them)"\n'
            'input bool           InpWeekendTrading   = true;        // Crypto trades the weekend: no WEEKEND block (false = treat the weekend as closed, as a metal does)\n')
    t = rep(t, 'input int            InpFridayStopMin    = 120;         // No new trade in the last N minutes before the Friday close; resting orders are pulled then\n',
            'input int            InpFridayStopMin    = 0;           // 0 = no Friday stop (24/7). N > 0: no new trade in the last N minutes before the Friday 17:00 NY close; resting orders are pulled then\n')
    t = rep(t, 'input int            InpWeekOpenGuardMin = 60;          // No new trade in the first N minutes after the week opens\n',
            'input int            InpWeekOpenGuardMin = 0;           // 0 = no week-open guard (24/7). N > 0: no new trade in the first N minutes after the Sunday 17:00 NY open\n')
    t = rep(t, '   if(!NqWeekPos(g_dow, mod, roll, sinceOpen, untilClose))\n   {\n      g_weekEdge = true;\n      g_weekText = "WEEKEND (the week opens Sunday 17:00 New York)";\n   }\n   else if(untilClose <= InpFridayStopMin)\n',
            '   if(!NqWeekPos(g_dow, mod, roll, sinceOpen, untilClose))\n   {\n      // v1.3.4: crypto trades the weekend - the metal\'s WEEKEND block applies only when the operator says so\n'
            '      if(!InpWeekendTrading)\n      {\n         g_weekEdge = true;\n         g_weekText = "WEEKEND (InpWeekendTrading = false: treated as closed, as a metal)";\n      }\n'
            '      else\n         g_weekText = "WEEKEND - OPEN (crypto trades 24/7)";\n   }\n   else if(InpFridayStopMin > 0 && untilClose <= InpFridayStopMin)\n')
    t = rep(t, "// account view (this EA's magic, this symbol)\n", "// account view (this EA's magic, this symbol)\n")
    t = rep(t, "\nvoid NqReadAccount()\n{\n", PROFILE_FUNCS + "\nvoid NqReadAccount()\n{\n")
    # 14c. v1.5.0 - the MH15 PLUS studies are carried over (the same text), OFF by default: the ladder's
    #      three rows are BTC / ETH / LTC, an altcoin is not ranked, the session factor is always 1
    a = t.index("//--- LADDER PEERS BEGIN")
    b = t.index("//--- LADDER PEERS END\n") + len("//--- LADDER PEERS END\n")
    t = t[:a] + PEERS + t[b:]
    t = rep(t, "//| MH15 PLUS (v1.11.0): the DAY FORECAST, the ROTATION LADDER and    |", "//| MH15 PLUS (v1.5.0):  the DAY FORECAST, the ROTATION LADDER and    |")
    # 14d. the metal EA names its engine in its own statement; the crypto twin already says NQ-CRYPTO (step 12)
    t = rep(t, '   j = j + "," + NqJsonS("engine", "NQ-METAL");          // which engine made the signal (the twins say NQ-CRYPTO / NQ-FOREX): SignalMesh\'s "engine detail"\n', "")
    # 14e. metal 1.13.0's evidence filters and its off-by-default plan kinds are the METAL EA's (owner's decision):
    #      the crypto twin carries the code and keeps every default it had - nothing changes on a coin chart
    t = rep_re(t, r'input bool           InpTradeQml         = false;       // Trade M5 QML plans[^\n]*\n',
               'input bool           InpTradeQml         = true;        // Trade M5 QML plans\n')
    t = rep_re(t, r'input bool           InpTradeSwingQml    = false;       // [^\n]*\n',
               'input bool           InpTradeSwingQml    = true;        // ... and the M15 swing QML\n')
    t = rep_re(t, r'input bool           InpTradeRadar       = false;       // Trade IMPULSE RADAR plans[^\n]*\n',
               'input bool           InpTradeRadar       = true;        // Trade IMPULSE RADAR plans (STOP orders beyond the nearest level)\n')
    t = rep_re(t, r'input bool           InpScalpNotAgainstH1 = true;       // ', 'input bool           InpScalpNotAgainstH1 = false;      // OFF on crypto (metal 1.13.0 evidence filter). ')
    t = rep_re(t, r'input bool           InpPbNeedH1         = true;        // ', 'input bool           InpPbNeedH1         = false;       // OFF on crypto. ')
    t = rep_re(t, r'input bool           InpSwingPbNeedH4    = true;        // ', 'input bool           InpSwingPbNeedH4    = false;       // OFF on crypto. ')
    # 15. renames
    t = t.replace("g_metal", "g_coin").replace("NQ_METAL_NONE", "NQ_COIN_NONE")
    # 16. comment wording
    t = rep(t, "the metal's intended break", "the coin's intended break", count=t.count("the metal's intended break"))
    # the SignalMesh asset-name block is shared text and names every asset, the metals included: it is not a leftover
    a0, b0 = t.index("//--- SIGNALMESH ASSET NAME BEGIN"), t.index("//--- SIGNALMESH ASSET NAME END")
    rest = t[:a0] + t[b0:]
    for bad in ("NQ_METAL", "NqMetalOf", "GOLD / SILVER", 'InpMacroSymbol == ""', "XAUUSD", "XAGUSD", "XCUUSD", "COPPER"):
        if bad in rest:
            raise SystemExit(f"leftover metal token in the crypto EA: {bad}")
    return t


def derive_test(s: str) -> str:
    t = s
    t = rep(t, "// Whole-EA tests: the complete NRTR_QML_MetalScalper.mq5 (translated\n",
            "// GENERATED by tools/derive_crypto_ea.py from tests/test_ea.cpp - do not edit.\n"
            "// Whole-EA tests: the complete NRTR_QML_CryptoScalper.mq5 (translated\n")
    t = rep(t, '#include "ea_full.inc"', '#include "ea_full_crypto.inc"')
    t = t.replace("XAUUSD", "BTCUSD").replace('"XAU"', '"BTC"').replace("NQ_METAL_GOLD", "NQ_COIN_BTC").replace("g_metal", "g_coin")
    # a BTC-sized synthetic market: ~0.05% per M1 bar like the real coin, so spreads and offsets are in proportion
    t = rep(t, "Market gold = makeMarket(7, 4150.0, 0.01, 0.35, (int)DAYS);", "Market gold = makeMarket(7, 61500.0, 0.01, 30.0, (int)DAYS);")
    # the metal-only sections (copper, the gold / silver / copper ladder on a simulated broker) are not derived
    t, cut = re.subn(r"\n   // METAL-ONLY BEGIN.*?// METAL-ONLY END\n", "\n", t, flags=re.S)
    if cut < 1:
        raise SystemExit("no METAL-ONLY section found in the metal test")
    t = rep(t, 'find("GOLD / SILVER / COPPER ONLY")', 'find("CRYPTO ONLY")')
    t = rep(t, '"\\"metal\\":\\"GOLD\\""', '"\\"coin\\":\\"BTC\\""')
    t = rep(t, '"\\"source\\":\\"NRTR_QML_MetalScalper\\""', '"\\"source\\":\\"NRTR_QML_CryptoScalper\\""')
    t = rep(t, '"\\"ea_version\\":\\"1.13.0\\""', '"\\"ea_version\\":\\"1.6.3\\"", "\\"prof_risk\\":1.00", "\\"prof_spread_atr\\":0.15", "\\"lead_symbol\\":\\"\\""')
    t = rep(t, 'CHECK(rows == 12, "12 engine rows (H4 / H1, MACRO VOTE, NEWS, WEEK / SMART, VOL REGIME + the 7 engine rows)");', 'CHECK(rows == 13, "13 engine rows (H4 / H1, MACRO VOTE, NEWS, WEEK / SMART, COIN PROFILE, VOL REGIME + the 7 engine rows)");')
    t = rep(t, "   SIM.tickValue = tickValue;\n", "   SIM.tickValue = tickValue;\n   SIM.contract = 1.0;   // crypto CFD: one coin per lot\n")
    # price offsets of the hand-made broker items, scaled from a $4,150 metal to a $61,500 coin
    # a crypto CFD: 1 lot = 1 coin, so a 0.01 tick is worth 0.01 (not 1.0 as on a 100 oz gold lot)
    t = t.replace('"BTC", 2, 0.01, 1.0)', '"BTC", 2, 0.01, 0.01)')
    t = rep(t, "NqLossAt(r.volume, slDist, 0.01, 1.0)", "NqLossAt(r.volume, slDist, 0.01, 0.01)")
    t = rep(t, "NqLossAt(r.volume, p.risk, 0.01, 1.0)", "NqLossAt(r.volume, p.risk, 0.01, 0.01)")
    # the spread guard is an ATR fraction here: $200 on a ~$70 ATR(M5) is far over the 0.15 cap
    t = rep(t, "      SIM.spreadPts = 500;\n", "      SIM.spreadPts = 20000;\n")
    t = rep(t, '"spread 500 > 50: no entries"', '"spread 20000 pts = $200, over 0.15 x ATR(M5): no entries"')
    t = rep(t, "mo.price = SIM.bid - 50;", "mo.price = SIM.bid - 5000;")
    t = rep(t, "ps.sl = SIM.bid - 5; ps.tp = SIM.bid + 5;", "ps.sl = SIM.bid - 500; ps.tp = SIM.bid + 500;")
    t = rep(t, "so.price = SIM.bid + 0.10; so.sl = SIM.bid + 6; so.tp = SIM.bid - 4;", "so.price = SIM.bid + 10.0; so.sl = SIM.bid + 600; so.tp = SIM.bid - 400;")
    # the v1.9 M sections plant a limit $2 away and a $1 stop: on a $61,500 coin the bar itself fills / stops them first
    t = rep(t, "so.price = SIM.bid - 2.0; so.sl = SIM.bid - 3.0; so.tp = SIM.bid - 1.0;", "so.price = SIM.bid - 2000.0; so.sl = SIM.bid - 3000.0; so.tp = SIM.bid - 1000.0;", 2)
    t = rep(t, "p.open = nb.close - 0.5; p.sl = p.open - 1.0; p.tp = p.open + 3.0;", "p.open = nb.close - 50.0; p.sl = p.open - 100.0; p.tp = p.open + 300.0;")
    t = rep(t, "l.open = nb.close - 0.5; l.sl = l.open + 1.0; l.tp = l.open - 3.0;", "l.open = nb.close - 50.0; l.sl = l.open + 100.0; l.tp = l.open - 300.0;")
    t = rep(t, "Market silver = makeMarket(5, 60.9, 0.001, 0.006, (int)DAYS);", "Market silver = makeMarket(5, 112.9, 0.001, 0.05, (int)DAYS);")
    t = rep(t, "Market silverM9 = makeMarket(5, 60.9, 0.001, 0.006, (int)DAYS);", "Market silverM9 = makeMarket(5, 112.9, 0.001, 0.05, (int)DAYS);")
    t = t.replace("XAGUSD", "LTCUSD").replace('"XAG"', '"LTC"')
    t = t.replace("silver", "ltc").replace("gold,", "btc,").replace("Market gold", "Market btc").replace("(gold)", "(btc)")
    t = rep(t, "A10 ltc spec (3 digits, tick value 5)", "A10 LTC spec (3 digits, tick value 5)")
    # v1.3.4: the week's edges on crypto defaults - the weekend is OPEN, no Friday stop, no week-open guard
    t = rep(t, 'CHECK(g_weekEdge && g_weekFriday && g_weekText.find("FRIDAY STOP") == 0 && (NqMetalGateBits() & NQ_K_WEEK_EDGE) != 0, "Friday 22:30 = 90 min before the close: FRIDAY STOP");',
            'CHECK(!g_weekEdge && !g_weekFriday && g_weekText == "" && (NqMetalGateBits() & NQ_K_WEEK_EDGE) == 0, "Friday 22:30: OPEN (InpFridayStopMin = 0 on crypto: no Friday stop, nothing pulled)");')
    t = rep(t, 'CHECK(g_weekEdge && !g_weekFriday && g_weekText.find("FIRST 60 MIN") == 0, "Monday 00:30: the first hour of the week");',
            'CHECK(!g_weekEdge && !g_weekFriday && g_weekText == "", "Monday 00:30: OPEN (InpWeekOpenGuardMin = 0 on crypto)");')
    t = rep(t, 'CHECK(g_weekEdge && g_weekText.find("WEEKEND") == 0, "Saturday 01:00: weekend");',
            'CHECK(!g_weekEdge && !g_weekFriday && g_weekText == "WEEKEND - OPEN (crypto trades 24/7)" && (NqMetalGateBits() & NQ_K_WEEK_EDGE) == 0, "Saturday 01:00: WEEKEND - OPEN, no WEEK EDGE bit (v1.3.4)");')
    # crypto-only checks before the summary
    t = rep(t, '   std::printf("\\nEA TESTS: %d checks passed, %d failed\\n", g_pass, g_fail);\n', CRYPTO_CHECKS +
            '   std::printf("\\nCRYPTO EA TESTS: %d checks passed, %d failed\\n", g_pass, g_fail);\n')
    for bad in ('load(btc, "XAU', "GOLD / SILVER", "NQ_METAL", "ea_full.inc", "XCUUSD", "COPPER"):
        if bad in t:
            raise SystemExit(f"leftover metal token in the crypto test: {bad}")
    return t


CRYPTO_CHECKS = r'''
   begin("C1 coin detector: BTC / ETH / LTC / ALT by name or base, dollar quote only, InpCoinClass forces");
   {
      CHECK(NqCoinOf("BTCUSD", "BTC", "USD", 0) == NQ_COIN_BTC && NqCoinOf("#BTCUSD.m", "", "USD", 0) == NQ_COIN_BTC &&
            NqCoinOf("XBTUSD", "XBT", "USD", 0) == NQ_COIN_BTC && NqCoinOf("BITCOIN", "", "", 0) == NQ_COIN_BTC &&
            NqCoinOf("btcusdt", "", "USDT", 0) == NQ_COIN_BTC, "BTC spellings");
      CHECK(NqCoinOf("ETHUSD", "ETH", "USD", 0) == NQ_COIN_ETH && NqCoinOf("ETH/USD", "", "", 0) == NQ_COIN_ETH &&
            NqCoinOf("LTCUSDT", "LTC", "USDT", 0) == NQ_COIN_LTC && NqCoinOf("LITECOIN", "", "", 0) == NQ_COIN_LTC, "ETH / LTC spellings");
      CHECK(NqCoinOf("SOLUSD", "SOL", "USD", 0) == NQ_COIN_ALT && NqCoinOf("DOGEUSDT", "", "USDT", 0) == NQ_COIN_ALT &&
            NqCoinOf("#XRPUSD.c", "", "USD", 0) == NQ_COIN_ALT && NqCoinOf("ADAUSD", "ADA", "USD", 0) == NQ_COIN_ALT, "altcoins by ticker");
      CHECK(NqCoinOf("LNKUSD", "LNK", "USD", 0) == NQ_COIN_ALT && NqCoinOf("LINKUSD", "LINK", "USD", 0) == NQ_COIN_ALT &&
            NqCoinOf("BNBUSD", "BNB", "USD", 0) == NQ_COIN_ALT && NqCoinOf("CHAINLINK", "", "", 0) == NQ_COIN_ALT &&
            NqCoinOf("Cardano", "", "USD", 0) == NQ_COIN_ALT && NqCoinOf("BinanceCoin", "", "", 0) == NQ_COIN_ALT &&
            NqCoinOf("Solana.m", "", "USD", 0) == NQ_COIN_ALT, "broker spellings: LNK, spelled-out names (Chainlink / Cardano / Binance / Solana)");
      CHECK(NqCoinOf("EURUSD", "EUR", "USD", 0) == NQ_COIN_NONE && NqCoinOf("XAUUSD", "XAU", "USD", 0) == NQ_COIN_NONE &&
            NqCoinOf("ETHEUR", "ETH", "EUR", 0) == NQ_COIN_NONE && NqCoinOf("ETHW", "", "", 0) == NQ_COIN_NONE &&
            NqCoinOf("AUDUSD", "AUD", "USD", 0) == NQ_COIN_NONE && NqCoinOf("FOOUSD", "FOO", "USD", 0) == NQ_COIN_NONE,
            "forex, metals, a non-dollar quote and an unknown coin are refused");
      CHECK(NqCoinOf("FOOUSD", "FOO", "USD", NQ_COIN_ALT) == NQ_COIN_ALT && NqCoinOf("ETHUSD", "ETH", "USD", NQ_COIN_LTC) == NQ_COIN_LTC &&
            NqCoinOf("EURUSD", "EUR", "USD", NQ_COIN_BTC) == NQ_COIN_BTC, "InpCoinClass forces the class (the user vouches)");
   }
   end("C1");

   begin("C2 specialist profile: the class only reduces risk and widens buffers; the panel shows it");
   {
      load(btc, "BTCUSD", "BTC", 2, 0.01, 1.0);
      startAt(START);
      run(START + 1, START + 3);
      CHECK(g_coinName == "BTC" && near(g_profRisk, 1.0) && near(g_profBuf, 1.0) && g_profRadar && near(g_profSpread, 0.15), "BTC profile");
      CHECK(near(g_riskMoney, NqRiskMoney(SIM.balance, InpRiskPct)) && near(g_P.qmlSlBufAtr, InpQmlSlBufAtr), "BTC: raw risk and buffers");
      CHECK(lbl("v_e0").find("BTC") == 0 && lbl("v_e0").find("risk x1.00") != std::string::npos && lbl("v_e0").find("spread <= 0.15 ATR") != std::string::npos,
            "COIN PROFILE row on the panel");
      OnDeinit(0);

      Market eth = makeMarket(11, 2450.0, 0.01, 1.2, (int)DAYS);
      load(eth, "ETHUSD.m", "ETH", 2, 0.01, 0.01);
      startAt(START);
      run(START + 1, START + 3);
      CHECK(g_coinName == "ETH" && near(g_profBuf, 1.25) && near(g_P.qmlSlBufAtr, InpQmlSlBufAtr * 1.25) &&
            near(g_P.pbSlBufAtr, InpPbSlBufAtr * 1.25) && near(g_profRisk, 1.0), "ETH: buffers x1.25, full risk");
      OnDeinit(0);

      Market sol = makeMarket(13, 148.0, 0.001, 0.07, (int)DAYS);
      load(sol, "SOLUSD", "SOL", 3, 0.001, 0.001);
      startAt(START);
      run(START + 1, START + 3);
      CHECK(g_coinName == "ALT" && near(g_profRisk, 0.5) && near(g_riskMoney, NqRiskMoney(SIM.balance, InpRiskPct) * 0.5), "ALT: half the risk money");
      CHECK(near(g_P.qmlSlBufAtr, InpQmlSlBufAtr * 1.5) && near(g_P.pbMinImpulseAtr, InpPbMinImpulseAtr * 1.25) && !g_profRadar,
            "ALT: buffers x1.5, impulse x1.25, radar plans off");
      NqPlan rp;
      rp.kind = NQ_PLAN_RADAR;
      rp.dir = 1;
      CHECK(!NqKindEnabled(rp), "ALT: a radar plan is not tradable");
      CHECK(lbl("v_e0").find("ALT") == 0 && lbl("v_e0").find("radar off") != std::string::npos, "panel says radar off for an altcoin");
      OnDeinit(0);
      load(btc, "BTCUSD", "BTC", 2, 0.01, 1.0);   // leave the shared market loaded for the next sections
   }
   end("C2");

   begin("C3 spread cap in ATR: a BTC spread of hundreds of points passes, one point over the cap blocks");
   {
      load(btc, "BTCUSD", "BTC", 2, 0.01, 1.0);
      SIM.spreadPts = 600;   // $6 on a $61,500 coin
      startAt(START);
      run(START + 1, START + 30);
      int cap = NqMaxSpreadPts();
      int k5 = g_s1.map[g_s1.n - 1];
      double atr5 = g_s5.atr[k5];
      CHECK(cap > 0 && near((double)cap, std::round(0.15 * atr5 / 0.01)), "the cap is 0.15 x ATR(M5) in points");
      CHECK(cap > 600 && (g_gate & NQ_K_SPREAD) == 0, "600 points is inside the cap: no spread block");
      SIM.spreadPts = cap + 1;
      stepTo(START + 31);
      CHECK((g_gate & NQ_K_SPREAD) != 0, "one point over the cap: SPREAD TOO WIDE");
      SIM.spreadPts = 20;
      OnDeinit(0);
   }
   end("C3");

   begin("C4 BTC-lead filter: the lead symbol is found from the symbol spelling; an alt break BTC points against is blocked");
   {
      Market eth = makeMarket(11, 2450.0, 0.01, 1.2, (int)DAYS);
      load(eth, "#ETHUSD.m", "ETH", 2, 0.01, 0.01);
      startAt(START);
      CHECK(g_macroSym == "", "no BTC symbol at the broker: no lead filter, nothing invented");
      OnDeinit(0);

      load(eth, "#ETHUSD.m", "ETH", 2, 0.01, 0.01);
      SIM.macro15 = toRates(btc.m15);
      SIM.macroSym = "#BTCUSD.m";   // the broker serves exactly this second symbol (the bond lookup must not find it)
      startAt(START);
      run(START + 1, START + 16);
      CHECK(g_macroSym == "#BTCUSD.m", "lead = this symbol's spelling with BTC in place of ETH");
      CHECK(g_macroDir != 0, "the lead's M15 NRTR direction is read");
      int saved = g_macroDir;
      g_macroDir = -1;
      CHECK(NqLeadBlocks(1, 0) && !NqLeadBlocks(-1, 0), "lead BEARISH: a weak UP break is blocked, a DOWN break is not");
      g_macroDir = 1;
      CHECK(!NqLeadBlocks(1, 0) && NqLeadBlocks(-1, 0), "lead BULLISH: a weak DOWN break is blocked, an UP break is not");
      g_macroDir = 0;
      CHECK(!NqLeadBlocks(1, 0) && !NqLeadBlocks(-1, 0), "no lead reading: nothing is blocked");
      g_macroDir = saved;
      CHECK(lbl("v_e0").find("lead #BTCUSD.m") != std::string::npos && lbl("v_e0").find("NO DATA") == std::string::npos, "panel names the lead and its reading");
      OnDeinit(0);
      SIM.macro15.clear();

      // a lead symbol typed by hand that the broker cannot serve: kept by name, shown as NO DATA, blocks nothing
      load(eth, "#ETHUSD.m", "ETH", 2, 0.01, 0.01);
      SIM.macro15 = toRates(btc.m15);
      SIM.macroSym = "#BTCUSD.m";
      startAt(START);
      run(START + 1, START + 16);
      g_macroSym = "BTC";
      NqReadWitnesses();
      OnTimer();
      CHECK(g_macroDir == 0 && lbl("v_e0").find("lead BTC (NO DATA - no lead filter)") != std::string::npos && !NqLeadBlocks(1, 0),
            "a lead the broker has no data for is shown as NO DATA on the COIN PROFILE row and blocks nothing");
      SIM.macroSym = "";
      OnDeinit(0);
      SIM.macro15.clear();

      load(btc, "BTCUSD", "BTC", 2, 0.01, 1.0);
      SIM.macro15 = toRates(btc.m15);
      SIM.macroSym = "BTCUSD";
      startAt(START);
      CHECK(g_macroSym == "", "BTC itself has no lead");
      OnDeinit(0);
      SIM.macro15.clear();
   }
   end("C4");

   begin("C5 journal: every event carries engine NQ-CRYPTO and the coin; the platform keys are unchanged");
   {
      load(btc, "BTCUSD", "BTC", 2, 0.01, 1.0);
      startAt(START);
      run(START + 1, END);
      auto it = SIM.files.find("NQ_events_BTCUSD.jsonl");
      bool have = it != SIM.files.end() && !it->second.empty();
      int missing = 0, lines = 0;
      if(have)
      {
         std::string s = it->second;
         size_t p = 0;
         while(p < s.size())
         {
            size_t e = s.find('\n', p);
            if(e == std::string::npos) e = s.size();
            std::string l = s.substr(p, e - p);
            if(!l.empty())
            {
               lines++;
               for(const char *k : {"\"engine\":\"NQ-CRYPTO\"", "\"coin\":\"BTC\"", "\"asset\":\"BTC\"", "\"system\":\"NQ-EA\"", "\"symbol\":\"BTCUSD\"", "\"signal_id\":\"NQ:BTCUSD:"})
                  if(l.find(k) == std::string::npos) missing++;
            }
            p = e + 1;
         }
      }
      CHECK(have && lines > 0 && missing == 0, "engine + coin on every journal line, platform keys intact");
      OnDeinit(0);
   }
   end("C5");

   begin("C6 lead override: the coin's own A+ structure (score, M15 context, M5 regime) beats a lead against; a weak one does not");
   {
      Market eth = makeMarket(11, 2450.0, 0.01, 1.2, (int)DAYS);
      load(eth, "#ETHUSD.m", "ETH", 2, 0.01, 0.01);
      SIM.macro15 = toRates(btc.m15);
      SIM.macroSym = "#BTCUSD.m";
      startAt(START);
      run(START + 1, START + 16);
      size_t i15 = (size_t)g_s15.n - 1, i5 = (size_t)g_s5.n - 1;
      int c15 = g_s15.ctx[i15], r5 = g_s5.regime[i5], md = g_macroDir;
      g_macroDir = -1; g_s15.ctx[i15] = 1; g_s5.regime[i5] = NQ_REG_BULL;
      CHECK(NqLeadBlocks(1, 8) && !NqLeadBlocks(1, 9) && !NqLeadBlocks(1, 10), "lead BEARISH: score 8 blocked, 9+ with M15 and M5 agreeing allowed");
      g_s15.ctx[i15] = -1;
      CHECK(NqLeadBlocks(1, 10), "own M15 context against the trade: no override however high the score");
      g_s15.ctx[i15] = 1; g_s5.regime[i5] = NQ_REG_CHOP;
      CHECK(NqLeadBlocks(1, 10), "own M5 regime not on side: no override");
      g_s5.regime[i5] = NQ_REG_BULL; g_macroDir = 1;
      CHECK(!NqLeadBlocks(1, 0), "lead agrees: nothing to override");
      g_macroDir = md; g_s15.ctx[i15] = c15; g_s5.regime[i5] = r5;
      OnDeinit(0);
      SIM.macro15.clear();
   }
   end("C6");

   begin("C7 the weekend is OPEN (v1.3.4): on a Saturday clock with the clock guards ON nothing week-related gates, the WEEK row says so, the rollover window still does");
   {
      load(btc, "BTCUSD", "BTC", 2, 0.01, 0.01);
      startAt(START);
      relax();
      g_clockGuards = true;
      datetime fri = T0 + 3 * 86400;   // T0 is Tuesday 2026-09-01: Friday the 4th
      NqSessionScan(fri + 86400 + 15 * 3600);   // Saturday 15:00 server
      CHECK(!g_weekEdge && (NqMetalGateBits() & (NQ_K_WEEK_EDGE | NQ_K_ROLLOVER)) == 0 && g_weekText == "WEEKEND - OPEN (crypto trades 24/7)", "Saturday 15:00: no WEEK EDGE, no ROLLOVER - open for business");
      NqSessionScan(fri + 2 * 86400 + 23 * 3600 + 55 * 60);   // Sunday 23:55 server = 5 min before the 00:00 server rollover (17:00 NY on this clock)
      CHECK(g_rollover && (NqMetalGateBits() & NQ_K_ROLLOVER) != 0 && !g_weekEdge, "Sunday 23:55: the rollover window still gates (the swap), the weekend itself does not");
      SIM.now = fri + 86400 + 15 * 3600;
      NqSessionScan(SIM.now);
      NqDrawPanel();
      std::string wk = lbl("v_e0h");
      std::printf("    WEEK / SMART row: [%s]\n", wk.c_str());
      CHECK(wk.find("WEEKEND - OPEN") != std::string::npos && wk.find("FRIDAY STOP") == std::string::npos, "the WEEK / SMART row reads WEEKEND - OPEN");
      g_clockGuards = false;
      OnDeinit(0);
   }
   end("C7");

   begin("C8 MH15 PLUS on crypto (ON by default since 1.6.0): the ladder is BTC / ETH / LTC, an altcoin is never on it, the candle check is there");
   {
      load(btc, "BTCUSD", "BTC", 2, 0.01, 0.01);
      startAt(START);
      run(START + 1, START + 20);
      std::string why;
      CHECK(g_studies && NqPeerName(0) == "BTC" && NqPeerName(1) == "ETH" && NqPeerName(2) == "LTC" && NqPeerRow() == 0 && g_ldSym[0] == "BTCUSD",
            "on by default: the rows are BTC / ETH / LTC and this chart is row 1");
      CHECK(lbl("tF") != "<missing>" && lbl("fl0_0") == "BTC" && lbl("v_f1").find("UNKNOWN - no daily bars (no gate)") == 0 && g_st.ok &&
            !NqStudiesBlock(1, SIM.bid, SIM.bid + 1.0, why), "the table is on the chart; this simulated broker serves no daily bars = UNKNOWN, no gate");
      CHECK(NqTelemetryJson().find("\"mh15\":{\"on\":true") != std::string::npos && NqTelemetryJson().find("\"candles\":{\"guard\":true,\"blocking\":false") != std::string::npos,
            "telemetry carries the studies and the candle check");
      CHECK(g_gapGuard && lbl("v_fg").find("M1 OK / M5 OK / M15 OK") == 0 && (g_gate & NQ_K_DATA_GAP) == 0, "CANDLES row: every timeframe valid on an unbroken feed");
      CHECK(NqPeerInSession(100) && NqPeerInSession(1100), "crypto trades round the clock: the session factor is always 1");
      OnDeinit(0);
      Market sol = makeMarket(13, 148.0, 0.001, 0.07, (int)DAYS);
      load(sol, "SOLUSD", "SOL", 3, 0.001, 0.001);
      startAt(START);
      CHECK(g_coinName == "ALT" && NqPeerRow() == -1, "an altcoin is not on the ladder: the ladder can never gate it");
      OnDeinit(0);
      load(btc, "BTCUSD", "BTC", 2, 0.01, 0.01);
   }
   end("C8");
'''


def engine_core(text: str, metal: bool) -> str:
    a, b = text.index("//=== NB_ENGINE_BEGIN ==="), text.index("//=== NB_ENGINE_END ===")
    core = text[a:b]
    if metal:
        core = re.sub(r"// supported metals\n(#define NQ_METAL_\w+\s+\d\n)+", "", core)
        i, j = core.index("//--- Gold / Silver / Copper only."), core.index("//--- text helpers")
    else:
        core = re.sub(r"// supported coin classes[^\n]*\n(#define NQ_COIN_\w+\s+\d\n)+", "", core)
        i, j = core.index("//--- BTC / ETH / LTC / altcoins only."), core.index("//--- text helpers")
    core = core[:i] + core[j:]
    # the one engine string that names the asset class
    return re.sub(r'case NQ_R_UNSUPPORTED:\s+return "[^"]*";', 'case NQ_R_UNSUPPORTED: return "<asset>";', core)


def studies_core(text: str) -> str:
    a, b = text.index("//=== NB_STUDIES_BEGIN ==="), text.index("//=== NB_STUDIES_END ===")
    return text[a:b]


def main() -> int:
    metal = open(METAL, encoding="ascii").read()
    test = open(TEST_METAL, encoding="ascii").read()
    ea = derive_ea(metal)
    tst = derive_test(test)
    ea.encode("ascii")
    tst.encode("ascii")
    if engine_core(metal, True) != engine_core(ea, False):
        raise SystemExit("ENGINE DRIFT: the crypto engine block differs beyond the asset detector")
    if studies_core(metal) != studies_core(ea):
        raise SystemExit("STUDIES DRIFT: the crypto studies block differs from the metal one")
    if "--check" in sys.argv:
        ok = True
        for path, want in ((CRYPTO, ea), (TEST_CRYPTO, tst)):
            try:
                have = open(path, encoding="ascii").read()
            except OSError:
                have = None
            if have != want:
                ok = False
                print(f"DRIFT: {path} is not the derivation of its metal twin - run tools/derive_crypto_ea.py")
        print("crypto twin: derived files match, engine block identical apart from the asset detector" if ok else "crypto twin: DRIFT")
        return 0 if ok else 1
    open(CRYPTO, "w", encoding="ascii").write(ea)
    open(TEST_CRYPTO, "w", encoding="ascii").write(tst)
    print(f"wrote {CRYPTO} ({ea.count(chr(10))} lines) and {TEST_CRYPTO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
