# Choosing Scrape Intervals Based on Need and Resource Budget

A system has 800 API pods, each exposing 1,500 time series. Someone proposes lowering <code>scrape_interval</code> from 30 seconds to 5 seconds so Grafana dashboards feel more "real-time" and alerts detect failures faster. At first glance it sounds reasonable: sampling metrics more frequently produces more data points. Yet across the same 1.2 million time series, this change raises ingested samples from roughly **40,000 to 240,000 samples/second**—a sixfold jump, not counting HTTP requests, network traffic, exporter overhead, WAL/TSDB, remote write, and queries over denser data. Worse, if an exporter takes 8 seconds to respond, <code>scrape_interval: 5s</code> does not even leave enough time for a scrape to finish.

On the other hand, setting every job to 5 minutes to "save resources" can cause a 45-second outage to never appear in a Gauge snapshot, leave <code>rate(...[1m])</code> without enough samples, and trigger incident alerts far too late. Therefore, **scrape interval is a decision about observability requirements and resource budgets, not merely a CPU tuning knob**.

Within the **Performance** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson explains how to choose scrape intervals across workload tiers, calculate costs, measure actual state, and coordinate with service discovery, labels, recording/alerting rules, PromQL, Grafana, and TSDB. All configuration values are illustrative examples; benchmark against your actual system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain <code>scrape_interval</code>, <code>scrape_timeout</code>, <code>evaluation_interval</code>, range selectors, and HTTP `query_range` <code>step</code> without confusing their roles.
2. Model costs using **targets × series/target ÷ interval**, distinguishing samples/second, HTTP requests/second, network bytes, and disk.
3. Evaluate impacts on **Counters, Gauges, classic/native histograms**, brief incidents, resets, and data resolution.
4. Pick intervals based on **time-to-detect** targets, metric volatility, and investigation needs rather than one global number for every job.
5. Write Prometheus YAML with global defaults and per-job overrides using valid timeouts.
6. Understand why faster scraping does not automatically translate into proportionally faster alerts or dashboards.
7. Choose PromQL rate windows with enough samples, avoiding <code>rate(...[1m])</code> on a job scraped every 2 minutes.
8. Configure and explain Grafana's <code>$__rate_interval</code> when one data source spans multiple scrape intervals.
9. Monitor <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>scrape_samples_post_metric_relabeling</code>, and Prometheus self-metrics.
10. Distinguish scrape timeouts, lost targets, missing series, changing labels, No data, and sparse scraping.
11. Follow an interval-change workflow covering baselines, capacity sizing, validation, canarying, rollback, and post-rollout checks.
12. Recognize when to **reduce cardinality or target counts** instead of simply lengthening scrape intervals.

## 2. What Is Scrape Interval?

Prometheus uses a **pull** model: on a schedule, it sends HTTP requests to a target's metrics endpoint (commonly <code>/metrics</code>), parses the exposition format, and writes samples to the TSDB. <code>scrape_interval</code> defines the **intended scheduled spacing between scrapes of each target**.

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
~~~

With the configuration above, Prometheus schedules each target to be scraped roughly every 30 seconds. Targets are not all scraped on the exact same second; the scheduler spreads phases to prevent thundering herds. Network delay, exporter latency, timeouts, OS scheduling, and server load mean samples are not spaced **exactly** 30.000 seconds apart.

| Concept | Role |
|---|---|
| <code>scrape_interval</code> | Scheduled spacing between scrapes of **one target** |
| <code>scrape_timeout</code> | Maximum time allowed for one scrape; **must not exceed** the interval |
| <code>evaluation_interval</code> | Default cadence for evaluating recording/alerting rule groups |
| <code>metric[5m]</code> | Raw sample lookback window behind **each evaluation** of a range-vector selector |
| <code>query_range step=1m</code> | Spacing between PromQL evaluation timestamps when clients request historical data |
| Grafana refresh <code>30s</code> | Frequency a panel re-runs its query; **does not** make targets get scraped more often |

Per current Prometheus configuration docs, the defaults when unset are **<code>scrape_interval: 1m</code>** and **<code>scrape_timeout: 10s</code>**. Some Helm charts or operators override these defaults, so always verify the **effective value** on the server itself. Never assume Prometheus scrapes every 15 seconds just because Grafana defaults to 15s.

## 3. Impact Chain of an Interval Change

~~~mermaid
flowchart LR
    C["Choose scrape_interval"] --> E["HTTP requests / exporter load"]
    C --> N["Network bytes / parsing"]
    C --> S["Samples/sec into TSDB"]
    S --> W["WAL / head / blocks / disk"]
    S --> R["Remote write if configured"]
    C --> F["Raw sample resolution"]
    F --> Q["PromQL rate/window / Grafana"]
    F --> A["Alert time-to-detect"]
    E --> T["Scrape duration / timeout / up"]
    T --> A
~~~

A **shorter** interval yields more samples and captures Gauge fluctuations better, while increasing requests, parsing, bytes, and storage pressure. A **longer** interval cuts ingestion load, yet yields sparser data, misses brief fluctuations, and can delay incident detection.

There is no rule that "shorter is always better." Balance **two competing goals**:

- **Observability value:** sufficient resolution to detect actionable incidents, satisfy SLOs, and support debugging.
- **Resource budget:** exporters can respond in time; Prometheus has CPU/RAM/network/TSDB headroom; remote storage and Grafana handle the total load.

## 4. Minimal Cost Model: Targets and Series

For a job group with:

~~~text
N = number of targets actively scraped
S = average time series written per target per scrape
I = scrape interval, in seconds
B = average HTTP response bytes per target per scrape
~~~

Steady-state estimates:

~~~text
Scrape requests/sec ≈ N / I
Ingested samples/sec ≈ N × S / I
Network response bytes/sec ≈ N × B / I
~~~

Across multiple jobs:

~~~text
Total requests/sec ≈ Σ (N_job / I_job)
Total samples/sec ≈ Σ (N_job × S_job / I_job)
Total response bytes/sec ≈ Σ (N_job × B_job / I_job)
~~~

These formulas **assume** stable target/series counts and response sizes, successful scrapes, and one sample per series per scrape. Reality adds self-generated metrics, dropped samples, staleness, recording rules, remote-write receivers, native histograms, retries/network overhead, and churn. Use these formulas for **hypotheses and sizing**, then verify with real measurements.

### Example: 800 Pods, 1,500 Series per Pod

~~~text
Active raw series = 800 × 1,500 = 1,200,000 series
~~~

| Scrape interval | HTTP requests/s | Estimated samples/s | Relative to 30s |
|---|---:|---:|---:|
| 5s | 160 | 240,000 | 6× |
| 10s | 80 | 120,000 | 3× |
| 15s | 53.3 | 80,000 | 2× |
| 30s | 26.7 | 40,000 | 1× |
| 60s | 13.3 | 20,000 | 0.5× |
| 120s | 6.7 | 10,000 | 0.25× |

Switching from 30s to 5s **multiplies samples sixfold without reducing active series**. Head series cardinality stays around 1.2 million at steady state, and per-series indexing/management work can remain heavy regardless of interval changes.

## 5. TSDB Storage: How Denser Sampling Increases Disk Usage

Using the TSDB sizing model:

~~~text
compressed_sample_bytes ≈ samples/sec × retention_seconds × bytes/sample
~~~

Assuming 40,000 samples/second, 15-day retention, and 1.5 bytes/sample (**assumed** for calculation):

~~~text
15 × 86,400 = 1,296,000 seconds
40,000 × 1,296,000 = 51,840,000,000 samples
51.84 billion × 1.5 = 77.76 billion bytes ≈ 72.4 GiB sample bytes
~~~

Lowering the interval from 30s to 5s increases estimated sample bytes from **~72.4 GiB to ~434.5 GiB** over the same 15 days, **excluding** index, head, WAL, compaction buffers, series churn, snapshots, and filesystem overhead. This is neither a full PVC forecast nor a guaranteed fixed compression ratio; measure directly.

Prometheus documentation emphasizes: **reducing series count is usually more effective than lengthening the scrape interval** for storage savings because series management and index overhead can be substantial; moreover, high-cardinality labels inflate RAM and query CPU.

## 6. Non-TSDB Costs You Must Not Overlook

