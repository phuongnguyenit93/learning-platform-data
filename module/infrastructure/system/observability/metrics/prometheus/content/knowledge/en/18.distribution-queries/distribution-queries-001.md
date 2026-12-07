# Reading `_bucket`, `le`, `_count`, and `_sum` of Classic Histograms

## 1. What Questions Does a Classic Histogram Answer?

A checkout service has an average HTTP latency of 284 ms. Are users actually being served quickly? Perhaps 95% of requests complete under 500 ms, or perhaps only 85% of requests meet that threshold. **The mean cannot describe the entire latency distribution.**

A Prometheus **classic histogram** lets you count observations falling within thresholds, thereby estimating percentiles (p50, p95, p99), calculating the fraction of observations meeting an SLO, total observation counts, and the mean value. A histogram metric is typically exposed as multiple **float time series** with the following suffixes:

- `_bucket`: **cumulative** count of observations less than or equal to the upper bound `le`.
- `_count`: total number of observations.
- `_sum`: sum of all observed values.

The easiest mistake to make is this: **a bucket is not an independent discrete bin**. The `le="0.5"` bucket includes *all* observations from `le="0.1"` and `le="0.25"`. If you sum all bucket counts together, you will **count a single request multiple times**.

This lesson belongs to the **Distribution Queries** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. The concepts connect instrumentation, label design, scrape/relabeling, and TSDB to PromQL functions, recording/alerting rules, Grafana, cardinality limits, and performance.

After this lesson, you will be able to:

1. Correctly interpret `_bucket`, the `le` label, `_count`, and `_sum` in exposition output.
2. Calculate observation counts in an interval, total requests, rates, and the mean from a classic histogram.
3. Compute p95 using `histogram_quantile()`, understanding the role of `le="+Inf"` and its **estimated** nature.
4. Calculate the SLI "percentage of requests completed within 500 ms" from buckets and count.
5. Aggregate histograms across multiple instances **before** computing quantiles.
6. Distinguish classic histograms from native histograms and Summaries.
7. Troubleshoot common errors: missing buckets, mismatched bucket boundaries, insufficient samples, missing `le`, vector matching errors, and time series cardinality.

## 2. Data Shape: How a Histogram Turns Into Multiple Time Series

Suppose an application defines the metric `http_request_duration_seconds`, with units in **seconds** and bucket boundaries `0.1`, `0.25`, `0.5`, `1`, `2`. The `/metrics` endpoint might expose:

~~~text
# HELP http_request_duration_seconds Duration of HTTP requests in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.1"} 20
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.25"} 55
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="0.5"} 85
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="1.0"} 97
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="2.0"} 100
http_request_duration_seconds_bucket{service="checkout",route="/checkout",le="+Inf"} 100
http_request_duration_seconds_count{service="checkout",route="/checkout"} 100
http_request_duration_seconds_sum{service="checkout",route="/checkout"} 28.4
~~~

This is **illustrative data** at a point in time, not output from a live exporter. When using the Python client or other libraries, boundary strings may be normalized in output (for example `le="1.0"` instead of `le="1"`). **Use the exact `le` string emitted by the exporter** when writing selectors.

### 2.1. Breaking Down Each Suffix

| Series | From example data | Correct interpretation |
| --- | ---: | --- |
| `_bucket{le="0.1"}` | 20 | 20 observations with duration **≤ 0.1 seconds** |
| `_bucket{le="0.25"}` | 55 | 55 observations with duration **≤ 0.25 seconds**, already including the previous 20 |
| `_bucket{le="0.5"}` | 85 | 85 observations with duration **≤ 0.5 seconds** |
| `_bucket{le="1.0"}` | 97 | 97 observations with duration **≤ 1 second** |
| `_bucket{le="2.0"}` | 100 | 100 observations with duration **≤ 2 seconds** |
| `_bucket{le="+Inf"}` | 100 | 100 observations with duration less than or equal to positive infinity |
| `_count` | 100 | There are **100 observations** |
| `_sum` | 28.4 | Total duration of all 100 observations is **28.4 seconds** |

Because all durations in the example are non-negative, bucket counts must be **non-decreasing as `le` increases**. For properly recorded observations:

\[
B(0{,}1)\le B(0{,}25)\le B(0{,}5)\le B(1)\le B(2)\le B(+\infty)=C.
\]

Here `B(x)` is the cumulative bucket value at threshold `x` and `C` is `_count`. The `le` label stands for **less than or equal** (≤).

### 2.2. Measurement Flow Diagram

~~~mermaid
flowchart LR
    REQ["Request completed: duration 0.34 s"] --> OBS["Histogram.observe(0.34)"]
    OBS --> B05["bucket le=0.5: +1"]
    OBS --> B1["bucket le=1.0: +1"]
    OBS --> B2["bucket le=2.0: +1"]
    OBS --> BINF["bucket le=+Inf: +1"]
    OBS --> COUNT["_count: +1"]
    OBS --> SUM["_sum: +0.34 s"]
    B05 --> P["Prometheus scrape"]
    B1 --> P
    B2 --> P
    BINF --> P
    COUNT --> P
    SUM --> P
    P --> TSDB[("TSDB")]
~~~

With a duration of 0.34 seconds, buckets 0.1 and 0.25 **do not increment**; every bucket with an upper bound **≥ 0.34** increments. The diagram above omits labels to focus on the mechanism.

### 2.3. Each Bucket Is a Separate Series

Prometheus distinguishes:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.25"}
http_request_duration_seconds_bucket{service="checkout",le="0.5"}
~~~

because the label sets differ on `le`. In a classic histogram, a typical metric label combination has **one series per `le` value**, plus `_sum` and `_count`. This is the source of series growth when enabling histograms across many routes, statuses, or instances.

## 3. Cumulative Buckets vs. Discrete Buckets

### 3.1. Converting Cumulative Counts Into Non-Overlapping Intervals

From the `_bucket` data in Section 2:

