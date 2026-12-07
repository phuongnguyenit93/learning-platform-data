# Decoupling activation scope from task lifetime

In OpenTelemetry Java, **Context** carries the active execution context, whereas **Scope** defines how long that Context is activated on the running thread. These two concepts are related yet have different lifecycles. Work may continue executing asynchronously after the originating method has returned; in that case, the calling thread's Scope must be closed, while Context must be captured and activated separately on the thread executing the work.

Three time intervals must be kept separate:

- **Span lifetime:** from the moment the span is created until `span.end()` is called.
- **Scope lifetime:** the period during which a span or Context is set as current on a thread.
- **Task lifetime:** from when work is scheduled until the work actually completes or is canceled.

In synchronous processing, these three intervals closely align. In asynchronous processing, they can differ significantly. Keeping a Scope open on the calling thread while waiting for the task to finish can leak Context; ending the span right when the task-submitting method returns ends the span too early.

## 1. What is Context?

OpenTelemetry Context is an immutable object carrying contextual data alongside execution. Context typically contains the active Span and may contain Baggage or other context values used by instrumentation.

Java code retrieves the active Context using:

```java
Context current = Context.current();
Span currentSpan = Span.current();
```

If no Context has been explicitly activated, `Context.current()` returns the default Context of the current execution context. `Span.current()` returns a non-recording span (invalid/no-op) when there is no valid span.

Context is immutable: adding a value with `with(...)` causes the API to return a new Context. It does not mutate the old Context.

```java
Context parentContext = Context.current();
Context taskContext = parentContext.with(taskSpan);
```

Here, `taskContext` is a snapshot containing the previous Context together with `taskSpan`. Creating a snapshot does not automatically activate it. For running code to see that Context via `Context.current()`, activate it with `makeCurrent()` or use the `wrap(...)` methods.

## 2. Scope defines the Context activation boundary

`Context.makeCurrent()` puts Context onto the current execution context and returns a `Scope`. When the Scope is closed, the previous Context is restored.

```java
Context context = Context.current().with(span);

try (Scope scope = context.makeCurrent()) {
    // Context.current() is context inside this block.
    performSynchronousWork();
}
// The previous Context is restored here.
```

Scope does not create a span and does not end a span. It only manages the active Context within an execution region. A Span can continue to exist after Scope closes and can be reactivated in another Scope if needed.

Closing Scope properly is critical because thread pools reuse worker threads. If a Scope is forgotten, the next task may mistakenly read the previous task's Context.

### 2.1 Scope nests in LIFO order

If multiple Scopes are opened on the same thread, close them in reverse order of opening (Last In, First Out).

```java
try (Scope parentScope = parentContext.makeCurrent()) {
    // Parent Context is current.

    try (Scope childScope = childContext.makeCurrent()) {
        // Child Context is current.
    }

    // Child Scope closed; Parent Context is restored.
}
// Parent Scope closed; original Context is restored.
```

The try-with-resources construct preserves proper ordering and automatically closes Scope on exceptions or early returns.

### 2.2 Scope is bound to the executing thread

A Scope opened on a thread must be closed on that exact thread. Do not pass a Scope object from a calling thread to a worker thread to close it elsewhere.

A Context object can be captured and then activated on another thread. A Scope is created when activating Context on the target thread and closed on the target thread.

This is why Context snapshots must be distinguished from Scope: Context can cross execution boundaries; Scope manages a local activation window.

## 3. Three lifecycles to manage separately

| Component | Starts | Ends | Can cross threads? |
| --- | --- | --- | --- |
| Context snapshot | When retrieved or created | When no longer referenced | Yes |
| Scope | When `makeCurrent()` is called | When `close()` is called | No; close on the thread that opened it |
| Span | When `startSpan()` is called | When `end()` is called | Can be used from multiple threads per API |
| Task | When submitted/scheduled | When completed, failed, or canceled | Usually yes |

For example, an HTTP request arrives and launches a report-generation task:

1. Server instrumentation creates and activates the HTTP span.
2. Application creates the `report.generate` span for the background work.
3. Application captures the Context containing that span.
4. Application submits the task to an executor and returns the response.
5. Scope on the request thread closes when the request finishes.
6. Worker activates the captured Context while running the task.
7. Worker closes its Scope when the task completes.
8. The `report.generate` span is ended once the work completes.