| Resource | Why shorter intervals increase load | How to measure |
|---|---|---|
| Exporter CPU | Must collect/serialize metrics more frequently | Application/exporter CPU + scrape duration |
| HTTP network | Sends requests/responses more frequently | Bytes/s, request rates, response sizes |
| TLS/network overhead | Connections, handshakes/headers, request scheduling | Network telemetry, connection metrics |
| Parsing/labels | Prometheus parses and validates labels/samples more often | Prometheus CPU, append rate |
| TSDB WAL | More samples written to WAL/chunks over time | Disk I/O, WAL/head metrics |
| Local disk | More samples for the same retention window | Bytes/free disk over time |
| Remote write | Queues more samples and outbound bytes | Remote write queue/backlog/retries |
| Query CPU | Historical range queries scan more raw samples | Query duration, active queries |
| Service discovery | Dynamic target counts impact scrape scheduling | Active/dropped targets and target churn |
| Prometheus's own observability | Scrape backlog/timeouts, OOM if total load exceeds capacity | Prometheus self-metrics, logs |

Changing the interval only adjusts **frequency**. It does not fix an exporter exposing `http_requests_total{user_id="..."}` with millions of labelsets; in that case, fix instrumentation/cardinality first.

## 7. Choosing Resolution by Metric Type

Periodic scraping is not event tracing. It reads **a snapshot or cumulative value** at scheduled timestamps.

| Metric type | What can sparse scraping miss? | Notes |
|---|---|---|
| **Gauge**: CPU %, memory, queue depth | Can miss brief spikes that appear and vanish between scrapes | If 10s reaction is needed, 60s scraping is usually insufficient |
| **Counter**: `requests_total`, `errors_total` | Cumulative increments still show across two samples, yet **exact timing** within the interval is unknown; multiple resets between scrapes can lose increments | `rate()` needs at least two raw samples in the window |
| **Classic histogram** | Cumulative bucket counters do not lose properly instrumented events, yet **temporal resolution** of distribution shifts decreases | Buckets multiply time series; measure cardinality |
| **Native histogram** | Histogram samples capture cumulative distributions, yet scrape timing still bounds temporal detail | Cost/compatibility vary by version and schema |
| **Summary quantiles** | Exporter internal window quantiles can shift/expire between scrapes; hard to aggregate across instances | Do not substitute directly for histograms when service-wide p95 is needed |
| **Timestamps/age gauges** | Exported timestamp values help compute event age between scrapes | Still requires present samples and valid lookback |

**Example:** Gauge `queue_depth` hits 1,000 for 20 seconds between two 1-minute scrapes, then drops to 0. Prometheus may **record no sample showing 1,000**. Yet Counter `queue_processed_total` rising by 1,000 during those 20 seconds will still show the total increase on the next scrape, provided it did not reset and the scrape succeeded. Even so, two Counter samples one minute apart **cannot tell you** which 20 seconds held all 1,000 events.

## 8. Scrape Interval Does Not Directly Equal "Real-Time"

Scraping a target every 15 seconds **does not** mean Grafana panels update in 15 seconds, or that on-call definitely knows about failures within 15 seconds:

~~~text
Signal changes in application
   ↓ updates metric on exporter
Wait for scheduled scrape
   ↓ HTTP request/response; timeouts/retries vary
Raw sample lands in Prometheus TSDB
   ↓ Grafana refresh / rule group evaluation
PromQL query violates threshold
   ↓ alert `for` duration (if configured)
Alert fires and reaches Alertmanager
   ↓ group_wait / routing / network
Notification reaches on-call
~~~

These latencies **do not overlap**. Increasing scrape frequency only speeds up one stage of the pipeline and may barely improve alerting if <code>for: 15m</code> and a <code>rate(...[10m])</code> window dominate total delay.

## 9. Incident-Detection Needs Drive the Interval

Before picking a number of seconds, answer:

1. What is the shortest outage that **must** be detected?
2. Is the signal a Gauge or a cumulative Counter/histogram?
3. Does the alert actually act at pod, service, cluster, or batch-job level?
4. How many samples do SLOs and error budgets require to distinguish real errors from noise?
5. What is the latency from scrape to rule evaluation and Alertmanager?
6. Do graphs need 15-second drill-down, or is 1-minute resolution enough?
7. How fast does the exporter respond at p95/p99?
8. Have target/series counts, labels, histogram buckets, and retention been sized?

A **20-second** Gauge incident can be missed with a **60-second** interval, yet that does not mean every job needs **5 seconds**. A payment health job may warrant high resolution; a slow-changing node inventory Gauge can use a longer interval.

### Suggested Tiered Starting Table for Benchmarking

| Purpose tier | Initial test interval | Further factors to evaluate |
|---|---|---|
| Critical API SLIs, high request rate | 10–15s or 30s | SLOs, exporter load, alerting, histograms, capacity |
| Standard APIs | 15–30s | Responsiveness needs, scrape duration, sample volume |
| Node/system metrics | 30–60s | CPU/Gauge spikes, autoscaling, infrastructure |
| Batch jobs / slow-changing metrics | 1–5m | Jobs finishing between scrapes, Pushgateway/Push vs. pull fit |
| Low-churn metadata | 2–5m or alternative collection | Avoid scraping too many nearly static series |
| Blackbox outage probes | 15–30s if SLO requires | Probe timeouts, destination counts, network load |

**These are not mandatory Prometheus defaults or industry-standard SLO rules.** Start by choosing **resolution matching operational needs**, then verify budget. If an alert must detect failures within 30 seconds, design measurement, rule, and notification stages end-to-end—do not just set <code>scrape_interval: 15s</code>.

## 10. Do Not Use One Interval for All Jobs

Prometheus supports global defaults and **per-<code>scrape_config</code> overrides** for each job. When target groups have different needs, split them into jobs so each scrapes on an appropriate schedule.

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  # Critical API needing high resolution.
  - job_name: "checkout-api"
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-a:8080", "checkout-b:8080"]

  # Node metrics changing at moderate pace.
  - job_name: "node"
    scrape_interval: 30s
    scrape_timeout: 8s
    static_configs:
      - targets: ["node-a:9100", "node-b:9100"]

  # Expensive collector, only long-term trends needed.
  - job_name: "inventory-exporter"
    scrape_interval: 2m
    scrape_timeout: 20s
    static_configs:
      - targets: ["inventory-exporter:9200"]
~~~

**Note:** individual jobs/targets may support overrides via service discovery or Operator depending on version and architecture. In basic YAML, <code>scrape_interval</code> is a job-level field; there is no standard way to set <code>scrape_interval: 5s</code> for **a single metric name** inside the same <code>scrape_config</code>.

If one <code>/metrics</code> endpoint exposes 1,000 metrics, the job's scrape interval applies to **the entire endpoint**. To sample some metrics fast and others slowly, consider splitting instrumentation endpoints/collectors or jobs carefully and measuring cost rather than assuming Prometheus splits cadences by metric name.

## 11. Scrape Timeout: Hard Constraint and Trade-offs

By Prometheus configuration rules, <code>scrape_timeout</code> **must not exceed <code>scrape_interval</code>**. Defaults are 10s timeout and 1m interval; when lowering interval to 5s, you **must adjust timeout** if it was still 10s.

~~~yaml
# Invalid example: timeout exceeds interval.
scrape_configs:
  - job_name: "bad-job"
    scrape_interval: 5s
    scrape_timeout: 10s
    static_configs:
      - targets: ["host:9090"]
~~~

~~~yaml
# Valid interval/timeout relationship, though not yet guaranteeing real performance.
scrape_configs:
  - job_name: "fast-job"
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets: ["host:9090"]
~~~

If an exporter routinely takes 4 seconds to respond, a 3-second timeout causes many scrapes to **fail**, flipping <code>up=0</code> and creating gaps. Proper fixes include optimizing the collector, caching on the exporter, splitting heavy metrics to a slower job, or **not using 5s** on that target.

**You do not need timeout equal to interval.** Leaving margin between p95/p99 scrape duration and interval gives the scheduler/target recovery headroom and lowers overlap risk. Still, this is a trade-off, with no universal timeout/interval ratio.

## 12. p95/p99 Scrape Duration Determines Feasibility

A practical rule: if normal scrapes take nearly as long as the interval, a minor network or exporter hiccup causes scrapes to fall behind and stresses observability.

~~~text
Job A: scrape interval = 15s, scrape timeout = 5s
       scrape duration p99 = 0.9s  → healthy headroom

