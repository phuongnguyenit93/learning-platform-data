# Executor and Context Propagation for Runnable or Callable

In a Java/Spring Boot application, a request can start on a servlet thread and then offload work to a thread pool for background processing. A service may use `Executor`, `ExecutorService`, `CompletableFuture`, or `@Async` to perform tasks without blocking the calling thread. If the OpenTelemetry context is not propagated with the task, a span created on a worker thread can become a new root span; logs inside the task also lose the `trace_id` and `span_id` of the original request.

OpenTelemetry Java provides `Context.wrap()` to capture a context and restore it when a `Runnable` or `Callable` runs. As a result, a task running on another thread still sees the current span, baggage, and other OpenTelemetry values present at the time of task submission. You need to understand the capture timing, `Scope` boundaries, span lifecycle, and how to configure executors to avoid context loss or context leakage across tasks sharing a thread.

## 1. Why is context lost when switching threads?

An OpenTelemetry `Context` holds values attached to an execution flow, typically including the current span and baggage. In Java, the active context is accessed via `Context.current()`. Making a context current applies within the current execution scope; instrumentation libraries can read that context to create child spans or add trace correlation to logs.

Many applications use thread pools to reuse a fixed number of threads. Request A might run on thread `http-nio-8080-exec-3` and then submit a task to `pool-1-thread-2`. The worker thread does not automatically know the context present on the submitting thread. It might be carrying a different context from a previous task or a root context containing no span.

```mermaid
sequenceDiagram
    participant HTTP as HTTP request thread
    participant Pool as Executor queue
    participant Worker as Worker thread
    HTTP->>HTTP: SERVER span current
    HTTP->>Pool: submit(Runnable)
    Pool->>Worker: execute task
    Note over Worker: Without propagation: Context.current() may be root
    Worker->>Worker: Create new span unlinked to request
```

Without context propagation, a trace can split into two parts. The span in the worker lacks the request parent; logs written in the task may also miss the trace ID. This issue does not lie in the exporter or Collector: the telemetry was created with the wrong context before being exported.

## 2. Context.wrap() captures and restores context

`Context.wrap(Runnable)` and `Context.wrap(Callable)` create a task wrapper bound to the current context of the `Context` instance on which it is called. When the wrapper executes, it sets that context as current during task execution and restores the previous context when the task finishes.

Basic usage pattern:

```java
Context captured = Context.current();
Runnable wrappedTask = captured.wrap(() -> processOrder(orderId));
executor.execute(wrappedTask);
```

Order matters: obtain `Context.current()` at the task submission site, while the request or parent span is still current. Then wrap the task and submit it to the executor. When the worker runs, `processOrder()` sees the captured context even though it executes on a different thread.

`Context` is an immutable object under the OpenTelemetry API model. `wrap()` does not move the task back to the submitting thread and does not keep the submitting thread busy while waiting; it only establishes the appropriate context around the task execution. The previous context on the worker is restored when the wrapper finishes, even if the task throws an exception.

### Distinguishing capture time from execution time

`Context.current().wrap(task)` captures the context at the moment `wrap()` is called, not when the worker starts running. If `wrap()` is called after leaving the request scope, the captured context may no longer contain the desired span.

```java
Context requestContext = Context.current(); // Capture while the request span is still current
executor.execute(requestContext.wrap(() -> {
    performBackgroundStep();
}));
```

Do not defer capturing until inside the task:

```java
executor.execute(() -> {
    Context capturedTooLate = Context.current();
    performBackgroundStep();
});
```

In the second example, `Context.current()` is read on the worker thread. It does not automatically restore the context of the thread that submitted the task.

## 3. Propagating context for Runnable

`Runnable` fits tasks that do not return a value. Use the current context to wrap the runnable before calling `execute()` or `submit()`:

```java
public void scheduleOrderProcessing(String orderId) {
    Context context = Context.current();

    executor.execute(context.wrap(() -> {
        processOrder(orderId);
    }));
}
```

If `processOrder()` creates a span manually, the new span uses the current context as its parent by default:

```java
public void processOrder(String orderId) {
    Span span = tracer.spanBuilder("order.process_background")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        orderRepository.process(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Because the runnable is wrapped, `Context.current()` when the worker starts contains the context captured from the request. Therefore, `order.process_background` can become a child span of the span that was current at submission time. `makeCurrent()` in turn sets the new span as current so nested calls and logs inside the operation inherit the right span.

There is no need to call `setParent(context)` if the span is created while the wrapper has already made the context current. You can specify `setParent(capturedContext)` explicitly when span creation code runs outside the current context scope, but be careful to avoid accidentally setting the parent twice or picking the wrong context.

## 4. Propagating context for Callable

`Callable<V>` is similar to `Runnable` except that it returns a value and can throw checked exceptions. OpenTelemetry provides a `Context.wrap(Callable)` overload to preserve context while the callable runs:

```java
Context context = Context.current();

Callable<Invoice> task = context.wrap(() -> {
    return invoiceService.generate(orderId);
});

Future<Invoice> future = executorService.submit(task);
```

If the callable creates a span, that span also sees the captured context:

```java
Callable<Invoice> task = Context.current().wrap(() -> {
    Span span = tracer.spanBuilder("invoice.generate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return invoiceService.generate(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
});

Future<Invoice> future = executorService.submit(task);
```

The wrapper does not alter the return type of `Callable` and does not swallow exceptions. `Future.get()` still returns the result or throws `ExecutionException` when the task fails. Handle exceptions where the result is awaited according to application logic.

## 5. Creating a context-propagating Executor

If multiple components frequently submit tasks, you can create an `Executor` adapter that automatically wraps each runnable with the context at the time `execute()` is called:

```java
Executor contextAwareExecutor = command -> {
    Context captured = Context.current();
    delegateExecutor.execute(captured.wrap(command));
};
```

This adapter needs to be created once and used like a regular executor. Each time `execute()` is called, it reads the context on the submitting thread, wraps the command, and passes it to the underlying executor. As a result, tasks from different requests can carry different contexts even when sharing a single worker pool.

With `ExecutorService`, you can apply the same principle per submission:

```java
Context captured = Context.current();
Future<?> future = executorService.submit(
    captured.wrap(() -> updateSearchIndex(orderId)));
```

Do not capture a fixed `Context` at application startup and reuse it for all requests. Context must be captured from the task-submitting thread; otherwise, all tasks may inherit the root context or an unrelated stale context.

### Thread pools and thread reuse

A worker thread can process tasks from many different requests over time. The wrapper puts the captured context into the execution scope and restores the previous context after the task finishes. This restoration mechanism prevents request A's context from leaking into request B's task.

Do not manage a custom `ThreadLocal<Span>` to replace OpenTelemetry Context. That approach makes it easy to forget clearing values when exceptions occur, fails to propagate baggage or other context values, and can mix data across tasks. Use `Context.wrap()` or `Scope` for scope management.

## 6. Propagating context with CompletableFuture

`CompletableFuture` typically executes asynchronous tasks on a specified executor or the common pool. If no executor is specified, async stages normally use `ForkJoinPool.commonPool()`. The context on the calling thread is not automatically transferred to the execution thread.

You can create an executor adapter to capture context on every submission:

```java
Executor contextAwareExecutor = command -> {
    Context captured = Context.current();
    workerPool.execute(captured.wrap(command));
};

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextAwareExecutor);
```

With a multi-stage chain, ensure every callback that runs asynchronously executes on a context-propagating executor. If you want all stages to continue the original request's context, capture the context once while the request is still current and create an executor bound to that context:

```java
Context requestContext = Context.current();
Executor requestContextExecutor = command ->
    workerPool.execute(requestContext.wrap(command));

CompletableFuture<Payment> paymentFuture =
    CompletableFuture.supplyAsync(
        () -> paymentService.authorize(orderId),
        requestContextExecutor);

CompletableFuture<Receipt> receiptFuture = paymentFuture
    .thenApplyAsync(
        payment -> receiptService.create(payment),
        requestContextExecutor);
