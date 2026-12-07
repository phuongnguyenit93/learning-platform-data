# Explicit Bucket Boundaries and Latency Measurement Objectives

Histogram is the right instrument for measuring the distribution of request durations, database query times, service call latencies, or payload sizes. However, a histogram is only useful operationally when its buckets reflect the exact value ranges the engineering team needs to analyze. If bucket boundaries are too wide around the SLO threshold, dashboards cannot clearly show how many requests meet the target. If there are too many buckets, exported data volume grows and operations consume more resources.

The OpenTelemetry SDK allows configuring an **explicit bucket histogram** using boundaries chosen by the application. Each boundary is an upper bound of a bucket. Bucket design should start from latency objectives (latency objective/SLO), then add intervals granular enough to analyze the distribution, detect tail latency, and compare across services.

This lesson focuses on choosing bucket boundaries for latency metrics in Java/Spring Boot, configuring View and Aggregation in the OpenTelemetry Java SDK, measuring duration in consistent units, interpreting bucket counts, building SLO/percentile queries, and testing values right at or around boundaries.

## Histogram and Explicit Bucket Aggregation

A Histogram receives multiple measurements of the same quantity and aggregates them into distribution data. With an explicit bucket histogram, the SDK counts how many measurements fall into each range based on the configured list of boundaries.

For example, boundaries `[0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0]` with unit seconds create these ranges:

| Bucket | Value range | Interpretation |
|---|---|---|
| 1 | (-∞, 0.05] | From minimum value up to 50 ms |
| 2 | (0.05, 0.1] | Above 50 ms up to 100 ms |
| 3 | (0.1, 0.2] | Above 100 ms up to 200 ms |
| 4 | (0.2, 0.3] | Above 200 ms up to 300 ms |
| 5 | (0.3, 0.5] | Above 300 ms up to 500 ms |
| 6 | (0.5, 1.0] | Above 500 ms up to 1 second |
| 7 | (1.0, 2.0] | Above 1 second up to 2 seconds |
| 8 | (2.0, +∞) | Greater than 2 seconds |

Each boundary is an inclusive upper bound, meaning values equal to the boundary fall into that bucket. The SDK also includes an overflow bucket for values exceeding the last boundary; there is no need to add `+Infinity` to the boundary list. Boundaries must be strictly increasing with no duplicates.

~~~mermaid
flowchart LR
    A["≤ 50 ms"] --> B["50–100 ms"]
    B --> C["100–200 ms"]
    C --> D["200–300 ms"]
    D --> E["300–500 ms"]
    E --> F["500 ms–1 s"]
    F --> G["1–2 s"]
    G --> H["> 2 s"]
~~~

Explicit bucket histograms allow controlling distribution granularity. This configuration is especially useful when operations need to know the percentage of requests below a specific threshold, such as 99% of requests having latency not exceeding 300 ms.

## Starting from Latency Objectives

Do not pick buckets merely because a library or dashboard ships with a default sequence. First, define the measurement objectives:

- **Latency objective:** target duration for an operation, e.g., requests not exceeding 300 ms.
- **Ratio-based SLO:** proportion of requests that must stay within the threshold, e.g., at least 99% of requests complete within 300 ms.
- **Percentile objective:** target quantile, e.g., p95 does not exceed 500 ms over the measurement window.
- **Tail latency:** abnormally slow requests, e.g., p99 or requests taking multiple seconds.

These objective forms are related but not identical. An SLO of "99% of requests do not exceed 300 ms" is a ratio of good events over total events. An objective of "p95 does not exceed 300 ms" is a percentile. A histogram with an exact bucket at 300 ms lets you compute the ratio below the threshold directly; percentiles remain estimates derived from bucket distributions.

For example, an API with these targets:

| Target | Value | Role in choosing buckets |
|---|---:|---|
| Latency SLO | 300 ms | Must have an exact boundary at 0.3 s |
| Typical range | 50–200 ms | Needs multiple buckets to observe small regressions |
| Slow alert range | 500 ms–1 s | Needs boundaries around 0.5 s and 1 s |
| Very slow tail | Over 2 s | Needs an overflow bucket and a few higher marks if analysis requires |

If the SLO target is ≤ 300 ms, a boundary at 0.3 seconds is essential. When aggregating buckets, you can divide the count of requests with duration less than or equal to 0.3 s by the total request count. Without a boundary at the exact threshold, the count below the threshold has to be interpolated or roughly estimated from a wider bucket, reducing accuracy.

