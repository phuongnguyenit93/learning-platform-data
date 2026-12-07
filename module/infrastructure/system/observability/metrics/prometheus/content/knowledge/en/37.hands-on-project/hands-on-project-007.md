# Simulating Missing Targets, App Restarts, and Missing Data

## 1. Comprehensive Hands-On Scenario: One Empty Chart, Many Root Causes

You are on call for the `checkout` service. Suddenly the `demo_queue_depth` chart goes blank. Stakeholders ask: did the queue drop to 0, did the app go down, did the app restart, did the exporter stop emitting the metric, or did Prometheus lose discovery of the target altogether? Each of those five explanations implies different business impact, TSDB behavior, and alerting logic.

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, learners operate the full stack from scraping, discovery/relabeling, and label design through PromQL, recording/alerting rules, TSDB, Grafana, and missing-data triage. This chapter's **Comprehensive Hands-On Project** covers: **standing up an isolated lab, injecting each fault deliberately, capturing evidence, and recovering cleanly**.

We test four fault scenarios plus one control:

1. **Target still discovered yet unreachable:** `up=0`; older business samples turn stale.
2. **Application restarts with metrics not ready at startup:** `up` drops temporarily to 0; Counters reset; process-start timestamp updates.
3. **Endpoint still returns HTTP 200 yet omits one Gauge:** `up=1` with metric absent — fundamentally different from Gauge = 0.
4. **Target removed from file service discovery:** no `up` series exists for the target; `up == 0` stays silent.
5. **Zero-value Gauge control:** `up=1` and Gauge genuinely reads `0`, not no-data.

Values shown in this guide are **expected behavior derived from synthetic fixtures**, not logs executed against a production Prometheus cluster.

### Final Deliverables

Learners assemble a mini stack consisting of Prometheus, two Python exporters, JSON file discovery, recording/alerting rules, PromQL and Query API probes, and a `promtool test rules` suite. The final report documents **timelines, query outputs, alert states, instant vs range query differences, and recovery verification**.

## 2. Objectives and PASS Criteria

After this project, learners will be able to:

- Explain `up=1`, `up=0`, and **an absent `up` series**.
- Distinguish zero, absent, stale, Counter resets, exporter 503s, and removed targets.
- Use `absent`, `absent_over_time`, `last_over_time`, `timestamp`, `resets`, `changes`, and `rate` accurately.
- Explain default lookback deltas, staleness markers, and lingering range-vector data.
- Use `file_sd_configs` to remove and restore targets without wiping Prometheus TSDB.
- Check app startup health separately from metrics scrape readiness.
- Design separate alerts for target down, removed target, omitted metric while `up=1`, and Counter resets.
- Build deterministic `promtool` unit tests using `stale` and `_` samples.
- Write a production runbook that never masks no-data as zero and never ignores partial fleet loss.

**Lab PASS criteria:** baseline has two UP targets with queue B = 3; stopping B makes `up=0`; restarting triggers a Counter reset and new start timestamp; omit mode hides the queue metric despite `up=1`; zero mode reports `0`; removing B from file SD erases `up`; unit-test alerts distinguish every state cleanly.

## 3. Architecture, Topology, and Safety Boundaries

```mermaid
flowchart LR
  A["demo-a Python exporter\n:8000 stable"] -->|"scrape 5s"| P["Prometheus :9090"]
  B["demo-b Python exporter\n:8000 fault injection"] -->|"scrape 5s"| P
  F["config/targets.json\nfile_sd_configs"] -->|"target list"| P
  P --> T[("TSDB Head + WAL")]
  T --> R["PromQL + recording/alert rules"]
  R --> UI["Query API / UI / Grafana (optional)"]
```

Both exporters sit inside the Docker Compose network without publishing host ports. Prometheus binds strictly to `127.0.0.1:9090`. The JSON file lists active targets watched by Prometheus `file_sd_configs`.

| Component | Role | Lab Fault Variations |
| --- | --- | --- |
| `demo-a` | Stable control exporter | No fault injection |
| `demo-b` | Target exporter emitting Gauge/Counter/start timestamp | Stop / restart / omit / zero |
| `prometheus` | Scrape, TSDB, alerts | Kept running steadily to isolate causes |
| `targets.json` | Discovery target list | Remove / restore B |
| `rules.yml` | Alerts and recording rules | Unit tests + runtime |
| `scenarios.test.yml` | Fixtures using `stale` and resets | Evaluated via `promtool` |

**Constraints:** use synthetic IDs only, never touch real apps or production metrics. Keep admin and lifecycle APIs off. Never expose exporters to the internet or wipe production/shared volumes. Short `for` durations are solely for lab feedback — calibrate properly before live use.

## 4. State Matrix: Exact Definitions

| State | Target Discovered? | HTTP `/metrics` | `up` | Queue B Instant Query |
| --- | --- | --- | --- | --- |
| Baseline | Yes | 200 + Gauge | 1 | 3 |
| App down | Yes | Connection refused | 0 | Absent after stale |
| Startup not ready | Yes | Temporary 503 | 0 | Absent, then recovers |
| Metric omitted | Yes | 200 without Gauge | 1 | Absent after stale |
| Queue equals 0 | Yes | 200, Gauge = 0 | 1 | 0 |
| B removed from SD | **No** | Not scraped | **No `up` series for B** | Absent/stale |

Treat this table as a **state machine** rather than concluding “the app crashed” every time a chart goes blank. Transitions lag slightly due to scrape intervals, evaluation intervals, and stale handling.

## 5. Staleness and Lookback: Why Old Data Still Lingers

Prometheus instant selectors return the latest sample prior to evaluation time within the lookback window (typically 5m default) **unless a staleness marker terminates the series first**. When a scrape fails, an exporter stops emitting a metric, or discovery removes a target, Prometheus appends staleness markers per version rules.

### Instant Selector

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Once marked stale, instant queries stop returning B's series — returning **neither 0** nor the earlier `3`.

### Range Selector and `last_over_time`

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

Range vectors still contain real historical samples from **before staleness**, because range functions ignore stale markers. Returning `3` here means **3 was seen within the past 5 minutes**, not that the queue is currently 3.

### Caveats

- After removing a target, stale markers may appear roughly one scrape interval later; actions and query results are not instantaneous.
- If Prometheus restarts before writing pending stale markers, lookback can briefly surface prior samples until the lookback delta expires.
- Exporters supplying explicit sample timestamps behave differently; verify `honor_timestamps` and `track_timestamps_staleness` for your version.
- A staleness marker is a special internal **TSDB NaN value**, distinct from a business Gauge emitting `NaN` or `0`.
- An `up=0` target still keeps an `up` series; a removed target leaves `up` **completely absent**.

Reference: https://prometheus.io/docs/prometheus/latest/querying/basics/

## 6. Diagnostic Queries by State

| Goal | PromQL | Interpretation |
| --- | --- | --- |
| Did target B scrape succeed? | `up{job="demo-lab",instance="demo-b:8000"}` | 1 OK, 0 failed, empty removed |
| Only when target B scrape failed | `up{job="demo-lab",instance="demo-b:8000"} == 0` | Misses removed targets |
| Is target B missing completely? | `absent(up{job="demo-lab",instance="demo-b:8000"})` | 1 when instant `up` series is gone |
| Current queue metric on B | `demo_queue_depth{job="demo-lab",instance="demo-b:8000"}` | 0 is a real value; empty is absent |
| Queue metric B instant absent | `absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})` | 1 when no instant match exists |
| Zero queue samples for 2m | `absent_over_time(demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m])` | 1 once whole 2m window is empty |
| Last queue value seen in 5m | `last_over_time(demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m])` | Historical lookback, not proof of live data |
| Counter resets | `resets(demo_events_total{instance="demo-b:8000"}[10m])` | Number of Counter decreases in range |
| Process-start timestamp changes | `changes(demo_process_start_time_seconds{instance="demo-b:8000"}[10m])` | Detects restarts when pre/post samples overlap |

