# Thread.UncaughtExceptionHandler and Default Exception Handling

`Thread.UncaughtExceptionHandler` is an interface used to receive notification when a thread terminates due to an uncaught exception in its execution flow. Applications can attach a per-thread handler using `setUncaughtExceptionHandler()` or register a JVM-wide default handler using `Thread.setDefaultUncaughtExceptionHandler()`.

Handlers are useful for recording background thread failures, adding thread name and context to logs, emitting monitoring signals, or asking a management component to restart work. It is the final failure-observation point for a thread; the handler does not restore a corrupted stack, does not keep the thread running, and does not replace exception handling where the application can recover.

An important distinction when using executors: an exception escaping a task run via `execute()` can terminate the worker thread and reach the uncaught handler; an exception from a task run via `submit()` is usually captured by `Future` so `get()` throws `ExecutionException`. Therefore, a thread's handler is not the only mechanism for observing failures of all asynchronous tasks.

## 1. What is an uncaught exception?

An exception becomes uncaught when it escapes the thread's `run()` method without being handled by a matching `catch`. That thread terminates; the JVM invokes the uncaught exception handling mechanism for the thread.

Example:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        loadConfiguration();
        throw new IllegalStateException("Configuration is invalid");
    }
}, "config-worker");

worker.start();
```

If the exception escapes `run()`, the `config-worker` thread terminates abnormally. If the exception is caught and handled inside `run()`, the uncaught handler is not called for that exception:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        try {
            loadConfiguration();
        } catch (IllegalArgumentException ex) {
            reportInvalidConfiguration(ex);
        }
    }
});
```

The handler only receives exceptions that went unhandled up to thread termination. It does not receive every exception thrown in the thread, nor does it automatically receive errors stored in a `Future`, callback, or other result structure.

## 2. The Thread.UncaughtExceptionHandler interface

The interface nested in `Thread` has one method:

```java
public interface UncaughtExceptionHandler {
    void uncaughtException(Thread t, Throwable e);
}
```

Two parameters:

- `t`: the thread terminating due to an uncaught exception.
- `e`: the exception or error that escaped the execution flow.

The handler receives `Throwable`, not just `Exception`, so it can receive `RuntimeException`, `Error`, and other throwable types. That does not mean the application should try to continue after every `Error`; many errors like `OutOfMemoryError` can leave the JVM state unreliable.

Minimal handler example:

```java
Thread.UncaughtExceptionHandler handler =
        new Thread.UncaughtExceptionHandler() {
    public void uncaughtException(Thread thread, Throwable error) {
        System.err.println(
                "Uncaught in " + thread.getName() + ": " + error);
        error.printStackTrace(System.err);
    }
};
```

This is an illustrative example. Real applications should use the standardized logging framework in the system, preserve the stack trace and needed context, and avoid logging sensitive data.

## 3. Per-thread handler

Use `Thread.setUncaughtExceptionHandler()` to assign a handler to a thread:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performBackgroundWork();
    }
}, "report-worker");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logThreadFailure(thread.getName(), error);
            }
        });

worker.start();
```

Registering before `start()` ensures the handler is ready before the thread can throw an exception. A per-thread handler takes precedence over the default handler when the thread terminates due to an uncaught exception.

### 3.1. Removing a per-thread handler

Call:

```java
worker.setUncaughtExceptionHandler(null);
```

to revert the thread to the `ThreadGroup` handler mechanism instead of using a custom per-thread handler. It does not mean the thread will no longer have uncaught exception handling; the fallback chain still applies.

### 3.2. Handler is invoked on the terminating thread

`uncaughtException()` is invoked by the thread about to terminate due to the exception. Therefore:

- The handler should not call `join()` on the very thread running the handler; waiting for itself to terminate may never complete.
- Do not attempt to call `start()` again on the same `Thread` object; a thread can only be started once.
- If work needs to be re-run, delegate that decision to a supervisor or executor that creates a new task/thread.
- The handler must be safe when multiple threads invoke it concurrently.

Exceptions thrown from `uncaughtException()` itself are ignored by the JVM per the handler contract. Thus the handler must guard its own logging/notification steps and not rely on handler exceptions being processed as a new uncaught exception.

## 4. JVM-wide default handler

Register a default handler using the static method:

```java
Thread.setDefaultUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logUnhandledThreadFailure(thread, error);
            }
        });
```

The default handler is a JVM-level fallback for threads without a per-thread handler after the `ThreadGroup` mechanism forwards to it. This setting has broad impact across threads in the process, including threads created by libraries or frameworks if they do not set their own per-thread handler.

You can read the current handler with:

```java
Thread.UncaughtExceptionHandler current =
        Thread.getDefaultUncaughtExceptionHandler();
