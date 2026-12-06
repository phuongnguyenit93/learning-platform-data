# Distinguishing Runnable from Callable

When handing off a piece of work to an `Executor` or `ExecutorService`, Java needs an object describing **the unit of work to be executed**. Two common abstractions are `Runnable` and `Callable<V>`. Both represent work that can run on another thread, but they differ in **return value** and **how checked exceptions are declared**.

- `Runnable` describes work that **does not return a result** through the task contract; its execution method is `run()` and it does not declare checked exceptions.
- `Callable<V>` describes work that **returns a value of type `V`**; its execution method is `call()` and it can declare `throws Exception`.

When using `ExecutorService`, you can submit either a `Runnable` or a `Callable` via `submit(...)` and receive a `Future` to track the result. This API is part of the `Executor/Future` foundation from Java 5 and is still used in modern Java, even when codebases use lambdas or newer asynchronous abstractions.

## 1. `Runnable`: Work Without a Task Return Value

`Runnable` is an interface with one method:

```java
public interface Runnable {
    void run();
}
```

The task performs an action, such as logging, sending a message, updating a cache, or saving data. The `run()` method does not return a value and does not declare checked exceptions.

Example:

```java
Runnable sendNotification = () -> {
    System.out.println("Đang gửi thông báo");
};

sendNotification.run();
```

Calling `run()` directly only runs the method on the current thread; it **does not create a new thread on its own**. To have the task executed by an executor:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.execute(sendNotification);
executor.shutdown();
```

`execute(Runnable)` hands the task to the executor and does not return a handle to retrieve a result or wait specifically on that task. The lifecycle of the executor must be managed; `shutdown()` stops accepting new tasks and gives accepted tasks a chance to complete.

## 2. `Callable<V>`: Work That Returns a Result

`Callable<V>` is a generic interface with the method:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

`V` is the result type of the work. For example, a summation task may return `Long`, a query task may return a result object, or a validation task may return `Boolean`.

```java
Callable<Integer> calculate = () -> {
    int left = 20;
    int right = 22;
    return left + right;
};

Integer result = calculate.call(); // 42
```

Calling `call()` directly only executes synchronously on the current thread. In asynchronous applications, a `Callable` is typically submitted via `ExecutorService.submit(...)` and the result is retrieved through `Future<V>`.

`Callable.call()` is allowed to declare checked exceptions. Example:

```java
Callable<String> loadConfig = () -> {
    return Files.readString(Path.of("application.properties"));
};
```

`Files.readString(...)` can throw `IOException`; the lambda fits `Callable<String>` because `call()` declares `throws Exception`. If you write the same body for a `Runnable`, you must handle the checked exception inside `run()` or convert it to an unchecked exception according to the application's contract.

## 3. Direct Comparison

| Criterion | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Method | `void run()` | `V call() throws Exception` |
| Return value | None | Yes, of type `V` |
| Checked exception | Cannot be declared in the `run()` signature | Can declare `Exception` or a subtype |
| Can be run directly with `Thread`? | Yes, via `new Thread(runnable)` | Not directly; requires an adapter or executor |
| Submit with `ExecutorService.submit` | Yes | Yes |
| `Future` obtained | `Future<?>` or `Future<T>` if using the predefined-result overload | `Future<V>` |
| Best suited when | The task only produces side effects or completion is enough | The task needs to return data to the caller |

Example of the same computation:

```java
Runnable printTotal = () -> {
    int total = 10 + 20;
    System.out.println(total);
};

Callable<Integer> returnTotal = () -> 10 + 20;
```

`Runnable` handles or publishes the result in some other way—in this example, printing to the console. `Callable<Integer>` returns a typed result so the executor can pass it to the caller via `Future<Integer>`.

**Do not choose `Callable` just because it is "newer".** If the work does not need to return a result, `Runnable` expresses a simpler contract. If the caller needs to receive a result or obtain checked exceptions from the task, `Callable` is usually more appropriate.

## 4. Submitting `Runnable` and `Callable` with `ExecutorService.submit`

`ExecutorService` has important `submit` overloads:

```java
<T> Future<T> submit(Callable<T> task);
Future<?> submit(Runnable task);
<T> Future<T> submit(Runnable task, T result);
```

Differences:

1. `submit(Callable<T>)` returns a `Future<T>` holding the result returned by `call()`.
2. `submit(Runnable)` returns a `Future<?>`; when the task completes normally, `Future.get()` returns `null`.
3. `submit(Runnable, result)` returns a `Future<T>`; when the task completes normally, `get()` returns the exact `result` value passed in, not a value returned by `run()`.

Example:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

Future<?> noResult = executor.submit(
    () -> System.out.println("Gửi email")
);

Future<String> knownResult = executor.submit(
    () -> System.out.println("Lưu bản ghi"),
    "record-123"
);

Future<Integer> calculated = executor.submit(
    () -> 6 * 7
);
```

