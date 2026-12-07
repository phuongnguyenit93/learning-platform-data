# SDK: Implementing Telemetry Collection, Processing, and Export

The OpenTelemetry SDK is the implementation running inside the application process. The SDK receives data produced by application code and instrumentation libraries, enriches it with service metadata, applies processing policies, and forwards the data to a telemetry destination. For Java/Spring Boot applications, proper SDK configuration ensures traces, metrics, and logs share a common context while controlling collection and export overhead.

This article focuses on the data lifecycle inside the SDK: initializing providers, recording telemetry, processing via processors or readers, configuring sampling and exporters, and managing application shutdown. The examples use OTLP to send data to the OpenTelemetry Collector.

## 1. Where Does the SDK Sit in the OpenTelemetry Architecture?

OpenTelemetry separates the interface for generating telemetry from the implementation that collects and exports it:

- **API** provides interfaces such as `Tracer`, `Meter`, `Logger`, and `Context`. Application code or instrumentation libraries call the API to create spans, record metrics, and emit logs.
- **SDK** implements those interfaces. The SDK manages providers, resources, sampling, processors, readers, and exporters.
- **Instrumentation** connects framework or library operations to OpenTelemetry. Automatic instrumentation can create spans for HTTP requests, database queries, or outgoing HTTP calls; manual instrumentation adds business context.
- **Exporter** converts telemetry from the SDK into a specific protocol or destination. In common architectures, exporters use OTLP to send data to the Collector.
- **OpenTelemetry Collector** receives, processes, and routes telemetry outside the application process, then forwards it to one or more backends.

```mermaid
flowchart LR
    A[Java / Spring Boot Application] --> B[OpenTelemetry API]
    I[Automatic and Manual Instrumentation] --> B
    B --> C[SDK Providers]
    C --> D[Processors and Metric Readers]
    D --> E[OTLP Exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Traces backend]
    F --> H[Metrics backend]
    F --> J[Logs backend]
```

The SDK typically has three providers corresponding to the three signals:

| Provider | Data Managed | Main Processing Components |
|---|---|---|
| `SdkTracerProvider` | Traces and spans | Sampler, `SpanProcessor`, span exporter |
| `SdkMeterProvider` | Metrics and measurements | `View`, aggregation, `MetricReader`, metric exporter |
| `SdkLoggerProvider` | Log records | `LogRecordProcessor`, log exporter |

The providers share service identity metadata (`Resource`) but have separate processing lifecycles. Fully configuring one provider does not automatically mean the other two signals are exported as well. For example, configuring a trace exporter does not automatically create a metric exporter or log exporter.

## 2. Identifying Telemetry Sources with Resource

`Resource` describes the entity emitting telemetry. Resource attributes are attached to data produced by providers, enabling backends to distinguish different services, versions, and environments.

For a Spring Boot service, at minimum the following should be defined:

| Attribute | Meaning | Example |
|---|---|---|
| `service.name` | Stable name of the service | `order-api` |
| `service.namespace` | Group or domain containing the service | `commerce` |
| `service.version` | Running application version | `2.4.1` |
| `deployment.environment.name` | Deployment environment | `production` |

The service name must be stable across replicas of the same service. Avoid using hostname, pod ID, or request ID as `service.name`, because those values split a single service into multiple entities in the observability system.

Resource differs from span or metric attributes. Resource describes **who emitted the data**; span attributes describe **the specific operation taking place**; measurement attributes describe **the measurement group**. For instance, `service.name=order-api` belongs to the Resource, `http.request.method=POST` can be a span or metric attribute, while `order.id` is only suitable for spans or logs when investigating a specific order. Do not put order IDs in metric labels because the number of distinct values can grow without bound.

## 3. Initializing the SDK in a Java/Spring Boot Application

Before configuring, choose one approach to manage OpenTelemetry for the process:

1. **Java agent** is ideal when wanting to automatically instrument many libraries with minimal source code changes. The agent initializes the SDK and reads configuration from system properties or environment variables.
2. **Spring Boot starter** is suitable when wanting integration aligned with Spring Boot's configuration and lifecycle mechanisms. The starter can auto-configure the SDK and compatible instrumentation.
3. **Manual SDK initialization** is suitable when the application needs explicit control over providers, processors, samplers, or exporters. This approach requires the application to take responsibility for initializing and closing components.

Choose a single owner for SDK initialization per process. When the Java agent or starter has already registered the global SDK, do not create an additional manual set of providers in parallel. Multiple SDKs or exporters instrumenting the same request can produce duplicate spans, send data twice, and skew metrics.

### 3.1. Declaring Required Components

With manual configuration, the application typically needs the OpenTelemetry API, SDK, and OTLP exporters. Dependencies must use compatible versions; manage versions centrally using the OpenTelemetry BOM rather than picking individual versions for each artifact.

The example below illustrates SDK configuration for traces, metrics, and logs. This is a foundational setup to explain component relationships; in a real application, include dependencies matching the OpenTelemetry version in use and integrate bean creation with the Spring lifecycle.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.logs.SdkLoggerProvider;
import io.opentelemetry.sdk.logs.export.BatchLogRecordProcessor;
import io.opentelemetry.exporter.otlp.logs.OtlpGrpcLogRecordExporter;

import java.time.Duration;

public final class TelemetryConfiguration {
    public static OpenTelemetrySdk create() {
        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "order-api",
                AttributeKey.stringKey("service.version"), "2.4.1",
                AttributeKey.stringKey("deployment.environment.name"), "production"
            ))
        );

        var spanExporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();
        var metricExporter = OtlpGrpcMetricExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();
        var logExporter = OtlpGrpcLogRecordExporter.builder()
            .setEndpoint("http://otel-collector:4317")
            .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
            .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
            .build();

        SdkMeterProvider meterProvider = SdkMeterProvider.builder()
            .setResource(resource)
            .registerMetricReader(
                PeriodicMetricReader.builder(metricExporter)
                    .setInterval(Duration.ofSeconds(30))
                    .build()
            )
            .build();

        SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
            .setResource(resource)
            .addLogRecordProcessor(BatchLogRecordProcessor.builder(logExporter).build())
            .build();

        return OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .setMeterProvider(meterProvider)
            .setLoggerProvider(loggerProvider)
            .setPropagators(ContextPropagators.create(
                io.opentelemetry.context.propagation.TextMapPropagator.composite(
                    W3CTraceContextPropagator.getInstance(),
                    W3CBaggagePropagator.getInstance()
                )
            ))
            .build();
    }
}
```

The example uses OTLP/gRPC with the Collector at `otel-collector:4317`. The `0.10` ratio in the sampler is merely an illustrative value; the actual rate must be based on traffic volume, storage capacity, and investigation requirements. Exporter, Resource, and sampler configurations can be moved to environment variables or deployment configurations to avoid hardcoding endpoints, versions, and environments in source code.

In Spring Boot, the result of `create()` can be registered as a shared bean, then provided as `OpenTelemetry` to components needing instrumentation. When the application stops, call `shutdown()` on the providers so they flush queued data and close exporters. Set a bounded timeout for shutdown so termination does not hang indefinitely. When using the starter or Java agent, let that component manage the SDK lifecycle.

### 3.2. Configuring via Environment Variables

When using the Java agent or an autoconfigure mechanism supporting standard OpenTelemetry configuration, common values can be declared in the deployment environment:

```bash
OTEL_SERVICE_NAME=order-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

These environment variable names are standard OpenTelemetry SDK/autoconfigure settings. Specific support depends on how the SDK, agent, or starter is packaged and the version used. For OTLP/gRPC, the default port is usually `4317`; for OTLP/HTTP protobuf, the default port is usually `4318`. Ensure the protocol and endpoint match the receivers enabled on the Collector.

## 4. Recording Telemetry: From API to SDK

