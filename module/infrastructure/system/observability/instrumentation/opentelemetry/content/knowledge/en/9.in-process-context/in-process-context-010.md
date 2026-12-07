# Context leakage across requests sharing threads

A Spring Boot application typically processes many requests on the same pool of threads. Request A may set its span as the current context, then finish and return the thread to the pool for Request B to use. If A's context scope is not closed properly, the thread can continue carrying the old span. When B creates a new span, OpenTelemetry may treat that span as a child of A even though the two requests are completely independent.

In OpenTelemetry Java, `Context.current()` is typically stored via a mechanism that binds context to the current thread. `Span.makeCurrent()` activates a span in that context and returns a `Scope`. Closing `Scope` restores the previous context. Because thread pools reuse threads, failing to close a Scope, closing out of order, or leaving MDC keys behind can cause context leakage between requests.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, understanding in-process context lifecycles is essential so traces, logs, and asynchronous tasks maintain accurate relationships without erroneously linking two independent requests.

## 1. Current Context and shared threads

`Context` is an object carrying data tied to an execution flow, which can include the active span and baggage. `Context.current()` returns the context currently activated on the current thread. `Span.current()` retrieves the span from that context.

When creating a span with `startSpan()`, OpenTelemetry uses the current context as the parent by default. Therefore, context must accurately reflect the request or task running at the time the span is created.

A thread pool can be reused sequentially as follows:

```mermaid
sequenceDiagram
    participant A as Request A
    participant T as Worker thread
    participant B as Request B
    A->>T: Activate span A
    T->>T: Process A
    A-->>T: Request A completes
    Note over T: Scope must be closed and prior context restored
    B->>T: Process request B
    T->>T: Span B must have B's proper parent or be root
```

If A's Scope is forgotten, the thread may still hold context A when B starts. Span B can then inherit A's trace ID. This is a severe bug because the trace shows a relationship between unrelated requests, and log correlation may also attach the wrong trace ID.

## 2. Why do thread pools make context bugs hard to detect?

When a new thread is created per task, some ThreadLocal bugs vanish once the thread exits. Thread pools keep threads alive long-term and reuse them across many requests. ThreadLocal values persist until modified or cleared.

Common causes include:

- Calling `span.makeCurrent()` without closing `Scope` when an exception or early return occurs.
- Closing Scopes out of nesting order or closing on a different thread.
- Dispatching a task to an executor without capturing the submitting thread's context.
- Capturing context when the worker runs instead of when the task is submitted.
- Storing `Span`, `Scope`, or request context in a static/singleton field and reusing it across requests.
- Placing trace ID and span ID into MDC without clearing those keys after the task completes.
- Creating an executor wrapper at application startup and accidentally capturing a shared root context for all requests.

Bugs often surface only when two requests run sequentially on the same worker, when one request throws an exception, or when a callback runs on another thread. Testing a single isolated request may therefore miss them.

## 3. Always close Scope on every execution path

