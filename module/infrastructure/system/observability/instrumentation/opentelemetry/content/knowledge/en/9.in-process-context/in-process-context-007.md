# Capturing Context before handing off work elsewhere

OpenTelemetry Context carries information associated with an ongoing activity, including the current span and baggage. In a Java/Spring Boot application, context is typically activated when handling an HTTP request or message. When work moves to another thread, executor, callback, or asynchronous task, context does not automatically follow every execution pattern. Without capturing context at the handoff point, a span created on the target thread can become a root span or attach to the wrong trace.

The right practice is to capture context while the source activity is still active, then wrap the task with that context before dispatching it. When the task runs, the wrapper activates the captured context and restores the previous context upon completion. This preserves accurate trace relationships within the same process without passing trace IDs manually through global variables or ThreadLocals.

## 1. What is in-process Context?

OpenTelemetry Context is an immutable object used to carry contextual data across operations. Common contents include:

- Current span, so subsequently created spans can inherit the parent context.
- Baggage, containing key-value pairs propagated along with context.
- Other context values placed there by instrumentation or integration libraries.

In Java, the primary APIs for accessing the current context are:

~~~java
Context context = Context.current();
Span currentSpan = Span.current();
~~~

`Context.current()` returns the context active on the current execution flow. `Span.current()` retrieves the span attached to that context. If no span is active, `Span.current()` returns an invalid span per the API.

Context is not synonymous with Span. Span describes an observed operation; Context is the contextual carrier that can hold a span alongside other data. A context can be captured, retained, and activated on another thread.

## 2. Context.current() and Scope

When a span is created, it does not automatically become the current span. For operations inside a scope to create child spans with the right parent, you must activate the span:

~~~java
Span span = tracer.spanBuilder("order.calculate").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateOrder();
    callPricingService();
} finally {
    span.end();
}
~~~

`makeCurrent()` creates a Scope and sets the context containing the span as current on the current flow. When the Scope is closed, the previous context is restored. Use try-with-resources so the Scope is always closed, even if an exception occurs.

Rules to keep in mind:

- Open Scope before invoking operations that need to inherit the context.
- Close Scope exactly once; for nested scopes, close in reverse order of opening.
- Do not retain a Scope to close it on another thread.
- End the span with `end()` after the activity represented by the span completes.
- Do not call `makeCurrent()` and forget to close the Scope; context can leak into subsequent work if the thread is reused.

OpenTelemetry Java's default context storage typically binds context to the current thread. Therefore, when code switches to another thread, an explicit propagation mechanism is required.

## 3. Why capture Context before handing off work?

Suppose a request is handled inside a SERVER span. During processing, the application dispatches a task to a thread pool to compute or load additional data.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant C as Current Context
    participant E as Executor
    participant W as Worker thread
    R->>C: Context.current() while span is active
    R->>E: Submit task wrapped with Context
    E->>W: Run task on another thread
    W->>C: Activate captured context
    W->>W: Create child span and perform work
    W->>C: Close Scope, restore prior context
~~~

If you submit a plain `Runnable`, the worker thread may lack the source request's context. In that case, `Span.current()` on the worker may be an invalid span. If code manages ThreadLocal manually and gets it wrong, the worker might even hold context from a previous task.

Capturing context before submitting guarantees the task receives the context from the moment it was created. Do not wait until the task starts and call `Context.current()` expecting the original request's context; by then the task is already on another thread.

## 4. Wrapping Runnable, Callable, and Executor

OpenTelemetry Context provides `wrap(...)` methods to wrap tasks. The wrapper activates the captured context while executing and restores the previous context once the task finishes.

### 4.1. Runnable

~~~java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    Span child = tracer.spanBuilder("order.load-details").startSpan();
    try (Scope scope = child.makeCurrent()) {
        loadOrderDetails();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }
}));
~~~

`capturedContext` is obtained on the request thread while the source context is still active. When the worker runs the task, the wrapper sets that context as current. Thus, the `order.load-details` span created inside the task can inherit its parent from the captured context.

### 4.2. Callable and Future

For `Callable`, the pattern is similar:

~~~java
Context capturedContext = Context.current();

