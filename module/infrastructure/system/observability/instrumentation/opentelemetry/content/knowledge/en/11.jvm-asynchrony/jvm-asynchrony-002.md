# Thread Pools and Context Restoration Requirements After Tasks

Thread pools let Java applications reuse worker threads across many tasks instead of creating a new thread for each request. While this saves resources, it creates an important requirement for OpenTelemetry: the current task's context must be activated when the task runs and restored when the task finishes. If a previous request's `Context` remains on a worker thread, the next task can inherit the wrong trace ID, parent span, or baggage.

OpenTelemetry Java provides `Context` to carry the current span and in-process context values. When submitting a `Runnable` or `Callable` to an executor, you must capture `Context` on the submitting side and activate it within the execution scope on the worker. When the task finishes, the worker's previous `Context` must be restored—whether the task returns normally, throws an exception, or is cancelled mid-run.

This lesson explains the `Context` lifecycle in thread pools, how to use `Context.wrap()` and `Context.taskWrapping()`, Spring `TaskExecutor` and `CompletableFuture` integration, scheduled tasks, rejection and cancellation cases, and how to test that worker threads do not carry `Context` from one task to the next.

## Why do thread pools require Context restoration?

In Java, OpenTelemetry's default `ContextStorage` typically binds the current `Context` to the executing thread. When a `Context` is activated via `makeCurrent()`, calls on that thread can read it via `Context.current()` or retrieve the current span via `Span.current()`. When `Scope` closes, the previous `Context` is restored.

Thread pools reuse worker threads. A single worker may sequentially handle request A, request B, and a background task. If request A's `Scope` is not closed, the worker can continue carrying `Context` A while executing request B. Task B, if creating a span without an explicit parent, may attach to trace A by mistake; log correlation can also emit a trace ID that does not belong to request B.

~~~mermaid
flowchart TD
    A["Worker thread receives Task A"] --> B["Activate Context A"]
    B --> C["Task A finishes"]
    C --> D{"Was Scope closed?"}
    D -->|"Yes"| E["Restore Context prior to Task A"]
    D -->|"No"| F["Context A lingers on worker"]
    E --> G["Worker receives Task B"]
    F --> G
    G --> H["Task B reads current Context"]
    H --> I["Correct Context or leaked Context A"]
~~~

Therefore, the requirement is not merely propagating the right `Context` to the worker. Every task must also end with the worker's `Context` restored to the clean state it had before the task began. These two concerns are related but distinct:

- **Propagation:** the worker receives the submitted task's `Context`.
- **Restoration:** after the task finishes, the `Context` that was active prior to the task is restored.

## Context lifecycle when submitting a task

A safe context handoff typically has four phases:

1. **Capture:** obtain `Context.current()` on the submitting thread while the request or parent work context is still active.
2. **Submit:** attach the captured `Context` to a `Runnable`/`Callable` or executor wrapper.
3. **Activate:** the worker activates the captured `Context` while executing the task.
4. **Restore:** when the task completes, the wrapper closes the `Scope` and restores the previous `Context` on the worker.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Executor queue
    participant W as Worker thread
    R->>R: Context.current()
    R->>E: submit(captured Context + task)
    E->>W: Worker picks up task
    W->>W: Context.makeCurrent()
    W->>W: Run task and instrumentation
    W->>W: Scope.close() in finally
    Note over W: Restore pre-task Context
    W-->>E: Task completed
~~~

Capture must happen on the submitting thread. If you only call `Context.current()` inside the `Runnable` without propagating `Context`, that call reads the worker thread's `Context` at execution time, not the submitting request's `Context`. This is a common reason background spans become root spans or attach to an unrelated trace.

## Using Context.wrap(Runnable)

The most direct approach is to capture `Context` and wrap the `Runnable`:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("generate-invoice").startSpan();
    try (Scope scope = span.makeCurrent()) {
        invoiceService.generate();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Invoice generation failed");
        throw error;
    } finally {
        span.end();
    }
}));
~~~

