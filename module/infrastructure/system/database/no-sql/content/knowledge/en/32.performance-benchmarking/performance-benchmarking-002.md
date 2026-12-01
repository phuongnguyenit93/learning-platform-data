# Percentiles p50/p95/p99 and the Limits of Averages

## 1. Opening Scenario: 40 ms Average Yet Users Still Feel the App “Freezing”

A Java API reads order lists from a NoSQL database. The dashboard displays:

```text
GET /orders
Average latency = 40 ms
Throughput       = 2,000 req/s
Success rate     = 99.8%
```

The development team assumes performance is great because 40 ms is well below the 200 ms target. However, users still report that some requests take more than two seconds.

Inspecting the latency distribution, the team sees:

```text
p50 =   12 ms
p95 =   90 ms
p99 =  850 ms
max = 3200 ms
```

There is no contradiction: **the mean describes the center by total sum, whereas percentiles reveal the tail of the distribution**. A small fraction of extremely slow requests can still ruin user experience, cause gateway timeouts, and trigger cascading retries.

This lesson explains how to interpret, compute, measure, and apply **p50, p95, and p99** when optimizing NoSQL databases. The goal is not “picking the highest possible percentile”, but understanding the exact question each metric answers, avoiding statistical traps, and connecting results to operational causes.

## 2. Learning Objectives

After this lesson, you can:

1. Distinguish **latency, throughput, concurrency, error rate**, and **freshness**.
2. Compute p50/p95/p99 according to a stated quantile definition.
3. Explain what “99% of operations are no slower than the p99 threshold” means and what happens to the remaining 1%.
4. Recognize when mean, min/max, p50, or p95 hide incidents.
5. Understand how sample count, measurement duration, sampling, and interpolation affect quantiles.
6. Distinguish **success-only percentiles** from the latency users actually observe.
7. Avoid computing system-wide p99 by averaging per-node p99s.
8. Choose a histogram, HDR Histogram, t-digest, or quantile sketch suited to your goal.
9. Use Micrometer/Prometheus to observe latency with context.
10. Build reproducible NoSQL experiments with baselines, warmup, steady/burst load, cache, and distributed states.
11. Identify coordinated omission, queueing, hot partitions, compaction, and retry amplification.
12. Translate results into SLOs, optimization plans, and capacity decisions.

## 3. Latency, Throughput, and Concurrency Are Three Different Quantities

**Latency** is the time for an operation to complete between a defined start and end point, such as from when the API receives a request to when it returns a response.

**Throughput** is the number of operations processed per unit of time, such as 2,000 requests/second.

**Concurrency** is the number of operations existing simultaneously, including those waiting.

Example:

```text
Throughput:     2,000 req/s
Mean latency:      40 ms = 0.04 s
```

In a stable system measured over a consistent boundary, Little's Law provides intuition:

\[
L=\lambda W
\]

With \(\lambda=2,000\) req/s and \(W=0.04\) s:

\[
L\approx80\text{ in-flight requests}
\]

This is an average relationship in a steady-state system, **not a formula for p99**. Instantaneous concurrency can be much higher when bursts or queues occur.

### 3.1. Where You Measure Determines the Meaning

A request may pass through:

```text
Client
  -> API gateway queue
  -> Java service
  -> MongoDB driver connection-pool wait
  -> Network
  -> Database execution
  -> Serialization
  -> Response
```

`db server duration = 10 ms` and `HTTP duration = 500 ms` can both be true. Without defining start/end points, comparing those two numbers is meaningless.

## 4. What Is the Arithmetic Mean?

For \(n\) latency observations \(x_1,x_2,\ldots,x_n\):

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Example:

```text
Latencies (ms):
10, 10, 10, 10, 10, 10, 10, 10, 10, 110
```

The sum is 200 ms, so:

\[
\bar{x}=200/10=20\text{ ms}
\]

Yet **9 out of 10 requests took only 10 ms**, while one request took 110 ms. A 20 ms mean does not clearly expose that extremely slow request.

### 4.1. Strengths of the Mean

- Easy to understand and compute.
- Directly tied to total consumed time and workload averages.
- Can be accurately aggregated across groups if you keep **total time and sample count**, not just the mean.
- Useful for capacity and overall efficiency modeling.

### 4.2. Limits of the Mean

- Easily skewed by extreme outliers.
- Does not indicate what fraction of requests exceed a threshold users care about.
- Two vastly different distributions can share the same mean.
- Tells nothing about the latency of any individual tail request.
- Can be misleading when timed-out requests are dropped or only successful operations are measured.

**The mean is not wrong; using the mean to answer tail-latency questions is wrong.**

## 5. What Is a Percentile / Quantile?

**Percentile p** describes a threshold in a data distribution. For example:

- **p50:** a threshold not exceeded by roughly 50% of observations; commonly called the median.
- **p95:** the threshold corresponding to roughly 95% of observations.
- **p99:** the threshold corresponding to roughly 99% of observations.

For a finite sample set, how the threshold is selected depends on the quantile definition and interpolation rule. When stating **p99 = 500 ms**, the operational interpretation is typically that roughly 99% of operations are at or below this level within the **stated sample set, time window, and measurement scope**.

### 5.1. Avoid Reverse Misinterpretations

If p99 = 500 ms:

- It does **not** mean every request is under 500 ms.
- It does **not** mean the slowest request is 500 ms.
- It does **not** state that average latency is 500 ms.
- It does **not** guarantee 99% of all future requests will be under 500 ms.
- It does **not** independently describe error rate, data correctness, or replication freshness.
- It does **not** prove the remaining 1% are only slightly slower.

A request in the tail could be 501 ms or 30 seconds, depending on the distribution.

## 6. Nearest-Rank Calculation

To stay consistent across examples in this lesson, use **nearest-rank quantile** with \(0<p\le1\).

1. Sort the \(n\) latencies in ascending order.
2. Compute the rank:

\[
k=\lceil p\cdot n\rceil
\]

3. Take the \(k\)-th element, 1-indexed.

Example sorted sequence of 10 values:

```text
10, 10, 10, 10, 10, 10, 10, 10, 10, 110
```

- p50: \(k=\lceil0.50\times10\rceil=5\) → 10 ms.
- p95: \(k=\lceil0.95\times10\rceil=10\) → 110 ms.
- p99: \(k=\lceil0.99\times10\rceil=10\) → 110 ms.

### 6.1. Why Can Another Tool Produce a Different Number?

Libraries may use interpolation, such as interpolating position \((n-1)p\) between two elements. On small samples, p95 or p99 can differ noticeably from nearest-rank.

There is no reason to claim an interpolated number or a nearest-rank number is “definitely buggy”. Publish the **algorithm, sampling rules, aggregation, and error bounds** before comparing.

### 6.2. Handle the \(p=0\) Case Explicitly

For nearest-rank, the formula above applies to \(p>0\). If p0 is needed, define it explicitly as the minimum; p100 typically corresponds to the maximum in a finite sample. Do not use `index=-1` or access out of bounds when p=0.

## 7. Example: 100 Requests and One Huge Outlier

Suppose:

| Group | Requests | Latency |
| --- | ---: | ---: |
| Fast | 95 | 10 ms |
| Moderate | 4 | 100 ms |
| Very slow | 1 | 5,000 ms |

Mean:

\[
\bar{x}=
\frac{95\times10+4\times100+1\times5,000}{100}
=63.5\text{ ms}
\]

By nearest-rank:

```text
p50  = 10 ms
p95  = 10 ms
p99  = 100 ms
p100 = 5000 ms
```

Key takeaways:

- Mean 63.5 ms is **much higher** than p50 due to one outlier.
- p95 is 10 ms because exactly 95 requests are at 10 ms.
- p99 is 100 ms, **still not reflecting the slowest request**.
- p99 is an important metric, but it is not the whole truth.

To surface incidents affecting 0.1% of requests, you may need p99.9 or **exceedance counts**, depending on sample size and confidence.

## 8. Two Systems with the Same Mean but Different User Experiences

System A:

```text
100 requests, each 100 ms
Mean = 100 ms
p50 = p95 = p99 = 100 ms
```

System B:

```text
99 requests, each 10 ms
1 request, 9010 ms
Mean = (99*10 + 9010)/100 = 100 ms
p50 = 10 ms
p95 = 10 ms
p99 = 10 ms
max = 9010 ms
```

Both systems have the same **mean = 100 ms**, yet:

- A is consistent, with no extremely slow requests.
- B is very fast for most requests, but 1% experience severe degradation.
- B's nearest-rank p99 still does not capture the outlier because the slow request sits at position 100.

Therefore, a report containing only mean and p99 can still omit critical context. Inspect **p99.9, maximum, count > threshold, timeout rate, and distribution charts** when the tail is severe.