In the example above:

- `noResult.get()` returns `null` if the task completes normally.
- `knownResult.get()` returns `"record-123"` if `run()` completes normally.
- `calculated.get()` returns `42`.

`submit(Runnable, result)` is useful when you want to associate a predefined result with a `Runnable` task. It does not turn `Runnable` into a function that returns a computed result.

## 5. `Future<V>` as the Bridge for Receiving Results

`submit(...)` does not immediately return the final result of the task. It returns a `Future`, representing the result that will become available in the future.

Commonly used methods:

| Method | Meaning |
| --- | --- |
| `get()` | Waits until the task completes, then receives the result |
| `get(timeout, unit)` | Waits at most the specified deadline; throws `TimeoutException` if expired |
| `isDone()` | Checks whether the computation has completed; completion includes success, error, or cancellation |
| `isCancelled()` | Checks whether the task was cancelled |
| `cancel(mayInterruptIfRunning)` | Requests task cancellation; the parameter decides whether to request an interrupt if the task is running |

Example of retrieving a result:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(() -> 40 + 2);

    Integer result = future.get();
    System.out.println(result); // 42
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("Task thất bại: " + cause);
} finally {
    executor.shutdown();
}
```

`get()` is a blocking operation: the calling thread may have to wait. If the task throws an exception, `get()` throws `ExecutionException`, and the root cause can usually be obtained via `getCause()`. If the waiting thread is interrupted, `get()` throws `InterruptedException`; when the exception cannot be propagated further, you typically need to restore the interrupt status with `Thread.currentThread().interrupt()`.

## 6. Checked Exceptions: A Key Difference Between `run()` and `call()`

Because `Runnable.run()` does not declare checked exceptions, the following does not compile:

```java
Runnable readFile = () -> {
    String text = Files.readString(Path.of("data.txt"));
    System.out.println(text);
};
```

`Files.readString` declares `IOException`, but the `run()` signature does not allow throwing that checked exception outward. You can handle it directly inside the task:

```java
Runnable readFile = () -> {
    try {
        String text = Files.readString(Path.of("data.txt"));
        System.out.println(text);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
};
```

Or use `Callable` to forward the error to the `Future` receiver:

```java
Callable<String> readFile = () ->
    Files.readString(Path.of("data.txt"));

Future<String> future = executor.submit(readFile);
```

When calling `future.get()`, the `IOException` that occurred in `call()` is wrapped in `ExecutionException`. This approach fits when the caller needs to decide how to handle errors alongside the task result.

You should not catch every exception only to log it and return a default value if doing so hides business failures. Clarify what task failure means to the caller.

## 7. Differences Between `execute()` and `submit()`

`Executor` defines `execute(Runnable)`. `ExecutorService` extends the API and provides `submit(...)`.

| Criterion | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Return value | `void` | `Future` |
| Receiving task result | Not through this API | Possible via `Future.get()` |
| Tracking individual task status | No returned handle | Has `isDone`, `isCancelled` |
| Retrieving exception from task | No `Future` to query | Exception is stored in the task result and usually observed via `get()` |
| Use when | You only need to hand off an action with no individual tracking | Waiting, results, cancellation, or error observation is needed |

One practical difference: with tasks submitted via `submit`, exceptions are usually held inside the `Future`; if nobody calls `get()`, the error may go unobserved on the calling thread. With `execute`, uncaught exceptions not handled by the task may reach the worker thread's uncaught exception handling mechanism. Therefore, choose the API based on your need to track results and errors, not merely syntax brevity.

## 8. Cancelling Tasks and Handling Interrupts

`Future.cancel(true)` requests cancelling the task and may interrupt the thread executing the task. This is a **cancellation request**, not a guarantee that the task stops instantaneously. The task must cooperate with interruption or use blocking operations that support interruption.

Example of a task with a loop checking interrupt status:

```java
Callable<Void> work = () -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
    return null;
};
```

If the task is calling a blocking method that can throw `InterruptedException`, handle it properly:

```java
Runnable worker = () -> {
    try {
        while (true) {
            Thread.sleep(500);
            doOneUnitOfWork();
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Dừng công việc và thực hiện cleanup cần thiết.
    }
};
```

Cancellation example:

```java
Future<?> future = executor.submit(worker);

// Khi ứng dụng quyết định không cần task nữa:
future.cancel(true);
```

Do not use `Thread.stop()` to cancel tasks. This API is deprecated because it can stop a thread at an arbitrary point, leaving shared state inconsistent. Design tasks with cooperative stopping points, timeouts, and clear cleanup.

## 9. Managing the `ExecutorService` Lifecycle

An executor is a resource that must be managed. Once no more new tasks will be accepted, call `shutdown()` to let submitted tasks continue to completion. If you need to bound the wait time and force a stop request, you can combine `awaitTermination()` with `shutdownNow()`.

Management pattern:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    Future<Integer> future = executor.submit(() -> calculate());
    System.out.println(future.get());
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    System.err.println("Task thất bại: " + e.getCause());
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` attempts to stop running tasks via interruption and returns tasks that have not started according to the API contract; it does not guarantee that all running tasks will stop immediately. An executor does not terminate automatically just because a `Future`'s result has been retrieved.

In modern Java, you can choose the executor type based on your load model: fixed pool for a bounded worker count, a dedicated executor for I/O tasks, or a virtual-thread executor on JDKs that support virtual threads. Regardless of which executor you choose, the contracts of `Runnable`, `Callable`, `Future`, and error/interrupt handling rules still need to be clearly understood.

## 10. Visibility Guarantees When Retrieving Results via `Future`

`Future` is not just a container for a result. The memory consistency contract of `java.util.concurrent` specifies that **actions taken by the asynchronous computation happen-before actions following the corresponding `Future.get()` in another thread**.

That means if a task computes and writes results into state published per contract, the calling thread after `get()` completes can rely on the happens-before relationship to observe those prior actions.

Example:

```java
class ResultHolder {
    int value;
}

ResultHolder holder = new ResultHolder();

Future<Integer> future = executor.submit(() -> {
    holder.value = 42;
    return holder.value;
});

Integer result = future.get();
System.out.println(result);       // 42
System.out.println(holder.value); // 42
```

The example illustrates the publication relationship through `Future.get()`. In real design, returning an immutable result is still preferable to relying on side effects on a shared object. If the object continues to be modified concurrently by another thread after the task finishes, separate synchronization is needed for those subsequent modifications.

## 11. When to Use `Runnable`, `Callable`, or Another Abstraction?

| Need | Typically Suitable Choice | Reason |
| --- | --- | --- |
| Submit an action that needs no result | `Runnable` + `execute` or `submit` | Simple contract |
| Compute and return a result | `Callable<T>` + `submit` | Has result type and `Future<T>` |
| Task needs to throw checked exceptions for caller handling | `Callable<T>` | `call()` declares `throws Exception` |
| Only need completion and want to track/cancel | `Runnable` + `submit` | Has `Future<?>` even without a business result |
| Multiple tasks, wanting results in completion order | `ExecutorCompletionService<T>` | Decouples completion order from submission order |
| Chaining multiple asynchronous steps, callbacks, or pipelines | `CompletableFuture<T>` | Provides composition, transformation, and error-handling APIs |

`CompletableFuture` is an additional abstraction in modern Java; it does not make `Runnable`, `Callable`, or `Future` obsolete. Use the abstraction that fits the shape of the workflow. If you only need to submit one task and obtain one result, `Callable` with `Future` is usually clear enough.

## 12. Common Pitfalls

| Mistake | Cause | Fix |
| --- | --- | --- |
| Calling `run()` and expecting the task to run in the background | Direct method call on the current thread | Hand the task to an `Executor` or create a `Thread` when thread management is actually needed |
| Using `Runnable` when a result needs to be retrieved | `run()` returns `void` | Use `Callable<T>` or design an explicit result-passing channel |
| Writing checked exceptions directly inside `Runnable` | `run()` does not declare checked exceptions | Handle errors inside the task or use `Callable` |
| Forgetting to call `Future.get()` | Exceptions from tasks submitted via `submit` may go unobserved | Collect results and errors per contract |
| Calling `get()` right after each `submit` in a loop | Accidentally serializes waiting, reducing parallelism | Submit tasks first, collect results afterward or use a completion service |
| Thinking `cancel(true)` always stops a task immediately | Interruption is a cooperative mechanism | Tasks must check for interrupts and clean up |
| Calling `shutdownNow()` and assuming all tasks have stopped | The API only requests stopping/interruption, not immediate forced termination | Design tasks to stop cooperatively and check termination |
| Not restoring interrupt status after catching `InterruptedException` | Loses the current thread's cancellation signal | Propagate the exception or call `Thread.currentThread().interrupt()` |
| Using `submit(Runnable, result)` as if `Runnable` returned a result | The received value is the `result` argument passed in | Use `Callable<T>` if a computed result is needed |
| Sharing mutable state without synchronization | `Future` does not automatically protect all accesses after task completion | Return immutable results or use appropriate synchronization |

## 13. Practice Exercises

### Exercise 1: Choosing the Right Abstraction

An email-sending task only needs to signal success/failure via exceptions and does not need to return data. Another task reads a file and needs to return its content to the caller. Which interface should you choose?

**Suggested answer:** The email-sending task can use `Runnable` if errors are handled inside the task, or `submit(Runnable)` if the caller needs to track completion/cancellation. The file-reading task fits `Callable<String>` to return the content and allow checked exceptions to pass through `Future`.

### Exercise 2: Predicting `Future` Values

```java
Future<?> first = executor.submit(() -> System.out.println("A"));
Future<String> second = executor.submit(
    () -> System.out.println("B"),
    "done"
);
Future<Integer> third = executor.submit(() -> 10 + 5);
```

If all three tasks complete normally, what does `get()` return?

**Answer:** `first.get()` returns `null`; `second.get()` returns `"done"`; `third.get()` returns `15`.

### Exercise 3: Why Can `get()` Throw `ExecutionException`?

```java
Future<Integer> future = executor.submit(() -> {
    throw new IllegalStateException("invalid state");
});
```

**Answer:** The exception occurring in the task is stored in the computation. When calling `future.get()`, the caller receives `ExecutionException`; call `getCause()` to see the original `IllegalStateException`.

### Exercise 4: Fixing the Waiting Pattern to Leverage the Executor

```java
for (Callable<Integer> task : tasks) {
    Future<Integer> future = executor.submit(task);
    results.add(future.get());
}
```

**Hint:** This way of writing waits for each task immediately after submitting it, so later tasks are not submitted while waiting on the previous one. Store the `Future` objects in a list in the first loop and retrieve results afterward; or use `ExecutorCompletionService` if you want to process them in completion order.

## 14. Rules for Applying in Modern Java

1. Use `Runnable` when a task only needs to perform an action; use `Callable<V>` when a typed result needs to be returned or checked exceptions need to be forwarded to the receiver.
2. Remember that calling `run()` or `call()` directly does not create a new thread; the executor decides how tasks are scheduled and executed.
3. Use `ExecutorService.submit(...)` when a `Future` is needed to retrieve results, check status, or request cancellation.
4. Distinguish the three `submit` overloads: `Runnable` returns `Future<?>` with result `null`, `Runnable + result` returns a predefined value, and `Callable<T>` returns the value computed by `call()`.
5. Handle `ExecutionException`, `InterruptedException`, `TimeoutException`, and `CancellationException` according to the business contract; preserve the interrupt signal when appropriate.
6. Design tasks that cooperate with interruption; do not use deprecated forced thread-stopping APIs.
7. Manage the executor lifecycle with `shutdown`, bounded waiting when needed, and use `shutdownNow` only as a stop request.
8. Prefer returning immutable results; `Future.get()` provides a happens-before guarantee for the corresponding computation, but does not protect subsequent ongoing mutable modifications.

`Runnable` and `Callable` are the two contracts describing work, while `ExecutorService` decides where execution happens and `Future` provides a way to observe results. Understanding this boundary makes asynchronous Java code clear, keeps errors under control, and remains well suited to modern Java applications.
