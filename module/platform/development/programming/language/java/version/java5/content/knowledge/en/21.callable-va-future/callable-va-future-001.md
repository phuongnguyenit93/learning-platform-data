# Callable<V>, Return Values, and Checked Exceptions

## 1. Why Are Callable and Future Needed?

In a multithreaded application, a task often needs to do more than perform an action and finish. A task may have to **return a result**, report an error, be cancelled, or be waited on for a specific duration.

`Runnable` only has the `run()` method returning `void`. Since Java 5, `Callable<V>` adds a task contract with a result type `V` and allows declaring checked exceptions. When submitting a `Callable` to an `ExecutorService`, the `submit` method returns a `Future<V>` to track that result.

The three components have distinct responsibilities:

- **`Callable<V>`** describes the work and the result data type.
- **`ExecutorService`** accepts the work and decides where and when to execute it.
- **`Future<V>`** represents the eventual result, allowing waiting, checking status, or requesting cancellation.

Short example:

```java
Callable<Integer> calculate = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return 20 + 22;
    }
};

ExecutorService executor = Executors.newSingleThreadExecutor();
Future<Integer> future = executor.submit(calculate);

try {
    Integer result = future.get();
    System.out.println(result); // 42
} finally {
    executor.shutdown();
}
```

In the example, `submit` does not directly return the number `42`; it returns a `Future<Integer>`. When `get()` is called, the program waits for the task to complete and receives the `Integer` value.

These APIs were introduced in Java 5 and remain a useful foundation in modern Java, even when applications use thread pools, virtual threads, or higher-level asynchronous APIs.

## 2. The Contract of Callable<V>

`Callable<V>` belongs to `java.util.concurrent` and has one method:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

Two important differences compared to `Runnable`:

1. `call()` returns a value of type `V`; `V` can be any reference type compatible with generics.
2. `call()` declares `throws Exception`, so an implementation can throw checked exceptions such as `IOException`, `SQLException`, or `InterruptedException`.

Example of a data-reading task:

```java
import java.io.IOException;
import java.util.concurrent.Callable;

final class ReadReport implements Callable<String> {
    private final String reportId;

    ReadReport(String reportId) {
        this.reportId = reportId;
    }

    @Override
    public String call() throws IOException {
        if (reportId == null || reportId.length() == 0) {
            throw new IOException("Report ID is missing");
        }

        return "Report: " + reportId;
    }
}
```

`Callable<String>` means that upon successful execution, `call()` returns a `String`. If an error occurs, the method can throw an exception. The type `V` describes the **result on success**, not the exception type.

### 2.1. Callable Does Not Create a Thread by Itself

Creating a `Callable` object only describes the task:

```java
Callable<Long> task = new Callable<Long>() {
    @Override
    public Long call() {
        return System.currentTimeMillis();
    }
};
```

No work runs merely because the `task` variable is created. To execute it, an execution mechanism is needed, usually `ExecutorService.submit(task)`, or wrapping it in a `FutureTask` and passing it to an `Executor`.

This separation allows testing the computation logic independently while changing the executor according to operational needs.

## 3. Callable vs. Runnable

| Characteristic | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Method | `run()` | `call()` |
| Return value | `void` | `V` |
| Checked exception declaration | Cannot declare checked exceptions in the `run()` signature | Can declare `throws Exception` |
| Submission via `ExecutorService` | `execute` or `submit` | `submit` |
| Future | `submit(Runnable)` returns `Future<?>` | `submit(Callable<V>)` returns `Future<V>` |

Use `Runnable` when a task mainly performs side effects and does not need to return data directly. Use `Callable<V>` when a typed result is needed, or when you want checked errors to pass through the task contract.

Example showing that a `Runnable` can still be submitted using `submit`:

```java
Future<?> completed = executor.submit(new Runnable() {
    @Override
    public void run() {
        System.out.println("Index rebuilt");
    }
});
```

When a `Runnable` task completes normally, `completed.get()` returns `null`. The Future is still useful to know whether the task has finished, was cancelled, or failed.

## 4. Submitting a Callable with ExecutorService.submit

`ExecutorService` has the overload:

```java
<T> Future<T> submit(Callable<T> task);
```

