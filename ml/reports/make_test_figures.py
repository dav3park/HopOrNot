"""최종 테스트(11/24–27) 결과 그림과 숫자. 실행: python reports/make_test_figures.py (ml/ 에서)

입력: data/predictions/*.parquet (검증), data/predictions_test/*.parquet (테스트), 대기 모델 출력 텍스트
같은 학습(11/05–19)·같은 코드로 만든 두 구간을 나란히 비교한다. 출력: reports/fig_test/*.png, reports/test_results.json
"""
import json
import re
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.evaluate import PROBABILITY_COLUMNS, ranked_probability_score, scores

ROOT = Path(__file__).resolve().parent.parent
from matplotlib import font_manager as _fm
_FONT = Path.home() / "Library/Fonts/Freesentation-4Regular.ttf"
if _FONT.exists():
    _fm.fontManager.addfont(str(_FONT))
    FONT_NAME = _fm.FontProperties(fname=str(_FONT)).get_name()
else:
    FONT_NAME = "AppleGothic"
OUT = Path(__file__).resolve().parent / "fig_test"
OUT.mkdir(exist_ok=True)
mpl.rcParams.update({
    "font.family": FONT_NAME, "axes.unicode_minus": False, "figure.dpi": 110, "savefig.dpi": 170,
    "savefig.bbox": "tight", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.alpha": 0.25, "axes.axisbelow": True, "axes.titlesize": 13, "axes.titleweight": "normal", "legend.frameon": False,
})
BLUE, GRAY, RED, AMBER, GREEN = "#1973AA", "#B9C7D0", "#5A6065", "#8FA3AF", "#6FB1D6"
PURPLE, LIGHTBLUE = "#5A6065", "#A9CBE0"
NAME = {"lgbm": "LightGBM", "mlp": "MLP", "delta": "좌석 변화량 회귀", "random_forest": "랜덤 포레스트",
        "logreg": "로지스틱 회귀", "frequency": "과거 빈도", "current_stage": "현재 단계 유지"}
ORDER = ["lgbm", "mlp", "random_forest", "delta", "logreg", "frequency", "current_stage"]
STAGES = ["0석", "1–4석", "5–9석", "10–19석", "20석+"]
# 대기 모델 출력(python -m src.waiting > data/waiting_val.txt, HOPORNOT_FINAL=1 로는 data/waiting_test.txt)
SCRATCH = ROOT / "data"


def load(directory, model):
    d = pd.read_parquet(ROOT / f"data/{directory}/{model}.parquet")
    d = d[~d.ambiguous].copy()
    d["segment"] = d.key_segment.fillna("그 외")
    d["day"] = (d.observed_at - pd.Timedelta(hours=3)).dt.date
    return d


VAL = {m: load("predictions", m) for m in ORDER}
TEST = {m: load("predictions_test", m) for m in ORDER}
RES = {"n_val": len(VAL["lgbm"]), "n_test": len(TEST["lgbm"])}


def save(fig, name):
    fig.savefig(OUT / f"{name}.png")
    plt.close(fig)
    print("saved", name)


def rps(frame):
    return ranked_probability_score(frame.stage.astype(int).to_numpy(), frame[PROBABILITY_COLUMNS].to_numpy())


def sel(frame, group):
    return frame if group == "전체" else frame[frame.segment == group]




# 0. 문제정의 근거: 현재 잔여석이 많아도 4정거장 이상 뒤에 도착할 때 만석인 비율
def fig_problem():
    s = pd.read_parquet(ROOT / "data/interim/samples.parquet")
    s = s[s.split.isin(["train", "val", "test"]) & ~s.ambiguous]
    s = s[s.stops_ahead >= 4]
    buckets = [("5–9석", 5, 9), ("10–19석", 10, 19), ("20석 이상", 20, 999)]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    RES["problem"] = {}
    w = 0.36
    for k, (seg, col) in enumerate((("출근", BLUE), ("퇴근", GRAY))):
        d = s[s.key_segment == seg]
        vals, ns = [], []
        for _, lo, hi in buckets:
            x = d[d.current_seats.between(lo, hi)]
            vals.append((x.stage == 0).mean() * 100)
            ns.append(len(x))
        bars = ax.bar(np.arange(3) + (k - 0.5) * w, vals, w, color=col, label=seg)
        for b, v, n in zip(bars, vals, ns):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", fontsize=12)
            ax.text(b.get_x() + b.get_width() / 2, 1.2, f"n={n:,}", ha="center", fontsize=8.5, color="white" if col == BLUE else "#333")
        RES["problem"][seg] = {"pct_full": vals, "n": ns}
    ax.set_xticks(range(3), [f"지금 {b[0]}" for b in buckets], fontsize=12)
    ax.set_ylabel("4정거장 이상 뒤 도착 시 만석(0석)인 비율 (%)")
    ax.set_ylim(0, 70)
    ax.legend(loc="upper right", fontsize=11)
    ax.grid(axis="x", visible=False)
    save(fig, "p1_current_vs_arrival")


