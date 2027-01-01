"""Find the bottleneck in a small simulated warehouse (truck to rack).

Trucks -> forklifts -> inspection -> conveyor -> cranes -> storage

Running this file prints the results table and writes:
  results.png     comparison chart
  warehouse.gif   queues building up over one shift
  index.html      updates the data inside the 3D viewer
"""
import json
import random
import re
import statistics as st

import matplotlib.pyplot as plt
import simpy
from matplotlib.animation import FuncAnimation, PillowWriter

# ---- Assumptions (all times in minutes; none are measured data) ----
TARGET = 74              # pallets arriving per hour, on average
PALLETS_PER_TRUCK = 24
N_DOCKS = 4
N_FORKLIFTS = 3          # one forklift stays with each truck
FORKLIFT_MIN = 2.0
INSPECT_MIN = 0.75
CONVEYOR_MIN = 1.0       # travel delay, not a capacity limit
N_CRANES = 4             # one per aisle
CRANE_MIN = 3.0

RUNS = 30
HOURS = 200
T_VALUE = 2.045          # 95% confidence, 29 degrees of freedom; change it if RUNS changes
DEMO_SEED = 9            # a busy shift, chosen to show the queues clearly

SCENARIOS = {
    "Baseline": {},
    "2nd inspection station": {"inspectors": 2},
    "Faster cranes (2.5 min)": {"crane_min": 2.5},
    "Smarter aisle choice": {"smart_aisles": True},
}


def simulate(seed, hours, inspectors=1, crane_min=CRANE_MIN, smart_aisles=False):
    """Run one simulation and return the timestamps of every truck and pallet."""
    env = simpy.Environment()
    docks = simpy.Store(env)
    docks.items = list(range(N_DOCKS))
    forklifts = simpy.Store(env)
    forklifts.items = list(range(N_FORKLIFTS))
    inspect = simpy.Resource(env, inspectors)
    cranes = [simpy.Resource(env, 1) for _ in range(N_CRANES)]
    # Separate random streams, so every scenario sees the same trucks.
    truck_rng, aisle_rng = random.Random(seed), random.Random(seed + 1000)
    trucks, pallets = [], []

    def move_pallet(p):
        with inspect.request() as req:
            yield req
            p["inspect_start"] = env.now
            yield env.timeout(INSPECT_MIN)
        p["inspect_end"] = env.now
        yield env.timeout(CONVEYOR_MIN)
        if smart_aisles:     # shortest crane queue
            a = min(range(N_CRANES), key=lambda i: cranes[i].count + len(cranes[i].queue))
        else:                # random aisle
            a = aisle_rng.randrange(N_CRANES)
        p["aisle"], p["aisle_arrive"] = a, env.now
        with cranes[a].request() as req:
            yield req
            p["crane_start"] = env.now
            yield env.timeout(crane_min)
        p["stored"] = env.now

    def unload_truck(t):
        t["dock"] = yield docks.get()
        t["docked"] = env.now
        t["forklift"] = yield forklifts.get()
        for _ in range(PALLETS_PER_TRUCK):
            p = {"dock": t["dock"], "forklift": t["forklift"], "unload_start": env.now}
            pallets.append(p)
            yield env.timeout(FORKLIFT_MIN)
            p["unload_end"] = env.now
            env.process(move_pallet(p))
        t["left"] = env.now
        yield forklifts.put(t["forklift"])
        yield docks.put(t["dock"])

    def truck_arrivals():
        while True:
            yield env.timeout(truck_rng.expovariate(TARGET / PALLETS_PER_TRUCK / 60))
            t = {"arrived": env.now}
            trucks.append(t)
            env.process(unload_truck(t))

    env.process(truck_arrivals())
    env.run(until=hours * 60)
    return {"trucks": trucks, "pallets": pallets}


def summarize(log, hours):
    """Averages for one run. Pallets still in the system at the end are left out."""
    def gap(start, end):
        return st.mean(p[end] - p[start] for p in log["pallets"] if end in p)
    return {
        "rate": sum("stored" in p for p in log["pallets"]) / hours,
        "inspect": gap("unload_end", "inspect_start"),
        "crane": gap("aisle_arrive", "crane_start"),
        "total": gap("unload_end", "stored"),
    }


def compare():
    """Run every scenario RUNS times and return averages with a 95% interval."""
    table = {}
    for name, cfg in SCENARIOS.items():
        runs = [summarize(simulate(s, HOURS, **cfg), HOURS) for s in range(1, RUNS + 1)]
        row = {k: st.mean(r[k] for r in runs) for k in runs[0]}
        row["ci"] = T_VALUE * st.stdev([r["total"] for r in runs]) / RUNS ** 0.5
        table[name] = row
    return table


BLUE, ORANGE, GRAY, INK, MUTED = "#257de0", "#f47230", "#c9cdd2", "#1a1a1a", "#666666"


