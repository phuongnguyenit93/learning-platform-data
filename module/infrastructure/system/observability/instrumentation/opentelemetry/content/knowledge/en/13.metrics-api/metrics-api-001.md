# MeterProvider, Meter, and Instruments

The OpenTelemetry Metrics API provides a unified way for Java/Spring Boot applications to record request counts, error counts, processing durations, active tasks, and resource states. The API is organized around three concepts: **MeterProvider**, **Meter**, and **instrument**. MeterProvider manages the creation of Meters and serves as the high-level configuration point for the metrics SDK; Meter represents an instrumentation scope; and an instrument is the specific tool that application code uses to record measurements.

Understanding this relationship helps development teams choose the right instrument type, avoid creating too many MeterProviders or Meters, use consistent names and units, and keep metrics aggregatable and queryable in the backend. This article focuses on the Metrics API in OpenTelemetry Java, setting up the SDK for Spring Boot, choosing Counter, UpDownCounter, Histogram, and observable instruments, as well as managing attributes and lifecycle.

## The MeterProvider → Meter → Instrument Model

The Metrics API separates pipeline initialization from measurement-recording code:

- **MeterProvider** is the entry point for creating Meters. In the SDK, it manages Resource, Views, MetricReaders, and configurations related to aggregation/export.
- **Meter** represents the instrumentation scope that produces metrics. The scope usually identifies the library or source code component being instrumented, optionally including version and schema URL.
- **Instrument** describes the type of measurement and how it is recorded—for example, counting requests, measuring duration, or observing the number of open connections.
- **Measurement** is the value recorded at execution time, usually accompanied by attributes for grouping.

~~~mermaid
flowchart TD
    A["MeterProvider"] --> B["Meter: com.example.orders"]
    A --> C["Meter: com.example.inventory"]
    B --> D["Counter: orders.created"]
    B --> E["Histogram: orders.processing.duration"]
    B --> F["UpDownCounter: orders.in_flight"]
    C --> G["ObservableGauge: inventory.stock.level"]
    D --> H["Measurements + attributes"]
    E --> H
    F --> H
    G --> H
    H --> I["SDK aggregation / Views"]
    I --> J["MetricReader"]
    J --> K["Exporter → Collector / backend"]
~~~

MeterProvider is not an instrument, and Meter is not a store for individual data points. The application calls an instrument to record a measurement; the SDK aggregates measurements by instrument type, attributes, and aggregation configuration, and then the MetricReader collects and forwards the data to the exporter.

## MeterProvider: The Metrics Management Point

In an application, there should generally be a single shared MeterProvider for all components that need to record metrics. When managing the SDK manually, you can configure Resource, MetricReader, and exporter, then attach the MeterProvider to OpenTelemetrySdk.

Example of sending metrics via OTLP/gRPC to OpenTelemetry Collector:

~~~java
OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();
~~~

This is an example of standalone SDK initialization. The required imports belong to the OpenTelemetry API/SDK, the OTLP SDK exporter, and the Java time API. In a Spring Boot application, you can register OpenTelemetry and MeterProvider as beans, then inject them into services that need to record metrics. If the Java Agent or Spring Boot starter already creates the SDK and MeterProvider, use the provider supplied by the integration rather than creating a competing provider.

Resource describes the source emitting telemetry, such as `service.name`, `service.version`, `service.namespace`, and deployment environment. These attributes are attached to metrics managed by the MeterProvider. Resource is not the place for per-request varying values such as order ID or customer ID.

MeterProvider can create multiple Meters for multiple instrumentation scopes. However, you should not create a new MeterProvider per request or per service method. Doing so complicates the pipeline, increases resource usage, and fragments management across multiple places.

## Meter: Identifying the Instrumentation Scope

A Meter is obtained from a MeterProvider using a scope name:

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "1.4.0"
);
~~~

The scope name should identify the software component producing the metrics, usually a package, library, or module. The version helps analysts know which version of the instrumentation produced the data. The Meter name does not replace `service.name`:

| Information | Purpose | Example |
|---|---|---|
| Resource service.name | Identifies the service emitting telemetry | orders-service |
| Instrumentation scope name | Identifies the library or component producing the metric | com.example.orders |
| Instrumentation scope version | Version of the instrumentation scope | 1.4.0 |
| Instrument name | Identifies the quantity being measured | orders.created |

A service can have multiple Meters from different libraries, though they typically share the same Resource. For example, HTTP instrumentation, JDBC instrumentation, and business code all emit metrics for the same `orders-service`, while each scope can have its own name.

You should create a Meter once in a constructor, bean, or instrumentation management class, and then reuse it. Do not retrieve a new Meter on every request just to create an instrument. Instruments should also be created once and retained to record measurements repeatedly.