# 1. 모델 순위: 테스트 RPS (검증과 나란히)
def fig_ranking():
    fig, ax = plt.subplots(figsize=(10, 4.6))
    y = np.arange(len(ORDER))
    v = [rps(VAL[m]) for m in ORDER]
    t = [rps(TEST[m]) for m in ORDER]
    ax.barh(y - 0.2, v, 0.38, color=LIGHTBLUE, label="검증 11/20–23")
    ax.barh(y + 0.2, t, 0.38, color=[BLUE if m == "lgbm" else GRAY for m in ORDER], label="테스트 11/24–27")
    for i, (a, b) in enumerate(zip(v, t)):
        ax.text(a + 0.003, i - 0.2, f"{a:.3f}", va="center", fontsize=8.5, color="#555")
        ax.text(b + 0.003, i + 0.2, f"{b:.3f}", va="center", fontsize=9.5, fontweight="normal")
    ax.set_yticks(y, [NAME[m] for m in ORDER])
    ax.invert_yaxis()
    ax.set_xlim(0, 0.24)
    ax.set_xlabel("RPS (낮을수록 좋음)")
    ax.set_title("테스트에서도 순위는 그대로: LightGBM 1위")
    ax.legend(loc="center right")
    save(fig, "t1_ranking")
    RES["rps"] = {m: {"val": a, "test": b} for m, a, b in zip(ORDER, v, t)}


# 2. 구간별 (전체/출근/퇴근) 상위 모델
def fig_groups():
    models = ["lgbm", "mlp", "delta", "frequency"]
    groups = ["전체", "출근", "퇴근"]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    w = 0.2
    cols = [BLUE, PURPLE, GREEN, AMBER]
    for k, m in enumerate(models):
        vals = [rps(sel(TEST[m], g)) for g in groups]
        bars = ax.bar(np.arange(3) + (k - 1.5) * w, vals, w, color=cols[k], label=NAME[m])
        for b, x in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, x + 0.003, f"{x:.3f}", ha="center", fontsize=8.5)
    ax.set_xticks(range(3), ["전체", "출근 (서울행·출발권)", "퇴근 (영통행·서울권)"])
    ax.set_ylabel("RPS (낮을수록 좋음)")
    ax.set_title("테스트: 출퇴근 핵심 구간에서도 LightGBM이 가장 낮다")
    ax.set_ylim(0, 0.2)
    ax.legend(ncol=2, loc="upper right")
    save(fig, "t2_groups")
    RES["rps_group"] = {m: {g: rps(sel(TEST[m], g)) for g in groups} for m in models}


# 3. 한눈에 지표: LightGBM 검증 vs 테스트
def fig_metrics():
    sv, st = scores(VAL["lgbm"]), scores(TEST["lgbm"])
    items = [("정확도", "accuracy", True), ("macro-F1", "macro_f1", True), ("RPS", "rps", False),
             ("Brier P(≥1석)", "brier_1", False), ("Brier P(≥5석)", "brier_5", False), ("로그손실", "log_loss", False)]
    fig, axes = plt.subplots(1, 6, figsize=(14, 3.4), gridspec_kw={"wspace": 0.55})
    for ax, (label, key, up) in zip(axes, items):
        ax.bar(["검증", "테스트"], [sv[key], st[key]], color=[LIGHTBLUE, BLUE], width=0.6)
        for i, x in enumerate([sv[key], st[key]]):
            ax.text(i, x * 1.02, f"{x:.3f}", ha="center", fontsize=10, fontweight="normal")
        ax.set_title(f"{label}\n({'높을수록' if up else '낮을수록'} 좋음)", fontsize=10)
        ax.set_ylim(0, max(sv[key], st[key]) * 1.25)
        ax.grid(False)
    fig.suptitle("LightGBM 최종 지표: 검증과 테스트가 비슷하다", fontweight="normal", y=1.08)
    save(fig, "t3_metrics")
    RES["lgbm_metrics"] = {"val": sv, "test": st}


