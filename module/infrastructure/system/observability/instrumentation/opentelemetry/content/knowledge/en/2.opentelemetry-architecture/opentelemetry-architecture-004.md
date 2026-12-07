# Instrumentation: The Code Connecting Observed Operations to the API

In a Java/Spring Boot application, a business operation such as creating an order may call several functions, query a database, and send an HTTP request to another service. To understand how that operation executes, the application needs to emit measurement data at meaningful points: when work starts and finishes, whether it succeeds or fails, how long it takes, and the context of the call.

**Instrumentation** is the code and libraries that connect operations in the application to OpenTelemetry (OTel) interfaces to produce telemetry. It determines which operations are observed, what data is recorded, and the relationships between units of work. In the context of integrating OTel into Java/Spring Boot, instrumentation serves as the bridge between application logic and the APIs that produce traces, metrics, and logs; the data is subsequently processed by the SDK and exported to the Collector or receiving system.

## Position of Instrumentation in the OTel Architecture

Instrumentation is not where telemetry is stored or displayed. It lives close to application code and uses the OTel API. A typical flow can be visualized as follows:

```mermaid
flowchart LR
    A[Business Operation] --> B[Instrumentation]
    B --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D --> E[Exporter / OTLP]
    E --> F[OpenTelemetry Collector]
    F --> G[Observability Backend]
```

Each part has distinct responsibilities:

| Part | Responsibility |
| --- | --- |
| Application code | Executes business logic, such as creating an order or calculating shipping fees. |
| Instrumentation | Selects measurement points and attaches observability data to operations; can be added automatically or written manually. |
| OTel API | Provides interfaces to create spans, record metrics, and emit logs following the OTel model. |
| OTel SDK | Implements the API; manages Resource, sampling, span/metric/log processing, and exporters. |
| Collector | Receives, processes, and routes telemetry to destinations. |
| Backend | Stores, queries, visualizes, and alerts on telemetry. |

Separating the API from the SDK prevents instrumentation code from depending directly on the backend. A library can call the OTel API; the application decides the SDK and export configuration suited to the deployment environment. If no SDK is installed, the API can operate in no-op mode: application code can still call the API, though telemetry will not be collected and exported as expected.

## Two Ways to Create Instrumentation

### Automatic Instrumentation

Automatic instrumentation adds observability to supported libraries or frameworks without inserting OTel statements at every location in business code. In Java, the OpenTelemetry Java agent is commonly attached to the JVM at startup. The agent uses runtime instrumentation mechanisms to observe library calls, such as incoming/outgoing HTTP requests, JDBC operations, or processing in certain frameworks.

In a Spring Boot application, this approach typically creates spans for incoming controller requests, HTTP client calls, or database queries when the agent version supports the corresponding libraries. Exact coverage depends on the agent version, library, configuration, and how the application is launched. Therefore, do not assume every library or every business operation is instrumented automatically.

