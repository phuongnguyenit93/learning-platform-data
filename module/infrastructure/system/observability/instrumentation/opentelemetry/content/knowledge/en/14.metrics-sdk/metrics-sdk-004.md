# Aggregation: Sum, Last Value, Histogram, and Choosing the Right Option

In OpenTelemetry Metrics, instruments record measurements, while SDK aggregation determines how those measurements are combined into metric data points for export. The same set of measurements can be represented as a cumulative sum, a last observed value, or a bucketed distribution. Choosing the wrong aggregation can make dashboards double-count, lose fluctuation details, or produce histograms unsuitable for operational questions.

In Java/Spring Boot applications, instruments such as Counter, UpDownCounter, Histogram, and ObservableGauge have distinct semantics. The SDK typically selects a sensible default aggregation for each instrument type, while Views let you change aggregation, target specific instruments, or drop unneeded metrics. Aggregation must also be distinguished from temporality: aggregation defines how measurements are combined, whereas temporality defines whether a data point represents a time interval or the entire cumulative lifetime.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module and focuses on Sum, LastValue, Histogram, and aggregation choices in the OpenTelemetry SDK. The goal is to choose aggregations matching data semantics, control cardinality, configure Views in Java/Spring Boot, and understand how MetricReader exports data via OTLP to the Collector.

## 1. Measurement, Aggregation, and Data Point

An instrument receives measurements from the application. The SDK groups measurements by metric stream and attribute set, then applies aggregation to produce data points.

~~~mermaid
flowchart TD
    A["Instrument in application code"] --> B["Measurements"]
    B --> C["Group by attributes"]
    C --> D["SDK Aggregation"]
    D --> E["Metric data points"]
    E --> F["MetricReader"]
    F --> G["OTLP Exporter"]
    G --> H["OpenTelemetry Collector"]
~~~

For example, a service records order processing duration:

~~~java
processingDuration.record(0.18, Attributes.of(
    AttributeKey.stringKey("operation"), "validate"
));

processingDuration.record(0.42, Attributes.of(
    AttributeKey.stringKey("operation"), "validate"
));

processingDuration.record(0.31, Attributes.of(
    AttributeKey.stringKey("operation"), "persist"
));
~~~

The SDK does not necessarily export each `record()` call as a separate event. For a Histogram, it aggregates measurements per attribute set into observation count, sum, and buckets. For a Sum instrument, values are summed per attribute set. For LastValue, the SDK retains the most recently observed value for each attribute set.

Concepts to distinguish:

| Concept | Role |
|---|---|
| Instrument | API called by the application to record measurements |
| Measurement | Value recorded at a point in time |
| Attribute set | Dimension group used to distinguish data points |
| Aggregation | Rule for combining measurements into data points |
| MetricReader | Collects metric data from the SDK periodically or via a reader mechanism |
| Exporter | Transmits metric data to a Collector or backend |
| Temporality | How data points represent the measurement window: cumulative or delta |

Aggregation is a data semantics decision, not merely a way to compress numbers. If data represents request counts, Sum makes sense; if data represents active workers at observation time, LastValue makes sense; if data represents durations needing p95 analysis, Histogram is typically appropriate.

## 2. Sum Aggregation

Sum aggregation adds measurements belonging to the same metric stream and attribute set. This is the right choice for additive quantities such as request counts, bytes, or completed tasks.

### 2.1 Counter and UpDownCounter

Counter is a synchronous instrument that only increases or records non-negative values. Example:

~~~java
LongCounter requests = meter.counterBuilder("http.server.request.count")
    .setDescription("Number of completed HTTP requests")
    .setUnit("{request}")
    .build();

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
));
~~~

Calls to `add()` with the same attribute set are summed into a Sum. If there are 50 POST requests on route `/orders` in the measurement window, the data point reflects a total of 50 according to the temporality used by the reader.

UpDownCounter also uses Sum aggregation by default, but allows positive or negative measurements. It fits quantities that change bidirectionally, such as open connections: opening a connection adds 1, closing a connection subtracts 1. This is a sum of deltas/changes, not a LastValue snapshot.

~~~java
LongUpDownCounter activeConnections =
    meter.upDownCounterBuilder("db.client.connections.active")
        .setDescription("Current active database connections")
        .setUnit("{connection}")
        .build();

activeConnections.add(1);
activeConnections.add(-1);
~~~

Ensure every increment/decrement reflects an actual lifecycle event. If the application misses a decrement path, the cumulative total will drift from the actual connection count.

### 2.2 ObservableCounter and ObservableUpDownCounter

