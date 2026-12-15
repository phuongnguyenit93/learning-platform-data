# Distinguishing Errors in Future from Errors Sent to an Uncaught Exception Handler

When a task running in a thread or executor throws an exception, how Java reports the error depends on how the task was launched. If an exception escapes directly from `Thread.run()` or from a task executed via `ThreadPoolExecutor.execute()`, the thread can terminate abnormally and `UncaughtExceptionHandler` is invoked. If the task is submitted via `ExecutorService.submit()`, the exception is typically stored in the `Future`; it does not escape the worker thread and therefore does not trigger the worker's uncaught handler.

This is a critical distinction when designing logging and monitoring. A default uncaught handler is not a global listener for all task failures. With `Future`, the application must read the result or observe the completion stage to detect errors.

## 1. Two Different Places to Observe Errors

Java has two common mechanisms:

- **Thread uncaught exception:** an exception escapes `run()` without being caught. The JVM invokes the thread's `Thread.UncaughtExceptionHandler`, or the thread group/JVM default handler mechanism.
- **Exception stored in a Future:** the executor or completion framework captures the exception as the task's failed outcome. The error is returned to the caller when reading the `Future` or handling a completion stage.

These two mechanisms serve two different boundaries. An uncaught handler observes a thread terminating due to an unhandled error. A `Future` represents the result of a task, allowing callers to retrieve the value, exception, or cancellation state.

| How the task is run | Where exception is stored/routed | Primary observation mechanism |
|---|---|---|
| `Thread.start()` with `Runnable` | Escapes `run()` | Uncaught exception handler |
| `ThreadPoolExecutor.execute()` | Exception escapes the task running on the worker | Worker handler; `afterExecute` also receives the throwable |
| `ExecutorService.submit()` | Stored in `Future` | `Future.get()` or `Future` completion |
| `CompletableFuture` async stage | Stored in exceptional completion state | `get()`, `join()`, `whenComplete()`, `handle()` |
| `ScheduledExecutorService.schedule()` | Stored in `ScheduledFuture` | `get()` on the future |

Note: `Executor.execute()` is an interface method and the `Executor` contract does not require every implementation to create threads. The descriptions of worker termination and uncaught handlers in the following sections apply specifically to `ThreadPoolExecutor` when tasks execute on worker threads.

## 2. Exceptions Escaping Directly from a Thread

When a thread runs a `Runnable` and an exception escapes `run()`, the JVM invokes the thread's uncaught handler. The handler receives the failing thread and the `Throwable` object:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf("Thread %s failed: %s%n", thread.getName(), error);
    error.printStackTrace(System.err);
};

Thread worker = Thread.ofPlatform()
        .name("direct-worker")
        .uncaughtExceptionHandler(handler)
        .start(() -> {
            throw new IllegalStateException("Task failed");
        });

worker.join();
```

`IllegalStateException` is not caught, so it escapes `run()`. The handler is invoked while the worker is terminating. `join()` only waits for the worker to finish; it does not rethrow the exception encountered by the worker.

`Runnable.run()` does not declare `throws` for checked exceptions. If the work can throw a checked exception, code running inside `Runnable` must catch and handle it or wrap it in an unchecked exception. With `Callable<V>`, checked exceptions can be thrown from `call()`, and when submitted they are stored in the `Future`.

The uncaught handler is only called when an exception actually escapes the thread. If `run()` catches the exception and logs it, returns, or throws another exception that is handled inside the thread, the handler is not invoked for the caught exception.

## 3. ThreadPoolExecutor.execute(): Exceptions Can Terminate Workers

With `ThreadPoolExecutor`, `execute(Runnable)` enqueues the task or hands it directly to a worker to run. The task is not wrapped in a `Future` solely to hold a result. If `Runnable.run()` throws an unchecked exception and the exception escapes the task, the worker thread executing the task may terminate abnormally.

You can attach a handler to workers using `ThreadFactory`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf("Worker %s terminated: %s%n", thread.getName(), error);
};

var factory = Thread.ofPlatform()
        .name("pool-worker-", 0)
        .uncaughtExceptionHandler(handler)
        .factory();

try (ExecutorService executor = Executors.newFixedThreadPool(2, factory)) {
    executor.execute(() -> {
        throw new IllegalStateException("Failure from execute");
    });
}
```

