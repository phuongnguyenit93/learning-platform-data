# quantile(), histogram, and Limits of Percentile Aggregation

> **Chapter:** Advanced Flux (2.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Analyze metric distributions in InfluxDB OSS 2.x Flux using `quantile()` and `histogram()`. This lesson explains exact vs. estimated quantiles, bucketing, computing p95/p99 per service and time window, combining histograms, and the limits of aggregating percentiles across multiple groups or time intervals.

## 1. Why Is Distribution Analysis Needed?

An API with an average latency of 80 ms might sound healthy. However, if 5% of requests take over 900 ms, users still perceive the system as slow. A sensor with a mean temperature of 65 °C may have experienced spikes up to 110 °C. A dashboard showing only the mean hides the tail of the distribution and rare but critical cases.

Aggregates like mean, min, max, and count answer different questions. **Quantiles** answer where a value sits within a distribution. **Histograms** describe observation counts across value intervals and preserve the shape of the distribution at a chosen resolution.

For example:

- **p50** describes the median: half of all observations fall at or below this value.
- **p95** indicates the threshold at or below which roughly 95% of observations fall.
- **p99** helps reveal the very slow tail of latency.
- **Histogram** shows request counts in intervals such as 0–10 ms, 10–25 ms, 25–50 ms, 50–100 ms, and higher buckets.

After completing this lesson, learners will be able to:

- Distinguish percentiles/quantiles from mean and max.
- Write Flux `quantile()` queries for a single table, multiple groups, and per time window.
- Choose between t-digest estimation and exact methods based on requirements.
- Understand the `q`, `method`, and `compression` parameters.
- Build histograms from fixed bucket boundaries, read bucket counts, and estimate quantiles from histograms.
- Compare distributions across services, hosts, sites, and time intervals.
- Explain why you cannot average p95 values to obtain a system-wide p95.
- Choose which data to retain so distributions can be rolled up without invalid assumptions.
- Evaluate error, sample size, bucket width, and storage/query cost.
- Recognize the Flux scope of OSS 2.x and differences from InfluxDB 3 Core.

## 2. Quantile and Percentile: Same Concept, Different Scale

A quantile is a value that partitions a distribution by proportion. For `q` in the range 0 to 1:

- `q = 0.50` corresponds to the 50th percentile, commonly called p50.
- `q = 0.90` corresponds to p90.
- `q = 0.95` corresponds to p95.
- `q = 0.99` corresponds to p99.
- `q = 1.00` is the maximum boundary according to the chosen quantile method's definition.

In Flux, `quantile()` takes `q` on a **0–1** scale. This differs from some APIs or InfluxQL functions that accept percentiles on a **0–100** scale. Never pass `95` to `q` when you want p95; pass `0.95`.

### 2.1. Small-dataset quantile example

Suppose the latencies of 10 requests (sorted ascending) are:

| Request | latency_ms |
| --- | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 15 |
| 4 | 18 |
| 5 | 20 |
| 6 | 22 |
| 7 | 25 |
| 8 | 30 |
| 9 | 80 |
| 10 | 250 |

The mean of these values is 48.2 ms, while the maximum is 250 ms. Most requests are much faster than the slowest one; the mean is pulled upward by tail values.

- p50 lies around the middle of the distribution, approximately 20–22 ms depending on the interpolation method.
- p90 lies near the 80–250 ms region.
- p99 is highly sensitive to small sample counts and tail estimation rules; with only 10 requests, p99 should not be treated as a stable estimate.

Key point: a percentile depends on the sample set, sample size, and quantile calculation convention. Two systems using different algorithms can return slightly different p95 values for the exact same input.

### 2.2. A percentile is not the probability of the next request

If p95 latency is 300 ms, that does not guarantee the next request will finish within 300 ms. It describes the observed distribution within a specific data scope.

Always document:
- Analyzed time range.
- Group key, such as `service`, `region`, or `host`.
- Sample size.
- The `q` value used.
- Quantile method.
- Bucket interval if computed over time.

A bare p95 number without this context is insufficient for comparing two systems.

## 3. Flux Data and Group Keys Before Computing Quantiles

InfluxDB OSS 2.x queries data with Flux. Data is partitioned into tables by group key. Tags like `service`, `region`, `host`, or `device` usually create separate groups.

Example raw latency query:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
~~~

Each record is one latency observation. If the group key retains the `service` tag, each service gets an independent table. `quantile()` computes over the values within each table, so the group key directly dictates which question the query answers.

### 3.1. Computing p95 separately per service

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> quantile(q: 0.95, method: "estimate_tdigest")
~~~

This query returns a separate p95 for each service. It does not merge all requests into a single system-wide distribution.

If you need a single system-wide p95, combine observations into one table before computing the quantile:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: [])
    |> quantile(q: 0.95, method: "estimate_tdigest")