Asynchronous observable instruments receive values via callbacks when the SDK collects metrics. ObservableCounter has monotonically increasing semantics; ObservableUpDownCounter allows observed values to change in both directions. Both are typically aggregated as Sum according to their instrument type.

Do not confuse a callback returning an observed value with LastValue aggregation. ObservableCounter can be summed according to counter semantics, whereas ObservableGauge typically uses LastValue to reflect a snapshot.

### 2.3 When should Sum not be used?

Do not use Counter for a value that can decrease, such as active thread count or current connections. If you sum snapshots 12, 14, and 11, the result 37 is no longer the active thread count. Use ObservableGauge or an instrument suited for snapshots.

Do not use Sum to accumulate individual request durations if the question requires distribution or percentiles. Sum duration gives total processing time, but cannot tell you p50, p95, or variance. Use Histogram when a distribution is needed.

## 3. LastValue Aggregation

LastValue retains the latest measurement for each attribute set during collection. It suits values describing state or a snapshot at collection time, such as current thread count, heap usage, or observed queue length.

### 3.1 ObservableGauge

ObservableGauge is an asynchronous instrument typically paired with LastValue aggregation. The callback reads a snapshot from a state source during each collection:

~~~java
meter.gaugeBuilder("jvm.worker.pool.active")
    .ofLongs()
    .setDescription("Number of active worker threads")
    .setUnit("{thread}")
    .buildWithCallback(measurement -> {
        measurement.record(
            workerPool.getActiveCount(),
            Attributes.of(
                AttributeKey.stringKey("pool.name"), "application"
            )
        );
    });
~~~

The callback is invoked during collection, not on every request. It should read state quickly, never block the collection thread, and avoid slow I/O. For each attribute set, emit one clear snapshot per collection; avoid recording multiple conflicting values for the same attribute set.

### 3.2 LastValue is not an average

Suppose an ObservableGauge observes 10, 15, and 12 across consecutive collections. LastValue at the final collection reports the latest value, 12. It is not:

- Sum: 37.
- Average: 12.33.
- Maximum: 15.

If you need an average or distribution of values within an interval, choose another aggregation/instrument or process appropriate data in the backend. LastValue only answers "what was the most recently observed value?".

### 3.3 Snapshot interpretation limits

A gauge may be collected periodically. If values fluctuate between two collections, the backend only sees snapshots at sampling times. It does not capture every intermediate state. Therefore, LastValue is well suited for current-state dashboards, but insufficient for capturing every short-lived spike if the collection interval is too coarse.

If you need to track peaks or variation within an interval, consider a Histogram, a dedicated metric, or event recording under a different design.

## 4. Histogram Aggregation

Histogram aggregates multiple measurements into a distribution. It is an essential choice for latency, payload size, processing time, or continuous quantities requiring percentile analysis.

An explicit bucket histogram typically provides:

- Count: number of recorded measurements.
- Sum: sum of the measurements.
- Bucket counts: number of measurements falling into each range.
- Optionally min/max if supported by the SDK and export format.

Example recording processing duration:

~~~java
DoubleHistogram requestDuration =
    meter.histogramBuilder("orders.request.duration")
        .setDescription("Duration of order request processing")
        .setUnit("s")
        .build();

requestDuration.record(0.12);
requestDuration.record(0.38);
requestDuration.record(1.25);
requestDuration.record(2.40);
~~~

The SDK groups values into buckets. The backend can use bucket counts to estimate percentiles or compare distributions. Histogram does not retain individual raw measurements as an event list.

### 4.1 Explicit bucket histogram

Explicit bucket histogram uses bucket boundaries defined by configuration. Example:

~~~text
Boundaries: 0.1, 0.25, 0.5, 1, 2.5, 5 seconds

Bucket:
  <= 0.1
  > 0.1 and <= 0.25
  > 0.25 and <= 0.5
  > 0.5 and <= 1
  > 1 and <= 2.5
  > 2.5 and <= 5
  > 5
~~~

Buckets should match operational thresholds. For an API with latency SLOs of 300 ms and 1 second, bucket boundaries should be granular enough around those thresholds. If all requests fall into one wide bucket, the histogram lacks the resolution to analyze p95 near the threshold.

### 4.2 Reading a histogram properly

Suppose an interval has 100 requests and cumulative buckets report:

| Boundary | Requests <= boundary |
|---|---:|
| 100 ms | 20 |
| 250 ms | 65 |
| 500 ms | 90 |
| 1 s | 98 |
| 2 s | 100 |