`Context.wrap(Runnable)` returns a `Runnable` enclosing the original task. When the worker runs the wrapper, the captured `Context` is activated; when the `Runnable` finishes, the wrapper closes the `Scope` and restores the previous `Context`. The `Scope` managed by the wrapper does not need to be closed manually by application code.

Any span created inside the task still needs its own lifecycle management. In the example, the `generate-invoice` span is ended in `finally`; `Context.wrap()` does not automatically call `span.end()` and does not replace span lifecycle management. If a span is passed to `makeCurrent()`, that span's `Scope` must close before the span ends.

The same pattern works with `Callable`:

~~~java
Context captured = Context.current();

Future<Invoice> future = executor.submit(
    captured.wrap(() -> invoiceService.createInvoice())
);
~~~

The wrapped `Callable` executes under the captured `Context` and returns its result like the original `Callable`. If the `Callable` throws an exception, the wrapper still restores `Context` before the exception propagates through the `Future`.

## Using Context.taskWrapping(Executor)

If many places in an application submit tasks with the current `Context`, you can wrap the executor once using `Context.taskWrapping()`:

~~~java
Executor contextAwareExecutor = Context.taskWrapping(rawExecutor);

public void scheduleInvoice() {
    contextAwareExecutor.execute(() -> invoiceService.generate());
}
~~~

The wrapped executor captures the current `Context` at the time each task is submitted and wraps each task automatically. Thus, each submission can carry a different request's `Context` while sharing a single worker pool.

Distinguish between these options:

| Approach | Capture time | Best suited when |
|---|---|---|
| `Context.current().wrap(task)` | When `wrap(task)` is called | Only one or a few tasks need an explicitly chosen `Context` |
| `Context.taskWrapping(executor)` | When each task is submitted through the wrapped executor | Multiple components share an executor and need per-submission `Context` capture |
| `Context.current().wrap(executor)` | When creating the executor wrapper | All tasks through the wrapper should share the single `Context` captured at wrapper creation |

Do not create `Context.current().wrap(executor)` once at application startup and use that wrapper for all requests if your goal is per-request `Context` capture. That wrapper freezes the `Context` from the time it was created. For an executor shared across requests, `Context.taskWrapping(executor)` is usually more appropriate because it captures on every submission.

Available overloads of `Context.taskWrapping()` and `Context.wrap()` depend on the OpenTelemetry Context API version. Check your project's dependency version and use the API available in that version. Regardless of which API you choose, verify that capture happens at submission time and restoration occurs after every execution.

## Restoring Context after task completion

`Context.wrap()` handles activating and restoring `Context` within the wrapper's scope. If you write a manual wrapper, place `close()` inside `finally` (or use `try-with-resources`):

~~~java
Context captured = Context.current();

executor.execute(() -> {
    try (Scope scope = captured.makeCurrent()) {
        processBackgroundJob();
    }
});
~~~

`try-with-resources` guarantees that `Scope` closes whether `processBackgroundJob()` finishes normally, returns early, or throws an exception. When `Scope` closes, the worker's previous `Context` is restored.

Do not write code that only closes `Scope` on the happy path:

~~~java
// Unsafe: an exception can leave Scope unclosed.
Scope scope = captured.makeCurrent();
processBackgroundJob();
scope.close();
~~~

Do not pass a `Scope` from the submitting thread to a worker to close later. A `Scope` represents an activation on the thread that created it. Pass `Context`, and let the worker call `makeCurrent()` and close its own `Scope` on the worker itself.

Restoration also does not mean resetting `Context` to `Context.root()` after every task. The worker may already be managed by a framework or executor with a valid prior `Context` before the task ran. Closing `Scope` properly restores that exact previous `Context` rather than imposing an empty one.

## Why Context.wrap() cannot fix a previously leaked Scope

Suppose an earlier task forgot to close its `Scope`, leaving `Context` A on the worker. A new task is wrapped with `Context` B. When it runs, the wrapper activates B; when it finishes, the wrapper restores the pre-wrapper `Context`, which is the leaked `Context` A. The wrapper did its job correctly, yet it cannot know whether A was valid state or a bug from a prior task.