| Duration interval | Formula | Observations in interval |
| --- | --- | ---: |
| `≤ 0.1s` | `B(0.1)` | 20 |
| `(0.1s, 0.25s]` | `B(0.25) - B(0.1)` | 55 − 20 = 35 |
| `(0.25s, 0.5s]` | `B(0.5) - B(0.25)` | 85 − 55 = 30 |
| `(0.5s, 1s]` | `B(1) - B(0.5)` | 97 − 85 = 12 |
| `(1s, 2s]` | `B(2) - B(1)` | 100 − 97 = 3 |
| `> 2s` | `B(+Inf) - B(2)` | 100 − 100 = 0 |
| **Sum of intervals** | | **100** |

Only these are **non-overlapping intervals** suitable for presentation as a standard bar chart. Do not sum cumulative buckets:

\[
20+55+85+97+100+100=457.
\]

Here, `457` is a **sum of multiple overlapping counts**, not 457 requests at all.

### 3.2. Querying Observation Counts Between Two Thresholds

When interested in the number of requests with `0.25s < latency ≤ 0.5s` over the **last 5 minutes**:

~~~promql
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      le="0.5",job="api"
    }[5m]
  )
)
-
sum by (service) (
  increase(
    http_request_duration_seconds_bucket{
      le="0.25",job="api"
    }[5m]
  )
)
~~~

The expression takes the **observation increase in each bucket** and subtracts them. `increase()` may extrapolate to window boundaries and return non-integer numbers; this is normal behavior when computing Counters from scraped samples.

Similarly, the requests/second rate in that interval:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.5"}[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.25"}[5m])
)
~~~

**Conditions:** both bucket bounds must exist on all aggregated instances; both sides must preserve the same label set after aggregation, the same `[5m]` window, and the same population of observations.

### 3.3. Reading Buckets from SLI to Distribution Modeling

| Question | Required data |
| --- | --- |
| How many requests completed in ≤500 ms? | Cumulative `_bucket{le="0.5"}` |
| How many requests took 250–500 ms? | Difference between bucket 0.5 and bucket 0.25 |
| Total requests? | `_count`, or bucket `+Inf` |
| Total service time? | `_sum` |
| Mean latency? | `_sum / _count` over the same observation window |
| p95 latency? | Full set of bucket series + `histogram_quantile()` |

**Bucket counts do not describe the exact position of individual observations within an interval.** If 30 requests fall in `(0.25,0.5]`, you cannot tell from a classic histogram alone which request took 0.26 s versus 0.49 s.

## 4. `_count` and `le="+Inf"`: Two Ways to Count All Observations

In a valid classic histogram, the cumulative `_bucket{le="+Inf"}` value typically corresponds to `_count` for the **same label set and timestamp**. That is:

\[
B(+\infty)=C.
\]

A few points to keep in mind:

- `_count` is a Counter of total observations; it is **not** the number of series, buckets, or Prometheus scrapes.
- `_bucket{le="+Inf"}` is also a cumulative Counter over observations; it is **not the maximum duration value**.
- Each observation increments `_count` by **only one**, even though that observation increments multiple cumulative buckets.
- When an application restarts, Counters may reset to 0; Prometheus must use `rate()/increase()` to handle resets within a window.
- If a metric has never been initialized or its series are relabeled/dropped, `_count` may be absent even when the application is UP.

### 4.1. PromQL to Read Total Observations and Rate

~~~promql
# Cumulative Counter value at the current evaluation time.
http_request_duration_seconds_count{job="api"}

# Requests/second by service, with Counter reset handling.
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)

# Estimated number of observations occurring over 1 hour.
sum by (service) (
  increase(http_request_duration_seconds_count{job="api"}[1h])
)

# Checking the rate of the +Inf bucket.
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="api",le="+Inf"
  }[5m])
)
~~~

When a histogram is completely exposed with matching label sets, the `+Inf` bucket rate is **close** to the `_count` rate. During testing, compare the two queries separately rather than assuming outputs are always identical to every decimal place—scrape timing, series availability, or misconfiguration can introduce observable discrepancies.

### 4.2. Do Not Confuse `count()` with `_count`

~~~promql
# Counts the number of _count time series present in an instant query.
count(http_request_duration_seconds_count{job="api"})

# Reads the sum of observations across _count Counters.
sum(http_request_duration_seconds_count{job="api"})
~~~

Suppose there are 3 instances and each has handled 10,000 requests:

~~~text
count(_count) = 3 time series
sum(_count)   = 30,000 cumulative observations (without reset handling)
~~~

To ask "30,000 requests in the last 5 minutes?", you must apply `increase(_count[5m])` per instance and then `sum()`. **Do not subtract two `sum(_count)` values taken at two timestamps and assume that is the request count**: resets and target churn can make it wrong.

## 5. `_sum`: Total Observed Value, Not the Average

For a latency histogram with:

~~~text
http_request_duration_seconds_count{service="checkout"} 100
http_request_duration_seconds_sum{service="checkout"} 28.4
~~~

We have:

\[
\bar{x}=\frac{\sum_{i=1}^{100}x_i}{100}
=\frac{28{,}4}{100}
=0{,}284\text{ seconds}=284\text{ ms}.
\]

**`_sum` is the total duration in seconds**, not p50, p95, or total request count. If measuring response bytes, `_sum` is in bytes; if measuring time, `_sum` is in seconds.

### 5.1. Mean Over a Window with PromQL

For **non-negative** observations such as HTTP duration:

