"""
Vẽ các hình minh họa cho báo cáo T13 trực tiếp từ lõi lexer_engine.

Kiểu hình đơn giản, đen trắng, font serif như hình trong sách giáo khoa:
đồ thị automata vẽ bằng Graphviz (`dot`), biểu đồ số liệu vẽ bằng Matplotlib.
Hình không ghi tiêu đề bên trong; tiêu đề nằm ở chú thích hình trong báo cáo.

Kết quả ghi vào `docs/figures/`:
  fig1_architecture_pipeline.png   Sơ đồ khối kiến trúc chương trình
  fig2_slide38_pipeline.png        ε-NFA Thompson, Subset DFA, Min-DFA của (a|b)*abb
  fig3_calclang_combined_dfa.png   Min-DFA đa token của CalcLang (20 trạng thái)
  fig4_benchmark_comparison.png    Số trạng thái và thời gian biên dịch, quét trên 3 ngôn ngữ
  fig5_direct_dfa_slide46.png      Direct DFA của (a|ba)(a|b)*ba#
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from lexer_engine import PRESETS, LexicalAnalyzer  # noqa: E402
from lexer_engine.dfa_minimizer import minimize_dfa  # noqa: E402
from lexer_engine.direct_dfa import build_combined_direct_dfa, build_direct_dfa  # noqa: E402
from lexer_engine.subset_construction import nfa_to_dfa  # noqa: E402
from lexer_engine.thompson import build_token_nfa  # noqa: E402

FIG_DIR = PROJECT_ROOT / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

SERIF = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]
plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = SERIF
plt.rcParams["mathtext.fontset"] = "stix"
plt.rcParams["axes.unicode_minus"] = False

DOT_BIN = shutil.which("dot") or shutil.which("dot.bat")
def _pick_dot_font() -> str:
    """Times New Roman nếu máy có (Windows), không thì Liberation Serif (Linux)."""
    try:
        out = subprocess.run(["fc-list", ":family"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return "Times New Roman"
    for fam in ("Times New Roman", "Liberation Serif", "DejaVu Serif"):
        if fam in out:
            return fam
    return "Times New Roman"


DOT_FONT = _pick_dot_font()

GRAPH_HEAD = [
    "  rankdir=LR; bgcolor=white; pad=0.15;",
    f'  node [fontname="{DOT_FONT}", fontsize=12, shape=circle, color=black, penwidth=1.0, width=0.45, fixedsize=false];',
    f'  edge [fontname="{DOT_FONT}", fontsize=11, color=black, arrowsize=0.7, penwidth=0.9];',
    '  __start [shape=plaintext, label="start", fontsize=11];',
]


def _dot_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _render_dot(dot_src: str, out_png: Path, dpi: int = 250) -> bool:
    if not DOT_BIN:
        if out_png.exists():
            print(f"  [INFO] Không tìm thấy Graphviz `dot`; giữ nguyên {out_png.name}")
            return False
        raise RuntimeError("Không tìm thấy Graphviz `dot` trong PATH.")
    dot_file = out_png.with_suffix(".dot")
    dot_file.write_text(dot_src, encoding="utf-8")
    subprocess.run([DOT_BIN, "-Tpng", f"-Gdpi={dpi}", str(dot_file), "-o", str(out_png)], check=True)
    dot_file.unlink(missing_ok=True)
    return True


def _automaton_dot(name: str, states, start, accepts, edges, prefix: str, labels=None) -> str:
    """edges: iterable (src, dst, label). labels: dict state -> nhãn hiển thị."""
    labels = labels or {}
    lines = [f"digraph {name} {{", *GRAPH_HEAD, f"  __start -> {prefix}{start};"]
    for q in sorted(states):
        lbl = _dot_escape(labels.get(q, f"{prefix}{q}")).replace("\x00", "\\n")
        shape = "doublecircle" if q in accepts else "circle"
        lines.append(f'  {prefix}{q} [shape={shape}, label="{lbl}"];')
    for src, dst, lbl in edges:
        lines.append(f'  {prefix}{src} -> {prefix}{dst} [label=" {_dot_escape(lbl)} "];')
    lines.append("}")
    return "\n".join(lines)


def fig1_architecture_pipeline() -> None:
    """Sơ đồ khối kiến trúc: nhánh chính, nhánh đối chứng, tầng kiểm chứng và tầng thực thi."""
    from matplotlib.patches import FancyArrowPatch, Rectangle

    fig, ax = plt.subplots(figsize=(10.0, 4.0), dpi=250)
    ax.set_xlim(0, 13.4)
    ax.set_ylim(-0.45, 3.5)
    ax.axis("off")
    H = 0.66
    boxes = {
        # tên: (x tâm, y tâm, rộng, nhãn)
        "spec": (1.0, 3.1, 1.75, "Đặc tả token\n($T_i$, $R_i$, ưu tiên)"),
        "ast": (3.2, 3.1, 1.85, "Bộ phân tích RE\n(AST, Σ(U))"),
        "enfa": (5.4, 3.1, 1.6, "ε-NFA\n(Thompson)"),
        "nfa": (7.5, 3.1, 1.4, "NFA\n(khử ε)"),
        "dfa": (9.5, 3.1, 1.4, "DFA\n(tập con)"),
        "min": (11.9, 3.1, 2.1, "Min-DFA\n(Moore, Hopcroft)"),
        "direct": (3.2, 1.85, 1.85, "Direct DFA\n(followpos)"),
        "verify": (6.25, 1.85, 3.2, "Kiểm chứng: automata tích,\nMyhill–Nerode, $L(R_i) \\cap L(R_j)$"),
        "gnfa": (9.3, 1.85, 2.3, "DFA → RE\n(khử trạng thái GNFA)"),
        "jff": (11.05, 1.85, 0.85, "JFLAP\n(.jff)"),
        "gen": (12.6, 1.85, 1.45, "Sinh mã lexer\nPython"),
        "scan": (9.6, 0.65, 2.6, "Bộ quét Maximal Munch\nO(n) (Reps)"),
    }
    for x, y, w, label in boxes.values():
        ax.add_patch(Rectangle((x - w / 2, y - H / 2), w, H, fill=False, ec="black", lw=0.9))
        ax.text(x, y, label, ha="center", va="center", fontsize=9.8)

    def arrow(p, q, dashed=False):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10, color="black", lw=0.9,
                                     linestyle="--" if dashed else "-", shrinkA=0, shrinkB=0))

    def right(n):
        x, y, w, _ = boxes[n]; return (x + w / 2, y)

    def left(n):
        x, y, w, _ = boxes[n]; return (x - w / 2, y)

    def top(n, dx=0.0):
        x, y, _, _ = boxes[n]; return (x + dx, y + H / 2)

    def bottom(n, dx=0.0):
        x, y, _, _ = boxes[n]; return (x + dx, y - H / 2)

    chain = ["spec", "ast", "enfa", "nfa", "dfa", "min"]
    for a_, b_ in zip(chain, chain[1:]):
        arrow(right(a_), left(b_))
    arrow(bottom("ast"), top("direct"))
    arrow(right("direct"), left("verify"), dashed=True)
    arrow(bottom("min", -0.95), top("verify", 1.0), dashed=True)
    arrow(bottom("min", -0.6), top("gnfa", 0.5))
    arrow(bottom("min", -0.3), top("jff"))
    arrow(bottom("min", 0.5), top("gen"))
    ax.plot([11.65, 11.65], [3.1 - H / 2, 0.65], color="black", lw=0.9)
    arrow((11.65, 0.65), right("scan"))
    ax.text(6.9, 0.65, "mã nguồn", ha="right", va="center", fontsize=10.5, style="italic")
    arrow((7.0, 0.65), left("scan"))
    arrow(bottom("scan"), (9.6, -0.05))
    ax.text(9.6, -0.12, "dãy token, lỗi từ vựng", ha="center", va="top", fontsize=10.5, style="italic")
    plt.savefig(FIG_DIR / "fig1_architecture_pipeline.png", dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig2_slide38_pipeline() -> None:
    """ε-NFA Thompson, Subset DFA và Min-DFA của (a|b)*abb (ví dụ Slide 38 Chương 3.1)."""
    out_path = FIG_DIR / "fig2_slide38_pipeline.png"
    if not DOT_BIN and out_path.exists():
        print("  [INFO] Không tìm thấy Graphviz `dot`; giữ nguyên fig2_slide38_pipeline.png")
        return
    nfa, _ = build_token_nfa("(a|b)*abb", "SLIDE38")
    sub_dfa, _ = nfa_to_dfa(nfa, record_steps=False)
    min_dfa = minimize_dfa(sub_dfa).minimized_dfa

    nfa_edges = []
    for src, edges in nfa.transitions.items():
        for chars, dst, lbl in edges:
            nfa_edges.append((src, dst, "ε" if chars is None else lbl))
    p_nfa, p_sub, p_min = (FIG_DIR / "_tmp_nfa.png", FIG_DIR / "_tmp_sub.png", FIG_DIR / "_tmp_min.png")
    _render_dot(_automaton_dot("NFA", nfa.states, nfa.start_state, nfa.accept_states, nfa_edges, "",
                               {q: str(q) for q in nfa.states}).replace("  __start -> ", "  __start -> ", 1), p_nfa)
    for d, p in ((sub_dfa, p_sub), (min_dfa, p_min)):
        names = {q: chr(ord("A") + i) for i, q in enumerate(sorted(d.states))}
        e = [(s_, t_, l_) for s_, t_, _, l_ in d.compressed_edges()]
        _render_dot(_automaton_dot("DFA", d.states, d.start_state, d.accept_states, e, "D", names), p)

    from PIL import Image
    ims = [Image.open(p) for p in (p_nfa, p_sub, p_min)]
    fig = plt.figure(figsize=(11.0, 5.6), dpi=250)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.0], hspace=0.18, wspace=0.08)
    axes = [fig.add_subplot(gs[0, :]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])]
    caps = ["(a) ε-NFA theo cấu trúc Thompson", "(b) DFA dựng bằng phương pháp tập con", "(c) DFA tối thiểu"]
    for ax, im, cap in zip(axes, ims, caps):
        ax.imshow(im)
        ax.axis("off")
        ax.set_title(cap, fontsize=11, y=-0.14)
    plt.savefig(out_path, dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    for p in (p_nfa, p_sub, p_min):
        p.unlink(missing_ok=True)


def fig3_calclang_combined_dfa() -> None:
    """Min-DFA đa token của CalcLang, trạng thái kết thúc ghi tên token."""
    out_path = FIG_DIR / "fig3_calclang_combined_dfa.png"
    if not DOT_BIN and out_path.exists():
        print("  [INFO] Không tìm thấy Graphviz `dot`; giữ nguyên fig3_calclang_combined_dfa.png")
        return
    lex = LexicalAnalyzer.from_preset("calclang")
    d = lex.minimized_dfa
    e = [(s_, t_, l_) for s_, t_, _, l_ in d.compressed_edges()]
    src = _automaton_dot("CalcLang", d.states, d.start_state, d.accept_states, e, "D", {q: str(q) for q in d.states})
    src = src.replace("rankdir=LR; bgcolor=white; pad=0.15;",
                      "rankdir=LR; bgcolor=white; pad=0.15; nodesep=0.32; ranksep=0.6; forcelabels=true;")
    extra = [f'  D{q} [xlabel="{d.accept_states[q].token_name}", fontsize=12];' for q in sorted(d.accept_states)]
    src = src[: src.rindex("}")] + "\n".join(extra) + "\n}"
    _render_dot(src, out_path, dpi=250)


def fig4_benchmark_comparison() -> None:
    """(a) Số trạng thái qua từng giai đoạn, (b) thời gian biên dịch và quét 10 KB."""
    presets = ["minilang", "calclang", "minisql"]
    labels = ["MiniLang", "CalcLang", "MiniSQL"]
    nfa_c, eps_c, sub_c, dir_c, min_c, compile_ms, scan_ms = [], [], [], [], [], [], []
    for pid in presets:
        lex = LexicalAnalyzer.from_preset(pid)
        s = lex.summary_dict()
        nfa_c.append(s["nfa_states"]); eps_c.append(s["eps_free_nfa_states"])
        sub_c.append(s["subset_dfa_states"]); min_c.append(s["minimized_dfa_states"])
        dir_c.append(len(build_combined_direct_dfa(lex.specs).states))
        compile_ms.append(s["timings_ms"]["total_ms"])
        base = PRESETS[pid]["samples"]["valid"]["code"]
        big = (base + "\n") * max(1, 10240 // max(1, len(base)))
        t0 = time.perf_counter()
        lex.scan(big, use_minimized=True, record_traces=False)
        scan_ms.append((time.perf_counter() - t0) * 1000.0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.9), dpi=250, gridspec_kw={"width_ratios": [1.5, 1]})
    x = np.arange(len(labels))
    series = [("ε-NFA", nfa_c), ("NFA khử ε", eps_c), ("Subset DFA", sub_c), ("Min-DFA", min_c)]
    if all(dir_c):
        series.insert(3, ("Direct DFA", dir_c))
    grays = ["0.15", "0.4", "0.6", "0.8", "1.0"][: len(series)]
    hatches = ["", "", "", "", "///"][: len(series)]
    w = 0.8 / len(series)
    for i, ((name, vals), g, h) in enumerate(zip(series, grays, hatches)):
        bars = ax1.bar(x + (i - (len(series) - 1) / 2) * w, vals, w, label=name, color=g, edgecolor="black", lw=0.6, hatch=h)
        for b in bars:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, str(int(b.get_height())), ha="center", va="bottom", fontsize=7.5)
    ax1.set_xticks(x, labels)
    ax1.set_ylabel("Số trạng thái")
    ax1.set_ylim(0, max(nfa_c) * 1.15)
    ax1.legend(frameon=False, fontsize=8.5, ncol=2)
    ax1.set_title("(a)", fontsize=11, y=-0.2)

    w2 = 0.35
    for off, vals, name, g in ((-w2 / 2, compile_ms, "Biên dịch", "0.3"), (w2 / 2, scan_ms, "Quét 10 KB", "0.8")):
        bars = ax2.bar(x + off, vals, w2, label=name, color=g, edgecolor="black", lw=0.6)
        for b in bars:
            ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5, f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(x, labels)
    ax2.set_ylabel("Thời gian (ms)")
    ax2.set_ylim(0, max(compile_ms + scan_ms) * 1.2)
    ax2.legend(frameon=False, fontsize=8.5)
    ax2.set_title("(b)", fontsize=11, y=-0.2)
    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig4_benchmark_comparison.png", dpi=250, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig5_direct_dfa_slide46() -> None:
    """Direct DFA của (a|ba)(a|b)*ba# (ví dụ Slide 46–57 Chương 3.1), mỗi trạng thái ghi tập vị trí."""
    out_path = FIG_DIR / "fig5_direct_dfa_slide46.png"
    if not DOT_BIN and out_path.exists():
        print("  [INFO] Không tìm thấy Graphviz `dot`; giữ nguyên fig5_direct_dfa_slide46.png")
        return
    d = build_direct_dfa("(a|ba)(a|b)*ba", "SLIDE46").dfa
    names = "ABCDEFG"
    labels = {}
    for q in d.states:
        sub = "{" + ",".join(str(x) for x in d.state_subsets.get(q, [])) + "}"
        labels[q] = f"{names[q] if q < len(names) else q}\x00{sub}"
    e = [(s_, t_, l_) for s_, t_, _, l_ in d.compressed_edges()]
    src = _automaton_dot("Direct", d.states, d.start_state, d.accept_states, e, "D", labels)
    _render_dot(src, out_path, dpi=260)


if __name__ == "__main__":
    print("Vẽ hình vào:", FIG_DIR)
    for fn in (fig1_architecture_pipeline, fig2_slide38_pipeline, fig3_calclang_combined_dfa,
               fig4_benchmark_comparison, fig5_direct_dfa_slide46):
        fn()
        print("  [OK]", fn.__name__)
