# TracerProvider, Tracer, and SpanBuilder

The OpenTelemetry Tracing API provides objects for an application to describe an ongoing operation. `TracerProvider` manages tracer creation; `Tracer` is the entry point for creating spans within an instrumentation scope; `SpanBuilder` configures relationships and initial metadata before creating a span. After a span is ended, the SDK processes it through the sampler and span processors so it can be exported to the Collector.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the tracing API helps Java/Spring Boot applications add business context to traces created by library instrumentation. This lesson focuses on the responsibilities of these three components, how to create spans with the correct parent-child relationship, choose the span kind, add attributes/events/links, and manage the span lifecycle.

## 1. From TracerProvider to Span

The span creation flow can be visualized in the following steps:

1. The application obtains a configured `OpenTelemetry` instance.
2. `TracerProvider` provides a `Tracer` bound to an instrumentation scope.
3. `Tracer` creates a `SpanBuilder` for a specific operation.
4. `SpanBuilder` receives configuration such as parent, span kind, attributes, and links.
5. `startSpan()` creates the span; application code can place the span into context using `makeCurrent()`.
6. When the operation completes, `end()` is called so the span is passed to the SDK processing pipeline.

```mermaid
flowchart TD
    A[OpenTelemetry] --> B[TracerProvider]
    B --> C[Tracer: instrumentation scope]
    C --> D[SpanBuilder]
    D --> E[Parent / kind / attributes / links]
    E --> F[startSpan]
    F --> G[Span]
    G --> H[makeCurrent and execute operation]
    H --> I[end]
    I --> J[SpanProcessor]
    J --> K[Exporter]
    K --> L[OpenTelemetry Collector]
```

`TracerProvider`, `Tracer`, and `SpanBuilder` belong to the telemetry creation API. They do not decide the Collector address or how network transmission happens. Recording and exporting depend on the SDK provider, sampler, span processor, and exporter configured in the process.

## 2. TracerProvider: the tracer management point

`TracerProvider` provides tracers to libraries or code sections that want to instrument. In the Java SDK, `SdkTracerProvider` is the implementation of the provider API; it manages the Resource, sampler, span processors, span limits, and the span processing pipeline.

Typically, an application does not need to create a provider per class. A single SDK instance shared across the process can provide tracers for multiple instrumentation scopes. When using the Spring Boot starter or Java agent, that mechanism usually already creates the provider. Application code should obtain tracers from the managed `OpenTelemetry` instance and avoid creating a second provider.

### 2.1. Instrumentation scope

Each tracer is bound to an instrumentation scope, which typically represents the library or module producing telemetry. The scope helps the backend know which component created the span. When obtaining a tracer, use a stable name and optionally include the instrumentation version:

```java
Tracer tracer = openTelemetry.getTracer(
    "com.example.checkout",
    "2.8.0"
);
```

The scope name is not `service.name`. `service.name` belongs to the Resource and identifies the service emitting telemetry; the instrumentation scope identifies the library or module creating the span. If multiple modules within the same service instrument code, they can use separate scope names while sharing the same Resource.

### 2.2. Getting a tracer from TracerProvider

A tracer can be obtained via the `OpenTelemetry` facade or directly from `TracerProvider`:

```java
TracerProvider tracerProvider = openTelemetry.getTracerProvider();
Tracer tracer = tracerProvider.get("com.example.checkout", "2.8.0");
```

In a typical application, `openTelemetry.getTracer(...)` is concise and readable. Accessing the provider directly is useful when you need to clarify the boundary between the overall API and the tracing API. Both approaches need to use the same configured SDK instance.

## 3. Tracer: creating a SpanBuilder

`Tracer` is the factory for spans belonging to the same instrumentation scope. The commonly used method is `spanBuilder(String spanName)`. The span name should describe the operation, be stable, and group cleanly in the backend.

Examples of good span names:

- `checkout.validate`
- `inventory.reserve`
- `payment.authorize`
- `cache.lookup`

Avoid putting per-request varying values into the span name, such as `payment.authorize.order-93842`. Use attributes to store metadata needed for investigation while following data protection policies and cardinality limits.

A single tracer can create many spans throughout the application lifecycle. Do not create a new tracer for every request; obtain the tracer once in a constructor or bean and reuse it.

## 4. SpanBuilder: configuring a span before creation

`SpanBuilder` lets you describe the span's relationships and initial information. Common configurations include:

| Configuration | Meaning | When to use |
|---|---|---|
| `setParent(Context)` | Specifies the parent context | When the context needs to be passed explicitly |
| `setNoParent()` | Creates a root span, not inheriting the current parent | Intentionally starting an independent trace |
| `setSpanKind(...)` | Classifies the role of the span | Server, client, producer, consumer, or internal |
| `setAttribute(...)` | Attaches an initial attribute | Stable metadata meaningful to the operation |
| `addLink(...)` | Links the span with another span context | Fan-in, batch, or non-parent-child relationships |
| `setStartTimestamp(...)` | Sets a known start time | When instrumentation creates a span after the actual operation has already started |
| `startSpan()` | Creates the span with the configuration | Once initial configuration is complete |

