# NaN, Positive Infinity, and Negative Infinity Values in Data or Query Results

## Lesson Objectives

Prometheus stores and processes float samples. Beyond finite numbers like `0`, `12.5`, or `-3`, incoming data and PromQL expressions can produce three special values: **NaN** (Not a Number), **+Inf** (positive infinity), and **-Inf** (negative infinity).

These values are valid in certain situations under floating-point standards and exposition formats. However, they can alter calculation outputs, cause queries to filter out series, skew percentiles, or prevent alerts from firing as expected. You must distinguish them from **missing samples** and Prometheus **stale markers**.

After this lesson, you will be able to:

- Explain the meaning and causes of NaN, +Inf, and -Inf.
- Distinguish a NaN sample from missing data and internal stale markers.
- Predict how PromQL handles special values in arithmetic, comparisons, aggregations, and histogram quantiles.
- Write queries to detect anomalous values and avoid undefined divisions.
- Design instrumentation, dashboards, and alerts so invalid data is not mistaken for a healthy system.

## 1. What Are the Three Special Values?

In IEEE 754 floating-point numbers, these three value categories carry distinct meanings:

| Value | Meaning | Examples That Produce It | Interpretation in Metrics |
|---|---|---|---|
| **NaN** | Result is not a finite number that can be ordered normally | `0 / 0`, `+Inf - +Inf`, logarithm of a negative number | Undefined calculation or invalid input; not synonymous with missing data |
| **+Inf** | Positive infinity, greater than every finite number | Positive number divided by 0 per IEEE 754; positive overflow | Result exceeds representable limits or operation has zero denominator |
| **-Inf** | Negative infinity, less than every finite number | Negative number divided by 0; logarithm of 0 | Result diverges to negative infinity or negative overflow |

NaN is neither a large nor a small number. It has a key property: **NaN is not equal to itself**. Therefore, `NaN == NaN` is false, whereas `NaN != NaN` is true under IEEE 754 rules. Ordering comparisons such as `NaN > 0` and `NaN < 0` are both false.

`+Inf` and `-Inf` remain ordered: `+Inf > 1000000` is true, and `-Inf < -1000000` is true. Even so, some operations involving infinity still yield NaN, such as `+Inf - +Inf` or `0 * +Inf`.

**NaN is a sample value, not a metric type.** A gauge can hold a NaN sample; a PromQL expression can produce NaN even when all input samples are finite. Counters are also stored as floats, but putting NaN or infinity into a counter usually indicates broken instrumentation because a counter must represent a finite, non-negative, monotonic count.

## 2. Where Do Special Values Come From?

### 2.1. Data Emitted by Exporters or Applications

Prometheus Text Format accepts samples with `NaN`, `+Inf`, and `-Inf`. Example:

~~~text
# HELP sensor_reading_value Current sensor reading.
# TYPE sensor_reading_value gauge
sensor_reading_value{sensor="north"} 23.7
sensor_reading_value{sensor="south"} NaN
sensor_reading_value{sensor="east"} +Inf
sensor_reading_value{sensor="west"} -Inf
~~~

Prometheus can ingest these values as float samples. Just because the format accepts a value does not make it a good way to signal errors or missing data. OpenMetrics explicitly states that NaN should not be used as a signal for missing or bad data.

If a sensor cannot measure, the exporter should represent the absence of a measurement per the chosen metric contract, while exposing a separate data-quality signal. Avoid arbitrarily emitting NaN for every error condition because PromQL users may misinterpret it as an arithmetic result.

### 2.2. Division by Zero or Undefined Operations

Basic examples:

| Expression | Result | Explanation |
|---|---:|---|
| `5 / 0` | `+Inf` | Positive number divided by 0 |
| `-5 / 0` | `-Inf` | Negative number divided by 0 |
| `0 / 0` | `NaN` | Undefined quotient |
| `+Inf - +Inf` | `NaN` | Difference of two infinities with the same sign |
| `0 * +Inf` | `NaN` | Indeterminate product |
| `1 / +Inf` | `0` | Reciprocal of positive infinity |

In monitoring systems, a common cause is a ratio whose denominator is 0. For instance, during a 5-minute interval with zero requests, both error requests and total requests are 0. The ratio `0 / 0` is not 0%; it is NaN because there are no samples from which to compute a ratio.

Another cause is out-of-domain inputs. For example, `ln(0)` evaluates to `-Inf` and `ln(x)` with `x < 0` evaluates to `NaN`.

