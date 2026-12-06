# Future and Tracking Asynchronous Results

## 1. What Problem Does Future Solve?

When handing off a task to an executor, the calling thread usually does not want to wait for the work to finish immediately at submission time. However, the application still needs to know whether the task is finished, retrieve the result, handle errors, or request cancellation when the result is no longer needed.

`java.util.concurrent.Future<V>` represents **the result of an asynchronous computation**. The caller receives a `Future` when submitting a task, can continue doing other work, and then return to check or retrieve the result when needed.

For example, a report aggregation service can submit two independent data-reading tasks, continue processing the request, and then retrieve each task's result. `Future` provides a stable reference point to track each computation.

`Future` was introduced alongside the concurrency framework in Java 5 and remains a foundational API in modern Java. Components such as `ExecutorService`, `Callable`, `FutureTask`, and `ExecutorCompletionService` continue to be useful in applications that need to manage background tasks.

This lesson belongs to the **Callable and Future** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on the contract of `Future`, how to track status, wait for results with a time limit, handle exceptions, and cancel tasks. The content also points out important limitations: `Future` does not run the task itself, does not guarantee the task stops immediately when cancelled, and does not provide direct completion callbacks.

## 2. Future Is a Handle to a Result, Not a Thread

A `Future<V>` represents the future result of a computation of type `V`. It does not necessarily correspond one-to-one with a specific thread; the executor decides where and when the task is executed.

The common usage is submitting a `Callable<V>` to an `ExecutorService`:

```java
Callable<Integer> calculation = new Callable<Integer>() {
    @Override
    public Integer call() {
        return 40 + 2;
    }
};

Future<Integer> future = executor.submit(calculation);
```

`submit` returns `Future<Integer>`. This call does not need to wait for the computation result. The caller can continue doing other work:

```java
doOtherWork();

Integer answer = future.get();
System.out.println(answer); // 42
```

`get()` is the point where waiting for the result occurs if the task has not completed. If the task already finished before `get()` is called, the result can be returned immediately.

### 2.1. Related Components

| Component | Role |
| --- | --- |
| `Callable<V>` | Describes a task with a result of type `V`; the `call()` method can throw exceptions |
| `Runnable` | Describes a task that does not return a result |
| `ExecutorService` | Accepts tasks and provides `submit` methods returning `Future` |
| `Future<V>` | Handle to track, retrieve results, check status, and request cancellation |
| `FutureTask<V>` | An implementation combining `Runnable` and `Future`; can be executed by an executor |
| `ExecutorCompletionService<V>` | Retrieves `Future` objects in completion order rather than submission order |

A `Future` can represent a succeeded, failed, or cancelled task. Having a `Future` object does not mean the computation is guaranteed to succeed.

### 2.2. submit with Callable and Runnable

With `Callable<V>`, `Future.get()` returns the result produced by `call()`:

```java
Future<String> response = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "OK";
    }
});
```

With `Runnable`, there is no return value from `run()`:

```java
Future<?> completion = executor.submit(new Runnable() {
    @Override
    public void run() {
        writeAuditRecord();
    }
});
```

If the `Runnable` completes normally, `completion.get()` returns `null`. The `submit(Runnable, T result)` overload allows attaching a caller-provided result to the `Future`; that is not a value returned from `run()`.

## 3. Important Methods of Future

The `Future<V>` interface has the following main operations:

| Method | Meaning | Can block the calling thread? |
| --- | --- | --- |
| `get()` | Waits until a result, failure, or cancellation occurs | Yes, if not yet completed |
| `get(timeout, unit)` | Waits at most the specified duration | Yes, but bounded |
| `isDone()` | Checks whether the computation has finished | No |
| `isCancelled()` | Checks whether the computation was cancelled | No |
| `cancel(mayInterruptIfRunning)` | Requests cancellation of the computation | Usually does not wait for the task to finish |
 
`isDone()` returns `true` if the computation completed **normally, failed, or was cancelled**. Therefore, `isDone() == true` is not synonymous with having a successful result.

