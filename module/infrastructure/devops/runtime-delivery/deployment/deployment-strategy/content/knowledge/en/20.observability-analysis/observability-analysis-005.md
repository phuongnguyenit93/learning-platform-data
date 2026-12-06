# Reading Latency Percentiles and Avoiding Relying Only on Averages

## 1. Why Are Averages Insufficient to Evaluate Latency?

Latency measures how long a user or system must wait for a request to complete. Dashboards often display average latency because it is intuitive, yet it can hide the experience of a very slow subset of requests.

For example, an API handles 1,000 requests:

- 990 requests complete in 100 ms.
- 10 requests complete in 5,000 ms.

The average latency is 149 ms. That number looks quite good, yet 1% of requests waited 5 seconds. If those are payment or order-creation requests, those users had a terrible experience.

Percentiles (quantiles) describe the position of an observation within a distribution:

- p50: 50% of requests have latency less than or equal to this value.
- p90: 90% of requests have latency less than or equal to this value.
- p95: 95% of requests have latency less than or equal to this value.
- p99: 99% of requests have latency less than or equal to this value.
- p99.9: 99.9% of requests have latency less than or equal to this value.

Reading both the center and the tail of the distribution catches situations where only a small fraction of requests turn slow. In operations, never rely on a single number; combine p50, p95/p99, error rates, timeouts, throughput, and resource metrics.

## 2. Understanding Mean, Median, and Percentile

### 2.1. Mean — Arithmetic Average

The mean is calculated as total latency divided by request count:

\[
Mean = \frac{\sum_{i=1}^{N} latency_i}{N}
\]

Mean helps track total time cost or compare trends when distributions are relatively stable. However, it is sensitive to outliers and does not tell you how many requests breach an experience threshold.

### 2.2. Median — p50

The median is the middle value when observations are sorted. Half of requests have latency at or below the median, and half are at or above it (for even counts, interpolation rules vary across tools).

Median reflects typical experience better than mean in the presence of large outliers, yet still fails to capture tail latency.

### 2.3. p95 and p99

- p95 shows the boundary of the slowest 5% of requests.
- p99 shows the boundary of the slowest 1% of requests.
- p99.9 shows the boundary of the slowest 0.1% of requests.

High percentiles are valuable for APIs with strict SLOs, but require sufficient samples. With 100 requests, p99 depends almost entirely on one tail observation and is very noisy. With 1,000 requests, 1% is roughly 10 requests; with 100,000 requests, 1% is roughly 1,000 requests.

### 2.4. Distribution Example

Suppose a window contains 10,000 requests:

| Request slice | Illustrative latency |
| --- | ---: |
| Fastest 50% | 80 ms or less |
| Fastest 90% | 140 ms or less |
| Fastest 95% | 210 ms or less |
| Fastest 99% | 900 ms or less |
| Slowest 0.1% | May exceed several seconds |

p50/p90/p95/p99 values are cumulative thresholds, not disjoint buckets. Having p99 = 900 ms does not mean all of the slowest 1% of requests took exactly 900 ms.

### 2.5. Reading Multiple Percentiles Together

| Pattern | Possible interpretation | Investigation direction |
| --- | --- | --- |
| p50 and p99 both rise | Entire system slowed down | CPU, DB, network, dependencies, and overall load |
| p50 stable, p99 spikes | Tail latency worsened | Queueing, locks, retries, GC, noisy neighbors, hotspots |
| p50 rises, p99 barely changes | Most requests slowed uniformly | Capacity or primary dependency |
| p99 spikes periodically | Specific request/tenant/region subset has issues | Slice by route, region, tenant tier, and payload |
| Mean rises while p50/p95 stay steady | A few extreme outliers pull the mean up | Timeouts, batches, retries, or ultra-long requests |

These are directional clues, not definitive diagnoses. Cross-check against throughput, errors, traces, and release changes.

## 3. Percentiles Are Distribution Thresholds, Not Uniform Speeds

Saying p95 = 300 ms means roughly 95% of observations did not exceed 300 ms in that sample and calculation method. The remaining 5% can be much slower. p95 does not guarantee every request finishes within 300 ms.