Callable<OrderDetails> task = capturedContext.wrap(
        () -> orderService.loadOrderDetails(orderId)
);

Future<OrderDetails> future = executorService.submit(task);
~~~

When the callable runs, the captured context is activated for the duration of the call. Results returned through the Future do not carry context automatically; if you process the result in another callback, that callback also needs to be wrapped or run on a propagating executor.

### 4.3. Wrapping a shared Executor

If every task submitted through an executor should receive the submitter's context, you can use:

~~~java
Executor contextAwareExecutor = Context.taskWrapping(executor);
~~~

`Context.taskWrapping(executor)` creates an executor wrapper that captures the current context each time a task is submitted through the executor. This differs from creating a wrapper via `Context.current().wrap(executor)` at application startup: the latter binds the executor to the context at wrapper creation time, usually the root context rather than each request's context.

| Approach | When context is captured | Best suited when |
|---|---|---|
| `capturedContext.wrap(runnable)` | When creating the wrapper for the task | Each task must bind to a specific context |
| `capturedContext.wrap(callable)` | When creating the wrapper for the callable | Task returns a result |
| `Context.taskWrapping(executor)` | Each time a task is submitted through the wrapped executor | Sharing an executor across many requests |
| `capturedContext.wrap(executor)` | When creating the executor wrapper | The wrapper serves a single known context |

Do not create a new thread pool per request just to propagate context. Use an application-managed executor and wrap tasks or the executor at the right moment.

## 5. Spring @Async and TaskDecorator

Spring `@Async` dispatches calls to another executor. Without context propagation on the executor, the request's current span may not appear inside the asynchronous method.

Spring provides `TaskDecorator` to wrap a task before the executor runs it:

~~~java
@Bean
TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}
~~~

Attach the decorator to `ThreadPoolTaskExecutor`:

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

When Spring applies the decorator at task submission, `Context.current()` is read at the task-dispatch boundary. The wrapped task activates that context when running on the worker thread.

The asynchronous method can create its own business span:

~~~java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshOrderCache(String orderId) {
    Span span = tracer.spanBuilder("order.cache.refresh").startSpan();
    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh(orderId);
        return CompletableFuture.completedFuture(null);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
~~~

This example is only suitable when the work finishes before the method returns. If work genuinely continues after returning the Future, the span must enclose the actual asynchronous work or be ended in a callback when the Future completes.

If the Java Agent already instruments Spring `@Async` or the executor in use, verify before adding a manual TaskDecorator to avoid redundant propagation layers.

## 6. CompletableFuture and callbacks

`CompletableFuture` can run continuations on different threads, especially with `thenApplyAsync`, `thenComposeAsync`, or shared executors. Do not assume context passes through every callback automatically.

You can capture context and wrap the executor used for the task chain:

~~~java
Context capturedContext = Context.current();
Executor contextAwareExecutor = capturedContext.wrap(executor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.loadOrder(orderId),
        contextAwareExecutor
    );

return orderFuture.thenApplyAsync(
    order -> enrichOrder(order),
    contextAwareExecutor
);
~~~

The executor wrapper is created within the request's context scope. Tasks submitted through the wrapper run with the captured context. If a continuation needs a different context, capture the appropriate context at the corresponding submission boundary.

For directly registered callbacks:

~~~java
Context callbackContext = Context.current();

future.whenComplete(
    callbackContext.wrapBiConsumer((result, error) -> {
        if (error != null) {
            recordAsyncFailure(error);
        } else {
            processResult(result);
        }
    })
);
~~~

A callback signature may require a `BiConsumer` rather than a `Runnable`. OpenTelemetry Java API provides corresponding wrappers for functions, consumers, suppliers, and two-argument callbacks in supported versions. Choose the wrapper matching the callback signature and check the API version in use.

## 7. Scheduled tasks, retries, and background work

Scheduled tasks typically run repeatedly and may not originate from an active request. Do not capture the first request's context and reuse it across all subsequent runs.

For independent background tasks, each run can create its own root span:

~~~java
scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("inventory.reconcile")
        .setNoParent()
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        reconcileInventory();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}, 0, 5, TimeUnit.MINUTES);
~~~

