# Aggregation Limitations When Configuring Application-Computed Percentiles

When measuring latency or size distributions with Micrometer, you can choose to have the application compute percentiles itself or export histograms for the receiving system to compute percentiles. These two approaches are not equivalent. Application-computed percentiles describe only the local distribution of an individual meter ID; the backend cannot combine p95 or p99 values across multiple instances or tag groups to produce an accurate service-wide percentile.

With OTLP, this difference also affects the exported data point type. If only publishPercentiles is configured, OtlpMeterRegistry exports an OTLP Summary containing percentiles computed within the process. Summary is a legacy data type in OpenTelemetry Metrics and is not recommended for new applications. When histograms or SLOs are configured, the OTLP registry prefers Histogram or Exponential Histogram so the backend can aggregate buckets before computing percentiles.

This lesson explains the aggregation limitations of local percentiles, how OtlpMeterRegistry maps distribution settings to OTLP data points, and how to choose an appropriate histogram when cluster-wide p95/p99 visibility is needed.

## Objectives

After this lesson, you will be able to:

- Explain how application-computed percentiles are calculated separately per meter ID.
- Understand why you cannot average or sum p95/p99 across instances to obtain a cluster-wide percentile.
- Distinguish OTLP Summary from Histogram and Exponential Histogram.
- Predict the OTLP data point type from publishPercentiles, publishPercentileHistogram, and SLOs.
- Choose histograms when percentiles must be aggregated across instances or tag dimensions.
- Configure the OTLP registry and distribution properties in Spring Boot.
- Inspect data points and queries after metrics pass through the collector.

## Two Ways to Collect Percentiles in Micrometer

Timer and DistributionSummary support two common ways to observe distributions:

| Approach | What does Micrometer do? | What does the backend receive? | Aggregation capability |
|---|---|---|---|
| Application-computed percentiles | Computes approximate percentiles in-process for each meter ID | Pre-computed percentile values | Cannot aggregate percentiles across tags or instances |
| Percentile histogram | Accumulates observations into a histogram and exports buckets | Counts for each bucket | Can aggregate buckets and then compute percentiles at the backend |

A meter ID is identified by its name and tag set. Therefore, application-computed percentiles for http.server.requests with route=/orders and route=/checkout are two separate results. Likewise, each process maintains its own local histogram and local percentiles.

~~~mermaid
flowchart TD
    A[Request observations] --> B[Process A]
    A --> C[Process B]
    B --> D[Percentile A p95]
    C --> E[Percentile B p95]
    D --> F[Cannot merge p95 directly]
    E --> F
    B --> G[Histogram buckets A]
    C --> H[Histogram buckets B]
    G --> I[Sum buckets by boundary]
    H --> I
    I --> J[Compute cluster-wide p95]
~~~

Histograms preserve distribution information in the form of value intervals. When instances share the same bucket boundaries and metric semantics, the backend can sum the observation counts in each bucket and estimate percentiles over the merged distribution.

## Why Cannot Local Percentiles Be Aggregated?

A percentile is a rank-order statistic, not an additive quantity. Suppose two instances have different request counts and different latencies:

| Instance | Request count | Illustrative local p95 |
|---|---:|---:|
| A | 10,000 | 120 ms |
| B | 1,000 | 900 ms |

You cannot average 120 ms and 900 ms to conclude the cluster-wide p95 is 510 ms. Nor can you take the max of the two p95 values and call that the cluster-wide p95. Such calculations ignore sample counts and where individual observations fall within the distribution.

To compute a cluster-wide percentile, you need sufficient information about the distribution of observations from all instances. A few pre-computed percentiles do not contain enough information to reconstruct the original distribution. Histogram buckets provide an additive structure, even though percentiles calculated from histograms remain approximations bounded by bucket width.

This limitation also applies when aggregating along tag dimensions. If each route has its own p95, you cannot average per-route p95s to obtain the p95 across all requests. If you need to query both p95 by route and service-wide p95, export histograms and aggregate buckets over each desired grouping.

## What Does Configuring publishPercentiles Mean?

Example creating a timer that exports only application-computed p50, p95, and p99:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
    .tag("service", "checkout")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(registry);
~~~