~~~

`group(columns: [])` merges all tables into one group. Do this only when records genuinely share the same unit, meaning, and comparison scope. Never merge latencies from endpoints with different units or semantics.

### 3.2. Filter before computing distributions

Place `range()` and `filter()` before `quantile()`:

- Limit the time span to avoid reading unnecessary data.
- Select the proper measurement and numeric field.
- Filter by `service`, `region`, or `environment` if the question applies to a specific subset.
- Choose the group key deliberately.

If the group key contains a unique per-event `request_id`, each table may hold just one value, making p95 meaningless. If `group()` drops `service` unintentionally, distinct distributions get mixed together.

## 4. quantile(): Syntax and Calculation Methods

### 4.1. Basic syntax

`quantile()` has the following key parameters:

~~~flux
quantile(
    q: 0.95,
    column: "_value",
    method: "estimate_tdigest",
    compression: 1000.0
)
~~~

- `q`: the quantile to compute, typically between 0 and 1.
- `column`: numeric column used for computation; defaults to `_value`.
- `method`: quantile calculation algorithm.
- `compression`: parameter controlling t-digest compression when using the estimation method.

Simple example:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95)
~~~

If `method` is omitted, Flux defaults to the t-digest estimation method in standard OSS 2.x Flux releases. To avoid ambiguity when comparing results across environments, specify `method` explicitly in critical queries.

### 4.2. estimate_tdigest: scalable estimation

`method: "estimate_tdigest"` uses a t-digest data structure to estimate quantiles. This method suits large datasets because it does not need to store and sort all raw values the way exact methods do.

`compression` controls how tightly the digest compresses values:
- Higher compression generally preserves more detail and can improve estimation accuracy.
- Lower compression reduces resource consumption but can increase error.
- Specific impact depends on the distribution, sample size, and deployment version; measure on representative data.

Example:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(
        q: 0.99,
        method: "estimate_tdigest",
        compression: 2000.0
    )
~~~

Do not blindly crank `compression` up indefinitely. Compare estimates against an exact method on a small lab dataset, then benchmark query latency and resources under near-production load.

### 4.3. exact_mean and exact_selector

Flux provides exact methods to compute quantiles according to exact value ranking rules:

- `exact_mean` locates the quantile rank and averages the two adjacent values if the position falls between two observations.
- `exact_selector` selects an actual value present in the data according to selector rules, rather than interpolating a new value.

Example using an exact method:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95, method: "exact_mean")
~~~

And selecting an observed value:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> quantile(q: 0.95, method: "exact_selector")
~~~

Exact methods are useful when verifying algorithms or querying small datasets. They can consume more resources because values must be ranked exactly. Never extrapolate from an exact query on a few thousand samples that the same query will have similar cost on billions of samples.

### 4.4. Choosing a method based on your goal

| Requirement | Starting Method | Reason |
| --- | --- | --- |
| p95/p99 dashboards on large datasets | `estimate_tdigest` | More scalable and resource-efficient |
| Verifying algorithms on small datasets | `exact_mean` | Reference quantile rules with interpolation |
| Returning an actual observed sample value | `exact_selector` | Output is an existing value from the sample set |
| Investigating discrepancies between environments | Compare exact vs. t-digest | Evaluate error on representative data |

No single method is optimal for every workload. Accuracy requirements, data volume, quantile position, and compute resources must be balanced.