## Choosing Bucket Boundaries from Actual Distributions

A well-designed bucket set typically combines narrow intervals in the critical latency region with wider intervals in the tail:

1. Place exact boundaries at SLO thresholds used for ratio calculations.
2. Add denser boundaries around the typical latency region to catch small regressions.
3. Include marks around warning thresholds or timeouts.
4. Provide sufficiently wide tail intervals to detect very slow requests.
5. Use the same boundary set across instances and services sharing the same metric semantics so data can be aggregated.
6. Avoid adding excessive boundaries unless they answer a specific operational question.

For example, an API whose latency usually falls within 50–250 ms, with a 300 ms SLO and a 3-second timeout:

~~~text
0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.25, 0.3,
0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0
~~~

These boundaries are a starting example, not a universal standard for every API. Adjust using real production data. If a service's latency is typically only a few milliseconds, 50–300 ms marks are too coarse. If a batch job runs for several minutes, the boundary list above does not fit.

You can group operations by latency characteristics, but avoid reusing the same metric name with different meanings or units. If operation types have vastly different objectives, consider distinct metrics following semantic conventions or clear instrumentation scopes.

## Configuring Explicit Bucket Histogram in the OpenTelemetry Java SDK

In the Java SDK, View determines how an instrument is collected and Aggregation determines how measurements are combined. You can use `InstrumentSelector` to select a histogram by name and apply explicit bucket boundaries:

~~~java
List<Double> latencyBoundariesSeconds = List.of(
    0.025,
    0.05,
    0.075,
    0.1,
    0.15,
    0.2,
    0.25,
    0.3,
    0.4,
    0.5,
    0.75,
    1.0,
    1.5,
    2.0,
    3.0
);

InstrumentSelector selector = InstrumentSelector.builder()
    .setType(InstrumentType.HISTOGRAM)
    .setName("http.server.request.duration")
    .build();

View latencyView = View.builder()
    .setAggregation(
        Aggregation.explicitBucketHistogram(latencyBoundariesSeconds)
    )
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, latencyView)
    .registerMetricReader(metricReader)
    .setResource(resource)
    .build();
~~~

This example uses the View/Aggregation APIs of the OpenTelemetry Java SDK. Imports and creation of `metricReader` and `resource` depend on the application's SDK setup. Register Views before building `MeterProvider`. `InstrumentSelector` should constrain both instrument type and name so latency buckets are not accidentally applied to another histogram.

Creating a histogram with unit seconds:

~~~java
DoubleHistogram requestDuration = meter.histogramBuilder(
        "http.server.request.duration")
    .setDescription("Duration of HTTP server request processing")
    .setUnit("s")
    .build();
~~~

The name `http.server.request.duration` and unit `s` follow current HTTP Semantic Conventions. If a Java Agent or Spring Boot instrumentation already emits this metric automatically, do not create a duplicate instrument to measure the same request. Verify which instrumentation owns the metric and apply the View to the active `MeterProvider`.

If application code measures a custom business operation, use a custom metric name, description, and appropriate unit. Do not rename a standard metric solely to match a legacy dashboard without evaluating consumer impact.

## Measuring Duration with a Monotonic Clock

Latency is a time interval, so use `System.nanoTime()` instead of the wall clock `System.currentTimeMillis()`. Wall clocks can jump due to time synchronization or OS adjustments; a monotonic clock is appropriate for computing elapsed time.

~~~java
long startedAt = System.nanoTime();
try {
    orderService.process(order);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
    requestDuration.record(
        elapsedSeconds,
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), method,
            AttributeKey.stringKey("http.route"), route
        )
    );
}
~~~

Place `record()` in `finally` to capture duration even when an operation throws an exception, if the metric is meant to cover all handled requests. If you only measure successful requests, place the measurement in the success branch and reflect that scope in the name/description. For standard HTTP server metrics, follow Semantic Conventions semantics and avoid inventing an alternative definition for the same quantity.

Do not record durations in milliseconds when the instrument declares its unit as seconds. For example, `300` with unit `s` will be interpreted as 300 seconds instead of 300 ms. Convert to a single consistent unit at the recording site and keep it uniform system-wide.

## Bucket Count, Count, and Sum

A histogram typically provides three key data groups:

- **Bucket counts:** number of measurements falling into each range.
- **Count:** total number of recorded measurements.
- **Sum:** sum of measurement values.

