# How Shared Context Links Signals Together

A single request in a Java/Spring Boot application can produce multiple observability artifacts: a trace recording the path across services, metrics measuring duration and counts, and logs describing events occurring at each step. If each signal is collected in isolation, operators struggle to answer questions like: which services did this slow request go through, which span does this error log belong to, or is this latency spike tied to a specific group of requests?

OpenTelemetry solves correlation through **context** and the **propagation** mechanism. Context carries information attached to the current execution flow; propagation transmits the necessary information across process or service boundaries. When instrumentation uses the same context, traces, logs, and certain metric data can reference the same activity. Semantic conventions add consistent naming so those signals can be queried across multiple services.

Shared context does not merge traces, metrics, and logs into a single data type. Each signal retains its own purpose, structure, and storage model. Context provides the link that lets us pivot from one signal to another during an investigation.

## 1. The Problem When Signals Stand Alone

Suppose a `POST /orders` request enters the API Gateway, is routed to Order Service, and Order Service calls Payment Service and Inventory Service. During processing:

- Traces record spans for HTTP requests, order creation, payment calls, and inventory checks.
- Metrics record HTTP processing duration, database query latency, error request counts, and active request counts.
- Logs record order acceptance, payment outcomes, connection errors, or business decisions.

Without correlation metadata, Payment Service logs might only show that a transaction failed. Metrics might show payment latency rising, without pointing out which requests were affected. Traces might record a slow request, yet operators would have to hunt for the corresponding logs manually amid massive log volumes.

When signals are correlated, operators can open a specific trace, inspect child spans, and then filter logs by `trace_id` or `span_id`. From a metric with an exemplar, they can jump to a representative trace for an anomalous measurement. From an error log, they can trace backward to the span and preceding calls in the same trace.

## 2. What Is Context in OpenTelemetry?

In OpenTelemetry, `Context` is a structure carrying values bound to an execution point. Context typically holds the current span and may hold other values used by instrumentation components. Operations creating a new context generally inherit the current context and add or update one value; context is designed to be immutable to prevent one component from inadvertently mutating another component's data.

In Java, `Context.current()` returns the active context at the call site. When a span becomes the current span, instrumentation running inside that scope can retrieve it to create child spans or attach correlation metadata. The active scope is usually managed via `Scope` and a `try-with-resources` block, ensuring the previous context is restored upon leaving the block.

```java
Span span = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = span.makeCurrent()) {
    // Instrumentation invoked within this scope sees the current span.
    validateOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

This snippet illustrates the lifecycle of a manual span. In an application with OpenTelemetry Java Agent or appropriate Spring Boot instrumentation enabled, many spans for HTTP servers, HTTP clients, JDBC, and frameworks can be created automatically. Manual spans should add business information that automatic instrumentation cannot infer, such as order validation or shipping fee calculation steps.

`SpanContext` is the identifying part of a span within a trace. It includes `trace_id`, `span_id`, the sampled flag, and optionally `trace_state`. Spans belonging to the same trace share `trace_id`, while each span has its own `span_id`. Parent-child relationships between spans describe processing structure. `SpanContext` can be transmitted over the network without transmitting the full `Span` object or internal process state.

Context must also be distinguished from **Resource**. Resource describes the entity emitting telemetry, such as service name, version, and deployment environment. Attributes like `service.name` usually remain constant throughout a process's lifetime. Context, by contrast, changes with the execution flow and usually carries the current span of each request. Resource answers "which component emitted the data?", while context helps answer "which activity does this data belong to?".

## 3. Propagation Carries the Link Across Services

In-memory context inside one process does not automatically appear inside another process. When a request leaves Order Service to call Payment Service, instrumentation must encode trace metadata into the outgoing call's metadata and decode it on the receiving side. This process is called propagation.

For HTTP, OpenTelemetry commonly uses the W3C Trace Context standard. The `traceparent` header carries version, trace ID, parent ID, and trace flags. The `tracestate` header can carry vendor-ecosystem supplementary information. W3C Baggage is a separate standard for passing application-chosen key-value pairs.

Illustrative example of a `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example, `4bf92f3577b34da6a3ce929d0e0e4736` is the trace ID; `00f067aa0ba902b7` is the parent span ID sent in the call; the final flag `01` indicates the sampled state. This is a format example, not a hardcoded ID to use in an application.

