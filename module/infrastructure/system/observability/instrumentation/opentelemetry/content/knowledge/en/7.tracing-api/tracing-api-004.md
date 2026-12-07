# Activating Spans with makeCurrent and Closing Scope

OpenTelemetry Java uses **Context** to hold the current execution context, including the active span. When creating a span, call `span.makeCurrent()` to activate that span in the current execution flow. The call returns a `Scope` object; when closing Scope, OpenTelemetry restores the previous Context.

In Java/Spring Boot, the common pattern is placing `makeCurrent()` in a `try-with-resources` block. This structure ensures Scope is closed whether business logic returns normally or throws an exception. Remember that **closing Scope and ending a Span are two separate operations**: Scope manages the current Context, while `span.end()` finishes the span lifecycle and allows the SDK to process the completed span data.

## 1. Current Context and active span

A trace can contain multiple spans. When handling an HTTP request, server instrumentation typically creates a span representing the request and activates that span in the current Context. Operations performed inside the request can create child spans.

The current Context is the context that running code can retrieve via `Context.current()`. For tracing, `Span.current()` returns the span bound to the current Context. If there is no valid span, the API returns a non-recording (invalid/no-op) span rather than requiring application code to check for null.

Example relationship:

```mermaid
flowchart TD
    A[HTTP server span] --> B[Order processing span]
    B --> C[Inventory lookup span]
    B --> D[Payment client span]
```

When a parent span is activated, new spans created within the current Context usually inherit that parent relationship. Therefore, `makeCurrent()` not only lets code retrieve the current span, it also determines the default parent context for subsequently created spans.

## 2. Role of makeCurrent()

`Span.makeCurrent()` does two things:

1. Creates a Scope binding the span to the current Context of the running thread.
2. Returns the Scope so application code can restore the previous Context when the processing region finishes.

Minimal example:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    Span current = Span.current();
    // current is the order.validate span inside this block.
    validateOrder();
} finally {
    span.end();
}
```

Inside the `try` block, `Span.current()` returns the newly activated span. Upon leaving the block, `Scope.close()` is called automatically and the previous Context is restored. Afterward, the `finally` block calls `span.end()` to finish the span.

Do not think of `makeCurrent()` as the operation that starts a span. The span was already created by `startSpan()`; `makeCurrent()` only activates that span as the current span. Similarly, `Scope.close()` does not end the span. If you forget to call `span.end()`, the span may not be exported as expected even though Context was restored.

## 3. Lifecycle of Span and Scope

Span and Scope have related yet independent lifecycles:

| Operation | Purpose | Result |
| --- | --- | --- |
| `startSpan()` | Create a new span | Span begins, has SpanContext |
| `makeCurrent()` | Activate the span in current Context | Returns Scope |
| `Scope.close()` | Restore previous Context | Span is no longer the current span in that scope |
| `span.end()` | End the span | Span is marked complete for processor/exporter handling |

Standard processing flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant Span as Span
    participant Context as Current Context
    App->>Span: startSpan()
    App->>Context: span.makeCurrent()
    Note over Context: Span becomes current
    App->>App: Execute business logic
    App->>Context: Scope.close()
    Note over Context: Restore previous context
    App->>Span: span.end()
    Note over Span: Span completes
```

Usually, Scope is closed before the span ends. If a span is ended while still the current span, subsequent calls in the same scope may see an already-ended span until Scope closes. This makes context boundaries confusing and can lead to incorrect instrumentation.

## 4. Using try-with-resources to close Scope

