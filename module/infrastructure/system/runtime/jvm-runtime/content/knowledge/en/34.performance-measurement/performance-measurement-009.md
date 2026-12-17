# Reading Dispersion, Percentiles, and Inference Limits of Averages

A benchmark cannot be adequately interpreted from a single average number. Two JVM versions may have nearly identical mean latency while one has a much longer tail; one instance may be very fast while another is consistently slow; or the mean may improve solely because the share of easy requests increased. To understand real performance, you must look at the entire distribution, dispersion, percentiles, and how data was sampled and aggregated.

This lesson explains mean, median, percentiles, tails, and histograms; shows how to compute and read percentiles; highlights limits of sample size, correlated data, and aggregation; and provides a workflow for reporting JVM benchmarks. Examples use latency for illustration, though the principles apply equally to throughput, allocation, GC pauses, startup time, and other runtime metrics.

## 1. Why a single average is not enough

Suppose two service versions each process 10,000 requests. Both have a mean latency of 40 ms. In version A, most requests cluster around 35–45 ms. In version B, many requests finish in 10 ms, while a small group takes several seconds. Means can look identical even though user experience and SLO violation risk differ drastically.

The mean answers "what is total latency divided by request count?". It does not answer:

- How long does a typical request take?
- How long do the slowest 1%, 5%, or 10% of requests take?
- Is there a cluster of very slow requests?
- Are results stable across runs, instances, and time windows?
- Is an observed difference larger than measurement noise and uncertainty?

To answer these questions, report at least mean, median, appropriate percentiles, sample count, and a distribution representation such as a histogram. For service benchmarks, also include throughput, error/timeout/drop rates, and workload segments.

## 2. Latency data distributions

### 2.1 Each request is an observation

A latency dataset can be represented as follows, in milliseconds:

```text
12, 14, 15, 15, 16, 17, 18, 19, 20, 21, 22, 24, 27, 31, 45, 80, 310
```

Values are sorted in ascending order. Most requests finish in a few dozen milliseconds, yet one request takes 310 ms. Looking only at the mean pulls the average up due to that slow request; looking only at the median ignores it almost entirely.

Distributions can be right-skewed: many small observations and a few large ones. Latency commonly takes this shape because queueing, GC pauses, retries, network jitter, and rare events create a long tail.

### 2.2 Histograms

A histogram partitions the value range into buckets and counts observations in each bucket. Example:

| Latency bucket | Request count |
|---|---:|
| 0–10 ms | 120 |
| 10–20 ms | 4,500 |
| 20–30 ms | 3,100 |
| 30–50 ms | 1,700 |
| 50–100 ms | 450 |
| 100–250 ms | 110 |
| 250–500 ms | 18 |
| Over 500 ms | 2 |

Histograms reveal shape, skew, and tail much more clearly than a mean. However, accuracy depends on bucket boundaries. Overly wide buckets lose detail; overly narrow buckets create many empty buckets and raise storage/merge costs.

For latency spanning microseconds to seconds, logarithmic buckets or histograms with relative precision are usually needed. When reporting, document histogram type, bucket boundaries, and how overflow buckets are handled.

### 2.3 Unimodal and multimodal distributions

A distribution may contain multiple subpopulations:

- Cache hits and cache misses.
- Small requests and large-payload requests.
- Read endpoints and write endpoints.
- Intra-region requests and cross-network requests.
- Requests on healthy instances and throttled instances.
- Warm post-JIT requests and cold startup requests.

If a histogram shows two peaks, the mean may lie in a region very few requests actually experience. Do not rush to dismiss this as noise; the workload may be mixing two distinct populations. Segment by route, payload size, region, cache status, or instance to locate the cause.

## 3. Mean, median, and mode

### 3.1 Mean (arithmetic average)

Given `n` observations `x1, x2, ..., xn`, the arithmetic mean is:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

For example, with latencies `10, 10, 10, 10, 110` ms:

\[
\bar{x}=\frac{10+10+10+10+110}{5}=30\text{ ms}
\]

