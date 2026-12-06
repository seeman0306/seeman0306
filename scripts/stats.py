"""Builds assets/live-stats.svg from the GitHub API. Runs inside GitHub Actions."""
import json, os, sys, datetime
from html import escape
from urllib.request import Request, urlopen

COLORS = {"JavaScript": "#F1E05A", "TypeScript": "#3178C6", "Python": "#3572A5", "Java": "#B07219",
          "C": "#8A8A8A", "C++": "#F34B7D", "HTML": "#E34C26", "CSS": "#9B6BFF", "Dart": "#00B4AB",
          "Shell": "#89E051", "Jupyter Notebook": "#DA5B0B", "Kotlin": "#A97BFF"}
FALLBACK = ["#1F5FBF", "#F2A900", "#58A6FF", "#27C93F", "#C792EA", "#FF7B72"]


def call(url, token, data=None):
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "profile-stats",
               "Accept": "application/vnd.github+json"}
    body = json.dumps(data).encode() if data else None
    with urlopen(Request(url, data=body, headers=headers), timeout=30) as r:
        return json.load(r)


def collect(user, token):
    profile = call(f"https://api.github.com/users/{user}", token)
    repos, page = [], 1
    while True:
        chunk = call(f"https://api.github.com/users/{user}/repos?per_page=100&type=owner&page={page}", token)
        repos += chunk
        if len(chunk) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    langs = {}
    for r in own[:60]:
        try:
            for k, v in call(f"https://api.github.com/repos/{r['full_name']}/languages", token).items():
                langs[k] = langs.get(k, 0) + v
        except Exception:
            pass
    q = {"query": 'query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions}}}}',
         "variables": {"u": user}}
    try:
        contribs = call("https://api.github.com/graphql", token, q)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    except Exception:
        contribs = None
    return {"contribs": contribs, "repos": profile["public_repos"], "followers": profile["followers"],
            "stars": sum(r["stargazers_count"] for r in own), "langs": langs}


def render(d):
    def val(x):
        return "-" if x is None else f"{x:,}"
    tiles = [(val(d["contribs"]), "contributions, last year"), (val(d["repos"]), "public repositories"),
             (val(d["stars"]), "stars earned"), (val(d["followers"]), "followers")]
    parts = []
    for i, (n, l) in enumerate(tiles):
        x, t = 10 + i * 222, 0.2 + i * 0.3
        accent = "#F2A900" if i % 2 else "#1F5FBF"
        parts.append(f'''<g opacity="0"><animate attributeName="opacity" from="0" to="1" dur="0.5s" begin="{t}s" fill="freeze"/>
<rect x="{x}" y="10" width="206" height="96" rx="8" fill="#12203A" stroke="#26385A"/>
<text x="{x+20}" y="60" class="n">{escape(n)}</text><text x="{x+20}" y="88" class="l">{escape(l)}</text>
<rect x="{x}" y="102" width="0" height="4" fill="{accent}"><animate attributeName="width" from="0" to="206" dur="0.9s" begin="{t+0.2}s" fill="freeze"/></rect></g>''')
    langs = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in langs)
    bar, legend, x = [], [], 10
    if total:
        for i, (name, v) in enumerate(langs):
            w = 880 * v / total
            c = COLORS.get(name, FALLBACK[i % len(FALLBACK)])
            bar.append(f'<rect x="{x:.1f}" y="152" width="{max(w-2,1):.1f}" height="12" rx="3" fill="{c}"/>')
            x += w
            lx = 10 + (i % 3) * 296
            ly = 196 + (i // 3) * 26
            legend.append(f'<circle cx="{lx+6}" cy="{ly-5}" r="6" fill="{c}"/><text x="{lx+20}" y="{ly}" class="l">{escape(name)} {100*v/total:.0f}%</text>')
    else:
        legend.append('<text x="10" y="180" class="l">Languages appear here once public code is pushed.</text>')
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="270" viewBox="0 0 900 270" role="img" aria-label="Live GitHub stats">
<style>.n{{font:800 34px 'Segoe UI',Arial,sans-serif;fill:#FFFFFF}}.l{{font:500 14px 'Segoe UI',Arial,sans-serif;fill:#8FA6C4}}.h{{font:600 14px 'Segoe UI',Arial,sans-serif;fill:#DCE5F0}}</style>
{"".join(parts)}
<text x="10" y="138" class="h">Languages across my public repositories</text>
{"".join(bar)}{"".join(legend)}
<text x="890" y="260" text-anchor="end" class="l" font-size="12">Updated {today}</text>
</svg>'''


if __name__ == "__main__":
    user = os.environ.get("GH_USER") or os.environ["GITHUB_REPOSITORY_OWNER"]
    data = collect(user, os.environ["GITHUB_TOKEN"])
    os.makedirs("assets", exist_ok=True)
    open("assets/live-stats.svg", "w", encoding="utf-8").write(render(data))
    print("wrote assets/live-stats.svg", {k: v for k, v in data.items() if k != "langs"})