### Two PromQL Traps

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"} or vector(0)
```

Never apply this blindly to fix no-data: it emits an unlabeled `0` series (lacking `instance`), misleading dashboards into displaying “0” while metrics are dead. **Zero is a real measurement**, not a catch-all fallback for telemetry loss.

```promql
time() - timestamp(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Once the queue series turns absent, this expression also turns empty. You cannot calculate “seconds since last seen” via instant `timestamp()` on a vanished series; inspect history via `last_over_time`/`ts_of_last_over_time` (per release) within explicit range bounds.

## 7. Environment Setup

Requires Docker Engine/Desktop, Docker Compose V2, `curl`, and Bash/zsh (or PowerShell with adjusted quoting). Host port `9090` must be available.

```bash
mkdir -p prometheus-missing-data-lab/app
mkdir -p prometheus-missing-data-lab/config
cd prometheus-missing-data-lab
```

```text
prometheus-missing-data-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── targets.json
    ├── rules.yml
    └── scenarios.test.yml
```

Run in an isolated local/dev environment with synthetic data and private endpoints. Never run `down --volumes` or wipe TSDB/WAL folders outside this lab.

## 8. Python Exporter: Counter, Gauge, Process-Start, and Three Queue Modes

Create `app/exporter.py`:

```python
import os
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPLICA = os.getenv("REPLICA", "a")
if REPLICA not in {"a", "b"}:
    raise ValueError("REPLICA must be a or b")

MONOTONIC_START = time.monotonic()
WALL_START = time.time()
STARTUP_DELAY = int(os.getenv("STARTUP_DELAY_SECONDS", "0"))
MODE_PATH = Path("/tmp/demo-queue-mode")
EVENTS_PER_SECOND = 7 if REPLICA == "a" else 11


def current_mode():
    if not MODE_PATH.exists():
        return "normal"
    value = MODE_PATH.read_text(encoding="utf-8").strip()
    return value if value in {"normal", "zero", "omit"} else "normal"


def format_metrics():
    elapsed = max(0, int(time.monotonic() - MONOTONIC_START))
    labels = f'replica="{REPLICA}"'
    rows = [
        "# HELP demo_events_total Synthetic completed events, cumulative.",
        "# TYPE demo_events_total counter",
        f'demo_events_total{{{labels},route="/orders/{{id}}"}} '
        f"{elapsed * EVENTS_PER_SECOND}",
        "# HELP demo_process_start_time_seconds UNIX process start time.",
        "# TYPE demo_process_start_time_seconds gauge",
        f"demo_process_start_time_seconds{{{labels}}} {WALL_START:.3f}",
    ]
    mode = current_mode()
    if mode != "omit":
        depth = 0 if mode == "zero" else 3
        rows.extend([
            "# HELP demo_queue_depth Synthetic queued items.",
            "# TYPE demo_queue_depth gauge",
            f"demo_queue_depth{{{labels}}} {depth}",
        ])
    return ("\n".join(rows) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            body = b"alive\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path != "/metrics":
            self.send_error(404, "Only /metrics or /healthz exists")
            return

        if time.monotonic() - MONOTONIC_START < STARTUP_DELAY:
            body = b"metrics not ready\n"
            self.send_response(503)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        body = format_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Understanding the Three Metrics

`demo_events_total` computes `floor(uptime_seconds) × EVENTS_PER_SECOND`; replica A rises ~7/s, B ~11/s. On process restart, the Counter starts back at 0 (producing a detectable reset when pre/post samples appear in the window). **This is synthetic data, not real HTTP request counts.**

`demo_process_start_time_seconds` is a Gauge storing UNIX startup time. It marks restarts independently of `up`, though while `/metrics` returns 503 it stays unreadable until startup completes.

`demo_queue_depth` supports three modes:

| File State | Exposition | Instant Query Value |
| --- | --- | --- |
| No `/tmp/demo-queue-mode` | Gauge = 3 | Queue is 3 |
| Contents `zero` | Gauge = 0 | Queue is genuinely 0 |
| Contents `omit` | Gauge family omitted | Absent after staleness |

### Two Endpoints with Different Meanings

`GET /healthz` returns 200 immediately once HTTP listens, even during startup delay. `GET /metrics` returns 503 for the initial `STARTUP_DELAY_SECONDS` (20s on B): **a failing scrape does not mean the process died**. In Java/Spring Boot, this mirrors an app process running while `/actuator/prometheus` is still warming up or failing auth/TLS/routing.

### Securing the Fault Toggle

Modes flip via an **in-container file**, never an unauthenticated public HTTP `/toggle-metrics` endpoint that could become a denial-of-observability vector. Restrict container exec access appropriately.

## 9. File Service Discovery JSON: Two Baseline Targets

Create `config/targets.json`:

```json
[
  {
    "targets": ["demo-a:8000", "demo-b:8000"],
    "labels": {
      "service": "checkout",
      "environment": "lab"
    }
  }
]
```

`file_sd_configs` watches JSON/YAML target lists dynamically with `refresh_interval: 5s` as a fallback, enabling simulation of **targets removed from discovery** without restarting Prometheus or touching TSDB.

### Do Not Delete the File to Simulate Removal

To drop B, replace the file contents with **valid JSON listing only A**. An empty, deleted, or malformed file causes fallback caching or discovery errors rather than cleanly removing B. Keep a copy of baseline JSON for restoration.

### Avoiding Target vs Metric Label Collisions

Here `service="checkout"` and `environment="lab"` come from file SD, while the exporter emits `replica` and `route`. Neither side fights over `service`, keeping aggregation clean.

## 10. Prometheus Scrape Config and Simulation Timing

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-lab
    scrape_interval: 5s
    scrape_timeout: 3s
    metrics_path: /metrics
    file_sd_configs:
      - files:
          - /etc/prometheus/targets.json
        refresh_interval: 5s
```

### Timing Parameters

- `scrape_interval: 5s` gives fast visual feedback during lab exercises.
- `scrape_timeout: 3s` caps each scrape wait; stopped containers usually fail connection immediately.
- `evaluation_interval: 5s` triggers rules rapidly for lab interactivity (do not apply blindly to thousands of production rules without sizing).
- `STARTUP_DELAY_SECONDS: 20` on B causes ~4 failed scrapes initially (depending on scheduling alignment).
- `file_sd refresh_interval: 5s` serves as fallback alongside filesystem watches.

Keep `--web.enable-lifecycle` **off**: `file_sd` detects `targets.json` edits automatically without `/-/reload`. Config or rule file changes require explicit `promtool` validation and controlled reload/restart.

## 11. Alerting and Recording Rules: Separating Down, Removed, Omitted, and Reset

Create `config/rules.yml`:

```yaml
groups:
  - name: demo-missing-data
    interval: 5s
    rules:
      - record: demo:events:rate1m
        expr: |
          sum by (service) (
            rate(demo_events_total{job="demo-lab"}[1m])
          )

      - record: demo:observed_targets:count
        expr: |
          count(up{job="demo-lab"})

      - alert: DemoTargetScrapeFailed
        expr: up{job="demo-lab"} == 0
        for: 15s
        labels:
          severity: warning
          scenario: scrape-failure
        annotations:
          summary: "Scrape failed for {{ $labels.instance }}"

      - alert: DemoExpectedTargetMissing
        expr: |
          absent(up{job="demo-lab",instance="demo-b:8000"})
        for: 15s
        labels:
          severity: critical
          scenario: discovery-absent
        annotations:
          summary: "Expected demo-b target is missing"

      - alert: DemoQueueMetricMissingWhileUp
        expr: |
          (up{job="demo-lab"} == 1)
          unless on (job, instance)
          demo_queue_depth{job="demo-lab"}
        for: 15s
        labels:
          severity: warning
          scenario: missing-metric
        annotations:
          summary: "Queue metric missing for {{ $labels.instance }}"

      - alert: DemoCounterResetObserved
        expr: |
          resets(demo_events_total{job="demo-lab"}[5m]) > 0
        for: 0m
        labels:
          severity: info
          scenario: restart
        annotations:
          summary: "Counter reset observed on {{ $labels.instance }}"
```

### Why Four Distinct Alerts?

1. `DemoTargetScrapeFailed` fires strictly on **`up=0`**. Once removed from discovery, the target produces no input for it.
2. `DemoExpectedTargetMissing` checks **one fixed expected lab target**. When B vanishes, `absent(up{...})` yields 1 with labels from exact matchers. Production monitoring derives expectations from authoritative inventories rather than hardcoding Pod names.
3. `DemoQueueMetricMissingWhileUp` triggers only when **`up=1` yet the queue metric disappears**. `unless on(job,instance)` is a **set operation**, ignoring Gauge values — so `Gauge=0` stays silent.
4. `DemoCounterResetObserved` detects numeric Counter drops (caused either by restarts or exporter bugs); cross-check process-start timestamps and deployment logs.

### Caution Before Alerting on Absent Metrics

Event-driven metrics (emitted only when errors occur) may be intentionally absent when idle. In this lab, the contract mandates **`demo_queue_depth` on every healthy scrape**, making omission while UP a real fault. Always classify mandatory vs sparse metrics before deploying `unless` alerts in production.

### No Alertmanager in Compose

Alerts appear in `/api/v1/alerts`, with no email/Slack receivers attached. `for: 15s` requires continuous matches across evaluations; transient drops shorter than `for` stay Pending or never fire.

## 12. Isolated Docker Compose Stack

Create `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: a
      STARTUP_DELAY_SECONDS: "0"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: b
      STARTUP_DELAY_SECONDS: "20"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Important Constraints

- `prom/prometheus:v3.5.0` is a **reproducible lab tag**, not necessarily latest or digest-pinned; check security and compatibility policies in production.
- `depends_on` orders container startup without waiting for `/metrics` readiness. B's 20s 503 warm-up yields `up=0` initially despite running containers.
- Prometheus binds loopback; exporters expose no host `ports` (inspect internally via `docker compose exec`).
- `prometheus-data` is a dedicated named volume; never attach two Prometheus processes to one TSDB path.
- `restart: unless-stopped` respects explicit `docker compose stop demo-b` during down tests until `docker compose start demo-b`.

## 13. Preflight, Startup, and Baseline Observation

Run inside `prometheus-missing-data-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

`promtool check config` validates syntax and scrape configuration; it does **not** prove exporters respond or stale markers behave as desired. Fix any invalid configs before proceeding rather than weakening expectations.

### Start and Wait for Initial Scrapes

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
docker compose logs --tail=40 demo-b
```

Open `http://127.0.0.1:9090/targets`. After B finishes its 20s startup delay, both `demo-a:8000` and `demo-b:8000` reach **UP**. Initial `up=0` during the first 20s demonstrates slow startup rather than misconfiguration.

### Baseline Queries

```promql
up{job="demo-lab"}
```

Expected: two series equal to 1 (A and B).

```promql
demo_queue_depth{job="demo-lab"}
```

Expected: two series equal to 3.

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

Once `[1m]` holds sufficient samples, expect near **18 synthetic events/s** (A ≈ 7, B ≈ 11), with minor rounding/uptime/timing jitter. This is a **synthetic baseline**, not an HTTP throughput benchmark.

### Observation Log Template

| Timestamp | Event | B `up` | Queue B Instant | Last B 5m | Counter Resets |
| --- | --- | --- | --- | --- | --- |
| Post-warmup baseline | No fault | 1 | 3 | 3 | 0 unless restarted |
| Scenario 1 | Stop B | 0 | Empty after stale | May read 3 | Unchanged until restart |
| Scenario 2 | Restart B | 0→1 | Empty→3 | May read 3 | Usually ≥ 1 |
| Scenario 3a | Omit queue | 1 | Empty | May read 3 | Unrelated |
| Scenario 3b | Zero queue | 1 | 0 | 0 | Unrelated |
| Scenario 4 | Remove B from SD | Empty | Empty | Prior 3/0 lingers | History stays in range |

Record **actual UTC timestamps** during execution rather than copying placeholder expectations as verified results.

## 14. Scenario 1 — Stop the Exporter While Keeping Discovery

Confirm both baseline targets are UP and `targets.json` lists A and B. Note baseline `demo_events_total` and `demo_queue_depth` on B.

In the lab folder:

```bash
docker compose stop demo-b
docker compose ps
```

**Do not edit `targets.json` here.** Prometheus still keeps B in file SD and keeps polling `http://demo-b:8000/metrics`.

### Queries After the Next Scrape Cycle

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

Expected: **0** once the scrape fails. Under `/targets`, B stays in **active targets** marked down with a connection error while A remains UP.

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

After staleness marking, returns **empty vector** — neither 0 nor stuck at 3.

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

Still returns **3** while pre-stop samples remain inside the 5-minute window, turning empty once 5+ minutes pass. **Never use `last_over_time` to declare current health.**

### Checking Alerts

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

`DemoTargetScrapeFailed` enters Pending then Firing after `up=0` holds for 15s. `DemoExpectedTargetMissing` stays inactive (`up` still exists at 0). `DemoQueueMetricMissingWhileUp` stays inactive (`up == 1` is false).

### Question to Answer

**Why does `absent(up{instance="demo-b:8000"})` stay empty when container B stops?** Because target B still emits an **`up` sample equal to 0** while remaining configured in scrape discovery. `absent` tests **series presence**, not numeric value.

## 15. Target-Down Timeline: Three Queries That Appear to Conflict

While B is down, evaluate:

```promql
up{job="demo-lab",instance="demo-b:8000"} == 0
```

```promql
absent(up{job="demo-lab",instance="demo-b:8000"})
```

```promql
absent_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m]
)
```

Expected progression:

| Phase | `up==0` | `absent(up)` | `absent_over_time(queue[2m])` |
| --- | --- | --- | --- |
| Immediately after stop, pre-scrape | May be empty | Empty | Empty |
| Post failed scrape + stale marker | B = 0 matches | Empty | Still empty if pre-stop samples fit in 2m |
| > 2m with zero queue samples | B = 0 matches | Empty | Returns 1 |

### Understanding Range Functions

`absent_over_time(metric[2m])` checks whether **any real sample** fell inside the trailing 2 minutes; pre-fault samples keep it empty briefly. Instant `absent(metric)` detects omission faster once staleness hits. Choose between them based on **tolerable detection delay** and whether metrics are sparse.

### Deeper Signals

Check `/api/v1/targets` `lastError`, exporter logs, and readiness checks to separate networking/TLS/auth issues from crashes; `up=0` means **scrape failed**, which covers closed ports, DNS failures, HTTP 401/503, and timeouts equally.

## 16. Scenario 2 — Restarting the App: Startup 503 and Counter Reset

Start from stopped B in Scenario 1 (or `docker compose restart demo-b` once Counter exceeds several hundred so post-restart drops cleanly below pre-restart).

Start the stopped container:

```bash
docker compose start demo-b
docker compose ps
docker compose logs --tail=50 demo-b
```

Because B sets `STARTUP_DELAY_SECONDS=20`:

- HTTP server binds immediately; `GET /healthz` returns 200.
- `GET /metrics` returns HTTP **503** for the first ~20s.
- Prometheus keeps scraping every 5s, holding `up=0` temporarily.
- Once warm-up ends, `/metrics` returns 200, `up` returns to 1, and Counters start back from 0.

### Checking `/healthz` Inside the Container

```bash
docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz").read().decode())'
```

During warm-up, this prints `alive` while Prometheus shows `up=0` — proving **process liveness ≠ metrics scrape readiness**. Production `/healthz` probes must likewise define clear contracts rather than assuming HTTP 200 covers dependencies.

### Queries Detecting the Restart

```promql
demo_process_start_time_seconds{
  job="demo-lab",instance="demo-b:8000"
}
```

Once ready, the UNIX start timestamp increases relative to pre-restart:

```promql
changes(
  demo_process_start_time_seconds{
    job="demo-lab",instance="demo-b:8000"
  }[10m]
)
```

With both pre- and post-restart samples in range, returns **1** (or higher after multiple restarts). Once old samples age past 10m, `changes` returns 0.

### Querying Counter Resets

```promql
resets(
  demo_events_total{job="demo-lab",instance="demo-b:8000"}[10m]
)
```

When the first post-restart scraped Counter value is lower than the last pre-restart value within `[10m]`, expect **≥ 1**. If restarted when old Counters were tiny or if post-warmup increments already exceeded the old count before the first successful scrape, **`resets` misses the restart** — a Counter observation limit, not proof zero restarts happened.

### Distinct from Target Removal

Throughout restarts, B stays in `targets.json` with `up` alternating `0/1`. Use Counter resets, start timestamps, and deployment logs rather than `absent(up{...})` to detect restarts.

## 17. `rate` Across Counter Resets: Using the Right Operator

Lab Counters emit:

```text
demo_events_total{replica="a"} ≈ uptime_seconds * 7
demo_events_total{replica="b"} ≈ uptime_seconds * 11
```

Correct combined throughput query:

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

Applying **`rate` before `sum`** handles resets per source A/B. Brief gaps or under-2-sample windows right around restarts fluctuate; never judge SLAs from one instant sample during rollout.

### A Common Operator Mistake

```promql
delta(demo_events_total{job="demo-lab"}[1m])
```

`delta` targets signed Gauges, not resetting Counters; use `rate` or `increase`. A Counter drop at restart is a reset, not “negative 500 events processed”.

### Why Never `sum` Raw Counters Before `rate`?

When B resets near 0 while A climbs steadily, `sum(demo_events_total)` hides B's drop. Always compute `rate` per series:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Never take a subquery `rate` over summed raw Counters across independently restarting processes.

### Corroborating Restart Evidence

| Signal | Interpretation |
| --- | --- |
| `up` 0→1 | Metrics endpoint failed then recovered |
| `demo_process_start_time_seconds` shifts | New process started (if properly instrumented) |
| `resets(demo_events_total[10m]) > 0` | Counter decreased between scraped points |
| App logs / deployment events | Confirms lifecycle trigger |
| `/api/v1/targets` health / `lastScrape` / `lastError` | Ground-truth scrape status |

Any single signal alone can mislead (e.g., 503 also occurs on auth/config/TLS updates without process restarts).

## 18. App Alive While Metrics Aren't Ready: Calibrating Alerts Properly

In production, HTTP exporters fail scrapes for distinct reasons:

- `503` during JVM warm-up or config loading.
- `401`/`403` from rotated tokens or broken RBAC.
- `404` when `/actuator/prometheus` paths move.
- Timeouts under CPU/GC saturation.
- `200` with malformed OpenMetrics/text exposition.
- `200` with altered metric names under feature flags.

All yield `up=0` or absent metrics yet require **different remediation paths**.

### Startup Alert Hygiene

Lab `up == 0 for: 15s` fires during B's expected 20s startup delay. Production calibrates `for` around readiness gates, startup windows, deployment suppressions, and scrape intervals to cut noise — without silencing alerts so long that real crashes stay suppressed for hours.

### Complementary Probes

Add `blackbox_exporter` or external probes for independent **network/service availability** checks — keeping in mind `/healthz` returning 200 still does not prove `/metrics` returns 200. Combine signals rather than substituting one for the other.

### Kubernetes Context

A Pod may be Running while NotReady; ServiceMonitor/PodMonitor discovery filters vary by `relabel_configs`. Never assume `Pod Running` guarantees Prometheus has an active UP target — verify `/api/v1/targets` and discovery rules directly.

## 19. Scenario 3A — Metric Disappears While Target Remains UP

Once B is back UP with queue = 3, write mode **omit** inside container B:

```bash
docker compose exec demo-b sh -c 'printf omit > /tmp/demo-queue-mode'
```

Python checks the mode file per scrape without restarting, keeping HTTP 200 while **dropping `demo_queue_depth`**, leaving the Counter and process-start Gauge intact.

### Verify Raw Exposition

```bash
docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

`demo_events_total` and `demo_process_start_time_seconds` appear; `demo_queue_depth` **is gone**. Prometheus marks the stale series on the very next scrape.

### PromQL and Alerts

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

Expected: **1**.

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Expected: **empty** after staleness.

```promql
absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Expected: **1** once instant lookup empties. `DemoQueueMetricMissingWhileUp` fires after 15s, while `DemoTargetScrapeFailed` stays quiet (`up=1`).

### Verifying Zero Does Not False-Trigger Missing Alerts

```promql
(up{job="demo-lab"} == 1)
unless on(job, instance)
demo_queue_depth{job="demo-lab"}
```

Returns B's `up` series whenever B is UP without a matching queue series. Because **`unless` ignores Gauge numeric values**, emitting `Gauge=0` removes B cleanly without false alerts.

## 20. Scenario 3B — Gauge Equal to 0: Not Missing Data

Switch mode from `omit` to `zero`:

```bash
docker compose exec demo-b sh -c 'printf zero > /tmp/demo-queue-mode'
```

After the next scrape:

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Expected: **a valid sample equal to 0**, not an empty vector.

```promql
absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Expected: **empty**, since a 0 sample exists. `DemoQueueMetricMissingWhileUp` clears on evaluation.

### Restore Baseline Gauge = 3

```bash
docker compose exec demo-b sh -c 'rm -f /tmp/demo-queue-mode'
```

After one scrape, queue B returns to **3**. Creating or deleting the mode file leaves the Python process running, keeping `demo_process_start_time_seconds` and Counters unreset.

## 21. Comparing `absent`, `absent_over_time`, and `last_over_time` on the Same Gauge

While B is in `omit` mode, run all three:

```promql
absent(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
)
```

```promql
absent_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m]
)
```

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

### Why Three Queries Differ

- Once marked stale, `absent(metric)` immediately returns **1** despite samples existing 1–2 minutes earlier.
- `absent_over_time(metric[2m])` returns **empty** until the entire 2-minute window contains zero real samples.
- `last_over_time(metric[5m])` keeps returning **3** as the **most recent historical sample** in range, not the live queue state.

These do not contradict each other — they ask **three distinct questions**.

### Critical Issue with Sparse Counters and `rate`

When a Counter stops emitting briefly and resumes later, `rate(counter[5m])` continues integrating across remaining points and rebounds on recovery; interpolation across gaps estimates overall slope yet **cannot prove what happened inside blind gaps**. Monitor **source coverage** independently of `rate` arithmetic.

## 22. Scenario 4 — Removing a Target from `file_sd`: No `up` Series Left

Before starting, ensure B is running with queue = 3. Leave container B running; edit only `config/targets.json` to simulate **dropping out of service discovery**.

### JSON Listing Only A

From the lab folder, write a temp file and rename atomically:

```bash
cat > config/targets.next.json.tmp <<'JSON'
[
  {
    "targets": ["demo-a:8000"],
    "labels": {"service": "checkout", "environment": "lab"}
  }
]
JSON
mv config/targets.next.json.tmp config/targets.json
```

`file_sd` watches JSON/YAML updates with 5s fallback refresh. Writing a temp file then renaming avoids Prometheus reading a **half-written JSON file**. On Windows/PowerShell or mounted shares, adapt atomic replacement carefully so valid JSON is always on disk.

### Inspecting Discovery and Queries

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
```

