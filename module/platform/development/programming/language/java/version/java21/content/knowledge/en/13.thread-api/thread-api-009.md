# Setting UncaughtExceptionHandler and Observing Uncaught Errors

When a thread terminates because an exception escapes `run()` unhandled, Java invokes an `UncaughtExceptionHandler` to report that thread's final error. The handler receives the failed thread and the `Throwable` object, enabling the application to log, collect diagnostics, or send alerts.

`UncaughtExceptionHandler` is an error observation mechanism at the final boundary of a thread. It does not keep the thread running, does not propagate the exception back to the thread that called `start()`, and does not replace exception handling where the application can recover. In Java 21, you can attach a handler to individual threads, configure a default handler for the application, or configure one directly when creating platform threads or virtual threads via `Thread.Builder`.

## 1. What Is an Uncaught Exception?

An exception is considered uncaught when it escapes a thread's execution flow without any `catch` handling it. For threads created with a `Runnable`, this usually occurs when an unchecked exception such as `RuntimeException` or `Error` escapes the `run()` method.

Example:

```java
Thread worker = Thread.ofPlatform().start(() -> {
    System.out.println("Worker started");
    throw new IllegalStateException("Cannot process the request");
});
```

`IllegalStateException` is not caught in the task, so the `worker` thread terminates abnormally. The JVM runs its uncaught exception dispatch mechanism for that thread. If a matching handler exists, it is invoked; otherwise, the default behavior is typically to print the stack trace to `System.err`.

The exception does not automatically propagate to the thread that called `worker.start()`. `start()` returns immediately after launching the thread; the calling thread and the thread running the task have independent call stacks. Similarly, `worker.join()` only waits for the thread to terminate and does not rethrow exceptions encountered by the worker.

If the application can handle the error and continue working, use `try-catch` right at the layer with enough context to recover:

```java
Thread worker = Thread.ofPlatform().start(() -> {
    try {
        processRequest();
    } catch (RecoverableException ex) {
        retryOrRecordFailure(ex);
    }
});
```

Only exceptions that still escape the thread reach the `UncaughtExceptionHandler`.

## 2. How Does UncaughtExceptionHandler Work?

`Thread.UncaughtExceptionHandler` is a functional interface with the method:

```java
void uncaughtException(Thread t, Throwable e);
```

The two parameters mean:

- `t`: the thread about to terminate due to an uncaught exception.
- `e`: the exception or error that escaped the thread.

The handler is called while the thread is terminating abnormally. Once the handler finishes executing, the thread still terminates; the handler cannot resume the call stack from where the exception occurred.

Minimal handler example:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf(
            "Uncaught exception in thread %s (id=%d)%n",
            thread.getName(), thread.threadId());
    error.printStackTrace(System.err);
};
```

`threadId()` is the current API for getting a thread's identifier in Java 21. The handler receives `Throwable`, so it can observe both ordinary exceptions and errors in the `Error` hierarchy.

## 3. Setting a Handler for a Single Thread

You can attach a handler directly to a `Thread` object before starting it:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.println("Thread failed: " + thread.getName());
    error.printStackTrace(System.err);
};

Thread worker = new Thread(() -> {
    throw new IllegalArgumentException("Invalid input");
}, "import-worker");

worker.setUncaughtExceptionHandler(handler);
worker.start();
```

`setUncaughtExceptionHandler` sets a thread-specific handler. When that thread encounters an uncaught exception, the thread-specific handler takes precedence over the thread group's handler mechanism.

In Java 21, you can configure the handler right when creating the thread with `Thread.Builder`. This keeps the thread name, thread kind, and handler in one configuration:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf("Failure in %s%n", thread.getName());
    error.printStackTrace(System.err);
};

Thread worker = Thread.ofPlatform()
        .name("report-worker")
        .uncaughtExceptionHandler(handler)
        .start(() -> {
            throw new IllegalStateException("Report generation failed");
        });
```

`uncaughtExceptionHandler(handler)` sets the handler on the thread created by the builder. The same builder method can be used with virtual threads:

```java
Thread virtualWorker = Thread.ofVirtual()
        .name("virtual-request")
        .uncaughtExceptionHandler(handler)
        .start(() -> {
            throw new IllegalStateException("Request processing failed");
        });
```

A virtual thread is also a `Thread`, so the uncaught exception handler mechanism applies to both platform threads and virtual threads. The handler receives the virtual thread itself that failed; do not assume the `thread` parameter is the carrier platform thread running that virtual thread.

## 4. Setting a Default Handler for the Application

If many threads need the same error reporting policy, you can set a default uncaught exception handler:

```java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    System.err.printf(
            "Unhandled failure: name=%s, id=%d, virtual=%s%n",
            thread.getName(), thread.threadId(), thread.isVirtual());
    error.printStackTrace(System.err);
});
```

`Thread.setDefaultUncaughtExceptionHandler(...)` sets the JVM-wide default handler. This handler is used for threads without a specific handler when the thread group handler mechanism delegates the error to the default handler.

You can read the current default handler with:

```java
Thread.UncaughtExceptionHandler currentDefault =
        Thread.getDefaultUncaughtExceptionHandler();
