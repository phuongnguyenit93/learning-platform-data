# Estimating latency quantiles with histogram_quantile() and bucket design

Average latency can hide a group of very slow requests. Percentiles such as p95 and p99 illuminate the tail, yet values calculated from histograms are **estimates based on collected buckets**, not a replay of every individual request's exact duration.

In the **Prometheus Integration** chapter of Spring Boot Actuator, this lesson explains how to go from Micrometer data to percentiles, how to aggregate across multiple instances, and how to choose bucket boundaries so results stay operationally useful.

The main formulas and queries below apply to **classic histograms**, which export `_bucket` series and the `le` label. Native histograms have a different storage model and some differing interpolation rules; do not apply every classic histogram detail mechanically to native histograms.

## 1. Percentiles must be anchored to an observation set

p95 describes where roughly 95% of observations fall below a value in a distribution. A bare figure "p95 = 280 ms" lacks context unless you know:

- Which operation was measured: the full HTTP request or just a database call?
- Which route, method, or outcome group?
- One instance or all replicas?
- A 5-minute window, 1-hour window, or another span?
- How many observations occurred?
- Which algorithm computed it, and at what bucket resolution?

Example of a verifiable statement:

> Over the last 5 minutes, estimated p95 of POST /orders processing time across all replicas is 262.5 ms, computed from a classic histogram.

A percentile is not a guaranteed probability for every user. With sparse samples or wide buckets, it can also swing sharply and carry large error margins.

## 2. Classic histogram data for a timer

Micrometer records durations using `Timer`, and the registry converts units for the backend. With Prometheus, timers usually export names with a `seconds` suffix, for example:

```text
http_server_requests_seconds_bucket{le="0.25",...} 940
http_server_requests_seconds_count{...} 1000
http_server_requests_seconds_sum{...} 184.2
```

Ellipses represent omitted labels, not syntax to paste into an endpoint. These lines illustrate data shape; do not rely on the `sum` in this snippet to infer all numbers in later sections.

Three data groups have distinct meanings:

| Data | Meaning |
|---|---|
| `_bucket{le="0.25"}` | Number of requests taking less than or equal to 0.25 seconds |
| `_count` | Total number of recorded requests |
| `_sum` | Total duration of those requests |

Buckets are **cumulative across boundaries**: an 80 ms request contributes to the 100 ms, 200 ms, 250 ms, and all higher buckets. Never sum all buckets together to calculate request count. The `+Inf` bucket contains every observation in the histogram.

Besides being cumulative across bounds, these counters are also cumulative over the process's lifetime. To query the distribution over the last 5 minutes, take the rate or increase over that window; reading raw lifetime values answers a different question. See [Prometheus histogram metric types](https://prometheus.io/docs/concepts/metric_types/).

## 3. Hand-calculating p95 step by step

Suppose after taking increases over a window, we have a distribution of 1,000 requests:

| Upper bound, seconds | Cumulative requests in window | Requests added in this interval |
|---|---:|---:|
| 0.10 | 100 | 100 |
| 0.20 | 800 | 700 |
| 0.25 | 940 | 140 |
| 0.30 | 980 | 40 |
| 0.50 | 995 | 15 |
| 1.00 | 999 | 4 |
| +Inf | 1,000 | 1 |

The last column is the difference between consecutive cumulative counts. Directly exported histograms store the cumulative column, not the last column.

### 3.1. Finding the target rank

For quantile φ and N observations:

```text
r = φ × N
```

For p95:

```text
r = 0.95 × 1,000 = 950
```

There are 940 requests at or below 250 ms and 980 requests at or below 300 ms. Rank 950 falls inside the bucket:

```text
(250 ms, 300 ms]
```

### 3.2. Interpolating inside the bucket

For classic histograms, Prometheus uses linear interpolation within a finite bucket, corresponding to assuming observations are distributed uniformly across the bucket.

Let:

