# Accuracy, Cost, and Aggregation Trade-Offs Between Histograms and Summaries

## 1. Why Must We Choose the Right Metric Type for Latency?

Suppose a payment service has three replicas and needs to track the following requirements:

- Does **p95** (the 95th percentile) latency exceed 400 ms?
- Does the ratio of requests completing within **300 ms** meet a 99% SLO target?
- Can data be aggregated across all replicas, Pods, and deployment zones?
- How much application memory, CPU, scrape overhead, and TSDB storage will the measurement cost?

Both Prometheus **histograms** and **summaries** are used to measure observation distributions, such as request processing durations or payload sizes. They typically come with three fundamental measurements: observation count, sum of observed values, and distribution details. However, these two types **encode distributions differently**, creating distinct trade-offs in accuracy, cost, and aggregability.

This is essential knowledge for operating Prometheus: metric type choice directly affects label design and cardinality, PromQL queries, recording/alerting rules, Grafana dashboards, scrape load, and TSDB storage costs.

**Practical guidance:** for latency that must be aggregated across multiple replicas or needs SLO thresholds adjustable in PromQL, histograms are usually the more convenient choice. Summaries can fit when client-computed quantiles are needed for a standalone stream and aggregation limits are accepted. Native histograms extend histogram capabilities with a different bucket representation than classic histograms; verify support across both clients and storage/query backends.

### Lesson Objectives

After this lesson, you will be able to:

1. Accurately describe the data emitted by classic histograms, native histograms, and summaries.
2. Distinguish error in **measured value** from error in **quantile rank**.
3. Write queries for p95, mean, and ratio of requests under a threshold for histograms.
4. Explain why averaging summary quantiles does not yield system-wide p95.
5. Approximate the number of time series of classic histograms and summaries from labels, buckets, and quantiles.
6. Choose configurations suited for SLOs, alerting, dashboards, and resource budgets.

## 2. What Is a Quantile and Why Is It Hard to Aggregate?

A quantile represents a position in a distribution. For p95, it can be understood approximately as **95% of observations having values no larger than the p95 threshold**, depending on the quantile definition/method used.

For example, with 100 requests: 95 requests respond under 300 ms and 5 requests are slower. p95 tells you the threshold below which roughly 95% of requests fall; it does not say *every* request is faster than that threshold.

Common misconceptions:

- **p95 differs from the mean.** A handful of very slow requests can raise the mean, whereas their effect on p95 depends on their rank in the distribution.
- **p95 differs from "95% of requests meet the SLO."** To know the ratio meeting a 300 ms threshold, directly compute the ratio of observations `<= 300 ms` if the measurement supports it.
- **The p95 of multiple groups differs from the average of each group's p95.** To compute system-wide p95, you need the distribution weighted by each group's observation count, not just individual group quantiles.
- Quantiles at very low traffic fluctuate heavily. One anomalous request can drastically shift a quantile computed over a small window.

Two-replica example:

| Replica | Requests in Same Interval | Simple Distribution | Individual p95 |
| --- | ---: | --- | ---: |
| A | 100 | All 100 requests take 100 ms | 100 ms |
| B | 10 | All 10 requests take 1,000 ms | 1,000 ms |

Averaging the two p95 values gives `(100 + 1000) / 2 = 550 ms`. Yet when combining all 110 requests, 100/110 (about 90.9%) are at 100 ms and 10/110 (9.1%) are at 1,000 ms. **System-wide p95 is 1,000 ms** in this example. Averaging per-replica p95s produced the wrong answer.

Therefore, the critical question when choosing a metric is: **is enough distribution data preserved to recompute quantiles after merging multiple sources?**

## 3. What Does a Classic Histogram Store?

A **classic histogram** places observed values into buckets with predefined boundaries. Each bucket answers: "How many observations have a value less than or equal to this boundary?"

With metric `http_request_duration_seconds` and boundaries `0.1`, `0.3`, `0.5`, and `1.0` seconds, an exporter might emit:

```text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.1"} 40
http_request_duration_seconds_bucket{le="0.3"} 90
http_request_duration_seconds_bucket{le="0.5"} 98
http_request_duration_seconds_bucket{le="1.0"} 99
http_request_duration_seconds_bucket{le="+Inf"} 100
http_request_duration_seconds_sum 22.7
http_request_duration_seconds_count 100
```

These are illustrative figures at one point in time, not real series history. Bucket values must be non-decreasing across boundaries because classic buckets are **cumulative**:

| Bucket `le` | Observations ≤ Boundary | Observations in Disjoint Interval |
| --- | ---: | ---: |
| `0.1` | 40 | 40 |
| `0.3` | 90 | 50 |
| `0.5` | 98 | 8 |
| `1.0` | 99 | 1 |
| `+Inf` | 100 | 1 |

A classic histogram produces:

- `<name>_bucket{le="..."}`: counter for each bucket, including the mandatory `le="+Inf"` bucket.
- `<name>_sum`: total sum of observed values.
- `<name>_count`: total count of observations.

The `le` label stands for *less than or equal*. The `+Inf` bucket contains all observations, so for the same source labels its value in principle equals `_count`.

Because buckets count **cumulatively**, buckets sharing the same boundary can be summed across replicas. Consequently, Prometheus preserves distribution data at bucket-boundary granularity to recompute group-wide quantiles in PromQL.

### 3.1. Buckets Determine Resolution

Classic histograms **do not store exact individual latencies**. If an observation falls in (300 ms, 500 ms], buckets only reveal that it did not exceed 500 ms and exceeded 300 ms when taking the difference of two buckets.

When estimating a quantile from buckets, Prometheus must interpolate inside the bucket containing the quantile rank. For finite classic buckets, `histogram_quantile()` assumes a uniform distribution inside the bucket for linear interpolation. That assumption does not necessarily match the true distribution.

In the histogram above there are 100 observations; 90 observations ≤ 0.3 s and 98 observations ≤ 0.5 s. The p95 rank falls in bucket (0.3, 0.5]. An illustrative interpolation is:

```text
estimated_p95
  = 0.3 + ((95 - 90) / (98 - 90)) * (0.5 - 0.3)
  = 0.425 seconds
```

**425 ms is only an estimate.** Without raw data, there is no way to know whether the 8 requests in bucket (0.3, 0.5] actually clustered near 310 ms or 490 ms. This is a resolution limit along the **measurement unit** (seconds, bytes, etc.).

Accuracy improves when buckets around regions of interest are placed thoughtfully, though more buckets increase time-series cost in classic histograms.

### 3.2. Designing Buckets Around SLOs

Suppose an SLO specifies "at least 99% of requests finish ≤ 300 ms." A bucket at `le="0.3"` directly answers that question. No inference from p95 is required.

If another SLO sits at 500 ms, consider a `0.5` bucket. If the system has multiple SLO thresholds, pick a boundary set covering them plus the ranges needing analysis. Evenly spaced buckets are unnecessary: concentrating buckets near critical thresholds is usually more useful.

Sparse buckets make quantiles inaccurate. Overly dense buckets cause classic histograms to generate many series and raise load on exporters, Prometheus, TSDB, and queries.

## 4. What Does a Summary Store?

A **Summary** also tracks observation count and sum of observed values; depending on instrumentation library settings, it can precompute quantiles on the client side.

Example:

```text
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{quantile="0.5"} 0.115
http_request_duration_seconds{quantile="0.9"} 0.240
http_request_duration_seconds{quantile="0.99"} 0.890
http_request_duration_seconds_sum 168.2
http_request_duration_seconds_count 1000
```

Components:

- `<name>{quantile="0.5"}`: p50 estimate computed by the client.
- `<name>{quantile="0.9"}`: p90 estimate at the client.
- `<name>{quantile="0.99"}`: p99 estimate at the client.
- `<name>_sum`: sum of recorded observations.
- `<name>_count`: number of recorded observations.

Unlike classic histograms, summaries **do not export buckets that can be summed to reconstruct a distribution**. Quantiles are precomputed values for one specific stream of observations.