### 4.1. Traces and Span Lifecycle

Instrumentation creates a span when an operation starts. A span has a name, start and end times, status, attributes, events, and parent-child relationships. The SDK receives spans via `Tracer` and forwards ended spans to `SpanProcessor` instances.

With Spring Boot, automatic instrumentation can create spans for incoming requests, outgoing HTTP calls, and supported library operations. Business code should add spans for meaningful steps such as charging payment, reserving inventory, or confirming orders. Avoid creating spans for every small function; a readable trace should represent meaningful operation boundaries.

Manual span creation example:

```java
Tracer tracer = openTelemetry.getTracer("com.example.inventory");
Span span = tracer.spanBuilder("inventory.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("inventory.warehouse", warehouseCode);
    reserveItems(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR, "Unable to reserve inventory");
    throw error;
} finally {
    span.end();
}
```

`makeCurrent()` places the span into the current `Context` for the duration of `Scope`. Instrumentation running within that scope can obtain the current span to establish parent-child relationships. Always close `Scope` and call `end()` even when the operation throws an exception; otherwise, context can leak into subsequent work or spans may remain unfinished.

This snippet assumes `openTelemetry` is initialized and `reserveItems(order)` is an application business operation. In a complete Java class, import `Tracer`, `Span`, `StatusCode`, and `Scope` from the OpenTelemetry API/context.

Never record tokens, passwords, payment details, or sensitive personal information in span attributes. For attributes that may contain IDs or user-supplied data, consider access controls, retention periods, and the risk of exposing sensitive data.

### 4.2. Context Propagation Between Services

A trace can only connect spans belonging to multiple processes when context is propagated across communication boundaries. W3C Trace Context uses headers such as `traceparent` to carry the trace identifier, parent span, and trace flags; W3C Baggage carries additional key-value pairs when configured.

With instrumented HTTP clients/servers, libraries usually inject context into outgoing requests and extract context from incoming requests automatically. For queues or custom protocols, the application must use propagators to inject context into message metadata/headers and extract it on the consumer side. Do not generate a new trace ID at each service if the goal is to trace a request end-to-end across the system.

Baggage can traverse multiple services, so avoid putting secrets, large payloads, or personally identifiable information into baggage. Only propagate attributes genuinely required for cross-service processing.

### 4.3. Metrics and Measurements

Metrics represent aggregated behavior over time. The SDK provides common instrument types:

- **Counter** counts occurrences, e.g., number of successfully processed orders.
- **UpDownCounter** tracks quantities that can increase or decrease, e.g., number of pending tasks.
- **Histogram** records distributions, e.g., request processing duration or payload size.
- **ObservableGauge** reads current values from an observed source, e.g., queue depth.

Example recording processed counts by operation type and outcome:

```java
Meter meter = openTelemetry.getMeter("com.example.orders");
LongCounter processedOrders = meter.counterBuilder("app.orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

processedOrders.add(1, Attributes.of(
    AttributeKey.stringKey("operation"), "checkout",
    AttributeKey.stringKey("outcome"), "success"
));
```

This snippet assumes `openTelemetry` is a shared SDK instance and `Meter` and `LongCounter` are imported from the OpenTelemetry API.

Metric attributes must have a bounded set of values. Do not use `user.id`, `order.id`, `request.id`, URLs with dynamic parameters, or exception messages as metric dimensions. Each combination of attributes can create a separate time series; excessively high cardinality increases memory usage, storage space, and query costs. IDs needed to investigate a specific request are generally better suited for traces or logs.

### 4.4. Logs Correlated with Traces

Log records describe application-level events. When a log is emitted in a context with an active current span, compatible integrations can attach `trace_id` and `span_id` to the log. From an error log, operators can open the corresponding trace to inspect steps before and after the failure.

In Java/Spring Boot, logs are commonly emitted via SLF4J with Logback or Log4j. You can use a compatible bridge/appender to send logs into the OpenTelemetry Logs SDK, or collect logs from stdout via the Collector depending on the architecture. Choose one clear log export path to avoid having the same record both sent directly from the SDK and collected again from stdout by the Collector.

