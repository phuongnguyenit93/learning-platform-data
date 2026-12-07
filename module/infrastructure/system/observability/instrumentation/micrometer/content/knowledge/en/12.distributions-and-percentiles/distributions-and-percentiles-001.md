# Meaning of Histograms, Buckets, and p50, p95, or p99 Percentiles

When measuring processing time with a Micrometer `Timer` or measuring a numeric quantity with a `DistributionSummary`, the average value is usually not enough to understand the real-world experience. A service may handle most requests very quickly yet still have a small group of unusually slow requests. Histograms and percentiles describe the distribution of measurements, answering questions such as: how fast do 50% of requests complete, below what threshold do 95% of requests fall, or how much time does the slowest 1% of requests take.

Three concepts need to be distinguished:

- **Histogram**: stores the number of observations falling into value intervals.
- **Bucket**: an interval or boundary used to group observations in a histogram.
- **Percentile**: a quantile of the distribution, such as p50, p95, or p99.

Micrometer can export a histogram so the backend calculates percentiles on aggregated data, or calculate percentiles on the application side and export the percentile values. These two approaches have different characteristics, especially when aggregating metrics across multiple instances.

## 1. Why look at distributions?

Suppose a service processes 100 requests. 95 requests complete in about 100 ms, while the remaining 5 requests take 2 seconds. The average of the whole group is:

$$
\frac{95 \times 100 + 5 \times 2000}{100} = 195 \text{ ms}
$$

The average of 195 ms neither shows that most requests only take 100 ms nor reveals that 5 requests were as slow as 2 seconds. Looking only at the average can hide the slow group of requests.

Percentiles provide a clearer interpretation:

- p50 indicates the value at the middle of the distribution.
- p95 indicates that roughly 95% of observations have a value less than or equal to that threshold.
- p99 indicates that roughly 99% of observations have a value less than or equal to that threshold.

High percentiles such as p95 and p99 are commonly used to monitor tail latency—the latency at the slow tail of the distribution.

## 2. How do histograms and buckets work?

A histogram divides the value range into buckets. Each observation is recorded into the bucket corresponding to its boundary. A histogram does not need to store every individual value; it maintains observation counts across predefined intervals.

For example, a histogram measuring request duration with boundaries at 100 ms, 300 ms, 500 ms, and 1 second:

| Bucket (upper bound) | Observations in individual interval | Meaning |
|---|---:|---|
| up to 100 ms | 60 | 60 requests took no more than 100 ms |
| over 100 to 300 ms | 25 | 25 requests fell in this range |
| over 300 to 500 ms | 10 | 10 requests fell in this range |
| over 500 ms to 1 second | 4 | 4 requests fell in this range |
| over 1 second | 1 | 1 request exceeded 1 second |

There are 100 observations. To calculate the ratio of requests taking no more than 300 ms, add the first two buckets: 60 + 25 = 85 requests, equivalent to 85%.

### Cumulative buckets in Prometheus

Prometheus uses histogram buckets with cumulative values. The `le` (less than or equal) label represents the upper bound; the `le="0.3"` bucket contains all observations with a value less than or equal to 0.3 seconds, including observations belonging to smaller buckets.

From the example above, the cumulative bucket counts are represented as follows:

| Prometheus Bucket | Cumulative observations |
|---|---:|
| `le="0.1"` | 60 |
| `le="0.3"` | 85 |
| `le="0.5"` | 95 |
| `le="1.0"` | 99 |
| `le="+Inf"` | 100 |

The `+Inf` bucket contains all observations and equals the total sample count. In Prometheus, series typically have the `_bucket` suffix, for example `http_server_requests_seconds_bucket`.

Do not sum cumulative buckets together to get a total, because an observation in a smaller bucket has already been counted in every bucket with a larger boundary. To get the number of observations strictly between two boundaries, subtract the two consecutive cumulative buckets.

## 3. What do p50, p95, and p99 mean?

A percentile is a value that a given percentage of observations do not exceed. For request latency:

- **p50 (median):** roughly half of requests have latency not exceeding p50; the other half may be slower.
- **p95:** roughly 95% of requests have latency not exceeding p95; the remaining 5% lie in the slower tail.
- **p99:** roughly 99% of requests have latency not exceeding p99; the remaining 1% are slower.

For example, a dashboard displays:

| Percentile | Latency |
|---|---:|
| p50 | 80 ms |
| p95 | 240 ms |
| p99 | 900 ms |

This can be interpreted as: a typical request has a latency of about 80 ms; 95% of requests complete within about 240 ms; the slowest 1% of requests have latency from roughly 900 ms upward.

A p99 much higher than p95 indicates that the distribution tail may contain a significantly slower group of requests. This is a signal to investigate further using traces, logs, and component metrics such as databases, connection pools, or downstream dependencies.

Percentiles are estimated values derived from a set of observations and a specific calculation method. When using histograms, accuracy depends on bucket placement and the interpolation algorithm between boundaries. Do not interpret p95 as the maximum duration or a guarantee that every request completes within that time.

## 4. How do histograms help estimate percentiles?

A histogram provides observation counts across buckets. The backend uses the bucket distribution to estimate percentile positions.

Suppose there are 100 requests and p95 needs to be found. p95 lies around the 95th observation when latencies are sorted in ascending order. From the cumulative bucket table:

- Up to 300 ms, there are 85 requests.
- Up to 500 ms, there are 95 requests.
- Up to 1 second, there are 99 requests.

Because the 95th observation lies within or at the 500 ms bucket boundary, p95 is estimated near 500 ms. If buckets are wide, the result can be less accurate. If buckets are placed more densely around the region of interest, percentile resolution in that region is better, though the number of buckets and exported data volume also increase.

A histogram does not retain each exact measured duration. It keeps aggregated counts by bucket, so percentiles derived from a histogram are typically approximate values.

## 5. Two ways to publish percentiles in Micrometer

Micrometer supports two main approaches to publishing percentile information:

| Approach | Configuration API | Where percentiles are calculated | Aggregable across instances? |
|---|---|---|---|
| Client-side percentiles | `publishPercentiles(0.5, 0.95, 0.99)` | Inside the application process | Individual percentile values cannot be accurately aggregated |
| Client-side histogram, backend calculation | `publishPercentileHistogram()` | Backend querying the histogram | Yes, if buckets are compatible |

### Client-side percentiles

When using `publishPercentiles(...)`, Micrometer computes quantiles inside each instance and exports the corresponding percentile values. This is convenient when observing a single instance or when local percentiles are needed.

However, percentiles from individual instances cannot be summed or averaged to produce a system-wide percentile. For example:

- Instance A has p95 = 100 ms.
- Instance B has p95 = 900 ms.

The average of the two values is 500 ms, but 500 ms is not the p95 of all requests across A and B. Calculating a system-wide percentile requires aggregable distribution data, such as histogram buckets.

### Client-side histogram

When using `publishPercentileHistogram()`, Micrometer exports buckets suitable for the registry/backend. The backend can sum bucket counts from multiple instances and then compute percentiles over the combined distribution.

This approach is suitable when p95/p99 dashboards are needed at the service, cluster, or region level. Ensure all instances use the same bucket conventions so aggregation is meaningful.

## 6. Configuring a Timer to publish histograms and percentiles

Example using a Timer for request processing latency:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class HttpRequestMetrics {

    private final Timer requestTimer;

    public HttpRequestMetrics(MeterRegistry registry) {
        this.requestTimer = Timer.builder("http.server.request.duration")
            .description("Time spent processing HTTP requests")
            .publishPercentileHistogram()
            .publishPercentiles(0.5, 0.95, 0.99)
            .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofMillis(500),
                Duration.ofSeconds(1)
            )
            .minimumExpectedValue(Duration.ofMillis(1))
            .maximumExpectedValue(Duration.ofSeconds(10))
            .register(registry);
    }

    public void record(Runnable requestHandler) {
        requestTimer.record(requestHandler);
    }
}
```

Configuration options explained:

- `publishPercentileHistogram()`: enables histogram buckets so the backend can compute percentiles.
- `publishPercentiles(...)`: instructs Micrometer to compute and export percentiles on the application side.
- `serviceLevelObjectives(...)`: adds specific bucket boundaries tied to monitored service thresholds.
- `minimumExpectedValue(...)` and `maximumExpectedValue(...)`: bound the histogram value range to match operation characteristics and storage cost.

You do not necessarily have to enable both histograms and client-side percentiles at the same time. If aggregated percentiles across multiple instances are needed, a histogram is usually the right choice. If only local percentiles are needed, consider `publishPercentiles(...)`. SLO buckets are useful when measuring the ratio of requests meeting a specific threshold.

### Configuration via Spring Boot

With Spring Boot Actuator and Micrometer, distributions can be configured by meter name in `application.yml`:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      percentiles:
        http.server.requests: 0.5, 0.95, 0.99
      slo:
        http.server.requests: 100ms, 300ms, 500ms, 1s
```

