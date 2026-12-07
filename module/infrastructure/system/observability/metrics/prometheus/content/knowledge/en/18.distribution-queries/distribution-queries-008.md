# Querying Native Histograms with Compatible Functions and Operators

## Lesson Objectives

When monitoring HTTP latency, queue wait times, response sizes, or query duration distributions, we need to know the **distribution of observations**, not just a single average. A service with a 100 ms mean response time can still have 5% of requests taking over 2 seconds. Histograms help answer questions about **p95/p99**, the fraction of requests meeting an SLO threshold, observation rates, and data dispersion.

In Prometheus, a **native histogram** stores a **structured histogram sample** at each timestamp—containing observation count, observation sum, and buckets—unlike a **classic histogram** represented by multiple float time series such as `*_bucket{le="..."}`, `*_sum`, and `*_count`. Because inputs are no longer always floats, **not every PromQL function and operator works with native histograms**.

This lesson belongs to the **Distribution Queries** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module. It supports operating Prometheus from scraping, discovery/relabeling, label design, and PromQL querying through recording/alerting rules, TSDB, Grafana, cardinality, and performance.

After completing this lesson, you will be able to:

1. Distinguish float samples, classic histograms, and **native histograms** in instant and range vectors.
2. Write `rate`, `increase`, and `irate` for **counter native histograms**, avoiding misusing them on gauge histograms.
3. Compute `histogram_count`, `histogram_sum`, `histogram_avg`, `histogram_quantile`, `histogram_fraction`, `histogram_stddev`, and `histogram_stdvar`, understanding their units and precision.
4. Aggregate histograms across replicas using `sum by (...) (rate(...))`, without confusing histogram `avg` with mean request duration.
5. Identify valid histogram–scalar, histogram–histogram, and comparison operations, and understand how `on(...)`/`group_left` affects vector matching.
6. Explain why certain queries return empty vectors or drop series when mixing float and native histograms, using incompatible bucket layouts, or applying float-only operators.
7. Build dashboards and alerts for p95, throughput, and threshold compliance fraction, and diagnose outputs via the API and PromQL.

> **Version scope:** The rules in this lesson follow **current Prometheus** PromQL documentation linked at the end. Certain native histogram features, newer operators, or enablement flags depend on your **actual Prometheus/backend version**. When operating a pinned deployment, verify documentation, configuration, and `promtool` for your running version rather than assuming every PromQL-compatible backend supports identical features.

## 1. Why Do Native Histograms Change How We Write PromQL?

### 1.1. Classic Histograms: Buckets Are Float Time Series

A classic histogram measuring response duration `http_request_duration_seconds` may expose:

```text
# ILLUSTRATIVE DATA, NOT REAL RECORDINGS
http_request_duration_seconds_bucket{job="api",le="0.1"} 500
http_request_duration_seconds_bucket{job="api",le="0.3"} 900
http_request_duration_seconds_bucket{job="api",le="1"} 990
http_request_duration_seconds_bucket{job="api",le="+Inf"} 1000
http_request_duration_seconds_sum{job="api"} 180
http_request_duration_seconds_count{job="api"} 1000
```

Classic histogram buckets are **cumulative**: `le="0.3"` counts observations ≤ 0.1 s as well, not solely the 0.1–0.3 interval. There is typically one time series per bucket per `job/instance/route/...` label set, which is a major source of cardinality.

To compute p95 by `job` from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

You must preserve `le` at the aggregation step because it encodes the **bucket upper bounds** needed by `histogram_quantile` to reconstruct the classic distribution. Dropping `le` destroys the required structure.

### 1.2. Native Histograms: One Sample Holds the Entire Distribution Structure

A native histogram can be pictured conceptually as:

```text
http_request_duration_seconds{job="api",instance="api-1"}:
  count:   1000 observations
  sum:     180 seconds
  buckets: interval populations per bucket layout
  flavor:  counter histogram
```

This is **not Prometheus text exposition syntax** to copy into a `.prom` file. It is a **mental model**: a native histogram sample is structured rather than a single float scalar written as `180`. Distribution metadata also includes the schema/bucket layout, zero bucket, and optional negative buckets.

Native histograms typically use one **histogram series per label set** instead of many `_bucket{le=...}` series, supporting dynamic or sparse bucket layouts. This **can lower time series counts** compared to classic histograms with many buckets, though it does not eliminate TSDB costs or cardinality risks from `route`, `user_id`, or `instance`.

### 1.3. Side-by-Side Comparison for the Same Goals

| Question | Classic histogram | Native histogram |
|---|---|---|
| Metric queried for quantiles | `http_request_duration_seconds_bucket` | `http_request_duration_seconds` |
| Sample read | Float Counter per `le` | Histogram sample containing count/sum/buckets |
| Compute p95 by `job` | `histogram_quantile(0.95, sum by(job,le)(rate(..._bucket[5m])))` | `histogram_quantile(0.95, sum by(job)(rate(...[5m])))` |
| Keep `le` when aggregating? | **Yes** | **No**, native buckets live inside the sample |
| Observations/second | `sum by(job)(rate(..._count[5m]))` | `histogram_count(sum by(job)(rate(...[5m])))` |
| Mean observation | `sum(rate(..._sum)) / sum(rate(..._count))` | `histogram_avg(sum by(job)(rate(...[5m])))` |

Metric names in this table illustrate an application **instrumented with the respective type**. Never assume the same metric name in two environments always carries the same sample type.

## 2. Two Layers of Data Types: Vector and Sample

PromQL distinguishes:

1. **Instant vector:** multiple series, each with at most one sample at evaluation time.
2. **Range vector:** multiple series, each holding samples over a time range.
3. **Float sample:** a single numeric value, e.g., `up=1` or `http_requests_total=500`.
4. **Histogram sample:** a structured value containing count, sum, and buckets.

An instant vector can hold **float samples and histogram samples in different series**. A range vector can also hold **both types within a single series over time**, such as when an app switches from emitting floats to native histograms during a migration.

```mermaid
flowchart LR
    A["Exporter / OTel metrics"] --> B["Scrape / ingest"]
    B --> C[("Prometheus TSDB")]
    C --> D["Instant vector: float or histogram sample"]
    C --> E["Range vector: float/histogram history"]
    E --> F["rate() and range functions"]
    F --> G["sum by(job): merged histogram"]
    G --> H["histogram_quantile / avg / fraction → float"]
    H --> I["Grafana / Alerting"]
```

**Key takeaway:** an expression can have the right **vector type** yet the wrong **sample type**. For instance:

```promql
# Looks syntactically normal, yet topk only processes float samples.
topk(5, http_request_duration_seconds)

# Correct: convert native histograms into meaningful floats before ranking.
topk(
  5,
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

The second example ranks **per-series p95** prior to replica aggregation. If you want service-level p95 ranking, merge histograms **before** computing quantiles.

### 2.1. Counter Histograms vs. Gauge Histograms

Native histograms have two common semantics:

- **Counter histogram:** count, sum, and bucket populations track cumulative observations and can reset upon process restart. Typically used for cumulative latency, request size, or response size.
- **Gauge histogram:** describes a **distribution at the current instant**, whose buckets can grow or shrink; used for snapshots of currently active distributions.

For **counter histograms**, apply `rate`/`increase` before computing statistics over a **recent time window**. For **gauge histograms**, you can query samples directly or use `delta`/`idelta` to examine snapshot changes.

Do not guess whether a histogram is Counter or Gauge from its name alone. Check instrumentation, actual sample flavor, and the semantics emitted by the exporter.

### 2.2. Range Query vs. Range-Vector Selector

HTTP `/api/v1/query_range` evaluates an expression across timestamps `start + n × step`. Meanwhile, selector `metric[5m]` defines the **5-minute lookback window of raw samples** evaluated at **each** of those timestamps.

Example:

```promql
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

When a dashboard uses `step=1m`, the expression evaluates once per minute, each time reading a 5-minute window. Lowering `step` to 10 seconds **does not cause the target to scrape more raw histogram samples**, nor does it make quantile estimates sharper than the underlying bucket resolution.

## 3. Standard Pipeline: **rate → sum → Distribution Query**

For Counter histograms scraped across multiple instances of the same service, apply transformations in order:

```text
native counter histograms from instances
        ↓
rate(histogram[5m])       → observation-rate/second histogram per instance
        ↓
sum by (job)(...)         → merge distributions for the same job across instances
        ↓
histogram_quantile(...)   → float p95 by job
histogram_avg(...)        → float mean by job
histogram_fraction(...)   → float fraction below threshold by job
histogram_count(...)      → float requests/second by job
```

Crucially, **`rate` must run before summing**: each Counter histogram can reset independently after a restart. Summing two raw Counters first can mask one replica's reset under another replica's growth.

### 3.1. Standard Query Templates