`Executors.newFixedThreadPool` uses `ThreadPoolExecutor`. For tasks submitted with `execute`, an exception escaping `Runnable.run()` can terminate the worker; the uncaught handler attached to the worker receives the error. When the pool has not been shut down and needs to maintain its worker count, `ThreadPoolExecutor` can create a replacement worker.

Do not infer that every executor always behaves this way. Another `Executor` may run tasks on the calling thread, catch exceptions, or apply its own policy. Always read the contract of the implementation in use.

## 4. ExecutorService.submit(): Exceptions Are Stored in Future

`submit()` returns a `Future` to track task outcomes. In `ThreadPoolExecutor`, the task is wrapped in a `FutureTask`. `FutureTask.run()` catches exceptions thrown by `Callable.call()` or `Runnable.run()` and stores them as the future's abnormal completion state.

Example:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    Future<String> future = executor.submit(() -> {
        throw new IllegalStateException("Failure from submit");
    });

    try {
        String result = future.get();
        System.out.println(result);
    } catch (ExecutionException ex) {
        Throwable taskFailure = ex.getCause();
        System.err.println("Task failed: " + taskFailure);
    }
}
```

In the example, `IllegalStateException` is captured in the `Future`. The worker thread never sees an exception escape `run()`, because `FutureTask` caught it. Consequently, the worker's uncaught handler is not called for this task's error. `future.get()` throws `ExecutionException`, and `getCause()` returns the original exception.

`Future` captures both unchecked exceptions and `Error` instances thrown during task execution. This does not mean those errors are recovered from; they are simply retained for the caller to observe.

### Outcomes When Calling Future.get()

| Outcome | Meaning |
|---|---|
| Returns a value | Task completed normally |
| `ExecutionException` | Task ended with an exception; see `getCause()` |
| `CancellationException` | Task was cancelled |
| `InterruptedException` | Thread waiting on `get()` was interrupted |
| `TimeoutException` | Wait timeout expired when using `get(timeout, unit)` |

`InterruptedException` does not mean the task failed. It indicates that the thread calling `get()` was interrupted while waiting. If the exception cannot be propagated upward, it is standard practice to restore the interrupt status with `Thread.currentThread().interrupt()` after handling.

## 5. Future Does Not Automatically Log Errors

Exceptions stored inside a `Future` will not be printed automatically by an uncaught handler. If the application discards the future and never inspects its state or result, failures can go unobserved.

The following example submits a task but discards the future:

```java
executor.submit(() -> {
    throw new IllegalArgumentException("This failure is stored in Future");
});
```

With `ThreadPoolExecutor`, the error is stored in the `FutureTask`; the worker typically proceeds to handle other tasks. Without keeping the future or having another observation mechanism, the application may remain unaware that the task failed.

Keep the future and process the outcome:

```java
Future<?> future = executor.submit(this::performWork);

try {
    future.get();
} catch (ExecutionException ex) {
    logger.error("Background task failed", ex.getCause());
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

If you do not want the calling thread to wait synchronously, you can use `CompletableFuture` and attach an error-handling callback. The core principle remains the same: completion must be observed; creating a future without tracking it does not ensure errors are recorded.

## 6. CompletableFuture Also Stores Exceptions in the Completion Stage

`CompletableFuture` records either a normal result or an exceptional completion. If a supplier or callback throws an exception, the corresponding stage completes exceptionally; the exception is not turned into an uncaught exception on the thread executing the callback.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
    throw new IllegalStateException("Remote operation failed");
});

future.whenComplete((value, error) -> {
    if (error != null) {
        Throwable cause = error instanceof CompletionException
                ? error.getCause()
                : error;
        System.err.println("Async operation failed: " + cause);
    }
});
```

By default, `supplyAsync` typically uses `ForkJoinPool.commonPool()` if no executor is passed. Regardless of which thread runs the supplier, the supplier's exception is recorded on the `CompletableFuture`; that thread's uncaught handler does not receive the exception as an error escaping `run()`.

You can observe exceptional completion in several ways:

- `whenComplete(...)`: executes an action when the stage completes, receiving both the result and the exception.
- `handle(...)`: transforms either the result or the error into a new result.
- `exceptionally(...)`: provides a fallback value when the stage fails.
- `get()`: waits and throws `ExecutionException` if the stage fails.
- `join()`: waits and throws `CompletionException` if the stage fails.

Example handling errors with `exceptionally`:

```java
CompletableFuture<String> safeResult = CompletableFuture
        .supplyAsync(() -> loadRemoteValue())
        .exceptionally(error -> {
            logger.warn("Using fallback after async failure", error);
            return "fallback";
        });
