# Waiting for Results with get and Timed get

## 1. Why Must We Wait for a Future?

When submitting an asynchronous task with `ExecutorService.submit(...)`, the program receives a `Future<V>` object. The Future represents a result that may not yet be ready at submission time. The calling thread can continue doing other work, check status, or **wait for the result** when actually needed.

The two most important waiting methods:

- `get()`: waits until the task completes, without setting a wait time limit.
- `get(timeout, unit)`: waits at most the specified duration; if no result is available when the time expires, throws `TimeoutException`.

Both can return a result of type `V`, but can also report an error or cancelled state. Understanding the difference between **task completion**, **calling thread wait timeout**, and **task cancellation** is essential for building stable concurrent applications.

Example:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() throws Exception {
            Thread.sleep(300);
            return 42;
        }
    });

    Integer result = future.get();
    System.out.println(result); // 42
} finally {
    executor.shutdown();
}
```

The calling thread blocks at `get()` until the Callable returns, throws an error, or the Future is cancelled. This wait only blocks **the thread calling get**, which does not mean the entire program stops.

`Future` and related APIs were introduced in Java 5 and remain useful in modern Java when waiting for a computation result in a controlled manner.

## 2. The Contracts of get() and get(timeout, unit)

Two main signatures:

```java
V get() throws InterruptedException, ExecutionException;

