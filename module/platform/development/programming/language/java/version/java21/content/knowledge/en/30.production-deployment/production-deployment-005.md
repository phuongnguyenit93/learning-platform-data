# Graceful Shutdown with Executors, HTTP Clients, and In-Flight Tasks

Graceful shutdown is the process of stopping an application in a controlled order: stop accepting new work, give already-accepted tasks a chance to complete, close dependent resources, and switch to forced termination only when the allowed time expires. On Java 21, both `ExecutorService` and `HttpClient` expose their own lifecycle APIs; both must be coordinated because an executor finishing does not guarantee every HTTP exchange has completed.

Within the `JAVA_VERSION_JAVA21` scope, this lesson focuses on implementing production shutdown for Java 21 applications, covering platform-thread executors, virtual-thread-per-task executors, and `java.net.http.HttpClient`. All APIs used are stable in Java 21. Because the content must rely strictly on current, applicable practices, examples use `ExecutorService`, `HttpClient`, and standard interruption rather than deprecated thread-stopping mechanisms.

## Goals of Graceful Shutdown

When a process receives a stop signal from an orchestrator, service manager, or operator, the application often has multiple types of concurrent work in progress:

- Inbound requests currently being processed.
- Tasks submitted to an `ExecutorService` that are queued or actively running.
- Outbound HTTP requests sent via `HttpClient.send()` or `sendAsync()`.
- Asynchronous callbacks that may submit additional tasks or invoke other services.
- Resources that must be closed, such as response body streams, database connections, files, and application-owned executors.

A sound shutdown needs an overall deadline fitting the stop budget of the deployment platform. Waiting indefinitely risks the process being killed before cleanup completes. Stopping immediately can fail in-flight requests and leave side effects on remote systems in an uncertain state.

A common sequence is:

```text
Receive stop signal
       |
       v
Stop accepting new requests / messages
       |
       v
Stop schedulers and task producers
       |
       v
ExecutorService.shutdown()
       |
       +---- timeout expired ----> shutdownNow() + interrupt tasks
       |                                 |
       v                                 v
Wait for tasks and workflows <---- wait during force window
       |
       v
HttpClient.shutdown()
       |
       +---- timeout expired ----> HttpClient.shutdownNow()
       |
       v
awaitTermination() / verify state
       |
       v
Record outcome and exit process
```

The exact order must account for dependencies between tasks and the HTTP client. If running tasks still need to issue HTTP requests, do not close the client before stopping those producers. If HTTP callbacks still need the executor to process responses, keep the executor alive until those callbacks or workflows complete.

## Comparing ExecutorService and HttpClient Lifecycles

The two APIs share similar method names but manage different kinds of work:

| API | `ExecutorService` | `HttpClient` in Java 21 |
| --- | --- | --- |
| `shutdown()` | Stops accepting new tasks; already-submitted tasks continue executing | Stops accepting new requests; already-submitted exchanges are allowed to complete |
| `shutdownNow()` | Attempts to interrupt running tasks and returns unstarted tasks | Attempts to abort active exchanges and stop processing pending exchanges |
| `awaitTermination(...)` | Waits for the executor to terminate within a timeout | Waits for the client to terminate within a `Duration` |
| `isTerminated()` | Checks whether the executor has terminated | Checks whether the client has terminated |
| `close()` | Orderly shutdown waiting for tasks to finish | Orderly shutdown waiting for exchanges to finish; interruption escalates shutdown per the `HttpClient` contract |

`ExecutorService.shutdownNow()` returns a `List<Runnable>` of tasks that had not started. It does not return running tasks and does not guarantee running tasks will stop. `HttpClient.shutdownNow()` returns no task list; it requests cancellation of exchanges on a best-effort basis according to the implementation.

`ExecutorService` exposes `isShutdown()` to check whether shutdown was initiated. `HttpClient` does not provide `isShutdown()`; for the client, `isTerminated()` only tells you it has finished completely. A client that received `shutdown()` but still has running exchanges is not yet terminated.

## Stop Ingress and Work Producers First

Calling `executor.shutdown()` does not automatically stop an HTTP server, message consumer, scheduler, or external callbacks. Those components may keep submitting tasks and receive `RejectedExecutionException` once the executor closes.

When initiating shutdown:

1. Mark the service as stopping so health/readiness endpoints stop advertising capacity for new traffic.
2. Stop accepting inbound requests or drain the instance from the load balancer using the platform mechanism.
3. Stop schedulers, polling loops, message consumers, and producers capable of creating new tasks.
4. Wait for or reject new inbound requests according to server policy; only then begin draining the executor.
5. Track active request/task counts to verify the system has genuinely stopped taking new work.

