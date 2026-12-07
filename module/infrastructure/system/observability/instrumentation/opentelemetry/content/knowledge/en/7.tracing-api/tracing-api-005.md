# Distinguishing Exiting Scope from Ending a Span

In OpenTelemetry Java, `Scope` and `Span` often appear side by side in the same `try` block, yet they manage two different lifecycles. `Scope.close()` restores the previous `Context` on the execution thread. `Span.end()` finishes the measured operation and completes the span lifecycle in the tracing SDK. Closing a Scope does not end the Span; ending a Span does not automatically close a Scope either.

Distinguishing these two operations helps traces maintain accurate parent-child relationships, prevents context from leaking to subsequent requests in thread pools, and ensures spans are ended even when business code throws an exception. In Java/Spring Boot applications, this rule applies to manual instrumentation as well as code propagating context around asynchronous tasks.

## 1. Span and Scope solve two different problems

A **Span** represents an operation with a start time and an end time. It has a name, SpanContext, parent/child relationships or links, attributes, events, and status. Code creates a span with `tracer.spanBuilder(...).startSpan()` and must call `span.end()` when the represented operation completes.

A **Scope** represents the period during which a `Context` is set as the current context on an execution thread. When calling `span.makeCurrent()`, OpenTelemetry creates a new context containing that span and returns a `Scope`. When calling `scope.close()`, the previously current context is restored.

| Operation | Effect | Does not do |
|---|---|---|
| `span.makeCurrent()` | Places the span into the current context and returns a Scope managing restoration | Does not end the span |
| `scope.close()` | Restores the context that was current before Scope was opened | Does not call `span.end()` and does not export the span |
| `span.end()` | Ends the span; the SDK can pass the finished span to SpanProcessor | Does not close Scope or restore context automatically |

`startSpan()` by itself does not make the span current. If you want spans created inside to automatically take this span as their parent, call `makeCurrent()` and hold the Scope for the proper processing region. If you only need to create an independent span or pass context explicitly, you do not have to make it current, but you still must manage `end()`.

## 2. Basic pattern: close Scope in try-with-resources, end Span in finally

The standard pattern in Java code is:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public Order createOrder(CreateOrderCommand command) {
        Span span = tracer.spanBuilder("orders.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", command.channel());
            return persistOrder(command);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private Order persistOrder(CreateOrderCommand command) {
        // Order persistence logic.
        return new Order();
    }
}
```

Sequence during normal execution:

1. `startSpan()` creates the span and records the start timestamp.
2. `makeCurrent()` puts the span into the current context and returns Scope.
3. Business code runs while the span is `Span.current()`.
4. Upon leaving the `try` block, try-with-resources calls `scope.close()` and restores the previous context.
5. The `finally` block calls `span.end()` to finish the span.

If business code throws a `RuntimeException`, Java still closes Scope before entering `catch`; then the exception is recorded on the span and status is set to `ERROR`. Finally, `finally` still ends the span. `span.end()` is therefore not missed when an error occurs.

`Scope` implements `AutoCloseable`, so try-with-resources is the recommended way to manage it. Never rely on garbage collection to close a Scope or end a Span.

## 3. Closing Scope does not mean ending the Span

A span can continue existing after its Scope has closed. For example, code can temporarily make a span current while preparing a request, close Scope to return context to the caller, and then end the span after another piece of work finishes. Scope only controls the current context; Span manages the duration of the operation.

Conversely, calling `span.end()` while Scope is still open does not automatically restore context. An ended span may remain referenced by the current context until Scope is closed. Consequently, subsequent code in the same Scope could still observe that span via `Span.current()`, even though the span has ended. This is usually a sign of improper lifecycle management: close Scope when leaving the context region and call `end()` when the measured operation truly finishes.

Two cases to keep in mind:

- **Scope closes first, Span ends later**: valid when the context region ends before the measured work finishes, such as a span spanning an asynchronous task.
- **Span ends first, Scope closes later**: possible at the API level, but risks keeping the current context pointing to an already-ended span. Avoid this and never use `end()` as a substitute for closing Scope.

## 4. Nested Scopes restore context in reverse order

When a child span is created while a parent span is current, the child span takes the current context as its parent. Each `makeCurrent()` call creates its own Scope. Closing the inner Scope restores the outer Scope's context; closing the outermost Scope restores the original context.

```java
Span parent = tracer.spanBuilder("orders.create").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        reserveInventory();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }

    // After childScope closes, parent is Span.current() again.
    continueOrderWorkflow();
} catch (RuntimeException exception) {
    parent.recordException(exception);
    parent.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    parent.end();
}
```

Scope closing order follows the nested structure: child first, parent second. Ending spans is also managed separately: the child span ends when the child operation completes; the parent span ends when the entire parent operation completes. Do not use a single shared Scope to represent multiple spans.

## 5. Why must Context be restored?

OpenTelemetry Java provides `Context.current()` to retrieve the current context and `Span.current()` to get the span from that context. In a server application, each request may run on a reused thread. If Scope is not closed, the previous request's context can stay current when the thread handles the next request.

Consequences may include:

- Spans from the new request are attached to the wrong parent from the old request.
- Log correlation picks up the wrong trace ID or span ID.
- Spans created in subsequent tasks appear in the wrong position in a trace.
- Context or baggage from one request accidentally appears in another request.

Closing Scope restores the context that existed before opening Scope, even when the block exits with an exception. This is an important reason to use try-with-resources rather than calling `makeCurrent()` and forgetting `close()`.

`Scope.close()` must be called in the same execution scope that opened it. Do not store Scope in shared variables, pass Scope to another thread, or close one request's Scope in another request's callback. With thread pools, open and close Scope inside the executed task itself.

## 6. Context propagation in asynchronous tasks

Scopes normally have a short lifetime around a synchronous block. When offloading work to an executor or callback, context needs to be propagated to the new task. Avoid keeping an open Scope across multiple threads or waiting on a future while Scope still occupies the request thread's context.

You can capture the context holding the span and wrap the task with `Context.wrap(...)`:

```java
Span span = tracer.spanBuilder("orders.enrich").startSpan();
Context taskContext = Context.current().with(span);

