# Thread-bound context and ThreadLocal limitations

OpenTelemetry uses `Context` to carry information throughout an operation within the same process, such as the active span and Baggage. In Java applications, the current context is typically stored using a `ThreadLocal`-based mechanism so nested calls can retrieve the parent span without passing parameters through every call. This is convenient when an operation runs on a single thread, but it does not automatically ensure context follows work dispatched to another thread.

For Java/Spring Boot applications in the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, understanding the boundaries of ThreadLocal is essential so traces do not break when using executors, `@Async`, `CompletableFuture`, Reactor, or background tasks. This lesson covers the in-process Context model, opening and closing Scopes, limitations of thread-local storage, ways to capture/wrap tasks, and the difference between internal context passing and propagation over the network.

## 1. What is Context in OpenTelemetry?

`Context` is an immutable data structure used to carry values related to execution. A context can hold the active span, Baggage, and other cross-cutting values added by instrumentation or the application. When adding a value, the API creates a new context; the old context is not modified.

In tracing, context lets a child span know the active parent span. For example, an HTTP request entering `order-api` creates a server span. When the controller calls `OrderService`, and the service calls `InventoryService`, new spans can read the current context to establish parent-child relationships.

```mermaid
flowchart TD
    A[HTTP server span] --> B[Current Context]
    B --> C[Controller]
    C --> D[OrderService span]
    D --> E[InventoryService span]
    E --> F[Database client span]
    B -. context follows execution .-> C
    D -. context follows execution .-> E
    E -. context follows execution .-> F
```

Context is not an object holding all request data and does not replace dependency injection. It is intended for cross-cutting information needed across multiple layers without passing it manually through every function signature. Do not use Context as a store for arbitrary business data.

### 1.1. Context is immutable

The `with(...)` method returns a new Context containing the added or replaced value. The original Context remains unchanged:

```java
Context base = Context.current();
Context enriched = base.with(REQUEST_CLASS, "interactive");
```

Immutability allows multiple tasks to safely share a context without mutating each other's state. When you need to change the active context within an execution scope, use `makeCurrent()` and hold the `Scope` to restore the previous context.

### 1.2. Context.current and Span.current

`Context.current()` retrieves the context active on the current execution path. `Span.current()` is how you access the span attached to the current context. If there is no valid span, `Span.current()` returns an inactive span (invalid/no-op span).

```java
Context context = Context.current();
Span currentSpan = Span.current();
```

These two calls read the current state; they do not create a new span and do not initialize the SDK. They are only useful when a provider has been configured and instrumentation sets context properly.

## 2. How does ThreadLocal store the current context?

`ThreadLocal` provides a variable with a separate value for each thread. In standard OpenTelemetry Java configurations, the default `ContextStorage` uses thread-local storage to associate the active Context with the executing thread.

This allows nested function calls to access the same context without passing context through every parameter:

```text
Thread A
  Context.current() -> request span A
  Controller.handle()
    OrderService.create()
      InventoryService.reserve()
        Context.current() -> still request span A or current child span

Thread B
  Context.current() -> Thread B's own context
```

When a span is made current, subsequent synchronous calls on the same thread can retrieve that context. When the scope finishes, `Scope.close()` restores the previous context.

### 2.1. Opening and closing Scope

`Span.makeCurrent()` places the span into the current Context and returns a `Scope`. Closing the Scope restores the context that existed before the new scope was opened.

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    orderService.create(command);
} finally {
    span.end();
}
```

`try-with-resources` ensures the Scope is always closed when code returns or throws an exception. `span.end()` is placed in `finally` to complete the span across all branches. You must close the Scope on the same execution thread that opened it; do not transfer the Scope to another thread to close it.

You can make a Context current directly:

```java
Context context = Context.current().with(REQUEST_CLASS, "batch");
try (Scope scope = context.makeCurrent()) {
    runBatch();
}
```

Scopes nest cleanly. If Scope B is opened inside Scope A, closing B restores A; closing A restores the context before A. Failing to close a Scope or closing out of order can leak context into subsequent work on the same thread.

### 2.2. ContextStorage and ContextKey

The OpenTelemetry Context API provides `ContextStorage` to manage the current context. Applications generally do not need to implement their own storage; using the default mechanism and the `Context`/`Scope` APIs is sufficient.

If you genuinely need a custom cross-cutting value, you can create a typed `ContextKey`:

```java
private static final ContextKey<String> REQUEST_CLASS =
    ContextKey.named("app.request.class");

