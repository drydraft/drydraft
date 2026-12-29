"""GitHub Issue-driven Tic-Tac-Toe & 8x5 Pixel Canvas engine for drydraft's profile README."""
from __future__ import annotations

import argparse
import copy
import json
import random
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "state" / "playground.json"
README_PATH = ROOT / "README.md"
REPO_SLUG = "drydraft/drydraft"

START_MARKER = "<!-- PLAYGROUND:START -->"
END_MARKER = "<!-- PLAYGROUND:END -->"

WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
)

COLOR_NAMES = {
    "clear": 0, "empty": 0, "0": 0,
    "mint": 1, "green": 1, "1": 1,
    "sky": 2, "blue": 2, "2": 2,
    "coral": 3, "orange": 3, "red": 3, "3": 3,
    "amber": 4, "yellow": 4, "gold": 4, "4": 4,
    "violet": 5, "purple": 5, "5": 5,
}
COLOR_ZH = {0: "清空", 1: "薄荷绿", 2: "天蓝", 3: "珊瑚橙", 4: "暖黄", 5: "淡紫"}

SAFE_USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


def sanitize_user(user: str) -> str:
    user = (user or "").strip().lstrip("@")
    return user if SAFE_USER_RE.match(user) else "visitor"


def check_winner(board: list[str]) -> str | None:
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    if all(board):
        return "draw"
    return None


def pick_bot_move(board: list[str], rng: random.Random | None = None) -> int | None:
    empties = [i for i, v in enumerate(board) if not v]
    if not empties:
        return None
    rng = rng or random.Random()

    # 1) Take winning move if available
    for i in empties:
        board[i] = "O"
        if check_winner(board) == "O":
            board[i] = ""
            return i
        board[i] = ""

    # 2) Block immediate player win (~85% of the time so games stay winnable & fun)
    for i in empties:
        board[i] = "X"
        if check_winner(board) == "X":
            board[i] = ""
            if rng.random() < 0.85:
                return i
        board[i] = ""

    # 3) Prefer center, then corners, then edges
    if 4 in empties and rng.random() < 0.75:
        return 4
    corners = [i for i in (0, 2, 6, 8) if i in empties]
    if corners and rng.random() < 0.75:
        return rng.choice(corners)
    return rng.choice(empties)


