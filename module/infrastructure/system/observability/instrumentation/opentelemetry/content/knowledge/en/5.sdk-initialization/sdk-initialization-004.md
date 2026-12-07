# SdkTracerProvider, SdkMeterProvider, and SdkLoggerProvider

In OpenTelemetry Java, three SDK providers manage the three core telemetry signals: traces, metrics, and logs. `SdkTracerProvider` creates and processes spans; `SdkMeterProvider` manages instruments, aggregations, and metric reading; `SdkLoggerProvider` accepts log records and routes them through processors to exporters. Configuring these three providers properly ensures a Java/Spring Boot application emits telemetry with a shared service identity and a well-defined lifecycle.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module and focuses on the responsibilities, initialization, and lifecycle management of each provider. It covers the relationship between API and SDK, Resource, samplers, processors, metric readers, OTLP exporters, Spring integration, and safe shutdown.

## 1. Providers Are the Management Point for Each Signal

The OpenTelemetry API defines the interfaces used by application code. The SDK provides the concrete implementations for those interfaces. In Java, `OpenTelemetrySdk` combines the providers and exposes a unified `OpenTelemetry` object for libraries to obtain tracers, meters, and loggers.

```mermaid
flowchart TD
    A[Application and instrumentation] --> B[OpenTelemetry API]
    B --> C[OpenTelemetrySdk]
    C --> D[SdkTracerProvider]
    C --> E[SdkMeterProvider]
    C --> F[SdkLoggerProvider]
    D --> G[Sampler and SpanProcessors]
    G --> H[Span Exporter]
    E --> I[Views and MetricReaders]
    I --> J[Metric Exporter]
    F --> K[LogRecordProcessors]
    K --> L[Log Exporter]
    H --> M[OpenTelemetry Collector]
    J --> M
    L --> M
```

The three providers typically share a single `Resource`, while each provider maintains its own processing configuration. The tracer provider needs a sampler and span processors; the meter provider needs metric readers and views; the logger provider needs log record processors. Configuring an exporter for one signal does not automatically configure the other two signals.

| Provider | Input | Managed Components | Output |
|---|---|---|---|
| `SdkTracerProvider` | Spans created via `Tracer` | Sampler, span limits, `SpanProcessor`, Resource | Span exporter |
| `SdkMeterProvider` | Measurements from metric instruments | `View`, aggregation, cardinality limits, `MetricReader`, Resource | Metric exporter via reader |
| `SdkLoggerProvider` | Log records from OpenTelemetry Logs API | Log limits, `LogRecordProcessor`, Resource | Log record exporter |

If an application includes only the OpenTelemetry API without installing or initializing SDK providers, the APIs can operate in no-op mode: application code can still invoke tracers or meters, but no data is processed or exported as expected. Therefore, clarify who initializes the SDK before enabling instrumentation.

## 2. Shared Resource Across the Three Providers

`Resource` describes the service and instance emitting telemetry. The Resource should be defined once at startup and passed to all three providers so traces, metrics, and logs can be grouped under the same `service.name`, `service.version`, and deployment environment.

Example Resource for a Spring Boot service:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-api",
        AttributeKey.stringKey("service.namespace"), "commerce",
        AttributeKey.stringKey("service.version"), "2.8.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);
```

`service.name` should remain stable across replicas. Per-request metadata such as `request.id` or `order.id` belongs in span or log attributes when needed for investigation; do not place them in the Resource. If environment detectors add host, container, or Kubernetes metadata, control the merge order and pass the exact same final Resource to all providers.

## 3. Initializing SdkTracerProvider

`SdkTracerProvider` manages span creation and processing within a process. When application code calls `tracer.spanBuilder(...).startSpan()`, the provider applies the sampler and configured limits; when the span ends, `SpanProcessor` instances receive the span for processing or forwarding to an exporter.

### 3.1. Key Components

- **Resource:** identifies the service and instance emitting spans.
- **Sampler:** determines whether a new span is recorded and exported. A parent-based sampler helps child services respect the sampling decision carried in the parent context.
- **SpanProcessor:** receives span start/end notifications and processes spans. `BatchSpanProcessor` queues spans and exports them in batches; `SimpleSpanProcessor` sends immediately when a span ends, which is generally suitable for testing.
- **Span limits:** restricts the number of attributes, events, links, or value lengths to prevent any single span from consuming excessive resources.
- **Span exporter:** sends spans to the Collector or backend over the chosen protocol, typically OTLP.

### 3.2. Configuring the Tracer Provider

Example configuring an OTLP/gRPC exporter with a batch processor:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
    .setScheduleDelay(Duration.ofSeconds(5))
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(spanProcessor)
    .build();
```

