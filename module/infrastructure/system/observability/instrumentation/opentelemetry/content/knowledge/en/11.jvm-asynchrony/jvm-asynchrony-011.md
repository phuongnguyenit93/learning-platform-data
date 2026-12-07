# Task Cancellation, Timeouts, and Work Still Running

In a Java/Spring Boot application, a request may dispatch work to an `ExecutorService`, `CompletableFuture`, scheduler, or background processing system. The initial request may time out or be cancelled by the client while the background task continues running. These are two separate lifecycles: **the caller stopping waiting** does not mean **the worker has stopped**.

Clearly distinguishing timeouts, cancellation, and actual execution prevents holding resources too long, misreporting business outcomes, and ending OpenTelemetry spans before work truly finishes. Each layer needs matching policies for deadlines, cancellation signals, interrupt handling, and telemetry.

## 1. Three distinct concepts

- **Timeout** bounds how long one party is willing to wait for a result. Upon expiration, the caller may receive a `TimeoutException`, fallback, or corresponding error. A timeout by itself does not ensure running code stops.
- **Cancellation** is a request to abort work. An API may mark a future as cancelled or send an interrupt signal to the executing thread. The worker must cooperate to handle that signal.
- **Task termination** is the moment worker code actually stops running, finishes cleanup, and stops producing new side effects.

```mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Executor
    participant W as Worker task
    R->>E: Submit task
    E->>W: Start task
    R->>R: Wait with timeout
    Note over R: Timeout: caller stops waiting
    R->>E: Request cancellation / interrupt
    Note over W: Worker may still be running
    W->>W: Check interrupt, cleanup
    W-->>E: Task actually terminates
```

A task can finish before timeout, get cancelled before starting, stop upon receiving an interrupt, or keep running because it never checks cancellation signals. Therefore, a log saying "future cancelled" is not enough to prove worker resources were released.

## 2. `Future.get(timeout)` only limits wait time

With `Future`, `get(timeout, unit)` waits for at most the specified duration. If it expires, it throws `TimeoutException`; this call does not automatically invoke `cancel()` or interrupt the worker.

```java
Future<Report> future = executor.submit(this::generateReport);

try {
    Report report = future.get(2, TimeUnit.SECONDS);
    return report;
} catch (TimeoutException timeout) {
    // Caller timed out waiting.
    // Worker may still continue running.
    throw new ReportTimeoutException(timeout);
}
```

If policy requires cancelling the work when the caller times out, request cancellation explicitly:

```java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    boolean cancellationAccepted = future.cancel(true);
    // true means the Future transitioned to cancelled state;
    // it does not prove the worker ended right here.
    throw new ReportTimeoutException(timeout);
}
```

With `FutureTask` or standard executor implementations, `cancel(true)` attempts to interrupt the running thread. If the task has not started yet, it can be cancelled before execution. If the task is already running, whether it stops depends on whether worker code and the libraries it calls respond to interrupts.

The return value of `cancel` indicates the `Future`'s state transition, not confirmation that all side effects ceased. `isCancelled()` and `isDone()` likewise describe `Future` state; they do not replace observing the worker's real lifecycle.

## 3. `CompletableFuture` has different semantics from an active `Future`

`CompletableFuture.orTimeout(...)` completes the `CompletableFuture` with a `TimeoutException` if the result is not ready within the specified time. `completeOnTimeout(...)` completes it with a fallback value. Both APIs govern the outcome observed by the caller; they provide no guarantee that the background computation has stopped.

```java
CompletableFuture<Report> result = CompletableFuture.supplyAsync(
        this::generateReport,
        executor);

result.orTimeout(2, TimeUnit.SECONDS)
        .exceptionally(error -> {
            // Caller sees TimeoutException or another error.
            // The supplier may still keep running in the executor.
            return null;
        });
```

Calling `cancel(true)` on a `CompletableFuture` also does not interrupt the thread running the supplier. `CompletableFuture` does not use the `mayInterruptIfRunning` parameter to control computation the way `FutureTask` does. If background computation must be cancelled, the application must retain a handle to the actual executing task or pass a cancellation signal/token checked by the worker.

