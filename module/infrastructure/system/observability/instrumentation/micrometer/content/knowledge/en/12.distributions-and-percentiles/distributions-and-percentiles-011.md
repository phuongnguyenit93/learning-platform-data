# Verifying Distributions with Skewed Data and Tail Values

The average does not fully describe a long-tailed distribution. In a Java application, most requests may finish quickly while a small fraction takes tens or hundreds of times longer. Looking only at the mean can hide rare slow cases; looking only at the maximum can cause a single sample to make assessments overly volatile.

Micrometer provides histograms and percentiles on `Timer` or `DistributionSummary` to observe distribution shape. A good verification method is using a dataset with known skew, computing expected statistics, recording the same data into a meter, and comparing snapshot results or backend queries. Distinguish percentiles computed within each JVM from histograms that can be aggregated across multiple instances.

## Why verify the tail?

Distributions of processing time or data size are typically asymmetric. Most observations cluster at the low end, while a few very large values stretch out the right tail. For example, most requests respond in a few milliseconds, yet some requests wait on a database, retry a downstream dependency, or handle a large payload.

Different statistics answer different questions:

| Statistic | Question | Limitation when used alone |
|---|---|---|
| Mean (average) | What is total quantity divided by observation count? | Pulled upward by extreme values and does not show the typical level |
| Median (p50) | Below what level do half of observations fall? | Does not reflect how slow the small tail group is |
| p90 / p95 | What level do 90% / 95% of observations not exceed? | Can miss a very small yet very slow group |
| p99 / p99.9 | What level do nearly all observations not exceed? | Requires sufficient samples and appropriate histogram resolution |
| Max | What is the largest observation? | Very sensitive to a single outlier and reveals no frequency |

Do not treat p99 as the duration of the slowest request. If p99 is 500 ms, roughly 99% of observations in the examined dataset and window do not exceed approximately that level; the remainder can be substantially higher.

## Creating a skewed dataset with expected results

A synthetic dataset with clear structure enables verification without depending on random load. Consider 1,000 executions:

- 900 executions take 10 ms.
- 80 executions take 50 ms.
- 20 executions take 2,000 ms.

Sorted in ascending order, the p50, p90, p95, and p99 positions yield the following expected results using nearest-rank:

| Statistic | Expected value | Interpretation |
|---|---:|---|
| p50 | 10 ms | Most requests are very fast |
| p90 | 10 ms | 90% of requests take no more than 10 ms |
| p95 | 50 ms | The p95 mark lies within the 50 ms observation group; roughly 2% of samples are higher |
| p99 | 2,000 ms | The slow 2% group enters the tail |
| Max | 2,000 ms | Largest value in the set |
| Mean | 53 ms | Total time 53,000 ms divided by 1,000 executions |

Under the nearest-rank definition, percentile `p` takes the element at position ⌈p × n⌉ in the sorted sequence. Libraries and systems may use different interpolation or estimation algorithms, so histogram-derived percentiles may not equal the exact values in the table. This dataset primarily helps confirm that p50 is low, p95 is higher, and p99 captures the slow tail group.

The 53 ms mean is much larger than the 10 ms median because the 20 two-second executions contribute 40,000 ms to total time. Reporting only the median makes the slow group nearly invisible; reporting only the mean leaves readers unaware that most requests still complete in 10 ms.

## Recording distributions with Timer

`Timer` is suited for durations. You can instruct Micrometer to export in-process computed percentiles via `publishPercentiles(...)`, histogram buckets via `publishPercentileHistogram()`, or both if clearly needed:

```java
import java.time.Duration;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class RequestMetrics {
    private final Timer requestDuration;

    public RequestMetrics(MeterRegistry registry) {
        this.requestDuration = Timer.builder("http.server.request.duration")
                .description("HTTP request processing duration")
                .publishPercentiles(0.50, 0.90, 0.95, 0.99)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(2))
                .register(registry);
    }

    public void record(Duration duration) {
        requestDuration.record(duration);
    }
}
```

Passed percentiles lie between 0 and 1: `0.99` is p99. `serviceLevelObjectives(...)` adds key boundaries for checking concrete thresholds. Histograms support backend percentile calculation from merged data; client-side percentiles provide a per-meter view in each process. Configuring many buckets and tag combinations increases series counts, so enable only statistics actually needed.

