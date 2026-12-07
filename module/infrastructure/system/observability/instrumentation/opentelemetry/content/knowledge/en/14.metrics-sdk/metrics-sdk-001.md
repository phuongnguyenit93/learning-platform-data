# SdkMeterProvider and the Flow from Measurement to Exported Data

In a Java/Spring Boot application, calling `counter.add()` or `histogram.record()` only produces a measurement in the OpenTelemetry Metrics API. For that measurement to become queryable data in a backend, the application needs an **SdkMeterProvider** configured with the appropriate Resource, MetricReader, aggregation, exporter, and lifecycle.

General metrics flow:

~~~text
Application
  |
  +-- Meter
  |     |
  |     +-- Counter / UpDownCounter / Histogram
  |     |
  |     +-- record measurement + attributes
  |
  v
SdkMeterProvider
  |
  +-- Resource + instrumentation scope
  |
  +-- View and aggregation
  |
  v
MetricReader
  |
  +-- periodic or on-demand collection
  |
  v
MetricExporter
  |
  +-- OTLP
  |
  v
OpenTelemetry Collector
  |
  +-- receiver -> processor -> exporter
  |
  v
Metrics backend
~~~

MeterProvider is the entry point for creating Meters and managing metrics configuration in the SDK. MetricReader determines when data is collected and how it is passed to the exporter. The SDK aggregates measurements before exporting; therefore, provider configuration directly affects granularity, data volume, and queryability.

## 1. Distinguishing Metrics API and Metrics SDK

OpenTelemetry separates the API from the SDK so libraries can record metrics without depending on how the application implements its pipeline.

| Component | Role | Example |
|---|---|---|
| Metrics API | Interface used by business code to create instruments and record measurements | Meter, Counter, Histogram |
| Metrics SDK | Implementation for aggregating, collecting, and managing metric lifecycle | SdkMeterProvider, View, MetricReader |
| MetricExporter | Sends MetricData to a protocol or target system | OTLP metric exporter |
| Collector | Receives, processes, and forwards telemetry | OTLP receiver, batch processor, exporter |

A library can accept an `OpenTelemetry` or `Meter` object and record metrics without needing to know whether the application uses OTLP, Prometheus, or another exporter. The application owning the SDK selects the provider and configures the reader/exporter at the deployment level.

### 1.1. MeterProvider and Meter

`MeterProvider` is the entry point for creating a `Meter`. In applications using the Java SDK, `SdkMeterProvider` is the implementation that manages Meters, Resource, Views, MetricReaders, and shutdown state.

`Meter` represents an instrumentation scope. Use a scope name that reflects the library or module producing the metric, such as `com.example.checkout`. You can also provide an instrumentation version so the backend can distinguish metric sources.

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.checkout",
    "1.4.0"
);
~~~

Do not create a new Meter per request. Create the Meter and instruments once when initializing a component or bean, then reuse them to record measurements.

### 1.2. Instrument and measurement

An instrument defines the type of measurement and how the SDK aggregates it. A measurement is the specific value recorded to the instrument along with attributes at runtime.

Example:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("checkout.result"),
        "success"
    )
);

requestDuration.record(
    0.145,
    Attributes.of(
        AttributeKey.stringKey("checkout.channel"),
        "web"
    )
);
~~~

The two calls above record one measurement to a Counter and one measurement to a Histogram. They do not directly send an OTLP packet; the SDK ingests and aggregates the data before the next collection/export cycle.

## 2. What does SdkMeterProvider manage?

An `SdkMeterProvider` can manage multiple configuration groups:

- **Resource:** describes the service, version, environment, and instance producing the metrics.
- **MetricReader:** defines how the SDK collects data.
- **View:** selects instruments, renames streams, or applies aggregation/attribute filters.
- **Aggregation:** specifies how measurements are combined into metric data points.
- **Cardinality limit:** limits the number of metric streams/series according to supported SDK configuration.
- **Lifecycle:** stops readers and exporters when the provider shuts down.

Meters obtained from the same provider share the corresponding Resource and reader/view configuration. This allows metrics from multiple modules of a service to be exported in the same pipeline.

### 2.1. Resource attaches service identity

A Resource contains attributes describing the entity producing telemetry. For the checkout service's metrics, you can declare:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);
~~~

