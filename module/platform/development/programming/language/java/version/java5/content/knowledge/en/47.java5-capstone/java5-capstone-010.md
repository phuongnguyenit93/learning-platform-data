# Collecting Results in Completion Order and Handling Timeouts

When an application submits multiple independent tasks to a thread pool, their completion times often vary. If `Future`s are read strictly in submission order, a slow task at the front of the list can block results of already-finished tasks behind it. Java 5 provides `CompletionService` and `ExecutorCompletionService` to receive `Future`s in completion order, combined with timeouts to bound the wait time of the entire batch.

This lab builds a result aggregator: submitting multiple `Callable`s, handling whichever result finishes first immediately, recording individual task failures, stopping when a shared deadline expires, and cancelling still-running tasks. This pattern remains suitable in modern Java; the examples use Java 5 foundational syntax and APIs such as `ExecutorService`, `Future`, `CompletionService`, `TimeUnit`, and `System.nanoTime()`.

## 1. Problem Statement: Multiple Tasks, One Shared Deadline

Suppose an endpoint needs to fetch data from three independent sources:

- Profile information.
- Summary report.
- Archive status.

Each source is handled by a `Callable`. Tasks may finish in an order different from submission order. The application wants to:

1. Receive each result as soon as its task completes.
2. Prevent a slow task from blocking processing of faster results.
3. Record individual task errors while still collecting remaining results.
4. Bound total wait time for the entire group.
5. When the deadline expires, cancel unfinished tasks and shut down the executor cleanly.

Illustrative diagram:

```text
Submit:   archive(1200 ms), profile(200 ms), report(650 ms)
                 |                |              |
                 +----------------+--------------+
                                  |
                                  v
Completion order: profile -> report -> deadline
                  result     failure   archive cancelled
```

If the application calls `get()` on Futures in submission order, it must wait for archive first even though profile finished long ago. `CompletionService` solves this by retrieving results in completion order.

## 2. Reading Futures in Submission Order Causes Head-of-Line Blocking

`ExecutorService.submit()` returns a `Future` per task. A common approach is storing the Futures and reading them sequentially:

```java
List<Future<String>> futures =
        new ArrayList<Future<String>>();

futures.add(executor.submit(slowTask));
futures.add(executor.submit(fastTask));

String first = futures.get(0).get();
String second = futures.get(1).get();
```

If `slowTask` takes several seconds while `fastTask` finishes in milliseconds, the first `get()` call still blocks on the slow task. The fast result is ready yet unprocessed.

This phenomenon is often called head-of-line blocking at the result-collection layer. It does not mean the thread pool fails to run concurrently; workers still execute tasks independently. The bottleneck lies in how the consumer selects which Future to await.

Reading Futures in submission order still makes sense when output order is strictly required. If you need to act on results immediately as they arrive, use CompletionService and reorder by index afterward if the final output requires original ordering.

## 3. CompletionService and ExecutorCompletionService

`CompletionService<V>` is an abstraction combining task submission with a queue holding completed Futures:

| API | Purpose |
| --- | --- |
| `submit(Callable<V>)` | Submit task and obtain handle Future |
| `submit(Runnable, V result)` | Submit Runnable with a fixed result value |
| `take()` | Wait indefinitely until a completed Future is available |
| `poll()` | Retrieve a completed Future immediately if present; otherwise return null |
| `poll(timeout, unit)` | Wait up to the specified duration; return null if none available |

`ExecutorCompletionService<V>` is the standard implementation, taking an `Executor` or `ExecutorService` in its constructor:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

