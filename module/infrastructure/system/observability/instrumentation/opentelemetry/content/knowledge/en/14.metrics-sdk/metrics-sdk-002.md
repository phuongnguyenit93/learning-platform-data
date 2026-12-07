# View: Selecting Instruments and Configuring Measurement Streams

A Java/Spring Boot application may record the number of orders created, the number of in-flight requests, the duration of payment service calls, and background queue depth. Each metric type needs an appropriate instrument. After an instrument records a measurement, the OpenTelemetry SDK aggregates the data into a metric stream for MetricReader to collect and the exporter to send to a Collector or backend.

`Meter` and instruments define what the application measures. **View** determines which instruments the SDK selects and how measurements are represented as metric streams: which name to keep, which aggregation to use, which attributes to retain, and how to cap cardinality. With Views, you can adjust how metrics are exported without modifying every measurement call in business code.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this section focuses on selecting instruments and configuring measurement streams so traces, metrics, and logs share consistent context. Metrics have their own pipeline; trace sampling decisions do not determine which metric measurements are aggregated.

## 1. Metrics Data Flow in the OpenTelemetry SDK

A metric typically flows through the following layers:

1. The application obtains a `Meter` from `OpenTelemetry` by instrumentation scope.
2. `Meter` creates instruments such as Counter, UpDownCounter, Histogram, or Observable Gauge.
3. Application code records measurements with attributes.
4. The SDK applies Views to select instruments and configure metric streams.
5. Aggregation combines measurements into data points.
6. MetricReader collects data periodically or according to the chosen reader mechanism.
7. Exporter transmits metrics to the Collector or backend.

```mermaid
flowchart LR
    A[Application code] --> B[Meter / Instrument]
    B --> C[Measurements + Attributes]
    C --> D[View selection]
    D --> E[Aggregation]
    E --> F[MetricReader]
    F --> G[Exporter / OTLP]
    G --> H[Collector]
    H --> I[Metrics backend]
```

Resource describes the service emitting the metric, such as `service.name=orders-api`. Instrumentation scope describes the library creating the metric, such as `com.example.orders.metrics`. Metric name, unit, description, and data point attributes describe the measurement. View configures how these elements become a metric stream before being collected by the reader.

## 2. Choosing the Right Instrument Type

Choose an instrument based on the semantics of the quantity being measured, not merely the Java data type.

| Instrument | Measurement rule | Use case | Example |
|---|---|---|---|
| Counter | Monotonically increasing only, never decreases | Counting cumulative events | Number of successfully created orders |
| UpDownCounter | Can increase or decrease | Counting active/existing quantities | In-flight requests, pending tasks |
| Histogram | Records multiple values to aggregate a distribution | Duration, size, quantity | Order processing duration |
| Observable Gauge | Reads current value via callback during SDK collection | Instantaneous state | Queue depth, open connections |
| Observable Counter | Reads an increasing cumulative sum via callback | Counters managed by external libraries | Total bytes from a runtime |
| Observable UpDownCounter | Reads a current sum that can rise/fall via callback | Current count from external source | Number of active workers |

Important principles:

- Use Counter for events occurring, not to represent a current state value.
- Use UpDownCounter when the application actively records both increments and decrements.
- Use Histogram when you need distribution analysis rather than just a sum or last value.
- Use Observable Gauge when a value is read from current state at collection time.
- Avoid creating a new instrument per request or per attribute value; instruments should be created once and reused.

## 3. Creating a Meter and Synchronous Instruments