To measure a block of code directly, use `Timer.record(...)` or `Timer.Sample`. Example:

```java
requestDuration.record(() -> controller.handle(request));
```

If tags must be selected based on the outcome after the operation finishes, use `Timer.Sample` and stop it on a timer with the appropriate `outcome` tag. Never put request ID or URLs containing resource IDs into tags when analyzing the tail.

## Recording non-time distributions

`DistributionSummary` is used for values such as payload size, batch record count, or bytes read. Percentile and histogram configuration resembles `Timer`, except values must be normalized to a single unit:

```java
DistributionSummary payloadSize = DistributionSummary.builder("http.request.payload.size")
        .baseUnit("bytes")
        .publishPercentiles(0.50, 0.95, 0.99)
        .publishPercentileHistogram()
        .serviceLevelObjectives(1_024, 10_240, 102_400)
        .register(registry);

payloadSize.record(requestBody.length);
```

In this example, `requestBody.length` and SLOs all use bytes. If a data source reports KiB or MiB, convert before recording. Do not record bytes and record counts into the same summary merely because both are numbers.

For long-tailed payloads, p99 can help spot a group of very large requests causing memory or network pressure. However, percentiles do not replace maximum size limits; monitor threshold-breach counts additionally via SLO buckets or dedicated counter metrics.

## Verifying data with HistogramSnapshot

For client-side percentiles, `takeSnapshot()` lets you inspect the percentiles currently published by the meter. The following example records the skewed dataset above into a timer:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.HistogramSnapshot;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.distribution.ValueAtPercentile;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
Timer timer = Timer.builder("test.request.duration")
        .publishPercentiles(0.50, 0.90, 0.95, 0.99)
        .register(registry);

for (int i = 0; i < 900; i++) {
    timer.record(10, TimeUnit.MILLISECONDS);
}
for (int i = 0; i < 80; i++) {
    timer.record(50, TimeUnit.MILLISECONDS);
}
for (int i = 0; i < 20; i++) {
    timer.record(2_000, TimeUnit.MILLISECONDS);
}

HistogramSnapshot snapshot = timer.takeSnapshot();
assertThat(snapshot.count()).isEqualTo(1_000);
assertThat(snapshot.total(TimeUnit.MILLISECONDS)).isEqualTo(53_000);

for (ValueAtPercentile value : snapshot.percentileValues()) {
    System.out.printf("p%.0f = %.2f ms%n",
            value.percentile() * 100,
            value.value(TimeUnit.MILLISECONDS));
}

registry.close();
```

Checking `count` and `total` confirms all samples were recorded. Percentile values in the snapshot are estimates per the histogram configuration and registry implementation; avoid writing tests that require every backend to return exact milliseconds matching raw data. Instead, verify all requested percentiles are present, ordering is sensible, and p99 captures the slow group.

Example directional assertions:

```java
ValueAtPercentile p50 = findPercentile(snapshot, 0.50);
ValueAtPercentile p95 = findPercentile(snapshot, 0.95);
ValueAtPercentile p99 = findPercentile(snapshot, 0.99);

assertThat(p50.value(TimeUnit.MILLISECONDS)).isLessThan(50);
assertThat(p95.value(TimeUnit.MILLISECONDS)).isGreaterThanOrEqualTo(10);
assertThat(p99.value(TimeUnit.MILLISECONDS)).isGreaterThan(p95.value(TimeUnit.MILLISECONDS));
```

`findPercentile(...)` is a test helper locating the entry with the matching percentile in `snapshot.percentileValues()`. Write the helper with comparison tolerances appropriate to the histogram configuration. If using `SimpleMeterRegistry` only to check count and total, verify histograms on the target registry/backend in a separate integration test.

## Client-side percentiles vs. aggregable histograms

This distinction is critical when a service runs multiple instances:

- **Client-side percentiles:** Micrometer computes p50, p95, or p99 inside each JVM and exports those values. Per-instance percentiles cannot be summed or averaged to form a service-wide percentile.
- **Histogram buckets:** each instance exports counts across the same bucket boundaries. The backend can sum corresponding buckets and then compute percentiles over the combined distribution.

Suppose instance A handles 10,000 fast requests and instance B handles 100 slow requests. Each instance's p95 cannot be unweighted-averaged into a cluster-wide p95. Even a weighted average of percentiles cannot reconstruct the percentile of the combined distribution. Aggregable histogram data or raw sample data is required to calculate overall percentiles.

When using Prometheus classic histograms, a per-service p99 query looks like:

```promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