## 9. Which Questions Suit p50, p95, and p99?

| Metric | Useful Question | Limitation |
| --- | --- | --- |
| Mean | Average latency across samples? | Skewed by outliers |
| p50 | How long does a typical request take? | Hides the tail |
| p90 | Are most requests fast? | Does not clearly show slowest 10% |
| p95 | How does the slowest 5% behave at the boundary? | Does not describe tail depth |
| p99 | Where does the slowest 1% start? | Does not describe the 1% beyond threshold |
| p99.9 | Very rare tail? | Needs large samples and careful measurement |
| Max | Worst recorded request? | Very sensitive to one sample, unstable |
| Error/timeout rate | How many operations failed? | Does not describe success latency |
| Threshold exceedance | How many operations exceeded X ms? | Only answers for threshold X |
| Throughput/QPS | How many operations are processed? | Does not guarantee latency/correctness |

### 9.1. Inspect a Suite of Metrics

For a critical API:

```text
Throughput / arrival rate
Success, error, timeout rate
Mean and p50/p95/p99 latency
Count above SLO threshold
Concurrency / queue wait
Database server and client duration
Consistency and correctness indicators
```

Optimizing only a single metric can make dashboards look great while other dimensions degrade.

## 10. A Percentile Is the Result of a Specific Sample Set

Any statement like “p99 = 300 ms” must answer:

```text
Scope:           HTTP POST /orders
Environment:     production, region A
Time window:     5 minutes
Samples:         requests finishing in the window
Included:        success + terminal failures with duration
Excluded:        health checks
Sample count:    60,000
Unit:            milliseconds
Tool:            histogram backend / query
```

Without knowing the scope, comparisons can be wrong:

- Server execution p99 vs HTTP end-to-end p99.
- Success-only p99 vs all-request p99.
- Off-peak p99 vs flash-sale p99.
- MongoDB query p99 vs Redis HIT p99.
- Single-region p99 vs multi-region p99.
- 100-sample p99 vs 1-million-sample p99.

**Percentiles lack full meaning without population and measurement duration.**

## 11. Time Windows Change the Story

Suppose an API has 55 normal minutes and 5 very slow minutes due to compaction.

If computing **whole-hour** p99, the brief incident may be “diluted” depending on request volume. If computing per-minute p99, the spike stands out clearly.

Conversely, when traffic is too low, per-minute p99 may come from only a few requests and fluctuate wildly.

### 11.1. Choose Windows by Purpose

- 1 minute: detects short spikes, though noisy at low traffic.
- 5 minutes: often well suited for operational dashboards.
- 30–60 minutes: observes broader trends.
- Multiple days: capacity/seasonality and long-term SLO reviews.

These intervals are examples, not rigid rules.

### 11.2. Rolling Window vs Fixed Window

A rolling window always evaluates a sliding interval; a fixed window slices along fixed boundaries. This difference can produce two different graphs at the same timestamp.

Annotate aggregation/window semantics on dashboards so viewers do not compare metrics with different definitions.

## 12. Sample Size: Why p99 Is Unstable Under Low Load

If n = 100 and using nearest-rank:

```text
p99 = 99th element
```

Just a few tail observations can swing the result dramatically.

If n = 1,000:

```text
p99 = 990th element
```

The slowest 1% contains roughly 10 observations.

If n = 100,000, the slowest 1% contains roughly 1,000 observations — giving a richer picture, though **samples can be correlated**, such as a single stall slowing every request for 3 seconds.

### 12.1. There Is No “100 Samples Minimum Makes p99 Reliable”

Quantile estimation depends on:

- Sample count.
- Shape of the tail distribution.
- Temporal and key-level correlation.
- Sampling bias.
- Histogram/sketch method.
- Desired error margin and confidence level.

Be especially cautious with p99.9. A handful of anomalous requests is insufficient to infer sustained one-in-a-thousand latency.

### 12.2. When Sample Counts Are Small

Beyond p95/p99, report:

```text
n = 37
max = ...
number > 500 ms = ...
min/median = ...
```

This tells readers the certainty of the estimate instead of claiming “p99 jumped 80%” from a few requests.

## 13. Sampling Distorts Distributions If Chosen Wrong

Suppose a service handles 1 million requests but logs only 1% for cost reasons.

If sampling is random and independent of latency, quantiles from the sample still carry uncertainty.

If only successful requests or only slow requests are logged:

- The observed distribution will be **biased**.
- Results cannot be applied directly to all traffic.
- The sampling rule and any weighting must be known.

### 13.1. Head-Based Trace Sampling

Selects a trace before knowing whether it will be slow or fast. At 0.1%, p99 within those traces may be under-sampled.

### 13.2. Tail-Based Trace Sampling

Retains more slow/error traces after knowing the outcome. Very helpful for **investigation**, but do not compute traffic p99 directly from preferentially retained traces.

### 13.3. Metrics and Traces Serve Different Roles

Latency histogram metrics should not depend on sampled traces if the goal is full-traffic latency. Instrument counters/timers at the proper boundary, and use traces as explanatory evidence for representative cases.

## 14. The Biggest Mistake: Measuring Latency Only for Successful Operations

Suppose there are 100 requests:

```text
95 requests succeed in 50 ms
5 requests time out after 10,000 ms
```

If code records the Timer **only on success**:

```text
Observed p99 successes = 50 ms
```

The dashboard looks great while 5% of users wait 10 seconds and get an error.

### 14.1. Separate Three Measurements

1. **Duration of all completed requests**, including failures.
2. **Duration by outcome**, e.g., success, timeout, rejected, cancelled.
3. **Outcome rates**, especially timeouts/unknown commits.

A request timing out before the database responds does not necessarily mean the database did not commit. Metrics should distinguish `TIMEOUT_UNKNOWN` from `CONDITION_REJECTED` or `VALIDATION_REJECTED`.

### 14.2. Timeouts Are Censored Data

If the client stops waiting at 2 seconds, the request may actually finish on the server after 2.1 seconds or 20 seconds — the client does not fully know.

Recording 2,000 ms for a timeout makes sense when measuring **how long the client waited**, but it is not proof that server execution lasted only 2,000 ms.

A complete report preserves timeout counts/unknown outcomes rather than treating censored observations like normal completion latencies.

### 14.3. Cancelled Requests

If a user cancels after 100 ms, client-observed duration is 100 ms, yet the server may still be running. Clearly define populations per metric and handle cancellation propagation.

## 15. Percentiles Do Not Add Across Layers

A request traverses:

```text
API gateway
  -> Application
      -> Redis
      -> MongoDB
      -> Serialization
```

A common analytical mistake:

```text
Gateway p99    = 30 ms
MongoDB p99    = 80 ms
Application p99= 50 ms
Total p99      = 160 ms   <-- invalid conclusion
```

**Component p99s cannot be summed** to infer total p99 because values at those percentiles may belong to **different requests** and have varying correlations.

### 15.1. Alternatives

- Measure a Timer directly at the end-to-end start/end points.
- For a specific request, inspect traces to see the critical path and span durations.
- For the system, maintain histograms per layer and end-to-end over consistent populations.
- Distinguish parallel operations: end-to-end wall time does not equal the sum of all child span durations.

## 16. Do Not Average Node/Shard p99s

Suppose:

| Node | Requests | p99 |
| --- | ---: | ---: |
| A | 100 | 500 ms |
| B | 100,000 | 20 ms |

Computing:

\[
(500+20)/2=260\text{ ms}
\]

does **not** yield system-wide p99. Node B handles 1,000x more traffic, and a node's distribution is not fully described by a single p99 number.

### 16.1. Weighted Average of p99s Is Also Wrong

Trying:

\[
\frac{100\times500+100,000\times20}{100,100}
\]

is still not the system-wide p99. Quantiles are **non-linear** statistics; you cannot reconstruct the combined distribution from isolated quantiles and sample counts.

### 16.2. Better Ways to Aggregate

- Keep raw observations if volume is small and policy permits.
- Or sum **histogram bucket counts** sharing identical bucket boundaries.
- Or merge sketches designed to be mergeable.
- Then compute p99 from the merged distribution or its estimate.

If two histograms have incompatible bucket boundaries, do not sum them arbitrarily and call the result global p99.

## 17. Simpson's Paradox: Overall Numbers Improve While Important Groups Degrade

Suppose baseline and post-deploy have two request types:

| Before deploy | Count | Mean |
| --- | ---: | ---: |
| Cache HIT | 900 | 10 ms |
| Cache MISS | 100 | 200 ms |

After deploy:

| After deploy | Count | Mean |
| --- | ---: | ---: |
| Cache HIT | 9,900 | 12 ms |
| Cache MISS | 100 | 250 ms |