# 4. 혼동행렬 (출근 / 퇴근)
def fig_confusion():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    RES["confusion"] = {}
    for ax, seg in zip(axes, ["출근", "퇴근"]):
        d = TEST["lgbm"][TEST["lgbm"].segment == seg]
        actual = d.stage.astype(int).to_numpy()
        pred = d[PROBABILITY_COLUMNS].to_numpy().argmax(axis=1)
        cm = np.zeros((5, 5), int)
        np.add.at(cm, (actual, pred), 1)
        pct = cm / cm.sum(axis=1, keepdims=True).clip(1)
        ax.imshow(pct, cmap="Blues", vmin=0, vmax=1)
        for i in range(5):
            for j in range(5):
                ax.text(j, i, f"{pct[i, j]:.0%}\n({cm[i, j]:,})", ha="center", va="center", fontsize=8,
                        color="white" if pct[i, j] > 0.55 else "#222")
        ax.set_xticks(range(5), STAGES, fontsize=9)
        ax.set_yticks(range(5), STAGES, fontsize=9)
        ax.set_xlabel("예측 단계")
        ax.set_ylabel("실제 단계")
        ax.set_title(f"{seg} (테스트, n={len(d):,})")
        ax.grid(False)
        RES["confusion"][seg] = {"recall": [float(pct[i, i]) for i in range(5)], "n": [int(x) for x in cm.sum(axis=1)]}
    save(fig, "t4_confusion")


# 5. 신뢰도 (보정): P(≥1석)
def fig_calibration():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    RES["calibration"] = {}
    for ax, seg in zip(axes, ["출근", "퇴근"]):
        d = TEST["lgbm"][TEST["lgbm"].segment == seg]
        p = d[PROBABILITY_COLUMNS[1:]].sum(axis=1)
        actual = d.stage.astype(int) >= 1
        bins = pd.cut(p, np.linspace(0, 1, 11), include_lowest=True)
        g = pd.DataFrame({"p": p, "a": actual}).groupby(bins, observed=True).agg(n=("a", "size"), p=("p", "mean"), a=("a", "mean"))
        ax.plot([0, 1], [0, 1], color=GRAY, ls="--", label="완벽한 보정")
        ax.scatter(g.p, g.a, s=np.sqrt(g.n) * 4, color=BLUE, alpha=0.8, label="구간별 (크기 = 샘플 수)")
        ax.plot(g.p, g.a, color=BLUE, alpha=0.6)
        ax.set_xlabel("예측: 1석 이상일 확률")
        ax.set_ylabel("실제: 1석 이상 비율")
        ax.set_title(f"{seg} 신뢰도 (테스트)")
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.02)
        ax.legend(loc="upper left", fontsize=9)
        RES["calibration"][seg] = {"p": g.p.round(3).tolist(), "a": g.a.round(3).tolist(), "n": g.n.tolist()}
    save(fig, "t5_calibration")