B disappears from **active targets** once file SD reloads. Dropped targets (relabel-filtered) behave separately; deleting from `targets.json` removes it from scrape configuration completely.

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

After staleness handling, returns an **empty vector** — distinct from `up=0` when B stopped.

```promql
up{job="demo-lab",instance="demo-b:8000"} == 0
```

Returns **empty**, proving `up==0`-only alerting is blind to discovery removals.

```promql
absent(up{job="demo-lab",instance="demo-b:8000"})
```

Returns **1**, triggering `DemoExpectedTargetMissing` after `for: 15s`, while `DemoTargetScrapeFailed` stays quiet.

### How Target Removal Hides Real Incidents

Picture someone “clearing a red dashboard” by deleting a failing endpoint from discovery. `up==0` clears, and aggregate SLIs compute over surviving replicas only. **Missing telemetry is not improved performance.** Production relies on expected target counts from Kubernetes Deployments, service registries, CMDBs, or release metadata to alert when `observed < expected`.

## 23. Restoring `file_sd` and Verifying Full Coverage

Re-add B using temp-file + rename:

```bash
cat > config/targets.next.json.tmp <<'JSON'
[
  {
    "targets": ["demo-a:8000", "demo-b:8000"],
    "labels": {"service": "checkout", "environment": "lab"}
  }
]
JSON
mv config/targets.next.json.tmp config/targets.json
```

