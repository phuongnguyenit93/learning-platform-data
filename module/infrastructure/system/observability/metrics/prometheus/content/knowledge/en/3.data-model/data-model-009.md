# Stopped-Updating Series and Marking Stale Data

Suppose an exporter recently returned `memory_usage_bytes{job="api",instance="api:8080"} 524288000`. A few minutes later, the exporter stops emitting that metric. On a dashboard, the line may disappear; however, **the last value does not default to `0`**, and old samples may remain in TSDB for historical queries. Prometheus must distinguish **the latest sample still usable at query time** from **a series that has stopped updating**.

In the **Data Model** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this mechanism is called **staleness**. Understanding staleness is a prerequisite for properly designing labels, scraping, service discovery, relabeling, PromQL queries, recording/alerting rules, and Grafana dashboards. This lesson focuses on the question: **When a series stops receiving new samples, how does Prometheus know and what will PromQL return?**

After studying, you will be able to:

- Distinguish **series no longer emitted**, **scrape failure**, **target removed from discovery**, **value of 0**, and **no data**.
- Explain **staleness markers**, **lookback delta**, and the difference between instant vectors and range vectors.
- Write PromQL to detect **target scrape failures**, **all targets missing**, and **required metrics no longer emitted**.
- Diagnose disappearing chart lines or auto-resolving alerts when metric sources stop updating.

## 1. A Time Series Has Identity, Samples, and Timestamps

In Prometheus, a **time series** is identified by its metric name and complete set of **label = label value** pairs. Each sample has a timestamp; samples with the same identity form the history of the series:

```text
process_resident_memory_bytes{job="api",instance="api-1:8080"}
   10:00:00 -> 100000000
   10:00:15 -> 103000000
   10:00:30 -> 105000000
   10:00:45 -> ...
```

The metric above is a **gauge**. When a new sample with value `0` arrives, it means the exporter actually reported zero. When no new sample arrives, **you cannot infer whether the value is 0, unchanged, or increasing**.

A label change creates a new series, such as replacing `instance="api-1:8080"` with `instance="api-2:8080"`, or changing the `pod` label after redeployment. The old series may stop updating while the new series appears. Without understanding stale/fresh marking, aggregating by `job` may temporarily count both.

**Staleness is not retention.** Marking a series stale only affects how samples are selected at query time; valid historical samples are not immediately deleted. Keeping or deleting old data depends on TSDB storage policies, retention, and related storage architecture.

## 2. Four Common Reasons a Series Stops Updating

| Scenario | Symptom | What Prometheus Observes | Key Understanding |
|---|---|---|---|
| **Exporter is up but drops a metric** | HTTP scrape succeeds, yet `/metrics` no longer includes that specific series | Scrape succeeds, `up=1`; old series is absent from scrape payload | That specific series is marked stale; does not mean the entire target failed |
| **Scrape failure** | Timeout, connection error, or invalid scrape response | `up=0` for the still-scraped target; series from the prior successful scrape stop updating | Prometheus separates collection failure from an application value of 0 |
| **Target disappears from service discovery** | Pod/instance removed, or target dropped by target relabeling | Target is no longer in the active scrape set | Related series (including old `up`) are marked stale once Prometheus recognizes target removal; there is not necessarily a new `up=0` sample |
| **Recording rule stops returning a label/series** | Group expression output no longer includes that element | Evaluation produces no new sample for the prior recording rule series | Rule output series also have a lifecycle and staleness mechanism |

Additionally, exporters can emit **explicit timestamps** on samples; this introduces an important exception covered in Section 6.

Concepts to keep separate:

- **Target**: an endpoint intended for Prometheus to scrape, e.g., `api-1:8080`.
- **Scrape**: one attempt by Prometheus to read that endpoint.
- **Series**: a combination of metric name and labels; a single scrape can contain hundreds or thousands of series.
- **Sample**: a single data point of a series.
- **Stale**: a series detected as no longer having current samples; not a new business value.

## 3. Staleness Marker: End-of-Validity Boundary for the Latest Sample

Prometheus uses a **special reserved NaN value** as a *staleness marker* in TSDB. The marker is part of the system's internal mechanics; it is **not** a normal `NaN` produced by arithmetic, nor is it `0` or a new metric named `stale`.

When an **instant vector selector** encounters a marker as the latest sample at or before query time, the selector **excludes that series from the result**, even if a normal sample was recorded just seconds earlier. When a new valid sample for the same series identity is written after the marker, the series can reappear.

Example of a `worker_queue_depth` metric sampled every 15 seconds:

```text
Time             Event for worker_queue_depth{instance="api-1:8080"}
10:00:00         sample 7
10:00:15         sample 9
10:00:30         stale marker (metric vanished from successful scrape)
10:00:45         no new sample
10:01:00         sample 4 (metric reappears)
```

| Query | Illustrative Output | Explanation |
|---|---|---|
| Instant `worker_queue_depth` at 10:00:20 | 9 | Picks the latest valid sample before evaluation time |
| Instant `worker_queue_depth` at 10:00:40 | No series | Passed the stale marker at 10:00:30 |
| Instant `worker_queue_depth` at 10:00:50 | No series | No new valid sample yet |
| Instant `worker_queue_depth` at 10:01:05 | 4 | Series reappeared with a new sample |

**Note:** The timeline above illustrates a metric disappearing during a **successful scrape**. When a **target is removed from service discovery**, markers are often written with a **delay** to avoid falsely marking targets that briefly disappear and reappear. Therefore, never rely on a fixed wait threshold for all types of target disappearance.

~~~mermaid
sequenceDiagram
    participant E as Exporter
    participant P as Prometheus
    participant Q as PromQL / Grafana
    P->>E: Scrape 10:00:15
    E-->>P: worker_queue_depth = 9
    P->>P: Write sample = 9
    Q->>P: Instant query 10:00:20
    P-->>Q: worker_queue_depth = 9
    P->>E: Scrape 10:00:30
    E-->>P: Success, missing worker_queue_depth
    P->>P: Write staleness marker for lost series
    Q->>P: Instant query 10:00:40
    P-->>Q: Empty vector (no series)
    P->>E: Scrape 10:01:00
    E-->>P: worker_queue_depth = 4
    Q->>P: Instant query 10:01:05
    P-->>Q: worker_queue_depth = 4
~~~

### When Prometheus Fails to Write a Marker

If Prometheus restarts or crashes before writing a **scheduled delayed marker** (such as when a target was just removed from discovery), that marker may not exist. In that case, PromQL falls back to the **lookback delta** to decide whether a sample is too old. Thus, in certain error/restart scenarios, an old series may temporarily still be selected even after the target is gone.

## 4. Lookback Delta: How Recent Must the Latest Sample Be?

When evaluating an **instant vector selector** at time `T`, PromQL searches for the newest sample at or before `T` within a backward window called the **lookback delta**. The default is **5 minutes**. It can be changed via the Prometheus flag `--query.lookback-delta` or the API parameter `lookback_delta` per query.

However, `sample is still within 5 minutes` is **not sufficient** if a **staleness marker** follows that sample. The marker prevents the selector from returning the series. If **no marker exists**, the last sample can still be used until it exceeds the lookback delta.

| Context at Query Time `T` | What Does the Instant Selector Return? |
|---|---|
| Latest valid sample within lookback, no stale marker after it | That sample's value |
| Latest valid sample outside lookback | No series |
| Stale marker exists after last valid sample and before or at `T` | No series, even if the normal sample is very recent |
| Valid new sample exists after marker, still within lookback | The new sample |

Lookback is not a mechanism that backfills values into TSDB. It is a **query-time sample selection rule**; Prometheus does not write extra copies of the last value for every graph step.

### How Do Instant Queries Differ from Range Queries?

When using Grafana or `/api/v1/query_range`, an instant-vector expression (such as `worker_queue_depth`) is **evaluated repeatedly** at timestamps `start, start+step, ... end`. Each step applies sample selection and staleness independently as an instant query.

Meanwhile, a **range vector selector** like `worker_queue_depth[2m]` returns **historical samples within the 2-minute window**, rather than asking for the current value at a single instant. Stale markers **do not become regular data samples in a range vector**; valid samples recorded before the marker remain inside the window until they slide out.

Using the Section 3 example series at 10:00:45:

~~~promql
# Instant selector: no series after stale marker.
worker_queue_depth{instance="api-1:8080"}

# 1-minute window still contains the two historical samples 7 and 9.
worker_queue_depth{instance="api-1:8080"}[1m]

# May still return 9 even though the instant selector above is empty.
last_over_time(worker_queue_depth{instance="api-1:8080"}[1m])
~~~

Here, `last_over_time(...[1m])` returns the **most recent historical sample in the window**, which **does not** prove the series is still being collected. Likewise, `rate(counter[5m])` can continue returning a rate briefly after a counter stops updating, as long as enough samples remain in the window. Once old samples age out of the window, the expression stops returning results.

**Distinguish commonly confused durations:**