Context context = Context.current().with(REQUEST_CLASS, "interactive");
String requestClass = context.get(REQUEST_CLASS);
```

A ContextKey should have a stable name and clear ownership. Only put small values into Context that need to be accessed across multiple layers and have an appropriate lifecycle. Do not store large request objects, entities, transactions, sensitive data, or mutable state in Context. For business data, use parameters, explicit transfer objects, or appropriate request-scoped storage.

## 3. Fundamental limitations of ThreadLocal

ThreadLocal ties data to a thread, not to an entire operation regardless of where the operation executes. When code moves to another thread, `Context.current()` on the new thread does not automatically become the context of the submitting thread.

For example, a request running on Thread A submits a task to an executor:

```text
Thread A: request span current
    |
    +---- submit task -------------------->
                                          Thread B: worker thread
                                          Context.current() may be root/empty
```

If the task on Thread B creates a span without receiving the propagated context, that span may become a root span or attach to an unrelated context. The trace therefore splits even though the task originated from an active request span.

ThreadLocal also has other operational limitations:

- Thread pools reuse workers across many requests; leftover state can affect later tasks.
- `CompletableFuture` may run on a different executor or the common ForkJoinPool.
- Schedulers and reactive frameworks may switch threads multiple times within a single pipeline.
- Queued tasks executed later are not guaranteed to share the same thread or timeframe as the original request.
- Using `InheritableThreadLocal` is not a general solution for thread pools; workers may be created once and reused across many tasks.

Therefore, always treat context as data that must be captured and propagated across asynchronous execution boundaries. Do not rely on the assumption that a task will execute on the thread that submitted it.

## 4. Propagating Context across Executors and thread pools

The OpenTelemetry Context API can wrap tasks so the active context at capture time is reapplied when the task executes.

### 4.1. Wrapping a Runnable at submit time

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    processOrder();
}));
```

`captured.wrap(...)` creates a Runnable that sets the captured context as current while executing, then restores the worker thread's context after the task finishes. This is a clear pattern when propagating context for a single task.

The critical point is capturing at the right time. If you call `Context.current()` after leaving the request scope, the context to propagate may already be gone. Capture before submitting the task.

### 4.2. Wrapping an Executor

If many tasks are submitted through the same executor and should capture context on each `execute`, you can use `Context.taskWrapping(executor)`:

```java
Executor contextAwareExecutor = Context.taskWrapping(executor);

contextAwareExecutor.execute(() -> {
    processOrder();
});
```

This wrapper reads context from the thread calling `execute()` and sets it while the task runs. It does not make every executor in the application context-aware; only tasks going through this wrapper are handled this way.

### 4.3. With CompletableFuture

`CompletableFuture` can shift work to different threads. You can capture Context and wrap the Runnable, or explicitly open a Scope inside the callback:

```java
Context captured = Context.current();

CompletableFuture<Void> future = CompletableFuture.runAsync(
    captured.wrap(() -> orderService.recalculate()),
    executor
);
```

For value-returning callbacks, you can open a Scope explicitly inside the lambda:

```java
Context captured = Context.current();

CompletableFuture<OrderResult> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return orderService.recalculate();
    }
}, executor);
```

Do not wrap only the first step and assume every chained callback retains context. Callbacks may be executed by another executor or by whichever thread completes the future. Check each async boundary and use appropriate wrappers/context propagation for the executor actually running the callback.

## 5. Integrating with Spring @Async and TaskExecutor