~~~promql
# Service-wide average latency over 5 minutes (seconds/request).
sum by (service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Because both `_sum` and `_count` accumulate inside the process, `rate()` handles resets on **each individual Counter series** before replicas are summed. Then divide **total duration/second** by **total observations/second** to get seconds/request.

### 5.2. Do Not Average Per-Instance Mean Latencies

Suppose:

| Instance | Requests | Total duration | Individual mean |
| --- | ---: | ---: | ---: |
| `api-a` | 10 | 8s | 0.8s |
| `api-b` | 1,000 | 200s | 0.2s |

The average of the two individual means is `(0.8+0.2)/2 = 0.5s`, whereas the **mean across all requests** is:

\[
\frac{8+200}{10+1000}
=\frac{208}{1010}
\approx0{,}206\text{ seconds}.
\]

To obtain a service-level mean, you must **sum the `_sum` values and sum the `_count` values before dividing**, not `avg(mean_per_instance)` when traffic is uneven. That is the sum-of-numerators over sum-of-denominators principle in aggregation.

### 5.3. Note on Negative Observations

Bucket counters and `_count` always increase with every observation. However, if a histogram records **negative values** (such as temperature deltas or clock skew), `_sum` can **decrease** when a negative observation is added. In that case `_sum` no longer has monotonic Counter semantics, so **do not use `rate(_sum[W])` as you would for HTTP latency**; reset detection may misinterpret negative variations.

For measurements that can be negative, design instrumentation/positive-negative separation or use an appropriate metric type, accounting for resets and query functions based on actual semantics. Examples in this lesson use **non-negative durations**, so the `rate(_sum)/rate(_count)` mean formula applies.

## 6. Reading Percentiles with `histogram_quantile()`

### 6.1. What Are p50, p95, and p99?

`p95` (95th percentile) is a value such that approximately 95% of observations have a value **less than or equal to** it. A histogram only knows cumulative observation counts at bucket bounds; it does not contain individual observations, so Prometheus must **estimate the quantile**.

For a classic histogram, the PromQL formula is:

~~~promql
# p95 latency for each service.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

**Order matters:**

1. `rate(_bucket[5m])` on each bucket Counter/instance.
2. `sum by (service, le)` adds bucket rates at the **same upper bound** across all replicas.
3. `histogram_quantile(0.95, ...)` interpolates over the cumulative bucket rates to estimate p95.

**Preserve `le` in the aggregation before calling `histogram_quantile()`.** If `sum by (service)` drops `le` too early, the function no longer has boundary information to reconstruct the distribution.

### 6.2. Hand-Calculating p95 from a Data Table

Recall the histogram:

| Bound | Cumulative count |
| --- | ---: |
| ≤0.1s | 20 |
| ≤0.25s | 55 |
| ≤0.5s | 85 |
| ≤1s | 97 |
| ≤2s | 100 |
| ≤+Inf | 100 |

The p95 rank is approximately the 95th observation out of 100. Because:

\[
B(0{,}5)=85 < 95 \le B(1)=97,
\]

p95 falls in the interval **(0.5s, 1s]**. Classic histograms linearly interpolate within the bucket:

\[
\widehat{p95}
=0{,}5
 + \frac{95-85}{97-85}\times(1-0{,}5)
\approx0{,}917\text{ seconds}.
\]

This **does not prove the true p95 is 0.917s**. If all 12 observations in this bucket were near 0.51s, the true p95 could differ significantly. The function assumes a uniform distribution inside the bucket for estimation.

### 6.3. p50 from the Same Bucket Table

The p50 rank falls in bucket `(0.1,0.25]`, since `20 < 50 ≤ 55`:

\[
\widehat{p50}
=0{,}1
 + \frac{50-20}{55-20}\times(0{,}25-0{,}1)
\approx0{,}229\text{ seconds}.
\]

From the illustrative table we get:

| Quantity | Illustrative result |
| --- | ---: |
| Mean | 0.284s |
| Estimated p50 | 0.229s |
| Estimated p95 | 0.917s |
| Fraction of observations ≤0.5s | 85% |

Mean, median, and p95 **are not three names for the same value**. Low average latency can coexist with a high p95 tail.

### 6.4. The `+Inf` Bucket and Special Cases

For a classic histogram:

- The group requires the **`le="+Inf"` bucket** to determine total observations and compute a valid quantile.
- If there are no matching buckets, insufficient structure, or zero observations, `histogram_quantile()` may return `NaN` or an empty vector depending on the situation.
- If the quantile falls in the highest `+Inf` bucket, the function returns the **finite upper bound of the immediately preceding bucket** as the estimated result under classic histogram rules.
- A quantile in the **lowest bucket** also requires a lower-bound assumption; for positive latencies, Prometheus assumes a lower bound of 0 when the first upper bound is positive.
- Non-monotonic bucket data may be corrected by Prometheus in some cases while emitting `infos`/annotations; inspect the data source rather than assuming this observation is harmless.

Do not set bucket boundaries too coarsely if you need an accurate p95 near an SLO. Conversely, do not configure hundreds of buckets without measuring TSDB cost.

### 6.5. Why Not Average Per-Instance p95s?

~~~promql
# NOT the p95 of all requests if traffic differs across instances.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
~~~

Quantiles **are not linearly additive**. Averaging per-replica p95s does not produce the p95 of the combined distribution—even when weighted by request counts, that result is still generally wrong.

The correct query for service-wide p95 is to **merge buckets first, then compute the quantile**:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

## 7. SLI: Fraction of Requests Below a Threshold

### 7.1. Percentage of Requests ≤500ms

If the target is "at least 95% of requests complete in at most 0.5 seconds", and the classic histogram has a `le="0.5"` bucket:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="api",le="0.5"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

The result is a **0–1 fraction**. With the example table: `85/100=0.85`, or **85%**. Thus the service **misses** the SLO of 95% of requests ≤500ms.

Equivalently, `le="+Inf"` can be used in the denominator when the histogram is consistent:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

The difference between the two versions is mainly whether `_count` or the `+Inf` bucket serves as the total. Make sure both sides select the **same job, same environment, same service, and same window**. Do not accidentally mix staging into production.

### 7.2. Fraction of Requests Slower Than 500ms

~~~promql
1 -
(
  sum by (service) (
    rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
  )
  /
  sum by (service) (
    rate(http_request_duration_seconds_count[5m])
  )
)
~~~

With the example table: `1−0.85=0.15`, meaning 15% of requests took **more than 500ms**. This calculation is based on Counter buckets, **not a p95 lookup**. The two ways of evaluating an SLO may be related, but they are not identical in error characteristics.

### 7.3. When the SLO Threshold Does Not Match a Bucket Boundary

If the SLO is **300ms**, yet the exporter only exposes buckets `le="0.25"` and `le="0.5"`:

- Bucket 0.25 tells you the fraction of requests **≤250ms**.
- Bucket 0.5 tells you the fraction of requests **≤500ms**.
- You cannot know the exact fraction **≤300ms** from those two counts alone.

Do not change the selector to `le="0.3"` and treat an empty vector as 0%, nor manually interpolate the observation percentage as an exact figure. **Design a bucket bound at 0.3s** before measuring if the SLO requires verifying a 300ms threshold.

### 7.4. Calculating Burn Rate for a Latency-Based SLO

Suppose an SLO allows at most **5%** of requests over 500ms. The bad-request ratio is:

\[
R_\text{bad}=1-\frac{\text{rate(bucket}_{\le0.5s}\text{)}}{\text{rate(count)}}.
\]

Burn rate against an error budget of `0.05`:

\[
\text{burn rate}=\frac{R_\text{bad}}{0{,}05}.
\]

If 15% of requests are slow, the burn rate is **3**. Production alerts need proper windows, minimum traffic guards, data presence checks, and clear definitions of good/bad/valid requests; do not rely solely on a burn rate from a tiny window.

## 8. Merging Histograms Across Instances, Routes, and Environments

### 8.1. Summing Buckets with the Same `le` Before Computing Quantiles

Each instance exposes its own set of buckets. To calculate service-wide p95 latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="api",
      environment="prod"
    }[5m])
  )
)
~~~

