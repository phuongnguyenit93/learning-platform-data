# step and Repeated Evaluation Timestamps of a Range Query

## Lesson Objectives

When selecting a "Last 24 hours" range in Grafana, Prometheus does not necessarily return every raw scrape sample written into TSDB. For a **range query**, Prometheus executes the same PromQL expression at **multiple evenly spaced evaluation timestamps**. The spacing between two such timestamps is the **`step`** parameter. Understanding `step` explains why a chart has a specific number of points, why points on the chart do not sit at exact scrape timestamps, and why changing resolution can make a graph look different.

This lesson belongs to the **Query Time Semantics** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. This knowledge applies when querying metrics collected via scrapes, service discovery, and relabeling; building Grafana dashboards, recording/alerting rules, analyzing TSDB, and balancing granularity, performance, and cardinality.

After this lesson, you can:

1. Accurately describe `start`, `end`, and `step` in the HTTP API `/api/v1/query_range`.
2. List evaluation timestamps using `start + n × step` and calculate the number of evaluations.
3. Distinguish a **range query** from a **range vector selector** `metric[5m]` and a **subquery** `[1h:1m]`.
4. Explain the data of an instant-vector selector at each timestamp: latest sample, lookback, staleness, and off-grid scrape data.
5. Explain how `rate(counter[5m])` is recomputed at every `step` timestamp and how windows can overlap.
6. Choose a `step` suited to the time range, series count, and processing capacity; diagnose gaps or shifts on charts.

## 1. The big picture: a range query is multiple instant evaluations

PromQL is a language that evaluates expressions by **point in time**. An expression such as:

```promql
up{job="node-exporter"}
```

can be asked at a single point in time or at multiple points in time. With an **instant query**, Prometheus evaluates the expression **once** at timestamp `t`. With a **range query**, it evaluates **the same expression repeatedly** across a sequence of timestamps.

```mermaid
flowchart LR
    A["PromQL: up{job=...}"] --> B["Range query: start, end, step"]
    B --> T0["Evaluate at t0"]
    B --> T1["Evaluate at t1"]
    B --> T2["Evaluate at t2"]
    B --> TN["Evaluate at tn"]
    T0 --> R["Assemble results into time series for chart"]
    T1 --> R
    T2 --> R
    TN --> R
```

Each evaluation behaves like calling an instant query at that timestamp. The results of those multiple evaluations are returned as a **matrix** in the range query API: each time series has multiple `[timestamp, value]` pairs.

> **Core principle:** The `step` parameter defines **the query evaluation schedule**, not the **scrape** schedule, and not by default the length of a `[5m]` window in PromQL.

### 1.1. Three kinds of timestamps easily confused

| Name | Who decides? | Example | Meaning |
|---|---|---|---|
| **Scrape timestamp** | Prometheus at collection time; occasionally valid timestamps sent by source depending on config | 12:00:17, 12:00:32, 12:00:47 | Timestamp attached to the actual sample ingested into TSDB. |
| **Query evaluation timestamp** | Range query client via `start/end/step` | 12:00:00, 12:01:00, 12:02:00 | Point in time when the PromQL expression is evaluated. |
| **Range-selector window** | PromQL expression like `metric[5m]`, computed relative to each evaluation time | At 12:02:00, window 11:57:00–12:02:00 | Span of historical samples examined by a range-vector function. |

There does not need to be a scrape sample exactly at `12:01:00` for PromQL to return a chart point at `12:01:00`. For an instant vector selector, the engine can pick **the latest ingested sample before or at the timestamp**, provided it has not exceeded lookback and has not been marked stale.

### 1.2. Why evaluate repeatedly instead of fetching raw samples directly?

A dashboard needs to compute:

```promql
sum by (job) (rate(http_requests_total{job="checkout"}[5m]))
```

The output of `rate()` is not a raw sample in TSDB, but a **computed value** from a time window. To plot it over 24 hours, Prometheus evaluates the expression at multiple evenly spaced timestamps, computes each value, and returns them to the chart. As a result, series whose scrape schedules do not align identically can still be aggregated on the same evaluation timestamp grid.

## 2. The three parameters of `/api/v1/query_range`

The Prometheus HTTP API supports:

```text
GET /api/v1/query_range
POST /api/v1/query_range
```

Main parameters:

| Parameter | Meaning | Illustrative value |
|---|---|---|
| `query` | PromQL expression to evaluate | `up{job="node-exporter"}` |
| `start` | **Start timestamp, inclusive** | `2026-01-01T12:00:00Z` |
| `end` | **End timestamp, inclusive if aligned with grid** | `2026-01-01T12:10:00Z` |
| `step` | Duration between two consecutive evaluations | `30s`, `1m`, or `60` (seconds) |

`start` and `end` accept RFC3339 or Unix timestamps; `step` accepts a duration string or number of seconds per API format support. `step` must be positive and the time range valid. The API also has optional parameters like `timeout`, `limit`, and `lookback_delta`; they do not replace `step`.

Example API call on a locally running Prometheus:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

This is an **illustrative command**; it only returns series if Prometheus has data for that job in the requested range. ISO timestamps with the `Z` suffix are UTC. You can use `+07:00` or Unix timestamps as long as they represent the right instant.

### 2.1. Evaluation timestamp formula

Given:

- `S` = `start`, `E` = `end`, `Δ` = `step` (all converted to seconds).
- `Δ > 0` and `E ≥ S`.