In Spring Boot, `@Async` typically dispatches methods to a `TaskExecutor`. The request thread and worker thread are two distinct execution paths, so context must be propagated across the executor.

One configuration approach is using a `TaskDecorator` to wrap Runnables when Spring prepares the task:

```java
@Configuration
@EnableAsync
class AsyncConfiguration {
    @Bean
    TaskDecorator openTelemetryTaskDecorator() {
        return task -> Context.current().wrap(task);
    }

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator
    ) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(openTelemetryTaskDecorator);
        executor.setThreadNamePrefix("app-async-");
        return executor;
    }
}
```

This example illustrates connecting a `TaskDecorator` to an executor; the application must ensure `@Async` actually uses this executor bean. If the Java agent, Spring Boot starter, or integration in your active version already instruments the executor and propagates context, avoid wrapping twice unintentionally. Inspect actual traces to verify the span inside the async method is a child of the request or the span that submitted the task.

Do not share a single executor across tasks with different security policies or lifecycles merely for context propagation convenience. Context only carries metadata; it does not replace access control or transaction management.

## 6. Limitations with Reactor and reactive programming

In Spring WebFlux/Reactor, a single pipeline can execute across multiple threads. `ThreadLocal` is not the primary state holder for a reactive subscription; Reactor has its own `Context` attached to the subscriber. Consequently, `Context.current()` may not reflect the subscription's business context without an appropriate bridge mechanism.

OpenTelemetry integrations, Micrometer Context Propagation, or Reactor's context propagation configuration can bridge Reactor Context with thread-local context when operators execute. Capabilities and configuration depend on the Spring Boot, Reactor, and instrumentation versions in use.

Principles when working with reactive pipelines:

1. Do not assume a request always runs on a single thread.
2. Do not read `ThreadLocal` arbitrarily in a callback and assume it is the subscriber's context.
3. Use Reactor/WebFlux-compatible instrumentation or a framework-supported context bridge.
4. Check context at `publishOn`, `subscribeOn`, schedulers, and custom callbacks.
5. Do not store shared mutable state in Context; subscriptions can execute concurrently.

When per-subscription data is needed, prefer Reactor Context and the chosen bridge mechanism. For tracing, let compatible instrumentation manage attaching spans onto the reactive execution path; only write manual wrappers when you clearly understand the capture and restore points.

## 7. Virtual threads and newer execution models

Virtual threads still have their own `ThreadLocal` mechanism, but running a task on a virtual thread does not make context automatically cross every async boundary. When an application spawns a new task or hands work to another executor, you still need to establish where context is captured and where it is restored.

With Java 21+, a virtual-thread-per-task executor can be used for some workloads. Do not assume that because each task gets its own virtual thread, propagation is already handled. You still need compatible instrumentation or Context wrappers and must verify traces when tasks are spawned from an active request span.

When using structured concurrency or newer async APIs, prefer explicit context propagation mechanisms or integrations that already support that model. Do not rely on implicit thread-local inheritance behavior to link traces.

## 8. In-process Context vs. network propagation

`Context` is an internal object within a single process. When calling another service over HTTP or sending a message through a broker, the Java Context cannot cross process boundaries on its own. A `TextMapPropagator` or equivalent propagator is needed to convert allowed context fields into carrier data.

```mermaid
flowchart LR
    A[Service A Context] --> B[Propagator inject]
    B --> C[HTTP headers / message metadata]
    C --> D[Propagator extract]
    D --> E[Service B Context]
```

For instance, W3C Trace Context encodes trace info into the `traceparent` header. The receiving service extracts the header to create a server span in the same trace. Baggage can carry permitted key-value pairs across multiple services, so it must not contain secrets or personal data.

Distinguish the two operations:

- **In-process context propagation:** preserves context as code moves across methods, executors, threads, or schedulers within the same JVM.
- **Cross-process context propagation:** injects/extracts context across HTTP headers, message headers, or other carriers.

A trace can propagate properly over HTTP yet break inside a service if context does not follow `@Async` or Reactor. Conversely, context inside one JVM can work fine while failing to link across services if propagators are unconfigured or carriers are not injected/extracted.

