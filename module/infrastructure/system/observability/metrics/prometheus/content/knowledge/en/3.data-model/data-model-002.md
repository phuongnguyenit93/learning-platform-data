# A Sample Consists of Timestamp and Measured Value

## 1. What Is a Data Sample?

In Prometheus, a **time series** describes how a quantity changes over time. The most fundamental unit of a series is a **sample**: an observation consisting of a **timestamp** and a **measured value**. Many consecutive samples form the measurement history of a metric with a specific set of labels.

In the `OBSERVABILITY_METRICS_PROMETHEUS` module, understanding sample structure is foundational for every operational step: scraping and service discovery bring data into Prometheus; labels identify series; TSDB stores samples; PromQL computes over series; recording/alerting rules, Grafana, and Alertmanager use the results for observability and alerting. This lesson belongs to the **Data Model** chapter and focuses on explaining both components of a sample accurately along with special cases in modern Prometheus.

After this lesson, you will be able to:

- Distinguish **metric**, **time series**, and **sample** without confusing labels with measured values.
- Read timestamps and values in exposition format, the Prometheus HTTP API, and time-series tables.
- Explain where timestamps come from during scraping, spacing between samples, and what a missing sample means.
- Choose appropriate PromQL calculations for **counter**, **gauge**, and **histogram**.
- Recognize the impact of timestamps, labels, resets, missing data, and cardinality on queries, dashboards, alerting, and storage.

### 1.1. Minimal Model

For a time series identified by a metric name and label set, we can represent its history as:

\[
S = \bigl[(t_1, v_1), (t_2, v_2), \dots, (t_n, v_n)\bigr]
\]

Where:

- **\(t_i\)** is the measurement timestamp, typically represented internally in Prometheus TSDB as milliseconds since the Unix epoch.
- **\(v_i\)** is the value at that timestamp; for ordinary float series, the value is a 64-bit floating-point number. Native histograms have a more complex value structure, covered later.
- **The metric name and labels** identify *which series* contains the sample, rather than being components of the individual \((t_i, v_i)\) pair.

Example of a series `http_requests_total{service="checkout",instance="api-1:8080"}` with three samples:

| Timestamp (UTC) | Counter Value | Meaning |
| --- | ---: | --- |
| 2026-12-06 02:00:00 | 120 | The process has handled 120 requests in total |
| 2026-12-06 02:00:15 | 126 | Increased by 6 requests since the previous sample |
| 2026-12-06 02:00:30 | 135 | Increased by 9 requests since the previous sample |

A manual calculation over **these data points** gives an average rate between the first and last sample of `(135 - 120) / 30 = 0.5 requests/second`. Actual `rate()` output may differ slightly due to how PromQL selects samples in the window, boundary extrapolation, and counter reset handling; this example illustrates the relationship between timestamp and value.

```text
value
 135 |                         ●  (02:00:30, 135)
 126 |            ●               (02:00:15, 126)
 120 |●                           (02:00:00, 120)
     +------------+------------+----> time (UTC)
   02:00:00    02:00:15     02:00:30
```

A sample does **not** self-describe its unit, business meaning, or host identity. That information comes from the metric name, labels, HELP/TYPE metadata, and instrumentation conventions. For example, `process_resident_memory_bytes` represents bytes, while `http_request_duration_seconds` represents seconds.

## 2. Timestamp: Time of Observation

### 2.1. UTC, Unix Epoch, and Units to Distinguish

A Prometheus timestamp can appear in different representations, all referring to the same point in real time:

| Context | Timestamp Representation | How to Read |
| --- | --- | --- |
| Tables/graphs for users | Human-readable time, e.g., `2026-12-06T02:00:00Z` | `Z` indicates UTC; Grafana can display in a selected timezone |
| Prometheus internal TSDB | Integer milliseconds since `1970-01-01T00:00:00Z` | Uses milliseconds to pinpoint sample time |
| Prometheus text exposition with optional timestamp | Integer milliseconds since Unix epoch | Timestamp may be supplied by the exporter; many exporters omit it |
| HTTP query API | Unix seconds, potentially with fractional part | Field `value[0]`/`values[][0]` represents seconds |