It accepts a `Callable<T>` and returns a `Future<T>` representing the result. Full example:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CallableSubmitDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Integer> sumTask = new Callable<Integer>() {
            @Override
            public Integer call() {
                int total = 0;
                for (int value = 1; value <= 10; value++) {
                    total += value;
                }
                return total;
            }
        };

        try {
            Future<Integer> result = executor.submit(sumTask);
            System.out.println(result.get()); // 55
        } finally {
            executor.shutdown();
        }
    }
}
```

`submit` typically returns before the task completes. The executor may start the task immediately, queue it, or wait for a worker to become available; calling code should not rely on a specific execution order if the contract does not specify one.

If the executor has been shut down or cannot accept more tasks, submission may be rejected with `RejectedExecutionException`. This is an error **at the task acceptance step**, different from an exception thrown by `call()` after the task has been accepted.

## 5. Future<V> Represents a Result Not Yet Ready

`Future<V>` is a handle for a computation result that may complete in the future. It does not necessarily hold a value immediately; initially, the task may not have started or may still be running.

Key methods:

| Method | Meaning |
| --- | --- |
| `get()` | Waits until a result is available; returns `V` or throws an exception |
| `get(timeout, unit)` | Waits at most the specified time |
| `isDone()` | Checks whether the task has finished |
| `isCancelled()` | Checks whether the task was cancelled |
| `cancel(mayInterruptIfRunning)` | Requests task cancellation |

`isDone()` returns `true` when the task completes normally, completes with an error, or was cancelled. Therefore, `isDone()` does not mean a successful result.

`Future` also does not provide a standard API to read completion percentage. If progress is needed, a separate status channel must be designed, such as a callback, event, synchronized counter, or a thread-safe progress object.

## 6. get(): Retrieving Results and Handling Exceptions

`Future.get()` has essentially the signature:

```java
V get() throws InterruptedException, ExecutionException;
```

There are three main scenarios:

- **Success:** returns the value `V` returned by `call()`.
- **Task failure:** throws `ExecutionException`; the root cause can be retrieved via `getCause()`.
- **Waiting thread interrupted:** throws `InterruptedException`.

Example:

```java
import java.util.concurrent.*;

