# 🔺 TRIPOD 2.0 규칙(before60.com 앱 공개 규칙) 판정 → tp.json  (2026-12-24 추가, 비교용 — 최종 판정에는 안 씀)
# 앱 공개 수치와 대조: Max 최대 낙폭 -47.2%(일치) · 거품 경보 1998.12~2003.09(일치) · 판정 변경 연 3.5번(일치)
import csv, io, subprocess, time, datetime as dt

def fred(s):
    for extra in ([], ['--http1.1'], ['-A', 'curl/8.5.0']):
        r = subprocess.run(['curl', '-sSL', '-m', '40', *extra, f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}'], capture_output=True, text=True)
        o = {}
        for x in csv.reader(io.StringIO(r.stdout)):
            try: o[x[0]] = float(x[1])
            except Exception: pass
        if len(o) > 5000: return o
    raise RuntimeError('FRED ' + s)

def ffill(m, D):
    ks, j, v, o = sorted(m), 0, None, []
    for d in D:
        while j < len(ks) and ks[j] <= d: v = m[ks[j]]; j += 1
        o.append(v)
    return o

def sma(a, k):
    o, s = [None] * len(a), 0.0
    for i, x in enumerate(a):
        s += x
        if i >= k: s -= a[i - k]
        if i >= k - 1: o[i] = s / k
    return o

def signals(D, N, vix, y10, y2, y3, baa):
    m200, m250, m4 = sma(N, 200), sma(N, 250), sma(N, 1008)
    a, b, lat, brk, re = 1, 1, 0, 0, 0
    bl = il = sl = -10 ** 9
    out, inf = [], None
    for i in range(len(D)):
        dd = N[i] / max(N[max(0, i - 251):i + 1]) - 1
        if m200[i]: a = 1 if N[i] > m200[i] * 1.01 else 0 if N[i] < m200[i] * 0.97 else a
        if m250[i]: b = 1 if N[i] > m250[i] * 1.01 else 0 if N[i] < m250[i] * 0.97 else b
        lat = 1 if dd <= -0.15 else 0 if dd >= -0.08 else lat
        if dd <= -0.25: brk = 1
        elif brk and m250[i] and N[i] > m250[i] * 1.01 and dd >= -0.08: brk = 0
        if m4[i] and N[i] >= 2 * m4[i]: bl = i
        if y10[i] is not None and y2[i] is not None and y10[i] < y2[i]: il = i
        g = y3[i] - y3[i - 252] if i >= 252 and y3[i] is not None and y3[i - 252] is not None else None
        if g is not None and g >= 1 - 1e-9: sl = i
        bub, inv, sur = i - bl < 756, i - il < 504, i - sl < 252
        al = bub or inv or sur or brk
        v = [x for x in vix[max(0, i - 9):i + 1] if x]; v10 = sum(v) / len(v) if v else 0
        f = lambda up: ((1.5 if v10 >= 28 or lat else 3) if up else ((0 if v10 >= 18 else 1.5) if al else (2.25 if v10 >= 18 else 3)))
        L = max(x for x in (3, 2.25, 1.5, 0) if x <= (f(a) + f(b)) / 2 + 1e-9)
        if bub: L = min(L, 2.25)
        v20 = [x for x in vix[max(0, i - 19):i + 1] if x]
        if v20:
            mx, low = max(v20), N[i] < min(N[max(0, i - 60):i] or [0])
            if re:
                if low or L >= 1.5: re = 0
            elif L == 0 and not low and mx >= 35 and vix[i] < mx * 0.8 and not bub and baa[i] is not None and baa[i] - y10[i] < 4: re = 1
            if re and L == 0: L = 1.5
        out.append(L)
        if i == len(D) - 1:
            inf = dict(ndx=round(N[i], 2), m200=round(m200[i], 2), m250=round(m250[i], 2), m4=round(m4[i], 2), a=a, b=b, v10=round(v10, 2), v=[round(x, 2) for x in v], dd=round(dd, 4), lat=lat,
                       bub=int(bub), inv=int(inv), sur=int(sur), brk=int(brk), re=re, g3=round(g, 2), s102=round(y10[i] - y2[i], 2), sp=round(baa[i] - y10[i], 2))
    return out, inf

def day(t): return (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t - 5 * 3600)).strftime('%Y-%m-%d')

def build(get, now=None):
    now = now or int(time.time())
    def yh(s, adj=False):
        R = get(f'/v8/finance/chart/{urllib_q(s)}?period1=0&period2={now}&interval=1d')['chart']['result'][0]
        c = R['indicators']['quote'][0]['close']
        if adj: c = (R['indicators'].get('adjclose') or [{}])[0].get('adjclose') or c
        return {day(t): x for t, x in zip(R['timestamp'], c) if x}
    NX, VX, UP = yh('^NDX'), yh('^VIX'), yh('UPRO', True)
    u = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=now)
    today = (u - dt.timedelta(hours=5)).strftime('%Y-%m-%d')
    if u.hour * 60 + u.minute < 21 * 60 + 20 and u.hour >= 5:       # 아직 장이 안 끝난 오늘 값은 뺌
        for m in (NX, VX, UP): m.pop(today, None)
    F = [fred(s) for s in ('DGS10', 'DGS2', 'DGS3MO', 'DBAA')]
    D = sorted(NX); N = [NX[d] for d in D]
    sig, inf = signals(D, N, ffill(VX, D), *[ffill(m, D) for m in F])
    H = [[D[i], sig[i]] for i in range(1, len(D)) if sig[i] != sig[i - 1] and D[i] >= '2009-01-01']
    ks = sorted(UP)[-420:]
    return {'v': 1, 'at': now, 'end': D[-1], 'H': H, 'i': inf, 'u': [[d, round(UP[d], 4)] for d in ks]}

def urllib_q(s):
    import urllib.parse
    return urllib.parse.quote(s, safe='')