The set of evaluated timestamps:

```text
t(0) = S
t(1) = S + Δ
t(2) = S + 2Δ
...
t(n) = S + nΔ, where n = 0, 1, 2, ... and t(n) <= E
```

Expected number of evaluation timestamps when the conditions hold:

```text
N = floor((E - S) / Δ) + 1
```

The formula is exact timestamp arithmetic; in practice the API enforces resource limits, timeouts, query limit settings, and whether a series has data at each timestamp. **N is the number of scheduled expression evaluations, not a guarantee that every series has N points**.

#### Example 1 — `end` aligns with the step grid

```text
start = 12:00:00
end   = 12:06:00
step  = 2m

Evaluation timestamps:
12:00:00 → 12:02:00 → 12:04:00 → 12:06:00

Count = floor(6m / 2m) + 1 = 4
```

In this case, both `start` and `end` **appear** on the evaluation grid.

#### Example 2 — `end` does not align with the step grid

```text
start = 12:00:00
end   = 12:05:30
step  = 2m

Evaluation timestamps:
12:00:00 → 12:02:00 → 12:04:00

NO point at 12:05:30
Count = floor(5m30s / 2m) + 1 = 3
```

`end` is an **upper bound**, not a command forcing an extra evaluation right at `end`. If it does not belong to `start + n × step`, **there is no point exactly at `end`**.

#### Example 3 — `start` and `end` are equal

```text
start = 12:00:00
end   = 12:00:00
step  = 1m

Timestamps: only 12:00:00
Count = 1
```

Do not interpret a range query with equal `start`/`end` as a one-minute-wide window. `step` only governs repetition; when there is no span to traverse, there is only one evaluation.

### 2.2. Timeline diagram

```text
  12:00         12:02         12:04         12:06
    |-------------|-------------|-------------|
    ^             ^             ^             ^
 eval(0)       eval(1)       eval(2)       eval(3)

start=12:00; end=12:06; step=2m
```

Each `^` mark is **one evaluation of the entire expression**. One evaluation can return hundreds of values if hundreds of series match, or **return no value** for a missing/stale series at that exact timestamp.

### 2.3. What does the returned JSON mean?

The range query API usually returns `data.resultType="matrix"`. **Illustrative JSON** example, not a live execution result:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "prometheus",
          "instance": "localhost:9090"
        },
        "values": [
          [1767225600, "1"],
          [1767225660, "1"],
          [1767225720, "0"]
        ]
      }
    ]
  }
}
```

The three example timestamps are spaced exactly **60 seconds** apart. The values `"1"`/`"0"` are the `up` result at **each evaluation timestamp**, not necessarily meaning **a scrape occurred right at each of those timestamps**. Metric values are encoded as strings in JSON per API convention.

## 3. How does an instant query differ from a range query?

### 3.1. Instant query: evaluated once

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'time=2026-01-01T12:03:00Z'
```

Prometheus evaluates the expression at **12:03:00**. The result is an instant vector (for `up`), containing at most one selected sample per present series.

### 3.2. Range query: repeating the same evaluation

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:06:00Z' \
  --data-urlencode 'step=1m'
```

Semantically, it is like running an instant query at:

```text
12:00, 12:01, 12:02, 12:03, 12:04, 12:05, 12:06
```

and stitching the results together. If you run an instant query right at `12:03` with **the same data, expression, and relevant options**, the corresponding value at the `12:03` timestamp of the range query should be consistent in terms of PromQL evaluation.

**Exception to keep in mind:** expressions with `@ start()`, `@ end()`, or calculations depending on the query span can rely on parameters of the **entire range query**, so not every result can be reproduced by a simple instant query without adjusting context. This advanced topic is explained later.

### 3.3. A range query does **not** mean the expression returns a range vector

Do not confuse two things sharing the word "range":

| Concept | Example | Meaning |
|---|---|---|
| **Range query** | `/api/v1/query_range?query=up&start=...&end=...&step=60s` | API call method to **repeatedly evaluate an expression**. |
| **Instant-vector selector** | `up{job="node-exporter"}` | At one point in time, picks the latest valid sample for each series. |
| **Range-vector selector** | `http_requests_total[5m]` | At one point in time, fetches **multiple samples** over the past 5 minutes for each series. |
| **Subquery** | `rate(http_requests_total[5m])[1h:1m]` | Inside a PromQL expression, evaluates an inner expression multiple times with its own range/resolution. |

The range-vector selector `[5m]` returns type **range vector**, usually passed to functions like `rate()`, `increase()`, `avg_over_time()`. It is **not a command sending a 5-minute HTTP range query**. For `query_range`, the outer-level expression must generally yield an **instant vector or scalar** at each timestamp; a standalone range vector cannot be plotted directly as a single value per timestamp.

Example:

```promql
# A range vector selector, used as input to a function
http_requests_total{job="checkout"}[5m]

# Expression usable in a range query to plot rate across multiple timestamps
rate(http_requests_total{job="checkout"}[5m])
```

## 4. `step` is NOT `scrape_interval` or the recording rules schedule

Three independent settings/parameters can coexist in one system:

```yaml
# Example in prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

```text
# Example client request:
query_range start=12:00 end=13:00 step=2m
```

