# Distinguishing Raw Observation Data from Bucketed Histogram Data

## 1. Why Does Distinguishing These Two Data Types Matter?

In the **Distributions and Status** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to design dashboards, query, and visualize **metrics** from Prometheus, **logs** from Loki, **traces** from Tempo, or compatible sources. To analyze latency incidents, engineers often ask: “How many requests were slower than 300 ms?”, “Is p95 latency rising?”, “Did the distribution tail change after deployment?”. These questions can be answered from **individual observations** or from **bucketed histograms**, but the information retained and limitations of the two storage models differ.

For example, a request taking **450 ms** is one latency observation. If the system only stores a counter `le="1"` indicating how many requests completed in **at most one second**, we know this request contributed one unit to buckets with matching upper bounds, yet we **cannot recover the exact 450 ms value** from the counters. A polished chart cannot bring back lost information.

**Learning objectives:**

1. Explain the differences among **raw observations**, **binned histograms (disjoint intervals)**, and **cumulative buckets**.
2. Read the Prometheus classic histogram metric family accurately: `_bucket`, `_count`, and `_sum`; distinguish them from **native histograms** and **summaries**.
3. Compute the share of requests below/above a threshold, observation rate, mean, and estimated percentiles without double-counting.
4. Understand the error of `histogram_quantile()` and why exact event ordering, individual values, or exact arbitrary percentiles cannot be recovered from buckets.
5. Choose the right Grafana visualization — Histogram, Heatmap, Time series, Table, Logs, or Traces — based on **input data shape** and purpose.
6. Cross-check bucketed metrics with logs/traces, knowing when original requests can be traced back and when they cannot.
7. Design verification steps and troubleshoot No data, unit mistakes, wrong buckets, and invalid aggregations.

**Key message:** a histogram is a **distribution summary**, not a list of requests. To use histograms safely, always verify **measurement unit, bucket bounds, counting rules, time interval, and population**.

## 2. What Is a Raw Observation?

A **raw observation** is an individual value or event measured/recorded by the system. For example, the checkout application tracks the duration of every request:

| Event ID | Time (UTC) | Service | Duration (seconds) | Outcome |
| --- | --- | --- | ---: | --- |
| R01 | 10:00:01.100 | checkout | 0.04 | OK |
| R02 | 10:00:02.220 | checkout | 0.07 | OK |
| R03 | 10:00:04.110 | checkout | 0.09 | OK |
| R04 | 10:00:05.900 | checkout | 0.15 | OK |
| R05 | 10:00:07.100 | checkout | 0.19 | OK |
| R06 | 10:00:08.700 | checkout | 0.24 | OK |
| R07 | 10:00:10.100 | checkout | 0.29 | OK |
| R08 | 10:00:12.230 | checkout | 0.45 | OK |
| R09 | 10:00:14.300 | checkout | 0.81 | ERROR |
| R10 | 10:00:15.500 | checkout | 1.40 | ERROR |

This is an **illustrative table**, not preloaded data in a specific Grafana/Prometheus instance. Each row holds a latency value, timestamp, and event ID. With rows like this, we can:

- Find the exact slowest request: R10 = `1.40 s`.
- Link R09 and R10 to logs/traces if IDs match and the source collected them.
- Calculate request count, mean, percentiles under a chosen definition, extrema, and threshold exceedance ratio.
- Slice the population by HTTP outcome, service, endpoint, or other retained fields.
- Observe **event ordering**; identify when slow requests happened.

### 2.1. Raw Observations Do Not Mean “Every Telemetry Signal Keeps Every Request”

A Loki log entry or Tempo trace/span can hold data for a single request, yet it may be sampled, missing fields, or timestamped differently from when the metric was measured. Conversely, a Prometheus **sample** `http_request_duration_seconds_bucket{le="0.3"} = 1870` is **not** 1,870 raw observations: it is **one sample at one scrape timestamp** carrying a counter value aggregated over many prior observations.

| Record type | Example | Data granularity |
| --- | --- | --- |
| Application event / raw SQL row | Request R08 took 0.45 s | One request/event |
| Log entry | “R08 finished after 450 ms” | One log line; not guaranteed one line per request |
| Trace span | Span R08 has start/end and duration | One span; a request may consist of many spans |
| Prometheus gauge sample | `queue_depth = 12` at 10:00:15 | One value sampled at a point in time |
| Prometheus classic histogram sample | `..._bucket{le="1"} = 1900` | One cumulative counter at one scrape timestamp |
| Histogram bin count | `(0.3, 1] = 2` | Count of observations belonging to a value interval |

### 2.2. One Raw Dataset Has Multiple Representations

~~~mermaid
flowchart TD
    A[10 individual duration observations] --> B[Keep raw table: individual values + timestamp + ID]
    A --> C[Group into non-overlapping intervals]
    C --> D[Binned histogram: count in each interval]
    A --> E[Count cumulatively by each upper bound]
    E --> F[Prometheus classic histogram buckets]
    D --> G[Histogram bar chart]
    F --> H[PromQL rate/increase + histogram_quantile]
    F --> I[Heatmap over time when data/converter fits]
~~~

Arrows show the **aggregation process from raw**. The reverse direction from buckets back to individual requests is generally **impossible**, because many different raw datasets yield the exact same bucket counters.

## 3. Histogram: Value Intervals and Occurrence Counts

A histogram divides the value domain into **bins/buckets**, then counts how many observations fall into each interval. If latency is in **seconds**, pick upper bounds:

~~~text
0.1 s    0.3 s    1.0 s    +Inf
~~~

Two presentation styles must be carefully distinguished:

- **Non-cumulative (disjoint):** each observation belongs to **exactly one** interval, such as `(0.1, 0.3]`. Interval counts sum to the total observation count if the intervals cover the full domain without filtering.
- **Cumulative:** a bucket with bound `le="0.3"` counts **all** observations with `duration ≤ 0.3`, including those already counted in `le="0.1"`. One observation can appear in **multiple cumulative counters**.

### 3.1. Binned Histogram of Ten Observations

From table R01–R10 above:

| Duration interval (seconds) | Requests in interval | Count (disjoint) |
| --- | --- | ---: |
| `(-Inf, 0.1]` | R01, R02, R03 | 3 |
| `(0.1, 0.3]` | R04, R05, R06, R07 | 4 |
| `(0.3, 1.0]` | R08, R09 | 2 |
| `(1.0, +Inf)` | R10 | 1 |
| **Total** | R01–R10 | **10** |