**Never swap seconds and milliseconds.** If a system sends `1700000000` when the destination expects milliseconds, the timestamp will be misinterpreted by a factor of about 1,000. For text exposition, let Prometheus attach the scrape timestamp unless there is a clear reason for the exporter to set its own timestamp.

Example of a valid exposition line without a timestamp:

```text
# HELP room_temperature_celsius Current room temperature.
# TYPE room_temperature_celsius gauge
room_temperature_celsius{room="server-a"} 23.5
```

In this sample, `23.5` is the **value**, while the timestamp is determined by Prometheus when scraping. If an exporter intentionally adds a timestamp in text exposition syntax, it follows the value:

```text
room_temperature_celsius{room="server-a"} 23.5 1700000000000
```

The last number is a Unix timestamp in **milliseconds**, not a second measured value. This example intentionally uses a fixed historical timestamp to clarify the format; do not copy that exact timestamp into a live exporter.

### 2.2. When Is the Timestamp Created?

In the common pull model, Prometheus fetches samples from an HTTP `/metrics` endpoint according to `scrape_interval`. **By default, when a target does not provide an explicit timestamp, Prometheus assigns the sample timestamp at scrape time**. If the target supplies a timestamp, whether Prometheus honors or ignores it depends on configuration and format support (`honor_timestamps` and related limits).

```mermaid
sequenceDiagram
    participant T as Exporter /metrics
    participant P as Prometheus scraper
    participant D as Prometheus TSDB
    P->>T: HTTP GET /metrics (scrape 1)
    T-->>P: metric{labels} value
    P->>D: Write sample (t1, v1)
    Note over P,D: Wait until next scheduled scrape
    P->>T: HTTP GET /metrics (scrape 2)
    T-->>P: metric{labels} value
    P->>D: Write sample (t2, v2)
```

With `scrape_interval: 15s`, we normally see samples roughly every 15 seconds, **but there is no guarantee the gap is always exactly 15.000 seconds**. Actual timing can vary due to scrape scheduling, system load, timeouts, network interruptions, or exporter errors. Therefore, do not calculate rates by assuming samples are always separated by a fixed interval.

### 2.3. Sample Timestamp Differs from Query Evaluation Time

When running a PromQL query at evaluation time `T`, the engine retrieves data based on `T`, query ranges, and lookback rules. The **sampling** timestamp can be earlier than the **evaluation** timestamp. For example, a dashboard displaying a point at 02:01:00 does not mean the exporter definitely sent a new sample at that exact second; an instant-vector selector may pick the latest valid sample within the lookback window.

Prometheus has a default lookback delta of around **5 minutes** for standard instant-vector selectors, which is configurable. If a target disappears or Prometheus records a staleness marker, the series may stop appearing in instant query results even though earlier samples remain in TSDB. Never interpret “no data point” as “measured value equals 0”.

## 3. Value: The Observed Measurement

### 3.1. Float Samples

For standard **float samples**, Prometheus stores the value as a 64-bit floating-point number. It may display as an integer (`42`), a decimal (`0.0375`), or a negative number (`-7.2`), depending on the metric. Special values like `NaN`, `+Inf`, and `-Inf` can appear in certain calculations/formats, but they should not be mistaken for ordinary business measurements.

`value` **is not always an instantaneous measurement**. You must understand the metric type:

| Type | Meaning of `value` at a Timestamp | Typical Query Pattern |
| --- | --- | --- |
| **Counter** | Cumulative total since startup or last reset; normally increases or stays constant | `rate()`, `increase()`, `resets()` |
| **Gauge** | Level measured at that point in time; can go up or down | Current value, `avg_over_time()`, `max_over_time()` |
| **Classic histogram** | Multiple float series: bucket counts `*_bucket{le=...}`, `*_count`, `*_sum` | `rate()` on buckets and `histogram_quantile()` |
| **Summary** | Float series such as `*_count`, `*_sum`, and optionally client-side quantiles | Rate on count/sum; do not sum quantiles directly across instances |

Example of a gauge:

```text
queue_depth{service="checkout"} 14
```

At scrape time, there are 14 jobs in the queue. If the next sample is `9`, the queue shrank; this **is not a counter reset**. For a counter like `http_requests_total`, a drop from `135` to `4` usually reflects a process restart where the counter started over, not “negative 131 requests”.

### 3.2. Native Histogram: An Important Exception

Describing “every sample as `(timestamp, float value)`” **holds for common float series, but does not cover all of Prometheus**. A time series instrumented as a **native histogram** can contain histogram samples: the value is a structure representing observation count, sum, bucket layout/counts, and related metadata, rather than a single float. PromQL provides operators and functions supporting histogram samples; not every operation behaves the same as on floats.

Distinguishing the two histogram representations:

- **Classic histogram:** the exporter emits multiple float time series such as `http_request_duration_seconds_bucket{le="0.5"}`, `_sum`, and `_count`. Each bucket series is a sequence of timestamp/float pairs as usual; more labels and buckets mean more series.
- **Native histogram:** a single sample can directly contain the histogram distribution. Adoption depends on client libraries, Prometheus compatibility, enabled features, and the storage/query backend in use; do not assume every exporter supports it.

The key takeaway is that **timestamp identifies when the measurement occurred**, while **value can be either a float or a histogram sample**. When writing rules or building dashboards, you must know which data type is present to choose the right PromQL.

## 4. From Samples to Series: Metric Name and Labels

Prometheus assigns each time series an **identity** consisting of the metric name and the complete label set. Samples sharing the same identity are appended into the history of that same series.

```text
http_requests_total{service="checkout",instance="api-1:8080",code="200"}
  (02:00:00, 120) -> (02:00:15, 126) -> (02:00:30, 135)

http_requests_total{service="checkout",instance="api-1:8080",code="500"}
  (02:00:00,   2) -> (02:00:15,   3) -> (02:00:30,   3)

http_requests_total{service="checkout",instance="api-2:8080",code="200"}
  (02:00:00,  83) -> (02:00:15,  92) -> (02:00:30, 101)
```

Three series share the metric name, but `instance` or `code` differs. Two samples having the **same timestamp** on two **different** series are completely valid. Within the **same series**, sending multiple samples with the same timestamp and conflicting values or out-of-order timestamps may be rejected depending on ingestion rules and configuration. Never adjust timestamps manually to hide data errors.

### 4.1. Labels Increase Series Count, Not the Number of Quantities in a Sample

Suppose a system has a metric with 4 `service` values, 10 `instance` values, and 5 `code` values. The maximum across that label combination is `4 × 10 × 5 = 200` series **for one metric name** (if all combinations coexist). Scraping every 15 seconds generates roughly 4 samples/minute/series; if all 200 series remain active, that is around 800 float samples/minute **before accounting for metadata, churn, compression, and storage overhead**.

Adding a unique `request_id` label per request can turn a stable metric into thousands or millions of series. Prefer labels with bounded value sets such as `environment`, `service`, normalized `route`, and `status_class`; reserve per-request IDs for logs and traces.

### 4.2. Metric Metadata Does Not Replace Timestamp/Value

`# HELP` and `# TYPE` lines in exposition help readers and systems understand metric types, yet the actual sample payload remains the value and timestamp belonging to an identified series. Metric names conventionally include units (`_seconds`, `_bytes`, `_total`), while labels provide breakdown dimensions. A bare value `100` without name/labels/unit is nearly meaningless operationally.