We know 65 requests completed in at most 250 ms, and 90 requests in at most 500 ms. Percentiles can be estimated from buckets, though accuracy depends on bucket width and the backend's interpolation method. Exact per-request latency cannot be deduced from bucket counts alone.

### 4.3 Choosing bucket boundaries from SLOs

Choose bucket boundaries based on:

- Actual SLOs and alert thresholds.
- Typical latency ranges and tail behavior.
- Resolution needed for p50/p95/p99.
- Bucket count and storage cost.
- Ability to aggregate histograms across multiple instances.

Do not pick too few buckets and lose resolution; nor pick hundreds of buckets for every metric if the backend and analysis do not need them. Boundaries must be consistent across services/instances so data can be merged accurately.

## 5. ExponentialHistogram and Other Histogram Options

Besides explicit buckets, the SDK can support Base2 Exponential Histogram. This histogram type uses power-of-2 scaled buckets and a scale factor to adjust resolution. It represents wide value ranges with an adaptive bucket structure, useful when latency or size spans many orders of magnitude.

General characteristics:

| Type | Representation | Advantages | Considerations |
|---|---|---|---|
| Explicit bucket histogram | Fixed configured boundaries | Easy to understand, aligns with specific SLOs, widely compatible | Boundaries chosen upfront; many buckets increase size |
| Base2 Exponential Histogram | Power-of-2 scaled buckets | Flexibly covers wide value ranges | Backend/exporter must support and interpret it properly |
| LastValue | Single most recent value | Good for snapshots | Does not represent a distribution |
| Sum | Sum of measurements | Good for counts or additive changes | Does not retain distribution |

Not every backend or export path supports all histogram types equally. Before choosing ExponentialHistogram, verify that the SDK, OTLP pipeline, Collector processors, and backend all support that data type. If broad compatibility or SLO-pinned buckets are needed, explicit bucket histogram is often easier to operate.

## 6. Default Aggregation and How the SDK Chooses Defaults

The SDK selects a default aggregation based on instrument type. The goal is to preserve sensible semantics without requiring applications to configure every metric manually.

Common mapping:

| Instrument | Common default aggregation | Meaning |
|---|---|---|
| Counter | Sum | Adds monotonic counts/amounts |
| UpDownCounter | Sum | Adds positive/negative changes |
| ObservableCounter | Sum | Monotonic observed total |
| ObservableUpDownCounter | Sum | Observed total that can rise/fall |
| ObservableGauge | LastValue | Latest snapshot |
| Histogram | Explicit bucket histogram | Distribution of measurements |

Default aggregation is a starting point, not a requirement that every metric use the default. A View can change aggregation for a specific metric when needed, while preserving data semantics.

For example, changing a latency Histogram to LastValue discards the distribution over the interval. Changing a snapshot ObservableGauge to Sum adds snapshots together and produces a meaningless number. View configuration should be guided by instrument semantics and operational questions.

## 7. Configuring View to Select Aggregation in the Java SDK

Views allow selecting target instruments and defining the aggregation for a metric stream. You can use a View to set appropriate names/descriptions, restrict attributes, or choose a non-default aggregation.

Illustrative example configuring explicit bucket histogram for a specific instrument:

~~~java
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;

InstrumentSelector selector = InstrumentSelector.builder()
    .setName("orders.request.duration")
    .build();

View latencyView = View.builder()
    .setAggregation(Aggregation.explicitBucketHistogram())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, latencyView)
    .build();
~~~

Exact configuration and Aggregation overloads may vary across OpenTelemetry Java SDK versions. Use a BOM to align versions and check the API of the selected artifact. Views apply to metric streams matching the selector; the more specific the selector, the easier it is to control the scope of changes.

### 7.1 Choosing aggregation for a specific metric

For example, an ObservableGauge needs to retain the latest snapshot, while counters retain default Sum. If you want to explicitly declare LastValue:

~~~java
InstrumentSelector queueSelector = InstrumentSelector.builder()
    .setName("messaging.queue.depth")
    .build();

View queueView = View.builder()
    .setAggregation(Aggregation.lastValue())
    .build();
~~~

For metrics that do not need to be exported, the SDK can use Drop aggregation via a View. This controls metric streams at the SDK level; use caution because dropped metrics will never reach the Collector for further processing.

~~~java
InstrumentSelector noisySelector = InstrumentSelector.builder()
    .setName("debug.internal.measurement")
    .build();

View dropView = View.builder()
    .setAggregation(Aggregation.drop())
    .build();
~~~

Only drop a metric once confirmed it is unnecessary for operations, alerts, or investigation. If you want to keep the metric while reducing dimensions, prefer configuring an attribute filter or designing leaner instruments rather than dropping everything.

