# Distinguishing Active Series Count from Series Creation and Removal Rates

A Prometheus system can report **100,000 time series in the TSDB head** for hours on end, while still creating thousands of new series and removing thousands of old ones every minute. Looking only at total series count, an operator might assume the system is stable. In reality, constantly spawning and retiring label combinations can place heavy load on the WAL, head block, index, CPU, memory, and `remote_write` paths.

In the **Metric Design** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson focuses on distinguishing **the number of series currently held in the head (point-in-time cardinality)** from **the rate of series creation and removal (series churn)**. This foundation guides label design, explains effects across scraping, discovery/relabeling, PromQL queries, recording/alerting rules, and helps control TSDB performance when integrating Grafana or remote backends.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish current series count, newly created series over an interval, and series removed from the TSDB head.
2. Correctly interpret `prometheus_tsdb_head_series`, `prometheus_tsdb_head_series_created_total`, `prometheus_tsdb_head_series_removed_total`, and `scrape_series_added`.
3. Use PromQL to observe cardinality trends, series creation/removal rates, and identify scrape targets causing churn.
4. Understand why head series does not mean "series currently emitting samples," why removal lags, and why churn metrics are not disconnected-target counters.
5. Diagnose series churn caused by dynamic labels, Kubernetes labels, raw URLs, request IDs, and target lifecycles; choose safe instrumentation and relabeling strategies.
6. Design dashboards and alerts that avoid confusing **growing cardinality** with **high churn where head series barely rises**.

## 2. Series Identity and Two Distinct Measurements

A time series is identified by its **metric name** (internal label `__name__`) plus all **label name/value** pairs. Timestamps and sample values change without altering series identity.

```text
http_requests_total{job="checkout",instance="api-1",method="GET",route="/pay"}
http_requests_total{job="checkout",instance="api-1",method="POST",route="/pay"}
http_requests_total{job="checkout",instance="api-2",method="GET",route="/pay"}
```

These are **three distinct series**. A new request increments the Counter value of the first series **without creating a new series** as long as all labels remain the same.

Conversely:

```text
http_requests_total{job="checkout",instance="api-1",request_id="req-10001"} 1
http_requests_total{job="checkout",instance="api-1",request_id="req-10002"} 1
http_requests_total{job="checkout",instance="api-1",request_id="req-10003"} 1
```

Each new `request_id` introduces a new series identity. When request IDs are continuously regenerated, older series stop receiving samples while newer series keep appearing.

### Two Operational Questions That Must Be Asked Separately

| Question | What to Observe | What Not to Infer |
|---|---|---|
| **How many series are currently held in the TSDB head?** | Gauge `prometheus_tsdb_head_series` | Does not mean every series was still present in the latest scrape |
| **Over an interval, how many series were created?** | Counter `prometheus_tsdb_head_series_created_total` with `rate()`/`increase()` | Cannot be inferred from a head series snapshot |
| **Over an interval, how many series were removed from the head?** | Counter `prometheus_tsdb_head_series_removed_total` with `rate()`/`increase()` | Does not equal the exact count of lost targets or series turning stale at that moment |
| **Which target is introducing many new series?** | `scrape_series_added` by `job` and `instance` | Not an exact measure of series deleted from the TSDB |

**Cardinality** in this context usually refers to the **number of series or distinct label combinations** within a given scope/instant. **Churn** describes the **rate of turnover in series identities over time**, typically measured in creations per second/minute alongside removals.

## 3. What Does the TSDB Head Contain? Why "Active" Can Mislead

Prometheus Server keeps recent data in the **TSDB head**, backed by the Write-Ahead Log (WAL), before cutting TSDB blocks and running compaction. A series that stops being exported by a target does not necessarily vanish from the head on the very next scrape. Staleness mechanics, block cutting times, head truncation, and retention schedules govern when a series is removed.

```mermaid
flowchart LR
    E["Exporter /metrics"] -->|"scrape"| I["Ingest samples + labels"]
    I --> H["TSDB head<br/>series retained"]
    I --> W["WAL"]
    H --> B["Blocks / compaction"]
    H --> C["New series entering head<br/>created_total"]
    H --> R["Series removed from head<br/>removed_total"]
```