```

This snippet illustrates how all async stages share the same captured context. If a stage needs a new context or its own child span, create the span inside the callback and manage that span's scope. Stages without the `Async` suffix may run directly on the thread completing the preceding stage; do not rely on the assumption that they always run on the original submitting thread. When clear execution boundaries are needed, use async stages with a configured executor.

If `CompletableFuture` is used to run long-lived background work after the HTTP response has already been returned, consider the trace lifecycle. If the work is still part of the request and the request waits for the result, a normal parent–child relationship fits. If the work separates into an independent workflow, you can create a separate root span and link back to the initiating span instead of keeping a request trace open longer than the request lifecycle.

## 7. Integrating with Spring @Async via TaskDecorator

Spring `@Async` dispatches method calls to a Spring-managed executor. If the executor runs on a thread pool, the OpenTelemetry context must be captured at submission time and restored when the task runs. `TaskDecorator` is Spring's extension point for wrapping a runnable before it enters the executor.

Example configuration of a `ThreadPoolTaskExecutor`:

```java
@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean
    public TaskDecorator openTelemetryTaskDecorator() {
        return task -> Context.current().wrap(task);
    }

    @Bean(name = "applicationTaskExecutor")
    public ThreadPoolTaskExecutor applicationTaskExecutor(
            TaskDecorator openTelemetryTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(openTelemetryTaskDecorator);
        return executor;
    }
}
```

A service can specify the executor:

```java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshOrderProjection(String orderId) {
    projectionService.refresh(orderId);
    return CompletableFuture.completedFuture(null);
}
```

`TaskDecorator` captures `Context.current()` when Spring prepares the task before submitting it to a worker. When the task runs, the context is made current for the scope of the runnable and restored afterward. Verify that the `@Async` method actually uses the configured executor; Spring may select another executor if the bean name, qualifier, or default configuration does not match.

If the Java Agent or Spring instrumentation is already automatically propagating context for a specific executor/framework, check the behavior before adding a decorator. Two overlapping propagation layers usually still preserve the same context, but they can complicate configuration or create unnecessary wrappers. Avoid manually instrumenting async spans that duplicate spans already created by the agent.

## 8. Scopes must be closed properly

`Context.wrap()` automatically makes the captured context current and restores the previous context when the task finishes. When creating a span inside a task, `Span.makeCurrent()` opens an additional nested scope. Close the scope using `try-with-resources` so the restoration order is exact.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span child = tracer.spanBuilder("cache.refresh")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        refreshCache();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }
}));
```

When the task exits, `childScope` restores the wrapper's context; then the wrapper restores the context originally present on the worker thread. Both scope layers have distinct responsibilities and both must be closed.

Avoid storing a `Scope` and closing it on another thread. A scope is bound to an execution thread and must be closed on the exact thread that opened it. If you need to hand work off to another thread, capture `Context` and create a new scope inside the task instead of passing the scope object.

## 9. Exceptions, cancellation, and timeouts

The wrapper preserves context throughout the task execution even if the task throws an exception. Nevertheless, the application must still manage span lifecycle and task outcomes:

- Use `finally` to end the span.
- Record exceptions and set an error status when an exception represents an observable failure.
- Rethrow the exception if the task contract requires callers to receive the error.
- Handle `CancellationException`, `TimeoutException`, or `ExecutionException` at the appropriate site.
- Do not assume a task ran merely because it was submitted; a task can be cancelled before starting.

Example with `Callable`:

```java
Context context = Context.current();
Callable<String> callable = context.wrap(() -> {
    return remoteLookup();
});

Future<String> future = executorService.submit(callable);
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException exception) {
    future.cancel(true);
    throw exception;
}
```

The context is only made current when the callable actually executes. If the task is cancelled before a worker starts it, the callable body does not run and there is no inner task span to end. If the task already started and gets interrupted, `finally` inside the task body must still ensure the span is closed.

Do not leave a task span open indefinitely when a task gets stuck or ignores interrupts. Apply timeouts and cancellation appropriate to the library being called, and monitor task states and executor queues.