## 9. Notes on Context and application data

Context suits cross-cutting metadata with a lifecycle tied to the operation, such as the active span or controlled Baggage. Do not put large data, mutable objects, entities, or entire requests into Context.

Safety principles:

- Do not store passwords, access tokens, session secrets, or sensitive personal data in Context/Baggage.
- Only create a custom ContextKey when multiple layers genuinely need the same metadata.
- Use namespaced key names to avoid collisions.
- Do not use Context to pass transaction objects or replace business parameters.
- Always restore context after the execution scope.
- Verify context propagation on worker threads and reactive callbacks before deploying to production.

Baggage can be injected into downstream services, whereas a custom ContextKey normally has only local meaning unless explicitly converted through a propagator. Do not assume values added directly to Context will automatically show up in HTTP requests or messages.

## 10. Common mistakes and how to verify

| Symptom | Possible cause | How to check |
|---|---|---|
| Span in async task becomes a root span | Context was not captured when submitting the task | Use a Context wrapper or executor integration and verify the parent span |
| Subsequent request receives prior request's context | Scope was not closed or task wrapper did not restore properly | Use try-with-resources; test worker thread reuse |
| Context works in MVC but is lost in WebFlux | Relying on ThreadLocal when pipeline switches threads | Check Reactor Context and propagation bridge |
| CompletableFuture callback sometimes links trace, sometimes not | Callbacks run on different executors/threads | Inspect each callback and the actual executor |
| Context does not appear in another service | Carrier not injected/extracted or propagator unconfigured | Check `traceparent`, propagators, and HTTP/message instrumentation |
| ContextKey value is missing | Reading from a different Context or different key instance/name | Check key creation, context capture, and scope |
| Scope throws or breaks when closing | Closed on another thread or closed out of order | Open/close Scope in the same execution path via try-with-resources |

An end-to-end check should send an HTTP request creating a root span, invoke an async service via an executor, and then call another service. Verify the async task's span has the right parent, `trace_id` stays unchanged, context is restored after the task, and the next request on the same worker does not inherit the previous request's context.

## 11. Implementation workflow in Spring Boot

When an application uses thread pools, `@Async`, Reactor, or async callbacks:

1. Identify which SDK/instrumentation owns ContextStorage and the tracing provider.
2. For synchronous code, use `Span.makeCurrent()` or `Context.makeCurrent()` and close Scope in try-with-resources.
3. For executors, capture Context at submit time and wrap Runnable/Callable or use a context-aware executor.
4. For Spring `@Async`, confirm the actual executor and use a TaskDecorator if the active integration does not already propagate context.
5. For Reactor/WebFlux, use Reactor Context and compatible bridges/instrumentation instead of relying purely on ThreadLocal.
6. For virtual threads or newer execution models, explicitly verify capture/restore points.
7. Distinguish in-JVM propagation from inject/extract over HTTP or message carriers.
8. Verify parent-child links, trace IDs, Scope restoration, and subsequent requests on worker threads.
9. Do not put secrets, large data, or mutable business state into Context/Baggage.

## 12. Key takeaways

- OpenTelemetry `Context` is an immutable structure carrying cross-cutting metadata during execution.
- Current context in Java is typically stored with ThreadLocal via ContextStorage.
- `makeCurrent()` returns a Scope; closing Scope restores the previous context.
- ThreadLocal binds data to a thread and does not automatically propagate context across executors, thread pools, CompletableFuture, or reactive schedulers.
- Capture Context before submitting tasks and use `Context.wrap(...)` or executor wrappers to propagate context.
- Reactor has its own Context; WebFlux needs proper integration/bridges when pipelines switch threads.
- Virtual threads do not eliminate the need to capture/restore context across task boundaries.
- In-JVM Context differs from network propagation; HTTP/messaging requires propagator inject/extract.
- Put only small, necessary, and safe metadata into Context; do not use it as a business data store.