Example metrics library for an order service:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final String SCOPE_NAME =
            "com.example.orders.metrics";
    private static final String SCOPE_VERSION = "1.3.0";

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final LongCounter createdOrders;
    private final LongUpDownCounter inFlightRequests;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
                SCOPE_NAME,
                SCOPE_VERSION);

        createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();

        inFlightRequests = meter.upDownCounterBuilder(
                        "app.requests.in_flight")
                .setDescription("Number of in-flight requests")
                .setUnit("{request}")
                .build();

        processingDuration = meter.histogramBuilder(
                        "app.order.processing.duration")
                .setDescription("Duration of order creation processing")
                .setUnit("s")
                .build();
    }

    public void recordCreated(String channel) {
        createdOrders.add(1, Attributes.of(CHANNEL, channel));
    }

    public void requestStarted() {
        inFlightRequests.add(1);
    }

    public void requestFinished() {
        inFlightRequests.add(-1);
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(
                seconds,
                Attributes.of(CHANNEL, channel));
    }
}
```

In this example, the Meter belongs to scope `com.example.orders.metrics` version `1.3.0`. Counter tracks total created orders; UpDownCounter tracks active requests; Histogram records processing duration per execution. Instruments are created in the constructor and reused, while measurements are recorded when business operations occur.

With UpDownCounter, ensure every increment has a corresponding decrement path, even when processing fails. In a real service, call `requestStarted()` before starting and `requestFinished()` in a `finally` block so the in-flight request count does not drift upward indefinitely.

```java
orderMetrics.requestStarted();
try {
    orderService.submit(command);
} finally {
    orderMetrics.requestFinished();
}
```

## 4. Histogram for Duration and Distribution

Histogram is suitable when you need to understand latency distribution, payload sizes, or item counts. Each execution records a value:

```java
long startedAt = System.nanoTime();
try {
    orderService.submit(command);
} finally {
    double elapsedSeconds =
            (System.nanoTime() - startedAt) / 1_000_000_000.0;
    orderMetrics.recordDuration(elapsedSeconds, command.channel());
}
```

Do not record only an average if the goal is to detect slow distribution tails. A Histogram aggregates count, sum, and buckets; the backend can use buckets to estimate quantiles according to the storage system's capabilities. For latency, choose seconds (`s`) as the unit and buckets aligned with the service's SLO.

For example, a checkout API aiming to handle most requests under one second may need denser buckets around 100 ms to 1,500 ms. A background job running for tens of seconds needs different buckets. Do not apply a single default bucket set to all metrics if their value ranges differ significantly.

## 5. Observable Gauge for Current State

Observable instruments do not record measurements on every change. Instead, the SDK invokes a callback during collection to read the current value.

```java
import io.opentelemetry.api.metrics.ObservableLongGauge;
import io.opentelemetry.api.metrics.Meter;
import java.util.concurrent.BlockingQueue;

public final class QueueMetrics implements AutoCloseable {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(Meter meter, BlockingQueue<?> queue) {
        queueDepth = meter.gaugeBuilder("app.worker.queue.depth")
                .ofLongs()
                .setDescription("Number of pending tasks in the worker queue")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(queue.size()));
    }

    @Override
    public void close() {
        queueDepth.close();
    }
}
```

Callbacks must be short, non-blocking, and free of side effects. The SDK may invoke callbacks during a collection cycle; do not use callbacks for network reads, slow database queries, or mutating business state. If the data source might be unavailable, define error handling and avoid stalling the entire collection process.

Keep a reference to the observable instrument so you can close the callback when the component stops. In Spring Boot, manage bean lifecycle so callbacks do not continue accessing closed resources.

## 6. Attributes as Analysis Dimensions of a Metric

Attributes split a metric into data point series along analysis dimensions. For example, an orders counter can be grouped by `channel=web|mobile` or `result=success|failure`.

Only add attributes when there is a specific operational question to answer. Each attribute combination can produce a separate data point, so the number of combinations grows rapidly as more dimensions are added.

| Suitable attribute | Attribute to avoid |
|---|---|
| `app.order.channel=web` | `app.order.id=ORD-...` |
| `app.operation.outcome=success` | `user.email=...` |
| `http.route=/orders/{id}` | `url.full=https://.../orders/unique-id` |
| `error.type=TimeoutException` | `exception.message=<dynamic content>` |
| `app.dependency.name=inventory` | `trace.id=<unique per request>` |

Do not use user ID, order ID, session ID, trace ID, IP address, or exception message content as metric dimensions. These values have high cardinality, inflate time series counts and storage costs, and can leak sensitive data.