| Parameter | Role |
|---|---|
| `scrape_interval: 15s` | Sampling frequency from targets; not the default staleness duration |
| `--query.lookback-delta=5m` | Sample search limit for instant vector selectors (default 5 minutes) |
| `[5m]` in `rate(metric[5m])` | Historical sample window for range-vector functions; does not define dead-target detection time |
| `step=30s` in `query_range` | Spacing between expression evaluations to plot points on a graph |
| `for: 2m` in an alerting rule | Duration a condition must hold continuously across evaluations to transition from pending to firing |

Changing Grafana's `step` does not fix scrape quality; changing lookback delta does not fix an exporter that stopped emitting metrics. Setting lookback too long can cause **old samples to be mistaken for current values when no stale marker exists**.

## 5. Missing Data, Scrape Errors, and Zero Values: Reading PromQL Correctly

The three queries below look operationally similar yet are **not interchangeable**:

~~~promql
# 1. Target is still scraped, but scraping failed.
up{job="api"} == 0

# 2. No active up series found at all for job api.
absent(up{job="api"})

# 3. No up samples at all for job api over 10 minutes.
absent_over_time(up{job="api"}[10m])
~~~

When a target is still known but scraping fails, Prometheus produces `up{...}=0`, so query 1 returns results; `absent(up{job="api"})` does **not** report the job missing because an `up` series still exists. Conversely, when **all** targets of the job are removed from discovery and old `up` series are no longer active, query 2 can return `1`.

Query 3 means **across the entire past 10 minutes there were no `up` samples at all**, including `up=0`. This checks for lack of **sample history** in the window, unlike checking for lack of **currently active series**. If even one target sent `up` inside the window, `absent_over_time` returns an empty vector.

### Detecting a Missing Metric While the Target Remains Healthy

Suppose the `api` service must always emit:

```text
api_build_info{job="api",instance="api-1:8080",version="1.2.3"} 1
```

You want to identify targets that still scrape cleanly yet **have not emitted `api_build_info` in the last 2 minutes**:

~~~promql
(up{job="api"} == 1)
unless on (job, instance)
present_over_time(api_build_info{job="api"}[2m])
~~~

`present_over_time(...[2m])` returns `1` for every series with **at least one sample** in the 2-minute window. `unless on(job, instance)` keeps targets with **`up=1`** that have no matching metric by `job,instance` inside the window. This technique checks per target without hardcoding every `instance`, though it **cannot detect targets that vanished completely from discovery**, since there is no `up=1` on the left-hand side.

In this example, `api_build_info` carries a `version` label, so matching must specify the shared `job` and `instance` labels. If a metric uses other labels, adjust `on(...)` to match the real label model; avoid blind matching across all labels when granularities differ.

### A Major Pitfall When Creating Alerts from Comparisons

~~~promql
up{job="api"} == 0
~~~

A comparison **without `bool`** filters out elements failing the condition and preserves the original values of matching elements; thus, failing targets still appear with **sample value `0`**, yet the alerting rule still fires because **the vector is non-empty**. Do not assume an alert requires a value of `1` to fire.

Conversely, avoid casually switching to `up == bool 0` in an alerting rule: a `bool` comparison also emits `0` elements for healthy targets, and **an element with value 0 still counts as present** for alert evaluation.

### Detecting Freshness with `timestamp()`

~~~promql
# Age in seconds of the sample selected by the instant selector.
time() - timestamp(process_resident_memory_bytes{job="api"})
~~~

This expression monitors the age of samples **still returned by the selector**. If a series is already stale and absent from the instant vector, the expression also **has no elements**; it does not count seconds elapsed after every series disappears. For exporters using explicit timestamps, `timestamp()` reflects the selected sample's timestamp, so interpret it according to how the exporter stamps time.

## 6. Exception: Exporters Setting Explicit Timestamps on Metrics

Normally, Prometheus assigns timestamps at scrape time. However, some exporters emit samples with explicit timestamps in exposition, for example:

```text
temperature_celsius{sensor="room-1"} 24.5 1783483200000
```

The timestamp value in the example is in **Unix milliseconds**, purely to illustrate format. With `honor_timestamps: true` (the default), Prometheus can use source-supplied timestamps. Such series follow **special staleness rules**: by default, when the metric stops being emitted, the last sample can keep being selected until it exceeds lookback (default 5 minutes), rather than having a marker written immediately as in the normal case.

The `track_timestamps_staleness` option in `scrape_config` changes that behavior:

~~~yaml
scrape_configs:
  - job_name: sensor-exporter
    scrape_interval: 15s
    static_configs:
      - targets: ["sensor-exporter:9100"]
    honor_timestamps: true
    track_timestamps_staleness: true
