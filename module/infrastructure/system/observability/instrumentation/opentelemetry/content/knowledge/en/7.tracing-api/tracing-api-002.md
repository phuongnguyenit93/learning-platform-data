# Creating Root Spans and Child Spans from Current Context

An order creation request in a Java/Spring Boot application may pass through many steps: the API receives the request, the service validates the order, the inventory service reserves stock, the client calls the payment gateway, and the repository persists the data. To know where time is spent, the trace needs to represent those steps as spans with a parent-child relationship.

The OpenTelemetry Tracing API lets you create spans from a `Tracer`. When calling `startSpan()`, a new span defaults to taking its parent from `Context.current()`. If a span is active, the new span becomes its child span. After creating the span, call `makeCurrent()` to put that span into context for the scope of processing; subsequent spans created within that scope will continue the trace tree. When finished, you must close `Scope` to restore the previous context and call `span.end()` to end the span.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, understanding how to properly create root spans and child spans helps connect the request journey across services, preserve trace context in synchronous and asynchronous processing, and avoid accidentally splitting one business action into unrelated traces.

## 1. Trace, Span, and Context

A **Trace** is the entire journey of a related execution. A trace consists of one or more spans. A **Span** describes a unit of work with a start time, end time, name, kind, attributes, events, and status. A span can have a parent span or no parent if it is a root span.

Each span has its own `span_id`. Spans in the same trace share a `trace_id`. A child span stores its relationship to its parent via the parent span ID. This structure allows tracing UIs to render the execution tree and calculate the duration of each step.

`Context` is the object that carries execution information across calls. In tracing, context usually holds the current span and may hold baggage or other context values. `Context.current()` returns the context bound to the current execution thread. `Span.current()` retrieves the current span from that context.

```mermaid
flowchart TD
    R[Root span: HTTP POST /orders] --> A[Child: order.create]
    A --> B[Child: inventory.reserve]
    A --> C[Child: payment.authorize]
    A --> D[Child: order.persist]
```

In the example, all spans share the same trace ID. Each span has its own span ID and its parent span ID points to the parent span. The root span has no parent span ID.

## 2. Default parent comes from current Context

When calling `tracer.spanBuilder("...").startSpan()`, OpenTelemetry defaults to using `Context.current()` as the parent context. If the current context contains a valid span, the new span becomes a child span of that span. If there is no current span, the new span is a root span.

Example of a business service called while a server span is active:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public OrderService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public Order create(CreateOrderCommand command) {
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.order.channel", command.channel());
            return inventoryClient.reserveAndCreate(command);
        } finally {
            span.end();
        }
    }
}
```

If `OrderService.create()` is called while the HTTP request's server span is active, `order.create` automatically becomes a child span of the server span. When `inventoryClient` creates a client span while `order.create` is current, the client span in turn becomes a child of `order.create`.

The key point is that the parent is determined when calling `startSpan()`. `makeCurrent()` is called afterward to set the newly created span as the current context for nested operations. Calling only `makeCurrent()` and forgetting `span.end()` leaves the span unfinished; calling only `span.end()` without closing `Scope` can leak context into subsequent processing.

## 3. Intentionally creating a root span

A root span represents the starting point of a new trace. In a web application, the Java Agent or framework instrumentation usually creates the server span and extracts context from the incoming request. In that case, business code should create child spans following the current context.

Manual root spans are typically appropriate for independent work that does not originate from an already-traced request, such as:

- A scheduled reconciliation task.
- An independent batch process.
- An internal command triggered outside a request flow.
- A background job that needs its own trace for investigation.

To create a root span, use `setNoParent()`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class ReconciliationJob {
    private final Tracer tracer;

    public ReconciliationJob(Tracer tracer) {
        this.tracer = tracer;
    }

    public void run() {
        Span root = tracer.spanBuilder("inventory.reconciliation")
                .setNoParent()
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = root.makeCurrent()) {
            reconcileWarehouses();
        } catch (RuntimeException exception) {
            root.recordException(exception);
            root.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
            throw exception;
        } finally {
            root.end();
        }
    }

    private void reconcileWarehouses() {
        // Perform business work.
    }
}
```

`setNoParent()` actively ignores the current context to start a new trace. Do not use it out of habit in every service method: if a request already has a server span, creating a new root will break the relationship with the request trace and make cross-service investigation difficult.

A message consumer also should not default to creating a root span. If a message carries trace context from the producer, the consumer needs to extract that context and create a span with the appropriate parent or link. Only create an independent root when the business logic genuinely starts a new trace.

## 4. Explicitly specifying a parent context