| Parameter | Role | Example |
|---|---|---|
| `scrape_interval` | Interval at which Prometheus **collects** from targets | 15 seconds |
| `evaluation_interval` | Interval for evaluating **recording/alerting rules** unless overridden by rule group | 1 minute |
| HTTP API `step` | Interval for evaluating the **client-requested range query expression** | 2 minutes |
| Selector `[5m]` | Length of the sample window fed to a range-vector function at each timestamp | 5 minutes |

They can be equal, but **do not have to be** and **do not automatically synchronize**. A dashboard can set `step=2m` even if targets scrape every 15 seconds. That **does not tell Prometheus to change its scrape interval** to 2 minutes.

### 4.1. When `step` is smaller than `scrape_interval`

Suppose scrape is 60 seconds while the dashboard uses `step=10s`. There are six evaluations between two scrapes, yet instant selector evaluations may **re-read the same latest sample**. Hence a Gauge chart exhibits flat repeated-value segments, not six new measurements.

For `rate(counter[5m])`, closely spaced evaluation timestamps may use almost the same sample set. `step=10s` **does not add physical resolution to the underlying data**.

### 4.2. When `step` is larger than `scrape_interval`

If scraping every 15 seconds while `step=5m`, roughly 20 raw samples per series may have been stored over 5 minutes, yet the range query only **evaluates** at timestamps 5 minutes apart. The raw samples in between do not vanish from TSDB; they are still used by functions like `rate(...[5m])` when evaluated at each timestamp.

However, for `up` or a rapidly fluctuating Gauge, brief changes may not appear at the selected timestamps: **missed on the chart** does not mean **lost scrape data**.

## 5. Which sample does an instant selector pick at each evaluation timestamp?

An instant-vector selector like:

```promql
temperature_celsius{instance="host-a:9100"}
```

does not require a raw sample at the exact query timestamp. For each timestamp `t`, the engine finds **the latest sample not after `t`**, provided the sample is within the **lookback** range and has not been marked stale.

### 5.1. Example: scrape sample and query point misaligned

Suppose TSDB holds the following Gauge data:

| Actual sample time | Value |
|---|---:|
| 12:00:10 | 20 |
| 12:00:40 | 21 |
| 12:01:10 | 23 |

Client calls a range query from `12:00:00` to `12:03:00`, `step=1m`, and **no samples exist before 12:00:10**:

| Query evaluation time | Sample picked by instant selector | Plotted point value |
|---|---|---:|
| 12:00:00 | No sample at or before timestamp | **No point** |
| 12:01:00 | Sample 12:00:40 | 21 |
| 12:02:00 | Sample 12:01:10 | 23 |
| 12:03:00 | Sample 12:01:10, if still within lookback and not stale | 23 |

The value `23` at **query point 12:03:00** does not mean the sensor measured exactly at 12:03:00. This is the result of **picking the latest valid sample** for an instant-vector selector at that moment.

If the metric is no longer exposed by the exporter and Prometheus writes a **staleness marker**, the series can disappear at evaluation timestamps after the marker, **even before 5 minutes have elapsed**. Thus this illustrates the mechanism under **no-marker** conditions.

### 5.2. `lookback_delta` and staleness

By default, lookback for instant-vector selectors is **5 minutes** (configurable in Prometheus or overridden per API request). For instance, if the latest sample is at 12:01:10 and by 12:07:00 there is still no new sample, it is nearly 6 minutes old: the instant selector usually **stops returning** a point at 12:07.

However, staleness rules can cause a series to disappear **earlier** than the lookback deadline. This commonly happens when:

- Target scrape stops emitting that metric.
- A target is removed from service discovery.
- A marker indicates the series is no longer current.

Do not interpret every missing point as a value of `0`. **No sample** and **a sample with value 0** are two distinct states.

### 5.3. Using `timestamp()` to see the selected sample's time

```promql
timestamp(up{job="node-exporter"})
```

The `timestamp()` function returns the **timestamp of the sample** that the instant selector chose, not by default the evaluation time. Compare:

```promql
time() - timestamp(up{job="node-exporter"})
```

`time()` is the **evaluation** time of the expression, whereas `timestamp(up)` is the **selected sample's** time. The difference (in seconds) helps investigate lag between raw samples and query points; it does not replace scrape health checks, because stale markers or missing data can make a series disappear completely.

Do not use `timestamp(metric)` to measure the last successful backup if the exporter exposes a **Unix timestamp as a Gauge value**. In that case, use `time() - backup_last_success_timestamp_seconds`.

## 6. The `[5m]` window is recomputed at **every** `step` timestamp

Unlike an instant selector, a **range-vector selector**:

```promql
http_requests_total{job="checkout"}[5m]
```

selects **multiple samples in the 5 minutes looking back from the current evaluation timestamp**.

For a standard range selector, the window is defined **left-open, right-closed**:

```text
(t - 5 minutes, t]
```

That is:

- Samples with timestamp **exactly `t - 5m`** are excluded.
- Samples with timestamp **exactly `t`** are included.
- Samples lying between the two bounds are included in the range vector.

### 6.1. Window example when `step=2m`

Client requests a range query:

```text
start = 12:00
end   = 12:06
step  = 2m
query = rate(http_requests_total[5m])
```

At each timestamp, Prometheus processes a **separate 5-minute window**:

| Evaluation time | Range vector `[5m]` reads samples in | Relation to other windows |
|---|---|---|
| 12:00 | (11:55, 12:00] | First window |
| 12:02 | (11:57, 12:02] | Overlaps 12:00 window by 3 minutes |
| 12:04 | (11:59, 12:04] | Overlaps 12:02 window by 3 minutes |
| 12:06 | (12:01, 12:06] | Overlaps 12:04 window by 3 minutes |

```text
                         Evaluation times
11:55   11:57   11:59   12:01   12:02   12:04   12:06
  |------- window (11:55, 12:00] -------|
          |------- window (11:57, 12:02] -------|
                  |------- window (11:59, 12:04] -------|
                          |------- window (12:01, 12:06] -------|
```

The diagram is a **relative** illustration; the table above holds the exact timestamp bounds. Clearly distinguish:

- **5 minutes**: length of data fed into `rate()` at each evaluation.
- **2 minutes**: spacing between Prometheus *re-runs* of that calculation.
- **15 seconds**, if using `scrape_interval: 15s`: nominal spacing between raw samples in TSDB.

These three independent quantities produce two time grids: the **raw samples grid** and the **evaluation times grid**.

### 6.2. Samples falling right on boundaries

Suppose samples exist at exactly:

```text
11:55, 11:56, 11:57, 11:58, 11:59, 12:00
```

When evaluating `metric[5m]` at `12:00`, the 11:55 sample is **not inside** `(11:55, 12:00]`; samples from 11:56 to 12:00 are selected. Whether the final timestamp counts depends on whether a sample truly exists at `12:00`. A sample at `12:00:01` **cannot yet** be used for an evaluation at `12:00`.

This left-open/right-closed behavior explains why a small range aligned right on boundaries may have one fewer sample than expected.

### 6.3. `rate()` operates on the selected samples

```promql
rate(http_requests_total{job="checkout"}[5m])
```

`rate()` estimates the **per-second** rate of increase of a Counter, handles Counter resets, and extrapolates to window boundaries per Prometheus rules. It needs sufficient historical data to estimate; if a window lacks enough valid samples, the series may have **no rate value** at that timestamp.

If a target scrapes every 15 seconds, a 5-minute window usually has many raw samples for computation; when `step=1m`, the 5-minute window is recomputed **every minute**, reusing many of the **same** raw samples across evaluations.

Therefore a `rate(...[5m])` chart can change **more smoothly** than a raw Gauge. This does not prove `step=1m` produced data with higher accuracy than the scrape; it simply produced **more evaluations** across existing data windows.

### 6.4. Shrinking `step` cannot rescue lost scrape data

Suppose within a 5-minute span there is only a single raw sample because the exporter suffered an outage or scrapes failed. Even if you set `step=1s` and call `rate(metric[5m])` hundreds of times, Prometheus still lacks enough source points to compute a meaningful rate in data-starved windows.

If a chart is missing points, inspect:

- `scrape_interval`, `scrape_timeout`, target status, and `up`;
- actual number of raw samples for the metric;
- whether the `[5m]` window has enough samples;
- staleness, missing data, and retention;
- whether `step` is too large, causing the chart to skip timestamps you need to observe.

## 7. Impact of `step` on charts

Suppose you are viewing 24 hours of history for a metric:

| `step` | Theoretical evaluation times for exact 24 hours, both ends inclusive | Comment |
|---|---:|---|
| `15s` | 5,761 | Very dense; can consume heavy CPU/RAM/query transfer with many series |
| `1m` | 1,441 | Relatively high resolution, often reasonable for many charts |
| `5m` | 289 | Fewer points, suited for longer trends |
| `15m` | 97 | Coarse trend view, may miss brief fluctuations |
| `1h` | 25 | 24-hour overview, unsuitable for inspecting brief spikes |

Numbers follow `floor(24h / step)+1` with **grid-aligned start/end**; the **actual** number of points returned per series can be fewer due to missing data, staleness, or other query conditions.

### 7.1. Is a smaller `step` always better?

**No**. A 24-hour span with 1,000 series and `step=15s` has up to roughly:

```text
1,000 series × 5,761 evaluation times
= 5,761,000 output data points
```

Scaling up to 20,000 series, the value count can exceed 100 million. This is an **estimate of maximum result size**, not the number always returned. And it excludes the data Prometheus must read and process inside `rate()`, `histogram_quantile()`, aggregations, or subqueries.

A query returning **one series after `sum()`** may still have to process millions of input series prior to aggregation. Therefore choosing `step` is **one part** of query optimization, not a substitute for reducing cardinality, narrowing selectors, and designing recording rules.

### 7.2. A large `step` can hide a brief outage

Suppose a target's `up`:

```text
12:00  up=1
12:01  up=0
12:02  up=0
12:03  up=1
12:04  up=1
12:05  up=1
```

If a chart uses `step=5m` and evaluates at `12:00` and `12:05`, both plotted points may equal `1`. This **does not mean Prometheus never observed the outage**; it only means the query did not sample evaluation timestamps coinciding with the failure interval.

If you want to display **the lowest `up` value in each window**, you can look at:

```promql
min_over_time(up{job="node-exporter"}[5m])
```

At an evaluation timestamp after the outage, this expression can yield `0` if the 5-minute window still contains the `up=0` raw samples. It cannot fix the case where **a target vanishes from discovery** or the series has no data left; missing-series semantics must be checked separately.