`isCancelled()` only indicates whether the task was cancelled. To distinguish between a successful result and a failure, the caller needs to call `get()` and handle the appropriate exceptions.

### 3.1. get() Waits Indefinitely Until a Terminal State

`get()` is the simplest method:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        return calculateTotal();
    }
});

Integer total = future.get();
```

If the task is still running, the thread calling `get()` must wait. If the task completes, the method returns the result. If the task fails, `get()` throws `ExecutionException`; if cancelled, it throws `CancellationException`.

Do not call `get()` immediately after each submission if the goal is to let multiple independent jobs run in parallel. Submit the needed tasks first, then collect results as required.

### 3.2. get(timeout, unit) Limits Wait Time

A request should not wait indefinitely if business logic has a response deadline:

```java
Integer total = future.get(2, TimeUnit.SECONDS);
```

This overload can throw `TimeoutException` if the wait time expires before the computation completes. **Timeout only limits how long the caller waits; it does not automatically cancel the task.**

If application policy requires abandoning the task after the deadline, the caller must decide whether to call `cancel(true)`, while handling the cancellation outcome and related resources.

Example:

```java
try {
    Integer result = future.get(2, TimeUnit.SECONDS);
    System.out.println("result=" + result);
} catch (TimeoutException ex) {
    future.cancel(true); // Yêu cầu hủy; tác vụ phải hợp tác với interrupt.
    System.out.println("Quá thời gian chờ");
}
```

Do not treat a timeout as proof that the task has stopped. The caller may time out while the worker is still processing.

### 3.3. Checking Status Does Not Replace Retrieving the Result

`isDone()` is useful for UI display or deciding whether to wait further, but it does not provide the result:

```java
if (future.isDone()) {
    Integer value = future.get();
}
```

If `isDone()` returns `true`, `get()` will not have to wait because the computation already reached a terminal state; however, `get()` can still throw `ExecutionException` or `CancellationException`. Checking status does not bypass the need for error handling.

Avoid busy waiting loops:

```java
// Không nên: liên tục chiếm CPU chỉ để đợi trạng thái đổi.
while (!future.isDone()) {
    // Busy waiting.
}
```

Instead, use `get()`, `get(timeout, unit)`, or `ExecutorCompletionService` depending on your needs. If periodic UI updates are needed, choose a scheduling mechanism with an appropriate wait interval rather than spinning continuously.

## 4. Observable States and Outcomes

From the caller's perspective, a future typically passes through these stages:

```text
             submit
                |
                v
       Chưa có trạng thái cuối
          /       |       \
         /        |        \
        v         v         v
   Thành công   Thất bại   Bị hủy
        |         |          |
        v         v          v
     get()      get()      get()
     trả V      ném        ném
                Execution   Cancellation
                Exception  Exception
```

This is a conceptual model to understand the outcomes observed by the caller; do not infer that every `Future` implementation must use the exact internal states shown in the diagram.

| Terminal state | `isDone()` | `isCancelled()` | Outcome of `get()` |
| --- | --- | --- | --- |
| Completed normally | `true` | `false` | Returns value `V` |
| Task threw an exception | `true` | `false` | Throws `ExecutionException` |
| Cancelled | `true` | `true` | Throws `CancellationException` |
| Still running / not yet started | `false` | `false` | Waits or times out |

A Future typically represents **a single computation**. Once it reaches a terminal state, calling `get()` multiple times observes the same result or same failure type, rather than rerunning the task.

## 5. Handling Exceptions When Retrieving Results

`Future.get()` can raise four exception types that need to be distinguished.

| Exception | When does it occur? | Handling approach |
| --- | --- | --- |
| `InterruptedException` | The thread waiting in `get` is interrupted | Restore interrupt status or propagate the exception |
| `ExecutionException` | The task ended by throwing an exception | Read `getCause()` to inspect the underlying error |
| `CancellationException` | The Future was cancelled | Handle as a cancelled result according to business logic |
| `TimeoutException` | Timed overload wait time expired | Decide whether to continue waiting, retry, or request cancellation |

### 5.1. ExecutionException and the Root Cause

`Callable.call()` can declare throwing checked exceptions. The Future stores the task's failure; when the caller calls `get()`, the original exception is wrapped in `ExecutionException`:

```java
Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() throws Exception {
        throw new IOException("Không đọc được file");
    }
});