In **both groups**, latency worsened: HIT rose from 10 to 12 ms, MISS from 200 to 250 ms.

Yet the overall mean:

Before deploy:

\[
(900\times10+100\times200)/1000=29\text{ ms}
\]

After deploy:

\[
(9900\times12+100\times250)/10000=14.38\text{ ms}
\]

Overall mean **looks better** because the share of HITs grew dramatically. This illustrates why inferring from aggregate numbers fails when the **workload mix changes**.

### 17.1. Percentiles Are Also Affected by Mix

Not only the mean: overall p95/p99 can rise or fall because the GET/UPDATE ratio, cache HIT/MISS ratio, region mix, or tenant tier mix shifted.

To compare the performance impact of a change:

- Compare the same operation/query shape.
- Compare the same workload distribution or normalize the mix.
- Check both aggregate and per-group metrics.
- Report the traffic share of each group.

## 18. Quantiles from Raw Data in Java

A nearest-rank implementation for small sample sets:

```java
import java.util.Arrays;

public final class Percentiles {
    private Percentiles() {}

    public static long nearestRank(long[] observations, double p) {
        if (observations == null || observations.length == 0) {
            throw new IllegalArgumentException("Empty observations");
        }
        if (!(p > 0.0 && p <= 1.0)) {
            throw new IllegalArgumentException("p must be in (0,1]");
        }

        long[] sorted = observations.clone();
        Arrays.sort(sorted);

        int rank = (int) Math.ceil(p * sorted.length);
        int index = Math.max(0, Math.min(rank - 1, sorted.length - 1));
        return sorted[index];
    }

    public static double mean(long[] observations) {
        if (observations == null || observations.length == 0) {
            throw new IllegalArgumentException("Empty observations");
        }

        double sum = 0.0;
        for (long sample : observations) {
            sum += sample;
        }
        return sum / observations.length;
    }

    public static void main(String[] args) {
        long[] latenciesMs = {
            10, 10, 10, 10, 10, 10, 10, 10, 10, 110
        };

        System.out.println("mean=" + mean(latenciesMs));
        System.out.println("p50=" + nearestRank(latenciesMs, 0.50));
        System.out.println("p95=" + nearestRank(latenciesMs, 0.95));
        System.out.println("p99=" + nearestRank(latenciesMs, 0.99));
    }
}
```

Expected output:

```text
mean=20.0
p50=10
p95=110
p99=110
```

### 18.1. Limitations of This Code

- Copies and sorts all data: \(O(n\log n)\) time, \(O(n)\) extra memory.
- Unsuitable for retaining every observation continuously under high traffic.
- Implements **nearest-rank**, not necessarily matching Excel, NumPy, Prometheus, or APM tools.
- Provides no confidence intervals.
- Does not filter anomalies or negative durations; caller must ensure units/semantics.
- Do not use `System.currentTimeMillis()` to measure elapsed time within a request when a monotonic clock is available.

## 19. JUnit Test for Quantiles

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public class PercentilesTest {
    @Test
    void exampleNearestRank() {
        long[] x = {
            10, 10, 10, 10, 10, 10, 10, 10, 10, 110
        };

        assertEquals(10, Percentiles.nearestRank(x, 0.50));
        assertEquals(110, Percentiles.nearestRank(x, 0.95));
        assertEquals(110, Percentiles.nearestRank(x, 0.99));
        assertEquals(20.0, Percentiles.mean(x), 0.0001);
    }

    @Test
    void doesNotMutateInput() {
        long[] x = {200, 10, 30};
        Percentiles.nearestRank(x, 0.50);
        assertArrayEquals(new long[]{200, 10, 30}, x);
    }

    @Test
    void rejectsEmptyInput() {
        assertThrows(IllegalArgumentException.class,
            () -> Percentiles.nearestRank(new long[0], 0.99));
    }
}
```

This test verifies the example algorithm; it is **not a NoSQL driver performance benchmark**.

## 20. Timing in Java: Use Monotonic Elapsed Time

For an operation within the same JVM:

```java
long start = System.nanoTime();
try {
    return repository.loadOrder(orderId);
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Record Timer/Histogram at the proper boundary.
}
```

`System.nanoTime()` is suited for measuring duration within a single process. Its absolute value is not a Unix timestamp and cannot be compared directly across two hosts.

### 20.1. Avoid Wall Clock for Elapsed Time Whenever Possible

`Instant.now()` and `System.currentTimeMillis()` represent calendar time; the clock can be adjusted. Subtracting two wall-clock readings can be skewed by clock jumps.

### 20.2. Define Start and End

Example:

```text
Service timer:
  start before calling repository
  stop after handling result/error

Driver timer:
  start when command is passed to transport
  stop when response/terminal error arrives

Server timer:
  measured by engine from receiving command
  to completing processing per engine semantics
```

Different metrics can all be valid; name them so readers do not assume they share the same scope.

## 21. Histograms: Storing Distributions Without Keeping Every Request

A histogram groups durations into buckets:

| Bucket Upper Bound | Cumulative Observations Not Exceeding Bound |
| --- | ---: |
| 10 ms | 200 |
| 25 ms | 580 |
| 50 ms | 900 |
| 100 ms | 970 |
| 250 ms | 990 |
| 500 ms | 995 |
| +Inf | 1000 |

With a cumulative histogram:

- Bucket `le=100ms` has 970 samples.
- Bucket `le=250ms` has 990 samples.
- Total is 1,000 samples.

Thus the p99 threshold falls near the **250 ms bucket**. Tools typically interpolate within a bucket using a model; accuracy depends on bucket boundaries and the distribution inside the bucket.

### 21.1. A Bucket Is Not an Exact p99 Value

If 20 samples lie between 100 and 250 ms, the histogram does not know individual values. You cannot infer p99 to microsecond precision from a 150 ms wide bucket.

### 21.2. Choose Buckets Around SLOs

If the SLO is 200 ms, place boundaries close enough to 200 ms to evaluate breaches. A single bucket from 100 ms to 1 s is too coarse.

### 21.3. Histograms Are Mergeable

Cumulative bucket counts sharing identical boundaries and units can be summed across services/instances/regions to estimate system-wide quantiles, provided samples belong to the right population and are not double-counted.

## 22. HDR Histogram, t-digest, and DDSketch

At high traffic, several distribution summary structures exist.

| Structure | Strengths | Things to Check |
| --- | --- | --- |
| Fixed histogram | Easy bucket aggregation; standard in Prometheus | Error depends on buckets |
| HDR Histogram | Efficient across wide latency ranges with configurable relative precision | Range/sig-digits, merge semantics |
| t-digest | Estimates quantiles, typically focusing on tails | Error varies by distribution/implementation |
| DDSketch | Estimates within configurable relative error bounds | Mapping, merge, memory |
| Raw observations | Exact per chosen algorithm | High memory/compute cost |
| Client-side Summary quantiles | Convenient for one process/window | Cannot merge quantiles directly |

### 22.1. There Is No Free “Perfectly Exact” Sketch

Every structure has trade-offs:

- Memory.
- Error at p99/p99.9.
- Supported range.
- Mergeability.
- Update speed.
- Stability across restarts/windows.
- Threshold queryability.

Choose based on your SLO and required decisions, not because an internal microbenchmark advertises ultra-low update latency.

### 22.2. Check Recorder Coordinated Omission

A histogram library may support backfilling missed samples when the measurement source pauses relative to an expected interval. However, that technique is valid only when the **arrival model and expected interval fit**; do not arbitrarily “backfill” data for every workload.

## 23. Micrometer Timer in Java

Micrometer provides `Timer` and registries to measure durations.

Example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.Callable;

public final class NoSqlTimer {
    private final MeterRegistry registry;

    public NoSqlTimer(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            String operation,
            Callable<T> action
    ) throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.call();
        } catch (Exception ex) {
            outcome = classify(ex);
            throw ex;
        } finally {
            Timer timer = Timer.builder("app.nosql.operation.duration")
                .description("Application-observed NoSQL call duration")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }

    private String classify(Exception ex) {
        // In production: map to a finite enum set.
        return "error";
    }
}
```

Meaning:

- Uses `finally` to record calls that throw exceptions as well.
- `operation` must belong to a fixed list, e.g., `findOrder`, `reserveStock`.
- `outcome` should distinguish terminal result types/unknown per policy.
- Measured time includes client/pool/network/retry waits if they happen inside `action.call()`.
- The histogram is configured so exporters can support aggregation.

### 23.1. Do Not Register Millions of Meters

If `operation` equals a raw query string or `orderId`, meter count grows unboundedly. Never use raw business IDs in labels.

### 23.2. Do Not Double-Measure Without Clear Naming