The intervals form a binned model with defined bounds; all sample values are positive, so using `-Inf` as the lower bound in the table is simply a way to describe the lowest region. You can start at `0` when measuring duration because duration is non-negative.

The non-cumulative histogram looks like this:

~~~text
Requests
4 |              ████
3 |  ████        ████
2 |  ████        ████        ████
1 |  ████        ████        ████        ████
  +-------------------------------------------
     ≤0.1       (0.1,0.3]  (0.3,1.0]    >1.0
                 Duration seconds
~~~

Here **each bar's height is the observation count in that interval**, not the latency value of a request; no bar states that a request had a duration equal to the bucket edge itself.

### 3.2. Cumulative Buckets for the Exact Same Data

| Upper bound `le` | Requests with duration ≤ bound | Cumulative counter |
| --- | --- | ---: |
| `0.1` | R01–R03 | 3 |
| `0.3` | R01–R07 | 7 |
| `1.0` | R01–R09 | 9 |
| `+Inf` | R01–R10 | 10 |

In Prometheus classic histograms, label `le` stands for **less than or equal**: the upper bound **includes** values equal to the bound. The `le="+Inf"` bucket holds every observation recorded into the histogram (for valid duration samples) and therefore in principle equals the corresponding `_count` counter.

Disjoint interval counts are derived from the **difference between two cumulative counters for the same population and timestamp**:

~~~text
≤0.1 s          = bucket(0.1)                  = 3
(0.1,0.3]       = bucket(0.3) - bucket(0.1)     = 7 - 3 = 4
(0.3,1.0]       = bucket(1.0) - bucket(0.3)     = 9 - 7 = 2
>1.0 s          = bucket(+Inf) - bucket(1.0)    = 10 - 9 = 1
Total                                           = 10
~~~

**Do not directly sum** `3 + 7 + 9 + 10 = 29` and say there were 29 requests. That is **double-counting** because classic buckets are cumulative.

### 3.3. Units and Bucket Boundary Meaning

A metric commonly named `http_request_duration_seconds` indicates the duration unit is **seconds**, so `le="0.3"` means **300 ms**. If the metric measures milliseconds, the same `le="0.3"` would mean **0.3 ms**. Metric names and instrumentation descriptions must be verified; do not guess units from chart appearance.

When designing bucket boundaries, consider:

- SLO thresholds such as 100 ms, 300 ms, 1 s.
- Typical distribution range and real tail latency.
- Required precision around p95/p99.
- Cardinality cost: every label combination adds **one series per `le` bound** in a classic histogram.
- Multi-instance aggregation: compatible bucket boundary sets are required to aggregate and compute percentiles.

## 4. Lost Data and Error That Grafana Cannot Fix

When keeping only buckets `3, 7, 9, 10`, we **no longer know** individual values inside each interval. For instance, `0.31` and `0.99` both fall inside `(0.3,1.0]`; changing those two values without crossing boundaries leaves bucket counts identical.

| Question | Raw observations | Buckets only |
| --- | --- | --- |
| How long exactly did request R08 take? | Known: 0.45 s | Unknown; only counted intervals are known |
| How many requests ≤ 0.3 s? | Counted exactly on raw | Known accurately if `le=0.3` exists and data is complete |
| How many requests in (0.3,1.0]? | Counted from raw | Subtract: 9 − 7 = 2 |
| What is the true maximum value? | Known: 1.40 s | Only known that 1 request > 1.0 s |
| Order of slow requests? | Known if timestamps/IDs exist | Cannot be reconstructed |
| Exact raw p80/p95? | Computed per chosen percentile definition | Usually estimated only and depends on bucket bounds |
| Breakdown by an omitted field | Possible if raw kept the field | Impossible if field is not in aggregation labels/dimensions |
| Linking a specific request to trace ID | Possible if raw kept ID | Cannot be inferred from histogram buckets |

### 4.1. Illustrating Percentile Estimation Error

In the 10 sorted durations from section 2:

~~~text
0.04, 0.07, 0.09, 0.15, 0.19, 0.24, 0.29, 0.45, 0.81, 1.40 (seconds)
~~~

By the **nearest-rank** rule for p80 with 10 observations, position `ceil(0.80 × 10) = 8` is **0.45 s**. A histogram only knows:

~~~text
≤0.1 : 3
≤0.3 : 7
≤1.0 : 9
+Inf : 10
~~~

To estimate p80, linear interpolation **assumes a uniform distribution inside bucket** `(0.3,1.0]`:

\[
0.3 + \frac{8-7}{9-7}(1.0-0.3) = 0.65\ \text{s}
\]

Thus raw nearest-rank p80 = **0.45 s**, while the bucket estimate = **0.65 s**. The two numbers differ because the histogram does not know the true positions of R08 and R09 inside the bucket. Furthermore, systems using a **different raw percentile definition than nearest-rank** can also yield different results; do not use this example to claim every “raw” percentile method returns 0.45 s.

**Prometheus `histogram_quantile()`** estimates from buckets representing **observations in a window** (typically using `rate()` on counters first), rather than fetching original requests. The interpolation model above explains the source of error; it does not replace PromQL time-window queries.

### 4.2. p95/p99 Are Sensitive to Distribution Tails

If p99 latency must be controlled within 300 ms while buckets only have boundaries at 0.1, 1, and 10 seconds, the interval containing 300 ms is too wide to estimate p99 accurately. Showing more decimal places in Stat or switching Heatmap to Histogram cannot rescue it.

To improve accuracy, **redesign the instrumentation/bucket layout**, use native histograms with suitable resolution, or retain raw/sampled traces for drilldown. Changing layout affects when new series appear, before/after comparability, and storage cost; do not assume historical aggregated data can be retroactively converted.

## 5. Prometheus Classic Histogram: _bucket, _count, _sum

A **classic histogram** is exported as related time series sharing a base name. For example, base metric `http_request_duration_seconds`:

~~~text
# Illustrative snapshot having observed 10 requests; not raw request events.
http_request_duration_seconds_bucket{service="checkout",le="0.1"}   3
http_request_duration_seconds_bucket{service="checkout",le="0.3"}   7
http_request_duration_seconds_bucket{service="checkout",le="1.0"}   9
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 10
http_request_duration_seconds_count{service="checkout"}           10
http_request_duration_seconds_sum{service="checkout"}            3.73
~~~

The illustrative raw table sums to `3.73 s`, so the mean computed from sum/count is `0.373 s`. This is the **exact value for the ten simulated observations**. In practice, these metrics are usually **cumulative counters over the process lifetime**, incrementing on each new observation; they do not automatically reset for each time range selected on a dashboard.

