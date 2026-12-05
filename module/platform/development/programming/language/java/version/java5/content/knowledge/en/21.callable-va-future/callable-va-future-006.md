# TimeoutException and Distinguishing Wait Timeouts from Cancellation

## 1. Two Different Things: Stopping Waiting and Stopping Execution

When submitting an asynchronous task with `ExecutorService.submit(Callable)`, the program receives a `Future<V>` to track the result. The caller can wait for the result using `get()` or limit the waiting time using `get(timeout, unit)`.

A point very easy to confuse: **`TimeoutException` only indicates that this wait for the result has exceeded the allowed time. It does not automatically cancel the running task.**

```java
Future<Integer> future = executor.submit(() -> calculate());

try {
    Integer result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException ex) {
    System.out.println("Đã hết thời gian chờ kết quả");
    // Tác vụ có thể vẫn đang chạy.
}
```

After `get(500, MILLISECONDS)` throws `TimeoutException`:

- The `Future` may still be running or waiting for a worker.
- The executor may still continue executing the task.
- The task may finish right after the caller receives the timeout.
- If the caller wants to request stopping the task, it must actively call `future.cancel(...)` or use a separate cancellation mechanism.

**Wait timeout is a state of the waiting operation at the caller; cancellation is a request that changes the state of the Future and may send an interrupt to the worker.** The two actions have different purposes and outcomes.

`Callable`, `Future`, `ExecutorService`, and `TimeoutException` are foundational APIs from Java 5, still used in modern Java. This lesson focuses on their semantics, how to handle timeouts, cancellation, interruption, and how to set time budgets for tasks.

## 2. What Does Future.get(timeout, unit) Actually Limit?

Signature:

```java
V get(long timeout, TimeUnit unit)
        throws InterruptedException,
               ExecutionException,
               TimeoutException;
```

The method waits at most the specified duration for the task to complete:

- If the task completes within the wait time, returns the result.
- If the task completes with an exception, throws `ExecutionException` with the original exception as cause.
- If the Future was cancelled, throws `CancellationException`.
- If the time expires without a result, throws `TimeoutException`.
- If the caller thread is interrupted while waiting, throws `InterruptedException`.

This timeout limits **how long the caller waits in the get call**, not the maximum runtime of the task. Nor does it automatically limit how long the task sits in the queue if the caller only starts counting the timeout when calling `get`.

```mermaid
sequenceDiagram
    participant C as Caller
    participant E as Executor
    participant T as Task

    C->>E: submit(task)
    E->>T: Chờ worker nhận task
    C->>C: future.get(500 ms)
    Note over C: Hết 500 ms trước khi task xong
    C-->>C: TimeoutException
    Note over E,T: Task vẫn có thể tiếp tục chạy
    T-->>E: Hoàn tất sau đó
```

If the caller needs to limit **the entire time from submitting the task until receiving the result**, it must start measuring the deadline before `submit` and only wait for the remaining time. This is covered in Section 8.

## 3. Complete Example: Timeout Yet the Task Keeps Running

