# Task Exception Handling in execute vs. submit

`ThreadPoolExecutor` has two common ways to accept a task: `execute(Runnable)` and `submit(...)`. Both pass work to the executor, yet **exceptions raised while running a task are delivered to the caller in two different ways**.

- With `execute`, the `Runnable` task runs directly inside the worker. If `run()` throws an uncaught `RuntimeException` or `Error`, the error escapes the worker thread and can be passed to `Thread.UncaughtExceptionHandler`.
- With `submit`, the executor returns a `Future`. Errors raised inside the task are held in the asynchronous result; the caller receives the error when calling `Future.get()` as `ExecutionException` (unless the task was cancelled).
- If the executor cannot accept the task, `RejectedExecutionException` is an error **at the submission operation itself**, distinct from errors occurring after the task was accepted and run.

Understanding these channels helps applications avoid losing background errors, avoid confusing rejection with task failure, and pick the right place to log, retry, or respond to the caller. This is the behavior of concurrency APIs since Java 5 and still applies in modern Java.

## 1. Two ways to submit tasks, two ways to observe errors

`execute` takes a `Runnable` and returns no `Future`:

```java
executor.execute(new Runnable() {
    public void run() {
        processOrder();
    }
});
```

`submit` takes a `Runnable` or `Callable` and returns a `Future`:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        processOrder();
    }
});

Future<Integer> result = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return calculateTotal();
    }
});
```

Comparison:

| Characteristic | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Return value | None | A `Future` |
| Task runs normally | No task result to retrieve | `get()` returns result; with `submit(Runnable)` usually `null` on normal completion |
| Task throws unchecked exception or `Error` | Error escapes `run()` if uncaught | Error is stored in `Future`; `get()` throws `ExecutionException` |
| Checked exception from task | `Runnable.run()` does not declare checked exceptions | `Callable.call()` can declare and throw checked exceptions |
| Error observation | Uncaught exception handler, executor hooks, or custom logging mechanism | Caller checks `Future.get()`; hooks can inspect completed Futures |
| Task cancellation | No direct Future from the call | Can call `Future.cancel(...)` |
| Rejection on submission | Can throw `RejectedExecutionException` at the call | Can also throw `RejectedExecutionException` at the call |

Neither is "better in all cases". Use `execute` when you only need to fire off a task and have an error-observation policy at the worker/executor layer. Use `submit` when the caller needs a result, completion status, cancellation capability, or per-task exception collection.

## 2. Exceptions via execute: errors escaping the worker thread

With `execute`, a `Runnable` is passed to the executor without being wrapped in the `Future` created by `submit`. If `run()` throws an uncaught error, the error escapes the worker's task-execution loop.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("order data is invalid");
    }
});
```

This error is not thrown back onto the thread calling `execute`. Submission may have already completed successfully before the worker begins running the task. When the task runs and throws:

1. The exception escapes `Runnable.run()`.
2. The worker thread terminates abnormally if no layer catches the error.
3. The worker's `Thread.UncaughtExceptionHandler` is invoked with the thread and throwable.
4. With `ThreadPoolExecutor`, an abnormally terminated worker can be replaced according to the pool's worker-retention policy, if the executor is still active and needs workers.

**Do not rely on the exception appearing in the thread that called `execute`.** The caller has no `Future` to retrieve the exception with `get()`.

### 2.1. Configuring UncaughtExceptionHandler via ThreadFactory

A handler can be attached to workers created by the thread factory:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

ThreadFactory factory = new ThreadFactory() {
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(task, "order-worker");
        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    public void uncaughtException(
                            Thread thread,
                            Throwable error) {
                        System.err.println(
                                "Uncaught in " + thread.getName()
                                + ": " + error);
                    }
                });
        return thread;
    }
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 2, 0L, TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<Runnable>(),
        factory);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("processing failed");
    }
});
```

The handler above receives uncaught errors escaping the worker thread. It is useful for logging, metrics, or operational alerts. The handler does not replace business error handling and does not automatically recover partially processed data state.

Notes:

- The handler runs on the worker termination path; do not perform long blocking work or throw further exceptions.
- If alerts must be sent over the network, hand off information to a controlled observation channel so the handler does not delay thread termination.
- The thread factory must apply the handler to **every created worker**, including replacement workers after a worker terminates abnormally.
- The default JVM/ThreadGroup handler may print errors to standard error, but applications should not rely on the default format or destination as a logging contract.

### 2.2. Worker termination does not mean the whole pool stopped

A task throwing an exception via `execute` can terminate the current worker thread. `ThreadPoolExecutor` can create another worker to keep processing the queue or maintain the pool as configured.

Therefore, distinguish:

- **Task failure:** one task run ended with an exception.
- **Worker failure:** the thread executing a task terminated abnormally.
- **Executor termination:** the executor has shut down and all tasks/workers have finished.

A failing task does not automatically shut down the entire pool. If business requirements demand that an error stop the service, that policy must be explicitly implemented at the application management layer.

## 3. Exceptions via submit: stored in Future

`submit` returns a `Future` representing the result. When a `Runnable` or `Callable` throws an exception while running, the Future transitions to an abnormally completed state; the error does not escape the worker in the usual manner of tasks submitted with `execute`.

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalArgumentException("invalid quantity");
    }
});

try {
    Integer value = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Task failed: " + cause);
}
```

