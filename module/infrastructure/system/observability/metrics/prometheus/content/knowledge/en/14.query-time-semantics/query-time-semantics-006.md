# Staleness Signals When a Target Disappears or Stops Emitting a Metric

## 1. The problem: seeing a chart line does not mean data is still fresh

In the **Query Time Semantics** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a problem that easily misleads operators is when an exporter stops emitting a metric or a target is dropped from service discovery, yet Grafana still shows an old data line over the selected time range. Conversely, after a single failed scrape, an instant query can suddenly return **No data** for a business metric even though prior data remains in TSDB.

In Prometheus, at least four events must be distinguished:

1. **Scrape failure**: the target is still managed, yet the endpoint does not return a valid scrape; Prometheus generates `up=0`.
2. **Metric omitted from a successful scrape**: the exporter still returns valid HTTP/metrics, `up=1`, yet a previously present business series is no longer emitted.
3. **Target vanishes from discovery or is dropped by relabeling**: Prometheus stops managing the target; once staleness is processed, that target's `up` series is also no longer current.
4. **No new samples or unusual explicit timestamps**: queries must rely on lookback rules, timestamps, and how staleness is tracked, not solely on HTTP status.

**Core message:** Prometheus stores **sample history** and serves **current values at query time** via two different mechanisms. A series still queryable in a **range vector** may not appear in an **instant vector**. A value of 0 is likewise not equivalent to absence.

After this lesson, you can:

- Explain **evaluation timestamp**, **lookback delta**, **stale marker**, and their relationship to instant/range queries.
- Recognize the differences between `up=0`, absent `up`, absent business metric, and aged samples.
- Use `timestamp()`, `time()`, `absent()`, `absent_over_time()`, `present_over_time()`, `last_over_time()`, `count_over_time()`, and `offset` with accurate semantics.
- Deploy a Docker Compose lab reproducing sequentially: normal scrapes, single-metric omission, HTTP 503, and removing a target from file SD.
- Design alerting rules against expected inventory sources, distinguish lost telemetry from value 0, and read Grafana graphs without being misled by history.

## 2. Data types and timestamps in PromQL

Prometheus organizes data into **time series** by metric name and label set; each sample has a timestamp and value. In PromQL, two common selection modes must be understood:

| Selection type | Example | What does it fetch? |
| --- | --- | --- |
| **Instant vector selector** | `demo_processed_total{job="demo"}` | A matching value selected **at one evaluation timestamp**, based on the latest sample and lookback/staleness rules |
| **Range vector selector** | `demo_processed_total{job="demo"}[5m]` | Actual samples falling within the **5-minute window** ending at the evaluation timestamp |

These two types yield different results when a metric stops being emitted. For instance, if a counter had samples 45 seconds ago and was then marked stale, an instant selector at the current time may **return an empty vector**, whereas `count_over_time(metric[5m])` still sees the previously collected samples.

### Instant query vs range query HTTP API

- `/api/v1/query` evaluates an expression at **a single timestamp** (defaulting to server processing time if `time` is omitted).
- `/api/v1/query_range` evaluates an expression at multiple timestamps spaced by `step` from `start` to `end`.
- **The range query API does not mean every selector inside is a range vector**. Each point on a graph is an independent PromQL evaluation at its corresponding timestamp.
- `step=30s` is only the spacing between **query evaluations**; it **does not create extra scrape samples** and does not alter `scrape_interval`.

For example, if a Grafana datasource plots:

```promql
up{job="checkout"}
```

over 6 hours, it does not ask Prometheus "current `up` and stretch it across 6 hours". It asks for `up` at multiple points in time over 6 hours. Thus the graph can show historical `up=1` segments even if the target **has already been removed**.

### Three timestamps commonly conflated

| Timestamp | Meaning | Example |
| --- | --- | --- |
| **Scrape time** | Timestamp when a sample was fetched/recorded, when the exporter sends no explicit timestamp | 10:00:15 |
| **Evaluation time** | Timestamp when PromQL computes a result | 10:00:22 |
| **Dashboard visible range** | Time span and resolution requested by Grafana | 09:00–10:00, step 30s |

To tell whether a chart line describes **current state**, do not look only at the Y-axis. Check the **latest sample timestamp**, target status, and instant query result at the current time.

## 3. Lifecycle model of a target and the series it emits

```mermaid
flowchart TD
    A["Inventory / service discovery"] --> B{"Target kept<br/>after relabel?"}
    B -->|No| C["No active target<br/>no scrape"]
    B -->|Yes| D["Active target"]
    D --> E{"Scrape succeeded?"}
    E -->|No| F["up = 0<br/>old metrics may go stale"]
    E -->|Yes| G["up = 1"]
    G --> H{"Exporter still emits metric M?"}
    H -->|Yes| I["Series M has new samples"]
    H -->|No| J["Old series M marked stale<br/>per Prometheus rules"]
    C --> K["Old target/series staleness handled<br/>may have delay when target removed"]
    F --> L["Instant query and range query<br/>may produce different results"]
    I --> L
    J --> L
    K --> L
```

The key takeaway is that **`up` belongs to the scrape layer**, while metrics such as `http_requests_total`, `jvm_memory_used_bytes`, and `node_cpu_seconds_total` belong to the exporter/application layer. When a target scrape succeeds yet omits metric M, `up=1` does not change simply because M is missing.

### Four questions for every incident

1. **Is the target in expected inventory?** If not, disappearance may be valid due to scale-down.
2. **Is the target discovered and retained after target relabeling?** If not, no new `up=0` will exist for a dropped target.
3. **If active, are scrapes succeeding?** Check `up`, `health`, and `lastError`.
4. **If `up=1`, is the expected metric still emitted and ingested?** Compare raw `/metrics`, `metric_relabel_configs`, and PromQL.

Do not change TSDB retention or raise `scrape_timeout` before knowing which layer the problem lies in.

## 4. Lookback delta: why can PromQL pick an old sample?

An instant vector selector does not require finding a **sample at the exact evaluation timestamp**. Scrapes across multiple targets cannot align identically; to provide one value per series at evaluation time, Prometheus typically picks the **latest sample at or before that timestamp**, which must fall within the **lookback period**.

By default, lookback is typically **5 minutes**; the server can adjust it with `--query.lookback-delta` and some HTTP APIs support a per-query `lookback_delta` parameter. When querying historical/downsampled data, storage mechanisms or remote backends may also apply specific semantics that require verification.

Example without a stale marker:

```text
scrape_interval = 15s, lookback_delta = 5m

10:00:00  metric M = 40
10:00:15  metric M = 42
10:00:30  metric M = 44
10:00:37  instant query M
          -> may select sample M=44 at 10:00:30
```

This is **not** linear interpolation between samples. For a Gauge metric, Prometheus does not compute "halfway between 44 and 46 must be 45". The selected value is the latest qualifying sample.

### Common pitfall: lookback does not guarantee data stays "current" for a full 5 minutes

If a stale marker was recorded after sample 44, an instant selector will **not** fall back to sample 44 prior to the stale marker just because it is still within 5 minutes. **Staleness cuts off the currentness** of a series; lookback is the bound for sample selection when no applicable stale event has been encountered.

```text
10:00:30  M=44
10:00:45  M marked stale
10:00:50  instant query M -> no M

10:00:50  last_over_time(M[5m]) -> may still see 44
```

Therefore, increasing `--query.lookback-delta` is not the right fix for a metric marked stale or an exporter that stopped emitting data. It can also cause old un-marked data to be treated as current longer than intended.

## 5. What is a staleness marker?

**Staleness** is Prometheus's way of marking that a previously present series **is no longer a current signal**. For standard scrapes without explicit timestamps, Prometheus writes a special marker in TSDB when it detects a series is no longer exposed or a target is no longer active under its management rules.