Job B: scrape interval = 10s, scrape timeout = 8s
       scrape duration p99 = 7.5s  → close to timeout and interval

Job C: scrape interval = 5s, scrape timeout = 3s
       scrape duration p99 = 4s    → many scrapes will time out
~~~

These p99 numbers are **hypothetical**. Measure via target self-metrics, inspect endpoint runtime, and examine tail latency (not just the mean). If 5s scraping is needed yet the exporter takes 10s for certain telemetry, fix the collector or split endpoints—**do not blindly shrink timeout just to pass config validation** and accept lost samples.

## 13. The <code>rate()</code> Window Must Be Long Enough Relative to Interval

<code>rate(counter[W])</code> uses Counter samples inside window <code>W</code> preceding the evaluation timestamp. It requires **at least two samples** to compute a rate; however, **two** is a syntactic minimum, not a good target for stability or resilience against missed scrapes.

Estimated samples per window under steady, successful scrapes:

~~~text
samples_per_window ≈ W / scrape_interval
~~~

| Job interval | Window <code>[1m]</code> | <code>[5m]</code> | <code>[15m]</code> |
|---|---:|---:|---:|
| 5s | ~12 | ~60 | ~180 |
| 15s | ~4 | ~20 | ~60 |
| 30s | ~2 | ~10 | ~30 |
| 60s | ~1 | ~5 | ~15 |
| 120s | ~0–1 | ~2–3 | ~7–8 |

These are **approximate**: PromQL windows use exact time bounds and real scrapes vary with phase alignment, missed scrapes, and staleness. With a 60s scrape interval, <code>rate(...[1m])</code> will frequently lack two raw samples inside that window.

### Initial Window Design Principle

A helpful heuristic for dashboards and alerts is picking a rate window large enough for **at least ~4 scrape cycles**, increasing it if the source occasionally drops scrapes, has low traffic, or has slow-changing Counters. This is not a strict requirement of <code>rate</code>; it improves resilience against phase jitter and misses.

~~~promql
# Reasonable to try on a 15s-scraped job.
rate(http_requests_total{job="checkout-api"}[1m])

# More resilient to brief noise, still ~20 samples at 15s scrape.
rate(http_requests_total{job="checkout-api"}[5m])

# 2m-scraped job: [1m] usually lacks enough samples.
rate(inventory_operations_total{job="inventory-exporter"}[1m])

# 2m-scraped job: try 10m to capture more points.
rate(inventory_operations_total{job="inventory-exporter"}[10m])
~~~

Do not interpret <code>[5m]</code> as "Prometheus scrapes every 5 minutes." It is strictly the **calculation window** at each evaluation timestamp; raw samples are still collected at the job's scrape interval.

## 14. <code>rate</code>, <code>increase</code>, and <code>irate</code>: Noise Trade-offs

For Counter <code>http_requests_total</code>:

~~~promql
# Average requests/second over 5 minutes.
sum by (service) (
  rate(http_requests_total{job="checkout-api"}[5m])
)

# Estimated request increase over 5 minutes.
sum by (service) (
  increase(http_requests_total{job="checkout-api"}[5m])
)

# Rate from the last two samples, suited for observing rapid swings.
sum by (service) (
  irate(http_requests_total{job="checkout-api"}[5m])
)
~~~

<code>rate()</code> and <code>increase()</code> handle Counter resets and extrapolate to window boundaries, so results can differ slightly from simple division between two scrapes. <code>irate()</code> uses only the **last two samples** in the window; it captures sudden changes better on graphs yet is far noisier.

**For alerting**, Prometheus docs generally recommend <code>rate()</code> over <code>irate()</code> because fleeting spikes from <code>irate</code> cause flapping and reset <code>for</code> timers. Cranking up scrape frequency and alerting on <code>irate[1m]</code> is not a reliable default pattern.

**For Counters across multiple instances**, always apply <code>rate</code> **before** <code>sum</code> to detect per-instance resets:

~~~promql
# Right approach:
sum by (service) (rate(http_requests_total[5m]))
~~~

Never sum raw Counters across pods and then take the rate of a sum that has lost reset information.

## 15. What Happens to Short Spikes Under Sparse Scraping?

Suppose a CPU Gauge behaves as follows:

~~~text
12:00:00   25%
12:00:10   25%
12:00:20   95%    ← saturation begins
12:00:35   95%
12:00:40   25%    ← recovered
12:01:00   25%
~~~

| Cadence | Example scrape timestamps | Can 95% be observed? |
|---|---|---|
| 60s | 12:00:00, 12:01:00 | **No**, if aligned as shown |
| 30s | 12:00:00, 12:00:30, 12:01:00 | **Yes**, captures one 95% sample |
| 15s | 12:00:00, :15, :30, :45, 12:01:00 | Captures one or more samples during spike |
| 5s | Multiple ticks during 20s saturation | High chance of observing progression |

This is not a guarantee that "15s always catches every 15s spike"; scheduler alignment, exporter refresh cadence, failed scrapes, and phase drift all affect visibility. If you must **never miss any short event**, periodically sampled Gauges cannot guarantee it; add **event Counters**, logs, tracing, or appropriate event processing.

### Avoid Confusing This with Counter Histograms

Histogram buckets and cumulative Counters record **how many** HTTP requests/latency observations happened between two scrapes, provided instrumentation is right and resets are not lost. Still, two snapshots 60 seconds apart cannot reveal which exact second inside that minute experienced a latency spike. A 1-minute SLI can work for some goals; a 10-second SLI cannot.

## 16. <code>evaluation_interval</code> and Alert <code>for</code> Are Separate Decisions

Example:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

~~~yaml
groups:
  - name: api-reliability
    interval: 30s
    rules:
      - alert: Api5xxRatioHigh
        expr: |
          (
            sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
            /
            sum by (service) (rate(http_requests_total[5m]))
          ) > 0.05
        for: 5m
        labels:
          severity: warning
~~~

There are **four schedules**:

| Schedule | Value | Controls |
|---|---|---|
| Scrape | 15s | Collects raw Counter samples |
| Rule group | 30s | Checks alert expression every 30s |
| PromQL window | 5m | Looks back 5 minutes of Counter samples per query |
| <code>for</code> | 5m | Same alert instance must remain true continuously before Firing |

Lowering scrape from 15s to 5s while keeping <code>for: 5m</code> still requires the Pending duration before Firing. Conversely, lowering evaluation interval from 30s to 5s does not make exporters emit fresh samples when scrape remains 60s; multiple evaluations simply re-read the same latest raw sample.

Critical alerts may warrant different logic/scope than warnings. Optimize end-to-end **time-to-detect** across the whole pipeline rather than trying to meet an objective with one parameter alone.

## 17. <code>up</code>, Staleness, and Lost Targets

Prometheus generates <code>up{job,instance}</code> to reflect scrape status:

- **<code>up=1</code>**: last target scrape succeeded.
- **<code>up=0</code>**: last target scrape failed (timeout, network error, invalid response, etc.).
- **Missing <code>up</code> series**: the target may have vanished from discovery, become stale, the selector is wrong, or Prometheus lost data. This is **not equivalent** to <code>up=0</code>.

Example alerts:

~~~promql
# Target still monitored, yet scrape failed.
up{job="checkout-api"} == 0

# Alerts only when the entire job has no `up` series at evaluation time.
absent(up{job="checkout-api"})
~~~

Raising the interval to 5 minutes means a target dying right after a successful scrape can take nearly **5 minutes** just to record <code>up=0</code> on the next scrape, before rule evaluation, <code>for</code>, and Alertmanager delays. Therefore **critical availability probes may need their own shorter interval** than inventory metrics.

### 5-Minute Lookback Is Not a Reason to Pick a 5-Minute Scrape

Prometheus instant selectors default to a **5-minute lookback**, though staleness markers can hide series sooner. That does not guarantee 5-minute scraping yields stable queries: phase drift, a few seconds of delay, missed scrapes, and lookback boundaries cause instant queries to lose data.

Never stretch <code>--query.lookback-delta</code> to 1 hour just to mask scrape failures. That causes queries to read stale values and makes dashboards appear healthy without fresh samples. Fix the scrape/discovery issue and pick an appropriate interval.

## 18. Grafana <code>$__rate_interval</code> with Mixed Scrape Frequencies

Grafana provides time variables:

- <code>$__interval</code>: spacing calculated from time range and panel resolution.
- <code>$__rate_interval</code>: window built for <code>rate()</code>/<code>increase()</code>, factoring in scrape interval.
- <code>$__range</code>: full dashboard time span currently viewed.

Per Grafana docs, <code>$__rate_interval</code> is roughly calculated as:

~~~text
max($__interval + scrape_interval, 4 × scrape_interval)
~~~

Here <code>scrape_interval</code> is the value Grafana reads from the datasource config or per-query Min step; **it does not automatically inspect every Prometheus job's actual interval**.

Example:

~~~promql
# Used in a Grafana Prometheus datasource:
sum by (service) (
  rate(http_requests_total{job="checkout-api"}[$__rate_interval])
)
~~~

If the job actually scrapes every 60s while the Grafana datasource still assumes 15s, Grafana can generate too short a rate window (e.g. 1 minute), leaving <code>rate()</code> empty or erratic. **Match the datasource Scrape interval to reality**, and when jobs have mixed intervals, configure per-query Min step or separate datasources appropriately.

### `query_range` Step Differs from Scrape Interval

Grafana may send <code>/api/v1/query_range?step=10s</code> for a series receiving one sample every 60 seconds. Those 10s evaluation timestamps **do not create new raw samples**; the instant selector repeats the latest valid sample within lookback. You may see flat staircases or jagged steps rather than true "10s real-time" measurements.

**Never write <code>$__rate_interval</code> directly inside Prometheus recording/alerting rule files**: it is a Grafana query-editor macro, not valid PromQL for the server rule engine. In rules, specify explicit durations sized to the job interval.

## 19. <code>scrape_duration_seconds</code>: Measuring One Scrape's Time

Prometheus exposes <code>scrape_duration_seconds{job,instance}</code> representing the duration of the last scrape per target. It is a **Gauge**, not a Counter; never use <code>rate(scrape_duration_seconds[5m])</code> to get "scrape time."

~~~promql
# Current scrape duration in seconds.
scrape_duration_seconds{job="checkout-api"}

# Max scrape duration observed over 30 minutes, per target.
max_over_time(scrape_duration_seconds{job="checkout-api"}[30m])

# Estimated p99 across each target's duration samples over 1 hour.
quantile_over_time(0.99, scrape_duration_seconds{job="checkout-api"}[1h])
~~~

<code>quantile_over_time</code> computes a **percentile across a single target's scrape-duration samples over time**, not p99 business HTTP latency and not an aggregated p99 across all targets. To evaluate a job, inspect distributions both over time and per target; the slowest target often dictates timeout risk.

### Comparing Against Timeout (When Metric Exists)

Prometheus versions supporting <code>extra_scrape_metrics</code> can expose <code>scrape_timeout_seconds</code> and <code>scrape_body_size_bytes</code>. Only when **this option is enabled** and supported by your version:

~~~promql
# Ratio of scrape duration to timeout, not interval.
scrape_duration_seconds{job="checkout-api"}
/
scrape_timeout_seconds{job="checkout-api"}
~~~

A ratio near 1 indicates thin headroom before timeout. If <code>scrape_timeout_seconds</code> does not exist, verify configuration/flags rather than assuming timeout is 0.

## 20. <code>scrape_samples_scraped</code> and <code>scrape_samples_post_metric_relabeling</code>

Prometheus generates these Gauge metrics:

~~~promql
# Samples returned by the exporter before metric relabeling on the last scrape.
scrape_samples_scraped{job="checkout-api"}

# Samples remaining after metric relabeling on the last scrape.
scrape_samples_post_metric_relabeling{job="checkout-api"}

# Approximate new series added in the last scrape.
scrape_series_added{job="checkout-api"}
~~~

If <code>scrape_samples_scraped</code> jumps from 1,500 to 40,000 after a deployment, the same interval drives far more sample ingestion, network traffic, and exporter work. If <code>scrape_samples_post_metric_relabeling</code> is much smaller, you are discarding samples **after Prometheus already downloaded and parsed the endpoint**; network and exporter costs do not vanish.

**Do not sum <code>scrape_samples_scraped</code> and divide by one fixed interval when jobs have different intervals.** Group by effective interval/target first, and cross-check the server's append-rate self-metric for actual ingestion.

### Newly Added Series Reflect Churn

A scrape with high <code>scrape_series_added</code> can indicate a newly appeared target, a rollout changing labels, or instrumentation emitting dynamic label values. If it stays persistently high without growing business traffic, investigate cardinality. **Raising scrape interval will not fix an unbounded label source.**

## 21. Prometheus Self-Metrics: Measuring Server-Side Impact

Reference PromQL:

~~~promql
# Samples actually appended to TSDB head per second.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Number of series currently in the head.
prometheus_tsdb_head_series

# Rate of new series creation in the head.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Self-metric names and labels can vary by version; check raw <code>/metrics</code> or the Prometheus UI before wiring alerts. For example, some releases add a sample-type label to <code>prometheus_tsdb_head_samples_appended_total</code>, making <code>sum()</code> useful for totals.

To measure rollout impact:

| Indicator | Before change | After change | Question to verify |
|---|---|---|---|
| Samples appended/s | Baseline | Post-canary | Did it rise/drop close to prediction? |
| Head series | Baseline | Post-canary | Unchanged, or shifted by target/cardinality churn? |
| Prometheus CPU/RAM | Baseline | Post-canary | Any OOM or CPU saturation? |
| Disk growth & WAL I/O | Baseline | Post-canary | Are retention and capacity still met? |
| Remote write backlog | Baseline | Post-canary | Can downstream handle the sample volume? |
| Query latency | Baseline | Post-canary | How do range queries perform over denser data? |
| Target <code>up</code> | Baseline | Post-canary | Did scrape failure rate climb? |
| Alert detection delay | Baseline | Post-canary | Did it improve as intended? |

**Measure across a representative window** covering both peak and off-peak hours, not just a few minutes post-deploy. Raising <code>scrape_interval</code> can shrink stored samples while hiding short incidents; watch both performance and observability quality metrics.

## 22. Counting Failed Scrapes per Target

~~~promql
# Target down on its latest scrape.
up{job="checkout-api"} == 0
~~~

To count **recorded failed scrape samples** over 15 minutes directly from `up` (0 when failed, 1 when succeeded):

~~~promql
# up=1 for success, 0 for failure (while series is still recorded).
count_over_time(up{job="checkout-api"}[15m])
-
sum_over_time(up{job="checkout-api"}[15m])
~~~

This counts scrapes with **up=0 among present samples**; it **does not** count scheduled scrapes completely missed when a target drops from discovery or Prometheus is down. Nor does it provide a shared-denominator error ratio if targets have different intervals.

When comparing 15s and 60s jobs, use the success fraction across observed samples:

~~~promql
avg_over_time(up{job="checkout-api"}[15m])
~~~

That is the fraction of **recorded `up` samples** equal to 1, not the percentage of all scheduled scrape attempts if data disappeared completely. Add expected-target/inventory monitoring to separate lost targets from scrape failures.

## 23. Read-Only APIs: Verifying Effective Interval per Target

Prometheus HTTP APIs return:

~~~bash
# READ-ONLY: status of discovered/scraped targets.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: currently loaded YAML configuration.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: server version before choosing syntax.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

In the <code>/api/v1/targets</code> response, fields like <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrape</code>, <code>lastScrapeDuration</code>, <code>lastError</code>, <code>health</code>, and <code>scrapePool</code> confirm the **effective settings** for each target. When service discovery applies relabeling, discovered labels and final target labels also differ.

These APIs are read-only and do not require <code>--web.enable-admin-api</code>. In Prometheus Operator / ServiceMonitor setups, <code>/api/v1/status/config</code> confirms **the rendered/loaded config on the server** rather than inferring from a Git manifest alone.

### Querying Intervals via <code>/api/v1/targets/metadata</code>?

The target metadata endpoint describes metric HELP/TYPE/UNIT, **not scrape schedules**. Use <code>/api/v1/targets</code> and runtime config to inspect intervals/timeouts, then verify against actual scrapes and time series.

## 24. Service Discovery, Target Relabeling, and Target Counts

Total HTTP requests/s scales with **active scrape targets**, not YAML stanzas. Kubernetes service discovery can yield thousands of endpoints; relabeling controls which are scraped and which labels attach to series.

~~~yaml
scrape_configs:
  - job_name: "api-prod"
    scrape_interval: 30s
    scrape_timeout: 10s
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