public class FutureGetDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> "completed");

            try {
                String value = future.get();
                System.out.println(value);
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                System.err.println("Task failed: " + cause);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.err.println("Waiting thread interrupted");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

The lambda in the example requires Java 8+. With Java 5 syntax, it can be replaced with an anonymous class:

```java
Callable<String> task = new Callable<String>() {
    @Override
    public String call() {
        return "completed";
    }
};
Future<String> future = executor.submit(task);
```

### 6.1. Why Do Errors from call() Appear in ExecutionException?

`call()` runs on a worker thread, not directly on the thread calling `get()`. Therefore, an exception thrown by the task is stored in the Future state. When the calling thread retrieves the result, `get()` throws `ExecutionException` to report that the computation failed.

Example:

```java
Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        throw new java.io.IOException("Cannot read source");
    }
};

Future<Integer> future = executor.submit(task);

try {
    Integer result = future.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();

    if (cause instanceof java.io.IOException) {
        System.err.println("I/O error: " + cause.getMessage());
    } else {
        System.err.println("Unexpected task error: " + cause);
    }
}
```

Do not merely log `ExecutionException` and ignore the cause if business errors need to be investigated. Classify the root cause and decide whether to retry, report an error, or use a fallback value according to application policy.

Exceptions arising when the executor **does not accept the task** (for example `RejectedExecutionException`) are not errors stored inside the `Future` result; they occur immediately at the submission call.

### 6.2. A Callable Returning null Is Still a Success

`V` can be a reference type and `call()` can return `null`:

```java
Callable<String> noValue = new Callable<String>() {
    @Override
    public String call() {
        return null;
    }
};

Future<String> future = executor.submit(noValue);
String result = future.get(); // null, nhưng task đã hoàn tất bình thường
```

Therefore, do not use `get() == null` to infer that a task has not finished or has failed. Use `isDone()` to check status, and design the result type/contract to distinguish "no data" from "error" if business logic requires it.

## 7. Classifying Exceptions Related to Future

Common exceptions when working with `Future`:

| Exception | Occurs when | How to handle |
| --- | --- | --- |
| `InterruptedException` | The thread waiting in `get` or a waiting operation is interrupted | Stop waiting or handle per policy; typically restore the interrupt flag if not propagating the exception |
| `ExecutionException` | The task ended due to an error | Inspect `getCause()`, classify the cause |
| `TimeoutException` | Wait time expired in `get(timeout, unit)` | Decide whether to continue waiting, cancel the task, or return a timeout status |
| `CancellationException` | `get()` is called on a cancelled Future | Handle as a result that is no longer available |
| `RejectedExecutionException` | The executor refuses to accept the task | Handle immediately at the `submit`/submission step |

Example catching the scenarios of `get`:

```java
try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException ex) {
    System.out.println("Task chưa có kết quả trong 2 giây");
} catch (ExecutionException ex) {
    System.err.println("Task failed: " + ex.getCause());
} catch (CancellationException ex) {
    System.out.println("Task đã bị hủy");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.out.println("Luồng chờ bị interrupt");
}
```

`CancellationException` is an unchecked exception. It can occur when a Future was cancelled before calling `get`, so if the application allows task cancellation, this scenario must be accounted for.

## 8. Timeout Only Limits the Wait Time

`get(timeout, unit)` allows the calling thread to wait for the result within a deadline. When the deadline expires, it throws `TimeoutException`; **the task is not automatically stopped**.

```java
import java.util.concurrent.*;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(1000);
                return "done";
            });

            try {
                System.out.println(future.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("Chưa có kết quả đúng hạn");
                future.cancel(true); // Yêu cầu hủy và interrupt nếu đang chạy
            } catch (ExecutionException ex) {
                System.err.println(ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example, the timeout after 100 ms only ends **the current wait**. The `cancel(true)` call is a separate decision to request task cancellation.

If `cancel` is not called, the task may continue running and complete later. If `cancel` is called, the task may still run for some time if it does not respond to interruption.

## 9. Task Cancellation and the Interrupt Mechanism

`Future.cancel(boolean mayInterruptIfRunning)` requests cancellation of the computation:

- If the task has not started and cancellation succeeds, the task will not be run.
- If the task is running, `mayInterruptIfRunning=true` allows sending an interrupt to the executing thread.
- If the task has already completed or cannot be cancelled, the method returns `false`.
- If cancellation succeeds, `get()` will throw `CancellationException`.

**Interrupt is a cooperative signal, not a command to forcibly terminate a thread.** The task must respond to this signal or call an API that can be interrupted.

Example of a long-running task that can stop cooperatively:

```java
Callable<Integer> scanTask = new Callable<Integer>() {
    @Override
    public Integer call() throws InterruptedException {
        int processed = 0;

        while (processed < 1_000_000) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Scan cancelled");
            }

            // Xử lý một phần công việc
            processed++;
        }

        return processed;
    }
};
```

If the task calls `Thread.sleep`, `wait`, or another interruptible operation, it may receive `InterruptedException`. Once handled and if you want to propagate the signal up to the caller, you can rethrow that exception because `Callable.call()` allows `throws Exception`.

If you catch `InterruptedException` without propagating it, consider restoring the status:

```java
try {
    performInterruptibleWork();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not write tasks that ignore interrupts in an infinite loop; doing so makes cancellation requests ineffective and can prevent the executor from terminating on time.

## 10. submit Overloads and Future Values

`ExecutorService` has three common forms of `submit`:

| Signature | Future value |
| --- | --- |
| `submit(Callable<T> task)` | Result `T` returned by `call()` |
| `submit(Runnable task)` | `Future<?>`; `get()` returns `null` when the task completes normally |
| `submit(Runnable task, T result)` | `Future<T>`; `get()` returns the passed `result` value if the task completes normally |

Example of the overload accepting a predetermined result:

```java
Runnable writeLog = new Runnable() {
    @Override
    public void run() {
        System.out.println("Log written");
    }
};

Future<String> future = executor.submit(writeLog, "OK");
System.out.println(future.get()); // OK
```

Here `Runnable` does not return `"OK"` by itself. The Future value is the `result` argument supplied by the caller, returned when the Runnable completes normally.

If the Runnable fails, the Future still records the error and `get()` throws `ExecutionException`, rather than returning the `result` value.

## 11. Future and Task Groups: invokeAll, invokeAny

When multiple `Callable` tasks need to be submitted, `ExecutorService` can execute a group of tasks.

### 11.1. invokeAll: Waiting for All Tasks

`invokeAll` takes a collection of Callables and returns a list of corresponding Futures. The method returns only when all tasks have completed or been cancelled; the order of Futures in the list corresponds to the order of the input tasks.

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.*;

ExecutorService executor = Executors.newFixedThreadPool(3);

List<Callable<Integer>> tasks = Arrays.asList(
        () -> 10,
        () -> 20,
        () -> 30
);

try {
    List<Future<Integer>> results = executor.invokeAll(tasks);

    for (Future<Integer> result : results) {
        System.out.println(result.get());
    }
} finally {
    executor.shutdown();
}
```

Lambdas in the example require Java 8+. With Java 5, each lambda can be replaced with an anonymous `Callable<Integer>` class.

`invokeAll` also has an overload taking a timeout. If the deadline expires before all tasks complete, incomplete tasks are cancelled per the API contract. If the calling thread is interrupted, incomplete tasks are also cancelled.

### 11.2. invokeAny: Obtaining the First Successful Result

`invokeAny` returns the result of **one successfully completed task** in the group; remaining incomplete tasks are cancelled when the method returns.

```java
List<Callable<String>> replicas = Arrays.asList(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C")
);

String response = executor.invokeAny(replicas);
```

This snippet is illustrative, assuming `queryReplica` is already defined. `invokeAny` is useful when there are multiple alternative sources and only one successful result is needed.

If all tasks fail, the method throws `ExecutionException`. The timed overload may throw `TimeoutException`; waiting being interrupted may throw `InterruptedException`.

Do not use `invokeAny` if business logic requires aggregating **all results**; in that case, `invokeAll` or a suitable aggregation mechanism is better.

## 12. Memory Consistency Between submit, call, and get

Executor and Future are not just orchestration APIs. They also provide memory guarantees specified in the Java concurrency API:

- Actions in a thread prior to submitting a task to an `ExecutorService` happen-before actions taken by that task.
- Actions taken by the task happen-before the successful retrieval of the result via `Future.get()`.

This can be visualized as:

```text
Luồng gửi task                         Luồng worker
---------------                        ------------
Tạo Request
Gán request.id
submit(callable)  -------------------> call()
                                       Đọc request.id
                                       Tính kết quả
                                       Hoàn tất task
        <----------------------------- Future.get()
Nhận kết quả
```

Example:

```java
final class Request {
    final String id;

    Request(String id) {
        this.id = id;
    }
}

Request request = new Request("REQ-100");

Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "processed-" + request.id;
    }
});