The diagram shows conceptual relationships; the `created_total` and `removed_total` counters **record events inside the TSDB head**, not a separate sample-forwarding stage.

There are three distinct conceptual layers:

1. **Series exported in the current scrape:** metric/label combinations returned by an exporter in one scrape. If a target dies or a metric is deleted, they disappear from the response.
2. **Series returnable by instant queries:** depends on the latest sample, staleness markers, and PromQL's lookback delta. A stale series stops appearing in instant queries.
3. **Series still retained by the TSDB head:** `prometheus_tsdb_head_series` reflects series inside the head structure, including series not yet evicted from storage structures even though they no longer have live samples for instant queries.

These three numbers **do not necessarily match**. When checking whether a metric source still returns values in Grafana, do not treat head series as an exact proxy. When sizing RAM/TSDB, `prometheus_tsdb_head_series` is more informative than merely counting series visible in an instant vector.

> **Scope:** `prometheus_tsdb_head_...` metrics apply to **Prometheus Server with a local TSDB**. Prometheus Agent mode primarily uses an Agent WAL to forward data and does not serve local TSDB queries like Server mode; metric names and observability behavior must be verified on the exact mode and version in use.

## 4. Example: Stable Head Series Count Yet High Churn

Suppose a system holds around 100,000 series. Every minute, 1,200 new series appear because an app puts a dynamic ID into a label; older series are periodically evicted from the head during cleanup cycles.

| Time (illustrative) | Head Series | Created in Interval | Removed in Interval |
|---|---:|---:|---:|
| 10:00 | 100,000 | — | — |
| 10:05 | 100,100 | 6,000 | 5,900 |
| 10:10 | 100,050 | 6,100 | 6,150 |
| 10:15 | 100,000 | 5,950 | 6,000 |

Over 15 minutes, the series count stays around **100,000**, yet **18,050 creations** and **18,050 removals from the head** occurred in this illustrative table. Average creation rate:

\[
\frac{18\,050}{15 \times 60} \approx 20.06\ \text{series/second}
\]

This is an idealized example; in reality, eviction **lags behind when an exporter stops emitting a metric**, and not every eviction corresponds to a single request or target disappearing just then.

By contrast, scaling a system from 100,000 to 200,000 series can cause `head_series` to jump once and then **created rate** drops back near 0. These two scenarios call for different actions:

- **High cardinality, low churn:** many series retained persistently, creating baseline pressure on RAM/index/queries.
- **Stable cardinality, high churn:** identities keep turning over, putting pressure on series lifecycle, WAL, index, and remote write even when current series count barely grows.
- **High cardinality, high churn:** demands heavy baseline resources while continuously creating and garbage-collecting series; usually warrants top investigation priority.

### Estimating New Series Over Time

If just one metric generates **500 new `request_id` values per minute**, in a single day it can produce:

\[
500 \times 60 \times 24 = 720\,000
\]

**720,000 new series identities/day** for that metric alone, even if only a few hundred requests are active in any given minute. This is not the number of series guaranteed to coexist simultaneously in the TSDB head; it indicates **identity turnover**. If the metric is a classic Histogram with multiple buckets, series count multiplies further across buckets, `_sum`, and `_count`.

## 5. Three Core Prometheus TSDB Self-Metrics

When Prometheus scrapes its own `/metrics` endpoint, three key metrics are available:

| Metric | Type | Interpretation |
|---|---|---|
| `prometheus_tsdb_head_series` | Gauge | Number of series **currently present in the TSDB head block** at measurement time. |
| `prometheus_tsdb_head_series_created_total` | Counter | Total series **created in the head**, since counter start/reset. |
| `prometheus_tsdb_head_series_removed_total` | Counter | Total series **removed from the head**, since counter start/reset. |

The `*_total` counters can reset when Prometheus restarts. Always apply `rate()` or `increase()` to **each individual counter series before aggregating**.

### 5.1. Current Head Series Count

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

This query returns a value for each scraped Prometheus Server, usually distinguished by `instance`. If two HA Prometheus servers scrape the same targets, **do not blindly add** their two numbers and claim that many unique series platform-wide: both servers may hold copies of the same sources.

Check the peak over an interval:

```promql
max_over_time(prometheus_tsdb_head_series{job="prometheus"}[6h])
```