A staleness marker is typically described as a **special NaN value** at the storage layer, **not** a business Gauge sample with value NaN displayed like normal data. Instant vector selectors do not return a series from prior to that marker at evaluation timestamps after the marker unless a newer sample arrives. Range vector functions operate on normal sample data in the window and ignore staleness markers per their semantics.

### An illustrative timeline

```text
Metric M, with no exporter-supplied explicit timestamp

10:00:00  M=11
10:00:15  M=13
10:00:30  M=14
10:00:45  [stale marker]
10:01:00  [no new M]
10:01:15  [no new M]

Instant selector M at 10:00:40 -> M=14 (before marker)
Instant selector M at 10:01:00 -> no M
Range selector M[2m] at 10:01:00 -> still has samples 11,13,14 in range
```

This timeline illustrates the conditions only; it does **not** mean Prometheus always writes markers at one exact time for every cause. When a target vanishes from service discovery, staleness marking typically occurs **later** than for a failed scrape or omitted metric.

### Exceptions to know

- If Prometheus **restarts while waiting to write delayed staleness markers** for removed targets, it may not write scheduled markers; in that case, lookback prevents using old data indefinitely.
- Some ingestion paths or exporters **attaching explicit timestamps** have different staleness semantics. Depending on `honor_timestamps` and `track_timestamps_staleness`, Prometheus may not mark staleness identically to default scraped samples.
- Remote storage, downsampling, and centralized query engines may surface absence differently; verify against the actual Prometheus/query engine.
- A stale marker **does not mean historical data was deleted**. TSDB retains prior samples until retention and applicable storage rules expire them.

Do not apply "wait exactly 5 minutes" as a blanket runbook across all metric sources.

## 6. Scrape failure: `up=0` while application metrics lose current values

Suppose `demo-exporter:8000` remains an active target, yet on the next scrape it returns HTTP 503 or times out.

```text
10:00:00   scrape OK     up=1, demo_processed_total=100
10:00:15   scrape OK     up=1, demo_processed_total=110
10:00:30   scrape FAIL   up=0, business metrics receive no new sample
10:00:45   scrape FAIL   up=0, business metrics receive no new sample
```

With normal scrapes, Prometheus marks previous business metrics as no longer current when a scrape fails, whereas `up` is an internal series that still receives a new sample with value **0** for an active target.

Verify:

```promql
# An up series exists with value 0 when target is active yet scrape fails.
up{job="demo-time"}
```

```promql
# Keep only DOWN series.
up{job="demo-time"} == 0
```

```promql
# Business metric: may return an empty vector after the stale marker.
demo_processed_total{job="demo-time"}
```

```promql
# Historical samples remain in the window if within 2 minutes.
count_over_time(demo_processed_total{job="demo-time"}[2m])
```

**Conclusion:** `up=0` is a **scrape failure** signal, not a business sample count of 0. And `count_over_time` still seeing old samples does not prove the exporter is currently working.

If `up{job="demo-time"} == 0` returns an empty vector, the target may be UP **or** no current `up` exists at all. Query raw `up` and check Targets/discovery before concluding.

## 7. Scrape succeeds yet exporter stops emitting a metric

This scenario is trickier because basic health checks usually miss it.

```text
10:00:00  /metrics has demo_processed_total=100 and demo_active_jobs=3
10:00:15  /metrics has demo_processed_total=110 and demo_active_jobs=4
10:00:30  /metrics ONLY has demo_active_jobs=5
           scrape OK, up=1
           demo_processed_total is considered stale
10:00:45  /metrics ONLY has demo_active_jobs=4
           scrape OK, up=1
```

At 10:00:40:

```promql
up{job="demo-time"}
```

may return **1** because the scrape succeeded, while:

```promql
demo_processed_total{job="demo-time"}
```

returns an empty vector because this series was not emitted by the exporter in the latest successful scrape.

**Real-world causes:**

- A library only initializes a series after the first event, and stops emitting it when child objects are deleted.
- Application upgrade renames a metric/label or lowers instrumentation level.
- Downstream recording/alerting rules still rely on the old metric.
- `metric_relabel_configs` was edited to drop the metric before TSDB; in that case the exporter still returns it at `/metrics`.
- The exporter returns a successful HTTP response, yet internal logic skips one metric family due to an internal error/timeout.

**Do not** use `up=1` to assert that business metrics are complete. Add a **metric presence contract** for mandatory metric families, such as `jvm_memory_used_bytes` for a Java application or properly instrumented request/error counters.

### Metrics with no series because they were never initialized

If an exporter has never emitted `demo_processed_total{result="failure"}`, Prometheus has no historical sample for that series to "mark stale". For event-labeled Counters, having no failure series may simply mean no failure event has occurred yet.

When designing SLOs, pre-initialize critical label combinations where the library permits, or write absence checks against an agreed **schema and scope**. Do not assume an empty vector always equals 0 errors.

## 8. Target leaves discovery: why doesn't `up` become 0?

When a target is removed from `static_configs`, file SD, Kubernetes endpoints, or dropped by `relabel_configs`, Prometheus **stops scheduling scrapes** for it. Hence it does not continually emit `up=0` like an active target whose endpoint fails.

```text
10:00:00  target active, scrape OK -> up=1
10:00:15  target active, scrape OK -> up=1
10:00:22  target removed from discovery
10:00:30  target is no longer scraped
...       stale marker for old target series processed after a delay
...       instant up no longer has the old target series
```

Prometheus can delay marking removed targets stale to tolerate brief target disappearances across consecutive discovery/scrape cycles. The delay depends on scrape schedule and operational conditions; a common description is roughly **two scrape intervals**, though this is not a strict timing SLA. Before the marker appears, an instant query can **temporarily keep picking the old `up=1` sample** if it is still within lookback.

After staleness takes effect:

```promql
up{job="demo-time"}
```

**no longer has a series** for the removed target. This is completely different from:

```promql
up{job="demo-time"} == 0
```

which only selects present `up` series whose value equals 0.

### Impact of rollouts/autoscaling

In Kubernetes, Pod A disappears and Pod B appears with a new IP/instance. On charts you may see:

- Pod A's series terminate.
- Pod B's series begin under new labels.
- During rollout, both Pods may be scraped concurrently for a while.
- A dashboard filtering `instance="pod-A:port"` shows No data after Pod A is deleted, even though the service remains healthy via Pod B.

To monitor a **service**, aggregate over stable labels while also checking **expected replicas**. To monitor **individual Pods**, use proper Pod-identifying labels and treat replacement as a lifecycle event.

## 9. Diagnostic matrix: five states with distinct PromQL outcomes

| Scenario | Target active? | Instant `up` | Instant business metric | Range query on old metric | Priority checks |
| --- | --- | --- | --- | --- | --- |
| Normal scrape, metric present | Yes | 1 | Present | Present | Semantics/units/content |
| HTTP/DNS/timeout scrape error | Yes | 0 after failed scrape | May vanish after stale | May still hold old samples | `lastError`, exporter, network |
| Scrape OK yet omits metric M | Yes | 1 | M may go stale/vanish | May still hold old M samples | Exposition and metric relabel |
| Target removed/dropped | No | Eventually no series | Eventually no series | May still hold history | Inventory, SD, target relabel |
| Query selector wrong labels | Possibly | May still be 1 if raw queried | Empty vector even though real metric exists | Depends on selector | Remove filters, compare raw labels |

Do not interpret columns as implying every state transition is **instantaneous**. Staleness, scrape interval, rule evaluation, query step, and explicit timestamps can create transition periods. The matrix describes typical behavior once the pipeline has observed and processed the change.

