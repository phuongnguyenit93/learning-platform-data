# Naming Spans, SpanKind, and Start Information

In OpenTelemetry, a span represents an operation with a start time, end time, and related context. A trace typically consists of multiple spans, such as an HTTP request entering Spring Boot, an order validation operation, a database query, and a call to Payment Service. How you name spans, choose `SpanKind`, and declare information at span creation time determines whether a trace is easy to read, queryable, and accurately reflects relationships between components.

In Java/Spring Boot applications, automatic instrumentation usually already creates spans for HTTP servers, HTTP clients, JDBC, and several frameworks. Manual spans should supplement business operations or libraries that are not yet instrumented. When creating a span, choose a stable name, the span kind matching its role, an appropriate parent context, and initial attributes useful for analysis.

## 1. A Span describes an operation in a trace

A span has the following main parts:

- Operation name, such as `order.validate` or `payment.authorize`.
- `SpanContext` consisting of trace ID, span ID, trace flags, and trace state.
- Parent-child relationship or links to other spans.
- `SpanKind` describing the role of the operation.
- Start and end timestamps.
- Attributes, events, and status describing the outcome and relevant data.

Trace ID links spans belonging to the same trace; span ID distinguishes individual operations. Parent-child expresses nested relationships in the processing flow. A span can have multiple links to reference other spans without creating a direct parent-child relationship.

For example, an order creation request can be represented as follows:

```mermaid
flowchart TD
    A[HTTP SERVER<br/>POST /orders] --> B[INTERNAL<br/>order.validate]
    B --> C[CLIENT<br/>inventory.reserve]
    B --> D[CLIENT<br/>payment.authorize]
    D --> E[SERVER<br/>Payment Service]
```

The diagram only illustrates a possible structure. The HTTP server span and client spans may be created by automatic instrumentation; the `order.validate` span may be created manually by business code. There is no need to create additional manual spans if existing instrumentation already represents the operation accurately.

## 2. Naming spans stably and meaningfully

A span name should describe the type of operation the span represents. Someone reading a trace should recognize what work the span is doing without having to open every attribute.

Good names are usually short, stable, and reflect the operation:

| Context | Suggested span name | Reason |
|---|---|---|
| Order validation | `order.validate` | Describes the business step |
| Calculating order total | `order.calculate_total` | Distinguishes the calculation operation |
| Calling payment gateway | `payment.authorize` | Describes the business call |
| Saving the order | `order.persist` | States the storage operation clearly |
| Processing a message | `order.process_message` | Indicates the consumer's work |

Span names should not contain per-request varying values, such as:

```text
order.validate.ORD-2026-000123
GET /customers/938271
payment.authorize.user-74291
```

Such names cause the number of distinct span names to grow with the number of orders, users, or actual URLs. When searching and aggregating, identical operations get fragmented into many small groups. Keep the name at the operation-type level, and put varying data into attributes if needed and permitted by data policies.

Example:

```java
Span span = tracer.spanBuilder("order.validate")
    .setAttribute("order.type", orderType)
    .setAttribute("order.channel", channel)
    .startSpan();
```

The span name remains `order.validate` for every order; `order.type` and `order.channel` provide analytical dimensions. Do not put order IDs, emails, tokens, or personal data into span names. If you need to correlate to a specific entity, consider controlled logs or an attribute with appropriate cardinality under security and storage policies.

### Span names for HTTP and RPC

For HTTP servers, span names should use the method and normalized route, e.g. `GET /orders/{orderId}` or the naming format under the applicable semantic conventions. Do not use a full URL with query string or actual path parameters as the span name. Route templates ensure requests to the same endpoint are grouped together.

For HTTP clients, span names should reflect the method and destination at a stable level per instrumentation conventions. For RPC, the name can be based on the RPC service and method. Let standard instrumentation create HTTP/RPC span names when available; if instrumenting manually, follow the right version of semantic conventions and avoid creating a second server span for the same request.

For databases, span names should reflect the operation type or statement operation, without containing full SQL statements with data literals. Database system, operation, and query attributes should be recorded per semantic conventions and system data-masking policies.

