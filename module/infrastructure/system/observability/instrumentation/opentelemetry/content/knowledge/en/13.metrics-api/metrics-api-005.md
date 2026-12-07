# Histogram: Recording Distributions of Measurements

In Java/Spring Boot applications, average processing time is not enough to evaluate user experience. An endpoint might handle most requests in 80 ms while a small subset takes several seconds. The average can remain low even as slow requests degrade service quality. **Histogram** records the distribution of measurements such as request duration, payload size, or query execution time.

In the OpenTelemetry Metrics API, a Histogram is an instrument that accepts individual measurement values. The SDK aggregates them into count, sum, and buckets before exporting the metric. Backends use that distribution to calculate or estimate percentiles such as p50, p90, and p99, and to compare data across multiple instances of the same service.

This lesson explains how Histogram works, how to choose bucket boundaries, how to record using Java `DoubleHistogram`, and how to use histogram data to track latency, SLOs, and performance.

## 1. What Is Histogram Used For?

Histogram is suitable when each execution of work produces a numeric value and you need to know the distribution of those values over time.

Examples in a checkout service:

- HTTP request processing duration.
- Time taken to call the payment service.
- Database query execution time.
- Request or response size.
- Queue wait time.

Suppose there are 100 requests where durations mostly fall between 50–150 ms, but some requests take 1–3 seconds. Recording only total request count and total duration does not show how large this slow group is. Histogram groups measurements into value intervals to expose the distribution.

### 1.1. How Histogram Differs from Counter and Gauge

| Instrument | Recorded Data | Suitable Question |
|---|---|---|
| Counter | Number of times an event occurs; strictly increasing value | How many requests or errors occurred? |
| UpDownCounter | Value that can increase and decrease | How many tasks are currently waiting? |
| ObservableGauge | Value observed at a point in time | How much memory or how many connections exist right now? |
| Histogram | Multiple measured values aggregated into a distribution | How long do requests take and how are slow ones distributed? |

Counter tells you how many requests occurred, not how long each took. Gauge tells you current connections, not the distribution of connection wait times. Histogram fits when analyzing observed values across many executions.

### 1.2. Histogram Does Not Retain Every Raw Sample

The application calls `record()` for each measurement, but the SDK typically aggregates data by attributes and export interval. The backend receives summary statistics such as:

- **Count:** number of measurements recorded.
- **Sum:** sum of recorded values, when provided by the aggregation.
- **Bucket counts:** number of measurements falling into each value interval.
- **Explicit bounds:** the bucket boundaries in an explicit histogram.
- **Min/Max:** minimum and maximum values if provided by the aggregation and export format.

Histogram can represent a distribution without storing the full list of individual request durations. Granularity depends on bucket selection or aggregation configuration.

## 2. How Histogram Aggregates Measurements

A histogram receives individual values and classifies each value into buckets. Each bucket counts the number of measurements that fall within its interval.

For example, choosing duration boundaries in seconds: `0.05`, `0.10`, `0.25`, `0.50`, `1.00`, and `2.50`.

~~~text
Value (seconds)
    |
    +-- under 0.05
    +-- 0.05 to under 0.10
    +-- 0.10 to under 0.25
    +-- 0.25 to under 0.50
    +-- 0.50 to under 1.00
    +-- 1.00 to under 2.50
    +-- 2.50 and above
~~~

With an explicit histogram, the number of buckets equals the number of boundaries plus one. The first and last buckets capture values outside the chosen boundary range. When reading the data, understand that bucket counts accompany explicit bounds rather than treating them as precomputed percentiles.

### 2.1. Sample Dataset Example

Suppose 100 requests are aggregated with the following bucket counts:

| Duration Range (seconds) | Request Count |
|---|---:|
| Under 0.05 | 10 |
| 0.05 to under 0.10 | 20 |
| 0.10 to under 0.25 | 30 |
| 0.25 to under 0.50 | 25 |
| 0.50 to under 1.00 | 10 |
| 1.00 to under 2.50 | 4 |
| 2.50 and above | 1 |
| **Total** | **100** |

Count is 100. Sum is the total duration of all requests. Bucket counts show that 15 requests took at least 0.5 seconds and 5 requests took 1 second or more.

The backend can accumulate bucket counts to estimate where p50 or p95 lies. In this example, p50 lies in the 0.10–0.25 second bucket because the cumulative count before that bucket is 30 and after it is 60. p95 lies in the 0.50–1.00 second bucket because the cumulative count before that bucket is 85 and after it is 95.