Some clients only export `_sum` and `_count` **without exporting quantiles**; whether quantiles exist and how they are computed depend on the library and configuration. Do not assume every summary exposes p95 merely because the metric is declared as a summary.

### 4.1. Client-Side Time-Windowed Quantiles

Many summary libraries support quantiles over a sliding window, often via parameters like observation retention duration and *age buckets*. In that case:

- `_sum` and `_count` are usually cumulative totals since process start, unless reset.
- `quantile="..."` samples reflect the observation distribution in the window maintained by the client.
- The summary quantile calculation window **does not automatically change** when you change Grafana's time range or use a different PromQL range selector.
- When the window has no observations, how quantiles are emitted (e.g., undefined/NaN) depends on the client.

Therefore, a client-computed summary p95 over a 10-minute window and a histogram p95 queried with `rate(...[5m])` describe **two different observation intervals**. Comparing them without knowing their time windows can lead to wrong conclusions.

### 4.2. Summary Error Lies on the Quantile Axis

For a summary using an approximate quantile algorithm with target objectives, error is usually specified in **quantile rank**, not milliseconds.

For instance, an objective "p95 with ±0.01 tolerance" roughly means the computed value is controlled within the p94–p96 rank band per client guarantees/algorithm—it does **not** mean latency accuracy within ±10 ms.

Suppose a distribution jumps sharply from 100 ms to 2 seconds near p95. A tiny deviation in quantile rank can still cause a massive error in **latency value**.

Exact guarantees depend on the algorithm, objective settings, sample size, and client implementation. Do not apply a single error formula to every summary library.

## 5. Where Do Histogram and Summary Errors Differ?

| Aspect | Classic Histogram | Client-Computed Summary Quantile |
| --- | --- | --- |
| Retained information | Cumulative counts in bucket intervals | Estimates of configured quantiles |
| Error axis | **Observed value**: lies within bucket, interpolation depends on boundaries | **Quantile rank**: per configured accuracy/algorithm |
| Post-collection adjustment | Can query p50, p95, p99 from the same buckets | Cannot compute accurate new quantiles from exported ones if client didn't emit them |
| Improving accuracy | Add/adjust buckets near regions of interest | Tighten objective/tolerance, if library supports it |
| Tail accuracy | Depends on buckets at p95/p99 and sample count | Depends on quantile accuracy and sample window |
| Can compute system-wide quantiles? | Can estimate from buckets summed across targets | Cannot derive accurately from individual quantiles |
| SLO "what percent ≤ threshold T"? | Direct calculation if a `le="T"` bucket exists | Cannot derive accurately from a few exported quantiles |

Key observation: **neither type is always more accurate under all conditions**.

- If you need to estimate p99 near 300 ms and have narrow buckets around that region, a classic histogram can yield a good estimate.
- If a bucket jumps straight from 100 ms to 1 second, p99 interpolated from the histogram can be off by hundreds of milliseconds.
- A well-configured summary can estimate an instance's own quantiles with suitable rank accuracy, yet fails to provide enough data to merge quantiles across instances.
- For both types, overly short windows or very low traffic prevent p95/p99 from being stable enough to evaluate small changes.

### 5.1. Exact Quantiles vs. Approximate Quantiles

If *exact per-request quantiles* are required, Prometheus is not designed to store every raw observation using histograms/summaries. Systems needing absolute exactness across all samples usually retain or query granular event data elsewhere at higher cost. In operational monitoring, approximate quantiles are normally accepted because the goal is tracking trends, catching regressions, and evaluating SLOs.

## 6. Aggregability: The Decisive Difference

Classic histograms allow **summing each bucket counter sharing the same boundary and measurement meaning** across instances. Then `histogram_quantile()` estimates the quantile on the merged distribution.

Suppose we have three instances, all exporting `http_request_duration_seconds_bucket` with identical bucket layouts. Querying job-wide p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

Explanation:

1. `rate(...[5m])` computes per-second growth rates of each bucket counter over a 5-minute window, handling counter resets.
2. `sum by (le, job)` sums matching bucket boundaries across the job's instances.
3. `histogram_quantile(0.95, ...)` interpolates p95 on the merged bucket set.
4. The result is one p95 per `job` value.

You must **preserve the `le` label** when computing classic histogram quantiles: it defines bucket boundaries. Dropping `le` too early strips Prometheus of the bucket structure needed for interpolation.

### 6.1. Why Not Average Summary p95s?

If three instances export:

```promql
http_request_duration_seconds{job="checkout-api",quantile="0.95"}
```

Do not use:

```promql
# WRONG if the goal is p95 across all requests:
avg by (job) (
  http_request_duration_seconds{
    job="checkout-api",
    quantile="0.95"
  }
)
```

Each summary quantile is a single number summarizing an instance's own distribution; it does not reveal how many observations fell into each interval. An unweighted average ignores traffic differences; **even a `_count`-weighted average fails to reconstruct the true p95 of the combined set**.

Similarly, `max` of instance p95s gives **the highest p95 among instances**, not system-wide p95. That value can be useful for "slowest replica," provided dashboards/alerts name the measurement accurately.

Summaries can still aggregate **sum** and **observation count** to compute the mean, provided data shares the same meaning and observations are non-negative when applying `rate` to `_sum`:

```promql
sum(rate(http_request_duration_seconds_sum{job="checkout-api"}[5m]))
/
sum(rate(http_request_duration_seconds_count{job="checkout-api"}[5m]))
```

This is **mean latency**, not p95. If the quantity can have negative values, `_sum` can decrease and lose monotonic counter behavior; review whether `rate` applies.

### 6.2. Aggregating Histograms by the Right Label Dimensions

When needing p95 per service route, keep `route`:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(
      http_request_duration_seconds_bucket{
        job="checkout-api"
      }[5m]
    )
  )
)
```

When needing service-wide p95, drop `instance` and `pod` from grouping; when analyzing per instance, keep `instance`:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

**Prerequisite:** only aggregate histograms that share the same unit, metric meaning, and comparable buckets. For classic histograms, input series in each group should share the same bucket layout. Mismatched bucket sets can render the result invalid as a joint distribution; standardizing buckets at instrumentation is the safe approach.

## 7. Threshold-Based SLO Evaluation: Histograms Have a Clear Advantage

Suppose a service sets an SLO: **at least 99% of requests ≤ 300 ms** over an appropriate evaluation interval. Configure the histogram with bucket `le="0.3"`.

Ratio of requests meeting the threshold in 5 minutes:

```promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      job="checkout-api",
      le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    http_request_duration_seconds_count{
      job="checkout-api"
    }[5m]
  )
)
```

The numerator counts the rate of observations ≤ 300 ms; the denominator is the rate of all observations. The ratio lies in [0, 1] when data is consistent and total traffic > 0.

Ratio of **requests exceeding the threshold**:

```promql
1 -
(
  sum(
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      le="0.3"
    }[5m])
  )
  /
  sum(
    rate(http_request_duration_seconds_count{
      job="checkout-api"
    }[5m])
  )
)
```

Results support **error budget**, burn-rate, and SLO alerting models based on bad-request ratios. In production, account for low traffic, zero denominators, incomplete warmup periods, and SLO evaluation windows.

Do not substitute this measurement with a condition like "`p95 < 0.3`" if the real SLO contract is "99% of requests ≤ 300 ms." A p95 at 300 ms does not equal p99, and quantiles do not directly reveal compliance at another threshold without sufficient distribution info.

### 7.1. When a New Threshold Is Desired Without a Matching Bucket

If a histogram previously only had `0.25` and `0.5` buckets, you cannot read the **exact** ratio below `0.3` from those two buckets. Interpolation/estimation is possible in some cases, yet the measurement does not directly count requests under the new threshold.

Therefore, choosing buckets around SLO thresholds that may evolve reduces the need to modify instrumentation later. For many flexible thresholds, consider native histograms for broader resolution while evaluating resource and feature support.

## 8. Instrumentation and Storage Cost: Counting the Right Resources

"Fewer time series" does not automatically mean "fewer resources." Actual costs include:

- **Application CPU and memory:** updating bucket counters, managing observation structures, and computing quantiles.
- **Series count in Prometheus:** affects memory, TSDB index, WAL, and sample send/receive overhead.
- **Sample size and ingest rate:** each scrape can produce many samples; native histograms have more complex samples than ordinary floats.
- **Query cost:** computing `rate`, `sum`, and `histogram_quantile` over many series/buckets across long ranges.
- **Remote storage cost:** encoding, compatibility, and bandwidth when shipping data to long-term storage.
- **Label cardinality:** combinations of `job`, `instance`, `route`, `method`, `status`, and other labels.

### 8.1. Classic Histogram Series Count

Suppose a classic histogram has `B` **finite** bucket boundaries, plus the `+Inf` bucket, `_sum`, and `_count`. For a typical label combination, it creates roughly:

```text
series_per_labelset = B + 1 (+Inf) + 1 (_sum) + 1 (_count)
                    = B + 3