For HTTP, use a route template instead of the full URL. For errors, prefer error types or error codes with bounded value sets. For potentially user-controlled values, normalize or map them to an enum before recording.

## 7. What is a View and What Problem Does It Solve?

A View is an SDK rule applied to one or more instruments based on a selector. A View can:

- Select instruments by name, type, and supported scope metadata.
- Rename the metric stream or change its description.
- Choose an aggregation, such as explicit bucket histogram or drop.
- Filter which attributes are kept in the metric stream.
- Set a cardinality limit for the stream if supported by the SDK API/version.

A View is not an instrument and does not record measurements. It configures how the SDK creates a metric stream from an instrument used by the application. If no matching View is registered, the SDK applies default aggregation and default attribute behavior based on instrument type.

For example, application code can record the Histogram `app.order.processing.duration`, while a View configures buckets matching the checkout SLO. When measurement requirements change, the team can adjust the View without editing every `record()` call site.

## 8. Selecting Instruments with InstrumentSelector

`InstrumentSelector` identifies which instruments a View applies to. You can match by instrument name and type. The more specific the selector, the easier it is to avoid applying an aggregation to the wrong metric.

Example registering a View for the order processing duration Histogram:

```java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.List;

InstrumentSelector durationSelector = InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("app.order.processing.duration")
        .build();

View durationView = View.builder()
        .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.01, 0.025, 0.05, 0.1, 0.25,
                        0.5, 1.0, 1.5, 2.5, 5.0)))
        .build();
```

The selector requires an instrument with the exact name and Histogram type. The View chooses explicit bucket aggregation with boundaries in seconds. Some API/SDK versions also provide selector criteria for meter name, meter version, or scope; use those criteria when multiple libraries share instruments with the same name.

## 9. Registering Views in SdkMeterProvider

Views must be registered before building `SdkMeterProvider`, because the provider uses these Views when creating metric streams.

```java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.List;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(metricReader)
        .registerView(
                InstrumentSelector.builder()
                        .setType(InstrumentType.HISTOGRAM)
                        .setName("app.order.processing.duration")
                        .build(),
                View.builder()
                        .setDescription(
                                "Order processing duration distribution per SLO")
                        .setAggregation(Aggregation.explicitBucketHistogram(
                                List.of(0.01, 0.025, 0.05, 0.1, 0.25,
                                        0.5, 1.0, 1.5, 2.5, 5.0)))
                        .build())
        .build();
```

This example assumes `resource` and `metricReader` are already initialized. `registerView()` binds the View to the selector before the provider is built. Application code continues recording to the same instrument name and type; the SDK exports the metric stream with the selected aggregation.

Choose View names and selectors intentionally. If a selector is too broad, one View may affect multiple unintended instruments. If multiple Views match the same instrument, the SDK can create multiple streams; this is useful when two different aggregations are needed, though it can also increase exported data volume.

## 10. Aggregation Determines How Data Is Combined

Aggregation turns measurements into data points. Common forms:

| Aggregation | Produced data | When appropriate |
|---|---|---|
| Sum | Sum of measurements | Counter and UpDownCounter |
| Last Value | Latest value in the interval | Gauge or observable instruments |
| Explicit Bucket Histogram | Count/sum and counts across predefined buckets | Latency, payload size, queue wait |
| Exponential Histogram | Exponential-scale buckets adapting across orders of magnitude | Distributions spanning a wide range |
| Drop | Do not export streams for selected instruments | Eliminating unneeded or duplicate metrics |

Do not select histogram aggregation for every counter just to get more detail. Counters measure cumulative totals; histograms measure the distribution of recorded values. If latency distribution is needed, the instrument must be a Histogram from the start. A View can adjust stream aggregation, but it cannot turn measurements recorded with the wrong semantics into valid data.

## 11. Renaming and Filtering Attributes with View

A View can change a metric stream's name or restrict which attributes are retained. For example, a legacy library might emit an instrument with a long internal name; a View can rename the stream to match system conventions. However, renaming should be managed like a schema change because existing dashboards, alerts, and queries may depend on the old name.