After file SD reload and scrape:

```promql
up{job="demo-lab"}
```

Expected: 2 series at 1; both `DemoExpectedTargetMissing` and `DemoTargetScrapeFailed` clear.

```promql
demo_queue_depth{job="demo-lab"}
```

Expected: 2 series at 3 (assuming B mode was restored).

### Distinguishing “Target Reappeared” from “Metrics Recovered”

Target B can return to discovery with `up=1` while the Queue Gauge remains missing if `/tmp/demo-queue-mode` still holds `omit`. **Restoring targets is not enough** — verify metric contracts and expected schemas, especially after deploys that might rename metrics or trigger relabel drops.

### Full Post-Recovery Checks

```promql
count(up{job="demo-lab"})
```

Expected: `2`.

```promql
sum(up{job="demo-lab"})
```

Expected: `2` when both are UP. Note that when B is down yet discovered, `sum=1`; when B is removed, `sum=1` as well — so `sum(up)` alone cannot separate down from removed. Pair `count(up)` with expected inventory and explicit absence checks.

## 24. Comprehensive Fault Comparison Matrix

| Query / Signal | B DOWN (still discovered) | B STARTUP 503 | B Omit Queue, UP | B Zero Queue | B REMOVED |
| --- | --- | --- | --- | --- | --- |
| `up{instance="demo-b:8000"}` | 0 | 0 briefly, then 1 | 1 | 1 | Absent |
| `up==0` | Row for B | Row for B briefly | No | No | No |
| `absent(up{...B...})` | Empty | Empty | Empty | Empty | 1 |
| `demo_queue_depth` B | Absent post-stale | Absent, then 3 | Absent | 0 | Absent |
| `absent(queue B)` | 1 | 1 briefly | 1 | Empty | 1 |
| `last_over_time(queue B[5m])` | May read 3 | May read 3 | May read 3 | 0 once fresh sample exists | May read 3 |
| `resets(events B[10m])` | Usually 0 | Usually ≥ 1 on restart | Usually 0 | Usually 0 | History in window |
| `process_start_time` | Absent/stale | New once ready | Unchanged | Unchanged | Absent/stale |
| Down alert | Fires | May fire briefly | No | No | No |
| Expected target missing alert | No | No | No | No | Fires |
| Queue missing while UP alert | No | No during 503 | Fires | No | No |

**Note:** `absent(queue B)=1` for DOWN/STARTUP/REMOVED holds **after staleness handling completes**. Between action and next scrape, prior values remain visible momentarily. This matrix summarizes **post-update steady states**, not millisecond transitions.

## 25. Query API: Saving Evidence Beyond Screenshots

Prometheus HTTP API supports `GET /api/v1/query` and `GET /api/v1/query_range`. Always use `curl -G --data-urlencode` to safely encode PromQL braces, quotes, and matchers:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-lab",instance="demo-b:8000"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=absent(up{job="demo-lab",instance="demo-b:8000"})' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=last_over_time(demo_queue_depth{instance="demo-b:8000"}[5m])' \
  'http://127.0.0.1:9090/api/v1/query'
```

### Reading Responses Accurately

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

This illustrates a valid query matching **zero series at the evaluation timestamp**. `"status": "success"` confirms execution succeeded; `result: []` does **not** mean 0, healthy targets, or syntax failure. When `up=0`, `result` contains a sample `"0"`; when `absent(up)` matches, it contains `"1"`.

### Logging Exact Timestamps

The Query API returns Unix timestamps and **string-encoded** numeric values; record `time` (or `start`/`end`/`step`) and full labels:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-lab"}' \
  --data-urlencode 'start=2026-12-06T09:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:05:00Z' \
  --data-urlencode 'step=5s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Those ISO timestamps are **fixed placeholders** — replace them with UTC bounds surrounding your actual fault injections so `query_range` never returns empty due to wrong dates.

### Supporting Endpoints

```text
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
GET /api/v1/status/buildinfo
```

`/targets` confirms active vs removed targets; `/rules` checks loaded groups and evaluation health; `/alerts` lists Pending/Firing alerts; `/status/config` shows main YAML config (note **dynamic `file_sd` target edits appear in `/targets`, not inside `/status/config`**).

## 26. Writing Deterministic Alerting Rule Tests

Live Docker labs introduce timing jitter around scrapes and manual commands. `promtool test rules` validates alert logic against **deterministic synthetic timelines**, ideal for CI gating.

### Fixture Conventions

- `evaluation_interval: 1m`; samples spaced 1 minute apart.
- `'1x3'` = four samples equal to `1` at `0m, 1m, 2m, 3m`.
- `'0x7'` = eight subsequent samples equal to `0`.
- `stale` = staleness marker terminating active instant matches.
- `_` and `_xN` = missing sample slots.
- `'0+15x5'` = six samples `0, 15, 30, 45, 60, 75`.
- `eval_time: 10m` = rule evaluation at minute 10.

**Never confuse** `stale` with numeric `0`: they produce opposite results under `absent` and `up==0`.

### Required Assertions

| Case | `up` Input | Gauge Input | Expected Alert |
| --- | --- | --- | --- |
| Target DOWN | 1→0 | `stale` after failure | `DemoTargetScrapeFailed` |
| Target REMOVED | 1→`stale`→missing | Ignored | `DemoExpectedTargetMissing` |
| Metric OMITTED | `up=1` | 3→`stale`→missing | `DemoQueueMetricMissingWhileUp` |
| Queue ZERO | `up=1` | Gauge = 0 | Zero missing alerts |
| Counter RESET | `up=1` | Normal queue | `DemoCounterResetObserved` + `resets=1` |

### Why Negative-Only Alert Tests Fail Silently

Checking only `exp_alerts: []` against empty series passes even when alert rules are completely broken. Pair every test group with **positive assertions** verifying exact firing labels/annotations on failure modes, or explicit `0` samples in zero-value controls.

## 27. Creating `scenarios.test.yml` — Testing Target DOWN

Create `config/scenarios.test.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: still-discovered-but-scrape-failed
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x3 0x7'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x3 stale _x6'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: warning
              scenario: scrape-failure
            exp_annotations:
              summary: "Scrape failed for demo-b:8000"
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
    promql_expr_test:
      - expr: 'up{job="demo-lab",instance="demo-b:8000"}'
        eval_time: 10m
        exp_samples:
          - labels: 'up{job="demo-lab",instance="demo-b:8000"}'
            value: 0
```

### Why This Passes Logically

`up` remains present at `0` from minute 4 onward, firing `DemoTargetScrapeFailed`. `DemoExpectedTargetMissing` stays silent because the `up` series still **exists**, and `DemoQueueMetricMissingWhileUp` stays silent because the target is not UP.

This creates the initial single test group; append the next sections under the same `tests:` key rather than duplicating top-level `rule_files` or `tests` keys.

## 28. Adding Metric OMITTED Test While Target Is UP

Append under `tests:` aligned with the previous group:

```yaml
  - name: mandatory-queue-metric-omitted
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x3 stale _x6'
      - series: 'demo_events_total{job="demo-lab",instance="demo-b:8000"}'
        values: '0+11x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: warning
              scenario: missing-metric
            exp_annotations:
              summary: "Queue metric missing for demo-b:8000"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
    promql_expr_test:
      - expr: 'absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
```

**Expected behavior:** `up=1` holds throughout while queue turns stale after minute 4. At minute 10, `absent` yields 1 and missing-metric fires without firing scrape-down alerts.

### Why Assert Alerts Rather Than Expressions Alone?

Expressions can pass while rule `for` holds, added labels, or annotation templates break. `alert_rule_test` validates firing instances and metadata end-to-end; update expectations intentionally alongside approved routing changes rather than stripping assertions.

## 29. Adding Target REMOVED from Discovery Test

Append next group:

```yaml
  - name: expected-target-removed-from-discovery
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x3 stale _x6'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: critical
              scenario: discovery-absent
            exp_annotations:
              summary: "Expected demo-b target is missing"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
    promql_expr_test:
      - expr: 'absent(up{job="demo-lab",instance="demo-b:8000"})'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
