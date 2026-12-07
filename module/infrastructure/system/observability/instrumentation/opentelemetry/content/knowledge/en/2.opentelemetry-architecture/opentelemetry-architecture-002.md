# API: The Contract for Application Code and Libraries to Record Telemetry

In a Java/Spring Boot application, business code and libraries need a unified way to describe what is happening: which steps an HTTP request passes through, how long an operation takes, how many orders are created, and what errors just occurred. The OpenTelemetry API provides the programming contract for recording this information as traces, metrics, and logs.

The API is the surface that application code and libraries call. It defines the concepts, data types, and recording operations; the underlying implementation decides how data is processed, sampled, and where it is exported. Thanks to this boundary, a library can integrate telemetry without depending on the specific observability backend used by the host application.

## Where Does the API Sit in the OpenTelemetry Architecture?

A typical deployment flow consists of the following layers:

```mermaid
flowchart LR
    A[Java / Spring Boot Application] --> B[OpenTelemetry API]
    L[Instrumented Libraries] --> B
    B --> C[OpenTelemetry SDK]
    C --> D[Processors and Readers]
    D --> E[OTLP Exporters]
    E --> F[OpenTelemetry Collector]
    F --> G[Traces / Metrics / Logs Backend]
```

| Component | Responsibility |
|---|---|
| **API** | Provides `Tracer`, `Meter`, logging APIs, `Context`, span types, metric instruments, and attributes for code to generate telemetry. |
| **SDK** | Provides the actual implementation for the API; manages span processors, metric readers, log processors, samplers, resources, and lifecycle. |
| **Exporter** | Converts data from the SDK into a target protocol or destination, typically OTLP. |
| **Collector** | Receives, processes, filters, samples at the appropriate stage, and routes telemetry to one or more backends. |

The API does not open connections to the Collector, does not hold backend addresses, does not decide sampling policies, and does not store data long-term. Those responsibilities belong to the SDK, exporter, and Collector configuration. Consequently, API calls in business code can remain unchanged when operations teams swap the Collector or backend.

## The Contract Between Applications and Libraries

OpenTelemetry designs its API to decouple where telemetry is emitted from where telemetry is configured and exported.

- **Libraries** only need to depend on the OpenTelemetry API. A library obtains a tracer or meter under an instrumentation scope name and records meaningful operations within its scope. A library does not create an SDK, configure exporters, or take over process-wide telemetry configuration.
- **Applications** are responsible for initializing and configuring the SDK. The application decides the resource, sampler, exporter, metric reader, log processor, propagator, and how to connect to the Collector.
- **Environments without an enabled SDK** can still run instrumented libraries. By default, the API can provide a no-op implementation, so recording calls do not alter business behavior. Once the application configures an SDK, those same calls begin producing actual telemetry.

In Java, `GlobalOpenTelemetry.get()` is a convenient entry point to the global instance. Library code should not call `GlobalOpenTelemetry.set(...)` or install a global SDK on its own, as the host application must control configuration and lifecycle. For independently testable application code, passing the `OpenTelemetry` instance via constructor or dependency injection generally provides better dependency control than calling the global instance everywhere.

Each tracer, meter, or logger is obtained under an **instrumentation scope**. The scope typically carries the package or component name creating the instrumentation and optionally a version. The scope identifies which component produced the telemetry; it differs from `service.name`, which identifies the running service. For example, `com.acme.orders` might be the scope of an order-processing library, while `service.name=checkout-api` identifies the application process using that library.

## Traces API: Describing the Path of a Request

A trace represents an activity spanning multiple components. A trace consists of spans with parent-child relationships or links to one another. A span typically represents a clearly bounded operation, such as receiving an HTTP request, validating an order, querying a database, or sending a message.

A span can contain:

- **Span name and kind**: a name describing the operation; `SpanKind` indicates the role such as `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, or `INTERNAL`.
- **Context and relationships**: trace ID, span ID, parent span, and `links` to other spans.
- **Attributes**: structured key-value pairs, such as `order.channel` or `http.request.method`.
- **Events**: significant milestones occurring during the span lifecycle, optionally with attributes.
- **Status and exceptions**: indicates the outcome of the operation and error details for diagnostics.

The following example illustrates how a business component creates a span for an order validation step. The tracer name and version identify the instrumentation scope; the span carries a name meaningful in the business domain.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderValidator {
    private static final Tracer TRACER = GlobalOpenTelemetry.get()
            .getTracer("com.acme.orders", "1.0.0");

    public void validate(String channel) {
        Span span = TRACER.spanBuilder("orders.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);
            // Perform business validation here.
            span.addEvent("order.validation.completed");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

When starting a span, the API defaults to using the current context as the parent if that context contains a valid span. `makeCurrent()` places the new span into the current execution thread's context; `Scope` in the `try` block restores the previous context upon exiting the block. `span.end()` must be called on all paths, including when the operation throws an exception. If an independent root trace is needed, you can explicitly opt out of a parent span; only do so when a business boundary genuinely requires a new trace.

Not every exception means the span failed. Record exceptions and set status `ERROR` when the error reflects a failure outcome requiring diagnostics. For expected business rejections—such as a user entering an invalid promo code—marking the entire span as an error can distort operational signals.

### Context and Propagation

`Context` carries information alongside the execution flow, including the current span and baggage. Context allows deeper spans to become children of the active operation rather than creating disconnected traces. For synchronous execution, `makeCurrent()` is usually sufficient to set context within a code block.

For asynchronous execution, executors, or callbacks, context must be propagated to the new task. Otherwise, spans created in background tasks may lose their relationship with the original request. The Java Context API provides wrappers such as `Context.wrap(...)`; framework instrumentation can also handle context propagation for supported executors and frameworks.

When a request crosses service boundaries, the propagator injects context into transport metadata and the receiving side extracts context to continue the trace. For HTTP, W3C Trace Context typically uses `traceparent` and `tracestate` headers; baggage can transmit additional metadata across services. Do not manually concatenate or parse these headers as raw strings in business code. Configure propagators and use the corresponding instrumentation or propagation API. Baggage is not a place for passwords, tokens, personal data, or sensitive information.

## Metrics API: Measuring Trends and Distributions

Metrics represent measurements aggregated over time. The API provides `Meter` and instruments for code to record values. Choose an instrument based on the semantics of the measurement:

| Instrument | Use When | Example |
|---|---|---|
| Counter | Value only increases or accumulates | Number of orders created, retry count |
| UpDownCounter | Value can increase and decrease | Number of in-flight requests |
| Histogram | Need to inspect the distribution of multiple measurements | Processing latency, payload size |
| Gauge or observable instrument | Need to observe a current value | Queue depth, open connections |

The example below records the total number of orders and the processing duration distribution. The `order.channel` attribute has a bounded set of values, making it suitable as a metric analysis dimension.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.orders", "1.0.0");

    private static final LongCounter CREATED = METER.counterBuilder("orders.created")
            .setDescription("Total number of orders created")
            .setUnit("{order}")
            .build();

    private static final DoubleHistogram PROCESSING_DURATION =
            METER.histogramBuilder("orders.processing.duration")
                    .setDescription("Order processing duration")
                    .setUnit("s")
                    .build();

    public static void recordCreated(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(
                AttributeKey.stringKey("order.channel"), channel);

        CREATED.add(1, attributes);
        PROCESSING_DURATION.record(elapsedSeconds, attributes);
    }
}
```

Metrics can be aggregated over large volumes of requests, so each unique combination of attributes creates another time series or data group to store. Avoid putting `order.id`, email addresses, URLs with dynamic queries, or trace IDs into metric attributes. These values have high cardinality and can sharply increase storage and query costs. When needing to investigate an individual request, use traces or contextual logs; metrics should focus on stable dimensions like HTTP method, operation type, deployment region, or sales channels with finite values.

Metric names, descriptions, units, and attributes should align with OpenTelemetry semantic conventions whenever applicable conventions exist. Units must accurately reflect measured values, such as seconds (`s`) for duration; do not implicitly change units between recordings.

## Logs API: Recording Structured and Contextual Events

Logs describe specific events and are typically useful when needing to know what happened during an operation. The OpenTelemetry Logs API provides a logger and log record builder to record body, severity, and attributes. An example illustrating emitting a log record:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;

Logger logger = GlobalOpenTelemetry.get()
        .getLogsBridge()
        .get("com.acme.orders");

logger.logRecordBuilder()
        .setSeverity(Severity.INFO)
        .setBody("Order accepted")
        .setAttribute(AttributeKey.stringKey("order.channel"), "web")
        .emit();