If a task is scheduled by a specific request and needs to preserve a causal relationship with that request, capture context at schedule time. However, if the task runs after the request span has ended or lives independently for a long time, consider creating a new span with no parent and adding a link to the source span rather than extending a parent-child relationship that does not reflect actual lifecycles.

For retries, each attempt can be modeled as a child INTERNAL span or an event within a larger operation span. Each retry must preserve the original operation's context; avoid picking up context from another request due to thread pool reuse.

## 8. Parent span and asynchronous work lifecycle

Capturing context correctly does not by itself solve span lifecycles. A common design mistake is spawning a child task, ending the parent span as soon as the HTTP response is returned, and letting the child task run much longer than the parent span.

This can produce a trace where the child span starts or ends after the parent span. The parent relationship remains valid by ID, but trace timelines can become confusing if the parent span is interpreted as encompassing the entire operation.

Choose the model based on business semantics:

- **Work is part of the request:** keep the parent operation open until required work finishes, or use an appropriate async request lifecycle so the server span ends at the right time.
- **Work is decoupled into a background task:** create a new span for the task. If causal linkage to the originating request is needed, add a link to the captured SpanContext.
- **Work is queued for later processing:** use a producer/consumer model and propagation via message headers rather than keeping an HTTP span open while waiting in a queue.

Example of creating an independent background span linked to the source span:

~~~java
Context sourceContext = Context.current();
SpanContext sourceSpanContext =
    Span.fromContext(sourceContext).getSpanContext();

executor.execute(() -> {
    SpanBuilder builder = tracer.spanBuilder("order.background-reconcile")
        .setNoParent();

    if (sourceSpanContext.isValid()) {
        builder.addLink(sourceSpanContext);
    }

    Span backgroundSpan = builder.startSpan();
    try (Scope scope = backgroundSpan.makeCurrent()) {
        reconcileOrder();
    } catch (RuntimeException exception) {
        backgroundSpan.recordException(exception);
        backgroundSpan.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        backgroundSpan.end();
    }
});
~~~

Here the source context is used solely to extract SpanContext for a link. The task has its own trace/span lifecycle, independent of whether the parent request is still active.

## 9. Reactor and Spring WebFlux

Reactor uses a reactive execution model where a pipeline may move across multiple schedulers and threads. Reactor Context and OpenTelemetry Context are two distinct mechanisms. Do not assume ThreadLocal context automatically follows every operator or scheduler hop.

With Spring WebFlux/Reactor:

- Prefer the Java Agent or instrumentation compatible with the active Reactor version.
- Verify context propagation across `publishOn`, `subscribeOn`, callbacks, and asynchronous operators.
- If writing custom operators or bridges between Reactor Context and OpenTelemetry Context, use the documented integration mechanism for the deployed stack.
- Do not call `Context.current()` on an arbitrary thread and assume it represents the subscriber's context.
- Test traces end-to-end across the pipeline, including error and retry branches.

Some Spring/Reactor versions integrate context propagation through dedicated libraries or mechanisms. Support depends on versions and configuration. Do not enable multiple hooks or bridges simultaneously without verifying which mechanism owns context propagation.

## 10. Baggage and contextual data

Baggage is a set of key-value pairs attached to OpenTelemetry Context. Baggage can be read in tasks that receive the context and propagated further across service boundaries when a propagator is configured.

Example:

~~~java
Baggage baggage = Baggage.current();
String tenantTier = baggage.getEntryValue("tenant.tier");
~~~

When Context is captured before submitting a task, baggage in that context travels with the wrapper as well. This is useful if the task needs authorized classification or routing information.

Do not put passwords, tokens, session cookies, emails, or sensitive personal data into baggage. Baggage can be propagated across services and appear in many components. Carry minimal, small data controlled by an allowlist.

Do not use baggage in place of Resource attributes or span attributes. Resource identifies the entity producing telemetry; span attributes describe the operation; baggage carries contextual data that needs to flow across processing steps.

## 11. Context and MDC in logging

Many Java applications use SLF4J/Logback MDC to include trace ID or span ID in log patterns. MDC is typically thread-bound, so when handing a task to a worker thread, MDC may not be propagated alongside OpenTelemetry Context.