```

Passing `null` to `setDefaultUncaughtExceptionHandler(null)` clears the configured default handler.

The default handler has a broad scope. A large application may have frameworks, libraries, or executors with their own logging policies. Therefore, set it at application startup if a unified fallback policy is genuinely needed; avoid overwriting the default handler from a shared library without coordination.

## 5. Handler Resolution Order

When a thread terminates due to an uncaught exception, Java locates a handler as follows:

1. If the thread has a handler set via `setUncaughtExceptionHandler` or `Thread.Builder`, the JVM invokes that handler.
2. If there is no thread-specific handler, the thread's `ThreadGroup` acts as the handler.
3. Under the default `ThreadGroup` handling, the error is forwarded up to the parent thread group; at the root group, the JVM's default handler is invoked if configured.
4. If there is no default handler, the stack trace is typically printed to `System.err`.

The flow can be visualized as:

```mermaid
flowchart TD
    A[Exception escapes run] --> B{Thread has specific handler?}
    B -->|Yes| C[Invoke specific handler]
    B -->|No| D[ThreadGroup handles]
    D --> E{Default handler configured?}
    E -->|Yes, after group forwarding| F[Invoke default handler]
    E -->|No| G[Print stack trace to System.err]
    C --> H[Thread terminates]
    F --> H
    G --> H
```

The diagram depicts default thread group handling. A custom `ThreadGroup` may override its handling; in new application code, prefer per-thread handlers or a default handler rather than building new policies by subclassing `ThreadGroup`.

## 6. Handlers Are Not for Recovering Threads

When `uncaughtException` is called, the thread has already entered termination due to an unhandled error. The handler can only observe and process error details; it cannot return the thread to the statement that threw the exception.

For example, a handler can log and emit monitoring signals:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    logger.error(
            "Thread {} terminated unexpectedly",
            thread.getName(), error);
    alertingService.recordThreadFailure(thread.threadId(), error);
};
```

If retries are required, design retry logic at the task management or business layer. A handler lacks sufficient context to restart the exact work properly, know whether a transaction already committed, or decide whether a request is safe to retry.

Do not perform long-running work, block on prolonged I/O, or depend heavily on external services inside the handler. The handler may be invoked concurrently by multiple different threads; its implementation must be thread-safe and avoid throwing additional exceptions itself. Under the JVM contract, any exception thrown by the handler method itself is ignored.

A safe implementation keeps the handler concise: record the thread, exception, and stack trace, then forward diagnostic events to a logging or monitoring mechanism designed for asynchronous processing.

## 7. Observing Errors When Using ExecutorService

A common point of confusion is that exceptions from tasks run through an executor do not always become uncaught exceptions on worker threads. How the task is submitted determines how the exception is handled.

### Using execute(Runnable)

With `ThreadPoolExecutor`, a task submitted with `execute` runs directly inside a worker. If `Runnable.run()` throws an unchecked exception that escapes the task, the worker may terminate abnormally and the worker thread's uncaught exception handler may be invoked.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.println("Worker terminated: " + thread.getName());
    error.printStackTrace(System.err);
};

var threadFactory = Thread.ofPlatform()
        .uncaughtExceptionHandler(handler)
        .factory();

try (ExecutorService executor =
             Executors.newSingleThreadExecutor(threadFactory)) {
    executor.execute(() -> {
        throw new IllegalStateException("Failure in execute task");
    });
}
```

This example uses `ThreadFactory` to configure a handler for platform worker threads created by the executor. Exact behavior also depends on the `ExecutorService` implementation; the example above uses a standard executor backed by `ThreadPoolExecutor`.

### Using submit(Runnable) or submit(Callable)

`submit` returns a `Future`. With standard executors, the task is wrapped in a `FutureTask`; exceptions are caught and stored in the `Future` rather than escaping the worker thread's `run()` method. Consequently, the uncaught exception handler is normally not invoked for failures in tasks submitted via `submit`.

The application must read the `Future` result to observe errors:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void observeSubmittedFailure() throws InterruptedException {
    try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
        Future<?> future = executor.submit(() -> {
            throw new IllegalStateException("Failure in submitted task");
        });

        try {
            future.get();
        } catch (ExecutionException ex) {
            Throwable taskFailure = ex.getCause();
            System.err.println("Task failed: " + taskFailure);
        }
    }
}
```

`Future.get()` throws `ExecutionException` when the task terminates with an exception; the original exception can be retrieved via `getCause()`. If you do not call `get()` or check completion state otherwise, the application can silently miss errors stored in the future.