try {
    String value = future.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.out.println(cause.getClass().getSimpleName());
    System.out.println(cause.getMessage());
}
```

Error output:

```text
IOException
Không đọc được file
```

Do not just log `ex.getMessage()` if diagnosing the original error is needed; inspect `getCause()` and preserve the appropriate stack trace.

### 5.2. InterruptedException: Do Not Swallow the Interrupt Signal

`InterruptedException` indicates that the waiting thread was requested to be interrupted. If the current method cannot propagate the exception up due to its contract, the interrupt flag usually needs to be restored:

```java
try {
    return future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Luồng chờ bị ngắt", ex);
} catch (ExecutionException ex) {
    throw new IllegalStateException("Tác vụ thất bại", ex.getCause());
}
```

If the method can declare `throws InterruptedException`, propagating the exception up is often a good choice so higher calling layers can decide to stop the operation.

Avoid catching `InterruptedException` and ignoring it. Doing so clears the interrupt signal and can prevent application shutdown or cancellation from working as intended.

### 5.3. CancellationException Is a Cancelled State, Not a Normal Task Failure

When a future is cancelled, `get()` throws `CancellationException`. This is an unchecked exception, not `ExecutionException`. The application should decide whether cancellation is a valid outcome (for example, the user left the screen) or a situation that needs to be recorded.

Do not lump all exceptions into "task failed" if business logic needs to differentiate them: timeout, user cancellation, thread interruption, and execution failure may lead to different actions.

## 6. cancel and Limitations of Task Cancellation

`cancel(boolean mayInterruptIfRunning)` requests cancellation of the computation:

```java
boolean accepted = future.cancel(true);
```

Parameter:

- `true`: if the task is running, request interrupting the thread executing the task when the implementation can identify that thread.
- `false`: do not request interrupting a running thread; the task may continue running even though the future has transitioned to the cancelled state.
- If the task has not started, successful cancellation prevents it from being executed via that future.

The boolean return value indicates whether the cancellation request was accepted. It may return `false` if the task already completed or cannot be cancelled in its current state.

**Cancelling a Future does not mean forcibly terminating running code.** Interrupt is a cooperative signal. The task must check interrupt status or call APIs that respond to interrupts to stop properly.

### 6.1. Tasks Should Cooperate with Interruption

Example of a task running in small units:

```java
Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        int total = 0;

        for (int i = 0; i < 1000; i++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Đã yêu cầu dừng");
            }

            total += calculatePart(i);
        }

        return total;
    }
};
```

When the caller calls `cancel(true)`, the task has an opportunity to detect the interrupt signal at work-unit boundaries and stop. If the task ignores interrupts, runs a loop without check points, or is calling a library that does not respond to interrupts, it may continue running.

### 6.2. A Future May Report Cancelled While Task Code Is Still Running

With `cancel(true)`, the future can transition to the cancelled state and `get()` throws `CancellationException`, while the task code has not yet finished stopping. Therefore:

- Do not release shared resources solely based on `isCancelled()` becoming `true` if the worker might still access those resources.
- Do not assume cancelling a future rolls back side effects.
- Tasks need interrupt check points and resource cleanup logic in `finally`.
- If confirmation that the worker has actually finished is required, a separate execution-lifecycle tracking mechanism is needed; a Future's cancelled state is not an acknowledgement for all side effects.

## 7. Future and the Java Memory Model

`Future` is not just a container for a result. The API contract includes a **memory-consistency effect**: actions taken by the computation happen-before actions following the corresponding `Future.get()` call in another thread.

Example:

```java
final class Report {
    String title;
    int total;
}

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Report> future = executor.submit(new Callable<Report>() {
        @Override
        public Report call() {
            Report report = new Report();
            report.title = "Doanh thu";
            report.total = 420;
            return report;
        }
    });

    Report report = future.get();
    System.out.println(report.title + ": " + report.total);
} finally {
    executor.shutdown();
}
```

After `get()` returns, field writes performed in the computation are published to the reading thread according to the memory consistency contract of `Future`.

However, this **does not turn Report into an immutable or thread-safe object for all subsequent accesses**. If another thread continues modifying `report.total` while the current thread reads it, the new operations still need separate synchronization.

A good design is usually creating an immutable result, publishing it only after computation completes, and not modifying the shared object graph outside the contract.

## 8. Tracking Multiple Tasks and Receiving Results in Completion Order

If you submit multiple tasks, storing each `Future` and calling `get()` in submission order can cause the caller to wait for a slow task even though other tasks have already finished.

Example:

```java
Future<String> first = executor.submit(slowTask);
Future<String> second = executor.submit(fastTask);