String result = future.get();
System.out.println(result); // processed-REQ-100
```

Operations initializing `request` before `submit` are published to the task under the ExecutorService contract. The task's creation of the result before completion is published to the receiving thread via `get()`.

However, if the submitting thread continues modifying `request` after `submit` while the worker reads it, the above relationship does not automatically synchronize subsequent modifications. Use immutable input data, a snapshot, or a separate synchronization mechanism.

## 13. Is Future the Same as CompletableFuture?

`Future<V>` is a contract for tracking a computation and retrieving its result. Since Java 8, `CompletableFuture<V>` adds the ability to manually complete, chain processing steps, and combine multiple computations via `CompletionStage`.

Java 8+ example:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> calculation =
        CompletableFuture.supplyAsync(() -> 20 + 22);

CompletableFuture<String> message =
        calculation.thenApply(value -> "Result: " + value);

System.out.println(message.join()); // Result: 42
```

`CompletableFuture` implements `Future` and `CompletionStage`, suitable when building asynchronous pipelines. `Callable` remains useful when work is described using `call()` and submitted to an `ExecutorService`.

Do not replace every `Future` with `CompletableFuture` just because the API is newer. Choose according to your needs:

- One task, one result, and simple waiting: `Callable` + `Future`.
- Multiple processing steps depending on previous results, combining multiple sources, or chained completion handling: consider `CompletableFuture`.
- Need to control the executor: both models can accept an appropriate executor in their respective APIs.

## 14. Good Callable Design and Handling Exceptions at the Right Layer

A `Callable` should focus on **a single unit of work with a clear result**. Pass input data through the constructor or encapsulated parameters, and avoid relying on shared mutable state without synchronization.

Principles:

1. **Clear result type:** use `Callable<Report>` if the result is a report, `Callable<Integer>` if it is a count.
2. **Meaningful exceptions:** throw exceptions describing the actual error; do not swallow errors and return a dummy value if the caller needs to distinguish failure.
3. **Handle the cause at the calling layer:** the layer calling `get()` classifies `ExecutionException.getCause()` and decides on retry, error reporting, or fallback.
4. **Do not arbitrarily turn errors into null:** `null` can be a valid result; use a result type or separate contract to express the absence of data.
5. **Respect interrupts:** long-running tasks or tasks with waiting operations should respond to cancellation signals.
6. **Manage the executor by proper ownership:** the component that creates the executor is responsible for shutting it down; a component that only receives a shared executor must not close it unless granted ownership.
7. **Do not wait for results on an inappropriate thread:** `get()` can block; avoid calling it on an event loop or request-serving thread if latency does not permit it.