### First three queries in an incident

```promql
# 1. Is the target still active and scrapeable?
up{job="demo-time"}
```

```promql
# 2. Does the business metric have a current series?
demo_processed_total{job="demo-time"}
```

```promql
# 3. Did the metric have samples in the past 5 minutes?
count_over_time(demo_processed_total{job="demo-time"}[5m])
```

If query 2 is empty while query 3 returns a result, that proves **historical samples existed in the window but none is selectable right now**. That alone does not identify the cause; compare `up`, target discovery, exposition, metric relabeling, and timestamps.

## 10. `timestamp()` and `time()`: measuring current sample age

PromQL provides:

- `timestamp(v)`: returns the Unix timestamp (seconds) of the sample chosen by the **instant vector selector**.
- `time()`: returns the Unix timestamp (seconds) of the **query evaluation time**, not necessarily the wall clock on your screen when viewing a historical query.

If a current series is not yet stale, you can compute:

```promql
time() - timestamp(
  demo_processed_total{job="demo-time"}
)
```

The result is in **seconds**, e.g., 7.5 means the selected sample was recorded roughly 7.5 seconds before evaluation time. Under normal scrapes without explicit timestamps, this number fluctuates with scrape schedule, query step, and ingestion lag.

### Do not misuse this age semantically

1. Once a metric becomes stale or drops out of instant selection, `timestamp(metric)` also returns an **empty vector**. There is no series to return "age=9999". To alert on total metric loss, pair with **presence/absence** checks.
2. In a **range query**, `time()` is the timestamp of **each evaluation point**, not "the browser's current second".
3. If an exporter sends **explicit timestamps** and Prometheus honors them, age can be large even when a scrape just succeeded; inspect the timestamp source.
4. When a query uses `offset` or `@`, the selected sample's timestamp and evaluation timestamp reference different times; account for intentional shifts before treating them as stale data.
5. If you write `timestamp(last_over_time(metric[1h]))`, the returned timestamp is usually the timestamp of **the function result evaluated at the current time**, **not** the original timestamp of the old sample. It is not a reliable way to compute "timestamp of the last sample in the window". Specialized functions such as `ts_of_last_over_time` may be gated behind feature flags; do not assume they are always enabled.

### Alerting on sample age for **still-selected** series

Investigative example (90-second threshold is **illustrative**, not a fixed SLO):

```promql
(time() - timestamp(
  demo_processed_total{job="demo-time"}
)) > 90
```

With normal 15-second scrapes, age > 90s warrants investigation, yet once a stale marker removes the series, this expression **cannot detect** it. For complete alerting, design **age for present series** and **absence for mandatory series** as two separate rules.

## 11. Range vector functions can read old data after staleness

When observing outages, these functions are useful:

| Function | What it returns | What it does NOT prove |
| --- | --- | --- |
| `count_over_time(M[5m])` | Number of samples per series in window | M is still emitted by the exporter right now |
| `last_over_time(M[5m])` | Value of the last sample in window | That value is still current |
| `present_over_time(M[5m])` | 1 per series with at least one sample in window | Target is UP |
| `max_over_time(M[5m])` | Maximum float sample value in window | A new sample arrived on the latest scrape |
| `rate(C[5m])` | Average per-second rate from qualifying Counter samples in window | Counter continues incrementing right now |

Range vector selectors fetch samples inside the window and **do not pull pre-window samples via instant lookback**. They can still return data after an instant selector stops returning the series due to a stale marker, because older samples still reside inside the range.

### Comparing on the same metric

```promql
# Current value subject to staleness/lookback.
demo_processed_total{job="demo-time"}
```

```promql
# Last seen value in 5 minutes, even if the series is currently stale.
last_over_time(demo_processed_total{job="demo-time"}[5m])
```

```promql
# Number of samples present in the past 5 minutes.
count_over_time(demo_processed_total{job="demo-time"}[5m])
```

```promql
# Which series had at least one sample in 5 minutes?
present_over_time(demo_processed_total{job="demo-time"}[5m])
```

If an exporter stops emitting M at 10:00:30, at 10:01 the range expressions can still return results. Once all old samples age out of the 5-minute window, they too become empty.

### Notes on labels and value 1

`present_over_time` returns **1 per series with samples**, not target count. If one exporter emits 100 label-distinct series for the same metric family, the query may return 100 elements. Counting targets requires picking appropriate identifying keys (`job`, `instance`) and avoiding miscounting combinations of histogram buckets/HTTP routes.

### Slowly rising Counters and `rate`

A steadily increasing Counter omitted by an exporter at 10:00:30 can still have two samples in `[5m]` so `rate` returns a value for a few minutes afterward. That is not proof the counter **is currently increasing**; it only reflects variation among samples still inside the range. Do not use `rate(...) > 0` as an availability check.

## 12. `absent()`, `absent_over_time()`, and the "one target left means all is fine" trap

### `absent(v)`: no current series

`absent` returns an instant vector with value **1** if the **entire input** is an empty vector; if the input has at least one element, it returns an empty vector:

```promql
absent(demo_processed_total{job="demo-time"})
```

In a single-target lab, once the metric disappears from instant queries, `absent` can return 1. However, if a job contains 10 targets and **just one target keeps** emitting the metric, `absent(metric{job="..."})` will not report the other 9 missing targets.

**Rule:** `absent` is a check for "zero elements match this selector", **not a per-target expected inventory check**.

### `absent_over_time(v[W])`: no samples across the entire window

```promql
absent_over_time(
  demo_processed_total{job="demo-time"}[2m]
)
```

Returns 1 when there are no matching samples across the **entire two-minute window**. Right after an exporter drops a metric, `absent(metric)` may already return 1 while `absent_over_time(metric[2m])` does **not** yet return 1 because earlier samples remain in the range.

These functions answer two different questions:

| Question | Appropriate tool |
| --- | --- |
| "Does any matching metric series exist right now?" | `metric{...}` or `absent(metric{...})` |
| "Have there been any samples in the past 10 minutes?" | `present_over_time(metric[10m])` |
| "Have there been zero samples across 10 minutes?" | `absent_over_time(metric[10m])` |
| "How many seconds old is each present series?" | `time() - timestamp(metric)`, only for still-selected series |
| "Is an active target failing scrapes?" | `up == 0` when target is active |
| "Did a target that **ought to exist** disappear?" | Compare against expected inventory with suitable `unless`/matching |

### Do not confuse `for` in an alerting rule with a range window

Alert:

```yaml
- alert: DemoNoMetricForTenMinutes
  expr: absent_over_time(demo_processed_total{job="demo-time"}[10m])
  for: 2m
```

Under continuous missing data, the expression begins returning 1 once the 10-minute window has zero samples, and then `for: 2m` requires the condition to remain true across two additional minutes of evaluations before firing. **Alert delay is not simply 2 minutes**. It is affected by the last sample, evaluation interval, and evaluation schedule.

By contrast:

```yaml
- alert: DemoMetricNotCurrent
  expr: absent(demo_processed_total{job="demo-time"})
  for: 2m
```

can start pending right after the series disappears from instant selection; the two alerts have **different** firing timings and operational questions.

### Label conditions and series cardinality

When using `absent` with regex or aggregate transforms, Prometheus can only infer output labels from exact equality matchers; do not design Alertmanager routing around a label **that is not guaranteed to appear**. If per-`service`/`instance` alerting is needed, maintain an independent expected series or an inventory metric with canonical labels.

## 13. Lab: a three-mode exporter and file SD to simulate four causes

The lab uses Docker Compose running:

1. **Prometheus**: scrapes itself and an exporter configured via file SD.
2. **Demo exporter**: exposes `/metrics` and a **lab-only** control endpoint `/mode?state=...`.
3. **File discovery**: describes one target; replacing it with `[]` removes the target from discovery without editing `prometheus.yml`.

Three exporter modes:

| Mode | Behavior of `/metrics` | Expectation from Prometheus |
| --- | --- | --- |
| `normal` | Returns `demo_active_jobs` and `demo_processed_total` | `up=1`, both metrics receive new samples |
| `omit` | Returns only `demo_active_jobs`, **not** `demo_processed_total` | `up=1`, old Counter becomes stale |
| `fail` | Returns HTTP 503 | `up=0`, business metrics receive no new samples |

**Limitation:** mode control has **no authentication**, for lab use on a trusted host only, with Docker ports bound to loopback; never deploy to production. Another Compose network or container on the same network could access the HTTP service if permitted, so keep all actions inside a controlled test environment.

### 13.1. Directory tree

With a POSIX terminal on Linux/macOS:

```bash
mkdir -p prometheus-staleness-lab/config
mkdir -p prometheus-staleness-lab/targets
mkdir -p prometheus-staleness-lab/exporter
cd prometheus-staleness-lab
```

Once created:

```text
prometheus-staleness-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── targets/
│   └── demo.json
└── exporter/
    └── exporter.py
```

If using PowerShell, create the equivalent directory structure, adjust shell syntax, and verify Docker Desktop file-sharing permissions. In this lab, do not edit any file belonging to the learning module.

### 13.2. Minimal Python exporter

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from urllib.parse import parse_qs, urlparse

STARTED = monotonic()
MODE = "normal"
ALLOWED = {"normal", "omit", "fail"}


class Handler(BaseHTTPRequestHandler):
    def send_text(self, status: int, body: str, content_type: str):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global MODE
        parsed = urlparse(self.path)

        # Used only for mode switching in an isolated lab.
        if parsed.path == "/mode":
            values = parse_qs(parsed.query).get("state", [])
            candidate = values[0] if len(values) == 1 else ""
            if candidate not in ALLOWED:
                self.send_text(
                    400, "Use state=normal|omit|fail\n", "text/plain"
                )
                return
            MODE = candidate
            self.send_text(200, f"mode={MODE}\n", "text/plain")
            return

        if parsed.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        if MODE == "fail":
            self.send_error(503, "Simulated scrape failure")
            return

        elapsed = monotonic() - STARTED
        lines = [
            "# HELP demo_active_jobs Number of active demo jobs.",
            "# TYPE demo_active_jobs gauge",
            "demo_active_jobs 3",
        ]

        if MODE == "normal":
            lines += [
                "# HELP demo_processed_total Processed demo items.",
                "# TYPE demo_processed_total counter",
                f"demo_processed_total {int(elapsed * 2)}",
            ]

        payload = "\n".join(lines) + "\n"
        self.send_text(
            200,
            payload,
            "text/plain; version=0.0.4; charset=utf-8",
        )


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Neither metric carries explicit timestamps, because the exercise uses normal scrape semantics. `demo_active_jobs` is a constant Gauge of 3 when the response succeeds; `demo_processed_total` is a simulated Counter increasing with exporter uptime. In `omit` mode, the exporter **omits HELP/TYPE as well as the sample** of the Counter, simulating a metric family dropped from the response.

**Do not assume `omit` mode stops the application:** the server remains running and serves the endpoint successfully. In `fail` mode, HTTP 503 represents a failed scrape rather than valid empty metrics.