Micrometer computes approximate percentiles in-process for this meter ID. The values may be exported as separate series or data points depending on the registry. When another process has the same metric and tags, it computes its own percentiles separately. The backend can display each result individually, but cannot merge them into an accurate percentile for all requests.

Local percentiles also depend on in-application distribution settings such as percentilePrecision, expiry, and bufferLength. Higher precision can improve accuracy of the internal histogram structure at the cost of more memory. Distribution statistics use time windows that rotate according to expiry and buffer length; thus, they do not store every observation since process startup.

Local percentiles remain useful when:

- You only need to observe each instance individually.
- The backend does not support computing percentiles from histograms.
- You want to diagnose differences between processes.
- It is acceptable for each percentile series to represent one meter ID and one process.

Do not choose this approach if the primary requirement is a p95/p99 that can be aggregated by service, region, route, or cluster-wide.

## How OTLP Represents Timer and DistributionSummary

OTLP Metrics has multiple data point types. For Micrometer's OTLP registry, the types relevant to this lesson include:

| OTLP data point | Mappable Micrometer meters | Primary meaning |
|---|---|---|
| Summary | Timer, DistributionSummary, LongTaskTimer | Count, sum, and application-computed percentiles when configured accordingly |
| Histogram | Timer, DistributionSummary, LongTaskTimer, FunctionTimer | Count, sum, and explicit buckets; FunctionTimer has only sum and count |
| Exponential Histogram | Timer, DistributionSummary | Exponentially scaled buckets, mergeable at the backend |

For Timer and DistributionSummary, OtlpMeterRegistry prioritizes Histogram data points. When only publishPercentiles is configured, the registry may export Summary data points containing pre-computed percentiles. OTLP Summary is considered legacy in OpenTelemetry Metrics and is not recommended for new applications; this data point type also lacks min/max.

This means Micrometer distribution settings do not merely decide which statistics are calculated in-process. They also determine which data point type the OTLP registry sends.

## Percentile Configuration Matrix and OTLP Data Points

With the current OtlpMeterRegistry, the following matrix applies:

| Meter configuration | Selected OTLP data point |
|---|---|
| No percentile or histogram configured | Histogram |
| publishPercentiles only | Summary |
| publishPercentileHistogram only | Histogram or Exponential Histogram |
| serviceLevelObjectives only | Histogram |
| publishPercentiles with publishPercentileHistogram | Histogram or Exponential Histogram |
| publishPercentiles with serviceLevelObjectives | Histogram |

When publishPercentiles is enabled alongside publishPercentileHistogram or serviceLevelObjectives, Histogram takes precedence and pre-computed percentiles are not generated separately. Do not enable both assuming OTLP will send Summary and Histogram simultaneously for the same meter.

Whether Histogram or Exponential Histogram is chosen is governed by OtlpConfig's histogramFlavor and histogramFlavorPerMeter. If using Exponential Histogram, maxScale caps the scale and maxBuckets caps the bucket count; maxBucketsPerMeter allows setting per-meter-name limits.

Exponential Histogram does not support custom SLO boundaries. When serviceLevelObjectives is configured, the OTLP registry uses an explicit bucket Histogram to represent those boundaries.

## Example: Application-Computed Percentiles Only

This example requests p50, p95, and p99 on the application side:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
    .description("HTTP request processing duration")
    .tag("route", "/orders/{id}")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(registry);
~~~

With OtlpMeterRegistry, configuring publishPercentiles alone causes the meter to be exported as an OTLP Summary. The percentiles are local results for that meter ID on the current process. If there are 8 replicas, the backend receives local results from those replicas; there is no valid mathematical operation to merge eight p95s into a service-wide p95.

Summary data points do not include min/max. If dashboards need min/max or the backend needs to calculate percentiles from merged data, switch to histogram configuration.

## Example: Exporting Histograms for Percentile Aggregation

When cluster-wide p95/p99 is needed, enable percentile histograms:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
    .description("HTTP request processing duration")
    .tag("route", "/orders/{id}")
    .publishPercentileHistogram()
    .register(registry);
~~~

The OTLP registry exports Histogram or Exponential Histogram depending on configuration. The backend can sum buckets across instances sharing the same metric and boundaries, then estimate percentiles on the combined distribution.

If you want to enforce SLO thresholds, declare serviceLevelObjectives:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
    .tag("route", "/orders/{id}")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