```

After `exceptionally`, the new stage can complete normally with the fallback value. This is error handling at the completion-stage level, not an uncaught handler.

## 7. Distinguishing ExecutionException and CompletionException

Both exceptions can wrap the underlying failure cause, but they appear on different waiting APIs:

| API | Exception when task/stage fails | Retrieving root cause |
|---|---|---|
| `Future.get()` | `ExecutionException` | `getCause()` |
| `CompletableFuture.get()` | `ExecutionException` | `getCause()` |
| `CompletableFuture.join()` | `CompletionException` | `getCause()` |

Example:

```java
try {
    future.join();
} catch (CompletionException ex) {
    Throwable taskFailure = ex.getCause();
    logger.error("Async stage failed", taskFailure);
}
```

If `ExecutionException` or `CompletionException` is not caught, the wrapper exception can escape the thread calling `get()` or `join()`. In that case, the **calling thread's** uncaught handler may be invoked with the wrapper exception. This is not the worker thread sending the original exception directly to the handler.

For example, if the main thread calls `future.get()` and does not catch `ExecutionException`, the main thread's uncaught handler (if configured) observes `ExecutionException` escaping the main thread. The task worker still did not trigger an uncaught exception from `FutureTask`.

## 8. ScheduledExecutorService Also Stores Errors in ScheduledFuture

The `schedule(...)` methods return a `ScheduledFuture`. If a one-shot task throws an exception, the future completes abnormally; calling `get()` throws `ExecutionException`.

For periodic tasks (`scheduleAtFixedRate` or `scheduleWithFixedDelay`), if one execution throws an exception, subsequent executions of that task are suppressed. The periodic future completes abnormally, and the error can be observed via `get()`.

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ExecutionException;

try (ScheduledExecutorService scheduler =
             Executors.newSingleThreadScheduledExecutor()) {
    ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
            () -> {
                throw new IllegalStateException("Periodic task failed");
            },
            0, 1, TimeUnit.SECONDS);

    try {
        future.get();
    } catch (ExecutionException ex) {
        logger.error("Scheduled task failed", ex.getCause());
    }
}
```

With `ScheduledThreadPoolExecutor`, periodic tasks are managed through futures; exceptions are not routed to the worker's uncaught handler the way an exception thrown directly via `execute()` would be.

## 9. ThreadPoolExecutor.afterExecute(): Observing Both execute and submit

`ThreadPoolExecutor` provides the `afterExecute(Runnable r, Throwable t)` hook. When a task runs via `execute()` and an exception escapes `run()`, the `t` parameter typically holds that exception. However, for tasks submitted via `submit()`, the `Runnable` is usually a `FutureTask`; it has already caught the exception and stored it in the future, so `t` is typically `null`.

If you want to use this hook to record errors from both submission styles, inspect the `Future` when `t == null`:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