When reading a percentile, know:

- Which request population is counted: route, status, method, region, version, or whole service?
- Start and end boundaries: client end-to-end, gateway, application handler, or a single span?
- Are failed/timed-out requests recorded?
- What are the time window and sample size?
- Does the tool compute exact percentiles from raw samples or estimate from histograms?
- Is data affected by sampling, scrape gaps, or counter resets?

Two dashboards showing different p99 values may not contradict each other if one measures from the client and the other from the server, or if they use different windows and populations.

## 4. Histograms: Storing Distributions to Compute Percentiles

### 4.1. How Histograms Work

Histograms group latency observations into buckets. In cumulative histograms, each bucket counts observations less than or equal to that bucket's upper bound.

Example:

| Bucket (seconds) | Requests with latency ≤ bound |
| --- | ---: |
| 0.05 | 1,000 |
| 0.10 | 5,500 |
| 0.25 | 8,900 |
| 0.50 | 9,600 |
| 1.00 | 9,900 |
| +Inf | 10,000 |

Histograms approximate the distribution across intervals. For more accurate percentiles, buckets must be fine-grained around critical latency regions. Overly wide buckets make p95/p99 rough estimates; too many buckets inflate time series counts and storage costs.

### 4.2. Designing Buckets Around SLOs and Real Distributions

Do not rely solely on library defaults. If an API targets p95 under 300 ms, configure denser buckets between tens and hundreds of milliseconds, while keeping upper buckets for multi-second requests.

Bucket example:

~~~text
0.01, 0.025, 0.05, 0.075, 0.1,
0.15, 0.2, 0.25, 0.3, 0.4,
0.5, 0.75, 1, 2.5, 5, 10, +Inf
~~~

These boundaries are illustrative. Base them on SLOs, latency baselines, and request types. Use identical bucket boundaries across instances/versions whenever histograms must be aggregated.

### 4.3. Computing Percentiles from Histograms

With cumulative histograms, the tool locates the bucket containing the target percentile rank and interpolates within it. Because only counts per interval are stored, the result is an estimate rather than the exact latency of the request at that rank.

The `+Inf` bucket holds the total observation count. If this bucket is missing or metrics suffer gaps, calculations become unreliable.

### 4.4. Histogram vs. Summary

| Characteristic | Histogram | Summary |
| --- | --- | --- |
| Storage | Counts per bucket | Usually computes quantiles client/process-side |
| Aggregatable across instances | Yes, if buckets match | Pre-computed quantiles usually cannot be aggregated accurately |
| Accuracy | Depends on bucket boundaries/interpolation | Depends on algorithm and quantile window |
| Cost | Multiple series per bucket/label | Can have multiple quantile series |
| Best suited for | Service/cluster-wide percentile analysis | Local quantile inspection without aggregation |

With Prometheus, histograms are generally preferred when aggregating request latency across multiple Pods. Per-Pod Summary quantiles should not be averaged to represent service-wide p99.

## 5. Aggregating Percentiles Correctly Across Multiple Pods

### 5.1. Do Not Average Per-Pod p99

Suppose:

- Pod A handles 9,000 requests with p99 = 100 ms.
- Pod B handles 1,000 requests with p99 = 2,000 ms.

The average of the two p99 values is 1,050 ms, which is not the p99 of the combined 10,000 requests. Quantiles are non-linear; the average of quantiles does not equal the quantile of the pooled data.

Even when two Pods handle equal request counts, averaging individual p99s still does not produce the cluster-wide p99.

### 5.2. Aggregate Histograms First, Then Compute Quantiles

With compatible histogram buckets:

1. Compute the rate of each bucket counter.
2. Sum corresponding buckets across Pods.
3. Preserve the `le` label distinguishing bucket boundaries.
4. Compute the quantile on the aggregated histogram.

PromQL example with a classic histogram:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

This query estimates p99 by route across all instances sharing the remaining labels. To compare by version or region, preserve those labels in `sum by`:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route, version, region) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Do not keep `pod` in the aggregation if the goal is an aggregate percentile per version/region; keeping `pod` computes separate per-Pod quantiles.

