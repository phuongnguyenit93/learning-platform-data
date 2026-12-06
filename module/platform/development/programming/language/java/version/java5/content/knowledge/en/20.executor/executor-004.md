# execute vs. submit

## 1. Two Ways to Hand a Task to an Executor

When an application needs to run background work, the common approach is to hand tasks to an executor rather than manually creating and managing individual threads. Java 5 introduced APIs in `java.util.concurrent` such as `Executor`, `ExecutorService`, `Runnable`, `Callable`, and `Future`. These APIs remain the foundation of concurrent processing in modern Java.

Two commonly encountered methods are:

- `execute(Runnable)`: hands a `Runnable` task to an `Executor` for execution. The method returns neither a result nor a task-tracking object.
- `submit(...)`: hands a task to an `ExecutorService` and receives a `Future` to check completion, retrieve results, observe errors, or request cancellation.

Choosing the right method directly affects how a program handles results and exceptions. `execute` fits when you only need to hand off an action with no return value; `submit` fits when the caller needs to track the task via `Future`.

This lesson belongs to the **Executor** chapter of the `JAVA_VERSION_JAVA5` module. The learning scope covers standard APIs still used today such as `ExecutorService`, `Future`, executor lifecycle management, and error handling. There is no need to manage threads manually just to replace these two methods.

## 2. Differences in API and Task Types

`Executor` defines the basic contract:

```java
public interface Executor {
    void execute(Runnable command);
}
```

`ExecutorService` extends `Executor` and adds task management methods, including the `submit` overloads:

```java
<T> Future<T> submit(Callable<T> task);

Future<?> submit(Runnable task);

<T> Future<T> submit(Runnable task, T result);
```

Comparison table:

| Criterion | `execute(Runnable)` | `submit(...)` |
| --- | --- | --- |
| Interface providing it | `Executor` | `ExecutorService` |
| Arguments | `Runnable` | `Runnable` or `Callable<T>` |
| Return value | `void` | `Future<T>` or `Future<?>` |
| Retrieving computed result | Not available through this API | Yes with `Callable<T>` or a result passed alongside `Runnable` |
| Tracking completion | No handle from the call | `Future.isDone()`, `Future.get()` |
| Requesting cancellation | No handle from the call | `Future.cancel(...)` |
| Observing task errors | Depends on the executor and how the application handles it | Error is stored in `Future`; read via `get()` |
| Use for fire-and-forget | Yes, if an appropriate error-observation strategy exists | Possible, but the Future must be handled if errors need to be known |

### 2.1. execute Only Accepts Runnable

`Runnable` has a `run()` method that does not return a value:

```java
Runnable task = new Runnable() {
    @Override
    public void run() {
        System.out.println("Đang xử lý báo cáo");
    }
};

executor.execute(task);
```

After calling `execute`, the caller does not receive a `Future`. If you need to know whether the task has finished, you need another mechanism designed by the application, or choose `submit`.

`execute` does not mean the task is guaranteed to run on a new thread. The `Executor` contract lets implementations decide how to execute: on a separate thread, a thread pool, or even directly on the calling thread. Therefore, you should not infer that an `execute` call is always asynchronous.

### 2.2. submit Accepts Runnable or Callable

`Runnable` fits tasks that do not need to return a result:

```java
Future<?> completed = executor.submit(new Runnable() {
    @Override
    public void run() {
        System.out.println("Đã ghi audit");
    }
});
```

`Callable<V>` can return a result and declare thrown exceptions:

```java
Callable<Integer> calculate = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return 20 + 22;
    }
};

Future<Integer> result = executor.submit(calculate);
```

If using `submit(Runnable)`, `Future.get()` returns `null` when the task completes successfully because `Runnable.run()` returns no value. If using `submit(Runnable, result)`, `Future.get()` returns the passed-in `result` value when the task completes successfully.

## 3. submit Does Not Mean Running on Another Thread

A common misconception is that `submit` always creates a new thread while `execute` does not. In reality, **both hand work to the executor**. The executor itself decides the execution schedule and thread policy.

Example of an executor that can run directly on the calling thread:

```java
Executor directExecutor = new Executor() {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
};

directExecutor.execute(new Runnable() {
    @Override
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
});
```

`execute` here performs the work immediately on the calling thread. This is a valid implementation of the `Executor` interface.

`ExecutorService.submit` typically creates a `RunnableFuture` to represent the task and then delegates that object through `execute`. Therefore, if an executor has a policy of running tasks on the caller thread, a submitted task can also run on the caller thread. `Future` is still useful because the caller can retrieve the result or exception, even if the task already completed before `submit` returned.