def handle_issue(state: dict, title: str, actor: str, rng: random.Random | None = None) -> tuple[bool, str]:
    title = (title or "").strip()
    user = sanitize_user(actor)

    # ── Tic-Tac-Toe ──
    m_ttt = re.match(r"^game:ttt:(reset|[0-8])$", title, re.IGNORECASE)
    if m_ttt:
        cmd = m_ttt.group(1).lower()
        ttt = state["ttt"]
        if cmd == "reset":
            ttt["board"] = [""] * 9
            ttt["status"] = "playing"
            ttt["last_move"] = f"@{user} 重开了棋盘"
            return True, f"棋盘已重置，@{user} 欢迎开新一局。"

        idx = int(cmd)
        if ttt["status"] != "playing":
            return False, "当前对局已结束，点「重开一局」即可开始新一盘。"
        if ttt["board"][idx]:
            return False, f"第 {idx + 1} 格已经有棋子了，换一个空位试试。"

        ttt["board"][idx] = "X"
        outcome = check_winner(ttt["board"])
        if outcome == "X":
            ttt["status"] = "player_win"
            ttt["score"]["player"] += 1
            ttt["last_move"] = f"@{user} 落子并获胜"
            return True, f"漂亮！@{user} 赢下了这一局，刷新主页即可看到最新棋盘。"
        if outcome == "draw":
            ttt["status"] = "draw"
            ttt["score"]["draw"] += 1
            ttt["last_move"] = f"@{user} 落子，本局平局"
            return True, f"平局！@{user} 可以点「重开一局」再来一盘。"

        bot_idx = pick_bot_move(ttt["board"], rng=rng)
        if bot_idx is not None:
            ttt["board"][bot_idx] = "O"
        outcome = check_winner(ttt["board"])
        if outcome == "O":
            ttt["status"] = "bot_win"
            ttt["score"]["bot"] += 1
            ttt["last_move"] = f"@{user} 落子，Bot 反手获胜"
            return True, f"Bot 落子第 {bot_idx + 1} 格拿下了这一局，点「重开一局」再战！"
        if outcome == "draw":
            ttt["status"] = "draw"
            ttt["score"]["draw"] += 1
            ttt["last_move"] = f"@{user} 落子，本局平局"
            return True, f"平局！刷新主页即可查看最终棋盘。"

        ttt["last_move"] = f"@{user} 下在第 {idx + 1} 格"
        return True, f"已为 @{user} 落在第 {idx + 1} 格，Bot 已回手第 {bot_idx + 1} 格，刷新主页查看。"

    # ── Pixel Canvas ──
    m_px = re.match(r"^game:pixel:([0-4]),([0-7])(?::([a-z0-9]+))?$", title, re.IGNORECASE)
    if m_px:
        r, c = int(m_px.group(1)), int(m_px.group(2))
        color_token = (m_px.group(3) or "").lower()
        px = state["pixel"]
        grid = px["grid"]
        current = grid[r][c]
        if color_token:
            if color_token not in COLOR_NAMES:
                return False, f"不支持的颜色 `{color_token}`，可选：mint / sky / coral / amber / violet / clear。"
            nxt = COLOR_NAMES[color_token]
        else:
            nxt = (current + 1) % 6
        grid[r][c] = nxt
        recent = [u for u in px.get("recent", []) if u != user]
        recent.insert(0, user)
        px["recent"] = recent[:5]
        return True, f"已将 ({r}, {c}) 涂成「{COLOR_ZH[nxt]}」，@{user} 刷新主页即可看到更新。"

    return False, "未识别的互动指令格式，请直接点击主页棋盘或画板里的格子发起。"


def issue_url(title: str, body: str) -> str:
    return f"https://github.com/{REPO_SLUG}/issues/new?title={quote(title, safe=':,')}&body={quote(body)}"