## 10. Context propagation does not create spans or cross network boundaries

Propagating context between threads in the same process and propagating across the network are two separate mechanisms:

| Boundary | Mechanism |
|---|---|
| Submitting thread to worker thread in the same JVM | `Context.wrap(Runnable/Callable)` or executor decorator |
| HTTP request to another service | `TextMapPropagator` inject/extract via headers |
| Producer to message consumer | Inject/extract via message headers |
| An independent task related to multiple source activities | Span links to source `SpanContext`s |

`Context.wrap()` does not send trace IDs to other services and does not create spans on its own. It only restores the existing in-process context when the task runs. When a worker calls an HTTP client, the client instrumentation or propagator must inject context into the request; the receiving service must extract context to continue the trace.

Similarly, injecting a `Tracer` or `OpenTelemetry` instance via dependency injection does not guarantee context propagates across threads. Dependency injection provides the API; `Context.wrap()` propagates the current execution state.

## 11. What is propagated and what is not

`Context.wrap()` preserves the entire captured OpenTelemetry `Context`, not just the span. If the context contains baggage or context values registered by instrumentation, those values are also present when the task runs.

However, the wrapper does not copy every JVM thread-local state. The following data require dedicated mechanisms if the application needs them on a worker:

- Spring Security `SecurityContext`.
- Logging framework MDC if no suitable instrumentation/bridge is present.
- Framework locale, request attributes, or transaction context.
- Custom application-created `ThreadLocal`s.

Do not assume OpenTelemetry context propagation also transfers authentication or authorization details. If a task requires user identity for permission checks, use the framework-supported security context propagation mechanism and apply the principle of least privilege. Do not use baggage as a replacement for `SecurityContext`.

## 12. ScheduledExecutorService and periodic tasks

With `ScheduledExecutorService`, you can wrap the runnable at registration time:

```java
Context scheduleContext = Context.current();
scheduler.scheduleAtFixedRate(
    scheduleContext.wrap(this::refreshStatistics),
    0,
    1,
    TimeUnit.MINUTES);
```

The wrapper retains the context captured when the task was scheduled for every execution. This fits if the periodic task intentionally carries a stable context bound to it. However, if you schedule a task from inside an HTTP request, the periodic task could accidentally hold that request's context for all subsequent runs.

For periodic application background tasks, it is usually better to create a root context or a fresh span per run instead of inheriting the request that scheduled the job. For example:

```java
scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("statistics.refresh")
        .setNoParent()
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        refreshStatistics();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}, 0, 1, TimeUnit.MINUTES);
```

Each run creates an independent span. If you need to trace back to the operation that registered the schedule, store that operation's `SpanContext` and add a link to the run span, rather than holding the entire request context indefinitely.

## 13. Thread pools, queues, and request lifecycles

Context propagation lets the worker see the parent context, but it does not decide when the parent span ends. If an HTTP request submits a task and immediately returns a response, the server span may end before the child span in the worker starts or finishes. The trace still preserves the context relationship, but timeline views may show the child extending outside the parent's duration.

Choose the model according to the meaning of the work:

- If the task is part of the request and the response needs its result, wait for the task to finish before ending the request span.
- If the task continues after the response yet belongs to the same workflow, clarify whether keeping a continuous trace fits trace lifetimes and sampling.
- If the task is an independent background workflow, create a separate trace and link to the span that requested or scheduled the work.

Additionally, queue capacity and queue wait time affect latency. A span created inside the worker typically measures processing time; if you also need to measure queue wait time, record the enqueue time and worker start time separately. Do not backdate the processing span's start timestamp to submission time if the span's goal is to measure worker execution time.

## 14. Testing context propagation

You should test propagation at the task level rather than only verifying that the executor returns the right result. A test can create a parent span, make it current, submit a wrapped task, and verify the child span inside the worker.

Things to verify:

1. The task is submitted while the parent span is current.
2. `Context.wrap()` captures the correct trace ID and span ID of the parent span.
3. The worker sees the captured context even though the execution thread differs from the submitting thread.
4. A span created in the task has the same trace ID and correct parent span ID.
5. Baggage in the parent context remains readable inside the task.
6. When the task finishes or throws an exception, the previous context on the worker is restored.
7. A subsequent task running on the same worker does not mistakenly receive the previous task's context.
8. `Callable` still returns the expected result and propagates exceptions via `Future`.
9. `CompletableFuture` stages use an executor with context propagation.
10. Spring `@Async` uses the right executor configured with a `TaskDecorator`.

With the test SDK, you can use an in-memory span exporter to collect spans and inspect trace ID, parent span ID, span name, and status. Using a single-worker thread pool helps test thread reuse and detect context leakage. You should also test with exceptions and cancellation to verify that scopes are always closed.

## 15. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Worker span becomes a root span | Task was submitted without wrapping context | Capture `Context.current()` before submission and use `wrap()` |
| Task context lacks parent span | Captured after request scope closed | Capture at submission site while parent span is still current |
| Task B receives Task A's context | Manual scope not closed or custom ThreadLocal leaked | Use `Context.wrap()` and try-with-resources for span scopes |
| `CompletableFuture` loses trace in later stages | Async stage uses another executor or common pool | Use a context-capturing executor for each stage needing propagation |
| `@Async` has no trace | Method uses an executor without TaskDecorator or agent does not instrument that executor | Verify actual executor bean and configure decorator |
| Request trace has child extending past parent | Task continues after request span ends | Reassess workflow boundaries; consider separate trace with link |
| Scheduled job retains old request trace | Context was captured when registering schedule from a request | Use root context / fresh span for each periodic run |
| Logs lack trace ID despite span propagation | Logging bridge/MDC not configured or log runs outside span scope | Check logging instrumentation and current span at log time |
| Security context missing in worker | OpenTelemetry Context does not propagate all ThreadLocals | Use Spring Security's dedicated propagation mechanism |

A subtle mistake is wrapping only the task body while creating the span before the context is made current. The new span can still pick up the wrong parent. Place all logic that should inherit the context inside the wrapped runnable/callable, including child span creation.

## 16. Diagnostic workflow in a Spring Boot application

When a trace breaks after handing off to an executor, check in sequence:

1. Identify the thread handling the request and confirm the current parent span at submission time.
2. Check whether the task is wrapped with `Context.current().wrap(...)` before submission.
3. Verify which executor bean is actually used and whether it is a different `ThreadPoolTaskExecutor` from the configured bean.
4. For `@Async`, check the executor name, `TaskDecorator`, and Spring async configuration.
5. For `CompletableFuture`, inspect each async stage and the executor passed to it.
6. Inside the worker, inspect `Span.current().getSpanContext()` before creating a business span.
7. Confirm the child span's scope is closed and the worker context is restored after the task.
8. If the task calls another service, check whether HTTP/message instrumentation injects context across the protocol.
9. If the task outlives the request, re-evaluate parent–child vs. a root span with a link.

If the worker already sees the right context but the backend has no span, check the sampler, span lifecycle, processor, and exporter. If the span is present but unlinked from logs, check logging instrumentation. If the trace only breaks when calling a downstream service, check propagation over HTTP/message headers; `Context.wrap()` only addresses thread boundaries within the JVM.

## 17. Design principles

Capture OpenTelemetry `Context` on the submitting thread while the desired context is still current, then wrap `Runnable` or `Callable` with `Context.wrap()` before submission. Let the wrapper make the context current and restore the old context when the task finishes; use `Scope` in try-with-resources for each span created inside the task. For thread pools, apply the same rule per submission; for `CompletableFuture` and Spring `@Async`, ensure every actual executor has propagation.

`Context.wrap()` preserves context within the same JVM, while HTTP/message propagators handle process boundaries. It does not create spans itself, does not propagate every `ThreadLocal`, and does not dictate workflow lifecycles. By distinguishing these responsibilities clearly, a Java/Spring Boot application can offload work through executors while keeping traces, baggage, and log correlation accurate, and preventing context leakage across tasks sharing threads.