### 7.2 InstrumentSelector and View scope

A View can match by instrument name and other supported criteria such as type, unit, or instrumentation scope depending on SDK version. Avoid creating multiple overlapping Views for the same metric without understanding how the SDK generates the resulting metric streams.

Keep metric names stable with clear units. Do not build dynamic metric names containing tenant, request, or ID values; use bounded attributes for classification.

## 8. Attribute Sets, Cardinality, and Aggregation

Aggregation is computed per attribute set. If a Counter records the same metric name with different attributes, the SDK creates separate data points for each attribute combination.

Example:

~~~java
requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders"
));

requests.add(1, Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
));
~~~

Two distinct attribute sets produce two separate data point series. This is useful when analyzing by method or route template.

If you add `user.id`, `order.id`, `request.id`, or full URLs containing IDs into metric attributes, combinations can grow rapidly. High cardinality increases SDK memory, export payload size, and backend cost. Use route templates instead of concrete URLs, group status codes into bounded classes, and avoid per-request unique IDs.

### 8.1 Cardinality limits and overflow

The SDK can apply cardinality limits to metric streams. When the number of attribute sets exceeds the limit, additional measurements may be collapsed into an overflow aggregation point instead of creating separate data points for each combination. Overflow behavior and representation depend on the SDK/spec implementation version.

Cardinality limits are a resource guardrail, not a substitute for good attribute design. If dashboards need analysis along meaningful dimensions, choose bounded dimensions upfront and monitor SDK metrics for overflow/dropped measurements if provided.

### 8.2 Attribute filters in View

Views can restrict which attributes are retained for a metric stream. This removes unneeded dimensions, lowers cardinality, and reduces exported data. When filtering, ensure you do not strip dimensions required for alerts or analysis.

Do not pass sensitive data into metric attributes expecting a View to strip it later. The data may already exist in the SDK or pipeline before the View runs; it is best not to record it at the instrument level in the first place.

## 9. Aggregation Differs from Temporality

Aggregation and temporality are often confused because both affect the shape of exported metric data.

- **Aggregation:** how measurements are combined, e.g., Sum, LastValue, Histogram.
- **Temporality:** how data points represent time, e.g., cumulative or delta.

A Sum aggregation can be exported with cumulative temporality or delta temporality depending on the MetricReader/exporter and configuration. The aggregation remains Sum; temporality changes the time span of reported values.

### 9.1 Cumulative temporality

With cumulative temporality, data points typically represent the total since the series collection start time or corresponding reset. Counters can increase monotonically across exports. The backend must handle resets and start times properly.

### 9.2 Delta temporality

With delta temporality, data points represent the change during a single collection interval. After export, the next interval reports newly occurring values. The backend must sum deltas if a total over time is needed.

Illustrative example with a Counter:

| Interval | New measurements | Delta | Cumulative |
|---|---:|---:|---:|
| 1 | 5 | 5 | 5 |
| 2 | 3 | 3 | 8 |
| 3 | 4 | 4 | 12 |

Do not sum cumulative 5 + 8 + 12 into 25; cumulative at interval 3 already includes previous intervals. Conversely, if receiving deltas 5, 3, 4, they can be summed to get 12 over the entire window.

Temporality must be compatible across exporter, Collector, and backend. When investigating double-counted numbers or resets, verify temporality and backend handling before concluding the aggregation is wrong.

## 10. MetricReader and Exporter: Collect First, Then Export

SDK aggregation creates metric data points in the pipeline. MetricReader decides when collection occurs and how data is read; the exporter transmits data out. Neither component is an aggregation.

Example configuring PeriodicMetricReader and an OTLP exporter:

~~~java
import java.time.Duration;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();
~~~

In a complete configuration, attach Resource to MeterProvider and register Views before building. PeriodicMetricReader collects periodically; the OTLP exporter sends metric data to the Collector. The Collector can process it further with processors and forward it to a backend.

A 30-second interval is an example. A shorter interval makes new metrics appear faster but increases export frequency; a longer interval reduces overhead but increases observability latency. Pick an interval based on alerting requirements, load, and backend capacity.

## 11. Integrating Aggregation with Spring Boot

MeterProvider is typically managed as a singleton bean in the application. Views and MetricReaders must be configured before the provider is built; once the provider is running, do not create new providers per request.