def render_block(state: dict) -> str:
    ttt = state["ttt"]
    board = ttt["board"]
    score = ttt["score"]

    # Build 3x3 Tic-Tac-Toe visual grid
    ttt_rows = []
    for r in range(3):
        cells = []
        for c in range(3):
            idx = r * 3 + c
            v = board[idx]
            if v == "X":
                cells.append('<img src="assets/game/ttt-x.svg" width="42" height="42" alt="X">')
            elif v == "O":
                cells.append('<img src="assets/game/ttt-o.svg" width="42" height="42" alt="O">')
            else:
                if ttt["status"] == "playing":
                    url = issue_url(
                        f"game:ttt:{idx}",
                        "点击下方 Submit new issue 即可落子（约 15 秒自动更新主页并关闭此 Issue）。",
                    )
                    cells.append(f'<a href="{url}"><img src="assets/game/ttt-empty.svg" width="42" height="42" alt="落子第{idx + 1}格"></a>')
                else:
                    cells.append('<img src="assets/game/ttt-empty.svg" width="42" height="42" alt="空位">')
        ttt_rows.append("&nbsp;".join(cells))
    ttt_html = "<br>\n        ".join(ttt_rows)

    status_map = {
        "playing": "点空位落子（你是 X）",
        "player_win": "玩家获胜！",
        "bot_win": "Bot 获胜！",
        "draw": "本局平局",
    }
    reset_url = issue_url("game:ttt:reset", "点击下方 Submit new issue 重置棋盘。")
    ttt_footer = f'{status_map.get(ttt["status"], "点空位落子")} · <a href="{reset_url}">重开一局</a>'
    ttt_score = f'战绩：玩家 {score["player"]} 胜 · Bot {score["bot"]} 胜 · 平 {score["draw"]}'

    # Build 8x5 Pixel Canvas grid
    px = state["pixel"]
    grid = px["grid"]
    px_rows = []
    for r in range(px["rows"]):
        cells = []
        for c in range(px["cols"]):
            cid = grid[r][c]
            url = issue_url(
                f"game:pixel:{r},{c}",
                "直接点 Submit new issue 会自动切换下一个颜色；也可在标题末尾加 :mint / :sky / :coral / :amber / :violet / :clear 指定颜色。",
            )
            cells.append(f'<a href="{url}"><img src="assets/game/px-{cid}.svg" width="24" height="24" alt="像素({r},{c})"></a>')
        px_rows.append("&nbsp;".join(cells))
    px_html = "<br>\n        ".join(px_rows)

    recent = px.get("recent") or []
    if recent:
        recent_html = "最近涂鸦：" + " · ".join(f'<a href="https://github.com/{u}">@{u}</a>' for u in recent)
    else:
        recent_html = "点任意格子上色留痕 · 约 15 秒刷新"

    return f"""{START_MARKER}
<div align="center">
<table align="center">
  <tr>
    <td width="430" align="center" valign="top">
      <p><strong>井字棋 · Tic-Tac-Toe</strong></p>
      <p>
        {ttt_html}
      </p>
      <p><sub>{ttt_footer}<br>{ttt_score}</sub></p>
    </td>
    <td width="430" align="center" valign="top">
      <p><strong>访客像素画板 · 8×5 Canvas</strong></p>
      <p>
        {px_html}
      </p>
      <p><sub>{recent_html}</sub></p>
    </td>
  </tr>
</table>
</div>
{END_MARKER}"""


def sync_readme(state: dict) -> None:
    content = README_PATH.read_text(encoding="utf-8")
    block = render_block(state)
    pattern = re.compile(re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL)
    if not pattern.search(content):
        raise RuntimeError(f"Missing {START_MARKER} / {END_MARKER} markers in README.md")
    updated = pattern.sub(lambda _: block, content, count=1)
    README_PATH.write_text(updated, encoding="utf-8", newline="\n")


def run_self_test() -> None:
    rng = random.Random(42)
    st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    s = copy.deepcopy(st)

    ok, msg = handle_issue(s, "game:ttt:4", "octocat", rng=rng)
    assert ok and s["ttt"]["board"][4] == "X", msg
    assert s["ttt"]["board"].count("O") == 1, s["ttt"]["board"]

    ok2, _ = handle_issue(s, "game:ttt:4", "octocat", rng=rng)
    assert not ok2, "duplicate cell should fail"

    ok3, _ = handle_issue(s, "game:ttt:reset", "octocat", rng=rng)
    assert ok3 and s["ttt"]["board"] == [""] * 9

    ok4, _ = handle_issue(s, "game:pixel:0,0", "Matrtex")
    assert ok4 and s["pixel"]["grid"][0][0] == 1 and s["pixel"]["recent"] == ["Matrtex"]

    ok5, _ = handle_issue(s, "game:pixel:0,0:coral", "drydraft")
    assert ok5 and s["pixel"]["grid"][0][0] == 3 and s["pixel"]["recent"] == ["drydraft", "Matrtex"]

    ok6, _ = handle_issue(s, "game:pixel:9,9", "hacker")
    assert not ok6

    html = render_block(s)
    assert "assets/game/ttt-empty.svg" in html and "assets/game/px-3.svg" in html
    print("ALL SELF-TESTS PASSED")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--title", default="")
    parser.add_argument("--actor", default="visitor")
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    if args.render:
        sync_readme(state)
        print("Rendered README playground block.")
        return 0

    changed, reply = handle_issue(state, args.title, args.actor)
    if changed:
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        sync_readme(state)
    print(json.dumps({"changed": changed, "reply": reply}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