Example of launching an application with the Java agent:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar app.jar
```

The agent can typically be configured via system properties or environment variables. The example above simply illustrates attaching the agent and setting the OTLP address; select an agent version compatible with your runtime and actual Collector configuration. `service.name` identifies the service emitting telemetry, distinguishing `order-service` from other services in the same system.

The advantage of automatic instrumentation is rapid deployment, broad coverage of library calls, and reduced repetitive measurement code. Its limitation is that the agent only understands supported integration points; it usually does not know the meaning of custom business rules like "confirm inventory" or "apply discount code".

### Manual Instrumentation

Manual instrumentation is code actively written by the development team using the OTel API. This approach fits important business operations, internal libraries, or processing paths that automatic instrumentation cannot interpret.

For example, the agent might already create spans for HTTP requests and database queries, but it does not know which code segment represents calculating the order total. The development team can add an `order.calculate-total` span to represent that business boundary.

Both approaches complement each other. You can use the agent to automatically track framework boundaries and use manual code to add business semantics. Inspect existing spans before adding new ones to avoid creating two spans describing the same HTTP request or database query.

## Using the OTel API to Create Spans

In the OTel Traces API, `Tracer` creates spans. Each span represents an operation with a name, start/end timestamps, span kind, attributes, events, and status. A span can be a root span or a child of an active span in the current context.

The following example creates a span for a business operation in Java:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public long calculateOrderTotal(int itemCount) {
    Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.orders", "1.0.0");
    Span span = tracer.spanBuilder("order.calculate-total")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("cart.item_count", (long) itemCount);
        return calculateTotal(itemCount);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

In this example:

- `getTracer` retrieves a tracer by the instrumentation library's name and version. This is the **instrumentation scope**, which identifies the component that produced the telemetry.
- `spanBuilder` sets the span name and kind. `INTERNAL` fits internal operations within the application.
- `makeCurrent()` places the span into the current context within a `Scope`, allowing subsequent instrumented operations to create child spans.
- `setAttribute` adds metadata describing the operation. Attributes should have stable types and meanings.
- `recordException` and `setStatus` record failures when the operation fails.
- `end()` ends the span. Place this call in `finally` so the span is always closed even when an exception occurs.

Do not create spans for every small function call. A span should describe a unit of work useful for diagnostics, such as handling a request, calling a dependency service, or executing a business step of notable duration. Span names should be stable and describe the operation, e.g., `order.reserve-inventory`; avoid putting order IDs or dynamic values into names as that increases distinct span names and makes aggregation difficult.

## Choosing the Right Span Kind and Data to Record

OTel defines common span kinds:

| Span Kind | Use When |
| --- | --- |
| `INTERNAL` | Performing work inside a process, such as calculating totals or applying policies. |
| `SERVER` | Receiving and handling an incoming external request, such as a Spring Boot HTTP endpoint. |
| `CLIENT` | Calling an external service or system, such as an HTTP client or database call. |
| `PRODUCER` | Sending a message or enqueuing an asynchronous job. |
| `CONSUMER` | Receiving and processing a message or asynchronous job. |

Library instrumentations usually pick the appropriate span kind automatically. When creating spans manually, select the kind matching the operation's role rather than using a single kind for all spans.

A span can carry three groups of information:

- **Attributes:** describe the operation using key-value pairs, such as order type or item count.
- **Events:** record an occurrence during the span's lifecycle, such as a retry step or an important state transition.
- **Status:** indicates whether the operation failed. Only mark error when failure semantics apply; not every business outcome like "product not found" is inherently a technical error.

When appropriate Semantic Conventions exist, prefer standard attribute names. For custom business attributes, use a clear namespace consistent across services. Do not record tokens, passwords, payment details, or personal data in spans without valid justification and appropriate safeguards.

## Using the OTel API to Record Metrics

Traces explain the path of a specific operation; metrics show overall trends. Instrumentation can produce metrics to measure order counts, retry counts, or business processing times.

Example creating a counter to count created orders:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter meter = GlobalOpenTelemetry.getMeter(
            "com.example.orders", "1.0.0");

    private static final LongCounter ordersCreated = meter
            .counterBuilder("orders.created")
            .setDescription("Number of successfully created orders")
            .setUnit("{order}")
            .build();

    public void recordCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
                AttributeKey.stringKey("order.channel"), channel));
    }
}
```

Only call `recordCreated` after order creation succeeds according to business definitions. The `order.channel` attribute helps analyze by sales channel if its number of values is controlled. Never add `order.id`, `user.id`, email, or random IDs to metric labels: each new value can create a separate time series, causing cardinality and storage costs to surge.

When needing to analyze processing time distributions, use a Histogram instead of recording only an average value. Choose instruments based on operational questions: Counter for total event counts, Histogram for measurement distributions, UpDownCounter for quantities that go up and down, and Gauge/Observable instruments for values observed at collection time.

## Logs and Trace Correlation

Logs usually already exist in an application via SLF4J and a logging backend. Instrumentation can enrich logs with trace context so operators can navigate from a span to corresponding log lines. With the Java agent, the ability to populate trace context into MDC or integrate logging depends on the library and active configuration. OTel also has a Logs API and logs data model to emit or convert logs in a standard way.

For example, a log line emitted during request handling can carry `trace_id` and `span_id` fields. When these fields match the trace, operators can locate logs generated during the same execution. Do not generate random trace IDs in the logger; use the OTel-managed context to preserve accurate correlation.

Installing OTel does not automatically turn all existing loggers into OTel logs. Clearly determine whether you are using a logging bridge, appender, agent instrumentation, or the Logs API, and avoid exporting the same record through multiple paths causing duplication.

## Context: Preserving Parent-Child Relationships Between Operations

Spans only form a meaningful trace when relationships between them are properly maintained. While a span is active, `makeCurrent()` places that span into the current context. Spans created within that context scope default to linking to the current span, unless code explicitly specifies another parent or starts a new trace.