```promql
# Service-wide p95 latency (in seconds) by job
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Service average latency (in seconds)
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Service observation throughput (observations/second)
histogram_count(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

These patterns assume `http_request_duration_seconds` stores **native counter histogram samples** and carries a `job` label. Never copy them directly onto classic `*_bucket` histograms.

### 3.2. Why Not Average Individual p95s?

```promql
# Do NOT use when you want service-wide p95:
avg by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

Averaging per-instance p95s **does not equal** the p95 of the **pooled distribution**. For example, if one instance serves 10 requests and another serves 10,000, "averaging two p95s" weights both instances equally, whereas service p95 must reflect the combined observation distribution.

Instead, sum the **rated histograms** first, then compute p95:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Similarly, `avg by(job)(histogram_avg(rate(...)))` gives the **unweighted mean of per-instance means**, not the observation-weighted mean. `histogram_avg(sum by(job)(rate(...)))` is normally right when you want the mean across all requests.

### 3.3. Never Merge Data of Different Measurement Types

Only aggregate histograms sharing:

- **Units**, e.g., seconds throughout—never mix seconds with milliseconds.
- **Observation semantics and scope**, e.g., measuring duration between identical start and end points.
- **Target grouping labels**, e.g., by service, cluster, endpoint, or response class.
- **Compatible bucket layouts** or layouts Prometheus can reconcile cleanly.

Never sum latency durations with payload sizes just because both are histograms. If two unrelated things share a metric name due to an instrumentation bug, fix naming at the source.

## 4. `rate()`, `increase()`, and `irate()` on Counter Native Histograms

### 4.1. `rate(histogram[5m])` Returns a **Histogram**, Not a Float

```promql
rate(http_request_duration_seconds{job="api"}[5m])
```

For native counter histograms, `rate` computes **per-second growth rates** for count, sum, and buckets. The output remains a **histogram sample**, whose components now have rate units (count/s, sum-of-seconds/s, bucket-population/s).

Conceptual illustration:

| Component | Before / after a window (illustrative) | After `rate()` |
|---|---|---|
| Count | Grew by 300 observations in 5 minutes | Roughly 1 observation/s |
| Sum | Grew by 45 observed seconds | Roughly 0.15 cumulative duration-seconds/s |
| Bucket for ≤0.2 s | Grew by 240 observations | Roughly 0.8 observations/s |

Values are **conceptual illustrations**; real `rate` handles resets and edge extrapolation rather than dividing raw deltas by 300 seconds.

`rate` treats the entire histogram as a Counter and detects resets when components drop or schemas change incompatibly per histogram rules. For **Gauge histograms**, do not use `rate` because decreases are normal fluctuations, not Counter resets.

### 4.2. `increase()` on a Native Counter

```promql
increase(http_request_duration_seconds[1h])
```

Returns a histogram representing extrapolated growth over one hour. To get **new observation counts over one hour**:

```promql
histogram_count(
  increase(http_request_duration_seconds{job="api"}[1h])
)
```

The result is a **float** estimating requests/observations in one hour (which can be fractional due to extrapolation). For **requests/second**, use `histogram_count(rate(...))`. Never confuse hourly totals with per-second rates.

### 4.3. `irate()` Uses the Last Two Samples

```promql
histogram_count(
  irate(http_request_duration_seconds[5m])
)
```

`irate` computes Counter rate from the two most recent samples in the range; like `rate`, for native histograms it runs component-wise with reset handling. It is much **more volatile and spike-sensitive** than `rate`, useful for exploring short spikes on charts yet rarely suitable for stable alerts.

Here `[5m]` **only bounds how far back to look for the last two samples**, rather than averaging over five minutes. Without at least two valid samples, the series yields no result.

### 4.4. Gauge Histograms: `delta()` and `idelta()` Instead of `rate()`

Suppose `active_session_duration_seconds` is a **gauge native histogram** tracking durations of **currently open** sessions at each timestamp. Bucket populations rise and fall as sessions open and close.

```promql
# Histogram change across the full window (extrapolated)
delta(active_session_duration_seconds[10m])

# Histogram change between the last two samples
idelta(active_session_duration_seconds[10m])
```

The output remains a histogram representing count/sum/bucket deltas; after subtraction, some components may become negative and **should be used strictly as intermediate values**, not treated as real observation distributions with negative bucket counts.

Never use `delta()` on **counter native histograms** to count requests, since it does not compensate for Counter resets. Never use `deriv()` on histogram-only series: `deriv` is a regression function for **float samples** and ignores histogram samples per function rules.

### 4.5. Function Reference Table by Sample Semantics

| Function | Input | Meaning | Output and notes |
|---|---|---|---|
| `rate(H[5m])` | Counter histogram, range vector | Per-second increase rate of count/sum/buckets, reset-aware | **Histogram**; omitted if range mixes float and histogram. |
| `increase(H[1h])` | Counter histogram | Extrapolated increase over the window | **Histogram**; count may be non-integer. |
| `irate(H[5m])` | Counter histogram | Instant rate from last two histogram samples | **Histogram**; sensitive to noise/scrape gaps. |
| `delta(H[5m])` | Gauge histogram | Extrapolated delta between first and last sample | **Histogram**; no counter reset handling. |
| `idelta(H[5m])` | Gauge histogram | Delta between last two histogram samples | **Histogram**; may contain negative intermediate bucket counts. |
| `deriv(H[5m])` | Float samples only | Linear regression slope per second | **Does not** compute slope directly for histogram-only series. |

## 5. From Histograms to Numbers: `histogram_count`, `histogram_sum`, `histogram_avg`

These three functions accept an **instant vector containing native histogram samples** and return **float samples** for matching histograms. They **ignore float samples** in the input.

### 5.1. `histogram_count(H)`: Observation Count

```promql
# Cumulative count of counter histogram (if H is a Counter)
histogram_count(http_request_duration_seconds{job="api"})

# Observation count rate/second for new events
histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
```

If the Counter grows evenly by 600 observations in five minutes, the rate is roughly **2 requests/second**. `histogram_count(H)` is **not** the number of buckets, series, or Prometheus scrape targets—it is the **count of observations inside the distribution**.

### 5.2. `histogram_sum(H)`: Sum of Observed Values

```promql
# Increase in total request time over window, in observed seconds
histogram_sum(increase(http_request_duration_seconds[1h]))

# Growth rate of total request time, in observed-seconds per wall-second
histogram_sum(rate(http_request_duration_seconds[5m]))
```

When the histogram measures durations in **seconds**, `histogram_sum(rate(H[5m]))` has units of **seconds/second**: e.g., `0.4` means total request time accumulates at 0.4 duration-seconds per wall-clock second. It is **not a 0.4-second average response time** unless divided by the count rate.

### 5.3. `histogram_avg(H)`: Observation-Weighted Mean

```promql
histogram_avg(rate(http_request_duration_seconds[5m]))
```

Equivalent to:

```promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
```

Because `histogram_avg` computes **sum/count**, its unit matches **the underlying observation unit**: seconds for request latency, bytes for response size.

For example, in a window with:

```text
New observations ≈ 1000
New total duration ≈ 180 seconds
Mean duration ≈ 180/1000 = 0.18 seconds = 180 ms
```

**Never** infer `p95 = 180 ms` from a 180 ms average. The tail of the distribution could be vastly higher.

### 5.4. When Count Is Zero

If a window has zero new observations, `histogram_count(rate(H[5m]))` can equal **0**, making the mean `sum/count` non-finite (`NaN` or special value depending on inputs). **Never interpret `NaN` as 0 latency.**

When alerting on latency, combine with a sufficient-traffic guard:

```promql
(
  histogram_avg(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 0.5
)
and on (job)
(
  histogram_count(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 1
)
```

This rule is an **illustrative filtering example**, not a universal production threshold: `>1` means more than one observation/second, not more than one observation in five minutes. Low-traffic systems need tailored SLOs and windows.

### 5.5. Sum Histograms Before Taking the Mean

Given a service with two replicas:

| Replica | New observations | New total duration | Individual mean |
|---|---:|---:|---:|
| A | 10 | 1 second | 0.1 seconds |
| B | 990 | 495 seconds | 0.5 seconds |

The pooled mean is:

```text
(1 + 495) / (10 + 990) = 0.496 seconds
```

Whereas the unweighted mean of the two means is:

```text
(0.1 + 0.5) / 2 = 0.3 seconds
```

Clearly `0.3` is **wrong** when you want the mean across all 1,000 requests. Use:

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Never write `avg by(job)(histogram_avg(rate(H[5m])))` when replicas carry unequal traffic and the goal is the pooled mean.

## 6. `histogram_quantile()`: p50/p90/p95/p99

### 6.1. Syntax

```promql
histogram_quantile(0.50, rate(http_request_duration_seconds[5m]))
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
histogram_quantile(0.99, rate(http_request_duration_seconds[5m]))
```

