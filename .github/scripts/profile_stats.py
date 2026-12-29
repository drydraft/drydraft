"""Render clean, self-hosted dual-theme GitHub stat cards & 3D skyline using GitHub REST + GraphQL data."""
from collections import Counter
from html import escape
import json
import math
from pathlib import Path
import subprocess

ASSETS = Path(__file__).resolve().parents[2] / "assets"
USER = "drydraft"

LANG_COLORS = {
    "C#": "#239a43",
    "Rust": "#dea584",
    "TypeScript": "#3178c6",
    "JavaScript": "#e3c529",
    "Python": "#4386bc",
    "CSS": "#8957c6",
    "HTML": "#e34c26",
    "PowerShell": "#5391fe",
    "Shell": "#83b644",
    "Other": "#8b949e",
}

THEMES = {
    "light": {
        "bg": "#f6f8fa",
        "border": "#d0d7de",
        "title": "#1f2328",
        "text": "#24292f",
        "muted": "#59636e",
        "accent": "#00a78e",
        "track": "#e6ebf1",
        "bar_dim": "#d8e6e3",
        "bar_mid": "#6fd6c2",
        "bar_hi": "#00a78e",
        # (top, front-left, front-right) for 5 contribution intensity levels
        "iso": [
            ("#e9eef3", "#dce3ea", "#cfd8e1"),
            ("#b4eee2", "#8fdcc9", "#72cab5"),
            ("#5fd4bc", "#3ebda3", "#2aa38a"),
            ("#1cb095", "#12947c", "#0c7864"),
            ("#008975", "#006e5d", "#005548"),
        ],
    },
    "dark": {
        "bg": "#161b22",
        "border": "#30363d",
        "title": "#f0f6fc",
        "text": "#e6edf3",
        "muted": "#9198a1",
        "accent": "#50e3c4",
        "track": "#21262d",
        "bar_dim": "#213231",
        "bar_mid": "#1f8c7a",
        "bar_hi": "#50e3c4",
        "iso": [
            ("#202833", "#181f28", "#131920"),
            ("#124d41", "#0d3a31", "#092a23"),
            ("#1c7f6c", "#146354", "#0e493e"),
            ("#2eb89d", "#22967f", "#187562"),
            ("#50e3c4", "#36c4a6", "#229e84"),
        ],
    },
}


def api(path, *flags):
    return json.loads(subprocess.check_output(["gh", "api", path, *flags]))


def collect():
    pages = api(f"users/{USER}/repos?type=owner&per_page=100", "--paginate", "--slurp")
    repos = [r for page in pages for r in page if not r["fork"] and not r["private"] and r["name"] != USER]
    if not repos:
        raise ValueError("Empty repository list. Keeping previous images.")

    langs = Counter()
    for repo in repos:
        langs.update(api(f'repos/{repo["full_name"]}/languages'))
    if not sum(langs.values()):
        raise ValueError("Missing language data. Keeping previous images.")

    stars = sum(r["stargazers_count"] for r in repos)
    forks = sum(r["forks_count"] for r in repos)

    contribs = 0
    commits = 0
    prs = 0
    weekly = []
    calendar_weeks = []
    try:
        q = (
            '{ user(login: "' + USER + '") { contributionsCollection { '
            'totalCommitContributions totalPullRequestContributions '
            'contributionCalendar { totalContributions weeks { firstDay contributionDays { date contributionCount } } } '
            '} } }'
        )
        gql = api("graphql", "-f", f"query={q}")
        cc = gql["data"]["user"]["contributionsCollection"]
        contribs = cc["contributionCalendar"]["totalContributions"]
        commits = cc["totalCommitContributions"]
        prs = cc["totalPullRequestContributions"]
        recent_weeks = cc["contributionCalendar"]["weeks"][-20:]
        weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in recent_weeks]
        calendar_weeks = recent_weeks
    except Exception:
        weekly = []
        calendar_weeks = []

    return {
        "repos": len(repos),
        "stars": stars,
        "forks": forks,
        "contribs": contribs,
        "commits": commits,
        "prs": prs,
        "weekly": weekly,
        "calendar_weeks": calendar_weeks,
        "langs": langs,
    }