```

Pass `null` to `setDefaultUncaughtExceptionHandler(null)` to remove the default handler. When there is no default handler, the default `ThreadGroup` may print the stack trace to `System.err`.

### 4.1. Handler selection order

When an uncaught exception occurs, handling normally proceeds in this order:

1. The per-thread handler attached directly to the thread, if present.
2. If the thread has no per-thread handler, the thread's `ThreadGroup` acts as the handler. The default `ThreadGroup` delegates to its parent group; at the root group, it invokes the default handler if present.
3. If there is no default handler, the default behavior writes exception details to `System.err`.

A custom `ThreadGroup` can override handling and alter the forwarding path. In normal applications, configure a per-thread handler or default handler instead of creating a custom `ThreadGroup` just to log errors.

```text
Uncaught exception
        |
        v
Thread-specific handler?
    | yes                 | no
    v                     v
 invoke handler       ThreadGroup handler
                           |
                           v
                    group chuyển tiếp
                           |
                           v
                    default handler?
                      | yes     | no
                      v         v
                  invoke     ghi System.err
```

## 5. Should you use a per-thread handler or default handler?

| Criterion | Per-thread handler | Default handler |
| --- | --- | --- |
| Scope | One thread or explicitly configured group of threads | Broad fallback in the JVM |
| Use when | Threads have specific roles and error policies | A final failure-recording point for the process is needed |
| Priority | Selected before the default handler | Only used via fallback |
| Impact on other libraries | Usually limited | Can affect the entire process |
| Classification ability | Easy to tie to worker type | Needs classification by thread name/context |

Practical recommendations:

- Use a per-thread handler when creating threads with clear responsibilities, such as specialized workers.
- Set the default handler once at application bootstrap if fallback logging is needed for threads not individually configured.
- Shared libraries should not silently replace the JVM-wide default handler; that configuration belongs to the host application.
- Do not attach identical handlers to every thread if the default handler suffices; avoid logging the same failure twice.

## 6. Creating threads with a handler via ThreadFactory

With executors, threads are usually created via a `ThreadFactory`. This is the right place to name threads and attach handlers to workers:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class ReportingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final Thread.UncaughtExceptionHandler handler;

    ReportingThreadFactory(
            Thread.UncaughtExceptionHandler handler) {
        this.handler = handler;
    }

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task,
                "report-worker-" + sequence.incrementAndGet());
        thread.setUncaughtExceptionHandler(handler);
        return thread;
    }
}
```

Usage:

```java
Thread.UncaughtExceptionHandler handler =
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logThreadFailure(thread.getName(), error);
            }
        };

ExecutorService executor = Executors.newFixedThreadPool(
        4, new ReportingThreadFactory(handler));
```

A handler can be a single object shared across many workers. Because multiple threads can call it simultaneously, any state inside the handler must be thread-safe; avoid shared `SimpleDateFormat` or unsynchronized mutable collections.

## 7. Executor: execute() vs. submit()

This is a very easy point to confuse when using `UncaughtExceptionHandler` in modern applications.

### 7.1. Tasks run via execute()

With `ExecutorService.execute(Runnable)`, the task runs directly in the worker. If an exception escapes `run()`, it can escape the worker loop and cause the thread to terminate abnormally. The handler attached to the worker thread can receive that exception.

```java
executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("execute failed");
    }
});
```

With `ThreadPoolExecutor`, a worker terminated abnormally may be replaced by the pool if configuration and pool state require it. The handler is called for the old terminating thread; it is not a guaranteed callback for every task.

### 7.2. Tasks run via submit()

`submit()` returns a `Future`. Standard implementations usually wrap the task in a `FutureTask`, where exceptions are caught and stored as a failure result. Hence the exception does not escape the worker's `run()`, and the thread's uncaught handler is usually not called for this task failure.

You must read the `Future` to observe the failure:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        throw new IllegalStateException("submit failed");
    }
});