In real-world applications, you typically merge the Resource provided by the SDK or detectors with service-declared attributes rather than replacing the entire default Resource.

Resource should contain stable information per service or instance. Do not put request IDs, user IDs, order IDs, or per-request changing values into Resource. If such values need to be collected, they belong in span/log attributes or metric dimensions with controlled cardinality.

### 2.2. Instrumentation scope differs from Resource

Resource answers the question "which service or instance produced the telemetry?". Instrumentation scope answers "which library or module produced the metric?".

For example, the same Resource `checkout-service` can contain metrics from:

- `com.example.checkout`: order counts and business processing durations.
- `com.example.database`: metrics produced by the database access layer.
- `io.opentelemetry.instrumentation.tomcat`: metrics from server instrumentation.

Keeping the two concepts separate helps the backend group metrics by service while still identifying the source of each metric group.

## 3. MetricReader and collection timing

Instruments receive measurements when code calls `add()`, `record()`, or an observation callback. MetricReader is responsible for requesting the SDK to collect data and passing the result to the exporter.

Two common collection approaches:

| Reader | How it works | Use case |
|---|---|---|
| PeriodicMetricReader | Automatically collects and exports periodically | Long-running server applications |
| ManualReader or equivalent test reader | Allows the caller to explicitly trigger collection | Testing or pipelines requiring controlled collection |

In a Spring Boot application serving continuous requests, PeriodicMetricReader is usually the common choice. A 30-second export interval means the SDK periodically collects and sends metric data points at that cadence; dashboards may observe corresponding latency.

### 3.1. Configuring the export interval

Example of creating a PeriodicMetricReader:

~~~java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();
~~~

This is an OTLP/gRPC example with a Collector endpoint on the internal network. If using OTLP/HTTP, choose the exporter and endpoint matching the protocol exposed by the Collector receiver. Do not mix up gRPC and HTTP ports.

A short interval delivers data to the backend faster but increases the number of collections/exports. A long interval reduces overhead but slows down dashboard and alert updates. Choose the interval based on observability requirements, traffic volume, and Collector ingestion capacity.

### 3.2. Collection does not guarantee successful export

MetricReader collects data from the SDK, after which the exporter handles data transmission. Collection can succeed while export fails due to network errors or Collector rejection.

When investigating missing metrics, distinguish between:

1. Code did not record the measurement.
2. Instrument was dropped by a View or aggregation behaved unexpectedly.
3. Reader did not run or has not collected yet.
4. Exporter failed to send data.
5. Collector received it, but a downstream processor/exporter dropped the data.
6. Backend received the data, but the query or label filters are incorrect.

Checking only the dashboard is not enough to identify which step failed.

## 4. Aggregation: from measurements to MetricData

The SDK does not necessarily retain every individual measurement. Aggregation combines measurements by instrument and attributes into structured data points.

Common aggregations:

| Aggregation | How it aggregates | Common instruments |
|---|---|---|
| Sum | Adds values together | Counter, UpDownCounter |
| Last Value | Keeps the most recently observed value | ObservableGauge |
| Explicit Bucket Histogram | Counts measurements across predefined intervals | Histogram |
| Exponential Histogram | Aggregates into buckets on an exponential scale | Histogram |
| Drop | Excludes data from output aggregation | Instruments selected by a View to be dropped |

For example, a Counter can produce a Sum data point; a Histogram produces a Histogram data point containing count, sum, and bucket data. ObservableGauge typically produces Last Value for each observed attribute set.

### 4.1. Synchronous and asynchronous instruments

Synchronous instruments are called directly by code when an event occurs:

- Counter: `add()`.
- UpDownCounter: `add()` with positive or negative values.
- Histogram: `record()`.

Asynchronous instruments are read by the SDK via a callback during collection. The callback provides an observed value at the moment the reader collects, suitable for state such as JVM memory or current connection counts.

Do not use asynchronous callbacks to record past events. If you need to count events, use a synchronous Counter. Callbacks should read current state quickly, without blocking or performing heavy network queries during collection.

### 4.2. Attributes create distinct data series

Each combination of attributes can create a separate data point. For the metric `checkout.orders.created`, if there are two attributes `checkout.channel` and `checkout.result`, the number of series can grow as the product of the number of values for each attribute.

Example:

| `checkout.channel` | `checkout.result` | Metric series |
|---|---|---|
| web | success | 1 |
| web | rejected | 2 |
| mobile | success | 3 |
| mobile | rejected | 4 |

Attributes with small value sets keep metrics easy to aggregate. Do not put dynamic IDs such as order ID, customer ID, trace ID, or email into metric attributes because cardinality can grow with every request.

## 5. Using View to control metric output

A View allows the application to select instruments and define how the SDK exposes or aggregates that data. A View can apply to an instrument by name, type, Meter scope, or other selector conditions supported by the SDK.

Common purposes:

- Renaming the metric in the output.
- Changing description or unit metadata as supported by View configuration.
- Selecting aggregation for a Histogram.
- Retaining or filtering out specific attributes.
- Dropping instruments that do not need to be exported.

### 5.1. Configuring buckets for a Histogram

Example View setting bucket boundaries for a checkout duration histogram:

~~~java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.Arrays;

InstrumentSelector selector =
    InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("checkout.operation.duration")
        .build();

View latencyView =
    View.builder()
        .setAggregation(
            Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.01, 0.025, 0.05, 0.1,
                    0.2, 0.3, 0.5, 1.0, 2.5
                )
            )
        )
        .build();
~~~

Then register the View on the provider:

~~~java
SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(selector, latencyView)
        .build();
~~~

Boundaries should reflect the actual duration domain and SLO thresholds. If the SLO is 300 ms, a bucket boundary at 0.3 seconds makes querying the ratio of requests below the threshold easier and more accurate.

### 5.2. Restricting attributes with View

If an instrument only needs to be analyzed by method and route, you can use an attribute filter in a View to remove unnecessary dimensions. This reduces cardinality and prevents unneeded data from entering the backend.

Keep in mind that the filter only affects metric output; it is not the sole mechanism for protecting sensitive data. Never record credentials, personal information, or secret payloads into metrics in the first place.

### 5.3. Selector must match the actual instrument

A View with a selector for `checkout.operation.duration` will not apply to an instrument with a different name. If the selector is too broad, the View can affect multiple unintended instruments.

After configuring a View, inspect the metric output to verify:

- The target instrument was selected.
- The metric name and aggregation are correct.
- Attributes are kept or filtered as expected.
- Other instruments were not unintentionally affected.

## 6. Temporality: Delta and Cumulative

Temporality describes how data points represent measurements over time.

- **Cumulative:** a data point contains accumulated statistics since the start of the metric series.
- **Delta:** a data point contains new statistics generated in the interval since the previous collection.

Example of a Counter increasing by 5, then by 3:

| Collection | Delta | Cumulative |
|---|---:|---:|
| Collection 1 | 5 | 5 |
| Collection 2 | 3 | 8 |
| Collection 3, no new events | 0 | 8 |

For a Histogram, count, sum, and bucket counts also follow the corresponding temporality. The backend must understand the temporality to calculate rates, totals, or quantiles accurately.

### 6.1. Why does temporality matter?

If the backend interprets cumulative as delta and sums consecutive points, the data will be double-counted. If the backend interprets delta as cumulative, calculations may miss data or misinterpret growth rates.

OTLP MetricExporter and MetricReader coordinate according to the temporality supported by the SDK/exporter. Do not manually convert by adding or subtracting numbers in the application if the exporter and backend already handle the protocol properly.

### 6.2. Resets and metric stream identity

Cumulative data can restart when a process restarts or when the identity of the metric stream changes. The backend needs to use Resource, attributes, and timing information to distinguish a new series from an old one.

If a dashboard shows a spike or counter reset, check pod restarts, Resource identity, temporality, and how the backend calculates rates. Do not interpret every drop in a cumulative counter as a decrease in business events.

## 7. Complete SdkMeterProvider configuration

The following example combines Resource, View, and PeriodicMetricReader with an OTLP exporter:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;

import java.time.Duration;
import java.util.Arrays;

Resource resource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

InstrumentSelector latencySelector =
    InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("checkout.operation.duration")
        .build();

View latencyView =
    View.builder()
        .setAggregation(
            Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.01, 0.025, 0.05, 0.1,
                    0.2, 0.3, 0.5, 1.0, 2.5
                )
            )
        )
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(reader)
        .registerView(latencySelector, latencyView)
        .build();
~~~