### 2.3. Query or Statistical Functions

Certain PromQL functions can return special values in edge cases:

- `histogram_quantile()` returns NaN when a histogram has no observations; for classic histograms, insufficient buckets or a missing `+Inf` bucket can also yield NaN.
- `histogram_quantile(φ, ...)` returns `-Inf` when `φ < 0`, `+Inf` when `φ > 1`, and NaN when `φ` is NaN.
- `deriv()` and `predict_linear()` can return NaN if the input series contains `+Inf` or `-Inf`, since linear regression cannot derive a meaningful slope/offset from infinite values.
- `ln()` returns `-Inf` for 0, NaN for negative numbers, and preserves `+Inf` when given `+Inf`.

Hence, seeing NaN in query results does not automatically prove the exporter sent NaN. Examine both the PromQL formula and the input data.

## 3. Do Not Confuse a NaN Sample with Missing Data or Stale Markers

Three states can look similar on dashboards yet carry distinct semantics:

| State | Meaning | Sample Present at Query Time? | Signal to Check |
|---|---|---|---|
| **Sample with value NaN** | Series exists and its sample has value NaN | Yes | Value sent by exporter or produced by PromQL calculation |
| **No sample / series does not exist** | Metric has not been emitted, no matching data, or series disappeared | No matching sample | `absent()`, `absent_over_time()`, metric contract |
| **Scrape failure** | Prometheus could not fetch data from target | Application metrics may lack new samples; `up` is 0 for discovered targets | `up`, scrape duration, scrape error |
| **Stale marker** | Internal marker indicating a series is no longer present in the corresponding scrape or target | Marker is not returned directly as a sample in regular query results | Service discovery, target health, and scrape history |

### 3.1. Prometheus Stale Markers Are Not Ordinary NaN

Prometheus uses a **dedicated special NaN bit pattern** to mark staleness in TSDB. This is a NaN value reserved strictly for internal use. It differs from ordinary NaN emitted by applications or produced by arithmetic. TSDB processes stale markers before returning data to queries; these markers are not returned directly as regular NaN samples.

Therefore:

- A `NaN` sample emitted by an exporter remains a sample whose value is NaN.
- A stale marker represents series lifecycle, not a failed calculation.
- PromQL has no dedicated `isNaN()` function; you can use `metric != metric` to detect NaN samples, though this does not replace stale handling.
- A metric having no samples is not equivalent to a NaN sample.

### 3.2. How to Tell Them Apart During Investigation

Suppose a dashboard for `temperature_celsius` shows a gap:

1. Run the raw query `temperature_celsius` at the same timestamp. If the series still appears with value NaN, the data actually contains a NaN sample.
2. Run `up{job="sensor-exporter"}`. A value of 0 indicates target scrape failure; 1 only confirms scraping succeeded.
3. Run `absent_over_time(temperature_celsius[5m])` to check for zero samples over the time range. This function will not report missing data if a NaN sample exists within the window.
4. Check target discovery, exporter logs, and config changes if the series disappeared.

A successful scrape does not guarantee every application metric has a sample. Likewise, a missing metric does not prove a sensor returned NaN. Inspect scrape status and the metric contract separately.

## 4. How Does PromQL Handle NaN and Infinity?

### 4.1. IEEE 754 Arithmetic Operations

PromQL arithmetic on scalars and float samples follows IEEE 754 rules. Special values propagate through expressions:

~~~promql
# If both sums equal 0, the expression evaluates to NaN.
sum(rate(request_errors_total[5m]))
/
sum(rate(requests_total[5m]))

# Logarithm of a gauge value.
ln(sensor_reading_value)
~~~

If an intermediate expression yields NaN, subsequent arithmetic typically continues yielding NaN under floating-point rules. For instance, adding a finite number to NaN still gives NaN. When feeding results into dashboards or alert rules, understand the value's origin rather than blindly forcing it to 0.

### 4.2. Comparison Operators Can Filter NaN Out of Vectors

PromQL comparison operators default to **filtering**: only elements satisfying the condition are retained. For NaN:

- `metric > 0` drops NaN samples because ordering comparisons with NaN are false.
- `metric == metric` drops NaN samples because NaN does not equal itself.
- `metric != metric` keeps NaN samples because NaN differs from itself.
- With the `bool` modifier, elements are retained and output values become 0 or 1 instead of being filtered out.

Examples:

~~~promql
# NaN samples will not appear in the output.
sensor_reading_value > 0