```

In Spring Boot applications, logs are usually already emitted via SLF4J with Logback or Log4j. Logging frameworks can be integrated using an OpenTelemetry bridge or appender to forward log records to the telemetry pipeline. Check the OpenTelemetry Java version in use because the log API and framework integrations may vary across versions. Avoid emitting the same event through both an application logger and the Logs API if the pipeline already captures that logger, as doing so can produce duplicate logs.

To correlate logs with traces, the pipeline needs to preserve the `trace_id` and `span_id` of the current context. An appropriate bridge or instrumentation can inject these fields into the log record or MDC. Only write trace ID strings manually when there is a specific reason and the context retrieval mechanism is verified; generating values manually can cause logs to mismatch actual traces. Severity, body, and attributes should have a stable structure so backends can filter and query them.

## Semantic Conventions and Resource

The API allows custom names and attributes, but an observability system can only compare data across services when components share conventions. Semantic conventions define attribute names, meanings, and data types for common domains such as HTTP, databases, messaging, RPC, and runtimes.

When instrumenting an HTTP or database call, prefer the corresponding semantic convention rather than inventing similar-sounding custom keys. For domain-specific business attributes, use a clear namespace such as `order.channel` or `payment.method`. Keep data types consistent and avoid changing the meaning of a key across versions.

A Resource describes the entity producing telemetry, typically a process or service. In an application, attributes such as `service.name`, `service.version`, and deployment environment details help distinguish data sources. Resources are configured in the SDK at initialization; they should not be repeated as attributes on every span or metric once attached at the resource level.

## Who Configures the API in a Java/Spring Boot Application?

The application initializes the SDK once during bootstrap, before components start recording telemetry. Configuration typically includes:

1. **Resource**: sets the service name and attributes identifying version and environment.
2. **Tracing**: chooses the sampler, span processor, and OTLP span exporter.
3. **Metrics**: configures the metric reader, collection interval, and OTLP metric exporter.
4. **Logs**: configures the log processor, exporter, or bridge from the logging framework.
5. **Propagation**: chooses propagators compatible with services across the system, typically W3C Trace Context and Baggage.
6. **Lifecycle**: closes the SDK cleanly when the application stops to flush buffered data.

In Spring Boot, you can use the Java agent, starter, or instrumentation libraries to automatically instrument HTTP servers/clients, JDBC, messaging, and supported frameworks. The manual API is well suited for adding spans or metrics for business logic that auto-instrumentation cannot understand. Before adding a manual span around an automatically instrumented operation, check whether that operation already has a span; duplicate instrumentation can create hard-to-read span trees and double-count metrics.

Sampling, batch processing, and exporting are responsibilities of the SDK or Collector. Business code should always describe the operation accurately rather than skipping recording under the assumption that a request will be sampled out. Sampling policies can change per environment without modifying instrumentation code.

## Testing and Common Design Pitfalls

Instrumentation can be tested using an in-memory configured SDK, then inspecting emitted spans, attributes, events, statuses, and metrics. For library code, also test the case with no SDK present to verify the library continues functioning normally. For applications, verify parent-child relationships across synchronous and asynchronous boundaries, as well as trace context propagation over HTTP or messaging.

Common pitfalls to avoid:

- **Libraries initializing their own SDK or exporter**: takes configuration control away from the application and can create multiple pipelines within the same process.
- **Not ending spans**: distorts durations and retains unnecessary resources. Place `end()` in `finally`.
- **Not restoring context**: causes spans from different requests to be wrongly attached as parent-child when using thread pools or callbacks.
- **Creating spans for every line of code**: generates excessive data and makes traces hard to read. Choose operation boundaries with diagnostic value.
- **Using metrics for per-record identifiers**: causes high cardinality. Keep detailed identifiers in controlled traces or logs.
- **Arbitrary naming**: prevents sharing dashboards and queries across services. Prefer semantic conventions and consistent business conventions.
- **Recording sensitive data**: attributes, baggage, and logs can traverse many systems. Record only necessary data with appropriate filtering policies and access controls.
- **Duplicate instrumentation**: auto-instrumentation and manual instrumentation describing the same operation can produce duplicate spans or measurements.

When troubleshooting missing data, inspect boundary by boundary: did code invoke the API; is the API instance wired to an SDK or running in no-op mode; does the SDK have an appropriate processor or reader; is the exporter sending to the right Collector; is the Collector receiving and routing that signal? This systematic check pinpoints the responsible layer without randomly altering business code.

## Instrumentation Design Checklist

- [ ] Each library depends only on the API and leaves SDK configuration to the application.
- [ ] Instrumentation scopes have stable names and versions.
- [ ] Spans represent clear operation boundaries with appropriate names, kinds, attributes, and lifecycles.
- [ ] Context is preserved across asynchronous tasks and service boundaries.
- [ ] Metrics use appropriate instruments, units, and attributes; cardinality is controlled.
- [ ] Logs have severity, body, attributes, and are correlated with context when possible.
- [ ] Resources and semantic conventions are consistent across services.
- [ ] SDK, exporters, propagators, and Collector are configured at the application or platform layer.
- [ ] Instrumentation is tested both with an SDK enabled and with the API running in no-op mode.

When API boundaries are respected, applications and libraries can collaboratively produce telemetry under a unified contract. Instrumentation code focuses on describing operations; the SDK and Collector handle processing and transport. This allows development teams to adjust observability configurations per environment without rewriting business logic.