SpanBuilder only configures and creates the span. It does not execute business work itself, nor does it automatically make the span the current span.

### 4.1. Parent and context

By default, SpanBuilder uses the current context as the parent. Therefore, if a span is placed into the context using `makeCurrent()`, a new span created within that scope usually becomes a child span.

```java
Span parent = tracer.spanBuilder("checkout.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("checkout.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        validateOrder(order);
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
```

If you need to specify the parent explicitly, you can pass the context:

```java
Context parentContext = Context.current();
Span child = tracer.spanBuilder("inventory.reserve")
    .setParent(parentContext)
    .startSpan();
```

`setNoParent()` is used when you genuinely want to create an independent root span, for example a background task unrelated to the current context. Do not use `setNoParent()` just to patch a broken trace; first check context propagation across HTTP, executors, Reactor, or message headers.

### 4.2. Span kind

Span kind describes the role of the operation in communication:

| Span kind | Role | Example |
|---|---|---|
| `INTERNAL` | Internal operation | Validating an order or calculating fees |
| `SERVER` | Receiving an external request | HTTP server handling `POST /orders` |
| `CLIENT` | Calling an external service or resource | HTTP client calling `inventory-api` |
| `PRODUCER` | Sending a message | Kafka producer publishing an event |
| `CONSUMER` | Receiving and processing a message | Consumer processing an event from a broker |

The default span kind is `INTERNAL`. For HTTP, database, or messaging instrumentation, use the kind appropriate to semantic conventions and the operation type. Do not set every span to `INTERNAL` if the span actually represents a client/server or producer/consumer boundary.

```java
Span clientSpan = tracer.spanBuilder("inventory.reserve")
    .setSpanKind(SpanKind.CLIENT)
    .startSpan();
```

If a library already creates a client span for an HTTP call, do not create an additional duplicate client span around the same operation. Manual code should add business spans at a higher layer when needed.

### 4.3. Attributes

Attributes are key-value pairs describing the span. Prefer semantic conventions for standard attributes, such as HTTP method, database system, or messaging destination. Custom attributes should have a clear namespace and appropriate data types.

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", "card")
    .setAttribute("payment.provider", "gateway-a")
    .startSpan();
```

Do not put tokens, passwords, payment card data, or sensitive payloads into spans. Do not attach values with nearly unbounded cardinality to every span if they are unnecessary for investigation. Queryable IDs should be evaluated against your system's specific policies.

### 4.4. Links

Parent-child represents a tree relationship between spans. In some scenarios, an operation relates to multiple different spans without having a single appropriate parent. In such cases, span links can be used.

For example, a consumer groups multiple messages from different traces into a batch. The consumer span can be a new span linked to each message's context:

```java
SpanContext messageContext = extractedContext.getSpanContext();

Span batchSpan = tracer.spanBuilder("orders.process-batch")
    .setSpanKind(SpanKind.CONSUMER)
    .addLink(messageContext)
    .startSpan();
```

A link expresses a relationship without turning the linked span into a parent. Use links when the workload model is fan-in/fan-out or batching and parent-child does not accurately describe the relationship.

### 4.5. Start timestamp

Normally, `startSpan()` takes the start time at the moment the span is created. If instrumentation can only create a span after the operation has started and has an accurate timestamp, `setStartTimestamp(...)` can be used to reflect the actual start time. Only use timestamps from a reliable source and in the time unit required by the API.

Do not manually set timestamps to adjust trace ordering based on guesswork. Clock skew across processes can cause spans to display out of expected order; time synchronization must be handled at the infrastructure level.

## 5. Creating and managing the Span lifecycle

`startSpan()` creates a span but does not automatically make it the current span. To let inner instrumentation see the current span, call `makeCurrent()` and close the `Scope` when finished.

A practical example:

```java
@Service
class InventoryService {
    private final Tracer tracer;