## 3. SpanKind describes the role of the span

`SpanKind` indicates what role a span plays in communication or processing. OpenTelemetry Java defines five kinds:

| SpanKind | Role | Example |
|---|---|---|
| `INTERNAL` | Internal operation within a process | Order validation, fee calculation, business logic |
| `SERVER` | Receiving and handling an external request | HTTP server receiving `POST /orders` |
| `CLIENT` | Sending a request to another service or system | HTTP client calling Payment Service, database query via instrumented client |
| `PRODUCER` | Creating or sending a message to a messaging system | Publishing `OrderCreated` event to Kafka |
| `CONSUMER` | Receiving or processing a message from a messaging system | Consumer handling `OrderCreated` |

`SpanKind` is chosen when creating the span and helps backends interpret communication direction. It is not a severity level, success status, or data type. Success/error outcomes are described using appropriate status, events, and attributes.

### INTERNAL

`INTERNAL` is the default kind when `SpanKind` is not specified on `SpanBuilder`. Use this kind for internal operations within a process that do not represent a boundary for receiving/sending requests or messages.

```java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Business steps such as data validation, price calculation, or rule evaluation can use `INTERNAL`. There is no need to create spans for every tiny method; only create a span when the operation is significant enough to help understand timing, errors, or processing structure.

### SERVER and CLIENT

`SERVER` represents the request-receiving side. For example, an HTTP request entering a Spring MVC controller has a server span. `CLIENT` represents the request-sending side, such as Order Service calling Payment Service.

In a call between two services, there is usually a client span on the calling side and a server span on the receiving side. Context is injected into the outgoing request; the server span on the receiving side uses that context as a remote parent. When HTTP instrumentation already creates these two spans, do not create an extra manual pair of spans for the same request because the trace will contain duplicate spans.

### PRODUCER and CONSUMER

`PRODUCER` describes sending a message, while `CONSUMER` describes receiving or processing a message. In asynchronous systems, the producer and consumer may operate at different times and in different processes.

When a message is published, the producer span can carry context injected into message headers. The consumer extracts context when receiving the message to establish the appropriate trace relationship. If a consumer processes a single message, a parent relationship can represent the continuation flow. If a batch consumer processes multiple messages from multiple traces, links are usually better than arbitrarily picking one message as the sole parent.

## 4. Creating spans with Tracer and SpanBuilder

In Java, obtain a `Tracer` from `OpenTelemetry` by instrumentation scope and create a span via `spanBuilder()`:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.orders", "1.0.0");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("order.channel", channel)
    .startSpan();
```

`com.example.orders` is the instrumentation scope name, usually the package or module name producing telemetry. The scope version is instrumentation metadata and differs from the Resource's `service.version`. The span name is `order.validate`, describing the specific operation.

`startSpan()` creates the span but does not automatically make it the current span in context. If inner operations need to create child spans or perform log correlation based on the current span, open a scope with `makeCurrent()` and close the scope after processing.

```java
Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("order.channel", channel)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
    calculateTotal(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Scope restores the previous context when closed. `span.end()` finishes the span; it should be called in `finally` so the span ends even if the operation throws an exception. Do not hold Scope across thread or asynchronous boundaries without an appropriate context propagation mechanism.

## 5. Choosing the parent context when starting a span

A new span is normally a child of the current span in `Context.current()`. This is the default behavior when no other parent is specified. Therefore, if a parent span has been made current with `makeCurrent()`, a new span created within that scope continues the current trace.

You can specify a parent explicitly with `setParent()`:

```java
Context parentContext = Context.current();

Span child = tracer.spanBuilder("order.persist")
    .setParent(parentContext)
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

If you want to create a new trace with no parent, use `setNoParent()`:

```java
Span root = tracer.spanBuilder("scheduled.reconcile")
    .setNoParent()
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();
```

Only use `setNoParent()` when the operation is genuinely independent of the current context, such as a scheduled job unrelated to an active request. Using it in a normal request flow splits the trace and loses the relationship to the originating request.