## 5. Computing Quantiles Per Time Window

Operational dashboards typically need p95 every 5 minutes rather than a single p95 for the whole hour. In that case, quantiles must be computed independently within each window.

### 5.1. Using aggregateWindow() with a custom function

Because `quantile()` requires the `q` parameter, pass it via an anonymous function when using `aggregateWindow()`:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> aggregateWindow(
        every: 5m,
        column: "_value",
        fn: (column, tables=<-) =>
            tables
                |> quantile(
                    q: 0.95,
                    method: "estimate_tdigest",
                    column: column
                ),
        createEmpty: false
    )
~~~

What the pipeline does:
1. Selects requests over six hours.
2. Partitions data by `service`.
3. Splits each service into five-minute windows.
4. Computes p95 independently in each window.
5. Returns a p95 time series for each service.

Sample counts across buckets can vary widely. If a service receives very few requests, 5-minute p95 values can swing sharply; consider longer buckets or displaying `count` alongside.

### 5.2. Adding sample counts to read p95 responsibly

A bucket with 20 requests and a bucket with 20,000 requests do not carry equal statistical confidence. Add a panel or query branch for `count`:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> aggregateWindow(
        every: 5m,
        fn: count,
        createEmpty: false
    )
~~~

Display p95 next to `count` so viewers know how many observations produced each p95 point. No universal sample-size threshold fits every application; establish thresholds based on latency variance and operational statistical needs.

### 5.3. Time ranges and boundary buckets

The first and last buckets of a query may cover only part of an interval because `range()` slices data at `start`/`stop`. If a query starts mid-way through a 5-minute bucket, the first bucket's p95 reflects only the remaining slice of that bucket.

When comparing two windows:
- Use identical time boundaries.
- Use identical `every` and timezone settings.
- Avoid comparing a full bucket against a partial bucket containing only a few seconds of data.
- Document the query range and boundary-bucket handling.

## 6. Histogram: Representing Distributions with Buckets

### 6.1. What question does a histogram answer?

A quantile returns a single percentile threshold. A histogram partitions the value domain into intervals and counts cumulative observations up to each upper bound.

For example, latency with bucket upper bounds of 10, 25, 50, 100, and 250 ms. A histogram tells you how many requests had latency less than or equal to each bound. From that you can:
- Compare distribution shapes across services.
- Quickly see the fraction of requests meeting an SLO.
- Store distribution summaries more compactly than raw data.
- Estimate quantiles from bucket counts.

Histograms do not preserve individual raw values. The precision of estimated quantiles is bounded by bucket widths and sample counts.

### 6.2. Creating histograms in Flux

Flux provides `histogram()` to group values within a table into numeric buckets:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
~~~

Bucket bounds must match the field's unit and be listed in ascending order. For `latency_ms`, bounds are in milliseconds; for `temperature_c`, bounds are in degrees Celsius. Never share one set of bounds across two fields with different units.

Flux histograms typically represent bucket upper bounds in the `le` column and cumulative counts in `_value`. Inspect the actual output schema to confirm columns and group keys before feeding into downstream pipelines.

### 6.3. Choosing bucket boundaries

An example latency bucket set:

| Upper Bound (ms) | Operational Meaning |
| ---: | --- |
| 10 | Very fast requests |
| 25 | Low-latency region |
| 50 | Typical response target |
| 100 | Noticeable latency begins |
| 250 | Slow for many interactive APIs |
| 500 | Slow tail region |
| Above last bound | Requires overflow / appropriate upper bound |

Boundaries should:
- Cover the actual value domain.
- Be denser around SLO thresholds or p95/p99 regions of interest.
- Stay consistent across services and time periods if comparisons are needed.
- Avoid excessive buckets that inflate storage/query costs.
- Avoid too few buckets, which forces p95 into an overly wide interval.

If all latencies are under 25 ms, buckets at 100–500 ms add little insight. If many requests exceed 2 seconds, boundaries ending at 500 ms will not characterize the tail well.

### 6.4. Histograms per time window