# 6. 몇 정류장 앞 (거리별)
def fig_distance():
    bins = [("1–3개 앞", 1, 3), ("4–10개 앞", 4, 10), ("11개 이상 앞", 11, 99)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    RES["distance"] = {}
    for ax, key, title in zip(axes, ["rps", "macro_f1"], ["RPS (낮을수록 좋음)", "macro-F1 (높을수록 좋음)"]):
        for m, c in (("lgbm", BLUE), ("mlp", PURPLE), ("frequency", AMBER)):
            vals = []
            for _, lo, hi in bins:
                d = TEST[m][TEST[m].stops_ahead.between(lo, hi)]
                vals.append(scores(d)[key])
            ax.plot([b[0] for b in bins], vals, marker="o", color=c, lw=2.2 if m == "lgbm" else 1.6, label=NAME[m])
            RES["distance"].setdefault(m, {})[key] = vals
        ax.set_title(title, fontsize=11)
    axes[0].legend()
    fig.suptitle("멀리 있는 정류장일수록 어렵지만, 순위는 같다 (테스트)", fontweight="normal", y=1.03)
    save(fig, "t6_distance")


# 7. 일자별 안정성 + 부트스트랩 신뢰구간
def fig_days_bootstrap():
    days = sorted(TEST["lgbm"].day.unique())
    days = [d for d in days if str(d) <= "2026-11-27"]
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    RES["daily"] = {}
    for m, c in (("lgbm", BLUE), ("mlp", PURPLE), ("delta", GREEN), ("frequency", AMBER)):
        vals = [rps(TEST[m][TEST[m].day == d]) for d in days]
        ax.plot([f"{d.month}/{d.day}" for d in days], vals, marker="o", color=c, lw=2.4 if m == "lgbm" else 1.5, label=NAME[m])
        RES["daily"][m] = dict(zip([str(d) for d in days], vals))
    ax.set_ylabel("RPS (낮을수록 좋음)")
    ax.set_title("날짜별로 봐도 LightGBM이 매일 가장 낮다")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    save(fig, "t7_daily")

    # 운행(버스×날) 단위 부트스트랩: 같은 운행의 샘플은 서로 독립이 아니므로 운행을 뽑는다
    rng = np.random.default_rng(0)
    base = TEST["lgbm"]
    keyed = base.groupby(["route", "veh_id", "day"]).ngroup().to_numpy()
    n_groups = keyed.max() + 1

    def per_sample_rps(frame):
        pred = frame[PROBABILITY_COLUMNS].to_numpy().cumsum(axis=1)[:, :-1]
        obs = (frame.stage.astype(int).to_numpy()[:, None] <= np.arange(4)).astype(float)
        return ((pred - obs) ** 2).sum(axis=1) / 4

    errs = {m: per_sample_rps(TEST[m]) for m in ("lgbm", "mlp", "delta", "frequency")}
    assert all(len(v) == len(base) for v in errs.values())
    sums = {m: np.bincount(keyed, weights=e, minlength=n_groups) for m, e in errs.items()}
    counts = np.bincount(keyed, minlength=n_groups)
    draws = 1000
    boot = {m: np.empty(draws) for m in sums}
    diff = {m: np.empty(draws) for m in ("mlp", "delta", "frequency")}
    for i in range(draws):
        idx = rng.integers(0, n_groups, n_groups)
        total = counts[idx].sum()
        for m in sums:
            boot[m][i] = sums[m][idx].sum() / total
        for m in diff:
            diff[m][i] = boot[m][i] - boot["lgbm"][i]
    RES["bootstrap"] = {"groups": int(n_groups),
                        "rps_ci": {m: [float(np.percentile(boot[m], 2.5)), float(np.percentile(boot[m], 97.5))] for m in boot},
                        "diff_vs_lgbm_ci": {m: [float(np.percentile(diff[m], 2.5)), float(np.percentile(diff[m], 97.5))] for m in diff},
                        "lgbm_better_share": {m: float((diff[m] > 0).mean()) for m in diff}}
    fig, ax = plt.subplots(figsize=(8.6, 3.2))
    labels = [NAME[m] for m in ("mlp", "delta", "frequency")]
    lo = [RES["bootstrap"]["diff_vs_lgbm_ci"][m][0] for m in ("mlp", "delta", "frequency")]
    hi = [RES["bootstrap"]["diff_vs_lgbm_ci"][m][1] for m in ("mlp", "delta", "frequency")]
    mid = [float(np.mean(diff[m])) for m in ("mlp", "delta", "frequency")]
    ax.errorbar(mid, range(3), xerr=[np.array(mid) - lo, np.array(hi) - mid], fmt="o", color=BLUE, capsize=5, lw=2)
    ax.axvline(0, color=RED, ls="--")
    ax.set_yticks(range(3), labels)
    ax.invert_yaxis()
    ax.set_xlabel("RPS 차이 (상대 모델 빼기 LightGBM), 95% 구간. 0보다 크면 LightGBM이 더 좋음")
    ax.set_title(f"차이는 우연이 아닌가? 운행 {n_groups:,}개를 다시 뽑아 본 결과")
    save(fig, "t8_bootstrap")


# 8. 대기(내가 앉을 확률) 모델: 검증 vs 테스트
def parse_waiting(path):
    text = (SCRATCH / path).read_text()
    out = {}
    for block in text.split("#####")[1:]:
        title = block.splitlines()[0].strip()
        ll = float(re.search(r"전체 [\d,]+개: 로그우도 (-?[\d.]+), MAE\(만석 출발 제외\) ([\d.]+)명, 80% 구간 적중 (\d+)%", block).group(1))
        mae = float(re.search(r"MAE\(만석 출발 제외\) ([\d.]+)명", block).group(1))
        brier = float(re.search(r"끝까지 만석 출발 확률 Brier ([\d.]+)", block).group(1))
        out[title] = {"loglik": ll, "mae": mae, "brier": brier}
    return out


def fig_waiting():
    v, t = parse_waiting("waiting_val.txt"), parse_waiting("waiting_test.txt")
    names = list(v)
    short = {"남은 사람 더하기 (새 방식)": "남은 사람 더하기\n(채택)", "앞차 만석이면 곱하기 (이전 방식)": "앞차 만석이면\n곱하기 (이전)", "과거 평균 (노선·정류장·시간)": "과거 평균\n(기준선)"}
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), gridspec_kw={"wspace": 0.35})
    spec = [("loglik", "평균 로그우도 (높을수록 좋음)", "{:.3f}"), ("mae", "MAE, 명 (낮을수록 좋음)", "{:.2f}"),
            ("brier", "만석 출발 Brier (낮을수록 좋음)", "{:.3f}")]
    for ax, (key, title, fmt) in zip(axes, spec):
        y = np.arange(3)
        for i, n in enumerate(names):
            ax.plot([v[n][key], t[n][key]], [i, i], color="#CCCCCC", lw=3, zorder=1)
            ax.scatter(v[n][key], i, s=70, facecolor="white", edgecolor=BLUE, lw=2, zorder=2, label="검증" if i == 0 else None)
            ax.scatter(t[n][key], i, s=90, color=BLUE if i == 0 else "#777", zorder=3, label="테스트" if i == 0 else None)
            ax.text(t[n][key], i - 0.28, fmt.format(t[n][key]), ha="center", fontsize=9.5, fontweight="normal")
        ax.set_yticks(y, [short[n] for n in names] if ax is axes[0] else [""] * 3, fontsize=9)
        ax.invert_yaxis()
        ax.set_ylim(2.6, -0.6)
        ax.set_title(title, fontsize=11)
    axes[0].legend(loc="lower right", fontsize=9)
    fig.suptitle('"내가 앉을 확률"의 앞 사람 수 추정: 채택한 방식이 테스트에서도 가장 낫다', fontweight="normal", y=1.04)
    save(fig, "t9_waiting")
    RES["waiting"] = {"val": v, "test": t}