With `ThreadPoolExecutor` and the `CallerRunsPolicy` policy, when the pool is saturated but not yet shut down, a rejected task may be run directly on the calling thread. This is a form of load throttling, and also means the calling code may end up performing the work itself rather than only delegating it.

**Distinguish two questions:**

1. Who decides which thread runs the task? **The Executor**.
2. What does the caller receive to track the task? **`execute` returns no handle; `submit` returns a `Future`**.

## 4. Future: Tracking Completion and Retrieving Results

`Future<V>` represents the result of an asynchronous computation. Some important methods:

| Method | Meaning |
| --- | --- |
| `get()` | Waits if necessary, then returns the result or throws the corresponding exception |
| `get(timeout, unit)` | Waits at most the specified duration |
| `isDone()` | Indicates whether the task has completed, failed, or been cancelled |
| `isCancelled()` | Indicates whether the task was cancelled |
| `cancel(mayInterruptIfRunning)` | Requests cancellation; may request interrupting the running thread |

Exceptions commonly needing handling when calling `get()`:

- `InterruptedException`: the waiting thread was interrupted. Usually the interrupt status should be restored if the exception cannot be propagated upward.
- `ExecutionException`: the task terminated by throwing an exception; the root cause lies in `getCause()`.
- `CancellationException`: the task was cancelled.
- `TimeoutException`: appears only with the `get(timeout, unit)` overload when the wait time expires before the task completes.

`Future.get()` is an operation that can block the calling thread. If called immediately after `submit`, the caller may have to wait for the task to finish and lose the benefit of doing other work while waiting. With multiple independent tasks, it is usually better to submit them all first, then collect results as needed.

### 4.1. Example of Retrieving a Result from Callable

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() {
            return 6 * 7;
        }
    });

    Integer answer = future.get();
    System.out.println(answer); // 42
} finally {
    executor.shutdown();
}
```

`submit` does not wait for the result. `get` is the point where the caller waits and receives the result. In a short example, the task may finish before or after the caller calls `get`; both are valid.

### 4.2. submit Runnable with a Caller-Provided Result

```java
Future<String> future = executor.submit(
    new Runnable() {
        @Override
        public void run() {
            System.out.println("Đã gửi email");
        }
    },
    "EMAIL_SUBMITTED"
);

String status = future.get();
```

The value `"EMAIL_SUBMITTED"` is not a value returned by `Runnable.run()`. It is a fixed result that `submit(Runnable, T)` associates with the `Future` when the task completes successfully.

## 5. Key Difference When a Task Throws an Exception

This is the practical difference most likely to cause operational bugs.

### 5.1. execute: No Future to Retrieve Exceptions

`Runnable.run()` does not declare `throws` for checked exceptions. If the work calls an API that can throw a checked exception, it must be caught or converted inside `run()`:

```java
executor.execute(new Runnable() {
    @Override
    public void run() {
        try {
            writeFile();
        } catch (IOException ex) {
            // Ghi log, chuyển thành lỗi ứng dụng hoặc xử lý phù hợp.
            throw new IllegalStateException("Không thể ghi file", ex);
        }
    }
});
```

With `ThreadPoolExecutor`, if a task is handed over with `execute` and throws an uncaught `RuntimeException` or `Error`, the worker may terminate abnormally; the exception goes to the thread's `UncaughtExceptionHandler`. The pool may create a replacement worker to maintain operation according to its configuration.

However, `Executor` is an abstraction: a custom executor may run on the caller thread or handle exceptions in its own way. There is no `Future` from `execute` for the caller to call `get()` and receive task errors.

### 5.2. submit: Exceptions Are Held Inside the Future

`ExecutorService` usually wraps submitted tasks in a `FutureTask`. If `Callable.call()` or `Runnable.run()` throws a `Throwable`, the failure outcome is recorded in the `Future`. The caller observes the exception when calling `get()`:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() throws Exception {
            throw new IOException("Không đọc được dữ liệu");
        }
    });

    try {
        Integer value = future.get();
    } catch (ExecutionException ex) {
        Throwable cause = ex.getCause();
        System.out.println(cause.getClass().getSimpleName());
        System.out.println(cause.getMessage());
    }
} finally {
    executor.shutdown();
}
```

Output of the error-handling block:

```text
IOException
Không đọc được dữ liệu
```

Points to remember:

- The `submit` call itself normally returns a `Future` immediately once the task is accepted, regardless of whether the task will succeed or fail.
- Exceptions thrown by the task body do not automatically appear at the `submit` statement; the caller must call `Future.get()` to observe `ExecutionException`.
- If the `Future` is never checked, errors may be ignored in application logic.
- In `ThreadPoolExecutor`, `FutureTask` retains the exception internally, so `afterExecute(Runnable, Throwable)` normally receives `null` as the `Throwable` parameter for a failed submitted task. If centralized monitoring is needed, this hook must inspect the `Future` object and retrieve the outcome in a way that does not block unexpectedly.

### 5.3. Comparing Error Behavior

| Scenario | `execute` | `submit` |
| --- | --- | --- |
| Task succeeds | Does not return a result via a handle | `Future.get()` returns the result or `null` |
| `Runnable` throws unchecked exception in `ThreadPoolExecutor` | Worker may terminate abnormally; uncaught handler is called | Exception is stored in `FutureTask` |
| `Callable` throws checked exception | Does not directly accept `Callable`; must handle inside `Runnable` if using `execute` | `get()` throws `ExecutionException` with cause |
| Caller wants to check errors | Needs a handler/logging/other application mechanism | Call `get()` and inspect `getCause()` |
| Caller does not observe errors | May appear in uncaught handler depending on executor | May be missed if the Future is not checked |

You should not conclude that `execute` always sends errors to the uncaught handler in every kind of executor. That is behavior that must be understood per specific implementation, especially with `ThreadPoolExecutor`; an executor running tasks directly on the caller thread can let exceptions propagate to the caller.

## 6. Cancellation and Interruption

`Future.cancel(true)` requests cancellation of the task and may interrupt the executing thread. This is a **cancellation request**, not a guarantee that every task stops immediately.

Example of a task that should cooperate with interruption:

```java
Future<?> future = executor.submit(new Runnable() {
    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            doSmallUnitOfWork();
        }
    }
});

future.cancel(true);
```

When receiving an interrupt, the task should stop at a safe work boundary and release resources. If the task is waiting on a method that throws `InterruptedException`, handle it according to that method's contract. Do not catch and ignore an interrupt:

```java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

If `InterruptedException` cannot be propagated outward, restoring the interrupt flag allows higher calling layers to still detect the interrupt request.

`cancel(false)` requests cancellation without requesting to interrupt a running thread. Whether `true` or `false` is used, the task may already have completed or may not react to interruption. Designing cancellable tasks requires proactively checking for interruption and avoiding uninterruptible processing sections.

`execute` does not return a `Future`, so there is no standard handle from the call itself to cancel that task. If cancellation or lifecycle tracking is needed, `submit` is usually more suitable.

## 7. Task Rejection: Both execute and submit Can Fail Before Running

An executor may stop accepting more work, for example when it has shut down or a rejection policy is triggered. With `ThreadPoolExecutor` using the default `AbortPolicy`, a rejected submission throws `RejectedExecutionException`.

```java
executor.shutdown();

// Có thể ném RejectedExecutionException vì executor đã shutdown.
executor.execute(task);

// Tương tự, submit cũng có thể bị từ chối trước khi trả Future.
executor.submit(task);
```

This is an exception of **the task submission process**, different from an exception thrown by the task body after being accepted.

### 7.1. Rejection Policy Affects How submit Ends

`ThreadPoolExecutor` supports rejection policies such as:

| Policy | General Behavior | What to Watch With submit |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller immediately knows about the rejection |
| `CallerRunsPolicy` | Runs the task on the calling thread if the executor has not shut down | `submit` may execute immediately; call duration may increase |
| `DiscardPolicy` | Drops the rejected task without reporting an error | The Future created for the submitted task may never complete |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task | The Future of the dropped task may never complete if not cancelled |

With submitted tasks, policies that silently drop tasks are especially dangerous: the caller has already received a `Future`, yet that `Future` may remain incomplete forever. If using a discard policy, you need a mechanism to cancel/complete dropped futures or choose an observable rejection policy.

### 7.2. Do Not Confuse Rejection with Task Failure

- **Rejection:** the executor does not accept the work; the `execute`/`submit` call may throw `RejectedExecutionException`.
- **Task failure:** the executor accepted and ran the work, but the task body threw an error; with `submit`, the caller reads the error via `Future.get()`.

Separating the two cases helps the system accurately record the count of rejected requests versus requests that were accepted but failed during processing.

## 8. Complete Example: execute, submit Runnable, and submit Callable

The following `ExecuteSubmitDemo.java` file uses Java 5-compatible syntax for the core APIs:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ExecuteSubmitDemo {

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            // execute: giao Runnable, không có Future trả về.
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("execute: audit written");
                }
            });

            // submit(Runnable): Future<?> dùng để theo dõi hoàn tất.
            Future<?> done = executor.submit(new Runnable() {
                @Override
                public void run() {
                    System.out.println("submit Runnable: cache refreshed");
                }
            });
            done.get(); // Chờ Runnable hoàn tất; kết quả là null.

            // submit(Callable): Future<Integer> giữ kết quả.
            Future<Integer> answer = executor.submit(new Callable<Integer>() {
                @Override
                public Integer call() {
                    return 20 + 22;
                }
            });

            System.out.println("result=" + answer.get());

            // submit(Runnable, result): kết quả do caller cung cấp.
            Future<String> status = executor.submit(new Runnable() {
                @Override
                public void run() {
                    System.out.println("submit Runnable with result: done");
                }
            }, "COMPLETED");

            System.out.println("status=" + status.get());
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
javac ExecuteSubmitDemo.java
java ExecuteSubmitDemo
```