This implies:

- A wrapper protects the boundary of the wrapped task.
- A wrapper does not automatically detect and scrub pre-existing leaked `Context`s.
- Manual code inside tasks must still close any `Scope`s it opens.
- You should test `Context` before and after tasks on the same worker to catch dirty baseline state.

Do not use `Context.root()` as a blanket cleanup on workers. That can erase legitimate framework-established `Context`s and break traces. Find the unclosed `Scope` or mis-timed wrapper and fix it at the source.

## Integrating with Spring ThreadPoolTaskExecutor and @Async

Spring provides `TaskDecorator` to wrap a `Runnable` before the executor runs it. You can use a decorator to capture `Context` when a task is handed to the executor:

~~~java
@Configuration
public class AsyncConfiguration {

    @Bean
    public ThreadPoolTaskExecutor applicationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(task -> Context.current().wrap(task));
        executor.initialize();
        return executor;
    }
}
~~~

`TaskDecorator` is invoked when Spring prepares the task for the executor. Calling `Context.current()` inside `decorate()` captures the submitting thread's `Context`, and the wrapper activates and restores `Context` when the task runs on the worker.

An `@Async` method can reference the configured executor:

~~~java
@Async("applicationExecutor")
public CompletableFuture<Void> rebuildSearchIndex(String tenantId) {
    searchIndexService.rebuild(tenantId);
    return CompletableFuture.completedFuture(null);
}
~~~

The executor name in `@Async` must match the configured bean or the executor selected by `AsyncConfigurer`. If a project defines multiple executors, configure `TaskDecorator` on every executor that requires `Context` propagation. Do not assume executors created by libraries or frameworks automatically apply this decorator.

The Java Agent or Spring Boot instrumentation may already include context propagation for certain executors/frameworks. Before adding a `TaskDecorator`, determine what mechanism is currently active to avoid redundant double-wrapping. Unintentional double-wrapping increases complexity and makes it harder to tell which layer captures `Context`; verify actual behavior rather than layering wrappers speculatively.

## CompletableFuture and callbacks

`CompletableFuture` can execute callbacks on whichever thread completes the future or on a specified executor. Because callbacks do not necessarily run on the submitting thread, `Context` must be propagated for each asynchronous processing step.

For the initial task:

~~~java
Context captured = Context.current();

CompletableFuture<Void> result = CompletableFuture.runAsync(
    captured.wrap(() -> invoiceService.generate()),
    executor
);
~~~

For downstream callbacks, you can re-activate the captured `Context`:

~~~java
Context captured = Context.current();

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return orderService.load(orderId);
        }
    }, executor);

CompletableFuture<Invoice> invoiceFuture = orderFuture.thenApplyAsync(order -> {
    try (Scope scope = captured.makeCurrent()) {
        return invoiceService.create(order);
    }
}, executor);
~~~

The second snippet demonstrates activating `Context` inside callbacks. In real applications, also pass `Context` to the initial `supplyAsync` task when loading the order should continue the request trace. Capture once at the workflow start and reuse that `Context` across callbacks belonging to the workflow.

Callbacks without the `Async` suffix may run directly on the calling thread or the stage-completing thread. If a callback creates spans or emits logs that require `Context`, wrap the callback or open a `Scope` from the captured `Context` right inside the callback. Do not rely on a callback happening to run on a thread with the right `Context` during a single test run.

When a future completes exceptionally, the `Scope` in the wrapper or `try-with-resources` must still close. If a callback converts an exception into a fallback result, the callback's span should reflect the actual operation meaning; do not automatically mark the entire workflow as failed if the error was recovered according to business logic.

## ScheduledExecutorService and periodic tasks

Periodic tasks generally do not belong to a single request. If you use a wrapper that captures a request's `Context` at schedule registration time and retain that wrapper across all runs, every execution may inherit that same stale `Context` for the life of the schedule.

For example, a cache refresh task running every minute should usually have its own per-run job `Context`, or a fresh root span per execution:

~~~java
ScheduledExecutorService scheduler =
    Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("refresh-cache")
        .setNoParent()
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Cache refresh failed");
        throw error;
    } finally {
        span.end();
    }
}, 0, 1, TimeUnit.MINUTES);
~~~

This illustrates request-independent periodic work. In production, handle exceptions so a single failed run does not inadvertently halt the schedule per `ScheduledExecutorService` policy, and manage scheduler shutdown. If a periodic task needs an administrative or tenant-specific `Context`, construct the appropriate `Context` for each run rather than reusing the `Context` of whichever request registered the schedule.

If using `Context.taskWrapping()` with `ScheduledExecutorService`, check the overloads and behavior of your API version. For periodic tasks, `Context` is often captured when the schedule is registered and reused across executions; this may be undesirable if the initial `Context` belonged to a request. Explicitly choose the `Context` for each execution.

## Rejection, cancellation, and exceptions

A context wrapper activates `Context` only when the task actually begins running. Several cases need distinct handling:

| Scenario | Context-related behavior | What the application should do |
|---|---|---|
| Task runs and completes normally | Wrapper activates `Context`, then restores it when task ends | Ensure internal `Scope`s and spans are closed |
| Task throws an exception | Wrapper still restores `Context` as the exception leaves the task | Handle exception per executor/future contract; record span error if appropriate |
| Task is rejected by executor before running | Task's `Context` was never activated on a worker | Handle `RejectedExecutionException` and do not hold a `Scope` open waiting for the task |
| Task is cancelled before starting | Wrapper may never execute | Finalize workflow/span state according to cancellation policy |
| Task is interrupted while running | `finally` and `try-with-resources` still run in normal control flow | Ensure cleanup does not swallow interrupt and ends the span properly |

Do not open a `Scope` on the submitting thread and hold it open until the `Future` finishes. If submission is rejected or the future is cancelled before running, that `Scope` might never close in the right place. Capture `Context` as immutable data; let the wrapper open `Scope` only when the task starts executing.

If a running task is interrupted, do not arbitrarily discard the interrupt state. Clean up `Context` and end the span, then preserve or restore the interrupt flag according to application policy. Context propagation does not replace Java's cancellation mechanism.

## Testing Context restoration with a single worker thread

Testing with a single-thread executor ensures consecutive tasks run on the same worker. You can create a custom `ContextKey` to observe values before, during, and after each task:

~~~java
private static final ContextKey<String> JOB_ID =
    ContextKey.named("app.job_id");

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    String initial = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context jobA = Context.current().with(JOB_ID, "job-A");
    String seenByA = executor.submit(
        jobA.wrap(() -> Context.current().get(JOB_ID))
    ).get();

    String afterA = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context jobB = Context.current().with(JOB_ID, "job-B");
    String seenByB = executor.submit(
        jobB.wrap(() -> Context.current().get(JOB_ID))
    ).get();

    String afterB = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    // Expected:
    // initial == null
    // seenByA == "job-A"
    // afterA == initial
    // seenByB == "job-B"
    // afterB == initial
} finally {
    executor.shutdown();
}
~~~

This test verifies both propagation and restoration. Checking only `seenByA` can pass even if `Context` leaks after the task. Reading `afterA` and `afterB` verifies that the worker returns to its initial state before picking up the next task.

Also add a test where the task throws an exception:

~~~java
ExecutorService failureExecutor = Executors.newSingleThreadExecutor();
try {
    String baseline = failureExecutor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context job = Context.current().with(JOB_ID, "job-failure");
    Future<?> failed = failureExecutor.submit(job.wrap(() -> {
        throw new IllegalStateException("expected failure");
    }));

    try {
        failed.get();
    } catch (ExecutionException expected) {
        // Confirm cause is IllegalStateException.
    }

    String afterFailure = failureExecutor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    // afterFailure must equal baseline.
} finally {
    failureExecutor.shutdown();
}
~~~

The test must use the same executor so the subsequent read runs on the worker that executed the failing task. In a complete test suite, verify that the exception does not prevent the wrapper from restoring `Context` and that the executor continues processing subsequent tasks.

