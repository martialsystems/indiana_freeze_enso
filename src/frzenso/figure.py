# Copyright (c) 2026 Martial Systems LLC
"""Two figures: holdout scatter, per-station MAE bars."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import numpy as np

from frzenso.claims import require_clean
from frzenso.config import (
    CORE_STATIONS,
    FIRST_FALL,
    FIXTURE_BARS_SUBTITLE,
    FIXTURE_SCATTER_SUBTITLE,
    LAST_SPRING,
    LIVE_BARS_SUBTITLE,
    LIVE_SCATTER_SUBTITLE,
    MAX_FIGURES,
)
from frzenso.dates import noleap_doy
from frzenso.errors import FigureCapError

_TITLE = {FIRST_FALL: "First fall 32 F", LAST_SPRING: "Last spring 32 F"}


def bar_station_labels(by_st: dict[str, Any]) -> tuple[list[str], list[str]]:
    """City names from CORE_STATIONS. GHCND names like FT WAYNE INTL AP overlap."""
    order: list[str] = []
    labels: list[str] = []
    for sid, city in CORE_STATIONS:
        if sid in by_st:
            order.append(sid)
            labels.append(city)
    return order, labels


def _fmt_mae(v: float) -> str:
    return f"{float(v):.1f}"


def _to_doy(v: Any) -> float:
    if isinstance(v, date):
        return float(noleap_doy(v))
    s = str(v)
    parts = s.split("-")
    if len(parts) == 3 and len(parts[0]) == 4:
        return float(noleap_doy(date(int(parts[0]), int(parts[1]), int(parts[2]))))
    if len(parts) == 2:
        return float(noleap_doy(date(1999, int(parts[0]), int(parts[1]))))
    return float(v)


def _scatter_doys(row: dict[str, Any]) -> tuple[float, float, float, float]:
    if "_obs_date" in row:
        return (
            float(noleap_doy(row["_obs_date"])),
            float(noleap_doy(row["_median_date"])),
            float(noleap_doy(row["_last_date"])),
            float(noleap_doy(row["_ridge_date"])),
        )
    obs = float(row["obs_yday"]) if "obs_yday" in row else _to_doy(row["obs"])
    med = _to_doy(row["median"])
    ly = _to_doy(row["last_year"])
    ridge = _to_doy(row["ridge"])
    return obs, med, ly, ridge


def _cap(n: int) -> None:
    if n > MAX_FIGURES:
        raise FigureCapError(f"this tree stops at {MAX_FIGURES} figures")


def write_scatter(dest: Path, *, fit: dict[str, Any], title: str, subtitle: str) -> Path:
    require_clean(title, source="fig1_title")
    require_clean(subtitle, source="fig1_sub")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = fit["holdout_rows"]
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.6))
    for ax, tgt in zip(axes, (FIRST_FALL, LAST_SPRING)):
        sub = [r for r in rows if r["target"] == tgt]
        quads = [_scatter_doys(r) for r in sub]
        obs = np.array([t[0] for t in quads], dtype=float)
        med = np.array([t[1] for t in quads], dtype=float)
        ly = np.array([t[2] for t in quads], dtype=float)
        ridge = np.array([t[3] for t in quads], dtype=float)
        ax.scatter(obs, med, s=26, c="#64748b", marker="o", label="1991-2020 median", zorder=2)
        ax.scatter(obs, ly, s=22, c="#94a3b8", marker="x", label="last year", zorder=3)
        ax.scatter(obs, ridge, s=28, c="#b45309", marker="+", label="October plus ENSO", zorder=4)
        if obs.size:
            lo = float(np.nanmin([obs.min(), med.min(), ly.min(), ridge.min()]))
            hi = float(np.nanmax([obs.max(), med.max(), ly.max(), ridge.max()]))
        else:
            lo, hi = 1.0, 365.0
        pad = 0.05 * (hi - lo + 1.0)
        ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], color="#0f172a", lw=1.0, label="1:1")
        ax.set_xlabel("observed day-of-year")
        ax.set_ylabel("predicted day-of-year")
        ax.set_title(_TITLE[tgt], fontsize=10)
        ax.legend(fontsize=6, loc="upper left")
    fig.suptitle(title, fontsize=11)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.subplots_adjust(bottom=0.20, top=0.86, wspace=0.28)
    fig.text(0.5, 0.04, subtitle, ha="center", fontsize=8)
    fig.savefig(dest, dpi=130, bbox_inches="tight", pad_inches=0.18)
    plt.close(fig)
    return dest


def draw_bars(fit: dict[str, Any], *, title: str, subtitle: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    by_st = fit["holdout_cores"]["by_station"]
    order, labels = bar_station_labels(by_st)
    by_tgt = (fit.get("holdout_cores") or {}).get("by_target") or {}
    x = np.arange(len(order), dtype=float)
    width = 0.25
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 5.1), sharey=True)
    hi = 1.0
    for tgt in (FIRST_FALL, LAST_SPRING):
        med = [by_st[sid][tgt]["median"]["mae_days"] for sid in order]
        ridge = [by_st[sid][tgt]["ridge"]["mae_days"] for sid in order]
        hi = max(hi, max(med, default=0.0), max(ridge, default=0.0))
    for i, (ax, tgt) in enumerate(zip(axes, (FIRST_FALL, LAST_SPRING))):
        med = [by_st[sid][tgt]["median"]["mae_days"] for sid in order]
        ridge = [by_st[sid][tgt]["ridge"]["mae_days"] for sid in order]
        c0 = ax.bar(x - width / 2, med, width, color="#64748b", label="1991-2020 median")
        c1 = ax.bar(x + width / 2, ridge, width, color="#b45309", label="October plus ENSO")
        ax.bar_label(c0, labels=[_fmt_mae(v) for v in med], fontsize=6, padding=1)
        ax.bar_label(c1, labels=[_fmt_mae(v) for v in ridge], fontsize=6, padding=1)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8, rotation=28, ha="right")
        ax.set_title(_TITLE[tgt], fontsize=10)
        ax.set_ylabel("MAE (days)")
        if i == 1:
            ax.legend(fontsize=7, loc="upper right")
        ax.tick_params(axis="x", pad=2)
        ax.set_ylim(0, hi * 1.32)
        pooled = by_tgt.get(tgt) or {}
        if pooled.get("median") and pooled.get("ridge"):
            ax.text(
                0.02,
                0.98,
                f"pooled Ridge {pooled['ridge']['mae_days']:.2f} vs median {pooled['median']['mae_days']:.2f}",
                transform=ax.transAxes,
                va="top",
                fontsize=7,
            )
    fig.suptitle(title, fontsize=11)
    fig.subplots_adjust(bottom=0.28, top=0.86, wspace=0.18)
    fig.text(0.5, 0.03, subtitle, ha="center", fontsize=8)
    return fig


def write_bars(dest: Path, *, fit: dict[str, Any], title: str, subtitle: str) -> Path:
    require_clean(title, source="fig2_title")
    require_clean(subtitle, source="fig2_sub")
    import matplotlib.pyplot as plt

    fig = draw_bars(fit, title=title, subtitle=subtitle)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, dpi=130, bbox_inches="tight", pad_inches=0.22)
    plt.close(fig)
    return dest


def write_two(log_dir: Path, *, fit: dict[str, Any], live: bool) -> list[str]:
    _cap(2)
    log_dir.mkdir(parents=True, exist_ok=True)
    scatter = write_scatter(
        log_dir / "scatter.png",
        fit=fit,
        title="Holdout first/last 32 F dates",
        subtitle=LIVE_SCATTER_SUBTITLE if live else FIXTURE_SCATTER_SUBTITLE,
    )
    bars = write_bars(
        log_dir / "mae_bars.png",
        fit=fit,
        title="Per-station holdout MAE",
        subtitle=LIVE_BARS_SUBTITLE if live else FIXTURE_BARS_SUBTITLE,
    )
    paths = [scatter, bars]
    _cap(len(paths))
    return [p.name for p in paths]