try {
    executor.execute(taskContext.wrap(() -> {
        // Context is activated while the task runs.
        // Span.current() here is the orders.enrich span.
        enrichOrder();
    }));
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    span.end();
    throw exception;
}

// End the span only after the asynchronous work and any sub-tasks
// belonging to this span finish; for example, call end in a completion callback.
```

`Context.wrap(Runnable)` activates the captured context while the Runnable executes and restores the executor thread's context when the Runnable finishes. You do not need to transfer an open Scope from the submitting thread to the receiving thread. In real code, attach `span.end()` to the completion point of the future/callback and also handle submission failure, task cancellation, or thrown exceptions so the span is never left dangling.

If using Spring `@Async`, `CompletableFuture`, Reactor, or another asynchronous framework, use the instrumentation and context-propagation integration compatible with your version. For Reactor, reactive pipeline context has its own rules; do not assume thread-local Scope is preserved across every operator or scheduler switch.

## 7. When should a Span end?

A span should end when the operation it describes has completed, including either a successful or failed result. Do not end a span just because a Scope block has closed, and do not extend a span just to keep context current when code no longer needs that context.

| Scenario | When to close Scope | When to call `Span.end()` |
|---|---|---|
| Synchronous processing in one method | When leaving the processing block | Immediately after the method succeeds or fails |
| Parent span containing synchronous child span | Close child Scope first, then parent Scope | End child span after child operation; end parent span after full workflow |
| Task submitted to an executor | Task's Scope closes when the task finishes | When all work belonging to the span has completed |
| `makeCurrent()` not called | No Scope created by this span | Still call `end()` when the operation ends |
| No-op or non-recording span | Scope may be no-op and still uses try-with-resources | Still call `end()` under the same lifecycle rules |

`Span.end()` completes the span in the SDK and may trigger `SpanProcessor.onEnd`. With `BatchSpanProcessor`, data is typically queued for batched export. Thus, `end()` does not mean the backend has already received the span, nor does it replace flushing/shutting down the SDK when the application stops.

## 8. Common mistakes

- **Calling only `scope.close()`**: context is restored, but the span has not ended; the span may not be sent to the processor and related resources may be held longer than necessary.
- **Calling only `span.end()`**: the span ends, but the current context has not been restored; subsequent code may still see the ended span as current.
- **Not closing Scope when an exception occurs**: context can leak to other work on the same thread. Use try-with-resources.
- **Closing Scope on another thread**: context restoration does not happen within the thread scope that opened Scope. Wrap tasks so each thread activates and restores its own context.
- **Ending parent span too early**: child spans or asynchronous tasks may still be running, making duration and trace relationships misrepresent the workflow.
- **Creating a span without making it current**: subsequently created spans will not automatically become children of this span unless context is passed explicitly.
- **Confusing `end()` with completed export**: a batch exporter may still hold data awaiting transmission; manage SDK lifecycle separately.
- **Manual instrumentation duplicating auto-instrumentation**: creates unnecessary nested spans or measures the same operation twice. Check spans created by the Java agent or Spring instrumentation before adding manual spans.

## 9. Testing Scope and Span lifecycle

You can test the two responsibilities independently:

1. **Test Scope**: make a span current, verify `Span.current()` returns that span inside the block; after Scope closes, verify the previous context is restored.
2. **Test Span**: using the test SDK or an in-memory exporter, create a span, close Scope, call `end()`, and verify the completed span is received by the exporter.
3. **Test exceptions**: have business code throw an exception and verify Scope still closes, the span is still ended, and the exception is recorded according to policy.
4. **Test nesting**: verify the child span is current inside the child Scope, the parent span becomes current again after child Scope closes, and the original context returns after parent Scope closes.
5. **Test async**: verify the executor task sees the propagated context, the executor thread's context is restored after the task, and the span only ends when work completes.

You do not need a Collector or production backend for lifecycle unit tests. An in-memory exporter is enough to verify spans are ended and passed through the processor; separate integration tests confirm data actually passes through the exporter and Collector.

## Usage checklist

- [ ] Call `startSpan()` to create a span and call `makeCurrent()` only when you need to set the span as current.
- [ ] Use try-with-resources to close Scope automatically.
- [ ] Understand that `Scope.close()` only restores the previous Context.
- [ ] Call `Span.end()` when the measured operation finishes, including on exceptions.
- [ ] Close child Scopes before parent Scopes; end each span at its own completion time.
- [ ] Do not hold or close Scope across different threads.
- [ ] Propagate Context across executors/callbacks using an appropriate propagation mechanism.
- [ ] Do not confuse `Span.end()` with the exporter having finished sending data.
- [ ] Check auto-instrumentation before creating duplicate manual spans.

Scope manages where the current context is active; Span manages the duration of the observed operation. Closing Scope at the right time keeps request context isolated and accurately restored. Ending Spans at the right time ensures the SDK receives complete spans with accurate durations and statuses. The two operations often sit next to each other in Java code, but they must be managed as two independent responsibilities.