You can have an HTTP timer and a nested NoSQL timer. That is valid, but **do not sum sample counts from both timers** to infer HTTP request count.

## 24. Prometheus: Computing p99 from Histogram Buckets

Suppose the exporter exposes a classic histogram:

```text
app_nosql_operation_duration_seconds_bucket
app_nosql_operation_duration_seconds_count
app_nosql_operation_duration_seconds_sum
```

An illustrative query:

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(app_nosql_operation_duration_seconds_bucket[5m])
  )
)
```

Similarly for p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(app_nosql_operation_duration_seconds_bucket[5m])
  )
)
```

Example output is in **seconds** if duration metrics are exported in seconds.

### 24.1. Why Must the `le` Label Be Preserved?

In classic histograms, `le` marks bucket upper bounds. Dropping `le` during summation loses the bucket info needed by `histogram_quantile`.

### 24.2. Native Histograms Differ from Classic Histograms

Prometheus supports different histogram formats depending on version/config. Queries and aggregations can differ. The examples above target **classic `_bucket` series**; check your exporter's actual format.

### 24.3. Do Not Merge Histograms of Different Operations When Checking SLOs

If `findById` p99 is very fast while `aggregateReport` p99 is very slow, a combined p99 may represent no real user journey. Merge only when populations and SLOs share a common meaning.

## 25. Measuring the Percentage of Requests Exceeding 200 ms

Sometimes the clearer SLO question is:

> “Over the last 5 minutes, what percentage of requests exceeded 200 ms?”

If the histogram has bucket `le="0.2"`:

```promql
1 -
(
  sum(rate(app_nosql_operation_duration_seconds_bucket{le="0.2"}[5m]))
  /
  sum(rate(app_nosql_operation_duration_seconds_count[5m]))
)
```

Condition: all buckets and counts share the same scope, the histogram has boundary 0.2, and the denominator is non-zero. If measuring **all user-visible requests**, place the timer at the HTTP boundary and verify the error/timeout population.

### 25.1. Why Is Threshold Counting Useful?

An SLO of “99% of requests do not exceed 200 ms” is directly:

\[
\frac{\text{requests}\le 200ms}{\text{total requests}}\ge0.99
\]

This can be easier to verify than inferring p99 from coarsely spaced buckets.

### 25.2. Error Budget

If an SLO permits 1% of requests to exceed the threshold or fail as defined by the service, 100,000 requests give a budget of about 1,000 “bad events” over the evaluation period.

“Bad event” must be clearly defined: does it include `5xx`, timeouts, cancellations, invalid responses, or stale data? Never change the denominator mid-incident.

## 26. Do Not Optimize p99 Independently of Error Rate

Suppose System A:

```text
p99 successful requests = 80 ms
error rate = 20%
```

System B:

```text
p99 successful requests = 250 ms
error rate = 0.01%
```

You cannot conclude A is better simply because its p99 is lower. A is failing far too many users; slow requests may be timing out and disappearing from success-latency samples.

### 26.1. Reports Should Present Simultaneously

```text
Total attempts
Terminal outcomes
Success-rate/error-rate/timeout-rate
End-to-end latency by outcome
Threshold exceedance rate
p50/p95/p99 successful latencies
Unknown write outcomes (if applicable)
```

### 26.2. Do Not Optimize by Failing Fast on Everything

If a system fast-rejects 30% of traffic, the p99 of the remaining processed requests can look great. A change is valid only if availability/admission policies and business SLOs allow it.

## 27. Queueing and Sudden p99 Spikes Near Saturation

As resource utilization nears 100%, queue wait can soar even while mean service time stays constant.

Example:

```text
Mean source query service time: 10 ms
Concurrency/worker budget: 100
Arrival rate climbs from comfortable to near saturation
```

When traffic arrives in bursts, queues lengthen. Some requests experience:

```text
DB processing: 10 ms
Waiting in queue: 400 ms
Observed client latency: 410 ms
```

### 27.1. Do Not Watch Only CPU

The bottleneck may be:

- Connection pool.
- Max in-flight requests.
- Hot partition.
- IOPS.
- Replica coordination.
- Network.
- Compaction/write stalls.
- Lock/transaction contention.
- Application/SDK queues.

Low average CPU does not prove the system is unsaturated.

### 27.2. Signs of Overload

- p50 remains relatively flat.
- p95/p99 rise earlier or faster than p50.
- Pool wait and queue depth grow.
- Retries/timeouts climb.
- Throughput fails to scale with offered load.
- Slow recovery after a burst ends.

## 28. Open-Loop vs Closed-Loop Load Tests

**Closed-loop**: a client sends a request, waits for the response, and only then sends the next request.

```text
send -> wait -> send -> wait
```

**Open-loop**: the load generator tries to issue requests on an arrival-rate schedule independent of prior request latencies.

```text
t=0ms    send
t=10ms   send
t=20ms   send
...
```

### 28.1. Why Do They Differ?

If the server stalls for 2 seconds:

- A waiting closed-loop client **stops sending** for 2 seconds.
- An open-loop load generator keeps generating requests per the arrival schedule, causing queues to grow.

Closed-loop can fit modeling a fixed number of users with specific think times; however, if measuring behavior under an independent arrival process, closed-loop can mask overload.

### 28.2. Offered Load vs Achieved Throughput

Reports must separate:

```text
Target arrival rate: 5,000 req/s
Actually sent rate: 4,200 req/s
Completed throughput: 3,800 req/s
Timed out/rejected: ...
Outstanding queue: ...
```

A bottlenecked generator might fall short of the target RPS. Reporting only `completed throughput=3,800` could mislead the team into thinking the server was tested at 5,000 req/s.

## 29. Coordinated Omission: Accidentally Skipping Slow Periods in Measurements

This is a major pitfall in latency benchmarking.

Suppose a synchronous client always sends a new request **after** the previous one finishes. When the server pauses for 3 seconds, the client sends no additional requests during the pause.

Result:

```text
One request records a 3-second latency.
Hundreds of arrivals that should have occurred during the stall
are never sent or recorded.
```

The sample distribution misses many user-visible waits that a real arrival model would suffer. p99 looks **better** than reality if live traffic keeps arriving during stalls.

### 29.1. Mitigations by Test Model

- Use an open-loop load generator capable of holding the arrival schedule.
- Record both **scheduled send time** and actual send time, not just duration from actual send.
- Measure generator queueing/wait when it falls behind.
- Use histogram correction only when it fits the expected interval/model.
- Publish the generator's policy when reporting p99.

### 29.2. Do Not Assume Open-Loop Is Always Better

Closed-loop can be accurate when modeling a **bounded number of clients, each waiting and thinking before the next action**. The problem is picking a model that mismatches real traffic and interpreting p99 as universal.

## 30. Warmup, JIT, Connection Pools, and Cache Noise

In Java/NoSQL, initial execution can include:

- JVM startup and JIT compilation.
- Class loading/serialization codec initialization.
- DNS, TLS, and authentication.
- Connection pool warmup.
- Prepared statements.
- Cold cache MISSes.
- Unwarmed server page cache.
- Background index/compaction work.

### 30.1. Measure Two Separate Phases

**Cold-start performance** must measure these factors if users actually encounter them.

**Steady-state performance** can run a warmup first and measure separately, but must state warmup duration and stability criteria.

Do not omit cold-start latency from reports if serverless/auto-scaling systems frequently spin up new instances.

### 30.2. Preloading Data Has Side Effects Too

If warmup runs over the exact same key set, the entire working set may reside in Redis/page cache. Production traffic across millions of distinct keys will experience lower hit ratios.

Benchmarks must state dataset size, key popularity distribution, and HIT/MISS ratios.

## 31. Query Shape: NoSQL p99 Does Not Belong to the Database Product Alone

In MongoDB, two queries:

```javascript
db.orders.find({
  tenantId: "T01",
  orderId: "O1001"
});
```

and:

```javascript
db.orders.find({
  status: "PAID"
}).sort({
  createdAt: -1
}).limit(1000);
```

can hit very different access paths.

- A well-indexed point lookup can be steady.
- A query needing scan/sort can have high tail latency with large data.
- A query scattered across shards can be held back by the slowest shard.

### 31.1. Group by Query Fingerprint

Do not compute one p99 over both and assume an index issue. Group by:

```text
db.system
operation type
collection/table
query shape fingerprint
routing pattern
consistency/read preference
result count band
```

### 31.2. Do Not Log Raw Query Values as Metric Labels

Raw `tenantId`, user ID, search text, or order ID create huge cardinality and can leak PII. A query fingerprint should preserve filter/sort/index structure while normalizing literal values.

## 32. MongoDB: Reasons p99 Can Be High

Causes to inspect per deployment:

- Collection scans or unsuitable indexes.
- Blocking sorts/aggregations.
- Bad shard targeting causing scatter–gather.
- Hot shards or jumbo/skewed chunks.
- Connection pool acquisition.
- Replica read lag and read preference.
- Transaction contention.
- Disk I/O and cache misses.
- Checkpoints/background operations.
- Document size/serialization.
- Retries or server selection during failover.

### 32.1. Distinguish Command Duration from Server Execution

Mongo Java Driver command monitoring can measure command duration at the driver layer. An application timer may include pool wait/retries; profiler/server diagnostics measure a different scope.

Do not conclude “MongoDB took 2 seconds” from a 2-second HTTP span without breaking down layers.

### 32.2. Test Read Concern / Write Concern

Changing write concern from a weak policy to majority can raise latency while providing durability/ACK guarantees required by the business. Do not optimize p99 by lowering consistency if it breaks correctness requirements.

### 32.3. A Benchmark Scenario

```text
A: Point lookup by tenant+orderId
B: Range scan by tenant+createdAt
C: Aggregation by day
D: Multi-document transaction
```

Measure p50/p95/p99, QPS, docs examined, index usage, and cache states **separately** for A/B/C/D.

## 33. Cassandra: Partition Size, Coordinator, and Compaction Tail

A CQL query can be very fast on small partitions, yet p99 rises when:

- Certain partitions become very wide/hot.
- Tombstones inflate read work.
- Compaction/SSTable read amplification occurs.
- Coordinator/node hits a GC pause.
- Read repair/replica coordination runs per semantics.
- Higher consistency level requires more replicas to respond.
- Cross-DC network routing occurs.
- Prepared query routing is not token-targeted.
- Paging spans large partitions.

### 33.1. Why Does the Same Query Shape Have Different Latency?

```sql
SELECT *
FROM events_by_user
WHERE user_id = ?
LIMIT 100;
```

One user has 100 events; another has millions of events and tombstones. Even with identical query text, data distribution and partition layout differ.

Benchmark **hot/cold/large partitions** instead of using only uniform keys.

### 33.2. Measure Coordinator vs Client

Cassandra Java Driver metrics can record request latency and per-node info depending on version; server-side latency, compaction, GC, and tombstones pinpoint root causes. Never label a client timer as server CPU time.

## 34. DynamoDB: Good Mean Still Suffers GSI/Hot-Key Throttling

DynamoDB typically serves point reads/writes with a partition-key model. Sources of high p99 can include:

- Hot partition keys.
- GSI write/read throttling.
- Capacity/traffic bursts.
- Retries after throttling.
- Network/region mismatch.
- `FilterExpression` reading far more data than returned.
- `Scan` instead of targeted `Query`.
- Many `LastEvaluatedKey` pages.
- Large item payloads.
- Conditional conflicts or transaction overhead.

### 34.1. One Successful Call May Contain Multiple Attempts

The AWS SDK has retry behavior depending on operation/config. If DynamoDB throttles twice and succeeds on the third attempt:

```text
Logical client call count = 1
HTTP attempts = 3
User-visible latency = sum of attempts + backoff
```

Measuring only the final successful attempt underestimates client latency.

### 34.2. Separate Latency and Capacity Units

A Query returning few items can consume many RCUs due to post-read filtering or suboptimal access patterns; p99 may look normal at low load and jump sharply when capacity saturates.

### 34.3. GSI Consistency

Do not compare a strongly consistent base-table read with an eventually consistent GSI read as the same operation if the business needs freshness. Fast latency with stale data fails correctness SLOs.

## 35. Redis Cache Alters the p99 Distribution

Suppose:

```text
Redis HIT:  2 ms
DB MISS: 200 ms
Hit ratio: 95%
```

If 95% of requests are HITs and 5% are MISSes, p50 will stay near 2 ms, while p99 falls inside the MISS group.

**The mean can be low**, yet the tail reflects the MISS path.

### 35.1. Synchronized TTLs Cause Periodic Tail Spikes

When thousands of keys expire together, MISS QPS surges, the source database overloads, and p99 can jump from 100 ms to several seconds in a brief window.

### 35.2. Optimizing Cache Using Only p99 Is Not Enough

Measure:

```text
cacheHitRatio
cacheMissRate
cacheStaleServedRate
sourceReadQPS
singleFlightCoalescedCalls
sourceConcurrency
cacheConnectionErrorRate
```

A cache serving stale values very fast still fails business correctness.

### 35.3. Segment HIT/MISS

Report:

| Type | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Cache HIT | ... | ... | ... |
| Cache MISS | ... | ... | ... |
| Cache ERROR fallback | ... | ... | ... |

Along with each type's **traffic share**, since the aggregate shifts if the mix changes.

## 36. Elasticsearch/OpenSearch: Scatter–Gather Tail

A search request may fan out to multiple shards. End-to-end time is often dominated by slow shards and coordination overhead.

```text
Coordinator
  |- shard A: 10 ms
  |- shard B: 12 ms
  |- shard C: 15 ms
  |- shard D: 400 ms
Response after enough results per query contract
```

Even when most shards are very fast, a single slow shard can stall the request.

### 36.1. Do Not Mistake HTTP Success for Correct Content

A search API may return partial results or shard failures depending on version/config. Benchmarks must check response bodies, errors, total hits/consistency, and successful shard count.

### 36.2. Measure Query Shape and Index State

Factors:

- Query DSL and filter selectivity.
- Aggregation cardinality.
- Sort/`search_after`/PIT behavior.
- Refresh/merge/segment changes.
- JVM heap and GC.
- Shard sizing, routing, and replication.
- Concurrent bulk indexing.

### 36.3. Profiling Has Overhead

Use the profile API and slow logs for targeted investigation; enabling them on every request under overload tests can skew benchmark results.

## 37. Fan-Out: System p99 Does Not Equal Single-Dependency p99

An API calls 10 downstream services in parallel and waits for all:

```text
API
 |- DB read 1
 |- DB read 2
 |- ...
 |- DB read 10
```

If each independent call has a 99% probability of finishing within 100 ms:

\[
P(\text{all 10 calls}\le100ms)=0.99^{10}\approx0.904
\]

Under an independence model, only about **90.4%** of API requests have all calls finish below 100 ms.

### 37.1. This Illustration Relies on Assumptions

- Calls must be independent.
- Every call has the same distribution.
- The API waits for all of them.
- Other overhead is excluded.

In practice, calls can be correlated due to shared network/database clusters. When correlated, direct multiplication does not apply.

### 37.2. Ways to Reduce the Tail

- Eliminate unnecessary fan-out.
- Build targeted queries/read models.
- Use bounded parallelism.
- Cache appropriate data.
- Apply deadlines and partial-result policies where business permits.
- Use hedged requests only when safe and budgeted.
- Remove calls off the critical path.

A low p99 on each individual query **does not guarantee low p99 for a fan-out API**.

## 38. Retries Can Worsen p99 or Make It Look “Artificially Good”

Suppose:

```text
Attempt 1: 500 ms -> timeout
Backoff:   100 ms
Attempt 2:  30 ms -> success

User-visible latency ~ 630 ms
```

If dashboards record only `attempt 2 = 30 ms`, p99 looks great while users waited over half a second.

### 38.1. Measure Both Scopes

```text
DB attempt duration histogram
Logical DB call duration histogram (including retries/backoff)
HTTP end-to-end duration histogram
Retry attempts per logical operation
```

Do not combine these histograms as if they belong to the same population.

### 38.2. Retry Amplification

When a cache goes down, if the gateway retries 2x, the app retries 3x, and the driver retries 2x, one intent can spawn many attempts depending on layer coordination.

Blindly increasing retries to “lower error rate” can worsen both p99 and backend load.

### 38.3. Write Timeouts Have Uncertain Outcomes

An `UpdateItem` or MongoDB write can commit before the ACK is lost. Retrying with a new ID can create duplicate business effects. Latency dashboards do not replace idempotency and authoritative outcome lookups.

## 39. Read Percentiles Differ from Write Percentiles

Do not report a single generic “NoSQL p99” line when the workload mixes operation types:

| Operation | Characteristics |
| --- | --- |
| GET point lookup | Mostly key lookup, often cache-sensitive |
| Range query | Depends on partition/index and result size |
| Aggregation | CPU/memory/shard fan-out |
| Insert/Put | Serialization, durability, replication |
| Conditional update | Conflicts and retries |
| Multi-document transaction | Coordination, commit |
| Bulk write | Batch size and partial failures |
| Delete/TTL cleanup | Tombstones, background work |
| CDC projection | Event lag and processing time |

### 39.1. Write Concern Is Crucial

For instance, MongoDB `w:1` and `majority` writes do not share the same ACK/durability contract. Higher p99 for majority writes does not automatically mean the lower-latency option is better; preserve business requirements.

