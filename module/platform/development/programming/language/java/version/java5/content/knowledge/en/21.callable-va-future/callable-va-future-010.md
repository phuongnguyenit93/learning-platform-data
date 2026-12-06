# invokeAll and Waiting for a Batch of Tasks

## 1. When You Need to Submit Multiple Tasks and Wait for the Whole Batch

An application may need to call multiple independent services, compute multiple data partitions, or process a batch of work and then aggregate the results. If you submit each task using `submit()` and call `Future.get()` immediately after each submission, the calling thread may wait for the first task to complete before submitting the second task. That approach inadvertently serializes part of the work.

`ExecutorService.invokeAll()` solves the scenario of **submitting a batch of `Callable` tasks and waiting until the entire batch completes**, or until a deadline expires if using the timed overload. The method returns a list of `Future` objects for the caller to read results, inspect exceptions, or check cancellation status.

`invokeAll` is a concurrency API from Java 5 and is still used in modern Java. It fits when the caller needs the results of **all tasks**. If only one successful result is needed, `invokeAny` has different semantics; if results should be processed as each task finishes, `ExecutorCompletionService` is usually more appropriate.

After this lesson, you can:

- Use both overloads of `invokeAll` with and without timeout.
- Understand why the order of the `Future` list matches the input collection order, not the completion order.
- Read results and handle `ExecutionException`, `CancellationException`.
- Distinguish timeout, cancellation, and interruption.
- Choose between `invokeAll`, `invokeAny`, and `ExecutorCompletionService`.
- Manage executors and avoid deadlocks when waiting for a task batch inside the same pool running the caller.

## 2. How Does invokeAll Work?

`ExecutorService` provides two overloads:

```java
<T> List<Future<T>> invokeAll(
        Collection<? extends Callable<T>> tasks)
        throws InterruptedException;

<T> List<Future<T>> invokeAll(
        Collection<? extends Callable<T>> tasks,
        long timeout,
        TimeUnit unit)
        throws InterruptedException;
```

General workflow:

```mermaid
flowchart TD
    A[Caller tạo nhóm Callable] --> B[Gọi invokeAll]
    B --> C[Executor tiếp nhận các tác vụ]
    C --> D[Caller chờ nhóm hoàn tất]
    D --> E{Đã hoàn tất cả nhóm?}
    E -- Có --> F[Trả List Future theo thứ tự đầu vào]
    E -- Chưa, có timeout --> G[Hết thời hạn]
    G --> H[Hủy các tác vụ chưa hoàn tất]
    H --> F
    E -- Chưa, bị interrupt --> I[Hủy tác vụ chưa hoàn tất]
    I --> J[Ném InterruptedException]
```

With the untimed overload, the method waits until all tasks complete. A task completes when it returns normally or terminates with an exception. **One failed task does not cause `invokeAll` to immediately stop waiting for the remaining tasks**; the exception is stored in the corresponding `Future` and the caller will receive it when calling `get()`.

With the timed overload, the method waits until all tasks complete, the deadline expires, or the caller thread is interrupted. When the timeout expires, incomplete tasks are requested to be cancelled and the method returns the list of `Future` objects. Cancelled Futures need to be identified before calling `get()`.

If the caller thread is interrupted while waiting, `invokeAll` throws `InterruptedException`. Under the contract, incomplete tasks are cancelled. The caller must decide whether to propagate the interruption or restore the interrupt flag when handling the exception.

## 3. Returned Future Order Is Input Order

A very important point: the list returned by `invokeAll` **is ordered according to the iteration order of the input task collection**. This is not the order in which tasks complete.

Example:

```java
List<Callable<String>> tasks = Arrays.asList(
        () -> "task-A",
        () -> "task-B",
        () -> "task-C"
);

List<Future<String>> futures = executor.invokeAll(tasks);
```

`futures.get(0)` corresponds to `task-A`, `futures.get(1)` corresponds to `task-B`, and `futures.get(2)` corresponds to `task-C`, regardless of which task finished first.

Suppose the actual completion order is:

```text
Thứ tự gửi:       A  -> B  -> C
Thứ tự hoàn tất:  C  -> A  -> B
Thứ tự Future:    A  -> B  -> C
```