### 5.1. Meaning of Each Metric

| Series | Representative value | What not to misinterpret |
| --- | --- | --- |
| `_bucket{le="0.3"}` | Cumulative observations with value ≤ 0.3 seconds | Not exclusive requests in 0.1–0.3 seconds |
| `_bucket{le="+Inf"}` | Cumulative observations across all bounds | Not a finite-length bucket |
| `_count` | Total cumulative observations | Contains no per-request timestamp/ID |
| `_sum` | Sum of observed duration values | Not the mean, and not the maximum duration |

In instrumentation measuring non-negative durations, `_sum` increases monotonically over time and can use `rate()` over a window. For histograms observing values that **can be negative**, `_sum` can decrease and must not be treated by default as a monotonic counter.

### 5.2. One Observation Updates Multiple Buckets

When a request with duration `0.24 s` arrives:

- `_count` increments by **1**.
- `_sum` increments by **0.24** (seconds).
- `_bucket{le="0.1"}` **is unchanged**.
- `_bucket{le="0.3"}`, `_bucket{le="1.0"}`, and `_bucket{le="+Inf"}` **all increment by 1**.

That is why bucket counters cannot be added together as disjoint counts.

### 5.3. Sample Time Is Not Individual Request Event Time

Prometheus typically scrapes counters at periodic intervals; a sample at **10:00:15** recording `_count=10` does not hold the individual timestamps of the ten requests. When viewing a Time series of `rate(_bucket[5m])`, each point is **computed from counter samples inside the 5-minute window preceding the evaluation timestamp**. Do not infer backwards that every request in that bucket happened at the exact chart point timestamp.

## 6. PromQL: Semantically Valid Bucket Ratios, Quantiles, and Means

### 6.1. Observations per Second in a Cumulative Bucket

Example rate of requests with duration ≤ 300 ms for checkout:

~~~promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      le="0.3"
    }[5m]
  )
)
~~~

The result has units **observations/second** satisfying duration ≤ 0.3 s, not **seconds** and not total cumulative observations.

Total observed request rate:

~~~promql
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout"
    }[5m]
  )
)
~~~

Share of requests completing in ≤ 300 ms, for the same population:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",
  le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[5m]))
~~~

If numerator = `70 req/s` and denominator = `100 req/s`, the ratio is `0.70` = 70%. Select Unit **Percent (0.0–1.0)** in Grafana. If multiplying by `100` in the query, select Unit **Percent (0–100)**. When denominator = 0, the ratio is undefined; do not render 0% or 100% automatically when traffic is absent.

**Precondition:** SLO threshold `300 ms` is computed exactly via bucket `le="0.3"` only if that exact boundary exists, instrumentation records all observations from the proper source, and labels/populations match. If only `le="0.25"` and `le="0.5"` exist, you **cannot count** ≤ 0.3 s accurately from that histogram.

### 6.2. p95 Quantile with a Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Explanation:

1. `rate(...[5m])` estimates the bucket counter rate of increase in a 5-minute window, handling counter resets.
2. `sum by (le, service)` aggregates instances per service **while preserving label `le`**, because `histogram_quantile()` requires all bucket bounds.
3. `histogram_quantile(0.95, ...)` estimates p95 from the cumulative bucket distribution. The result carries the **original observation unit**, here **seconds**.
4. Grafana uses Unit **Seconds**, or multiply by `1000` to convert to milliseconds and select Unit **Milliseconds**. Do not attach a `%` sign because p95 is **not a 95% ratio**, it is **a latency value at the 95th percentile**.

To get a single p95 across all services, you can aggregate by `le` after confirming the populations can be combined and bucket layouts are compatible:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Warning: the second query may mix production and staging, diverse endpoints, and unrelated user cohorts unless filters are added. A syntactically valid aggregated quantile is not automatically a meaningful operational KPI.

### 6.3. Mean from _sum and _count

~~~promql
sum(rate(http_request_duration_seconds_sum{
  service="checkout"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[5m]))
~~~

This yields **mean duration** over the window when `_sum` and `_count` are collected properly; it is not p50/p95. In the ten-request example, mean = `3.73 / 10 = 0.373 s`, even though the maximum duration is 1.40 s.

### 6.4. Two Cumulative Bucket Values Are Not Two Disjoint Sets

To calculate the rate of requests in `(0.3,1.0]`:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",le="1.0"
}[5m]))
-
sum(rate(http_request_duration_seconds_bucket{
  service="checkout",le="0.3"
}[5m]))
~~~

Both sides must have the **same label scope, same window, and be evaluated at the same timestamp**. The result is in observations/s within `(0.3,1.0]`.

Small discrepancies can occur due to extrapolation, sampling, resets, or series/label churn. If the result goes noticeably negative, investigate data/queries rather than blindly wrapping `clamp_min(...,0)` without checking the cause. For a complete set of bucket counters at the same point in time, valid cumulative counts must be **non-decreasing as `le` increases**.

### 6.5. Common PromQL Mistakes

| Wrong practice | Why it is wrong | Right approach |
| --- | --- | --- |
| `sum(rate(_bucket[5m]))` dropping `le` before `histogram_quantile` | Loses the bucket boundary dimension | Preserve `le` via `sum by (le, ...)` |
| Averaging per-instance p95 values | Percentiles do not combine via simple averaging | Aggregate bucket counts/rates first, then compute quantile |
| Using `rate(_count[5m])` and calling it latency | Count rate is req/s, not seconds | Mean = rate(sum)/rate(count); quantile from buckets |
| Summing all `le` series to get request count | Double-counts observations multiple times | Use `_count` or `+Inf` bucket |
| Using raw `_bucket{le="0.3"}` as “5-minute errors” | Counter accumulates indefinitely | Use `increase()`/`rate()` with a suitable window |
| Taking p99 from sparse bounds and displaying 5 decimals | Display precision does not fix bucket error | Use finer layout or raw observations |
| Treating No data on histogram as “zero requests” | Metric may be missing, misfiltered, or scrape failed | Check `_count`, targets, labels, and data source status |

## 7. Classic, Native Histogram, and Summary Are Not One Format

### 7.1. Classic Histogram

In a classic histogram, each upper bound has its own `_bucket{le=...}` series, plus `_sum` and `_count`. Adding many bounds increases series count multiplied by label cardinality. Users explicitly choose bucket boundaries in instrumentation per library/SDK.

### 7.2. Prometheus Native Histogram