## 5. Reading Samples via Prometheus Exposition and HTTP API

### 5.1. The `/metrics` Endpoint: What the Exporter Exposes

```text
# HELP http_requests_total Total incoming HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",code="200"} 135
http_requests_total{service="checkout",code="500"} 3
queue_depth{service="checkout"} 9
```

This is **data at the endpoint at the time of observation**, not a list of historical samples. Prometheus repeatedly scrapes the endpoint to build a time-series history. To inspect history, query TSDB via PromQL or Grafana.

### 5.2. Instant Query API: One Selected Point per Series

Example run against a local Prometheus instance:

```bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
```

The JSON response may look like this (timestamp and labels are illustrative):

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "prometheus",
          "instance": "localhost:9090"
        },
        "value": [1700000000, "1"]
      }
    ]
  }
}
```

The `value` array here has **two elements**: `[timestamp_seconds, "sample_value"]`. The timestamp is in **Unix seconds**; the float value is returned as a **numeric string** in JSON. Seeing `"1"` as a JSON string does not mean the underlying metric is a text string. `up=1` indicates a successful scrape; `up=0` indicates a failed scrape.

### 5.3. Range Query API: Multiple Points per Series

A range query for the same metric across multiple evaluation timestamps typically returns a `matrix` with a `values` field:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__": "up", "job": "prometheus", "instance": "localhost:9090"},
        "values": [
          [1700000000, "1"],
          [1700000015, "1"],
          [1700000030, "1"]
        ]
      }
    ]
  }
}
```

**Distinction:** a range query evaluates the expression repeatedly at each `step` timestamp; the result contains **output** samples at those evaluation timestamps. They do not necessarily match every raw sample scraped from the exporter. Especially with expressions like `rate()` or an instant selector picking the latest sample, a single graph point can be computed/evaluated from multiple raw samples.

In Grafana, the horizontal axis usually represents timestamp and the vertical axis represents the PromQL expression value. Switching between `UTC`, `Browser time`, or a specific timezone changes **how times are displayed**, not the actual samples in TSDB.

## 6. How Does PromQL Use Timestamps and Values?

### 6.1. Instant Vector and Range Vector

| Expression | Data Examined by PromQL | Question Answered |
| --- | --- | --- |
| `up{job="prometheus"}` | Current selected value for each series | Is the target scraping successfully? |
| `queue_depth{service="checkout"}` | Gauge selected at evaluation time | How many items are currently in the queue? |
| `queue_depth{service="checkout"}[5m]` | Samples of the series within a 5-minute window | How did the queue change over that interval? |
| `avg_over_time(queue_depth[5m])` | Gauge values in the window | What is the average queue depth across samples? |
| `rate(http_requests_total[5m])` | Counter samples over 5 minutes | What is the estimated requests/second rate? |
| `increase(http_requests_total[5m])` | Counter samples over 5 minutes | What is the estimated total counter increase over the window? |
| `timestamp(up)` | Timestamp of the float sample selected by the instant selector | When was the selected sample recorded (Unix seconds)? |

A **range-vector selector** with window `[5m]` retrieves samples within the corresponding duration prior to the evaluation timestamp; PromQL then applies statistical functions, transformations, or rate calculations. Thus, the same latest value can produce different outputs when changing the query window.

### 6.2. Counter: Do Not Take Simple Differences When Resets Occur

Suppose a counter shows:

| UTC Time | `http_requests_total` | Event |
| --- | ---: | --- |
| 02:00:00 | 120 | Normal operation |
| 02:00:15 | 135 | Additional requests |
| 02:00:30 | 4 | Process restarted, counter reset |
| 02:00:45 | 13 | Continuing to receive requests |

Subtracting the first sample from the last `13 - 120 = -107` gives the wrong request count. For counters, use reset-aware functions:

```promql
# Average requests/second over 5 minutes, grouped by service
sum by (service) (rate(http_requests_total[5m]))

# Estimated additional requests over 5 minutes
sum by (service) (increase(http_requests_total[5m]))

# Detect number of counter resets within the window
resets(http_requests_total[15m])
```

`rate()` requires enough samples in the window to produce a meaningful rate; a window too short relative to the scrape interval easily causes gaps on graphs. `rate()`/`increase()` include reset handling and boundary extrapolation, so results do not necessarily equal manual subtraction of the first and last points.

### 6.3. Gauge, Histogram, and Measurement Time

Gauges can naturally rise and fall. Examples:

```promql
avg_over_time(queue_depth{service="checkout"}[10m])
max_over_time(queue_depth{service="checkout"}[10m])
```

For a classic latency histogram, each `*_bucket` is a separate float counter; observe the distribution by computing bucket rates before calling `histogram_quantile()`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

For native histograms, queries rely on histogram samples and their supporting functions, e.g., `histogram_quantile(0.95, sum by (service) (rate(http_request_duration_seconds[5m])))` when the source actually emits native histograms under that metric name. Do not swap the two syntaxes without verifying the ingested series type.

## 7. Missing Samples, Time Skew, and Anomalous Data

A good monitoring system must distinguish **a value of 0** from **no observed value**. Not every failed scrape produces a `0` sample for application metrics.

| Symptom | Appropriate Interpretation | What to Check |
| --- | --- | --- |
| `up{job="app"} == 0` | Prometheus failed to scrape the monitored target | Targets page, DNS, TLS, auth, timeout, logs |
| Application metric missing | Not instrumented, no data yet, target gone, dropped by relabeling, or series became stale | Check exporter `/metrics`, targets, and relabel configs |
| Gaps in Grafana | No matching samples, query choosing wrong time range, or data source error | Test PromQL directly and inspect time range/step |
| Sharp counter drop | Possible restart/reset, or invalid data | `resets()`, restart timestamp, instrumentation source |
| Two different values for same series and timestamp | Possible ingestion rejection due to duplicate timestamp/conflicting value | TSDB/remote write logs and ingestion path |
| Samples arrive too old / out of order | May exceed ingestion bounds or out-of-order settings | Clock sync, exporter timestamps, ingestion rules |
| `NaN`/`Inf` values | Division by zero, special data, or non-finite representation | Check expression, exporter, and business conditions |

### 7.1. Staleness and Latest Sample

When a target is no longer scraped or a metric disappears from scrapes, Prometheus marks the series *stale* under appropriate conditions. Instant queries will not hold stale values forever. If no staleness marker applies, selectors are also bounded by lookback. For a range vector, historical samples inside the window can still be read according to selector semantics, so `rate()` or `avg_over_time()` must be interpreted with respect to the specific time window.

Do not automatically fill all gaps with `0` on dashboards: that can turn data collection failures into a false conclusion of “zero traffic”. If you need to alert when a metric disappears, you can use `absent()`/`absent_over_time()` or count expected targets; account for the effects of service discovery and labels.

### 7.2. Clocks and Client-Provided Timestamps

Clock skew across hosts, exporters attempting to emit past data, or two sources writing identical series can create out-of-order samples. In the traditional scrape model, letting Prometheus assign timestamps is simpler and easier to operate. If client-side timestamps are mandatory (e.g., sources measuring at times different from scrape time), enforce UTC, millisecond units, per-series monotonicity, and verify the actual ingestion behavior of your Prometheus version.

## 8. Practice: Reading Samples and Checking Consistency

Assume you have Prometheus accessible at `http://localhost:9090` configured to scrape itself or an exporter.