## What Is an Instrument?

An instrument defines how an application records a type of data. The instrument type must match the meaning of the quantity, because the SDK uses that type to choose the aggregation and how the metric is exported.

Common types in Java:

| Instrument | Direction of change | How it records | Suitable use cases |
|---|---|---|---|
| Counter | Strictly increasing | add(value) | Request count, orders created, error count |
| UpDownCounter | Increases or decreases | add(value) | In-flight requests, open connections, pending tasks |
| Histogram | Records observed values | record(value) | Request duration, payload size, query duration |
| ObservableCounter | Strictly increasing, read at collection time | Callback record(value) | Cumulative total retrieved from an external system |
| ObservableUpDownCounter | Can increase or decrease, read at collection time | Callback record(value) | Current count retrieved from a state source |
| ObservableGauge | Current value, non-additive | Callback record(value) | Usage level, queue depth, or current state |

Counter is suitable for monotonically increasing cumulative quantities. Do not use a Counter to record active counts because that number can decrease; use UpDownCounter or ObservableGauge depending on how it is updated. Histogram is suitable for value distributions and percentiles; you should not create a gauge manually for each request duration.

Observable instruments read state at the time the SDK collects metrics. The callback does not run on every request, but rather on the collection interval. Therefore, callbacks should be short, non-blocking, avoid calling slow external systems, and produce no side effects.

## Creating a Counter to Count Events

A Counter is a strictly increasing synchronous instrument. Example of counting orders created:

~~~java
LongCounter ordersCreated = meter.counterBuilder("orders.created")
    .setDescription("Number of successfully created orders")
    .setUnit("{order}")
    .build();
~~~

When the business operation succeeds:

~~~java
ordersCreated.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), channel,
        AttributeKey.stringKey("order.type"), orderType
    )
);
~~~

A Counter records the increment added, not the current total value. The SDK and backend aggregate the additions into a cumulative or delta metric depending on the reader/exporter configuration. Do not pass negative values to a Counter. If you need to count errors, you can create a separate counter or use an `outcome` attribute with a small, stable value domain.

Do not put order ID, user ID, email, or full URLs into Counter attributes. Every attribute combination creates a separate data series in the backend; high-diversity values increase cardinality and storage costs. If you need to trace a specific order, use traces or logs rather than metric dimensions.

## UpDownCounter for Active Counts

UpDownCounter supports both increasing and decreasing values, making it suitable for quantities that fluctuate over time:

~~~java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "http.server.active_requests")
    .setDescription("Number of requests currently being processed")
    .setUnit("{request}")
    .build();
~~~

You can increment when processing starts and decrement when it finishes:

~~~java
activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
~~~

Place the decrement in `finally` so the count is updated even if the request throws an exception. If you increment and forget to decrement, the metric will drift upward and no longer reflect the actual number of running requests.

For multi-threaded applications, UpDownCounter is designed for concurrent measurement recording. However, ensure each increment has a corresponding decrement at the same business boundary. If the value comes from an existing state source, ObservableGauge may be more appropriate than manually maintaining increments and decrements.

## Histogram for Measuring Distributions

Histogram records multiple values of the same quantity, such as order processing duration:

~~~java
LongHistogram orderDuration = meter.histogramBuilder(
        "orders.processing.duration")
    .ofLongs()
    .setDescription("Duration to process an order")
    .setUnit("ms")
    .build();
~~~

Measure elapsed time using the monotonic clock from `System.nanoTime()`:

~~~java
long startedAt = System.nanoTime();
try {
    orderService.process(order);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
    orderDuration.record(elapsedMillis);
}
~~~

`System.nanoTime()` is suitable for measuring durations because it is not affected by wall-clock adjustments. If you need higher resolution, you can use `DoubleHistogram` with the unit `seconds` and record values in seconds. Choose a consistent unit, state it clearly in the metadata, and avoid mixing milliseconds and seconds within the same metric.

Histogram can aggregate count, sum, and buckets according to the aggregation or View configuration. The backend can use this data to compute percentiles such as p50, p95, and p99. You should not record one measurement per request into a metric with a request ID attribute; histograms are designed to aggregate many observations across low-cardinality attribute groups.

## Observable Instruments to Read State at Collection Time

Observable instruments are suitable when the application already has a state source and only needs to read the value when the SDK collects metrics. Example of observing queue depth:

~~~java
AtomicLong queueDepth = new AtomicLong();

ObservableLongGauge queueGauge = meter.gaugeBuilder("worker.queue.depth")
    .ofLongs()
    .setDescription("Number of tasks currently waiting in the queue")
    .setUnit("{task}")
    .buildWithCallback(measurement -> {
        measurement.record(queueDepth.get());
    });