A common pattern is separating two handles: `CompletableFuture` represents the result for the caller, while a `Future<?>` or cancellation token represents authority to stop the background work. Connect their states with an explicit policy instead of assuming exceptional completion of the result future halts the executor task automatically.

## 4. Interrupts are a cooperative signal

Java does not force a thread to stop immediately upon receiving an interrupt. `Thread.interrupt()` sets the interrupt flag or wakes up supported blocking operations. The worker must check and react appropriately.

Common cases:

- `Thread.sleep`, `Object.wait`, and several blocking operations throw `InterruptedException` when interrupted; throwing the exception usually clears the interrupt flag.
- CPU-bound code must proactively check `Thread.currentThread().isInterrupted()` at safe points.
- Some I/O libraries or native calls may not respond immediately; check the specific API's contract.
- If a worker catches `InterruptedException` and ignores it, the task may keep running even though the caller requested cancellation.

Example of a worker processing in chunks and honoring interrupts:

```java
public void rebuildIndex() {
    for (Partition partition : partitions) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Index rebuild interrupted");
        }

        rebuildPartition(partition);
    }
}
```

With blocking operations:

```java
try {
    waitForRemoteSignal();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
```

Restoring the interrupt flag before exiting lets higher call layers detect the signal. If a method can declare `throws InterruptedException`, propagating the exception is often preferable to arbitrary conversion. Never catch `InterruptedException` and continue looping as if nothing happened.

## 5. Cancellation is not rollback

Cancelling a task does not automatically undo what the task has already done. The worker may have persisted partial data, sent a request to another service, or published messages before receiving the interrupt. Stopping a thread does not guarantee distributed transactions roll back.

For work with side effects, design additional safeguards:

- **Idempotency**: re-running the same request produces no unintended duplicate effects.
- **Checkpoint**: persist progress so you know which portion already completed.
- **Compensation**: run compensating actions if business rules allow and state must be reverted.
- **Transactional boundary**: keep updates atomic within system-supported transaction scopes.
- **Cancellation point**: check cancellation signals at safe boundaries rather than interrupting mid-update in an inconsistent state.

Do not use interrupts as a mechanism for atomicity. Cancellation is an execution-control signal; data correctness must still be guaranteed by transactional and business design.

## 6. Timeouts, deadlines, and time budgets

A timeout typically caps one specific operation, such as waiting on a future for at most two seconds. A **deadline** represents the absolute point in time by which an entire request or workflow is permitted to finish. A request may call multiple services; if each service sets a fresh timeout exceeding the remaining time, total latency can overrun the caller's budget.

Example: a request has a 3-second budget, spending 1 second at the gateway and 1 second in service A. Service B has roughly 1 second left and should not start a fresh 3-second timeout.

Best practices:

1. Establish the deadline or budget at the request ingress.
2. Compute remaining time before each downstream call.
3. Reserve part of the budget for response handling and cleanup.
4. When the deadline expires, emit cancellation signals to cancellable tasks.
5. Track which workers stopped and which kept running past the deadline.

Use a monotonic clock like `System.nanoTime()` to measure elapsed time within the same process; avoid `System.currentTimeMillis()` for durations because wall-clock time can jump. When propagating deadlines over the network, use protocol deadline mechanisms or clearly defined application metadata, and recompute remaining budget at the receiver.

W3C Trace Context only propagates tracing identifiers and state; it does not define deadlines or cancellation tokens. OpenTelemetry `Context` also does not automatically cancel tasks when a span ends. Deadlines and cancellation must be managed by execution APIs or business protocols, while trace context observes that execution flow.

## 7. Designing cancellation for ExecutorService