Prometheus has **native histogram samples** — a histogram sample type where count, sum, and bucket data are represented inside a single sample instead of one separate float series per bucket as in classic histograms. Bucket structure/schema and compatibility depend on Prometheus version, remote storage, exporter, and Grafana plugin. Native histograms can feature adaptive resolution/layouts differing from classic and **do not automatically convert into raw observations**.

Illustrative query when metric `http_request_duration_seconds` is actually exported and stored as a native histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="production"
      }[5m]
    )
  )
)
~~~

Notice the differences:

- **No `_bucket` suffix and no `le` label** in the native histogram sample expression above.
- `rate()` computes the change of histogram samples over the window, then `sum by(service)` merges compatible histograms.
- `histogram_quantile()` understands the histogram object and estimates p95.
- A metric may contain both classic and native samples or vary in support over time; verify actual results and version docs instead of guessing from metric name alone.
- To inspect **count/mean** from native histograms, PromQL functions such as `histogram_count()`, `histogram_sum()`, and `histogram_avg()` can be helpful when supported by your version.

Example observation rate from a native histogram:

~~~promql
histogram_count(
  rate(http_request_duration_seconds{service="checkout"}[5m])
)
~~~

Example mean duration from native histogram rates:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds{service="checkout"}[5m])
)
~~~

**Do not mix** classic `_bucket` expressions with native histograms as if they were columns of the same format. Know which sample type actually exists in your data source and which histogram layouts can be aggregated together.

### 7.3. Summary and Direct Quantile Series

A Prometheus **summary** typically exposes `_count`, `_sum`, and optionally **client-side** computed quantiles via label `quantile`. Quantile values from two instances cannot be averaged to produce a mathematically valid system-wide p95. Classic/native histograms are generally better suited when aggregating distributions across instances, provided buckets/schemas are compatible.

| Data type | Has individual observations? | Can aggregate distribution across instances? | How quantiles are estimated |
| --- | --- | --- | --- |
| Raw events | Yes, when retained completely | Yes, if collected completely for the same population | Computed from raw per definition |
| Classic histogram | No | Yes, from bucket counters with matching boundaries/labels | `histogram_quantile` from rates by `le` |
| Native histogram | No | Yes, when samples/schemas are compatible and functions supported | `histogram_quantile` on histogram samples |
| Summary quantiles | No | Quantiles **cannot be summed/aggregated directly** | Client computes quantiles before export |

## 8. Grafana Histogram Visualization: Sometimes Bins Are Created at Render Time

The **Histogram** name in Grafana is **a visualization type**, not reserved exclusively for `_bucket` metrics. It can compute a distribution by splitting **input numeric values** into intervals per configuration. For example, if a SQL query returns ten raw durations, Grafana Histogram can construct bins and count values in each bin.

~~~text
SQL/API query -> 10 values: 0.04, 0.07, ..., 1.40
Grafana Histogram -> builds bins by bin width/bucket size and bounds
Bar visual -> each bar represents frequency in the interval
~~~

**Distinguish three layers:**

1. **Raw input:** duration values from SQL, CSV, or API (each row is one observation).
2. **Pre-bucketed input:** boundary/count pairs returned by a query or backend. If counts are fed to the plugin as if they were raw durations, Grafana may build a **histogram of count numbers** (semantically wrong).
3. **Prometheus cumulative histogram:** multiple `le` series cumulative over **time**. To plot a distribution over a range, convert to counts/rates of **disjoint bucket intervals** or use a visualization/workflow that properly handles cumulative histograms.

| Data supplied to panel | Usually suitable representation | Caveat |
| --- | --- | --- |
| One duration value per request | Grafana **Histogram** | Verify bin width, filters, sample set, and row limit |
| Counts per disjoint interval | Bar chart/Table, or Histogram in pre-bucketed mode if supported | Do not treat each count as a raw duration |
| Classic `_bucket{le}` across timestamps | PromQL + Time series/Heatmap, or Bar chart after proper conversion | `_bucket` is cumulative, not disjoint bin count |
| p95 over time | Time series after `histogram_quantile()` | p95 is a **time series of a statistic**, not the full histogram |
| One trace with multiple span durations | Trace view/Table, or Histogram only with explicitly scoped span population | Span durations do not automatically equal request durations |

### 8.1. Choosing a Meaningful Bucket Size

If Grafana bins every 10 ms, a sample of just ten requests creates dozens of empty bins; if it bins every 1 second, a 300 ms p95 loses distribution detail. Pick width based on observation count, spread, and operational question. Do not compare two histograms with **different bin edges** and read bar height differences as real shifts across the same value domain.

### 8.2. Non-Cumulative Binned Histograms and Cumulative Buckets Use Different Axes

A histogram plotting interval frequencies normally has **duration values on the X-axis** and **count on the Y-axis**. A chart plotting `rate(_bucket{le="0.3"}[5m])` has **time on the X-axis** and observations/s ≤ 300 ms on the Y-axis. The two charts answer different questions:

- **Histogram:** “What is the distribution of durations in the selected set?”
- **Bucket time series:** “Over time, how does the rate of observations ≤ 300 ms fluctuate?”

Name panels and set units accurately, e.g., “Checkout latency distribution (last 15m)” instead of “Latency trend”, whenever X is not time.

## 9. Heatmap: Distribution Across Value *and* Time

A Heatmap can display a sequence of histograms over time. The X-axis is typically **time**, the Y-axis is **duration intervals**, and color shows **observation count/rate** in each time bucket and value bucket. It answers: “Did the distribution shift upward over time, or did only a few tail requests spike?”.

~~~text
Duration
>1.0 s       .   .   ░   ░   ▓
(0.3,1.0]    ░   ░   ▒   ▓   ▓
(0.1,0.3]    ▓   ▓   ▓   ▒   ░
≤0.1 s       ▒   ▒   ░   ░   .
             t1  t2  t3  t4  t5 -> Time
Darker color: more observations in the cell per selected color scale.
~~~

**Simulated example:** cells at higher latency bands darkening from t3–t5 suggest tail latency worsened. Still check **total requests/s**, because higher traffic also makes every bucket darker. Normalize to proportions per time bucket if comparing distribution shape rather than absolute counts.

### 9.1. Building a Heatmap from Prometheus

Prometheus classic histogram counters hold cumulative counts by `le` boundary, not ready-made independent cells. One approach uses a `rate(_bucket[5m])` query by `le` and relies on Heatmap mode/transformations in your Grafana/data source version that support cumulative histograms. If building bins manually, **subtract adjacent bounds** for the same service/time and preserve exact boundaries. Do not use cumulative rates directly as disjoint frequencies to argue which band holds more requests.