With explicit bucket boundaries, bucket counts are often per-interval counts; when a backend represents a Prometheus-style classic histogram, `_bucket{le="..."}` series are usually cumulative counts up to the upper bound. Understand the backend's representation before writing queries.

Suppose there are 1,000 requests in a window:

| Duration range | Requests in bucket | Cumulative total up to upper bound |
|---|---:|---:|
| ≤ 0.05 s | 120 | 120 |
| (0.05, 0.1] s | 180 | 300 |
| (0.1, 0.2] s | 350 | 650 |
| (0.2, 0.3] s | 250 | 900 |
| (0.3, 0.5] s | 70 | 970 |
| (0.5, 1.0] s | 20 | 990 |
| > 1.0 s | 10 | 1,000 |
| **Total** | **1,000** | — |

With an SLO of ≤ 0.3 s, there are 900 good requests out of 1,000 total requests, corresponding to 90%. This ratio can be calculated directly because the 0.3 s boundary exists in the histogram. Without a boundary at 0.3 s, you cannot isolate the exact good request count from the two surrounding buckets.

## Calculating Latency SLO from Buckets

A ratio-based SLO can be expressed as:

**Good ratio = number of requests with duration ≤ T / total number of requests**

Where T is the SLO latency threshold. For the example of 99% of requests not exceeding 300 ms, you need a bucket boundary at 0.3 s and compute:

**Good ratio = cumulative bucket count at 0.3 / histogram count**

Illustrative Prometheus query if the exporter/backend exposes the histogram as a classic histogram with normalized metric names:

~~~promql
sum(rate(http_server_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_server_request_duration_seconds_count[5m]))
~~~

Actual metric names depend on the exporter and name normalization rules. If there are multiple routes or services, apply the same label filters to both numerator and denominator to compute the SLO per group. Do not mix groups that have different objectives.

With a 99% SLO, you can compare the good ratio against 0.99 and translate violations into consumed error budget. Clearly define which requests count in the denominator: excluding health checks, client-canceled requests, or internal routes is an SLO policy decision, not a histogram decision.

## Estimating Percentiles and Tail Latency

Histograms also support estimating percentiles such as p50, p95, and p99. PromQL example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

This percentile is estimated from buckets, not the exact latency of the 95th percentile request. When buckets are too wide around p95/p99, interpolation results can be inaccurate. To improve accuracy, increase bucket density around common latency bands and critical thresholds, while weighing data cost.

Tail latency often needs larger buckets to distinguish requests taking 1.5 s, 2 s, 3 s, or exceeding timeouts. If the highest boundary is 1 s followed only by the overflow bucket, all requests slower than 1 s are lumped together and operators cannot tell how long the tail extends.

Do not add hundreds of buckets in pursuit of absolute precision. Histogram buckets are a quantized representation of a distribution; choose enough granularity to answer operational questions. If you need per-request inspection, use traces; histograms are an aggregation tool.

## Synchronizing Boundaries Across Instances and Services

When multiple instances emit the same metric, bucket boundaries should be consistent. If instance A uses `[0.1, 0.2, 0.3, 0.5]` while instance B uses `[0.05, 0.1, 0.25, 0.5]`, aggregating distributions or computing percentiles may become incompatible or require complex conversion.

Principles:

- Configure identical bucket boundaries for instances emitting the same metric with the same semantics.
- Use the same unit, name, description, and semantic convention.
- If changing buckets, roll out systematically and monitor old/new data during the transition.
- Do not share the same metric name across services with completely different latency objectives without clear grouping conventions.
- If a View matches by instrument name, verify scope and selector to prevent unintended application.

Changing bucket boundaries does not necessarily change the metric name, but it alters the aggregation schema and data granularity. Dashboards, alerts, and percentile queries may produce different values after rollout. Record the configuration version and change timestamp to explain discrepancies.

## Cardinality and the Cost of Bucket Counts

More buckets do not directly add another attribute dimension, but each histogram time series must carry more bucket counts. As attribute combinations grow, this cost multiplies across every series.

For example, a metric with 20 routes, 4 methods, and 5 status classes can yield up to 400 combinations before adding Resource dimensions. If each series has 20 buckets instead of 8, the volume of histogram data to process increases significantly.

To control cost:

- Keep attributes low-cardinality.
- Do not use request ID, trace ID, user ID, or dynamic URLs as metric attributes.
- Only add buckets that serve a specific SLO, alert, or tail analysis need.
- Use Views to filter unnecessary attributes when appropriate.
- Monitor series counts, OTLP payload size, collection CPU, and backend storage.
- Re-evaluate buckets using operational data rather than over-granularizing upfront.