A worker can receive context to continue a trace while still needing its own cancellation handling. The example below shows wrapping a task with OpenTelemetry `Context` and honoring interrupts:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Future<?> submitReport(ExecutorService executor, Tracer tracer) {
    Context parentContext = Context.current();

    return executor.submit(parentContext.wrap(() -> {
        Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
        try (Scope scope = taskSpan.makeCurrent()) {
            generateInChunks();
        } catch (CancellationException cancelled) {
            if (taskSpan.isRecording()) {
                taskSpan.addEvent("task.cancelled");
            }
            throw cancelled;
        } catch (RuntimeException failure) {
            taskSpan.recordException(failure);
            taskSpan.setStatus(StatusCode.ERROR);
            throw failure;
        } finally {
            taskSpan.end();
        }
    }));
}
```

`parentContext.wrap(...)` activates the captured context when the task runs and restores the executor thread's prior context afterward. The `report.generate` span is created inside the worker so its duration reflects real execution time. When the task throws `CancellationException`, the span still ends in `finally`.

This example assumes `generateInChunks()` checks interrupts or converts interrupts into cancellation. If it ignores interrupts and keeps running, the task span also stays open until the method actually exits. The caller may have timed out earlier; these two timestamps must be observed independently.

If a task is detached from the request and can outlive it, consider starting a separate root span and adding a link to the initiating span rather than keeping a parent-child tree spanning multiple independent phases. If the task is a logical subtask awaited by the request, a child span usually models the relationship better. Choose based on business semantics and true lifecycles.

## 8. Designing cancellation for CompletableFuture

With `CompletableFuture`, retain a separate handle controlling computation if you need to halt the worker. A simple pattern submits work to an executor to obtain a `Future<?>` while completing a `CompletableFuture` for the caller:

```java
CompletableFuture<Report> result = new CompletableFuture<>();

Future<?> worker = executor.submit(() -> {
    try {
        Report report = generateReportInterruptibly();
        result.complete(report);
    } catch (CancellationException cancelled) {
        result.cancel(false);
    } catch (RuntimeException | Error failure) {
        result.completeExceptionally(failure);
        throw failure;
    }
});

result.orTimeout(2, TimeUnit.SECONDS)
        .whenComplete((value, error) -> {
            Throwable cause = error;
            while (cause instanceof CompletionException && cause.getCause() != null) {
                cause = cause.getCause();
            }
            if (cause instanceof TimeoutException) {
                worker.cancel(true);
            }
        });