~~~

The callback is invoked when the MetricReader collects metrics. There is no need to call `record()` on every enqueue/dequeue; update `queueDepth` in the queue management code, and let the callback simply read the current snapshot.

Example of `ObservableCounter` using a cumulative counter managed by another system:

~~~java
AtomicLong completedJobs = new AtomicLong();

meter.counterBuilder("worker.jobs.completed")
    .setDescription("Total number of completed jobs")
    .setUnit("{job}")
    .buildWithCallback(measurement ->
        measurement.record(completedJobs.get())
    );
~~~

Use `ObservableCounter` only if the observed value is monotonically non-decreasing over the lifetime of the data source. If the source can decrease or reset, choose an appropriate instrument type and reset representation. For a current value that can rise and fall, such as the number of live workers, use `ObservableUpDownCounter` or `ObservableGauge` depending on the metric's semantics.

Callbacks must be fast and must not mutate state. Avoid database queries, HTTP calls, or long locks inside collection callbacks because doing so can slow down the export cycle and affect the application. If reading the state is expensive, update a snapshot periodically on a separate thread and have the callback only read the snapshot.

## Attributes: Grouping Measurements

Attributes provide analytical dimensions for a metric, such as HTTP method, status class, order type, or deployment region. The same instrument can record multiple measurements with different sets of attributes:

~~~java
ordersCreated.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), "web",
        AttributeKey.stringKey("order.type"), "standard"
    )
);
~~~

Attributes should have a finite and stable set of values. For instance, `order.channel` might only consist of `web`, `mobile`, and `partner`; `order.type` might consist of `standard` and `express`. Values such as request ID, trace ID, customer ID, email, IP address, or URLs with dynamic paths typically create high cardinality or contain sensitive data.

Some principles:

- Choose attributes that reflect analytical dimensions you actually need.
- Use consistent data types and attribute names following Semantic Conventions where standard conventions exist.
- Bound the value domain; normalize routes into route templates instead of full URLs.
- Do not record personal data or secrets in metric attributes.
- Avoid adding attributes solely to distinguish individual requests.
- Evaluate cardinality before adding a new dimension to a production metric.

If a metric has multiple attributes, the number of time series can grow as the Cartesian product of each attribute's values. For example, 10 routes, 5 methods, and 6 status groups can create up to 300 combinations before counting Resource dimensions. Keep the set of dimensions small and intentional.

## Instrument Name, Description, and Unit

An instrument name should describe the quantity, not the implementation details. Prefer short, clear names and follow Semantic Conventions if the metric belongs to a standardized domain.

| Component | Purpose | Example |
|---|---|---|
| Name | Identifies the quantity | orders.processing.duration |
| Description | Explains the quantity and how to interpret it | Duration to process an order |
| Unit | Physical unit or count unit | ms, s, By, {order} |
| Attributes | Analytical dimensions | order.type, order.channel |

Do not reuse the same metric name for two quantities with different meanings or units. Do not record bytes while declaring the unit as `ms`. When changing a name or unit, treat it as a data contract change and update dashboards, alerts, queries, and consumers.

## Instrumentation Scope Is Not Service Identity

A Spring Boot application can have Meters from business code, HTTP libraries, JDBC, and frameworks. Resource identifies the service emitting telemetry, while instrumentation scope identifies the component producing the metric.

Example:

~~~java
Meter ordersMeter = openTelemetry.getMeter(
    "com.example.orders",
    "1.4.0"
);

Meter jdbcMeter = openTelemetry.getMeter(
    "io.opentelemetry.jdbc",
    "2.10.0"
);
~~~

Both Meters can emit metrics with Resource `service.name` set to `orders-service`, while having different scope names/versions. This helps distinguish instrument sources in the backend without having to attach the library name to every metric attribute.

## Views and Aggregation

The instrument defines the measurement type, while a View lets the SDK adjust how the metric is collected and exported. Depending on the SDK, a View can:

- Select instruments by name or instrumentation scope.
- Rename the output metric or change its description.
- Select the aggregation, such as explicit histogram buckets.
- Limit the set of attributes retained.

For example, a duration histogram may need buckets concentrated around the system's latency thresholds. Using only default buckets that do not match the actual distribution can make p95/p99 hard to analyze. Choose buckets based on SLOs and traffic characteristics while keeping the number of data series under control.

Views do not replace choosing the right instrument. Do not use a View to turn a Counter into a decreasing quantity or to mask a semantically wrong metric design. Pick the right instrument right at the API level, then use Views to control aggregation and attribute sets.

## Integrating Meter in Spring Boot

