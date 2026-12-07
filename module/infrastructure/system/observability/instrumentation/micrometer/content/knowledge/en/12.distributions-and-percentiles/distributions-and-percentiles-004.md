# Limits on Aggregating Precomputed Quantiles Across Tags or Instances

Percentiles are a useful way to describe latency—for example, p95 indicates the time threshold within which roughly 95% of operations complete. However, a p95 value precomputed on each instance or each tag group cannot be summed, averaged, or directly combined to derive the system-wide p95.

In Micrometer, two distribution publishing approaches must be distinguished:

- **Client-side percentile**: each meter computes percentiles from the samples it individually receives and exports those percentile values. This value describes that specific meter/tag set alone and does not retain enough information to reconstruct the original distribution.
- **Percentile histogram**: the meter exports sample counts across buckets. The backend can sum corresponding buckets across multiple tags or instances and then compute percentiles from the combined distribution.

If dashboards require a service-wide p95 or a p95 across multiple instances, a histogram is usually the right choice. If only local percentiles for a single meter are needed, client-side percentiles may suffice, depending on the backend and operational requirements.

## 1. What does a percentile represent?

Suppose you measure the processing time of many requests. After sorting the durations from smallest to largest, the p95 percentile is the value at the position corresponding to 95% of samples having a duration less than or equal to that value.

For example, a p95 of 300 ms means roughly 95% of requests in the sample set under consideration completed in at most 300 ms; the remaining roughly 5% were slower. p50 is the median, and p99 describes the slower tail of the distribution.

Percentiles differ from mean and max:

| Statistic | Meaning | Limitation when read alone |
| --- | --- | --- |
| Mean | Total duration divided by sample count | Can be pulled upward by a few very slow requests. |
| p50 | Median | Does not describe the slow tail well. |
| p95/p99 | Thresholds in the tail of the distribution | Requires knowing the sample set and aggregation method. |
| Max | Largest sample within the statistics scope | Sensitive to a single outlier and can vary with the time window. |

The key point: a percentile is a summary statistic distilled from a set of samples. Retaining only p95 does not mean retaining full information about 100% of measured durations.

## 2. Why can't precomputed percentiles be aggregated directly?

A single percentile contains no information about the number of samples in each region of the distribution. When there are multiple groups, each group's p95 is not enough to compute the p95 of the union of those groups.

For example, suppose there are two instances, each handling 100 requests:

- Instance A: 95 requests take 100 ms, 5 requests take 1,000 ms. p95 is approximately 100 ms.
- Instance B: 95 requests take 400 ms, 5 requests take 2,000 ms. p95 is approximately 400 ms.

Averaging the two p95s gives 250 ms. Yet when combining all 200 requests, the first 95 requests take 100 ms and the next 95 requests take 400 ms; therefore, the p95 of the entire sample set is around 400 ms by nearest-rank ordering. The 250 ms result does not describe the p95 of the combined request set.

Even if you know each instance's p95, you still lack information about:

- How many samples each instance recorded during that interval.
- The distribution of samples below and above p95.
- The shape of the distribution tail and how tightly samples cluster around the percentile.
- The correlation between traffic volume and latency in each group.

Therefore, the following calculations do not produce an accurate aggregated percentile:

- Averaging per-instance p95 values.
- Taking the max or min of per-instance p95 values.
- Summing p95 values across routes or tags.
- Averaging percentiles by instance count without the underlying distribution.

This is not a limitation specific to Micrometer. It is a mathematical property of percentiles: independently computed quantiles cannot be combined into the quantile of the union of datasets solely by operating on those quantile numbers.

## 3. Two ways to publish percentiles in Micrometer

Micrometer provides APIs to request percentiles or histograms on meters that support distribution statistics. Configuration is typically placed directly on the `Timer` or `DistributionSummary` builder.

### 3.1. Client-side percentiles with publishPercentiles

`publishPercentiles(...)` instructs Micrometer to compute the selected percentiles on the application side per meter identity:

```java
import io.micrometer.core.instrument.Timer;

Timer requestTimer = Timer.builder("shop.http.request.duration")
        .description("HTTP request duration")
        .publishPercentiles(0.50, 0.95, 0.99)
        .register(registry);
```

In this example, the application requests p50, p95, and p99 for this meter. If the meter is registered with the tag `route=/orders`, the percentiles reflect samples belonging to that tag set. A meter with `route=/payments` has its own sample set and percentiles.

These values are useful when observing percentiles per individual meter/tag set. However, when each instance runs its own registry, the percentile computed by instance A and the percentile computed by instance B remain two separate statistics. The backend cannot sum or average them to recover the cluster-wide percentile.

### 3.2. Percentile histograms with publishPercentileHistogram

`publishPercentileHistogram()` instructs the meter to export histogram buckets compatible with the registry/backend:

```java
Timer requestTimer = Timer.builder("shop.http.request.duration")
        .description("HTTP request duration")
        .publishPercentileHistogram()
        .register(registry);
```

A histogram holds sample counts across duration buckets. With Prometheus classic histograms, buckets carry the `le` label representing a cumulative upper bound. The backend can sum corresponding bucket counts across instances or tag sets and then compute percentiles on the aggregated distribution.