~~~

When `track_timestamps_staleness: true`, Prometheus **tracks disappearance of explicitly timestamped metrics** and writes markers when the metric drops from scrapes or the target goes away. This setting defaults to `false`. Evaluate it alongside how the exporter generates data, risks of late-arriving samples, and downstream receiver behavior, rather than toggling it arbitrarily to smooth out Grafana lines.

When diagnosing, inspect `honor_timestamps`, `track_timestamps_staleness`, whether samples carry explicit timestamps, scrape cadence, and actual timestamps together. A series can appear “frozen” because the source keeps sending an old timestamp or because instant selectors have not reached lookback expiry; those two cases require different investigations.

## 7. Designing Alerts by Cause of Missing Data

Below is a standalone example covering **three failure modes**, suited for a test environment with job `api`:

~~~yaml
groups:
  - name: api-data-freshness
    interval: 30s
    rules:
      - alert: ApiScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "API target scrape failing continuously"

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "No active API targets remain in Prometheus"

      - alert: ApiBuildInfoMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          present_over_time(api_build_info{job="api"}[2m])
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Target scrapes cleanly but lacks api_build_info"
~~~

These alerts have distinct scopes:

1. `ApiScrapeFailed`: detects **individual targets still on the scrape list whose scrapes are failing**.
2. `ApiJobMissing`: detects **no active `up` series remaining across the entire job** once Prometheus detects staleness.
3. `ApiBuildInfoMissing`: detects **a healthy target missing a mandatory metric for long enough**.

They do not replace an external source of truth for **expected replica counts**. To catch when a job should have three replicas and only two remain, compare actual target count against expectations from Kubernetes, inventory, or a trusted control source; `absent(up{job="api"})` alone will not fire while some replicas remain.

If an alert relies on a metric that disappears, the expression may return zero elements once the series becomes stale, causing the alert to drop from *pending* to inactive or from *firing* to resolved (depending on configuration). This **does not necessarily mean the system recovered**. To prevent alerts from resolving merely because data stopped arriving, create **separate alerts for missing data / scrape failures**. Prometheus also supports `keep_firing_for` to keep firing state for an extra duration after the condition stops matching, though that feature does not replace monitoring the data source.

To check syntax and validity of rule files in an environment with Prometheus, use `promtool check rules <path-to-rule.yml>`. A valid rule file **does not** prove assumed targets/metrics exist or that alerts successfully deliver notifications.

## 8. Impact on Recording Rules and Grafana Dashboards

A **recording rule** precomputes PromQL results and writes them as new series:

~~~yaml
groups:
  - name: api-recording
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))
~~~

If `http_requests_total` stops updating, `rate(...[5m])` **can still compute from historical samples remaining inside the 5-minute window**. Once too few samples remain, the expression drops that series; the recording rule's output series can then be marked stale. Clarify whether you are looking at **raw currently scraped data** or **aggregated data still valid via a historical window**.

In Grafana:

- Panels using `metric` (instant selector at each step) can break lines once Prometheus treats the series as stale.
- Panels using `last_over_time(metric[10m])` can continue showing **old values**, even after the metric no longer exists.
- Panels using `rate(metric[5m])` can drop points as historical samples slide out of the window.
- Dashboard options connecting gaps or showing `null` as `0` **only alter presentation**; they do not revive the exporter and can hide collection outages.
- Dynamic labels like `pod`, `instance`, and `container` can cause old series to disappear and new ones to appear. Check label filters, grouping, and deployment lifecycles before concluding metrics broke.

If a panel shows “No data”, start with the exact PromQL query and time range in Prometheus. Then inspect data source settings, dashboard variables, step/resolution, and display options in Grafana. Avoid blindly extending lookback delta to fill gaps, as that risks displaying overly stale numbers as current.

## 9. Practical Diagnostic Workflow

| Symptom | Query / Where to Check | Root Cause to Verify |
|---|---|---|
| Target listed in **Status → Targets** but Down | `up{job="api"} == 0`; scrape logs, endpoint, network, TLS, timeout | Scrape failed; older application series may be stale |
| All targets of a job disappeared | `absent(up{job="api"})`; Service Discovery, `relabel_configs` | Targets removed/filtered; markers may be written with delay |
| Target Up yet one metric is empty | `up{job="api"} == 1`; inspect `/metrics`, `metric_relabel_configs` | Metric dropped by exporter or filtered before ingestion |
| Instant query empty, `last_over_time(metric[5m])` has value | Compare both expressions at the same timestamp | Series likely stale while old samples remain inside the window |
| Error ratio alert stops firing though app is unhealthy | **Status → Rules / Alerts**, raw metric, and `up` | Alert expression ran out of samples, not proof of recovery |
| Chart line “freezes” for a stretch | Check metric timestamps, lookback, exporter config | Missing marker, explicit-timestamp samples, or `null` gap-connecting |
| Data doubles after deploy | `pod`, `instance` labels, target discovery, series count | Both old and new series temporarily selected; label change created new identity |
| Old series briefly reappears after restart | Restart status, recently removed target, query lookback | Delayed marker lost, fell back to lookback window |