When SLO boundaries are configured, the registry must use an explicit bucket Histogram to preserve custom boundaries. These buckets help answer questions such as "what percentage of requests completed within 300 ms?" and can also be aggregated across instances.

## Example: OTLP Configuration in Spring Boot

When using Spring Boot Actuator and the Micrometer OTLP registry, you can configure the endpoint and resource attributes in application.yml:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: "http://otel-collector:4318/v1/metrics"
        step: 30s
        aggregation-temporality: cumulative
        resource-attributes:
          service.name: checkout
          deployment.environment: production
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,1s
~~~

In the example, histograms are enabled and have SLO boundaries. The OTLP registry exports Histogram; the backend or collector can aggregate buckets to compute percentiles across multiple instances. Do not declare percentiles if the goal is solely aggregated percentiles from histograms.

If you configure only percentiles without enabling histograms or SLOs, the OTLP registry selects the Summary data point. Example:

~~~yaml
management:
  metrics:
    distribution:
      percentiles:
        http.server.requests: 0.5,0.95,0.99
~~~

This selects local percentiles. When percentiles-histogram or SLO is added for the same meter, the OTLP registry prioritizes Histogram and does not emit pre-computed percentiles.

Other export properties such as step, batch-size, compression, headers, and resource-attributes affect publish cadence, batch size, compression, authentication, and service identity. They do not turn local percentiles into aggregatable percentiles.

## Computing Percentiles at the Backend from Histograms

When the backend receives histograms, it can sum buckets before computing percentiles. With Prometheus or backends offering equivalent queries, the logic looks like:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This query computes p95 from buckets aggregated across instances. If you want p95 per route, keep the route label in the aggregation:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

The metric name and labels in the example are illustrative Prometheus forms. With OTLP, the collector or backend may keep OTLP names, normalize names, or map them to different names. Check the actual metrics in the backend before using the query.

Histogram percentiles remain estimates. Accuracy depends on bucket boundaries, histogram type, bucket count, and data distribution. Buckets that are too sparse yield poor accuracy in steep regions; too many buckets increase payload size, memory, series count, and query cost.

## Choosing Explicit or Exponential Histograms

OtlpMeterRegistry supports two histogram styles when percentile histograms are enabled:

| Style | Characteristics | When to consider |
|---|---|---|
| Explicit bucket Histogram | Uses specific bucket boundaries; supports custom SLO boundaries | When fixed thresholds are needed that are easy to interpret in dashboards and alerts |
| Exponential Histogram | Exponentially scaled buckets; supports wide value ranges with bounded bucket count | When distribution spans a wide range and custom SLO boundaries are not required |

With Exponential Histogram, OtlpConfig has limits such as maxScale and maxBuckets; maxBucketsPerMeter can set per-meter-group bucket counts. Reducing bucket count lowers cost but also lowers resolution. Choose based on data range and query needs.

If custom serviceLevelObjectives are configured, the registry selects explicit bucket Histogram because Exponential Histogram cannot represent custom SLO boundaries in that way.

## Other Limitations to Consider

Besides not being able to merge local percentiles, several other limitations matter during design:

- **Original distribution cannot be recovered:** a few p50/p95/p99 values lack enough information to reconstruct a histogram or compute other percentiles.
- **Percentiles cannot be changed after export:** if only p95 is exported, the backend cannot derive accurate p90 or p99 from that p95.
- **Arbitrary dimensions cannot be merged:** per-route percentiles cannot be combined into a service-wide percentile by averaging; histograms or sufficiently detailed observations are required.
- **Not directly comparable across different windows:** local percentiles depend on expiry/buffer configuration and scrape timing; each process's statistical window must be understood.
- **Resource cost on both sides:** histograms increase buckets and payload; local percentiles maintain statistical structures in-process and emit additional exported values.
- **Summary lacks min/max:** OTLP Summary data points do not carry min/max, so dashboards needing those values must use another suitable data point or histogram.
- **Cannot be fixed in the Collector by summing percentiles:** The Collector can route, process, or convert telemetry, but cannot produce accurate cluster-wide percentiles solely from local percentiles that have already discarded the underlying distribution.

## Configuration Strategy