The caller only receives the task's exception when calling `get()`. `ExecutionException.getCause()` returns the underlying cause thrown by the task.

### 3.1. Callable can throw checked exceptions

`Callable.call()` declares `throws Exception`, so a task can throw checked exceptions:

```java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        if (!configurationExists()) {
            throw new java.io.IOException("configuration not found");
        }
        return loadConfiguration();
    }
});

try {
    String config = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof java.io.IOException) {
        // Xử lý lỗi đọc cấu hình.
    } else {
        // Xử lý lỗi task khác.
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

Checked exceptions thrown by `call()` are also delivered via `ExecutionException` when the caller calls `get()`. The caller does not catch `IOException` directly from `get()`.

### 3.2. submit(Runnable) without a business return value

`submit(Runnable)` returns a `Future<?>` to track completion, exceptions, and cancellation. If the task runs normally, `get()` returns `null`:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        sendNotification();
    }
});

try {
    future.get(); // null nếu hoàn tất bình thường.
} catch (java.util.concurrent.ExecutionException ex) {
    report(ex.getCause());
}
```

If a meaningful return value is needed, use `Callable<V>` or the `submit(Runnable, result)` overload with a defined result value.

## 4. submit does not make errors disappear

A common misconception is thinking `submit` "swallows" exceptions. In reality, the exception is retained in the Future for the caller to retrieve later:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        throw new IllegalStateException("failed");
    }
});

// Nếu không bao giờ gọi get() hoặc có cơ chế quan sát khác,
// lỗi có thể không được báo tới log nghiệp vụ.
```

The task still failed. It is simply that the worker does not necessarily pass that exception to the uncaught exception handler, because the Future wrapper caught and stored the error. If the application discards the Future and has no task-observing hook, errors can be missed in operations.

### 4.1. Catching errors inside the task changes the Future result

If a task catches the exception itself and does not rethrow, the Future considers the task normally completed:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        try {
            processPayment();
        } catch (RuntimeException ex) {
            logFailure(ex);
            // Không ném lại: Future sẽ hoàn tất bình thường.
        }
    }
});
```

In that case `future.get()` does not throw `ExecutionException` simply because the exception was caught. If business logic requires the caller to know the payment failed, rethrow the exception or return a result with an explicit status rather than catching and ignoring it.

## 5. Distinguishing task failure and task rejection

The two scenarios occur at two different times:

| Scenario | Timing | Common manifestation | Meaning |
| --- | --- | --- | --- |
| **Rejection** | When calling `execute`/`submit` | `RejectedExecutionException` if rejection handler throws | Executor did not accept task under current policy |
| **Task failure via execute** | After task was accepted and ran | Uncaught exception from worker; hook may receive `Throwable` | Code inside `Runnable.run()` failed |
| **Task failure via submit** | After task was accepted and ran | `Future.get()` throws `ExecutionException` | Code inside `Runnable`/`Callable` failed |
| **Cancellation** | During Future lifecycle | `Future.get()` throws `CancellationException` | Result was cancelled; not a normal task exception |

Example of rejection because the executor has shut down:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.shutdown();