### When Should Configuration Be Changed?

- If **scraping fails**, fix the endpoint, service discovery, auth, network, or appropriate scrape interval/timeout.
- If **the metric is no longer emitted**, fix instrumentation, exporter lifecycle, or `metric_relabel_configs`.
- If **targets were unintentionally dropped**, check discovery and target relabeling.
- If **dashboards hide gaps**, adjust queries and panel settings to surface **no data** clearly.
- If **alerts auto-resolve when metrics disappear**, add rules monitoring collection health or metric absence.

## 10. Step-by-Step Staleness Verification Lab

Suppose a test exporter serves `/metrics` and Prometheus scrapes every 15 seconds. Illustrative config:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: demo-staleness
    static_configs:
      - targets: ["demo-exporter:8080"]
~~~

The exporter exposes two metrics: `demo_requests_total` and `demo_queue_depth`. Host and metric names are for test environments only; ensure the exporter actually serves them before running queries.

1. **Measure normal state.** Keep the endpoint returning HTTP 200 with both metrics; in Prometheus run `up{job="demo-staleness"}` and `demo_queue_depth{job="demo-staleness"}`. Confirm both return results.
2. **Drop one metric while keeping scrapes successful.** Change `/metrics` response to omit `demo_queue_depth` while keeping `demo_requests_total`. Wait for the next scrape; `up` should stay `1`, while instant selector `demo_queue_depth` returns empty once the series is marked stale.
3. **Compare both query types.** Before old samples leave the window, compare `demo_queue_depth` with `last_over_time(demo_queue_depth[5m])`. The latter can still return valid samples recorded before the metric vanished.
4. **Induce scrape failure.** Make the endpoint time out or return an error; verify `up{job="demo-staleness"} == 0` while Prometheus still tracks the target. Note: `up=0` is collection status, not a value of `demo_queue_depth`.
5. **Remove target from scrape list.** In an isolated test environment, remove the target from config or discovery and reload a valid configuration. Watch Targets page, `up`, and `absent(up{job="demo-staleness"})`. Observe the difference between **target scrape failure** and **target no longer discovered**; do not assume markers are written instantaneously.
6. **Restore and compare.** Bring the target and metric back. Confirm instant queries show new samples, while historical samples remain queryable within retention.

If your test tools permit, compare `/api/v1/query` at a specific timestamp against `/api/v1/query_range` over the same range. For `query_range`, vary `step` and observe: **the number of evaluation points on the graph** changes, whereas **the actual samples emitted by the exporter** do not.

### Self-Check Questions

1. **Why might a value scraped just 15 seconds ago fail to appear in an instant query?** Because a stale marker newer than that sample was recorded.
2. **Why does `last_over_time(metric[5m])` return data when `metric` is empty?** Because the range selector still reads historical samples in the window, while the instant selector excludes stale series.
3. **Does `up == 0` detect a Pod removed from discovery?** Not guaranteed: a removed Pod can make its old `up` series stale and vanish without producing a new `up=0` sample.
4. **Do staleness markers delete all old samples from TSDB?** No; they mark a validity boundary at query time.
5. **Should missing metrics be replaced with `0` on dashboards?** Not by default: `0` is a meaningful measurement, whereas “no data” is a distinct observation state.
6. **When an exporter sends explicit timestamps, does staleness always behave like normal metrics?** No; check `honor_timestamps` and `track_timestamps_staleness`.

## 11. References

- [Prometheus – Querying basics: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): sample selection, lookback delta, stale series.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_config`, `honor_timestamps`, `track_timestamps_staleness`.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, `last_over_time`, `timestamp`.
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, and rule expression result semantics.

When a series stops updating, start by checking **whether the data source still sends samples**, then check **whether Prometheus wrote a marker**, and finally check **which query type is showing historical versus current data**. These three questions separate exporter bugs, target discovery, TSDB/PromQL, and dashboard issues, preventing “no data” from being misinterpreted as “zero”.