### 14.1. When to Retry?

Retry is a business policy, not an automatic feature of Future. If `call()` fails due to a transient error, the caller can create a new task and resubmit, but must:

- Distinguish transient errors from permanent errors.
- Limit the number of retries and total duration.
- Use appropriate backoff to avoid synchronized retries causing overload.
- Ensure the operation is idempotent or guarded against duplicate execution.
- Do not unconditionally retry `CancellationException` or configuration errors.

Each `submit` creates a new Future representing that run; a failed Future does not automatically rerun.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking creating a Callable makes the task run automatically | Only creates a work description, no executor runs it yet | Submit via `ExecutorService.submit` |
| Expecting `submit(Callable)` to return the result directly | Receives `Future<V>`, not `V` | Call `get()` when the result is needed |
| Catching business exceptions directly around `submit` | Errors in `call()` are usually stored in the Future | Catch `ExecutionException` when retrieving the result |
| Ignoring `ExecutionException.getCause()` | Loses the root cause | Classify and log the cause |
| Assuming timeout automatically stops the task | The task may continue running | Call `cancel` if policy requires, write interrupt-responsive tasks |
| Assuming `cancel(true)` forcibly terminates the thread | Interrupt is only a cooperative signal | Check interrupt and exit properly |
| Using `get() == null` to check if a task is unfinished | Callable can legitimately return null; Runnable submit also returns null on success | Use `isDone` and a result contract |
| Not handling `InterruptedException` properly | Loses the interrupt signal | Propagate or restore the interrupt flag |
| Submitting and immediately calling get for each task | Causes tasks to be waited on sequentially | Submit the batch of tasks first, collect results later |
| Forgetting to shut down the executor | Workers may keep the application running | Close the executor according to ownership |
| Retrying all errors without limits | Causes overload or repeated side effects | Classify errors, limit retries, and use idempotency |

## 16. Practice Exercises

**Exercise 1 — Callable returning a result.** Write a `Callable<Integer>` that computes the sum of numbers from 1 to 100. Submit via `ExecutorService`, get `Future<Integer>`, and print the result. Explain why the Future type is `Integer`.

**Exercise 2 — Checked exception.** Write a `Callable<String>` that reads a path and throws `IOException` when the path is empty. When calling `get()`, catch `ExecutionException`, retrieve the cause, and handle the `IOException` case.

**Exercise 3 — Timeout and cancellation.** Write a task that sleeps for a duration, call `get(100, TimeUnit.MILLISECONDS)`, catch `TimeoutException`, then try `cancel(true)`. Observe how the task responds to the interrupt.

**Exercise 4 — Distinguishing submit errors from call errors.** Configure an already-shutdown executor and try submitting a task to observe `RejectedExecutionException`. Then use an active executor and submit a Callable that throws an exception to observe `ExecutionException` at `get()`.

**Exercise 5 — Runnable with Future.** Submit a `Runnable` using `submit`, obtain `Future<?>`, and call `get()`. Why is the normal result `null`? Try the `submit(Runnable, result)` overload to receive a predetermined value.

**Exercise 6 — Task groups.** Create three Callables returning three different numbers. Use `invokeAll` to get all results; then use `invokeAny` to get one successful result. Explain the difference in goal and lifecycle of the remaining tasks.

## 17. Key Takeaways

- **`Callable<V>`** describes a task with a result of type `V`; `call()` can declare `throws Exception`.
- **`ExecutorService.submit(Callable<V>)`** returns `Future<V>`; the result is only obtained when `get()` is called.
- If `call()` fails, `get()` throws `ExecutionException`; use `getCause()` to find the original exception. `InterruptedException`, `TimeoutException`, and `CancellationException` represent different situations.
- Timeout limits the waiting time; cancelling a task is a separate operation. `cancel(true)` requests an interrupt, not a forced halt of running code.
- `submit(Runnable)` still returns a Future to track completion/failure; the successful result is `null`. The overload accepting `result` returns the provided value.
- Executor/Future provide memory consistency guarantees for actions prior to submit and prior to retrieving a successful result via `get()`; subsequent mutable modifications still require separate synchronization.
- Use `invokeAll` when results from all tasks are needed, `invokeAny` when only one successful result is needed; consider `CompletableFuture` for more complex asynchronous pipelines.