### 5.3. Do Not Mix Incompatible Bucket Boundaries

If old and new versions emit histograms with different bucket boundaries, aggregating classic histograms can produce skewed or incomplete results. Keep bucket schemas consistent across comparison windows or convert data via methods supported by your metrics backend.

### 5.4. Aggregate by Traffic, Not Unweighted Group Averages

If route A gets 1 million requests and route B gets 100 requests, service-wide percentiles are dominated by route A. That accurately reflects overall request experience, yet can hide a very slow route B.

Maintain all of:

- Service-wide percentiles weighted by real traffic.
- Separate percentiles for critical routes/operations.
- Percentiles by region, version, or customer tier where justified.
- Request counts per group to gauge percentile reliability.

Never make rollout decisions from aggregate p99 alone.

## 6. Sample Size, Time Windows, and Reliability

### 6.1. Tail Percentiles Need Sufficient Samples

At p99, only roughly 1% of samples fall above the threshold. With 100 requests, only ~1 observation sits in the tail; with 1,000 requests, ~10; with 100,000 requests, ~1,000.

Consequently:

- 1-minute p99 under low traffic fluctuates wildly.
- p99.9 requires far larger sample sizes.
- A Canary receiving tiny traffic may lack enough samples to conclude.
- Low-traffic routes need longer observation windows or supplemental synthetic/load tests.

Never set promotion thresholds on percentiles without knowing the group's request count.

### 6.2. Choosing Appropriate Windows

| Window | Useful for | Limitations |
| --- | --- | --- |
| 1 minute | Spotting very rapid shifts | Few samples, noisy percentiles |
| 5 minutes | Dashboards and short-term response | Can miss infrequent issues |
| 15–30 minutes | Cohort comparisons and trends | Slower reaction time |
| 1–6 hours | Covering cyclical workloads | Can smooth out short incidents |
| 1 day or more | Daily/cyclical baselines | Unsuitable as sole signal for immediate rollback |

Combine windows: short ones to catch incidents quickly, long ones to confirm trends. When traffic varies by hour/day, compare periods with matching characteristics.

### 6.3. Do Not Compare Percentiles Across Differing Populations

For example, Canary receives only lightweight GET requests while Stable receives checkout, batch, and heavy queries. Lower Canary p99 does not prove new code is faster. Stratify by:

- Route and method.
- Request/payload type or operation class.
- Region/zone.
- Tenant tier or workload class.
- Client version and network path.
- Cache hit/miss or dependency path if measurable.

Compare identical request types under identical conditions as closely as possible.

### 6.4. Low-Sample Percentiles and Confidence

A percentile can shift significantly when adding or removing just a few requests. For low-traffic Canaries:

- Display request counts beside percentiles.
- Use windows long enough to gather required sample sizes.
- Enforce a minimum sample threshold before marking PASS.
- Pair histograms with error/timeout rates.
- If samples are insufficient, the state is HOLD, not PASS.

Do not report p99 to many decimal places as though it carries absolute precision.

## 7. Tail Latency and Common Causes

### 7.1. Why Are Only Some Requests Very Slow?

Tail latency arises from:

- Queueing when worker or connection pools saturate.
- Database locks, slow queries, or cache misses.
- Garbage collection pauses or CPU throttling.
- Inter-service retries and timeouts.
- Network retransmissions, DNS lookups, or TLS handshakes.
- Hot partitions/keys or tenants with bursty workloads.
- Request fan-out calling multiple dependencies.
- Background jobs competing with APIs for CPU, I/O, or connections.
- Cold starts, lazy initialization, or autoscaling delays.

### 7.2. Fan-Out Amplifies Tail Latency

A single request may call multiple dependencies in parallel. If the request completes only when all dependencies reply, total latency is governed by the slowest dependency.

~~~mermaid
flowchart TD
    U[API request] --> A[Service A]
    A --> B[Inventory]
    A --> C[Pricing]
    A --> D[Shipping]
    B --> E[Response aggregation]
    C --> E
    D --> E
    E --> R[Final response]
    D --> S[Slow dependency stretches entire request]