### 39.2. Replica Lag and Freshness Are Separate Metrics

Reading from a fast replica that lags behind authoritative data can violate read-your-writes requirements. SLOs may require both:

```text
p99 read latency <= threshold
freshness/consistency violation <= threshold
```

## 40. Changing Batch Size Can Push Mean and p99 in Opposite Directions

In bulk loading, increasing batch size can:

- Reduce network round trips.
- Improve average throughput.
- Increase per-batch latency.
- Increase tail latency from retries/partial failures.
- Increase memory usage and GC.

### 40.1. State Measurement Units

```text
Latency per batch
Latency per item
Time to acknowledge last item
End-to-end pipeline completion time
```

One 1,000-item batch taking 500 ms yields 2,000 items/s if processed sequentially one batch at a time; it does **not** mean every item experienced 0.5 ms latency.

### 40.2. Report Two Levels

Measure item/s throughput and batch duration histograms; if users wait on individual items, measure per-item end-to-end latency as well.

## 41. Reproducible Load Testing Methodology

A NoSQL benchmark plan should specify:

1. **Objective:** latency, throughput, and correctness SLOs.
2. **Operation mix:** GET, Query, Update, Scan, Transaction.
3. **Dataset:** row/document count, sizes, key distribution, indexes.
4. **Workload arrival:** open-loop/closed-loop, rate, bursts, think time.
5. **Concurrency:** clients, threads, max in-flight.
6. **Topology:** shards/replicas/regions, quorum/read preferences.
7. **Runtime:** Java version, driver, connection pool, GC.
8. **Cache:** warm/cold, HIT ratio, TTL, eviction.
9. **Background load:** compaction, CDC, backup, reindex, bulk ingestion.
10. **Duration:** warmup, steady state, fault phase, recovery.
11. **Measurement:** timer scope, buckets, sampling, outcomes.
12. **Acceptance:** p50/p95/p99, error rate, freshness, resource budgets.
13. **Repetition:** run multiple iterations and report variability.
14. **Evidence:** logs/traces, configs, dataset seed, and metrics source.

### 41.1. Do Not Sacrifice Correctness

Increasing QPS by:

- Skipping conditional checks.
- Lowering read consistency.
- Disabling durability.
- Dropping validation.
- Skipping necessary write ACKs.

can make latency look good while breaking business correctness. Keep the correctness contract fixed when comparing performance.

## 42. Baseline Benchmark and Post-Optimization Comparison

Example structured report:

| Metric | Before | After | Needs Explanation |
| --- | ---: | ---: | --- |
| Achieved completed RPS | 2,000 | 2,000 | Same offered load? |
| p50 | 12 ms | 11 ms | Center |
| p95 | 110 ms | 70 ms | 5% tail |
| p99 | 800 ms | 250 ms | 1% tail |
| Mean | 45 ms | 32 ms | Total time |
| Error rate | 0.5% | 0.4% | Were timeouts excluded? |
| Source QPS | 3,000 | 2,100 | Query/cache behavior |
| Max shard CPU | 95% | 73% | Hotspot |
| Cache HIT | 80% | 88% | Did the mix change? |

Numbers are **illustrative only**; not results from an actual benchmark run.

### 42.1. Required Accompanying Context

```text
Same dataset and key distribution?
Same read/write concern?
Same cache warm state?
Same request arrival and error inclusion?
Same Java/driver/server version?
Same duration and histogram boundaries?
```

Otherwise, “p99 dropped 69%” might simply result from lighter load, higher cache HITs, or dropped timeouts.

## 43. Load Ladder: Finding the Tail Breaking Point

Instead of testing a single RPS, step up load incrementally:

```text
500 -> 1000 -> 1500 -> 2000 -> 2500 -> 3000 RPS
```

At each step, hold long enough to stabilize and record:

```text
Achieved throughput
p50/p95/p99
Error/timeout rate
Queue depth
Pool wait
CPU/IO/throttling
Correctness
```

### 43.1. Knee Point

A curve like this may emerge:

```text
RPS     p50     p95     p99
1000     8ms    20ms    40ms
1500     9ms    30ms    70ms
2000    10ms    50ms   200ms
2500    12ms   200ms  1800ms
```

This illustrates a **latency knee**: p99 spikes sharply as the system nears saturation.

### 43.2. Do Not Treat Peak RPS as Safe Capacity

If 2,500 RPS causes p99=1.8 s and 5% timeouts, SLO-compliant serving capacity is much lower. Reserve headroom for bursts, failover, backups, and rebalancing.

### 43.3. Watch Recovery

A system might absorb 2,500 RPS for a few minutes while queues keep growing, taking a long time to drain after load stops. Benchmarks must observe steady state and recovery.

## 44. Burst Test: p99 Can Degrade Even When Mean Traffic Is Low

A workload:

```text
0-50s:  500 RPS
50-55s: 10,000 RPS
55-60s: 500 RPS
```

The 60-second average may appear moderate, yet the 5-second burst saturates connection pools and DB queues.

### 44.1. Measure Over Short Windows

- 1s/5s p99 around the burst, when sample count suffices.
- Scheduled vs sent requests.
- Max queue depth.
- Source throttling.
- Recovery time.
- Tail latency of requests arriving right after the burst.

### 44.2. Do Not Rely Only on Per-Minute Mean RPS

An average of 1,300 RPS can conceal a 10,000 RPS peak. Capacity planning must account for **arrival peaks and queueing behavior** whenever peaks matter to the business.

## 45. Hot Partition Test: Key Distribution Matters More Than Document Count

Two datasets, both with 10 million records:

**Dataset A:** partition keys uniformly distributed.

**Dataset B:** 60% of requests hit a single partition key or small set of keys.

Mean request latency at low load may look similar, but as load rises, Dataset B triggers a hot partition and p99 explodes.

### 45.1. Tests Must Include Skew

Simulate patterns such as:

```text
Uniform keys
Zipf-like popularity
Single hot key
Large partition
Cross-tenant skew
```

### 45.2. Measure Per Partition/Node

A cluster-average dashboard may show 50% CPU while one shard sits at 99%. Collect per-node max/percentiles, queue/IO, and controlled top-contributor diagnostics.

### 45.3. Avoid Metric Label Explosion

Do not attach raw tenant/key IDs to every histogram. Use bounded Top-N diagnostics or secured sampled traces to analyze hotspots.

## 46. GC, Compaction, Checkpoints, and Tail Latency

NoSQL background work impacts latency:

- LSM compaction.
- WAL/journal flush.
- Checkpoints.
- Garbage collection.
- Index merges.
- Replica catch-up.
- Snapshots/backups.
- Balancing/migrations.
- TTL/tombstone cleanup.

These tasks may slow only a small fraction of requests yet drive p99 way up.

### 46.1. Temporal Correlation

When p99 spikes:

```text
p99 spike 10:05:00
compaction backlog spike 10:05:00
disk write latency spike 10:05:00
```

That is an investigative lead, **not absolute causal proof**. Combine it with query plans, node scope, and controlled experiments.

### 46.2. Do Not Benchmark Only After Compaction Finishes

If production continuously ingests data and compacts frequently, benchmarking only while the system is completely idle will be overly optimistic.

## 47. With Replication and Quorum

In operations requiring responses from multiple replicas, tail latency can be impacted by:

- A slow replica.
- Cross-region network RTT.
- Coordinator/leader congestion.
- Failover/re-election.
- Consistency level.
- Retries/speculative execution.
- Read repair or background sync.

### 47.1. Do Not Trade Correctness for p99

A local-only write ACK may be faster than waiting for multiple replicas, but durability guarantees differ. If the business needs high durability, benchmarks must preserve that guarantee.

### 47.2. Test Failure Modes

Measure p99 under:

```text
Healthy cluster
One replica slow
One replica unavailable
Leader failover
Cross-region latency increase
```

Measure error rates and unknown outcomes concurrently. Success-only percentiles can look fine even when many requests failed.

## 48. Measure Freshness Separately from Latency

An API reading from a cache/replica might respond in 5 ms, yet the data is 30 seconds stale.

If the requirement is “after an update, users must see new data within 2 seconds”, good latency p99 is **not enough**.

Additional metrics:

```text
source-to-projection lag
stale read ratio
max observed version lag
time to converge after write
read-your-writes violations
delete propagation lag
```

### 48.1. Do Not Mix Freshness p99 with Request p99

`request duration p99` and `replication lag p99` measure two distinct distributions with different populations and timestamps. Report them separately and document clock/source-version accuracy.

### 48.2. Money and Authorization Data

A query optimization using an eventual replica to lower p99 can cause incorrect payment or permission-revocation decisions. SLOs must prioritize invariants before speed.