try {
    future.get();
} catch (ExecutionException ex) {
    Throwable taskFailure = ex.getCause();
    logTaskFailure(taskFailure);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} catch (CancellationException ex) {
    logTaskCancellation(ex);
}
```

`Future.get()` can throw `ExecutionException` when the task completes with an exception; the original exception is in `getCause()`. `InterruptedException` means the waiting thread was interrupted, while `CancellationException` indicates the Future was cancelled.

| How task is run | Appropriate place to observe exceptions |
| --- | --- |
| `new Thread(task).start()` | Per-thread handler or fallback handler |
| `executor.execute(task)` | May reach uncaught handler if exception escapes task |
| `executor.submit(task)` | `Future.get()` and `ExecutionException` |
| `CompletableFuture` stage | `join()`/`get()`, completion handler, or error-handling stage |

Do not rely on uncaught handlers to capture every exception from an executor. If the application does not call `Future.get()`, an appropriate error-observation strategy is needed, such as a task wrapper, `afterExecute()` of `ThreadPoolExecutor`, or an explicit error-handling stage.

### 7.3. afterExecute for ThreadPoolExecutor

If a centralized point is needed to observe tasks in a pool, you can extend `ThreadPoolExecutor.afterExecute()`. For tasks submitted via `submit()`, the `Throwable` parameter may be `null` because the error was stored in the `Future`; check the completed Future:

```java
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable observed = failure;
    if (observed == null && task instanceof Future<?>) {
        Future<?> future = (Future<?>) task;
        if (future.isDone()) {
            try {
                future.get();
            } catch (CancellationException ex) {
                // Task đã bị hủy.
            } catch (ExecutionException ex) {
                observed = ex.getCause();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (observed != null) {
        logTaskFailure(observed);
    }
}
```

This snippet is a method body to place in a `ThreadPoolExecutor` subclass; `Future`, `ExecutionException`, and `CancellationException` must be imported. Do not call `get()` when the Future is not yet done because it could block the worker. Also avoid logging the same error in both `afterExecute()` and another Future-handling layer if duplicate logs are unwanted.

## 8. Designing a safe handler

Handlers usually run at a moment when a thread has failed, so keep the logic short and fault-tolerant:

- Log thread name, thread ID, worker type, timestamp, correlation ID if available, and stack trace.
- Use a thread-safe logger.
- Avoid synchronous remote service calls or indefinite waits inside the handler.
- Do not let exceptions escape the handler.
- Do not hold business locks while calling loggers or callbacks that might contend on the same lock.
- Do not write passwords, access tokens, secrets, or sensitive personal data to logs.
- If events must be sent to a monitoring system, consider a bounded queue and a separate consumer; define behavior when the queue is full.

Example:

```java
final class SafeFailureHandler
        implements Thread.UncaughtExceptionHandler {

    public void uncaughtException(Thread thread, Throwable error) {
        try {
            applicationLogger.error(
                    "Uncaught failure in thread "
                            + thread.getName(),
                    error);
        } catch (RuntimeException loggingFailure) {
            // Handler không được để lỗi logging thoát ra ngoài.
            System.err.println(
                    "Unable to log uncaught failure in "
                            + thread.getName());
        }
    }
}
```

The `System.err` fallback in the example is illustrative only. In production, account for a broken logger, blocked output, or an exiting process. No handler can guarantee successful logging when the JVM or I/O system is already in a severe error state.

## 9. Handlers do not replace recovery or supervision

When a handler receives an exception, the thread has reached its termination point. It cannot continue on the same stack frame as if no error occurred. If the work needs retry, restart, or failover:

1. The handler records the error and minimal context.
2. A supervisor or management component receives the event.
3. The supervisor evaluates error type, retry count, backoff, and resource state.
4. If appropriate, the supervisor creates a new task or thread.
5. If the error is unrecoverable, the application transitions to a degraded state or performs a controlled shutdown.

Do not automatically restart for every `Throwable`. `OutOfMemoryError`, invariant violations, or configuration errors can cause retries to repeat the exact same failure and worsen the situation. Recovery policies must be based on the type of work and state recoverability.

## 10. Testing UncaughtExceptionHandler

A simple test can create a dedicated thread, attach a handler, intentionally throw an exception, and wait for the thread to terminate:

```java
final AtomicReference<Throwable> observed =
        new AtomicReference<Throwable>();

Thread worker = new Thread(new Runnable() {
    public void run() {
        throw new IllegalStateException("expected test failure");
    }
}, "handler-test");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                observed.set(error);
            }
        });

worker.start();
worker.join();

if (!(observed.get() instanceof IllegalStateException)) {
    throw new AssertionError("Handler did not observe the failure");
}
```

`join()` ensures the test thread reads the result only after the worker has finished. You can additionally verify thread name, exception identity, and that the handler is not invoked when the exception is caught inside `run()`.

When testing the default handler, note that it is JVM-wide state. Save the old handler and restore it in `finally`; avoid running tests that mutate the default handler in parallel with other tests:

```java
Thread.UncaughtExceptionHandler previous =
        Thread.getDefaultUncaughtExceptionHandler();