- L be the bucket lower bound.
- U be the upper bound.
- C_prev be the cumulative count before the bucket.
- C_curr be the cumulative count at the upper bound.
- r be the target rank.

Formula for this case:

```text
Q(φ) ≈ L + (U - L) × (r - C_prev) / (C_curr - C_prev)
```

Substituting values:

```text
p95 ≈ 250 + (300 - 250) × (950 - 940) / (980 - 940)
    = 250 + 50 × 10 / 40
    = 262.5 ms
```

That is an interpolation result, not proof the application recorded a request of exactly 262.5 ms. The forty requests in this interval could cluster near 251 ms or near 299 ms; a histogram at this resolution does not retain internal detail.

Interpolation rules are described at [Prometheus: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

### 3.3. Computing p99 on the same data

```text
r = 0.99 × 1,000 = 990
```

Rank 990 sits in the 300–500 ms interval:

```text
p99 ≈ 300 + (500 - 300) × (990 - 980) / (995 - 980)
    = 300 + 200 × 10 / 15
    ≈ 433.3 ms
```

p99 has greater value uncertainty in this example because its enclosing bucket is 200 ms wide, whereas the bucket enclosing p95 is only 50 ms wide.

## 4. Querying p95 and p99 in Prometheus

Assume:

- The HTTP metric is `http_server_requests_seconds_bucket`.
- The job is `orders-service`.
- We are measuring POST /orders.
- Replicas share the same boundary set.
- The 5-minute window has enough scrape samples.

### p95 across all replicas for one route

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-service",
      uri="/orders",
      method="POST"
    }[5m])
  )
)
```

The result unit is seconds. If the dashboard displays ms, configure units or multiply by 1,000 consistently.

To view p99, change `0.95` to `0.99`. Once a histogram exists, the backend does not need the application to export an extra client-side percentile to run this query.

### p95 broken out by route and method

```promql
histogram_quantile(
  0.95,
  sum by (uri, method, le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-service"
    }[5m])
  )
)
```

The `uri` label is typically a route template like `/orders/{id}`. Check actual data before filtering on a raw URL containing an ID.

Do not accidentally mix operations with differing meanings. An application-wide percentile can let a high-traffic fast route hide a critical low-traffic slow route.

## 5. Three aggregation rules to preserve

### 5.1. Keep the `le` label

Classic histograms need the `le` label to identify each bucket's upper bound. Correct aggregation preserves `le` inside `sum by`.

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{job="orders-service"}[5m])
)
```

If `sum` drops `le`, buckets can no longer be distinguished to compute a quantile. Do not use that result as a percentile.

### 5.2. Compute `rate` first, then sum

Per-instance counters can reset when a process restarts. Running `rate` per series handles resets before combining data.

```text
rate of each bucket per series
    → sum matching buckets
    → compute histogram_quantile
```

Never sum raw counters first expecting the backend to still detect independent per-instance resets.

### 5.3. Never average percentiles

Never average per-instance p95 values and call it the service-wide p95. A percentile has already discarded information about the rest of the distribution.

For instance, if one instance handles 100,000 fast requests and another handles 100 slow requests, averaging their p95s weights both instances equally. Even a request-count-weighted average cannot reconstruct the original distribution.