You can window first and then compute a histogram within each window:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> window(every: 5m)
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
~~~

`window()` creates separate tables per five-minute interval; `histogram()` runs on each table's data. Inspect `_start`, `_stop`, `le`, and group keys in the output to ensure every histogram maps to the right service and time window.

Do not merge buckets from different time periods before attaching time labels. If charting histograms over time, keep window-identifying columns in the pipeline.

## 7. Estimating Quantiles from Histograms

### 7.1. histogramQuantile()

When a histogram contains bucket upper bounds and cumulative counts, Flux can use `histogramQuantile()` to estimate quantiles from the bucketed distribution:

~~~flux
from(bucket: "api_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> group(columns: ["service"])
    |> histogram(
        bins: [10.0, 25.0, 50.0, 100.0, 250.0, 500.0]
    )
    |> histogramQuantile(q: 0.95)
~~~

`q` remains on the 0–1 scale. The result is a p95 estimate derived from the histogram, not an exact percentile from raw samples.

### 7.2. Understanding interpolation inside buckets

Suppose there are 10,000 requests and p95 falls inside the bucket with upper bound 100 ms and lower bound 50 ms. The histogram knows the quantile lies in that interval, but no longer retains individual request values to tell whether the true p95 is 72 ms or 96 ms.

`histogramQuantile` interpolates within the bucket based on bucket boundaries and counts. If a bucket is too wide or observations cluster near one edge of the bucket, error can be substantial.

Therefore:
- Place extra buckets around SLO/p95 thresholds of interest.
- Keep bucket upper bounds identical across groups you want to compare.
- Compare `histogramQuantile` against raw `quantile` during validation.
- Do not report histogram-estimated quantiles with decimal precision exceeding the bucket resolution.

### 7.3. Histograms are not raw distributions

A histogram is a lossy summary:
- You know how many observations fell into each bucket.
- You do not know exact positions of individual observations inside a bucket.
- You cannot reconstruct raw samples.
- You cannot accurately recompute arbitrary percentiles if buckets are too wide.
- You cannot change bucket boundaries after only the histogram remains and reproduce the original distribution accurately.

Retain raw data for an appropriate retention window if investigations require per-request precision.

## 8. Critical Limit: You Cannot Average Percentiles

### 8.1. Example with two services at different traffic volumes

Service A has 100 requests with p95 = 100 ms. Service B has 10,000 requests with p95 = 500 ms.

You cannot compute system-wide p95 via:

~~~text
(100 ms + 500 ms) / 2 = 300 ms
~~~

Reasons:
- The two groups have vastly different sample counts.
- A percentile is a rank position in a sorted distribution, not a linear quantity.
- Per-group p95 values do not reveal the full ranking and spread inside each group.
- Weighting by request count is still insufficient to reconstruct the true p95.

Even if both groups have identical request counts, the mean of their p95 values is still not the p95 of the combined distribution.

### 8.2. Example across time intervals

Suppose 5-minute bucket p95s are 100 ms, 200 ms, and 150 ms. The mean of those three p95s is 150 ms. That value is **not the p95 of the entire 15-minute period**.

To obtain a 15-minute p95:
1. Query raw observations across the full 15 minutes and compute the quantile once; or
2. Use mergeable histograms/sketches with identical bucket schemas and semantics; or
3. Persist a mergeable distribution structure at the ingest/stream-processing layer.

Never use `mean()` or `sum()` on precomputed p95s to derive an aggregate p95.

### 8.3. Mean of percentiles is not a weighted percentile

The formula:

~~~text
(p95_A * n_A + p95_B * n_B) / (n_A + n_B)
~~~

does not yield the global p95 either. It is merely a weighted average of two p95 numbers, not a union of two distributions. Computing a global percentile requires sufficient information about the underlying distributions or a properly mergeable sketch/histogram.

### 8.4. Quantile of aggregates != aggregate of quantiles

These operations do not commute:

- Quantile of all raw samples differs from the average of per-bucket quantiles.
- Quantile of per-host averages differs from the quantile of all individual requests.
- Quantile of properly merged histograms can estimate the combined distribution's quantile, subject to bucket error.
- Quantile of stored p95 values cannot recover the global p95.

Before downsampling, define which questions will be asked later. If global system-wide p95 will be needed later, store raw samples or mergeable histograms/sketches—not just 5-minute p95s.

## 9. Merging Histograms Correctly

### 9.1. Conditions for mergeable histograms

Histograms across multiple services or time spans can be merged by summing corresponding bucket counts if they share:
- The exact same set of upper bounds and bucket order.
- The exact same value unit and semantics.
- The exact same inclusive/exclusive bucket rules.
- The exact same handling of overflow and invalid values.
- Counts representing the same kind of observation.

For instance, two services both measure `duration_ms` with buckets 10, 25, 50, 100, 250, 500 ms. You can sum the cumulative counts at each matching `le` to form the combined distribution histogram.

Never sum a `latency_ms` histogram with a `temperature_c` histogram. Never sum a 100-millisecond bucket from one service with a 100-microsecond bucket from another.

### 9.2. Cumulative buckets and avoiding double-counting

Cumulative histograms work as follows:
- Bucket `le=50` counts all values less than or equal to 50.
- Bucket `le=100` counts all values less than or equal to 100, including values already counted in `le=50`.
- The final bucket must cover the maximum value domain per the histogram contract.

Because buckets are cumulative, never sum different buckets within the same histogram; doing so double-counts observations. When merging two histograms, sum **corresponding buckets across the two histograms**, not different upper bounds within one histogram.

### 9.3. Fixed histograms and schema evolution

If bucket boundaries change between collector versions:
- Old and new histograms may no longer be directly mergeable.
- You must version the histogram schema or map onto a common bucket set.
- You cannot accurately interpolate backward to reconstruct lost bucket detail.
- Track the cutover timestamp of the new schema so dashboards do not silently mix incompatible data.

A stable bucket schema enables long-term comparison and minimizes conversion logic.

## 10. Choosing quantile() vs. histogram()?

| Criterion | `quantile()` on raw samples | `histogram()` |
| --- | --- | --- |
| Primary output | A single quantile value | Distribution across buckets |
| Accuracy | Exact or approximate depending on method | Bounded by bucket boundaries |
| Distribution shape analysis | Limited | Better |
| Multi-group comparison | Computed per group; requires raw/sketch merge for global | Counts can be merged if schemas match |
| Long-term storage | Requires raw data or storing quantile results | Bucket counts can be stored more compactly than raw |
| Switching p90 to p99 later | Requires raw/sketch with enough detail | Can be estimated if histogram resolution suffices |
| Checking SLO thresholds | Uses p95/p99 | Uses bucket count below/at threshold |
| Resources | Exact can be costly; t-digest scales better | Depends on bucket count and group count |

Choose `quantile()` when you need a direct p50/p95/p99 metric and raw data is available. Choose `histogram()` when you need distribution shape, cross-source aggregation, or compact summaries capable of estimating multiple quantiles later.

## 11. Designing Buckets Around SLOs and Real Distributions

### 11.1. Start from observed thresholds

If an SLO states 95% of requests must complete under 300 ms, place sufficiently fine bucket boundaries around 300 ms. An example bucket set:

~~~flux
bins: [10.0, 25.0, 50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 600.0, 1000.0]
~~~

With only 100 ms and 500 ms buckets, a quantile falling in between has wide interpolation error. Adding more buckets near the SLO improves estimation accuracy at the expense of more output rows and higher cost.

### 11.2. Uniform vs. exponential bucket widths

- Uniform widths are easy to read when the value domain is narrow.
- Exponentially growing widths suit latencies spanning orders of magnitude.
- Dense buckets around SLOs help evaluate compliance ratios.
- The final bucket must be large enough to capture the tail; monitor overflow.

For example, latencies might use bounds 5, 10, 20, 40, 80, 160, 320, 640, 1280 ms. Never choose buckets just because they look tidy on a chart; base them on the system's raw distribution.

### 11.3. Bucket counts and ratios

When a histogram provides cumulative counts, you can compute compliance ratios by dividing a bucket count by the total count:

~~~text
share_le_300ms = count(le=300ms) / count(total)
~~~

For example, if 9,600 out of 10,000 requests are less than or equal to 300 ms, the ratio is 96%. This directly checks an SLO of 95% under 300 ms, provided bucket boundaries and counting semantics are right.

Do not rely on a single p95 metric to infer arbitrary SLO thresholds. Histograms provide exact ratios at explicit boundaries.

## 12. Diagnosing Skew and Optimization

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| p95 looks lower than user perception | Query covers only one service/region or drops timeouts | Check filters and observation scope |
| p99 fluctuates wildly | Small sample count per window | Increase window, show `count`, or use longer raw range |
| Two environments show slightly different p95 | Different exact/estimate methods used | Document method and compare with identical algorithm |
| `quantile` throws type error | Field is non-numeric | Check `_field` and `_value` type |
| Per-service p95 has no global p95 | Viewing individual groups | Query raw with `group()` or merge histograms |
| Mean p95 treated as global p95 | Invalid percentile roll-up | Never take mean/weighted mean of percentiles |
| `histogramQuantile` diverges from raw p95 | Buckets too wide or mismatched schema | Add buckets around the quantile and verify against raw |
| Histogram misses very slow requests | Final bound doesn't cover tail or input filter drops them | Inspect upper bounds and overflow |
| Merging histograms yields nonsensical results | Boundaries/units differ | Standardize schema before merging |
| Quantile query is resource-heavy | Raw range too wide or too many groups | Filter early, bound time, use t-digest |
| 5-minute p95 jumps erratically | Bucket has few requests or sparse data | Increase `every`, add `count`, or handle empty buckets intentionally |

### 12.1. Verification workflow

1. Query raw data for one small group over a short time range.
2. Compute quantile using an exact method on the small set as a baseline.
3. Recompute using `estimate_tdigest` and measure the discrepancy.
4. Adjust `compression` deliberately and measure resource usage.
5. Build a histogram with bucket boundaries covering the data.
6. Compare `histogramQuantile` against the raw quantile.
7. Merge two histograms with identical schemas and compare against `quantile` on `group()`-merged raw data.
8. Publish metrics to dashboards only after definitions, units, and boundary-bucket handling are agreed upon.

## 13. Version Differences and Scope of Use

This lesson focuses on Flux in **InfluxDB OSS 2.x**:

- Flux is the native query language of OSS 2.x.
- `quantile()`, `histogram()`, and `histogramQuantile()` are functions in the Flux standard library; check the Flux version bundled with your server upon deployment.
- OSS 1.x primarily uses InfluxQL; Flux may exist in certain releases/configs, but do not assume identical behavior to OSS 2.x.
- InfluxDB 3 Core native queries center on SQL and InfluxQL; it does not execute Flux queries like OSS 2.x.
- When migrating dashboards from OSS 2.x to Core, rewrite quantile/histogram logic into the target product's SQL/API capabilities or compute in another processing tier—do not merely change the URL.

If computing percentiles in InfluxQL, `PERCENTILE()` has its own contract and accepts parameters on a 0–100 scale. Never copy Flux's `q=0.95` into InfluxQL as `PERCENTILE(field, 0.95)` without adjusting semantics.

## 14. Practice Exercises with Answers

**Exercise 1 — Choosing `q`.** To compute p95 with Flux `quantile()`, what value do you pass to `q`?

**Answer:** `0.95`. Flux uses a 0–1 scale, unlike some percentile functions that use 0–100.

**Exercise 2 — Choosing the group key.** To compute a separate p95 per service, which tag stays in the group key?

**Answer:** Keep `service`, e.g., `group(columns: ["service"])`. Each service gets its own distribution.

**Exercise 3 — System-wide p95.** You have p95 values for 20 services. Can you average those 20 values to get the system-wide p95?

**Answer:** No. Percentiles are non-linear and groups have differing sample sizes. You must compute the quantile over merged raw observations or merge compatible histograms/sketches.

**Exercise 4 — Windowed quantile.** To get p95 every 5 minutes, what `every` value do you use and how do you pass `quantile` to `aggregateWindow`?

**Answer:** Use `every: 5m` and an anonymous function calling `quantile(q: 0.95, column: column)` for each window.

**Exercise 5 — T-digest compression.** What can increasing `compression` achieve and what is the tradeoff?

**Answer:** It can improve t-digest estimation accuracy, usually at the cost of higher resource consumption. Benchmark on real workloads rather than blindly choosing the largest value.

**Exercise 6 — Histogram boundaries.** Why place multiple buckets around a 300 ms SLO threshold?

**Answer:** Dense buckets around the threshold improve quantile estimation and exact ratios below/at the SLO. Overly wide buckets introduce large interpolation errors.

**Exercise 7 — Cumulative buckets.** Bucket `le=100` has count 800 and `le=200` has count 950. Do you add 800 + 950 to get the total?

**Answer:** No. Counts are cumulative; bucket `le=200` already includes the 800 observations in `le=100`. The total count in this span is the count of the appropriate top bucket.

**Exercise 8 — Global histogram.** Can you merge histograms from two services if one uses buckets `[10, 50, 100]` and the other uses `[10, 25, 50, 100]`?

**Answer:** You cannot add them directly by bucket index. They must be aligned to common upper bounds and semantics first; because histograms lose intra-bucket detail, arbitrary new buckets cannot be reconstructed accurately.

**Exercise 9 — Raw vs. histogram quantile.** Why can `histogramQuantile` differ from `quantile` on raw data?

**Answer:** Histograms store only bucket counts, not exact positions of individual samples inside buckets. The function must interpolate quantile position within a bucket, introducing error.

**Exercise 10 — Running Flux on InfluxDB 3 Core.** Can you run an OSS 2.x `quantile()` query verbatim on the native Core API?

**Answer:** No. Core native queries use SQL/InfluxQL; logic must be translated to Core's supported APIs/languages or processed in another tier.

## 15. Pre-Publication Checklist for Percentiles

| Item | Question | Pass Criterion |
| --- | --- | --- |
| Definition | Which field and unit is p95 measuring? | Field name and unit are explicit |
| Scope | Are time range and group key right? | No unintended mixing of services/regions |
| `q` | Used `0.95` for p95 in Flux? | Follows 0–1 scale |
| Method | Exact or t-digest? | Method explicitly specified |
| Compression | Benchmarked on representative data? | Error and resources are acceptable |
| Sample size | Is `count` shown alongside p95/p99? | Viewers know sample volume |
| Histogram bins | Are boundaries uniform/consistent and covering the tail? | Buckets cluster around SLOs |
| Roll-up | Are percentiles ever averaged? | No |
| Merge | Do histograms share schema and units? | Corresponding buckets can be summed |
| Version | Does the server support Flux? | No confusion between OSS 2.x and Core native |
| Validation | Checked against exact raw quantile? | Estimation error has been measured |

## 16. Official References

1. [Flux — quantile() function](https://docs.influxdata.com/flux/v0/stdlib/universe/quantile/) — `q`, `method`, `compression`, and quantile algorithms.
2. [Flux — histogram() function](https://docs.influxdata.com/flux/v0/stdlib/universe/histogram/) — bucket boundaries and histogram outputs.
3. [Flux — histogramQuantile() function](https://docs.influxdata.com/flux/v0/stdlib/universe/histogramquantile/) — estimating quantiles from histograms.
4. [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — pipelines, tables, and group keys.
5. [Flux — aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — applying custom functions inside time windows.
6. [Flux — group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — controlling group keys and merging tables.
7. [InfluxDB OSS 2.x — Flux standard library](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/) — Flux function scope bundled with the platform.
8. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/query-data/) — Core query interfaces when planning migrations.

> **Distribution Principle:** `quantile()` answers "what is the percentile threshold"; `histogram()` answers "how are observations distributed". Group percentiles cannot be combined via averaging. When roll-ups are needed, keep raw observations or a histogram/sketch with compatible schemas and semantics; verify estimation error before publishing p95/p99.