Attribute filters are useful when an instrument records many dimensions but the backend only needs a subset. For example, an HTTP metric may need `http.request.method`, `http.route`, and `http.response.status_code`, without every attribute added by an internal library.

When filtering:

1. Keep dimensions needed for alerts and analysis.
2. Exclude unique IDs, dynamic URLs, or sensitive data.
3. Verify the View does not accidentally drop `service` or critical dimensions.
4. Compare streams before and after changes using a test exporter.
5. Update dashboards/alerts if the metric name or attribute schema changes.

The attribute filter configuration API may vary across OpenTelemetry Java SDK versions. Check `View.builder()` signatures in your application's dependency version before using filters in production code.

## 12. Cardinality Limits and Controlling Time Series Counts

Metric cardinality is the number of distinct attribute value combinations. For example, a counter with 4 channels and 3 outcomes can create at most 12 combinations. Adding `order.id` with millions of values can grow data points into the millions.

A View can provide a cardinality limit for a metric stream in supported SDK versions. When the limit is exceeded, the SDK applies an overflow mechanism per the specification to cap the number of tracked series. Cardinality limits are a last line of defense; they do not replace choosing proper attributes from the start.

Design in this order:

- Choose dimensions with small, meaningful value sets.
- Normalize routes, providers, outcomes, and error types.
- Do not put unique identifiers into metric attributes.
- Set cardinality limits aligned with backend limits.
- Monitor overflow or unexpected series growth.

Do not raise the limit just to keep all values if the source of cardinality is a dynamic ID. Fix the instrument attributes first.

## 13. MetricReader, Exporter, and Temporality

`MetricReader` determines how the SDK collects metrics. With OTLP push, `PeriodicMetricReader` typically collects periodically and sends data via a metric exporter:

```java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import java.time.Duration;

OtlpGrpcMetricExporter metricExporter =
        OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

PeriodicMetricReader metricReader =
        PeriodicMetricReader.builder(metricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build();
```

A 30-second interval is an example. A shorter interval updates data faster but increases export frequency and backend load. A longer interval reduces overhead but delays dashboards and alerts.

Exporters and readers are also tied to **aggregation temporality**:

- **Cumulative:** data points represent the total from a starting point up to now or until a reset.
- **Delta:** data points represent the increment during an interval.

The backend must understand the temporality sent by the exporter. For the same metric, if a backend treats cumulative as delta or vice versa, totals can be miscounted or gaps can appear. Check exporter temporality capabilities and backend requirements rather than assuming all exporters use the same setting.

## 14. Resource, Scope, and Metric Stream

A metric stream is identified by metadata such as Resource, instrumentation scope, and the metric descriptor. This allows the backend to distinguish the same metric name emitted by different services or libraries.

| Component | Example | Meaning |
|---|---|---|
| Resource | `service.name=orders-api`, `deployment.environment.name=production` | Service and environment emitting the metric |
| Scope | `com.example.orders.metrics`, version `1.3.0` | Library creating the instrument |
| Metric name | `app.order.processing.duration` | Quantity being measured |
| Unit | `s` | Measurement unit |
| Description | `Duration of order creation processing` | Explanation of metric meaning |
| Data point attributes | `app.order.channel=web` | Analysis dimension of each data point |

Do not use Views to replace Resource. `service.name` and environment belong to Resource; library name belongs to scope; route/channel/outcome belong to metric attributes. Keeping these layers separate keeps queries and dashboards consistent.

## 15. Metrics Pipeline in OpenTelemetry Collector

After the exporter sends OTLP metrics, the Collector ingests them with a receiver and processes them in a metrics pipeline. A pipeline can use `memory_limiter`, `batch`, and a suitable exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is a minimal metrics pipeline example. `tail_sampling` is a trace processor and does not apply to metrics. If you need to filter or transform metric attributes, use processors compatible with your Collector version and verify their impact on metric names, temporality, and dimensions.

In real environments, configure TLS/authentication and endpoints according to your deployment infrastructure. `insecure: true` is shown only for isolated test networks.