With `CompletableFuture`, errors are likewise stored in the stage's completion state. Observe them with `whenComplete`, `handle`, or appropriate composition methods rather than expecting the stage-executing thread's uncaught handler to fire.

## 8. Virtual Threads and UncaughtExceptionHandler

Virtual threads support thread-specific handlers just like platform threads. You can attach a handler directly when creating one with `Thread.ofVirtual()`:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf(
            "Virtual thread %s failed: %s%n",
            thread.getName(), error);
};

Thread task = Thread.ofVirtual()
        .name("background-request")
        .uncaughtExceptionHandler(handler)
        .start(() -> {
            throw new IllegalArgumentException("Invalid request");
        });

task.join();
```

When a virtual thread terminates abnormally, the handler receives that virtual thread. Which carrier the virtual thread happened to be mounted on does not change the thread identity in the handler's parameter.

If you use `Executors.newVirtualThreadPerTaskExecutor()` and call `submit`, exceptions are stored in the `Future` just like normal submission mechanisms. To observe via an uncaught handler, be clear whether the task is started directly or wrapped in a future by an executor. Do not rely on the default handler as a substitute for checking the results of submitted tasks.

## 9. Logging Enough Information for Investigation

A useful handler should record at least:

- The thread's name and ID (`getName()` and `threadId()`).
- Whether the thread is virtual or platform (`isVirtual()`).
- The full exception and stack trace, not just `getMessage()`.
- A correlation ID or safely propagated contextual metadata if the application uses one.
- Timestamp, service, and responsible component if the logging system attaches these fields automatically.

Example using `System.err` for a small program:

```java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf(
            "[uncaught] name=%s id=%d virtual=%s%n",
            thread.getName(), thread.threadId(), thread.isVirtual());
    error.printStackTrace(System.err);
};
```

In real applications, integrate the handler with the logging framework and monitoring system already in use. Avoid logging sensitive data in messages or stack context; uncaught errors may contain paths, request payloads, or internal details.

## 10. Common Design Mistakes

| Practice | Issue | Appropriate Approach |
|---|---|---|
| Expecting `join()` to rethrow child thread exceptions | `join()` only waits for thread termination | Use a handler for observation or `Future` to receive results/errors |
| Using an uncaught handler to retry tasks | The thread has already terminated; the handler has no contract to rerun the task | Design retries at the task or business layer |
| Attaching a handler only to the main thread | Child threads have separate handlers and lifecycles | Configure handlers for created threads or intentionally set a default handler |
| Expecting `submit()` to trigger the uncaught handler | Exceptions are normally stored in the `Future` | Call `Future.get()` and handle `ExecutionException` |
| Placing long blocking logic inside the handler | Handler can slow termination and concurrent processing | Record minimal data and offload diagnostics to a dedicated system |
| Treating the default handler as an app-wide retry policy | Handler only observes the thread's final error | Clearly separate logging, retries, transactions, and recovery |

## 11. Usage Principles

1. Use a thread-specific handler when a thread has a specialized error observation policy.
2. Use a default handler at application startup when a common fallback policy is needed.
3. Configure handlers via `Thread.Builder` when creating platform threads or virtual threads in Java 21.
4. Handle exceptions where recovery is possible; leave the uncaught handler as the final observation layer.
5. Distinguish `execute` from `submit`: errors from tasks submitted via `submit` must be read from the `Future`.
6. Keep handlers concise, safe for concurrent calls from multiple threads, and independent of the thread continuing.
7. Log stack traces and sufficient thread identity for investigation; do not log only the message.

## 12. Summary

`UncaughtExceptionHandler` receives notification when a thread terminates due to an uncaught exception. Java 21 allows configuring a specific handler via `Thread.setUncaughtExceptionHandler` or `Thread.Builder.uncaughtExceptionHandler`, and configuring a default handler via `Thread.setDefaultUncaughtExceptionHandler`.

A handler is an error observation and recording mechanism, not a thread recovery mechanism. Distinguish errors escaping directly from `Thread.run()` from task errors stored by an executor in a `Future`, especially when using `submit`. For virtual threads, the handler still receives the failing virtual thread itself. Designing these boundaries properly ensures the application does not drop errors and retains the details needed for diagnostics.

## References

- [Java SE 21 API — Thread.UncaughtExceptionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.UncaughtExceptionHandler.html) — callback contract when a thread terminates due to an uncaught exception.
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html) — `setUncaughtExceptionHandler`, default handler, `Thread.Builder`, platform threads, and virtual threads.
- [Java SE 21 API — Thread.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html) — configuring a handler when creating threads.
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html) — contract for `execute`, `submit`, `Future`, and executor lifecycle.
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html) — retrieving results and observing exceptions via `get()`.
- [Java SE 21 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — worker behavior when tasks execute through an executor.