The `0.10` ratio is only an example of head sampling for root traces. Choose the rate based on traffic volume and troubleshooting needs; in multi-service systems, parent-based sampling lets child spans follow the decision from the trace context. If the Collector performs tail sampling, the SDK must send enough trace data for the Collector to make decisions.

A batch processor reduces network impact on requests, but its queue is bounded. If span creation outpaces export capacity for an extended period, the queue can fill and drop spans. Increasing queue size only delays overload if the Collector or backend cannot keep up. Monitor export errors, dropped spans, and Collector load.

### 3.3. Using the Tracer

Once the provider is attached to `OpenTelemetrySdk`, application code obtains a tracer from the facade:

```java
Tracer tracer = openTelemetry.getTracer("com.example.checkout");

Span span = tracer.spanBuilder("checkout.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Order validation failed");
    throw error;
} finally {
    span.end();
}
```

`makeCurrent()` activates the span in the context within `Scope`; instrumentation running inside can then create child spans. `Scope` is closed automatically by try-with-resources, and the span must be ended in `finally`. Create spans at meaningful business boundaries and avoid instrumenting every trivial function.

## 4. Initializing SdkMeterProvider

`SdkMeterProvider` manages metric instruments and how measurements are aggregated, read, and exported. Unlike spans, which are usually processed on completion, metrics are typically aggregated periodically or according to the configured reader mechanism.

### 4.1. Key Components

- **Resource:** identifies the service/instance emitting metrics.
- **Meter and instruments:** counter, up-down counter, histogram, and observable instruments record measurements.
- **View:** customizes aggregation or the set of attributes retained for an instrument.
- **Aggregation:** transforms measurements into aggregated data such as sum, count, histogram buckets, or last value.
- **MetricReader:** collects aggregated data for export. `PeriodicMetricReader` reads at fixed intervals; other readers may use pull mechanisms or custom integrations.
- **Cardinality limit:** limits the number of time series generated by attribute combinations.

### 4.2. Configuring the Meter Provider

Example using an OTLP metric exporter and `PeriodicMetricReader`:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();
```

The 30-second interval is illustrative. Shorter intervals make dashboards update faster but increase export frequency and load; longer intervals reduce load at the cost of slower updates. Multiple readers can be registered if multiple export pipelines are needed, but weigh the overhead and avoid unintended duplicate data.

### 4.3. Using Views to Control Aggregation and Cardinality

An instrument may record many attributes, yet not every attribute needs to become a metric dimension. A View lets you define the aggregation and which attributes to keep. For example, a request count metric might keep method and outcome while dropping request ID or user ID.

```java
SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerView(
        InstrumentSelector.builder()
            .setName("http.server.request.duration")
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                List.of(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5)
            ))
            .build()
    )
    .registerMetricReader(metricReader)
    .build();
```

This example illustrates attaching a View to an instrument by name; histogram boundaries should be chosen based on your actual latency distribution and analysis goals. When filtering attribute keys in or out, use the attribute filter configuration available in your SDK version. Do not use near-unique per-request IDs as metric attributes because high cardinality drives up memory, storage, and query costs.

### 4.4. Recording Measurements

```java
Meter meter = openTelemetry.getMeter("com.example.checkout");

LongCounter completedOrders = meter.counterBuilder("business.orders.completed")
    .setDescription("Number of completed orders")
    .setUnit("{order}")
    .build();

completedOrders.add(1, Attributes.of(
    AttributeKey.stringKey("channel"), "web",
    AttributeKey.stringKey("outcome"), "success"
));
```

Metric attributes should have bounded, stable value sets. Details needed at the individual request or order level belong in traces or logs governed by data protection policies.

## 5. Initializing SdkLoggerProvider

`SdkLoggerProvider` manages the OpenTelemetry Logs API and the log record processing pipeline. Applications can emit log records via an OpenTelemetry logger or connect a logging framework like SLF4J/Logback using a compatible bridge/appender. Log records can carry severity, body, attributes, timestamp, and trace context to correlate with spans.

### 5.1. Key Components

- **Resource:** identifies the service and instance emitting logs.
- **Logger:** represents the instrumentation scope creating log records.
- **LogRecordProcessor:** receives log records and forwards them to the exporter. `BatchLogRecordProcessor` batches records for export.
- **Log limits:** caps the number of attributes or payload sizes on log records.
- **Log exporter:** ships logs to the Collector/backend, typically over OTLP.

Not all logging frameworks automatically route logs through `SdkLoggerProvider`. Configure the right bridge or appender; if the Collector already tails stdout while the application also exports the same logs via OTLP, the backend may receive duplicate records.

### 5.2. Configuring the Logger Provider

```java
OtlpGrpcLogRecordExporter logExporter = OtlpGrpcLogRecordExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