During `sum by(service,le)`, Prometheus sums bucket rates having the **same `le`** across multiple instances. This is valid when all sources measure the **same kind of observation, in the same units, with the same bucket boundaries**.

Computing p95 by route template:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="api",
      environment="prod"
    }[5m])
  )
)
~~~

Remember that keeping `route` produces more result series. `route` should be a **route template** with a bounded set of values, not a raw URL containing user/order IDs.

### 8.2. Label Sets on Both Sides of a Ratio Must Match

Incorrect example:

~~~promql
# Numerator keeps instance; denominator drops instance.
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Arithmetic between vectors matches on label sets. The two sides will typically **not match**, returning an empty vector rather than a 0 ratio. If you want a per-service ratio, keep `by(service)` on both sides. If you want it per instance, keep `by(service,instance)` on both sides.

### 8.3. Do Not Blindly Mix Different Histogram Boundaries

Suppose replica A has buckets:

~~~text
0.1, 0.25, 0.5, 1, +Inf
~~~

While replica B only has:

~~~text
0.2, 0.5, 1, +Inf
~~~

When running `sum by(service,le)`, bucket `le="0.1"` only receives contributions from A, `le="0.2"` only from B, whereas `0.5`/`1` include both A and B. The summed counts **no longer form a consistent histogram over the same population** across all thresholds, and p95 may be wrong or require monotonicity fixes.

**Pre-aggregation requirement:** standardize bucket configurations across instances of a metric/service. If that is not possible, choose a uniform set of boundaries or perform controlled instrumentation/reprocessing; do not assume `histogram_quantile()` will magically fix every incompatibility.

### 8.4. Do Not Merge Populations with Different Meanings

An HTTP server histogram measuring end-to-end latency and a database client histogram measuring SQL query time **do not share the same unit of observation**. Even though both have `_bucket` suffixes and units in seconds, you cannot sum them to get a "total p95" mechanically.

Similarly, ingress and application histograms may measure the **same request at two points**, double-counting observations. Pick one source of truth for an SLI or build indicators with clear layer semantics.

## 9. Counter Semantics: `rate()`, `increase()`, and Time

### 9.1. Buckets and Counts Are Counters

Classic `_bucket` and `_count` series grow with observations. When an application restarts, they can reset. Therefore, to compute rates across multiple replicas:

~~~promql
# CORRECT: rate each bucket Counter series first, then sum.
sum by (service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

Do not compute `rate()` over a raw sum of buckets/instances if doing so mixes resets:

~~~promql
# NOT RECOMMENDED: aggregating Counters before handling resets.
rate(
  (sum by (service, le) (
    http_request_duration_seconds_bucket
  ))[5m:]
)
~~~

When one instance resets while another continues increasing, raw Counter aggregation can mask the reset, producing an incorrect rate. Keep the **rate → sum** order.

### 9.2. `rate`, `increase`, and Cumulative Data

| Expression | Meaning | Unit |
| --- | --- | --- |
| `metric_bucket{le="0.5"}` | Cumulative observations at query time, subject to resets | observations (cumulative since restart) |
| `rate(metric_bucket{le="0.5"}[5m])` | Rate of observations ≤500ms | observations/second |
| `increase(metric_bucket{le="0.5"}[5m])` | Estimated number of observations ≤500ms over 5 minutes | observations |
| `rate(metric_sum[5m])` | Rate of increase of total durations | duration-seconds/wall-second |
| `rate(metric_count[5m])` | Request rate | requests/second |
| `rate(metric_sum[5m])/rate(metric_count[5m])` | Mean duration | seconds/request |

`increase()` extrapolates from samples in the window; the result can be a **decimal number**, even though actual event totals are integers. This is not necessarily an exporter bug.

### 9.3. Why Too Short a Window Produces Empty Results

If Prometheus scrapes every `15s`:

~~~promql
# Often only 1 sample in a 15s window: rate is empty.
rate(http_request_duration_seconds_bucket[15s])

# More samples available; good starting point.
rate(http_request_duration_seconds_bucket[1m])

# Smoother; shows 5-minute trend.
rate(http_request_duration_seconds_bucket[5m])
~~~

A range selector `[W]` retrieves samples in the interval `(t-W,t]`. `rate()` needs at least two matching samples; scrape jitter and missed scrapes make short windows prone to insufficient data. A practical starting rule is roughly **4× the scrape interval**, tuned to traffic, SLOs, and responsiveness needs.

### 9.4. Do Not Confuse Graph Step with Range Window

In Grafana:

- **Scrape interval:** how often source samples are stored.
- **`[5m]`:** how far back `rate()` looks at each evaluation timestamp.
- **Query range step:** the interval between **evaluated** points on the graph.
- **`$__rate_interval`:** a Grafana variable that picks a rate window based on panel resolution and the configured scrape interval.

In a Grafana panel you can use:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

**The `$__rate_interval` variable is only substituted by Grafana.** In the Prometheus UI and recording/alerting rules, use an explicit window such as `[5m]`, never leaving that variable raw.

## 10. Docker Compose Lab: Creating a Classic Histogram and Observing Buckets

This lab uses two synthetic metric exporters, one generating fast observations and the other generating slow observations. They expose **histograms from synthetic generated numbers**, not real HTTP business requests. Prometheus scrapes both exporters over a Docker Compose network and displays histogram results.

Learners can create the files below **in a separate lab directory**. There is no need to add any files to the lesson module tree.

### 10.1. `app.py`

~~~python
import os
import time
from prometheus_client import Histogram, start_http_server

profile = os.environ.get("PROFILE", "fast")

if profile == "fast":
    # 20 observations/second, mostly low latency.
    durations = [0.05] * 12 + [0.15] * 6 + [0.35] * 2
elif profile == "slow":
    # 2 observations/second, higher latency.
    durations = [0.40, 1.40]
else:
    raise ValueError("PROFILE must be fast or slow")

request_duration = Histogram(
    "demo_request_duration_seconds",
    "Synthetic duration observations in seconds.",
    ["route"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0),
)

route_metric = request_duration.labels(route="/checkout")
start_http_server(8000, addr="0.0.0.0")

while True:
    for value in durations:
        route_metric.observe(value)
    time.sleep(1)
~~~

Here the Python client exposes these series:

~~~text
demo_request_duration_seconds_bucket{route="/checkout",le="0.1"}
demo_request_duration_seconds_bucket{route="/checkout",le="0.25"}
demo_request_duration_seconds_bucket{route="/checkout",le="0.5"}
demo_request_duration_seconds_bucket{route="/checkout",le="1.0"}
demo_request_duration_seconds_bucket{route="/checkout",le="2.0"}
demo_request_duration_seconds_bucket{route="/checkout",le="+Inf"}
demo_request_duration_seconds_count{route="/checkout"}
demo_request_duration_seconds_sum{route="/checkout"}
~~~

`observe` actually increments the histogram's Counter components. `start_http_server` only exposes the `/metrics` endpoint, while observations are generated by the Python loop. The data is deterministic so distributions are easy to compare after a few scrape cycles.

### 10.2. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: classic-histogram-demo
    static_configs:
      - targets: ["fast-app:8000", "slow-app:8000"]
        labels:
          service: checkout
          environment: lab
~~~

The `instance` label distinguishes the two exporters. `service="checkout"` lets them be aggregated into a single service in queries.

### 10.3. `compose.yaml`

~~~yaml
services:
  fast-app:
    image: python:3.12-slim
    environment:
      PROFILE: fast
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  slow-app:
    image: python:3.12-slim
    environment:
      PROFILE: slow
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - fast-app
      - slow-app

volumes:
  prometheus-data:
~~~

Exporter ports are not published to the host. Only the Prometheus UI/API is bound to `127.0.0.1` for local practice. The lab requires network access to pull images and libraries on first run; production should pin image digests/dependencies and apply appropriate network policies, TLS/auth, and security contexts.

### 10.4. Running the Lab and Checking Scrapes

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 fast-app
docker compose logs --tail=30 slow-app

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Both targets `fast-app:8000` and `slow-app:8000` must show UP. On initial startup, the exporters may not be ready immediately while installing `prometheus-client`; check logs and re-check targets after scrape cycles.

### 10.5. Step A — Observing Raw Bucket Values

~~~promql
demo_request_duration_seconds_bucket{job="classic-histogram-demo"}

demo_request_duration_seconds_count{job="classic-histogram-demo"}

demo_request_duration_seconds_sum{job="classic-histogram-demo"}
~~~

In Prometheus **Table** view, compare `le` and values for each instance. For a healthy instance, bucket counts must be non-decreasing in upper-bound order, and `le="+Inf"` should correspond to `_count`.

Do not sum all bucket counts to get total requests: they are cumulative buckets.

### 10.6. Step B — Rate from Each Bucket

~~~promql
rate(demo_request_duration_seconds_bucket{
  job="classic-histogram-demo"
}[1m])

sum by (service, le) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo"
  }[1m])
)
~~~

The first query preserves `instance,route,le`; the second sums both instances into one service. With the synthetic program:

~~~text
fast-app: about 20 observations/s
slow-app: about 2 observations/s
whole service: about 22 observations/s
~~~

Actual rates may fluctuate due to Python loop timing, scrape timing, startup time, and `rate()` extrapolation.

### 10.7. Step C — Bucket Percentage Under 500ms

~~~promql
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.5"
  }[1m])
)
/
sum by (service) (
  rate(demo_request_duration_seconds_count{
    job="classic-histogram-demo"
  }[1m])
)
~~~

From the synthetic profiles:

~~~text
fast-app: 20/20 observations ≤0.5s
slow-app:  1/2 observations ≤0.5s
whole service: (20 + 1) / (20 + 2) = 21/22 ≈ 0.9545 = 95.45%
~~~

This is the **observation-weighted ratio** across the entire service, differing from the average of the two instance ratios:

~~~text
average((20/20), (1/2)) = (100% + 50%)/2 = 75%
~~~

The lab demonstrates that histogram bucket ratios also follow the **sum of numerators / sum of denominators** rule, not an average of per-instance ratios, when calculating a service-wide SLI.

### 10.8. Step D — Calculating Mean Latency

~~~promql
sum by (service) (
  rate(demo_request_duration_seconds_sum{
    job="classic-histogram-demo"
  }[1m])
)
/
sum by (service) (
  rate(demo_request_duration_seconds_count{
    job="classic-histogram-demo"
  }[1m])
)
~~~

Hand-calculating the synthetic values per tick:

~~~text
fast-app:
  12×0.05 + 6×0.15 + 2×0.35 = 2.20 seconds
  count = 20
  mean = 2.20/20 = 0.11 s

slow-app:
  0.40 + 1.40 = 1.80 seconds
  count = 2
  mean = 1.80/2 = 0.90 s

total:
  (2.20 + 1.80) / (20 + 2) = 4.00/22 ≈ 0.1818 s
~~~

If you averaged the per-instance means, you would get `(0.11+0.90)/2=0.505s`, **not the request-weighted mean of the service**. `_sum` is essential here because it preserves total durations and enables exact weighting during aggregation.