Output lines may appear in different orders because the executor has two workers. Contents to observe:

```text
execute: audit written
submit Runnable: cache refreshed
result=42
submit Runnable with result: done
status=COMPLETED
```

Note: the line from the `execute` task may print before or after lines from other tasks. `Future.get()` only waits for the exact task attached to that future and does not dictate ordering across all tasks in the pool. The example uses `awaitTermination` in `finally` to wait for the executor to terminate after stopping acceptance of new tasks.

## 9. Choosing execute vs. submit in Application Design

You can use the following decision table:

| Need | Suitable Choice | Reason |
| --- | --- | --- |
| Hand off an action, no result or handle needed | `execute(Runnable)` | Concise API, does not create a Future for the caller |
| Need to retrieve a computed result | `submit(Callable<T>)` | `Future<T>` provides the result |
| Need to wait for a Runnable to complete | `submit(Runnable)` | `Future<?>` allows calling `get()` |
| Need to cancel a task on user request | `submit(...)` | Caller has `Future.cancel(...)` |
| Need to distinguish task failure via caller | `submit(...)` and observe Future | `get()` provides `ExecutionException` |
| Want to submit a task without waiting, yet still record errors | `execute` with clear error handling, or `submit` with a Future-monitoring mechanism | Do not let errors disappear |
| Using an API typed only as `Executor` | `execute(Runnable)` | `submit` does not exist on the `Executor` interface |

Do not choose `submit` just because it feels "newer" or `execute` just because it feels "lighter". Base the choice on the contract the caller needs: results, cancellation, error observation, and lifecycle management.

### 9.1. Fire-and-Forget Still Needs Error Observation

A task that does not need a result can still fail. If choosing `execute`, define where errors are handled: logger, uncaught exception handler, a `Runnable` wrapper with `try/catch`, or an executor monitoring mechanism.

If choosing `submit` and then ignoring the `Future`, errors inside `FutureTask` may not surface as worker uncaught exceptions. Thus, `submit` is not automatically better for logging; use it only when the system actually observes the future or has a dedicated monitoring mechanism.

### 9.2. Do Not Call get Immediately If Parallel Processing Is Desired

An example that easily forfeits concurrency benefits:

```java
Future<Integer> first = executor.submit(taskA);
Integer a = first.get(); // Có thể chờ taskA xong ngay tại đây.

Future<Integer> second = executor.submit(taskB);
Integer b = second.get();
```

If `taskA` and `taskB` are independent, both can be submitted first:

```java
Future<Integer> first = executor.submit(taskA);
Future<Integer> second = executor.submit(taskB);

// Thu thập kết quả sau khi đã giao cả hai.
Integer a = first.get();
Integer b = second.get();
```

This approach allows the executor to run both tasks while the caller has not yet waited on the first result. The order of `get` calls may still make the caller wait for the first future even if the second future finished earlier; if processing in completion order is needed, consider `CompletionService`.

## 10. ExecutorService Lifecycle Must Be Managed

`execute` and `submit` do not replace managing the executor's lifecycle. With `ExecutorService`, you need to define when to stop accepting work and wait for handed-off tasks to complete.

| API | Meaning |
| --- | --- |
| `shutdown()` | Stops accepting new tasks, continues processing already-accepted tasks |
| `shutdownNow()` | Attempts to stop running tasks via interrupt and returns unstarted waiting tasks |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate within a bounded time |
| `isShutdown()` | Whether the executor has started shutting down |
| `isTerminated()` | Whether all tasks have terminated after shutdown |

Executor closing pattern:

```java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

`shutdownNow()` only **attempts** to interrupt executing threads; tasks must cooperate with interruption. Do not assume all work will stop immediately or that any in-progress side effects will be rolled back.

If the executor is a framework/container-managed resource, follow the container's lifecycle rather than arbitrarily shutting down a shared executor.

## 11. Memory Relationships When Using submit and Future.get

Concurrency APIs not only manage scheduling, they also carry a memory consistency contract. By the `ExecutorService` contract, actions in a thread before submitting a task happen-before the actions of that task. By the `Future` contract, actions taken by the computation happen-before actions following a successful `Future.get()` in another thread.

This is useful when passing prepared input data to a task and reading the result after the future completes:

```java
final String requestId = "REQ-42";

Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "processed:" + requestId;
    }
});

String result = future.get();
System.out.println(result);
```

This relationship does not mean any mutable data shared after submission becomes thread-safe automatically. If another thread continues modifying the input object while the task reads it, those operations still need separate synchronization design. `Future.get()` provides a synchronization point for the completed computation's result; it does not make the entire object graph immutable.

## 12. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Thinking `execute` returns a Future | Cannot call `get` or `cancel` on the result | Use `submit` when a handle is needed |
| Thinking `submit` always runs on another thread | May run on the caller depending on executor policy | Check the implementation and rejection policy |
| Calling `submit` and discarding the Future | May miss exceptions inside the task | Observe `get`, callbacks, or a monitoring mechanism |
| Thinking `submit` immediately throws the task's exception | Exception is stored inside the Future | Catch `ExecutionException` when calling `get` |
| Not handling `RejectedExecutionException` | Lost requests when pool shuts down/overloads | Define rejection policy and handle failed submissions |
| Using `DiscardPolicy` with Future while still waiting on `get` | Future may never complete | Use an observable rejection policy or cancel dropped futures |
| Calling `get` immediately after each submit | Caller may serialize waiting | Submit independent tasks first, then collect results |
| Treating `cancel(true)` as immediate stop | Task may ignore interrupt | Design tasks that cooperate with interruption |
| Failing to shut down an application-owned executor | Worker threads may stay alive | Manage lifecycle with shutdown/awaitTermination |
| Treating Future.get as protecting all mutable data | Other race conditions remain | Use immutability, volatile, locks, or proper synchronization |

## 13. Self-Check Exercises

Given the code snippet:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        if (System.currentTimeMillis() > 0) {
            throw new IOException("source unavailable");
        }
        return 10;
    }
});
```

Answer:

1. Does `submit` return a `Future<Integer>` if the task later throws `IOException`?
2. Does the exception appear directly on the `submit` line or when calling `future.get()`?
3. If `future.get()` fails because the task threw `IOException`, what exception type does the caller catch and how does it obtain the root cause?
4. If `submit(Callable<Integer>)` is changed to `execute(Runnable)`, does the caller still receive a `Future`?
5. With `submit(new Runnable(){...})`, what does `Future.get()` return upon success?
6. Does `cancel(true)` guarantee the task stops immediately?
7. If the executor uses `CallerRunsPolicy`, can a submitted task run on the calling thread?
8. If `DiscardPolicy` is used and a submitted task is dropped, what can happen to the `Future`?

**Answers:**

1. Yes, if the executor accepts the task. `Future` represents the successful or failed outcome of the computation.
2. Normally the exception from the task body is stored in the `Future` and observed at `future.get()`, not thrown directly at `submit`.
3. Catch `ExecutionException` and use `getCause()` to obtain the original `IOException`.
4. No. `execute` accepts `Runnable` and returns `void`.
5. Returns `null` because `Runnable.run()` has no result.
6. No. It requests an interrupt if the task is running; the task must cooperate with interruption.
7. Yes. `CallerRunsPolicy` can run the task on the calling thread when the pool has not shut down and rejects due to saturation.
8. The Future may not complete, causing a `get()` call to wait forever unless another mechanism handles the dropped state.

## 14. References

- [Java SE API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html): the `execute(Runnable)` contract and execution policy.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, shutdown, invoke, and memory-consistency effects.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): retrieving results, timeouts, cancellation, and memory consistency.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): workers, rejection handler, and the `afterExecute` hook.
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tasks that return a result and can throw exceptions.

**Takeaway:** `execute(Runnable)` only hands off a task and returns `void`; `submit(...)` hands off a task via `ExecutorService` and returns a `Future` for tracking. `submit` neither guarantees running on another thread nor makes errors disappear on its own: task errors are observed via `Future.get()`. Handle rejection, cancellation, interruption, and the executor lifecycle as distinct parts of the concurrency contract.