try {
    executor.submit(new Runnable() {
        public void run() {
            process();
        }
    });
} catch (java.util.concurrent.RejectedExecutionException ex) {
    // Task chưa được executor nhận theo chính sách rejection.
}
```

Here no Future is returned successfully to call `get()` on. The caller must handle rejection right at the task submission site.

### 5.1. Rejection policy can change how rejections are observed

With `ThreadPoolExecutor`, the rejection handler determines how tasks that cannot be accepted are handled:

| Policy | Behavior | Points to note |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Default; caller gets rejection signal immediately |
| `CallerRunsPolicy` | Runs task on calling thread if executor has not shut down | Task may run synchronously in caller; if executor has shut down, handler does not run task |
| `DiscardPolicy` | Drops rejected task | No exception; caller might think task was accepted |
| `DiscardOldestPolicy` | Drops head task from queue then retries submitting new task | Old task may be lost; must evaluate impact on previously returned Future |

In particular, using `DiscardPolicy` or a rejection handler that silently drops tasks with `submit` can cause the dropped task's Future to **never complete**. Likewise, `CallerRunsPolicy` when the executor has shut down does not run the task; the Future can have no result if the policy simply drops the task silently. Choose task-dropping policies only when the application has an explicit mechanism to track and complete/cancel Futures.

A custom rejection handler can also record, durably persist, or forward tasks to another executor. In that case, clearly define where the task was accepted and who owns its lifecycle.

## 6. ThreadPoolExecutor.afterExecute: hook observing errors of both execute and submit

`ThreadPoolExecutor` has a protected hook:

```java
protected void afterExecute(Runnable task, Throwable error)
```

This hook is called after a task finishes executing. The `error` parameter can contain an error escaping a task run via `execute`. However, for tasks submitted via `submit`, the task is usually wrapped in a `FutureTask`, which catches errors and stores them in the Future; therefore, `error` passed to the hook is usually `null` even when the task failed.

To observe both styles, the hook can inspect a completed Future:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;

class ObservedExecutor extends ThreadPoolExecutor {
    ObservedExecutor(
            int corePoolSize,
            int maximumPoolSize,
            long keepAliveTime,
            java.util.concurrent.TimeUnit unit,
            java.util.concurrent.BlockingQueue<Runnable> queue) {
        super(corePoolSize, maximumPoolSize, keepAliveTime, unit, queue);
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        super.afterExecute(task, error);

        Throwable failure = error;
        if (failure == null && task instanceof Future<?>) {
            Future<?> future = (Future<?>) task;
            if (future.isDone()) {
                try {
                    future.get();
                } catch (CancellationException ex) {
                    // Ghi nhận cancellation riêng, không coi là task failure.
                    return;
                } catch (ExecutionException ex) {
                    failure = ex.getCause();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }

        if (failure != null) {
            reportTaskFailure(failure);
        }
    }

    private void reportTaskFailure(Throwable failure) {
        System.err.println("Task failed: " + failure);
    }
}
```

Key points:

- For tasks via `execute`, `error` can be non-null when an exception escapes `run()`.
- For tasks via `submit`, `error` is usually `null`; the hook needs to check `Future` and call `get()` when the Future is done to obtain `ExecutionException`.
- Only call `get()` after confirming the Future is done so the hook does not wait indefinitely.
- `CancellationException` is a cancellation state, which can be recorded as a separate metric instead of reported as a business exception.
- If the thread running the hook is interrupted while reading the Future, restore interrupt status and do not swallow the signal.
- Code inside `afterExecute` must be lightweight and not throw unexpected exceptions; a failing hook can affect the worker.

Hooks are an extension point of `ThreadPoolExecutor`, not methods on the `ExecutorService` interface. If an application uses a different executor implementation, a corresponding observation mechanism is needed.

## 7. Observing exceptions from Future on the caller side

If the caller needs to make business decisions based on the result, handling directly at the `get()` call site is usually clear:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() throws Exception {
        return calculateInvoice();
    }
});

try {
    Integer total = future.get();
    persistTotal(total);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    stopWaiting();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof java.io.IOException) {
        scheduleRetry();
    } else {
        reportFailure(cause);
    }
}
```

Do not just log the exception and proceed as if the task succeeded. The caller needs to distinguish:

- Retryable errors, such as transient I/O errors.
- Data or business errors that should not be retried automatically.
- Waiting thread interrupted, usually a stop coordination signal.
- Future cancelled, meaning the result is no longer requested or was cancelled.

Retry policies must consider task idempotency. If a task already performed partial side effects before throwing an exception, resubmitting the whole task can cause duplicate processing.

## 8. Multiple tasks: collecting exceptions without missing any

When submitting multiple tasks with `submit`, keep the Futures if all results must be checked:

```java
List<Future<Integer>> futures =
        new ArrayList<Future<Integer>>();

for (final Integer input : inputs) {
    futures.add(executor.submit(new Callable<Integer>() {
        public Integer call() {
            return calculate(input);
        }
    }));
}