In synchronous code, `try-with-resources` restores the previous context when exiting the scope. With asynchronous processing, context is not automatically guaranteed to cross every executor, callback, or thread boundary. Use context propagation mechanisms supported by OTel libraries or frameworks, or wrap tasks so the current context is restored when the task runs. Forgetting to propagate context can cause child spans to become standalone traces or lose their link to the original request.

When making HTTP calls to another service, client-side instrumentation typically injects W3C Trace Context into headers; server-side instrumentation extracts context to continue the trace. For custom protocols or libraries, teams may need to configure propagators and matching inject/extract calls. Avoid writing parallel custom trace ID propagation alongside OTel, as it easily leads to inconsistent context.

## Resource and Instrumentation Scope

These two concepts are often confused when reading telemetry:

| Concept | Description | Example |
| --- | --- | --- |
| Resource | The entity emitting telemetry, typically the running service or process. | `service.name=order-service`, `service.version=2.4.0`, environment `production`. |
| Instrumentation scope | The library or instrumentation component creating telemetry. | `com.example.orders` version `1.0.0`. |

Resource tells the backend which service and environment the data came from. Instrumentation scope tells which library created the span or metric. Do not use the tracer name as a replacement for `service.name`, and do not put instrumentation library version info into Resource if it actually represents scope.

## Boundary Between Automatic and Manual Instrumentation in Spring Boot

A practical setup lets the agent observe technical boundaries and adds manual spans for business steps:

```text
Incoming HTTP request to Spring Boot
  └─ SERVER span (agent)
      └─ order.create (manual)
          ├─ inventory.reserve (manual or library instrumentation)
          │   └─ HTTP CLIENT span (agent, if client is supported)
          └─ database operation (JDBC span, if driver is supported)
```

The example above illustrates responsibility division, not a mandatory span structure. If the agent already creates a span for an HTTP or JDBC call, do not add a duplicate manual span around that exact same call. Manual spans should explain the business meaning wrapping technical operations.

Before adding instrumentation, check the Java agent version, frameworks/clients/drivers in use, and exporter configuration. If the application initializes the OTel SDK itself rather than using the SDK provided by the agent, do so intentionally to avoid configuring two SDKs or two telemetry export pipelines simultaneously. In Spring Boot, also ensure instrumentation initialization aligns with the application lifecycle and does not recreate providers or meters on every request.

## Verifying Instrumentation Works Correctly

A useful check should verify both the presence and semantics of data:

1. Send a representative request through a Spring Boot endpoint.
2. Inspect the trace to ensure it has a server span and expected child spans; span names are stable, span kinds are appropriate, and parent-child relationships are accurate.
3. Trigger a controlled error in a test environment; verify the span records the error and is properly ended.
4. Perform a successful business operation; verify the counter increments once and metric attributes have a controlled set of values.
5. Locate corresponding logs and verify `trace_id`/`span_id` if the logging pipeline is configured for correlation.
6. Verify data is exported to the Collector and backend; confirm Resource accurately identifies the service and instrumentation scope identifies the library.

When testing manual instrumentation code, you can configure a test SDK and exporter to inspect generated spans or metrics without depending on a production backend. Tests should assert meaningful observability behavior, such as closing spans on exceptions or incrementing counters only when orders succeed.

## Instrumentation Design Principles

- Place measurement points at meaningful boundaries: requests, dependency calls, business steps, or asynchronous tasks.
- Use automatic instrumentation for supported libraries; add manual instrumentation when business semantics unknown to the agent are needed.
- Choose stable, clear span and metric names; do not include unique IDs or dynamic input data in names.
- Prefer Semantic Conventions and standardize namespaces for custom business attributes.
- Preserve context across HTTP, messaging, and executors; verify parent-child relationships in asynchronous processing.
- Limit metric cardinality and only record attributes genuinely needed for diagnostics.
- Protect sensitive data and avoid recording secrets in attributes, events, or logs.
- Monitor sampling and instrumentation overhead; do not assume every span is retained or exported.
- Avoid duplicating instrumentation on operations already tracked by the agent or built-in library integrations.

Good instrumentation makes application behavior observable without obscuring business logic. When integrating OpenTelemetry into Java/Spring Boot, start with the technical boundaries supported by the agent, then add manual spans and metrics for key business decisions. Verify context, attribute names, error statuses, and actual exported data to ensure traces, metrics, and logs coherently describe the same execution flow.