Likewise, averaging p95 data points over time does not equal the p95 of all requests across that longer span. To obtain a 1-hour percentile, compute from the histogram over a 1-hour window or properly aggregated bucket data. See [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

## 6. Error from wide buckets vs. error from sparse data

Two sources of uncertainty must be separated:

| Source | Example | How to improve |
|---|---|---|
| Loss of detail inside a bucket | p99 falls in 300–1,000 ms | Add boundaries in the region needing resolution |
| Few observations in window | Viewing p99 with only 15 requests | Widen the window or interpret alongside traffic volume |
| Missing scrape samples | Newly started target or network packet loss | Check collection and choose a window with enough samples |
| Misplaced measurement boundary | Timer stops before async work completes | Fix instrumentation |
| Mixing unrelated request sets | Combining health checks with payments | Select a clear observation set |

Adding buckets cannot compensate for having only a handful of requests. Widening the query window also cannot recover detail lost inside an overly wide bucket.

With finite buckets, you know the quantile sits between the two enclosing bounds when data is valid. Do not assume error is always half the bucket width: there is no guarantee observations are truly uniformly distributed.

Client-side percentiles and histograms control accuracy differently. Do not compare a rank-precision setting against a millisecond bucket width as if they were the same kind of error.

## 7. Designing buckets from operational questions

### 7.1. Identify the decision region

Suppose requirements are:

- SLO: 99% of requests complete within 300 ms.
- Dashboard: p50, p95, and p99.
- Occasional slow outliers can reach several seconds.
- Technical timeout is 5 s.

An illustrative boundary set:

```text
50, 100, 150, 200, 250, 300, 400, 500, 750, 1000, 2000, 5000 ms
```

This is not a universal bucket set for every service. It concentrates boundaries around 200–500 ms while keeping coarse resolution across the multi-second tail.

### 7.2. Preserve exact SLO boundaries

If the commitment is 300 ms, include a 300 ms boundary to count requests meeting the threshold directly. Two bounds at 250 ms and 500 ms cannot tell you exactly how many requests fell under 300 ms.

SLO boundaries and percentiles are two ways to read a distribution:

- Percentiles ask "roughly what value sits at the 99th percentile?"
- Boundary ratios ask "what fraction of requests took at most 300 ms?"

For evaluating commitments, the ratio at an exact boundary is usually clearer than interpolating a percentile and comparing it to the threshold.

### 7.3. Choosing spacing patterns

| Boundary style | Fits when | Limitation |
|---|---|---|
| Linearly spaced | Similar resolution needed across a narrow range | Expensive if range spans widely |
| Exponentially scaled | Latency spans multiple orders of magnitude | May miss exact SLO boundaries |
| Hybrid | Broad coverage plus fine resolution near thresholds | Requires documenting and maintaining the boundary list |

Not every millisecond needs a bucket. Concentrate resolution where operational decisions must distinguish nearby values.

### 7.4. Cover enough of the tail

If all finite buckets end at 1 s, information on 2 s versus 20 s requests collapses into `+Inf`. Do not place bounds only around normal behavior and ignore incident diagnosis needs.

A histogram's maximum expected value is not a timeout. It does not cancel requests and does not stop longer observations from contributing to count, sum, and `+Inf`.

## 8. Applying in Spring Boot Actuator

The application needs Actuator, `micrometer-registry-prometheus`, and an exposed endpoint. Example config using Boot distribution properties:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": true
      slo:
        "http.server.requests": 200ms,250ms,300ms,400ms,500ms,1s,2s,5s
      minimum-expected-value:
        "http.server.requests": 1ms
      maximum-expected-value:
        "http.server.requests": 5s
```

The key is the raw Micrometer name `http.server.requests`. Do not use `http_server_requests_seconds` as the config key.

Micrometer exports a bucket set for percentile estimation and appends the `slo` bounds. Thus, the list above is not the entire exported bucket set. Expected range bounds help limit the auto-generated bucket set. See [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

Boot's per-meter properties are documented at [Spring Boot Metrics: Per-meter customizations](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html). Name-based configs match prefixes; verify scope before applying broadly.

### When you want only explicitly chosen boundaries

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": false
      slo:
        "http.server.requests": 50ms,100ms,150ms,200ms,250ms,300ms,400ms,500ms,750ms,1s,2s,5s
```

With the Prometheus registry's classic histograms, this uses the specified boundaries instead of enabling the full auto-generated bucket set. The `slo` field can list analysis bounds; it does not mean the organization commits to an individual SLO at every single boundary.

This involves a trade-off: fewer buckets cut cost, yet you must check which intervals your needed percentiles fall into.

You do not need to also enable `management.metrics.distribution.percentiles` to compute p95/p99 from histograms in Prometheus. Local percentiles cannot aggregate across replicas; some Prometheus client generations also disallow exporting both modes under one metric name.

## 9. SLO pass ratio at an exact boundary

With a target of 99% completing within 300 ms:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders-service",
    uri="/orders",
    method="POST",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="orders-service",
    uri="/orders",
    method="POST"
  }[5m])
)
```

Use the same request set in numerator and denominator. If the target evaluates latency alone, fast error responses also satisfy the timing check. If the target is "fast and successful," the numerator must add a success filter while the denominator keeps the defined eligible request set.

The section 3 data has `980/1,000 = 98%` within 300 ms. Thus, it failed the 99% target in that window even though p95 was around 262.5 ms.

A 5-minute window is not a 30-day SLO verdict. Choose evaluation windows per measurement contract and never take unweighted averages of ratios with differing request volumes.

## 10. Edge cases to understand

### 10.1. Quantile falling into `+Inf`

In section 3's table, only 999/1,000 requests are within 1 s. p99.95 corresponds to rank 999.5, falling inside the `+Inf` bucket.

For classic histograms, when a quantile falls in the top `+Inf` bucket, the function returns the upper bound of the highest finite bucket before it—here, 1 s. Never interpret that as "actual p99.95 is guaranteed at or below 1 s." That remaining request could take 2 s or 30 s; current bounds cannot tell.

This signals you need to extend finite bounds if that high quantile matters.

### 10.2. No observations

A histogram with zero observations in the window can yield `NaN`. Do not convert `NaN` into 0 latency and report the system as ultra-fast.

Percentile alerts should be interpreted alongside request counts or rates. Low-traffic routes may need longer windows and an explicit "no data" policy.

### 10.3. First bucket

For latency classic histograms with a positive first bound, the algorithm assumes a lower bound of 0 when interpolating. If the first bound is too high, even p50 can suffer poor resolution.

### 10.4. Invalid histograms

Cumulative counts must be non-decreasing as bounds rise, and the top bucket must be `+Inf`. Missing buckets, mixing incompatible configs, or inconsistent data can produce invalid results.

Prometheus handles minor floating-point discrepancies and can emit annotations when repairing monotonicity. When warnings appear, inspect input data rather than trusting the plotted line blindly. Boundary rules are documented in [histogram_quantile documentation](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile); bucket lookup logic can also be inspected in [Prometheus source code](https://github.com/prometheus/prometheus/blob/main/promql/quantile.go).

## 11. Longer windows are not always better

A 5-minute window and a 1-hour window answer two different questions:

- Five minutes highlights recent shifts, yet fluctuates when samples are scarce.
- One hour gathers more observations, yet can wash out a brief latency spike.

On a p95 time-series graph, each point usually evaluates a sliding window. Increasing dashboard display resolution does not narrow buckets or create extra observations.

Use identical windows and filters when comparing before/after deployments. A shift in route traffic mix or response status mix can shift p95 even if individual group latencies stayed unchanged.

If storing recording rules to serve multiple queries, preserve aggregated bucket data with the `le` label so other quantiles remain computable. Storing only p95 prevents re-aggregating or switching to p99 later.

## 12. Buckets and cardinality must be budgeted together

Classic histogram cost scales with bucket count and active tag combinations.

```text
Approximate series count =
    tag combinations × (exported buckets + auxiliary series)