Future<String> submitted = completion.submit(task);
Future<String> finished = completion.take();
String value = finished.get();
```

The Future returned by `submit()` is the handle for tracking, cancelling, or inspecting the submitted task. The Future retrieved from `take()`/`poll()` is one of those Futures, delivered to the consumer when its corresponding task finishes.

`take()` and `poll()` do not return the business value directly. They return `Future<V>`; the consumer calls `get()` to extract the result or observe the task's exception.

## 4. What Does Completion Order Mean?

CompletionService places a Future into the completion queue when computation ends normally or exceptionally. A cancelled Future also transitions to done; whether the consumer receives a completion notification depends on how the executor handles the wrapper. Therefore, always keep the original list of Futures to manage cancellation and cleanup, rather than using the completion queue as the sole store of handles.

Consequences:

- Earlier-finishing tasks are typically handled before later-finishing tasks.
- Failed tasks still appear in the completion queue; errors are read via `Future.get()`.
- Cancelled Futures may be received from the completion queue and `get()` will throw `CancellationException`; do not rely on the queue to replace the original Future list during cleanup.
- If several tasks finish almost simultaneously, do not depend on a strict relative order between them in business logic.
- Completion order is not guaranteed to match submission order, nor does it guarantee exact physical timestamps across CPUs.

If the original order is needed, attach an index or task ID to results, collect in completion order, and place each result into its matching slot upon receipt.

## 5. Choosing take, poll, or Timed poll

Three ways to retrieve results serve three distinct policies:

| Method | Behavior | When Appropriate |
| --- | --- | --- |
| `take()` | Wait until one completion arrives | Want to wait for all tasks with no deadline |
| `poll()` | Check queue immediately without waiting | Event loop already has another wake-up signal |
| `poll(timeout, unit)` | Wait at most the specified duration | Need to bound waiting time |

`poll()` example:

```java
Future<Result> finished = completion.poll();
if (finished != null) {
    Result result = finished.get();
    process(result);
}
```

Timed `poll()` example:

```java
Future<Result> finished =
        completion.poll(500L, TimeUnit.MILLISECONDS);

if (finished == null) {
    System.out.println("Chua co tac vu hoan tat trong 500 ms");
} else {
    process(finished.get());
}
```

`poll(timeout, unit)` can throw `InterruptedException`. When the coordinating thread is interrupted, the application must cancel or hand off remaining tasks per policy, restore interrupt status if not propagating the exception, and never silently treat an interrupt as an ordinary timeout.

## 6. Per-Task Timeout vs. Shared Group Deadline

These are two distinct limits:

- **Per-Future timeout:** `future.get(timeout, unit)` limits how long a single wait on that Future takes.
- **Shared deadline:** total elapsed time from starting coordination until stopping waits for the whole group.

Calling `get(1, SECONDS)` sequentially across five Futures can wait nearly one second per call. Total wait time could approach five seconds. That is not a one-second deadline for the group.

To bound the entire group, compute remaining time from a single start timestamp:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);
long startedAt = System.nanoTime();

while (hasMoreResults()) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;
    if (remaining < 0L) {
        remaining = 0L;
    }

    Future<Result> finished =
            completion.poll(remaining, TimeUnit.NANOSECONDS);
    if (finished == null) {
        break;
    }
    process(finished.get());
}
```

`System.nanoTime()` has existed since Java 5 and is suitable for monotonic elapsed-time measurement. Never use `currentTimeMillis()` for relative deadlines because wall-clock time can jump.

Place the start timestamp appropriately per requirements. If the deadline includes submission time, capture it before the submit loop. If it only bounds the collection phase, capture it after submitting and document those semantics clearly to callers.

## 7. Why Must Remaining Time Be Recomputed?

Never pass the full initial timeout on every loop iteration. Reusing two seconds on each wait across three consecutive completions could stretch total wait time toward six seconds.

Correct pattern:

```java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);

while (received < expected) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining < 0L) {
        remaining = 0L;
    }

    Future<Result> future =
            completion.poll(remaining, TimeUnit.NANOSECONDS);

    if (future == null) {
        break;
    }
    received++;
    consume(future);
}
```

When `remaining` equals 0, `poll(0, NANOSECONDS)` can still retrieve a completion already sitting in the queue. If the queue is empty, it returns immediately. This lets the consumer process work that finished right at the deadline check without waiting longer.