Histograms therefore preserve more information than a few standalone percentiles. In return, they create more time series and increase memory, scrape, storage, and query costs. Choose the histogram range based on analytical requirements and cardinality budgets.

The same principle applies to `DistributionSummary`. For example, when measuring payload size, `publishPercentiles(...)` provides size percentiles per meter/tag set; `publishPercentileHistogram()` exports size buckets for the backend to aggregate across instances. Keep units and bucket boundaries consistent across instances—for instance, all recording bytes.

### 3.3. Combining percentiles and histograms when needed

Both client-side percentiles and histograms can be configured if both observation approaches are needed:

```java
Timer requestTimer = Timer.builder("shop.http.request.duration")
        .description("HTTP request duration")
        .publishPercentiles(0.50, 0.95, 0.99)
        .publishPercentileHistogram()
        .register(registry);
```

Client-side percentiles provide local statistics per meter. Histograms provide buckets for backend aggregation. Enabling both increases data volume; only do so when dashboards or operational workflows genuinely require both local and aggregated percentiles.

## 4. Aggregating histograms properly

To combine percentiles across multiple instances, sum the counts in matching buckets first, and only then compute the percentile. With classic histograms, each bucket series has an `le` label identifying the bucket boundary.

Suppose two instances both export buckets `le="0.1"`, `le="0.3"`, `le="1.0"`, and `le="+Inf"`. The backend can sum the corresponding counts for each bucket from both instances. The result is a histogram representing the sample set of both instances combined.

The proper processing order:

1. Take the rate of increase or bucket counts over the same time interval.
2. Sum corresponding buckets across the dimensions to merge, while retaining the `le` label.
3. Apply the backend's percentile function to the merged histogram.

Do not compute p95 separately on each instance and then merge the p95 values. Aggregate the histogram first, then compute p95.

### 4.1. Aggregating across all instances and tags

With Prometheus classic histograms, an illustrative query for p95 across all requests in a service:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(shop_http_request_duration_seconds_bucket{job="order-service"}[5m])
  )
)
```

`sum by (le)` merges buckets across multiple instances and other tags, keeping only the `le` bucket label. `histogram_quantile(0.95, ...)` computes p95 on the aggregated histogram.

The metric name in the example is illustrative after the Prometheus registry normalizes name and unit. Confirm the actual name and labels in `/actuator/prometheus` before using the query.

### 4.2. Aggregating by a tag, such as route

If separate p95 values per route are needed while still merging across instances, keep both `le` and the `route` tag in the sum:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(shop_http_request_duration_seconds_bucket{job="order-service"}[5m])
  )
)
```

The result produces one p95 per route, calculated from the histograms of all instances belonging to the service. The route tag name may differ depending on instrumentation, such as `uri`, `path`, or a custom tag. Use the exact exported label name.

### 4.3. Retaining multiple analytical dimensions

You can keep multiple labels when you want to view p95 by route and method:

```promql
histogram_quantile(
  0.95,
  sum by (le, route, method) (
    rate(shop_http_request_duration_seconds_bucket{job="order-service"}[5m])
  )
)
```

Each combination of `route` and `method` forms a separate distribution after buckets are merged across instances. The number of result groups grows with the cardinality of retained labels; do not keep tags with too many values merely for granular dashboards.

## 5. Conditions for meaningful histogram aggregation

Histograms can only be aggregated accurately when the merged series describe the same quantity and have compatible buckets.

Ensure that:

- The same metric name carries the same meaning and unit of measurement.
- Instances use the same bucket configuration or the same required bucket boundaries.
- Tags are normalized consistently, especially `route`, `status`, and `outcome`.
- The same query window and rate/count method are applied to all series.
- Merged groups belong to the same type of operation or are meaningfully comparable.

If one instance exports buckets at 100 ms, 300 ms, and 1 second while another exports only 200 ms, 500 ms, and 2 seconds, summing buckets by the `le` label does not produce a complete distribution on a shared bucket grid. Standardize distribution configuration across instances of the same service and metric.

### 5.1. Buckets and accuracy

Percentiles calculated from histograms are estimates based on buckets, not a recalculation over all raw samples. Accuracy depends on bucket boundaries and how the backend interpolates within the bucket containing the percentile.

The denser the buckets around critical latency regions, the more granular the estimate in that region, though time series count grows. Identify the application's key latency thresholds and pick suitable buckets rather than adding buckets without bound.

### 5.2. Service Level Objectives

Bucket boundaries can be added for SLOs to make it easier to evaluate the ratio of operations completing below a threshold:

```java
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer requestTimer = Timer.builder("shop.http.request.duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1)
        )
        .register(registry);
```

Boundaries at 100 ms, 300 ms, and 1 second help monitor operationally meaningful thresholds. When configuring SLO buckets across instances, keep the configuration identical so aggregation results remain consistent.

## 6. Aggregating across tag values vs. across instances

Two common needs follow the same principle but differ in which dimensions are preserved:

| Need | Client-side percentiles | Histogram |
| --- | --- | --- |
| View p95 separately per route | Can view percentiles of each meter/tag set | Can compute separately by keeping the `route` tag when merging buckets |
| Merge p95 of all routes into service-wide p95 | Cannot merge precomputed p95 values | Merge buckets and omit the `route` tag from `group by` |
| Merge p95 across multiple instances | Cannot merge precomputed p95 values | Merge buckets across instances, then compute percentiles |
| Merge by route across multiple instances | Cannot merge individual percentiles per route/instance | Keep `route` and `le` when merging buckets |
| Keep time series cost low | Usually fewer series than histograms, depending on registry | Creates more bucket series |

When a service-wide p95 is needed, do not average the p95 of each route. Routes have different traffic volumes and different latency distributions; the distribution data must be merged first.

Similarly, if you want the p95 of a tag value across multiple instances, merge the histogram for that tag value across all instances before computing the quantile. Keep the tag in `group by` if you want per-value results; omit the tag from `group by` if you want to merge the values into a single distribution.

## 7. Complete example with Spring Boot and Prometheus

An instrumentation component can register a timer with histograms and SLO buckets:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class HttpOperationMetrics {
    private final Timer requestTimer;

    public HttpOperationMetrics(MeterRegistry registry) {
        this.requestTimer = Timer.builder("shop.http.request.duration")
                .description("Duration of HTTP operations")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1)
                )
                .register(registry);
    }

    public void record(long duration, TimeUnit unit) {
        requestTimer.record(duration, unit);
    }
}
```

In a real application, if you want to break down by route or method, attach tags with finite value sets and normalize them before registering the meter. Instances of the same service must use consistent naming, tag, and distribution configuration conventions.

Prometheus scrapes the metrics endpoint of each instance. A service-wide p95 query can look like:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(shop_http_request_duration_seconds_bucket[5m])
  )
)
```

Query for p95 by route:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(shop_http_request_duration_seconds_bucket[5m])
  )
)
```

These queries illustrate classic histograms. For native histograms or other backends, syntax and aggregation mechanics may differ; use the data format actually exported by your registry.

## 8. Choosing a configuration

Start from the operational question instead of enabling every statistic:

| Question | Recommended configuration | Reason |
| --- | --- | --- |
| Need p95 for a single local meter | `publishPercentiles(0.95)` | Computes the percentile on the application side for that meter. |
| Need service-wide p95 across multiple instances | `publishPercentileHistogram()` | Backend has buckets to aggregate before computing percentiles. |
| Need p95 by route, merged across instances | Histogram and query preserving `le, route` | Sums buckets per route and then computes p95. |
| Need to evaluate a specific SLO threshold | Histogram with `serviceLevelObjectives(...)` | Provides buckets at key boundaries. |
| Need both local p95 and cluster-wide p95 | Can enable both percentiles and histograms | Accepts extra cost to satisfy two distinct needs. |

Consider metric count, tag count, route count, instance count, bucket count, and scrape frequency. A histogram on a high-cardinality metric can generate a large number of time series. Control tags before expanding histograms.

## 9. Common pitfalls when aggregating percentiles

- **Averaging p95 across instances:** the result is not the cluster-wide p95 because individual percentiles do not contain the underlying distribution.
- **Summing p95 across tags:** percentiles are not additive quantities; aggregate buckets or raw samples instead.
- **Using client-side percentiles for service-wide dashboards:** values are computed separately per meter/instance and cannot be accurately merged.
- **Aggregating histograms after computing quantiles:** sum buckets first, then call the percentile function.
- **Dropping the `le` label when summing buckets:** classic histograms require preserving bucket boundaries to compute quantiles.
- **Inconsistent buckets across instances:** incompatible buckets make aggregation results unreliable.
- **Keeping too many tags in `group by`:** results remain fragmented into many groups and do not reflect service-wide p95.
- **Dropping a needed analytical tag:** if p95 per route is wanted, keep `route` in the bucket grouping.
- **Forgetting histogram cost:** bucket count multiplied by tag combinations and instance count inflates time series counts.
- **Summing or averaging percentiles over time:** percentiles of separate time windows do not yield the percentile of the longer combined period either.

## 10. Checklist before building percentile dashboards

- [ ] Determine whether the percentile is needed at the meter, tag-group, instance, or service-wide level.
- [ ] If only local percentiles are needed, clearly define the scope of client-side percentiles.
- [ ] If aggregating across tags or instances is required, configure histogram buckets.
- [ ] Merge corresponding buckets before computing percentiles.
- [ ] Keep `le` in classic histogram queries.
- [ ] Retain tags to analyze and exclude tags to merge from `group by`.
- [ ] Ensure all instances use the same unit and bucket boundaries.
- [ ] Verify actual metric names and labels at the export endpoint.
- [ ] Account for cardinality, bucket, and instance costs.
- [ ] Never average or sum precomputed percentiles to derive an aggregated percentile.

The core limitation to remember is that a precomputed percentile describes only the distribution where it was calculated. To know the p95 across multiple tags or multiple instances, retain distribution data as histogram buckets, sum the corresponding buckets, and only then compute percentiles on the backend. This preserves the information needed for a meaningful aggregated statistic.