### 10.9. Step E — Computing p50/p95 for the Service

~~~promql
histogram_quantile(
  0.50,
  sum by (service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="classic-histogram-demo"
    }[1m])
  )
)

histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="classic-histogram-demo"
    }[1m])
  )
)
~~~

Compare p95 when summing bucket rates first versus computing p95 per instance. **Do not expect the average of the two individual p95s to equal the service p95.** Also do not expect the interpolated p95 to match one of the synthetic durations: a classic histogram only knows bucket boundaries, not individual observation values.

### 10.10. Step F — Computing Observations Inside an Interval

~~~promql
# Observations/second falling in (0.25s, 0.5s].
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.5"
  }[1m])
)
-
sum by (service) (
  rate(demo_request_duration_seconds_bucket{
    job="classic-histogram-demo",le="0.25"
  }[1m])
)
~~~

With the synthetic profile, each tick has 2 `0.35s` observations from fast-app and 1 `0.40s` observation from slow-app, so roughly **3 observations/second** fall in `(0.25,0.5]`.

### 10.11. Step G — Inspecting Data via API

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=demo_request_duration_seconds_bucket{job="classic-histogram-demo"}'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_request_duration_seconds_count[1m]))'
~~~

The HTTP API returns `data.resultType="vector"` and elements with labels such as `service`, `instance`, and `le` depending on the expression. If the result is empty, verify targets are UP, raw series exist, the `le` label is correct, and enough samples exist for `rate()`.

### 10.12. Stopping the Lab

~~~bash
docker compose down
~~~

`docker compose down` does not delete the named volume `prometheus-data` by default, so TSDB history will still be visible next time. Do not use volume-removal flags in environments where data must be preserved.

## 11. Recording and Alerting Rules for Classic Histograms

### 11.1. Recording Rules: Requests/s, Below Threshold, and p95

~~~yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_duration_observations:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds_count[5m])
          )

      - record: service:http_duration_le_500ms:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
          )

      - record: service:http_duration:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_request_duration_seconds_bucket[5m])
            )
          )
~~~

Recording rules generate new series on each evaluation. The `[5m]` window is the range of samples read, while `interval:30s` is the write cadence; they do not alter the scrape interval.

To compute the SLI ratio from the two recorded series:

~~~promql
service:http_duration_le_500ms:rate5m
/
service:http_duration_observations:rate5m
~~~

Do not record only p95: keeping the numerator and denominator helps explain whether an alert stems from a traffic spike, missing data, or a genuinely high slow-request rate.

### 11.2. Latency SLO Breach Alert