    InventoryService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer("com.example.inventory", "1.0.0");
    }

    Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .setAttribute("inventory.quantity", quantity)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Reservation reservation = doReserve(sku, quantity);
            span.setAttribute("inventory.result", "reserved");
            span.addEvent("inventory.reservation.completed");
            return reservation;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private Reservation doReserve(String sku, int quantity) {
        // Perform inventory check and record reservation.
        return new Reservation(sku, quantity);
    }
}
```

The example assumes types `Reservation`, `OpenTelemetry`, `Tracer`, `Span`, `SpanKind`, `Scope`, and `StatusCode` are imported from the corresponding OpenTelemetry/Spring packages. The constructor receives the shared OpenTelemetry instance provided by the starter or Spring configuration.

Lifecycle rules to remember:

- Call `end()` exactly once for every created span, even if the operation throws an exception.
- Close `Scope` before leaving the work scope to restore the previous context.
- Do not hold the current context across a wait or another thread without a propagation mechanism.
- Do not create a span just to wrap a code block that has no diagnostic value.
- An ended span should not continue to have attributes or events updated.

### 5.1. Events and status

An event records a milestone that occurred during a span's lifecycle, such as a retry, cache miss, or confirmation step. Events have a timestamp and can include attributes.

```java
span.addEvent("payment.retry", Attributes.of(
    AttributeKey.longKey("retry.count"), 1L
));
```

A span has status `UNSET`, `OK`, or `ERROR`. If the operation fails, record the exception and set `ERROR` with a short description. You do not need to set `OK` on every successful span unless specifically required; `UNSET` is usually sufficient when no error is recorded.

## 6. Sampling and recording

The sampler is configured on `SdkTracerProvider`, not decided individually by each Tracer. When SpanBuilder calls `startSpan()`, the SDK applies the sampler based on parent context, trace ID, span kind, or other information the sampler is allowed to inspect.

The sampling result affects whether the span is recorded and exported. Therefore, application code should not assume every created span will appear in the backend. You can check `span.isRecording()` before computing an expensive attribute, but you must never skip business logic just because the span is not recording.

```java
Span span = tracer.spanBuilder("report.generate").startSpan();
try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("report.format", determineFormat(report));
    }
    generateReport(report);
} finally {
    span.end();
}
```

Parent-based sampling helps child services follow the decision propagated in the trace context. If using tail sampling in the Collector to retain traces with errors or high latency, the SDK must send enough spans to evaluate; spans already dropped by a head sampler cannot be recovered by the Collector.

## 7. Context propagation and relationships between spans

The current context enables instrumentation to create child spans without manually passing the parent through every function. When a request traverses HTTP, the propagator typically injects context into the W3C `traceparent` header; the receiving service extracts the context and creates a server span linked to the current trace.

With `@Async`, executors, `CompletableFuture`, Reactor, or messaging, make sure context is propagated across execution boundaries. Thread-local context does not automatically follow every thread pool or message. For batch consumers, use span links when there are multiple source contexts.

Do not use `setNoParent()` to mask propagation bugs. Identify where context is lost, check client/server instrumentation, and verify how metadata is propagated before deciding to start an independent trace.

## 8. Semantic conventions and span quality

Semantic Conventions standardize span names and attributes for systems such as HTTP, databases, RPC, and messaging. Using the appropriate conventions helps backends and dashboards understand data consistently across multiple services.

When creating spans manually:

1. Choose a name that describes the operation and keeps cardinality low.
2. Choose the span kind matching the role.
3. Use semantic conventions for standardized attributes.
4. Add custom namespaced attributes if business information is needed.
5. Set parent or links matching the execution model.
6. Record events for significant milestones; do not turn spans into a copy of logs.
7. Record exceptions and status when the operation fails.
8. End the span and restore context following proper lifecycle rules.

Do not wrap the same HTTP/database call in two manual spans if library instrumentation already creates the corresponding span. A readable trace needs spans that represent true operational boundaries without repeating the same work.

## 9. Common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Child span becomes a root span | No current context or context was not propagated | Check `makeCurrent()`, Scope, and propagation |
| Span missing in backend | Sampler dropped span, exporter failed, or span not ended (`end()`) | Check sampler, processor, exporter, and lifecycle |
| Duplicate spans | Agent/starter and manual code instrument the same operation | Identify which integration created which span |
| Incorrect span kind | Using default `INTERNAL` for client/server/message boundary | Choose `SpanKind` according to operation role |
| Trace has too many tiny spans | Creating spans for every function or overlapping instrumentation | Keep only boundaries with diagnostic value |
| Span lacks error status | Exception caught but not recorded | Record exception and `StatusCode.ERROR` when appropriate |
| Context leaks into other work | Scope not closed | Use try-with-resources to manage Scope |
| Metrics/logs have context but traces do not | Tracer from different provider or context out of sync | Verify same SDK instance and propagators |

## 10. Implementation workflow in Spring Boot

When adding tracing API instrumentation to a service:

1. Determine whether the SDK is managed by the starter, Java agent, or manual configuration.
2. Inject the shared `OpenTelemetry` instance into the service that needs to create spans.
3. Obtain a tracer with a stable instrumentation scope name and optionally a version.
4. Choose span name, kind, and parent/context appropriate to the operation.
5. Use attributes, events, and links to describe necessary context.
6. Ensure Scope is closed and the span is ended across all execution paths.
7. Check sampling, semantic conventions, and ensure no duplicate spans with automatic instrumentation.
8. Send a test request and verify the trace has the expected parent-child relationships, status, and attributes in the backend.

## 11. Key takeaways

- `TracerProvider` provides tracers and in the SDK manages the span processing pipeline.
- `Tracer` represents an instrumentation scope; it is not the service name.
- `SpanBuilder` configures parent, kind, attributes, links, and start timestamp before `startSpan()`.
- `startSpan()` does not automatically make a span current; use `makeCurrent()` and close `Scope`.
- Span kind describes internal, server, client, producer, or consumer roles.
- Parent-child represents a tree relationship; links represent supplemental relationships such as batch/fan-in.
- The sampler resides in the provider; a span may be non-recording and still must complete its lifecycle properly.
- Use semantic conventions, stable span names, and controlled attributes to keep traces readable.