### 13.3. Main Prometheus configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-time
    metrics_path: /metrics
    scrape_interval: 5s
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/*.json
        refresh_interval: 5s
```

The `demo-time` job separates defining **what to scrape** from `prometheus.yml`. Changes to files in `/etc/prometheus/file_sd/*.json` are watched by file SD and do not require reloading the main config, provided files match the declared pattern.

A 5-second scrape interval only fits a lab with one lightweight exporter; **do not blindly copy** it to a system with thousands of targets. High-frequency sampling increases samples/second, exporter load, and TSDB cost.

### 13.4. Create the target discovery file

Create `targets/demo.json`:

```json
[
  {
    "targets": ["demo-exporter:8000"],
    "labels": {
      "service": "demo",
      "env": "lab"
    }
  }
]
```

`demo-exporter` is the Docker Compose service name on the same network. Port 8000 is the port inside the exporter container, not Prometheus's `localhost`.

### 13.5. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro
    ports:
      # Lab-only: mode API on host loopback.
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./targets:/etc/prometheus/file_sd:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

`prom/prometheus:v3.5.0` and `python:3.12-alpine` are **illustrative pinned tags for the lab**, not a claim that they are the latest or perpetually supported versions. For production, verify images, release notes, security fixes, and consider digest pinning.

Both config and targets bind mounts are read-only inside Prometheus; the host can still replace the SD file to simulate target removal. Named volume `prometheus-data` preserves TSDB history across container recreation, though it **does not replace backups**.

### 13.6. Start and verify

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

From the lab host:

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Open `http://127.0.0.1:9090` and verify job `demo-time` on the Targets page. If the exporter just started and was not ready when Prometheus began, `depends_on` does not guarantee readiness; check logs and wait for a successful scrape.

## 14. Experiment 1: when all metrics are current

Set normal mode:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

After a few successful scrapes, run **each PromQL expression individually**:

```promql
up{job="demo-time"}
```

```promql
demo_active_jobs{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
time() - timestamp(demo_processed_total{job="demo-time"})
```

```promql
count_over_time(demo_processed_total{job="demo-time"}[1m])
```

**Expected:**

- `up=1` for one target.
- Gauge `demo_active_jobs=3` and Counter `demo_processed_total` have fresh samples.
- Sample age in seconds is relatively small when scraping steadily; do not assert it is always strictly under 5 seconds due to scheduler/ingestion/query timing.
- `count_over_time(...[1m])` rises toward roughly the number of scrapes in one minute; exact count depends on when observation started and window boundaries.

This is the **baseline** state to record before simulating data loss. If `up=1` yet the two metrics are missing, inspect the HTTP response itself rather than jumping straight to staleness troubleshooting.

### Comparing raw metrics with TSDB series

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
```

In Prometheus, metrics gain target labels such as `job="demo-time"`, `instance="demo-exporter:8000"`, `service="demo"`, and `env="lab"`. When using `unless on(job,instance)` in the alerting section, these two labels form the target identity key in the lab.

## 15. Experiment 2: exporter stops emitting one metric while scrape remains UP

Switch exporter to `omit` mode:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=omit'
curl -fsS 'http://127.0.0.1:8000/metrics'
```

The response now has **only** `demo_active_jobs`. Once Prometheus completes the next successful scrape:

```promql
up{job="demo-time"}
```

```promql
demo_active_jobs{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

Expected once staleness updates: `up=1`, Gauge remains 3, yet Counter returns an **empty vector**.

Historical comparison queries:

```promql
last_over_time(demo_processed_total{job="demo-time"}[2m])
```

```promql
count_over_time(demo_processed_total{job="demo-time"}[2m])
```

```promql
absent(demo_processed_total{job="demo-time"})
```

```promql
absent_over_time(demo_processed_total{job="demo-time"}[2m])
```

**Predictions right after switching modes:**

| Expression | Expected behavior |
| --- | --- |
| `up` | 1 because HTTP metrics response is still valid |
| `demo_active_jobs` | 3, continues being scraped |
| Instant `demo_processed_total` | Empty after being marked stale |
| `last_over_time(...[2m])` | Still holds old sample value until window expires |
| `absent(demo_processed_total)` | Can return 1 once the series is no longer current |
| `absent_over_time(...[2m])` | Does not yet return 1 while historical samples remain in window |

To observe `absent_over_time` transition from empty to 1, stay in `omit` mode until **all old samples age out** of the two-minute window. Do not confuse this delay with `--query.lookback-delta`.

**Lesson:** HTTP 200 and `up=1` do not prove "telemetry is complete". A metric M disappearing needs a dedicated alert if M is a mandatory part of the observability contract.

## 16. Experiment 3: scrape fails while target remains active

First restore `normal` to get fresh samples:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

After a few successful scrapes, switch to `fail`:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=fail'
```

The exporter still responds successfully on `/mode`, yet `/metrics` now returns HTTP 503. After a failed scrape:

```promql
up{job="demo-time"}
```

```promql
up{job="demo-time"} == 0
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
last_over_time(demo_processed_total{job="demo-time"}[2m])
```

Expected:

- Target **remains in activeTargets**; scrape health is DOWN, `up=0`.
- `lastError` in `/api/v1/targets` or the Targets UI shows an HTTP 503 error.
- Business metric gets no new samples; after the marker, instant selector can be empty.
- Range selector can still return samples stored prior to the error.

Verify via API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

**Difference from experiment 2:** both can make instant metric M empty, yet in experiment 3, `up=0`. That is how you separate **metric omitted from a successful scrape** from **scrape failure**.

## 17. Experiment 4: removing the target from discovery

Set exporter back to `normal`, confirm `up=1`, and then **do not touch the exporter again**:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

Replace the **entire** contents of `targets/demo.json` on the host with an empty JSON array:

```json
[]
```

From a Linux/macOS shell, to write quickly inside the **lab directory**:

```bash
printf '[]\n' > targets/demo.json
```

In production automation, do not overwrite an actively read discovery file via truncate; use a validated temp file and **atomic replace** on the same filesystem to reduce partial-JSON risk. The `printf` command here only illustrates a simple lab action.

Prometheus keeps running and the exporter keeps serving metrics, yet the SD file **no longer contains the target** of job `demo-time`. Do not send SIGHUP or restart Prometheus; file discovery updates independently.

Observe via API and queries:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

```promql
up{job="demo-time"}
```

```promql
up{job="demo-time"} == 0
```

```promql
absent(up{job="demo-time"})
```

```promql
last_over_time(up{job="demo-time"}[5m])
```

**Expected in sequence:**

1. File SD picks up the new contents and the target leaves activeTargets.
2. There may be a brief period when instant `up` returns the old sample due to delayed staleness.
3. Once the marker is applied, `up{job="demo-time"}` is **empty**.
4. `up == 0` does **not** represent removal because there is no longer an active target to scrape.
5. `absent(up{job="demo-time"})` can return 1 once no `up` series for the job remains current.
6. `last_over_time(up[5m])` can still show `up=1` from the **past**, so do not use it as "current status".

**Note on delay:** only compare results after the system has converged. If you query within the first few seconds and still see old `up=1`, that can be delayed stale markers rather than proof file SD has not updated.

### Case where a target is dropped by relabeling

A target can be emitted by an SD source yet dropped before scraping by `relabel_configs` `keep/drop`. From the `up` series perspective, once the target leaves the active pool it likewise stops emitting `up=0`. To find the cause, check `discoveredLabels` and `droppedTargets` in the API (if retained for reporting), not just PromQL.

## 18. Recovery and observing series return

To recover, write back the original `targets/demo.json` contents:

```json
[
  {
    "targets": ["demo-exporter:8000"],
    "labels": {
      "service": "demo",
      "env": "lab"
    }
  }
]
```

After one discovery/scrape cycle, Prometheus resumes ingesting samples from the target and metric M receives new data if the exporter is in `normal` mode.

```promql
up{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
rate(demo_processed_total{job="demo-time"}[1m])
```

If `rate` has no immediate result when the target returns, wait for **at least two Counter samples** in the window. Do not tweak lookback or fabricate samples just to make a dashboard line appear instantly.

### When a series with the same label set returns

Prometheus can resume receiving new samples under the **same metric+labels identity** after a stale gap. A historical range query can show two separated data segments. For a Counter, if the process/exporter restarted causing a Counter reset, `rate` can handle resets inside a window with enough samples; however, do not assume increments during the unscraped gap were observed. Without scrapes there is **no actual data for the missed timestamps**.

### Controlled lab cleanup

When finished:

```bash
docker compose down
```

This command normally preserves the named volume `prometheus-data`. Avoid `docker compose down --volumes` if you want to keep lab history for review. Deleting production volumes/data must follow separate backup policies.

## 19. `offset`, `@`, and range queries: viewing the past is not checking the present

PromQL lets you explicitly pick another evaluation point:

```promql
# Select the value corresponding to 5 minutes before evaluation time.
demo_processed_total{job="demo-time"} offset 5m
```

```promql
# Compute rate over a 2-minute window shifted back 10 minutes.
rate(demo_processed_total{job="demo-time"}[2m] offset 10m)
```

`offset` is placed immediately after a **selector/range selector**, not after an aggregation result:

```promql
# Valid: offset applies to the selector.
sum(demo_processed_total{job="demo-time"} offset 5m)
```

```promql
# Syntax error in standard PromQL: offset cannot follow sum.
sum(demo_processed_total{job="demo-time"}) offset 5m
```

**The second statement is an INVALID example for learners to recognize; do not run it in a recording rule.**

### `offset` does not backfill missing data

If a current query cannot see a metric yet `metric offset 5m` still returns a result, that only proves **5 minutes ago the metric was selectable**. It does not mean samples recovered or the exporter is running.

Conversely, if `offset` points to a time **after a stale marker** but before the metric returned, the query may still be empty. `offset` does not "read the latest old value ignoring staleness"; it moves the selection timestamp and still applies selection rules at that timestamp.

### The `@` modifier pins the selection timestamp

In a range query, you can pin a selector to the start of the query range:

```promql
demo_processed_total{job="demo-time"} @ start()
```

or the end of the range:

```promql
demo_processed_total{job="demo-time"} @ end()
```

Here `start()` and `end()` used in the `@` context are the range query bounds; for an instant query, they equal evaluation time. The `@` modifier does not alter the **current** state of a target; it helps inspect data at a pinned timestamp.

### Differences among three time spans

| Parameter | Controls | Does NOT control |
| --- | --- | --- |
| `scrape_interval: 15s` | How often Prometheus attempts to fetch a new sample from the target | Grafana chart step interval |
| `query_range step=30s` | How often PromQL is evaluated on a graph | Generating extra real samples in TSDB |
| `metric[5m]` | Width of the range vector window before each evaluation time | Lookback of standalone instant selectors |
| `--query.lookback-delta` | Backward search bound for instant selectors | Keeping a series alive past a stale marker |
| `offset 5m` | Shifts the selector's timestamp relative to evaluation time | Recovering samples never collected |

Example API range query (replace ISO timestamps with your lab run time if needed):

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-time"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:10:00Z' \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

These are **illustrative timestamps**, not necessarily matching your lab execution time or remaining in TSDB retention. If there is no data in the specified range, an empty response does not prove Prometheus is currently broken.

## 20. Explicit timestamps and data sources with staleness exceptions

For typical exporters, Prometheus attaches the scrape timestamp to samples when the exporter does not specify its own timestamp. However, exposition can carry **explicit timestamps**, e.g.:

```text
# Value 42 at epoch time in milliseconds
demo_external_batch_total 42 1735689600000
```

The snippet above is **format illustration only**. A fixed timestamp in the past is unsuitable for the lab exporter because it may fall outside the ingestion acceptance window or be too old relative to the present.

In `scrape_configs`, notable options depending on Prometheus version are:

```yaml
scrape_configs:
  - job_name: external-batch-example
    honor_timestamps: true
    # track_timestamps_staleness: false
    static_configs:
      - targets: ["batch-exporter:9200"]
```

**This is a standalone example config**; target `batch-exporter:9200` does not exist in the Compose lab and will be DOWN if copied without running that exporter. Do not blindly merge it into existing config.

- `honor_timestamps` controls whether Prometheus honors timestamps emitted by the exporter. When disabled, scrape timestamps may be used instead.
- `track_timestamps_staleness` controls staleness tracking for series with explicit timestamps in supported versions. Current configuration docs describe the default as `false`; verify against the server version you run.
- A pipeline with explicit timestamps can have a **very old last sample even though HTTP scrapes still succeed**. In that case, `up=1` does not prove application metrics have current timestamps.
- If a source keeps re-emitting the **same timestamp** or out-of-range timestamps, Prometheus may not ingest new samples as you expect; inspect `/targets`, logs, raw exposition timestamps, and TSDB.

**Do not mechanically apply** normal scrape staleness timelines to explicit-timestamped metrics, OpenMetrics, remote-write, or recording rules with distinct behaviors. In systems with delayed/batch data, designing "freshness" must rely on a clearly defined **event timestamp** or heartbeat, not solely `time() - timestamp(...)` if the metric can vanish.

### Suggesting a heartbeat metric with clear semantics

A business exporter can emit:

```text
# HELP batch_last_success_unixtime_seconds Unix time of last successful batch.
# TYPE batch_last_success_unixtime_seconds gauge
batch_last_success_unixtime_seconds 1735689600
```

This is a **Gauge value representing batch completion time**, not an explicit sample timestamp. While metrics keep being scraped steadily, querying:

```promql
time() - batch_last_success_unixtime_seconds{job="batch"}
```

gives **the age of the latest successful event**, a different question from `time() - timestamp(batch_last_success_unixtime_seconds)` which is the age of the **scrape sample**. You still need `up`/metric-presence alerts if the exporter stops running, because without a series the subtraction will not return 9999 either.

## 21. Alerting rules: distinguishing DOWN, missing metric, and lost expected target

A complete alert suite needs **at least three observation angles**: scrape health, metric contract, and expected inventory. The examples below are **lab rules**; before production, define severity, fault tolerance, descriptions/Alertmanager routes, and expected data.

### 21.1. Target still active yet scrape fails

```yaml
groups:
  - name: query-time-health
    interval: 15s
    rules:
      - alert: DemoScrapeDown
        expr: up{job="demo-time"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter is discovered but scrape failed"
          description: "Check lastError, HTTP, DNS, TLS, and exporter logs."
```

In `fail` mode, this alert can enter pending and then fire. When the target leaves discovery, `up` disappears after staleness so **this rule stops representing the "target removed" condition**.

### 21.2. Mandatory metric missing despite successful scrape

```yaml
groups:
  - name: query-time-telemetry
    interval: 15s
    rules:
      - alert: DemoMetricMissingWhileUp
        expr: |
          (up{job="demo-time"} == 1)
          unless on (job, instance)
          demo_processed_total{job="demo-time"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter UP but demo_processed_total is missing"
```

Meaning:

1. Left side selects only **targets that are UP**.
2. `unless on(job,instance)` keeps UP targets that **lack** a matching `demo_processed_total` series.
3. If the target is DOWN (`up=0`), the left side is empty and the rule does not fire; that incident belongs to `DemoScrapeDown`.
4. If the target leaves discovery and `up` disappears, the left side is also empty; an expected-target alert is still needed.

**Required assumption:** job `demo-time` scrapes only exporters **required to emit `demo_processed_total`**, and the label pair `job`/`instance` is a stable key matching across both metrics. If a Counter metric is only emitted after its first event, you must **initialize the Counter from startup** or define an appropriate check before enabling the alert.

### 21.3. No active targets left in a job required to exist

```yaml
groups:
  - name: query-time-inventory-lab
    interval: 15s
    rules:
      - alert: DemoJobNoActiveTargets
        expr: absent(up{job="demo-time"})
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Job demo-time has no current up series left"
          description: "Check file SD, target relabeling, and inventory."
```

This condition **only fits a lab or a job guaranteed to always have at least one target**. When scaling to 0 is valid, the alert causes false alarms. If a job has 10 targets and one vanishes, `absent(up{job="..."})` will not see it because 9 other targets remain.

### 21.4. Tracking individual targets against an expected source

For production, a separate inventory exporter can emit:

```text
# This is an ORGANIZATION-EMITTED metric, not built into Prometheus.
expected_scrape_target{job="demo-time",instance="demo-exporter:8000"} 1
```

When the expected metric shares identical labels with `up`:

```promql
(expected_scrape_target{job="demo-time"} == 1)
unless on (job, instance)
up{job="demo-time"}
```

This expression selects targets that are **expected** yet have no current `up` series. It does **not** misclassify an `up=0` target as lost from discovery, because `up=0` still exists and matches on `on(job,instance)`. Pairing it with `up == 0` separates the two distinct causes.

**Trap:** expected inventory can also fail or lag updates. Manage desired-target lifecycles during rollouts with grace periods and canonical label mappings. In Kubernetes, changing Pod UID/IP creates different identities if inventory and scrape pipelines fall out of sync.

### 21.5. Alert when zero samples appear in a window

```yaml
groups:
  - name: query-time-sample-window
    interval: 30s
    rules:
      - alert: DemoNoProcessedSamplesTenMinutes
        expr: |
          absent_over_time(
            demo_processed_total{job="demo-time"}[10m]
          )
        for: 1m
        labels:
          severity: info
        annotations:
          summary: "No demo_processed_total samples for 10 minutes"
```

This rule requires **the entire job** to have zero samples for 10 minutes; if one instance still emits the metric, it will not fire. It differs from per-target `metric missing while UP` alerts.

### 21.6. How to load rules into the lab

To run these rules, add `rule_files` to `config/prometheus.yml` and mount the corresponding rules directory; for example:

```yaml
# Place at top level of prometheus.yml:
rule_files:
  - /etc/prometheus/rules/*.yml
```

This is only a **fragment**, not a complete config file. When adding rules:

1. Create rule files in a dedicated lab folder.
2. Mount read-only at `/etc/prometheus/rules` inside the container.
3. Run `promtool check config` and `promtool check rules` with the proper mounts.
4. Reload or restart Prometheus per authorized procedure; **changing SD files does not load new rules**.
5. Verify `/api/v1/rules`, rule evaluation failures, and pending/firing states.

In production, Prometheus sends notifications only when Alertmanager connectivity and routing are properly configured. Do not confuse a firing rule with notifications having reached the on-call responder.

## 22. Grafana and recording rules: why can a line keep extending after a metric disappears?

Dashboards render data over a **time range** and often apply gap-connecting/last-value handling. This creates at least three distinct situations:

1. **The line still appears in the past portion**: normal; TSDB retains history until retention expires.
2. **A "last value" panel/transform still shows an old number**: that can be the last sample of a range query, **not** proof of current freshness.
3. **Graph line is connected across a gap**: depending on Grafana settings, intervals with no samples may be visually bridged; to the eye, the service may look uninterrupted.

### Choosing the right panels

| Panel | Suggested PromQL | Meaning to display |
| --- | --- | --- |
| Current scrape health | `up{job="demo-time"}` | 1/0, and **No data** if target no longer has a series |
| Currently active metric | `demo_processed_total{job="demo-time"}` | Raw counter; add rate when enough samples exist |
| Current sample age | `time() - timestamp(demo_processed_total{job="demo-time"})` | Seconds; **no series if already stale** |
| Sample present in 5 minutes? | `present_over_time(demo_processed_total{job="demo-time"}[5m])` | Presence **within window**, not current freshness |
| Last sample in 5 minutes | `last_over_time(demo_processed_total{job="demo-time"}[5m])` | **Historical** value that can linger after stale |
| Complete metric family loss | `absent(demo_processed_total{job="demo-time"})` | 1 when zero elements remain |
| Current target count in job | `count(up{job="demo-time"}) or vector(0)` | Counts `up` series, not expected workload count |

`count(up) or vector(0)` is only sensible for turning "zero `up` series" into **0 present targets**. Do not use `or vector(0)` on a request latency/error rate chart and call 0 normal when an exporter loses data.

### Beware Grafana reducers

If a Stat panel uses `Last not null` on a range query, it can display **the last value in the viewed time span** even when the series is already stale near the present. To measure current status:

- Use an **instant query** at the right timestamp if the panel supports it.
- Add `up` and expected target count panels.
- Display **No data** explicitly rather than using green to represent null.
- Optionally add sample age via `timestamp()` for present series, and separate alerts for **absent** series.
- Annotate deployment/scrape failure timestamps so viewers do not misread breaks.

### Recording rules are also subject to staleness semantics

Suppose a recording rule:

```yaml
groups:
  - name: demo-derived
    interval: 30s
    rules:
      - record: demo:processed:rate5m
        expr: rate(demo_processed_total{job="demo-time"}[5m])
```

After the raw Counter disappears, `rate(...[5m])` **can keep returning values** as long as enough old samples remain in range. The recording rule keeps writing samples computed from that window at evaluations that still produce results. Hence, **the derived metric can appear alive longer than the raw instant metric**.

If the goal is for the recorded metric to appear only while the target and raw metric are genuinely current, design a proper gate:

```promql
rate(demo_processed_total{job="demo-time"}[5m])
and on (job, instance)
demo_processed_total{job="demo-time"}
```

The right side requires a raw instant series with matching `job,instance` at evaluation time. This is a **design hint** that must be tested against real labels, especially when a Counter has multiple series across `route`/`status` or when the two sides lack compatible labels. It does not replace expected-target logic or explicit-timestamp handling.

### Do not turn No data into 0 in SLOs

Example error ratio:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

If the denominator metric is lost and the query is empty, never assume the SLO error ratio equals 0% — that can be **lost telemetry**. Check scrape health, metric presence, traffic volume, and handle unknown state per SLO policy.

## 23. Runbook: investigating stale data, lost metrics, or vanished targets

| Symptom | Causes worth checking | Commands/queries to inspect | Unjustified conclusion |
| --- | --- | --- | --- |
| `up=0` | HTTP/DNS/TLS/timeout, exporter crash | Targets `lastError` and logs | "Metric equals 0" |
| `up=1` yet raw M empty | Exporter stopped emitting M, relabel drop, wrong selector | `/metrics`, raw M, and metric relabel | "Application has zero activity" |
| `up` empty yet job previously had targets | Empty discovery, relabel drop, stale after removal | `/api/v1/targets?state=any`, inventory | "All targets are UP" |
| Instant M empty, `last_over_time(M[5m])` has value | Series has history yet is not current | Scrape timeline, stale marker, sample time | "Exporter still emits metric" |
| `absent(M)` returns 1 yet `absent_over_time(M[5m])` empty | M just vanished; samples still in window | Compare window and last sample time | "PromQL contradicts itself" |
| `rate(C[5m])` persists after instant C lost | Historical samples still sufficient for rate | Raw C, sample count, range length | "Counter still incrementing right now" |
| Grafana Stat green when target deleted | Last non-null reducer / historical graph | Query mode, value timestamp, `up` | "Service is currently healthy" |
| PromQL age has no series | Series stale or selector mismatch | `absent(M)`, raw metric, expected inventory | "Age equals 0" |
| After restart, staleness arrives late | Missed markers or lookback fallback | Prometheus restart timeline, lookback delta | "TSDB lost all data" |
| Exporter returns very old timestamps | Explicit timestamp or exporter clock/logic bug | Raw exposition, `honor_timestamps` | "Scrape failed" solely from sample age |
| Range query Graph bridges over a gap | Step/reducer/line connect nulls | Grafana settings, raw API | "No interruption occurred" |
| Query by old `job` empty after deploy | Job/instance/labels changed | Raw `up`, `/status/config`, labels | "Prometheus hasn't scraped anything" |
| Metrics reappear after failure | Target recovered, series gets new samples | `up`, raw M, Counter reset | "Missed samples were backfilled" |
| Alert `up==0` doesn't fire when target lost | No `up` series left after stale | Expected inventory, `absent(up)` | "Alert rule isn't working" |

### Ordered execution procedure

**Step 1 — Pinpoint the timestamp:** deployment time, scrape failure, or controller inventory change; are display timezones and log timestamps consistent?

**Step 2 — Check targets:** `/api/v1/targets?state=any` to separate active/dropped; ask whether the target is still an expected target.

**Step 3 — Read raw `up`:** does `up{job="..."}` have series 1, series 0, or an empty vector? Do not start with `up==0` and read an empty vector as "healthy".

**Step 4 — Read the raw metric:** peel back label filters to rule out selector mistakes; compare raw HTTP `/metrics` against samples after metric relabeling.

**Step 5 — Compare instant vs range:** raw M, `last_over_time(M[5m])`, `count_over_time(M[5m])`, `absent(M)`, and `absent_over_time(M[5m])`.

**Step 6 — Analyze timestamps:** use `time() - timestamp(M)` only while M is still selected; if the source emits explicit timestamps, check `honor_timestamps` and `track_timestamps_staleness`.

**Step 7 — Trace query-time behavior:** is Grafana querying instant or range? Are query step, lookback delta, `offset`, `@`, and dashboard reducers making old results still appear?

**Step 8 — Inspect rules:** are recording rules still computing from old samples? Do `for`/`absent_over_time` alerts have policy-aligned latency? Is Alertmanager routing and delivering?

**Step 9 — Fix at the right layer:** fix the exporter if a metric was omitted; fix connectivity when `up=0`; fix discovery/relabeling if a target vanished; fix selectors/queries when labels changed; never delete TSDB/WAL without evidence.

**Step 10 — Write a regression test:** save a check for metric presence, expected target count, timestamp freshness, and Grafana No data if the incident risks recurring.

## 24. Practice exercises with suggested answers

### Exercise 1 — Selecting a sample at evaluation timestamp

A metric has samples `M=10` at 10:00:00, `M=12` at 10:00:15, `M=14` at 10:00:30. No stale marker. Which value does an instant query at 10:00:35 within lookback pick?

**Answer:** value **14** at 10:00:30, because it is the latest qualifying sample, not interpolated to 15. If lookback were configured too small to include the sample, the result could differ.

### Exercise 2 — 5-minute lookback and stale markers

`M=100` at 10:00:00, stale marker at 10:00:15, instant query at 10:00:20. Is 100 selected again because it is only 20 seconds away?

**Answer:** **no**. The marker indicates the series is no longer current; an instant selector after the marker does not reach back to the pre-marker sample merely because it falls within lookback.

### Exercise 3 — Instant M empty, range M still has data

At 10:01, instant `M` is empty while `last_over_time(M[5m]) = 100`. Is there a contradiction?

**Answer:** no. Instant selectors respect staleness; range functions still read historical samples in the window. This is not proof the exporter is currently emitting M.

### Exercise 4 — Scrape error or omitted metric?

Case A: `up=0`, instant metric M empty. Case B: `up=1`, instant metric M empty. Distinguish the causes.

**Answer:** A points to scrape failure, check `lastError`/network/HTTP; B points to exporter omitting M, metric relabel/drop, labels/selector, or instrumentation. Both can still hold M samples in a recent range.

### Exercise 5 — Why doesn't `up==0` detect a removed target?

After file SD becomes `[]`, `up{job="demo-time"}` vanishes. Can `up==0` be replaced with `up!=1` to detect this completely?

**Answer:** no. Both comparisons require a present `up` series. Once a target is removed and `up` goes stale, you must use expected inventory or `absent(up{job="demo-time"})` if the job is guaranteed to always have at least one target.

### Exercise 6 — Latency of `absent_over_time`

Metric M stopped being emitted and went stale, yet its last sample sits 40 seconds before evaluation time. `absent(M)` can equal 1; what does `absent_over_time(M[5m])` return?

**Answer:** `absent_over_time` returns an **empty vector**, because a sample remains inside the 5-minute window. Only after zero samples remain across the entire window can it return 1.

### Exercise 7 — `time() - timestamp()` when series is stale

M is stale. Does `time() - timestamp(M)` return 300 seconds, 0 seconds, or an empty vector?

**Answer:** usually an **empty vector** because `timestamp(M)` on an instant selector has no series left; there is no value to compute age. A separate absence alert is needed.

### Exercise 8 — Why doesn't `timestamp(last_over_time(M[1h]))` meet the goal?

An operator uses that expression to find the original timestamp of the last sample before M disappeared. What is the issue?

**Answer:** `last_over_time` yields an instant vector result at **evaluation timestamp**; `timestamp()` on its output is not guaranteed to return the original timestamp of the sample inside the range. To obtain the timestamp of the last sample via a specialized function, check version support for `ts_of_last_over_time`/feature flags or use appropriate API/series inspection.

### Exercise 9 — How long can a recording rule rate stay alive?

Raw Counter C is already stale, yet a recording rule computing `rate(C[5m])` still has output. Does that mean Counter data was just updated by the exporter?

**Answer:** no. `rate` can compute from historical samples remaining in the window as long as enough samples exist. Check raw instant C and `up`/metric presence to know whether the exporter is still supplying C.

### Exercise 10 — Grafana last non-null

A Stat panel shows `Last not null = 850`, while an instant query of the raw Counter at the current time is empty. Is the panel wrong?

**Answer:** not necessarily wrong as a range calculation, yet **wrong if labeled "current value"**. Specify the timestamp, use an instant query, panel freshness/no-data, or change the reducer and display label.

### Exercise 11 — "No errors" vs "no metrics"

For one hour, there is no `http_requests_total{status="500"}` series. Can you conclude the error rate is 0%?

**Answer:** insufficient evidence. The exporter may not have initialized the error series, may have lost all HTTP metrics, or the selector may be wrong. Verify request denominator, `up`, instrumentation contract, and labels. Only report 0% when there is valid evidence of requests and zero errors.

### Exercise 12 — Explicit timestamps

An exporter returns HTTP 200 steadily every 15 seconds yet always emits samples with timestamps from three hours ago. Does `up=1` mean business metrics are updating in the present?

**Answer:** no. `up` shows scrapes succeed; sample timestamps may be old due to exporter logic or `honor_timestamps`. Inspect raw timestamps, compute age, and verify ingestion config; never use `up` alone as proof of freshness.

### Exercise 13 — Duplicates in target inventory

After a rollout, two differently labeled targets scrape the same exporter. `sum(rate(requests_total[5m]))` doubles even though real traffic did not change. Is this related to query-time staleness?

**Answer:** it can happen alongside a rollout, yet **the cause of double counting is duplicate scrapes/series**, not lookback delta. Check scrape URLs and final labels, avoid unintentionally summing two copies; fix discovery and aggregation rules.

### Exercise 14 — Alerting time

Rule `absent_over_time(M[10m])` has `for: 2m`. M stops being emitted. Why doesn't the alert typically fire after exactly 2 minutes?

**Answer:** it must wait for the 10-minute window to contain **no M samples**, and then the absence condition must stay true for `for: 2m` across evaluation cycles. Latency is also affected by last sample time and evaluation schedule.

### Exercise 15 — Choosing the right three alerts

A checkout service must have two exporters and each exporter always emits `checkout_requests_total`. Propose three alert rules.

**Answer:** (1) `up == 0` for active target scrape errors; (2) `(up == 1) unless on(job,instance) checkout_requests_total` for mandatory metric omitted while scrapes still succeed; (3) expected inventory `unless on(job,instance) up` or expected target count to catch exporters dropped from discovery. Optionally add an age rule while the metric exists and policy defines a latency bound.

## 25. Summary: checklist before declaring data is still current

Before trusting a Grafana panel, PromQL query, or alert to describe **the present**:

- [ ] Clearly identified the `/api/v1/query` evaluation timestamp or each `step` of `query_range`.
- [ ] Distinguished **instant selectors** from **range selectors** and `_over_time` functions.
- [ ] Understood default lookback is typically 5 minutes yet **does not extend series lifetime past a stale marker**.
- [ ] Know that failed scrapes can produce `up=0`, while a target leaving discovery eventually leaves **no `up`**.
- [ ] Know that an exporter can omit metric M in a **successful** scrape, leaving `up=1` while M goes stale.
- [ ] Compared instant `M`, `last_over_time(M[W])`, `count_over_time(M[W])`, and `absent(M)` during investigation.
- [ ] Did not interpret `last_over_time` or `present_over_time` as proof a metric **is currently being emitted**.
- [ ] Used `time() - timestamp(M)` only to measure sample age **still selected by an instant selector**.
- [ ] Did not use `timestamp(last_over_time(M[W]))` to claim the original timestamp of the last sample.
- [ ] Checked exceptions for explicit timestamps, `honor_timestamps`, and `track_timestamps_staleness` per version.
- [ ] Have separate alerts for **scrape DOWN**, **mandatory metric missing despite UP**, and **expected target lost**.
- [ ] With multiple instances, did not use `absent(metric{job="..."})` as a per-instance missing check.
- [ ] Dashboard does not display `Last not null` of an old sample under a "current" label.
- [ ] Did not use `or vector(0)` to mask telemetry loss in request latency, error ratio, or availability.
- [ ] Checked relabeling, service discovery, `job/instance` labels, and metric exposition before altering TSDB.
- [ ] Know that Counter `rate` can keep producing results from historical samples after the raw metric goes stale.
- [ ] After remediation, verified **new samples are genuinely being ingested** and missing intervals remain accounted for.
- [ ] Assessed impact on recording/alerting rules, Grafana, retention, cardinality, and operational runbooks.

### References for your running Prometheus version

- **Prometheus — Querying basics, selectors, staleness, lookback, and @/offset:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Query functions, absent/absent_over_time/last_over_time/timestamp:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — HTTP API, query and query_range:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus — Configuration, honor_timestamps and track_timestamps_staleness:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Understanding metric types:** https://prometheus.io/docs/concepts/metric_types/

**Conclusion:** Prometheus does not equate "once had a sample" with "currently has a live value". **Lookback** picks the nearest sample when scrapes and query times do not align; **staleness** stops a series from appearing in instant queries once it is no longer emitted or its target is no longer active per ingestion rules. **Range queries still read history**, so `last_over_time` and sometimes even `rate` can still return results after the raw metric has gone stale. To reliably operate the **discovery → scrape → TSDB → PromQL → rules → Grafana** pipeline, inspect **target state, metric presence, sample age, and expected inventory** together. That is how you avoid mistaking stale data for fresh data, avoid reporting fake zeros, and catch telemetry blind spots promptly.