This is a **partial Kubernetes config illustration**, omitting container ports, paths, schemes, namespaces, RBAC, TLS, and actual endpoints. It demonstrates **filtering targets pre-scrape** with <code>relabel_configs</code>.

Distinguish:

- **<code>relabel_configs</code>** (target relabel): can drop a target **before the HTTP request**, cutting both scrape requests and samples.
- **<code>metric_relabel_configs</code>**: drops/edits samples **after scraping**. Cuts TSDB ingest yet **still pays HTTP response and exporter collection costs**.
- **<code>sample_limit</code>**: cap on samples after metric relabeling; **exceeding it fails the whole scrape** instead of silently keeping the first N samples.
- **<code>target_limit</code>** (where supported): cap on post-relabel targets; not a schedule-splitting tool or substitute for controlling discovery cardinality.

When load climbs, ask "are we scraping terminated pods or unneeded targets?" before lengthening intervals across all jobs.

## 25. Exporter Response Byte Budget

Samples/s is only part of the cost. An endpoint returning massive text responses with long labels can strain network/parsing even at modest series counts.

Example: 1,000 targets, averaging 250 KiB HTTP response payload each:

~~~text
Response bytes / cycle = 1,000 × 250 KiB ≈ 244 MiB

interval = 15s:
  244 MiB / 15s ≈ 16.3 MiB/s response rate (excluding overhead)

interval = 60s:
  244 MiB / 60s ≈ 4.1 MiB/s
~~~

Payloads may be compressed on the wire; <code>scrape_body_size_bytes</code> (with <code>extra_scrape_metrics</code>) reports **uncompressed response body size**, so it does not reflect exact wire bytes under compression/TLS. For exact sizing, measure actual interface/proxy bytes including overhead.

If an exporter is slow mainly because it queries JMX/DB on every scrape before serializing, shortening interval from 60s to 10s **increases DB/JMX queries roughly sixfold**, risking application impact for little dashboard gain. Use exporter caching, split collectors, or scrape expensive metrics less frequently.

## 26. Tiered Budget Allocation Problem

Suppose a cluster has four target groups:

| Tier | Targets | Series/target | Proposed interval | Requests/s | Samples/s |
|---|---:|---:|---:|---:|---:|
| Critical payment APIs | 100 | 1,500 | 15s | 6.67 | 10,000 |
| Standard APIs | 500 | 1,200 | 30s | 16.67 | 20,000 |
| Node metrics | 200 | 800 | 60s | 3.33 | 2,667 |
| Expensive JMX/DB collectors | 25 | 5,000 | 120s | 0.21 | 1,042 |
| **Total** | **825** | — | Tiered | **~26.88** | **~33,709** |

If all tiers scraped every **15s**:

~~~text
API critical: 100 × 1500 / 15 = 10,000 samples/s
API normal:   500 × 1200 / 15 = 40,000 samples/s
Node:         200 ×  800 / 15 ≈ 10,667 samples/s
JMX/DB:        25 × 5000 / 15 ≈  8,333 samples/s
Total:                           ≈ 69,000 samples/s
~~~

Tiering cuts model ingestion to **~33,709 instead of 69,000 samples/s** (~**51% sample reduction**); HTTP scrape requests/s also fall from <code>825/15=55</code> to ~26.88. However, **~1,035,000 active series still remain** if all groups expose those distinct series: head series and index do not drop by 51%.

Tiering only succeeds when critical APIs truly need 15s, slower node/collector metrics do not need short spike capture, PromQL rate windows and Grafana are updated to match, exporters meet timeouts, and remote storage handles total load.

## 27. When Is Splitting Jobs by Tier Better Than Raising the Global Interval?

Changing <code>global.scrape_interval</code> from 30s to 2m affects **every job without an override**. APIs needing 1-minute time-to-detect get delayed even though only an expensive exporter needed throttling. Tiering lets you:

1. Tune one group with a clear owner and SLO without unintended side effects.
2. Contain the blast radius of timeouts, No data, and missing samples.
3. Compare before/after cleanly per job.
4. Set timeout, `sample_limit`, and relabeling tailored to each source.
5. Keep fast cadences on critical signals and slower cadences on low-volatility telemetry.

Operational trade-offs: more configs/ServiceMonitors to maintain; risk of two jobs scraping the same target with different labels and **ingesting duplicates**; heterogeneous scrape intervals make cross-job dashboards and <code>rate()</code> windows trickier to design.

Maintain an inventory of **target URL + job + labels + interval** and inspect actual series counts rather than counting manifest entries.

## 28. Prometheus Operator and Kubernetes: Not Just Hand-Edited YAML

In many Prometheus Operator setups, `ServiceMonitor`/`PodMonitor` specs configure cadence via <code>interval</code> and <code>scrapeTimeout</code> (depending on CRD/chart version).

~~~yaml
# Illustrative: verify CRD, namespace, port, and cluster permissions.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-metrics
  namespace: observability
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
      scrapeTimeout: 5s
~~~

This is a **conceptual manifest**, insufficient if the Service lacks a port named <code>metrics</code>, the controller lacks RBAC, or labels mismatch. Post-rollout, query Prometheus <code>/api/v1/targets</code> to check <code>scrapeInterval</code> and <code>scrapeTimeout</code> on the **actual active targets**.

In supported versions, Prometheus also provides internal labels <code>__scrape_interval__</code> and <code>__scrape_timeout__</code> for target-relabeling overrides. These **are not business labels** stored in TSDB. Prefer clear job/CRD configs over hard-to-trace dynamic overrides.


## 29. Why Lengthening the Interval Does Not Fix Cardinality

Suppose a service exposes:

~~~text
http_requests_total{service="checkout",user_id="u-001"}
http_requests_total{service="checkout",user_id="u-002"}
...
http_requests_total{service="checkout",user_id="u-100000"}
~~~

Stretching scrapes from 15s to 60s cuts **samples over time**, yet hundreds of thousands of **series labelsets** remain along with Head memory, index, WAL/churn, PromQL aggregation, remote backend costs, and PII exposure risk.

Replace dynamic labels with intentionally bounded dimensions such as <code>service</code>, <code>environment</code>, <code>route_template</code>, <code>status_class</code>, or normalized <code>user_group</code>. Avoid <code>user_id</code>, <code>request_id</code>, and raw URL paths with IDs. Prometheus does not replace unbounded-cardinality event logs.

### Metric Relabeling Helps, Yet Isn't Free