When Payment Service receives the request, the propagator extracts metadata and builds a remote context. HTTP server instrumentation uses that context as the parent for the processing span in Payment Service. The new span shares the original `trace_id`, but gets a new `span_id`. When Payment Service calls a downstream service, it again passes the current context in the outgoing request headers.

```mermaid
sequenceDiagram
    participant Client
    participant Gateway as API Gateway
    participant Order as Order Service
    participant Payment as Payment Service
    Client->>Gateway: POST /orders
    Gateway->>Order: HTTP request + trace context
    Order->>Payment: HTTP request + trace context
    Payment-->>Order: Payment result
    Order-->>Gateway: Order creation result
    Gateway-->>Client: HTTP response
```

Spans created in each service can belong to the same trace when context is propagated and extracted properly. If one service does not support propagation, the trace can split into multiple independent segments. Logs and metrics in the disconnected service also become hard to correlate with the initial trace.

In Spring Boot applications, prefer existing supported instrumentation for servers, HTTP clients, messaging, and data-access libraries. Automatic instrumentation typically handles injecting and extracting context for supported libraries. For unsupported transports or internal libraries, you can use OpenTelemetry's `TextMapPropagator` to pass context across the appropriate carrier:

```java
TextMapPropagator propagator =
    openTelemetry.getPropagators().getTextMapPropagator();

// Sending side: inject current context into request headers.
propagator.inject(Context.current(), headers,
    (carrier, key, value) -> carrier.put(key, value));

// Receiving side: extract headers to create context for subsequent processing.
Context extracted = propagator.extract(Context.current(), headers,
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    });
```

This is a condensed API example; `headers` represents the actual transport carrier and must be replaced with the appropriate type. On the receiving side, processing must run within the extracted context, such as creating a scope from `extracted.makeCurrent()` inside a `try-with-resources` block. Do not generate a new trace ID per call when the goal is to preserve the relationship of a single request.

Propagation also applies to messaging. With Kafka or similar queues, trace metadata is written to message headers when publishing and extracted when the consumer processes the message. The consumer can continue the producer's trace or create a link relationship suited to the processing model. For background tasks, explicitly determine which context is propagated from the initiating request to the task and which context belongs to an independent execution.

## 4. How Context Links Traces, Logs, and Metrics

Each signal has a correlation mechanism suited to its data characteristics.

| Signal | Linking Information | Usage |
|---|---|---|
| Traces | `trace_id`, `span_id`, parent-child relationships | Assemble operations into a request path and identify slow or failing spans |
| Logs | `trace_id`, `span_id` in structured fields | Find logs belonging to a specific trace or span |
| Metrics | Resource, metric attributes, and exemplars carrying trace context | Analyze overall trends and then open a representative trace from a measurement |

### Traces: Structure of a Single Execution

A trace describes an activity across one or more components. Each span represents an operation with a start time, end time, attributes, events, status, and relationships to other spans. `trace_id` is the trace-level correlation key; `span_id` identifies the specific operation. Thus, multiple spans in a request can be grouped together even though they were created in different processes.

### Logs: Tying Events to the Current Span

When an application emits a log while a span is active, logging instrumentation can add `trace_id` and `span_id` to the log record. In Java, the exact implementation depends on the logging framework and instrumentation configuration; some setups place these values in MDC so patterns or JSON encoders write them as separate fields.

Example of a structured log:

```json
{
  "timestamp": "2026-12-05T07:20:15Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "service.name": "payment-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "payment.provider": "example-provider"
}
```

When finding an error log, operators can use `trace_id` to open the corresponding trace and `span_id` to pinpoint the span that emitted the log. Logs remain useful without a trace, though correlation fields may be empty if there is no active span, the trace was dropped by sampling, or the logging pipeline does not write those fields.

### Metrics: Aggregating Data and Using Exemplars

Metrics are typically aggregated over time and by attributes with bounded value sets, such as HTTP method, route, or status code. A metric like a duration histogram can show p95 increasing, yet each individual measurement is not necessarily stored with full trace context.

OpenTelemetry supports **exemplars**: sample references attached to a measurement that can carry trace ID and span ID. Backends supporting exemplars can display a link from a metric data point to the corresponding trace. Exemplars help transition from an aggregate symptom on a chart to a concrete execution example. Exemplar visibility and querying depend on the SDK, exporter, storage format, and backend.