In asynchronous processing, context must be propagated to the callback or task before creating child spans. Merely injecting the same `Tracer` does not guarantee parent context propagates across a thread pool. Capture `Context.current()` where the task is submitted and wrap the task with that context, or use instrumentation compatible with the active asynchronous framework.

## 6. Declaring SpanKind, attributes, and links before starting

`SpanBuilder` lets you declare initial information before calling `startSpan()`:

- `setSpanKind()` selects the span role.
- `setAttribute()` or `setAllAttributes()` adds initial attributes.
- `setParent()` or `setNoParent()` chooses the parent relationship.
- `addLink()` adds a reference to another span.
- `setStartTimestamp()` specifies an explicit start time when needed.

Example of a consumer span linking to a message producer's context:

```java
Span consumerSpan = tracer.spanBuilder("order.process_message")
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(producerSpanContext)
    .setAttribute("messaging.system", "kafka")
    .setAttribute("messaging.operation.type", "process")
    .startSpan();
```

`producerSpanContext` is the `SpanContext` extracted from message metadata. This example illustrates a link; in real applications, messaging names and attributes should follow the applicable semantic conventions version. If a message has a single parent context and sequential processing, an appropriate parent can be used. If a batch contains multiple messages from multiple traces, adding links to the producer contexts preserves relationships with all source messages.

### Why do initial attributes matter for sampling?

The sampler decides whether to record a span at the moment the span is created. With head samplers, this decision happens during `startSpan()`. Information provided via `SpanBuilder` prior to start—such as name, kind, parent, links, and initial attributes—can be used by the sampler.

Attributes added after the span has already started cannot change the sampling decision already made. If a sampler needs to know the operation type or a business attribute to select a trace, provide that attribute on the builder before `startSpan()`. Only use safe values with appropriate cardinality for sampling decisions; do not use secret data.

## 7. Span start time

Normally, the SDK records the start timestamp when `startSpan()` is called. This is suitable for most synchronous operations in an application. You can specify an explicit start time using `setStartTimestamp(long, TimeUnit)` if the application creates the span later than when the operation actually began.

Example:

```java
long operationStartedAt = event.getOccurredAtEpochMillis();

Span span = tracer.spanBuilder("payment.settle")
    .setSpanKind(SpanKind.INTERNAL)
    .setStartTimestamp(operationStartedAt, TimeUnit.MILLISECONDS)
    .startSpan();
```

The passed timestamp must represent absolute epoch time in the specified unit. Do not use `System.nanoTime()` as an absolute timestamp: that clock is for measuring intervals and has no epoch reference. If you need to measure duration in application code, `System.nanoTime()` is suitable for elapsed time; span timestamps must follow OpenTelemetry time conventions.

Do not set timestamps manually without reliable time data. Clocks across machines can drift; for cross-service traces, infrastructure time synchronization helps backends order spans understandably. Using stale timestamps can also make spans appear outside the time window operators are querying.

## 8. Initial information to record

Attributes should answer specific operational questions without duplicating data already present in Resource or the span name. For example, for `order.validate`, attributes might include order type, sales channel, or validation mode.

| Category | Example | Notes |
|---|---|---|
| Operation type | `order.type`, `payment.method` | Choose meaningful and stable value sets |
| Communication | `http.request.method`, `http.route`, `rpc.method` | Prefer semantic conventions |
| Target component | `server.address`, `db.system.name`, `messaging.system` | Describes the called or used system |
| Outcome | `error.type`, status or result attribute per convention | Do not replace Span status when representing errors |

There is no need to add `service.name` to every span if Resource already provides it. Do not manually add trace ID or span ID as attributes since they are already in SpanContext and backends can query them directly. Do not record HTTP payloads, SQL statements containing real data, tokens, or personal information without proper filtering and protection policies.

Attributes should follow semantic conventions where applicable. When using custom business attributes, pick a consistent namespace and document their meaning clearly so dashboards, queries, and other services can share them.

## 9. Choosing SpanKind through practical examples

### HTTP request entering Spring Boot

