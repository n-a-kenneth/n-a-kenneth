"""Draws assets/activity.svg from GitHub contribution data. Run by .github/workflows/activity.yml."""
import datetime as dt
import json
import os
import urllib.request

COLORS = ["#7ee7d8", "#7ccbff", "#7f8cff", "#b56dff", "#f38ad8"]
W, H = 840, 330


def query(q, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q, "variables": variables}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(out["errors"])
    return out["data"]["user"]["contributionsCollection"]


def fetch(login):
    years = query("query($u:String!){user(login:$u){contributionsCollection{contributionYears}}}", u=login)
    days = {}
    for y in years["contributionYears"]:
        c = query(
            "query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b)"
            "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}",
            u=login, a=f"{y}-01-01T00:00:00Z", b=f"{y}-12-31T23:59:59Z",
        )
        for week in c["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    return days


def summarise(days, today):
    items = sorted((d, n) for d, n in days.items() if d <= today)
    run = longest = 0
    for d, n in items:
        if n:
            run += 1
        elif d != today:  # today isn't over yet, so an empty today doesn't end the streak
            run = 0
        longest = max(longest, run)
    last = [today - dt.timedelta(i) for i in range(30, -1, -1)]
    return sum(n for _, n in items), run, longest, [(d, days.get(d, 0)) for d in last]


def gradient():
    stops = "".join(f'<stop offset="{i/5}" stop-color="{c}"/>' for i, c in enumerate(COLORS + COLORS[:1]))
    return (f'<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="0" spreadMethod="repeat">'
            f'{stops}<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="{W} 0" '
            'dur="10s" repeatCount="indefinite"/></linearGradient>')


def draw(total, current, longest, last):
    x0, x1, y0, y1 = 64, 804, 150, 280
    top = max(5, -(-max(n for _, n in last) // 5) * 5)
    px = [x0 + i * (x1 - x0) / 30 for i in range(31)]
    py = [y1 - n / top * (y1 - y0) for _, n in last]
    line = f"M{px[0]:.1f} {py[0]:.1f}"
    for i in range(30):
        m = (px[i] + px[i + 1]) / 2
        line += f"C{m:.1f} {py[i]:.1f} {m:.1f} {py[i+1]:.1f} {px[i+1]:.1f} {py[i+1]:.1f}"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img">',
         f"<title>{total} contributions, {current} day streak, longest streak {longest} days</title>",
         f"<defs>{gradient()}</defs>",
         '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif}</style>',
         f'<rect x="1.5" y="1.5" width="{W-3}" height="{H-3}" rx="12" fill="#0d1117" stroke="url(#g)" stroke-width="1.5"/>']
    for x, n, label in ((150, total, "Contributions"), (420, current, "Current streak"), (690, longest, "Longest streak")):
        o.append(f'<text x="{x}" y="62" font-size="34" font-weight="700" text-anchor="middle" fill="url(#g)">{n:,}</text>'
                 f'<text x="{x}" y="88" font-size="15" text-anchor="middle" fill="#9198a1">{label}</text>')
    o.append(f'<text x="{x0}" y="130" font-size="14" fill="#9198a1">Last 31 days</text>')
    for v in (0, top / 2, top):
        y = y1 - v / top * (y1 - y0)
        o.append(f'<path d="M{x0} {y:.1f}H{x1}" stroke="#21262d"/>'
                 f'<text x="{x0-12}" y="{y+4:.1f}" font-size="12" text-anchor="end" fill="#9198a1">{v:g}</text>')
    o.append(f'<path d="{line}L{x1} {y1}L{x0} {y1}Z" fill="url(#g)" opacity=".16"/>'
             f'<path d="{line}" fill="none" stroke="url(#g)" stroke-width="3" stroke-linecap="round"/>')
    for i in range(0, 31, 5):
        d = last[i][0]
        o.append(f'<text x="{px[i]:.1f}" y="304" font-size="12" text-anchor="middle" fill="#9198a1">{d.day} {d:%b}</text>')
    return "\n".join(o + ["</svg>\n"])


if __name__ == "__main__":
    now = dt.datetime.now(dt.timezone.utc).date()
    data = fetch(os.environ["LOGIN"])
    with open("assets/activity.svg", "w", encoding="utf-8") as f:
        f.write(draw(*summarise(data, now)))