This is useful when pairing results with original inputs. However, if you want to immediately process whichever task finishes first, do not wait in Future list order; see `ExecutorCompletionService` in a later section.

## 4. Complete Example: Submitting a Batch of Callables and Retrieving All Results

The following example uses `Callable` returning values, `invokeAll` to submit the whole batch, and `Future.get()` to retrieve results. The code is compatible with Java 8+:

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class InvokeAllDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        List<Callable<Integer>> tasks = Arrays.asList(
                () -> calculate(10),
                () -> calculate(20),
                () -> calculate(30)
        );

        try {
            List<Future<Integer>> futures = executor.invokeAll(tasks);

            // Future giữ đúng vị trí tương ứng với task đầu vào.
            for (int i = 0; i < futures.size(); i++) {
                try {
                    Integer value = futures.get(i).get();
                    System.out.println("Task " + i + " = " + value);
                } catch (ExecutionException e) {
                    System.err.println(
                            "Task " + i + " failed: " + e.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }

    private static int calculate(int input) {
        return input * 2;
    }
}
```

Output:

```text
Task 0 = 20
Task 1 = 40
Task 2 = 60
```

In this example, `invokeAll` already waited for all tasks to complete before returning the list. Therefore, subsequent `Future.get()` calls usually return results immediately without waiting for tasks to keep running.

### 4.1. Why Use Callable Instead of Runnable?

`Runnable.run()` does not return a result and does not declare checked exceptions. `Callable<V>.call()` returns a value of type `V` and can throw exceptions:

```java
Callable<Integer> task = () -> {
    if (System.currentTimeMillis() % 2 == 0) {
        return 42;
    }
    throw new IllegalStateException("Calculation unavailable");
};
```

`invokeAll` takes a collection of `Callable<T>` because each task can produce a result for the caller to collect. When a task throws an exception, its `Future` completes abnormally; the exception is observed when calling `get()`.

## 5. One Failed Task Does Not Make invokeAll Fail-Fast

`invokeAll` waits for the entire batch to complete. If one `Callable` throws an exception, other tasks continue executing according to executor policy; the method does not automatically cancel the whole batch just because one task failed.

Example:

```java
List<Callable<String>> tasks = Arrays.asList(
        () -> "success-A",
        () -> {
            throw new IllegalArgumentException("bad input");
        },
        () -> "success-C"
);

List<Future<String>> futures = executor.invokeAll(tasks);

for (int i = 0; i < futures.size(); i++) {
    try {
        System.out.println(futures.get(i).get());
    } catch (ExecutionException e) {
        System.out.println("Task " + i + " error: " + e.getCause());
    }
}
```

The outcome has two successful values and one error at the second task's position. The caller can continue processing the other results instead of losing the whole batch.

Important exceptions when reading a Future:

| Exception | Meaning |
| --- | --- |
| `ExecutionException` | Task terminated with an exception; inspect cause via `getCause()` |
| `CancellationException` | Future was cancelled; no normal result to retrieve |
| `InterruptedException` | Thread calling `get()` was interrupted while waiting |

After an untimed `invokeAll` returns successfully, the Futures in the list have completed, so `get()` does not need to wait further. Even so, `get()` can still throw `ExecutionException` if a task failed or `CancellationException` if a Future was cancelled by another mechanism afterward.

## 6. invokeAll with Timeout

The timed overload is appropriate when the caller can only wait for a specific duration:

```java
List<Future<String>> futures = executor.invokeAll(
        tasks,
        500,
        TimeUnit.MILLISECONDS
);
```

When the method returns because the deadline expired:

- Completed tasks retain their result or exception in their corresponding Future.
- Incomplete tasks are requested to be cancelled.
- The Future list still keeps the order corresponding to the input collection.
- The caller must check cancellation status before calling `get()`.

Handling example:

```java
for (int i = 0; i < futures.size(); i++) {
    Future<String> future = futures.get(i);

    if (future.isCancelled()) {
        System.out.println("Task " + i + " timed out or was cancelled");
        continue;
    }

    try {
        System.out.println("Task " + i + ": " + future.get());
    } catch (ExecutionException e) {
        System.err.println("Task " + i + " failed: " + e.getCause());
    }
}
```

`isDone()` returns `true` whether the task completed normally, completed with an exception, or was cancelled. Therefore, to know if a normal result exists, check `isCancelled()` and handle `get()`.

### 6.1. Timeout Is Not an Absolute Maximum Runtime for Each Individual Task

The deadline of `invokeAll(tasks, timeout, unit)` applies to **waiting time for the whole batch starting from when the method is called**, rather than granting each task its own full timeout.

For example, a batch has three tasks running concurrently, each taking a different amount of time. When the shared deadline ends, unfinished tasks are cancelled; completed tasks retain their results. If the pool has fewer workers than tasks, tasks sitting in the queue also consume the shared time budget while waiting for their turn.

Cancelling via interrupt is a cooperative request. A task blocked in an interrupt-supporting API can stop, whereas a task ignoring interrupts or executing a loop without checking cancellation status may keep running. Do not interpret `invokeAll`'s timeout as a mechanism that forcibly stops all code.

### 6.2. Example of a Task That Stops When Interrupted

```java
Callable<String> slowTask = () -> {
    try {
        Thread.sleep(5_000);
        return "finished";
    } catch (InterruptedException e) {
        // Giữ ngữ nghĩa interruption cho tầng gọi.
        Thread.currentThread().interrupt();
        throw e;
    }
};
```

When the executor cancels the task with an interrupt request, `Thread.sleep` throws `InterruptedException`. The task finishes with an exception and its corresponding Future may be in the cancelled state depending on cancellation timing. For long tasks, periodically check interruption and release resources in `finally`.

## 7. Interruption of the Thread Calling invokeAll

There are two different situations:

1. **Tasks cancelled due to timeout:** `invokeAll` returns a Future list in which incomplete tasks have been requested to be cancelled.
2. **Caller thread interrupted:** `invokeAll` throws `InterruptedException`; the Future list is not returned to the caller and incomplete tasks are cancelled.

If the current layer cannot handle interruption, a common approach is restoring the interrupt flag and propagating an error upward:

```java
static <T> List<Future<T>> invokeAllPreservingInterrupt(
        ExecutorService executor,
        List<? extends Callable<T>> tasks) {
    try {
        return executor.invokeAll(tasks);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Waiting for tasks was interrupted", e);
    }
}
```

Do not swallow the exception:

```java
// Không nên:
try {
    futures = executor.invokeAll(tasks);
} catch (InterruptedException ignored) {
    // Tiếp tục như thể toàn bộ nhóm đã hoàn tất.
}
```

Swallowing interruption deprives the upper orchestration layer of the ability to request stopping a waiting thread. If the current API can declare `throws InterruptedException`, propagating the exception is usually clearer than wrapping it.

## 8. invokeAll, invokeAny, and ExecutorCompletionService

All three APIs coordinate multiple tasks, yet have different goals:

| API | Result | When does it return? |
| --- | --- | --- |
| `invokeAll` | List of `Future` objects for all tasks | Waits for all tasks to complete, or timeout/interruption |
| `invokeAny` | Value from one task that completed successfully | As soon as one successful result is ready; if all fail, throws `ExecutionException` |
| `ExecutorCompletionService` | Futures retrieved in completion order | Caller controls retrieving each result via `take()` or `poll()` |

### 8.1. When Only One Successful Result Is Needed: invokeAny

```java
String firstUsable = executor.invokeAny(Arrays.asList(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C")
));
```

`invokeAny` returns the result of one task that completed successfully. It does not return the entire list of results. Remaining tasks are requested to be cancelled once a successful result is chosen; actual stopping still depends on cooperation with interruption.

Use `invokeAny` for replica queries or strategies trying multiple sources when only one valid result is needed. Do not use it if business logic needs to aggregate all results.

### 8.2. When Processing in Completion Order Is Wanted: ExecutorCompletionService

`ExecutorCompletionService` wraps an `Executor` and places completed Futures into a completion queue. The caller can take the next completed Future, instead of waiting in submission order:

```java
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;

CompletionService<String> completion =
        new ExecutorCompletionService<>(executor);

completion.submit(() -> queryReplica("A"));
completion.submit(() -> queryReplica("B"));
completion.submit(() -> queryReplica("C"));

for (int i = 0; i < 3; i++) {
    Future<String> completed = completion.take();
    try {
        System.out.println(completed.get());
    } catch (ExecutionException e) {
        System.err.println("A task failed: " + e.getCause());
    }
}
```

`take()` waits until a Future completes; `poll()` can check without waiting. Completion service fits when displaying early results, processing unevenly completing data streams, or updating progress per task.

## 9. Practical Example: Aggregating Quotes from Multiple Sources

Suppose an application needs to query three providers and display quotes in the exact order the providers were queried. Each call can fail independently; the caller wants to collect results from all sources within a shared deadline.

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class QuoteAggregationDemo {
    static final class Quote {
        final String provider;
        final BigDecimal price;

        Quote(String provider, BigDecimal price) {
            this.provider = provider;
            this.price = price;
        }
    }

    static Quote requestQuote(String provider) throws Exception {
        // Thay bằng lời gọi HTTP/database có timeout trong ứng dụng thực tế.
        return new Quote(provider, new BigDecimal("125.50"));
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        List<Callable<Quote>> tasks = Arrays.asList(
                () -> requestQuote("Provider-A"),
                () -> requestQuote("Provider-B"),
                () -> requestQuote("Provider-C")
        );

        try {
            List<Future<Quote>> futures =
                    executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

            for (int i = 0; i < futures.size(); i++) {
                Future<Quote> future = futures.get(i);

                if (future.isCancelled()) {
                    System.out.println("Provider " + i + ": timed out");
                    continue;
                }

                try {
                    Quote quote = future.get();
                    System.out.println(
                            quote.provider + " = " + quote.price);
                } catch (ExecutionException e) {
                    System.out.println(
                            "Provider " + i + " failed: " + e.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example, the Future list preserves the order A, B, C. Quotes may complete in a different order, yet results are displayed in input order. If the UI needs to show quotes as soon as each provider replies, switch to `ExecutorCompletionService`.

In real applications, `invokeAll`'s timeout does not replace HTTP client or database driver timeouts. Cancelling a Future only sends an interrupt request; I/O libraries must have their own timeouts and cancellation mechanisms to properly release sockets/connections.

## 10. Limitations to Consider When Using invokeAll

### 10.1. invokeAll Does Not Create an Atomic Transaction

Tasks in the batch execute independently. If the first task writes data successfully while the second task fails, `invokeAll` does not automatically roll back the first task's side effects.

If the batch needs transactional consistency, use storage-layer transactions, compensation mechanisms (*compensation*), or stateful workflow design. Do not treat a single `invokeAll` call as a transaction.

### 10.2. Does Not Automatically Limit Task Count or Batch Size

`invokeAll` takes a collection and submits tasks to the executor. It does not impose a business limit on the number of elements. A very large batch can create many Futures, queue entries, and memory pressure.

For large inputs, split into controlled-size batches, limit concurrency, and monitor waiting times. Also control upstream intake rates to prevent queues from growing continuously.

### 10.3. Be Careful When Calling invokeAll Inside the Same Executor

A task running in a small pool may submit a batch of child tasks into the same pool and call `invokeAll` to wait. If all workers are occupied by parent tasks, no worker remains to run child tasks; parent tasks wait on each other and the system can deadlock.

Single-worker pool example:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<List<Future<Integer>>> parent = executor.submit(() -> {
    List<Callable<Integer>> children = Arrays.asList(() -> 1, () -> 2);
    return executor.invokeAll(children);
});
```

The parent task occupies the sole worker and waits on `invokeAll`. The two child tasks sit in the queue with no worker to run them. Do not synchronously invoke a batch of child tasks on the same executor whose capacity is already exhausted.

You can separate executors by role, avoid nested waiting, or design asynchronous coordination. A work-stealing pool has mechanisms supporting some forms of fork/join, yet still does not make all blocking dependencies automatically safe.

### 10.4. Handle Exceptions at the Right Layer

`invokeAll` does not directly throw business exceptions from each `Callable`. The caller must call `Future.get()` to observe `ExecutionException` and decide:

- Stop aggregating if the error renders the result meaningless.
- Record the task error and continue with other results.
- Retry with limits if the error is recoverable and the operation is safe to retry.
- Distinguish task errors from timeout/cancellation.

Do not automatically retry tasks with non-idempotent side effects without an idempotency key or duplicate-execution prevention.

## 11. Relationship with Future and Shared Memory

When a task is submitted to an executor, its result is accessed through `Future`. `Future.get()` not only retrieves the return value, but also establishes the necessary memory relationship: actions inside the task happen-before the result is retrieved via `get()` under Java's concurrency contract.

This allows the caller to read data computed and returned by the task once the Future completes. However, if the task modifies a shared mutable object and returns a reference, the caller and other threads still must follow thread-safety rules when continuing to modify that object.

Prefer returning immutable results or a clear snapshot:

```java
Callable<List<String>> task = () -> List.of("A", "B", "C");
```

Immutable results help avoid another task modifying data after the caller receives the Future.

## 12. Self-Check Exercises

### Exercise 1: Order of the Future List

Three tasks A, B, C are passed to `invokeAll` in that order. C finishes first, B second, A last. Which task does `futures.get(0)` correspond to?

**Answer:** Task A. The Future list preserves the iteration order of the input collection, not sorted by completion order.

### Exercise 2: One Callable Fails

In a batch of five Callables, one task throws `IllegalArgumentException`. Does the untimed overload stop waiting immediately when that task fails?

**Answer:** No. `invokeAll` still waits for all tasks to finish. The failed task's Future stores the exception; when calling `get()`, the caller receives `ExecutionException` and can inspect the cause via `getCause()`.

### Exercise 3: Deadline Expires

A batch has four tasks; two complete before timeout and two are still running. After the timed overload returns, what must be checked before calling `get()`?

**Answer:** Check `isCancelled()`. Incomplete tasks were requested to be cancelled; calling `get()` on a cancelled Future throws `CancellationException`. Completed Futures can still contain results or exceptions.

### Exercise 4: Caller Interrupted

The thread calling `invokeAll(tasks)` is interrupted. Does the method return a Future list or throw an exception?

**Answer:** Throws `InterruptedException`; incomplete tasks are cancelled. The caller should propagate the exception or restore the interrupt flag when handling it.

### Exercise 5: Choosing the Right API

An application needs to display results as soon as each query finishes, without waiting for the first task in the list. Should `invokeAll` or `ExecutorCompletionService` be chosen?

**Answer:** `ExecutorCompletionService` is more suitable because the caller retrieves Futures in completion order via `take()` or `poll()`. `invokeAll` returns a group of Futures in input order after the whole group completes.

### Exercise 6: Only One Successful Result Needed

Three replicas are queried in parallel; only one replica returning a successful result is needed. Which API should be used?

**Answer:** `invokeAny`. It returns the value from one task that completed successfully and requests cancellation of the remaining tasks. If results from every replica are needed, use `invokeAll`.

### Exercise 7: Deadlock in a Small Pool

A task running on a single-thread executor calls `invokeAll` inside on that same executor. Why might it hang?

**Answer:** The parent task holds the sole worker and waits; child tasks sit in the queue with no worker to execute them. Avoid nested waiting on an exhausted pool or separate executors by role.

## 13. References

- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): contract for both `invokeAll` overloads, `invokeAny`, and executor management.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get`, `cancel`, `isDone`, and `isCancelled`.
- [Java SE 25 API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tasks with return values and exceptions.
- [Java SE 25 API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): collecting Futures in completion order.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): factories for creating executors.
- [Java Language Specification — `17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): memory relationships in concurrent programs.

**Key takeaway:** `invokeAll` is meant for waiting on a batch of Callables and collecting all Futures. The Future list follows input order; tasks may finish in a different order. Handle exceptions, cancellation, and interruption separately, set appropriate timeouts, bound batch sizes, and close the executor per its lifecycle.