A common way to organize this is to register a Meter or instrument holder as a shared bean:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean
    public OrderMetrics orderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders",
            "1.4.0"
        );
        return new OrderMetrics(meter);
    }
}
~~~

Instrument management class:

~~~java
public class OrderMetrics {
    private final LongCounter ordersCreated;

    public OrderMetrics(Meter meter) {
        this.ordersCreated = meter.counterBuilder("orders.created")
            .setDescription("Number of successfully created orders")
            .setUnit("{order}")
            .build();
    }

    public void recordCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
            AttributeKey.stringKey("order.channel"), channel
        ));
    }
}
~~~

The business service simply calls `recordCreated()` after the order creation transaction completes successfully. This keeps business logic separated from exporter and MeterProvider configuration details. In applications using the Java Agent or Spring Boot starter, inject the `OpenTelemetry` instance configured by the integration.

Avoid initializing MeterProvider or instruments on every controller/service call. Initialize once at application startup, reuse throughout the lifecycle, and let the SDK manage collection/export.

## Lifecycle and Shutdown

MeterProvider typically lives for the lifetime of the application. When the application stops, close the SDK/provider so the reader has a chance to flush pending data and release exporter resources.

With Spring, you can manage the provider using a lifecycle-aware bean or an appropriate shutdown method. If you create `SdkMeterProvider` manually, call `close()` on shutdown according to the mechanism of your SDK version. Do not close MeterProvider after each request or when a service method finishes.

Observable instruments have callbacks bound to the instrument. If the API/version supports closing or unregistering callbacks, manage the callback lifecycle alongside the component that owns it; do not register callbacks repeatedly on every request.

## Testing the Metrics API

Instruments should be tested at the behavioral level:

- Counter increments by the right amount on business success and does not increment when a transaction fails before commit.
- UpDownCounter increments at start and decrements in `finally`.
- Histogram records the right unit and duration values.
- Observable callback returns the current snapshot without side effects.
- Attributes have the expected names, types, and value domains.
- Resource and instrumentation scope are attached properly.
- Views do not drop needed dimensions and use an appropriate aggregation.

You can use `InMemoryMetricReader` in the OpenTelemetry Java SDK testing module to capture metrics without connecting to a backend. The test creates a MeterProvider with an in-memory reader, records measurements, triggers collection, and inspects `MetricData`, datapoints, attributes, and aggregation. The exact test reader API depends on the SDK version; use the testing artifact from the same version line as the SDK under test.

## Common Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Metrics missing in backend | MetricReader/exporter not registered or SDK is not the provider used by instruments | Check MeterProvider, reader, exporter, and OpenTelemetry instance |
| Metric split into multiple series | Inconsistent instrument name, unit, or attributes | Standardize name, unit, and dimensions |
| Sharp rise in cardinality | Request ID, user ID, or dynamic URLs in attributes | Remove high-cardinality dimensions and use traces/logs for detailed investigation |
| Active request count keeps climbing | UpDownCounter incremented but not decremented on error path | Put decrement in `finally` and test exception paths |
| Histogram fails to show tail latency | Unsuitable unit or buckets | Use a consistent unit and configure Views/buckets aligned with SLOs |
| Observable callback slows down export | Callback blocks, makes network calls, or queries database | Use a pre-updated snapshot and keep callback read-only and fast |
| Multiple MeterProviders created | Instantiating providers across components or per request | Use a single application-managed provider |
| Duplicate metrics | Java Agent, starter, and manual SDK instrument the same quantity | Establish a single owner and avoid duplicate pipelines |

## Metrics API Design Checklist

- One application-managed MeterProvider with appropriate MetricReader/exporter.
- Meters created per stable instrumentation scope, with version where appropriate.
- Instruments created once and reused.
- Counter used only for monotonically increasing cumulative quantities.
- UpDownCounter used for quantities that can increase and decrease.
- Histogram used to record distributions of values such as duration or size.
- Observable instruments only read fast snapshots at collection time.
- Names, descriptions, and units accurately reflect the measured quantity.
- Attributes have low cardinality and contain no secrets or personal data.
- Resource describes the service; instrumentation scope describes the metric-producing component.
- Views and aggregation configured for analytical/SLO needs.
- Tested across success, failure, concurrency, callbacks, and shutdown.
- No repeated creation of MeterProviders or callbacks per request.

MeterProvider manages the metrics pipeline and creates Meters; Meter defines the instrumentation scope; instruments define how measurements are recorded. Choosing the right type among Counter, UpDownCounter, Histogram, or observable instruments ensures data is meaningful and aggregated properly. When combined with consistent Resource, scope, attributes, units, and MetricReader, Java/Spring Boot applications can emit metrics that are easy to analyze, control cardinality, and operate reliably through the Collector to the backend.