## 16. Views and Instruments Do Not Fix Improperly Recorded Data

Views apply when the SDK creates a metric stream from an instrument. They do not change the semantics of `counter.add()` or `histogram.record()` calls in source code. If an instrument is defined with the wrong type, a View cannot turn it into a valid measurement.

Example:

- Recording completed request counts with a Counter is correct.
- Recording in-flight requests with a monotonically increasing Counter is wrong; use UpDownCounter or Observable Gauge depending on how updates occur.
- Recording latency with a Counter summing durations cannot provide a distribution; use Histogram.
- Using Observable Gauge for queue depth makes sense because current state needs to be read at collection time.

A View can change a Histogram's aggregation or drop a stream, but it cannot reconstruct individual latency values if the application only recorded a sum. Therefore, choose the right instrument first, then use Views to tune export behavior.

## 17. Testing Instruments and Views

Before deploying, test metric streams using an in-memory reader or test exporter compatible with your SDK version. Recommended scenarios:

1. Call Counter multiple times and verify the total count and attributes.
2. Increment and decrement UpDownCounter and verify the final value.
3. Record Histogram values on both sides of bucket boundaries and verify count/sum/buckets.
4. Update the queue, trigger collection, and verify Observable Gauge reads the current value.
5. Register a View selector by name and type, and verify only the target instrument is affected.
6. Verify attribute filters and cardinality limits do not unintentionally drop key dimensions.
7. Inspect metric name, unit, description, and temporality in OTLP output.
8. Confirm Resource and instrumentation scope are preserved through the Collector to the backend.

When modifying a View in a release, compare before/after output and review dashboards, alerts, and recording rules. Changing aggregation or metric names can break existing queries.

## 18. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using Counter for values that rise and fall | Metric only increases and does not reflect current state | Use UpDownCounter or Observable Gauge |
| Performing slow I/O inside Gauge callback | Collection is blocked or delayed | Callback should read state quickly without blocking |
| Using Counter to measure latency | No useful distribution or quantiles | Use Histogram with appropriate unit and buckets |
| Creating instruments per request | Difficult scope management and higher overhead | Create instruments once and reuse them |
| Adding unique IDs to attributes | Cardinality explodes | Use dimensions with small value sets |
| View selector too broad | Aggregation applied to wrong instruments | Specify exact name and type, plus scope if needed |
| Unexpected multi-View matches | Produces multiple metric streams and higher volume | Inspect selector overlaps and output |
| Choosing buckets without SLO alignment | Cannot analyze critical latency bands | Design buckets around distribution and operational thresholds |
| Failing to verify temporality | Backend mis-aggregates or shows gaps | Cross-check exporter, reader, and backend |
| Using tail sampling for metrics | Invalid pipeline or misunderstood sampling | Sample traces separately; metrics use their own reader/exporter/pipeline |

## 19. Workflow for Selecting Instruments and Configuring Views

1. Identify the operational question to answer: total count, current active count, distribution, or instantaneous value.
2. Choose Counter, UpDownCounter, Histogram, or Observable instrument according to semantics.
3. Pick a stable metric name, clear description, proper unit, and library scope identity.
4. Select low-cardinality attributes without identifiers or sensitive data.
5. Check whether default aggregation suffices; only create a View when the stream needs adjustment.
6. Use a specific InstrumentSelector by name and type; add scope conditions when needed.
7. Choose histogram buckets around SLOs or use an aggregation suited to the distribution.
8. Set attribute filters and cardinality limits when stream control is needed.
9. Register Views before building SdkMeterProvider.
10. Configure MetricReader, exporter, interval, and temporality compatible with the backend.
11. Test metric output and verify the Collector pipeline preserves metadata.
12. Monitor series counts, overflow, export errors, and impacts on dashboards/alerts.

In `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, instruments define meaningful measurements; Views determine which metric streams are selected and how aggregation is applied; MetricReader and exporter govern timing, format, and destination. When these three layers are clearly designed, Java/Spring Boot applications provide stable, easily queryable metrics with controlled cardinality and operational cost.