Because Histogram does not store each request's exact duration, percentiles derived from bucket distributions are estimates. Wider buckets mean lower percentile resolution within that range.

### 2.2. What Do Count and Sum Tell You?

Count tells you how many measurements were recorded within the time interval or cumulative scope used by the reader/exporter. Sum tells you the total measured value. The average can be computed as sum divided by count.

For example, a total duration of 12 seconds across 100 requests yields an average duration of 0.12 seconds. However, an average cannot replace a distribution. Two groups of requests can share the same average while having vastly different p95 values.

### 2.3. Bucket Counts and Explicit Bounds

With explicit histograms, exported data typically carries an `explicit_bounds` list and a `bucket_counts` array. Each bucket count corresponds to an interval defined by the bounds. The sum of bucket counts equals the data point's count.

Some backends display buckets cumulatively, meaning the bucket at boundary X represents the number of measurements less than or equal to the region up to X. This presentation can differ from non-cumulative bucket counts stored in OTLP data. When writing queries, consult your backend documentation to avoid summing twice.

## 3. Choosing Suitable Bucket Boundaries

Bucket boundaries determine histogram granularity. If boundaries are too sparse, the backend struggles to estimate percentiles accurately. If there are too many boundaries, data volume and storage costs rise.

### 3.1. Start from Operational Goals

For an HTTP duration histogram, identify beforehand:

- Typical response times.
- Latency threshold considered slow.
- SLO or SLA targets.
- Time range to analyze, from milliseconds to multiple seconds.
- Anomalous scenarios to detect.

If an SLO requires 95% of requests to complete within 300 ms, there should be a bucket boundary at 0.3 seconds. That allows the backend to compute the ratio of requests below this threshold from the histogram. Without a boundary near the SLO threshold, the result can be less accurate.

### 3.2. Example Latency Boundaries

An illustrative boundary set for HTTP requests might be:

`0.005`, `0.01`, `0.025`, `0.05`, `0.1`, `0.2`, `0.3`, `0.5`, `1.0`, `2.5`, `5.0`, and `10.0` seconds.

Small boundaries distinguish very fast requests; large boundaries cover slow requests and timeouts. This is only a starting example. Adjust based on real data and service goals.

Do not reuse the exact same boundary set for every measurement type. Database query durations, payload sizes, and request durations span different value ranges. A histogram needs boundaries tailored to the instrument's unit and range.

### 3.3. Avoiding Too Few or Too Many Buckets

| Design | Consequence |
|---|---|
| Too few buckets | Coarse distribution; percentiles and threshold ratios are hard to estimate |
| Too many buckets | Increases data volume and query costs |
| Boundaries do not align with SLO | Difficult to accurately calculate threshold compliance |
| Boundaries differ across instances | Hard to merge histograms of the same metric |
| Boundaries mismatch unit | Data concentrates into one bucket or piles into the overflow bucket |

Instances emitting the same metric should share the same bucket schema. If one pod uses different boundaries than another, the backend may fail to merge or compare histograms as intended.

## 4. Recording Histograms with the OpenTelemetry Java API

The OpenTelemetry Metrics API provides `DoubleHistogram` and `LongHistogram` to record numeric values. `DoubleHistogram` fits fractional durations; `LongHistogram` fits integers such as byte sizes or item counts.

### 4.1. Creating a Meter and DoubleHistogram

Example creating a histogram to measure checkout processing duration:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private final DoubleHistogram requestDuration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.checkout",
            "1.0.0"
        );

        requestDuration = meter
            .histogramBuilder("checkout.operation.duration")
            .setDescription("Duration of checkout operation")
            .setUnit("s")
            .build();
    }

    public void recordDuration(
        double elapsedSeconds,
        String method,
        String route,
        String outcome
    ) {
        requestDuration.record(
            elapsedSeconds,
            Attributes.of(
                AttributeKey.stringKey("http.request.method"), method,
                AttributeKey.stringKey("http.route"), route,
                AttributeKey.stringKey("app.outcome"), outcome
            )
        );
    }
}
~~~

Key components:

- `OpenTelemetry` provides the `MeterProvider` to create a `Meter`.
- `Meter` defines the instrumentation scope of the metric group produced by a library or module.
- `histogramBuilder()` creates a builder for the histogram.
- `setDescription()` describes the meaning of the measurement.
- `setUnit("s")` declares the unit as seconds.
- `build()` creates the instrument used to record measurements.
- `record()` submits a value to the histogram along with classifying attributes.

The name `checkout.operation.duration` in the example is an illustrative business metric. If you need to measure HTTP server requests and instrumentation already provides `http.server.request.duration` per semantic conventions, prefer using the existing metric rather than creating another metric with duplicate meaning.

### 4.2. Measuring Duration with System.nanoTime()

To measure elapsed time within the same JVM, use `System.nanoTime()` instead of subtracting two `System.currentTimeMillis()` values. `nanoTime()` is suitable for measuring elapsed intervals because it does not depend on a wall clock that can be adjusted.

~~~java
public OrderResponse placeOrder(String method, String route) {
    long startedAt = System.nanoTime();
    String outcome = "success";

    try {
        return orderService.placeOrder();
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        double elapsedSeconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;

        checkoutMetrics.recordDuration(
            elapsedSeconds,
            method,
            route,
            outcome
        );
    }
}
~~~

The snippet assumes `checkoutMetrics` is injected and `route` is a route template such as `/orders/{orderId}`. Do not pass full URLs containing IDs or query strings as the `route` attribute. If `method` or `outcome` can take free-form values, normalize them into a bounded set of values.

For asynchronous operations, do not measure in `finally` right after registering a callback because the method may return before the work finishes. Record duration in the terminal callback or completion stage of the operation that the histogram represents.

### 4.3. Using LongHistogram for Sizes

When measuring payload sizes in bytes or item counts, `LongHistogram` is appropriate because the values are integers:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongHistogram;

LongHistogram payloadSize = meter
    .histogramBuilder("checkout.request.payload.size")
    .setDescription("Size of the HTTP request body")
    .setUnit("By")
    .ofLongs()
    .build();

payloadSize.record(
    requestBodyBytes,
    Attributes.of(
        AttributeKey.stringKey("http.request.method"),
        method
    )
);
~~~

The unit `By` denotes bytes. Choose a consistent unit and state it clearly in metric metadata so dashboards do not have to guess the unit from the metric name.

## 5. Configuring Aggregation and Views

The instrument describes the measurement at the API level; the SDK decides how to aggregate measurements before export. For histograms, aggregation determines how buckets are split and what data structure is produced.

### 5.1. Explicit Bucket Histogram

Explicit bucket histogram uses a list of boundaries selected by the implementer. This fits when buckets must align with specific latency thresholds or SLOs.

You can configure aggregation using a `View` in the OpenTelemetry Java SDK:

~~~java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.Arrays;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(
        InstrumentSelector.builder()
            .setType(InstrumentType.HISTOGRAM)
            .setName("checkout.operation.duration")
            .build(),
        View.builder()
            .setAggregation(
                Aggregation.explicitBucketHistogram(
                    Arrays.asList(
                        0.005, 0.01, 0.025, 0.05,
                        0.1, 0.2, 0.3, 0.5,
                        1.0, 2.5, 5.0, 10.0
                    )
                )
            )
            .build()
    )
    .build();
~~~

The View selects instruments by name and type, then applies the aggregation with the defined boundaries. This configuration must be created on the same `SdkMeterProvider` used by the application. If the Java agent or Spring Boot integration owns the provider, configure Views through that integration's mechanism instead of creating a second provider.

API and component names should be checked against the OpenTelemetry Java SDK version in use. When upgrading the SDK, re-verify compilation and exported data to ensure Views still apply.

### 5.2. Exponential Histogram

Exponential histogram uses a base-2 exponential bucket structure. This structure can cover a wide value range with a relatively compact number of buckets, making it suitable when data spans several orders of magnitude or fixed boundaries are hard to choose up front.

Explicit histogram is useful when exact boundaries at SLO thresholds are needed. Exponential histogram is useful when representing wide value ranges with proportional resolution. Choosing the aggregation should rely on support across the SDK, exporter, and backend; not all backends display both forms identically.

### 5.3. Keeping the Bucket Schema Consistent

When multiple instances record the same metric, they must use the same metric name, unit, attributes, and aggregation schema so the backend merges data accurately. If changing bucket boundaries between deployments, verify compatibility and how the backend handles old/new data series.