Do not rely solely on a boolean flag in the application if schedulers or callbacks can still submit tasks. Every work producer must be closed or coordinated through a shared lifecycle coordinator.

## Using shutdown and awaitTermination for Executors

`shutdown()` is the first step when giving submitted tasks a chance to complete:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

ExecutorService workers = Executors.newFixedThreadPool(8);

// After stopping ingress and all task producers:
workers.shutdown();

if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
    workers.shutdownNow();

    if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
        System.err.println("Executor still has tasks after force window");
    }
}
```

`awaitTermination()` waits only after shutdown has been initiated. It returns `true` if the executor terminated before the timeout expired and `false` if the timeout elapsed first. If the coordinating thread is interrupted, it throws `InterruptedException`.

`shutdownNow()` attempts to stop running tasks via interruption and returns unstarted tasks. Tasks must cooperate with interruption to terminate cleanly. A task calling non-interruptible APIs or deliberately ignoring interrupts may keep running after `shutdownNow()`.

## Writing Tasks That Can Stop Safely

Long-running tasks should check for interruption at safe stopping points and clean up resources in `finally` or try-with-resources:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ImportTask implements Runnable {
    private final AtomicBoolean stopped;

    ImportTask(AtomicBoolean stopped) {
        this.stopped = stopped;
    }

    @Override
    public void run() {
        try (var input = openInput(); var output = openOutput()) {
            while (!stopped.get() && !Thread.currentThread().isInterrupted()) {
                var batch = readNextBatch(input);
                if (batch.isEmpty()) {
                    break;
                }
                writeBatch(output, batch);
            }
        } catch (InterruptedException e) {
            // If this layer cannot propagate the exception, restore interrupt status.
            Thread.currentThread().interrupt();
        } catch (IOException e) {
            reportImportFailure(e);
        }
    }

    // Helper methods representing application I/O and business APIs.
}
```

This example assumes the I/O helpers may throw `IOException` or `InterruptedException` matching their actual signatures. In production code, if the calling method can declare `InterruptedException`, propagating it usually lets upper layers decide how to stop. If you must catch it at a `Runnable` boundary, restore the interrupt status after cleanup.

Never catch `InterruptedException` and swallow it. When `InterruptedException` is thrown, the interrupt flag is typically cleared; if you do not propagate it, call `Thread.currentThread().interrupt()` to preserve the signal for higher layers. Avoid `Thread.stop()` or unsafe forced thread-termination mechanisms.

## Cancelling Futures and Unstarted Tasks

If the application uses `submit()`, retain the `Future` when you need to cancel tasks or inspect results:

```java
Future<?> importFuture = workers.submit(new ImportTask(stopped));

// When shutdown policy requires cancelling a specific task:
boolean cancellationRequested = importFuture.cancel(true);
```

`cancel(true)` requests interrupting the thread executing the task if it has already started. It does not guarantee the task has finished cleanup or completely stopped when the call returns. `isCancelled()` and `isDone()` describe the `Future` state; they do not replace checking whether the executor has terminated.

For queued tasks, `shutdownNow()` returns the unstarted `Runnable`s. If they are `Future` instances—such as wrappers created by `submit()`—the application can mark them cancelled:

```java
import java.util.List;
import java.util.concurrent.Future;

List<Runnable> neverStarted = workers.shutdownNow();
for (Runnable task : neverStarted) {
    if (task instanceof Future<?> future) {
        future.cancel(false);
    }
}
```

Not every `Runnable` is a `Future`, especially tasks submitted via `execute()`. If the application needs to know exactly which tasks were cancelled or never ran, maintain an explicit task/`Future` registry at the application layer and update statuses explicitly.

## Using HttpClient to Drain HTTP Exchanges

Java 21 adds lifecycle APIs to `HttpClient`. Once all components that can originate new requests have stopped, call `shutdown()` so the client stops accepting new requests and allows submitted exchanges to finish:

```java
import java.net.http.HttpClient;
import java.time.Duration;

static boolean stopHttpClient(HttpClient client) throws InterruptedException {
    client.shutdown();

    if (client.awaitTermination(Duration.ofSeconds(10))) {
        return true;
    }

    client.shutdownNow();
    return client.awaitTermination(Duration.ofSeconds(2));
}
```