Do not add `trace_id` or `span_id` as regular metric labels/attributes. Every request can produce new values, causing time-series count to grow very rapidly, consuming memory and degrading query performance. Use exemplars for linking to traces; keep metric attributes to analysis dimensions with appropriate cardinality such as normalized route, method, status class, or operation name.

## 5. Baggage Carries Information Across Services

Beyond trace context, OpenTelemetry has the concept of **Baggage** for passing application-defined key-value pairs across service boundaries. For instance, an application might pass `tenant.tier=gold` or `workflow.name=checkout` so downstream components know extra business context.

Baggage is not synonymous with span attributes. Trace context identifies traces and span relationships; baggage carries supplementary data; span attributes describe a specific span; Resource describes the service emitting telemetry. Baggage also does not automatically become attributes on traces, logs, or metrics. If you want to record a baggage value on a span or log, the application must explicitly read and attach it to the corresponding signal.

Only propagate genuinely necessary values. Never put authentication tokens, passwords, personal data, payment details, or secrets into baggage. Baggage headers can pass through many services and intermediaries, so treat it as data observable in multiple places. Limit size, item count, and propagation scope; validate or strip untrusted values at system boundaries. Baggage is neither an authorization mechanism nor a secret transport channel.

## 6. Applying This in Java/Spring Boot Applications

For signals to correlate consistently, configuration must be aligned from telemetry generation through data export.

### Enable Automatic Instrumentation First

OpenTelemetry Java Agent or Spring Boot instrumentation can automatically create spans and propagate context for supported libraries. When choosing a deployment approach, check the agent/starter version, Spring Boot version, and the application's actual HTTP, database, and messaging libraries. Avoid enabling multiple instrumentation mechanisms simultaneously for the same library if they produce duplicate spans.

Set stable Resource attributes for each service, minimally including `service.name` and typically `service.version`, `service.namespace`, or `deployment.environment.name` where appropriate. This enables backends to distinguish telemetry from `order-service` and `payment-service`, even when both appear in the same trace.

### Create Spans for Business Steps

Automatic instrumentation generally knows which endpoint a request entered and which library it called. It does not necessarily know the meaning of business steps. You can create manual spans around meaningful operations, give them stable names like `order.validate` or `payment.authorize`, and add necessary attributes.