A Span can outlive the request thread's Scope. This is valid as long as the span's lifecycle accurately reflects the work it represents.

## 4. Synchronous processing: Scope usually wraps the call

In synchronous processing, work completes before the method returns. The standard pattern is creating the span, activating it, running business logic, closing Scope, and ending the span.

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Here:

- Span lifetime begins before Scope.
- Scope lifetime spans the synchronous business logic.
- Task lifetime ends when the business method completes.
- Scope closes before `span.end()` is called.

With this approach, `Span.current()` inside `validateOrder()` returns the `order.validate` span.

## 5. Why not keep Scope open until a Future completes?

Suppose a method running on a request thread submits work to an executor:

```java
Span span = tracer.spanBuilder("report.generate").startSpan();

try (Scope scope = span.makeCurrent()) {
    executor.execute(() -> generateReport());
} finally {
    span.end();
}
```

This snippet has two problems:

- The Runnable may run on a worker thread without the captured Context, so child spans and logs inside the task may fail to link to the desired trace.
- The span ends immediately after submitting the task, even though `generateReport()` is still running.

Another mistake is trying to hold Scope open while waiting for a Future to complete. Scope remains tied to the request thread; it does not automatically follow the worker. If the request thread returns to the pool while Scope is still open, Context can leak to the next request.

The right approach is capturing Context for the task, activating it on the worker, and ending the span when the task finishes.

## 6. Capturing Context before submitting a task

`Context.current()` gets the active Context at call time. If a business span was just created and needs to act as the parent for the task, add the span to Context before submitting the task.

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);
```

If already inside an instrumented request, `Context.current()` may already contain the server span. The new Context preserves that context along with the task span, so the task span has a parent-child relationship with the active span at capture time.

Capture must occur while the desired Context is current. If Context is read after leaving the request's Scope, the parent span may no longer be in the Context snapshot.

## 7. Using Context.wrap for Runnable

OpenTelemetry Context provides `wrap(...)` methods to activate the captured Context while the callback or task executes, then automatically restore the worker thread's Context when the task finishes.

Example:

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);

try {
    executor.execute(taskContext.wrap(() -> {
        try {
            generateReport();
        } catch (RuntimeException error) {
            taskSpan.recordException(error);
            taskSpan.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            taskSpan.end();
        }
    }));
} catch (RejectedExecutionException rejected) {
    taskSpan.recordException(rejected);
    taskSpan.setStatus(StatusCode.ERROR);
    taskSpan.end();
    throw rejected;
}
```

In this example:

- `taskContext` is captured before the task is submitted.
- `taskContext.wrap(...)` activates that Context on the worker while the Runnable runs.
- `generateReport()` can use `Span.current()` to retrieve the task span.
- The wrapper automatically closes Scope when the Runnable completes.
- The span is ended on the worker once the work finishes.
- If the executor rejects the task before running it, the caller is responsible for ending the created span.

There is no need to call `taskContext.makeCurrent()` again inside a Runnable already wrapped by `taskContext.wrap(...)`. If activating Context manually instead of using a wrapper, use try-with-resources and close Scope on the worker.

## 8. Using Context.wrap with Executor

If multiple tasks need to run inside the same Context snapshot, you can wrap the executor:

```java
Context taskContext = Context.current().with(taskSpan);
Executor contextualExecutor = taskContext.wrap(executor);

contextualExecutor.execute(() -> {
    // Context.current() is taskContext while the Runnable runs.
    generateReport();
});
```

The wrapped executor activates the captured Context for each task submitted through it. Note that the Context snapshot is held inside the wrapper; if each task should receive a different Context, create a wrapper from the respective Context for each task.

Do not wrap executors multiple times unnecessarily. If the Java agent or framework already instruments the executor and propagates Context automatically, verify current behavior before adding manual wrappers.

## 9. CompletableFuture and callbacks

With `CompletableFuture`, callbacks may run on an entirely different thread from the thread that created the future. If a callback needs the current span, Context must be propagated via the executor or by wrapping the callback.

Example using `Context.wrap(Supplier)`:

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);

CompletableFuture<Report> future;