String a = first.get();  // Có thể chờ slowTask.
String b = second.get(); // Có thể đã hoàn tất từ trước.
```

If tasks need to be processed **in completion order**, Java 5 provides `ExecutorCompletionService<V>`.

### 8.1. ExecutorCompletionService

`ExecutorCompletionService` wraps an `ExecutorService`. When a task completes, its corresponding Future is placed into a completion queue; the caller uses `take()` or `poll()` to retrieve the next finished Future.

```java
ExecutorService executor = Executors.newFixedThreadPool(3);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

try {
    completion.submit(taskA);
    completion.submit(taskB);
    completion.submit(taskC);

    for (int i = 0; i < 3; i++) {
        Future<String> completed = completion.take();
        String result = completed.get();
        System.out.println(result);
    }
} finally {
    executor.shutdown();
}
```

`take()` waits until a Future completes; `poll()` immediately returns `null` if no completed result is available yet. The retrieved Future still needs `get()` called on it to obtain the result or observe errors.

This approach is useful when each task is independent and the caller can process each result as soon as it appears, without waiting in submission order.

### 8.2. CompletionService Does Not Replace Future

`CompletionService` helps select Futures in completion order. `Future` still provides status, result, exceptions, and cancellation for each computation. If a specific task needs to be cancelled, save the Future returned by `completion.submit(...)`:

```java
Future<String> search = completion.submit(searchTask);

// Khi người dùng không còn cần kết quả:
search.cancel(true);
```

Even when only using `take()` to get completed results, the caller should still handle `ExecutionException` and `CancellationException` just as with a regular Future.

## 9. FutureTask: When You Need an Object That Is Both Runnable and Future

`FutureTask<V>` is the standard implementation of `RunnableFuture<V>`, combining two roles:

- It can be submitted to an executor for execution because it is a `Runnable`.
- Its result can be tracked because it implements `Future<V>`.

Example:

```java
Callable<Integer> calculation = new Callable<Integer>() {
    @Override
    public Integer call() {
        return 21 * 2;
    }
};

FutureTask<Integer> task = new FutureTask<Integer>(calculation);
executor.execute(task);

Integer result = task.get();
```

`ExecutorService.submit(callable)` usually creates and manages an internal future for the caller, so most applications do not need to create a `FutureTask` manually. Use it directly when you need control over the `RunnableFuture` object or want to integrate it into a specific execution mechanism.

Do not call `run()` on the same `FutureTask` from multiple places expecting the computation to run multiple times; FutureTask represents a single computation and manages its completion state.

## 10. Limitations to Keep in Mind When Using Future

### 10.1. Future Has No Direct Completion Callbacks

Basic `Future` does not provide a method to register callbacks like `whenComplete`. The caller typically must wait with `get()`, check status, or use `CompletionService` to receive completed results.

Since Java 8, `CompletableFuture` adds pipeline composition and callbacks. This is a modern API, not a legacy one. However, it has a richer model and contract than basic `Future`; there is no need to replace every existing `Future` with `CompletableFuture` if only a handle to retrieve a result is needed.

### 10.2. get() Can Cause Deadlock When Using a Thread Pool Improperly

A task occupying a pool worker might submit another task to the **same pool** and then call `get()` to wait for the result. If the pool has no free workers left to run the child task, the parent task may wait forever.

Conceptual example with a single-thread pool:

```text
Worker duy nhất chạy task cha
          |
          v