`awaitTermination(Duration)` returns `true` if the client terminated within the deadline and `false` if the wait timed out. It can throw `InterruptedException` if the coordinating thread is interrupted. `shutdownNow()` is only a best-effort request for active exchanges; it does not roll back actions already performed by the server.

For requests with side effects such as payments, order creation, or data updates, failing to receive a response does not prove the server did not execute the operation. Use idempotency keys, business state tracking, and reconciliation mechanisms to handle uncertain outcomes.

## Distinguishing Task Completion from HTTP Exchange Completion

An executor task may call `sendAsync()` and return immediately:

```java
workers.submit(() -> {
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenAccept(this::processResponse);
});
```

In this example, the `workers` task can finish right after registering the callback while the HTTP exchange is still in flight. Therefore:

- `workers.awaitTermination(...) == true` only confirms executor tasks have ended.
- It does not confirm that `CompletableFuture`s created by `HttpClient` have completed.
- `client.awaitTermination(...) == true` confirms operations managed by the client have ended.
- If a callback uses `thenApplyAsync(..., workers)` or submits follow-up tasks to the executor, the executor must remain alive until that callback completes.

For asynchronous workflows, track a future representing the entire workflow rather than only the initial submission future. For example:

```java
CompletableFuture<Result> workflow = client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(this::parseResponse, workers)
        .thenApplyAsync(this::updateApplicationState, workers);

inFlightWorkflows.add(workflow);
workflow.whenComplete((result, error) -> inFlightWorkflows.remove(workflow));
```

When stopping ingress, stop creating new workflows and wait for the `inFlightWorkflows` registry to drain within the configured deadline. This keeps the executor alive for async callbacks that depend on it. Only after workflows complete or are cancelled per policy should you shut down the executor and `HttpClient` according to their actual dependencies.

Do not call `CompletableFuture.allOf(...)` on an unsynchronized snapshot while producers can still add new futures. The registry needs a mechanism to close admission of new work before taking the set of futures to drain.

## Coordinating an Overall Deadline

Each phase needs a share of the shutdown budget. Use `System.nanoTime()` to compute remaining time because it is a monotonic clock unaffected by system clock adjustments. Do not sum independent timeouts without realizing the total could exceed the orchestrator's stop budget.

The example below allocates roughly one-third of the deadline to graceful executor drain, one-third to the executor force window, one-sixth to graceful HTTP client drain, and the remainder to the client force window. These ratios are illustrative only; tune them to your SLOs and platform termination grace period.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

record ShutdownReport(
        boolean executorTerminated,
        boolean httpClientTerminated,
        int queuedTasksCancelled) {}

static boolean awaitExecutorUntil(ExecutorService executor, long deadlineNanos)
        throws InterruptedException {
    if (executor.isTerminated()) {
        return true;
    }
    long remaining = deadlineNanos - System.nanoTime();
    return remaining > 0
            && executor.awaitTermination(remaining, TimeUnit.NANOSECONDS);
}

static boolean awaitClientUntil(HttpClient client, long deadlineNanos)
        throws InterruptedException {
    if (client.isTerminated()) {
        return true;
    }
    long remaining = deadlineNanos - System.nanoTime();
    return remaining > 0
            && client.awaitTermination(Duration.ofNanos(remaining));
}