**Practical choice:** live charts needing to catch brief incidents should have reasonable resolution and appropriate windows; a long-term SLA table may need aggregated metrics/recording rules to preserve outage info without loading millions of raw points every time the dashboard opens.

### 7.3. Timestamp alignment and the "graph changes on refresh" effect

Consider two range queries with the same `step=60s` but different `start`:

```text
A: start=12:00:00 → 12:00:00, 12:01:00, 12:02:00, ...
B: start=12:00:30 → 12:00:30, 12:01:30, 12:02:30, ...
```

Even though `step` is identical, **the evaluation times grids are offset by 30 seconds**. For an instant selector, the latest sample picked may differ; for `rate(counter[5m])`, the windows also shift by 30 seconds. Two graphs may not look completely identical when data changes rapidly.

Dashboards/query frontends sometimes **align** or adjust time ranges/axes to optimize caching and display. Therefore, when comparing results, check **the actual `start, end, step` sent**, not just the "Last 1 hour" filter in the UI.

## 8. Choosing `step` for Grafana and clients

Grafana usually computes point spacing based on:

- Total length of the dashboard time range being displayed.
- Panel width or the **Max data points** limit.
- **Min interval**, datasource resolution, or specific limits.
- Query type (instant vs range) and server/query frontend capabilities.

A simple starting estimate:

```text
desired step ≈ (end - start) / target point count
```

For example, a dashboard showing 24 hours where the panel targets around 400 points:

```text
24 hours = 86,400 seconds
86,400 / 400 = 216 seconds ≈ 3 minutes 36 seconds
```

Clients may round `step` to supported intervals or per configuration. Thus the formula is only a **design estimate**, not a guarantee of the value Grafana will send.

### 8.1. `$__interval` in Grafana

In Grafana, the `$__interval` variable usually reflects **a resolution interval computed by the dashboard**. It is not a Prometheus server configuration variable. Its exact value depends on time range, panel, and datasource.

Example expression using an interval variable:

```promql
avg_over_time(node_load1{job="node-exporter"}[$__interval])
```

Use only when the window makes sense and the dashboard supports interpolation. If `$__interval` is very small relative to `scrape_interval`, many windows may contain few or no samples. **Do not assume** a resolution variable is the right choice for every type of function.

### 8.2. `$__rate_interval` in Grafana

For Counters, Grafana provides `$__rate_interval` to select a convenient lookback span for `rate()`, typically taking into account scrape interval and query resolution:

```promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[$__rate_interval])
)
```

The differences:

- **Range query `step`**: how often the client asks for **an evaluation**.
- **`$__rate_interval` or selector `[5m]`**: how far back each evaluation must **look** to compute a rate.
- **Scrape interval**: how far apart raw samples inside the window usually are.

If Grafana automatically raises step from `30s` to `5m` when zooming out the view range, that **does not mean** Prometheus raised `scrape_interval` or lost raw samples between graph points. Check Grafana's **Query Inspector** or the actual request sent to Prometheus to be sure.

### 8.3. Guidelines for choosing `step`

1. For **live charts over a few minutes**, pick a step small enough to reflect the changes you need to detect, without expecting finer detail than the scrape data.
2. For **7–30 day charts**, use a larger step to avoid millions of output points; when investigating an incident deeply, zoom in on a smaller span.
3. For **Counters**, pick a `rate` window with enough raw samples for stability, and do not confuse that window with step.
4. For volatile **Gauges**, consider `max_over_time`/`min_over_time` when you want to preserve extrema within each window rather than relying solely on instantaneous points.
5. For expensive or high-cardinality queries, filter labels, aggregate intentionally, and consider recording rules before simply increasing step.
6. Ensure Grafana and Prometheus reference the same absolute time when comparing results; display timezone must not alter the **meaning of the UTC timestamps** sent.

## 9. Subqueries have their own `resolution`: `[1h:1m]`

A **subquery** uses the syntax:

```text
<instant_vector_expression>[<range>:<resolution>]
```

Example:

```promql
rate(http_requests_total{job="checkout"}[5m])[1h:1m]
```

It asks to evaluate the inner expression `rate(http_requests_total[5m])` at multiple timestamps within **a 1-hour window**, with an **internal resolution of 1 minute**, returning a **range vector** to the enclosing expression. To get a single value at each outer range query timestamp, you can wrap a function:

```promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
```

### 9.1. Two time loops

Suppose a client calls `query_range` with `step=5m` and an expression containing subquery `[1h:1m]`:

```text
OUTER LOOP:   evaluate at 12:00, 12:05, 12:10, ...

At each outer timestamp:
  SUBQUERY:   evaluate rate(...) at multiple timestamps 1 minute apart
              across a 1-hour window prior to that timestamp
  OUTER FUNC: max_over_time(...) aggregates the subquery results
```

Thus:

| Quantity | Value | Scope |
|---|---|---|
| `query_range` `step` | `5m` | **Outermost** evaluation timestamps |
| Subquery `[1h:1m]` — range | `1h` | Lookback length of inner computed results |
| Subquery `[1h:1m]` — resolution | `1m` | Spacing of **inner** evaluations |
| `rate(...[5m])` | `5m` | Raw Counter window for **each inner `rate` calculation** |

These three durations can all differ. **Do not** assume the default subquery resolution always equals the HTTP `query_range` step. When `:resolution` is omitted, Prometheus uses the engine's **global evaluation interval** per subquery semantics; inner timestamps have their own alignment rules.

