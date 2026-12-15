# Waiting for Results with Timeouts and Handling ExecutionException

When submitting a task via `ExecutorService.submit(...)`, the program receives a `Future<V>` representing a result that will become available in the future. You can call `get()` to wait for the result, or `get(timeout, unit)` to wait only for a bounded duration.

Two situations requiring separate handling are **timeouts** and **task failures**. `TimeoutException` indicates the result was not ready within the wait limit; it does not stop the task itself. `ExecutionException` indicates the task ended with an error; the actual cause lies in `getCause()`. In addition, the waiting thread can be interrupted, so `InterruptedException` must be handled properly.

## 1. Future and Waiting for Results

`Future<V>` represents the outcome of an asynchronous task. After submission, the executor can run the task on another thread while the calling thread continues doing other work.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureGetDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(300);
                return "Task completed";
            });

            String result = future.get();
            System.out.println(result);
        }
    }
}
```

`future.get()` waits indefinitely until the task completes, is cancelled, or the waiting thread is interrupted. If the task runs longer than expected, the calling thread may end up waiting without bound.

Java 21 allows using `ExecutorService` in `try-with-resources` because the interface extends `AutoCloseable`. Upon exiting the block, `close()` performs an orderly shutdown and waits for submitted tasks to terminate. This is convenient for managing the executor lifecycle, though keep in mind that closing the executor can also wait on still-running tasks.

## 2. Using get(timeout, unit) to Bound Wait Time

`Future` provides the overload:

```java
V get(long timeout, TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
```

The method waits at most for the specified duration. If the result becomes available before the timeout expires, it returns the result. If time expires before the task completes, it throws `TimeoutException`.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(2_000);
                return "Completed";
            });

            try {
                String result = future.get(500, TimeUnit.MILLISECONDS);
                System.out.println(result);
            } catch (TimeoutException e) {
                future.cancel(true);
                System.out.println("No result after 500 ms");
            } catch (InterruptedException e) {
                future.cancel(true);
                Thread.currentThread().interrupt();
                System.out.println("Waiting thread was interrupted");
            } catch (ExecutionException e) {
                System.out.println("Task failed: " + e.getCause());
            }
        }
    }
}
```

If the task takes around two seconds but the program only waits 500 ms, `get` throws `TimeoutException`. The timeout here only limits how long the calling thread waits for the result; the task may still be running inside the executor.

The timeout passed is a relative duration, not a wall-clock timestamp. Specify the unit with `TimeUnit` to keep code readable and avoid manual conversion errors across milliseconds, seconds, or nanoseconds.

## 3. A Timeout Does Not Automatically Cancel the Task

A common mistake is assuming that when `get(timeout, unit)` throws `TimeoutException`, the task is automatically stopped. In reality, the `Future` may still be running. If the result is no longer needed, the program must explicitly request cancellation:

```java
try {
    String result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException e) {
    boolean cancellationRequested = future.cancel(true);
    System.out.println("Cancellation requested: " + cancellationRequested);
}
```

`cancel(true)` requests task cancellation and permits interrupting the thread running the task, if any. The return value indicates whether the cancellation request was accepted; it does not prove that all internal work stopped immediately.

To respond to interrupts, a task must use interruptible operations or actively check the interrupt status. For example:

```java
Future<String> future = executor.submit(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            // Execute a bounded unit of work.
            Thread.sleep(100); // Wait point capable of responding to interrupt.
        }
        return "Task stopped";
    } catch (InterruptedException e) {
        // Task exits upon cancellation request.
        Thread.currentThread().interrupt();
        return "Interrupted";
    }
});
```

The example above illustrates cooperating with interrupts; in production code, the loop should have a business termination condition and resources should be closed in `finally` or `try-with-resources`. Never swallow `InterruptedException` and keep running as if nothing happened.

If the task is executing a native call or a library that ignores interrupts, `cancel(true)` cannot guarantee stopping the work immediately. Consequently, a `Future.get` timeout does not equate to a hard bound on the task's lifetime or executor closing time.

## 4. Handling ExecutionException and Extracting the Root Cause

When a submitted task terminates with an exception, calling `get()` or `get(timeout, unit)` throws `ExecutionException`. This exception is a wrapper; the actual error thrown by the task is obtained via `getCause()`.

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutionExceptionDemo {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Callable<String> failingTask = () -> {
                throw new IOException("Unable to read data");
            };
            Future<String> future = executor.submit(failingTask);

            try {
                System.out.println(future.get());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Waiting thread was interrupted");
            } catch (ExecutionException e) {
                Throwable cause = e.getCause();
                System.out.println("Root error type: " + cause.getClass().getSimpleName());
                System.out.println("Message: " + cause.getMessage());
            }
        }
    }
}
```

Sample output:

```text
Root error type: IOException
Message: Unable to read data
```

Do not just log `ExecutionException` while ignoring `getCause()`, as the underlying cause can become harder to identify. Depending on the calling method's contract, you can:

- Handle known causes, such as retrying transient failures when the operation is safe to retry.
- Rethrow the cause if the current API permits declaring that exception type.
- Wrap the cause in a business exception or `IllegalStateException`, preserving the cause so the stack trace is not lost.

Example wrapping the error:

```java
try {
    return future.get();
} catch (ExecutionException e) {
    throw new IllegalStateException("Unable to complete task", e.getCause());
}
```

Do not blindly retry every `ExecutionException`. The failure may be a data error, programming bug, or non-recoverable condition. Inspect the root cause and verify task idempotency before retrying.

## 5. Distinguishing Exceptions Thrown by Future.get

Common exceptions have distinct meanings:

| Exception | Meaning | Common handling |
|---|---|---|
| `TimeoutException` | No result available within the configured wait time | Decide whether to keep waiting, fall back, or call `cancel(...)` |
| `ExecutionException` | Task completed by throwing an error | Inspect `getCause()` and handle according to the root error type |
| `InterruptedException` | Waiting thread was interrupted | Perform necessary cancellation/cleanup; restore interrupt status if not rethrowing this exception |
| `CancellationException` | `Future` was cancelled before retrieving the result | Handle as a distinct cancelled state, not as a successful task |

`TimeoutException`, `ExecutionException`, and `InterruptedException` are checked exceptions in the signature of `get(timeout, unit)`. `CancellationException` is an unchecked exception. Do not lump all of them into a single `catch (Exception)` if the program must react differently to timeouts, task failures, and cancellation.

## 6. Handling InterruptedException Properly

`InterruptedException` is thrown when the waiting thread is interrupted. When this exception is thrown, the thread's interrupt status has usually been cleared. If the method cannot propagate `InterruptedException` to the caller and decides to convert it into another exception, restore the interrupt status:

```java
try {
    return future.get(1, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for task", e);
}
```

If the method signature allows declaring `throws InterruptedException`, you can perform necessary cleanup and rethrow the exception. When propagating `InterruptedException` itself, there is no need to call `Thread.currentThread().interrupt()` beforehand, because the caller receives the interrupt signal through the exception.

Do not write an empty catch block:

```java
try {
    future.get();
} catch (InterruptedException ignored) {
    // Wrong: swallows the interrupt signal.
}
```

Swallowing interrupts prevents higher-level code from seeing that a stop request occurred, causing shutdown or cancellation to malfunction.

## 7. Waiting on Multiple Futures with a Shared Deadline

If you pass a fresh `get(1, SECONDS)` timeout for each `Future` in a loop, total wait time can approach the number of Futures multiplied by one second. If the requirement is for the entire group of tasks to finish within a single shared deadline, compute the expiration instant once using `System.nanoTime()` and pass the remaining time to each `get`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static <T> List<T> collectBeforeDeadline(List<Future<T>> futures,
                                        long timeout,
                                        TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException {

    long deadline = System.nanoTime() + unit.toNanos(timeout);
    List<T> results = new ArrayList<>(futures.size());

    try {
        for (Future<T> future : futures) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Timeout expired for the entire task group");
            }

            results.add(future.get(remaining, TimeUnit.NANOSECONDS));
        }
        return results;
    } catch (TimeoutException | InterruptedException e) {
        for (Future<T> future : futures) {
            if (!future.isDone()) {
                future.cancel(true);
            }
        }
        throw e;
    }
}
```

A shared deadline prevents granting the full timeout anew to each `Future`. `System.nanoTime()` is suitable for elapsed-time measurement because it is unaffected by system wall-clock adjustments. The snippet cancels incomplete tasks when a timeout occurs or the waiting thread is interrupted; tasks still need to cooperate with interrupts to stop.

If a `Future` completes with an error, `ExecutionException` is propagated to the caller. Depending on requirements, the caller may also cancel remaining Futures in the `ExecutionException` handling branch. This example does not hardcode that policy because some systems prefer retaining other results for diagnostics.

## 8. Future Timeout Differs from End-to-End Request Timeout

`future.get(timeout, unit)` only bounds how long the current thread waits on a single `Future`. It does not automatically bound:

- How long the task continues running after `get` times out.
- How long closing the executor waits if the task fails to terminate.
- How long network or database calls inside the task take, unless those I/O APIs also configure timeouts.
- Total duration across multiple operations if each operation gets a fresh timeout instead of sharing a deadline.

In server applications, propagate the deadline or remaining time budget to each downstream layer. For example, if a request has 800 ms left, database and HTTP calls should use timeouts fitting that remaining budget rather than each layer waiting 5 seconds on its own.

Setting a timeout on a `Future` does not replace socket, HTTP client, JDBC driver, or connection pool timeouts. Every I/O API must be configured according to its own timeout contract; cancellation is only a cooperative request to stop work.

## 9. Combining Timeouts with ExecutorService and Virtual Threads

Java 21 lets you use a virtual-thread-per-task executor when each task performs primarily blocking I/O. Waiting on the `Future` works the same way:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class VirtualThreadTimeoutDemo {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(2_000); // Simulates blocking I/O.
                return "response";
            });

            try {
                String response = future.get(800, TimeUnit.MILLISECONDS);
                System.out.println(response);
            } catch (TimeoutException e) {
                future.cancel(true);
                System.out.println("Request timed out");
            }
        }
    }
}
```

`newVirtualThreadPerTaskExecutor()` creates a virtual thread for each submitted task. It does not automatically limit waiting requests or external service quotas. If downstream only permits a bounded number of concurrent calls, a connection pool, semaphore, or suitable throttling mechanism is still needed.

Upon exiting `try-with-resources`, `ExecutorService.close()` waits for the executor to finish shutting down. If a task ignores interrupts, closing the executor can take longer than the `Future.get` timeout. Therefore, tasks and underlying I/O APIs must have clear timeout/cancellation policies.

## 10. Common Errors and Remedies

| Symptom | Cause | Remedy |
|---|---|---|
| Waiting forever with no result | Calling `get()` without timeout on a task that may hang | Use `get(timeout, unit)` or an appropriate deadline |
| `TimeoutException` caught, yet task keeps running | Timeout only ends waiting for the result | Call `cancel(true)` if the task is no longer needed and ensure it responds to interrupts |
| Logging only `ExecutionException` | Ignoring the underlying exception thrown by the task | Extract `e.getCause()`, classify it, and preserve cause when wrapping |
| Retrying endlessly after `ExecutionException` | Failing to distinguish transient vs permanent errors | Retry only recoverable errors on operations safe to retry |
| Application fails to stop after interrupt | Catching and swallowing `InterruptedException` | Clean up, rethrow, or restore the interrupt flag |
| Total wait time exceeds budget | Granting a fresh timeout to each `Future` | Use a single shared deadline and compute remaining time |
| Executor takes long to close even though `Future` timed out | Task does not stop or internal I/O lacks timeouts | Design cooperative cancellation and I/O-level timeouts |
| `get()` throws `CancellationException` | `Future` was cancelled | Handle cancelled state separately from execution failures |

## 11. Checklist When Waiting on Future

- Use `get(timeout, unit)` when indefinite waiting is unacceptable.
- Treat `TimeoutException` as a timeout on the wait operation; explicitly decide whether to cancel the task.
- Use `cancel(true)` when requesting an interrupt and ensure the task can respond to interrupts.
- Extract the root cause via `ExecutionException.getCause()`.
- Do not automatically retry all errors; check error type and idempotency.
- Handle `InterruptedException` by rethrowing or restoring the interrupt status.
- Handle `CancellationException` as a distinct cancellation state.
- Use a shared deadline when multiple Futures must finish within one time budget.
- Configure database/network timeouts separately; a `Future` timeout does not automatically bound I/O.
- Remember that `ExecutorService.close()` waits for tasks to finish and cancellation does not forcibly kill non-cooperative code.

`Future.get(timeout, unit)` bounds how long you wait for a result, while `ExecutionException.getCause()` reveals the actual failure inside the task. Combining both mechanisms with explicit interrupt handling, cancellation, and deadlines gives Java 21 applications stronger control over asynchronous tasks while avoiding confusing a wait timeout with task termination.