If log correlation is needed:

- Use compatible logging instrumentation or bridges that read the current span and populate trace ID/span ID into logs.
- If the application manages MDC directly, capture and restore MDC separately at task boundaries; do not assume OpenTelemetry Context wrappers automatically copy all MDC keys.
- Clear or restore MDC in `finally` to avoid previous request data appearing in later task logs.
- Verify logs inside asynchronous callbacks, not just on request threads.

OpenTelemetry Context propagation and MDC propagation are related but not the same mechanism. Context can be right while MDC is wrong, or MDC may have leftover keys while the current span is invalid.

## 12. Common mistakes when propagating Context in-process

| Symptom | Common cause | Resolution |
|---|---|---|
| Span on worker becomes root | Task submitted without wrapping context | Capture Context before submitting and wrap task |
| Span attached to wrong request | ThreadLocal or self-managed context reused improperly | Use standard Context/Scope and close Scope in all branches |
| Baggage disappears in callback | Callback runs on another thread without context | Wrap callback or executor at registration/submission time |
| Trace ID right but logs lack trace ID | MDC not propagated alongside OTel Context | Use a logging bridge or propagate MDC separately |
| Parent span ends before child work | Parent lifecycle does not cover async work | Redesign lifecycle or use span links for background work |
| Context leaks to next task | Scope not closed or closed out of order | Use try-with-resources and never share Scope across threads |
| Reactive pipeline loses context | Scheduler hop lacks proper bridge | Use Reactor-compatible instrumentation/context propagation |
| Scheduled job carries stale baggage | Recurring task reuses context captured from an earlier request | Create fresh context per run or an independent root span |

## 13. Testing context propagation

A solid test must prove context is captured accurately, restored properly, and does not leak between tasks.

You can test with the following steps:

1. Create a parent span and activate it with `makeCurrent()`.
2. Capture `Context.current()` immediately before submitting a task.
3. Inside the task, create a child span and verify its parent SpanContext matches the source span.
4. After the task completes, verify the worker thread restores its prior context.
5. Submit a second task with no context and verify it does not inherit the first task's context.
6. Exercise an exception path to confirm the Scope still closes.
7. Verify baggage is present in the wrapped task and absent in an independent task.
8. For Reactor/WebFlux, test across scheduler hops and error/retry branches.

In unit tests, you can use an in-memory exporter or test span processor appropriate for your SDK version. Avoid relying on test execution order if using GlobalOpenTelemetry; each test should manage lifecycle and context isolation cleanly.

## 14. Checklist before handing off work to another thread

- [ ] Context is captured while the source operation is still active.
- [ ] Task is wrapped before being submitted to an executor or registered as a callback.
- [ ] Do not call `Context.current()` for the first time inside the worker to look up the source request's context.
- [ ] Scope is opened and closed on the same thread, in proper order.
- [ ] Do not hold a Scope open across an async boundary.
- [ ] Shared executors are managed at application level; do not create thread pools per request.
- [ ] Spring `@Async` has a compatible TaskDecorator or instrumentation.
- [ ] CompletableFuture continuations run on executors with propagation.
- [ ] Reactor/WebFlux uses a version-appropriate context propagation mechanism.
- [ ] Parent span has an appropriate lifecycle; independent background tasks consider using links.
- [ ] Baggage contains only minimal data and no secrets.
- [ ] MDC is propagated/restored separately if log correlation requires it.
- [ ] Tests exist preventing context leaks across tasks and requests.

## 15. Conclusion

OpenTelemetry Context preserves the current span and baggage within the same process. When work moves to another thread, executor, callback, or scheduler, capture context at the task-dispatch site and wrap the task so context is activated during execution. `Context.current().wrap(...)` fits individual tasks; `Context.taskWrapping(executor)` fits scenarios where you want to capture context on every submission through a shared executor.

In Java/Spring Boot applications, propagation can be applied to Runnable, Callable, Spring `@Async`, CompletableFuture, and reactive pipelines using the mechanisms supported by your active versions. Always manage Scope lifecycles cleanly, distinguish context propagation from MDC and network propagation, and choose parent spans or links according to the real lifecycle of the asynchronous work.