```

**Key insight:** the staleness marker removes B from instant `up` selectors. Relying solely on `up==0` makes removing targets **turn dashboards green silently**; `DemoExpectedTargetMissing` catches removal for this fixed lab target.

## 30. Adding Queue ZERO Test Without Triggering False Missing Alerts

A Gauge equal to zero represents an empty queue, **not** missing data.

```yaml
  - name: zero-is-a-present-measurement
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '0x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
    promql_expr_test:
      - expr: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        eval_time: 10m
        exp_samples:
          - labels: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
            value: 0
```

### Why This Empty-Alert Test Is Meaningful

Pairing `exp_alerts: []` with a **positive PromQL assertion** confirming `demo_queue_depth = 0` prevents empty fixtures from passing vacuously, proving **`0` is an active sample** filtered out cleanly by `unless`.

## 31. Adding Counter Reset Test and Arithmetic Proof

Append final group:

```yaml
  - name: counter-reset-after-process-restart
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x10'
      - series: 'demo_events_total{job="demo-lab",instance="demo-b:8000"}'
        values: '0+15x5 0+15x4'
    promql_expr_test:
      - expr: 'resets(demo_events_total{job="demo-lab",instance="demo-b:8000"}[5m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoCounterResetObserved
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: info
              scenario: restart
            exp_annotations:
              summary: "Counter reset observed on demo-b:8000"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
```

### Reading the Values

`'0+15x5'` yields `0, 15, 30, 45, 60, 75` across minutes `0..5`. `'0+15x4'` yields `0, 15, 30, 45, 60` across minutes `6..10`. The `75 → 0` drop at minute 6 falls inside `[5m]` at minute 10, returning **1 reset**. Note numerical resets alone never distinguish restarts from exporter bugs without process-start timestamps and logs.

### Why Never Analyze Counters with `delta`?

`delta` returns negative drops around resets instead of reconstructing total events. Use `rate`/`increase` for throughput and `resets` to count drops, always applying `rate` per series prior to `sum`.

## 32. Running Unit Tests and Debugging Failures

A complete `config/scenarios.test.yml` contains **one** `rule_files`, **one** `evaluation_interval`, and **five test groups** matching Sections 27–31. Since Compose mounts `./config:/etc/prometheus:ro`, run:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/scenarios.test.yml
```

### Expected Result

With matching image version and files, `promtool` prints PASS across all 5 groups. **This is instructional hands-on documentation**; the author has not executed these commands live at runtime.

### Failure Triage Table

| Failure Symptom | Check |
| --- | --- |
| YAML parse error | Duplicate `tests:`, broken indentation, unquoted strings |
| Unexpected labels | Labels synthesized by `absent`/`up`, rule labels, annotation templates |
| Alert never firing | `for` vs `eval_time`; did input stay true continuously? |
| Zero test fires missing | Did Gauge use `0x10` or accidentally `_x10`? |
| Removed test lacks `absent` | `up` stale placement and exact matchers |
| Reset count ≠ 1 | Progression syntax, minute-6 drop, `[5m]` window |
| Runtime lab diverges from unit tests | Scrape jitter/503/startup delays vs deterministic step inputs |
| Unsupported syntax | Match `promtool` version with server release and docs |

**Never edit expected outputs merely to pass tests.** Reconcile version semantics, series labels, timestamps, or rule logic intentionally.

### Key Limitation of Unit Tests

`promtool test rules` simulates **in-memory series** and rule evaluation; it never tests Docker networking, HTTP 503 responses, file watchers, TLS auth, or process lifecycles. **Unit tests and live fault-injection labs complement each other** rather than replacing one another.

## 33. Grafana Dashboard: Separating Source Health from Business Metrics

Optionally wire Prometheus as a Grafana data source once familiar with the Query API; Grafana is optional and all expressions run directly in the Prometheus UI.

| Panel | PromQL / Source | Purpose |
| --- | --- | --- |
| Active targets | `count(up{job="demo-lab"})` | Drops `2 → 1` when B is removed |
| UP targets | `sum(up{job="demo-lab"})` | Drops `2 → 1` on either down or removal |
| Per-instance UP | `up{job="demo-lab"}` | Separates `up=0` from vanished series |
| Expected B absent | `absent(up{job="demo-lab",instance="demo-b:8000"})` | Catches silent discovery removal |
| Queue depth | `demo_queue_depth{job="demo-lab"}` | Separates `0`, `3`, and absent |
| Queue missing while UP | `(up{job="demo-lab"}==1) unless on(job,instance) demo_queue_depth{job="demo-lab"}` | Flags missing mandatory metric on healthy target |
| Last observed queue | `last_over_time(demo_queue_depth{job="demo-lab"}[5m])` | Strictly historical lookback |
| Events/s per instance | `rate(demo_events_total{job="demo-lab"}[1m])` | Reveals resets and gaps |
| Counter resets | `resets(demo_events_total{job="demo-lab"}[10m])` | Correlates with restarts |
| Process start time | `demo_process_start_time_seconds{job="demo-lab"}` | Emitted when exporter responds |
| Alert states | `/api/v1/alerts` or Grafana Alerting | Tracks Pending / Firing / Resolved |

### Never Turn No Data into Zero by Default

Grafana's `null as zero` or `connect null values` renders `demo_queue_depth` as 0 during exporter failures, misleading responders into thinking backlogs cleared. Render telemetry outages cleanly as **No data** beside `up` and expected inventory panels.

### Query Step Is Not Sample Frequency

Setting a 1s panel step while scraping every 5s does not manufacture 1s observations — the engine reuses latest samples inside lookback. Record `scrape_interval`, `evaluation_interval`, `step`, range, data source, and labels whenever comparing Grafana against Prometheus UI.

### Alerting Boundaries

This lab defines Prometheus alerting rules without Grafana-managed alerts or Alertmanager. Before migrating to Grafana Alerting in production, audit no-data handling, rule ownership, evaluation cadence, and routing to avoid duplicate paging.

## 34. Production Alerting That Never “Turns Green by Losing Targets”

### A. Down Alerts Evaluate Active Targets Only

```promql
up{job="checkout"} == 0
```

Once removed from discovery, vanished targets vanish from `up==0`. Anchor alerting to an independent **expected endpoints/replicas source** such as Kubernetes Deployment `desired_replicas`, service registries, CMDBs, or release manifests.

### B. Comparing Observed UP vs Expected Replicas

Suppose inventory exposes:

```text
service_expected_replicas{service="checkout"} 4
```

Evaluate:

```promql
sum by (service) (
  up{job="checkout"}
)
<
on (service)
service_expected_replicas{service="checkout"}
```

This verifies **scrape-success coverage**. If `service_expected_replicas` itself disappears, comparisons turn empty without firing — monitor the inventory source too. This also catches down targets with `up=0`.

### C. Counting Active Targets to Catch Discovery Loss

```promql
count by (service) (
  up{job="checkout"}
)
<
on (service)
service_expected_replicas{service="checkout"}
```

Because `count` includes `up=0`, this measures **discovered targets** vs expected. When **zero targets remain**, `count by(service)` empties too; anchor with `unless`:

```promql
service_expected_replicas{service="checkout"}
unless on (service)
count by (service) (
  up{job="checkout"}
)
```

Pairing both catches partial shrinkage and total fleet disappearance — while still requiring monitoring on the inventory source itself.

### D. Mandatory Metrics vs Event-Driven Metrics

```promql
(up{job="checkout"} == 1)
unless on (job, instance)
checkout_queue_depth{job="checkout"}
```

Use only when a metric **must appear on every healthy scrape**, including zero. Error-only sparse Counters may remain absent intentionally until errors happen; if zero-error series are desired, pre-initialize bounded error labels explicitly.

### E. Counter Resets Are Not Automatically Incidents

`resets` rise during normal rolling deployments as well as crash loops or exporter bugs. Correlate with process-start timestamps, rollout events, Pod restart counts, and traffic rather than paging on every single reset during maintenance windows.

### F. Monitoring the Monitor Itself

A crashed Prometheus instance cannot fire its own self-monitoring alerts. Protect critical production stacks with external/HA meta-monitoring, remote-write partial-response visibility, and expected-source checks — never equating blank dashboards with green services.

## 35. Real-World Causes of Missing Data Outside the Lab

| Symptom | Likely Cause | Verification & Fix |
| --- | --- | --- |
| `up=0`, connection refused | Dead exporter / wrong port | Container/Pod logs, target port |
| `up=0`, HTTP 503 | Warm-up / overload | Startup/readiness logs, `/metrics` |
| `up=0`, HTTP 401/403 | Invalid token/RBAC | Scrape auth/TLS config |
| `up=0`, HTTP 404 | Changed `metrics_path` | Verify `metrics_path` and endpoint |
| `up=0`, timeout | CPU/GC/network stall | `scrape_timeout`, duration, host CPU |
| `up=0`, sample limit exceeded | `sample_limit` too low | Config and `scrape_samples_*` |
| `up=1`, single metric absent | SDK rename / conditional emit | Raw `/metrics`, registry/flags |
| `up=1`, Gauge = 0 | True zero state | Confirm series presence |
| `up` series missing | SD removal / target relabel drop | `/targets`, file/K8s SD rules |
| `up=1`, p95 empty | Missing buckets / sparse samples | Inspect `le`, `_count`, range |
| `rate` dips post-restart | Reset + insufficient samples | `resets`, start time, window |
| Local API OK, remote empty | Remote-write lag / partial store | Receiver, tenant, backend warnings |
| Metric labels shift post-deploy | Old series stale, new identity | Raw labels and release diff |
| Pod Running while `up=0` | Metrics endpoint unready | `/metrics` vs `/healthz` |
| Prometheus OOM | Self-monitoring lost | External/HA meta-monitoring |
| Old values linger too long | Lookback / explicit timestamps | Check timestamps and stale rules |

### `metric_relabel_configs` Dropping Only One Family

Example faulty config:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: '^demo_queue_depth$'
    action: drop