```

For instance, 8 finite boundaries create about `8 + 3 = 11` series per label combination.

With 10 instances, 6 routes, and 3 status groups, assuming all combinations actually occur:

```text
labelsets = 10 × 6 × 3 = 180
classic_histogram_series ≈ 180 × 11 = 1,980
```

This counts **a single histogram metric**, excluding other metrics, uninitialized labelsets, target churn over time, and exporter implementation details.

Adding buckets adds series per label combination. Adding a `user_id` label with hundreds of thousands of values can cause severe cardinality growth for histograms.

### 8.2. Summary Series Count

If a summary emits `Q` quantiles, one `_sum`, and one `_count`, series per label combination is roughly:

```text
summary_series_per_labelset = Q + 2
```

For example, 3 quantiles (p50, p90, p99) produce roughly 5 series per label combination. With 180 label combinations, about 900 series.

**However, summaries are not necessarily cheaper in application CPU/memory:** the client may have to maintain data structures, time windows, and quantile estimation algorithms; per-observation update cost depends on algorithm and configuration. At high traffic and many label sets, client-side quantile computation cost can be substantial.

Some summary libraries only emit `_sum` and `_count`; then there is no quantile cost, yet no quantiles to query either.

### 8.3. Comparing Cost Beyond Series Count Alone

| Cost Source | Classic Histogram | Summary with Client Quantiles |
| --- | --- | --- |
| Recording one observation in client | Increment counter and buckets | Maintain observation stats and quantile estimator; client-dependent |
| Series per labelset | `B + 3` for `B` finite buckets | `Q + 2` for `Q` quantiles |
| Increasing resolution | Add buckets → more series | Tighten quantile objectives → higher client algorithm/memory cost depending on client |
| Quantile computation | Prometheus side at query time | Client side before scrape |
| Multi-instance aggregation | Yes, via matching buckets | No for quantiles |
| Changing quantile after storage | Yes, within old bucket resolution | Only quantiles exported by client |
| SLO threshold analysis | Yes if bucket sits at threshold | Lacks full distribution to do so |

Thus, your choice must rest on **required granularity, label combinations, observation frequency, aggregability, and resource budgets**, not a single "fewer series" number.

## 9. How Do Native Histograms Change the Equation?

A **native histogram** is a histogram form with a different histogram sample representation than classic histograms. Instead of exporting numerous separate `_bucket` float series per `le`, it can transmit and store a single **histogram sample** holding bucket, count, and sum info in native representation.

Native histograms have notable characteristics:

- Can use a standard exponential bucket schema, covering a wide value range with useful resolution.
- Distribution data can still be **aggregated across instances** via PromQL when histograms are compatible.
- Usually reduces the count of **individual time series** compared to classic histograms with many boundaries; yet each histogram sample carries complex data and can contain many buckets.
- Storage, memory, and network costs depend on schema, resolution, populated bucket count, scrape rate, and storage backend.
- Native histogram support can vary across Prometheus versions, instrumentation libraries, remote write/remote storage, dashboards, and intermediate processors. Verify the entire data path before migrating.

### 9.1. Querying Native Histogram p95

Suppose `http_request_duration_seconds` is exported as a **native histogram**; you can query:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="checkout-api"}[5m])
  )
)
```