The first argument is **φ from 0 to 1**, e.g., `0.95` for the **estimated 95th percentile** (*p95*). The output is a **float** in the **observed value's unit**, not a percentage: p95 `0.42` from a seconds histogram means **0.42 seconds**.

A p95 of ~0.42 s means an **estimated threshold below which 95% of observations fall**, according to the histogram's distribution and interpolation rules. It does not mean "95% of requests took exactly 0.42 s" or "requests averaged 0.42 s."

### 6.2. Service-Wide p95 Across Multiple Instances

```promql
# Native histogram: NO le inside by
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{environment="production"}[5m])
  )
)

# Classic histogram: MUST keep le
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

**Never swap these two patterns.** For native histograms, `le` is not a TSDB bucket dimension PromQL must retain: buckets live inside the sample. For classic histograms, dropping `le` strips away bucket boundaries.

### 6.3. Why Are Quantiles Only Estimates?

Native histograms store **bucket populations**, not an exact list of every observed value. When p95 sits **between two bucket boundaries**, PromQL uses **interpolation** to estimate the value.

- For classic histograms and native histograms with custom boundaries (*NHCB*), Prometheus typically uses **linear interpolation** within the bucket.
- For native histograms using the **standard exponential schema**, buckets outside the zero bucket normally use **exponential interpolation** matching the finer geometric layout.
- For the zero bucket or special buckets, dedicated estimation rules apply.

Therefore:

1. Two histograms measuring identical observations with **different bucket resolutions** can output different p95s.
2. Shrinking `step` or changing Grafana panel resolution **cannot** recover precision lost to coarse buckets.
3. Do not treat a p95 shift smaller than bucket width uncertainty as hard proof that real latency improved.
4. For tight SLOs near a threshold, pick an appropriate bucket layout or pair with threshold fraction queries.

### 6.4. Edge Cases and Limits

Under PromQL semantics:

- If a histogram has zero matching observations, p95 can be `NaN`.
- `φ < 0` returns `-Inf`; `φ > 1` returns `+Inf`; `φ = NaN` returns `NaN`.
- Native histograms containing `NaN` observations follow special rules; certain quantiles may shift or return `NaN` accompanied by info annotations.
- Incompatible bucket layouts can cause aggregation to drop that group's series with a warning.
- `histogram_quantile(0, H)` and `histogram_quantile(1, H)` are bucket-based **estimates** of min/max, not guaranteed exact per-request min/max values.

When classic bucket counts are non-monotonic due to corrupted inputs, `histogram_quantile` attempts to repair monotonicity in defined cases and emits an info annotation. That signals an instrumentation issue to fix, not harmless noise to ignore.

## 7. `histogram_fraction()`: Observation Fraction in an Interval

### 7.1. Syntax and Meaning

```promql
histogram_fraction(
  -Inf,
  0.3,
  rate(http_request_duration_seconds[5m])
)
```

Returns an estimated **float fraction** between 0 and 1 for the proportion of observations falling in the range—here requests completing within roughly **300 ms**. Use `-Inf` on the left when you want to include **all values below the upper threshold**, even if unexpected negative observations appear.

If a specific PromQL tool or version restricts special tokens in scalar positions, use whatever infinite-value syntax the backend supports; in current Prometheus, `-Inf` and `+Inf` are valid scalar literals in PromQL.

Converting to percentage:

```promql
100 *
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

An output of 99.2 means roughly **99.2% of requests met the 300 ms bound** in that window. This is an **observation fraction**, neither p99 nor an absolute request count.

### 7.2. Computing the Non-Compliant Ratio (Slow Request Ratio)

```promql
1 -
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

This is the **fraction** of requests slower than 300 ms (per histogram estimation and boundary rules), commonly used in latency SLO violation rates. Multiply by 100 for percentages.

In formal SLO queries, make sure thresholds and units match instrumentation, traffic volume is adequate, and histogram interpolation error is understood.

### 7.3. `histogram_fraction` vs. Quantile

| Question | Function | Example output |
|---|---|---|
| "95% of requests finish under how many seconds?" | `histogram_quantile(0.95, H)` | `0.42` seconds |
| "What % of requests take at most 300 ms?" | `histogram_fraction(-Inf,0.3,H) * 100` | `99.2`% |
| "How many requests/second?" | `histogram_count(H)` if H is a rate histogram | `125` req/s |
| "What is the mean latency?" | `histogram_avg(H)` | `0.13` seconds |

**Quantile** fixes the **fraction** and solves for the threshold; **fraction** fixes the **threshold** and solves for the proportion.

### 7.4. Notes on Bucket Boundaries

If `0.3` misses a bucket boundary, `histogram_fraction` interpolates. Error depends on schema and bucket resolution. With **classic histograms**, querying `_bucket{le="0.3"}` directly is more reliable when the threshold aligns with an instrumented bucket rather than interpolating an arbitrary bound.

In standard exponential native histograms, `NaN` observations sit outside normal buckets; even `histogram_fraction(-Inf,+Inf,H)` can be less than 1 when `NaN` observations exist.

If count is 0, the fraction can be `NaN`; never convert that to "100% success" without checking for zero traffic.

## 8. Dispersion: `histogram_stddev()` and `histogram_stdvar()`

Native histograms support:

```promql
# Estimated latency standard deviation (seconds)
histogram_stddev(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)

