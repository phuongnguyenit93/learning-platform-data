# Quantile Precision, Bucket Selection, and Tail Distribution Data

## 1. Why Can p95 or p99 Be Syntactically Valid Yet Operationally Misleading?

In the **Distribution Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, common operational questions are: under how many milliseconds do 95% of requests complete, are 99.9% of requests unusually slow, are GC pauses growing in the distribution tail, and is the latency SLO threshold actually being breached?

Prometheus helps observe these phenomena using **histograms**, **summaries**, PromQL, and Grafana. Yet a number like `p99=1.2s` on a dashboard does not necessarily mean "every request is under 1.2 seconds." A classic histogram whose highest finite bucket is `le="1.2"` followed by `le="+Inf"` **cannot tell** whether the slowest request actually took 3.2 seconds, 30 seconds, or longer.

Similarly, p95 might be estimated at 440 ms while most requests in the bucket containing p95 actually took 350 ms. **A quantile is an estimate derived from distribution data**, not an arbitrarily precise per-request measurement.

Three key decisions before trusting a quantile graph:

1. **How is the data instrumented?** Which bucket boundaries does the classic histogram use, what resolution does the native histogram have, or did a summary precompute quantiles?
2. **What question are you asking?** Percentiles like p95/p99 give a duration at a rank; an SLO like "what % of requests are ≤ 300 ms" is a ratio at a **fixed threshold**—two related yet distinct questions.
3. **Where do you need accuracy?** Around 200–500 ms near the SLO, or in the 2–10 second tail where 0.1% slow requests can cause severe impact even when median and p95 look healthy?

### Learning Objectives

After completing this lesson, you will be able to:

- Explain **quantile φ**, median, p95, p99, p99.9, and the role of sample size.
- Correctly read **cumulative classic buckets**: `_bucket{le="..."}`, `_sum`, `_count`, and `+Inf`.
- Apply `histogram_quantile` with `rate` and `sum by(le,...)` in the right order and units.
- Spot **intra-bucket interpolation error**, the `+Inf` bucket cap, and the difference between **value error** and **φ error**.
- Choose bucket boundaries around latency SLOs and the tail while balancing accuracy, cardinality, storage, and throughput.
- Compare classic/native histograms and summaries, querying **without** averaging p99s across replicas.
- Run a Docker Compose lab comparing coarse vs. fine bucket layouts over the same distribution, contrasting ground truth with PromQL.
- Design dashboards, alerting/recording rules, and runbooks checking bucket health, missing data, low traffic, and schema changes.

## 2. A Quantile Is a Position in a Distribution, Not a Percentage of Time

Given `N` latency observations, **p95 (φ = 0.95)** represents the value that roughly 95% of observations do not exceed. `p99` marks the boundary for 99% of observations; the remaining 1% forms the upper tail you may want to examine closely.

For example, with 100 requests sorted by ascending duration:

```text
Request 1 ............................ 95th ............ 100th
        |                               |                 |
       fast                        p95 region       extreme slow tail
```

| Metric | Question it answers | What it **does not** tell you |
| --- | --- | --- |
| Median/p50 | Where does the middle of the distribution sit? | The slowest 5% or 1% tail |
| p90 | Roughly 90% of observations are at or below what value? | How slow the remaining 10% are |
| p95 | 95% of observations lie below roughly which latency? | How slow the single slowest request was |
| p99 | Where does the slowest 1% start? | Absolute count of slow requests if traffic changes |
| p99.9 | Where does the slowest 0.1% start? | Exact maximum value and small-sample risk |
| Max | True largest observation (if tracked separately) | Frequency or proportion of slow requests |

**Do not confuse:** p95 equal to 300 ms **does not** mean "95% of total CPU time is 300 ms" or "5% of requests all took exactly 300 ms." Quantiles rank **individual observations**, not their summed durations.

### Tail Data Can Be Small in Proportion Yet Large in Volume

If a system serves 2,000 requests/second:

```text
Slowest 1%   = 20 requests/second
Slowest 0.1% = 2 requests/second

Over 1 hour:
1%   -> roughly 72,000 requests
0.1% -> roughly 7,200 requests
```

When traffic drops to 1 request/minute, 0.1% averages roughly 0.06 requests/hour under uniform modeling; a p99.9 over a short window then lacks statistical meaning. **Always interpret quantiles alongside traffic volume and window length.**

## 3. What Series Does a Classic Histogram Emit?

A Prometheus classic histogram with base name `http_request_duration_seconds` typically emits:

```text
# HELP http_request_duration_seconds Request latency in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 50
http_request_duration_seconds_bucket{route="/checkout",le="0.2"} 95
http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 175
http_request_duration_seconds_bucket{route="/checkout",le="0.45"} 191
http_request_duration_seconds_bucket{route="/checkout",le="1.2"} 198
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 200
http_request_duration_seconds_sum{route="/checkout"} 51.4
http_request_duration_seconds_count{route="/checkout"} 200
```

These numbers are **illustrative point-in-time values**, not output from a live Spring Boot instance. Three series types:

- `_bucket{le="b"}`: **cumulative Counter** of observations ≤ upper bound `b` (including observations in all lower buckets).
- `_sum`: sum of observed values, here in **seconds** for duration; for non-negative durations, it increases over time.
- `_count`: total observation count (Counter), which should match `_bucket{le="+Inf"}` when data is consistent.

**A bucket is not a disjoint bin.** From the example:

```text
le=0.10  ->  50 observations <=0.10s
le=0.20  ->  95 observations <=0.20s (includes the previous 50)
le=0.30  -> 175 observations <=0.30s
le=0.45  -> 191 observations <=0.45s
le=1.20  -> 198 observations <=1.20s
le=+Inf  -> 200 total observations
```

Observations **in the interval (0.30s, 0.45s]** = `191 − 175 = 16`. Observations **greater than 1.2s** = `200 − 198 = 2`.

### The `le` Label Is an Upper Bound, Not a Quantile

`le` stands for "less than or equal." `le="0.3"` is a **300 ms** threshold, not the "30th percentile." A series with `le="0.3"` might contain 20%, 80%, or 99% of requests depending on traffic.

### The `+Inf` Bound Is Mandatory for Classic Quantiles

The `le="+Inf"` bucket captures all observations, including values exceeding every finite bound. Without it, a classic histogram is incomplete for `histogram_quantile`; given a classic input missing the top `+Inf` bucket, the function can return `NaN`.

### Raw Cumulative Counters Differ from a Time-Window Distribution

Numbers in the table are cumulative totals since process/binder reset. To observe the **distribution over the last 5 minutes**, use `rate(_bucket[5m])` or `increase(_bucket[5m])` as appropriate—do **not** feed multi-day raw counters into `histogram_quantile` and call the result current p95.

## 4. Standard PromQL Workflow for Classic Histograms

### Single Instance, No Aggregation

```promql
histogram_quantile(
  0.95,
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

Each label group excluding `le` (such as `job, instance, route, method`) forms an independent histogram for computing p95.

### Multiple Instances: Rate First, Sum Second, Preserve `le`

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
```

Rules:

1. `rate(..._bucket[5m])`: converts cumulative bucket counters into **observation rates/second** over 5 minutes, handling per-series Counter resets.
2. `sum by(service,route,le)`: sums matching buckets across replicas into a pooled distribution per service + route.
3. `histogram_quantile(0.95,...)`: estimates the quantile from the aggregated bucket counters.

**Preserve `le` when aggregating classic buckets.** Writing `sum by(service,route)` discards the boundaries the function needs to identify buckets. Output may be empty or `NaN` because float samples lack a valid `le` label.

### p99 and p99.9 Share the Syntax Yet Differ in Reliability