### 9.2. When is a subquery needed?

A subquery is appropriate when you want to compute statistics over an expression that has already been transformed over time, such as **the highest rate value over the past hour**. However, it can significantly increase cost because each outer evaluation requires many inner evaluations.

If a dashboard has 300 outer step timestamps and each subquery needs dozens of inner steps across many series, the query can be heavy. When a query repeats frequently, consider a **recording rule** for the initial rate; then query long-term statistics over the recorded series.

## 10. `offset` and `@` modifiers: changing the time read, not the step grid

### 10.1. `offset` slides the data region with each evaluation time

```promql
rate(http_requests_total{job="checkout"}[5m] offset 1h)
```

At outer evaluation timestamp `t=12:00`, the expression reads the data window around **11:00**, specifically `(10:55, 11:00]` for `[5m]`. At `t=12:05`, the corresponding window is `(11:00, 11:05]`. The outer grid remains 12:00, 12:05, ...; only **the retrieved data** is shifted back one hour.

`offset` is used for "now vs 1 hour ago" or "today vs yesterday" comparisons, while keeping track of matching rates, labels, and time spans.

### 10.2. `@ end()` pins the reading timestamp

```promql
rate(http_requests_total{job="checkout"}[5m] @ end())
```

In a range query, `end()` in `@` is determined by the **end timestamp of the entire query**, and stays constant for all outer evaluation steps. Hence the expression above can return **the same result** at many outer timestamps, forming a flat line even as underlying data changes.

Similarly:

```promql
http_requests_total{job="checkout"} @ start()
```

reads data at the start timestamp of the entire range query. For an **instant query**, `start()` and `end()` used in `@` both point to the instant query's evaluation timestamp.

Do not mistake `@ end()` as a way to "add an extra evaluation at end if end does not align with the grid". It **does not add an outer evaluation timestamp**; it only changes the timestamp a selector uses to read data. The `start + n × step ≤ end` rule still governs the outer range query.

### 10.3. `time()` is the outer evaluation time

```promql
time() - timestamp(up{job="node-exporter"})
```

At each outer `t`, `time()` evaluates to that timestamp `t`; it is not fixed to the current clock of the machine running the browser. That is why historical range queries do not use the current wall-clock time to compute every "sample age" point.

If a query has `@` or `offset`, `timestamp(selector)` may belong to a different time than outer `time()`; the resulting difference must be interpreted according to the applied modifier.

## 11. Why do range queries have missing, repeated, or blocked points?

### 11.1. Missing points due to absent series

A range query does not guarantee every series returns data at **all** evaluation timestamps. For example:

- Metric only started being emitted at 12:03: earlier timestamps may have no data.
- Metric removed from exporter or target discovery: series may become stale and vanish at later timestamps.
- `rate(metric[5m])` lacks enough raw samples in some windows: no rate value.
- Aggregation or vector matching has no matching series: empty result.
- Data is outside retention or server had not ingested yet: historical queries may be empty.

**You should not automatically replace every missing value with 0** when business meanings differ. Missing data may represent collection failure, vanished targets, or metrics that never existed.

### 11.2. Why does a single value repeat across multiple points?

For a Gauge or `up`, different evaluation timestamps can **select the same raw sample** because no new sample arrived in between. Thus multiple points returning the same value does not mean scraped data was duplicated.

With `@ end()`, the same selector can read **a single pinned historical timestamp** for every outer step, so results repeat due to expression semantics, not engine misbehavior.

### 11.3. Why does increasing `step` change the shape?

A larger `step` changes **the timestamps at which the expression is evaluated**, rather than merely dropping random points from the old set. Consequently:

- For an instant selector, the new timestamps may pick different raw samples.
- For `rate(...[5m])`, the 5-minute windows shift to different timestamps.
- Brief spikes or `up=0` intervals may fall between evaluation timestamps.
- If subqueries or expressions with `@ start()/end()` are present, check those internal time dependencies too.

When comparing two queries, **if they share an evaluation timestamp and identical semantics/parameters**, you can compare results at that exact timestamp. **Do not** compare points with different timestamps as if they were the same observation.

### 11.4. Query performance limits

Common symptoms:

- HTTP query timeout or errors from server/query frontend limits.
- Results with many series and many points per series; large JSON payloads.
- Heavy `rate`/`histogram_quantile`/subquery queries due to numerous raw samples.
- Grafana automatically raising step or applying Max data points to lower resolution.

Remediation in a sensible order:

1. **Narrow selectors**: `job`, `namespace`, `environment`, and required metric names.
2. **Reduce displayed series count** via purposeful `sum by(...)` or `topk(...)`; keep in mind aggregations still incur input read cost.
3. **Narrow the time range** when investigating deeply, or **increase `step`** when viewing long history.
4. **Use recording rules** for expensive recurring queries, and consider long-term storage if local retention is insufficient.
5. **Check scrape health and cardinality** instead of assuming every slowdown comes from `step`.

## 12. Practical workflow for inspecting a range query

### 12.1. Reconciling instant and range APIs at the same timestamp

Suppose you need to verify point `12:03` on a graph:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'time=2026-01-01T12:03:00Z'

curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node-exporter"}' \
  --data-urlencode 'start=2026-01-01T12:00:00Z' \
  --data-urlencode 'end=2026-01-01T12:06:00Z' \
  --data-urlencode 'step=1m'