This provider manages the metrics pipeline for an application that owns the SDK. If the application uses a Java agent or Spring Boot starter that already creates a MeterProvider, configure it through that integration. Creating an additional independent provider can split metrics into two pipelines, two Resources, or two exporters.

### 7.1. Creating OpenTelemetrySdk and obtaining a Meter

After creating the provider, attach it to the OpenTelemetry SDK:

~~~java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetrySdk =
    OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();

Meter meter = openTelemetrySdk.getMeter(
    "com.example.checkout",
    "1.4.0"
);
~~~

From the Meter, create instruments once and store them in a component or Spring bean. Business services reuse the instruments to record measurements.

### 7.2. Recording metrics in Spring Boot

You can encapsulate instruments in a bean:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final LongCounter completedOrders;

    public CheckoutMetrics(Meter meter) {
        this.completedOrders = meter
            .counterBuilder("checkout.orders.completed")
            .setDescription("Number of completed checkout orders")
            .setUnit("{order}")
            .build();
    }

    public void recordCompleted(String channel) {
        completedOrders.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("checkout.channel"),
                channel
            )
        );
    }
}
~~~

In this example, the bean receives a Meter already configured from the provider. How the Meter is registered as a Spring bean depends on the integration and application structure; do not create a provider inside every bean. A central configuration should own the provider, reader, and exporter.

## 8. Export flow via OTLP and Collector

When MetricReader collects, the SDK builds MetricData according to Resource, instrumentation scope, instrument, and aggregation. The exporter sends data via OTLP to the Collector.

~~~text
Measurement
   |
   v
Instrument
   |
   v
Aggregation in SDK
   |
   v
MetricReader.collect()
   |
   v
MetricData
   |
   v
OTLP MetricExporter
   |
   v
Collector OTLP Receiver
   |
   v
Processors
   |
   v
Backend Exporter
~~~

The Collector can apply batching, memory limiting, transformations, or filtering before sending data to the backend. Therefore, a successful export from the application only confirms that sending to the endpoint succeeded according to the received response; it does not by itself prove that the backend stored every metric.

### 8.1. Checking step by step

When a metric does not appear, check in order:

1. Does the code call `add()`, `record()`, or an observable callback?
2. Does the instrument belong to the active MeterProvider?
3. Did a View select the instrument or unintentionally drop attributes?
4. Is the reader collecting on its interval without being shut down early?
5. Does the exporter have the right endpoint, protocol, TLS, and permissions?
6. Is the Collector receiver receiving metrics?
7. Are processors dropping or transforming the data?
8. Did the backend receive the expected Resource, scope, metric name, and attributes?

Checking exporter and Collector logs helps pinpoint where data stops. For development environments, you can use a test exporter/reader to verify that the SDK generates MetricData before debugging the network.

### 8.2. OTLP ports and protocols

Common default ports:

| Protocol | Default port | Notes |
|---|---:|---|
| OTLP/gRPC | 4317 | Uses gRPC exporter |
| OTLP/HTTP | 4318 | Uses HTTP/protobuf exporter |

The Collector can be configured with different ports. The endpoint must match the open receiver and the exporter must use the matching protocol. For production deployments, configure TLS and authentication if traffic crosses untrusted networks.

## 9. Cardinality and memory limits

Each combination of Resource and metric attributes can create a data series. If attributes contain nearly unique values per request, the number of series can grow rapidly and increase SDK memory, export payload size, and backend cost.

Good examples:

- `checkout.channel`: web, mobile, partner.
- `checkout.result`: success, rejected, failed.
- `http.request.method`: GET, POST, PUT.
- `http.route`: normalized route template.

Avoid using:

- order ID, customer ID, or user ID.
- Trace ID or Span ID.
- Full URLs with query strings.
- Exception messages or payload contents.
- Timestamps or UUIDs that change per request.

You can use a View to filter attributes and limit cardinality within SDK capabilities. However, the best measure is designing dimensions with small value sets from the start.

## 10. Shutdown and Metrics SDK lifecycle

MetricReader and exporters often own background workers or network resources. When the application stops, shut down `SdkMeterProvider` so the reader stops collecting, the exporter finishes pending data as best it can, and resources are released.

Example:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;

import java.util.concurrent.TimeUnit;

CompletableResultCode result = meterProvider.shutdown();
result.join(5, TimeUnit.SECONDS);