static ShutdownReport shutdownRuntime(
        ExecutorService workers, HttpClient client, Duration totalBudget) {
    long started = System.nanoTime();
    long budgetNanos = totalBudget.toNanos();
    long deadline = started + budgetNanos;
    long executorGraceDeadline = started + budgetNanos / 3;
    long executorForceDeadline = started + (budgetNanos / 3) * 2;
    long clientGraceDeadline = started + budgetNanos - budgetNanos / 6;
    int queuedCancelled = 0;

    workers.shutdown();

    try {
        boolean executorStopped = awaitExecutorUntil(
                workers, executorGraceDeadline);

        if (!executorStopped) {
            List<Runnable> neverStarted = workers.shutdownNow();
            for (Runnable task : neverStarted) {
                if (task instanceof Future<?> future && future.cancel(false)) {
                    queuedCancelled++;
                }
            }
            executorStopped = awaitExecutorUntil(workers, executorForceDeadline);
        }

        if (!executorStopped) {
            System.err.println("Executor has not terminated; HTTP client will stop accepting new requests");
        }

        // Reach here only after producers stopped or the force deadline expired.
        client.shutdown();
        boolean clientStopped = awaitClientUntil(client, clientGraceDeadline);

        if (!clientStopped) {
            client.shutdownNow();
            clientStopped = awaitClientUntil(client, deadline);
        }

        return new ShutdownReport(
                workers.isTerminated(), client.isTerminated(), queuedCancelled);
    } catch (InterruptedException e) {
        // Coordinator was interrupted: force-stop both resources.
        workers.shutdownNow();
        client.shutdownNow();
        Thread.currentThread().interrupt();

        return new ShutdownReport(
                workers.isTerminated(), client.isTerminated(), queuedCancelled);
    }
}
```

This method assumes ingress, schedulers, and other producers were already stopped before invocation. If the executor still has tasks after its force window, the client begins shutting down and new requests from surviving tasks may be rejected; this is a deliberate choice to honor the overall deadline. The returned report reflects the actual termination state at check time rather than claiming resources finished if tasks or exchanges remain.

In real code, validate that `totalBudget` is positive and large enough for all phases. Active `Future` registries, asynchronous workflows, callbacks, and other resources must also be managed according to the application architecture. When the coordinating thread is interrupted, the example immediately invokes `shutdownNow()` and restores the interrupt status; monitoring should record if resources failed to terminate.

## Handling Interruption in the Shutdown Coordinator

The shutdown coordinator typically runs inside a shutdown hook or lifecycle management thread. If this thread is interrupted during `awaitTermination()`:

1. Log that shutdown was interrupted.
2. Call `shutdownNow()` on the executor and HTTP client per force policy.
3. Do not swallow the interrupt signal; restore the interrupt status if `InterruptedException` was caught.
4. Record the actual termination state and warn if work remains active.

Do not call `Thread.interrupted()` just to clear the interrupt flag and continue waiting indefinitely. If a final cleanup window is needed, explicitly design how interruption and deadlines interact; never discard the coordinator's stop signal.

## Try-with-resources and Resource Closing Order

Both `ExecutorService` and `HttpClient` can be used with try-with-resources in Java 21. Resources are closed in reverse declaration order. If an executor runs tasks that use an HTTP client, declare the client first and the executor second so the executor closes first:

```java
try (HttpClient client = HttpClient.newHttpClient();
     ExecutorService workers = Executors.newFixedThreadPool(8)) {

    workers.submit(() -> callRemoteService(client));
    workers.submit(() -> processAnotherTask());
}
// Closed in reverse order: workers first, then client.
```

`ExecutorService.close()` waits for submitted tasks to finish. Once `workers` closes, `HttpClient.close()` can drain any still-active HTTP exchanges initiated by those tasks. If tasks rely on async callbacks running on `workers`, ensure workflow callbacks complete before the executor closes.

If you pass an application-owned executor into `HttpClient.Builder.executor(...)`, the client may use that executor for asynchronous operations. In that case, keep the executor alive until the client finishes; the closing order must be reversed or coordinated explicitly. Do not assume `HttpClient` manages the lifecycle of every user-supplied executor.

`close()` is a concise choice for applications that can wait for completion without custom deadlines. For time-bounded production shutdowns, use explicit `shutdown()`, `awaitTermination()`, and `shutdownNow()` to control each stage. `ExecutorService.close()` waits for tasks to finish; it does not replace a timeout policy. `HttpClient.close()` waits for exchanges to finish and escalates shutdown if the waiting thread is interrupted, per the API contract.

## Virtual-Thread-Per-Task Executor

Java 21 provides an executor that runs each task on a virtual thread:

```java
try (var workers = Executors.newVirtualThreadPerTaskExecutor()) {
    workers.submit(() -> handleRequest());
    workers.submit(() -> refreshCache());
}
```

This executor still adheres to the `ExecutorService` contract: `shutdown()` stops accepting new tasks, `shutdownNow()` requests interruption of running tasks, `awaitTermination()` waits for tasks to finish, and `close()` waits for tasks to complete. Virtual threads do not make shutdown instantaneous; tasks must still respond to interruption and close their own resources.

A virtual-thread-per-task executor is not a fixed-size pool. If you need to bound database connections, outbound requests, or any finite resource, use semaphores, connection pools, or service-layer limits. Never use virtual thread counts as a concurrency cap for external resources.

## Testing Shutdown Before Deployment

A shutdown sequence should be tested as its own business flow:

| Scenario | What to verify |
| --- | --- |
| Shutdown with no tasks | Executor and client finish rapidly; termination status is accurate |
| Running tasks present | Tasks are allowed to finish within the graceful window |
| Queued tasks present | Unstarted tasks are handled per policy; tasks returned by `shutdownNow()` are recorded |
| Interrupted task | Task cleans up and does not swallow interruption |
| Active HTTP exchange | `HttpClient.shutdown()` gives submitted exchanges a chance to complete |
| New HTTP request after shutdown | Client rejects new requests; error is handled cleanly |
| `sendAsync()` with callbacks | Entire workflow is tracked without confusing task submission with exchange completion |
| Streaming response body | Body is read or closed so the exchange finishes |
| Shutdown coordinator interrupted | Both resources receive force requests and interrupt status is preserved |
| Deadline exceeded | Logs/metrics indicate which component failed to terminate before the platform kills the process |

Prefer tests using latches or barriers to precisely control when tasks start, requests reach the server, and responses are released. Avoid `Thread.sleep()` to guess state. Integration tests can use `HttpServer` on loopback with an ephemeral port to test `HttpClient` without external network dependencies.

## Observability and Operations in Production

Shutdown needs sufficient logs and metrics to identify which stage is slow:

- Timestamp when shutdown began and remaining time in the deadline.
- In-flight inbound request count when ingress stopped.
- Running, queued, and cancelled task counts.
- Active HTTP workflows/futures count.
- Remaining exchanges when `HttpClient.shutdown()` is called.
- Number of times `shutdownNow()` was invoked and count of non-terminated components.
- Reasons for task cancellation, timeouts, or interruption when determinable.

Never write access tokens, sensitive request bodies, private keys, or personal data into shutdown logs. Logs should focus on correlation IDs, work types, durations, and statuses.

The application's shutdown budget must be smaller than the grace period granted by the deployment platform. For example, if the platform gives only 30 seconds before sending a kill signal, do not design internal timeouts totaling 30 seconds plus cleanup time. Leave a margin to flush logs, close telemetry, and finish final hooks.

## Design Pitfalls to Avoid

- **Closing HttpClient before an executor that generates requests:** surviving tasks call a shut-down client and fail unexpectedly.
- **Waiting only on the executor:** `sendAsync()` may continue after the initial submitting task has returned.
- **Waiting only on HttpClient:** application tasks may keep running and issuing new requests if ingress/producers have not stopped.
- **Treating `shutdownNow` as guaranteed termination:** interruption is cooperative; tasks might not stop in time.
- **Swallowing `InterruptedException`:** loses the cancellation signal and drags out shutdown.
- **Waiting indefinitely inside a hook:** risks exceeding the orchestrator's deadline.
- **Failing to close streaming bodies:** exchanges may stay incomplete and prevent the client from terminating.
- **Confusing a cancelled `Future` with cleaned-up task state:** wait for executor termination or actual workflow completion.
- **Not tracking async callbacks:** callbacks may depend on an already-closed executor or keep submitting work after the service stopped accepting requests.
- **Conflating application-owned executors with executors passed to `HttpClient`:** closing in the wrong order can prevent callbacks or internal tasks from running.

## Adoption Workflow for Java 21 Applications

1. **Map dependencies.** Inventory ingress, schedulers, executors, callbacks, HTTP clients, and application-provided executors.
2. **Establish an overall deadline.** Choose grace and force windows that fit within the platform's termination budget.
3. **Stop accepting new work.** Remove the instance from traffic and stop consumers and schedulers.
4. **Drain active workflows.** Track both synchronous tasks and asynchronous futures/callbacks needing the executor.
5. **Shut down the executor.** Call `shutdown()`, wait via `awaitTermination()`, and only call `shutdownNow()` if the grace window expires.
6. **Handle remaining tasks.** Cancel `Future`s as needed, record unstarted tasks, and wait for the force window.
7. **Shut down `HttpClient`.** Once no valid producers remain, call `shutdown()` and wait for exchanges within the deadline.
8. **Force HTTP if needed.** Call `shutdownNow()` on timeout; do not assume the server rolls back side effects.
9. **Close resources in dependency order.** Ensure response bodies, custom executors, telemetry, and other resources close in proper sequence.
10. **Record the outcome.** Report actual termination status, remaining tasks/exchanges, and shutdown duration.

Graceful shutdown in Java 21 is a coordinated process spanning ingress, executors, tasks, callbacks, and HTTP clients. `shutdown()` gives accepted work a chance to finish; `shutdownNow()` requests early termination; `awaitTermination()` provides bounded waiting. Stop producers first, track entire asynchronous workflows, close resources in dependency order, and enforce an overall deadline so the application can exit safely within production limits.

## References

- [Oracle Java 21 API: ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java 21 API: HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java 21 API: Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Oracle Java 21 API: Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Oracle Java 21 API: Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