```promql
histogram_quantile(
  0.99,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

```promql
histogram_quantile(
  0.999,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

These ask for **different quantiles on the same windowed distribution**, yet p99.9 easily lands in a sparsely populated tail or the `+Inf` bucket. Never assume raising `φ` from 0.99 to 0.999 increases measurement accuracy.

### Do Not Compute "Service-Wide p95" by Averaging Replica p95s

```promql
# WRONG if the goal is p95 across all requests for the service.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
    )
  )
)
```

Quantiles are **non-linear**. Two replicas serving 1 req/s and 1,000 req/s must not receive equal weight in the service-wide distribution. Always **merge bucket counters/rates first**, then compute the quantile.

## 5. How Are Quantiles Interpolated Inside a Bucket?

In a classic histogram, Prometheus knows only the **observation count at each upper bound**, not where exact durations fell between two bounds. When a quantile lands in a finite bucket, `histogram_quantile` assumes a **uniform distribution inside the interval** and linearly interpolates.

Suppose:

```text
Total observations N = 200
p95 -> rank 0.95 * N = 190

Previous bucket: le=0.30s, cumulative count=175
Bucket containing p95: le=0.45s, cumulative count=191
Observations in bucket (0.30,0.45] = 16
Position of p95 inside bucket = 190 - 175 = 15
```

Linear interpolation:

\[
\hat q_{0.95}=L+\frac{\varphi N-C_{\mathrm{prev}}}{C_{\mathrm{curr}}-C_{\mathrm{prev}}}(U-L)
\]

where `L=0.30`, `U=0.45`, `φ=0.95`, `N=200`, `C_prev=175`, `C_curr=191`.

\[
\hat q_{0.95}
=0.30+\frac{190-175}{191-175}(0.45-0.30)
=0.440625\ \mathrm{s}
\]

**The 440.625 ms result is an estimate**, not the exact duration of the 190th request. If all 16 requests in the bucket actually took **350 ms**, the true discrete p95 is near **350 ms**; the discrepancy in this example is roughly **90.625 ms**, even though the PromQL query is completely valid.

What a classic bucket guarantees: the quantile value lies within the range observed between the two bucket boundaries (assuming valid counters and data). Interpolation picks one point inside that span; it cannot recover lost information.

### Error-Range Diagram

```text
Latency (seconds)
0.10      0.20       0.30             0.45          1.20       +Inf
 |----------|----------|----------------|-------------|------------>
                        ^                ^
                  lower bound        upper bound
                        \_______ 16 events _______/
                                   p95 estimated ~=0.4406
                        real values inside bucket remain unknown
```

### Special Cases

- For classic histograms with **fewer than two buckets**, `histogram_quantile` can return `NaN`.
- If the histogram has zero observations in the input, the result is `NaN` rather than 0 latency.
- If the quantile falls in the **top `+Inf` bucket**, the function returns the **upper bound of the immediately preceding finite bucket**, not `+Inf`, and does not know the true max.
- If the lowest bucket has a positive upper bound, the assumed lower bound is **0** for interpolation in that bucket (per function semantics); this remains an interval assumption.
- A very wide bucket creates a large **value-uncertainty bound**. Boundaries should closely bracket regions near SLO decision thresholds.

## 6. Is Accuracy in Value Units or in Rank φ?

Distinguish two kinds of error:

| Error type | Question | Applies to |
| --- | --- | --- |
| **Value error** | By how many ms/seconds does the p95 estimate deviate from true p95? | Classic histograms with preselected buckets |
| **Rank error in φ** | Is the estimate near the 95th percentile, or could it lie anywhere in 94%–96%? | Some streaming summary algorithms configured with error tolerance on φ |

Classic histograms offer a useful guarantee: once you know the quantile lies in a finite bucket `(L,U]`, the bucket width `U−L` bounds the **uncertainty region in value units**. However, **you cannot claim the arithmetic error** of the estimate is below an arbitrary number inside that bucket; the distribution inside the bucket was not observed.

Summaries can compute quantiles at the exporter via streaming algorithms configured with a φ tolerance, e.g., **φ = 0.95 ± 0.01**. On a steep distribution tail, the range from the 94th to 96th percentile can span hundreds of milliseconds.

### Example: Two Different Datasets Producing Identical Classic Buckets

Suppose bucket `(0.30,0.45]` contains 16 samples:

- Group A: all 16 samples are **0.35 s**.
- Group B: all 16 samples are **0.44 s**.

Both groups have **identical cumulative counts at 0.30 s and 0.45 s**. `histogram_quantile` returns the **exact same estimate** from bucket counts even though true p95 differs by about 90 ms.

**No PromQL query can recover the exact distribution inside an already-aggregated classic bucket.** To narrow the uncertainty band, instrument finer buckets, choose a native histogram with suitable resolution, or add dedicated data sources like tracing/log sampling for tail events.

## 7. Choosing Buckets Around SLOs, Not Arbitrary Defaults

Suppose the checkout service SLO is: **95% of HTTP requests must complete in at most 300 ms**. Bucket boundaries should reflect:

1. **Normal fast zone:** enough detail to see median/p90.
2. **Zone around the 300 ms SLO:** include the **0.3s** boundary plus tight neighbors such as 0.25, 0.28, 0.3, 0.34, 0.36, 0.4 depending on latency profile.
3. **Moderate SLO-miss zone:** 0.45, 0.6, 1.2 s to capture the p99 tail.
4. **Slow failure/timeout zone:** 2.5, 5, 10 s if the app uses corresponding timeouts and you genuinely need to distinguish them.
5. **`+Inf` bucket**: always retained to capture total observations in classic histograms.

### Two Illustrative Schemes

| Goal | Bucket boundaries, in seconds |
| --- | --- |
| **Coarse**: fewer series | `0.1,0.2,0.3,0.45,1.2,+Inf` |
| **Fine**: finer resolution around 300–360 ms and tail | `0.1,0.2,0.28,0.3,0.34,0.36,0.45,0.7,1.2,2.5,5,+Inf` |

These are **examples for non-negative latency workloads with a 300ms SLO**, not a universal standard. An RPC expecting 20 ms p95 needs buckets near 0.02 s; a batch job running several minutes needs far larger bounds.

### An Exact Bucket at the SLO Answers One Question Precisely

With a bucket at **0.3 s**, the fraction of requests **≤ 300 ms** over 5 minutes can be computed directly:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

This is a ratio **at a real bucket boundary**, requiring no interpolation of the percentage below the bound. If no bucket exists at 0.3, never substitute 0.45 and label it "fraction ≤ 300 ms"—that measures ≤ 450 ms.

### When the SLO Changes

If policy shifts from 300 ms to 250 ms while the classic histogram lacks a 0.25 s bucket, you can compute an **estimate** via `histogram_fraction` on the classic histogram if your version supports it, yet accuracy still depends on bucket boundaries and interpolation. Changing a query cannot conjure data that was never instrumented.

## 8. The Distribution Tail and the `+Inf` Bucket: The Most Critical Limitation

A sparse classic histogram has:

```text
le=1.2     cumulative 198
le=+Inf    cumulative 200
```

Those last two observations might both be 3.2 s, or 30 s, or much larger. When a high quantile lands in `+Inf`, `histogram_quantile` returns the **preceding finite upper bound**—here **1.2 s**. That is neither the true max nor the true p99.9.

### Why Is p99.5 Underestimated in This Example?

With 200 total observations:

```text
p99   -> rank 198   -> at the le=1.2 boundary in this example
p99.5 -> rank 199   -> inside the +Inf bucket
p99.9 -> rank 199.8 -> also inside +Inf
```

With the coarse bucket layout, `histogram_quantile(0.995,...)` **returns 1.2 s** when rates match these proportions, even though the slowest 2 observations actually took 3.2 s. Without 2.5 or 5 s bounds, they cannot be distinguished.

### How Do Extra Tail Buckets Help?

If `le="2.5"` and `le="5"` are added:

```text
le=1.2  cumulative 198
le=2.5  cumulative 198
le=5    cumulative 200
le=+Inf cumulative 200
```

Now p99.5 lands in **(2.5,5] s** and interpolates inside that span, giving a much clearer signal of the slow tail. Still, we do not know whether the actual requests took 3.2 or 4.8 s. Distinguishing 3–4 s specifically requires tighter buckets or raw trace/event data.

### Do Not Ignore the Tail Just Because p95 and Median Look Good

A tiny fraction of 5–10 s requests may not budge p95 when the fast 95% dominates. Hence a latency dashboard may need:

- p50/p95 to track the bulk of requests.
- p99/p99.9 **when request volume suffices** and instrumentation provides adequate tail resolution.
- **Counts and rates** of requests exceeding fixed bounds like 1 s and 3 s.
- Timeout/error counts, dependency latency, queue depth, thread saturation, and traces/exemplars for root-cause investigation.

Computing quantiles is only one lens, not the sole way to evaluate tail latency.

## 9. Measuring the Tail Directly via Exceedance Ratio and Rate

When focusing on a specific bound—for instance, **how many requests took longer than 1.2 seconds**—subtract observations ≤ 1.2 seconds from total observations. If the classic histogram has a bucket at `1.2`:

```promql
# Requests/second with latency >1.2s, by service and route.
sum by (service, route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
-
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="1.2"
  }[5m])
)
```

The **unit** is requests/second. This gives the rate of the slow tail directly without needing an exact p99. For the **tail fraction**:

```promql
(
  sum by (service, route) (
    rate(http_request_duration_seconds_count{job="checkout"}[5m])
  )
  -
  sum by (service, route) (
    rate(http_request_duration_seconds_bucket{
      job="checkout",le="1.2"
    }[5m])
  )
)
/
sum by (service, route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
```

When observations share valid buckets and a positive denominator, this ratio represents the fraction **>1.2 s**. With 2 out of 200 observations >1.2 s, the fraction is **1%**. How slow each request in that 1% was could be huge; frequency statistics and severity statistics are **two different quantities**.

### Why Exceedance Ratio Is Sometimes More Reliable Than p99

With a bucket aligned right on an SLO latency threshold, you get a **directly observed classification ratio**. `histogram_quantile`, by contrast, interpolates to find a value at rank φ, and wider buckets make that value estimate fuzzier.

For an SLO "≥ 95% of requests ≤ 300ms," the natural test condition is:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
< 0.95
```

This expression is meaningful only with enough observations and when the SLO applies to the **exact request set** selected—whether successful requests only or all requests per policy. If error/timeout requests must be excluded, both numerator and denominator must apply identical filters and consistent instrumentation.

**Never use** `or vector(0)` to force an SLO ratio to 0 when metrics are absent. Missing data should trigger **telemetry unavailable** separately from actual SLO violations.

### Rate Counters Before Subtracting

Handle resets on each bucket Counter first:

```promql
rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
-
rate(http_request_duration_seconds_bucket{le="1.2"}[5m])
```

The expression above returns **nothing** if applied directly to two vectors having different `le` labels, because default vector matching requires identical label sets. **Strip `le` via aggregation on each side** as in the multi-series query above, or apply verified matching modifiers. Never blame "no tail" when the real cause is mismatched `le` labels.

## 10. With Few Observations, p99.9 Is Unstable Even with Very Dense Buckets

Fine buckets improve **resolution across value intervals**, yet they cannot manufacture more observations. If only 30 requests arrive in 5 minutes:

```text
N = 30
p99    -> rank 29.7
p99.9  -> rank 29.97
```

Both p99 and p99.9 are dominated by the single slowest request. Just one 10-second request or timeout makes results swing sharply across windows. Increasing bucket resolution does not solve **sample uncertainty**.

### Comparing Two Kinds of Uncertainty

| Source of uncertainty | Symptom | Remedy |
| --- | --- | --- |
| **Bucketing error** | Estimated p95 hugs upper bound even though true values sit near middle | Add buckets near region of interest or use suitable native resolution |
| **Low sample size** | p99 jumps around because window has only dozens of requests | Show count/rate; widen window if aligned with SLO |
| **Non-stationary workload** | Latency shifts mid-window across deploys/batches/traffic changes | Split windows/workload groups, annotate deploys; avoid blind mixing |
| **Selection bias** | Only successful requests instrumented, timeouts omitted | Audit coverage, status/route filters, tracing |
| **Scrape loss/staleness** | Some replicas DOWN/dropping metrics | Inspect `up`, target inventory, and metric presence |
| **Histogram layout mismatch** | Some replicas changed buckets during rollout | Compare `le` per replica; avoid heterogeneous merges |

### Counting Observations as Context for Quantiles

```promql
# Estimated request count over 5 minutes, by service and route.
sum by (service, route) (
  increase(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

`increase` can return **fractional values** due to extrapolation even when actual request counts are integers. Do not treat it as an exact per-event count; it serves to gauge **statistical confidence of quantiles over the window**. Exact business counts require transactional systems with appropriate counting guarantees.

### A "p99" Panel Needs at Least Three Items Side by Side

- **Estimated p99 latency** with units in milliseconds/seconds.
- **Request count** in the evaluation window, preventing misinterpretation from tiny sample sizes.
- **Slow request rate or threshold exceedance fraction** alongside timeout/error signals.

If 5 minutes have zero requests, `rate(_count[5m])` may be 0 and `histogram_quantile` returns `NaN` due to zero observation growth in the window; that does not mean p99 is "0 ms."

## 11. Bucket Size, Cardinality, and TSDB Cost

For a classic histogram, each label combination emits roughly:

\[
\text{series per combination} = \text{number of bucket boundaries (including +Inf)} + 2
\]

The `+2` accounts for `_sum` and `_count`. A metric with 12 boundaries including `+Inf` produces about **14 series** per label combination, before any auxiliary series added by frameworks/registries.

Example:

```text
30 application instances
× 8 route templates
× 4 HTTP methods
= 960 label combinations

Classic coarse: 6 buckets + sum + count = 8 series/combination
=> roughly 960 × 8 = 7,680 series

Classic fine: 12 buckets + sum + count = 14 series/combination
=> roughly 960 × 14 = 13,440 series
```

**This is strictly an illustrative calculation**, not live Prometheus telemetry. Real counts depend on additional labels like `status`, `region`, `namespace`, and which combinations actually occur. With 5 status values emitting across every combination, series count multiplies by 5.

### Why Adding Buckets Has Real Cost

1. **Exporter:** allocates bucket counters and updates them on each observation; CPU/memory cost varies by client library.
2. **Scrape:** exposition payload size grows; sample ingestion increases.
3. **TSDB:** more series identifiers, index entries, chunks, WAL, compaction, and retention overhead.
4. **Query:** `rate` + `sum by(le)` processes more series per route/instance.
5. **Remote write/long-term storage:** sample volume, bandwidth, and index/cardinality all increase.

### Controlling Costs in the Right Places

- **Prioritize boundaries near SLOs and essential tail ranges** instead of creating 100 uniform buckets from 0 to 100 seconds for a 300 ms SLO.
- Constrain dimensions: use **route templates** rather than raw URL paths with user/order IDs.
- Never put `request_id`, `session_id`, `trace_id`, or `user_id` into histogram labels.
- Avoid attaching dynamic version/build tags to all histogram series unless truly needed; track deploy metadata separately when possible.
- Keep one clean histogram metric per observation type; avoid emitting dual coarse/fine families **in production** just for two dashboard panels unless cost/benefit is verified.
- Consider native histograms once your client library, Prometheus, storage, and query stack support them.

**Never solve high cardinality by deleting `le="+Inf"` or dropping arbitrary buckets in `metric_relabel_configs`**: doing so breaks histogram semantics and invalidates quantile/SLO calculations under the intended schema.

## 12. Classic Histogram, Native Histogram, and Summary: Choosing the Right Model

| Criterion | Classic histogram | Native histogram | Summary |
| --- | --- | --- | --- |
| Exported data | `_bucket{le}`, `_sum`, `_count` | One composite histogram sample containing buckets/count/sum | Optional `{quantile="φ"}`, `_sum`, `_count` |
| Boundaries | Fixed at instrumentation | Typically dynamic exponential schema, or custom/native histograms with custom buckets (NHCB) | No buckets |
| Quantile precision | Bounded by **width of bucket** containing quantile | Depends on resolution/schema and interpolation | Depends on streaming algorithm, φ error/config |
| p95 query | `histogram_quantile(0.95, sum by(le,...)(rate(_bucket[5m])))` | `histogram_quantile(0.95, sum by(...)(rate(base_metric[5m])))` | Direct quantile series if exporter emits them |
| Replica aggregation | Yes, **if bucket layouts are compatible** | Yes, for compatible schemas; typically reconciles resolutions | **Cannot aggregate quantiles directly in a statistically valid way** |
| Threshold SLO | Exact boundary bucket → direct ratio | `histogram_fraction`; interpolates if threshold misses a boundary | No raw histogram; hard to change thresholds later |
| Cost | Each bucket is a float series | Fewer series, though composite sample cost scales with populated buckets/resolution | Streaming quantile computation at exporter |
| Layout changes | Disruptive / hard to compare across same metric | Supports reconciliation/downscaling per schema, with limits | Requires instrumentation change for new φ values |

**Do not conflate:** "native histogram" does not automatically mean absolute accuracy or always lower cost. Excessively high resolution, many populated buckets, or incompatible layouts still drive up CPU/memory/ingestion costs. When summing across replicas, native histograms may downsample to a **lower common resolution**, yielding less crisp results than individual histograms.

### Properly Formatted Native Histogram Query

When the exporter and Prometheus genuinely emit/ingest a **native histogram** named `http_request_duration_seconds`:

```promql
histogram_quantile(
  0.95,
  sum by (service, route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

Unlike classic histograms, **no `le` label is kept in `by`**, since buckets live **inside the native histogram sample**. `rate` on a native histogram computes rates of histogram components rather than of a separate `_bucket` series.

### Interval Fraction with a Native Histogram

```promql
histogram_fraction(
  -Inf,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

This **estimates** the fraction ≤ 0.3 seconds. If 0.3 misses a native histogram boundary, the function interpolates, retaining resolution-dependent error. Computing directly from a **classic bucket `le="0.3"`** avoids threshold interpolation if that bucket exists.

### Native Histogram Interpolation

For the **native exponential schema**, `histogram_quantile` uses **exponential interpolation** for non-zero buckets rather than classic linear assumptions. Inside the **zero bucket** and **native histograms with custom boundaries**, it uses linear interpolation. This is an important difference when comparing coarse classic estimates against native histograms on the same workload.

Prometheus versions and exporters vary in native histogram support. Never write native queries against a system emitting only `_bucket` and conclude "the app has no latency"; verify raw exposition and Prometheus metric types first.

## 13. Summary Quantiles: Local Accuracy Does Not Guarantee System-Wide Correctness

A client library may emit a **summary**:

```text
# TYPE rpc_duration_seconds summary
rpc_duration_seconds{instance="a",quantile="0.95"} 0.22
rpc_duration_seconds{instance="b",quantile="0.95"} 0.80
rpc_duration_seconds_sum{instance="a"} 1234.5
rpc_duration_seconds_count{instance="a"} 5000
```

`quantile` series (when configured) are computed **in the exporter**, usually over a sliding window using a streaming algorithm. `_sum` and `_count` are cumulative Counters usable for mean if durations are non-negative.

### Why Not Take `avg(p95_instance)`?

If instance A serves 9,000 req/s with p95=220ms and instance B serves 5 req/s with p95=800ms, averaging gives 510ms—ignoring request volume. Even a **throughput-weighted average** of p95s **fails** to yield the true pooled p95, because p95 depends on the entire observation distribution, not two summary points.

```promql
# WRONG for service-wide p95:
avg by (service) (
  rpc_duration_seconds{quantile="0.95"}
)
```

You cannot reconstruct global p95 from individual p95 values without full distribution data.

### When Summaries Still Make Sense

- When monitoring **a single instance or unaggregated entity** needing local quantiles over a preset window.
- When the streaming library provides controlled φ error fitting the workload.
- When classic histogram series cost is prohibitive and you **do not** need flexible φ or dynamic windows in PromQL.

In an autoscaling multi-replica service needing pooled p95 by service/route and adaptable SLOs, **histograms are usually preferable** to summary quantiles. Summary `_sum`/`_count` remain valid to aggregate for **mean** when metric semantics and windows match; mean **does not** replace p95/p99.

## 14. Verifying Histogram Data Before Trusting Quantiles

### Bucket Counts Must Be Non-Decreasing with `le`

Because classic buckets are cumulative, for the same metric labels and timestamp (or same rate interval):

\[
B(\text{le}=0.1)\le B(0.2)\le B(0.3)\le\ldots\le B(+Inf).
\]

If `_bucket{le="0.3"}` is lower than `_bucket{le="0.2"}` in the same label group and scope, something is broken: buggy exporter output, bad label joins, relabel/dropped buckets, lost scrape/remote-write components, or float issues after aggregation.

Prometheus `histogram_quantile` handles tiny float discrepancies and can force monotonicity if violations persist, emitting an annotation like **`input to histogram_quantile needed to be fixed for monotonicity`**. Treat this as an **investigation trigger**, not proof the underlying input was fixed cleanly.

### Check That `_count` Matches `+Inf`

```promql
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="+Inf"
  }[5m])
)
```

```promql
sum by (service, route) (
  rate(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

Both results should closely agree for identical sources and layouts. If they diverge materially, inspect **post-ingest labels** and the ingestion pipeline. Never "fix" mismatches by dropping `+Inf`.

### Verify Presence of Critical Bucket Boundaries

```promql
count by (service, route, le) (
  http_request_duration_seconds_bucket{job="checkout"}
)
```

This shows how many series exist per bucket label combination. However, bucket-count differences across replicas must be checked **per instance**, not only at service level, since some replicas may miss buckets or shift layouts:

```promql
count by (service, route, instance) (
  http_request_duration_seconds_bucket{job="checkout"}
)
```

This counts each instance's buckets; for a histogram with identical labels, it helps spot differing layout counts. **It does not prove boundaries match** if two layouts happen to have the same number of buckets. During rollouts, compare explicit `le` value lists.

### Rate Before Sum, Never Sum Before Rate

```promql
# CORRECT: handle resets per bucket series, then aggregate.
sum by (service, route, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

Never sum raw Counters across instances first and rate afterward using an invalid type/structure expression. Independent instance resets can cause strange drops in summed Counters; compute rates at series level.

## 15. Histograms and Label Design: Do Not Mix Incompatible Distributions

A histogram makes sense only when observations in the same group **represent the same kind of quantity**:

- `http_request_duration_seconds`: HTTP request duration in **seconds**.
- `db_query_duration_seconds`: DB query time in **seconds**—never merge into HTTP duration even though units match.
- `grpc_server_handling_seconds`: RPC duration, with its own semantics and statuses.
- `jvm_gc_pause_seconds`: GC pause in **seconds**—never add to request duration.

When aggregating `sum by(service,le)`, you may combine GET/POST, routes with different latency profiles, or successful/failed requests. That is fine if the question is "p95 across all HTTP requests for the service," yet wrong if the SLO covers only **successful checkout requests**.

### Choosing Labels for Distribution Queries

| Label | Keep when | Watch out for |
| --- | --- | --- |
| `service` | Service-level dashboards/alerts | Name collisions across clusters |
| `cluster`/`env` | Separating prod/staging/regions | Do not mix scopes with different SLOs |
| `route` | Endpoints have distinct SLOs | Use **route templates**, never raw paths |
| `method` | Distributions vary by HTTP method | Can leave few samples per group |
| `status`/`code` | Analyzing success/error/timeout | SLO numerator must align with denominator |
| `instance` | Diagnosing a single replica | Drop if computing **service-wide** p95 |
| `le` | Required for classic histogram quantiles after aggregation | Not a business grouping label |

**Finer slicing leaves fewer observations per group.** Splitting 30 instances × 8 routes × 4 methods can create buckets with only a handful of requests in 5 minutes, making per-slice p99 unstable. Choose granularity based on the question and traffic volume, not merely because dashboards support filter variables.

## 16. Lab: Same Distribution, Two Bucket-Boundary Choices

This lab uses a **Python exporter** and Prometheus orchestrated via **Docker Compose**. The exporter simulates:

- **Two logical replicas** labeled `replica="a"` and `replica="b"`. These are two observation groups inside **a single exporter**, not two real Pods/containers—kept deliberately simple so learners can test aggregation.
- Two histogram families with **different metric names** fed from the **exact same simulated observations**:
  - `lab_request_duration_seconds` with a **coarse** bucket layout.
  - `lab_request_duration_fine_seconds` with a **fine** bucket layout.
- Discrete durations `0.08, 0.18, 0.24, 0.29, 0.35, 0.90, 3.20` seconds. Because counts at each duration are known, we can compute true quantiles of the **simulated distribution** and compare against `histogram_quantile`.

This is an experiment on **bucketing error**, not a load benchmark. In production, do not emit duplicate coarse/fine histogram families over identical data without accounting for extra TSDB cost.

### 16.1. Simulated Per-Second Distribution

| Duration | Replica a | Replica b | Total requests/s |
| ---: | ---: | ---: | ---: |
| 0.08 s | 30 | 20 | 50 |
| 0.18 s | 20 | 25 | 45 |
| 0.24 s | 24 | 20 | 44 |
| 0.29 s | 16 | 20 | 36 |
| 0.35 s | 6 | 10 | 16 |
| 0.90 s | 3 | 4 | 7 |
| 3.20 s | 1 | 1 | 2 |
| **Total** | **100** | **100** | **200** |

From this:

```text
<= 0.1s  :  50/200 = 25%
<= 0.2s  :  95/200 = 47.5%
<= 0.3s  : 175/200 = 87.5%
<= 0.45s : 191/200 = 95.5%
<= 1.2s  : 198/200 = 99%
>  1.2s  :   2/200 = 1%
```

Rank 190 (p95 via nearest-rank over 200 observations) belongs to the **350 ms** group; rank 199 (p99.5) belongs to the **3.2 s** group.

**Note:** for discrete distributions, empirical quantile definitions across ranks can differ across libraries; nearest-rank is used here as an intuitive reference mark. Prometheus histogram quantiles use **bucket interpolation**, so outputs are not expected to equal nearest-rank exactly.

### 16.2. Directory Tree

On a Linux/macOS shell with Docker Compose:

```bash
mkdir -p prometheus-distribution-lab/config
mkdir -p prometheus-distribution-lab/exporter
cd prometheus-distribution-lab
```

After creating the files:

```text
prometheus-distribution-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

On Windows/PowerShell create the equivalent layout; shell commands below use POSIX syntax. Never run experiments with test endpoints or demo exporters on production networks.

### 16.3. Python Exporter: Cumulative Counters with Two Bucket Layouts

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import inf, isinf
from time import monotonic

STARTED = monotonic()

# (duration in seconds, observations per second)
OBSERVATIONS = {
    "a": [
        (0.08, 30), (0.18, 20), (0.24, 24),
        (0.29, 16), (0.35, 6), (0.90, 3), (3.20, 1),
    ],
    "b": [
        (0.08, 20), (0.18, 25), (0.24, 20),
        (0.29, 20), (0.35, 10), (0.90, 4), (3.20, 1),
    ],
}

COARSE = [0.1, 0.2, 0.3, 0.45, 1.2, inf]
FINE = [
    0.1, 0.2, 0.28, 0.3, 0.34, 0.36,
    0.45, 0.7, 1.2, 2.5, 5.0, inf,
]


def render_histogram(name, boundaries, elapsed):
    lines = [
        f"# HELP {name} Simulated checkout HTTP latency in seconds.",
        f"# TYPE {name} histogram",
    ]
    for replica, observations in OBSERVATIONS.items():
        labels = f'service="checkout",route="/checkout",replica="{replica}"'
        total_count = elapsed * sum(weight for _, weight in observations)
        total_sum = elapsed * sum(
            duration * weight for duration, weight in observations
        )

        for upper in boundaries:
            bucket_count = elapsed * sum(
                weight for duration, weight in observations
                if duration <= upper
            )
            le = "+Inf" if isinf(upper) else f"{upper:g}"
            lines.append(
                f'{name}_bucket{{{labels},le="{le}"}} {bucket_count}'
            )

        lines.append(f"{name}_sum{{{labels}}} {total_sum:.6f}")
        lines.append(f"{name}_count{{{labels}}} {total_count}")
    return lines


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        # Elapsed seconds; all counters keep increasing between scrapes,
        # unless the exporter process restarts.
        elapsed = max(0, int(monotonic() - STARTED))
        lines = []
        lines.extend(render_histogram(
            "lab_request_duration_seconds", COARSE, elapsed
        ))
        lines.extend(render_histogram(
            "lab_request_duration_fine_seconds", FINE, elapsed
        ))

        data = ("\n".join(lines) + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

The code uses only Python's standard library. `elapsed` makes counters advance over elapsed time, giving `rate` valid points once Prometheus scrapes at least two samples. If the exporter restarts, counters reset to zero; `rate` handles Counter resets, though the window right after restart may lack enough samples.

**Do not use this exporter as a production histogram**: it is a fixed-rate simulation, measures no real requests, and lacks health checks, TLS, authentication, or proper lifecycle management. Latency values are **data values**, not individual event timestamps in exposition.

### 16.4. Prometheus Scrape Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: dist-lab
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          env: lab
```

The `env` label is added at target level; `route`/`replica`/`service` come from the exporter. Lab queries filter `job="dist-lab"` to avoid mixing with Prometheus self-scrape metrics.

### 16.5. Docker Compose

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Image tags are **fixed illustrative tags for lab reproducibility**, not a claim about the latest release. Before production, verify registries, security, releases, and pin digests as needed. Prometheus binds to host loopback; the exporter listens only inside the Compose network without opening a public endpoint.

`depends_on` does not wait for exporter readiness; an initial scrape might show DOWN. Check via `up`, the Targets page, and container logs before jumping to fix `histogram_quantile`.

### 16.6. Starting and Verifying

From the lab directory:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Open `http://127.0.0.1:9090`, go to **Status → Targets**, and confirm `dist-lab` is UP. Run:

```promql
up{job="dist-lab"}
```

```promql
lab_request_duration_seconds_bucket{job="dist-lab",le="+Inf"}
```

```promql
lab_request_duration_fine_seconds_bucket{job="dist-lab",le="+Inf"}
```

Expect two series (`replica="a"` and `"b"`) per family, two `_count` series, and complete buckets. Raw `_bucket` values increase cumulatively; wait for at least two successful scrapes within `[2m]` before running rate queries.

## 17. Experiment 1: Computing p95 with Coarse Buckets

Before calling the quantile function, inspect the aggregated bucket rates themselves:

```promql
sum by (le) (
  rate(lab_request_duration_seconds_bucket{
    job="dist-lab",
    route="/checkout"
  }[2m])
)
```

Once the exporter runs steadily, buckets approximate:

| `le` | Bucket rate, observations/s |
| --- | ---: |
| 0.1 | 50 |
| 0.2 | 95 |
| 0.3 | 175 |
| 0.45 | 191 |
| 1.2 | 198 |
| +Inf | 200 |

Query p95 for **both simulated replicas combined**:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_request_duration_seconds_bucket{
      job="dist-lab",route="/checkout"
    }[2m])
  )
)
```

**Expected near 0.440625 seconds (440.625 ms)** per Section 5's interpolation formula. The known nearest-rank p95 from our observations is **0.35 seconds (350 ms)**. The ~**90.625 ms** gap illustrates how a single bucket `(0.3,0.45]` cannot reveal where observations sit inside it.

Reason for `rate` before `sum`: even though the two simulated replicas share identical rates here, real replicas can reset independently. `rate` handles per-series resets before merging.

### If You Want Per-Replica p95

```promql
histogram_quantile(
  0.95,
  sum by (replica, le) (
    rate(lab_request_duration_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

You get two per-replica estimates; **never average those two estimates to call it workload p95**. Workload-wide p95 must merge buckets by `le` first.

## 18. Experiment 2: Adding Buckets Near p95 Shrinks the Uncertainty Band

Run:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_request_duration_fine_seconds_bucket{
      job="dist-lab",route="/checkout"
    }[2m])
  )
)
```

With the fine layout:

```text
le=0.30 -> 175 observations/s
le=0.34 -> 175 observations/s
le=0.36 -> 191 observations/s

Rank p95 = 190, inside (0.34,0.36]
Estimate = 0.34 + (190 - 175)/(191 - 175) * 0.02
         = 0.35875 seconds
         = 358.75 ms
```

**Expected near 358.75 ms**, much closer to the simulated 350 ms than the coarse 440.625 ms. The interval width containing the quantile shrank from **150 ms** to **20 ms**.

The key takeaway is not that "the fine histogram knows exact p95." It still interpolates as though the 16 observations were spread uniformly across the bucket. Rather, the **range of possible true quantile values narrowed**, making decisions near the SLO much more reliable.

### Should You Place a Bucket Every 1 ms?

Not by default. Across hundreds of replicas, many routes, and status labels, hundreds of buckets trigger series explosion. Place **a few tight boundaries around SLOs** and consider native histograms if high resolution across wide ranges is genuinely needed.

## 19. Experiment 3: p99.5 and the Risk of Masking the Tail Inside `+Inf`

With the coarse histogram:

```promql
histogram_quantile(
  0.995,
  sum by (le) (
    rate(lab_request_duration_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

Total distribution has 200 observations/s; p99.5 rank = **199**, which lands inside `+Inf` on the coarse layout because the largest finite bucket `1.2` only holds 198 observations/s.

**Expected near 1.2 s**: the function returns the upper bound of the finite bucket preceding `+Inf`. Yet our simulated dataset knows the two slowest observations are **3.2 s**, so 1.2 s understates true tail latency.

With the fine histogram:

```promql
histogram_quantile(
  0.995,
  sum by (le) (
    rate(lab_request_duration_fine_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

On the fine layout:

```text
le=1.2 -> 198 observations/s
le=2.5 -> 198 observations/s
le=5   -> 200 observations/s
le=+Inf-> 200 observations/s

Rank p99.5 = 199 inside (2.5,5]
Estimate = 2.5 + (199 - 198)/(200 - 198) * (5 - 2.5)
         = 3.75 seconds
```

**Expected near 3.75 s**, still differing from the simulated 3.2 s because the tail bucket spans **2.5 s**. Still, at least the estimate and uncertainty interval show requests landing in **2.5–5 s** instead of hiding the tail at 1.2 s.

**This is a classic illustration** of why looking solely at p99/p99.5 on a classic histogram with too low a finite upper bound can blind on-call responders to an extremely slow latency tail.

## 20. Experiment 4: SLO Pass Rate and Tail Rate Without Quantiles

With classic histograms, a bucket at 300 ms directly returns the fraction of requests ≤300 ms.

```promql
sum by (service, route) (
  rate(lab_request_duration_seconds_bucket{
    job="dist-lab",le="0.3"
  }[2m])
)
/
sum by (service, route) (
  rate(lab_request_duration_seconds_count{
    job="dist-lab"
  }[2m])
)
```

**Expected near `175/200 = 0.875`, i.e., 87.5%**. If the SLO requires at least 95% of requests ≤300ms, the simulated workload **fails** under this definition. That conclusion does not depend on whether coarse p95 reports 440ms or fine p95 reports 359ms.

### Fraction of Requests Slower Than 1.2 Seconds

```promql
(
  sum by (service, route) (
    rate(lab_request_duration_seconds_count{
      job="dist-lab"
    }[2m])
  )
  -
  sum by (service, route) (
    rate(lab_request_duration_seconds_bucket{
      job="dist-lab",le="1.2"
    }[2m])
  )
)
/
sum by (service, route) (
  rate(lab_request_duration_seconds_count{job="dist-lab"}[2m])
)
```

**Expected near 0.01 (1%)**, since 2 out of 200 observations exceed 1.2 s. Use this expression to track the **tail fraction** in SLOs/alerts with explicit bounds alongside p99.5 when estimating **tail severity**.

### Number of Requests Exceeding 1.2 s Over 2 Minutes

```promql
sum by (service, route) (
  increase(lab_request_duration_seconds_count{job="dist-lab"}[2m])
)
-
sum by (service, route) (
  increase(lab_request_duration_seconds_bucket{
    job="dist-lab",le="1.2"
  }[2m])
)
```

With 2 simulated events/second exceeding 1.2 s, the estimate is roughly **240 requests in 2 minutes** once the system has run for the full window with no gaps. `increase` can extrapolate and yield non-exact integers; clearly label the result as an estimate.

## 21. Experiment 5: Observing Cost and Missing-Data States

### Comparing Coarse vs. Fine Classic Series Counts

```promql
count(lab_request_duration_seconds_bucket{job="dist-lab"})
```

```promql
count(lab_request_duration_fine_seconds_bucket{job="dist-lab"})
```

With two simulated replicas:

- Coarse: **6 buckets × 2 replicas = 12 bucket series**.
- Fine: **12 buckets × 2 replicas = 24 bucket series**.

Excluding `_sum` and `_count`: each family adds **2 × 2 = 4 series**, making coarse 16 total series and fine 28 total series, before internal exporter/Prometheus metrics.

### Verifying Histogram Health Without Guessing from p95

```promql
up{job="dist-lab"}
```

```promql
rate(lab_request_duration_seconds_count{job="dist-lab"}[2m])
```

```promql
count by (replica) (
  lab_request_duration_seconds_bucket{job="dist-lab"}
)
```

If `up=0` or a target is removed, `histogram_quantile` returns nothing once series go stale, though range queries may still evaluate historical samples depending on the window. Never turn No data into 0ms using `or vector(0)`. If `up=1` yet the histogram family disappears, inspect raw exporter output and metric relabeling.

### Tearing Down the Lab

```bash
docker compose down
```

The named volume `prometheus-data` usually persists after `docker compose down`. Avoid `--volumes` if you want to retain practice data; never delete production WAL/TSDB storage just to "fix" a skewed quantile.

## 22. Recording Rules and Alerting Rules: Preserving Meaningful Histogram Statistics

### 22.1. Recording Rules for Bucket Rates

A dashboard with multiple panels computing `sum(rate(..._bucket))` over thousands of series can impose heavy query load. For stable metrics and label sets, move aggregation into a recording rule.

Example `rules/distribution.rules.yml` in your **lab directory**:

```yaml
groups:
  - name: demo-distribution-recording
    interval: 30s
    rules:
      - record: service_route:lab_request_duration_seconds_bucket:rate2m
        expr: |
          sum by (service, route, le) (
            rate(lab_request_duration_seconds_bucket{
              job="dist-lab"
            }[2m])
          )

      - record: service_route:lab_request_duration_seconds_count:rate2m
        expr: |
          sum by (service, route) (
            rate(lab_request_duration_seconds_count{
              job="dist-lab"
            }[2m])
          )
```

Once the rules load and accumulate samples:

```promql
histogram_quantile(
  0.95,
  service_route:lab_request_duration_seconds_bucket:rate2m
)
```

The result is p95 computed from **stored bucket rates**. `le` remains intact, while `replica` was aggregated away since the question is p95 across the entire checkout route. If breakdown by `cluster` or `env` is needed, the recording rule must keep those labels upfront; once dropped by `sum by(...)`, downstream PromQL cannot recover them.

**Unit and window note:** `rate2m` has units of observations/second, not raw count; name recording rules to make the window explicit. Computing p95 from pre-aggregated rules as above **never exceeds** the bucket accuracy of the underlying inputs, even if dashboards render cleanly.

### 22.2. Alert for 95% ≤300 ms SLO with Sufficient Volume

Using the simulated data, write the alert directly on the **ratio at the SLO threshold** instead of predicting from p95:

```yaml
groups:
  - name: demo-distribution-slo
    interval: 30s
    rules:
      - alert: DemoCheckoutSloLatencyMiss
        expr: |
          (
            (
              sum by (service, route) (
                rate(lab_request_duration_seconds_bucket{
                  job="dist-lab",le="0.3"
                }[5m])
              )
              /
              sum by (service, route) (
                rate(lab_request_duration_seconds_count{
                  job="dist-lab"
                }[5m])
              )
            ) < 0.95
          )
          and on (service, route)
          (
            sum by (service, route) (
              increase(lab_request_duration_seconds_count{
                job="dist-lab"
              }[5m])
            ) > 200
          )
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Fraction of requests <=300ms dropped below 95% in lab"
          description: "Check bucket le=0.3, count, and request volume."
```

The **200 observations/5 minutes** guard and `for: 3m` are strictly **lab conditions**, not a statistical confidence guarantee or production SLO. Windows, volume thresholds, and hold durations must fit real traffic—especially if the SLO uses a 30-day error budget rather than isolated 5-minute windows.

The expression uses a **filtering** comparison `< 0.95` rather than `< bool 0.95`, because in Prometheus alerting rules any returned vector element—even with value 0—triggers an alert when evaluated directly.

### 22.3. Alert for Tail >1.2 Seconds

To monitor the fraction exceeding a tail bound:

```yaml
groups:
  - name: demo-distribution-tail
    interval: 30s
    rules:
      - alert: DemoCheckoutSlowTailFraction
        expr: |
          (
            (
              sum by (service, route) (
                rate(lab_request_duration_seconds_count{
                  job="dist-lab"
                }[5m])
              )
              -
              sum by (service, route) (
                rate(lab_request_duration_seconds_bucket{
                  job="dist-lab",le="1.2"
                }[5m])
              )
            )
            /
            sum by (service, route) (
              rate(lab_request_duration_seconds_count{
                job="dist-lab"
              }[5m])
            )
          ) > 0.005
        for: 3m
        labels:
          severity: info
        annotations:
          summary: "Fraction of requests >1.2s exceeded 0.5% in lab"
```

Because the lab emits 1% of requests >1.2 s, the rule fires once enough samples accumulate and `for` elapses. Still, **0.5% is illustrative only**; teams must pick thresholds based on SLO/timeout budgets, workload mix, and user impact.

### 22.4. Alerts for Missing Exporter or Missing Histogram Family

A missing p95 can stem from a **missing metric**, zero observations, missing buckets, or a vanished target. Separate those checks:

```yaml
groups:
  - name: demo-distribution-telemetry
    interval: 30s
    rules:
      - alert: DemoDistributionExporterDown
        expr: up{job="dist-lab"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Histogram exporter is being scraped but is DOWN"

      - alert: DemoHistogramMissingWhileUp
        expr: |
          (up{job="dist-lab"} == 1)
          unless on (job, instance)
          lab_request_duration_seconds_bucket{
            job="dist-lab",le="+Inf"
          }
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Exporter is UP but missing classic histogram +Inf bucket"
```

**Limitation of the second rule:** it only checks for **at least one `+Inf` bucket** per target; it does not verify that every `service/route/replica` has complete buckets or matching layouts. Adjust the contract if a job contains diverse target types or registers instruments lazily on first request. If a target disappears from discovery and has no `up` series, neither alert above detects the lost expected target; compare against an inventory.

### 22.5. Configuring `rule_files` and Validating Syntax

To run real rules in the **lab directory**, create a `rules` folder, save the groups above into valid YAML files, and add at the **top level** of `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

Then append to the **existing** `volumes` list under the `prometheus` service in `compose.yaml`:

```yaml
      - ./rules:/etc/prometheus/rules:ro
```

That second snippet is a service **fragment**; do not create a duplicate `volumes` key in the same service. Validate inside the container with matching mounts:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/distribution.rules.yml
```

To verify all created alert files, run `promtool check rules` against each relevant file. Adding a new volume mount requires recreating the Prometheus container in the lab; updating rule files on a live system requires an **authorized reload/restart**. Passing `promtool check rules` **does not** validate SLO thresholds, quantile math, or labels; test PromQL against real data and insufficient-sample edge cases.

## 23. Grafana: Showing Error Bounds and Tails Without False Precision

For a service with a 300ms HTTP SLO, a dashboard can include:

| Panel | PromQL / source | Unit and notes |
| --- | --- | --- |
| Requests/sec | `sum by(service,route)(rate(http_request_duration_seconds_count[5m]))` | requests/s; indicates volume |
| Requests in 5 min | `sum by(service,route)(increase(http_request_duration_seconds_count[5m]))` | estimated count, extrapolated |
| p50/p95/p99 | `histogram_quantile(φ,sum by(service,route,le)(rate(..._bucket[5m])))` | seconds/ms, **estimated from buckets** |
| Good-request ratio ≤300ms | `rate(_bucket{le="0.3"})/rate(_count)` after aggregating matching labels | fraction/%; direct threshold bucket |
| Tail rate >1.2s | `rate(_count) − rate(_bucket{le="1.2"})` after aggregation | requests/s |
| Tail fraction >1.2s | `(total_rate − bucket_rate)/total_rate` | fraction/% |
| Bucket rates | `sum by(le)(rate(..._bucket[5m]))` | cumulative observations/s |
| Scrape/telemetry | `up`, metric presence, and expected inventory | 0/1/No data are distinct states |

In the table above, expressions containing `...` or `_bucket` shorthand are **abbreviated** to show logic. When pasting into Prometheus, supply **full metric names, selectors, and complete label sets** as in the full examples earlier.

### Explicit Threshold Markers Beat a Standalone p99 Number

A panel can draw a **300ms SLO line** on p95 latency; yet when p95 hovers near the threshold across a wide bucket, responders also need the exact ≤300ms request fraction from the matching bucket. If p95 fluctuates slightly between 290ms and 310ms while instrumentation buckets near the SLO are coarse, paging solely on an interpolated estimate invites false alarms.

### Never Compute Replica p99s and `avg` Them in Grafana

Even though Grafana offers an average transform, averaging replica p99s never produces the statistical quantile across service requests. Use PromQL **sum bucket rates first, then `histogram_quantile`**, or aggregate native histograms properly. If a dashboard only has summary quantiles, label the panel "Average of per-instance p99s" and note explicitly that it is **not service-wide p99**.

### Exemplars and Traces When Tails Are Hard to Explain

Histogram counters can attach **exemplars** pointing to trace IDs of selected observations, enabling Grafana drill-downs to tracing backends when OpenMetrics/exemplars are supported. This locates causes of slow requests without adding `trace_id` as a Prometheus **label** on every histogram series.

Still, exemplar sampling has limits: a high quantile does not guarantee the slowest request's trace was sampled and stored. You need a tail-based tracing/sampling policy or supplementary logs when hunting rare outliers.

### Native Histograms and "Min/Max" Impressions

Native histograms can estimate extremes via `histogram_quantile(0, ...)`/`histogram_quantile(1, ...)`, yet those remain **bucket-derived estimates**, never exact per-observation min/max values. When you need the true slowest request correlated with user/error details, rely on event/tracing data governed by sensitive-data policies.

## 24. Rollout Analysis: Changing Bucket Boundaries Can Shift Quantiles Abruptly

Suppose the checkout service runs 20 replicas updated in a rolling deploy:

```text
10 replicas version A:
  le = 0.1,0.2,0.3,0.45,1.2,+Inf

10 replicas version B:
  le = 0.1,0.2,0.28,0.3,0.34,0.36,0.45,0.7,1.2,2.5,5,+Inf
```

If you run:

```promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

buckets unique to version B—such as `le="0.36"`—**exclude version A data**. `histogram_quantile` treats the result as one combined histogram, yet the bucket layout is **inconsistent**: some cumulative counts span all 20 replicas while others cover only 10.

This is not merely a precision quirk; it creates **invalid aggregated histogram inputs**. During a rolling upgrade especially, observing a shift in service p95 does not prove real latency changed. Check:

1. Did actual throughput, errors, or deploy markers change?
2. Are all replicas emitting identical `le` boundaries yet?
3. Did `histogram_quantile` emit a monotonicity-fix info annotation?
4. Do recording rules target a stable shared schema?
5. Can you temporarily split queries by `version` while tracking rollout convergence?

### Safer Workflow for Changing Bucket Layouts

- Test new bucket layouts in canary/staging and compare against tracing or synthetic ground truth.
- Estimate cardinality and query cost before rolling out across all services.
- Use a **new metric name** when both layouts must coexist for comparison, or execute a planned migration that avoids aggregating incompatible bounds.
- If keeping the same metric name, manage the mixed rolling-rollout window and track series continuity.
- After migration, update recording rules, dashboards, and alerts synchronously, confirming SLO buckets remain present.

For standard native histograms, downscaling to a common resolution makes merging safer, yet changing schemas/resolutions still affects precision, storage, and reset/histogram compatibility. Never assume arbitrary NHCB custom layouts merge as seamlessly as standard exponential schemas.

## 25. Runbook: When p95/p99 Looks Weird or Suspiciously "Pretty"

| Symptom | Likely cause | Priority check |
| --- | --- | --- |
| p99.9 stays pinned at highest finite bucket | Quantile consistently lands in `+Inf` | Check `+Inf` rate minus preceding bucket; add tail buckets |
| p95 jumps right after version upgrade | Bucket layout or labels changed | Compare `le` by instance/version and deployment timeline |
| Coarse p95 hugs upper bound | Wide-bucket interpolation | Compare distribution; add SLO-adjacent buckets or native resolution |
| p95 equals `NaN` | Zero observations, missing buckets, `+Inf`, invalid data | Inspect `_count`, `le`, and rates |
| `histogram_quantile` returns empty vector | Missing series, dropped `le`, bad selector, stale target | Raw `_bucket`, `up`, aggregation |
| Service p95 lower than nearly all instance p95s? | Possible distribution skew or bad aggregation | Verify bucket aggregation; never average per-instance p95s |
| Histogram quantile emits monotonicity info annotation | Non-monotonic bucket rates | Raw cumulative rates, layout, remote-write, exporter |
| SLO ≤300ms query returns no data | Missing `le="0.3"` or mismatched label matching | List actual `le` values; verify cardinality |
| SLO query shows 100% yet p99 is huge | 99% under threshold, 1% tail is very slow | Track tail rate, timeouts, trace examples |
| p99 swings wildly across adjacent windows | Few observations or shifting workload | `increase(_count[W])`, workload split, step/window |
| Heavy histogram failures after adding buckets | Series explosion, exporter/query overhead | `scrape_samples_post_metric_relabeling`, TSDB series, budget |
| `_count` disagrees with `+Inf` | Dropped bucket, relabel drop, bad schema/labels | Compare scope and rates; inspect exporter exposition |
| p95 rises while throughput stays flat | Tail shift, dependency latency, or GC pauses | Check request count, backend metrics, tracing |
| `up=1` yet histogram is absent | Meter uninitialized, metric relabeled out, wrong endpoint | Raw exporter output, readiness/instrumentation |
| Native histogram query empty while classic buckets exist | Exporter not emitting native samples | Check exposition format and ingestion settings |
| Summary p99 averaged across instances | Percentiles cannot be averaged | Switch to aggregated histogram buckets or native histograms |
| Alert stops firing after exporter dies | Empty input vector; comparisons yield no series | Separate alerts for scrape, metric presence, target inventory |
| Grafana displays p99=0 when No data | Zero fallback or panel transform | Remove semantically wrong `or vector(0)`; check raw series |
| p95 labeled "ms" yet query returns seconds | Wrong panel unit | Metric is `_seconds`; set unit to seconds or multiply by 1000 |

### Step-by-Step Runbook

**Step 1 — Verify semantics:** is this HTTP latency, DB latency, GC pause, or a summary quantile? Are true units seconds, milliseconds, or bytes?

**Step 2 — Check targets:** `up`, scrape duration, `scrape_samples_post_metric_relabeling`, failed scrapes, pod rollouts, and expected inventory.

**Step 3 — Check sample count:** do `rate(_count[W])`/`increase(_count[W])` provide enough volume for the target percentile? If 0, quantiles can be NaN/no-data.

**Step 4 — List buckets:** `count by(instance,le)(..._bucket)` and raw values; confirm `+Inf`, monotonicity, and presence of SLO thresholds.

**Step 5 — Separate replicas:** query per-instance p95, then service-wide p95 via **sum bucket rates first**. Watch for mixed bucket layouts during rollouts.

**Step 6 — Identify the containing bucket:** inspect `sum by(le)(rate(_bucket[W]))` to locate the two bounds surrounding rank φN. If overly wide or `+Inf`, do not treat the estimate as exact latency.

**Step 7 — Inspect tail thresholds:** rate/count/fraction exceeding the SLO, exceeding 1 s, exceeding timeouts; cross-check errors, queue depth, dependency metrics, traces, and exemplars.

**Step 8 — Audit labels:** does `route` use templates? Are methods/statuses/classes conflated? Was part of traffic dropped by metric relabeling?

**Step 9 — Assess cost:** bucket count, label cardinality, query latency, recording rule load, remote write, and TSDB head series.

**Step 10 — Finalize remediation:** adjust instrumentation/bucket layout or SLO queries, canary-test, verify dashboards/rules, and add regression checks for tail, no-data, and schema changes.

## 26. Hands-On Exercises and Answers

### Exercise 1 — Is p95 the Slowest Request Time?

A service has a p95 latency of 300 ms. Can you say every request was faster than 300 ms?

**Answer:** No. Roughly 95% of observations lie below the estimated threshold; the remaining 5% can be much slower. With histograms, p95 is also affected by bucket interpolation.

### Exercise 2 — Cumulative Buckets

Given `le="0.2"` has 95 observations and `le="0.3"` has 175 observations. How many observations lie in `(0.2,0.3]`?

**Answer:** `175−95=80`. Classic bucket counts are **cumulative**; do not add 95 and 175.

### Exercise 3 — The `+Inf` Bucket

Why does a classic histogram need `le="+Inf"`?

**Answer:** It captures all observations and defines the total event count. Without `+Inf`, `histogram_quantile` lacks a complete histogram and may return `NaN`.

### Exercise 4 — Coarse p95

With 200 total observations, previous bucket `le=0.3, C=175`, current bucket `le=0.45, C=191`. Compute interpolated p95.

**Answer:** `0.3+(190−175)/(191−175)*(0.45−0.3)=0.440625s` (440.625 ms). This is an estimate, not the 190th request's exact duration.

### Exercise 5 — Fine p95

If `le=0.34, C=175` and `le=0.36, C=191`, what is estimated p95?

**Answer:** `0.34+(15/16)*0.02=0.35875s` (358.75 ms). The bucket containing p95 is 20 ms wide instead of 150 ms; the true simulated value is 350 ms.

### Exercise 6 — Coarse p99.5 Trapped in Tail

With `le=1.2` counting 198/200 and `le=+Inf` counting 200/200, does classic p99.5 return the true max duration?

**Answer:** No. Rank 199 lands in `+Inf`, so `histogram_quantile` returns the preceding finite upper bound, ~1.2 s. In the lab, true tail observations actually took 3.2 s.

### Exercise 7 — Fine p99.5

The fine histogram has `le=2.5` counting 198 and `le=5` counting 200. What is interpolated p99.5?

**Answer:** `2.5+(199−198)/(200−198)*(5−2.5)=3.75s`. It still differs from the true 3.2 s, yet places the tail inside `(2.5,5]`.

### Exercise 8 — SLO at 300ms

In the lab, 175/200 requests fall in `le="0.3"`. The SLO requires at least 95% ≤300ms. Is it met?

**Answer:** No, the ratio is **87.5%**. This is a direct ratio at the exact boundary; no p95 interpolation is needed to determine SLO compliance.

### Exercise 9 — Tail Fraction

Out of 200 observations, 198 are ≤1.2 s. What fraction is >1.2 s?

**Answer:** `(200−198)/200=1%`. The fraction does not reveal how many seconds those two tail requests actually took.

### Exercise 10 — Dropping `le`

Someone writes:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Why is this wrong?

**Answer:** `sum by(service)` drops the `le` label. For classic histograms you must keep `le` in the aggregation, e.g., `sum by(service,le)(rate(..._bucket[5m]))`.

### Exercise 11 — Rate Before Sum

Two replicas restart at different times. Should you `sum` bucket Counters before taking `rate`?

**Answer:** No. `rate` must run on each Counter series first to detect independent resets, followed by `sum by(le,...)`.

### Exercise 12 — Averaging Replica p99s

Replica A has p99=200ms at 9,000 req/s; replica B has p99=1s at 10 req/s. Is `avg(p99_A,p99_B)` the service's pooled p99?

**Answer:** No. Quantiles cannot be added or averaged to derive a combined quantile. Merge buckets or native histograms first, then compute p99.

### Exercise 13 — Low-Sample Window

In 5 minutes there are only 30 requests, and one took 20 seconds. Can p99.9 be considered stable?

**Answer:** No. A couple of observations dominate the tail. Show request count, widen the window appropriately, inspect raw tail events, and avoid treating it as a stable long-term statistic.

### Exercise 14 — Native Histogram

For a native histogram `http_request_duration_seconds`, do you use `sum by(le)`?

**Answer:** No. Use `histogram_quantile(0.95,sum by(service)(rate(http_request_duration_seconds[5m])))` when the source genuinely emits native histograms and the backend supports them; `le` applies only to classic float bucket series.

### Exercise 15 — Cardinality

There are 30 instances, 8 routes, and 4 methods; each combination emits 12 buckets including `+Inf`. What is the total series count for one classic histogram if all combinations appear?

**Answer:** `30×8×4=960` combinations; each combination emits `12 buckets+_sum+_count=14` series; total roughly **13,440 series**.

### Exercise 16 — Changing Bucket Layout During Rollout

Half the replicas expose `le=0.36` while the other half do not. Is it safe to run `sum by(le)` across all replicas as one histogram?

**Answer:** No. `le=0.36` receives data from only half the replicas while shared bounds cover all replicas. Coordinate synchronized migrations or split schemas/metric names intentionally.

### Exercise 17 — Summary Quantiles

Should you average `rpc_duration_seconds{quantile="0.99"}` across instances to report service-wide p99?

**Answer:** No. Summary quantiles are computed locally and cannot be aggregated that way. Summary `_sum/_count` can compute the mean, yet mean is not p99.

### Exercise 18 — Bucket Monotonicity

For the same histogram labels, `le=0.3` has rate=100 while `le=0.45` has rate=90. Is that valid?

**Answer:** No. Valid cumulative bucket counts/rates must be **non-decreasing** with `le`. Check exporter, relabeling, remote write, aggregation, and whether Prometheus emitted a monotonicity-fix annotation.

### Exercise 19 — Native SLO Fraction

Why might `histogram_fraction(-Inf,0.3,native_histogram)` need interpolation while classic `_bucket{le="0.3"}/_count` does not?

**Answer:** Native exponential buckets may lack a boundary right at 0.3s. A classic bucket at 0.3s directly counts ≤300ms; both still depend on ingestion quality and scope.

### Exercise 20 — Dashboard Design

Propose at least five panels for a checkout service with a 95% ≤300ms SLO and occasional 10s timeouts.

**Suggested answer:** (1) Request count/rate; (2) good-request fraction at `le=0.3`; (3) p50/p95/p99 explicitly labeled as estimates; (4) tail fraction/rate >1.2s or 5s if buckets exist; (5) timeout/error rate; (6) scrape/metric presence; (7) traces/exemplars for troubleshooting. Never graph only p95 and claim the tail is fully monitored.

## 27. Checklist, References, and Conclusion

### Pre-Production Checklist for Histogram Quantiles

- [ ] Metric measures the right quantity—e.g., request latency in **seconds**, not confused with milliseconds or CPU seconds.
- [ ] Distinguish **classic histogram**, **native histogram**, and **summary** before choosing PromQL expressions.
- [ ] Classic histogram includes complete `_bucket`, `_sum`, `_count`, and `le="+Inf"` bucket.
- [ ] Understand `_bucket{le="x"}` is a **cumulative Counter**, not requests solely in the nearest bin.
- [ ] `rate` runs **before** `sum` across replica Counters to handle resets.
- [ ] For classic histograms, `histogram_quantile` receives bucket rates with `le` preserved in `sum by(...,le)`.
- [ ] For native histograms, query the base histogram sample directly without `le` in aggregation.
- [ ] Never take `avg` of per-instance p95/p99s or summary quantiles and label it service-wide p95/p99.
- [ ] Verify SLO label scopes: `service`, `cluster`, `env`, `route`, `method`, and status filters match scope.
- [ ] Do not mix successful and failed requests in the same quantile unless the SLO contract specifies doing so.
- [ ] Bucket boundaries cluster tightly around **critical SLO thresholds** and tail/timeout regions needing investigation.
- [ ] For a ≤300ms SLO, include classic bucket `le="0.3"` if exact compliance counting at that bound is required.
- [ ] Recognize that classic histogram p95/p99 values are **interpolated** between two boundaries.
- [ ] Never treat p99 or p99.9 landing in `+Inf` as the true maximum; add tail bounds/tracing when needed.
- [ ] Understand the difference between classic bucket **value error** and summary algorithm **φ error**.
- [ ] Check **observation counts** and ensure sufficient traffic before trusting p99.9 over short windows.
- [ ] Track both **request rate/count** and **slow request fraction/rate** alongside quantiles.
- [ ] Never replace No data with 0ms when metrics are missing or a histogram has zero observations.
- [ ] Dashboards clearly distinguish **current** data, historical data, and `up` target status.
- [ ] Cumulative bucket rates are non-decreasing as `le` rises; `_count` aligns with `+Inf`.
- [ ] Watch for `input to histogram_quantile needed to be fixed for monotonicity` annotations if emitted.
- [ ] Verify bucket layout consistency **across replicas**, especially during rolling upgrades.
- [ ] Never alter bucket boundaries within the same histogram family without a migration plan and regression checks.
- [ ] Cost of **bucket count × label combinations × replicas** fits cardinality, TSDB, scrape, and remote-write budgets.
- [ ] Route labels use **route templates**, keeping IDs, raw URL paths, `trace_id`, or `user_id` out of histogram labels.
- [ ] For native histograms, verify exporter/library/server/storage support, resolution, bucket limits, and reconciliation behavior.
- [ ] For summary quantiles, verify algorithm, φ error, sliding window, and aggregation requirements before adopting.
- [ ] Recording rules use stable names, units, and label sets; keep `le` on classic bucket-rate rules.
- [ ] SLO alerts evaluate ratio **at the exact threshold** and enforce policy-aligned sample count/volume guards.
- [ ] Maintain independent alerts for scrape DOWN, missing metrics while UP, and expected targets dropped from discovery.
- [ ] Lab-tested scenarios: **p95 in wide bucket**, **p95 in narrow bucket**, **p99.5 in +Inf**, **missing bucket**, **low traffic**, and **layout mismatch**.
- [ ] Runbooks and trace/exemplar links are ready when users hit rare slow requests despite green quantile charts.

### Official Technical References

- **Prometheus — Histograms and summaries:** https://prometheus.io/docs/practices/histograms/
- **Prometheus — Query functions (`histogram_quantile`, `histogram_fraction`):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric types:** https://prometheus.io/docs/concepts/metric_types/
- **Prometheus — Native histogram specification:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus — Querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/

Syntax and native histogram capabilities vary across Prometheus, Micrometer/Spring Boot, client libraries, and remote storage systems. Verify your **running version** against official documentation and inspect raw exposition before adopting expressions documented only in `latest`.

**Conclusion:** Quantile accuracy cannot exceed the quality and resolution of the underlying distribution data. Classic histograms record only **cumulative counts per bucket**, so `histogram_quantile` must **interpolate** when a percentile falls between two bounds; wider buckets leave true values more uncertain. When a quantile lands in `+Inf`, results can conceal significant slow tails. Placing buckets around SLOs and meaningful tail bounds, running **rate before sum**, merging histograms at the proper scope before computing p95/p99, displaying **sample counts**, and computing **direct threshold exceedance ratios** deliver far more trustworthy operational signals than a lone percentile gauge. Distinguishing raw events, estimates, and missing telemetry is essential so recording/alerting rules and Grafana support SLOs, performance, TSDB health, and cardinality limits effectively.