~~~yaml
groups:
  - name: latency-alerts
    rules:
      - alert: CheckoutLatencySLOBreached
        expr: |
          (
            (
              sum by (service) (
                rate(http_request_duration_seconds_bucket{le="0.5"}[5m])
              )
              /
              sum by (service) (
                rate(http_request_duration_seconds_count[5m])
              )
            ) < 0.95
          )
          and on (service)
          (
            sum by (service) (
              rate(http_request_duration_seconds_count[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Requests under 500ms for {{ $labels.service }} dropped below 95%"
          description: "Inspect bucket le=0.5, count, throughput, and p95."
~~~

The 95% threshold and traffic greater than 1 observation/s are **practice examples**. In production, use agreed SLOs, separate environments/regions, and tune `for` to your detection goals.

### 11.3. If Metrics Disappear, Ratio Alerts Can Go Silent

When either the numerator or denominator lacks series, dividing instant vectors can return an **empty vector**. The alert above may stop firing even when source metrics are broken. You should add:

~~~yaml
groups:
  - name: scrape-presence
    rules:
      - alert: ApiScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
~~~

`up=0` indicates a managed target whose scrape failed, while `absent(up{job="api"})` detects that **no `up` series exist at all** for that job. If one of five replicas vanishes, `absent` across the whole job still will not fire; expected target count/inventory checks are needed if that is a requirement. If Prometheus itself dies, it cannot evaluate rules; external monitoring/HA is needed.

## 12. Cardinality: Buckets Multiply Series Counts Too

### 12.1. How Many Series Does One Label Combination Produce?

Suppose you define **5 finite upper bounds** and the client adds the `+Inf` bucket. The histogram has:

~~~text
6 bucket series (_bucket, one series per le)
1 _count series
1 _sum series
-----------------------------------------
8 time series per label combination
~~~

With 10 instances × 20 route templates × 4 HTTP methods × 5 status classes:

\[
10 \times 20 \times 4 \times 5 = 4,000
\quad\text{label combinations}.
\]

Theoretical total series:

\[
4,000 \times 8 = 32,000\ \text{series}.
\]

With a 15-second scrape interval and all series continuously present:

\[
32,000 \times \frac{60}{15}
=128,000\ \text{samples/minute}.
\]

This is a **theoretical estimate** for a single histogram metric, excluding `_created` if exposed by the client, other metadata, missing combinations, or TSDB compression. Adding more buckets, routes, or dynamic labels drives series counts up very quickly.

### 12.2. Do Not Put Dynamic Metadata in Histogram Labels

Avoid including:

- `user_id`, email, session ID, request ID.
- Raw URLs containing IDs such as `/orders/123456` instead of the template `/orders/{id}`.
- Access tokens, SQL query text, customer identifiers, or secrets.
- Pod UIDs/transaction IDs unnecessary for long-term analysis.
- Exception messages with unbounded distinct values.

Histograms produce **many series per label set**, so high cardinality from a dynamic label is especially expensive. Keep only necessary dimensions such as `service`, `route` template, `method`, `status_class`, and `environment` where appropriate.

### 12.3. Choosing Bucket Boundaries by Goal

For instance, if an SLO requires 95% of requests ≤300ms, you should include a `le="0.3"` bucket. If you care about the 1–3 second tail, adding boundaries in that region improves p95/p99 estimation accuracy.

Avoid adding excessive buckets just to make charts "look prettier"; weigh:

1. SLO thresholds and the precision required near those thresholds.
2. Typical latency distribution of the service.
3. Traffic volume and statistical reliability of quantiles over the window.
4. Costs of series count, samples, network/remote write, and query latency.
5. Ability to maintain the **same bucket configuration across all replicas**.

Adding new buckets during a rollout creates new series and does **not rewrite history** in TSDB. Historical queries may span periods with differing bucket counts; exercise caution when aggregating across before/after changes.

## 13. How Do Classic Histograms, Summaries, and Native Histograms Differ?

| Characteristic | Classic histogram | Summary with quantiles | Native histogram |
| --- | --- | --- | --- |
| Exposition/TSDB | Multiple float series `_bucket`, `_sum`, `_count` | `_sum`, `_count`, and optional quantile samples | Native histogram samples containing the distribution |
| How boundaries are represented | `le` label | Typically does not use `le` for quantiles | Bucket layout inside the sample |
| Can distributions be merged across replicas? | **Yes**, sum identical bucket boundaries before quantile | Quantiles cannot be merged directly into a global quantile | **Yes**, when schemas/layouts are compatible |
| p95 in Prometheus | `histogram_quantile` over bucket rates | Client-computed quantiles; should not avg/sum into global p95 | `histogram_quantile` over histogram rates |
| Mean | Total `_sum` / total `_count` via rates | `_sum/_count` via rates if present | `histogram_avg(rate(...))` or `histogram_sum/histogram_count` |
| Cardinality | Scales with `le` buckets × labels | Scales with quantile labels plus sum/count | Fewer time series possible, but histogram samples are more complex |

The `_bucket`/`le` expressions in this lesson apply to **classic histograms**. Do not attempt to query a native histogram by adding a fake `le`, and do not average Summary quantiles to compute a service-wide p95.

### 13.1. Classic and Native May Be Exposed Simultaneously

During an instrumentation transition, both classic `_bucket` series and the base native histogram metric may coexist. Do not blindly sum classic `_count` with `histogram_count(native)` if they count the same request—that risks **double counting**.

Native histograms also carry semantics around histogram sample types, schema compatibility, and annotations when mixing float/native samples; that is a more advanced topic and should not be conflated with the classic float bucket series covered here.

## 14. Troubleshooting: When p95, Bucket, or Count Graphs Look Wrong

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `_bucket` missing | Histogram instrumentation not enabled, wrong metric name, relabeled out | `/metrics`, `/targets`, client/SDK config |
| Only `_count`/`_sum` present | Timer bucket output disabled or Summary used instead of histogram | Check metric type and distribution settings |
| Bucket selector `le="0.3"` empty | Exporter does not define bound 0.3 | Query `_bucket` without filtering `le` to list boundaries |
| Bucket counts decrease from lower to higher bound | Inconsistent collector, query mixing incompatible bounds, source bug | Compare per `instance`/`le`, check labels and scrapes |
| `_bucket{le="+Inf"}` differs from `_count` | Mismatched labels, different groups/sources, unsynchronized metric scrape | Compare identical label sets, time windows, metric names |
| `histogram_quantile` empty | Missing series, dropped `le`, stale data, or too few samples in window | Raw buckets, `rate`, labels, `up` |
| `histogram_quantile` returns NaN | No observations, missing `+Inf`, or invalid bucket structure | Check `_count`, buckets, annotations |
| p95 too high or unstable | Buckets too coarse or traffic too low | Compare mean/count/buckets, tune window and bounds |
| Service-wide p95 differs from per-instance p95 | Expected consequence of distribution merging, not necessarily a bug | Check `sum by(service,le)` |
| Global p95 spikes or drops after rollout | Some replicas changed bucket layout | Compare `le` lists by `instance`, release configs |
| Mean differs from p95 | They are two different statistics | Use `_sum/_count` for mean, bucket quantile for p95 |
| Rate empty while raw count exists | Window W too short, fewer than two samples | `count_over_time`, scrape interval, timestamps |
| Counter rate spikes after restart | Aggregated before `rate()`, scrape gaps | Switch to `sum(rate(...))`, inspect resets |
| Bucket interval query returns negative | Heterogeneous sources, missing buckets, or missing time series | Compare labels, identical window, monotonicity, resets |
| Grafana "No data" despite metrics endpoint showing lines | Data source URL, scrape path, permissions, filters, query step | Prometheus Table, `up`, Targets, Grafana Query inspector |
| TSDB head series surging | Added buckets, routes/status/instance labels | `prometheus_tsdb_head_series`, series cardinality |
| SLO alert silent when target breaks | Missing vector or empty denominator, rule produces no elements | `up`, inventory, numerator/denominator, rules |

### 14.1. Eight-Step Runbook

1. **Verify source:** does the application expose `# TYPE ... histogram` and `_bucket/_count/_sum` series?
2. **Check scrape:** target `up`, scrape URL/path, HTTP errors, discovery/relabeling.
3. **Read one instance first:** do raw `_bucket`, `le`, `_count`, and `_sum` follow cumulative logic?
4. **Check boundary sets:** do all replicas share the same `le` set and metric units?
5. **Check timing:** does `[W]` contain enough samples for `rate()`, and are there Counter resets?
6. **Check aggregation:** `rate` each series before `sum by(service,le)`; are selectors accidentally mixing environments/routes?
7. **Check formulas:** mean needs `_sum/_count`, threshold SLI needs bucket/count, quantile needs `histogram_quantile`.
8. **Check downstream:** recording/alerting rules, Grafana query inspector, bucket schema rollouts, cardinality, and API annotations.

Investigate the **first stage where data diverges from expectations**, rather than patching with `or vector(0)` or raising `scrape_interval` before knowing why.

## 15. Self-Check Questions and Exercises

1. What does `le` stand for? Which observations does `_bucket{le="0.5"}` count?
2. Why does `B(0.5)` already include observations belonging to `B(0.1)` and `B(0.25)`?
3. Given B(0.1)=20, B(0.25)=55, B(0.5)=85, B(1)=97, B(+Inf)=100, how many observations lie in `(0.25,0.5]`?
4. Why does summing all cumulative buckets fail to give total requests?
5. How does `_count` differ from the PromQL function `count(metric)`?
6. What does `_bucket{le="+Inf"}` mean, and why does it normally equal `_count`?
7. When `_sum=28.4s` and `_count=100`, what is the mean latency?
8. Why does `rate(_sum[5m])/rate(_count[5m])` work for non-negative durations, yet require caution if observations can be negative?
9. Write a query for requests/s from `_count` by `service`, with two replicas that may restart.
10. Why is `sum by(service,le)(rate(_bucket[5m]))` more accurate than `rate(sum by(service,le)(_bucket))`?
11. Calculate the estimated p95 from the example where 85 observations are ≤0.5s and 97 observations are ≤1s out of 100 total observations.
12. Why does an estimated p95 not necessarily equal any actual observation?
13. Why must the `le` label be preserved before calling `histogram_quantile(0.95, ...)`?
14. Why is the average of per-instance p95s not the service-wide p95?
15. Write the SLI "≥95% requests ≤500ms" using `_bucket{le="0.5"}` and `_count`.
16. With a 300ms SLO but only 250ms and 500ms buckets, can you determine the exact fraction ≤300ms?
17. The lab has 20 observations/s from fast-app and 2 observations/s from slow-app, with 21 observations/s ≤500ms. Compute the service-wide ratio and compare it to the average of the two individual ratios.
18. Why can `sum by(service,le)` yield a distorted distribution if replicas use different `le` sets?
19. A service has 4,000 label combinations and 6 bucket series plus `_sum` and `_count`. What is the total number of time series?
20. Why does `_sum/_count` differ from p95 and from the fraction below a threshold?
21. Is `_bucket` semantically a Counter or a Gauge? If it resets, which function should you use?
22. What is the fundamental difference between a classic histogram, Summary quantiles, and a native histogram?
23. If a target disappears from discovery, will a ratio alert using bucket/count reliably detect it? What else is needed?
24. Design a dashboard with at least six panels for diagnosing latency: throughput, mean, p50, p95, threshold SLI, scrape health, and per-instance breakdown.

**Reference answers:**

- (1) `less than or equal`, cumulative observations ≤bound. (2) Larger buckets include all smaller buckets. (3) `85−55=30`.
- (4) One observation appears in multiple cumulative buckets. (5) `_count` is the observation count; `count()` counts vector elements/time series.
- (6) The +Inf bound includes everything, typically equaling total observations. (7) `0.284s=284ms`.
- (8) For non-negative durations sum increases; negative observations can cause `_sum` to decrease. (9) `sum by(service)(rate(metric_count[5m]))`.
- (10) Per-series rate handles resets first. (11) `0.5 + (95−85)/(97−85)×0.5 ≈ 0.917s`. (12) Interpolation inside the bucket; individual durations are not stored.
- (13) Classic `le` carries the upper-bound dimension. (14) Quantiles are non-linear; the distribution must be merged first. (15) `sum(rate(bucket{le="0.5"}))/sum(rate(count))` with matching labels.
- (16) No, only the two surrounding bounds exist. (17) `21/22≈95.45%`; average `(100%+50%)/2=75%`.
- (18) Each bound may include different numbers of instances, making the summed distribution inconsistent. (19) `4,000×8=32,000` series.
- (20) Mean comes from sum/count, quantiles from buckets, SLI from bucket/count. (21) Counter; apply `rate/increase` then aggregate.
- (22) Classic uses float bucket series; Summary quantiles are client-computed; native histograms store the distribution in a sample.
- (23) No; you need `up`, `absent`, and expected-target inventory/external monitoring. (24) Include at least the listed panels with consistent labels.

## 16. Operational Checklist and References

Before deploying a classic histogram dashboard or SLO alert:

- [ ] Verify the metric is a true **classic histogram**, including `_bucket`, `_count`, `_sum`, and `+Inf` bucket.
- [ ] Understand `le` is a **cumulative upper bound**, not a discrete bucket.
- [ ] Have a bucket bound matching the SLO threshold; do not infer nonexistent thresholds.
- [ ] Ensure `_sum` has the right unit and semantics; do not assume all histogram sums are monotonic if observations can be negative.
- [ ] Apply `rate()/increase()` on Counter series before aggregating to avoid reset errors.
- [ ] Compute mean from total `_sum` duration / total `_count` observations, not by averaging per-instance means.
- [ ] Compute quantiles via `histogram_quantile` after `sum by(service,le)`; do not average per-instance p95s.
- [ ] Ensure numerator/denominator of an SLI share the same time window, labels, and observation population.
- [ ] Do not treat zero denominators, missing series, or NaN as 0% error.
- [ ] Ensure all replicas use identical bucket boundaries when merging distributions.
- [ ] Ensure Grafana and Alertmanager display proper units, 0–1 percentages, and data status.
- [ ] Keep an `up`/target inventory panel because ratios and quantiles lose series when scrapes fail.
- [ ] Review buckets × instances × routes × statuses, cardinality, and TSDB performance.
- [ ] Never place raw URLs, user IDs, emails, tokens, or secrets into histogram labels.
- [ ] Verify actual metric names and labels for your client/exporter version during integration.

Official sources for checking syntax and semantics:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — cumulative buckets, `_sum`, `_count`, SLOs, and quantiles.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, and edge cases.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, vector matching, and aggregation.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter/Gauge/Histogram/Summary.
- [Prometheus — Naming best practices](https://prometheus.io/docs/practices/naming/) — units, labels, and metric design.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/) — further comparison with native histograms.
- [Prometheus Python client](https://github.com/prometheus/client_python) — examples for instrumenting histograms and exposition output.

**Conclusion:** A classic histogram is a family of Counter time series describing a distribution via **cumulative bucket counts**. Read `le` to understand thresholds, use `_count` for total observations, `_sum` for total value, and `_bucket` for SLIs/quantiles. When computing across multiple replicas, use **`rate → sum preserving le → histogram_quantile`** for p95, **`sum(rate(_sum))/sum(rate(_count))`** for mean, and **`sum(rate(bucket_threshold))/sum(rate(_count))`** for threshold ratios. Do not treat histograms as per-observation exact data, and do not let a dashboard showing a healthy p95 hide missing targets or critical series.