class ObservingExecutor extends ThreadPoolExecutor {
    ObservingExecutor() {
        super(2, 2, 0L, TimeUnit.MILLISECONDS, new LinkedBlockingQueue<>());
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        super.afterExecute(task, failure);

        Throwable taskFailure = failure;

        if (taskFailure == null && task instanceof Future<?> future
                && future.isDone()) {
            try {
                future.get();
            } catch (CancellationException ex) {
                // Task was cancelled, not a task exception.
            } catch (ExecutionException ex) {
                taskFailure = ex.getCause();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }

        if (taskFailure != null) {
            taskFailure.printStackTrace(System.err);
        }
    }
}
```

The example uses an unbounded queue and two workers to illustrate the hook; real applications should choose queues, pool bounds, and `ThreadFactory` according to workload. `future.isDone()` is checked before `get()` so the hook does not block on an incomplete task. `get()` can still throw `CancellationException` or `InterruptedException`, so distinguish them from the task's original exception.

Not every executor has `afterExecute`; this is a hook specific to `ThreadPoolExecutor`. For other executors, use the result-observation APIs provided by that implementation.

## 10. RejectedExecutionException Differs from In-Flight Task Errors

An error can occur immediately at task submission time, before the task starts running. For instance, the executor has already shut down, or a bounded queue is full and the rejection policy triggers. In that case, `execute()` or `submit()` can throw `RejectedExecutionException` directly on the calling thread.

```java
executor.shutdown();

try {
    executor.submit(this::performWork);
} catch (java.util.concurrent.RejectedExecutionException ex) {
    logger.warn("Executor rejected the task", ex);
}
```

This is not an exception stored in a `Future`, because the task may never have been accepted. If uncaught, `RejectedExecutionException` escapes the calling thread and may trigger the calling thread's uncaught handler.

Therefore, when diagnosing failures, distinguish among:

1. Errors occurring inside a task that ran.
2. Errors stored in a `Future` or completion stage.
3. Task rejection errors occurring at submit time.
4. Errors inside the worker or executor management code itself.

## 11. Where Is UncaughtExceptionHandler Still Necessary?

An uncaught handler remains useful for recording errors that escape threads not managed by a future, for example:

- Threads created directly with `Thread.start()`.
- `ThreadPoolExecutor` workers terminating abnormally because a task run via `execute()` threw an exception.
- Errors escaping an orchestration loop or background code not wrapped in a future.
- Errors occurring outside the scope of a future task, within the thread's own execution code.

You can configure a handler on a pool's thread factory:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) ->
        logger.error("Uncaught failure in {}", thread.getName(), error);

var factory = Thread.ofPlatform()
        .name("background-", 0)
        .uncaughtExceptionHandler(handler)
        .factory();
```

The handler should be brief and safe when invoked concurrently by multiple threads. It acts as a last-resort monitoring layer, not a replacement for observing `Future`, business-level retries, or `CompletableFuture` outcome management.

## 12. Error Observation Selection Table

| Need | Recommended mechanism |
|---|---|
| Track errors of directly created threads | `Thread.UncaughtExceptionHandler` |
| Submit tasks without needing results, using `ThreadPoolExecutor.execute` | `afterExecute` and/or worker handler |
| Submit tasks needing results or error reporting | Keep `Future`, call `get()` |
| Handle asynchronous pipelines | `whenComplete`, `handle`, `exceptionally` |
| Wait synchronously for a `CompletableFuture` result | `get()` or `join()`, handling wrapper exceptions |
| Monitor periodic tasks | Keep `ScheduledFuture`, check `get()` and state |
| Detect rejected tasks | Catch `RejectedExecutionException` at submission site |

## 13. Design Principles

1. Use `submit()` when result tracking is needed; always retain and observe the `Future`.
2. Use `execute()` when no future is needed, while designing task failure logging according to the executor implementation.
3. Distinguish `ExecutionException`, `CompletionException`, `CancellationException`, `InterruptedException`, and `RejectedExecutionException`.
4. Do not expect a default uncaught handler to capture exceptions already caught by `FutureTask` or `CompletableFuture`.
5. If using `ThreadPoolExecutor.afterExecute`, inspect completed `Future` instances to extract stored exceptions.
6. Use uncaught handlers for errors that genuinely escape a thread, not as a retry mechanism.
7. For periodic tasks, observe `ScheduledFuture`; a single failed run can suppress all subsequent runs.
8. When a thread waiting on `Future.get()` is interrupted, handle interruption separately and do not misreport it as a task failure.

## 14. Summary

Exceptions escaping `Thread.run()` or tasks run directly by a `ThreadPoolExecutor.execute()` worker can trigger an uncaught exception handler and terminate the worker. Conversely, `ExecutorService.submit()` typically wraps tasks in a `FutureTask`, catching exceptions and storing them in the `Future`; failures are only seen when calling code inspects the future. `CompletableFuture` and `ScheduledFuture` also store exceptional completions under their respective contracts.

Accordingly, `UncaughtExceptionHandler` is not a catch-all collector for every asynchronous error. Choose the observation mechanism matching how tasks are dispatched: handlers for thread-escaping exceptions, `Future.get()` for submitted tasks, completion callbacks for `CompletableFuture`, and `ScheduledFuture` inspection for periodic tasks. At the same time, catch `RejectedExecutionException` at the submission boundary and treat waiting-thread interruption as a distinct event.

## References

- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html) — contracts of `execute`, `submit`, `invokeAll`, and `invokeAny`.
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html) — results, exceptions, and cancellation of asynchronous tasks.
- [Java SE 21 API — FutureTask](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/FutureTask.html) — task implementation storing results and exceptions.
- [Java SE 21 API — Thread.UncaughtExceptionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.UncaughtExceptionHandler.html) — callback when an exception escapes a thread.
- [Java SE 21 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — `execute`, worker lifecycle, and `afterExecute` hook.
- [Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — exceptional completion, `get`, `join`, `handle`, `whenComplete`, and `exceptionally`.
- [Java SE 21 API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html) — outcomes of scheduled tasks.
