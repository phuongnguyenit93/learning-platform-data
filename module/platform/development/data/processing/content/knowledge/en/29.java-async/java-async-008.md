# Timeouts, Cancellation, and Checking Still-Running Tasks

In a data processing pipeline, asynchronous tasks may read files, call enrichment APIs, write to databases, or aggregate results. Some finish in milliseconds; others can hang due to slow dependencies, locked resources, or oversized inputs. Therefore, beyond running tasks via `ExecutorService`, a program must decide **how long to wait, when to request cancellation, and how to tell whether work has genuinely stopped**.

This lesson belongs to the **Java Async** topic of the **DATA_PROCESSING** module. Time-bounding and task-inspection techniques apply directly to normalization, filtering, transformation, join, grouping, and aggregation pipelines—and are especially vital in batch processing, event streaming, load control, and verifiable output delivery.

## 1. Distinguishing Four Easily Confused Concepts

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Wait timeout** | The calling thread stops waiting for the result after a deadline. | Does not mean background work stopped executing. |
| **Cancellation request** | The system asks the task not to continue or marks its result cancelled. | Does not guarantee the running thread stops immediately. |
| **Task completion** | `Future` reached a terminal outcome: success, failure, or cancelled. | Does not mean success; even when cancelled, task code may not have exited yet. |
| **Executor termination** | The executor has shut down and all associated tasks have finished executing. | Does not mean all business results committed successfully. |

For example, an address-lookup service call has a 500 ms wait limit. After 500 ms, `Future.get(500, MILLISECONDS)` throws `TimeoutException`; the underlying HTTP request **may still be running**. Retrying immediately without idempotency rules and HTTP client timeouts can generate duplicate requests and increase load on the dependency.

### Time Milestones in a Pipeline

- **Single-wait timeout:** maximum duration a caller waits in `Future.get(...)`.
- **I/O operation timeout:** connect, read, query, or request timeout enforced by the I/O library itself.
- **Whole-job deadline:** final cutoff by which a batch or request must complete, covering queueing, processing, and result collection.
- **Shutdown grace period:** time allotted for running tasks to finish cleanly before interrupting or recording incomplete work.

Distinguishing these prevents scenarios where individual steps each fit their own timeouts yet cumulative pipeline latency blows past the total budget.

## 2. Core APIs in `java.util.concurrent`

| API | Behavior | Exceptions or Outcomes to Handle |
| --- | --- | --- |
| `Future.get()` | Waits until the task finishes. | `InterruptedException`, `ExecutionException`, `CancellationException`. |
| `Future.get(timeout, unit)` | Waits up to a duration from the moment of invocation. | Adds `TimeoutException`; **does not cancel** the task. |
| `Future.cancel(true)` | Requests cancellation; may send an interrupt signal to the running thread. | Returns `boolean`; `true` does not prove execution stopped. |
| `Future.cancel(false)` | Requests cancellation without sending an interrupt signal. | Running tasks may continue executing even though `Future` is marked cancelled. |
| `Future.isDone()` | Checks whether `Future` has reached an outcome. | `true` includes success, failure, and cancellation. |
| `Future.isCancelled()` | Checks whether `Future` was successfully cancelled. | Does not directly indicate the thread has exited. |
| `ExecutorService.invokeAll(tasks, timeout, unit)` | Submits task list, waits for completion or timeout; unfinished tasks are requested to cancel. | Returns `List<Future>`; may throw `InterruptedException`. |
| `ExecutorService.awaitTermination(timeout, unit)` | Waits **after executor shutdown has been requested**. | Returns `true` when terminated, `false` on timeout. |

`Future.get(timeout)` bounds how long the **result-receiving thread** waits. To bound task execution itself, pair it with `cancel(true)`, interrupt-cooperative code, and resource-level timeouts. These mechanisms govern different layers and must be designed consistently.

## 3. Single Task: Bounded Wait and Cancellation Request

Suppose a record-enrichment step uses an existing executor. The snippet below cleanly separates success, timeout, business failure, and coordinator interruption.