Options like **Calculate from data**, data format modes, bucket/heatmap options, and histogram support vary across versions. Inspect the **post-query Data frame**, `le` labels, time range, query step, and cell counts in Heatmap. When unsure whether the plugin computes bins itself or consumes pre-bucketed input, test with a small dataset whose outcome is known.

### 9.2. Color Is Not the Latency of One Request

A dark cell at `(0.3, 1.0]` means **many observations** fell into that cell per the counting/rate rule, **not** that every request in the cell had duration `1 s`. Color scale may be linear/log or normalized; comparing two Heatmaps requires matching color bounds or documenting differences so auto-scaling does not mislead.

## 10. Choosing the Right Population When Comparing Distributions and HTTP Status

### 10.1. Distributions Do Not Automatically Cover the Same Observation Set

When a duration histogram measures only **completed HTTP requests**, it may exclude:

- Requests aborted before instrumentation middleware recorded duration.
- Requests hitting an instance that does not emit metrics.
- Requests skipped due to instrumentation configuration or sampling.
- Requests from services/namespaces not matching filter labels.
- Requests timing out at the client that the backend finished later.
- Events arriving after scrape or outside the selected range.

Therefore reporting “checkout p95 = 450 ms” must state at least **service, environment, query window, and population**. Server-side metric instrumentation does not necessarily measure end-to-end user wait time or database query time.

### 10.2. Histogram Split by Status Differs from a Status Count Chart

Some systems instrument duration with a `status_code` label. You can query p95 per status group if the actual histogram carries that label and sample count is sufficient:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, status_code) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
~~~

This is the **duration quantile of requests belonging to each `status_code`**, not the **distribution of status code counts**.

If the goal is counting 2xx/4xx/5xx responses, a **Bar chart or Time series by `status_code`** is usually much better than a Histogram over numeric codes 200, 404, 500:

~~~promql
sum by (status_code) (
  rate(
    http_requests_total{
      service="checkout"
    }[5m]
  )
)
~~~

This expression yields **requests/second by status code**. It is not a duration histogram and should not be titled “Latency histogram”. To group 2xx/4xx/5xx, apply a consistent grouping rule from instrumentation or a verifiable calculation/query; avoid blindly applying a “100-wide bin” rule when non-standard codes exist.

### 10.3. Label-Sliced Distributions and Cardinality Limits

Suppose a histogram metric has labels `service`, `route`, `status_code`, and `pod`. A service with 10 routes, 5 status codes, 20 pods, and 12 `le` bounds already generates many bucket series, even before other label values. Do not put **request ID** or **trace ID** into histogram labels to retain individual requests: that defeats aggregation and can explode time-series cardinality.

When you need to retrieve a specific request:

- Use logs/traces with appropriate IDs under clear sampling/retention policies.
- Use **exemplars** if metrics and backend support linking measurement points to trace IDs.
- Do not treat exemplars as a complete record of every request, as they represent only sampled examples.

## 11. SQL: From Raw Rows to Verifiable Bins

Suppose an SQL table stores **exactly one row per request**:

~~~sql
-- Illustrative PostgreSQL schema
CREATE TABLE request_events (
  event_id         BIGINT PRIMARY KEY,
  occurred_at      TIMESTAMPTZ NOT NULL,
  service          TEXT NOT NULL,
  status_code      INTEGER NOT NULL,
  duration_seconds DOUBLE PRECISION NOT NULL
);
~~~

This SQL snippet is an illustrative schema, not a requirement to create tables in production. In Grafana, pick your PostgreSQL data source and the actual table present in your practice environment.

### 11.1. Querying Raw Observations

~~~sql
SELECT
  event_id,
  occurred_at,
  service,
  status_code,
  duration_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
ORDER BY occurred_at ASC, event_id ASC
LIMIT 1000;
~~~

Select **Table** as the query format if inspecting individual rows. A 1,000-row cap keeps checks compact, yet results after `LIMIT 1000` **do not represent the full population** if more than 1,000 requests occurred. Do not use a time-truncated set to claim the overall distribution without assessing selection bias.

### 11.2. SQL for a Non-Cumulative Binned Histogram

~~~sql
WITH classified AS (
  SELECT
    CASE
      WHEN duration_seconds <= 0.1 THEN 1
      WHEN duration_seconds <= 0.3 THEN 2
      WHEN duration_seconds <= 1.0 THEN 3
      ELSE 4
    END AS bucket_id
  FROM request_events
  WHERE $__timeFilter(occurred_at)
    AND service = 'checkout'
    AND duration_seconds IS NOT NULL
    AND duration_seconds >= 0
)
SELECT
  bucket_id,
  COUNT(*) AS observations
FROM classified
GROUP BY bucket_id
ORDER BY bucket_id ASC;
~~~

Meaning of `bucket_id` values:

| `bucket_id` | Duration interval (s) |
| ---: | --- |
| 1 | `[0, 0.1]` |
| 2 | `(0.1, 0.3]` |
| 3 | `(0.3, 1.0]` |
| 4 | `(1.0, +Inf)` |

On data R01–R10, this query returns `observations` of **3, 4, 2, 1**. A fitting visualization is a **Bar chart by `bucket_id`** with explicitly defined boundary labels. These are **counts of disjoint intervals**, not cumulative buckets.

### 11.3. SQL for Corresponding Cumulative Buckets

~~~sql
SELECT
  COUNT(*) FILTER (
    WHERE duration_seconds <= 0.1
  ) AS le_0_1,
  COUNT(*) FILTER (
    WHERE duration_seconds <= 0.3
  ) AS le_0_3,
  COUNT(*) FILTER (
    WHERE duration_seconds <= 1.0
  ) AS le_1_0,
  COUNT(*) AS all_observations,
  SUM(duration_seconds) AS sum_duration_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
  AND duration_seconds IS NOT NULL
  AND duration_seconds >= 0;
~~~

On the ten-row example, the output is `3, 7, 9, 10, 3.73`. This query mimics classic histogram bound semantics **over the filtered time window**; it is not a process-lifetime cumulative counter like Prometheus `_bucket` series. Distinguish the **scope of the current SQL query** from **repeatedly scraped counters**.

### 11.4. Computing Percentiles from Raw Data in PostgreSQL

~~~sql
SELECT
  COUNT(*) AS observations,
  AVG(duration_seconds) AS mean_seconds,
  percentile_cont(0.80) WITHIN GROUP (
    ORDER BY duration_seconds
  ) AS p80_continuous_seconds
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout';
~~~