Structured logs should include severity, message body, timestamp, logger name, and necessary attributes. Having `trace_id` and `span_id` aids correlation; the log itself still needs clear content to explain the event. Never log secrets or personal data just because logs are routed into the telemetry system.

## 5. Processing Data Inside the SDK

The SDK does not necessarily send every record immediately when the API creates it. Processing components balance latency, application resources, and data delivery reliability.

### 5.1. SpanProcessor

`SpanProcessor` receives notifications when a span starts and when it ends. The processor can filter, enrich, or forward ended spans to an exporter.

- `SimpleSpanProcessor` sends each span immediately when it ends. This is useful for testing or simple diagnostics, but synchronous export can add latency to requests.
- `BatchSpanProcessor` queues spans and sends them in batches in the background. This is typically the right choice for production environments.

The batch processor has limits such as queue size, batch size, export interval, and exporter timeout. If the application generates spans faster than the export rate over a prolonged period, the queue can fill up and some data will be dropped. Therefore, monitor export errors, dropped record counts, and Collector/backend load; simply increasing the queue size only delays the issue if downstream still cannot keep up.

### 5.2. MetricReader, Aggregation, and View

The Metric SDK collects measurements and aggregates them before the reader collects them for export. `PeriodicMetricReader` reads and exports metrics at fixed intervals. Short intervals provide fresher data but increase export frequency and system load; long intervals reduce load but make dashboards update more slowly.

`View` allows customizing how the SDK handles an instrument, such as choosing an aggregation or limiting the set of retained attributes. This is an essential tool for controlling cardinality and data volume. Determine which dimensions are needed for operational questions upfront rather than exporting every collectible attribute.

### 5.3. LogRecordProcessor

The log processor processes log records before the exporter sends them. `BatchLogRecordProcessor` groups multiple records into batches to reduce network call overhead. Configure queue sizes and intervals appropriate for log throughput; at shutdown, allow the processor a chance to flush pending logs.

### 5.4. Sampling for Traces

Sampling decides which traces or spans are retained. Sampling in the SDK typically occurs when a span starts, before the full trace finishes:

- `always_on` keeps all traces; easy to investigate but can generate high data volume and cost.
- `always_off` drops all traces; suitable when tracing is disabled, but cannot serve request investigation needs.
- `traceidratio` retains a percentage based on the trace ID.
- `parentbased` respects the sampling decision from the parent span; can be combined with a ratio sampler for root spans.

In multi-service systems, parent-based samplers help services follow the same decision propagated via context. If child services decide independently, a trace can miss segments across certain services.

SDK sampling is head sampling: the decision is made early. The Collector can perform tail sampling after receiving a trace's spans, such as keeping traces with errors or high latency. Tail sampling requires the Collector to maintain state and wait for sufficient data over a time window; it cannot recover spans already dropped by the SDK before sending. Therefore, if using tail sampling to select traces by final outcome, configure the SDK's head sampler broadly enough to send the required spans to the Collector.

## 6. Exporting Data via OTLP and the Collector

The exporter is responsible for sending data from the SDK to a destination. OTLP is OpenTelemetry's standard protocol supporting traces, metrics, and logs. For OTLP/gRPC, the Collector commonly listens on port `4317`; for OTLP/HTTP protobuf, it commonly uses port `4318`.

In production, applications typically send to a nearby Collector or a Collector gateway. The Collector receives OTLP, applies processors such as memory limiter and batch, and routes to the corresponding backends. This model enables switching backends, adding filters, or changing routing without modifying application code.

Minimal illustrative configuration for a Collector receiving all three signals over OTLP and forwarding them via an OTLP exporter:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Only for test environments in trusted networks

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is an illustrative example of pipeline structure; endpoints, memory limits, TLS, and exporters must be tailored to the environment. Do not enable `insecure` when transmitting over untrusted networks. In production, configure certificates, authentication, and network policies as required by the platform.