The query computes the rate of increase for each bucket over a 5-minute window, sums instances by `service`, and then estimates p99 from the merged distribution. The illustrative metric name depends on meter name, unit, and Prometheus registry normalization rules; cross-check the live exposition endpoint.

## Measuring the fraction of observations in the tail

A percentile returns a boundary of the distribution. A useful complementary question is what percentage of requests exceed a specific threshold, such as 1 second. With a histogram having bucket `le="1.0"` and total `_count`, the ratio exceeding 1 second can be calculated as:

```promql
1 - (
  sum by (service) (
    rate(http_server_request_duration_seconds_bucket{le="1.0"}[5m])
  )
  /
  sum by (service) (
    rate(http_server_request_duration_seconds_count[5m])
  )
)
```

The `le="1.0"` bucket holds observations less than or equal to 1 second. Subtracting the in-bucket fraction from 1 gives the fraction of observations greater than 1 second. Results lie between 0 and 1 when valid samples exist; multiply by 100 to display percentages. If no requests arrive in the window, the denominator is zero or the series is absent; dashboards and alerts must handle missing data explicitly.

For payloads, a similar approach with byte buckets shows the fraction of requests exceeding 100 KiB. This is often a more actionable signal than a single percentile when the operational goal is enforcing size limits.

## Checking tail data quality

A percentile is meaningful only with enough observations in the window. With only 20 requests, p99 virtually represents the extreme sample and shifts sharply when a single sample is added. At low traffic, examine sample count, window duration, and trend stability together.

Points to check:

1. **Skew:** a mean much larger than the median can signal a right-skewed distribution; confirm via p90, p95, and p99.
2. **Tail span:** the gap between p95 and p99 indicates how steeply the tail climbs.
3. **Threshold breach rate:** calculate the percentage of requests exceeding a concrete operational boundary.
4. **Sample count:** check count or request rate to see whether percentiles have enough data.
5. **Grouping:** slice by route template, method, or region with finite value sets to pinpoint which group drives tail latency.
6. **Timing:** compare multiple windows and versions to identify whether the tail grew due to load, a deployment, or a dependency.

Do not group by request ID, user ID, or full URL to hunt the tail. Use traces and logs with correlation IDs to investigate individual requests; metrics should keep only low-cardinality analytical dimensions.

## Common misreadings

| Misreading | Why it is wrong | Proper interpretation |
|---|---|---|
| Low mean means no slow requests | A small tail group can be hidden by the mean | Also inspect p95, p99, and breach ratio |
| p99 is the slowest request | Roughly 1% of observations lie above p99 | Use `max` for extremes, combined with tail ratio for frequency |
| Averaging per-instance p99 | Percentiles are not additive | Merge histogram buckets, then compute quantiles on the backend |
| Rising p99 means all requests slowed down | Only the tail may have shifted | Compare p50, p95, p99, and count |
| p99 is stable at very low traffic | Few samples make percentiles noisy or meaningless | Apply minimum sample conditions and check longer windows |
| Enabling histograms is free | Every bucket multiplies by tag and instance | Constrain buckets and tags to real needs |

## Verification checklist

- [ ] Have a skewed dataset with known tail values.
- [ ] Computed expected count, total, and mean from raw data.
- [ ] Compared median, p90, p95, p99, and max instead of looking only at mean.
- [ ] Percentiles configured properly in `publishPercentiles(...)` when client-side metrics are needed.
- [ ] Histograms enabled when aggregating percentiles across multiple instances.
- [ ] Verified actual buckets or snapshots with tolerances suited to estimation algorithms.
- [ ] Verified `Timer` or `DistributionSummary` units before interpreting values.
- [ ] Tail queries use the same window and metric scope in both numerator and denominator.
- [ ] Handled missing data or very low sample counts.
- [ ] Grouping tags have low cardinality; traces/logs are used to investigate individual requests.

Verifying distributions requires inspecting both the typical region and the tail. A skewed dataset with expected results confirms whether instrumentation and queries detect the slow group; histograms allow combining data across multiple instances, while client-side percentiles suit per-process observation. Combining p50, p95, p99, max, sample count, and threshold-breach ratios gives dashboards a far clearer view of the tail than a single average.