Use subtraction `System.nanoTime() - startedAt` rather than comparing two absolute timestamps. For practical intervals smaller than `long`'s range, the subtraction idiom handles counter wrap-around properly.

## 8. Complete Example: Collecting Results in Completion Order

The following example uses three tasks with different processing times. The report task intentionally fails to show how `ExecutionException` is read; the archive task exceeds the deadline and is requested to cancel:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class CompletionOrderExample {

    private CompletionOrderExample() {
    }

    private static final class TaskResult {
        private final String taskId;
        private final String value;
        private final long elapsedNanos;

        TaskResult(String taskId, String value, long elapsedNanos) {
            this.taskId = taskId;
            this.value = value;
            this.elapsedNanos = elapsedNanos;
        }

        public String getTaskId() {
            return taskId;
        }

        public String getValue() {
            return value;
        }

        public long getElapsedNanos() {
            return elapsedNanos;
        }
    }

    private static final class Work implements Callable<TaskResult> {
        private final String taskId;
        private final long delayMillis;
        private final boolean fail;

        Work(String taskId, long delayMillis, boolean fail) {
            this.taskId = taskId;
            this.delayMillis = delayMillis;
            this.fail = fail;
        }

        public TaskResult call() throws Exception {
            long startedAt = System.nanoTime();
            TimeUnit.MILLISECONDS.sleep(delayMillis);

            if (fail) {
                throw new IllegalStateException(
                        "Nguon du lieu loi: " + taskId);
            }

            long elapsed = System.nanoTime() - startedAt;
            return new TaskResult(
                    taskId, "result-" + taskId, elapsed);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<TaskResult> completion =
                new ExecutorCompletionService<TaskResult>(executor);
        List<Future<TaskResult>> submitted =
                new ArrayList<Future<TaskResult>>();

        long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(900L);
        long startedAt = System.nanoTime();
        boolean allObserved = false;

        try {
            // Deadline bat dau truoc submit, nen bao gom ca thoi gian submit.
            submitted.add(completion.submit(
                    new Work("archive", 1200L, false)));
            submitted.add(completion.submit(
                    new Work("profile", 200L, false)));
            submitted.add(completion.submit(
                    new Work("report", 650L, true)));

            int received = 0;
            while (received < submitted.size()) {
                long elapsed = System.nanoTime() - startedAt;
                long remaining = timeoutNanos - elapsed;
                if (remaining < 0L) {
                    remaining = 0L;
                }

                Future<TaskResult> finished =
                        completion.poll(
                                remaining, TimeUnit.NANOSECONDS);

                if (finished == null) {
                    System.out.println("Da het deadline chung.");
                    break;
                }

                received++;
                try {
                    TaskResult result = finished.get();
                    System.out.println(
                            "Hoan tat: " + result.getTaskId()
                            + ", value=" + result.getValue()
                            + ", elapsedNs=" + result.getElapsedNanos());
                } catch (ExecutionException e) {
                    System.out.println(
                            "Tac vu that bai: " + e.getCause());
                } catch (CancellationException e) {
                    System.out.println("Tac vu da bi huy.");
                }
            }

            allObserved = received == submitted.size();
            if (!allObserved) {
                cancelUnfinished(submitted);
            }
        } catch (InterruptedException e) {
            cancelUnfinished(submitted);
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            if (!allObserved) {
                cancelUnfinished(submitted);
            }
            stopExecutor(executor);
        }
    }

    private static void cancelUnfinished(
            List<Future<TaskResult>> futures) {
        for (Future<TaskResult> future : futures) {
            if (!future.isDone()) {
                future.cancel(true);
            }
        }
    }

    private static void stopExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(1L, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(1L, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Executor chua dung sau thoi gian cho.");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Illustrative output typically shows profile finishing first, report appearing as a failed completion, and then the deadline expiring before archive finishes. Actual timing may vary due to scheduler behavior and machine load; do not treat the example delay numbers as hard timing guarantees.

Key points to note:

- The `submitted` list holds all Futures so unfinished tasks can be cancelled.
- CompletionService only determines the retrieval order of Futures; `get()` is still where values or exceptions are retrieved.
- `received` increments for both successful and failed tasks, as both represent observed completions.
- When `poll()` returns null, the consumer has exhausted the shared deadline.
- `cancel(true)` requests interrupting the running task; tasks must cooperate with interruption.
- The executor is shut down and awaited for a bounded time; if still running, `shutdownNow()` is requested as a final step.

## 9. Handling Individual Task Failures

CompletionService does not convert exceptions into success results. If `Callable.call()` throws an exception, its Future is still placed into the completion queue. When the consumer calls `get()`, it receives `ExecutionException`, with the root cause in `getCause()`.

Main cases:

| Case | `Future.get()` |
| --- | --- |
| Task completes normally | Returns value V |
| Task throws exception | Throws `ExecutionException` |
| Future was cancelled | Throws `CancellationException` |
| Timed out in `get(timeout, unit)` | Throws `TimeoutException` |
| Calling thread interrupted | Throws `InterruptedException` |

In the consumer, decide the policy explicitly:

- **Partial success:** retain successful results and record errors per source.
- **Fail fast:** when one error invalidates the overall result, cancel remaining tasks and return the failure.
- **Bounded retry:** retry only transient errors within the remaining deadline and a retry limit.
- **Fallback:** use a backup source if policy allows and time remains.

Never retry infinitely or grant a fresh timeout per retry attempt. All attempts must share the remaining time budget of the common deadline.

## 10. Timeout Does Not Automatically Cancel Tasks

A common mistake is thinking that `poll(timeout, unit)` or `Future.get(timeout, unit)` expiring automatically stops computation. In reality:

- `poll(timeout, unit)` only bounds how long the consumer waits on the completion queue.
- `Future.get(timeout, unit)` only bounds how long the thread waits for the Future result.
- `TimeoutException` does not automatically invoke `cancel()`.
- The task may continue running in the executor after the caller stops waiting.

When the deadline expires, the application must decide to cancel:

```java
for (Future<?> future : futures) {
    if (!future.isDone()) {
        future.cancel(true);
    }
}
```

`cancel(true)` attempts to interrupt the thread executing the task. This is a cooperative cancellation request, not a forcible thread-kill mechanism. Tasks must check interrupts or call interruptible blocking APIs, release resources in `finally`, and never swallow `InterruptedException`.

If a task calls a library without interruption support or blocks in I/O lacking timeouts, it may continue running even after the Future is cancelled. Configure timeouts at the I/O/client layer and design tasks with cooperative stopping points.

## 11. Handling InterruptedException Properly

`take()`, `poll(timeout, unit)`, `Future.get()`, and `ExecutorService.awaitTermination()` can throw `InterruptedException`. An interrupt typically means the coordinating thread must stop or yield control.

If the current method can propagate the exception to its caller, declare `throws InterruptedException`. If it must handle locally without propagating, restore the interrupt status:

```java
try {
    Future<Result> completed = completion.take();
    consume(completed);
} catch (InterruptedException e) {
    cancelUnfinished(futures);
    Thread.currentThread().interrupt();
    return;
}
```

Never catch `InterruptedException` and ignore it. When the exception is thrown, the interrupt status is usually cleared; calling `Thread.currentThread().interrupt()` restores the signal for upper call layers.

On a server, never arbitrarily swallow an interrupt on a shared coordinating thread. Identify the lifecycle owner and propagate the stop signal to the component managing the request or worker.

## 12. Managing ExecutorService Lifecycle

`CompletionService` does not own the lifecycle of the executor passed to its constructor. The application must still shut down the executor:

| Method | Meaning |
| --- | --- |
| `shutdown()` | Stop accepting new tasks, continue running submitted tasks |
| `shutdownNow()` | Attempt to interrupt running tasks and return unstarted queued tasks |
| `awaitTermination(timeout, unit)` | Wait up to the specified duration for the executor to finish |
| `isShutdown()` | Check whether shutdown has been initiated |
| `isTerminated()` | Check whether all tasks have finished after shutdown |

Standard sequence:

1. When no more work will be submitted, call `shutdown()`.
2. Wait for a finite duration via `awaitTermination()`.
3. If still running, call `shutdownNow()`.
4. Wait another bounded time and log if tasks do not stop.
5. Preserve interrupt status if waiting is interrupted.

Never call `shutdownNow()` after every request if the executor is an application-wide shared pool. For shared executors, lifecycle belongs to the component owning the pool; a request may only cancel the Futures it submitted. Only shut down the pool when its owner component stops.

The complete example earlier creates a dedicated executor for a single run, so it can close the executor in `finally`.

## 13. Backpressure and Queued Task Count

`Executors.newFixedThreadPool(n)` limits running workers, yet its task queue is unbounded by default. Submitting hundreds of thousands of tasks at once keeps thread count fixed while the queue, Futures, and retained payloads grow huge.

The default completion queue of `ExecutorCompletionService` is also an unbounded queue. Its constructor accepts a custom completion queue, yet that queue is assumed unbounded by contract; if a bounded queue rejects insertion of a completion, a finished Future might never be retrievable via CompletionService. Never use a bounded completion queue as a backpressure mechanism.

Ways to control load:

- Limit outstanding tasks with a small submission window.
- Submit the next batch only after consuming completions from the current batch.
- Use an executor with a deliberately designed queue and rejection policy.
- Bound input size and concurrent request count.
- Use a semaphore or admission control before submitting.
- Monitor running, queued, and completed task counts.

Backpressure must be enforced where submissions are controlled, not by dropping completion notifications.

## 14. Preserving Input Order When Needed Despite Completion-Order Collection

Some use cases want early reaction to fast results while ultimately returning a list in the original request order. Attach an index to each result:

```java
final class IndexedResult {
    final int index;
    final String value;

    IndexedResult(int index, String value) {
        this.index = index;
        this.value = value;
    }
}
```

The consumer receives `Future<IndexedResult>` in completion order, yet stores results into an array/list at `index`. Thus, processing can react immediately as tasks finish while the final response preserves input ordering.

If a task fails or times out, its slot must record an explicit status such as failed, timed out, or cancelled. Never shift remaining results to fill empty slots, as doing so corrupts the request-to-response mapping.

## 15. When Should CompletionService Be Used?

| Scenario | Suitable Choice |
| --- | --- |
| Need results in submission order | List of Futures and `get()` by index |
| Need to process results as soon as each task finishes | CompletionService |
| Waiting for a single task with timeout | Future `get(timeout, unit)` |
| Need a shared deadline across multiple tasks | CompletionService `poll(remaining, unit)` with one `nanoTime()` origin |
| Need the first successful result and cancel the rest | CompletionService, selection policy, then cancel remaining Futures |
| Need a producer-consumer pipeline with backpressure | Executor/BlockingQueue or dedicated admission control |

CompletionService is especially useful when multiple independent tasks can arrive out of order and the consumer can process each result individually. If input order is essential and early reaction is unnecessary, a plain Future list may be easier to read.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `get()` in submission order | Slow task at front blocks fast results | Use CompletionService to receive in completion order |
| Assuming `take()` returns value directly | Fails to extract business result | Receive Future then call `get()` |
| Using `take()` when a deadline is required | Consumer may wait forever | Use `poll(remaining, unit)` |
| Re-passing full timeout in every loop | Total wait exceeds shared deadline | Compute remaining from one `nanoTime()` origin |
| Thinking poll timeout auto-cancels tasks | Tasks keep running after caller stops waiting | Explicitly cancel unfinished Futures |
| Ignoring ExecutionException cause | Root failure cause is lost | Record `getCause()` by task ID |
| Exiting loop on first task failure | Drops other results despite partial-success policy | Clarify fail-fast vs. partial success |
| Catching InterruptedException and ignoring it | Stop signal is lost | Propagate exception or restore interrupt status |
| Assuming cancel(true) guarantees stopping tasks | Uncooperative tasks keep running | Design cooperative interruption and I/O timeouts |
| Not retaining submitted Futures | Cannot cancel still-running tasks | Store Futures in a managed list |
| Not shutting down dedicated executor | Leaks worker threads and resources | Shut down in lifecycle owner/finally |
| Shutting down shared pool from a request | Breaks concurrent requests | Let pool owner manage shutdown |
| Submitting too many tasks at once | Queue and memory grow unboundedly | Bound outstanding tasks and apply backpressure |
| Using an arbitrary bounded completion queue | Completions can fail to enqueue | Use default queue or respect unbounded contract |
| Assuming completion order is business order | Results misalign with inputs | Attach task ID/index and reconstruct order if needed |

## 17. Practical Exercises

### Exercise 1 — Head-of-line blocking

Two tasks are submitted in order A then B. B finishes before A. Why can reading `Future A.get()` first make the consumer wait longer?

**Answer:** because `get` on A waits for A to finish even though B is already done. CompletionService lets you retrieve Future B first in completion order.

### Exercise 2 — Return value

Does `CompletionService.take()` return `String` or `Future<String>`?

**Answer:** it returns `Future<String>`; call `get()` to retrieve the String or receive exceptions.

### Exercise 3 — Shared timeout

You have four tasks and want a total wait limit of two seconds. Should you call `poll(2, SECONDS)` four times?

**Answer:** no. Capture one `startedAt` via nanoTime and pass `remaining` in each iteration.

### Exercise 4 — Failed task

A Callable throws IllegalArgumentException. Is its Future placed into the completion queue?

**Answer:** yes. The consumer retrieves that Future, and `get()` throws ExecutionException; the original cause is in `getCause()`.

### Exercise 5 — Expired deadline

`poll(remaining, NANOSECONDS)` returns null. Does that automatically stop unfinished Callables?

**Answer:** no. The caller must decide to cancel unfinished Futures; `cancel(true)` only requests cooperative interruption.

### Exercise 6 — Interrupt

Why should you not catch InterruptedException and keep waiting as if nothing happened?

**Answer:** an interrupt may be a shutdown/cancel signal. You must propagate the exception or restore interrupt status after cleanup.

### Exercise 7 — Executor lifecycle

A request uses a shared executor pool. When the request hits its deadline, should it call `shutdownNow()` on the pool?

**Answer:** no. The request only cancels its own Futures; only the component owning the pool manages shutdown.

### Exercise 8 — Input order

If you want to process in completion order yet return results in submission order, what should you do?

**Answer:** attach an index/task ID to each result and store it at the matching slot before building the response.

## Key Takeaways

- `CompletionService` separates task submission from receiving completed Futures; `ExecutorCompletionService` is the standard implementation since Java 5.
- `take()` waits indefinitely, `poll()` does not wait, and `poll(timeout, unit)` waits up to the specified duration.
- CompletionService returns `Future<V>`, not values directly; `get()` reads the result or throws exceptions.
- Completion order differs from submission order; use task IDs/indices if input order must be reconstructed.
- A shared deadline needs one `System.nanoTime()` origin and recomputing `remaining` each iteration; never reset the timeout per Future.
- Poll timeouts do not automatically stop tasks. Explicitly cancel unfinished Futures when policy requires.
- `cancel(true)` only sends an interrupt request; tasks must cooperate and I/O needs its own timeouts.
- Handle `ExecutionException`, `CancellationException`, and `InterruptedException` under an explicit policy.
- ExecutorService belongs to its component owner; requests must not shut down shared pools.
- Bound outstanding tasks at submission time for backpressure; avoid bounded completion queues that could drop completion notifications.