This is the maximum **across scraped samples**, not guaranteed to catch a brief spike occurring between scrapes.

### 5.2. New Series Creation Rate

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

Unit: **series creations/second** per Prometheus Server. To estimate creations over an hour:

```promql
increase(prometheus_tsdb_head_series_created_total{job="prometheus"}[1h])
```

`rate()` and `increase()` handle normal Counter resets and perform time-window extrapolation, so `increase()` can return **fractional values**; do not treat it as an exact integer count of series.

### 5.3. Head Series Removal Rate

```promql
rate(prometheus_tsdb_head_series_removed_total{job="prometheus"}[5m])
```

```promql
increase(prometheus_tsdb_head_series_removed_total{job="prometheus"}[1h])
```

Removals can happen **in batches** during head truncation/compaction, so charts may show sharp spikes. Do not infer that the system deleted that exact number of series from all TSDB blocks or remote storage. Historical data remains until each component's retention and compaction policies process it.

### 5.4. Can You Subtract Removed from Created to Calculate Active Series?

Ideally, the change in retained items looks like:

\[
\Delta\text{HeadSeries} \approx \text{Created} - \text{Removed}
\]

In practice, **do not use that subtraction as a substitute** for `prometheus_tsdb_head_series` to compute "active" series. Reasons include:

- Both counters can reset on process restarts; scrape samples and `rate()` windows introduce extrapolation.
- Series removals are delayed and spike on GC/head truncation schedules.
- The Gauge measures an actual head snapshot, not a continuous integral of two arbitrary rate queries.
- Ingestion changes, backfills, restarts, or stale data can make time-window views diverge.

Inspect **all three charts**: the head series Gauge, the creation rate, and the removal rate. Each answers a separate question.

## 6. Per-Target Churn Metric: `scrape_series_added`

The three metrics in Section 5 describe the **TSDB head for the entire Prometheus Server**. To pinpoint which target is continuously creating new identities, use:

```promql
scrape_series_added{job="checkout"}
```

Prometheus automatically generates `scrape_series_added{job="...",instance="..."}`: the **approximate number of new series in the target's most recent scrape**. This is a per-scrape Gauge, **not a cumulative Counter**. To sum the approximate new series across scrapes over a window, use:

```promql
# Top 10 targets introducing the most new series over one hour.
topk(
  10,
  sum by (job, instance) (
    sum_over_time(scrape_series_added[1h])
  )
)
```

To inspect by job, aggregate by `job`:

```promql
topk(
  10,
  sum by (job) (
    sum_over_time(scrape_series_added[1h])
  )
)
```

**Note on limitations:** `scrape_series_added` is an **estimate based on the scrape target's cache**, which can be higher or lower than actual TSDB creations. When a new target is discovered, Prometheus restarts, or scrape configs change, cache reinitialization can make "new" series jump sharply. A failed scrape can also affect the measurement. Therefore use it for **ranking suspects and investigating**, not as an exact count to reconcile arithmetically against head counters.

`sum_over_time(scrape_series_added[1h])` **sums values across individual scrapes** in an hour; it is not the `rate()` of a Counter. When comparing jobs with different scrape intervals, factor in **scrape count**, traffic levels, and target behavior, otherwise differences may reflect interval length rather than label churn.

### Comparing Samples and Added Series

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

```promql
scrape_series_added{job="checkout"}
```

For example, a target consistently returns around **3,000 samples/scrape**, yet `scrape_series_added` is near **1,000** on most scrapes. With a 15-second scrape interval, that is a strong red flag for **very high churn**. Conversely, a newly appeared target showing 3,000 series on its **very first scrape** is normal; watch over multiple intervals to see whether the issue persists.

Do not confuse **samples** with **series**: one series can receive thousands of samples over time, whereas churning series may get only one sample and vanish.

## 7. Why Do Rising Series Count and Rising Churn Affect Performance Differently?