## 49. SLOs: Turning Charts into Verifiable Commitments

Example:

> Over 30 days, at least 99% of `GET /orders/{id}` requests are served within 200 ms without returning an SLO-counted error.

Define:

- In-scope endpoints.
- Observation point (client/gateway/application).
- Which requests are counted.
- “Good” / “bad” events.
- Error handling.
- Time window.
- Sampling/data completeness.
- Associated freshness/consistency level if required by business.

### 49.1. p99 and Good-Event Ratio Are Related but Operate Differently

If the SLO is `duration <= 200ms` for 99% of requests, measuring the good-event ratio directly can be more convenient than interpolating p99 from a histogram.

p99 dashboards show trends, while **counting violations** tracks error budget consumption.

### 49.2. Error Budget Burn Rate

When the bad-event rate spikes, the error budget burns faster than sustainable. Burn-rate alerts over short and long windows are usually more actionable than paging every time p99 ticks up a few milliseconds.

### 49.3. Do Not Promise Strict Per-Second p99

At low traffic, per-second p99 may represent a single observation. SLOs need proper evaluation windows and clear statistical rules.

## 50. Alerting Thresholds Should Not Rely on a Single p99

An alert:

```text
p99 > 500 ms
```

can be noisy at 15 requests/minute, or blind when 30% of requests time out and the timer records only successes.

Consider combining:

```text
Minimum sample count
Good/bad event ratio
Error rate
p99/p95 trend
Pool wait/queue depth
Source saturation
Unknown outcomes
```

### 50.1. Pseudo-Alert Example

```text
IF requests_in_5m >= minimum_sample_count
AND (latency_bad_ratio > SLO_budget_rate
     OR timeout_rate > limit)
FOR defined_duration
THEN alert on-call
```

Exact thresholds must be determined by service SLOs and capacity.

### 50.2. Authorization/Payment Alerts Have Different Priority

A payment or authorization bug can be severe even at low frequency with unchanged p99. Never rely solely on latency alerts to monitor correctness.

## 51. Reading Benchmark Tables with Discipline

When presented with “p99 before 800 ms, after 250 ms”, ask:

1. Same **scope**: end-to-end vs driver/server?
2. Same **workload mix**?
3. Same **actual RPS** or only offered target?
4. Same **dataset size and key distribution**?
5. Same **cache warm state**?
6. Same **consistency/write concern**?
7. Same **number of successes/timeouts**?
8. Same **measurement window**?
9. Same **quantile method/histogram buckets**?
10. Same **driver/server/runtime versions**?
11. Were retries/admission control changed?
12. Are there enough samples and multiple repetitions?
13. How did **resource saturation** change?
14. Were correctness and freshness preserved?
15. Are there source logs/traces explaining the shift?

If an answer is unclear, the p99 report may still serve as a signal, but **not as causal proof**.

## 52. Runbook: p99 Rises While p50 Stays Flat

**Symptom:** `p50=12ms` steady, `p99` climbs from 100 ms to 2 s.

1. Verify sample count and histogram method; rule out aggregation artifacts.
2. Check error/timeout rates and whether errors are excluded from latency.
3. Compare p95/p99 by operation/query fingerprint.
4. Segment by HIT/MISS, region, instance, shard.
5. Check connection pool wait/queue depth.
6. Check retry attempts/backoff and server selection.
7. Check compaction/GC/IO/replication events.
8. Search for hot keys or oversized partitions.
9. Review recent deployments, index/schema, or routing changes.
10. Capture slow traces and query plans.
11. Test controlled mitigations: rate limits, index fixes, pool leak fixes, rollbacks, scaling.
12. Verify both p99 **and** success/correctness after the change.

### 52.1. Do Not Just Raise the Timeout

Increasing API timeout from 2 seconds to 30 seconds may reduce reported timeouts, yet increases queueing, ties up connections longer, and forces users to wait longer. Find the bottleneck and fix retry/admission rules first.

## 53. Runbook: Mean Drops While p99 Rises

**Symptom:** mean drops from 70 ms to 30 ms, p99 jumps from 300 ms to 1,500 ms.

1. Check workload mix: did cache HITs increase?
2. Check slow-path ratio: scans, GSIs, transactions, MISSes.
3. Inspect extreme outliers: timeouts, failovers, GC, compaction.
4. Check bursts and coordinated omission.
5. Separate outcome classes and retries.
6. Compare traffic per tenant tier/region/shard.
7. Determine whether the tail hurts a critical user segment.
8. Pick a tail-reduction fix without improperly weakening consistency.

The system may have sped up many common reads while slowing a rare write path; an aggregated mean cannot substitute for inspecting that path separately.

## 54. Runbook: p99 Looks Great While Error Rate Rises

**Symptom:** successful-read p99 drops from 300 ms to 100 ms, HTTP 5xx rises from 0.1% to 8%.

1. Check whether the timer records failed requests.
2. Inspect gateway timeouts/rejections/circuit-open metrics.
3. Inspect retry budgets and max in-flight limits.
4. Check requests dropped before entering the application.
5. Reconcile offered rate against completed throughput.
6. Evaluate whether overload protection is rejecting too many requests.
7. Report p99 alongside success rate and good-event SLO.
8. Re-test changes under identical load and admission policies.

Do not claim a system got faster simply because it rejects slower requests.

## 55. Percentile and Load-Testing Anti-Patterns

| Misconception / Anti-Pattern | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| “Low mean means everyone is fast” | Outliers/tails are hidden | Check p95/p99/thresholds |
| “p99 is the slowest request” | Remaining 1% can be much slower | Check max/p99.9/counts |
| “p99=100ms guarantees 99% of future requests <100ms” | Samples and distributions shift | State window and uncertainty |
| “A tool giving a different p95 has a bug” | Quantile algorithms differ | Publish nearest-rank/interpolation |
| “20-sample p99 is highly reliable” | Tail has virtually no samples | Report n, wide ranges/repeats |
| “Exclude timeouts from Timer for cleaner data” | Makes p99 look artificially good | Measure terminal outcomes |
| “Timeout = server did not write” | Commit may have succeeded | Unknown outcome and idempotency |
| “Sum span p99s” | Quantiles are non-linear | Measure end-to-end |
| “Average p99 across nodes” | Does not reconstruct combined distribution | Merge histograms/sketches |
| “Weighted average p99 is global p99” | Still wrong | Merge distributions |
| “Watch only cluster average CPU” | Hides hot shards | Per-node/max/queue metrics |
| “p50 is steady so there is no issue” | Tail can still spike | Watch p95/p99 and errors |
| “Higher cache HIT is always good” | Stale/incorrect data | Freshness SLO |
| “Testing 10,000 unique keys covers hot keys” | Different distribution | Skewed/hot-key tests |
| “Closed-loop models all traffic” | Coordinated omission risk | Match workload model |
| “Raising RPS target means generator sent enough” | Generator can saturate | Track offered/sent/completed |
| “One benchmark run is enough” | GC/compaction noise | Repeated runs and metadata |
| “Warm cache benchmark represents cold start” | Different state | Measure cold/warm separately |
| “Client latency equals server execution” | Pool/network/retry overhead | Break down layers |
| “Fast GSI read is enough” | Can be stale | Check consistency/freshness |
| “Lower write concern to improve p99” | Breaks durability invariant | Keep correctness contract |
| “Tracing every request is free” | Overhead/PII risk | Controlled sampling |
| “Histogram p99 is exact to the nanosecond” | Bucket/sketch approximation | State error bounds |
| “SLO only needs p99” | Availability/correctness matter too | Good-event ratio and invariants |
| “p99 rose so increase the pool” | May worsen backend overload | Measure pool wait/server cap |
| “p99 rose so add retries” | Retry storm | Bounded retries/admission |
| “Low p99 with high error rate still wins” | Sample-selection bias | Composite SLO |
| “Hedged requests are free” | Multiplies source load | Budget and policy |
| “Put raw IDs in histogram labels” | Cardinality/PII explosion | Bounded labels |
| “Larger timestamp means later commit” | Clock skew | Revision/log order |

## 56. Practice Exercises

### Exercise 1 — Mean

Data: `10, 10, 10, 10, 60` ms.

**Question:** What is the mean?

**Hint:** Sum 100, divided by 5 → 20 ms.

### Exercise 2 — Median

Same sequence as above.

**Question:** Nearest-rank p50?

**Hint:** 3rd element → 10 ms.

### Exercise 3 — Small-Sample p95

Data: `10, 10, 10, 10, 60` ms.

**Question:** Nearest-rank p95?

**Hint:** `ceil(0.95*5)=5` → 60 ms.

### Exercise 4 — 100 Requests