try {
    future = CompletableFuture.supplyAsync(
        taskContext.wrapSupplier(() -> generateReport()),
        executor
    );
} catch (RejectedExecutionException rejected) {
    taskSpan.recordException(rejected);
    taskSpan.setStatus(StatusCode.ERROR);
    taskSpan.end();
    throw rejected;
}

future.whenComplete((report, error) -> {
    if (error != null) {
        taskSpan.recordException(error);
        taskSpan.setStatus(StatusCode.ERROR);
    }
    taskSpan.end();
});
```

In this example, the Supplier runs in the captured Context. The `whenComplete` callback only handles the result and ends the span; if the callback needs to access `Span.current()`, wrap the callback with the appropriate Context or use the framework's context propagation API.

This example assumes the future completes when the work has finished. `CompletableFuture.cancel(true)` does not guarantee the background task actually stops immediately; if the task keeps running after the future is canceled, do not end the span solely on the cancellation callback. Instead, end the span from the worker's `finally` block or from a signal confirming the task has actually stopped.

In production code, ensure each span is ended exactly once. If multiple paths exist such as timeout, cancellation, and completion, design a single lifecycle owner to avoid calling `end()` multiple times or leaking the span.

## 10. Do not confuse Context activation with task lifetime

A task may execute across multiple segments or multiple callbacks. Each segment must activate Context within the scope of the thread executing it. There is no need for a single Scope spanning from task submission until task completion.

Example of a task consisting of three steps on different threads:

```mermaid
sequenceDiagram
    participant Request as Request Thread
    participant Worker as Worker Thread
    participant Callback as Callback Thread
    Request->>Request: Capture Context
    Request->>Worker: Submit task with Context
    Note over Request: Request Scope closes
    Worker->>Worker: Activate Context
    Worker->>Worker: Run task segment
    Worker->>Worker: Close worker Scope
    Worker->>Callback: Schedule callback with Context
    Callback->>Callback: Activate Context
    Callback->>Callback: Complete operation
    Callback->>Callback: Close callback Scope