~~~

Even when each dependency has a low individual p99, the probability that at least one dependency is slow grows with fan-out width. Measure per-dependency spans, total timeout budgets, and fallback policies.

### 7.3. Coordinated Omission

Some load generators send the next request only after the previous one completes. When the system slows down, the generator throttles its own sending rate and fails to measure the queuing wait real clients suffer while requests keep arriving. Results make tail latency look better than reality.

This is coordinated omission. Use load generators with proper arrival-rate models, record both intended and actual send times, and check whether your tool corrects for coordinated omission.

### 7.4. Timeouts and Canceled Requests

If histograms only record successful requests, timed-out or canceled requests vanish from the distribution. p99 can then appear to improve right as users hit failures.

Record separately:

- Successful request latency.
- Error/timeout request counts.
- Time elapsed until timeout or cancellation where possible.
- Client-side end-to-end latency when measurable.

Do not omit failed requests from SLIs without clear justification. Timeouts usually represent latency exceeding budget and belong in reliability/SLO accounting.

## 8. Measuring Latency from the Right Start to End Point

### 8.1. Distinguishing Client, Gateway, and Server Latency

| Measurement type | Scope | May include |
| --- | --- | --- |
| Client end-to-end | Client send to response receipt | DNS, TLS, network, gateway, queues, app, dependencies, and response transfer |
| Gateway latency | Gateway receipt to response send | Routing, upstream connect, backend, and gateway processing |
| Server handler latency | App receipt to handler completion | Internal queue, logic, DB/dependencies per instrumentation |
| Dependency span | Single DB/API/cache call | Connect, wait, query, or remote service |

Do not compare client-side p99 of one release against server-side p99 of another. Label metric names and units explicitly.

### 8.2. Separating Queue Time from Processing Time

For background workers:

- Queue wait time: from enqueue to worker pickup.
- Processing time: from worker start to completion.
- End-to-end job age: from job creation to result readiness.

Worker processing p99 may stay flat while queue wait p99 spikes due to insufficient consumer capacity. Track all three.

### 8.3. Traces for Root Cause, Metrics for Trends

Histograms/metrics track distributions continuously at predictable cost. Distributed traces diagnose which span slowed down a specific request.

Random trace sampling can miss ultra-slow requests because they are rare. Tail-based sampling can prioritize keeping traces with high latency, errors, or specific conditions. Still, trace sampling does not replace full histograms for SLO calculation.

## 9. Prometheus and Grafana: Practical Percentile Queries

### 9.1. p50, p95, and p99 by Route