Do not arbitrarily alter boundaries during a rollout where replicas run multiple configurations in parallel. If a change is required, plan a controlled transition, track deployment versions, and validate dashboard queries.

## 6. Reading Percentiles and Evaluating Latency

Histograms enable the backend to estimate percentiles from the distribution. Common percentiles:

- **p50:** half of the measurements are less than or equal to this value; reflects typical behavior.
- **p90:** 90% of measurements are less than or equal to this value; helps observe the slow tail.
- **p95:** commonly used in SLOs and tracking the experience of most users.
- **p99:** focuses on the slowest group of requests, useful when investigating tail latency.

No single percentile suits every service. p50 helps observe typical shifts; p95/p99 help uncover slow requests that averages can hide.

### 6.1. Percentiles Are Estimates from the Histogram

Histograms retain only bucketed distributions, not individual raw samples. The backend estimates percentiles from cumulative counts and position within the bucket containing that percentile. If the bucket containing p95 spans 0.5 to 1.0 seconds, the data is insufficient to determine p95 down to the millisecond.

To improve resolution, add boundaries around critical latency regions. However, adding buckets increases data volume and cost. Choose boundaries based on operational goals rather than trying to pack as many buckets as possible into a histogram.

### 6.2. Do Not Average Per-Instance Percentiles

Suppose pod A has a p95 of 100 ms and pod B has a p95 of 500 ms. The average of those two values is not the p95 of all requests. Percentiles are not linearly additive.

When you need service-wide p95, merge the histogram buckets/counts across the same schema and compute the percentile over the combined distribution. Backends that support histograms typically provide appropriate query functions. Never average per-pod p95s to obtain an overall p95.

### 6.3. Using Histograms to Compute SLO Attainment

If an SLO requires 95% of requests to complete within 300 ms, the histogram should have a boundary at 0.3 seconds. The backend can compute the count of requests within the compliant range divided by the total count of requests.

For example: the SLO ratio equals the number of requests with duration less than or equal to 0.3 seconds divided by total requests.

If buckets lack a boundary at the SLO threshold, the backend must interpolate from a wider bucket. Therefore, bucket boundaries should be designed alongside SLOs rather than relying solely on defaults.

## 7. Histogram Attributes and Cardinality

Every attribute combination generates a separate histogram data series. A histogram with 12 buckets combined with thousands of route values, user IDs, or request IDs can produce an enormous number of series.

Use attributes with finite or normalized value sets:

| Categorization Need | Recommended | Avoid |
|---|---|---|
| HTTP method | GET, POST, PUT, DELETE | Arbitrary client-supplied method values |
| HTTP route | `/orders/{orderId}` | `/orders/839201` |
| Outcome | success, error | Exception messages or stack traces |
| Dependency type | database, cache, payment | Full URLs with dynamic hosts/IDs |
| Service version | Resource `service.version` | Adding a unique build ID per request |

Do not add trace ID, span ID, user ID, email, or order ID to metric attributes. When investigating a specific request, use traces and logs. Metrics are for aggregating behavior across sets of requests.

### 7.1. Histograms and Trace Sampling

Trace sampling does not automatically reduce Histogram measurements. A request may not be selected for trace retention, yet its latency measurement is still recorded into the histogram unless the application or pipeline applies a separate filtering policy.

This benefits SLO tracking: metrics still reflect full traffic while traces can retain only a sample of requests to control cost. If the backend supports exemplars, selected histogram measurements can carry links to sample traces, allowing navigation from a latency distribution down to a concrete trace.

## 8. Exemplars: Connecting Histograms to Traces

An exemplar is a reference sample attached to a metric measurement that can contain the measured value and trace/span context. For a request duration histogram, an exemplar can help open a representative trace for a specific measurement.

Investigation flow:

~~~text
Histogram: p95 latency spikes
          |
          v
Select bucket or exemplar in the anomalous range
          |
          v
Open the linked trace
          |
          v
Find slow span: database / payment / remote call
          |
          v
Read logs by Trace ID and Span ID
~~~

Exemplar collection and display depend on the SDK, exemplar filter, exporter, and backend. Trace-based exemplars are typically useful when measurements occur inside a sampled trace. Do not assume every histogram point has an exemplar or that every backend displays this link.

Exemplars do not replace histograms. Histograms show the overall distribution; exemplars provide selected linked samples for drilling into traces.