```

Between these two requests, the range query has **a timestamp right at 12:03**. Compare the value at that timestamp, check labels, and keep related conditions like `lookback_delta` identical. If the expression is `up` without context-dependent `@`/subqueries, both approaches should evaluate consistently against the same data.

If a client rounds `start` to `12:00:30`, the `step=1m` range query has no `12:03:00` timestamp; in that case compare with an instant query at `12:03:30`, not `12:03:00`.

### 12.2. What to check in Grafana?

- **Query Inspector**: actual `query_range` request sent, `start`, `end`, `step` parameters, and returned payload.
- **Panel / Max data points / Min interval**: did step increase when expanding the time frame?
- **PromQL expression**: does it use `[5m]`, `$__rate_interval`, subquery `[1h:1m]`, or `@ end()`?
- **Datasource**: is it reading local Prometheus or an aggregation system across shards/replicas? Are there HA dedup, downsampling, or custom limits?
- **Raw samples**: did the metric exist in that span, did target scrapes fail, or did label changes split the series into segments?

Having another backend apply **downsampling** or a query cache layer does not alter the basic definition of `step` in the Prometheus HTTP API, though it can affect the underlying data details the dashboard ultimately uses. Always inspect the exact component executing the query.

### 12.3. Quick diagnostic table

| Symptom | Possible cause | Check / fix |
|---|---|---|
| No point right at `end` | `end` is not on the `start+n×step` grid | Recompute timestamps; adjust start/step accordingly. |
| Sparse chart despite dense scrapes | Client uses large step | Check actual request, decrease step/zoom in when needed. |
| Many points with repeated values | `step` smaller than scrape interval, instant selector reuses raw sample | Use `timestamp(metric)` to check sample time. |
| `rate` has gaps | `[5m]` window lacks samples or Counter lacks two points | Check scrape gaps, increase window appropriately if suitable. |
| `up` misses a short outage | Evaluation times step right over the `up=0` interval | Lower step or use `min_over_time(up[window])` when appropriate. |
| Query returns fewer than N points/series | Series did not exist yet, stale, missing samples, or empty operation result | Verify TSDB/labels/staleness at each timestamp. |
| Query starts before data existed | Metric not yet ingested or insufficient retention | Check first timestamp when series appeared. |
| `timestamp(up)` differs from chart timestamp | Raw sample time differs from evaluation time | Normal behavior; do not confuse the two timestamps. |
| Changing step slightly alters chart curve | Evaluation times and PromQL windows shift | Compare at shared timestamps, inspect window/rate. |
| Point never changes when using `@ end()` | Selector is pinned to the entire query's end | Remove `@` if you want sliding windows per step. |
| Query timeout with very small step | Too many evaluations, series, or heavy range/subquery | Raise step reasonably, constrain series, use recording rules. |

## 13. Hands-on exercises: calculating timestamps and results by hand

### 13.1. Exercise 1 — calculating the number of evaluation times

A client sends:

```text
start = 09:00:00
end   = 09:07:00
step  = 90s
```

**Task:** list all evaluation timestamps exactly, calculate the number of evaluations, and answer whether `end` is evaluated.

**Solution:**

```text
09:00:00
09:01:30
09:03:00
09:04:30
09:06:00
```

The next timestamp `09:07:30` exceeds `end=09:07:00`, so it is not evaluated. There are `floor(7 minutes / 1.5 minutes)+1 = 5` timestamps; there is **no** point exactly at 09:07.

### 13.2. Exercise 2 — `start` equals `end`

```text
start = 10:00:00
end   = 10:00:00
step  = 30s
```

**Solution:** only **one** evaluation at 10:00:00. `step=30s` does not make the range query query raw samples from the preceding 30 seconds. Only when the expression itself contains a `[30s]` selector or another window does it fetch historical data over that window.

### 13.3. Exercise 3 — distinguishing three durations

Prometheus scrapes a Counter every 15 seconds, the client uses `query_range step=2m` and expression:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
```

**Questions:**

1. How often does Prometheus collect raw samples (per configuration)?
2. Over how long a window does `rate()` compute at each timestamp?
3. How far apart are the graph points the client receives?
4. If `step` is lowered to 15 seconds, does the raw scrape interval automatically decrease?

**Answer:** **15 seconds**, **5 minutes**, **2 minutes**, **no**, respectively. Reducing `step` only requests **more evaluations**; raw samples do not change on their own.

### 13.4. Exercise 4 — left-open, right-closed window

Raw samples of `http_requests_total` have timestamps:

```text
11:55:00, 11:57:00, 11:58:00, 12:00:00
```

Which timestamps does `http_requests_total[5m]` contain when evaluated at `12:00:00`?

**Answer:** `11:57:00, 11:58:00, 12:00:00`. The sample at exactly `11:55:00` lies on the **left boundary** of `(11:55,12:00]` and is therefore excluded.

### 13.5. Exercise 5 — reading the latest sample

Suppose a Gauge has raw samples:

```text
12:00:10 → 10
12:00:45 → 12
12:01:15 → 15
```

There are no staleness markers and the default lookback is large enough. When `query_range` evaluates the instant selector `temperature_celsius` at `12:01:00` and `12:02:00`, what are the results?

**Answer:**