```

Context can be captured once and activated across multiple execution segments if trace semantics require it. Each activation has its own Scope and must be closed on the corresponding thread.

Span lifetime can cover the entire task, including wait time between callbacks. However, if the work has very long waiting periods or no longer belongs to the originating request's lifecycle, consider creating a separate trace or using a Span Link to represent the relationship rather than keeping the request's parent span open too long.

## 11. Spring @Async and TaskExecutor

Spring typically uses `TaskExecutor` or `@Async` to offload work to a thread pool. Context is not guaranteed to propagate automatically across every executor. You can integrate a Context wrapper into the executor configured for the application.

Example executor configuration:

```java
@Configuration
public class AsyncConfiguration {
    @Bean
    public ThreadPoolTaskExecutor taskExecutor(TaskDecorator contextTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(contextTaskDecorator);
        return executor;
    }
}
```

Spring manages bean lifecycles and initializes `ThreadPoolTaskExecutor`. `TaskDecorator` is applied to each Runnable before passing it to a worker, so Context is captured on the submitting thread and activated while the Runnable runs. In real applications, pick the executor type and integration approach matching task rejection, shutdown, and `ThreadPoolTaskExecutor` features.

Example TaskDecorator:

```java
@Bean
public TaskDecorator contextTaskDecorator() {
    return task -> Context.current().wrap(task);
}
```

Attach the decorator to `ThreadPoolTaskExecutor` before initializing the executor. If the OpenTelemetry Java agent or Spring instrumentation already provides propagation for the executor in use, avoid adding duplicate decorators.

With `@Async`, check the actual executor Spring selects. Having the annotation on a method does not guarantee Context automatically propagates if the executor lacks a matching integration.

## 12. Reactive pipelines and thread switching

Reactive stacks like Spring WebFlux can switch execution across multiple schedulers and threads. Do not assume Context is always preserved simply because code lives inside the same reactive chain.

OpenTelemetry provides instrumentation and integrations for several reactive frameworks. When using Reactor, prefer a context propagation mechanism compatible with the deployed versions of Reactor, Spring, and OpenTelemetry. Check both Reactor Context and OpenTelemetry Context because they are two different context mechanisms.

Some principles:

- Do not store a Span or Scope in a shared singleton field.
- Do not assume the current thread remains the same between operators.
- Use supported instrumentation or bridges to propagate Context across schedulers.
- Avoid wrapping callbacks manually if the agent/starter already performs propagation.
- Verify traces using a realistic request that crosses multiple scheduler transitions.

## 13. In-process Context vs. cross-service propagation

In-process Context and distributed propagation are related yet not identical.

| Concept | Scope | How it works |
| --- | --- | --- |
| In-process Context | Threads, executors, callbacks, reactive tasks within the same JVM | Capture Context and activate with Scope or wrap |
| Distributed propagation | HTTP, messaging, or process boundaries | Inject/extract Context via headers or message metadata |
| Scope | A local execution region | Makes Context current and restores the previous Context |

When an application calls another service, HTTP client instrumentation can inject trace context into headers like `traceparent`. The receiving service extracts the header and creates the corresponding Context. That is distributed propagation.

When an application offloads work to a thread pool in the same JVM, no HTTP header is sent. You must capture Context in-process and activate it on the worker thread.

## 14. Handling cancellation, timeout, and task rejection

An asynchronous task might not run to completion because the executor rejects it, the caller cancels the future, a timeout occurs, or the application shuts down.

Spans must accurately reflect the outcome:

- If a task is rejected by the executor before running, the site that created the span must end it and record the appropriate error.
- If a task is canceled while running, the task owner must handle cancellation and end the span once no actual work remains.
- If a timeout only stops the caller from waiting while the task keeps running, do not end the task's span before the task genuinely finishes.
- If the application shuts down, manage task wait timeouts and telemetry flushing according to lifecycle policy.

Do not let two components share responsibility for ending the same span. Choose a single lifecycle owner and ensure all paths (success, failure, rejection, cancellation) flow through that ending point.

## 15. Common mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Child span has no parent | Context was not captured or not activated on worker | Capture before submitting and use Context.wrap |
| Logs in task lack trace ID | Worker runs outside request/task Context | Activate Context in the worker |
| Next request attaches to wrong span | Scope was not closed on thread pool | Use try-with-resources or a Scope-managing wrapper |
| Span ends right after submit | Called end on caller thread | End span where the task actually completes |
| Scope closed on another thread | Scope passed across threads | Capture Context; create a new Scope on the target thread |
| Nested Scopes restore wrong Context | Closed out of order | Close in LIFO order |
| Span ended twice | Multiple callbacks manage lifecycle | Designate a single owner and a single ending point |
| Async callback loses Context | Framework/executor lacks propagation integration | Use Context.wrap or the corresponding integration |
| Trace lasts too long | Request parent span kept open for long-running task | Split traces or use Span Links when appropriate |

When debugging, check trace ID and span ID before submitting the task and inside the worker. If either value differs from expectations, inspect Context capture timing and the wrapper mechanism in use.

## 16. Implementation checklist

- [ ] Distinguish Span lifetime, Scope lifetime, and Task lifetime.
- [ ] Capture Context while the desired parent span is current.
- [ ] Do not transfer Scope from the calling thread to the worker.
- [ ] Use Context.wrap or Context.makeCurrent on the thread executing the task.
- [ ] Close Scope on the exact thread that opened the Scope.
- [ ] Close Scopes in LIFO order.
- [ ] End spans after the work genuinely finishes.
- [ ] Handle task rejection, exceptions, timeouts, and cancellation.
- [ ] Do not create multiple places calling end on the same span.
- [ ] Verify propagation in Spring @Async, TaskExecutor, and reactive pipelines.
- [ ] Do not add wrappers duplicating existing instrumentation.
- [ ] Distinguish in-process Context from W3C propagation over HTTP/messaging.
- [ ] Verify trace ID, span ID, and parent-child relationships after implementation.

Decoupling activation scope from task lifetime enables OpenTelemetry to work properly in Java/Spring Boot applications with thread pools and asynchronous processing. Context snapshots can travel with tasks; Scopes exist only within each thread's execution region; spans are ended when the work they represent genuinely finishes. Managing these three lifecycles separately helps applications avoid Context leakage, premature span completion, and broken traces when switching threads.