## 9. Histograms in Java/Spring Boot Operations

When instrumenting an application, ensure histograms are created once from the appropriate `Meter` and reused. Do not create new Meters or instruments on each request.

An implementation workflow may consist of:

1. Identify the measurement to observe, such as HTTP request duration or database query time.
2. Choose the metric name and unit following semantic conventions where available.
3. Create `DoubleHistogram` or `LongHistogram` during component initialization.
4. Record measurements at the exact start and end of the work.
5. Select low-cardinality attributes.
6. Configure a `View` if specific bucket boundaries are required.
7. Ensure `MeterProvider` has a `MetricReader` and exporter.
8. Verify the histogram exports over OTLP and the backend computes percentiles accurately.

If using the Java agent or Spring Boot starter, inspect built-in instrumentation before creating manual metrics. Custom metrics should add business perspectives that automatic instrumentation does not yet provide.

### 9.1. Units Must Be Consistent

Use seconds (`s`) for durations per common semantic conventions; use bytes (`By`) for sizes. Do not record milliseconds into a histogram while declaring the unit as seconds. If recorded values have the wrong unit, dashboards and alerts will be off by orders of magnitude.

Metric names, descriptions, and units should be stable. When changing a unit, consider creating a new metric or performing a controlled migration to avoid mixing old and new series.

### 9.2. Pay Attention to Temporality and Export Interval

The metric reader determines collection cadence, and the exporter can export data using delta or cumulative temporality depending on configuration and support. For histograms:

- Delta represents aggregated measurements collected in the interval since the previous export.
- Cumulative represents accumulated statistics from the start of the measurement series.

Backends typically handle temporality according to their protocol and configuration. When comparing counts or sums across intervals, know whether data is delta or cumulative to avoid double-summing.

An overly short export interval increases overhead and data point volume; an overly long one delays dashboard updates. Choose an interval suited to operational needs and Collector/backend ingestion capacity.

## 10. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| p95 looks low yet users still experience very slow requests | Looking only at average or overly wide buckets | Inspect p95/p99 and bucket boundaries |
| One bucket holds almost all histogram data | Boundaries mismatch unit or value domain | Check unit and actual distribution |
| Cannot compute accurate SLO ratio | Missing bucket boundary at SLO threshold | Add a boundary right at the threshold |
| Service-wide p95 is wrong | Averaging per-pod p95 values | Merge histograms before computing percentiles |
| Time-series count grows rapidly | High-cardinality attributes | Remove dynamic IDs and normalize routes |
| Pods fail to merge histograms | Mismatched bucket schema or unit | Compare boundaries, name, unit, and attributes |
| Histogram does not appear | MeterProvider, reader, or exporter misconfigured | Inspect metrics pipeline and export errors |
| Dashboard double-counts data | Confusing delta with cumulative temporality | Check temporality and backend query logic |
| Cannot navigate from histogram to trace | Exemplars disabled or unsupported by backend | Check exemplar filter, sampled traces, and backend |

## 11. Histogram Implementation Checklist

- [ ] Choose Histogram for measurements requiring distribution analysis, such as duration or payload size.
- [ ] Use `DoubleHistogram` for fractional values and `LongHistogram` for integers.
- [ ] Set clear metric names, descriptions, and units.
- [ ] Record measurements right when work completes.
- [ ] Use `System.nanoTime()` to measure duration in the JVM.
- [ ] Choose bucket boundaries aligned with value domain and SLO thresholds.
- [ ] Keep aggregation schemas consistent across instances.
- [ ] Do not include high-cardinality IDs in attributes.
- [ ] Inspect p50, p95, p99 and never average percentiles across pods.
- [ ] Verify count, sum, bucket counts, and temporality.
- [ ] Configure `MetricReader` and exporter to send histograms to the Collector.
- [ ] Check exemplars if linking metrics to traces is needed.
- [ ] Validate real data in the backend before using it for production alerts.

## Conclusion

Histogram records the distribution of multiple measurements via count, sum, and bucket counts. In Java/Spring Boot, `DoubleHistogram` fits durations; `LongHistogram` fits sizes or integer counts. Analysis quality depends on consistent units, bucket boundaries, attributes, and schemas across instances. When bucket boundaries accurately reflect the latency domain and SLO thresholds, histograms help detect tail latency, compute goal attainment ratios, and link selected measurements to traces for deeper investigation.