# Estimated latency variance (seconds squared)
histogram_stdvar(
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

`histogram_stddev` returns the **estimated** standard deviation across buckets; `histogram_stdvar` returns the variance. These functions assign each bucket a representative value near its midpoint (using an appropriate midpoint such as geometric mean for exponential buckets).

| Function | Unit for a seconds histogram | Interpretation |
|---|---|---|
| `histogram_avg(H)` | seconds | Mean latency |
| `histogram_stddev(H)` | seconds | Estimated spread around the mean |
| `histogram_stdvar(H)` | seconds² | Estimated variance |
| `histogram_quantile(0.95,H)` | seconds | Estimated p95 threshold |

Do not use `stddev_over_time(H[5m])` in place of `histogram_stddev(H)`: `stddev_over_time` operates on float samples over time and **does not compute standard deviation of observations inside native histograms**.

`histogram_stddev` does not replace quantiles for p95/p99 SLOs. Two services with identical mean and stddev can still have very different tail shapes.

## 9. Aggregating Native Histograms: `sum`, `avg`, and Limitations

### 9.1. `sum by(...)`: Merging Distributions

```promql
sum by (job) (
  rate(http_request_duration_seconds{environment="production"}[5m])
)
```

For compatible histogram samples, `sum` adds counts, sums, and aligned bucket populations. When histograms have different yet **convertible** bucket layouts, Prometheus reconciles them onto a compatible layout before summing.

The output is **one histogram per `job`**, representing the pooled distribution across series in the group. `sum by(job)` **does not return a float**; it returns a histogram. To extract mean or quantiles, wrap it in the right function:

```promql
histogram_quantile(
  0.99,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Crucial:** if a group mixes **float samples and histogram samples**, `sum` cannot add incompatible types; the group is dropped with a **warn-level annotation**. Never treat a missing dashboard series as proof a job has zero latency.

### 9.2. `avg by(...)`: Averaging **Histograms** by Element Count

```promql
avg by (job) (
  rate(http_request_duration_seconds[5m])
)
```

`avg` divides the summed histogram by the **number of histogram samples in the group**, producing an unweighted average histogram across sources/replicas. It is **not equivalent** to "mean latency of all requests in the job."

For example, if replica A handled 10 requests and replica B handled 990 requests, `avg` weights both replicas equally; to get the observation-weighted mean across all 1,000 requests, `sum` the histograms first and apply `histogram_avg`:

```promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

Histogram `avg` can suit deliberate scenarios where you want **an equally weighted average across distributions**, yet it is rarely right for fleet-wide p95 or mean over requests.

### 9.3. `count`, `group`, `count_values`, and Sample Types

```promql
# Number of SERIES per job at evaluation time.
count by (job) (http_request_duration_seconds)

# Presence of at least one series per job.
group by (job) (http_request_duration_seconds)
```

`count` and `group` inspect **vector element presence**, not float vs. histogram sample payloads. Thus both work on histogram samples.

**Do not confuse**:

- `count by(job)(H)`: number of **time series/histogram samples** in the group at an instant evaluation.
- `histogram_count(sum by(job)(H))`: total **observations recorded inside the histogram** for the group.

For instance, in a job with three replicas each recording 1,000 requests:

```text
count by(job)(H) = 3
histogram_count(sum by(job)(H)) = 3000
```

If `H = rate(counter_histogram[5m])`, then `histogram_count(sum by(job)(H))` has units of **observations/second** rather than cumulative count.

`count_values` works on histogram samples by serializing histogram values into a string label, though embedding full histogram contents into labels is **unsuitable for production dashboards** because it generates high label diversity and high cardinality/query overhead.

### 9.4. Aggregators That Only Handle Floats

Under current PromQL native histogram rules:

| Aggregator | Native histogram input? | Behavior to remember |
|---|---|---|
| `sum(v)` | **Yes** | Sums compatible histograms; mixed float+hist groups dropped with warning. |
| `avg(v)` | **Yes** | Averages histogram samples; not mean across all observations. |
| `count(v)` | **Yes** | Counts elements/series in vector, not histogram observation count. |
| `group(v)` | **Yes** | Emits group presence signal. |
| `min(v)`, `max(v)` | **Not directly** | Ignores histogram samples with info annotation. |
| `topk(k,v)`, `bottomk(k,v)` | **Not directly** | Ranks float samples only; histograms ignored. |
| `stddev(v)`, `stdvar(v)` | **Not directly** | Processes float samples only. |
| `quantile(φ,v)` | **Not directly** | Quantile **across float elements** of the vector, unlike quantiles **inside a histogram**. |
| `limitk`, `limit_ratio` | Yes in versions enabling those experimental functions | Samples elements regardless of sample type; **does not** rank by latency. |

Therefore:

```promql
# WRONG PURPOSE: topk cannot compare histogram samples directly.
topk(5, rate(http_request_duration_seconds[5m]))

# CORRECT: rank instances by float p99.
topk(
  5,
  histogram_quantile(
    0.99,
    rate(http_request_duration_seconds[5m])
  )
)
```

When querying multiple replicas, decide whether to **rank instances or services** before adding `sum by(...)`. Ranking instances by individual p99 differs from ranking services by pooled p99.

## 10. Arithmetic Operations on Histogram Samples

PromQL distinguishes three combinations:

1. Histogram and **scalar**.
2. Histogram sample and **float sample** via vector matching.
3. Histogram sample and **histogram sample**.

### 10.1. Histogram with Scalar: Scaling Populations

Given a native histogram sample `H`:

| Expression | Valid? | Meaning |
|---|---|---|
| `H * 2` | Yes | Multiplies count, sum, and buckets by 2. |
| `2 * H` | Yes | Same: scales histogram by scalar. |
| `H / 2` | Yes | Divides count, sum, and buckets by 2. |
| `2 / H` | **No** | A histogram cannot be the denominator here. |
| `H + 2` | **No** | Adding a scalar to a histogram is unsupported. |
| `H - 2` | **No** | Subtracting a scalar from a histogram is unsupported. |
| `H % 2`, `H ^ 2` | **No** | Modulo/exponentiation do not apply directly to histogram samples. |

Example:

```promql
# Preserves histogram sample with bucket populations halved.
rate(http_request_duration_seconds[5m]) / 2

# Produces intermediate histogram with count/sum/buckets doubled.
2 * rate(http_request_duration_seconds[5m])
```

**Semantic warning:** multiplying or dividing a histogram by a number **does not convert observation value units**. Multiplying a seconds histogram by 1,000 **does not convert** bucket boundaries from seconds to milliseconds; it multiplies **observation counts in each bucket** rather than stretching the latency axis. To display p95 in ms, compute **float p95 first** and then multiply by 1,000:

```promql
1000 *
histogram_quantile(
  0.95,
  rate(http_request_duration_seconds[5m])
)
```

Multiplying a histogram by a negative scalar produces a **gauge histogram** that may contain negative bucket populations/counts. Use negative histograms only in intermediate expressions with valid semantics; never treat them as physical request counts.

### 10.2. Histogram with Histogram: Only Addition and Subtraction Directly

Two label-matched histogram samples can:

```promql
# Sample-type valid when bucket layouts are compatible.
histogram_a + on (job, instance) histogram_b

histogram_a - on (job, instance) histogram_b
```

`+` adds and `-` subtracts corresponding bucket populations, count, and sum. Adding two counter histograms can yield a counter histogram (mind reset semantics); subtraction always produces a **gauge histogram** because component values can become negative.

These are invalid when **both sides are histogram samples**:

```promql
# Not supported directly between two native histograms:
histogram_a * on (job, instance) histogram_b
histogram_a / on (job, instance) histogram_b
histogram_a % on (job, instance) histogram_b
histogram_a ^ on (job, instance) histogram_b
```

For unsupported pairs, PromQL typically **drops the matched element** and emits an **info-level annotation** instead of auto-converting histograms to floats. Across many series, only **some elements may drop**, so always inspect warnings/infos and compare series counts before and after.

### 10.3. Float Sample with Histogram Sample in Vector Matching

In binary operations across two instant vectors:

- `histogram * float` and `float * histogram` are valid with matching labels.
- `histogram / float` is valid; **the histogram must be on the left**.
- `float / histogram` and other arithmetic operators are unsupported directly.

Example:

```promql
# Suppose service_weight is a float Gauge matching uniquely on job.
rate(http_request_duration_seconds[5m])
  * on (job) group_left
service_weight
```

**Condition:** the right-hand `service_weight` must have **at most one series per job**, not duplicate metadata records. This **scales bucket populations**, rather than directly computing a weighted mean latency. To weight observations, define the distribution formula explicitly.

### 10.4. Do Not "Divide Two Histograms" to Get a Ratio

```promql
# WRONG: / between two histogram samples is unsupported.
successful_request_duration_seconds
/
total_request_duration_seconds
```

If the goal is the ratio of successful requests:

```promql
histogram_count(
  sum by (job) (
    rate(successful_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (job) (
    rate(total_request_duration_seconds[5m])
  )
)
```

Here division operates between **two float vectors** returned by `histogram_count`, giving a valid observation ratio when both histograms are instrumented with a subset/superset relationship, identical units, labels, and windows. If the two metrics lack that relationship, a syntactically valid ratio is still semantically wrong.

## 11. Comparisons, Set/Logic, and Other Operators

### 11.1. Comparing a Histogram Directly Against a Scalar

```promql
# WRONG: histogram samples cannot be compared directly to 0.5 as latency.
http_request_duration_seconds > 0.5
```

A histogram **has no scalar value "0.5 seconds"** to compare against. PromQL does not implicitly compute mean or p95 upon seeing `> 0.5`; the histogram sample is simply dropped per unsupported-comparison rules.

Correct:

```promql
histogram_quantile(
  0.95,
  sum by (job) (rate(http_request_duration_seconds[5m]))
) > 0.5
```

### 11.2. Comparing Two Histogram Samples

Between **two native histograms**, PromQL supports `==` and `!=` to check **equality/inequality of histogram structure and contents** (after label matching). Example:

```promql
histogram_a == on (job, instance) histogram_b
```

Ordering operators `>`, `<`, `>=`, `<=` **have no natural order defined in PromQL for two histogram samples** and are unsupported. To compare whether "service A latency exceeds service B," extract an identically defined **float statistic** from each histogram first, then compare.

Comparing **float vs. histogram** is also invalid; even adding `bool` drops unsupported pairs. `bool` only turns matched, supported comparisons into 1/0 rather than converting types.

### 11.3. Set Operators `and`, `or`, `unless`

```promql
# Filter histogram series to targets currently scraping cleanly:
http_request_duration_seconds
  and on (job, instance)
  (up{job="api"} == 1)
```

`and`, `or`, and `unless` operate on **labels and vector element presence**, not sample arithmetic. Therefore set operators work seamlessly with **float and histogram samples**, given valid label matching.

For instance, `and` keeps the left-hand histogram sample whenever at least one right-hand element matches. It **does not turn the histogram into a float** or expand buckets into separate time series.

Note: `up{job="api"}` reflects scrape job labels that may differ from the histogram metric; verify `job`, `instance`, `cluster`, and `namespace` labels before writing `on(...)`.

### 11.4. Unary Minus Operator

```promql
-rate(http_request_duration_seconds[5m])
```

Unary minus negates every bucket population, count, and sum, producing a **gauge histogram**. This can be useful for intermediate transformations, yet negative histogram counts do not represent physical request counts. Never use it to "invert request time" or convert seconds to milliseconds.

### 11.5. Histogram Trim Operators (Advanced, Version-Dependent)

Current PromQL documentation also defines **histogram trim operators** for native histograms:

| Operator | Meaning |
|---|---|
| `H </ threshold` | Trim upper: removes observations **above** threshold from the histogram. |
| `H >/ threshold` | Trim lower: removes observations **below** threshold from the histogram. |

Illustrative examples:

```promql
# Retain the distribution portion with observations at most 0.3 seconds.
rate(http_request_duration_seconds[5m]) </ 0.3

# Retain the distribution portion with observations from 0.3 seconds upward.
rate(http_request_duration_seconds[5m]) >/ 0.3
```

These operators take a **histogram on the left** and a **float threshold on the right**; when the threshold lands inside a bucket, trimming **interpolates** and adjusts the sum approximately. Do not confuse histogram trimming with `histogram_fraction`: trimming **returns a histogram**, whereas fraction **returns a float ratio**.

Because this is an advanced, version- and backend-dependent feature, verify with `promtool` and your actual query engine that `</` and `>/` tokens are supported before using them in production.

## 12. Over-Time Functions on Histograms and Ignored Cases

Not every `*_over_time` function knows how to interpret a structured histogram sample. Distinguish **fetching histogram snapshots** from **computing statistics over float series across time**.

| Function | Histogram data? | Result |
|---|---|---|
| `count_over_time(H[5m])` | Yes | Float: **sample count** in the window (not observations). |
| `present_over_time(H[5m])` | Yes | Float 1 if series has at least one sample in the window. |
| `first_over_time(H[5m])` | Yes | First sample (can be a histogram). |
| `last_over_time(H[5m])` | Yes | Last sample (can be a histogram). |
| `sum_over_time(H[5m])` | Yes when samples share compatible types | Histogram equal to **sum of histogram snapshots**; not new request count. |
| `avg_over_time(H[5m])` | Yes when samples share compatible types | Histogram averaged across **sample timestamps**. |
| `min_over_time(H[5m])`, `max_over_time(H[5m])` | Not directly | Histogram samples ignored; does not auto-find "min/max histogram." |
| `quantile_over_time(0.95,H[5m])` | Not directly | Processes **float samples over time** only; does not extract observation p95 from histograms. |
| `stddev_over_time(H[5m])` | Not directly | Not equivalent to `histogram_stddev(H)`. |

Examples:

```promql
# Number of histogram samples Prometheus recorded in 5 minutes:
count_over_time(http_request_duration_seconds[5m])

# Observations/s from a Counter histogram:
histogram_count(rate(http_request_duration_seconds[5m]))

# WRONG PURPOSE: never use quantile_over_time on a histogram-only range:
quantile_over_time(0.95, http_request_duration_seconds[5m])

# CORRECT: p95 of observed request durations in the window:
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

`sum_over_time(H[5m])` over **cumulative counter histogram snapshots** sums repeated cumulative totals, so it **never equals** new requests over five minutes. To count new observations, use `histogram_count(increase(H[5m]))`.

### 12.1. Mixing Float/Histogram **Within the Same Range**

Suppose a time series switches sample type during a migration:

```text
12:00:00 → float sample
12:00:15 → float sample
12:00:30 → native histogram sample
12:00:45 → native histogram sample
```

When `rate(metric[1m])` encounters **both floats and histograms** inside the window, Prometheus cannot treat them as a single Counter type; that range element is **dropped from output**, emitting a **warn-level annotation**. The same applies to `increase` and `delta`.

`irate`/`idelta` inspect only the **last two samples**, so if both recent samples are histograms, they can still evaluate even with older float samples in the range. Yet if the last two samples include one float and one histogram, the series is dropped with a warning.

**Action:** pinpoint when the sample type transition occurred; query short windows holding only one sample type; and ensure dashboards distinguish classic and native series cleanly during migration. Never slap `or` indiscriminately to hide sample-type transitions without deciding on a canonical source.

### 12.2. Mixing Float/Histogram **Within the Same Aggregation Group**

```promql
sum by (job) (
  rate(http_request_duration_seconds[5m])
)
```

If group `job="api"` has one replica returning a **float** and another returning a **histogram** at the same evaluation timestamp, `sum` cannot add the two types. **The entire result group is dropped** with a warning, while other job groups can still return results.

`avg by(job)` shares the same restriction. Distinguish this from `histogram_avg`: `histogram_avg` takes the mean **inside each histogram sample**, whereas the `avg` aggregator averages vector elements.

### 12.3. Different Functions Ignore Floats or Histograms Differently

| Case | Behavior to remember |
|---|---|
| `histogram_count/sum/avg` given float samples | Ignores float samples, omits from output. |
| `min/max/topk/bottomk` given histogram samples | Ignores histograms; may emit **info annotation**. |
| `rate` over a range mixing float and histogram | Drops that series range, **warn annotation**. |
| `avg_over_time/sum_over_time` over mixed float/hist range | Drops that series range, **warn annotation**. |
| `count_over_time` over a mixed range | Counts samples regardless of sample type. |
| `deriv` over histogram-only range | Returns nothing from histograms; computes slope on valid float samples only. |

An HTTP/API query returning `"status":"success"` can still carry **warnings/infos** and an output vector missing many elements. In production monitoring, **always inspect annotations**, not merely `status="success"`.

## 13. Bucket Schemas and Operation Compatibility

Native histograms can use **standard exponential buckets** or **custom bucket boundaries (NHCB)**. Not all bucket layouts can be merged.

### 13.1. When Does Prometheus Reconcile Buckets Automatically?

Suppose two replicas measure request duration with different exponential bucket resolutions:

```text
Replica A: high-resolution exponential schema
Replica B: lower-resolution exponential schema
```

Prometheus can convert them into a common compatible layout by **merging adjacent buckets** to run `sum` or matching binary operations. That is why you can write:

```promql
sum by (job) (rate(http_request_duration_seconds[5m]))
```

without manually matching individual `le` boundaries as in classic histograms.

However, when layouts are **incompatible** (such as certain combinations of differing custom boundaries that cannot reconcile), affected series or groups can be **dropped** and PromQL emits a **warn-level annotation**.

### 13.2. Two Separate Questions: Schema vs. Semantics

**Schema compatibility** only means data can be combined mathematically under a shared bucket layout. It does not guarantee:

- Both histograms measure the same observation type or use the same units.
- Neither source double-counts the same request.
- The `job` label separates staging from production.
- Interpolated p99 meets precision needs near a tight SLO boundary.

Always verify **both business semantics** and **structural reconciliation** when merging histograms.

### 13.3. Never Work Around Layouts by Computing Quantiles First and Summing

Anti-pattern:

```promql
# WRONG PURPOSE: adding individual p95s keeps seconds units yet is meaningless.
sum by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds[5m])
  )
)
```

This is not a valid workaround for incompatible bucket layouts. Summing quantiles **cannot** reconstruct the pooled distribution. Fix the instrumentation/bucket layout or keep separate distributions instead of summing quantiles.

## 14. API: Identifying Native Histograms and Reading Warnings/Infos

### 14.1. Instant Query

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=http_request_duration_seconds{job="api"}'
```