A `POST /orders` request is recorded by HTTP server instrumentation with a `SERVER` span. The controller calls a business service, which can create an `INTERNAL` span such as `order.validate`. When the service calls Payment Service with an HTTP client, client instrumentation creates a `CLIENT` span.

```mermaid
sequenceDiagram
    participant User as Client
    participant API as Order API
    participant Service as Order Service
    participant Pay as Payment Service
    User->>API: POST /orders
    Note over API: SERVER span
    API->>Service: validate order
    Note over Service: INTERNAL span
    Service->>Pay: authorize payment
    Note over Service: CLIENT span
    Note over Pay: SERVER span
    Pay-->>Service: authorization result
    Service-->>API: order result
    API-->>User: response
```

If the Java Agent or Spring instrumentation already creates the HTTP server and client spans, only add missing business spans. Do not manually create a `SERVER` span in the controller just to mark the request if instrumentation already does so.

### Publishing and consuming messages

When Order Service publishes `OrderCreated`, the message-sending operation can be described with `PRODUCER`. A consumer in another service receives the message and creates a `CONSUMER` span for processing. Producer context is propagated in message headers so the consumer can continue the trace or create a link.

For a batch consumer processing multiple messages simultaneously, each message may belong to a different trace. A single consumer span cannot have multiple parents; use links to express the source relationships. This is why `SpanBuilder.addLink()` is useful in fan-in or batch-processing models.

### Scheduled jobs

An internal cron task like `inventory.reconcile` is typically `INTERNAL`. If the task makes an HTTP call to another service, the outbound call span is `CLIENT`. Do not use `CONSUMER` just because the task is triggered by a scheduler; `CONSUMER` is meant for receiving/processing messages in a messaging system.

## 10. When to create spans and avoiding overly granular spans

Create a span around an operation that may require timing, error, or dependency analysis. Typically useful boundaries include:

- A business step that can fail or has noticeable latency.
- A call to a service, database, cache, or messaging system.
- A background task with an independent lifecycle.
- An asynchronous processing segment that needs to be linked to the initiating request.

It is unnecessary to create a span for every getter, setter, or tiny internal method. Too many spans increase CPU, memory, bandwidth, and storage overhead; traces also become harder to read. Choose boundaries with diagnostic value and use attributes/events to record extra detail when appropriate.

If a library is already automatically instrumented, inspect the trace before adding manual spans. Duplicate spans around the same operation can mislead readers about timing and parent-child relationships.

## 11. Verifying spans are created properly

When adding manual instrumentation, you can verify step by step:

1. Identify the operation to observe and pick a stable span name.
2. Choose `SpanKind` according to role: internal, receiving request, sending request, sending message, or processing message.
3. Determine the current parent context; only use `setNoParent()` if the operation is genuinely independent.
4. Add attributes needed for sampling to the builder before calling `startSpan()`.
5. If there are multiple source relationships or batch processing, use links instead of creating an artificial parent.
6. Use `makeCurrent()` within the processing scope if child instrumentation needs to inherit context.
7. Record exceptions/status appropriately and always end the span in `finally` or an equivalent scope-management construct.
8. Inspect the trace in the backend: check whether name, kind, timing, parent, links, and attributes carry the intended meaning.

A good trace shows what operations are running, who calls whom, and where time is spent. If a trace is fragmented, check propagation and context before changing span names. If there are duplicate spans, check the Java Agent, framework instrumentation, and manual code. If spans are missing on some requests, check the sampler and span creation conditions.

## 12. Design principles

A span name should describe the operation type and stay stable across executions. `SpanKind` must accurately reflect the span's communication role. Parent context must represent actual execution relationships; links are used to associate related activities without forcing them into a parent-child hierarchy. Attributes needed for sampling should be set before `startSpan()`, while explicit timestamps should only be used when reliable absolute time points exist.

When combining Java/Spring Boot automatic instrumentation with purposeful business spans, traces clearly reveal HTTP boundaries, service calls, messaging, and internal processing steps. That enables development teams to trace request paths, pinpoint slow or failing operations, and correlate results with other OpenTelemetry signals.