The following example intentionally creates a task taking about two seconds. The caller only waits 200 milliseconds:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Callable<String> task = new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(2_000);
                    return "report-ready";
                }
            };

            Future<String> future = executor.submit(task);

            try {
                String result = future.get(200, TimeUnit.MILLISECONDS);
                System.out.println(result);
            } catch (TimeoutException ex) {
                System.out.println("Caller hết thời gian chờ");
                System.out.println("isDone = " + future.isDone());
                System.out.println("isCancelled = " + future.isCancelled());
            }

            // Đợi để minh họa task có thể hoàn thành sau timeout.
            String laterResult = future.get(3, TimeUnit.SECONDS);
            System.out.println(laterResult); // report-ready
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (ExecutionException ex) {
            throw new IllegalStateException("Task thất bại", ex.getCause());
        } catch (TimeoutException ex) {
            throw new IllegalStateException("Task không hoàn tất trong lần chờ thứ hai", ex);
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example:

1. The first `get(200, MILLISECONDS)` call may throw `TimeoutException`.
2. `future.isDone()` is usually still `false` if the task has not completed at the moment of checking.
3. `future.isCancelled()` is still `false` because the caller has not cancelled the task.
4. The task continues sleeping, then returns `"report-ready"`.
5. The second `get` call retrieves the result if the task completes within the new wait limit.

The status observed in item 2 can change right after reading because the worker runs concurrently. Do not use a single `isDone()` call to deduce how much longer the task will run.

## 4. Four Common Result States When Calling get

A `Future` can end in the following ways:

| Situation | `get()` | `isDone()` | `isCancelled()` |
|---|---|---:|---:|
| Completed normally | Returns result | true | false |
| Completed with exception | Throws `ExecutionException` | true | false |
| Cancelled | Throws `CancellationException` | true | true |
| Incomplete and timed get | Throws `TimeoutException` for that wait | usually false at check time | false if not yet cancelled |

`TimeoutException` is not a terminal state of the task. It is the outcome of **one bounded wait**. The Future can still transition to normal completion, abnormal completion, or cancelled after that wait.

`isDone()` returns `true` if the computation completed in any way, including being cancelled or ending with an exception. Thus `isDone()` does not mean "has a successful result".

## 5. How Do cancel(false) and cancel(true) Differ?

`Future.cancel(boolean mayInterruptIfRunning)` requests cancellation of the computation:

- `cancel(false)` does not request interrupting a running thread. If the task has not started, it can be prevented from running; if already running, the task may continue.
- `cancel(true)` allows the implementation to send an interrupt to the thread executing the task if it knows that thread. This is an **interrupt request**, not a mechanism to forcibly terminate a thread.
- If the task has already completed, `cancel` usually returns `false` because an already-finished computation cannot be cancelled.
- If cancellation succeeds, `cancel` returns `true` and the `Future` transitions to the cancelled state.

```java
boolean cancelled = future.cancel(true);

System.out.println("cancel accepted = " + cancelled);
System.out.println("isCancelled = " + future.isCancelled());
System.out.println("isDone = " + future.isDone());
```

Once a Future has been successfully cancelled:

```java
try {
    future.get();
} catch (java.util.concurrent.CancellationException ex) {
    System.out.println("Future đã bị hủy");
}
```

`get()` does not return a "timeout" result or default value when the task is cancelled; it throws `CancellationException`.

**Do not call `cancel(true)` just because `get(timeout)` timed out if business logic still wants the task to finish in the background.** The cancellation decision must be based on business policy: whether the result is still useful, whether the task can continue without causing side effects, and whether resources need to be released.

## 6. Task Cancellation Is Cooperative Cancellation

Java does not arbitrarily force-stop a running thread. `cancel(true)` usually sends an interrupt to the worker, but the task must cooperate by:

- Calling blocking methods that can throw `InterruptedException`.
- Checking `Thread.currentThread().isInterrupted()` at safe points.
- Stopping loops and releasing resources upon receiving the cancellation signal.
- Not swallowing interrupts and continuing to run indefinitely.

Example of a task cooperating with interrupts:

```java
import java.util.concurrent.Callable;

Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws InterruptedException {
        int processed = 0;

        while (!Thread.currentThread().isInterrupted()) {
            processOneChunk();
            processed++;
        }

        return processed;
    }

    private void processOneChunk() throws InterruptedException {
        // Minh họa một thao tác có thể bị interrupt khi chờ.
        Thread.sleep(50);
    }
};
```

If the caller calls `future.cancel(true)` while the task is in `sleep`, `sleep` can throw `InterruptedException`; the task exits the `call` method. Once the `Future` transitions to cancelled, the caller can no longer retrieve a final result via `get()`; calling `get()` will throw `CancellationException`.

Another handling pattern is cleaning up resources in `finally`:

```java
Callable<Void> task = () -> {
    try {
        performWork();
        return null;
    } finally {
        closeResource();
    }
};
```

Cleanup must be safe whether the task completes normally, fails, or is interrupted. If `closeResource()` can also throw an exception, clearly define how to preserve the original exception.

## 7. cancel(true) Does Not Guarantee the Task Stopped Immediately

Example of a task ignoring interrupts:

```java
Callable<Void> uncooperativeTask = () -> {
    while (true) {
        // Giả sử không kiểm tra interrupt và không gọi API blocking.
        doCpuWork();
    }
};
```

After `cancel(true)`, the Future may be marked cancelled and `isDone()` returns `true`, yet running code can still continue consuming CPU if it ignores interrupts.

This is the difference between:

- **Future state:** the computation is considered cancelled; the caller cannot obtain a result under the Future contract.
- **Physical execution state:** the thread may still be running if the task does not cooperate with interrupts or is stuck in uninterruptible code.

Therefore, do not interpret `future.isDone() == true` after cancellation as proof that the worker has exited all code. If stopping the task properly is required, design cancellation points and resource cleanup from the start.

## 8. Is Timeout Counted from get or from submit?

`Future.get(timeout, unit)` starts limiting the wait time at **the moment get is called**. Time the task previously spent in the queue is not automatically subtracted from this call's timeout.

Example:

```java
Future<Result> future = executor.submit(task);

// Giả sử caller làm việc khác 3 giây.

Result result = future.get(1, TimeUnit.SECONDS);
```

The `get` call can still wait up to about one more second, counted from when `get` started, even though the task was submitted three seconds earlier.

If the contract requires "the task must finish in at most 4 seconds from submit", maintain a shared deadline:

```java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

long startedAt = System.nanoTime();
long budgetNanos = TimeUnit.SECONDS.toNanos(4);

Future<Result> future = executor.submit(task);

// Các bước xử lý khác có thể diễn ra ở đây.

long elapsed = System.nanoTime() - startedAt;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new TimeoutException("Deadline đã hết trước khi chờ kết quả");
}

Result result = future.get(remaining, TimeUnit.NANOSECONDS);
```

`System.nanoTime()` is suitable for measuring durations because it uses a monotonic clock for elapsed time measurement, independent of wall-clock adjustments. Do not use `System.currentTimeMillis()` to calculate timeout intervals that need accuracy across clock changes.

If the deadline has already expired before calling `get`, the code above throws `TimeoutException` because the budget is exhausted; it still **does not automatically cancel the Future**. If policy requires cancelling when the deadline expires, call `cancel(true)` explicitly and handle the cancellation outcome.

### 8.1. Sharing One Budget Across Multiple Futures

A common mistake is waiting on each Future with the same timeout:

```java
for (Future<Result> future : futures) {
    future.get(2, TimeUnit.SECONDS);
}
```

If 10 Futures are sequentially incomplete, the total wait time can approach 20 seconds. Each `get` receives a fresh two-second budget.

If the total time requirement for the entire group is only two seconds, compute a shared budget:

```java
long startedAt = System.nanoTime();
long budget = TimeUnit.SECONDS.toNanos(2);

for (Future<Result> future : futures) {
    long remaining = budget - (System.nanoTime() - startedAt);

    if (remaining <= 0) {
        throw new TimeoutException("Hết deadline chung");
    }

    Result result = future.get(remaining, TimeUnit.NANOSECONDS);
    consume(result);
}
```

This is a skeleton example; in a real application, decide what happens to the remaining Futures when the shared deadline expires: continue in the background, cancel all, or transition to a partial result state.

## 9. Distinguishing Exceptions When Retrieving Results

Exceptions from `Future.get` have different meanings:

| Exception | Meaning | Handling approach |
|---|---|---|
| `TimeoutException` | The wait timed out, Future may still be running | Decide whether to continue waiting, return pending status, or request cancellation |
| `CancellationException` | Future was cancelled | Handle as a cancellation result |
| `ExecutionException` | Task completed with an exception | Inspect `getCause()` to handle the underlying error |
| `InterruptedException` | Waiting caller thread was interrupted | Propagate exception or restore interrupt status |

Branching example:

```java
try {
    Result result = future.get(1, TimeUnit.SECONDS);
    handle(result);
} catch (TimeoutException ex) {
    // Chưa có kết luận task thành công hay thất bại.
    markPending();
} catch (CancellationException ex) {
    markCancelled();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    reportFailure(cause);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Tầng gọi quyết định hủy, trả về hoặc dừng luồng xử lý.
}
```

Do not lump everything into one `catch (Exception)` branch and return null. Doing so prevents the system from distinguishing wait timeout, actual task error, cancellation, and caller interrupt signals.

## 10. Timeout and Cancel in a Complete Workflow

A common policy is: wait within a deadline; if it expires, send a cancellation request; then note that cancellation is a best-effort request.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimeoutThenCancel {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<String> future = executor.submit(new Callable<String>() {
            @Override
            public String call() throws Exception {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneStep();
                }
                throw new InterruptedException("Task nhận yêu cầu dừng");
            }

            private void doOneStep() throws InterruptedException {
                Thread.sleep(100);
            }
        });

        try {
            String value = future.get(300, TimeUnit.MILLISECONDS);
            System.out.println(value);
        } catch (TimeoutException ex) {
            boolean accepted = future.cancel(true);
            System.out.println("Cancellation accepted: " + accepted);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            future.cancel(true);
        } catch (ExecutionException ex) {
            System.err.println("Task failed: " + ex.getCause());
        } catch (CancellationException ex) {
            System.out.println("Task cancelled");
        } finally {
            executor.shutdown();
        }
    }
}
```

Points to read correctly:

- Timeout is when the caller decides not to wait any longer in this `get` call.
- `cancel(true)` is a separate action sent after the timeout.
- `accepted == true` indicates the Future accepted transitioning to the cancelled state, **not proof that the worker has physically stopped**.
- `shutdown()` stops accepting new tasks and lets running tasks continue; it does not replace cancelling a specific Future.
- If the task does not cooperate with interrupts, the executor may still have active workers after `shutdown`.

The example above illustrates control flow. In a real application, establish cleanup policies, timeout/cancel metrics, and handling for tasks continuing after cancellation.

## 11. Executor Shutdown Is Not Equivalent to Future Timeout

Four APIs are often confused:

| API | Effect |
|---|---|
| `future.get(timeout, unit)` | Limits how long the caller waits for one result |
| `future.cancel(true)` | Requests cancelling a specific computation and may interrupt the worker |
| `executor.shutdown()` | Stops accepting new tasks; lets already-accepted tasks continue to completion |
| `executor.shutdownNow()` | Attempts to interrupt workers and returns queued tasks that have not started |

`shutdownNow()` is best-effort. Running tasks may ignore interrupts; already-started tasks may continue side effects. Queued tasks returned from shutdownNow have not been executed, and re-handling that list is the application's responsibility.

If only one request times out, usually do not call `shutdownNow()` on a shared executor because it affects other requests. Cancel the specific `Future` or manage tasks by an isolated unit.

## 12. invokeAll with Timeout Has Different Semantics from a Series of get(timeout)

`ExecutorService.invokeAll(tasks, timeout, unit)` executes a group of tasks and returns a list of Futures when all complete or on timeout. Under the API contract, tasks that have not completed when the method returns due to timeout are cancelled.

This differs from calling `get(timeout)` manually on each Future: `get(timeout)` does not automatically cancel tasks on expiry, whereas `invokeAll` has the rule of cancelling unfinished tasks when the call's overall timeout finishes.

```java
List<Callable<Result>> tasks = buildTasks();