~~~java
@Configuration
public class MetricsConfiguration {
    @Bean(destroyMethod = "close")
    SdkMeterProvider meterProvider(Resource resource) {
        OtlpGrpcMetricExporter exporter =
            OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        PeriodicMetricReader reader =
            PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .build();

        InstrumentSelector selector = InstrumentSelector.builder()
            .setName("orders.request.duration")
            .build();

        View view = View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram())
            .build();

        return SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(reader)
            .registerView(selector, view)
            .build();
    }
}
~~~

Imports and Resource factories are omitted to focus on metrics configuration. Spring calls `close()` when the context stops, allowing the provider and reader to release resources and flush pending data according to implementation capabilities.

Business services receive Meter or instruments via constructor injection. Do not create a separate MeterProvider in each service or per request; doing so fragments metric streams and increases overhead.

## 12. Choosing Aggregation by Operational Question

| Question | Appropriate instrument/aggregation | Why |
|---|---|---|
| How many requests completed? | Counter + Sum | Counts additive events |
| How do open connections change? | UpDownCounter + Sum or ObservableGauge + LastValue | Can represent changes or snapshot state |
| What is the current queue depth? | ObservableGauge + LastValue | Needs latest snapshot |
| What is the request latency distribution? | Histogram | Needs count, buckets, and percentiles |
| How are payload sizes distributed? | Histogram | Needs value range observation |
| How much heap is currently used? | ObservableGauge + LastValue | Snapshot value |
| Total bytes sent in the measurement window? | Counter + Sum | Monotonically additive quantity |
| An internal metric is no longer needed? | View + Drop | Do not export that metric stream |

Before choosing an aggregation, ask:

1. Is the measurement an increasing event, bidirectional change, snapshot, or distribution observation?
2. Is a total, current value, or percentile needed?
3. Which attributes are needed for grouping?
4. How large can the number of attribute combinations grow?
5. Does the backend support the chosen aggregation/histogram format?
6. Is the reader/exporter temporality compatible with the backend?
7. Does a View drop dimensions or metrics required for alerts?

## 13. Testing Aggregation and Diagnostics

You can test metrics using an in-memory reader/exporter from the SDK testing artifact without a production backend. Verify aggregation types and post-collection results rather than only asserting that instruments were created successfully.

A test suite should verify:

- Counter with multiple `add()` calls produces the expected Sum per attribute set.
- UpDownCounter sums both positive and negative values properly.
- ObservableGauge reflects the latest snapshot.
- Histogram has accurate count, sum, and bucket counts.
- View selector applies only to the intended metric stream.
- Drop aggregation removes only the selected stream.
- Attribute filters and cardinality limits do not drop critical dimensions.
- Reader/exporter uses the temporality expected by the backend.

Diagnostic table:

| Symptom | Possible cause | How to check |
|---|---|---|
| Counter is doubled | Backend sums cumulative as delta or duplicate ingest | Check temporality, start time, and export retries |
| Gauge displays rising total | Sum used for snapshot data | Choose LastValue or appropriate gauge instrument |
| Histogram lacks p95 | Backend did not receive proper histogram or wrong query | Check metric type, buckets, and backend support |
| p95 is too coarse | Bucket boundaries too wide | Adjust boundaries around SLO |
| Metric stream disappears | View selector mismatch or Drop in use | Check selector, View, and metric name |
| SDK uses high memory | High cardinality or too many attribute sets | Reduce dimensions, set limits, monitor overflow |
| Metrics across services cannot aggregate | Inconsistent units, names, or bucket boundaries | Standardize semantic conventions and Views |
| Metrics arrive slowly | Collection interval too long or export bottleneck | Check reader interval, queue, and Collector |

## 14. Workflow for Configuring Aggregation for a New Metric

When adding a metric in Spring Boot:

1. Define the operational question to answer.
2. Choose an instrument with matching semantics: Counter, UpDownCounter, ObservableGauge, or Histogram.
3. Use default aggregation or create a View when changes are needed.
4. Select attributes with bounded cardinality and no sensitive data.
5. For Histogram, define bucket boundaries or exponential format aligned with SLOs and backend support.
6. Attach a consistent Resource to MeterProvider.
7. Register MetricReader and exporter with appropriate temporality.
8. Test aggregation results and attribute sets.
9. Verify data at the Collector and backend.
10. Monitor cardinality, export errors, and collection latency in production.

Aggregation defines how measurements become metric data points. Sum suits additive quantities, LastValue suits snapshots, Histogram suits distributions, and ExponentialHistogram is useful when representing wide value ranges. By selecting semantically accurate aggregations, scoping Views clearly, and controlling cardinality/temporality, Java/Spring Boot metrics will provide reliable numbers for dashboards, alerts, and operational analysis.