# Returns 1 for NaN samples, 0 for non-NaN samples.
sensor_reading_value != bool sensor_reading_value

# Filters only NaN samples; useful for queries and alerts.
sensor_reading_value != sensor_reading_value
~~~

The second query is convenient for viewing per-series status. The third uses filtering comparison so it retains only series with NaN. If the metric does not exist, neither query generates series for it; a separate query is needed to detect missing data.

Never look solely at a threshold query like `sensor_reading_value > 80` and conclude the system is healthy just because no alert fired. NaN samples get filtered out of the vector and produce no alert instance for that condition. Maintain separate alerts for data quality and missing series.

### 4.3. Detecting +Inf and -Inf

You can construct scalar infinities via division by 0 and compare against samples:

~~~promql
# Keep only +Inf samples.
sensor_reading_value == (1 / 0)

# Keep only -Inf samples.
sensor_reading_value == (-1 / 0)

# bool form to display 1/0 per series.
sensor_reading_value == bool (1 / 0)
~~~

Apply dedicated queries to metrics with known finite domains. Do not apply one blanket alert across all metrics: for certain mathematical models or computations, infinity can be an intentional output. In standard operational metrics like temperature, request counts, queue depth, or latency, infinities generally warrant investigation.

### 4.4. Aggregations Also Follow Specific Rules

Not all aggregations handle NaN identically:

| Function / Operator | Notable Behavior |
|---|---|
| `sum()`, `avg()` | Floating-point addition/averaging; NaN in input can make the result NaN |
| `min()`, `max()` | NaN is only chosen as min/max if all aggregated values are NaN |
| `quantile(φ, v)` | NaN is treated as the smallest value in the input dataset |
| `count()` | Counts vector elements without checking whether samples are finite |

For example, `count(sensor_reading_value)` still counts a series holding a NaN sample because that series is an element in the vector. Thus, series count is neither the finite sample count nor the count of healthy sensors.

`quantile(0.95, ...)` can be skewed by NaN because PromQL treats NaN as the smallest value. For meaningful percentiles, filter out or fix NaN sources per business rules before computing quantiles.

### 4.5. Histogram Quantiles and Boundary Values

In classic histograms, the highest bucket must carry `le="+Inf"`. This is a **bucket upper bound stored in a label**, not an infinite sample count. The bucket's sample value remains a finite cumulative observation count.

Example:

~~~text
http_request_duration_seconds_bucket{le="0.5"} 920
http_request_duration_seconds_bucket{le="1"} 980
http_request_duration_seconds_bucket{le="+Inf"} 1000
http_request_duration_seconds_count 1000
~~~

Here, `"+Inf"` is the label string representing an unbounded upper bucket. The sample value `1000` is a finite count.

For `histogram_quantile()`:

- A histogram with zero observations returns NaN.
- A classic histogram with fewer than two buckets or missing the `+Inf` top bucket returns NaN.
- Quantile parameter `φ < 0` returns `-Inf`; `φ > 1` returns `+Inf`; `φ` equal to NaN returns NaN.
- Native histograms containing NaN observations require care. With standard exponential schemas, PromQL may treat NaN observations as `+Inf` in certain quantile calculations and emit an info annotation; if the quantile falls above all populated buckets, the result can be NaN. This can skew percentiles and calls for cleaning input data.

Never record NaN as a latency or size observation if it is not a valid measurement. A NaN observation does not represent an actual processing duration.

## 5. Writing Safe Queries and Preserving Data Semantics

### 5.1. Do Not Divide When the Denominator Is Non-Positive

Suppose you need a 5-minute request error ratio. When there are zero requests, the ratio is undefined. You can return the ratio only when the denominator is positive:

~~~promql
(
  sum(rate(request_errors_total[5m]))
  /
  sum(rate(requests_total[5m]))
)
and
(
  sum(rate(requests_total[5m])) > 0
)
~~~

Both aggregations return vectors with an empty label set, so the `and` operator preserves the ratio when the denominator condition holds. With zero traffic, the result returns no series. This differs semantically from forcing the ratio to 0.

If a dashboard needs to show 0 during zero traffic, do so only when product requirements explicitly define “no requests” as 0. Keep a separate panel or alert to detect no data. Never use 0 to mask failed scrapes or disappeared metrics.

### 5.2. Use Separate Data-Quality Signals

Instead of putting NaN into a business metric to signal errors, an exporter can expose independent metrics:

~~~text
# HELP sensor_reading_value Current finite sensor reading.
# TYPE sensor_reading_value gauge
sensor_reading_value{sensor="north"} 23.7

# HELP sensor_reading_valid Whether the latest reading is valid (1) or invalid (0).
# TYPE sensor_reading_valid gauge
sensor_reading_valid{sensor="north"} 1
sensor_reading_valid{sensor="south"} 0

# HELP sensor_reading_errors_total Invalid readings observed by the exporter.
# TYPE sensor_reading_errors_total counter
sensor_reading_errors_total{sensor="south",reason="out_of_range"} 3
~~~

`sensor_reading_valid` takes only finite 0/1 values. The error counter tracks errors by a bounded set of reasons; do not attach dynamic error messages or per-event IDs to labels. When no measurement exists, the exporter must define clearly whether it holds the old value with stale/invalid status, omits the sample, or emits a data-age gauge. Behavior must be consistent and documented in HELP/documentation.

You can alert when a sensor is invalid:

~~~promql
sensor_reading_valid == 0
~~~

And detect missing updates:

~~~promql
absent_over_time(sensor_reading_valid[5m])
~~~

These two queries serve different scenarios: a series present and reporting invalid, versus a series with no samples in the time range.

### 5.3. Do Not Blindly Clamp Infinite Values into Finite Numbers

Functions like `clamp_max()` or `clamp_min()` can bound values. However, clamping should only be used when bounds make sense in the data domain. For instance, clamping CPU percentage within [0, 100] may be reasonable if the metric definition allows it; forcing all infinite values to 100 can hide division or exporter bugs.

Before clamping, verify:

- Is an infinite value valid by definition or a data bug?
- If values are clamped, can the dashboard still distinguish “hit the cap” from “arithmetic error occurred”?
- Is there a separate metric counting errors or flagging invalid status?
- Should alerts detect raw values before clamping?

Preserving the raw metric or a dedicated data-quality signal enables root-cause investigation later.

## 6. Alerting and Dashboards

### 6.1. Create Dedicated Alerts for NaN and Infinity

Example rule detecting NaN:

~~~yaml
groups:
  - name: metric-data-quality
    rules:
      - alert: SensorReadingIsNaN
        expr: sensor_reading_value != sensor_reading_value
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is NaN"
          description: "Metric has NaN samples; check the exporter and input calculations."

      - alert: SensorReadingIsPositiveInfinity
        expr: sensor_reading_value == (1 / 0)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is +Inf"
          description: "Metric has positive infinity samples."

      - alert: SensorReadingIsNegativeInfinity
        expr: sensor_reading_value == (-1 / 0)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Sensor reading is -Inf"
          description: "Metric has negative infinity samples."
~~~

Comparisons omit `bool` so only anomalous series are kept. In an alerting rule, every element remaining in the output vector becomes an alert instance; therefore, do not use `metric != bool metric` directly as an alert without further filtering, because it also returns sample 0 for normal values.

These rules suit metrics whose valid domain is finite numbers. If a metric is defined to validly contain infinity, do not alert on it unconditionally.

### 6.2. Monitor All Three Layers: Scrape, Presence, and Value

A well-designed operational dashboard should have dedicated panels for:

1. **Scrape health:** `up`, scrape duration, discovered targets, and scrape errors.
2. **Metric presence:** `absent()` or `absent_over_time()` for critical metrics.
3. **Value quality:** queries detecting NaN and ±Inf, or validity metrics exported by the exporter.
4. **Business/system signals:** actual finite values, ratios, latency, or queue depth after quality checks.

An empty panel does not point to a single root cause. It may stem from a nonexistent series, stale samples, a filtering query, NaN rendered as gaps by the visualization, or a data source error. In Grafana, open Query Inspector or run the query directly in Prometheus Expression Browser to separate query output from panel rendering.

### 6.3. Do Not Treat No Data as Zero

In Grafana, rendering no data, null, or replacement values depends on panel and data source settings. Before configuring replacement with 0, clarify the semantics:

- **Zero:** data exists and the measured value is genuinely 0.
- **No data:** no sample exists to answer the question at that time.
- **NaN:** a sample exists but its floating-point value is undefined.
- **Infinity:** a sample exists but its value is non-finite.

Collapsing these states into 0 can make a dashboard report “zero errors” while telemetry is actually lost or calculations are broken.

## 7. Instrumentation Design Principles