The mean is 30 ms, even though four of five requests took only 10 ms. The 110 ms value has strong pull because the mean sums every value.

The mean is useful when computing total cost per operation or summing latency/time budgets across a population. It is also important when comparing total resource usage, provided it is read alongside the distribution.

### 3.2 Median

The median is the middle value after sorting. With an odd sample count, it is the middle element; with an even sample count, it is typically the average of the two middle elements (depending on convention/tool).

For `10, 10, 10, 10, 110`, the median is 10 ms. The median describes the center of the distribution and is less sensitive to a few outliers than the mean.

The median does not describe the tail. Two systems with the same 10 ms median can have p99 values of 30 ms and 2,000 ms respectively. Reporting only the median hides slow requests that can severely affect users.

### 3.3 Mode

The mode is the most frequent value or value region. For continuous data, the mode is usually estimated from a histogram/density rather than exact value counts. The mode helps spot common regions or multiple clusters, though it depends on bucketization and does not replace percentiles.

### 3.4 Quick comparison

| Statistic | Question answered | Strengths | Limitations |
|---|---|---|---|
| Mean | What is total value divided by sample count? | Reflects average cost and supports weighted aggregation. | Sensitive to outliers; does not reveal tail. |
| Median / p50 | Where is the middle of the population? | Intuitive; more robust against a few outliers. | Does not describe tail severity. |
| Mode | Which region occurs most frequently? | Can hint at typical behavior clusters. | Depends on histogram/density; can be multimodal. |
| p90/p95/p99 | What threshold do most observations stay below? | Captures tail aligned with operational targets. | Needs many samples; sensitive to population and sampling. |
| Min/max | What are the smallest/largest observed values? | Surfaces extremes in the sample. | Very sensitive to sample size and single events. |

## 4. Percentiles and quantiles

### 4.1 Definition

The `p`-th percentile is the threshold at or below which roughly `p%` of observations fall, according to the quantile convention used. Examples:

- p50 is the median.
- p90 is the threshold at or below which roughly 90% of requests complete.
- p95 is the threshold at or below which roughly 95% of requests complete.
- p99 is the threshold at or below which roughly 99% of requests complete; roughly 1% lie above.
- p99.9 probes deeper into the tail.

Percentiles do not say every request completes within the threshold. `p99 = 200 ms` means roughly 99% of observations lie at or below 200 ms per the reported population/method; roughly 1% can be slower.

### 4.2 Quantiles generalize percentiles

A quantile `q` lies between 0 and 1. Percentile `p` corresponds to `q = p / 100`. For example, p95 corresponds to quantile 0.95.

For a continuous distribution with cumulative distribution function (CDF) `F(x)`, the `q`-quantile is typically defined as:

\[
Q(q)=\inf\{x:F(x)\ge q\}
\]

In empirical data, quantiles are estimated from order statistics after sorting samples. Several interpolation conventions exist; two tools can return slightly different p99 values on the same small sample if they use different quantile algorithms.

### 4.3 Nearest-rank example

A simple calculation method is nearest-rank:

1. Sort `n` values in ascending order.
2. Compute rank `r = ceil(q × n)`.
3. Take the value at position `r`, 1-indexed.

With 10 sorted latencies:

```text
10, 11, 12, 13, 14, 15, 16, 18, 30, 100
```

Under nearest-rank:

- p50: rank \(\lceil0.50\times10\rceil=5\), value 14 ms.
- p90: rank \(\lceil0.90\times10\rceil=9\), value 30 ms.
- p99: rank \(\lceil0.99\times10\rceil=10\), value 100 ms.

Another tool might interpolate between elements, yielding a p50 of 14.5 ms instead of 14 ms. When comparing benchmarks, use the same tool/quantile convention or state the method explicitly.

### 4.4 p99 does not mean "slowest request"

p99 is a quantile, not the maximum. With 100,000 requests, p99 sits near position 99,000 in the sorted sequence; roughly 1,000 requests lie above it. The maximum is the largest observation and fluctuates far more.