# 9. 만석 재현율 (놓치면 안 되는 경우)
def fig_full_recall():
    fig, ax = plt.subplots(figsize=(8.6, 4))
    ms = ["lgbm", "mlp", "random_forest", "delta", "frequency"]
    vals = []
    for m in ms:
        d = TEST[m][TEST[m].stage == 0]
        vals.append((d[PROBABILITY_COLUMNS].to_numpy().argmax(axis=1) == 0).mean())
    ax.bar([NAME[m] for m in ms], vals, color=[BLUE if m == "lgbm" else GRAY for m in ms])
    for i, x in enumerate(vals):
        ax.text(i, x + 0.01, f"{x:.0%}", ha="center", fontweight="normal")
    ax.set_ylabel("실제 만석(0석)을 만석으로 맞힌 비율")
    ax.set_ylim(0, 1)
    ax.set_title("실제로 자리가 없는 경우를 얼마나 잡아내나 (테스트)")
    save(fig, "t10_full_recall")
    RES["full_recall"] = dict(zip(ms, vals))


for f in (fig_problem, fig_ranking, fig_groups, fig_metrics, fig_confusion, fig_calibration, fig_distance, fig_days_bootstrap, fig_waiting, fig_full_recall):
    f()
(Path(__file__).resolve().parent / "test_results.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1, default=float))
print("done")