| Symptom | High and Stable Cardinality | High Churn |
|---|---|---|
| TSDB head | Many series coexist simultaneously, increasing memory usage | New series constantly created and old ones periodically GC'd; memory/index fluctuate |
| WAL | Steady sample stream for active series | Extra series identities/metadata and higher write/turnover overhead |
| Index/chunks | Many series to index and scan on query | Many identities shifting across blocks, burdening indexing, compaction, and retention |
| PromQL | Broad selectors can return very many series | Long range windows may process many **distinct series over time** even if few exist at any instant |
| Remote write | Cost scales with series count and sample rate | Lots of new metadata/series, queue pressure, backend ingestion, and churn quotas |
| Incident analysis | Find metrics or labels with too many combinations | Find short-lived labels/targets driving created and `scrape_series_added` counts |

In a Kubernetes cluster, labels like `pod` or `instance` naturally change when workloads reschedule. Churn from autoscaling is **not automatically a bug**. Weigh the turnover rate against rollout cadence, SLOs, and resource budgets. What is genuinely suspicious is label values **changing per request, session, transaction**, or dynamically generating metric names continuously.

### Cardinality Can Still Be High Even When Creation Rate Is 0

A metric with **30 routes × 10 methods × 6 statuses × 50 instances** can produce up to:

\[
30 \times 10 \times 6 \times 50 = 90\,000\ \text{series}
\]

If labels are stable, after warm-up the **creation rate can be low**, yet Prometheus must still hold and query many series. Adding a new `customer_id` label with 50,000 values can both spike cardinality and drive continuous churn.

### Churn Can Still Be High Even When Head Series Barely Moves

An exporter that emits `in_progress_requests{request_id="..."}` only for currently running requests might have very few concurrent requests. Yet every request spawns a new identity and then stops emitting. Replace it with:

- **Gauge** `in_progress_requests` with stable labels such as `service` and `route` to track active requests.
- **Counter** `requests_total` to count received/completed requests.
- **Histogram** `request_duration_seconds` to observe processing duration distributions.

When you need request IDs to investigate individual requests, use **logs/tracing** instead of embedding them in Prometheus labels.

## 8. Finding the Culprit: Metric Names, Labels, and Targets

### 8.1. Start from Prometheus's Own Dashboard

A monitoring dashboard should include at least these panels:

1. `prometheus_tsdb_head_series`: series in the head per Prometheus instance.
2. `rate(prometheus_tsdb_head_series_created_total[5m])`: series created/second.
3. `rate(prometheus_tsdb_head_series_removed_total[5m])`: series removed/second.
4. `topk(10, sum by (job, instance) (sum_over_time(scrape_series_added[1h])))`: top targets adding new series in the past hour.
5. `scrape_samples_post_metric_relabeling` and `up`: scrape size and availability.
6. `process_resident_memory_bytes`, WAL/chunk activity, and `remote_write` queues if present: resource impact.

Place these panels side by side in Grafana to correlate **rollouts, HPA scaling, target discovery shifts, newly added metrics, and CPU spikes**. When dashboards query a remote backend fed by multiple HA Prometheus replicas, keep labels distinguishing **collector/replica** to avoid double-counting.

### 8.2. Inspecting TSDB Statistics via the API

Prometheus Server provides a stats endpoint:

```bash
# Assumed address for a Prometheus Server with TSDB query enabled.
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb?limit=20'
```

Common fields in the response:

| Field | What to Observe |
|---|---|
| `headStats.numSeries` | Series count in the head block at the time of the call |
| `seriesCountByMetricName` | Metric names with the most series |
| `labelValueCountByLabelName` | Labels with the most **distinct values** |
| `memoryInBytesByLabelName` | Byte size of label value strings as tallied by the API |
| `seriesCountByLabelValuePair` | Label name/value pairs appearing across the most series |

`memoryInBytesByLabelName` **does not equal total RAM consumed by a label**. It is a diagnostic statistic pointing toward areas to investigate. The API provides a cardinality snapshot and **does not directly measure creation and removal rates**; pair it with the head counters and `scrape_series_added`. This endpoint is a **read-only status API**; it does not require enabling Admin deletion APIs.

For instance, if `labelValueCountByLabelName` shows `request_id` with hundreds of thousands of values, inspect instrumentation right away. If `pod` has many values after a rollout, cross-check against actual Pod counts and replacement frequency instead of jumping to conclusions from one snapshot.

### 8.3. Analyzing the TSDB with `promtool`

With appropriate operational access and a **valid copy/snapshot** of TSDB data:

```bash
# Example analyzing blocks inside a Prometheus TSDB snapshot copy.
promtool tsdb analyze /path/to/tsdb-snapshot
```

`promtool tsdb analyze` inspects cardinality, label pairs, and churn across the blocks it reads. It does **not** replace real-time head counters, so use it for deep historical analysis or verifying labels generating excessive series. Read `promtool tsdb analyze --help` for your exact version to check flags, block scope, and output format. Never experiment directly against live production data in ways that risk corruption/deletion or unplanned resource pressure.

### 8.4. Should You Use PromQL to Count by Metric Name?

For a narrowed metric set, you can count series **currently queryable at the evaluation timestamp**:

```promql
count by (__name__) (
  {__name__=~"checkout_.*",job="checkout"}
)
```

This counts **queryable instant-vector series**, which neither equals total TSDB head series nor measures churn. Avoid broad selectors across the entire datastore on fast-refreshing dashboards: the diagnostic query itself can consume heavy memory/CPU. To see top metric names in the head block, the `/api/v1/status/tsdb` API is usually more appropriate.

## 9. Common Causes and How to Redesign Labels

| Source of Variation | Problematic Example | Change to Consider |
|---|---|---|
| Per-request ID | `request_id="0bd3..."` | Remove from metric labels; use trace IDs in logs/traces |
| Raw URL with ID | `path="/orders/927381"` | Use route template `route="/orders/{id}"` |
| User, session, or token | `user_id="12345"` | Group by finite categories like `tier="business"`; protect sensitive data |
| Timestamp or run ID | `run_id="20261206T..."` | Use a Gauge for last-run timestamp; never use timestamps as labels |
| Dynamic metric name | `checkout_request_927381_total` | Use one stable metric name grouped by finite labels |
| Short-lived pod/instance labels | Pod UID, container ID, instance IP changing on rollout | Keep only labels needed for diagnostics; consider aggregating by `deployment`/`service` |
| Over-dimensional histogram | 30 buckets × thousands of routes × many replicas | Pick buckets around SLOs and trim high-variance labels |
| Misconfigured service discovery | Target labels change on every scrape | Check `relabel_configs`, `job`, `instance`, and target lifecycle |

**Note:** Do not strip all `pod` or `instance` labels merely because they change; for infrastructure monitoring, they are often essential to isolate where failures happen. Decide based on query/alerting needs and correlation with logs/traces.

### Three Places Where Series Count Can Be Controlled

1. **Instrumentation at the source:** prioritize fixing metric names, route labels, metric types, and dimensions here. This stops churn before the exporter even builds `/metrics`.
2. **Target relabeling (`relabel_configs`):** select or modify targets and target labels **before scraping**; useful for dropping unneeded targets or normalizing discovery labels.
3. **Metric relabeling (`metric_relabel_configs`):** filter or modify samples **before ingestion**; can drop a metric or label if appropriate, but you must evaluate the risk of distinct series collapsing onto the same labelset and producing duplicate samples.

Example limiting churn from a metric carrying `request_id` by **dropping the entire unwanted metric** until the exporter can be fixed:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_request_debug_info"
        action: drop