```java
Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("payment.method", paymentMethod);
    return paymentGateway.authorize(paymentRequest);
} catch (PaymentException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Span names should describe the operation type and stay stable. Do not put order codes or user IDs into span names, as that turns the span name into a high-cardinality value. If investigating a specific entity is needed, consider attributes on traces or logs in accordance with your system's data policy; do not copy high-cardinality IDs into metric labels.

### Preserve Context Across Asynchronous Processing

A common mistake is losing context when work shifts to another thread. Current context in Java is typically managed per execution scope; calling a custom `Executor`, callback, or async API does not automatically guarantee context is propagated properly.

For `Runnable` tasks, you can capture context at the submission site and wrap the task with that context:

```java
Context parentContext = Context.current();
executor.execute(parentContext.wrap(() -> {
    // Current span inside the task inherits the captured context.
    processInBackground();
}));
```

With `CompletableFuture`, you can use a context-wrapped executor or wrap callbacks explicitly. With Spring WebFlux/Reactor, use instrumentation compatible with Reactor Context and the running library version; do not assume ThreadLocal always represents the current request when execution switches threads. Test success, error, and retry paths to confirm traces neither break nor attach to the wrong context.

### Put Trace Context into Logs

Choose logging instrumentation or integration configuration matching Logback/Log4j2 and the log format in use. Records should have separate `trace_id` and `span_id` fields, alongside Resource fields such as `service.name`. With JSON logs, separate fields are usually easier to filter and index than a concatenated text string inside the message.

Do not generate a random trace ID in the logger to fill a missing field. If context is absent, find the cause in instrumentation, propagation, or async boundaries. Generating an ID at log time creates a seemingly valid key that does not link to any real trace.

### Define Analyzable Metrics

Choose metric names and attributes following semantic conventions appropriate to the signal type. For example, HTTP server duration can be analyzed by method, normalized route, and response status code. Use route templates like `/orders/{orderId}` instead of URLs containing actual IDs to avoid creating too many time series.

If you want to pivot from latency charts to traces, confirm the pipeline supports exemplars from SDK to backend. Enabling exemplars does not replace designing metric attributes with appropriate cardinality.

## 7. Semantic Conventions Create a Shared Language

Context identifies signals belonging to the same activity; semantic conventions help services express information the same way. If each service names the same concept differently, cross-service queries become hard to maintain even when trace IDs are propagated accurately.

Some common attribute groups:

| Scope | Example Attributes | Meaning |
|---|---|---|
| Resource | `service.name`, `service.version`, `deployment.environment.name` | Service, version, and environment emitting telemetry |
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Method, route, and status code of the HTTP operation |
| Business span | `payment.method`, `order.type` | Context of a specific business operation |
| Log correlation | `trace_id`, `span_id` | Links log records to traces and spans |

Use attribute names from the OpenTelemetry Semantic Conventions version adopted by the project; conventions may be updated between versions. Avoid inventing custom names for an attribute that already has a corresponding convention without a clear reason. When upgrading conventions, upgrade instrumentation and related dashboards/queries in a controlled manner.

## 8. Sampling and the Limits of Correlation

Sampling decides which traces are recorded or exported. With head sampling, the decision is typically made at the start of a trace and can be passed via trace flags for downstream services to honor. Inconsistent configuration can cause some services to record traces while others drop them. Tail sampling can decide after the Collector receives spans, but requires pipeline configuration and ensuring spans of the same trace reach the decision point within the appropriate timeframe.

A log with `trace_id` can still exist when the corresponding trace is not stored due to sampling or a failing trace pipeline. Likewise, a metric exemplar may reference a trace the backend no longer retains. Thus, correlation is an investigative aid, not a guarantee that every log or measurement always has a complete trace.

Situations that break correlation and must be checked:

- HTTP clients or messaging producers fail to inject context, or consumers fail to extract metadata.
- Tasks switch threads or run in the background without proper context propagation.
- Logging pipelines omit `trace_id` and `span_id`, or MDC is cleared too early.
- Metrics pipelines drop exemplars or the backend does not support displaying exemplars.
- Collector processors, exporters, or filters strip required attributes.
- Sampling causes traces to be dropped even though logs and metrics are still exported.
- Context arrives from an untrusted boundary and carries uncontrolled baggage.

## 9. Role of the OpenTelemetry Collector

The Collector receives telemetry from applications, processes it through pipelines, and exports it to one or more backends. It can batch, filter, enrich or normalize certain attributes, convert formats, and route data. The Collector helps manage telemetry export paths centrally, but cannot automatically reconstruct trace relationships lost before data reached the Collector.

To preserve correlation, ensure pipelines receive and export all `trace_id`, `span_id`, Resource attributes, and exemplars required by backends. When adding processors or filters, check whether they inadvertently strip correlation fields. Traces, logs, and metrics may flow through separate pipelines or exporters; backend configuration must share Resource conventions and correlation fields for cross-signal pivoting to work.

## 10. How to Verify a System Correlates Properly

You can test using a test request traversing at least two services:

1. Send an identifiable request, then confirm the first service creates a server span.
2. Check that the downstream call carries `traceparent` and the receiving service creates a child span with the same `trace_id`.
3. Find a log written inside the span and confirm `trace_id` and `span_id` match the corresponding trace/span.
4. Check aggregated metrics for expected Resource and attributes; if the pipeline supports exemplars, verify the exemplar opens the trace.
5. Repeat with errors, retries, and asynchronous tasks to spot boundaries prone to losing context.
6. Verify dashboards or queries can filter by `service.name`, `trace_id`, and consistent semantic attributes.

When investigating an incident, start from the signal that surfaced the issue. From metrics, identify the affected time window, service, and route; if an exemplar is available, open a representative trace. From the trace, locate the span with high duration or error status. Then filter logs by `trace_id` and `span_id` to inspect event details at the exact processing step. If starting from logs, use correlation fields to open the trace and inspect all related calls.

Shared context works when applications propagate context throughout the request, preserve context across asynchronous boundaries, write correlation fields into logs, and maintain exemplars alongside Resource attributes in metrics pipelines. Combined with consistent semantic conventions, OpenTelemetry lets you observe the same activity from multiple angles while preserving the distinct strengths of traces, metrics, and logs.