```

This pattern illustrates managing two handles; production code also needs to handle submission errors and races between task completion and timeout. `orTimeout` has been available since Java 9. With `whenComplete`, timeout errors may be wrapped inside `CompletionException`; the example unwraps the cause before checking the error type.

The core takeaway remains: `orTimeout` controls the outcome received by the caller; `worker.cancel(true)` sends the interrupt request to the executing task. The worker must cooperate to stop.

## 9. Work still running after the request ends

Some tasks are designed to live independently of the request—such as generating reports, sending emails, syncing data, or processing messages. Do not hold a request thread or request `Scope` open just to wait on background tasks.

Appropriate modeling usually looks like:

- The request span records receiving and scheduling the work.
- The worker span records actual execution.
- If the worker is a subtask whose result the request awaits, use parent context to create a child span.
- If the worker is a detached workflow that may run long after the request, create a separate span with a link to the source context, or propagate message context per the messaging model.
- The worker span ends only when the worker truly completes, fails, or stops due to cancellation.

Never use `Span.end()` or closing a `Scope` as a mechanism to cancel a worker. `Scope` only manages a thread's active `Context`; `Span` only records an operation's lifecycle. Cancellation signals must flow through `Future`, interrupts, tokens, or work-control APIs.

## 10. Recording timeouts and cancellation with OpenTelemetry

Telemetry should distinguish two separate events: when the caller stopped waiting and when the worker actually stopped. Use clearly named events or attributes, avoiding recording an event on every single interrupt check.

Useful milestone examples:

- `task.cancel_requested`: the system issued a cancellation request.
- `task.cancel_observed`: the worker observed the cancellation signal.
- `task.completed_after_timeout`: the worker finished after the caller timed out.
- `task.cleanup.completed`: the worker finished cleanup.

These names are illustrative custom instrumentation examples; if your project follows internal conventions or applicable semantic conventions, follow your agreed naming. You can record `task.cancelled=true` or a small-enum `task.outcome`. Avoid putting high-cardinality task IDs or request IDs into metric attributes.

### When to set span status to ERROR?

Not every cancellation is an error. For example, a user navigating away and cancelling a request may be a normal outcome under the contract. Conversely, a dependency timeout causing a business operation to fail may warrant marking the relevant span `ERROR`.

- The caller span can record a timeout as an error if the caller failed to get a result on time per contract.
- The worker span should reflect its real outcome: cancelled, completed late, or failed.
- Set `StatusCode.ERROR` only when the operation's outcome is genuinely considered a failure; intentional cancellation may only need an event or attribute.
- Record an exception when an exception represents a diagnosable failure; do not synthesize fake exceptions just to turn every cancellation red.

When a caller times out while a worker continues, never mark the worker span as already ended. You can record an event on the caller span at timeout time, and let the worker span record when it actually completes.

## 11. Cleanup and resource limits

Upon receiving cancellation, the worker needs a clear cleanup path:

```java
try {
    openResources();
    processWork();
} finally {
    closeResources();
}
```

For streams, files, database cursors, locks, or semaphores, use `try-with-resources` and proper `finally` blocks. Never hold locks while waiting on an operation that might never finish. If workers ignore interrupts, the executor can exhaust its thread pool even though callers already received timeouts.

Monitor operational signals such as active tasks, queue depth, oldest task age, cancellation requests, and tasks completing after timeout. Use low-cardinality metrics; traces and logs can supply detail for specific tasks during investigation.

`ExecutorService.shutdown()` stops accepting new tasks while letting already-submitted tasks finish. `shutdownNow()` attempts to stop running tasks via interrupt and returns unstarted tasks; it does not guarantee every worker stops instantaneously. Afterward, use `awaitTermination` to wait for a bounded interval and apply fallback policy if the executor has not stopped.

## 12. Diagnosing cases where timeout occurs yet workers keep running

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Caller times out yet CPU stays high | Worker continues computing without checking interrupt | Thread dumps, interrupt state, and cancellation points in loops |
| `Future` reports cancelled yet resources remain held | Cancellation state changed while worker has not exited or cleanup is running | Track actual task, thread, and cleanup completion time |
| `orTimeout` errors yet tasks remain in executor | `CompletableFuture` only completed the caller outcome | Retain separate worker handle and send cancellation signal |
| Request span ended while worker span stays open | Task outlives request | Determine child span vs. detached span + link; track worker lifecycle |
| Thread pool gradually exhausts | Non-interruptible blocking task or ignored interrupt | Thread dumps, queue depth, task age, and I/O client contract |
| Work runs twice after retry | Cancellation did not roll back earlier side effects | Check idempotency keys, checkpoints, and compensation |
| Trace shows task ended right at caller timeout despite worker running | Span bound to future/caller instead of worker lifecycle | Create span in worker and end when worker actually exits |

When investigating, compare at least four timestamps: submission, caller timeout, cancellation request, and worker termination. The interval between timeout and worker termination reveals how long the system keeps consuming resources after the caller gave up waiting.

## Design checklist

- [ ] Distinguish caller timeout from actual worker termination.
- [ ] Do not assume `Future.get(timeout)` cancels the task automatically.
- [ ] Understand that `CompletableFuture.orTimeout` and `completeOnTimeout` do not guarantee stopping the supplier.
- [ ] Retain a handle or cancellation token for background computation if it must be stopped.
- [ ] Have workers check interrupts at safe points and never swallow `InterruptedException`.
- [ ] Implement cleanup, idempotency, checkpoints, or compensation for side effects as needed.
- [ ] Propagate deadlines/budgets across downstream calls instead of resetting timeouts at every hop.
- [ ] Do not confuse W3C Trace Context with deadline or cancellation propagation.
- [ ] Scope spans to the worker's real lifecycle; do not end spans merely because the caller timed out.
- [ ] Choose child spans or span links according to the true relationship between request and background task.
- [ ] Record cancellation requested, cancellation observed, and worker termination separately.
- [ ] Monitor task age, queue depth, and workers still running after timeout.

A timeout signals that the caller waited long enough; cancellation signals that the system requested a stop; termination confirms the worker actually stopped executing. On the JVM, cancellation is typically cooperative via interrupts or tokens. By separating these three milestones and binding spans to real work lifecycles, OpenTelemetry telemetry shows when requests timed out alongside how long background resources continued running, helping teams control latency and reliability in Java/Spring Boot applications.