In the 10-request example, PostgreSQL's continuous interpolation `percentile_cont(0.80)` returns **0.522 s** (between the 8th observation `0.45` and the 9th `0.81`), whereas **nearest-rank p80 = 0.45 s** and **bucket estimate = 0.65 s**. The three values differ for **two independent reasons**: raw percentile definition and information loss from bucketing. Always specify which method is used instead of writing “exact p80”.

### 11.5. Building a Time-Based Histogram with SQL

To build a heatmap over time windows, SQL can group by **time bucket** and **value bucket**. Compatible PostgreSQL versions support `date_bin()`; illustrative logic:

~~~sql
SELECT
  date_bin(
    '5 minutes',
    occurred_at,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS "time",
  CASE
    WHEN duration_seconds <= 0.1 THEN 1
    WHEN duration_seconds <= 0.3 THEN 2
    WHEN duration_seconds <= 1.0 THEN 3
    ELSE 4
  END AS duration_bucket,
  COUNT(*)::DOUBLE PRECISION AS observations
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
  AND duration_seconds IS NOT NULL
  AND duration_seconds >= 0
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC;
~~~

The output schema is `time, duration_bucket, observations`. Depending on version and plugin, Heatmap may need a **transform or frame reshape** to ingest cells; do not assume those three columns render automatically as expected. More importantly, verify **time bucket origin, timezone, 5-minute width, and duration bounds** before evaluating distribution changes.

## 12. Loki, Tempo, and Their Relationship to Raw Events

### 12.1. Logs Can Store Individual Durations Without Guaranteeing Completeness

Suppose an application writes one JSON log per request:

~~~json
{
  "ts": "2026-12-08T03:00:01.100Z",
  "service_name": "checkout",
  "status_code": 200,
  "duration_seconds": 0.45,
  "trace_id": "c9e0a6028b8442dab4de84995b3ad1f2"
}
~~~

In Loki, inspect raw logs by matching stream label:

~~~logql
{service_name="checkout"} | json
~~~

If LogQL and your Loki version support unwrapped range aggregations, you can estimate quantiles **over log lines with parsed numeric values**:

~~~logql
quantile_over_time(
  0.95,
  {service_name="checkout"}
  | json
  | unwrap duration_seconds
  | __error__="" [5m]
)
~~~

Verify syntax against your plugin/version, log schema, and parse errors. This query **differs** from `histogram_quantile()` on Prometheus buckets: it operates on **numeric values extracted from log entries** within the window, not classic `_bucket` metrics. Still, if the logger samples/drops logs or one request writes multiple lines, Loki's population does not match true request count.

**Do not call** `count_over_time({service_name="checkout"}[5m])` a latency histogram; that is the count of **log lines** in the window.

### 12.2. Traces Keep Request Structure but Are Commonly Sampled

Tempo stores traces/spans emitted by applications or collectors. A trace can show:

~~~text
HTTP POST /checkout     duration 450 ms, trace_id = c9e0...
  ├─ SQL query          duration 120 ms
  └─ Payment API        duration 260 ms
~~~

Viewing a trace lets learners investigate **one concrete request**: spans, start/end, status, attributes, and parent-child relationships. However, if the system retains only **1% of traces**, computing a histogram by counting spans of stored traces **does not automatically represent** the distribution of all requests. Tail sampling can deliberately keep slow/errored traces, skewing the sample further.

### 12.3. Histogram → Trace Is a Drilldown Path, Not Raw Reconstruction

A practical investigation may proceed as follows:

~~~mermaid
flowchart LR
    A[Prometheus: p95 latency increases] --> B[Heatmap: tail latency over time]
    B --> C[Isolate 5-minute window and service/route]
    C --> D[Loki: logs with request/trace ID]
    C --> E[Tempo: find trace or exemplar when supported]
    D --> E
    E --> F[Inspect spans, dependencies, and root-cause evidence]
~~~

- Histogram gives **frequency/estimated quantiles** for a population.
- Logs give **contextual records**, when available and properly scoped.
- Traces give **details of one transaction**, when instrumented and retained.
- Exemplars can link selected metric samples to trace IDs when supported by backend, data source, and panel; **not all** observations have an exemplar.

Do not infer from “p99 = 1 s” that a request with duration **exactly 1 s** exists in Tempo. Observations may lie in the bucket bounded above by 1 s, and the quantile is interpolated.

## 13. Workflow for Designing Grafana Panels Without Confusing Raw and Binned Data

### 13.1. Step 1 — Identify the Question and Input Type

| Operational question | Suitable input | Suitable chart |
| --- | --- | --- |
| How many requests fall into latency intervals? | Raw durations or **disjoint** counts with clear bounds | Histogram, Bar chart |
| How does p95 change over time? | Classic/native histogram over time windows, or raw window quantiles | Time series |
| Did the latency distribution shift over time? | Counts/rates per value bucket per time window | Heatmap |
| Which specific request took 1.4 s? | Raw event/log/trace with ID and duration | Table, Logs, Trace view |
| How many requests met the ≤300 ms goal? | `le=0.3` bucket / count on matching scope | Stat/Gauge/Time series |
| How many HTTP 500 requests occurred? | Request counter by status or raw events | Bar chart/Time series |
| How long did the payment span take in a request? | Specific trace | Tempo trace view |

### 13.2. Step 2 — Check Query Inspector and Source Data

When selecting a data source:

1. Verify the **query** and identical environment, cluster, service, tenant, route, and status scope.
2. Verify **field types, labels**, and duration unit: seconds or milliseconds.
3. For classic histograms, inspect **`le` labels**, `_count`, `_sum`, `+Inf`, and whether samples exist in the window.
4. For raw SQL/CSV, check whether rows are truncated by `LIMIT` or sampling.
5. For native histograms, confirm the plugin/backend returns histogram samples supported by the visualization; if No data appears, do not immediately assume zero traffic.
6. For Loki/Tempo, inspect retention, sampling, field parsers, and correlation IDs.

### 13.3. Step 3 — Choose the Proper Binning Method

- If **raw values**, set bin size/bounds in Grafana Histogram to compute the distribution over the filtered time range.
- If **disjoint counts precomputed in SQL**, do not feed the count column into Histogram as though counts were raw durations; use Bar chart/Table or a pre-bucketed histogram workflow.
- If **classic cumulative buckets**, distinguish `le` from individual bins: use appropriate formatting/transforms to convert to disjoint counts when needed.
- If **native histogram**, verify whether the data source and visualization version support that sample type directly; fallback is querying quantile/mean/count via compatible functions.
- If **correlating over time**, align both **time buckets** and **duration buckets**; e.g., 5 minutes and `≤0.1, (0.1,0.3], (0.3,1], >1` seconds.

### 13.4. Step 4 — Set Accurate Units and Titles

| Field | Unit | Good title |
| --- | --- | --- |
| `histogram_quantile(0.95, ...)` on duration seconds | Seconds or intentional conversion to ms | “Checkout p95 latency (5m), seconds” |
| `rate(_count[5m])` | Requests/s | “Checkout observed requests/s” |
| `increase(_count[5m])` | Requests in 5 minutes (estimated) | “Requests observed / 5m” |
| `_sum / _count` over window | Seconds | “Mean request duration (5m)” |
| `rate(_bucket{le="0.3"}) / rate(_count)` | Percent (0.0–1.0) for raw ratio | “Requests ≤300ms (%)” |
| `COUNT(*) GROUP BY bin` | Observations | “Request duration distribution — count per bin” |
| Heatmap bin counts per minute | Observations/minute or count/window | “Duration distribution over time — 5m buckets” |

If a query outputs `0.7` as a ratio, choose Grafana **Percent (0.0–1.0)** to display 70%. If multiplying by 100 in the query, choose **Percent (0–100)**. A unit mistake right on the SLO fraction can make the dashboard display **0.7%** instead of **70%**.

### 13.5. Step 5 — Cross-Check Results with a Small Dataset

To confirm a transformation/Heatmap handles cumulative buckets properly, use a set summing to **10** like R01–R10. The output must yield disjoint bins **3, 4, 2, 1**, not **3, 7, 9, 10**. If a heatmap/bar chart counts 29 requests, the bug is **double-counting cumulative buckets**, not merely colors or legends.

### 13.6. Step 6 — Save Context for Reproducibility

~~~text
Grafana version / panel type:
Dashboard UID / panel / query refId:
Data source and UID:
UTC time range / timezone / query step:
Scope service, route, environment, status:
Population: raw requests / log entries / spans / histogram observations:
Metric family / units / le boundaries or bin width:
Query/expressions/transformations:
Classic / native / summary / raw events:
Output: disjoint or cumulative counts?:
Any sampling, retention, LIMIT, missing data?:
Total observations / count / +Inf cross-checked?:
Quantile definition or estimation method:
Conclusion and measurement limitations:
~~~

## 14. Investigation Scenario: p95 Rises After Rollout

Suppose the checkout dashboard reports p95 rose from **200 ms** to **900 ms** after a deployment. The operator opens Grafana Explore and sees many error requests.

**Hypothesis A:** the payment dependency became slow.

**Hypothesis B:** traffic mix shifted toward a heavier endpoint, even though per-endpoint latency stayed unchanged.

Verification steps:

1. **Verify metric:** from which request duration classic/native histogram is p95 computed, and did scope stay identical before/after rollout? Does data still have all buckets and samples?
2. **Compare distributions:** inspect the Heatmap over time and total request rate. If only request volume rose while normalized distribution shape stayed flat, do not mistake darker heatmap colors for increased latency.
3. **Break down by route:** use PromQL grouping by `(le, route)` if the metric has a `route` label and enough samples:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
~~~

4. **Check counts by route:** a higher share of a slow route can push overall p95 up even if each route's p95 barely moved. Do not “average p95” across routes to get overall p95; aggregate histogram observations first, then compute the combined quantile.
5. **Drill down to logs/traces:** select the same time range, grab a trace ID or concrete slow request, and inspect the payment span. Ensure proper identifiers and check sampling before generalizing from a single trace.
6. **Evaluate evidence:** if multiple slow traces show the payment span dominates total duration, Hypothesis A is supported. If per-route histograms are stable while traffic mix shifted to a heavier route, Hypothesis B is supported. Both can occur simultaneously.

**Note:** a quantile from a histogram does not identify which request hit the exact p95 number. It is a distribution statistic over a window, not the ID of an observation.

## 15. Common Interpretation and Query Errors

| Symptom | Possible cause | How to verify/fix |
| --- | --- | --- |
| Total requests from buckets exceeds `_count` | Summed cumulative buckets | Use `_count` or `+Inf`; convert to disjoint by subtracting adjacent bounds |
| Histogram on SQL counts has weird shape | Plotting histogram **of count values**, not duration | Use raw durations, or Bar chart on pre-binned counts |
| All Heatmap buckets brighten when traffic spikes | Color encodes absolute count/rate | Check total rate and consider per-time-window proportions |
| Average of per-instance p95 differs from combined p95 | Averaging individual p95 series | Aggregate buckets/rates first, then compute `histogram_quantile` |
| p99 has crisp decimals yet is unreliable | Bucket boundaries too coarse in the tail | Refine instrumentation or cross-check raw sampled events |
| p95 stays flat despite very slow requests | New observations too rare to move quantile, sampling, or bucket layout | Inspect distribution, count, and max raw samples if available |
| Bucket `le="0.3"` does not exist | Instrumentation lacks a 300ms boundary | Cannot infer exact ≤300ms count from other bounds alone |
| 300 ms threshold treated as 0.3 ms | Confused seconds/milliseconds units | Read metric name and exporter units |
| Dashboard shows No data while logs show requests | Scrape target error, label mismatch, uninstrumented metric, or retention | Check `_count`, targets, labels, data source |
| Native histogram query returns nothing | Metric is not native sample type, or unsupported by plugin/version | Check sample/metric type; try classic family if present |
| SQL p80 differs from PromQL p80 | Different percentile definition, window/population, and approximation | Lock identical population/time, then examine definition & bucket error |
| One high-traffic pod gets drowned out | Unweighted averaging of per-pod percentiles/histograms | Aggregate bucket counts so weights reflect observation volume |
| Log count mismatches `_count` | Varying log lines per request, sampling, or missed ingestion | Compare metric instrumentation with log policy rather than forcing equality |
| Histogram shows negative bins for duration | Corrupted raw data/unit error or negative values included | Check parser, instrumentation, and filters |

## 16. Lab Exercise: One Raw Set, Two Binning Methods, and Three Percentiles

### 16.1. Prompt

Use **10 durations** (in seconds):

~~~text
0.04, 0.07, 0.09, 0.15, 0.19, 0.24, 0.29, 0.45, 0.81, 1.40
~~~

Bucket bounds: `0.1, 0.3, 1.0, +Inf`. These ten values form a complete population; you do not need a running Prometheus instance to work this out on paper.

Tasks:

1. Compute observation counts in **each disjoint interval** and the total.
2. Compute the four **cumulative counts** at the four upper bounds.
3. Compute the count and share of requests with duration **≤300 ms**.
4. Compute the mean from total duration and count.
5. Compute **nearest-rank p80** from raw data and a **bucket-estimated p80** assuming uniform spread inside the interval containing p80; explain why the two numbers can differ.
6. State whether the exact maximum duration can be recovered from cumulative counts.
7. If plotting a histogram in Grafana, what input should you select and how do you avoid double-counting?
8. If dashboard variable `service` switches from checkout to all services, list what must be verified so the distribution remains meaningful.

### 16.2. Suggested Answers

| Metric | Result |
| --- | --- |
| Non-cumulative bins | **3, 4, 2, 1** |
| Cumulative buckets | **3, 7, 9, 10** |
| Total observations | **10** |
| `duration ≤ 0.3 s` | **7 requests = 70%** |
| Total duration | **3.73 s** |
| Mean | **3.73 / 10 = 0.373 s** |
| Raw nearest-rank p80 | **0.45 s** (8th observation) |
| Interpolated p80 in `(0.3,1]` | **0.65 s** |
| Max raw duration | **1.40 s** |
| Recover max from histogram? | **No**; only know one request >1.0 s |

If you can run PostgreSQL on a matching table, also compare `percentile_cont(0.8)` (which equals **0.522 s** on these 10 values). Distinguish **changing the percentile definition** from **information loss caused by bucketing**.

### 16.3. Testing on a Connected Grafana Instance

If Grafana/Prometheus with histogram metrics is available:

1. Use Explore to verify metric names and labels, confirming `_bucket`, `_sum`, `_count`, or native histogram samples exist. Do not assume every Prometheus has `http_request_duration_seconds`.
2. Run `rate(_count[5m])` and `rate(_bucket{le="+Inf"}[5m])` with the same scope; verify the two rates match semantically when data is complete.
3. Run ratio `le="0.3" / _count` **only if the 0.3 bound actually exists**. Set panel Unit Percent (0.0–1.0) for the raw ratio.
4. Run `histogram_quantile(0.95, sum by (le,service)(rate(_bucket[5m])))` after adapting metric/labels; verify the output unit is **duration**, not %.
5. Plot the distribution/heatmap with your chosen data source, then verify whether cumulative or disjoint bins are used. If no proper conversion exists, use the disjoint counts table from the paper exercise rather than building a semantically broken chart.
6. Open logs/traces near a latency spike to find slow requests; note which signals are sampled or missing IDs, without claiming the histogram pinpoints a specific request.

**Passing criteria:** learners explain why summing cumulative counts yields 29 while total requests is only 10; compute 70%, mean 0.373 s, and the illustrative p80 values correctly; and pick suitable visualizations for raw vs. bucketed inputs.

## 17. Pre-Save Checklist for Distribution Dashboards

- [ ] Defined what **one observation** is: request, RPC, log entry, span, or other measurement.
- [ ] Identified whether input is raw values, non-cumulative counts, cumulative classic histogram, or native histogram.
- [ ] Verified `le` bucket bounds, boundary inclusivity, and seconds/ms units.
- [ ] Confirmed `+Inf` bucket, `_count`, and consistent labels/datasets when using classic histograms.
- [ ] Did not sum cumulative bucket counts to get total observations.
- [ ] `rate()`/`increase()` queries have sufficient window and scrape interval samples, without confusing lifetime counters with window counts.
- [ ] `sum by (le,...)` preserves the `le` label when computing classic `histogram_quantile()`.
- [ ] Did not average p95/p99 across services/pods to infer an overall percentile.
- [ ] Unit of quantiles/mean is duration; unit of counts/rates/fractions matches accordingly.
- [ ] Checked SQL raw queries for `LIMIT`/sampling and verified rows genuinely represent one row per request.
- [ ] Histogram panel is not binning already-aggregated `_bucket`/count values.
- [ ] Heatmap distinguishes time buckets, value buckets, and whether color is count/rate or normalized fraction.
- [ ] Populations and labels before/after rollout are truly comparable.
- [ ] Accounted for missing data caused by sampling, retention, or tracing instrumentation.
- [ ] Drilldown to logs/traces uses proper IDs or exemplars rather than inferring a request ID from a quantile.
- [ ] Workflows and conclusions document the **accuracy limits** of bucket-derived quantiles.

## 18. Summary of Commonly Confused Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **Raw observation** | An individual value/event | Request R08 = 0.45 s |
| **Binned (disjoint) histogram** | Each observation falls into exactly one interval | `(0.3,1] = 2` |
| **Cumulative bucket** | Counts observations ≤ upper bound | `le="1" = 9` |
| **`+Inf` bucket** | Bucket encompassing all observations | `le="+Inf" = 10` |
| **`_count`** | Total cumulative observations of a classic histogram | 10 after a batch |
| **`_sum`** | Cumulative sum of observed values | 3.73 s |
| **Histogram quantile** | Percentile estimated from buckets | p80 ≈ 0.65 s in example |
| **Raw percentile** | Percentile computed over raw values per specific rule | Nearest-rank p80 = 0.45 s |
| **Grafana Histogram** | Visualization building/displaying bin distributions | Duration frequency per interval |
| **Grafana Heatmap** | Visualization of distribution across time and value intervals | Latency buckets per 5 minutes |
| **Tempo trace** | Observation of one collected transaction/spans | Duration and root cause of one request |
| **Exemplar** | An example linked to a metric, often to a trace ID when supported | Links a metric point to a trace |

**Conclusion:** raw observations answer “what value occurred for a **specific event**?”, whereas bucketed histograms answer “**how many observations** fell into an interval or below a bound?”. Cumulative buckets are not disjoint intervals; quantiles from histograms are **estimates**; and Grafana itself cannot restore details discarded during aggregation. A solid distribution dashboard states source, bin edges, units, population, time window, and inference boundaries clearly.

## 19. Official References

- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Query functions (`histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_avg`): https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Native histograms (concepts/specification and compatibility): https://prometheus.io/docs/specs/native_histograms/
- Grafana — Histogram visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/histogram/
- Grafana — Heatmap visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/
- Grafana — Time series visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source and LogQL: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source and traces: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — PostgreSQL query editor: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/

`latest` links may describe features newer than your running version. When using native histograms, Heatmap pre-bucketed data, SQL macros, or LogQL unwrapped metrics, verify the **actual version, schema, and query results** before deploying to production dashboards.