for (Future<Integer> future : futures) {
    try {
        Integer result = future.get();
        collect(result);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break;
    } catch (ExecutionException ex) {
        reportFailure(ex.getCause());
    }
}
```

Without retaining Futures and without a monitoring hook, exceptions of submitted tasks may go unobserved by the caller. For a large number of tasks, `ExecutorCompletionService` can be used to retrieve Futures in completion order rather than submission order; however, `get()` must still be called to obtain the result or exception.

If breaking out of the loop immediately when interrupted, decide the policy for remaining Futures: continue collecting, cancel, or hand over to another owner to manage. Never leave running tasks without a lifecycle owner.

## 9. Common mistakes

| Misconception | What actually happens | Remedy |
| --- | --- | --- |
| `execute()` throws task exceptions back to caller | Task usually runs on another worker; exception escapes the worker | Configure uncaught handler or executor hook |
| `submit()` makes tasks unable to fail | Exception is stored in the Future | Call `get()` or monitor the Future |
| `afterExecute` always receives Throwable when a submitted task fails | `FutureTask` caught the error so the hook usually receives `null` | Check Future and call `get()` when done |
| `RejectedExecutionException` is an error inside the task | It is an admission error at submit/execute time | Handle at the task submission boundary |
| `isDone()` means the task succeeded | Done covers normal, exceptional, or cancelled completion | Call `get()` and handle all states |
| `Future.get()` throws the original exception directly | Task failure is wrapped in `ExecutionException` | Use `getCause()` |
| Catching exception in task and ignoring it while expecting Future to report error | Task completed normally from the Future's perspective | Rethrow or return an error status |
| `shutdown()` turns running task errors into rejections | Shutdown only rejects new tasks; accepted tasks continue under shutdown flow | Distinguish accepted tasks from post-shutdown submissions |
| Rejection handler always throws an exception | Some policies run the task in the caller or silently drop it | Read and choose policy per contract |
| `DiscardPolicy` is safe with submit | Dropped task's Future may never complete | Do not use without explicit Future completion/cancellation |
| A worker dying means the whole pool stops | The pool can create replacement workers | Monitor tasks and executor separately |

## 10. Practice exercises

### Exercise 1 — Where does the exception appear?

```java
executor.execute(new Runnable() {
    public void run() {
        throw new IllegalArgumentException("bad input");
    }
});
```

**Question:** does the thread calling `execute()` directly catch `IllegalArgumentException` from `run()`?

**Answer:** usually no. The task runs on a worker; uncaught exceptions escape the worker and go to the uncaught exception handler. Rejection at submission time is a separate case.

### Exercise 2 — Where does submit keep the error?

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalStateException("failed");
    }
});
```

**Question:** when does the caller receive the error and what exception type is thrown?

**Answer:** the caller receives the error when calling `future.get()`, as `ExecutionException`; the original cause is inside `getCause()`.

### Exercise 3 — Distinguishing rejection and failure

The executor has shut down. The caller calls `submit()` and receives `RejectedExecutionException`. Did the task run?

**Answer:** under a rejection policy that throws an exception, the task was not accepted by the executor and no successful Future exists to retrieve a result. This is not an exception raised inside `Callable.call()`.

### Exercise 4 — Why does afterExecute receive null?

A task submitted via `submit()` throws `RuntimeException`, yet `afterExecute(Runnable, Throwable)` receives `Throwable == null`.

**Answer:** the task is wrapped in `FutureTask`; `FutureTask` stores the exception instead of letting it escape `run()`. The hook must check whether `Runnable` is a done Future and call `get()` to retrieve `ExecutionException`.

### Exercise 5 — DiscardPolicy and Future

A `ThreadPoolExecutor` uses `DiscardPolicy`. A caller calls `submit()` when the queue is full and receives a Future. Can that Future safely be awaited indefinitely with `get()`?

**Answer:** you should not. The rejection handler may silently drop the task, so the corresponding Future may never complete. Use an explicit-reporting rejection policy, or design a custom rejection/cancel mechanism and notify the caller of status.

## Key takeaways

- `execute(Runnable)` returns no Future; uncaught exceptions in tasks can escape the worker and reach `UncaughtExceptionHandler`.
- `submit(Runnable/Callable)` returns a Future; task exceptions are retained and received by the caller via `Future.get()` as `ExecutionException`.
- `RejectedExecutionException` occurs when the executor refuses to accept a task; it differs from errors occurring after a task has started running.
- `isDone()` does not mean the task succeeded; distinguish normal, exceptional, and cancelled completion.
- `ThreadPoolExecutor.afterExecute` can receive `Throwable` for `execute` tasks, whereas for `submit` tasks errors usually require reading a done Future to obtain the cause.
- A rejection policy may run in the caller or silently drop tasks; drop policies can leave Futures never completing.
- Retain Futures when results or exceptions are needed; handle `InterruptedException`, cancellation, and retries according to the business contract.