```java
Future<String> future = executor.submit(() -> {
    // Simulate an I/O call responsive to interrupts.
    TimeUnit.SECONDS.sleep(3);
    return "ENRICHED";
});

try {
    String result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println("Result: " + result);
} catch (TimeoutException e) {
    boolean cancelled = future.cancel(true);
    System.err.println("Timed out, cancellation requested: " + cancelled);
} catch (ExecutionException e) {
    System.err.println("Task failed: " + e.getCause());
} catch (CancellationException e) {
    System.err.println("Result was cancelled");
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
    System.err.println("Coordinator thread interrupted");
}
```

*This snippet lives inside a method with an existing `executor` of type `ExecutorService` and appropriate `java.util.concurrent` imports. The component owning the executor is responsible for shutting it down after use.*

Explanation:

1. `submit` accepts the task and returns `Future<String>` immediately, even while queued.
2. `get(500, MILLISECONDS)` waits up to roughly 500 ms **from the `get` call**. If no result arrives in time, it throws `TimeoutException`.
3. `cancel(true)` requests task cancellation. Because the task is sleeping via `sleep`, the interrupt signal typically triggers `InterruptedException` and exits.
4. If the task ignores interrupts or blocks in an uninterruptible API, it can keep running even though `cancel(true)` returned `true`.
5. `ExecutionException.getCause()` reveals the failure raised inside the task. `CancellationException` signifies a cancelled result, not a normal business error.

**Critical condition:** Timeouts only stop the caller from waiting indefinitely. They **do not** automatically roll back transactions, reclaim connections, delete written records, or undo side effects of background work.

## 4. Complete Example: Whole-Batch Timeout with `invokeAll`

Suppose a pipeline normalizes three records concurrently. The entire batch has a 700 ms budget, including queue wait time. Using timed `invokeAll` synchronously manages a group of `Callable` tasks and requests cancellation for unfinished tasks upon expiration.