V get(long timeout, TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
```

| Method | Waiting behavior | On success | When result is not yet available |
| --- | --- | --- | --- |
| `get()` | Waits indefinitely until the Future completes | Returns result `V` | Continues waiting |
| `get(timeout, unit)` | Waits at most the specified duration | Returns result `V` | Throws `TimeoutException` |

Points to understand:

1. `get()` does not automatically set a timeout. If a task gets stuck and never completes, the calling thread may wait for a very long time.
2. `get(timeout, unit)` limits **the wait time of that call**, not the total execution time of the task.
3. `TimeoutException` is not synonymous with the task failing or being cancelled.
4. If the Future already completed before the call, `get` can return the result immediately without waiting the full duration.
5. If the task completed with an error, both forms of `get` throw `ExecutionException`; if the Future was cancelled, `get` throws `CancellationException`.

The `unit` parameter is a constant of `TimeUnit`, such as `MILLISECONDS`, `SECONDS`, or `MINUTES`. Never pass a duration number without a unit.

## 3. get() Blocks the Calling Thread Until a Result Is Available

`get()` is suitable when the result is required to perform the next step and waiting poses no issue for the current thread.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BlockingGetDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(500);
                    return "report-ready";
                }
            });

            System.out.println("Đã gửi yêu cầu");

            // Luồng main chờ tại đây đến khi task hoàn tất.
            String report = future.get();

            System.out.println("Nhận kết quả: " + report);
        } finally {
            executor.shutdown();
        }
    }
}
```

Execution flow can be visualized as:

```text
Luồng main                         Worker
----------                         ------
submit(task) --------------------> bắt đầu call()
in "Đã gửi yêu cầu"                xử lý
get() -- chờ --------------------> hoàn tất, trả "report-ready"
nhận kết quả
in kết quả
```

While `main` waits, the worker can continue executing the task. If the executor has multiple workers, other tasks can still run.

**Do not call `get()` just to check whether a task has finished.** Use `isDone()` if you only need to observe status without blocking the thread.

## 4. get(timeout, unit): Limiting Wait Time

When a result is only valuable if it arrives within a deadline, use `get(timeout, unit)`:

```java
import java.util.concurrent.*;

public class TimedGetDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(200);
                return "completed";
            });

            try {
                String result = future.get(1, TimeUnit.SECONDS);
                System.out.println(result);
            } catch (TimeoutException ex) {
                System.out.println("Hết thời gian chờ");
            } catch (ExecutionException ex) {
                System.out.println("Task lỗi: " + ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.out.println("Luồng chờ bị interrupt");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The lambda in the example requires Java 8+. A Java 5-compatible way is creating an anonymous `Callable<String>` class; the timed get contract remains unchanged.

If the task returns a result after 200 ms, a call waiting at most one second will receive the result. If the task has not completed when the wait deadline expires, the call throws `TimeoutException`.

Timeout is a limit for **the waiting thread**. It does not say that the task is only allowed to run for one second, nor does it mean the executor has stopped the task.

## 5. TimeoutException Does Not Automatically Cancel the Task

This is a very easy point to misunderstand:

```java
try {
    String value = future.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    // Chỉ biết lần chờ này đã hết hạn.
}
```

After catching `TimeoutException`:

- The Future usually still represents the same computation.
- The task may still be running, waiting for a worker, or may complete immediately afterward.
- The task may also complete right around the time the timeout is detected; the outcome depends on when the Future's state is observed. Do not deduce that the task is definitely still running solely from a timeout exception.
- The caller can continue waiting with another `get` call, check `isDone()`, or explicitly call `cancel(...)` according to policy.
- If not cancelled, the task can still complete and the result can be retrieved later.

Illustrative example:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<String> future = executor.submit(() -> {
        Thread.sleep(500);
        return "ready";
    });

    try {
        System.out.println(future.get(50, TimeUnit.MILLISECONDS));
    } catch (TimeoutException ex) {
        System.out.println("Chưa có kết quả trong 50 ms");
    }

    // Task chưa bị hủy; lần get tiếp theo có thể nhận kết quả.
    System.out.println(future.get()); // ready
} finally {
    executor.shutdown();
}
```

The expired `get(50, ...)` call does not change the task status to cancelled. The second `get()` continues waiting on the same Future and can receive the result when the task completes.

If the application wants to stop work when the result is no longer needed, express it explicitly with `future.cancel(true)` or another business cancellation mechanism. Do not attach implicit cancellation behavior to catching `TimeoutException`.

## 6. Exceptions to Handle When Waiting

The `get` methods can terminate in several ways:

| Exception | Cause | Meaning |
| --- | --- | --- |
| `InterruptedException` | Calling thread waiting was interrupted | The wait call was interrupted; does not assert the task failed |
| `ExecutionException` | Task ended by throwing an exception | Retrieve root cause via `getCause()` |
| `TimeoutException` | Timed get deadline expired without a result | Only the current wait expired |
| `CancellationException` | Future was cancelled | No normal result left to retrieve |

`CancellationException` is an unchecked exception so it does not appear in the `throws` declaration of `get`, yet it still must be handled if the application allows task cancellation.

Example handling them separately:

```java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
    use(result);
} catch (TimeoutException ex) {
    handleTimeout();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    handleTaskFailure(cause);
} catch (CancellationException ex) {
    handleCancellation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

The methods `use`, `handleTimeout`, `handleTaskFailure`, and `handleCancellation` are hypothetical business functions. The goal of the example is to distinguish the four scenarios, rather than collapsing everything into a single generic error.

## 7. Handling InterruptedException Properly

When the thread calling `get()` is interrupted, the method throws `InterruptedException`. This usually means another component is requesting the waiting thread to stop work or respond to a cancellation signal.

Valid options:

- **Propagate the exception** if the current method signature permits and the upper layer is responsible for handling it.
- **Restore the interrupt flag** using `Thread.currentThread().interrupt()` if catching the exception without propagating it.
- **Convert to a business result or error** only when the application contract specifies it clearly, while not swallowing the interrupt signal.

Example:

```java
String awaitResult(Future<String> future)
        throws InterruptedException, ExecutionException {
    return future.get();
}
```

If the calling layer is responsible for handling interrupts, you can let the exception propagate. If it cannot be propagated:

```java
String awaitResultSafely(Future<String> future) {
    try {
        return future.get();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return null;
    } catch (ExecutionException ex) {
        throw new IllegalStateException("Task failed", ex.getCause());
    }
}
```

The `null` value in the example is only an illustrative choice and may be inappropriate if `null` is also a valid result. Real APIs should use a dedicated result type or exception to clearly distinguish being interrupted from having no data.

Never catch `InterruptedException` and ignore it while continuing to wait as if nothing happened. Doing so can prevent shutdown or task cancellation from working as designed.

## 8. Checking Status Before Waiting: isDone and isCancelled

`Future` provides two non-blocking checks:

- `isDone()`: returns `true` if the task completed, failed, or was cancelled.
- `isCancelled()`: returns `true` if the task was cancelled.

Example:

```java
if (future.isDone()) {
    try {
        Object result = future.get();
        System.out.println("Task hoàn tất: " + result);
    } catch (ExecutionException ex) {
        System.out.println("Task lỗi: " + ex.getCause());
    } catch (CancellationException ex) {
        System.out.println("Task đã bị hủy");
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
} else {
    System.out.println("Task chưa hoàn tất");
}
```

When `isDone()` returns `true`, calling `get()` no longer waits for the task to finish running, yet it can still throw `ExecutionException` or `CancellationException`.

Do not write logic requiring atomicity in the form:

```java
if (!future.isDone()) {
    // Giả định task chắc chắn chưa hoàn tất ở các dòng tiếp theo
}
```

The state can change right after the check. `isDone()` is a point-in-time observation, not a lock guarding future state.

## 9. Multiple get Calls and Overall Deadlines

Each `get(timeout, unit)` call has its own wait duration. If repeated multiple times with the same timeout, the total wait time can exceed the timeout desired by the application.

For example, calling `get(2, SECONDS)` three times after three timeouts can wait nearly six seconds in total. If the business requirement is that **the entire process may wait at most two seconds**, compute a shared deadline and pass the remaining time to each wait.

```java
import java.util.concurrent.*;

static <T> T getBeforeDeadline(
        Future<T> future,
        long timeout,
        TimeUnit unit
) throws InterruptedException, ExecutionException, TimeoutException {
    long timeoutNanos = unit.toNanos(timeout);
    long deadline = System.nanoTime() + timeoutNanos;

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0L) {
        // get(0, unit) vẫn có thể trả ngay nếu Future đã hoàn tất.
        return future.get(0, TimeUnit.NANOSECONDS);
    }

    return future.get(remaining, TimeUnit.NANOSECONDS);
}
```

The code uses `System.nanoTime()` to measure elapsed time, not `System.currentTimeMillis()`, which reflects the wall clock that may be adjusted. Computing deadlines via the difference between two nanoTime values is suitable for typical practical timeouts smaller than the overflow span of `long`.

In a workflow with multiple wait steps, recalculate `remaining` from the same deadline before each `get`, instead of resetting the full timeout at each step.

## 10. Waiting for Multiple Futures Without Unintentionally Extending the Deadline

Suppose there are multiple tasks and the application wants to collect each Future's result within one shared overall deadline. Do not re-grant the full time budget to every Future.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

public class SharedDeadlineDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int i = 1; i <= 3; i++) {
                final int value = i;
                futures.add(executor.submit(() -> {
                    Thread.sleep(value * 300L);
                    return value * 10;
                }));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(1);

            for (Future<Integer> future : futures) {
                long remaining = deadline - System.nanoTime();

                if (remaining <= 0L) {
                    System.out.println("Đã hết ngân sách chờ chung");
                    break;
                }

                try {
                    Integer result = future.get(
                            remaining, TimeUnit.NANOSECONDS
                    );
                    System.out.println(result);
                } catch (TimeoutException ex) {
                    System.out.println("Một kết quả chưa kịp hoàn tất");
                    break;
                } catch (ExecutionException ex) {
                    System.out.println("Task lỗi: " + ex.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The example illustrates a shared one-second deadline for the result-collection loop. Submitted tasks may still continue running after the loop stops due to timeout; `break` only stops waiting for Futures on the main thread.

If policy requires cancelling remaining tasks when the deadline expires, actively iterate over incomplete Futures and call `cancel(true)`. Otherwise, let them complete in the background or continue collecting results later according to business requirements.

## 11. get Can Cause Deadlock or Worker Starvation

Because `get()` is a blocking operation, be careful when calling it **inside a worker belonging to the same executor**.

Example structure with deadlock risk:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> outer = executor.submit(() -> {
    Future<Integer> inner = executor.submit(() -> 42);
    return inner.get(); // Worker duy nhất đang chờ task inner
});
```

The executor only has one worker. The `outer` task occupies the worker and waits for `inner`, while `inner` sits in the queue with no free worker to run it. `outer.get()` on another thread may wait indefinitely.

This is a form of **thread-starvation deadlock**. With a multi-worker pool, the same situation can still occur if all workers block waiting for tasks sitting in the same queue.

How to avoid:

- Do not block workers waiting for other tasks scheduled on the same pool if it can exhaust workers.
- Separate executors or allocate resources appropriately when a nested waiting model is genuinely needed.
- Use a composition API like `CompletableFuture` to chain asynchronous steps when appropriate.
- Avoid calling `get()` on event loops or UI/request-handling threads that must keep serving other work.

Timed get does not solve deadlock on its own; it only lets the waiting thread exit after the deadline, while the task may still remain in the queue.

## 12. get and Memory Visibility Guarantees

`Future` has a memory consistency guarantee: **actions taken by the asynchronous computation happen-before actions following a successful result retrieval via `Future.get()` in another thread**.

This ensures the receiving thread sees the result and changes made before the task completed according to the JMM contract.

```java
final class ResultBox {
    int value;
}

ResultBox box = new ResultBox();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        box.value = 42;
        return box.value;
    }
});

Integer result = future.get();
System.out.println(result);   // 42
System.out.println(box.value); // 42 theo bảo đảm memory consistency của Future.get()
```

The example assumes `box` is not concurrently modified by another thread. Completing `get()` establishes a publication relationship for actions in the task before returning the result.

This guarantee does not automatically protect new writes occurring **after the task completes**, nor does it make a mutable object safe if multiple threads continue concurrent reads/writes without synchronization.

With timed get, when the method **returns a result successfully**, the corresponding memory consistency guarantee still applies. If it throws `TimeoutException`, no task result is received on that call; a timeout must not be treated as a task-completion synchronization point.

## 13. Choosing get or Timed get?

| Need | Choice | Reason |
| --- | --- | --- |
| Result is mandatory and current thread can wait | `get()` | Simple, no need to handle timeout manually |
| Result is only useful within a time window | `get(timeout, unit)` | Allows switching to fallback or reporting timeout |
| Quickly check if task has finished | `isDone()` | Does not block the thread |
| Wait for tasks within a total multi-step budget | Shared deadline + timed get with remaining time | Does not reset timeout at every step |
| Need to stop task when result is no longer needed | `cancel(true)` after timeout/cancellation decision | Requests the task to respond to interrupt |
| Need to compose multiple async steps without blocking | Consider `CompletableFuture` (Java 8+) | Chains/combines completion instead of synchronous waiting |

Situations where untimed `get()` should be avoided:

- UI threads that must keep processing events.
- Event loops or threads serving multiple requests that need to maintain responsiveness.
- A worker waiting for another task in the same pool with a risk of worker exhaustion.
- Results depending on external services that may hang or respond too slowly.

If choosing timed get, define what happens after a timeout: return fallback, report error, continue waiting, cancel the task, or switch to another source. **Timeout is an application contract decision**, not just a number placed in code.

## 14. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking `get(timeout, unit)` automatically cancels the task | Task may keep running after timeout | Call `cancel` separately if policy requires |
| Using `get()` for a task that might hang indefinitely | Calling thread may be blocked indefinitely | Use timeout or appropriate completion mechanism |
| Calling timed get repeatedly with a fresh full timeout | Total wait time exceeds business deadline | Use a shared deadline and calculate remaining time |
| Treating `TimeoutException` as an error from `call()` | Confuses caller timeout with task error | Distinguish TimeoutException and ExecutionException |
| Not handling `ExecutionException.getCause()` | Loses the actual cause of the task failure | Classify the cause |
| Catching `InterruptedException` and ignoring it | Loses the cancellation/termination signal | Propagate or restore interrupt |
| Thinking `isDone()` means success | Task may have failed or been cancelled | Call get and handle the corresponding status |
| Assuming `get() == null` means unfinished | Callable can validly return null | Use isDone and a result contract |
| Blocking a worker with get waiting on a task in the same pool | Can cause thread-starvation deadlock | Avoid nested waiting or design suitable executor/composition |
| Stopping the collection loop on timeout but forgetting remaining tasks | Background tasks continue consuming resources | Clearly decide whether to continue, cancel, or collect later |

## 15. Practice Exercises

**Exercise 1 — Basic get.** Write a `Callable<Integer>` returning the sum from 1 to 100. Submit via `ExecutorService`, call `get()`, and explain which thread waits and which thread executes `call()`.

**Exercise 2 — Timed get.** Create a task that sleeps 500 ms and returns a result. Call `get(100, TimeUnit.MILLISECONDS)`; catch `TimeoutException`, then call `get()` again. Explain why the second call can still receive the result.

**Exercise 3 — Timeout is not cancellation.** Repeat Exercise 2, but call `cancel(true)` after timeout. Modify the task to catch `InterruptedException` and stop cooperatively. Observe `get()` after cancellation.

**Exercise 4 — Shared deadline.** Submit three Callables with different execution times. Collect results within a total deadline of one second using `System.nanoTime()` and remaining time. Explain why you do not reuse a one-second timeout for each Future.

**Exercise 5 — Distinguishing exceptions.** Create a task throwing `IllegalArgumentException`, a cancelled task, and a task completing after timeout. For each Future, predict what result `get` will return or which exception it will throw.

**Exercise 6 — Deadlock.** Using a single-thread executor, submit an outer task that submits an inner task to the same executor and calls `get()`. Explain why the worker cannot run the inner task. Propose a design that does not block a worker waiting on its own pool.

## 16. Key Takeaways

- **`Future.get()` waits indefinitely** until the computation completes; **`get(timeout, unit)` only waits at most the passed duration**.
- `TimeoutException` reports that the caller's wait time expired; it **does not automatically cancel the task**. To cancel, call `cancel` and design the task to respond to interrupts.
- Distinguish `ExecutionException` (task failed), `InterruptedException` (waiting thread interrupted), `TimeoutException` (wait deadline expired), and `CancellationException` (Future was cancelled).
- If a shared deadline is needed across multiple waits, use `System.nanoTime()` and compute remaining time; do not re-grant the full timeout for every Future.
- `isDone()` is not synonymous with success; the task may have completed normally, failed, or been cancelled.
- `get()` is a blocking operation that can cause latency or thread-starvation deadlock if used in an unsuitable worker/event loop.
- When `get()` returns a result successfully, Future's memory consistency guarantee publishes actions in the computation to the receiving thread; subsequent mutable modifications still require separate synchronization.