Usually, the default parent from `Context.current()` is sufficient. When you need to create a span in a control flow where the context is no longer current, you can explicitly pass the parent using `setParent(Context)`.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context parentContext = Context.current();

Span child = tracer.spanBuilder("payment.authorize")
        .setParent(parentContext)
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

try (Scope scope = child.makeCurrent()) {
    paymentGateway.authorize();
} finally {
    child.end();
}
```

`setParent(parentContext)` instructs the new span to inherit its parent from the provided context, regardless of which context is current at creation time. That context may come from a request, an extracted message, or previously captured work.

Do not pass an empty context or a context without a valid span if the goal is to attach the span to an existing trace. If the intent is a root span, use `setNoParent()` to express that intent clearly.

## 5. Scope is the activation window of the current span

`Span.makeCurrent()` returns a `Scope`. While the scope is open, the corresponding span is the current span in the execution thread's context. When the scope is closed, the previous context is restored.

```java
Span child = tracer.spanBuilder("order.validate").startSpan();
try (Scope scope = child.makeCurrent()) {
    validateAddress();
    validateInventory();
} finally {
    child.end();
}
```

`Scope` and `Span` have two separate lifecycles:

- Closing `Scope` ends the window in which the span is current and restores the previous context.
- Calling `Span.end()` marks the span as finished and lets processors/exporters handle the span.

Usually you should use `try-with-resources` for Scope and `finally` for `span.end()`. This ensures context is restored and the span is ended even when an exception or early return occurs.

Do not keep a Scope open across long waits, across multiple threads, or after the request ends. For asynchronous work, capture the context and reactivate it in the executing thread instead of carrying the Scope across threads.

## 6. Distinguishing root, child, and SpanKind

Parent-child relationships describe the structure of the trace; `SpanKind` describes the role of the span in interactions. Common kinds:

| SpanKind | When to use | Example |
|---|---|---|
| `INTERNAL` | Internal work within a process | `order.create`, `inventory.reconcile` |
| `SERVER` | Receiving and handling an external request | HTTP server request |
| `CLIENT` | Calling an external service or system | HTTP client, database client |
| `PRODUCER` | Sending a message or work to another system | Sending a Kafka message |
| `CONSUMER` | Receiving and processing a message | Kafka consumer handler |

A root span can be `SERVER`, `CONSUMER`, or `INTERNAL` depending on the entry point. A child span can also be `CLIENT`, `INTERNAL`, or another appropriate kind. You should not equate "root" with `SERVER` or "child" with `INTERNAL`; these two concepts answer different questions.

If the Java Agent already creates the server span, business code usually only needs to add `INTERNAL` spans. If manual code makes an outbound call without automatic instrumentation, the span for that call usually fits `CLIENT` or `PRODUCER`.

## 7. Recording attributes, events, and error status

A span can carry attributes to describe the operation, events to record key milestones, and status to indicate the outcome. Prefer attributes following semantic conventions where applicable; custom business attributes should have a clear namespace.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("payment.authorize").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.payment.method", paymentMethod);
    span.addEvent("payment.request.sent");
    gateway.authorize();
    span.addEvent("payment.authorization.completed");
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`recordException()` records an exception event with error details following conventions. `setStatus(StatusCode.ERROR)` marks the span as failed. Do not record passwords, tokens, card details, sensitive request bodies, or personal data in attributes/events. Avoid high-cardinality values if the backend has to index or group data by that attribute.

If a span is not sampled or the SDK uses a no-op implementation, `isRecording()` may return false. For expensive extra work like building debug payloads or serializing large objects, check `span.isRecording()` before doing it. Do not use this condition to skip business logic.

## 8. Context propagation across asynchronous tasks

The current context is normally bound to the execution thread. When offloading work to an executor or thread pool, context is not guaranteed to propagate automatically across every asynchronous API. If you create a child span in another thread without capturing context, the span may become an unintended root.

You can capture the context before submitting the task and wrap the Runnable using `Context.wrap()`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.Context;

public void notifyCustomerAsync() {
    Context capturedContext = Context.current();

    executor.execute(capturedContext.wrap(() -> {
        Span child = tracer.spanBuilder("order.notify_customer")
                .startSpan();

        try (Scope scope = child.makeCurrent()) {
            notificationClient.sendConfirmation();
        } catch (RuntimeException exception) {
            child.recordException(exception);
            child.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            child.end();
        }
    }));
}
```

`capturedContext.wrap()` activates the captured context while the Runnable runs and restores the worker thread's context after the task finishes. When `order.notify_customer` is created, it inherits its parent from the restored context.

For `CompletableFuture`, reactive schedulers, or messaging frameworks, prefer instrumentation/context propagation integrations supported for that framework. Do not assume every callback propagates context automatically. Inspect real traces across a thread or scheduler boundary to confirm the parent span remains correct.