- **Keep counters finite and monotonic.** Counters represent event counts, not undefined computation results.
- **Only emit special values on gauges with explicit semantics.** If NaN/Inf are not valid measurements, expose a separate validity gauge or error counter.
- **Check denominators and input domains.** For ratios, define behavior when the denominator is 0; for logarithms, square roots, and other math functions, validate domains.
- **Use clear units and HELP strings.** Readers must know whether values are temperature, seconds, bytes, percent, or ratios. A finite value with the wrong unit can be just as dangerous as NaN.
- **Keep label cardinality low.** Categorize causes with a bounded label set like `reason="timeout"` or `reason="out_of_range"`; never put error messages, request IDs, or payloads into labels.
- **Do not assume all backends display special values identically.** Prometheus API, remote storage, Grafana, and data processing libraries can represent special values differently; test end-to-end.
- **Check data quality before aggregating.** When a series group contains NaN or Inf, pinpoint the source and handle it per the data contract before computing averages, quantiles, or recording rules.

## 8. Practical Scenarios

### Scenario A — Error Ratio Vanishes from Dashboard During Zero Traffic

A dashboard uses:

~~~promql
sum(rate(api_errors_total[5m]))
/
sum(rate(api_requests_total[5m]))
~~~

During an interval with no requests, if both counters are still emitted and both rates are 0, the ratio becomes NaN. If the series were never emitted, the expression may return an empty vector instead of NaN. A panel may show a gap; an alert on `error_ratio > 0.05` produces no alert instances because comparisons against NaN are false.

**Resolution:** add a positive-denominator guard as in Section 5.1, display no data intentionally, and monitor scrape health separately. Do not turn NaN into 0 if the goal is distinguishing “no requests” from “0% error rate”.

### Scenario B — Sensor Sends NaN Upon Disconnection

The exporter still scrapes successfully and returns:

~~~text
sensor_reading_value{sensor="north"} NaN
~~~

`up` remains 1 because the endpoint responds normally. `absent(sensor_reading_value)` also fails to detect anything missing because the series still exists.

**Resolution:** update the exporter contract to expose a separate validity status, e.g., `sensor_reading_valid`, and increment `sensor_reading_errors_total`. Use `sensor_reading_value != sensor_reading_value` to detect NaN samples during transition.

### Scenario C — p95 Latency Becomes NaN

A new target group is deployed with no requests yet. The histogram has zero observations in the query window; `histogram_quantile()` returns NaN.

**Resolution:** inspect histogram count/rate at the same timestamp, distinguish new zero-traffic targets from scrape failures, and display p95 only when enough observations exist per dashboard requirements. Do not treat NaN as 0-second latency.

### Scenario D — Using Infinity to Signal Division Errors

An exporter computes `current_connections / max_connections`. When `max_connections` is 0, the result becomes NaN or ±Inf depending on the numerator and arithmetic rules. The dashboard only plots ratios exceeding a threshold.

**Resolution:** check the denominator in the application or in PromQL; expose a separate configuration/validity status metric; alert on invalid denominators. Clamp the ratio only when bounds are meaningful and source error detection remains intact.

## 9. Pre-Production Checklist

- [ ] Identified which metrics can produce NaN, +Inf, and -Inf and which calculations generate them.
- [ ] Distinguished ordinary NaN samples from internal stale markers, absent series, and scrape failures.
- [ ] Counters hold only valid, finite, non-negative counts.
- [ ] Zero denominators and out-of-domain inputs have explicit handling rules.
- [ ] Dashboards do not automatically replace all no-data or NaN values with 0 if doing so distorts meaning.
- [ ] Queries exist to detect NaN and ±Inf on metrics expected to be finite.
- [ ] Separate alerts exist for scrape failure, absent metrics, and invalid values.
- [ ] Histograms/summaries do not ingest unintended NaN observations; quantiles are checked alongside counts.
- [ ] Aggregations and recording rules are evaluated against inputs containing special values.
- [ ] Verified how special values flow through Prometheus, remote storage, and Grafana in a real environment.

**Operational standard:** NaN and infinity are valid floating-point values that can legitimately appear in data or PromQL outputs. Preserve their semantics during investigation, detect them with targeted queries, and fix root causes where the data is produced. When expressing “no measurement” or “invalid measurement”, use explicit presence/validity signals instead of encoding everything as NaN.

## References

- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Native Histograms: staleness markers and special values](https://prometheus.io/docs/specs/native_histograms/)
- [OpenMetrics — Specification](https://github.com/prometheus/OpenMetrics/blob/main/specification/OpenMetrics.md)