Task cha submit task con
          |
          v
Task cha gọi childFuture.get()
          |
          v
Worker bị giữ bởi task cha
          |
          v
Task con nằm trong queue, không có worker chạy
          |
          v
Deadlock / chờ không kết thúc
```

Avoid blocking a worker waiting on work scheduled onto the same execution resource that is already exhausted. You can redesign into non-blocking steps, use an appropriate executor, or use another coordination mechanism.

### 10.3. Timeout Is Not an Execution Timeout

`future.get(1, TimeUnit.SECONDS)` only specifies that the caller waits at most one second for that call. The task may still continue running after `TimeoutException` is thrown. If the task must be stopped, the caller has to request cancellation and the task must cooperate with interruption.

### 10.4. Do Not Ignore the Future of Important Tasks

If you submit an important task and discard the Future, the application may miss errors stored inside. With `FutureTask` used by `submit`, task exceptions normally do not surface as uncaught exceptions on the worker; the caller needs to observe `get()` or have a separate monitoring mechanism.

For high-reliability work, add logging, controlled retries, idempotency, and business state persistence. `Future` only tracks in-process computations; it is not a durable queue system and does not guarantee tasks survive when the JVM stops.

## 11. Complete Example: Tracking Results, Timeouts, and Errors

Create file `FutureTrackingDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTrackingDemo {

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<Integer> successful = executor.submit(
                new Callable<Integer>() {
                    @Override
                    public Integer call() {
                        return 6 * 7;
                    }
                }
            );

            Future<Integer> failed = executor.submit(
                new Callable<Integer>() {
                    @Override
                    public Integer call() throws Exception {
                        throw new IllegalArgumentException("invalid input");
                    }
                }
            );

            Future<String> slow = executor.submit(
                new Callable<String>() {
                    @Override
                    public String call() throws Exception {
                        Thread.sleep(3000);
                        return "completed";
                    }
                }
            );

            System.out.println("successfulDone=" + successful.isDone());
            System.out.println("result=" + successful.get());

            try {
                failed.get();
            } catch (ExecutionException ex) {
                System.out.println(
                    "failure=" + ex.getCause().getClass().getSimpleName()
                );
            }

            try {
                System.out.println(slow.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("slow=timeout");
                slow.cancel(true);
            } catch (ExecutionException ex) {
                System.out.println("slowFailure=" + ex.getCause());
            } catch (java.util.concurrent.CancellationException ex) {
                System.out.println("slow=cancelled");
            }
        } catch (ExecutionException ex) {
            System.out.println("unexpected=" + ex.getCause());
        } finally {
            executor.shutdown();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac FutureTrackingDemo.java
java FutureTrackingDemo
```

Lines of output to observe:

```text
successfulDone=true
result=42
failure=IllegalArgumentException
slow=timeout
```

Note on the first line: depending on scheduling, the fast task may already have completed before checking `isDone()`; if not yet finished, the result may be `false`. Therefore, the first status output is not a guaranteed constant. The lines `result`, `failure`, and `slow=timeout` illustrate the three scenarios handled in the example.

The `slow` task sleeps for a duration; upon timeout, the program requests cancellation via `cancel(true)`. `Thread.sleep` responds to interrupts with `InterruptedException`, so the worker can exit early. The example does not rely on the assumption that every task stops immediately upon cancellation.

## 12. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking `submit` returns the result directly | Caller does not have result `V` at submission time | Receive `Future<V>` and retrieve result with `get()` |
| Calling `get()` immediately after each independent submit | Caller may wait sequentially | Submit tasks first, collect results afterward |
| Thinking `isDone()` means success | Failed or cancelled Futures are also done | Call `get()` and handle exceptions |
| Using `get()` without timeout for tasks with deadlines | Caller may wait indefinitely | Use `get(timeout, unit)` and a timeout policy |
| Thinking timeout automatically cancels the task | Worker may continue running | Call `cancel` if policy requires and design cooperative tasks |
| Catching `InterruptedException` and ignoring it | Loses the interrupt signal | Propagate or restore the interrupt flag |
| Logging only `ExecutionException` and ignoring the cause | Hard to identify root error | Inspect `getCause()` and stack trace |
| Not handling `CancellationException` | Cancellation confused with normal success/failure | Define business behavior when a task is cancelled |
| Continuously looping calling `isDone()` | Busy waiting, wastes CPU | Use `get`, timeout, or CompletionService |
| Thinking cancel(true) forcibly terminates the task | Task may ignore interrupt | Design cooperative stop points and cleanup |
| Blocking a worker waiting for a child task in the same pool | Can deadlock when workers run out | Avoid blocking dependencies or design suitable pools/coordination |
| Discarding the Future of important tasks | Misses exceptions stored in the Future | Observe the Future or use an explicit monitoring mechanism |

## 13. Self-Check Exercises

Given the program snippet:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        throw new IOException("data unavailable");
    }
});
```

Answer the following:

1. Does `submit` return a `Future<Integer>` if the task later fails?
2. Does the `IOException` appear directly on the `submit` line or when calling `future.get()`?
3. When `get()` observes a failed task, does the caller receive `ExecutionException` or `IOException`?
4. Which method is used to get the root cause of `ExecutionException`?
5. If `future.isDone()` returns `true`, can we conclude the task succeeded?
6. If `future.get(100, TimeUnit.MILLISECONDS)` throws `TimeoutException`, does the task automatically stop?
7. After `future.cancel(true)` succeeds, what do `future.isDone()` and `future.isCancelled()` return?
8. Why is `while (!future.isDone()) {}` a poor way to wait?
9. When having three tasks and wanting results in completion order, which API should be considered?
10. Why is `Future.get()` useful for the visibility of data written by the task before completion?

**Answers:**

1. Yes, if the executor accepts the task. Future represents both successful results and failure states.
2. Typically errors from the task body are stored in the Future; the caller observes them when calling `get()`.
3. `ExecutionException`; this is the wrapper for errors in the computation.
4. `getCause()`.
5. No. Done can mean success, failure, or cancelled.
6. No. Timeout only ends the caller's wait; the task may still be running.
7. If cancel succeeds, `isDone()` is `true` and `isCancelled()` is `true`.
8. This is busy waiting, continuously consuming CPU while doing no useful work.
9. `ExecutorCompletionService` with `take()` or `poll()`.
10. `Future` has a memory-consistency effect: actions in the computation happen-before subsequent actions following a successful `get()` in another thread.

## 14. References

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): result contract, state, timeout, cancellation, and memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, and task management.
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): task with result and exceptions.
- [Java SE API — FutureTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html): RunnableFuture implementation.
- [Java SE API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): retrieving Futures in completion order.
- [Java SE API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): modern API for asynchronous pipelines and callbacks.

**Key takeaway:** `Future<V>` is a handle for tracking the result of a computation, not a thread and not a guarantee that a task will succeed. Use `get()` to retrieve results, `get(timeout, unit)` to bound wait time, `isDone()`/`isCancelled()` to check status, and `cancel(...)` to request cancellation. Always handle `ExecutionException`, `CancellationException`, and `InterruptedException`; timeout does not automatically stop the worker, and cancellation is only practically effective when the task cooperates with interruption.