| Operational requirement | Configuration to consider |
|---|---|
| Inspect p95 of each individual process only | publishPercentiles(0.95) |
| Need service-wide p95 across multiple replicas | publishPercentileHistogram() |
| Need service-wide p95 and specific latency thresholds | Histogram with serviceLevelObjectives(...) |
| Backend needs histograms for wide value ranges | Exponential Histogram with appropriate maxScale/maxBuckets |
| Need only count and sum, no percentiles | Use OTLP default histogram or a suitable minimal config |
| Shared libraries should not enforce global percentiles | Configure per-meter via properties or MeterFilter in the application |

Do not enable client-side percentiles inside a shared platform library just because one application needs p95. The deploying application should decide which metrics need histograms, SLOs, or local percentiles based on actual requirements. This avoids inflating series and cost for every consumer of the library.

## Verifying the Actual OTLP Data Point

Do not rely solely on looking at configuration in code. Verify the data point type sent by the registry and received by the backend:

1. Check the dependency and that the resolved micrometer-registry-otlp version matches Micrometer Core.
2. Confirm the OTLP endpoint, HTTP/gRPC protocol supported by the sender, and metrics receiving path.
3. Verify resource attributes such as service.name, deployment.environment, and service.version.
4. Confirm percentile, histogram, and SLO configurations apply to the intended meter names.
5. Observe payloads or telemetry at the Collector to see whether the metric is Summary, Histogram, or Exponential Histogram.
6. Check bucket counts and series counts per meter ID.
7. Query percentiles in the backend using histogram aggregation; do not average p95s sent from individual instances.

In OTLP, OtlpMeterRegistry defaults to sending metrics via HTTP to the URL in OtlpConfig; the default endpoint is localhost:4318/v1/metrics unless configured otherwise. The default step interval is one minute. For real deployments, configure endpoint, authentication headers, compression, resource attributes, and temporality according to your collector/backend.

## Testing Configuration at the Application Level

You can test meter builder logic and local statistics with SimpleMeterRegistry, but such tests do not verify OTLP data points. Example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Timer localTimer = Timer.builder("http.server.requests")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(registry);

localTimer.record(100, TimeUnit.MILLISECONDS);
localTimer.record(200, TimeUnit.MILLISECONDS);

assertEquals(2, localTimer.count());
assertEquals(300.0, localTimer.totalTime(TimeUnit.MILLISECONDS));

registry.close();
~~~

To verify OTLP mapping, write an integration test with OtlpMeterRegistry and a test sender/receiver capable of inspecting protobuf payloads. Tests should confirm:

- publishPercentiles alone produces a Summary data point according to the registry version in use.
- publishPercentileHistogram produces Histogram or Exponential Histogram per OtlpConfig.
- serviceLevelObjectives produces an explicit bucket Histogram.
- When both percentiles and histogram/SLO are enabled, the registry selects Histogram and does not emit a separate percentile Summary.
- Resource attributes, temporality, and metric names match configuration.

Do not infer the data point type from SimpleMeterRegistry results; that is an in-memory registry, not the OTLP exporter.

## Key Takeaways

- Application-computed percentiles are calculated per meter ID and cannot be merged across instances or tag dimensions.
- Do not average, sum, or take the max of local p95s to obtain a cluster-wide p95.
- With OTLP, publishPercentiles alone selects the Summary data point; Summary is legacy and lacks min/max.
- When publishPercentileHistogram or SLO is enabled, the OTLP registry prefers Histogram/Exponential Histogram and does not generate pre-computed percentiles.
- Histogram buckets can be aggregated across instances before the backend estimates percentiles.
- Explicit Histogram fits when SLO boundaries are needed; Exponential Histogram fits wide ranges with capped bucket counts.
- maxScale, maxBuckets, and maxBucketsPerMeter help control Exponential Histogram cost.
- Verify actual data points through the Collector/backend; code configuration does not replace integration testing.

When the goal is service-wide percentiles, preserve enough distribution information for the backend to aggregate. Application-computed percentiles should only be used when local per-meter-ID results are genuinely what you want to observe.

## References

- [Micrometer OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html) — mapping meters to OTLP data points, Summary/Histogram selection rules, histogram configuration, and Spring Boot.
- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — aggregation limitations of client-side percentiles and how to use histograms.
- [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) — definitions of Sum, Gauge, Histogram, Exponential Histogram, and Summary data points.