def render_stats_card(data, palette):
    w, h = 380, 162
    c = palette

    metrics = [
        ("年度贡献", str(data["contribs"]) if data["contribs"] else str(data["repos"]), 22, 64),
        ("Commits", str(data["commits"]) if data["commits"] else str(data["forks"]), 112, 64),
        ("PRs", str(data["prs"]) if data["prs"] else "—", 206, 64),
        ("Stars", str(data["stars"]), 292, 64),
    ]
    if not data["contribs"]:
        metrics = [
            ("原创仓库", str(data["repos"]), 22, 64),
            ("Stars", str(data["stars"]), 136, 64),
            ("Forks", str(data["forks"]), 246, 64),
        ]

    cells = []
    for label, val, x, y in metrics:
        cells.append(f'<text x="{x}" y="{y}" fill="{c["title"]}" font-size="22" font-weight="700">{escape(val)}</text>')
        cells.append(f'<text x="{x}" y="{y + 18}" fill="{c["muted"]}" font-size="11">{escape(label)}</text>')

    bars = []
    weekly = data["weekly"] or [0] * 20
    peak = max(weekly) or 1
    bar_w, gap, start_x, base_y, max_h = 13, 4, 22, 142, 34
    for i, cnt in enumerate(weekly):
        bh = 4 if cnt == 0 else max(6, round(max_h * math.sqrt(cnt / peak)))
        fill = c["bar_dim"] if cnt == 0 else (c["bar_hi"] if cnt >= peak * 0.45 else c["bar_mid"])
        bx = start_x + i * (bar_w + gap)
        by = base_y - bh
        bars.append(f'<rect x="{bx}" y="{by}" width="{bar_w}" height="{bh}" rx="2.5" fill="{fill}"/>')

    subtitle = f'{data["repos"]} public repos'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
  <title>GitHub 活跃概览 · {data["contribs"]} 次年度贡献 · {data["repos"]} 个原创仓库 · {data["stars"]} Stars</title>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif">
    <circle cx="24" cy="24" r="4" fill="{c["accent"]}"/>
    <text x="35" y="28.5" fill="{c["title"]}" font-size="13" font-weight="600">GitHub 概览</text>
    <text x="{w - 22}" y="28" text-anchor="end" fill="{c["muted"]}" font-family="ui-monospace, SFMono-Regular, Consolas, monospace" font-size="11">{escape(subtitle)}</text>
    {"".join(cells)}
    {"".join(bars)}
  </g>
</svg>
"""


def render_langs_card(data, palette):
    w, h = 380, 162
    c = palette
    langs = data["langs"]
    total = sum(langs.values())
    ordered = sorted(langs.items(), key=lambda p: (-p[1], p[0]))
    top5 = ordered[:5]
    other_bytes = sum(v for _, v in ordered[5:])
    items = list(top5) + ([("Other", other_bytes)] if other_bytes > 0 else [])

    bar_x, bar_y, bar_w, bar_h = 22, 46, w - 44, 9
    segs = []
    cx = bar_x
    for idx, (name, size) in enumerate(items):
        seg_w = bar_w * size / total
        if idx == len(items) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cx)
        if seg_w > 0.6:
            draw_w = max(1.0, seg_w - (1.4 if idx < len(items) - 1 else 0))
            segs.append(f'<rect x="{cx:.2f}" y="{bar_y}" width="{draw_w:.2f}" height="{bar_h}" fill="{LANG_COLORS.get(name, "#8b949e")}"/>')
        cx += seg_w

    legend = []
    col_x = [22, 206]
    row_y = [84, 110, 136]
    for i, (name, size) in enumerate(items[:6]):
        col = i % 2
        row = i // 2
        x = col_x[col]
        y = row_y[row]
        pct = f"{size / total * 100:.1f}%"
        dot = LANG_COLORS.get(name, "#8b949e")
        legend.append(f'<circle cx="{x + 4}" cy="{y - 4}" r="4.2" fill="{dot}"/>')
        legend.append(f'<text x="{x + 15}" y="{y}" fill="{c["text"]}" font-size="12.5" font-weight="500">{escape(name)}</text>')
        legend.append(f'<text x="{x + 152}" y="{y}" text-anchor="end" fill="{c["muted"]}" font-family="ui-monospace, SFMono-Regular, Consolas, monospace" font-size="11.5">{pct}</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
  <title>主要语言分布</title>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif">
    <circle cx="24" cy="24" r="4" fill="{c["accent"]}"/>
    <text x="35" y="28.5" fill="{c["title"]}" font-size="13" font-weight="600">语言分布</text>
    <text x="{w - 22}" y="28" text-anchor="end" fill="{c["muted"]}" font-family="ui-monospace, SFMono-Regular, Consolas, monospace" font-size="11">BY CODE SIZE</text>
    <clipPath id="lang-bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4.5"/></clipPath>
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4.5" fill="{c["track"]}"/>
    <g clip-path="url(#lang-bar)">{"".join(segs)}</g>
    {"".join(legend)}
  </g>
</svg>
"""