Do not substitute max for p99. Max can jump sharply as sample size increases even when the underlying distribution is unchanged, because more samples give more chances to observe an extreme value.

### 4.5 Choosing percentiles by question

| Metric | Typically used to understand |
|---|---|
| p50 | Median experience / typical middle-position request. |
| p90 | Noticeably slower fraction still covering a broad population slice. |
| p95 | Practical tail for many internal dashboards/SLOs. |
| p99 | Tail of slow requests, often important for services with sufficient volume. |
| p99.9 | Very deep tail; requires high sample volume and careful collection. |

No single percentile fits every service. Choose based on SLOs, volume, user impact, and ability to collect enough samples. A p99.9 computed from a few hundred requests is unreliable because the tail is represented by too few observations.

## 5. Dispersion: how much does the data vary?

### 5.1 Range

Range is maximum minus minimum:

\[
R=x_{max}-x_{min}
\]

It is easy to understand, yet sensitive to two extreme observations and sample size. Range helps show the observed span, not as a standalone stability measure.

### 5.2 Variance and standard deviation

Variance measures squared deviation from the mean. For an entire population:

\[
\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

For a sample estimating population variance, unbiased sample variance typically uses denominator `n - 1`:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Standard deviation is the square root of variance. It shares the same units as the data and shows spread around the mean. Because deviations are squared, outliers have strong influence.

Latency is typically right-skewed and not necessarily normally distributed. Do not interpret "mean ± 1 standard deviation" as an interval containing a fixed percentage of requests without verifying distributional assumptions.

### 5.3 Interquartile range (IQR)

IQR is the span between p75 and p25:

\[
IQR=Q_{0.75}-Q_{0.25}
\]

IQR describes the spread of the middle 50% of observations and is less sensitive to outliers than range/standard deviation. It does not describe the upper tail, so pair it with p95/p99 when analyzing latency.

### 5.4 Coefficient of variation

Coefficient of variation (CV) is standard deviation divided by mean:

\[
CV=\frac{s}{\bar{x}}
\]

CV is dimensionless and occasionally helpful for comparing relative spread across metrics with different scales. It is unsuitable when the mean is near zero, data has negative values, or distributions have complex structure. For positive yet heavily skewed latency, CV is only supplementary description.

### 5.5 Reading violin/box plots

Box plots typically show median, quartiles, and whiskers by a convention; outliers may be plotted separately. Violin plots display density estimates. These plots help compare multiple groups, provided you read the legend: whiskers are not necessarily min/max, and density depends on bandwidth/scale.

For latency tails, logarithmic histograms or percentile plots often convey information box plots miss.

## 6. Tail latency and operational impact

### 6.1 Why the tail matters

A slow request can hold a connection, thread, buffer, or downstream resource longer. When multiple slow requests overlap, queues build and subsequent requests slow down too. Thus, tail latency can trigger cascading effects even when the median barely moves.

Example: p50 stays at 20 ms while p99 climbs from 150 ms to 1,500 ms. Users hit timeouts, retries, and erratic behavior. If retries add extra load, the tail can self-amplify.

### 6.2 A percentile is not a specific user's latency

Aggregate p99 spans the population. It does not guarantee every user, tenant, region, or route shares the same experience. A small tenant group can suffer very high p99 masked by heavy traffic from other tenants.

Segment when needed:

- Route/endpoint and operation type.
- Tenant/customer class (using non-sensitive labels with controlled cardinality).
- Payload size or request complexity.
- Region/availability zone/instance.
- Cache hit/miss and downstream dependencies.
- Status codes, timeouts, retries, and outcomes.

Never create unbounded label cardinality in production metrics. Detailed drill-downs can use sampled traces or protected offline datasets.

### 6.3 Per-request p99 vs. per-window p99

If a dashboard computes p99 every minute and takes the mean of those 60 p99 values, the result is the mean of window percentiles; it is not the p99 across all requests in an hour. Windows with different request counts also should not carry equal weight by observation count.

Specify clearly whether a metric represents:

- Percentile over all requests in the interval.
- Percentile of window percentiles.
- Max p99 across instances/windows.
- Mean/median of per-instance p99s.

These quantities answer different questions. Metric names and aggregations must make the distinction explicit.

### 6.4 Percentiles do not explain root causes

Rising p99 only tells you the population tail grew. It does not say whether the cause was GC, lock contention, network, database, or noisy neighbors. Use JFR, GC logs, distributed tracing, and OS metrics to locate matching events on the same timeline.

## 7. Sample size and percentile reliability

### 7.1 Deeper tails require more samples

Deep percentiles rely on few observations in the tail. With `n = 100`, nearest-rank p99 sits at rank 99, leaving only one observation above; the percentile is dictated by a single near-tail observation that is not the max. With `n = 1,000`, roughly 10 observations sit above p99. With `n = 100,000`, roughly 1,000 observations sit above p99.

This is why p99.9 requires much higher volume than p99. Even so, "having 1,000 tail samples" still does not guarantee accuracy: distributions can drift over time, samples can be correlated, and histograms can lose resolution.

### 7.2 Probability of observing a tail event

If observations are independent and the probability of a request landing in the top tail is `r`, the probability of seeing at least one such observation in `n` samples is:

\[
P(\text{at least one})=1-(1-r)^n
\]

For a 1% tail and 100 requests:

\[
1-(0.99)^{100}\approx 63.4\%
\]

Even when a population has 1% tail requests, a 100-request sample still has roughly a 36.6% chance of observing zero requests from that group. For a 0.1% tail, thousands of samples are required just to have a high chance of observing at least one event.

This formula only gives the chance of observing at least one tail event, not the precision of a quantile estimate. Stable quantile estimates typically require substantially more observations and consideration of sample dependence.

### 7.3 Confidence intervals for quantiles

A sample percentile is an estimate, not an exact population value. Confidence intervals for quantiles can be built via order-statistics/binomial methods or bootstrapping.

With a simple bootstrap:

1. Resample with replacement from the original observations.
2. Compute the target percentile on the bootstrap sample.
3. Repeat many times.
4. Use quantiles of the bootstrap estimates as the interval per the chosen method.

Ordinary bootstrapping assumes independent, representative observations. For time-series data with autocorrelation, consider block bootstrapping or resampling over independent units such as processes/forks/instances. Resampling individual requests independently when adjacent requests share a GC pause or host throttling can produce overly narrow intervals.

### 7.4 Histogram resolution

Histograms store bucket counts instead of every raw sample. When a quantile lands inside a wide bucket, the system only knows the percentile lies within that bucket's bounds; interpolation is an estimate. If precise tails are needed, choose a histogram with adequate resolution near critical latency regions.

When using HdrHistogram or exponential buckets, document precision/significant digits, lowest/highest trackable values, and overflow handling. Comparing histograms is valid only when schemas and aggregation behavior are known.

### 7.5 Overly short measurement windows

A 10-second window may lack enough requests to estimate p99.9, miss long GC cycles, or miss representative traffic patterns. Extending the window does not automatically fix bias if workloads shift by hour; capture multiple representative windows and analyze by segment.

## 8. Why you must not average percentiles

### 8.1 Percentiles are not additive

Means can be combined via weighted averages when each group's count is known. Percentiles cannot be combined by averaging each group's percentile.

Example:

- Instance A processes 1,000 requests, p99 = 100 ms.
- Instance B processes 100,000 requests, p99 = 500 ms.

The mean of those two p99s is 300 ms, yet that number is not the p99 of all 101,000 requests. Global p99 depends on the full distribution and sample counts of each group, not just the two individual p99 values.

### 8.2 Weighted mean

If group `i` has mean latency `x̄_i` and count `n_i`, the overall mean is:

\[
\bar{x}_{all}=\frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

For example, A has 1,000 requests with mean 20 ms; B has 9,000 requests with mean 40 ms:

\[
\bar{x}_{all}=\frac{1000\times20+9000\times40}{10000}=38\text{ ms}
\]

An unweighted mean of the two group means is 30 ms, which differs from the overall request mean because the groups have different sample counts.

### 8.3 Aggregating percentiles properly

To compute a global percentile, use one of these approaches:

- Merge raw observations, then compute percentiles.
- Merge compatible histograms/distribution sketches, then compute quantiles from the merged structure.
- Use a telemetry backend supporting semantically valid histogram aggregation.

Never merge by adding two p99s or averaging p99s. If histograms differ in bucket boundaries, precision, or units, normalize/convert properly before merging; otherwise results will be wrong.

### 8.4 Window percentiles and fleet percentiles

Likewise, you cannot average per-minute p99s to derive a one-hour p99; nor can you average per-pod p99s to derive a fleet-wide p99. Merge histogram counts/raw samples across the exact target population and time window.

If a backend stores only precomputed percentiles, there may not be enough information left to reconstruct global percentiles. Design telemetry from the start with histogram buckets or suitable distribution sketches.

## 9. Weighted averages, aggregation, and Simpson's paradox

### 9.1 Workload composition can shift the mean

Suppose version B optimizes a fast endpoint, yet the traffic during B's measurement had more simple requests than A's run. B's mean latency can drop even if no individual endpoint became faster. This is confounding due to population composition.

Always record the request mix:

- Share of each endpoint/operation.
- Payload sizes and complexity.
- Cache hit ratio.
- Read/write ratio.
- Region/tenant distribution.
- Error, retry, and timeout rates.

### 9.2 Simpson's paradox

Simpson's paradox occurs when a trend within individual groups reverses upon combining groups with different weights.

Illustrative latency example:

| Version | Request type | Count | Mean latency |
|---|---|---:|---:|
| A | Light | 900 | 10 ms |
| A | Heavy | 100 | 100 ms |
| B | Light | 100 | 9 ms |
| B | Heavy | 900 | 90 ms |

Within every group, B is faster than A (9 vs. 10 ms; 90 vs. 100 ms). Yet overall means are:

- A: \((900\times10+100\times100)/1000=19\) ms.
- B: \((100\times9+900\times90)/1000=81.9\) ms.

B has a higher overall mean because B's population has far more heavy requests. Looking only at the overall mean could wrongly conclude B is slower across all request types.

The fix is reporting both segmented results and overall results with explicit population weights. For fair comparison, you can standardize onto the same request mix, provided you state that reference population.

### 9.3 Do not standardize arbitrarily

Two distinct valid questions exist:

1. **Observed performance:** how did each version handle the actual request population it received?
2. **Same-workload performance:** if both versions received the exact same request mix, what would the outcome be?

Do not use one result to answer the other question. Report both if composition shifts significantly.

## 10. Means and percentiles with timeouts, errors, or dropped requests

### 10.1 Measuring completed requests only creates survivorship bias

Suppose a server receives 10,000 requests: 9,900 finish in 50 ms, and 100 time out after 5 seconds. If metrics record latency only for completed requests, p99 can look great even though 1% of requests never completed.

A timeout is not a normal precisely known latency; it is an observation censored at a deadline or failure point. Report separately:

- Completed request latency distribution.
- Timeout count/rate and timeout deadline.
- Error rates by category.
- Dropped/rejected requests.
- Queue depth and in-flight requests.
- Retry counts and retry amplification.

Never omit timeouts from reports without disclosure. If a combined metric is needed, define explicit timeout/censoring policies and avoid plugging in fake durations as if requests succeeded.

### 10.2 Requests dropped before measurement

If a load generator cannot emit requests at the offered rate, latency of sent requests can look artificially low. Report offered rate, achieved rate, dropped/queued counts, and generator saturation. This is a form of selection bias.

### 10.3 Retries alter the population

If one logical request is retried multiple times, distinguish per-attempt latency from end-to-end latency from the caller's first send to final outcome. Counting every attempt as a separate request can skew volume and percentiles relative to caller experience.

## 11. Percentiles over time and per instance

### 11.1 An interval-wide percentile can mask bursts

If the first 55 minutes are healthy and the last 5 minutes suffer a GC/DB slowdown, an hourly p99 may obscure the incident. Dashboards should plot windowed time series of p50/p95/p99 alongside request counts and error rates per window.

Windows that are too short produce under-sampled percentiles; windows that are too long mask bursts. Choose windows based on request volume, SLOs, and responsiveness. Display counts so readers know how many requests back each window's percentile.

### 11.2 Instance-level distributions

Fleet p99 can mask a degraded pod if that pod receives little traffic. Inspect:

- p95/p99 per instance/pod.
- Request count per instance.
- CPU/memory/GC/throttling per instance.
- Placement/node/zone and noisy neighbors.
- Routing/load-balancing distribution.

Never just average per-instance p99s. For fleet percentiles, merge histograms across the proper population; to spot outliers, inspect per-instance distributions and max/upper quantiles across instances as a separate metric.

### 11.3 Tail of tails

A helpful analysis looks at the distribution of p99 across windows or instances. For example, per-minute p99s may show the service is usually steady except for a few bad minutes. This is a distribution of window-level p99s, not request-level p99. Name it accurately to avoid confusion.

## 12. Histograms and telemetry in distributed systems

### 12.1 Cumulative bucket histograms

Some metric systems use cumulative buckets: bucket `le="100ms"` counts all observations ≤ 100 ms; bucket `le="500ms"` also includes observations under 100 ms. To find individual bucket counts, subtract adjacent buckets.

Example:

| Bucket `le` | Cumulative count |
|---|---:|
| 50 ms | 700 |
| 100 ms | 920 |
| 250 ms | 980 |
| 500 ms | 995 |
| +Inf | 1,000 |

This implies:

- 700 observations up to 50 ms.
- 220 observations above 50 up to 100 ms.
- 60 observations above 100 up to 250 ms.
- 15 observations above 250 up to 500 ms.
- 5 observations above 500 ms.

Bucket boundaries must be granular enough around SLO thresholds. If the SLO is 200 ms yet buckets jump from 100 ms to 500 ms, quantile estimates near the threshold will be coarse.

### 12.2 Histogram quantiles are estimates

With bucketed histograms, backends locate the bucket containing the quantile and interpolate using an intra-bucket distribution assumption. If buckets are wide or data clusters at one edge, interpolation can err significantly.

Place tighter bucket boundaries near p95/p99 regions and SLO thresholds. For wide-range latencies, use exponential buckets or relative-precision histograms. Balance cardinality/storage costs against required accuracy.

### 12.3 Merging histograms

Histograms can be merged by summing corresponding bucket counts if they share identical schemas, boundaries, units, and semantics. Quantiles are then computed from the summed histogram.

For sketch histograms (such as t-digest or DDSketch), use library-supported merge operations and understand error guarantees. Never concatenate serialized bytes or combine sketches with incompatible settings unless supported by the library.

### 12.4 Metric cardinality

Attaching labels like request ID, user ID, or raw URLs causes cardinality explosions. Use bounded dimensions such as route templates, regions, status classes, or instances. For deep per-request inspection, use controlled sampled tracing instead of per-request metric series.

## 13. Reading a complete benchmark example

Suppose A and B ran on the same workload. The numbers below are illustrative:

| Metric | A | B |
|---|---:|---:|
| Request count | 100,000 | 100,000 |
| Mean latency | 42 ms | 39 ms |
| p50 | 24 ms | 23 ms |
| p95 | 90 ms | 88 ms |
| p99 | 180 ms | 420 ms |
| p99.9 | 650 ms | 2,100 ms |
| Error/timeout rate | 0.02% | 0.15% |

B's mean and p50 are slightly better, yet p99/p99.9 and error rate are markedly worse. Reporting only the mean could ship B despite severe tail regression.

Investigation path:

1. Inspect histograms to see which buckets drove B's tail increase.
2. Segment by route, payload, instance, and status.
3. Correlate GC logs/JFR to check whether the tail aligns with pauses, allocation bursts, or deoptimizations.
4. Inspect thread dumps/traces for increased lock contention, queueing, downstream calls, or retries.
5. Check OS/cgroup throttling and noisy neighbors.
6. Verify timeouts/dropped requests were recorded completely and with identical semantics between A and B.

Do not conclude root causes from the percentile table alone. The table only shows B's distribution exhibited worse tail/error behavior in this sample.

## 14. Workflow for analyzing dispersion and percentiles

### Step 1: define the population

Specify which requests are counted: completed, successful, failed, retry attempts, or logical requests. Define routes, tenants, regions, time windows, and inclusion/exclusion rules.

### Step 2: check sample counts

Record total observations, per-segment counts, and per-window counts. Assess whether p99/p99.9 have enough tail observations. When counts are low, mark percentiles as unstable estimates or omit deep percentiles.

### Step 3: inspect histograms before concluding

Look for skew, multimodality, long tails, bucket saturation, and overflow. If multiple modes appear, segment the population.

### Step 4: report multiple summary statistics

At minimum consider mean, median, p90/p95/p99, counts, and error/timeout rates. Add IQR/stddev when appropriate. Do not dump every metric aimlessly; tie statistics to SLOs and questions.

### Step 5: verify aggregation semantics

Confirm whether percentiles came from raw samples, histograms, sketches, per-instance, or per-window data. Never average percentiles. For means, weight by sample counts when computing global averages.

### Step 6: segment and normalize workloads

Compare matching route/payload/cache/region mixes. If request mixes differ, report both observed outcomes and outcomes standardized to a reference population.

### Step 7: assess uncertainty

Use multiple independent runs/forks or instances. Compute appropriate confidence intervals/bootstraps. For time-correlated data, resample by block/window/process rather than assuming every request is independent.

### Step 8: cross-check runtime evidence

Align percentile time series with GC logs, JFR, CPU throttling, queue depth, downstream latency, and traces. Percentiles tell you "what happened"; other sources answer "why."

### Step 9: state inference limits

Document sample size, quantile algorithm, histogram precision, missing/timeout/drop handling, environmental confounders, and under-sampled segments. Never state conclusions stronger than the evidence supports.

## 15. Latency distribution report template

```text
Benchmark / service:
Question / hypothesis:
Time window and timezone:
Population definition:
- Logical requests or attempts:
- Completed / failed / timed out / dropped:
- Included routes and segments:

Workload:
- Request mix / payload distribution:
- Offered rate / achieved rate:
- Concurrency:
- Warmup and measurement duration:

Environment:
- JDK vendor/version/build:
- GC collector and JVM flags:
- CPU / OS / container quota:
- Instance / region / dependency versions:

Distribution capture:
- Raw samples or histogram/sketch:
- Bucket boundaries / precision:
- Quantile algorithm:
- Aggregation scope (request / instance / window / fleet):

Results:
- Sample count:
- Mean:
- Median / p50:
- p90 / p95 / p99 / p99.9:
- IQR / standard deviation:
- Histogram / distribution plot:
- Error / timeout / dropped rate:
- Confidence interval / uncertainty:

Segments:
- Route / payload / region / instance:
- Segments with insufficient sample count:

Interpretation:
- Tail behavior:
- Workload composition effects:
- Runtime/OS evidence:
- Aggregation limitations:
- Conclusions and confidence:
```

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Mean latency is the typical request experience. | Mean can be skewed by outliers; inspect median and histograms. |
| A good median means a good tail. | p50 can stay flat while p99/p99.9 spikes sharply. |
| p99 is the slowest request. | p99 is a quantile; maximum is the largest value in the sample. |
| `p99 = 200 ms` means every request is under 200 ms. | Roughly 1% of observations lie above the threshold per population/method. |
| p99 from 100 requests is reliable. | Nearest-rank p99 can hinge on one value; tail estimates need many samples. |
| 1,000 requests suffice for p99.9. | Larger samples are required; only a handful represent the tail and uncertainty stays high. |
| Averaging per-pod p99s gives fleet p99. | Percentiles do not aggregate by averaging; merge compatible raw data/histograms. |
| Mean of group means is the global mean. | Weighted mean by sample count is required. |
| Histogram p99 is an exact value. | Wide buckets and interpolation make quantiles approximations. |
| Dropping timeouts from latency does not change conclusions. | Completed-only latency hides unfinished requests; report timeouts/errors separately. |
| Outliers are always bad data. | Outliers can be real events critical to tails/SLOs. |
| One aggregate p99 represents every tenant/route. | Population mix can hide affected groups; segment when needed. |
| Rising percentiles prove GC caused the slowdown. | Percentiles describe the outcome; JFR/GC/OS/traces are needed to find the cause. |
| Many requests mean many independent samples. | Requests can correlate via shared pauses, host load, instances, or time windows. |

## 17. Checklist before reporting

### Population and samples

- [ ] Have you defined which requests/attempts are counted?
- [ ] Have completed, error, timeout, and dropped counts been reported?
- [ ] Is sample count sufficient for the reported percentiles?
- [ ] Are any segments or windows under-sampled?
- [ ] Are there correlations by process, instance, or time?

### Distribution

- [ ] Is there a histogram/plot showing skew and multimodality?
- [ ] Are mean and median reported?
- [ ] Are p95/p99 or SLO-aligned percentiles reported?
- [ ] Are IQR/stddev included when needed to describe spread?
- [ ] Are the quantile algorithm and histogram precision documented?

### Aggregation

- [ ] Are percentiles computed from raw samples or histograms/sketches?
- [ ] Was averaging percentiles avoided?
- [ ] Does overall mean use sample-count weighted averaging?
- [ ] Do merged histograms share bucket schemas/units/semantics?
- [ ] Are fleet, per-instance, and per-window metrics named clearly?

### Inference

- [ ] Are A/B request mixes equivalent?
- [ ] Was segmentation by route/payload/region performed when needed?
- [ ] Are confidence intervals/uncertainty or multiple independent runs provided?
- [ ] Were GC/JIT/OS evidence aligned on the same timeline?
- [ ] Do conclusions explicitly state sample and measurement limitations?

## 18. Key takeaways

- Mean describes total value divided by sample count; it is outlier-sensitive and hides tails.
- Median/p50 describes the middle; p95/p99/p99.9 indicate thresholds further out in the tail.
- Histograms expose skew, multimodality, and bucket concentration; accuracy depends on bucket boundaries/precision.
- Percentiles are sample estimates; deeper tails require more observations and attention to correlation.
- p99 is not the maximum; p99 from small samples can hinge on one or a few observations.
- Never average percentiles to derive global percentiles; merge raw samples or compatible histograms/sketches.
- Global means must be weighted by sample count, never unweighted averages of group means when counts differ.
- Workload composition can induce Simpson's paradox; report both segments and overall populations.
- Completed-only latency can mask timeouts/drops; report errors, timeouts, retries, and offered/achieved load separately.
- Per-window/per-instance percentiles do not equal fleet-wide or interval-wide percentiles.
- Confidence intervals/bootstraps must account for independence; correlated request data requires block/process-level analysis.
- Percentiles describe what happened; GC logs, JFR, tracing, and OS metrics are needed to find why.

When reading benchmark results, start with the population and histogram, then inspect mean, median, p95/p99, sample count, and error/timeout rates. Verify whether percentiles are calculated at request, instance, or window level; merge histograms using matching schemas and never average percentiles. Finally, check request mixes and uncertainty before attributing a speedup to a change. If sample counts are too small or groups are non-equivalent, the right conclusion is that data is insufficient for firm inference.

## 19. References

- [HdrHistogram](https://github.com/HdrHistogram/HdrHistogram) — high-dynamic-range histograms for latency and wide-range metrics.
- [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) — histograms, aggregation temporality, and metric semantics.
- [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — differences between histograms, summaries, and quantile aggregation.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — Java benchmark harness with warm-up/fork/measurement.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — collecting runtime events to investigate performance fluctuations.