~~~yaml
scrape_configs:
  - job_name: "api"
    scrape_interval: 30s
    static_configs:
      - targets: ["api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_experimental_.*"
        action: drop
~~~

This rule drops debug metrics **after scraping the endpoint**. It reduces samples entering TSDB, yet the exporter may still spend 5s computing/serializing everything and network bytes are still sent. When possible, disable unneeded metrics at the source or separate collectors.

## 30. Sample Limits and Body Size Limits Do Not Automatically Make Scrapes Cheap

~~~yaml
scrape_configs:
  - job_name: "api-guarded"
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 20MB
    static_configs:
      - targets: ["api:8080"]
~~~

Per Prometheus:

- <code>sample_limit</code> counts samples **after metric relabeling**; if exceeded, **the whole scrape fails** instead of silently trimming "excess" samples.
- <code>body_size_limit</code> caps uncompressed response body bytes; exceeding it fails the scrape. Some releases mark this feature experimental.
- <code>label_limit</code> and label name/value length limits guard inputs yet can also fail entire scrapes.

These limits are **incident-detection guardrails**, not quiet cardinality reducers. Measure <code>scrape_samples_scraped</code>, post-relabel samples, head series, and body size before setting thresholds—especially when deploys can spike sample counts.

## 31. Do Not Conflate Six Distinct Time Concepts

Hypothetical job:

~~~text
scrape_interval = 30s
scrape_timeout = 10s
rule_interval = 1m
rate_window = 5m
alert_for = 3m
Grafana refresh = 15s
Grafana query_range step = 20s
~~~

| Setting | Controls | Creates new raw samples? |
|---|---|---|
| Scrape 30s | Scheduled target collection | **Yes**, when scrape succeeds |
| Timeout 10s | HTTP scrape deadline | No |
| Rule 1m | Recording/alerting expression eval | Can create **recorded series**, does not replace raw scrape |
| Rate <code>[5m]</code> | Query lookback window of samples | No |
| Alert <code>for: 3m</code> | Pending hold while condition remains true | No |
| Grafana refresh 15s | How often panels re-send queries | No |
| API <code>step=20s</code> | Evaluation grid of `query_range` | No |

If a dashboard refreshes every 5s while raw scraping is 60s, firing queries constantly **adds no fresh raw data** and increases query CPU. Align Grafana refresh/step with real needs and true data cadence.

## 32. Workflow from Requirements to Testing

~~~mermaid
flowchart TD
    A["SLO / incidents to detect"] --> B["Metric type + fluctuation speed"]
    B --> C["Propose tiered interval"]
    C --> D["Measure targets, series, response bytes, p99 duration"]
    D --> E{"Timeout <= interval and within resource budget?"}
    E -->|No| F["Cut cardinality, split collector, add capacity<br/>or pick longer interval"]
    F --> C
    E -->|Yes| G["Update rate windows, rules, Grafana"]
    G --> H["Sandbox/staging canary, compare before/after"]
    H --> I{"SLOs, data quality, and budget PASS?"}
    I -->|No| J["Rollback or adjust tier/window"]
    J --> C
    I -->|Yes| K["Rollout + monitoring"]
~~~

This is a **gated process**: without measuring exporter p95/p99 or knowing series counts, never promise "5s production scrapes" just to make a dashboard feel snappier.

## 33. Per-Job Budget Report Template

~~~text
JOB / OWNER:           checkout-api / checkout-team
CRITICAL SIGNALS:      error rate, latency histogram, up
INCIDENT TO DETECT:    outages lasting >= ~1 minute
SCRAPE INTERVAL:       proposed 15s
SCRAPE TIMEOUT:        5s, based on measured exporter p99
TARGETS:               100
SERIES/TARGET:         1500
ESTIMATED SAMPLES/S:   100*1500/15=10000
RESPONSE BYTES/S:      measured from actual payload/telemetry
RATE WINDOW:           [1m] or [5m] per use case
RULE EVALUATION:       30s (illustrative)
ALERT FOR:             per severity/SLO
TSDB/RETENTION:        sufficient WAL/disk buffer/remote write?
BASELINE/CANARY:       before/after at peak hours
ROLLBACK:              previous interval/timeout and owner
~~~

If you cannot satisfy both **detection SLO** and **resource budget**, do not pick an arbitrary compromise in the middle. Clarify priorities, cut series overhead, or add controlled Prometheus/remote-backend capacity.


## 34. Production Interval-Change Checklist

| Stage | Action | Pass criteria |
|---|---|---|
| Discovery | Inspect effective config and active targets | No job/cluster/namespace mix-ups |
| Baseline | Measure scrape duration p95/p99, timeout, up, samples/s, CPU/RAM/network/disk | Peak-hour data captured |
| Tiering | Classify critical SLO, standard, and slow jobs | Clear owners and resolution goals |
| Config | Set interval and timeout properly | <code>timeout ≤ interval</code>; valid endpoints |
| PromQL | Audit <code>rate/increase</code> windows, staleness, histograms | Sufficient raw samples available |
| Alerting | Check <code>for</code>, rule eval, No data, total delay | Required incidents still detected |
| Grafana | Scrape interval/Min step and <code>$__rate_interval</code> | Rate windows never too short |
| Labels | Check cardinality, duplicate scrapes, sample limits | No unexpected series explosion |
| Validation | Version-matched <code>promtool check config</code> | YAML accepted |
| Canary | Update one job/target group in staging | Data quality and performance PASS |
| Rollout | GitOps/Operator/deploy workflow | Runtime config verified |
| Monitoring | Watch `up`, duration, samples/s, TSDB, remote queue | No timeouts or disk exhaustion |
| Rollback | Restore previous interval/timeout if over budget | Never edit/delete TSDB files |
| Closeout | Record rationale, resolution, dependent consumers | Owner/SLO sign-off |

**Resource note:** watch more than Prometheus CPU. An exporter querying a DB or JMX on scrape can **overload the application itself** before Prometheus CPU noticeably moves; monitor target/exporter health too.

## 35. Lab A — Investigating Scrape Intervals Without Editing Config

**Goal:** verify effective intervals, timeouts, and costs using read-only APIs/metrics on a Prometheus you are permitted to inspect.

### Step 1 — What Version Is Running?

~~~bash
# READ-ONLY: no admin API, no TSDB mutations.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Locate <code>global.scrape_interval</code>, <code>scrape_timeout</code>, and per-job overrides. If the environment uses a proxy or TLS/auth, follow runbook credentials; never disable TLS verification for convenience.

### Step 2 — Inspect Actually Scraped Targets

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Record a table for three targets or jobs:

| Target | Job | `scrapeInterval` | `scrapeTimeout` | `lastScrapeDuration` | `health` |
|---|---|---|---|---|---|
| Target A (fill actual) | ... | ... | ... | ... | ... |
| Target B | ... | ... | ... | ... | ... |
| Target C | ... | ... | ... | ... | ... |

Use actual server responses rather than copying <code>15s</code> from a Grafana datasource setting. Inspect <code>lastError</code> if <code>health</code> is down.

### Step 3 — Query Scrape-Generated Metrics by Job

~~~promql
up

scrape_duration_seconds

scrape_samples_scraped

scrape_samples_post_metric_relabeling

scrape_series_added
~~~

To check per-target variation:

~~~promql
max_over_time(scrape_duration_seconds[30m])

quantile_over_time(0.99, scrape_duration_seconds[1h])
~~~

Use <code>max_over_time</code>/<code>quantile_over_time</code> on each target's Gauge rather than <code>rate(scrape_duration_seconds)</code> as if it were a Counter.

### Step 4 — Measure Prometheus TSDB

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Compare against <code>Σ(targets × series/target ÷ interval)</code>. Differences arise from failed scrapes, recording rules, metric relabeling, native histograms, staleness, and other append sources; document hypotheses and verify.

### Step 5 — Lab Wrap-Up

**PASS** when you can distinguish configured interval, effective active-target interval, scrape duration, pre/post-relabel sample counts, TSDB append rate, and sample-loss risk. This lab **does not** modify config, invoke the Admin API, or require delete privileges.

## 36. Lab B — Canarying Three Scrape Cadences in a Sandbox

**Run only in an authorized sandbox/staging Prometheus**, never against exporters serving production. Use three equivalent targets or test sequentially over comparable workload windows so traffic shifts do not skew results.

### Step 1 — Baseline

Measure during an active window:

- Active targets/series, scrape duration p50/p95/p99, scrape failure counts.
- Prometheus CPU/memory, TSDB samples/s, disk I/O, and remote write if present.
- Dashboard plots of Counter rate and Gauge spikes.
- Detection delay for a **controlled synthetic fault**.

### Step 2 — Three Independent Candidate Configs

~~~yaml
# Option A (lab): fast.
scrape_configs:
  - job_name: "lab-fast"
    scrape_interval: 10s
    scrape_timeout: 5s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

~~~yaml
# Option B (lab): medium.
scrape_configs:
  - job_name: "lab-medium"
    scrape_interval: 30s
    scrape_timeout: 8s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

~~~yaml
# Option C (lab): sparse.
scrape_configs:
  - job_name: "lab-slow"
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

**These are three alternative configurations**—do not run all three scraping **the same endpoint simultaneously** by default, as that adds extra load and prevents isolating each interval's cost. Test sequentially or use equivalent standalone exporter fixtures. If multiple jobs must scrape one target simultaneously to compare data, explicitly account for duplicate load and differing labels.

### Step 3 — Validate and Apply via Lab Workflow

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

If the sandbox enables <code>--web.enable-lifecycle</code> on a protected endpoint, reload using the sandbox's approved method. In Operator environments, update manifests/charts cleanly; do not force <code>curl /-/reload</code> everywhere.

### Step 4 — Compare Data

| Comparison point | 10s | 30s | 60s |
|---|---|---|---|
| Samples/s | Expected highest | Medium | Expected lowest |
| HTTP scrape requests/s | Most | Fewer | Fewest |
| Chance to catch 20s Gauge spike | Better | Might miss | Likely misses |
| <code>rate(counter[1m])</code> | ~6 samples | ~2 samples | ~1 sample, often empty |
| Exporter CPU/response time | May rise | Reference point | May drop |
| Detection delay for <code>up==0</code> | Potentially faster | Medium | Potentially slower |

Actual outcomes depend on scrape alignment, source behavior, and test window; **expected** does not replace measured results. Decide using both **resource budget** and **incident detection completeness**, not merely lowest CPU.


## 37. Lab C — Budgeting Before Enabling 5s Scraping

Operations receives a request: "All 800 pods must be scraped every 5s." Given:

~~~text
Targets:                   800
Avg series/target:         1,500
Current interval:          30s
Proposed interval:         5s
Local retention:           15 days
Assumed sample bytes:      1.5 bytes/sample compressed
p99 scrape duration:       3.5s (hypothetical measurement)
~~~

### Step 1 — Compare Samples/Second

~~~text
Current:  800 × 1,500 / 30 = 40,000 samples/s
Proposed: 800 × 1,500 / 5  = 240,000 samples/s
Multiplier = 240,000 / 40,000 = 6x
~~~

### Step 2 — Compare HTTP/Exporter Load

~~~text
Current scrape requests/s  = 800/30 ≈ 26.67
Proposed scrape requests/s = 800/5  = 160
~~~

Even with compact responses, exporters and network face six times as many requests. A 3.5s p99 scrape duration leaves minimal headroom below a 5s maximum timeout; any timeout below p99 guarantees failures, and timeouts right at the interval demand careful inspection of slow scrapes.

### Step 3 — Estimate Compressed Sample Bytes Over 15 Days

~~~text
15 days = 1,296,000 seconds

Current:
  40,000 × 1,296,000 × 1.5
  = 77,760,000,000 bytes ≈ 72.4 GiB

Proposed:
  240,000 × 1,296,000 × 1.5
  = 466,560,000,000 bytes ≈ 434.5 GiB
~~~

**This is not total volume capacity needed**: it excludes TSDB index, WAL, head, compaction, snapshots, remote-write overhead, and other ingestion. If the node only has 150 GiB free, do not change one YAML value and hope retention saves you.

### Step 4 — Propose an Alternative

Keep 15s scrapes for **100 critical pods**, and 30–60s for less time-sensitive pods; optimize instrumentation/cardinality and verify whether p99 scrape duration drops. Recompute total samples, run a canary, and adjust PromQL/alert windows. If every 5-second event must be captured, add event-based telemetry since even a 5s Gauge scrape can miss phase-shifted events or failed scrapes.

**PASS** when you justify the decision with numbers covering both time-to-detect and resources, rather than defaulting to the smallest or largest interval.

## 38. Real Incident: Scrape Timeouts After "Optimizing" to 5s

A JMX exporter previously scraped every 30s with a 10s timeout had a p99 scrape duration near 6s. On-call switched it to:

~~~yaml
scrape_interval: 5s
scrape_timeout: 3s
~~~

After rollout, `up` showed frequent 0s, `scrape_samples_scraped` had gaps, and dashboards turned erratic. The **root cause** was not Prometheus "disliking 5s," but that the exporter **could not reliably respond within 3s**.

Diagnostic steps:

1. Query <code>/api/v1/targets</code> for <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrapeDuration</code>, and <code>lastError</code>.
2. Compare p95/p99 scrape duration before and after; inspect expensive DB/JMX collectors.
3. Check CPU/GC/threads and networking on the exporter or application.
4. Measure <code>up</code> and missing samples; never fill missing data with 0 and claim zero traffic.
5. **Roll back interval/timeout** if observability degrades, then optimize the collector.
6. Split essential and expensive metrics into separate collectors/jobs if architecture allows.
7. Only retry 5s once the exporter responds with ample headroom and Prometheus budget allows.

**Never raise timeout to 10s while keeping a 5s interval**; that config violates current Prometheus constraints.

## 39. Concise Troubleshooting Table

| Symptom | Possible cause | Action |
|---|---|---|
| <code>rate(...[1m])</code> empty on 1m job | Fewer than two raw samples in window | Use longer window; verify actual scrapes |
| Dashboard queries 10s yet data looks like 60s | Query step does not create raw samples | Check target `scrapeInterval` and Grafana Min step |
| Grafana <code>$__rate_interval</code> too short | Datasource assumes 15s while job scrapes 60s | Fix datasource Scrape interval / Min step |
| Frequent <code>up=0</code> after switching to 5s | Timeout below exporter p95/p99 or overload | Check `lastError`, duration; rollback/optimize |
| Target vanished without <code>up=0</code> | Discovery dropped target or series stale | Check inventory and `absent()` / expected count |
| Disk grows after shortening interval | Samples/s, WAL, and remote write grew | Measure append rate, capacity, retention |
| Head series stays high after raising interval | Labelset cardinality unchanged | Fix labels/targets, not just interval |
| Network barely drops after metric relabeling | HTTP response still transfers dropped metrics | Optimize exporter or filter targets pre-scrape |
| New `sample_limit` downs targets | Exceeding cap fails whole scrape | Fix labels/collector or set sensible cap |
| p95 scrape duration high despite low mean | Periodic slow scrapes/collector spikes | Inspect p95/p99/max and logs |
| App CPU rises when Prometheus scrapes faster | Expensive exporter collection | Add caching/split collector, lower cadence |
| Alerts fire very late despite fast scraping | Rate window, evaluation/`for`, Alertmanager delay | Analyze full detection pipeline |
| Flapping alert with <code>irate</code> | Last two samples too noisy | Use <code>rate</code> and sensible <code>for</code> |
| `histogram_quantile` empty | Missing bucket samples or wrong labels/`le` | Check classic buckets, labels, rate window |
| Two jobs scraping same target | Overlapping config/ServiceMonitors | Inventory target URLs, labels, owners |
| Manifest changed yet interval stayed same | Operator didn't reconcile or selector missed | Read back runtime <code>/api/v1/targets</code> |
| Remote write backlog growing | Sample rate exceeds downstream budget | Watch queue, network, ingestion caps |
| Historical queries heavier after 5s scrape | More samples inside same time range | Recording rules, query step, balance scrape |
| Few samples despite <code>up=1</code> | Shifting labels, sparse emission, relabeling | Compare <code>scrape_samples_scraped</code> vs. post-relabel |
| Insufficient disk for 30-day SLO | Samples/s × retention exceeds budget | Cut cardinality, tune retention, use long-term store |


## 40. Self-Assessment Exercises with Answers

**1. What is the default <code>scrape_interval</code> in current Prometheus if not overridden?**

**Answer:** per configuration docs, default is **1 minute**; deployments/charts may override it. Check runtime config.

**2. What is the default <code>scrape_timeout</code>? Can it exceed the interval?**

**Answer:** default is **10 seconds**, and it **must not be greater than** the scrape interval.

**3. A job has 200 targets, 1,000 series/target, and a 20s interval. Theoretical ingest samples/s?**

**Answer:** <code>200 × 1000 / 20 = 10,000 samples/s</code> assuming successful scrapes and steady series.

**4. Changing that job to a 10s interval alters samples/s how?**

**Answer:** increases to **20,000 samples/s**, doubling in the model; active series count does not necessarily change.

**5. Why doesn't stretching interval from 15s to 60s fix high cardinality?**

**Answer:** all labelsets/series remain with their head/index overhead; only sample density over time drops.

**6. A Gauge spikes for 15 seconds between two 60s scrapes. Is Prometheus guaranteed to see it?**

**Answer:** no; the Gauge can rise and fall between snapshots leaving no raw sample at the peak.

**7. A request Counter rises by 200 during 20 seconds between two 60s scrapes. Are those 200 requests necessarily lost?**

**Answer:** no, cumulative Counters still capture the increment if properly instrumented and not reset/dropped, though exact timing inside the minute is lost. Multiple resets between scrapes can lose increments.

**8. Is <code>rate(counter[1m])</code> reliable on a job scraped every 2m?**

**Answer:** usually **returns empty**, since the window lacks two samples. Use a longer window and inspect raw data.

**9. Minimum raw samples needed by <code>rate</code>?**

**Answer:** **two** samples of the same series, though tolerating misses/jitter requires more; a practical dashboard heuristic is roughly four scrape intervals or more.

**10. Why does Prometheus recommend <code>rate()</code> over <code>irate()</code> for alerting?**

**Answer:** <code>irate</code> relies on the last two samples and is very noisy, letting brief spikes reset <code>for</code> and cause flapping.

**11. A rule has <code>for: 5m</code>. Does cutting scrape interval from 30s to 5s make it fire immediately?**

**Answer:** no. The alert must still stay true continuously for `for`, alongside rule evaluation, scrape, and window delays.

**12. Grafana refreshes every 5s while scraping is 60s. Do new raw samples arrive every 5s?**

**Answer:** no; Grafana merely queries existing data more often.

**13. Does <code>/api/v1/query_range</code> with <code>step=10s</code> change the scrape schedule?**

**Answer:** no; `step` only controls query evaluation timestamps.

**14. Why can <code>$__rate_interval</code> return No data when datasource thinks scrape is 15s while the job actually scrapes every 60s?**

**Answer:** Grafana computes the range window from the wrong cadence, sometimes leaving fewer than two samples for `rate`. Configure matching Scrape interval / Min step.

**15. Can <code>$__rate_interval</code> be placed directly in a Prometheus recording rule YAML?**

**Answer:** no; it is a Grafana macro, not standard PromQL for the rule engine. Use an explicit verified duration.

**16. Is <code>scrape_duration_seconds</code> a Gauge or Counter?**

**Answer:** a Gauge of the last scrape's duration. Use <code>max_over_time</code> or <code>quantile_over_time</code>; do not use `rate` to get scrape duration.

**17. Are a target with <code>up=0</code> and a target missing from discovery the same?**

**Answer:** no. `up=0` is a failed scrape on a tracked target; vanishing from discovery leaves the series stale/absent. Use absence/expected-inventory alerts separately.

**18. How do <code>scrape_samples_scraped</code> and <code>scrape_samples_post_metric_relabeling</code> differ?**

**Answer:** before vs. after metric relabeling. Metric relabeling does not avoid HTTP transfer or exporter generation costs.

**19. To genuinely cut HTTP requests, look at target relabeling or metric relabeling?**

**Answer:** **target relabeling** can drop targets prior to scraping; metric relabeling runs after scraping.

**20. Does exceeding <code>sample_limit</code> make Prometheus keep just the first 20,000 samples?**

**Answer:** no. Exceeding the post-relabeling limit fails **the entire scrape**.

**21. With an 8s p99 exporter scrape duration, is 5s interval / 4s timeout feasible?**

**Answer:** no, most scrapes will time out. Optimize the exporter, split collectors, or pick a longer interval.

**22. For 800 pods × 1,500 series at 30s interval, what is theoretical ingested samples/s?**

**Answer:** **40,000 samples/s**.

**23. Changing that setup from 30s to 5s multiplies samples/s and HTTP requests/s by how much?**

**Answer:** **6×** assuming steady workloads.

**24. What are downsides of tiered scraping?**

**Answer:** more configs to manage, duplicate-scrape risks, non-uniform PromQL/Grafana windows, and harder alert-latency comparison across jobs.

**25. Which API reveals the effective scrape interval per target?**

**Answer:** <code>GET /api/v1/targets</code>; inspect <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrapeDuration</code>, and <code>health</code>.

**26. Can cluster-wide samples/s be computed by summing samples/scrape and dividing by 15s?**

**Answer:** not if jobs have different intervals. Sum per job/target cadence and cross-check append-rate self-metrics.

**27. Does raising scrape frequency fix a metric with unbounded <code>request_id</code> labels?**

**Answer:** no. It makes data grow even faster; fix label/metric cardinality at the source.

**28. If an interval change breaks Grafana data and raises <code>up=0</code>, what is priority #1?**

**Answer:** verify runtime config, timeouts, and exporter behavior and **roll back** if observability degrades; never push timeout past interval.

**29. Does doubling the interval guarantee disk retention lasts exactly twice as many days?**

**Answer:** no. Even though sample bytes drop, index, WAL/head, blocks/compaction, and cardinality still weigh in, and retention time/size policies govern deletion separately.

**30. What three signal groups must be measured after a scrape canary?**

**Answer:** at minimum **scrape success/timeouts, samples/s & series count, and SLO dashboard/alert completeness**, plus CPU/RAM/network/disk/remote backlog during rollout.

## 41. Final Acceptance Checklist for a Scrape Tier

| Group | PASS question to answer |
|---|---|
| **Need** | What is the shortest outage to detect and target time-to-detect SLO? |
| **Metric semantics** | How do Gauges/Counters/histograms evolve between scrapes? |
| **Targets** | Actual target/label counts and any duplicates? |
| **Cardinality** | Series/target, churn, and unbounded labels addressed? |
| **Endpoint** | Can the exporter answer inside timeout at p95/p99? |
| **Interval/timeout** | Is interval fast enough for goals with timeout ≤ interval? |
| **Samples/s** | By what % does the plan shift samples/s vs. baseline? |
| **Network bytes** | Are payload and overhead sustainable without heavy collector strain? |
| **TSDB** | Do retention, WAL, head, compaction, disk, and remote write have headroom? |
| **PromQL** | Do rate windows hold enough raw samples and handle Counter resets? |
| **Alerting** | Have rule interval, `for`, No data, and Alertmanager delay been checked? |
| **Grafana** | Do datasource Scrape interval/Min step, `$__rate_interval`, refresh, and `step` align? |
| **API readback** | Do `/targets` and runtime config match intended jobs/targets? |
| **Canary** | Did ingest rate, exporter load, and sample completeness all PASS? |
| **Rollback** | Are owner, prior config, abort triggers, and rollout sign-off ready? |


## 42. Official Documentation to Cross-Check During Deployment

When configuring in practice, consult documentation matching your **exact Prometheus, Grafana, and Prometheus Operator versions**. Key references:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): global/job <code>scrape_interval</code>, <code>scrape_timeout</code>, rule evaluation, sample/target limits, target/metric relabeling, internal labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>scrape_samples_post_metric_relabeling</code>, <code>scrape_series_added</code>.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code> state, <code>scrapeInterval</code>, <code>scrapeTimeout</code>, status/buildinfo/config, and `query_range`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): samples/second, bytes/sample, TSDB WAL/head/blocks, cardinality, sizing, and retention.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>irate</code>, <code>max_over_time</code>, <code>quantile_over_time</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range/instant selectors, timestamps, lookback, staleness, and query step.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): Counter/Gauge/histogram semantics, bounded labels, exporter overhead.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label contracts, avoiding unbounded cardinality.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group intervals and storing precomputed results.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, <code>keep_firing_for</code>, and alert lifecycle.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): status of <code>extra_scrape_metrics</code> and corresponding config options.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configuration before changes.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): <code>$__interval</code>, <code>$__rate_interval</code>, and scrape-interval formulas.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): datasource Scrape interval / Min step and query timeout.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): scrape interval mismatches, No data, rate-window issues.
- [Prometheus Operator — API documentation](https://prometheus-operator.dev/docs/api-reference/api/): verify <code>ServiceMonitor</code>/<code>PodMonitor</code> schema for your running version.

Note that HTTP URLs like <code>127.0.0.1:9090</code>, <code>checkout-a:8080</code>, metric names, target counts, and sample rates in this lesson are **strictly educational**, not telemetry extracted from production. No live Prometheus server was run and no deployment config files were modified.

## 43. Conclusion

Selecting <code>scrape_interval</code> is a **trade-off between resource cost and observability resolution**. Shorter intervals yield more samples, raising HTTP requests/exporter load, network, TSDB, and remote write, while giving Gauges more chances to catch brief swings. Longer intervals save sample ingestion yet do not solve cardinality, can miss Gauge spikes, starve Counter rate windows, and delay detecting down targets.

Sound decisions start with **which incident must be detected, with which metric type, and how fast**. From there, calculate <code>Σ(targets × series/target ÷ interval)</code>, measure p95/p99 scrape duration, verify timeout headroom and network/TSDB capacity, and group jobs into tiers. <code>rate()</code> windows, rule evaluation schedules, alert <code>for</code>, Grafana <code>$__rate_interval</code>, and dashboard refreshes must match the new cadence. **Never rely on query <code>step</code> or rapid refreshes to fake missing raw samples.**

When facing high time-series counts, **eliminating unneeded labels and dropping redundant targets/collectors** is generally far more effective than lengthening intervals alone. Before rolling out, capture baselines, enforce <code>timeout ≤ interval</code>, validate with <code>promtool</code>, canary, read back <code>/api/v1/targets</code>, and track both sides: **Prometheus platform health** and **SLO observability completeness**. An option that saves CPU by blinding alerts is not a successful performance optimization.