## Diagnosing leaked Context in production

When suspecting that a previous request's `Context` appears in a later task, inspect:

1. **Worker thread:** log the thread name alongside trace ID/span ID at task start and end; do not dump full `Context` or baggage.
2. **Capture point:** verify `Context.current()` is read on the submitting thread while the request `Context` is still accurate.
3. **Activation point:** verify the wrapper or `Scope` is created on the worker for the task's actual `Context`.
4. **Restoration point:** check that all exit paths pass through `finally` or wrapper cleanup.
5. **Manual Scopes:** look for `makeCurrent()` inside tasks missing `close()`, closing out of order, or closing on another thread.
6. **Executor wrappers:** determine whether a wrapper captures once at initialization or per submission.
7. **Framework integration:** verify whether Java Agent, Spring `TaskDecorator`, `@Async`, Reactor, or other instrumentation already propagates `Context`.
8. **Subsequent tasks:** on the same worker, read `Context.current()` before activating a new `Context` to detect a dirty baseline.

OpenTelemetry Java's strict context checking can help catch several `Scope` bugs such as unclosed scopes, out-of-order closing, or closing on a different thread. Enable it in tests or development environments if supported by your version. It is a tool for detecting `Scope` lifecycle bugs; it does not replace testing propagation and restoration across multiple tasks on the same worker.

## Common design mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Reading `Context.current()` inside `Runnable` without capturing on submitting thread | Picks up worker's `Context`, not the submitting request's | Capture before submit and wrap the task |
| Creating `Context.current().wrap(executor)` once at startup | All tasks may use startup `Context` | Use `Context.taskWrapping(executor)` or wrap individual tasks |
| Forgetting to close `Scope` in a task | `Context` leaks to next task on worker | Use `try-with-resources` or `finally` |
| Passing `Scope` to another thread to close | Fails to restore opening thread's `ContextStorage` | Pass `Context` and open `Scope` on the receiving thread |
| Holding request `Scope` open while awaiting `Future` | Submitting thread retains `Context` too long or leaks to other work | Close `Scope` after submit; callbacks activate captured `Context` themselves |
| Using request `Context` for periodic tasks | Background job inherits old trace across runs | Create a separate `Context`/span per execution |
| Testing only that the task sees the right `Context` | Misses post-task `Context` leaks | Check baseline on the same worker after task finishes |
| Intentionally or unintentionally multi-wrapping executors | Hard to tell capture timing and which layer restores | Choose one clear propagation mechanism |

## Checklist for implementing thread pools with Context propagation

- Capture `Context` on the submitting thread before leaving the request or workflow scope.
- Choose `Context.wrap(task)` or `Context.taskWrapping(executor)` according to usage scope.
- Do not create a fixed executor wrapper from a request's `Context` and share it across requests.
- Ensure every worker task activates the right `Context` and restores the prior `Context` on completion.
- Use `try-with-resources` for every `Scope` opened manually by application code.
- Never pass `Scope` across executors, `Future`s, schedulers, or callbacks.
- Give spans created by tasks their own lifecycle and end them in `finally`.
- For `@Async`, configure `TaskDecorator` on the right executor and check existing integrations.
- For `CompletableFuture`, propagate `Context` for every callback requiring correlation.
- For periodic tasks, choose a dedicated `Context` per run; do not retain the scheduling request's `Context`.
- Handle rejection, exceptions, cancellation, and interrupts while guaranteeing cleanup.
- Test on a single-thread executor, including checking `Context` baseline after both success and failure.
- Monitor trace ID, span ID, and thread name without exposing sensitive data.

Thread pools merely reuse threads; they do not inherently understand request or trace boundaries. Applications must capture `Context` on submission, activate it while the worker executes, and restore the prior state once the task finishes. `Context.wrap()` and `Context.taskWrapping()` automate activation and restoration, while manual `Scope`s must still be closed in proper scope. By testing both in-task values and post-task `Context` on the same worker thread, engineering teams can verify both core requirements: tasks receive their proper context and do not leak it to subsequent tasks.