The SDK and Collector have different responsibilities. The SDK should handle tasks requiring in-process context such as creating spans, attaching Resources, initial sampling, and batch exporting. The Collector is suited for centralized processing such as memory limiting, batching, filtering, routing, and tail sampling. Avoid applying the same policy in both places without understanding their order of impact.

## 7. Lifecycle Management and Reliability

Telemetry is part of the application, but should never make the application unavailable when an observability backend experiences a temporary outage. SDK configuration must account for the following scenarios:

1. **Initialize once:** create providers before instrumentation needs them. Avoid replacing global providers after libraries have already cached references to an older provider.
2. **Asynchronous export:** use batch processors to minimize impact on requests. Set intentional queue limits and timeouts.
3. **Graceful shutdown:** when the Spring context closes, call `shutdown()` on tracer, meter, and logger providers within a bounded wait time to flush remaining data.
4. **Downstream failures:** inspect internal SDK/Collector logs and metrics to see if exporters are failing, queues are full, or the Collector is rejecting data.
5. **Security:** protect endpoints, credentials, and TLS; filter sensitive data prior to export.
6. **Resources:** monitor CPU, memory, and data volume generated by instrumentation. Overly granular instrumentation can add significant overhead at high traffic.

Common issues and troubleshooting steps:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No traces visible | SDK/exporter not initialized, sampler dropping traces, or wrong endpoint | Check providers, sampler, environment variables, and export logs |
| Traces split across services | Context not injected/extracted or incompatible propagators | Check `traceparent`, HTTP instrumentation, and propagator configuration |
| Duplicate spans | Java agent, starter, and manual instrumentation all creating spans | Identify which components are instrumenting the same library |
| Metrics exported slowly | Long `MetricReader` interval or slow Collector/backend processing | Check interval and downstream processing times |
| Lost spans/logs on shutdown | Providers not shut down or timeout too short | Check application shutdown hooks and flush results |
| Increasing memory or too many metric time series | Queue falling behind or high cardinality | Check queues, metric attributes, and View configuration |

## 8. Practical Deployment Workflow

When introducing the SDK into a Spring Boot application, you can proceed in the following sequence:

1. Choose the Java agent, Spring Boot starter, or manual configuration; clearly document which component owns SDK creation.
2. Declare consistent Resources for `service.name`, version, and environment.
3. Enable instrumentation for the HTTP servers/clients, databases, and messaging systems the application actually uses.
4. Add business spans at boundaries requiring investigation; use semantic conventions for standard attributes and clearly namespaced names for custom attributes.
5. Configure propagators so context crosses HTTP or message brokers.
6. Choose a sampler matching traffic volume and investigation goals; coordinate with tail sampling if the Collector needs full-trace decisions.
7. Configure metric readers, log processors, and batch span processors with appropriate resource limits.
8. Send OTLP to the Collector and verify all three pipelines—traces, metrics, and logs—receive data.
9. Verify shutdown, exporter errors, queues, cardinality, and sensitive data before broad rollout.

An end-to-end verification can begin with a test request: confirm the trace appears in the backend, parent-child spans connect across services, the metric increments by exactly one unit, logs include `trace_id`/`span_id` when correlation is configured, and the Collector reports no export errors. Next, trigger an error request to verify span status, exception events, and corresponding logs.

## 9. Key Takeaways

- The API is the surface for creating telemetry; the SDK implements management, processing, and export.
- Resources identify the service; span attributes, metric attributes, and log attributes describe activity at different levels.
- Batch processors reduce export overhead but require properly configured queues, timeouts, and shutdown.
- Propagation connects context across processes; sampling governs how many traces are kept.
- Metrics require cardinality control; traces and logs are better suited for investigating individual requests or entities.
- OTLP enables applications to send telemetry to the Collector, where it can be processed and routed to backends.
- Within a process, there must be a single consistent mechanism managing the SDK and its lifecycle.