The meter name must match the meter registered by the application or auto-instrumentation. For default HTTP server metrics, `http.server.requests` is typically the Micrometer meter name before the registry converts it to the backend's naming convention.

Configuring histograms and percentiles can increase the number of time series. Enable them only for meters that genuinely require distribution analysis.

## 7. Configuring DistributionSummary

Histograms and percentiles are also useful for non-time quantities, such as payload size or the number of records in a batch.

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class PayloadMetrics {

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary
            .builder("message.payload.size")
            .baseUnit("bytes")
            .description("Message payload size in bytes")
            .publishPercentileHistogram()
            .publishPercentiles(0.5, 0.95, 0.99)
            .serviceLevelObjectives(
                1024,
                10_240,
                102_400,
                1_048_576
            )
            .register(registry);
    }

    public void recordPayload(byte[] payload) {
        payloadSize.record(payload.length);
    }
}
```

Here, the p95 of `message.payload.size` represents the size that 95% of recorded payloads do not exceed. For `Timer`, the unit is time; for `DistributionSummary`, the unit depends on the quantity recorded by the application.

Choose a consistent unit, set an appropriate `baseUnit`, and clearly document what each sample represents. Do not mix bytes with kilobytes or item counts with storage size within the same metric.

## 8. Computing p95/p99 from histograms using PromQL

With Prometheus classic histograms, each bucket is exported as a series with the `_bucket` suffix and the `le` label. The `histogram_quantile` function estimates percentiles from these buckets.

Example computing latency p95 across all instances of a service:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Meaning:

1. `rate(...[5m])` calculates the rate of increase of observations in each bucket over a 5-minute window.
2. `sum by (le)(...)` sums corresponding buckets across instances while preserving the `le` boundary label.
3. `histogram_quantile(0.95, ...)` estimates p95 from the aggregated histogram.

To keep a breakdown by service, group by both `service` and `le`:

```promql
histogram_quantile(
  0.99,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

To calculate p50 or p99, change the percentile argument to `0.50` or `0.99`, respectively.

Do not compute system-wide p95 by averaging per-instance p95 values. Sum the buckets first and then call `histogram_quantile`. This preserves the combined distribution of observations.

The exact metric name depends on the Prometheus registry naming convention and the meter in use. Inspect the metrics endpoint to confirm exact series names, tags, and units before saving queries to a dashboard.

## 9. Measuring SLO compliance ratio using buckets

A histogram can be configured with additional buckets at SLO thresholds. For example, requiring 95% of requests to complete within 300 ms. With the `le="0.3"` bucket, Prometheus can calculate the ratio of requests taking no more than 300 ms:

```promql
sum(
  rate(http_server_requests_seconds_bucket{le="0.3"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count[5m])
)
```

The result is the fraction of observations within the 5-minute window having a duration less than or equal to 300 ms. Multiply by 100 to express it as a percentage.

To break down by service, add `by (service)` to both the numerator and denominator:

```promql
sum by (service) (
  rate(http_server_requests_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

SLO buckets allow direct measurement of the compliance rate against a defined boundary. This is often easier to interpret than looking at p95 alone: an SLO can explicitly specify the percentage of requests that must stay below a latency threshold over a time window.

## 10. Choosing buckets and balancing accuracy vs. cost

Bucket count and placement affect both percentile accuracy and metrics cost.

- **Buckets too wide:** percentiles are estimated less accurately in regions with many observations.
- **Buckets too dense:** increases time series count, memory, scrape traffic, and query cost.
- **Buckets not covering the region of interest:** makes tail percentiles or SLO threshold analysis difficult to estimate.
- **Inconsistent buckets across instances:** makes histogram aggregation difficult if instances do not export the same boundaries.
- **Inappropriate min/max bounds:** values outside the configured range may not have the desired resolution in the histogram.

Place buckets around operationally meaningful latencies or values. For an API needing p95 at 300 ms, there should be a bucket at or near 300 ms. For batch operations that can take minutes, buckets in a longer time range are needed rather than only small buckets meant for HTTP requests.

Micrometer can generate histogram buckets based on value range and meter configuration. Adding SLO buckets anchors business-meaningful boundaries. Inspect the time series count after enabling histograms, especially when the meter has multiple tags.

## 11. Time windows and the meaning of percentiles

Percentiles do not necessarily represent the entire history since application startup. For client-side percentiles, Micrometer uses a time-windowed statistical structure; results depend on the distribution statistics expiry and buffer length configuration.

For histograms stored on the backend, the window is determined by the query. For example:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This query reflects the request distribution over the 5-minute interval computed by `rate`. Changing it to `[1h]` makes p95 describe the trend over a longer window and be less sensitive to short spikes.

When comparing p95 across dashboards or reports, use the same time window and aggregation method. Otherwise, two percentile values may differ due to observation scope rather than an actual performance change in the system.

## 12. Cardinality and histogram impact

Every bucket is exported for each combination of metric name and tags. If a Timer has 10 tag combinations and the histogram exports 20 buckets, the number of time series increases significantly compared to exporting only count and total time. Adding client-side percentiles also creates additional series for each enabled percentile.

To control cardinality:

- Use tags with bounded value sets such as method, status group, service, or region.
- Avoid request ID, user ID, full URLs with dynamic IDs, and exception messages.
- Enable histograms only on meters that require distribution analysis.
- Choose bucket counts and SLO boundaries based on operational questions.
- Monitor time series counts before and after enabling histograms.
- Keep naming, tag, and bucket conventions consistent across instances.

Histograms provide valuable data, but they are not free. Bucket and tag design should be weighed alongside backend storage and query costs.

## 13. Common misconceptions

| Misconception | Reality |
|---|---|
| p95 means 95% of requests have latency equal to p95 | Roughly 95% of observations do not exceed the p95 value |
| p99 is the maximum latency | 1% of observations can be slower than p99 |
| Averaging per-instance p95 gives the system-wide p95 | Histogram buckets must be aggregated first, then percentiles calculated |
| Bucket `le="0.3"` only holds observations from the previous bucket up to 300 ms | Prometheus buckets are cumulative, containing all observations not exceeding 300 ms |
| Histograms store every original value | Histograms store counts per bucket, not a log of individual observations |
| More buckets are always better | Many buckets improve accuracy in some regions but also increase cardinality and cost |
| Client-side percentiles can be summed across instances | Local percentiles cannot be accurately aggregated into a global percentile |
| p95 keeps the same meaning when changing the time window | A 5-minute window and a 1-hour window can reflect very different distributions |

## 14. Histogram and percentile implementation checklist

- [ ] Identify whether the quantity to analyze is time or a numeric value.
- [ ] Choose `Timer` for durations and `DistributionSummary` for other numeric quantities.
- [ ] Determine which operational questions p50, p95, or p99 serve.
- [ ] Choose between client-side percentiles and backend-computed histograms.
- [ ] If aggregating across multiple instances is needed, prefer aggregable histogram buckets.
- [ ] Set SLO buckets at important business thresholds.
- [ ] Choose min/max and buckets suited to the actual value range.
- [ ] Confirm series names and units after registry export.
- [ ] Use `histogram_quantile` on aggregated buckets instead of averaging per-instance percentiles.
- [ ] Use consistent time windows when comparing percentiles.
- [ ] Control tags and bucket counts to limit cardinality.
- [ ] Verify dashboards and alerts with representative data before operational use.

Histograms, buckets, and percentiles turn a stream of individual measurements into analyzable distribution information. p50 describes the middle region, while p95 and p99 reveal the slow tail; buckets provide the data backends need to estimate quantiles and calculate SLO compliance rates. When multi-instance aggregation is required, export histograms and compute percentiles after summing buckets. Choose bucket boundaries and tags deliberately to balance accuracy against operational cost.

## References

- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — how to configure percentiles, histograms, and SLO buckets.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — duration distributions, histograms, and percentiles for Timers.
- [Micrometer Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html) — distributions of non-duration numeric values.
- [Prometheus Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — how to read buckets, compute quantiles, and aggregate histograms across instances.