95 requests at 10 ms, 4 requests at 100 ms, 1 request at 5000 ms.

**Question:** Mean, p95, p99, maximum?

**Hint:** 63.5 ms; 10 ms; 100 ms; 5000 ms.

### Exercise 5 — p99 Is Not Max

99 requests at 20 ms, 1 request at 2000 ms.

**Question:** What is nearest-rank p99?

**Hint:** 99th is 20 ms; max is 2000 ms.

### Exercise 6 — Interpolation

A library reports a p95 different from nearest-rank on 10 samples.

**Question:** Can you conclude the library has a bug?

**Hint:** Not yet. Check quantile definition/interpolation.

### Exercise 7 — Sample Count

An endpoint receives only 30 requests/minute.

**Question:** Why can per-minute p99 swing wildly?

**Hint:** Too few samples for a stable tail estimate; report n and exceedance count.

### Exercise 8 — Success-Only Metric

90 requests succeed quickly, 10 requests time out.

**Question:** Why is p99 of only the 90 successes misleading?

**Hint:** It drops the worst 10% of user experiences.

### Exercise 9 — Unknown Write

An UpdateItem times out after the server commits.

**Question:** Should it be logged as definitely failed?

**Hint:** No; outcome is unknown—use operation ID/lookup.

### Exercise 10 — Aggregating p99

Node A has 100 requests at p99=500 ms; Node B has 100,000 requests at p99=20 ms.

**Question:** Is average p99=260 ms the global p99?

**Hint:** No; quantiles are non-linear.

### Exercise 11 — Weighted p99

The team tries a request-count weighted mean of each node's p99.

**Question:** Is that correct?

**Hint:** Not yet; merge histograms/raw distributions instead.

### Exercise 12 — Histogram

A classic histogram has bucket `le=0.2` containing 990/1000 requests.

**Question:** Does the 200ms threshold meet a 99% SLO if samples/outcomes are properly scoped?

**Hint:** By threshold count, it hits exactly 99%.

### Exercise 13 — Buckets

The SLO is 200 ms, yet buckets only exist at 100 ms and 1,000 ms.

**Question:** Is p99 accurate around 200 ms?

**Hint:** No; add buckets closer to the SLO.

### Exercise 14 — PromQL `le`

Why does `sum by (le, operation)` include `le`?

**Hint:** Classic histograms require bucket upper bounds to compute quantiles.

### Exercise 15 — Layered Latency

Pool wait=700ms, DB server=20ms, serialization=10ms.

**Question:** Does a ~730ms client metric prove the server is slow?

**Hint:** No; pool wait accounts for most of it.

### Exercise 16 — Fan-Out

An API waits for 10 independent services, each responding within 100ms with probability 0.99.

**Question:** What is the probability all 10 are fast?

**Hint:** \(0.99^{10}\approx0.904\).

### Exercise 17 — Coordinated Omission

A load client only sends a new request after the previous one finishes; the server pauses for 3 seconds.

**Question:** Why can p99 be underestimated?

**Hint:** Arrivals that should have occurred during the pause are omitted in closed-loop mode.

### Exercise 18 — Offered Load

Target 5,000 RPS, generator sends only 3,000 RPS.

**Question:** Can you conclude the server handles 5,000 RPS?

**Hint:** No; measure actual sent/completed.

### Exercise 19 — Cold Cache

Baseline warm HIT is 99%, next run cold HIT is 5%.

**Question:** Should you compare p99 directly as a driver change?

**Hint:** No; cache state is a confounding variable.

### Exercise 20 — Hot Partition

Average cluster CPU is 50%, one shard CPU is 100%.

**Question:** Why can p99 increase?

**Hint:** Requests targeting the hot shard queue up despite spare cluster-average capacity.

### Exercise 21 — Cassandra

Two users have vastly different partition sizes; same `LIMIT 100` query.

**Question:** Can they have different tails?

**Hint:** Yes; tombstones/SSTables/partition layout alter cost.

### Exercise 22 — DynamoDB

A GetItem is throttled and the SDK retries twice.

**Question:** Does measuring only the final attempt reflect user-visible latency?

**Hint:** No; total attempts and backoff are required.

### Exercise 23 — Redis

HIT ratio 95%, MISS latency 200ms, HIT 2ms.

**Question:** Why can p99 land in the MISS group?

**Hint:** MISSes are 5%, crossing the 99th percentile boundary of the combined distribution.

### Exercise 24 — Search

Search fans out to 8 shards; one shard takes 400ms.

**Question:** Can coordinator end-to-end latency be affected?

**Hint:** Yes, if the request waits on that shard.

### Exercise 25 — Write Concern

A benchmark lowers consistency/durability to make p99 look nicer.

**Question:** Is that a valid optimization for the same requirements?

**Hint:** No if the correctness contract changed.

### Exercise 26 — Flat p50, Rising p99

p50=10ms stays steady, p99=100ms→1s.

**Question:** Three causes to investigate?

**Hint:** Retries/failover, hot shard, pool wait, compaction/GC, query mix.

### Exercise 27 — Nicer p99, Higher Errors

Success p99 drops from 300 to 80ms, error rate climbs from 1% to 20%.

**Question:** Is the system definitely better?

**Hint:** No; evaluate the user-visible good-event SLO.

### Exercise 28 — Window

A 1-minute incident occurs within 1 hour.

**Question:** Why might hourly p99 hide the spike?

**Hint:** Aggregated data dilutes the distribution depending on traffic mix; inspect short windows and bad-event rates.

### Exercise 29 — Metric Cardinality

A team attaches `orderId` to every Timer.

**Question:** What is the risk?

**Hint:** Time-series explosion; use bounded operation/query fingerprints, keeping IDs in secured traces/logs.

### Exercise 30 — Design an End-to-End Benchmark

A Java Order API uses MongoDB (source), Redis cache, and Elasticsearch (read model). Starts at 2,000 RPS, 80% reads, 20% writes, with a hot-product flash sale.

**Requirement:** Design the workload, distributions, warm/cold phases, histogram buckets, metrics, error treatment, coordinated-omission policy, index/consistency controls, load ladder, failover test, SLO, and p50/p95/p99 report.

**Hint:** Separate HTTP/source/cache/search populations; hold correctness policy constant; use open-loop when arrivals are independent; measure offered/sent/completed, timeouts, source QPS, pool wait, hot shards, freshness, retries, and histogram buckets around SLOs. Repeat runs, verify version/driver/data state, and publish scope.

## 57. Checklist Before Trusting Any p99 Number

- **When does one observation start and end?**
- **Is it measuring client, driver, server, or end-to-end API?**
- **How does the population include successes, timeouts, errors, and cancellations?**
- **Are logical operations distinguished from retry attempts?**
- **Is p99 computed via nearest-rank, interpolation, histogram, or sketch?**
- **Do histogram buckets align with the SLO threshold?**
- **Are sample count and measurement duration sufficient for conclusions?**
- **Is there sampling or coordinated omission?**
- **Does actual sent/completed RPS match the offered workload?**
- **Is the 1m/5m/1h window explicitly stated?**
- **Was it computed erroneously by averaging p99 across nodes?**
- **Are dataset, query shape, and key distribution identical?**
- **Are cache warm/cold/HIT/MISS states comparable?**
- **Are write concern/read concern/consistency preserved?**
- **Are GC, compaction, backup, and failover accounted for?**
- **Do pool wait, queue depth, and server execution have separate metrics?**
- **Is per-shard/hot-partition analysis included?**
- **Are p50/p95/p99 paired with error/timeout rates?**
- **Is there a threshold exceedance/good-event ratio per SLO?**
- **Are freshness and correctness measured separately?**
- **Were runs repeated and run metadata recorded?**
- **Do metric labels have bounded cardinality and leak no PII?**

## 58. Conclusion

**The arithmetic mean only tells you total time divided by sample count; it does not tell you how long users in the tail actually wait.** p50 reflects typical experience, and p95 and p99 illuminate slower request groups, yet percentiles themselves have limits: they depend on sample size, measurement window, estimation algorithm, population choices, and excluded errors.

In NoSQL systems, tail latency can stem from **hot partitions, scatter–gather, cache MISSes, connection pool waits, GC, compaction, quorums, throttling, failovers, and retries**. Pinpointing root causes requires measuring **user-visible duration**, driver/client duration, server diagnostics, source load, and correctness together—not guessing from a single p99 value.

A trustworthy performance report must **state whose p99 it is, under what conditions, over how many samples, by which algorithm, and whether errors are included**. Use histograms/sketches properly, test with realistic workloads, avoid coordinated omission, track error budgets, and uphold business invariants. **The ultimate goal is not polishing the mean or p99, but serving most users quickly, curbing the worst tail, and ensuring data remains accurate under load.**