## Testing Bucket Boundaries

Testing should focus on values exactly at the upper bound and immediately on both sides of it. For a 0.3 s boundary, at minimum record:

| Measured value | Expected bucket |
|---:|---|
| 0.299 s | Bucket (0.2, 0.3] |
| 0.300 s | Bucket (0.2, 0.3] |
| 0.301 s | Bucket (0.3, 0.5] |

In addition, test:

- A value smaller than the first boundary.
- A value equal to the first boundary.
- A value between two boundaries.
- A value equal to the last boundary.
- A value exceeding the last boundary and landing in the overflow bucket.
- Total bucket counts matching the histogram count.
- Sum accurately reflecting the sum of measurements.
- View selector applying only to the intended instrument.

You can use `InMemoryMetricReader` in OpenTelemetry Java SDK testing to collect `MetricData` without a Collector. Create a `MeterProvider` with the explicit bucket View, record a known set of measurements, invoke collect, and inspect `HistogramPointData`: explicit bounds, bucket counts, count, and sum. Use the testing artifact from the same version line as the SDK to avoid API discrepancies.

## Changing Buckets Without Breaking SLOs

When changing boundaries, treat it as a change in data representation:

1. Document current buckets, units, and active queries.
2. Identify which SLO/percentile objectives are unsupported by current buckets.
3. Design the new bucket set and verify exact boundaries at SLO thresholds.
4. Test the View and histogram data with `InMemoryMetricReader`.
5. Update dashboards, alerts, and queries if names/labels or backend formats change.
6. Deploy a canary and compare count/sum/buckets and good event ratios.
7. Expand rollout once data is consistent; record when the new configuration took effect.

If the backend retains historical data under old buckets, do not directly sum old and new bucket counts as if they shared the same boundaries. You may need to split by deployment time, transform data, or wait for the old retention window to expire before long-term comparisons.

## Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot compute SLO accurately at 300 ms | No bucket boundary at 0.3 s | Add exact SLO threshold to explicit boundaries |
| p95/p99 shifts sharply when tuning buckets | Percentile is estimated and tail buckets are too sparse | Increase bucket density around target quantiles |
| Instances cannot aggregate histograms | Instances use different boundaries or units | Synchronize View, instrument name, and unit |
| All requests over 1 s look identical | Highest boundary is too low, overflow lumps all large values | Add a few higher upper bounds near timeout/tail |
| Histogram exports are huge | Too many buckets combined with many attribute series | Reduce dimensions and keep only operationally useful buckets |
| SLO ratio exceeds 100% or denominator mismatches | Numerator/denominator use different labels or windows | Use identical filters, groupings, and time windows |
| Latency is off by orders of magnitude | Recording milliseconds into an instrument declared in seconds or vice versa | Normalize units at the recording site |
| View does not apply | Selector has wrong instrument name/type or a different provider is active | Check selector and active MeterProvider |

## Checklist for Designing Explicit Buckets for Latency

- Clearly define latency objectives, SLO thresholds, and percentiles to monitor.
- Pick a consistent unit, preferring seconds per HTTP Semantic Conventions.
- Place exact boundaries at every SLO threshold used for good-ratio calculations.
- Increase bucket density around typical latency bands and key percentiles.
- Include tail buckets around warning thresholds, timeouts, and abnormally slow values.
- Ensure boundaries are strictly increasing, non-duplicate, and without manual infinity entries.
- Configure View/Aggregation before building MeterProvider.
- Use an InstrumentSelector specific enough to target the right histogram.
- Measure duration using `System.nanoTime()` and record in the proper unit.
- Synchronize buckets across instances sharing the same metric semantics.
- Control attributes and series counts to avoid excessive cost.
- Test values just below, equal to, and just above each critical boundary.
- Verify count, sum, bucket counts, and backend SLO/percentile queries.
- Record when bucket changes roll out to interpret before/after data properly.

Explicit bucket boundaries turn latency objectives into verifiable aggregation configuration. Exact boundaries at SLO thresholds enable direct calculation of the ratio of requests meeting target; denser buckets around critical latency regions help detect regressions; tail buckets expose very slow requests. In OpenTelemetry Java, View and Aggregation control how histograms are aggregated, while instruments record measurements in a consistent unit. When configurations are synchronized across instances, attributes are controlled, and boundary edge values are tested, latency metrics reliably support SLOs and performance investigations.