def draw_chart(table, path="results.png"):
    names = list(table)
    parts = [("Waiting for inspection", [r["inspect"] for r in table.values()], BLUE),
             ("Waiting for a crane", [r["crane"] for r in table.values()], ORANGE),
             ("Being handled or moved",
              [r["total"] - r["inspect"] - r["crane"] for r in table.values()], GRAY)]
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=150)
    left = [0] * len(names)
    for label, values, color in parts:
        ax.barh(names, values, left=left, height=0.55, color=color,
                edgecolor="white", linewidth=2, label=label)
        for y, (v, l) in enumerate(zip(values, left)):
            if v > 8:
                ax.text(l + v / 2, y, f"{v:.0f}", ha="center", va="center",
                        color=INK if color == ORANGE else "white", fontweight="bold")
        left = [a + b for a, b in zip(left, values)]
    for y, r in enumerate(table.values()):
        ax.text(r["total"] + 1.5, y, f"{r['total']:.0f} ± {r['ci']:.0f} min",
                va="center", color=INK, fontsize=11)
    ax.invert_yaxis()
    ax.set_xlim(0, max(r["total"] for r in table.values()) * 1.18)
    ax.set_xlabel("Average minutes from dock to rack", color=MUTED)
    ax.tick_params(axis="y", length=0, labelsize=11)
    ax.tick_params(axis="x", colors=MUTED)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#dddddd")
    fig.suptitle("Fixing the longest queue helped least", x=0.02, ha="left",
                 fontsize=17, fontweight="bold", color=INK)
    fig.legend(loc="upper left", bbox_to_anchor=(0.01, 0.925), ncol=3, frameon=False)
    fig.text(0.02, 0.015, f"Simulated. Average of {RUNS} runs of {HOURS} hours each, "
             "± 95% confidence interval. Input times are assumed.", fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.88))
    fig.savefig(path)
    plt.close(fig)


def draw_animation(path="warehouse.gif", hours=8, step=2):
    shown = ["Baseline", "2nd inspection station", "Smarter aisle choice"]
    logs = {n: simulate(DEMO_SEED, hours, **SCENARIOS[n])["pallets"] for n in shown}
    never = float("inf")

    fig, axes = plt.subplots(3, 1, figsize=(9, 9), dpi=70)
    fig.subplots_adjust(left=0.04, right=0.97, top=0.85, bottom=0.06, hspace=0.3)
    fig.text(0.04, 0.945, "Where do the pallets wait?", fontsize=21, fontweight="bold", color=INK)
    clock = fig.text(0.97, 0.945, "", fontsize=17, ha="right", color=INK)
    fig.text(0.04, 0.905, "Each square is one waiting pallet. Same trucks in every row.",
             fontsize=12, color=MUTED)
    fig.text(0.04, 0.02, "Simulation of one busy 8-hour shift. Input times are assumed.",
             fontsize=10, color=MUTED)
    rows = []
    for ax, name in zip(axes, shown):
        ax.set_xlim(0, 50)
        ax.set_ylim(-0.8, 6.2)
        ax.axis("off")
        ax.text(0, 5.6, name, fontsize=14, fontweight="bold", color=INK)
        for a in range(N_CRANES):
            ax.text(20.3, 3 - a, f"Aisle {a + 1}", fontsize=10, va="center", color=MUTED)
            ax.plot([23.6, 49.5], [2.5 - a, 2.5 - a], color="#eeeeee", lw=1, zorder=0)
        rows.append((ax.scatter([], [], marker="s", s=46, color=BLUE),
                     ax.scatter([], [], marker="s", s=46, color=ORANGE),
                     ax.text(0, 4.3, "", fontsize=11, color=INK),
                     ax.text(20.3, 4.3, "", fontsize=11, color=INK)))

    def draw(i):
        now = (i + 1) * step
        for (blue, orange, blue_text, orange_text), name in zip(rows, shown):
            waiting = sum(p.get("unload_end", never) <= now < p.get("inspect_start", never)
                          for p in logs[name])
            aisles = [0] * N_CRANES
            for p in logs[name]:
                if p.get("aisle_arrive", never) <= now < p.get("crane_start", never):
                    aisles[p["aisle"]] += 1
            blue.set_offsets([(0.5 + k // 4, 3 - k % 4) for k in range(waiting)] or [(-9, -9)])
            orange.set_offsets([(24.2 + k, 3 - a) for a, n in enumerate(aisles)
                                for k in range(n)] or [(-9, -9)])
            blue_text.set_text(f"Waiting for inspection: {waiting}")
            orange_text.set_text(f"Waiting for a crane: {sum(aisles)}")
        clock.set_text(f"{now // 60}h {now % 60:02d}m")

    FuncAnimation(fig, draw, frames=hours * 60 // step).save(path, writer=PillowWriter(fps=12))
    plt.close(fig)


def update_viewer(path="index.html", hours=8):
    """Write one shift of each policy into the 3D viewer page."""
    def pick(item, keys):
        return [round(item[k], 2) if k in item else None for k in keys]

    data = {}
    for name in ["Baseline", "Smarter aisle choice"]:
        log = simulate(DEMO_SEED, hours, **SCENARIOS[name])
        data[name] = {
            "trucks": [pick(t, ["arrived", "dock", "docked", "left"]) for t in log["trucks"]],
            "pallets": [pick(p, ["dock", "forklift", "unload_start", "unload_end",
                                 "inspect_start", "inspect_end", "aisle", "aisle_arrive",
                                 "crane_start", "stored"]) for p in log["pallets"]],
        }
    with open(path, encoding="utf-8") as f:
        page = f.read()
    line = "const DATA = " + json.dumps(data, separators=(",", ":")) + ";"
    page, n = re.subn(r"^const DATA = .*;$", lambda _: line, page, flags=re.M)
    assert n == 1, "could not find the DATA line in the viewer"
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    results = compare()
    print(f"{'Scenario':<26}{'Stored/h':>9}{'Inspect':>9}{'Crane':>8}{'Dock to rack (min)':>21}")
    for name, r in results.items():
        print(f"{name:<26}{r['rate']:>9.1f}{r['inspect']:>9.1f}{r['crane']:>8.1f}"
              f"{r['total']:>13.1f} ± {r['ci']:.1f}")
    draw_chart(results)
    draw_animation()
    update_viewer()