Runnable on **Java 17 or higher**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BatchDeadlineDemo {
    record RawRow(String id, String value, long simulatedDelayMs) {}

    // Simulate normalization and I/O in short sleep slices.
    static String normalize(RawRow row) throws InterruptedException {
        long remaining = row.simulatedDelayMs();
        while (remaining > 0) {
            long slice = Math.min(remaining, 100);
            TimeUnit.MILLISECONDS.sleep(slice);
            remaining -= slice;
        }
        return row.id() + " -> "
                + row.value().trim().toUpperCase(Locale.ROOT);
    }

    static void closePool(ExecutorService pool) {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = pool.shutdownNow();
                System.err.println("Never started: " + neverStarted.size());

                if (!pool.awaitTermination(1, TimeUnit.SECONDS)) {
                    System.err.println("Pool not terminated; reconcile tasks");
                }
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        List<RawRow> input = List.of(
                new RawRow("r1", "  ha noi ", 100),
                new RawRow("r2", "  hue ", 300),
                new RawRow("r3", "  da nang ", 2_000)
        );

        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Callable<String>> jobs = new ArrayList<>();
        for (RawRow row : input) {
            jobs.add(() -> normalize(row));
        }

        try {
            // One shared budget for the entire list.
            List<Future<String>> results =
                    pool.invokeAll(jobs, 700, TimeUnit.MILLISECONDS);

            // Futures are returned in jobs order, not completion order.
            for (int i = 0; i < results.size(); i++) {
                Future<String> future = results.get(i);
                if (future.isCancelled()) {
                    System.out.println(input.get(i).id() + " -> CANCELLED");
                    continue;
                }

                try {
                    // Non-cancelled futures are complete when invokeAll returns.
                    System.out.println(future.get());
                } catch (ExecutionException e) {
                    System.err.println(input.get(i).id()
                            + " -> FAILED: " + e.getCause());
                } catch (CancellationException e) {
                    System.out.println(input.get(i).id() + " -> CANCELLED");
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Coordinator thread interrupted");
        } finally {
            closePool(pool);
        }
    }
}
```

In typical environments, records `r1` and `r2` finish, whereas `r3` is cancelled because it needs 2 seconds, exceeding the 700 ms budget. Results are illustrative because actual timings depend on scheduling and system load. When `invokeAll` returns upon expiration, it requests cancellation for unfinished tasks; if a task ignores interrupts, its code may still be running.

In this example, `sleep` responds to interrupts. In real workloads with JDBC, HTTP, files, or sockets, cancellability depends on the API; supplement with query, connection, and read timeouts or resource closing. `invokeAll` **does not** close the executor itself: the example calls `closePool` in `finally` to clean up the lifecycle.

## 5. A Shared Deadline vs. Separate Individual Timeouts

If you have five tasks and sequentially call `future.get(1, SECONDS)` on each, total waiting can span several seconds. Each call receives up to one full second; the program does not automatically know the *entire batch* must finish in one second.

When not using `invokeAll`, compute **remaining time** against a shared deadline on each wait:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

for (Future<String> future : futures) {
    long remainingNanos = deadline - System.nanoTime();
    if (remainingNanos <= 0) {
        future.cancel(true);
        continue;
    }

    try {
        String value = future.get(remainingNanos, TimeUnit.NANOSECONDS);
        consume(value);
    } catch (TimeoutException e) {
        future.cancel(true);
    }
}
```

This snippet assumes `futures`, `consume`, and outer handling for `InterruptedException`, `ExecutionException`, and `CancellationException`. In real applications, **do not cancel only the currently inspected Future**: once the shared deadline expires, request cancellation for all remaining Futures and record tasks needing reconciliation.

Use `System.nanoTime()` to measure elapsed intervals, as it is immune to wall-clock adjustments. Never compare relative duration deadlines with `System.currentTimeMillis()`. For deadlines spanning multiple services, propagate remaining time into HTTP client, database, and retry timeouts.

## 6. Cancellation Is a Cooperative Request, Not an Absolute Kill Switch

### Tasks Responding to Interrupts

In long compute loops, check the interrupt flag at sensible boundaries. For blocking waits such as `sleep`, `wait`, and concurrent library waits, catch `InterruptedException`, clean up resources, and exit or propagate the exception.

```java
static long calculateChecksum(List<String> records)
        throws InterruptedException {
    long checksum = 0;
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Batch cancellation requested");
        }
        checksum += record.hashCode();
    }
    return checksum;
}
```

For `Runnable` tasks that cannot declare checked `InterruptedException`, restore the flag and return:

```java
Runnable poller = () -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            TimeUnit.MILLISECONDS.sleep(100);
            // Check or fetch a chunk of data.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return;
        }
    }
};
```

Static `Thread.interrupted()` **reads and clears** the current thread's interrupt flag; `Thread.currentThread().isInterrupted()` inspects it without clearing. Accidentally clearing the flag causes tasks to miss stop signals from the executor.

### When Can `cancel(true)` Fail to Stop Work?

- The task ignores interrupts, blocks in native code, or calls an I/O API unresponsive to interrupts.
- The task already performed side effects (e.g., sent an HTTP POST, wrote partial rows to a DB) before cancellation was requested.
- `Future` is marked cancelled, yet running code has not exited or is still cleaning up resources.
- The task finished right before the cancellation request, causing `cancel` to return `false`.

Configure timeouts **where I/O waits occur** (connect/read/request/query timeouts), close resources when appropriate, and design transactions or idempotent operations if a record might be reprocessed.

**Never use** `Thread.stop()` to forcibly terminate threads: sudden termination can leave shared data in inconsistent states.

## 7. Inspecting Still-Running Tasks: `Future`, Executors, and Business Metrics

The four states below cannot be distinguished reliably via `Future.isDone()` alone:

```mermaid
flowchart LR
    A[Submitted / queued] --> B[Running]
    B --> C[Succeeded]
    B --> D[Failed]
    A --> E[Cancellation requested]
    B --> E
    E -.-> F[Code may still be running]
    F --> G[Actually exited]
```

### Reading `Future` State

| `isDone()` | `isCancelled()` | What Can Be Concluded |
| --- | --- | --- |
| `false` | `false` | Not yet settled; may be queued **or** executing. |
| `true` | `false` | Settled: succeeded or failed; call `get()` to distinguish. |
| `true` | `true` | Future was cancelled; `get()` throws `CancellationException`. |
| `false` | `true` | Not a valid state combination under the `Future` contract. |

`isDone() == true` does not prove data was written to the target system. If the task failed, `get()` throws `ExecutionException`; if cancelled, it throws `CancellationException`. When cancelled, you cannot tell whether the physical thread stopped solely from those two checks.

### Inspecting the Execution Pool

With `ThreadPoolExecutor`, approximate metrics are available:

```java
// Assumes pool is an initialized ThreadPoolExecutor.
int running = pool.getActiveCount();
int queued = pool.getQueue().size();
long completed = pool.getCompletedTaskCount();
boolean stopping = pool.isShutdown();
boolean stopped = pool.isTerminated();
```

This is metric-reading illustration code, not a standalone program. `getActiveCount()`, `getQueue().size()`, and `getCompletedTaskCount()` are **approximate snapshots** that can change immediately after reading. Never build strict conditions like "`running == 0`, therefore the whole batch committed" on top of these counters.

To know **which records are truly still processing**, track task IDs, states, start times, and completion times at the application layer. Wrapping execution in a `try/finally` counter reflects actively executing code far more accurately than `Future.isCancelled()`:

```java
AtomicInteger inProgress = new AtomicInteger();

Future<?> monitored = pool.submit(() -> {
    inProgress.incrementAndGet();
    try {
        processOneBatch();
    } finally {
        inProgress.decrementAndGet();
    }
});
```

This snippet requires importing `java.util.concurrent.atomic.AtomicInteger` and assumes `pool` and `processOneBatch()`. The counter increments only once execution begins, not while queued; add accepted/unstarted counters if full backlog visibility is needed. If cancellation occurs mid-run, `monitored.isCancelled()` can be `true` while `inProgress.get()` remains positive.

In continuous data streams, also track queue wait time, timeout rate, cancellation rate, per-source errors, output latency, and uncheckpointed batches. These operational signals are far more informative than merely counting threads in an executor.

## 8. `CompletableFuture` and Time Bounds

When composing asynchronous stages, `CompletableFuture` offers two helpful methods from Java 9 onward:

```java
CompletableFuture<String> timed =
        CompletableFuture.supplyAsync(() -> slowLookup(id), executor)
                .orTimeout(500, TimeUnit.MILLISECONDS);

CompletableFuture<String> fallback =
        CompletableFuture.supplyAsync(() -> slowLookup(id), executor)
                .completeOnTimeout("UNKNOWN", 500, TimeUnit.MILLISECONDS);
```

- `orTimeout` completes that `CompletableFuture` with `TimeoutException` if no result arrives in time. On `join()`, the error is typically wrapped in `CompletionException`.
- `completeOnTimeout` completes the `CompletableFuture` with a fallback value on expiration; appropriate when business policy accepts missing values, e.g., tagging `UNKNOWN` for later enrichment.
- Neither approach **guarantees stopping the underlying task**. Furthermore, `CompletableFuture.cancel(true)` does not use `mayInterruptIfRunning` to interrupt running tasks. Do not mechanically apply `FutureTask` interrupt expectations to `CompletableFuture`.
- The two `supplyAsync` calls above launch **two separate tasks**; in real systems, choose one strategy per task rather than issuing duplicate enrichment requests.

Configure timeouts on the I/O library inside `slowLookup` and bound concurrent tasks. When using `CompletableFuture` for multi-branch pipelines, also define error propagation, cancellation of redundant work, and full result verification before committing.

## 9. Consequences for Batch, Streaming, and Distributed Processing

| Context | Applying Timeout/Cancellation | What Must Be Reconciled |
| --- | --- | --- |
| **Batch ETL** | Shared batch deadline; cancel overdue tasks; save checkpoints. | Which records wrote successfully, failed, or need reruns. |
| **Streaming** | Per-event or per-window timeout; bound pending tasks and backpressure. | Offsets, watermarks, window state, and late-event policies. |
| **API Join/Enrichment** | Request timeouts and bounded fallback/retry; stop unneeded requests. | Records missing enrichment, late arrivals, and external errors. |
| **Distributed Processing** | Cross-step deadlines; worker/broker lease, heartbeat, and cancellation mechanisms. | Tasks still running on remote nodes, retries, and duplicate risk. |

`Future.cancel(true)` inside one JVM cannot cancel work dispatched to another process or machine. With message brokers or distributed workers, use explicit cancellation protocols, leases, retries, dead-letter queues, or disconnect monitoring. Caller wait limits never make remote work disappear automatically.

Especially for data writes, "timeout" means an **unknown success-or-failure outcome**: the database might have committed right before the network dropped. Retry policies require idempotency keys or record identifiers, proper transactions, and reconciliation to prevent duplicating data.

## 10. Procedure When Tasks Time Out

1. **Define budgets:** overall batch/request deadline plus per-I/O-call timeouts, accounting for queue wait time.
2. **Record timeouts:** log batch/task ID, execution duration, source type, and retry count; never mark successful without verification.
3. **Request cancellation:** call `cancel(true)` or cancel at the client layer; tasks must respond to interrupts and free resources.
4. **Inspect remaining work:** observe `Future` states alongside active-task, queue, and checkpoint metrics; never rely on `isCancelled()` alone to confirm stoppage.
5. **Reconcile data:** classify committed, retryable, and unknown-outcome records; enforce idempotency before retrying.
6. **Shut down cleanly:** stop producers, call `shutdown()`, bounded `awaitTermination()`, and only then consider `shutdownNow()`. Verify `isTerminated()` when thread exit must be confirmed.

### Common Mistakes

| Mistake | Cause/Consequence | Fix |
| --- | --- | --- |
| Catching `TimeoutException` and assuming the task stopped | `get(timeout)` only bounds waiting. | Request cancellation and set timeouts at I/O points. |
| Treating `isDone()` as "success" | `isDone` is true on errors and cancellation too. | Check `isCancelled`, call `get`, and handle exceptions. |
| Relying on `cancel(true)` as a hard stop | Interrupts require task cooperation. | Add interrupt checks, timeouts, and cleanup. |
| Calling many `get(1, SECONDS)` inside one batch | Total latency exceeds deadline. | Use timed `invokeAll` or track remaining budget. |
| Cancelling and immediately retrying all write tasks | Previous side effects may have completed. | Reconcile/checkpoint and use idempotency. |
| Monitoring only `Future` while ignoring queues | Cannot tell unstarted from running tasks. | Add queue, active-task, and ID-based tracking metrics. |
| Shutting down the executor before workers finish | New stages rejected; result writes cut short. | Drain producers and follow a timed shutdown sequence. |

## 11. Self-Check with Practical Scenarios

**Scenario A.** Two tasks are submitted to a single-thread pool. Task 1 takes 3 seconds; Task 2 takes 100 ms. The caller invokes `get(500, MILLISECONDS)` on the second Future. Can it time out even though Task 2 is very fast?

**Yes.** It can sit waiting in the queue, so wait time includes time before getting a thread. Controlling end-to-end latency requires factoring in queue time.

**Scenario B.** `future.cancel(true)` returns `true` and `future.isDone()` is also `true`. Can you close the connection used by the worker and consider the batch clean of resources?

**Insufficient evidence.** The future outcome is cancelled, yet worker code may still be running or cleaning up. Confirm exit via appropriate mechanisms such as `awaitTermination` after executor shutdown, active-task tracking, and clear connection ownership.

**Scenario C.** A data-update call times out from the server. Is an immediate retry safe?

**Cannot be concluded from a timeout.** The server may have already committed. Verify actual state or apply idempotency keys, transactions, and bounded retry policies.

**Key takeaway:** timeouts control **wait duration**, cancellation requests express **intent to stop**, and `Future` states plus operational metrics help verify **what actually occurred**. Reliable data pipelines combine all three with I/O timeouts, load control, checkpoints, and result reconciliation.