```

Prometheus stays `up=1` and raw `/metrics` still prints the Gauge, yet TSDB drops it — not a Python bug. Compare raw `/metrics`, `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling`, active config, and Query API.

### Discovery Relabel Filtering Bugs

A misconfigured `action: keep` regex on `__meta_kubernetes_namespace` or address removes targets from `activeTargets` just like deleting B from `targets.json`. Inspect service discovery relabel debug panels and expected inventories, not just `up==0`.

### Partial Remote Backend Responses

Across Prometheus HA pairs or Thanos/Mimir stores, partial scrapes or broken HA dedup skew `sum(rate())` up or down. Inspect API warnings, external labels, replica deduplication, tenant headers, and source coverage before concluding traffic dropped.

## 36. Consequences of Missing Data for TSDB, PromQL, and SLOs

### A. Staleness Does Not Erase History

Stale markers hide prior values from instant queries while leaving historical chunks intact until retention expires. `/api/v1/series` still lists past labelsets within range, proving **historical existence, not current health**.

### B. Sparse Counters Leave `rate` Empty

Error-only Counters with too few samples inside `[5m]` leave `rate` empty. Pre-initialize bounded error series at 0 or instrument explicit status counters rather than plastering `or vector(0)` universally.

### C. Dropping a Replica Makes Traffic “Improve” Falsely

With A ≈ 7/s and B ≈ 11/s, losing B drops `sum(rate(demo_events_total[1m]))` from ~18/s to ~7/s once stale samples wash out — **missing observability**, not lower customer demand. Similarly, fleet p95 drops falsely when a slow replica vanishes; report coverage alongside KPIs.

### D. Dropping Distinguishing Labels Causes Collisions

Stripping `instance` or `replica` across identical metric names in relabeling collides distinct series rather than summing them. Keep instance identity intact until `sum by(service)(rate(...))`.

### E. Retention Tweaks Never Fix Missing Exporters

Shortening `--storage.tsdb.retention.time` or deleting WAL/TSDB never forces an app to emit dropped metrics — it destroys forensic evidence. Keep lab TSDB volumes intact across restarts to inspect staleness and history.

### F. Both `increase` and `rate` Depend on Scraped Samples

```promql
sum by (service) (
  increase(demo_events_total{job="demo-lab"}[5m])
)
```

`increase` extrapolates deltas (yielding floats); `rate` returns per-second rates. Both handle resets across available samples, yet **neither recovers blind gaps when a target went completely unscraped**.

### G. Label Drift Masquerades as Missing Metrics

Changing `route="/orders/{id}"` to raw `/orders/123` makes old route series stale, spikes cardinality, and empties route selectors simultaneously. Audit raw `/metrics`, label diffs, and Head series before adding zero fallbacks.

### H. How Missing Data Silences `for` Alerts

An alert's `for` timer requires continuous matching results; if broken telemetry turns the expression empty, pending timers reset and firing alerts resolve prematurely. An error-ratio SLO alert vanishing when an exporter dies is **not recovery** — pair with independent telemetry-health alerts.

## 37. 12-Step On-Call Runbook: “A Metric Disappeared”

### Step 1 — Define Exact Scope

Record service, cluster, environment, data source, metric name, Query API endpoint, time range, labels, and whether users see **zero, empty, NaN, or HTTP errors** — before touching dashboards.

### Step 2 — Check Discovery

Inspect `/api/v1/targets` and `up{job,instance}`. Active targets at `up=0` differ sharply from missing targets; compare against expected inventory.

### Step 3 — Classify Scrape Errors

Check `lastScrape`, `lastError`, scrape duration, HTTP status, auth, TLS, path, and timeouts. `up=0` means scrape failed, not necessarily process crashed.

### Step 4 — Inspect Raw Exporter `/metrics`

Inside authorized networks, curl `/metrics` directly for `HELP`/`TYPE`/labels. Absent raw metrics point to SDK/flags; present raw metrics absent from TSDB point to relabeling or ingest limits.

### Step 5 — Separate Zero from Absent

Run instant Gauge queries per instance: `0` is a real observation, while empty is missing series. Use `absent` and avoid silent null-to-zero panel overrides.

### Step 6 — Compare Current vs Historical

Compare instant queries, `last_over_time(metric[5m])`, and `absent_over_time(metric[2m])`. Lingering historical values never guarantee active emission.

### Step 7 — Check Restarts and Resets

Query `resets(counter[10m])`, `changes(process_start_time_seconds[10m])`, and deployment/container logs; allow multiple scrapes before reading post-restart `rate`.

### Step 8 — Audit Discovery & Relabel Configs

Review file SD, ServiceMonitor/PodMonitor, target `keep`/`drop` rules, `metric_relabel_configs`, and recent diffs. Never delete targets just to silence `up==0`.

### Step 9 — Verify Partial Fleet Coverage

Compare active targets, UP count, and expected replicas. Subset `sum(rate)` and p95 look artificially small when slow or busy replicas disappear.

### Step 10 — Contain and Recover

Restore exporters, discovery entries, or schemas through change control; address 503 readiness/startup delays or TLS/RBAC fixes without deleting WAL/TSDB.

### Step 11 — Verify Full Recovery

Look past `up=1`: confirm mandatory metric presence/types/labels, sufficient samples for `rate`, full inventory match, cleared alerts, and live (non-cached) dashboard updates.

### Step 12 — Document Incident and Prevent Recurrence

Record timeline, scrape interval, staleness transitions, root cause (DOWN / STARTUP / OMITTED / REMOVED / RESET / relabel / remote), SLO impact, recovery steps, owner, and new CI negative test cases.

### Decision Matrix

| Evidence | Priority Diagnosis | Next Check |
| --- | --- | --- |
| B active, `up=0` | Scrape failure | `lastError` / HTTP / logs |
| B active, `up=1`, Gauge absent | Exporter omission / metric relabel | Raw `/metrics` vs TSDB |
| B active, `up=1`, Gauge = 0 | True zero queue | Verify business state if needed |
| B inactive, `absent(up B)=1` | Discovery removal | File SD / K8s inventory |
| New `process_start_time`, Counter reset | Restart or exporter bug | Deployment / startup logs |
| `last_over_time` populated, instant empty | Lingering history, currently absent | Staleness / window bounds |
| `up=1`, `rate` empty | Sparse samples / small window | Metric type / range / scrape cadence |
| Local OK, remote empty | Remote-write / query gap | Backend warnings, tenant, lag |
| `sum(rate)` drops as replica vanishes | Partial observation | Coverage before SLO claims |

## 38. Practice Exercises and Answers

All exercises use synthetic lab metrics; never report these figures as production data.

### Exercise 1 — Three States of `up`

B shows `up=1`, then `up=0`, then `up` disappears. What does each state signify?

**Answer:** `1` = scrape succeeded; `0` = target remains in scrape scope yet failed the latest scrape; absent = no matching instant series (target removed, wrong selector, or stale). Never equate absent with `0`.

### Exercise 2 — Stopping Container Without Editing File SD

`docker compose stop demo-b` runs while `targets.json` still lists B. Expected `up` for B?

**Answer:** `up{instance="demo-b:8000"} = 0` after the failed scrape since B remains discovered. `absent(up B)` stays empty.

### Exercise 3 — Scrape Failure Does Not Prove Process Death

B's `/healthz` returns 200 while `/metrics` returns 503. Is `up B = 0` contradictory?

**Answer:** No. `up` tracks metrics endpoint scraping, not `/healthz` or process existence.

### Exercise 4 — Missing Metric Should Not Become 0

After B omits `demo_queue_depth`, instant queries return empty. Why avoid filling with zero?

**Answer:** Zero asserts an empty queue, while empty signals broken observability; masking it hides telemetry outages behind fake green metrics.

### Exercise 5 — Valid Zero Gauge

In `zero` mode, queue = 0 and `up=1`. What does `absent(demo_queue_depth{instance="demo-b:8000"})` return?

**Answer:** Empty vector — the series exists with sample `0`, and `absent` checks series existence regardless of value.

### Exercise 6 — Metric Omitted While Target UP

`/metrics` returns 200 with Counter and start-time present, missing only the Queue Gauge. Which alert fires?

**Answer:** `DemoQueueMetricMissingWhileUp` after `for`, via `(up==1) unless on(job,instance) demo_queue_depth`; `DemoTargetScrapeFailed` stays silent.

### Exercise 7 — `stale` vs Zero in `promtool`

What does `values: '1x3 stale _x6'` mean for `up`?

**Answer:** Samples equal `1` at `0..3m`, a `stale` marker at `4m`, and missing samples at `5..10m` — unlike `'1x3 0x6'` which injects real zero values.

### Exercise 8 — `absent_over_time` Lag

Queue was omitted 30 seconds ago; `absent(queue)` returns 1 while `absent_over_time(queue[2m])` returns empty. Why?

**Answer:** Pre-omission samples still fall inside the 2-minute range; `absent_over_time` returns 1 only once the full `[2m]` window holds zero real samples.

### Exercise 9 — `last_over_time` Still Reads 3

Queue has been absent for 1 minute while `last_over_time(queue[5m])` reads `3`. Is the live queue 3?

**Answer:** No — that is the most recent **historical** sample inside `[5m]`, not current status.

### Exercise 10 — Removed Target and Down Alert

B is removed from file SD while its container stays running. Why does `up B == 0` stay silent?

**Answer:** No active `up` sample exists to equal `0`. Catch this via `absent(up{job="demo-lab",instance="demo-b:8000"})` or expected-target inventory comparisons.

### Exercise 11 — API Success with Empty Result

The Query API returns `status="success", resultType="vector", result=[]`. Does that equal 0?

**Answer:** No. It means the query executed validly with zero matching instant samples — distinct from both a `"0"` sample and syntax/HTTP errors.

### Exercise 12 — Empty `time() - timestamp(metric)`

Why does `time() - timestamp(demo_queue_depth{instance="demo-b:8000"})` return empty once the series turns stale?

**Answer:** `timestamp(metric)` requires a matching instant series; an empty selector propagates empty. Inspect historical age via bounded range queries instead.

### Exercise 13 — Verifying Process Restarts

B's start timestamp shifted and its Counter dropped. Which two PromQL functions detect this?

**Answer:** `changes(demo_process_start_time_seconds[10m])` and `resets(demo_events_total[10m])`, corroborated by container/deployment logs.

### Exercise 14 — `resets = 0` Despite a Real Restart

Why might `resets(counter[5m])` still return 0 after a restart?

**Answer:** If either pre-restart or post-restart samples miss the window, or if post-restart increments surpass the pre-restart sample before the first scrape catches them, no numeric decrease appears.

### Exercise 15 — `delta` vs `rate` on Counters

Across resetting Counters A and B, write the total throughput query.

**Answer:**

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

`rate` runs before `sum` so each series's resets are resolved cleanly; `delta` misreads resets.

### Exercise 16 — Baseline Events/s

A climbs ~7/s and B climbs ~11/s. Expected baseline `sum(rate)`?

**Answer:** Near **18 synthetic events/s**, subject to uptime integer rounding, scrape jitter, and rate extrapolation.

### Exercise 17 — Only Replica A Left

After B stays down, total `sum(rate)` drops from 18/s to ~7/s. Did real customer traffic drop?

**Answer:** No — B's telemetry is missing. Verify target coverage and source completeness before drawing traffic conclusions.

### Exercise 18 — `count(up)` vs `sum(up)`

When B is down: `count(up)=2`, `sum(up)=1`. When B is removed: `count(up)=1`, `sum(up)=1`. Key takeaway?

**Answer:** `sum(up)` alone cannot distinguish down from removed; combine `count(up)`, per-instance `up`, `/targets`, and expected inventory.

### Exercise 19 — Stopped Container Is Not Discovery Removal

Someone stops container B without touching file SD and claims they tested discovery removal. Correct?

**Answer:** No — stopping the container tests scrape failure (`up=0`). Discovery removal requires updating the target list validly so Prometheus stops discovering B.

### Exercise 20 — Temp File + Rename for JSON Updates

Why write `targets.next.json.tmp` then rename to `targets.json`?

**Answer:** Prevents Prometheus's file watcher from reading partially written invalid JSON; keep baseline backups to restore cleanly.

### Exercise 21 — Counter Reset Fixture Notation

In `'0+15x5 0+15x4'` at `interval: 1m`, when does the reset occur?

**Answer:** Minutes `0..5` read `0, 15, 30, 45, 60, 75`; minute 6 drops back to `0`, creating a `75 → 0` reset at minute 6 detected by `resets(counter[5m])` at minute 10 (`= 1`).

### Exercise 22 — Does `up == 0` Catch Removed Targets?

A sole alert checks `up == 0`. A target vanishes from discovery and the alert clears. Has the target recovered?

**Answer:** No — the alert is blind to absent targets. Pair with `absent(up{...})` or discovered-vs-expected inventory counts.

### Exercise 23 — Missing Data from `metric_relabel_configs`

Raw `/metrics` prints `demo_queue_depth` and `up=1`, yet the Query API lacks the Gauge. What should you inspect?

**Answer:** `metric_relabel_configs`, sample drop counters, metric/label transforms, and TSDB ingestion limits rather than editing the healthy exporter first.

### Exercise 24 — Sparse Counters Leaving `rate` Empty

A Counter has only one sample inside `[1m]`. What does `rate` return?

**Answer:** Empty vector — computing rate requires at least two samples. Never mask empty throughput with `0` without checking readiness.

### Exercise 25 — Entire Job Lost from Discovery

An expected 4-replica service emits zero `up{job="checkout"}` series. Why might `count by(service)(up) < expected` stay silent?

**Answer:** With zero matching inputs, `count by(service)` returns empty rather than `0`, making `<` return empty too. Anchor assertions on `service_expected_replicas unless on(service) count by(service)(up)` and monitor the inventory source.

### Exercise 26 — Fake Latency Improvement When Slow Replica Vanishes

Fleet p95 drops right after slow, high-traffic replica B is removed from discovery. Real speedup?

**Answer:** No — the quantile reflects **only the remaining scraped subset**; verify fleet coverage and sample counts before claiming gains.

### Exercise 27 — Using `last_over_time` for Availability Alerts

`last_over_time(queue[5m])` reads `3` while the exporter is down. Should an alert declare “queue still healthy”?

**Answer:** No — it reports historical samples, not active emission. Rely on `up`, `absent`, and expected inventory.

### Exercise 28 — Testing Both Zero and Absence in `promtool`

Why is `exp_alerts: []` insufficient for the Gauge-zero test without asserting `demo_queue_depth = 0`?

**Answer:** Completely empty fixtures or disabled rules also pass empty-alert checks; asserting `demo_queue_depth = 0` verifies zero is a **real active sample**.

### Exercise 29 — Diagnosing Startup 503 Noise

An app takes 20s to ready `/metrics` post-restart under 5s scrapes and `for: 15s` down alerts. Can it fire briefly?

**Answer:** Yes, depending on scrape/evaluation alignment — calibrate `for` against startup readiness contracts and operational risk without disabling down alerts indefinitely.

### Exercise 30 — Writing the Complete Runbook

Outline at least 10 triage steps when a dashboard suddenly shows “No data” post-rollout.

**Answer:** (1) Log metric, query, window, and source; (2) separate zero, empty, and NaN; (3) inspect `/targets` vs expected inventory; (4) check `up=0` vs absent `up`; (5) check `lastError`, HTTP status, auth, TLS, path, timeouts; (6) curl raw `/metrics`; (7) check `metric_relabel_configs` and ingest limits; (8) check staleness via instant vs range queries; (9) inspect `process_start_time` and Counter resets; (10) verify fleet/SLO traffic coverage; (11) restore exporter/discovery/schema under change control; (12) confirm live alerts, rules, and fresh samples; (13) document timeline/evidence; (14) add CI negative tests.

## 39. Hands-On Checklists, Evaluation, and Operationalizing Knowledge

### A. Safety and Environment Preparation

- [ ] Docker Engine and Compose V2 functional; loopback port `127.0.0.1:9090` free.
- [ ] Isolated lab folder `prometheus-missing-data-lab` created with no production volumes attached.
- [ ] Zero credentials, PII, real request IDs, or customer data inside exporter metrics.
- [ ] Exporters keep ports unexposed publicly; Prometheus binds strictly to loopback.
- [ ] Admin, snapshot-delete, and lifecycle-reload APIs stay disabled.
- [ ] Baseline `targets.json` backed up for restoration.
- [ ] `docker compose config` passes cleanly.
- [ ] `promtool check config` and `check rules` run on matching lab image/version.
- [ ] `demo-a`/`demo-b` exporters use Python stdlib with no external SDKs needed.
- [ ] Faults touch strictly lab containers and discovery files.

### B. Baseline and Metric Contract

- [ ] Post-warmup `up{job="demo-lab"}` shows two instances equal to 1.
- [ ] `/api/v1/targets` lists A and B active and UP.
- [ ] `demo_queue_depth` returns two series equal to 3.
- [ ] `demo_events_total` climbs by uptime (~7/s on A, ~11/s on B).
- [ ] `demo_process_start_time_seconds` tracks process start steadily during uptime.
- [ ] `/metrics` includes accurate HELP/TYPE headers for Counter, Gauge, and start time.
- [ ] `replica` emitted by exporter, `job`/`instance`/`service` attached by Prometheus without label collision.
- [ ] `demo_queue_depth` documented as a **mandatory metric**, including value `0`.
- [ ] Raw HTTP `/metrics` verified alongside PromQL, not Grafana alone.
- [ ] Query timestamps and observation intervals logged clearly.

### C. Scenario 1 — Target DOWN Yet Still Discovered

- [ ] Pre-stop baseline snapshot recorded for B.
- [ ] `docker compose stop demo-b` stops strictly the lab exporter.
- [ ] `targets.json` keeps B unchanged in this scenario.
- [ ] `/targets` keeps B active with health DOWN and `lastError`.
- [ ] `up{instance="demo-b:8000"}` turns 0 after failed scrape.
- [ ] `absent(up{instance="demo-b:8000"})` stays **empty** while `up=0` exists.
- [ ] Instant `demo_queue_depth` clears after staleness marking.
- [ ] `last_over_time(queue[5m])` reads 3 temporarily (recognized as historical).
- [ ] `DemoTargetScrapeFailed` enters Pending/Firing after `for`.
- [ ] `DemoExpectedTargetMissing` does not fire while target stays active.
- [ ] `DemoQueueMetricMissingWhileUp` stays silent while B `up=0`.

### D. Scenario 2 — Restart and Startup 503

- [ ] `docker compose start demo-b` from stopped (or `restart` from running).
- [ ] `/healthz` returns 200 immediately while process listens.
- [ ] `/metrics` returns 503 across `STARTUP_DELAY_SECONDS=20`.
- [ ] `up` recovers `0 → 1` once metrics ready.
- [ ] `demo_process_start_time_seconds` on B updates after restart.
- [ ] `changes(start_time[10m]) >= 1` when pre/post samples remain in range.
- [ ] `resets(demo_events_total[10m]) >= 1` when Counter drop is scraped.
- [ ] Understood why `resets=0` never guarantees zero restarts occurred.
- [ ] `rate` applied per source before `sum` to catch resets cleanly.
- [ ] `delta(counter)` never used for throughput across resets.
- [ ] Fresh Counter/Gauge samples verified before claiming baseline recovery.
- [ ] Startup alert behavior logged rather than equating every brief `up=0` with a crash.

### E. Scenario 3 — OMITTED vs ZERO

- [ ] Prior to omit, B is UP with queue = 3.
- [ ] `/tmp/demo-queue-mode` set to `omit` strictly inside container B.
- [ ] Raw `/metrics` returns 200 with Counter/start-time present and Queue Gauge absent.
- [ ] `up B = 1` while instant queue empties after staleness.
- [ ] `absent(queue B) = 1`.
- [ ] `DemoQueueMetricMissingWhileUp` fires after `for`.
- [ ] `DemoTargetScrapeFailed` stays quiet (`up=1`).
- [ ] `absent_over_time(queue B[2m])` returns 1 once entire 2m window empties.
- [ ] `last_over_time(queue B[5m])` recognized as historical sample only.
- [ ] Switch to `zero` mode; instant queue reports **`0`**.
- [ ] `absent(queue B)` turns empty at Gauge = 0; missing alert clears.
- [ ] Delete mode file; Gauge returns to `3` without process restart.
- [ ] Null-to-zero panel overrides avoided so true Gauge absence stays visible.

### F. Scenario 4 — Target REMOVED from File SD

- [ ] Restore running B before editing targets.
- [ ] Write valid A-only JSON via temp-file + rename without truncation.
- [ ] `file_sd_configs` reloads; `/targets` removes B from active targets.
- [ ] Instant `up B` turns empty post-staleness (not zero).
- [ ] `up B == 0` yields empty, showing down-only alert blind spot.
- [ ] `absent(up B) = 1` once absent from active instant set.
- [ ] `DemoExpectedTargetMissing` fires after `for`.
- [ ] `DemoTargetScrapeFailed` stays quiet for vanished target.
- [ ] `sum(up)` paired with `count(up)` to separate removed vs down.
- [ ] Restore A/B baseline JSON via temp-file + rename.
- [ ] `/targets` shows A and B active/UP with Queue Gauge present on B.
- [ ] Never remove targets from SD simply to silence `up==0`.

### G. PromQL, API, and Staleness Semantics

- [ ] Clearly separate `up=1`, `up=0`, and absent `up`.
- [ ] Clearly separate `Gauge=0` samples from empty vectors.
- [ ] `absent(metric)` understood as instant absence, not zero value.
- [ ] `absent_over_time(metric[2m])` checks **zero samples across full window**.
- [ ] `last_over_time(metric[5m])` gives historical samples only, never current proof.
- [ ] `timestamp(metric)` understood to return empty on empty series.
- [ ] Staleness markers distinguished from business `NaN` values.
- [ ] Explicit-timestamp lookback and missing stale behavior checked per Prometheus release.
- [ ] `rate`/`increase` never mistaken for recovering missed events across blind gaps.
- [ ] API `result: []` understood as valid empty result, not zero.
- [ ] Query API invoked with `--data-urlencode` logging timestamps, labels, and status.
- [ ] `/targets`, `/rules`, `/alerts`, and `/status/config` used properly.

### H. Alert Rules and Deterministic Tests

- [ ] `DemoTargetScrapeFailed` monitors `up==0` with `for`.
- [ ] `DemoExpectedTargetMissing` catches removed target B.
- [ ] `DemoQueueMetricMissingWhileUp` catches absent queue while `up=1`.
- [ ] `DemoCounterResetObserved` uses `resets` without equating resets directly with failures.
- [ ] `promtool test rules` includes all five groups: DOWN, OMITTED, REMOVED, ZERO, RESET.
- [ ] Fixture `stale` never swapped with `0`, and `_` never treated as numeric zero.
- [ ] DOWN test asserts firing alert + `up=0`.
- [ ] OMITTED test asserts missing-metric alert + `absent(queue)=1`.
- [ ] REMOVED test asserts expected-target alert + `absent(up)=1`.
- [ ] ZERO test asserts `Gauge=0` sample + empty missing alerts.
- [ ] RESET test asserts `resets=1` + exact alert metadata.
- [ ] Unit tests run on matching `promtool` version without editing expected outputs to hide failures.
- [ ] Recognized unit fixtures do not test HTTP 503s, networking, or file watchers.

### I. Production and Operations

- [ ] Expected target inventory/controller monitored independently.
- [ ] Telemetry health alerts decoupled from business SLO alerts.
- [ ] Mandatory metrics documented; sparse event metrics excluded from false missing alerts.
- [ ] Zero never forced to disguise missing telemetry as healthy.
- [ ] Dropping traffic/p95 due to missing replicas never reported as improvement.
- [ ] Runbook covers 401/403, 404, 503, timeouts, relabeling, discovery, and remote write.
- [ ] Process start times, rollout timelines, and Counter resets tracked together.
- [ ] External/HA monitoring watches Prometheus health itself rather than self-scrape alone.
- [ ] CI regression checks protect metric naming/label contracts across SDK upgrades.
- [ ] Before/after evidence logged with windows, API outputs, and alert states.
- [ ] Never wipe TSDB/WAL or shrink retention to “fix” missing metrics.
- [ ] Lab stopped via `docker compose down`, keeping volumes if history is needed.

## 40. Official Resources, Submission, and Conclusion

### Prometheus Docs on Missing Data and PromQL

- **Querying Basics — instant/range vectors, lookback, and staleness:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Query Functions — `absent`, `absent_over_time`, `last_over_time`, `resets`, `changes`, `rate`, `increase`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Query Operators — set operators `and`/`or`/`unless` and vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Metric Types — Counter, Gauge, and Histogram semantics:** https://prometheus.io/docs/concepts/metric_types/
- **Data Model — time-series identity and labelsets:** https://prometheus.io/docs/concepts/data_model/
- **Jobs and Instances — target labels and `up` semantics:** https://prometheus.io/docs/concepts/jobs_instances/
- **HTTP API — instant/range queries, `/targets`, `/rules`, `/alerts`, config status:** https://prometheus.io/docs/prometheus/latest/querying/api/

### Configuration, Discovery, and Unit Tests

- **Prometheus Configuration — `file_sd_configs`, `metrics_path`, `scrape_interval`/`timeout`, relabeling:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Unit testing for rules — `promtool test rules`, `input_series`, `stale`, `_`, `promql_expr_test`, `alert_rule_test`:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Alerting rules — `for`, labels, annotations, evaluation:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Recording rules — rule groups, expressions, validation:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Storage — TSDB Head, WAL, retention, historical blocks:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Security Model — protecting query/admin endpoints:** https://prometheus.io/docs/operating/security/

### Grafana, Kubernetes, and Application Integrations

- **Grafana Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Alerting — no-data/error handling:** https://grafana.com/docs/grafana/latest/alerting/
- **Kubernetes probes — liveness/readiness/startup:** https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- **Spring Boot Actuator/Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Docker Compose reference:** https://docs.docker.com/compose/

### Version Notes Before Live Deployment

Examples pin `prom/prometheus:v3.5.0` and Python stdlib for lab reproducibility rather than recommending them universally for production. Before deploying to live environments:

1. Check exact Prometheus builds via `prometheus_build_info` and `/api/v1/status/buildinfo`.
2. Review release docs/flags — notably `lookback_delta`, `track_timestamps_staleness`, file SD reload behavior, and sample types.
3. Run `promtool` matching your server binary version.
4. Audit active `scrape_config`, `/targets`, discovery filters, and source inventories.
5. Do not assume exporters injecting explicit timestamps share identical staleness mechanics with timestamp-less scrapes.
6. Separate exporter omission (absent in raw `/metrics`) from relabeling/remote-write gaps (present raw, absent TSDB).
7. Calibrate `for` holds and deployment silences carefully rather than copying the lab's 15s durations.
8. Never substitute `last_over_time` of a Gauge for `up` or target coverage in availability SLOs.

### Learner Final Report Template

| Scenario | Fault UTC Time | Expected State | Observed Query/API Evidence | Alert State | Restore Evidence | PASS/FAIL |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline A/B | ... | Both `up=1`; queue=3 | Paste query output + timestamp | No alerts | N/A | ... |
| B DOWN | ... | B `up=0`, queue stale | `/targets` + `up` / `last_over_time` | Down Pending/Firing | Start B, verify metrics | ... |
| B STARTUP | ... | `/healthz` 200, `/metrics` 503→200 | `up` 0→1, start-time/reset | Down may briefly fire | B ready, Counter samples | ... |
| B OMIT | ... | `up=1`, queue empty | Raw metrics + `absent(queue)` | Queue missing Firing | Normal mode / queue=3 | ... |
| B ZERO | ... | `up=1`, queue=0 | Raw Gauge 0, `absent` empty | Missing alert quiet | Normal mode / queue=3 | ... |
| B REMOVED | ... | B `up` absent | File SD + `/targets` + `absent(up)` | Target missing Firing | Restore JSON, A/B UP | ... |
| `promtool` fixtures | ... | 5 groups PASS | Commands and exit code | Label/annotation checks | N/A | ... |

**Never mark `PASS` before actually running the commands.** When timing variance causes minor offsets, record the **deviation and reason** rather than deleting evidence.

### Safe Lab Shutdown

Before shutting down, restore A/B in `targets.json` and delete B's `/tmp/demo-queue-mode` file so the next run begins cleanly at baseline:

```bash
docker compose exec demo-b sh -c 'rm -f /tmp/demo-queue-mode'
docker compose ps
docker compose down
```

By default `docker compose down` stops containers and removes the Compose network while **preserving named volume** `prometheus-data`. To start fresh later, spin up a separate Compose project or clean only the **exact lab volume after confirming ownership and retention needs**. Never delete WAL/TSDB in production.

### Key Takeaways

1. **`up=0` means scrape failed on a discovered target; absent `up` means no active `up` series matches.**
2. **Gauge `0` ≠ absent metric.** Zero carries real business meaning; missing telemetry is an observability outage.
3. **Staleness markers stop instant queries from returning old values**, while range queries still read historical samples inside the window.
4. **`last_over_time` surfaces last historical observations**, never live source emission.
5. **`absent` detects instant gaps faster than `absent_over_time` in many cases**, subject to window rules and metric contracts.
6. **App alive ≠ metrics ready.** Startup HTTP `/metrics` 503s yield `up=0` even while `/healthz` returns 200.
7. **Counter resets ≠ negative traffic**, and `resets=0` never proves zero restarts across sparse scrapes.
8. **Target removal silences `up==0` alerts**, requiring expected inventories beyond observed targets.
9. **`promtool` fixtures and live fault injection test two distinct layers** that complement rather than replace each other.
10. **Incident reports must track source coverage beside KPIs**, never accepting fake green charts caused by missing replicas or metrics.

**Conclusion:** **“Simulating Missing Targets, App Restarts, and Missing Data”** turns isolated concepts across scraping, discovery, TSDB, PromQL, and alerting into one verifiable triage workflow. Target DOWN, startup 503s, omitted Gauges while `up=1`, zero-value Gauges, and targets dropped from discovery **must never be conflated under one alert rule or masked by `or vector(0)`**. By combining **`up`, `absent`, `absent_over_time`, `last_over_time`, `resets`, process-start Gauges, the Targets API, and expected inventories**, engineers isolate root causes cleanly, protect historical accuracy, and restore observability without sacrificing truth for clean-looking dashboards.