Java provides `try-with-resources` to automatically call `close()` on resources implementing `AutoCloseable`. `Scope` is designed to be used this way.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("order.calculate-total").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateTotal();
} finally {
    span.end();
}
```

This structure has three advantages:

- Scope is always closed when the try block finishes.
- The previous Context is restored even if the business method throws an exception.
- Ending the span is placed in `finally`, so it does not depend on return or exception branches.

Avoid writing:

```java
Scope scope = span.makeCurrent();
doWork();
scope.close();
span.end();
```

If `doWork()` throws an exception, `scope.close()` and `span.end()` might not execute. With thread pools, an unclosed Scope can also cause the next task on the same thread to mistakenly pick up the previous request's Context.

## 5. Complete example in a Spring Boot service

Suppose a service needs to reserve stock in inventory. The agent may have already created the HTTP server span; the service creates an additional business span `inventory.reserve`. This span will be a child span of the current span if Context is propagated properly.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final Tracer tracer;
    private final InventoryRepository repository;

    public InventoryService(
            OpenTelemetry openTelemetry,
            InventoryRepository repository) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
        this.repository = repository;
    }

    public Reservation reserve(String sku, int quantity) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            span.setAttribute("inventory.quantity", quantity);

            Reservation result = repository.reserve(sku, quantity);
            span.setAttribute("inventory.reservation.result", "success");
            return result;
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Points to note:

- `Tracer` is obtained once from the configured OpenTelemetry instance and injected into the service.
- The span is created before the `try` block.
- `makeCurrent()` activates the span for the duration of business execution.
- Attributes describing the operation are attached to the span.
- If an error occurs, the exception is recorded and the status is set to `ERROR`.
- Scope closes before the `finally` block ends the span.

In real applications, use stable span names such as `inventory.reserve`. Do not include SKUs or order IDs in the span name because they cause high cardinality; appropriate values can be attached as attributes if they do not violate data policies.

## 6. Creating child spans when the parent span is current

When a span is active, calling `startSpan()` from the tracer usually uses the current Context as the default parent. There is no need to manually pass trace IDs or span IDs.

```java
Span parent = tracer.spanBuilder("order.process").startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.lookup").startSpan();

    try (Scope childScope = child.makeCurrent()) {
        inventoryRepository.findAvailableItems();
    } finally {
        child.end();
    }

    paymentClient.authorize();
} finally {
    parent.end();
}
```

In this example:

1. Span `order.process` is activated.
2. Span `inventory.lookup` is created in the parent's Context and thus becomes a child span.
3. The child's Scope closes and restores the parent's Context.
4. The call `paymentClient.authorize()` continues running in the parent's Context.
5. The parent Scope closes and the previous Context is restored.
6. The parent span ends.

Nested Scopes must be closed in reverse order of opening (LIFO). Nested `try-with-resources` blocks help maintain this order. Do not store a Scope in a field of a singleton Spring service or reuse a Scope for another request.

## 7. How is Context restored?

Each time `makeCurrent()` is called, OpenTelemetry saves the previous current Context and establishes the new Context. When Scope closes, the saved Context is restored.

Example:

```java
Span first = tracer.spanBuilder("first").startSpan();
Span second = tracer.spanBuilder("second").startSpan();

try (Scope firstScope = first.makeCurrent()) {
    // Span.current() is first.

    try (Scope secondScope = second.makeCurrent()) {
        // Span.current() is second.
    }

    // second's Scope has closed, Span.current() is first again.
} finally {
    first.end();
    second.end();
}
```

The example above demonstrates Context restoration, though span `second` was created before `first` was activated and therefore is not a child of `first`. If you want `second` to be a child span, create it after `first` is current.

This shows that span creation order and span activation order have different meanings. The default parent is determined from Context at `startSpan()` time, not from a Scope opened afterward.

## 8. Reading the current span with Span.current()

Business code or helpers can access the current span without receiving a Span parameter in every method signature:

```java
Span currentSpan = Span.current();