if (!result.isSuccess()) {
    // Record shutdown error using an active logging pipeline.
}
~~~

In Spring Boot, let a single component own the provider lifecycle. Stop accepting new work and wait for necessary requests/workers to finish before shutting down metrics. If using a Java agent or starter that manages the SDK, let that integration close the provider according to its supported lifecycle.

Do not close the exporter individually if MetricReader owns that exporter. Shutting down the provider is the coordination point for closing readers and exporters registered with it.

## 11. Testing Metrics SDK

You can test the metrics pipeline without a real Collector by using a test reader or exporter in the test environment. The goal is to verify that instruments produce the right data points before testing transport.

A test suite should verify:

- Resource has the right `service.name` and `service.version`.
- Instrumentation scope has the expected name and version.
- Counter has the right Sum and value.
- Histogram has count, sum, and bucket boundaries matching the View.
- Attributes are retained or filtered properly.
- Reader collects data successfully.
- Shutdown does not hang tests or leave background workers running.

For integration tests, you can run a test Collector and verify that the OTLP receiver receives metrics. This test checks both the exporter and the protocol; it complements testing aggregation inside the SDK.

Do not only test that beans or instruments are initialized. Trigger measurements, collect, and assert on MetricData or actual data received at the test endpoint.

## 12. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Code records measurements, but backend has no metrics | Provider has no reader or exporter | Inspect SdkMeterProvider pipeline |
| Metrics appear slowly | PeriodicMetricReader has a long interval | Adjust interval per requirements |
| Histogram lacks expected buckets | View selector did not match or default aggregation is in use | Check selector and View |
| Counter is double-counted | Confused Delta and Cumulative, or wrong backend query | Verify temporality and rate calculation |
| Time series count spikes | High-cardinality attributes | Normalize and filter dimensions |
| Metrics lack Resource attributes | Provider uses wrong Resource or it was replaced | Inspect provider Resource |
| Two similar metric sets appear | Application uses both agent and a separate custom provider | Ensure one pipeline owns the instruments |
| Exporter logs connection errors | Wrong endpoint, protocol, TLS, or DNS | Inspect Collector receiver and network |
| Metrics lost on shutdown | Provider closed before collection/export finished | Coordinate graceful shutdown and deadline |
| Metric has data, but dashboard is empty | Query uses wrong name, unit, or labels | Inspect MetricData and backend metadata |

## 13. Principles for operating SdkMeterProvider

- Create a single central provider for the metrics pipeline owned by the application.
- Use long-lived Meters and instruments; do not recreate them per request.
- Attach a Resource accurately reflecting service, version, and environment.
- Choose a MetricReader and interval matching update requirements.
- Use Views to control aggregation and necessary dimensions.
- Keep cardinality low and avoid attributes containing dynamic IDs.
- Understand Delta/Cumulative clearly before writing backend queries.
- Use an OTLP exporter whose protocol matches the Collector receiver.
- Monitor collection/export errors and Collector health.
- Shut down the provider in the proper order when the application stops.
- Do not create a second pipeline if a Java agent or Spring Boot starter already manages the provider.
- Test MetricData first, then test exporting to the Collector.

## 14. Implementation checklist

- [ ] Identified which code uses the Metrics API and which provider implements the SDK.
- [ ] SdkMeterProvider has the right Resource.
- [ ] Meter has a clear instrumentation scope.
- [ ] Instruments are created once and reused.
- [ ] MetricReader is registered with the provider.
- [ ] Exporter and OTLP protocol match the Collector receiver.
- [ ] View/aggregation matches the instrument type and SLO.
- [ ] Attributes have controlled cardinality.
- [ ] Delta or Cumulative temporality is determined.
- [ ] Verified MetricData after collection.
- [ ] Verified Collector receives and forwards metrics.
- [ ] Lifecycle shutdown has a deadline and does not close the exporter prematurely.

## Conclusion

`SdkMeterProvider` manages the application's metrics pipeline: Resource and Meter, View, aggregation, MetricReader, and exporter lifecycle. Instruments receive measurements; the SDK aggregates them into MetricData; the reader collects periodically or on demand; the exporter sends data to the Collector via OTLP. When configured consistently, with controlled cardinality and proper shutdown ordering, metrics from Java/Spring Boot can be exported reliably and queried accurately in the backend.