Unlike classic histograms:

- **Classic:** queries `..._bucket` series and must preserve the `le` label.
- **Native:** queries the histogram metric `http_request_duration_seconds` directly; no `le` label is needed to aggregate.

Both allow merging distributions before estimating quantiles, though interpolation and accuracy depend on their respective bucket structures. Native histograms do not turn estimated quantiles into exact quantiles.

### 9.2. Computing Native Histogram Mean

Example computing job-wide mean from a native histogram:

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="checkout-api"}[5m])
  )
)
```

Semantically, this is `sum/count` of the distribution, not p95. If you want to track the ratio of observations below a threshold directly with native histograms, use an appropriate function like `histogram_fraction()` and note that the ratio may be interpolated when the threshold does not match a bucket boundary.

### 9.3. Do Not Confuse Classic and Native

An application or migration may involve both classic and native formats. Before writing recording rules and dashboards, verify which format the metric is ingested in, whether PromQL functions expect float samples or histogram samples, and whether downstream systems preserve native histograms.

Do not use `sum by (le) (rate(metric_bucket[5m]))` for native histograms if the source does not emit `_bucket` series. Conversely, do not run native histogram queries on a metric that only emits classic float series.

## 10. Choosing Histogram, Summary, or Native Histogram by Need

| Need | Classic Histogram | Client-Quantile Summary | Native Histogram |
| --- | --- | --- | --- |
| Single-instance p95/p99 | Yes, within bucket error | Yes, when client supports quantiles | Yes |
| Multi-replica p95/p99 | **Well suited** via bucket summation | **Unsuitable** with per-instance quantiles only | **Well suited** when tooling is compatible |
| Switch p95 to p99 in dashboard | Yes, without instrumentation changes (within bucket limits) | No if p99 wasn't exported | Yes |
| Ratio ≤ fixed SLO threshold | **Very suitable** if bucket matches threshold | Not directly | Estimable; accuracy depends on boundaries/schema |
| Frequently changing SLO thresholds | Requires proactive buckets | Inflexible | Potentially more flexible with suitable resolution |
| Minimize float series count | Can be costly with many buckets | Can use fewer series | Usually fewer individual series than classic, but complex samples |
| Broad legacy ecosystem support | Widespread | Widespread, though quantile support varies by client | Must verify versions/clients/remote storage |
| Tight client CPU limits | Usually predictable counter/bucket updates | Quantile algorithm can be expensive | Depends on native implementation |
| Multi-cluster SLO alerting | Suitable if labels/buckets are consistent | Should not merge summary quantiles | Suitable when native pipeline is supported |

### Decision Process

1. **Need to aggregate across instances, zones, or clusters?** If yes, prefer histograms. Summary quantiles cannot recompute system-wide quantiles.
2. **Have fixed SLO thresholds?** With classic histograms, place buckets right at thresholds to count SLO compliance directly.
3. **Need flexibility across many quantiles/thresholds?** Consider native histograms and required resolution; benchmark actual cost.
4. **Need high compatibility with current exporters and backends?** Classic histograms are usually easiest to deploy. Verify the data path before picking native.
5. **Only need single-instance quantiles and client has a suitable algorithm?** Summary can work; accept limited aggregability and client CPU cost.
6. **Have many high-churn labels?** Reduce cardinality before increasing distribution resolution; even an optimal metric type becomes expensive with bad labels.

## 11. Example Design for an HTTP Service

Suppose `checkout-api` runs 12 replicas, has 8 normalized routes, 3 status groups, and requires:

- Querying service-wide p95 in Grafana.
- Alerting if fewer than 99% of requests finish within 300 ms.
- Drilling down by route and instance.
- Keeping metric processing overhead and cardinality under control.

A practical choice is a classic histogram with buckets clustered around 300 ms:

```text
http_request_duration_seconds
finite_buckets_seconds:
  0.025, 0.05, 0.1, 0.2, 0.3, 0.4, 0.6, 1.0, 2.5, 5.0