BatchLogRecordProcessor logProcessor = BatchLogRecordProcessor.builder(logExporter)
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(logProcessor)
    .build();
```

Queue size, batch size, and delays should fit your log volume. Logs are often high-throughput; avoid logging full request/response payloads or repetitive stack traces unnecessarily. Redact secrets and personal data before exporting.

### 5.3. Correlating Logs with Traces

When a log record is created inside a context with an active span and the logging integration propagates context properly, the record can carry `trace_id` and `span_id`. This lets you jump from an error log to the related trace. If logs are written on a thread without context or via a bridge that does not integrate with OpenTelemetry Context, correlation may be missing.

## 6. Combining the Three Providers in OpenTelemetrySdk

Applications typically create one `Resource`, configure each provider, and attach all three to a single `OpenTelemetrySdk`. The following example demonstrates the overall structure using OTLP/gRPC:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.sdk.trace.samplers.Sampler;

import java.time.Duration;

public final class TelemetryFactory {
    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "2.8.0",
                AttributeKey.stringKey("deployment.environment.name"), "production"
            ))
        );

        var tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
            .addSpanProcessor(BatchSpanProcessor.builder(
                OtlpGrpcSpanExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).build())
            .build();

        var meterProvider = SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(PeriodicMetricReader.builder(
                OtlpGrpcMetricExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).setInterval(Duration.ofSeconds(30)).build())
            .build();

        var loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(BatchLogRecordProcessor.builder(
                OtlpGrpcLogRecordExporter.builder()
                    .setEndpoint("http://otel-collector:4317")
                    .build()
            ).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(ContextPropagators.create(
                TextMapPropagator.composite(
                    W3CTraceContextPropagator.getInstance(),
                    W3CBaggagePropagator.getInstance()
                )
            ))
            .build();
    }
}
```

This example illustrates how all three providers share one Resource and export to the same Collector endpoint. In real projects, align API, SDK, and exporter versions using a compatible BOM; externalize endpoints, service version, environment, and sampling settings into deployment configuration. OTLP/gRPC requires the Collector to expose a matching gRPC receiver, typically on port `4317`.

`OpenTelemetrySdk` serves as a unified facade. Application code should receive the shared `OpenTelemetry`/`OpenTelemetrySdk` instance via dependency injection and obtain tracers, meters, or loggers from it. Never construct a new provider inside each service bean or per request.

## 7. Managing Providers in Spring Boot

In Spring Boot, providers should be created once within the `ApplicationContext` lifecycle. You can register a bean holding `OpenTelemetrySdk` and inject it into services that need instrumentation. If you use the OpenTelemetry Spring Boot starter or Java agent, let that mechanism manage the SDK and lifecycle; do not build a competing set of providers.

Conceptual bean organization example:

```java
@Configuration
class OpenTelemetryConfiguration {
    @Bean
    OpenTelemetrySdk openTelemetrySdk() {
        return TelemetryFactory.create();
    }
}
```

In a production application, the bean owning the SDK must also shut down the providers when the Spring context closes. Use a dedicated lifecycle bean with `@PreDestroy` or an appropriate `destroyMethod`. Avoid letting multiple beans shut down the same provider.

### 7.1. Register Globally or Inject via Spring?

OpenTelemetry provides a global singleton so libraries that cannot receive direct dependencies can still access providers. `buildAndRegisterGlobal()` registers the SDK in the global slot. Global registration should happen only once per JVM; registering another provider can fail or produce unpredictable behavior.

In Spring Boot, dependency injection is usually easier to control: the SDK is built at a single point, components receive the same instance, and Spring manages its lifecycle. When the Java agent or starter already registers the global SDK, do not call `buildAndRegisterGlobal()` again.

### 7.2. Avoiding Multiple Providers

Creating multiple providers unnecessarily can lead to:

- A single request producing duplicate spans or exporting to multiple endpoints.
- Metrics sharing the same name but carrying different Resources, causing the backend to split time series unexpectedly.
- Logs being emitted twice via both an appender and a Collector stdout receiver.
- Multiple batch queues and exporters consuming extra CPU, memory, and network connections.
- Incomplete shutdown because one provider or exporter is overlooked.

Normally, one SDK instance per process is sufficient. Multiple exporters or readers should only be configured deliberately within that single provider.

## 8. Safe Flush and Shutdown

Processors and readers may hold data in queues or wait for export intervals. When the application stops, give the providers a chance to flush pending data before closing exporters and terminating the process.

General sequence:

1. Stop accepting new work or initiate application graceful shutdown.
2. Call `forceFlush()` on the tracer, meter, and logger providers to request exporting pending data.
3. Wait for results within a bounded timeout.
4. Call `shutdown()` on each provider to terminate associated processors, readers, and exporters.
5. Log errors or timeouts so unshipped telemetry can be detected.