- At `12:01:00`, picks latest sample `12:00:45` → **12**.
- At `12:02:00`, picks latest sample `12:01:15` → **15**.

The timestamps of the **query points** remain 12:01 and 12:02, not the raw timestamps 12:00:45 and 12:01:15.

### 13.6. Exercise 6 — can a large step hide an outage?

Target `up` equals 0 from 12:01 to 12:02, while at 12:00 and 12:05 it equals 1. What will a range query for `up` evaluated only at 12:00 and 12:05 report?

**Answer:** it may show only two points equal to 1 and **not show the outage**. Yet raw metrics may still contain `up=0` in between. You can decrease `step` or use an appropriate expression like `min_over_time(up[5m])` at timestamps covering the failure span, while keeping in mind that an absent target differs from `up=0`.

### 13.7. Exercise 7 — how many resolutions does a subquery have?

Client calls `query_range` with `step=10m` and expression:

```promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
```

**Answer:**

- 10 minutes = outer step: spacing of points the API returns for the chart.
- 1 hour = how far back the subquery looks at each outer evaluation.
- 1 minute = inner resolution of the `rate()` evaluations inside the subquery.
- 5 minutes = raw Counter window to compute **each `rate()`**.

Do not replace `step=10m` with "every minute" merely because `[1h:1m]` appears in PromQL.

### 13.8. Exercise 8 — `@ end()` and `offset`

Client queries data from 12:00 to 12:10, `step=5m`. Read the expression:

```promql
rate(http_requests_total[5m] @ end())
```

**Question:** at outer evaluation 12:00, does the expression read the `rate` at 12:00?

**Answer:** not in that way: `@ end()` pins the selector to **12:10**, so at outer 12:00 it still reads the `(12:05,12:10]` window. Outer evaluation timestamps remain 12:00, 12:05, 12:10, while the source data is held pinned at `end`.

If replaced with:

```promql
rate(http_requests_total[5m] offset 1h)
```

then at outer 12:00, data is read around **11:00**, and at outer 12:05 around **11:05**. The source data region **slides with outer time**, unlike `@ end()`.

### 13.9. Exercise 9 — estimating point count

A dashboard shows exactly 24 hours, outer `step=1m`, and has 500 series that always have data. Ignoring limits/timeouts and label churn:

```text
Timestamps/series = floor(24h / 1m) + 1 = 1,441
Maximum total points = 500 × 1,441 = 720,500
```

If step is changed to `5m`, timestamps drop to `289` per series, or at most `144,500` points. However, internal data for computing `rate(...[5m])` may still have to read many raw samples in each window; **do not** treat returned point count as an accurate estimate of query CPU time.

### 13.10. Exercise 10 — correcting a common misconception

Statement: "Prometheus scrapes every 15 seconds, so to view all raw data just set `step=15s`."

**Answer:** inaccurate. A range query still **evaluates the expression on a client-chosen timestamp grid**, which may not match actual scrape timestamps due to jitter, scrape duration, different timestamps, staleness, or system grid alignment. `step=15s` does not force Prometheus to return every raw sample verbatim. To explore raw timestamps you can use suitable instant/range queries, other API endpoints for series/samples, or observe `timestamp(metric)` keeping its method limitations in mind. The core point is that **raw samples** and **evaluation points** are different.

## 14. Practical checklist and key takeaways

- **Range query = multiple instant evaluations** of the same expression at `start + n × step`, with `n≥0` and timestamp **not exceeding `end`**.
- `start` and `end` are **inclusive bounds**; `end` only generates a final point if it **falls right on the step grid**.
- When the span and step are valid, `N = floor((end-start)/step)+1` is the **number of evaluation timestamps**, not a guarantee every series has N values.
- `step` is the **query result output resolution**, not identical to `scrape_interval`, `evaluation_interval`, or `[5m]`.
- An **instant selector** at each timestamp typically picks the latest raw sample not after the timestamp and still valid per **lookback/staleness**; a sample does not need to exist right on the chart timestamp.
- A **range vector `[5m]`** at each timestamp reads the `(t-5m,t]` window; `rate(counter[5m])` is recomputed for each evaluation time, and windows can overlap.
- `[1h:1m]` of a **subquery** has its **own** range and resolution, not automatically equal to the HTTP step; `offset` slides the data region, while `@ end()` pins the source read time.
- **Too large a `step` can hide brief fluctuations**; **too small a `step` increases evaluation count** without generating new raw measurements.
- When results look wrong, inspect all at once: **actual `start/end/step` sent, labels, raw samples, lookback, staleness, PromQL windows, Grafana interval, retention, and query limits**.
- In systems with many series/high cardinality, combine sensible selectors, recording rules, and appropriate resolution rather than expecting a `step` parameter alone to solve all performance problems.

## References

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, vector selectors, range vector windows, lookback, staleness, `offset`, `@`, and subqueries.
- [Prometheus — HTTP API / Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/#range-queries): `query`, `start`, `end`, `step`, JSON matrix examples, and `lookback_delta`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `min_over_time()`, `timestamp()`, and `time()`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): storing frequently used expressions and rule evaluation frequency.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): Counter queries, rates, subqueries, and aggregations.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): how panels choose range queries, Min step, Query Inspector, and interval variables like `$__rate_interval`.
- [Grafana — Global variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables): `$__interval`, `$__range`, and dashboard resolution context.