1. Open Prometheus **Graph/Explore** and run `up`. Observe series differing by `job` and `instance`; compare `0` and `1` values.
2. Run `timestamp(up)`, comparing the returned Unix seconds timestamp with current time. It reflects the timestamp of the selected sample, not necessarily the moment you clicked Execute.
3. Run `up[5m]` in the appropriate mode to view samples of a range vector; count actual samples instead of assuming there are always 20 samples for a 15-second interval.
4. Create a Grafana panel with `up` and compare two different time ranges. Observe the difference between **sample values** and **query points by step**.
5. If you have an application counter metric, run `rate(http_requests_total[5m])` and `resets(http_requests_total[15m])`. Cross-check with restarts to explain the trend.

Example inspecting series via the HTTP API:

```bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=timestamp(up)'

curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(up[5m])'
```

`count_over_time(up[5m])` counts samples within the window, helping detect missing samples. However, a lower count alone is not enough to conclude a target is down; check scrape schedule, target status, query latency, and exporter output together.

### 8.1. A Quick Sanity Calculation

Suppose a gauge `active_connections` is scraped at `02:00:00` as `20`, `02:00:15` as `26`, and `02:00:30` as `14`. The arithmetic mean of the three samples is `(20 + 26 + 14) / 3 = 20`. The minimum is `14`, and the maximum is `26`. `avg_over_time(active_connections[...])` averages over **samples**, without automatically interpolating or weighting by the duration each sample represents. If spacing between samples is uneven, keep this in mind when interpreting results.

For the counter in Section 1, the estimated rate from start to end could be computed because both the **value** delta and the **time** delta were known. Knowing only the values `120, 126, 135` without timestamps makes it impossible to determine requests/second accurately.

## 9. Connection to Storage, Performance, and Alerting

Every continuously collected series generates samples over time. High series counts and fast scrape intervals increase ingestion load, TSDB cost, read/write resources, and query cost. Increasing `scrape_interval` from 15s to 60s can significantly reduce sample volume over time, but lowers observability resolution and can miss short spikes; this is a trade-off.

**Recording rules** produce new series from PromQL expressions at evaluation intervals, with timestamps matching each rule evaluation. **Alerting rules** evaluate conditions at each evaluation timestamp against thresholds and `for` durations; alerts are only meaningful when input samples, query windows, and lookback align properly. **Grafana** renders query results along a time axis; **Alertmanager** handles routing and delivery of alerts sent by Prometheus, not TSDB sample management.

A practical checklist before putting a metric into a dashboard or alert:

- Are the metric name and unit clear? Is the value a counter, gauge, classic histogram, or native histogram?
- Are labels stable, useful, and cardinality-controlled?
- Is the scrape frequency sufficient for the `rate()`/`avg_over_time()` window used?
- Are timestamps assigned at scrape time or supplied by the exporter? Are clocks and units consistent?
- When data is missing, should the system show `No data`, hold the previous value, or truly treat it as `0`? Is that decision clearly documented?
- How will the rule behave if the target disappears from discovery or the counter resets?

## 10. Self-Check Questions

1. For `api_requests_total{instance="a"}` with samples `(t1, 10)` and `(t2, 20)`, what must you know about `t1` and `t2` to calculate requests/second? If the counter reset between the two points, would direct division still be accurate?
2. Are two series with the same metric name and same timestamp, but different `instance` labels, considered duplicates? Why or why not?
3. When receiving JSON `"value": [1700000000, "1"]`, which element is the timestamp and which is the value? What unit is the timestamp in?
4. One exporter outputs `queue_depth 0`, while another stops outputting `queue_depth`. Why do these two situations differ when writing alerts?
5. Why does a point on a `rate(http_requests_total[5m])` graph not necessarily correspond to a single raw sample?
6. How does the difference between float samples of classic histogram buckets and native histogram samples affect PromQL selection?

**Key takeaway:** a sample pairs a **timestamp** with an **observed value** inside a series identified by metric name and labels. Mastering this model helps explain scraped data, write accurate PromQL calculations, pick query windows, detect dropped samples, design alerts, and manage Prometheus storage/cardinality costs.