The safe pattern is creating the span, activating it in a `try-with-resources` block, and ending the span in `finally`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Order createOrder(CreateOrderCommand command) {
    Span span = tracer.spanBuilder("order.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderRepository.save(Order.from(command));
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

When exiting the `try` block, Java automatically closes the Scope, even on exceptions or returns. Then `finally` ends the span. Both operations have distinct roles:

- `scope.close()` restores the context that existed before the span was activated.
- `span.end()` marks the span complete and allows the SDK to process the span data.

Do not substitute `span.end()` for closing the Scope. Ending a span does not automatically restore the current context. Also do not close the Scope prematurely before child calls needing to inherit the parent span execute.

## 4. Nested Scopes must be closed in reverse order

In a nested call flow, each `makeCurrent()` creates a new scope. When closing a scope on the same thread, the previous context is restored. Therefore, follow a stack structure: the Scope opened last must close first.

```java
Span parent = tracer.spanBuilder("order.submit").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    validateOrder();

    Span child = tracer.spanBuilder("order.validate").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        validateAddress();
    } finally {
        child.end();
    }

    reserveInventory();
} finally {
    parent.end();
}
```

When `childScope` closes, `parent`'s context is current again; when `parentScope` closes, the context prior to `parent` is restored. Avoid storing a Scope in a field or closing it from a callback running on another thread. Scope belongs to the thread where it was created and must be closed within the exact execution scope.

## 5. Propagating Context across an Executor

Context does not automatically cross every thread boundary. When submitting a task to an executor, capture context on the submitting thread and activate that context inside the worker.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void notifyCustomerAsync(Order order) {
    Context captured = Context.current();

    executor.execute(captured.wrap(() -> {
        Span span = tracer.spanBuilder("order.notify_customer")
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            notificationClient.sendConfirmation(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }));
}
```

`captured.wrap()` holds the context from submission time and activates it when the Runnable executes. The `order.notify_customer` span created in the worker inherits its parent from the request that submitted the task. When the Runnable finishes, the wrapper restores the worker thread's previous context.

The crucial point is capturing context before calling `executor.execute()`. If you call `Context.current()` inside the Runnable, you only read whatever context is currently on the worker; that might be an empty context or a leftover context from a prior task.

Do not pass a `Scope` object to an executor. Pass `Context`, then create and close Scope directly inside the executing thread.

## 6. CompletableFuture and asynchronous callbacks

`CompletableFuture` may run callbacks on the caller's thread or on another executor depending on the overload. With `thenApplyAsync`, `thenComposeAsync`, or `supplyAsync`, ensure context is captured and activated inside the callback.

Example using explicit `Context.makeCurrent()`:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

public CompletableFuture<NotificationResult> sendAsync(Order order) {
    Context captured = Context.current();

    return CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return notificationClient.send(order);
        }
    }, executor);
}
```

If a downstream callback also runs asynchronously on another executor, context must be propagated into that callback as well:

```java
Context captured = Context.current();

return loadOrderAsync(orderId)
        .thenApplyAsync(captured.wrapFunction(order -> enrich(order)), executor);
```

Some OpenTelemetry Java Agent instrumentations can automatically propagate context across common concurrency libraries. Verify which libraries and versions are instrumented; if propagation is already automatic, there is no need to wrap manually again. Double-wrapping is usually unnecessary and can make context flow harder to reason about.

## 7. Integrating with Spring `@Async` and TaskExecutor

Spring `@Async` dispatches methods to an executor. OpenTelemetry Context propagation capability depends on the executor, agent instrumentation, and Spring configuration in use.

If automatic propagation is not present, you can use a `TaskDecorator` to capture context at task submission time:

```java
import io.opentelemetry.context.Context;
import org.springframework.core.task.TaskDecorator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncConfiguration {
    @Bean
    public TaskDecorator otelContextTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
```

Attach the decorator to the `ThreadPoolTaskExecutor` used by the application for `@Async`. When a task is submitted, the decorator grabs the caller's context and wraps the Runnable to activate that context inside the worker.

This example only illustrates the decorator; an actual executor bean configuration also needs core/max pool sizes, queue capacity, thread name prefix, and shutdown policy tuned to application load. If the Java Agent or current integration already instruments the executor, verify before adding a manual decorator.

Do not capture one `Context` when creating the bean and reuse it for every task. Context must be captured per submission so each task receives the proper parent from the request that initiated it.

## 8. Reactive pipelines and thread switching

Spring WebFlux and Project Reactor can switch processing across multiple threads via `publishOn`, `subscribeOn`, or schedulers. Reactor has its own `Context` bound to the subscription; OpenTelemetry `Context` is a separate mechanism. Switching threads can cause `ThreadLocal` to stop reflecting the subscription's context if a bridge is missing.

For reactive stacks:

- Use instrumentation compatible with your Reactor/Spring WebFlux version to create server/client spans and propagate context.
- Enable or configure the supported context propagation integration for your runtime.
- If using Micrometer Context Propagation or a Reactor context bridge, verify how the bridge maps OpenTelemetry Context values into and out of Reactor Context.
- Do not assume `Context.current()` inside every operator always returns the subscription's span if the pipeline is not yet instrumented or bridged.
- Avoid creating root spans inside every operator; place spans at meaningful work boundaries and let context propagation preserve parent-child relationships.

Test a pipeline containing both `publishOn` and `subscribeOn`, then verify trace ID and parent span ID remain intact across steps. If the trace splits after switching schedulers, check Reactor instrumentation and context propagation configuration before adding manual ThreadLocals.

## 9. MDC can also leak across requests

Some logging integrations place `trace_id` and `span_id` into SLF4J MDC so logs can be queried by trace. MDC is typically ThreadLocal-based, so it carries similar risks when thread pools reuse threads.

If the Java Agent or logging appender already manages MDC automatically, let that integration handle setup and cleanup. If the application adds MDC keys manually, you must clean up the exact keys you own at task or request boundaries, even when exceptions occur.

Example of manual management at a task boundary:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.MDC;

public void logWithTraceContext(Runnable work) {
    SpanContext spanContext = Span.current().getSpanContext();
    try {
        if (spanContext.isValid()) {
            MDC.put("trace_id", spanContext.getTraceId());
            MDC.put("span_id", spanContext.getSpanId());
        } else {
            MDC.remove("trace_id");
            MDC.remove("span_id");
        }

        work.run();
    } finally {
        MDC.remove("trace_id");
        MDC.remove("span_id");
    }
}
```

This example assumes the method owns these two MDC keys for the duration of the task. If the application has nested MDC scopes, save and restore prior values per scope rules rather than deleting keys owned by another component. Do not clear the entire MDC if the application also uses other separately managed keys such as request ID or tenant.

MDC does not replace OpenTelemetry Context. Having `trace_id` in MDC does not mean `Span.current()` has been restored; both mechanisms must be managed and verified separately.

## 10. Anti-patterns that cause context leakage

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Not closing Scope | Next request can inherit old span | Use try-with-resources |
| Calling only `span.end()` | Current context is not restored | Close Scope and end span separately |
| Closing Scope on another thread | Worker context may be wrong or unrestored | Create/close Scope on the same thread |
| Capturing context inside Runnable | Reads worker context instead of caller | Capture before submitting task |
| Using one context captured at startup for all requests | Multiple tasks share the wrong parent | Capture per submission |
| Passing `Span` or `Scope` across a thread pool | Lifecycle and parent context hard to control | Pass `Context`, activate Scope on worker |
| Failing to clear MDC | Subsequent request logs may carry old trace ID | Clear application-managed keys in `finally` |
| Assuming Reactor Context and OTel Context are identical | Context lost when switching schedulers | Use compatible bridge/instrumentation and test |
| Wrapping manual propagation redundantly with agent | Complex config and hard to diagnose | Establish a single propagation mechanism per boundary |

## 11. Testing for leakage with a single-worker thread pool

A useful test is using an executor with a single worker to guarantee two tasks run on the same thread. The first task activates a span and finishes; the second task verifies the previous task's span is gone.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService singleWorker = Executors.newSingleThreadExecutor();

try {
    singleWorker.submit(() -> {
        Span span = tracer.spanBuilder("test.request_a").startSpan();
        try (Scope scope = span.makeCurrent()) {
            assertTrue(Span.current().getSpanContext().isValid());
        } finally {
            span.end();
        }
    }).get();

    singleWorker.submit(() -> {
        assertFalse(Span.current().getSpanContext().isValid());
    }).get();
} finally {
    singleWorker.shutdown();
}
```

This example assumes `tracer` is provided by a test fixture and no parent context is propagated into the worker before the second task. If automatic instrumentation creates a context per task, verify the corresponding conditions in your test.

You can extend this test by having task A throw an exception partway through. Task B must still see the worker's prior context, not span A. This is an effective check for bugs that appear only on exception paths.

## 12. Investigation workflow when traces are wrongly linked

When discovering two unrelated requests in the same trace, check in order:

1. Determine whether the first request and subsequent request ran on the same worker thread.
2. Verify every `makeCurrent()` call has a corresponding Scope closed in `try-with-resources`.
3. Check whether `finally` ends the span and whether exception paths skip cleanup.
4. Check whether Scopes are closed out of order or on another thread.
5. For executors, confirm context is captured on the caller before submit and activated in the worker.
6. For `CompletableFuture` or `@Async`, determine whether the agent/integration already propagates automatically.
7. For Reactor/WebFlux, inspect the bridge between Reactor Context and OpenTelemetry Context across schedulers.
8. Check whether MDC still contains `trace_id` or `span_id` from a previous task.
9. Reproduce with a single-worker thread pool and exception tests to confirm cleanup.

Do not simply strip trace IDs from logs to mask symptoms. Find the exact boundary where context or MDC was not restored, because that bug can corrupt span parent-child relationships rather than affecting logs alone.

## 13. Pre-deployment checklist

- Every `Span.makeCurrent()` has a Scope closed on the same thread.
- Scopes are closed in reverse nesting order.
- `span.end()` is always called on every execution path.
- Do not hold Scope or request Spans in fields shared across requests.
- Context is captured when submitting asynchronous tasks.
- Workers activate Context within task scope and restore context upon completion.
- `CompletableFuture`, Spring `@Async`, and executors use verified propagation.
- Reactive pipelines have an appropriate bridge and have been tested across scheduler switches.
- MDC trace keys are cleaned up within proper scope; keys belonging to other components are not cleared.
- Single-worker and exception-path tests detect no prior request context.

With `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, in-process context must be treated as scoped state with a clear lifecycle. Closing Scope restores context on the current thread; capturing Context passes the right parent across executors; reactive bridges carry context across schedulers; MDC cleanup prevents logs from carrying stale identifiers. When these boundaries are managed consistently, thread pools can be safely reused without mislinking traces of independent requests.