## 9. Span links when work has multiple sources

Parent-child fits when a span has one clear parent. Some jobs aggregate data from multiple source traces, such as a batch processing multiple messages or a job collecting results from several requests. Picking an arbitrary parent distorts the relationship meaning.

In that case, you can create an independent span and add **links** to the source spans. A link expresses a relationship to one or more span contexts without forcing them into a single parent-child tree.

```java
import io.opentelemetry.api.trace.Span;

Span batchSpan = tracer.spanBuilder("orders.batch_process")
        .setNoParent()
        .addLink(Span.fromContext(messageOneContext).getSpanContext())
        .addLink(Span.fromContext(messageTwoContext).getSpanContext())
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
```

The example illustrates a batch span linking to two source contexts. In real implementations, the number of links may be large; apply appropriate limits and policies. Links are useful for fan-in, batching, or asynchronous relationships that parent-child cannot express accurately.

## 10. Root spans from HTTP requests and messages

For HTTP requests, server-side instrumentation normally extracts W3C Trace Context from the `traceparent` header, creates the server span, and makes it current during processing. Service methods creating business spans will inherit this server span. When the service calls downstream, client instrumentation injects the current context into the headers of the outgoing request.

For message brokers, producer instrumentation can inject context into message headers. Consumer instrumentation extracts context and creates the consumer span according to the configured relationship. A consumer handling a batch or receiving multiple messages may need links instead of a single parent.

Therefore, before creating a manual root span, determine whether the request or message already has an extracted context. If it does, continue the existing trace with an appropriate child span or link. `setNoParent()` should only be used when intentionally starting an independent trace.

## 11. Common mistakes when creating spans

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `setNoParent()` in every service method | Trace splits into many small traces | Use default parent from `Context.current()` |
| Creating a span before setting the right parent context | Child span becomes an unintended root | Capture context or use explicit `setParent()` |
| Calling `makeCurrent()` but forgetting to close Scope | Context leaks to other work on the thread | Use try-with-resources |
| Closing Scope but forgetting `span.end()` | Span never finishes | End span in `finally` |
| Carrying Scope across threads | Context may nest or restore improperly | Capture `Context` and use `Context.wrap()` |
| Creating spans duplicating auto-instrumentation | Noisy trace tree, double-counted duration or metrics | Check Java Agent span boundaries vs. manual code |
| Picking an arbitrary parent for a multi-source batch | Trace relationships misrepresent data flow | Use span links to source contexts |
| Recording sensitive data on spans | Telemetry leaks sensitive information | Filter attributes/events and apply semantic conventions |

## 12. Procedure for verifying parent-child relationships

For the `POST /orders` endpoint, send a test request and inspect the trace in order:

1. The server span appears at the start of the trace and has `SpanKind.SERVER`.
2. The `order.create` span has the same trace ID and its parent span ID points to the server span.
3. The `inventory.reserve` span has `order.create` as its parent if the call is made within the business span's scope.
4. Spans have reasonable start/end times and no dangling spans are left unended due to a missing `end()`.
5. If work moves to an executor, the child span inside the task still has the same trace ID and correct parent relationship.
6. If a batch aggregates multiple sources, the trace shows links rather than an assumed parent.
7. When a request fails, the appropriate span records the exception and `ERROR` status.

If a child span appears as a root, check the context at the time `startSpan()` is called, premature Scope closure, thread boundaries, and propagation settings. If a trace splits between two services, also check server/client instrumentation and the `traceparent` header.

## 13. Pre-production checklist for tracing

- Root spans are created only at independent trace entry points or when server/consumer instrumentation is responsible for creating them.
- Child spans use the default parent from current context or `setParent()` when explicit context passing is required.
- `setNoParent()` is used only when intentionally starting a new trace.
- Span names are stable and describe the operation without dynamic IDs.
- SpanKind reflects the role of the operation, independent of the root/child relationship.
- Scope is closed and the span is ended on every execution path.
- Context is captured/restored when crossing executors, schedulers, or asynchronous callbacks.
- Links are used when work has multiple context sources instead of picking an unrepresentative parent.
- Exceptions, status, and events are recorded selectively; sensitive data is not exported.
- Real traces are verified across HTTP, messaging, and critical asynchronous boundaries.

When spans are created from the current context, each business step attaches to the request's trace accurately. Root spans mark independent starting points; child spans describe subsequent steps; links represent multi-source relationships. Combined with propagation and clear Scope lifecycles, the Tracing API helps Java/Spring Boot applications represent cross-service execution flows accurately and debuggably.