Example handling inside a shutdown callback:

```java
private void flushAndShutdown(
    SdkTracerProvider tracerProvider,
    SdkMeterProvider meterProvider,
    SdkLoggerProvider loggerProvider
) {
    long timeout = 10;
    TimeUnit unit = TimeUnit.SECONDS;

    tracerProvider.forceFlush().join(timeout, unit);
    meterProvider.forceFlush().join(timeout, unit);
    loggerProvider.forceFlush().join(timeout, unit);

    tracerProvider.shutdown().join(timeout, unit);
    meterProvider.shutdown().join(timeout, unit);
    loggerProvider.shutdown().join(timeout, unit);
}
```

This snippet illustrates waiting with a timeout; the managing class must import `java.util.concurrent.TimeUnit` and invoke this method once during shutdown. Depending on your SDK version, verify the `join` signature and how `CompletableResultCode` results are handled. Do not wait indefinitely in a shutdown hook, as a disconnected Collector could prevent the process from exiting.

Shutdown does not guarantee delivery of all telemetry when the network or Collector fails. The SDK enforces retry, queue, and timeout limits; data may be dropped if limits are exceeded or the shutdown window is too short. Telemetry should never cause business requests to fail simply because an observability backend is temporarily unavailable.

## 9. Configuring and Operating the Providers

Specific operational parameters to watch per provider:

| Provider | Configuration to Watch | Signs of Overload or Error |
|---|---|---|
| Tracer | Sampler, batch queue, batch size, exporter timeout | Dropped spans, export errors, incomplete traces |
| Meter | Reader interval, View, aggregation, cardinality limit | Delayed metrics, rising time-series count, export timeouts |
| Logger | Batch queue, batch size, log limits, exporter timeout | Dropped logs, duplicate logs, missing log correlation |

Endpoints, protocols, and credentials must be configured per environment. Never hardcode tokens or private certificates in source code. When shipping telemetry over untrusted networks, use TLS and appropriate authentication. Limit sensitive data inside span attributes, metric attributes, and log bodies.

## 10. Common Pitfalls

**API present without data.** The application may have only the API dependency on the classpath without initializing the SDK or exporters. Check the providers attached to `OpenTelemetrySdk` and verify which SDK instance the instrumentation is actually using.

**Only traces appear.** Perhaps only `SdkTracerProvider` is configured. Check `SdkMeterProvider`, the metric reader, and `SdkLoggerProvider` with its log processor.

**Resource differs across the three signals.** Providers may have been built with different Resources, or one provider may have been initialized elsewhere. Build the Resource once and pass the exact same instance to all three providers.

**Trailing data lost at shutdown.** Batch processors/readers were not flushed or providers were not shut down. Hook shutdown into the Spring lifecycle and await within a bounded timeout.

**Global registration fails or wrong SDK is used.** The Java agent, starter, or another library may have already registered the global provider. Select one SDK management mechanism and inject the same instance across the application.

**Metrics cardinality explodes.** Metric attributes contain dynamic IDs or raw URLs. Use Views and bounded dimensions to keep time-series counts under control.

## 11. Implementation Workflow

When initializing the SDK for a Java/Spring Boot application:

1. Choose one SDK ownership model: Spring bean, Spring Boot starter, or Java agent.
2. Build a shared Resource with accurate service name, version, and environment.
3. Configure `SdkTracerProvider` with a sampler, span processor, and span exporter.
4. Configure `SdkMeterProvider` with views, metric reader, aggregation, and exporter.
5. Configure `SdkLoggerProvider` with a log processor and exporter if using the OpenTelemetry Logs API.
6. Attach all three providers to the same `OpenTelemetrySdk` and configure propagators.
7. Inject that same SDK into components generating telemetry; avoid multiple global registrations.
8. Verify all three pipelines separately at the Collector/backend.
9. Wire force flush and shutdown into the application lifecycle; check timeouts and export errors.

## 12. Key Takeaways

- `SdkTracerProvider` manages samplers, spans, span processors, and span exporters.
- `SdkMeterProvider` manages instruments, views, aggregations, and metric readers.
- `SdkLoggerProvider` manages log records, log processors, and log exporters.
- All three providers should share one Resource so traces, metrics, and logs identify the same service/instance.
- `OpenTelemetrySdk` combines the providers into a shared facade for application and instrumentation use.
- Batch processing lowers export overhead but requires queue limits, timeouts, and drop monitoring.
- In Spring Boot, build the SDK once and manage its lifecycle via `ApplicationContext`, or let the starter/agent own it.
- Bounded-timeout flush and shutdown reduce data loss at process exit; verify each provider individually.