try {
    Thread.setDefaultUncaughtExceptionHandler(testHandler);
    // Tạo thread không có handler riêng và kiểm tra fallback.
} finally {
    Thread.setDefaultUncaughtExceptionHandler(previous);
}
```

## 11. Limitations to remember

| Situation | Is handler called? | Appropriate handling |
| --- | --- | --- |
| Exception escapes `Thread.run()` | Yes, per handler chain | Per-thread handler or fallback |
| Exception caught inside `run()` | No | Handle at catch or record explicitly |
| Task throws error via `submit()` | Usually does not reach thread handler | Read `Future` and handle `ExecutionException` |
| Task throws error via `execute()` | May reach handler if escaping worker | Thread handler and pool monitoring mechanism |
| Future is cancelled | Not an uncaught exception | Track cancellation |
| Exception thrown from handler | Ignored by JVM per handler contract | Protect handler logic itself |
| Multiple threads fail simultaneously | Handler may be invoked concurrently | Logger and handler state must be thread-safe |
| Severe `Error` | Handler may receive it but recovery is not guaranteed | Appropriate fail-fast/degraded policy |

## 12. Common mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Thinking handler receives all exceptions in a thread | Caught exceptions are not forwarded to handler | Handle at catch or intentionally let escape |
| Setting only default handler and ignoring Future | Errors from `submit()` remain inside Future | Read `Future.get()` or use a task observation hook |
| Setting default handler inside a library | Alters JVM-wide behavior of host application | Let application bootstrap manage global config |
| Attaching handler after thread has started | Thread may fail before handler is attached | Configure before `start()` |
| Handler using non-thread-safe state | Concurrent failures cause races | Use thread-safe logger and structures |
| Handler waiting on I/O or long locks | Failing thread stalls during termination; possible deadlock | Record briefly, hand events off to a suitable queue |
| Trying to restart the same Thread object | A Thread can only be started once | Create new task/thread via supervisor |
| Treating handler as a recovery mechanism | Thread has terminated, work state may be incomplete | Design separate retry, idempotency, and recovery |
| Logging all Throwables unclassified | Can cause retry loops or hide severe errors | Classify errors and have a fail-fast policy |
| Failing to restore default handler after tests | Affects other tests in the same JVM | Save and restore in `finally` |

## 13. Practice exercises

### Exercise 1 — Per-thread handler and default handler

A thread has a per-thread handler and the JVM also has a default handler. When an exception escapes `run()`, which handler is called first?

**Answer:** the thread's per-thread handler is called. The default handler is a fallback if the handling path through `ThreadGroup` reaches it.

### Exercise 2 — Caught exception

A `Runnable` catches `IllegalArgumentException` inside `run()` and logs it. Is the uncaught handler called for that exception?

**Answer:** no. The exception was handled inside `run()` and did not escape to thread termination.

### Exercise 3 — execute and submit

A task throws `RuntimeException`. The task runs via `submit()` and the caller does not call `Future.get()`. Can you rely on the worker's uncaught handler to see the failure?

**Answer:** no. `FutureTask` usually stores the exception in the Future; the caller must read the Future or use a task observation mechanism like `afterExecute()`.

### Exercise 4 — Which thread does the handler run on?

Is `uncaughtException(thread, error)` called on a management thread or on the failing thread?

**Answer:** it is called by the thread terminating due to the uncaught exception. The handler must be safe when running on that thread itself.

### Exercise 5 — Should a thread be restarted inside the handler?

A handler receives a worker failure and calls `thread.start()` on the same object to re-run it. Is this valid?

**Answer:** no. A Thread object can only be started once. A supervisor must create a new thread/task and evaluate recoverability.

### Exercise 6 — Default handler in a library

A library sets a default handler to log in its own format upon initialization. Is this good behavior?

**Answer:** not recommended. The default handler has JVM-wide scope and affects the host application. Libraries should provide callbacks or separate configuration; the bootstrap application decides the global handler.

### Exercise 7 — Handler and Error

A handler receives `OutOfMemoryError`. Can we assume the JVM is still safe once the handler finishes logging?

**Answer:** no. The handler only observes the failure; it does not guarantee heap or invariant recovery. An appropriate fail-fast/degraded policy is needed and the handler must be kept as lightweight as possible.

## Key takeaways

- `Thread.UncaughtExceptionHandler` receives exceptions escaping `run()` and terminating a thread.
- A thread's per-thread handler takes priority; `ThreadGroup` is the fallback layer before the default handler in the standard mechanism.
- `Thread.setDefaultUncaughtExceptionHandler()` configures a broad JVM fallback; the host application should manage global configuration.
- Register handlers before `Thread.start()`; handlers can be invoked concurrently from multiple threads.
- Handlers run on the terminating thread; do not restart the same Thread object and do not wait on that thread itself.
- Caught exceptions do not reach the uncaught handler; tasks using `submit()` usually store errors in `Future`, requiring observation via `get()` or an appropriate hook.
- Handlers are the final recording point, not a recovery engine; retries and restarts require a supervisor with idempotency/backoff policies.
- Keep handlers short, thread-safe, never let handler exceptions escape, and avoid depending on failing I/O or remote services.