if (currentSpan.getSpanContext().isValid()) {
    currentSpan.setAttribute("order.validation", "passed");
}
```

This is convenient for helpers deep in the call stack, though it should be used intentionally:

- Do not assume a valid span is always present. A background task might run outside a request.
- Check `SpanContext.isValid()` when you need to know if a valid trace context exists.
- Do not use `Span.current()` as long-term storage for business state.
- Do not keep a current span in a field or static variable to reuse on a later request.

If a method needs to create a new span, use the injected Tracer and let the current Context determine the default parent.

## 9. Closing Scope on exceptions or early returns

`try-with-resources` closes Scope when:

- The processing block finishes normally.
- A `return` statement executes inside the block.
- An exception is thrown out of the block.
- A nested try block completes.

Example with an early return:

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (order == null) {
        span.setAttribute("order.validation", "missing");
        return ValidationResult.invalid();
    }

    return validate(order);
} finally {
    span.end();
}
```

Even with an early return, Java closes Scope before executing the `finally` block. Thus Context is restored and the span is ended.

When handling multiple exception types, you can record the exception on the span and rethrow it for upper layers to handle. Avoid swallowing exceptions just so the span has a success status. Telemetry status must reflect the actual business outcome.

## 10. Scope in asynchronous tasks

OpenTelemetry Context is bound to the current execution flow via the runtime's context storage. When code switches to another thread, Context is not guaranteed to propagate automatically in every case.

With custom executors or callbacks, you can capture Context while the span is current and wrap the task with `Context.wrap`:

```java
try (Scope scope = span.makeCurrent()) {
    Context taskContext = Context.current();

    executor.execute(taskContext.wrap(() -> {
        Span child = tracer.spanBuilder("inventory.async-check").startSpan();

        try (Scope childScope = child.makeCurrent()) {
            inventoryRepository.checkAvailability();
        } finally {
            child.end();
        }
    }));
}
```

`taskContext.wrap(...)` sets the captured Context while the Runnable executes and restores the worker thread's Context when the Runnable finishes. The child span's Scope continues managing the Context lifecycle inside the task.

This example demonstrates Context propagation, though you also need to manage the parent span's lifecycle. If the parent ends before the asynchronous task completes, the trace may show a child span finishing after its parent. Keep the parent span open until the work within its scope completes, or model the relationship with a Link if the work is independent and should not be a child span.

With CompletableFuture, reactive pipelines, or frameworks that already have instrumentation, prefer the context propagation mechanisms supported by the framework and OpenTelemetry integration. Do not manually wrap every callback if the agent/starter already does so, as that can cause unpredictable nested Context behavior.

## 11. Preventing Scope leaks across thread pools

Thread pools reuse worker threads across many tasks. If a task opens a Scope and does not close it, Context can linger on the thread after the task finishes. The next task may get attached to the wrong trace.

Guidelines:

- Always use try-with-resources for Scope.
- Do not store Scope in an instance field of a Spring singleton.
- Do not open a Scope on one thread and close it on another thread.
- Do not pass Scope across callbacks or messages.
- Pass captured Context using an appropriate wrapping mechanism.
- Verify Context is restored when a task completes or fails.

Scope represents a Context activation window in an execution flow, not an object representing a request or span that can be shared arbitrarily across threads.

## 12. Scope and Span are not the same

Two common mistakes are closing Scope but forgetting to end the span, or ending the span while forgetting to close Scope.

| Case | Consequence |
| --- | --- |
| Close Scope, do not call `span.end()` | Context is restored, but the span may not finish or be exported |
| Call `span.end()`, do not close Scope | Span finishes, but current Context may still reference that span |
| Do neither | Span never finishes and Context may leak |
| Close Scope then call `span.end()` | Context is restored and span ends with proper lifecycle |

Standard pattern:

```java
Span span = tracer.spanBuilder("operation").startSpan();

try (Scope scope = span.makeCurrent()) {
    performOperation();
} finally {
    span.end();
}
```

With exceptions:

```java
Span span = tracer.spanBuilder("operation").startSpan();

try (Scope scope = span.makeCurrent()) {
    performOperation();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

If a method signature does not allow rethrowing a checked exception, handle or translate the exception according to the application's contract. You should not alter business error semantics just to fit a tracing example.

## 13. Interaction with the Java agent and Spring Boot

When using the OpenTelemetry Java agent, HTTP server instrumentation may create a span and activate it before invoking the controller. Controller and service code runs in that Context. When business code manually creates a span and calls `makeCurrent()`, the new span usually becomes a child of the server span.

With the Spring Boot starter or a self-managed SDK, verify whether the integration establishes a current Context for requests. If there is no instrumentation at the HTTP boundary, a manual span may become a root span instead of a child span of the request.

Points to verify:

- Only one mechanism manages the SDK and the global OpenTelemetry instance.
- The agent/starter instruments the server framework in use.
- Custom spans are created within the right request Context.
- Scopes close before the request thread returns to the pool.
- Context propagates across executors, schedulers, and message listeners.
- No manual spans duplicate spans already created by the agent.

If the agent already creates a span for the HTTP client, there is no need to create an additional manual span wrapping the same call just to measure time. You can create a business span wrapping the overall process if it represents a distinct, meaningful operation.

## 14. Naming and adding attributes to the current span

Once a span is activated, attributes, events, and status can be added throughout the operation:

```java
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", "express");
    span.addEvent("inventory.reservation.started");

    Reservation reservation = reserveInventory();

    span.setAttribute("inventory.reservation.result", "success");
    span.addEvent("inventory.reservation.completed");
}
```

Name spans after stable operations, such as `inventory.reserve` or `payment.authorize`. Do not include request IDs, user IDs, or order IDs in span names. Needed values can be attached as attributes after evaluating cardinality and privacy.

Do not record full payloads, credentials, or personal data in spans. Attributes should follow semantic conventions where applicable; custom business attributes should use clear namespaces.

## 15. Common mistakes with makeCurrent and Scope

| Symptom | Cause | Fix |
| --- | --- | --- |
| Child span becomes root | Span created before parent is current, or Context lost | Activate parent before creating child |
| Subsequent request gets wrong span | Previous Scope was not closed | Use try-with-resources and check all branches |
| Span missing in backend | Forgot `span.end()` or exporter not working | End span in finally, check pipeline |
| Span ended yet current still points to it | Called end but forgot Scope.close | Close Scope before ending |
| Trace breaks at executor | Context not propagated to worker thread | Capture and wrap Context or use supported integration |
| Child span finishes after parent | Parent ended before async task | Manage lifecycle or use appropriate Span Link |
| Duplicate spans exist | Agent and custom instrumentation measure same operation | Define responsibility boundaries for each instrumentation |
| Scopes closed out of order | Nested Scopes not following LIFO | Use nested try-with-resources |

During investigation, you can log the Trace ID and Span ID of `Span.current()` in test environments. Avoid logging sensitive data or generating excessive logs in production just to inspect Context.

## 16. Implementation checklist

- [ ] Create spans using `tracer.spanBuilder(...).startSpan()`.
- [ ] Activate spans using `span.makeCurrent()` in the appropriate processing block.
- [ ] Use `try-with-resources` so Scope is always closed.
- [ ] Call `span.end()` in `finally`.
- [ ] Record exceptions and set error status when operations fail.
- [ ] Create child spans after the parent is current.
- [ ] Close nested Scopes in LIFO order.
- [ ] Do not store Scope or current span in shared fields.
- [ ] Capture and propagate Context across asynchronous boundaries.
- [ ] Manage the parent span lifetime relative to child tasks.
- [ ] Verify Context is restored when requests finish.
- [ ] Avoid spans that duplicate automatic instrumentation.
- [ ] Use stable span names and attributes without sensitive data.

`makeCurrent()` and `Scope` are the core pair of mechanisms for managing Context in OpenTelemetry Java. Activating a span at the right time lets child spans inherit the parent and logs correlate with the current trace; closing Scope properly restores Context for subsequent processing. By always closing Scope with try-with-resources and ending the span separately in `finally`, Spring Boot applications maintain clean trace boundaries even across exceptions, early returns, or asynchronous tasks.