labels:
  route: "/checkout/{id}"  # route template, not URL with real ID
  method: "POST"
  status_class: "2xx"
```

This is a **design specification**, not a `prometheus.yml` snippet to paste into Prometheus. Buckets and metric labels are configured in the application's instrumentation library; Prometheus scrapes the emitted series.

Design choices:

- Bucket `0.3` measures the SLO condition directly.
- Buckets `0.2`, `0.3`, `0.4` near the region of interest make quantile estimates less coarse.
- Routes are normalized to `/checkout/{id}`, avoiding per-transaction IDs in labels.
- `status_class` has far fewer values than detailed error messages.
- `instance` comes from Prometheus target configuration, supporting drill-down without forcing the app to emit it.

With 10 finite bucket boundaries, each label combination creates `13` series (`10 + +Inf + _sum + _count`). If all 12 instances × 8 routes × 3 status_class combinations emit data, this reaches:

```text
12 × 8 × 3 × 13 = 3,744 series
```

If multiple `method` values are added, multiply further by the actual method count. That is why cardinality must be calculated as the **product of label cardinalities**, not just bucket count.

### 11.1. Grafana Dashboard: Service-Wide p95

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

Aggregates across the entire job, so differences between routes are hidden. If per-route p95 is needed, use:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

### 11.2. Recording Rule to Reduce Repeated Query Cost

If multiple dashboards and alerts reuse the same merged distribution, precompute bucket rates via a recording rule:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: job:request_duration_seconds_bucket:rate5m
        expr: |
          sum by (job, le) (
            rate(http_request_duration_seconds_bucket{
              job="checkout-api"
            }[5m])
          )
```

Then query:

```promql
histogram_quantile(
  0.95,
  job:request_duration_seconds_bucket:rate5m{
    job="checkout-api"
  }
)
```

Recording rules avoid repeating `rate` and `sum` across queries, but add stored series that must be managed. Do not pre-record too many variants by `route`, `instance`, and `status` without a clear need.

### 11.3. Direct SLO-Based Alert