Example with classic histogram metric `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.50,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

The metric must actually be a histogram with a `le` label. Substitute metric/label names matching your instrumentation. `rate()` on bucket counters computes observation rates over the window; `histogram_quantile()` interpolates percentiles from the aggregated buckets.

### 9.2. Comparing Stable and Canary

~~~promql
histogram_quantile(
  0.99,
  sum by (le, version, route) (
    rate(http_request_duration_seconds_bucket[10m])
  )
)
~~~

Dashboards can plot `version=stable` and `version=canary` series side by side. Ensure both versions share identical bucket boundaries, route label semantics, and instrumentation.

### 9.3. Share of Requests Meeting an SLO Threshold

If a bucket exists at 0.3 seconds:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

This yields the fraction of observations not exceeding 300 ms in the window for the selected population. It is often the most direct way to track an "x% of requests under threshold" SLI, provided the histogram includes all eligible requests and buckets are configured accurately.

### 9.4. Request Count to Judge Reliability

~~~promql
sum by (route, version) (
  increase(http_request_duration_seconds_count[10m])
)
~~~

Display request counts alongside p99. If Canary receives only dozens of requests in the window, percentiles are likely too unstable for promotion decisions.

### 9.5. Error Rate and Timeouts

~~~promql
sum by (route, version) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (route, version) (
  rate(http_requests_total[5m])
)
~~~

Label/status names depend on actual metrics. Track timeouts, cancellations, and dependency errors separately where possible. Do not treat low latency as healthy if requests are failing fast.

## 10. Using Percentiles in SLIs/SLOs and Alerts

### 10.1. Threshold-Based Latency SLOs

Example objectives:

- 99% of order-read requests finish within 300 ms.
- 95% of order-creation requests finish within 500 ms.
- 99.9% of health-critical requests do not time out within a measurement period.

These are illustrative examples. Real SLOs must reflect user experience, baselines, dependencies, and business criticality.

A threshold-based SLI can be calculated as:

\[
SLI = \frac{\text{Requests with latency} \leq T}{\text{Total valid requests in population}}
\]

Threshold-based SLOs are often easier to explain and alert on than a single high percentile. You can display p95/p99 for analysis while measuring the fraction exceeding the threshold to compute error budgets.

### 10.2. Do Not Alert on Minor p99 Fluctuations Alone

High percentiles over short windows are noisy, especially on low-traffic routes. Alerts should combine:

- Sustained latency breach or rising burn rate.
- Sufficient request volume.
- Error/timeout rates.
- Business impact.
- Dependency saturation or queue age.

Use multi-window or burn-rate alerts for SLOs rather than a single p99 trigger. Alerts must tie to concrete actions.

### 10.3. Do Not Hide Timeouts

If timeouts are excluded from histograms, successful-request p99 can drop right as the system degrades. SLOs must count failed requests per agreed definitions; timeouts can be counted as bad events while tracking time-to-timeout in a dedicated metric.

## 11. Comparing Latency During New Version Rollouts

### 11.1. Comparing Identical Populations

When comparing Stable and Candidate:

1. Use the same route/method and request type.
2. Compare within the same region/zone or control for network differences.
3. Ensure identical bucket boundaries and instrumentation.
4. Check request counts per group.
5. Cross-check p50, p95, p99, errors/timeouts, and throughput.
6. Monitor CPU, memory, DB connections, queue lag, and dependency latency.

If Canary receives only small tenants or cache-hit requests, lower latency may come from traffic mix rather than faster code.

### 11.2. Illustrative Promotion Gate

| Metric | Stable | Canary | Illustrative criterion |
| --- | ---: | ---: | --- |
| Request count/10 min | 100,000 | 8,000 | Meets defined minimum sample |
| p50 | 75 ms | 78 ms | No significant regression |
| p95 | 180 ms | 195 ms | Within latency budget |
| p99 | 420 ms | 470 ms | Does not breach defined guardrail |
| 5xx rate | 0.10% | 0.12% | Within error budget |
| Timeout rate | 0.02% | 0.02% | No abnormal increase |

Numbers illustrate how to read the table, not default thresholds. Decisions must weigh sample confidence, SLOs, traffic mix, business KPIs, and regression severity.

### 11.3. When to HOLD or Rollback

- **PASS:** sufficient samples, comparable distribution, p95/p99 and errors/timeouts within guardrails.
- **HOLD:** low traffic, missing histogram buckets, inconsistent telemetry, or key workloads not covered.
- **ROLLBACK/STOP:** severe tail latency increase, rising timeouts/errors, dropping business KPIs, or overloaded dependencies.

Do not promote simply because mean is lower than Stable. Do not rollback on a single isolated p99 spike without checking samples/metrics; however, on severe failures or business impact, stop immediately per runbook.

## 12. Common Mistakes

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| Looking only at mean | Outliers/tails are hidden | Track p50/p95/p99 and threshold SLIs |
| Averaging per-Pod p99 | Quantiles are non-linear | Aggregate histograms then compute quantiles |
| Using p99.9 on a few hundred requests | Tail sample is tiny | Show sample count, widen window, or HOLD |
| Merging all routes | Slow low-traffic routes are masked | Dashboard by route/operation |
| Comparing Canary vs. Stable on different traffic mix | Unfair comparison | Stratify by route, tenant, region, and workload |
| Excluding timeouts/errors from histograms | Latency looks good as requests fail | Track timeouts/errors as bad events |
| Overly wide buckets | Inaccurate quantile interpolation | Design buckets around SLOs |
| Differing buckets across versions | Broken or incompatible aggregation | Keep bucket schemas consistent |
| Viewing only server latency | Misses DNS, TLS, network, and gateway | Add client-side end-to-end metrics |
| Using trace sampling to compute p99 | Rare slow traces may be dropped | Use histogram metrics; traces for investigation |
| Load tests with coordinated omission | Generator slows down when server lags | Use arrival-rate model and verify correction |
| Watching a single window | Misses spikes or long trends | Combine short and long windows |

## 13. Lab: Reading Percentiles During an `orders` v2 Rollout

**Context:** The `orders` API is running Stable v1. Candidate v2 is deployed via Canary. Dashboards show mean, p50, p95, p99, request count, and error rate. Learners must determine whether to expand traffic or hold/stop the rollout.

### Part A — Reading Distributions

1. Generate or collect at least 10,000 sample requests with a distribution containing a slow tail.
2. Calculate mean, median, p95, and p99.
3. Compare mean against p99 and explain the experience of the slowest 1%.
4. Break down data by route to locate endpoints with high tail latency.

**Outputs to record:** percentile table, sample count, and distribution notes.

### Part B — Histograms and Aggregation

1. Instrument histograms with buckets around the latency SLO.
2. Collect metrics from multiple Pods.
3. Write PromQL aggregating buckets before computing p95/p99.
4. Compare against averaging per-Pod p99 values.
5. Verify distortion when traffic across Pods is uneven.

**Outputs to record:** queries, dashboard, and explanation of why quantiles cannot be averaged.

### Part C — Investigating Tail Latency

1. Introduce a slow dependency on a subset of requests.
2. Compare p50/p95/p99 and errors/timeouts.
3. Use traces to pinpoint the slow span.
4. Simulate queueing or connection pool saturation.
5. Check whether load tests exhibit coordinated omission.

**Outputs to record:** percentile charts, sample traces, and root cause.

### Part D — Rollout Decision

1. Compare Stable and Canary across matching routes, regions, and workloads.
2. Check sample size and bucket compatibility.
3. Compare p50/p95/p99, errors/timeouts, throughput, and business KPIs.
4. Choose PASS/HOLD/ROLLBACK and justify with evidence.

**Completion criteria:** learners accurately interpret mean/median/percentiles; compute p95/p99 from aggregated histograms; recognize low samples and non-equivalent traffic mixes; detect tail latency; and make rollout decisions from multiple indicators rather than mean alone.

## 14. Percentile Reading and Latency Monitoring Checklist

### Measurement Definitions

- [ ] Clarified whether latency is measured at client, gateway, handler, or dependency.
- [ ] Defined route, method, region, version, and population.
- [ ] Failed, timed-out, and canceled requests are accounted for per defined SLIs.
- [ ] Units and time windows are explicit.

### Percentiles and Samples

- [ ] Dashboards include mean, p50, p95, and p99 as appropriate.
- [ ] p99.9 is used only with sufficient samples and clear justification.
- [ ] Request counts are displayed alongside percentiles.
- [ ] Minimum sample threshold is enforced before promotion.
- [ ] Short and long windows are combined to separate spikes from trends.

### Histograms and Aggregation

- [ ] Bucket boundaries concentrate around SLOs and tail ranges.
- [ ] Instances/versions share compatible bucket schemas.
- [ ] Buckets are summed across Pods before computing quantiles.
- [ ] Per-Pod percentiles are never averaged.
- [ ] Separate percentiles exist for key routes/regions/versions.

### Investigation and Rollout

- [ ] Paired with errors/timeouts, throughput, saturation, and business KPIs.
- [ ] Traces are available for slow-span analysis; trace sampling does not replace histograms.
- [ ] Load tests control for coordinated omission.
- [ ] Stable/Canary comparisons use matching traffic mixes.
- [ ] Missing samples/telemetry result in HOLD.
- [ ] PASS/ROLLBACK guardrails are defined prior to rollout.

**Key takeaway:** mean describes the average, while percentiles expose the bounds of most requests and reveal tail latency. For service-wide percentiles, aggregate compatible histograms across instances before computing quantiles; never average individual p99 values. Always display sample counts, measure timeouts/errors, segment by route/version/region, and compare identical traffic types before deciding to promote.