```

Auxiliary series include count, sum, and depending on registry, max or other series. This formula estimates budget, not an exact count across every version.

Suppose you have 2,000 tag combinations. Growing from 15 to 60 buckets adds roughly:

```text
2,000 × (60 - 15) = 90,000 bucket series
```

That excludes other metrics. Adding `userId` or raw URLs can multiply combinations far faster than buckets.

Decisions belong together:

1. Select timers with clear operational value.
2. Use templated routes and finite tags.
3. Choose a range covering enough of the tail.
4. Add boundaries around decision regions.
5. Measure actual series counts after deployment.
6. Increase resolution only when a real question needs it.

Internal `Timer` memory also depends on registry and statistics config. Never infer cost solely from the number of lines rendered in Grafana. See [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 13. Changing buckets across multiple replicas

Never casually aggregate classic histograms while replicas export differing boundary sets. A boundary present on only a subset of replicas represents partial traffic, while another boundary represents full traffic.

When config changes are needed:

- Define the new boundary set and dependent queries.
- Apply uniformly per rollout plan.
- Watch the transition window where old and new configs coexist.
- Only interpret aggregated distributions once needed buckets have consistent sources.
- For major changes, consider a distinct metric identity or a controlled config-version label, aggregating each group separately during transition.

A version label is not a license to spawn unlimited series. Account for cost and retiring old data.

Never assume adding a bucket today backfills historical granularity. Observations recorded before the new config cannot be retroactively split from coarser old buckets.

## 14. Recognizing classic vs. native histograms

| Characteristic | Classic histogram | Native histogram |
|---|---|---|
| Bucket data in queries | Multiple float series with `le` | Structured histogram sample |
| Basic aggregation | Must preserve `le` | Does not use `le` the same way |
| Resolution control | Configured finite boundary set | Depends on schema and native config |
| Interpolation | Linear within finite buckets | Schema-dependent; may use exponential interpolation |

Native histogram support depends on instrumentation, registry, export format, and active Prometheus configuration. Seeing a newer server version alone does not prove an application exports native histograms.

This lesson intentionally explains classic histograms common in Actuator data. When migrating to native histograms, check actual scrape output and queries before keeping dashboards unchanged.

## 15. Hands-on verification workflow

1. **Verify meter and unit.** Locate the raw name in-app and exported name on `/actuator/prometheus`.
2. **Read actual bounds.** Confirm `le="0.3"`, `+Inf`, and bounds bracketing target quantiles exist.
3. **Generate controlled traffic.** Use a test timer to match counts; do not assume an HTTP request's sleep duration equals total HTTP latency.
4. **Check observation volume in window.** Verify count via `increase` or throughput via `rate`.
5. **Calculate manually.** Locate the bucket holding the rank and interpolate.
6. **Run aggregated query.** Keep `le`, apply `rate` before `sum`, and verify labels.
7. **Compare at least two bucket sets.** Hold inputs constant to observe the effect of bucket width.
8. **Measure cost.** Compare series counts and scrape durations.
9. **Test tail cases.** Add observations exceeding the highest finite bound.
10. **Tie to SLOs.** Compute the ratio at the exact boundary separately from percentile estimation.

In authenticated environments or dedicated management networks, use granted access paths. Do not expose sensitive config endpoints just to verify histograms.

## 16. Practice exercise

Using the 1,000-observation table from section 3:

1. Recalculate p95 and p99.
2. Keep the same counts but retain only bounds at 100 ms, 500 ms, 1 s, and `+Inf`. Estimate p95 and explain why it shifts even though underlying data did not change.
3. Prove via bucket ratio that the 99% under 300 ms target was missed.
4. Check what happens to p99.95 when the final request takes 2 s versus 30 s while existing bounds stay unchanged.
5. Propose three extra bounds if you need tail visibility across 1–5 s.
6. Estimate series growth when adding three bounds across 500 tag combinations.

Hint for question 2: the count at 500 ms remains 995; the bucket holding rank 950 now spans 100 to 500 ms. A different interpolated result does not prove the app got slower; it proves measurement resolution changed.

A trustworthy percentile requires the right observation set, right window, right aggregation, and sufficiently granular buckets. With Spring Boot Actuator and Prometheus, always read quantile results alongside traffic volume, SLO bounds, and collection limits.