try {
    List<Future<Result>> futures =
            executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

    for (Future<Result> future : futures) {
        if (future.isCancelled()) {
            recordTimedOutTask();
        } else {
            try {
                consume(future.get());
            } catch (ExecutionException ex) {
                recordFailure(ex.getCause());
            }
        }
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

`invokeAll` is suitable when a **shared deadline for a group of tasks** is needed and unfinished tasks should be cancelled per the API contract. Even so, cancellation still relies on Future semantics and interrupt cooperation; there is no guarantee of forcibly stopping code.

## 13. CompletableFuture.orTimeout Is Not a Computation-Stopping Mechanism

In modern Java, `CompletableFuture` has timeout utilities:

- `orTimeout(timeout, unit)` completes the CompletableFuture abnormally with `TimeoutException` if it has not completed within the specified time.
- `completeOnTimeout(value, timeout, unit)` completes normally with a fallback value if it has not completed yet.

Example:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(this::callRemote);

result.orTimeout(500, TimeUnit.MILLISECONDS);
```

**Do not interpret `orTimeout` as automatically interrupting or stopping the `callRemote` method.** It controls the completion state of the CompletableFuture; the underlying computation may still keep running depending on the executor and implementation. If underlying resources must be cancelled, a cancellation mechanism connected to the I/O API or source task is needed.

Similarly, `CompletableFuture.cancel(boolean)` does not use the `mayInterruptIfRunning` parameter to interrupt the executing thread in the standard CompletableFuture implementation; this parameter has no effect on interrupting the computation. Distinguish cancelling a future stage from actually cancelling a network request, database query, or lower-level I/O task.

`orTimeout` and `completeOnTimeout` have existed since Java 9; they are modern APIs, yet they do not change the core principle: **a wait/result timeout does not by itself prove the underlying work has stopped**.

## 14. Application-Layer Timeout and I/O-Layer Timeout

A task may perform multiple steps:

```text
Caller
  |
  | Future.get(timeout)
  v
Executor queue
  |
  v
Task bắt đầu
  |
  +--> chờ connection pool
  |
  +--> gọi HTTP
  |
  +--> chờ database
  |
  +--> xử lý kết quả
  |
  v
Future hoàn tất
```

A timeout at `Future.get` only limits how long the caller waits for the entire task. It does not automatically set timeouts for individual operations inside.

If the task is waiting on a connection pool or HTTP client, configure corresponding timeouts at those layers:

- Connection acquisition timeout.
- Connect timeout.
- Read/response timeout.
- Database query timeout.
- Deadline for the entire workflow.

When the caller times out while the task keeps running, downstream resources may continue to be held. Therefore, the system needs to propagate deadlines and cancellation down to every layer capable of supporting them, instead of merely wrapping the entire task with `Future.get(timeout)`.

## 15. Propagating Deadlines Instead of Setting Fresh Timeouts at Each Layer

Suppose a request has a total budget of 2 seconds. If each layer waits 2 seconds on its own, a three-layer chain can drag on for nearly 6 seconds. Pass a **shared deadline** or remaining time instead.

Illustrative pattern:

```java
final class Deadline {
    private final long startedAt;
    private final long budgetNanos;

    Deadline(long timeout, TimeUnit unit) {
        this.startedAt = System.nanoTime();
        this.budgetNanos = unit.toNanos(timeout);
    }

    long remainingNanos() throws TimeoutException {
        long remaining =
                budgetNanos - (System.nanoTime() - startedAt);

        if (remaining <= 0) {
            throw new TimeoutException("Deadline exceeded");
        }
        return remaining;
    }
}
```

Layers share the same object:

```java
Deadline deadline = new Deadline(2, TimeUnit.SECONDS);

Future<Connection> connectionFuture =
        executor.submit(this::acquireConnection);

Connection connection = connectionFuture.get(
        deadline.remainingNanos(), TimeUnit.NANOSECONDS);

Future<Response> responseFuture =
        executor.submit(() -> callRemote(connection));

Response response = responseFuture.get(
        deadline.remainingNanos(), TimeUnit.NANOSECONDS);
```

Each wait uses **remaining time**, not resetting the full two seconds. In real code, the deadline must be passed explicitly across module boundaries and mapped to HTTP/database timeout APIs. If one layer throws timeout, the caller must decide whether to cancel running tasks.

## 16. Common Design Mistakes

| Wrong practice | Consequence | Appropriate practice |
|---|---|---|
| Catching `TimeoutException` and thinking the task stopped | Task continues consuming workers/resources | Explicitly decide whether to call cancel or let run in background |
| Calling `cancel(true)` and thinking the thread definitely exited | Task may ignore interrupt | Design cooperative cancellation and cleanup |
| Using the same fresh timeout for each Future | Group total time exceeds budget | Use a shared deadline, compute remaining time |
| Calling `shutdownNow()` when one request times out on a shared pool | Affects other tasks/requests | Cancel the specific Future or separate executors by workload |
| Swallowing `InterruptedException` | Loses caller/worker cancellation signal | Propagate exception or restore interrupt |
| Treating `isDone()` as success | Task may have been cancelled or ended with an error | Check `isCancelled` and read `get` |
| Treating `orTimeout` as interrupting the source | Underlying I/O or computation may still run | Wire cancellation to the source API |
| Using only a Future timeout for the whole workflow | Downstream may continue holding connections after timeout | Configure per-layer timeouts and propagate deadlines |
| Retrying immediately without limit on timeout | Increases load and creates duplicate tasks | Retry with limits, backoff, idempotency, and deadlines |

## 17. Choosing a Policy Based on Business Needs

There is no single right response for every timeout. Classify them:

| Task type | When caller wait expires | Typically appropriate policy |
|---|---|---|
| Pure computation, result no longer needed | Cancel if task can cooperate | `cancel(true)` and check interrupt |
| Report generation that can finish in background | May let task continue | Save job state and allow client to query later |
| External service call with its own timeout | Need to stop source request if possible | Use HTTP client timeout/cancel, release connection |
| Critical data write | Cannot arbitrarily abandon midway | Design transactions, idempotency, and recovery states |
| Task group serving one request | May cancel remaining tasks when shared deadline expires | `invokeAll(timeout)` or separate Future/deadline management |
| Background task independent of request | Caller can stop waiting while job continues | Track job by ID and completion status |

Decide in advance: is timeout **returning early to the caller**, **cancelling the work**, or **moving the work to background processing**? These three policies lead to different architectures and metrics.

## 18. Practice Exercises

**Scenario:** A reporting system submits file-generation tasks to an executor. An HTTP API needs to respond within 500 ms, while some reports can take several seconds.

### Exercise A — Proving Timeout Does Not Cancel

1. Submit a `Callable` that sleeps two seconds and returns a string.
2. Call `get(500, MILLISECONDS)`.
3. Catch `TimeoutException` and print `isDone`/`isCancelled`.
4. Wait further and call `get` again.
5. Explain why the task still returns a result.

### Exercise B — Cancelling with Interrupt

1. Create a loop task that checks `Thread.currentThread().isInterrupted()`.
2. Call `get(timeout)` and on timeout call `cancel(true)`.
3. Log at the point the task receives the interrupt and inside `finally`.
4. Compare with a task that intentionally ignores interrupts.
5. Explain why a cancelled Future does not prove the worker has exited.

### Exercise C — Shared Deadline

1. Submit three Futures.
2. Set a total 2-second budget starting before the first submission.
3. Retrieve each Future's result using remaining time.
4. Compare with calling `get(2, SECONDS)` on each Future.
5. Specify what happens to the remaining Futures when the shared budget expires.

### Exercise D — invokeAll and get(timeout)

1. Create three Callables with different processing times.
2. Try `invokeAll(tasks, timeout, unit)`.
3. Inspect which Futures were cancelled after invokeAll returns due to timeout.
4. Compare with submitting each task and only calling `get(timeout)` on one Future.
5. Explain why the two APIs have different contracts.

### Exercise E — Timeout at the HTTP Layer

Design a workflow consisting of waiting for a connection, calling HTTP, and processing the response. Identify timeouts for each layer, the total deadline, and the cancellation mechanism to prevent the task from still holding a connection after the caller already returned a timeout.

**Completion criteria:** accurately distinguish `TimeoutException` from `CancellationException`, explain `cancel(true/false)` semantics, handle interrupts, use shared deadlines, and do not assume Future timeout automatically stops I/O.

## 19. Key Takeaways

- `Future.get(timeout, unit)` only limits **how long the caller waits**; `TimeoutException` does not automatically cancel the task.
- After a timeout, the Future may still be running, waiting in the queue, or complete right afterward.
- `cancel(false)` requests cancellation without interrupting a running worker; `cancel(true)` may send an interrupt if the task is running.
- Interrupt is a cooperative signal. The task must check it or use interruptible APIs; Java does not safely force-stop threads.
- After a Future is cancelled, `get()` throws `CancellationException`; `isDone()` is also true for normally completed, abnormally completed, or cancelled tasks.
- `InterruptedException` concerns the caller thread being interrupted while waiting; propagate the exception or restore interrupt status.
- `ExecutionException` reports task failure; inspect `getCause()` to handle the original error.
- The timeout of `get` starts from when `get` is called. Use `System.nanoTime()` and remaining time if you need a deadline counted from submit or a shared deadline across multiple layers.
- `invokeAll(timeout)` has a contract to cancel unfinished tasks when time expires; different from individual `Future.get(timeout)` calls.
- `CompletableFuture.orTimeout` changes the completion state of the future, but does not guarantee stopping the underlying computation or I/O.
- Caller-side timeouts need to be coordinated with timeouts/cancellation at HTTP, database, connection pool, and downstream resources.

### Standard References

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Java SE API — TimeoutException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeoutException.html)
- [Java SE API — CancellationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CancellationException.html)
- [Java SE API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