When the datasource holds native histograms and the engine returns a histogram sample, `data.resultType="vector"` uses the **`histogram`** field for that element instead of a float `value`.

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "http_request_duration_seconds",
          "job": "api",
          "instance": "api-1:8080"
        },
        "histogram": [
          1764590400,
          {
            "count": "1000",
            "sum": "180",
            "buckets": [
              [0, "0", "0.1", "500"],
              [0, "0.1", "0.3", "400"],
              [0, "0.3", "1", "100"]
            ]
          }
        ]
      }
    ]
  }
}
```

**Illustrative JSON structure**, not a live sample from a server. Bucket layout, boundaries, values, and timestamp merely depict the response shape; real outputs reflect your exact schema and data.

Key points:

- `count` = observation count.
- `sum` = sum of observed values.
- `buckets` = buckets with explicit bounds and **per-bucket** counts, unlike cumulative classic `_bucket` series.
- Elements carrying histogram samples use `histogram` rather than `value`.

### 14.2. Range Query

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_request_duration_seconds{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

`resultType="matrix"` results contain `histograms` (an array of `[timestamp, histogram]` pairs) instead of `values` (float samples). If a series changes sample type mid-range, a matrix element may contain **both** `values` and `histograms`, with **at most one sample type at any single timestamp**.

When debugging migrations, never parse responses solely via `.data.result[].values[]` and assume data is missing. Check `histograms` too.

### 14.3. Reading `warnings` and `infos` in the API Response

```bash
curl -fsSG 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_request_duration_seconds[5m]))'
```

The Prometheus API can return response-level fields such as:

```json
{
  "status": "success",
  "warnings": ["Example: series dropped due to incompatible sample types or bucket layouts"],
  "infos": ["Example: histogram samples ignored by float-only operator"],
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

This is an **illustrative model**, not verbatim Prometheus messages. In production, read the **actual** messages from the API/datasource to distinguish:

- **Warn-level:** e.g., mixed float/hist in `rate` or `sum`; incompatible histogram layouts.
- **Info-level:** operators dropping unsupported histogram samples; notes on quantile accuracy/monotonicity fixes.
- **No annotations:** can still return an empty vector due to wrong selectors, targets lacking the metric, insufficient samples in the window, or data outside retention.

In Grafana, inspect **Query Inspector** or query the API directly when a panel goes blank. Different frontends/backends may surface warnings differently.

### 14.4. Stepping Through Queries During Debugging

```promql
# 1. Does the base native metric exist?
http_request_duration_seconds{job="api"}

# 2. Does the window contain enough samples?
count_over_time(http_request_duration_seconds{job="api"}[5m])

# 3. Does Counter rate return valid histograms?
rate(http_request_duration_seconds{job="api"}[5m])

# 4. Are observation rates/second sensible?
histogram_count(
  rate(http_request_duration_seconds{job="api"}[5m])
)

# 5. Does grouping drop any series?
sum by (job) (
  rate(http_request_duration_seconds{job="api"}[5m])
)

# 6. Do quantiles/means return float values?
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

If step 1 returns data yet step 3 is empty, inspect sample-type transitions, Counter/Gauge flavor, scrape gaps, and warnings. If step 3 succeeds yet step 5 drops a job, inspect bucket layouts and mixed float/hist types in the group; if step 5 yields histograms yet step 6 returns `NaN`, check for zero observations or unusual quantile inputs.

## 15. Classic → Native Migration and NHCB

### 15.1. Do Not Treat `_bucket` as a Native Histogram

Classic metrics typically expose:

```text
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

Native histograms are queried by **base metric name**:

```promql
http_request_duration_seconds
```

Seeing `_bucket` indicates **classic float bucket series**; it does not mean native histograms are being ingested. When an exporter emits both classic and native concurrently, Prometheus may hold **both representations**; avoid **double counting** by miscombining them in queries.

### 15.2. Native Histogram with Custom Boundaries (NHCB)

Some pipelines convert classic histograms into **Native Histograms with Custom Bucket boundaries (NHCB)**. Once ingested as **native histogram samples**, you can query:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

instead of querying `_bucket{le=...}`. However, NHCB keeps custom boundaries, so verify whether differing custom layouts across sources can reconcile during aggregation. Incompatible custom boundaries cannot always merge cleanly.

### 15.3. Upgrading Across Versions and Storage Backends

When upgrading, verify:

1. Does instrumentation/client library emit native histograms or classic only?
2. Is the scrape protocol / Content-Type accepted by Prometheus?
3. Do Prometheus version, feature flags, and storage backend support native histogram ingestion?
4. Do remote write, federation, and query frontends preserve full histogram samples?
5. Are PromQL queries still referencing classic `_bucket` and `le`?
6. Are recording rules updated so classic and native are not double-counted?
7. Do time windows straddling the migration mix floats and native histograms?
8. Can bucket layouts across services/replicas aggregate cleanly?

For OpenTelemetry, distinguish **explicit bucket histograms** from **exponential histograms**. Mapping to classic, NHCB, or native exponential histograms depends on the exporter, collector, and backend.

Never assume every Prometheus version uses the exact same feature flags; native support and configuration have evolved across releases. Use this checklist to verify your actual deployment.

## 16. Dashboards, Recording Rules, and Alerting Rules with Native Histograms

### 16.1. Four Panels with Distinct Operational Meanings

Suppose a system instruments a native counter histogram `http_request_duration_seconds` with labels `job`, `instance`, and `environment`, counting each request once.

| Panel | Question | Core PromQL |
|---|---|---|
| Throughput | How many requests/second? | `histogram_count(sum by(job)(rate(H[5m])))` |
| Average latency | Mean seconds per request? | `histogram_avg(sum by(job)(rate(H[5m])))` |
| p95 latency | 95% of requests fall below what mark? | `histogram_quantile(0.95,sum by(job)(rate(H[5m])))` |
| Good fraction | What fraction of requests are ≤300 ms? | `histogram_fraction(-Inf,0.3,sum by(job)(rate(H[5m])))` |

In this table, `H` is shorthand for your real metric name; **there is no automatic PromQL macro `H`**. Substitute the actual expression or recording rule when copying into dashboards.

### 16.2. Recording Rule for Per-Job Rate Histograms

If multiple dashboards repeatedly run `sum by(job)(rate(H[5m]))`, record the **aggregated rate histogram** once:

```yaml
groups:
  - name: native-histogram-distribution.rules
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds{
              environment="production"
            }[5m])
          )

      - record: job:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            job:http_request_duration_seconds:rate5m
          )

      - record: job:http_request_duration_seconds:good_fraction_5m
        expr: |
          histogram_fraction(
            -Inf, 0.3,
            job:http_request_duration_seconds:rate5m
          )
```

**Meaning of each rule:**

- The first rule stores a **native histogram sample** (not just a float) when the query engine and storage support recording histograms.
- The p95 rule stores **float seconds** from `histogram_quantile`.
- The `good_fraction` rule stores a **0–1 float fraction** from `histogram_fraction`.

Recording histograms reduces repeated downstream computation yet adds TSDB storage cost. Keeping both aggregated histograms and raw series increases storage; balance against long-term query needs and retention policies.

If environments must remain separated, do not drop `environment` unintentionally. The rule above filters explicitly for `production`, so rule names or labels must state that scope clearly when multiple sources exist. For all environments, use `sum by(job,environment)` instead of merging them together.

### 16.3. Alerting on p95 Latency Exceeding 500 ms

```yaml
groups:
  - name: api-latency.rules
    rules:
      - alert: ApiP95LatencyHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (job) (
                rate(http_request_duration_seconds{
                  environment="production"
                }[5m])
              )
            ) > 0.5
          )
          and on (job)
          (
            histogram_count(
              sum by (job) (
                rate(http_request_duration_seconds{
                  environment="production"
                }[5m])
              )
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High p95 latency on job {{ $labels.job }}"
          description: "p95 > 500 ms with traffic > 1 request/second."
```

The left side checks p95 (in **seconds**); the right side enforces a minimum-traffic guard to prevent noise when requests are scarce. `1` request/second is illustrative only—tune to your system and SLO. `for: 10m` requires the condition to persist continuously across rule evaluations.

**Do not** use:

```promql
# WRONG: a histogram is not a float latency to compare against 0.5.
http_request_duration_seconds > 0.5
```

Production SLO alerting usually pairs multi-window burn rates with error budgets; this example simply demonstrates **converting a histogram to a float before threshold comparison**.

### 16.4. Alerting on Slow Request Fraction by Threshold

```promql
1 -
histogram_fraction(
  -Inf,
  0.3,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
> 0.01
```

This condition estimates **more than 1% of requests slower than 300 ms**; it differs slightly from "p99 > 300 ms" in edge cases and remains subject to bucket interpolation error. Combine with a minimum-traffic condition and an appropriate `for` clause.

### 16.5. Top 5 Services with Highest p99

```promql
topk(
  5,
  histogram_quantile(
    0.99,
    sum by (job) (
      rate(http_request_duration_seconds{
        environment="production"
      }[5m])
    )
  )
)
```

`topk` receives **float p99 values**, making it valid. In a **range query**, Top 5 membership **is re-selected at every evaluation timestamp**, so graphs can show **more than five lines** as service rankings shift. Use an **instant query** table for a current ranking, or pin series explicitly if you want a fixed set of five services.

### 16.6. Validating Rules Files

```bash
promtool check rules /etc/prometheus/rules/native-histogram.yml
```

Once declared under `rule_files`, reload Prometheus and verify the Rules/Alerts page, recorded metric series, evaluation duration, warnings/infos, and generated series counts. **Examples do not mean rules have already been executed or verified on your own server.**

## 17. Query Cost, Bucket Resolution, and Cardinality

### 17.1. Fewer Series Does Not Mean Zero Cost

Conceptual comparison:

- **Classic:** each label set has multiple float `_bucket{le}` series plus `_sum` and `_count`.
- **Native:** each label set has one histogram series, yet each sample holds **many bucket populations** and schema metadata.

Native histograms can reduce series cardinality relative to classic histograms with many `le` buckets, yet **bytes/sample, compression, CPU, remote write, and query cost** still scale with schema/bucket resolution, populated bucket counts, and series count.

If a metric carries `user_id` or `request_id` changing on every request, native histograms **do not fix** label cardinality explosion. Continue using bounded label dimensions such as `route="/orders/{id}"` instead of URLs containing raw IDs.

### 17.2. Bucket Resolution Governs Precision

Higher bucket resolution captures finer distribution detail at the cost of higher storage and CPU. Coarser layouts cost less yet widen interpolation error around SLO thresholds for p95 and fractions.

Things to manage:

1. Pick bucket resolution aligned with observation units and SLO tolerances.
2. Account for ingest and remote-write overhead of native histograms across high series counts.
3. When aggregating across replicas, ensure bucket layouts remain compatible.
4. Validate p95/p99 and fractions against known test distributions when high accuracy matters.
5. Never expect lowering Grafana query `step` to increase underlying bucket resolution.

### 17.3. Common Expensive Queries

```promql
histogram_quantile(
  0.99,
  sum by (job, route) (
    rate(http_request_duration_seconds[5m])
  )
)
```

If `route` has thousands of distinct values, the engine must `rate` and merge huge numbers of histogram samples and output many p99 series. Wrapping in `topk(5,...)` shrinks **output** series count, yet the engine still computes every candidate series first. Use route templates, tight selectors, recording rules, and sensible steps over long history ranges.

### 17.4. When to Run Classic and Native Side by Side

During migration, you can temporarily run both representations with clear goals and verification:

- Compare quantiles and fractions between both formats over identical windows.
- Compare volume, CPU/bytes, and query latency.
- Never sum classic buckets and native samples as if they measured separate request pools.
- Set a clear cutover point for dashboards/recording rules and a rollback plan.
- Verify every pipeline hop supports storing and forwarding native histograms.

Leaving both formats running permanently imposes redundant ingestion overhead and confuses operators.

## 18. Common Errors and Troubleshooting Sequence

| Symptom | Possible cause | Check / fix |
|---|---|---|
| `histogram_quantile` empty on base metric name | Base metric has no native histogram; only classic `_bucket` exists | Inspect API response, exposition, ingestion. Use classic query with `le` if needed. |
| Classic query using `sum by(job)` returns `NaN` | Dropped `le` before `histogram_quantile` | Use `sum by(job,le)(rate(..._bucket[5m]))`. |
| Native query using `sum by(job,le)` gives odd results | Native histograms do not use `le` for buckets | Use `sum by(job)(rate(base_metric[5m]))`. |
| `topk(5, rate(H[5m]))` drops histograms | `topk` ranks float samples only | Convert `H` to float p95/mean/count/fraction first. |
| `H > 0.5` returns no histogram series | Comparing histogram directly to scalar is invalid | Apply `histogram_quantile`/`histogram_avg` before comparing. |
| `H / H` returns nothing | Direct division between two histogram samples unsupported | Extract float `histogram_count`/`histogram_sum` per question. |
| `2 / H` returns nothing | Scalar/histogram division requires histogram on the left | Use `H / 2` if scaling populations. |
| `sum by(job)(rate(H[5m]))` drops one job group | Mixed float/hist in group or incompatible bucket layouts | Inspect API warnings, sample types, replicas, schemas. |
| `rate(H[5m])` loses a series post-deploy | Range contains both float and histogram during migration, or too few samples | Query at specific timestamp, shorten window, read warnings. |
| `histogram_avg` returns `NaN` or non-finite | Likely zero new observations or anomalous data | Check `histogram_count(rate(H[5m]))` and raw samples. |
| Per-replica p95 differs from pooled p95 | Distributions/volumes vary across replicas | Run `sum by(job)(rate(H[5m]))` before `histogram_quantile`. |
| p95 shifts after schema change | Interpolation depends on bucket resolution/layout | Review schema changes and SLO precision needs. |
| Fraction unexpectedly <100% with ±Inf | Likely `NaN` observations under schema rules | Check histogram spec and warnings/infos. |
| `count(H)` vs. `histogram_count(H)` differ wildly | One counts series; the other counts observations | Match function to the intended concept and unit. |
| `sum_over_time(H[5m])` yields huge count | Summing cumulative Counter snapshots repeatedly | Use `histogram_count(increase(H[5m]))` for new observations. |
| Grafana fails to plot raw native histograms | Visualization/datasource does not render structured samples directly | Query `histogram_count/avg/quantile/fraction` to floats first. |
| Query runs yet panel hides warnings | Frontend suppresses or summarizes infos/warnings | Query HTTP API directly; check payload and version. |
| Query too slow despite Top 5 limit | Engine still evaluates all matching input histograms | Constrain labels, aggregate properly, use recording rules and sensible steps. |

### 18.1. Seven-Step Debugging Workflow

1. **Identify metric name and type:** native base metric or classic `*_bucket`? Counter or Gauge sample?
2. **Inspect raw samples:** does instant query return `histogram` or float `value`? What do range `histograms`/`values` show?
3. **Check window coverage:** does `count_over_time(H[window])` show at least two samples for `rate`/`increase`?
4. **Rate first:** run `rate(H[5m])` per series; inspect reset behavior, mixed-sample warnings, and scrape gaps.
5. **Aggregate second:** run `sum by(job)` over rated histograms; verify compatible bucket layouts and sample types.
6. **Convert to float:** inspect `histogram_count`, `histogram_avg`, `histogram_quantile`, `histogram_fraction`; check units, sample count, and `NaN`.
7. **Cross-check dashboards/rules:** verify selectors, step, `env/cluster/instance`, recording rules, and API warnings/infos without ignoring dropped series.

### 18.2. Self-Verification Query Suite

```promql
# How many native histogram series per job?
count by (job) (http_request_duration_seconds)

# Raw sample count per histogram series in 5 minutes?
count_over_time(http_request_duration_seconds[5m])

# New observation rate per individual series?
histogram_count(rate(http_request_duration_seconds[5m]))

# Service-wide observations/s per job?
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# Mean latency in seconds (whole job)?
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# p95 latency in seconds (whole job)?
histogram_quantile(
  0.95,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)

# Good fraction at most 300 ms?
histogram_fraction(
  -Inf, 0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

## 19. Worked Practice Exercises

**Context:** a service is instrumented with a native counter histogram named `http_request_duration_seconds`. Labels include `job`, `instance`, and `route`; all durations are in **seconds**. Unless stated otherwise, assume clean scraping, compatible histogram layouts, and no mixed sample types.

### 19.1. Exercise 1 — Given Count and Sum, Compute Mean

A window has 1,000 observations with a total duration of 180 seconds. What is the mean latency?

**Answer:** `180 / 1000 = 0.18` seconds = **180 ms**. In PromQL:

```promql
histogram_avg(rate(http_request_duration_seconds[5m]))
```

or `histogram_sum(rate(H[5m])) / histogram_count(rate(H[5m]))` substituting your real metric for `H`. **Never** conclude p95 is also 180 ms.

### 19.2. Exercise 2 — Valid Throughput from Native Counter

New observations over five minutes equal 600 at a roughly steady rate. Roughly what value does `histogram_count(rate(H[5m]))` return?

**Answer:** **2 observations/second** (`600 / 300`), noting live `rate` handles resets and extrapolates to sample timestamps. For the **whole job**:

```promql
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

### 19.3. Exercise 3 — Native p95 by Service

Write p95 duration per `job` across multiple `instance` replicas.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

No `le` label is needed because this is a native histogram.

### 19.4. Exercise 4 — How Does Classic p95 Differ?

Suppose the metric is a **classic histogram** instead. Rewrite Exercise 3.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`le` denotes classic bucket upper bounds and **must be preserved** in aggregation.

### 19.5. Exercise 5 — Pooled Mean Across Two Replicas

Replica A recorded 10 observations totaling 1 second; replica B recorded 990 observations totaling 495 seconds. What is the mean across all requests?

**Answer:** `(1+495)/(10+990) = 0.496` seconds. Do not take the unweighted mean `(0.1+0.5)/2 = 0.3` because observation counts differ.

PromQL:

```promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

### 19.6. Exercise 6 — Fraction and SLO-Violating Request Rate

`histogram_fraction(-Inf,0.3,H)` returns `0.992`, where `H` is the service-aggregated rate histogram. What can you conclude?

**Answer:** roughly **99.2% of observations had duration at most 300 ms**; the exceedance ratio is roughly **0.8%** (`1 − 0.992 = 0.008`). To find slow requests **per second**, multiply the bad fraction by `histogram_count(H)`:

```promql
(
  1 - histogram_fraction(
    -Inf, 0.3,
    sum by (job) (rate(http_request_duration_seconds[5m]))
  )
)
*
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
```

The result remains an estimate due to boundary interpolation if the threshold misses a bucket edge.

### 19.7. Exercise 7 — Valid Histogram–Scalar Operations

Identify valid operations between histogram sample `H` and scalar `2`:

```text
H * 2
2 * H
H / 2
2 / H
H + 2
H ^ 2
```

**Answer:** **the first three** are valid (`H*2`, `2*H`, `H/2`). The remaining three are unsupported for histogram–scalar pairs. Scaling bucket populations **does not convert seconds boundaries to milliseconds**.

### 19.8. Exercise 8 — Histogram–Histogram Operations

When two histogram samples match labels and have compatible bucket layouts, which operators are supported directly: `+`, `-`, `*`, `/`?

**Answer:** only **`+` and `-`**. `-` returns a gauge histogram; `+` on counter histograms requires attention to resets/counter flavor, especially when merging replicas. To merge Counter distributions by job, normally run **`rate` first, then `sum`**.

### 19.9. Exercise 9 — Why Is `topk(5,H)` Empty?

`H` is an instant vector containing only native histogram samples. Why doesn't `topk(5,H)` return the histograms with the highest p99?

**Answer:** `topk` processes **float samples only**. Extract a comparable float first, e.g.:

```promql
topk(
  5,
  histogram_quantile(
    0.99,
    rate(http_request_duration_seconds[5m])
  )
)
```

This ranks Top 5 **series by p99**, not necessarily Top 5 **services** unless replicas are aggregated first.

### 19.10. Exercise 10 — `count` vs. `histogram_count`

Job `api` has 3 histogram series, each holding 1,000 cumulative observations. What are `count by(job)(H)` and `histogram_count(sum by(job)(H))` respectively?

**Answer:** `3` time series and `3000` observations. These measure two completely different things. If `H=rate(counter_hist[5m])`, then `histogram_count(H)` measures observations **per second**, not cumulative counts.

### 19.11. Exercise 11 — Mixing Float/Histogram in the Same Window

A series has raw samples `float, float, native histogram, native histogram` over 1 minute due to migration. What happens when running `rate(metric[1m])`?

**Answer:** the range contains **mixed sample types**; `rate` drops that series from output and emits a **warn-level annotation**. When the last two samples are both native histograms, `irate` may still evaluate per two-sample rules, provided it is a Counter histogram with fresh data.

### 19.12. Exercise 12 — Mixing Float/Histogram in Aggregation

Within one `job`, two replicas of the same metric emit float and histogram samples respectively. What happens to:

```promql
sum by (job) (some_metric)
```

**Answer:** that `job` group **cannot sum two incompatible sample types**, so the output element is dropped with a **warn-level annotation**. Inspect member series, sample types, and migration state. Never "fix" this by switching to `max` arbitrarily, as `max` handles floats only and silently ignores histograms.

### 19.13. Exercise 13 — Does `quantile_over_time` Compute Histogram p95?

```promql
quantile_over_time(0.95, http_request_duration_seconds[5m])
```

**Answer:** no. This processes **float samples over time** rather than reading native histogram buckets to compute observation p95. Use:

```promql
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
```

### 19.14. Exercise 14 — Histogram Count Rate vs. Histogram Sum Rate?

A native counter histogram measures request duration in seconds. Between:

```promql
histogram_count(rate(http_request_duration_seconds[5m]))

histogram_sum(rate(http_request_duration_seconds[5m]))
```

which returns **requests/s**?

**Answer:** `histogram_count(rate(...))` returns observations/second. `histogram_sum(rate(...))` returns **total cumulative latency seconds per wall-clock second**, neither mean latency nor requests/s.

### 19.15. Exercise 15 — Version Differences and Trim Operators

A PromQL-compatible backend throws a parse error on `H </ 0.3`, yet `histogram_count` and `histogram_quantile` work fine. Does that mean native histograms are unsupported?

**Answer:** no. **Histogram trim operators** have varying support across versions and backends. An engine may support native histograms and core functions without supporting `</`/`>/`. Check your backend's version and capabilities, and use `histogram_fraction`/`histogram_quantile` when they answer your operational question.

### 19.16. Exercise 16 — Assessing p95 Precision

Two replicas measure request latency with different bucket-layout resolutions. Pooled p95 post-migration differs from pre-migration p95. Can you conclude application latency shifted by that exact delta?

**Answer:** no. p95 is an **estimate from buckets** that shifts when schemas, resolutions, or interpolation rules change. Compare against raw/ground-truth data if available, and check bucket layouts and comparison windows before attributing differences to application performance.

### 19.17. Exercise 17 — Raw Native Histogram Response Has No `values`

An API script reads only `.data.result[].values[]`. After switching to native histograms, the script reports "no data." Where is the bug?

**Answer:** native histogram range responses use **`histograms`**, whereas float responses use `values`. Parse both fields and inspect `warnings` and `infos` before concluding scraping or ingestion failed.

### 19.18. Exercise 18 — Writing a Sample-Type-Safe Alert

Write PromQL checking **p95 latency per job > 0.5 seconds**, evaluated only for jobs with **over 1 request/second**.

**Solution:**

```promql
(
  histogram_quantile(
    0.95,
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 0.5
)
and on (job)
(
  histogram_count(
    sum by (job) (rate(http_request_duration_seconds[5m]))
  ) > 1
)
```

Both left and right sides are float instant vectors keyed by `job`, so set filtering via `and on(job)` works cleanly. This is only the condition expression; operational alerts still need `for`, severity, runbook actions, SLO context, and live validation.

### 19.19. Self-Guided Prometheus Lab

1. Confirm a real native histogram exists in your TSDB or lab environment; never test against classic `*_bucket` and conclude native functions are broken.
2. Run an instant query on the base metric and verify the response includes the `histogram` field.
3. Run `count_over_time(H[5m])` to verify sample count alongside `up` and scrape interval.
4. Run `rate(H[5m])`, followed by `histogram_count(rate(H[5m]))` and `histogram_sum(rate(H[5m]))`.
5. Compute `histogram_avg(rate(H[5m]))` and cross-check against `histogram_sum / histogram_count`.
6. Compare `histogram_quantile(0.50,...)`, `histogram_quantile(0.95,...)`, and `histogram_quantile(0.99,...)`, remembering they are **estimated quantiles**.
7. Adjust `histogram_fraction(-Inf,0.2,...)` to `0.3` and explain why the good fraction shifts.
8. Merge instances with `sum by(job)(rate(H[5m]))` and verify p95, mean, and service throughput.
9. Test a **valid** operator like `H / 2` and an **invalid** one like `H + 2` in the lab; observe infos/warnings.
10. Compare identical time windows between classic and native during a migration, checking schema/bucket resolution.
11. Build a Grafana panel displaying p95, good fraction, mean, and throughput, verifying display units (s, ms, %, req/s).
12. For alert testing, use simulated/lab branches to test zero counts, `NaN` p95, and missing raw samples.

**Completion criteria:** explain **histogram samples** vs. floats, apply **rate → sum → histogram function**, distinguish count/sum/avg/quantile/fraction, recognize unsupported operators, read warnings/infos, and explain p95/fraction bounds when bucket layouts change.

## 20. Retention Checklist

- [ ] Know whether the metric is **classic float buckets** or **native histogram samples**; never put `le` inside native `sum by(job)`.
- [ ] For **counter histograms**, run `rate` before `sum` to handle per-series Counter resets.
- [ ] `histogram_count` counts **observations**, distinct from `count` counting **series**.
- [ ] `histogram_sum` gives total observation sum; `histogram_avg` returns **sum/count** in the original observation unit.
- [ ] `histogram_quantile(φ,H)` returns an **estimated quantile** via bucket interpolation; never sum or average per-replica p95s for service p95.
- [ ] `histogram_fraction(lower,upper,H)` returns a **0–1 fraction** (multiply by 100 for %); thresholds between bucket edges incur interpolation error.
- [ ] `histogram_stddev` and `histogram_stdvar` measure spread within a histogram, distinct from `*_over_time` over float samples.
- [ ] `sum` and `avg` aggregators handle compatible native histograms, yet **mixed float/hist in one group** drops the group with a warning.
- [ ] `topk`, `bottomk`, `min`, `max`, and `quantile` aggregators **do not compare histogram samples directly**; extract meaningful float statistics first.
- [ ] For histogram–scalar: `H * c`, `c * H`, and `H / c` work; **`c / H` is unsupported**.
- [ ] For histogram–histogram: `+` and `-` work for compatible layouts; `==`/`!=` test equality, while ordering comparisons are unsupported.
- [ ] Label-matching set operators `and`/`or`/`unless` work directly on histogram samples without converting to float.
- [ ] Trim operators `</`/`>/` and newer capabilities require version/backend verification before use.
- [ ] When queries drop series, inspect **both `warnings` and `infos`**, sample types, mixed-type windows, and bucket schema compatibility.
- [ ] When reading API responses: `value`/`values` hold floats; `histogram`/`histograms` hold native histograms.
- [ ] Native histograms can reduce series compared to multi-bucket classic histograms, yet do not fix label cardinality or ingest/remote-write budgets.
- [ ] Dashboards and alerts explicitly state **units**, **windows**, **minimum traffic**, **SLO thresholds**, **schema resolution**, and **group/cluster scope**.

## 21. Official References

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `delta`, `idelta`, `histogram_avg`, `histogram_count`, `histogram_sum`, `histogram_fraction`, `histogram_quantile`, `histogram_stddev`, `histogram_stdvar`, and over-time functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic/comparison/set operators on histograms, `sum`/`avg` aggregators, `topk`, scalar ordering, and histogram trim operators.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, counter/gauge histograms, bucket layout reconciliation, and time semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `histogram`/`histograms` response shapes, `warnings`/`infos`, instant/range queries, and reading native samples.
- [Prometheus — Native Histogram specification](https://prometheus.io/docs/specs/native_histograms/): sample layout, bucket schemas, layout conversion, counter/gauge flavors, and compatibility requirements.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket interpolation precision, mean/quantile calculation, classic/native/NHCB, and choosing distribution metrics.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing aggregated histogram/float expressions and evaluation intervals.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, annotations, and alert evaluation.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): unit/label conventions and cardinality control.