```

This example only applies if `checkout_request_debug_info` is a debug metric **not needed for SLOs/alerts**. It keeps those series out of the local TSDB, though the exporter endpoint still builds and transmits the payload over HTTP; fixing instrumentation at the source remains far better.

**Do not mechanically strip `request_id` alone** if multiple samples of the same metric would end up sharing the exact same name and labelset after removal. Within a single scrape, they can create **duplicate series/samples** and fail the scrape. Converting "one series per request" into a true aggregated Gauge/Counter/Histogram requires changing how values are recorded in the application.

`write_relabel_configs` under `remote_write` only filters data **sent to remote backends**; it does not reduce cardinality in the Prometheus Server's local TSDB. Caps like `sample_limit` limit samples per scrape, but **do not directly limit total series identities created across multiple scrapes**.

## 10. Diagnosing from Symptoms: Three Contrasting Scenarios

### Scenario A — Head Series Rises, Created Rate Only Spikes During Rollout

A service scales up by 50 replicas, each exporting 2,000 series. At rollout time, creation rate spikes and head series climbs by roughly 100,000. After rollout finishes, creation rate returns near 0.

**Preliminary conclusion:** cardinality rose due to replica scale-out; likely intentional. Verify RAM, query latency, head chunks, and remote backend capacity; consider trimming labels/buckets or tuning scrape intervals. Low churn after rollout does not mean the new series are "free."

### Scenario B — Head Series Stays Flat, Yet Created Rate Remains Consistently High

An application adds `session_id` to a Counter. Early in the day it creates 1,000 series/s; later, most older series become stale and are GC'd on schedule. Head series may hover around a relatively flat level.

**Preliminary conclusion:** suspect churn from dynamic labels. Find targets with high `scrape_series_added` **across multiple scrapes**, inspect `labelValueCountByLabelName`, and audit the exporter and instrumentation code. Remove unneeded labels and re-measure both creation rate and head series.

### Scenario C — Removed Rate Jumps Suddenly, Yet Scrapes Remain Healthy

After a period with few new series creations, `prometheus_tsdb_head_series_removed_total` spikes right when the head block trims old data.

**Preliminary conclusion:** likely a routine TSDB **GC/head truncation cycle**; check alongside head series, creation rate, data age, compaction logs, and scrape health before blaming an outage. A target disappearing does not mean an immediate removal spike occurs at that exact instant.

## 11. Designing Alerts Without Misreading Churn

Thresholds must be grounded in your system's own baseline. The following expressions are **illustrative examples only**, assuming the self-scrape job has `job="prometheus"`:

```yaml
groups:
  - name: prometheus-series-health
    interval: 30s
    rules:
      - record: instance:tsdb_head_series_created:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{job="prometheus"}[5m]
          )

      - record: instance:tsdb_head_series_removed:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_removed_total{job="prometheus"}[5m]
          )

      - alert: PrometheusHeadSeriesHigh
        expr: prometheus_tsdb_head_series{job="prometheus"} > 1000000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "High series count in TSDB head on {{ $labels.instance }}"

      - alert: PrometheusSeriesCreationSustained
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{job="prometheus"}[15m]
          ) > 100
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: "Sustained series creation rate on {{ $labels.instance }}"
```

**Sanity check:** the 1,000,000 series and 100 series/s thresholds above are illustrative only; never copy them blindly into production. For a node holding only 50,000 series, 100 series/s is huge; for a large cluster with frequent rollouts, brief spikes can be normal.

`PrometheusHeadSeriesHigh` alerts on the current Gauge; `PrometheusSeriesCreationSustained` alerts on the **Counter rate** with a `for` duration long enough to filter out restarts or short target-onboarding bursts. Pair these with memory/CPU load, failed scrapes, and remote-write queue signals to prioritize response. A series churn alert does not confirm lost metrics.

Do not evaluate recording/alerting rules in **Prometheus Agent mode**, because Agent mode does not run rules locally; place them on Prometheus Server or a compatible backend/ruler. Validate rules with:

```bash
promtool check rules prometheus-series-health.yml
```

## 12. Hands-On Lab: Comparing Cardinality and Churn

### Preparation

- A **Server mode** Prometheus able to run PromQL queries and scrape its own `/metrics` endpoint.
- A test exporter/application with one metric using stable labels and one metric using dynamic labels; practice dynamic labels strictly in a lab, never generate large cardinality in production.
- Access to `/api/v1/status/tsdb`, **Status → Targets**, and `curl`.

Simple self-scrape example in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo
    static_configs:
      - targets: ["demo:8080"]
```

Replace `demo:8080` with the actual address Prometheus can reach. If Prometheus runs inside a container, `localhost:9090` refers to **inside the container**, so verify networking accordingly.

### Part A — Testing Stable Labels

Keep metric name and labels constant, incrementing only the Counter per request:

```text
# TYPE demo_requests_total counter
demo_requests_total{route="/pay",method="POST"} 10
```

Across multiple scrapes, if labels stay unchanged, **no new series are continuously created** for each request. Observe in PromQL:

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

Do not expect rate = 0 strictly: Prometheus and other targets also create series, including natural series generated when features are enabled.

### Part B — Testing Labels Changing on Every Scrape

Strictly in a test environment, change the `session_id` label value after each scrape:

```text
# Scrape 1
demo_requests_by_session_total{session_id="session-001"} 1

# Scrape 2
demo_requests_by_session_total{session_id="session-002"} 1

# Scrape 3
demo_requests_by_session_total{session_id="session-003"} 1
```

Compare:

```promql
scrape_series_added{job="demo"}
```

```promql
rate(prometheus_tsdb_head_series_created_total{job="prometheus"}[5m])
```

```promql
prometheus_tsdb_head_series{job="prometheus"}
```

`scrape_series_added` can jump on every label change, while head series does not immediately drop even after old metrics disappear from scrapes. Keep watching longer to see `prometheus_tsdb_head_series_removed_total` step up during head cleanup cycles. **Do not force the numbers to reconcile scrape-by-scrape.**

### Part C — Finding the Cause and Fixing the Metric

1. Run `curl -fsS 'http://localhost:9090/api/v1/status/tsdb?limit=20'`. Locate `demo_requests_by_session_total` or the `session_id` label in the cardinality statistics.
2. Open the `demo` `/metrics` endpoint and confirm the label changes every scrape.
3. Replace the per-session metric with an aggregated Counter using finite labels, such as `demo_requests_total{route="/pay",method="POST"}`.
4. Watch `scrape_series_added` over subsequent scrapes after the change: ideally it drops back near 0 (excluding initialization or unrelated sources).
5. Watch `created_total`, `removed_total`, and `head_series` to see that old series can linger in the head for a while; historical data can remain in blocks until retention expires.
6. Confirm dashboards and alerts still answer business questions accurately without needing `session_id` to measure throughput or latency.

### Four Self-Assessment Questions

1. **Does a flat head series count mean no new series are being created?** No. Many series can be created and removed simultaneously, keeping the total roughly unchanged.
2. **Does `prometheus_tsdb_head_series_removed_total` jump the instant a Pod is deleted?** Not necessarily. Removing series from the TSDB head depends on data lifecycle and internal cleanup cycles.
3. **Is `scrape_series_added` a Counter you can pass to `rate()` like `*_created_total`?** No. It reports the estimated new series **in a single scrape**, so inspect its value over time or use `sum_over_time()` when summing across scrapes.
4. **Is dropping `request_id` with relabeling always sufficient?** No. Multiple samples can collapse onto the same labelset. The right fix is instrumenting proper aggregated metrics at the source.

## 13. Quick Operational Checklist

| What to Check | Signal | Action If Abnormal |
|---|---|---|
| Is head series exceeding budget? | `prometheus_tsdb_head_series`, RAM, head chunks | Identify metric names/labels with many series; measure TSDB load |
| Are new series growing continuously? | `rate(prometheus_tsdb_head_series_created_total[5m])` | Find churning targets via `scrape_series_added` |
| Are removals happening in batches? | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Correlate with compaction/truncation, target issues, rollouts |
| Which target drives churn? | `topk(...sum_over_time(scrape_series_added[1h]))` | Inspect `/metrics` and labels on the suspect target |
| Which label has too many values? | `/api/v1/status/tsdb`, `promtool tsdb analyze` | Normalize routes, remove dynamic ID labels, trim combinations |
| Are both local and remote strained? | Head cardinality, pending queues, backend ingest rate | Audit `metric_relabel_configs`, `write_relabel_configs`, and backend limits |
| After fixing, do charts still show old series? | Head removal, stale markers, retention | Monitor across full TSDB cycles; distinguish current vs. historical data |

## 14. References

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity by metric name and labels.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head, WAL, blocks, retention, and storage behavior.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `scrape_series_added`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`.
- [Prometheus — HTTP API, TSDB stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): head series, metric name, and label name/value statistics.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming and label design.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): target and metric relabeling, sample limits.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `sum_over_time()`, and `max_over_time()`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): analyzing TSDB blocks with `promtool tsdb analyze`.

**Key takeaway:** `prometheus_tsdb_head_series` answers **"how many series are currently held in the head?"**, the `created_total`/`removed_total` counters answer **"how many were created/removed over an interval?"**, and `scrape_series_added` helps find **"which target is generating new series?"**. Always track **cardinality**, **churn**, and **label meaning** together; never assume the system is healthy merely because the head series graph looks flat.