Example alert if the ratio of requests completing within 300 ms drops below 99% for at least 10 minutes:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutLatencySLODegraded
        expr: |
          (
            sum(rate(http_request_duration_seconds_bucket{
              job="checkout-api", le="0.3"
            }[5m]))
            /
            sum(rate(http_request_duration_seconds_count{
              job="checkout-api"
            }[5m]))
          ) < 0.99
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout requests ≤ 300ms ratio below 99%"
```

This rule only illustrates the mechanism. In production, SLO alerts often require multi-window burn rates, minimum traffic criteria, valid vs. invalid request separation, and error-budget alerting policies. A `for: 10m` clause does not replace long-term SLO evaluation windows.

## 12. Common Technical Pitfalls

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| System-wide p95 unusually low | Averaging summary p95s across replicas | Use histogram, sum distribution before calling `histogram_quantile` |
| `histogram_quantile` returns wrong or empty data | Dropped `le` label in classic histogram; wrong metric name | Preserve `le` in `sum`, query `_bucket` properly |
| p95 "stair-steps" or estimates poorly | Buckets too wide near p95 region | Tune buckets to distribution/SLO; consider native histograms |
| 300 ms SLO cannot be measured directly | Classic histogram lacks `0.3` bucket | Add bucket at threshold in instrumentation going forward |
| TSDB grows rapidly | Too many buckets × label combinations | Reduce high-cardinality labels, pick necessary buckets, measure series after change |
| App CPU rises when enabling summary quantiles | Client quantile algorithm/window too expensive | Inspect client config, consider histograms |
| p95 dashboard does not reflect last 5 minutes | Summary quantile uses a client window differing from Grafana range | Confirm summary window; use histograms for `rate`-selectable windows |
| `rate` of `_sum` behaves strangely | Metric can take negative values | Check monotonicity of `_sum`, avoid counter rate if inappropriate |
| Native histogram renders incompletely | Middleware/backend lacks support | Check client, scrape, PromQL, remote write, remote storage, and dashboard |

One more note: **p95 of a histogram aggregated across multiple time intervals cannot be computed by averaging per-minute p95s**. If you need p95 over a 1-hour window, compute it from buckets accumulated over that window, such as using `rate(...[1h])` or `increase(...[1h])` appropriately, and only then call `histogram_quantile()`.

## 13. Verification Lab: Observing Differences Between Histogram and Summary

Simulate a system with two instances:

- Instance A handles 1,000 requests in 5 minutes, mostly at 100–250 ms.
- Instance B handles 20 requests in 5 minutes, mostly at 800–1,500 ms.
- Both emit a latency histogram with matching buckets.
- For comparison, each instance also emits a client-side 5-minute summary p95.

**Step 1 — View per-instance p95 from classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Step 2 — View system-wide p95 from merged buckets:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Step 3 — View per-instance summary p95:**

```promql
http_request_duration_summary_seconds{quantile="0.95"}
```

In this lab example, `http_request_duration_summary_seconds` is a **separate hypothetical summary metric name** so it does not collide with the histogram metric name.

**Step 4 — Try an incorrect calculation to observe the discrepancy:**

```promql
# Merely the average of instance p95s, NOT system-wide p95
avg(http_request_duration_summary_seconds{quantile="0.95"})
```

Compare Step 2 and Step 4. Because instance B has low traffic yet very high p95, averaging the two instance p95s ignores actual traffic weights. The merged histogram result is a **system-wide p95 estimate** based on buckets; it still has error if buckets are sparse.

**Step 5 — Check ratio under 300 ms:**

```promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
```

Question to answer: why can this step be computed directly from a classic histogram, yet cannot be computed accurately from a summary having only p50 and p95?

### Self-Assessment Exercises

1. With 6 finite buckets in a classic histogram, roughly how many series does one label combination produce? Why must `+Inf`, `_sum`, and `_count` be included?
2. A summary is configured with p50 and p95. Can you request exact p99 from already stored data?
3. When a job has 20 replicas, why is `avg(metric{quantile="0.95"})` not the job-wide p95?
4. For an SLO of 99% of requests ≤ 200 ms, which bucket is most important if you want to measure compliance directly?
5. When migrating classic histograms to native histograms, which pipeline components must be verified?
6. When request rate suddenly drops to a few requests/minute, why can p99 become unstable even though the PromQL expression did not change?

**Suggested answers:** (1) `6 + 3 = 9` series; (2) no, because a summary does not keep enough distribution data to derive unexported quantiles; (3) instances have different observation counts and quantiles cannot be summed/averaged; (4) bucket `le="0.2"`; (5) client instrumentation, scrape, PromQL, rules, remote storage, dashboard; (6) tail quantiles are sensitive to small sample counts and outlier observations.

## 14. Summary of the Three Trade-Offs

- **Accuracy:** classic histograms have value-axis error bounded by bucket intervals; summary quantiles depend on client-computed rank error; native histograms have their own bucket mechanics and errors. Neither is inherently exact.
- **Cost:** classic histograms pay in float series scaling with buckets and labels; summaries can pay in client CPU/memory to compute quantiles; native histograms can reduce series counts while incurring histogram sample overhead and ecosystem compatibility requirements.
- **Aggregation:** histograms allow merging distributions across instances before computing quantiles; summary quantiles **cannot be merged into system-wide quantiles**, though `_sum` and `_count` still compute the mean.
- **SLOs and alerting:** when needing the ratio below a fixed threshold, a classic histogram with a bucket at that threshold fits very well; when needing flexibility and the ecosystem supports it, native histograms are worth considering.
- **Label design:** many buckets or many quantiles both multiply by label combinations. Avoid labels with IDs, dynamic paths, or timestamps; prefer normalized route labels and dimensions useful for operational investigation.

### References

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/).
- [Prometheus — PromQL functions, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/).