def render_contrib_3d_card(data, palette):
    """Render a compact, theme-matched isometric 3D skyline from the latest 20 weeks of real contributions."""
    w, h = 772, 248
    c = palette
    weeks = data.get("calendar_weeks") or []

    # Build 20x7 grid of daily counts
    grid = []
    for wk in weeks[-20:]:
        days = [d["contributionCount"] for d in wk["contributionDays"]]
        while len(days) < 7:
            days.append(0)
        grid.append(days[:7])
    while len(grid) < 20:
        grid.insert(0, [0] * 7)

    flat_nonzero = [v for col in grid for v in col if v > 0]
    peak = max(flat_nonzero) if flat_nonzero else 1
    recent_sum = sum(flat_nonzero)

    # Wide isometric basis: U (along 20 weeks), V (along 7 days Sun..Sat)
    ux, uy = 25.0, 3.8
    vx, vy = -15.5, 9.2
    pad = 0.84  # clean gap between prisms

    # Center horizontally & vertically inside 772x248
    ox, oy = 196.0, 82.0
    max_bh = 58.0

    prisms = []
    for ci, days in enumerate(grid):
        for ri, count in enumerate(days):
            if count <= 0:
                lvl = 0
                bh = 4.0
            else:
                ratio = math.sqrt(count / peak)
                bh = 9.0 + ratio * (max_bh - 9.0)
                if ratio < 0.28:
                    lvl = 1
                elif ratio < 0.52:
                    lvl = 2
                elif ratio < 0.78:
                    lvl = 3
                else:
                    lvl = 4

            top_c, left_c, right_c = c["iso"][lvl]
            px = ox + ci * ux + ri * vx
            py = oy + ci * uy + ri * vy

            # Inset corners slightly for architectural spacing
            dux, duy = ux * pad, uy * pad
            dvx, dvy = vx * pad, vy * pad
            sx = px + ux * (1 - pad) * 0.5 + vx * (1 - pad) * 0.5
            sy = py + uy * (1 - pad) * 0.5 + vy * (1 - pad) * 0.5

            # 4 base corners: p0 (back), p1 (+U right), p2 (+U+V front), p3 (+V left)
            p0 = (sx, sy)
            p1 = (sx + dux, sy + duy)
            p2 = (sx + dux + dvx, sy + duy + dvy)
            p3 = (sx + dvx, sy + dvy)

            t0 = (p0[0], p0[1] - bh)
            t1 = (p1[0], p1[1] - bh)
            t2 = (p2[0], p2[1] - bh)
            t3 = (p3[0], p3[1] - bh)

            def pts(*coords):
                return " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)

            # Left-front wall (p3 -> p2), Right-front wall (p1 -> p2), Top face (t0..t3)
            prisms.append(
                f'<polygon points="{pts(t3, t2, p2, p3)}" fill="{left_c}"/>'
                f'<polygon points="{pts(t2, t1, p1, p2)}" fill="{right_c}"/>'
                f'<polygon points="{pts(t0, t1, t2, t3)}" fill="{top_c}"/>'
            )

    date_span = ""
    if weeks:
        start_d = weeks[0].get("firstDay", "")
        last_days = weeks[-1].get("contributionDays") or []
        end_d = last_days[-1].get("date", "") if last_days else ""
        if start_d and end_d:
            date_span = f"{start_d} ~ {end_d} · {recent_sum} contributions"
    if not date_span:
        date_span = f"LAST 20 WEEKS · {recent_sum} contributions"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
  <title>近 20 周 3D 贡献地形 · {recent_sum} 次贡献</title>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{c["bg"]}" stroke="{c["border"]}"/>
  <g font-family="-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif">
    <circle cx="24" cy="24" r="4" fill="{c["accent"]}"/>
    <text x="35" y="28.5" fill="{c["title"]}" font-size="13" font-weight="600">3D 贡献地形</text>
    <text x="{w - 22}" y="28" text-anchor="end" fill="{c["muted"]}" font-family="ui-monospace, SFMono-Regular, Consolas, monospace" font-size="11">{escape(date_span)}</text>
  </g>
  <g>{"".join(prisms)}</g>
</svg>
"""


def main():
    data = collect()
    for theme_name, palette in THEMES.items():
        (ASSETS / f"github-stats-{theme_name}.svg").write_text(
            render_stats_card(data, palette), encoding="utf-8", newline="\n"
        )
        (ASSETS / f"top-langs-{theme_name}.svg").write_text(
            render_langs_card(data, palette), encoding="utf-8", newline="\n"
        )
        (ASSETS / f"contrib-3d-{theme_name}.svg").write_text(
            render_contrib_3d_card(data, palette), encoding="utf-8", newline="\n"
        )
    print(f"Rendered stats + 3D skyline: contribs={data['contribs']} commits={data['commits']} prs={data['prs']} repos={data['repos']} stars={data['stars']}")


if __name__ == "__main__":
    main()
