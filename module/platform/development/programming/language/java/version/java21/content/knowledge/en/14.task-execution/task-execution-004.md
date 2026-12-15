# Submitting Runnable, Callable, and Retrieving Results via Future

In Java 21, `ExecutorService` accepts tasks via `submit()` and returns a `Future` object to track execution. `Runnable` fits tasks that do not need to return a result; `Callable<V>` fits tasks that must return a value of type `V` or may throw checked exceptions.

`Future` lets the calling thread wait for the result, check status, set a wait timeout, and request task cancellation. Understanding the differences between `Runnable`, `Callable`, and the overloads of `submit()` helps avoid unnecessary blocking and handle errors properly.

## 1. ExecutorService and submit()

`ExecutorService` decouples describing a task from how the task is executed. The caller submits a `Runnable` or `Callable` to the executor; the executor decides when and on which thread the task runs. The `submit()` method returns a `Future` representing the result or completion state of that task.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void runTask() throws Exception {
    try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
        Future<?> future = executor.submit(() -> saveOrder());

        // Wait for the task to finish.
        future.get();
    }
}

static void saveOrder() {
    System.out.println("Order saved");
}
```

`submit()` returns once the task has been accepted for execution; the task may start before or after the caller receives the `Future`. `future.get()` blocks until the task completes. In the example, `try-with-resources` closes the executor on exiting the block and waits for submitted tasks to finish.

Unlike `execute(Runnable)`, `submit()` returns a `Future`. Use `execute()` when you only need to hand off a task and do not need a handle to wait or inspect status; use `submit()` when you need to track results, cancellation status, or errors via `Future`.

## 2. Submitting Runnable: Tasks Without a Return Value

`Runnable` declares a `run()` method with no return value and no checked exceptions in its signature. Use `submit(Runnable)` when the caller only needs to know whether the task completed or needs to observe failures via `Future`.

```java
Runnable saveTask = () -> saveOrder();
Future<?> saveFuture = executor.submit(saveTask);

// get() returns null if the Runnable finishes normally.
saveFuture.get();
```

In practice, you can simply call `saveFuture.get();` and ignore the return value. The type `Future<?>` reflects that a `Runnable` task provides no meaningful result; if the task completes normally, `get()` returns `null`.

The `submit(Runnable task, T result)` overload lets you associate a fixed result value with the task. `Future.get()` returns that value once the `Runnable` finishes normally:

```java
Future<String> auditFuture = executor.submit(
        () -> writeAuditLog(),
        "AUDIT_WRITTEN");

String status = auditFuture.get(); // "AUDIT_WRITTEN"
```

The value `"AUDIT_WRITTEN"` is not computed by the `Runnable`; it is a value supplied in advance by the caller. If you need a result computed at runtime, use `Callable<T>`.

## 3. Submitting Callable: Tasks With a Return Value

`Callable<V>` declares a `call()` method that returns a value of type `V` and can throw checked exceptions. This is the right choice when you need data computed or read by the task.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Future;

Callable<Integer> calculateTask = () -> calculateTotal();
Future<Integer> totalFuture = executor.submit(calculateTask);

Integer total = totalFuture.get();
System.out.println("Total = " + total);
```

You can pass a value-returning lambda directly to `submit()` when the type context clearly resolves the `Callable<T>` overload. Declaring a `Callable<T>` variable beforehand can also make code easier to read when multiple overloads or complex lambdas are involved.

`Callable` can throw checked exceptions without wrapping them in a `try/catch` inside the lambda:

```java
Callable<String> loadTask = () -> loadFromDatabase();
Future<String> dataFuture = executor.submit(loadTask);

String data = dataFuture.get();
```

If `loadFromDatabase()` throws an exception, `get()` reports the task failure via `ExecutionException`; the original exception can be retrieved with `getCause()`.

## 4. Three submit() Overloads to Distinguish

| Call | Return type | Result from `Future.get()` on success |
|---|---|---|
| `submit(Runnable task)` | `Future<?>` | `null` |
| `submit(Runnable task, T result)` | `Future<T>` | The `result` value passed by the caller |
| `submit(Callable<T> task)` | `Future<T>` | The value returned by `call()` |

Choose the overload according to the data you need back. Do not use `submit(Runnable, result)` to simulate a value-producing computation when the task itself can return the result using `Callable`.

## 5. Future.get() Waits for the Result

`get()` is a blocking operation: the caller pauses at the call until the task finishes. If the task is already done, the result is returned immediately; if not, the caller waits.

```java
import java.util.concurrent.Callable;

Callable<Integer> task = () -> calculateTotal();
Future<Integer> future = executor.submit(task);

// Other work can run before the result is needed.
prepareResponseMetadata();

int total = future.get(); // Only wait at the point total is needed.
```

Do not call `get()` right after every `submit()` if your goal is to run multiple tasks in parallel—otherwise the caller ends up waiting for each task before submitting the next. Submit independent tasks first, then collect their results when needed.

`Future` does not provide completion callbacks. If you need continuation-style result processing without blocking the caller, consider `CompletableFuture` or an appropriate asynchronous API.

## 6. Bounded Waiting with get(timeout, unit)

The `get(long timeout, TimeUnit unit)` overload waits at most for the specified duration. If the timeout expires before the task completes, the method throws `TimeoutException`.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Callable<String> task = () -> loadFromService();
Future<String> future = executor.submit(task);

try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException e) {
    System.out.println("Task has not completed within 2 seconds");
    // The task may still continue running.
}
```

`TimeoutException` only indicates that the caller's wait time expired. It does not automatically cancel the task. If the business flow decides the result is no longer needed, the caller can invoke `future.cancel(true)` or apply a separate timeout policy.

## 7. Cancelling Tasks with cancel()

`cancel(boolean mayInterruptIfRunning)` requests cancellation of a task:

- `cancel(false)` does not request interrupting a running task. The `Future` can transition to the cancelled state while the task code continues executing; if the task has not started yet, the executor will not run it.
- `cancel(true)` allows the executor to send an interrupt to the thread running the task if that thread has been identified.
- A return value of `true` indicates the cancellation request was accepted; `false` indicates the task could not be cancelled in its current state, for example because it already completed or was already cancelled.
- Cancellation via interruption is cooperative. The task must use interruptible blocking operations or check the interrupt status itself.

```java
import java.util.concurrent.Callable;

Callable<String> task = () -> callRemoteService();
Future<String> future = executor.submit(task);

if (!future.isDone()) {
    boolean cancellationAccepted = future.cancel(true);
    System.out.println("Cancellation accepted: " + cancellationAccepted);
}

if (future.isCancelled()) {
    System.out.println("Task was cancelled");
}
```

After being cancelled, `get()` throws `CancellationException`. Do not treat `cancel(true)` as a guarantee that the task stopped immediately; task code may need time to receive the interrupt and clean up resources.

## 8. isDone() and isCancelled()

`Future` provides two status inspection methods:

- `isDone()` returns `true` when the task has completed normally, terminated with an exception, or was cancelled.
- `isCancelled()` returns `true` if the task was cancelled before completing normally.

`isDone()` does not mean the task succeeded. To learn the result or failure, call `get()` and handle the corresponding exceptions.

## 9. Handling InterruptedException and ExecutionException

`Future.get()` can throw three important exceptions:

| Exception | Cause | Handling |
|---|---|---|
| `InterruptedException` | The thread calling `get()` was interrupted while waiting | Perform necessary cleanup; if not propagating the exception to the caller, restore interrupt status with `Thread.currentThread().interrupt()` |
| `ExecutionException` | The task ended with an exception | Inspect `getCause()` to obtain the underlying error |
| `CancellationException` | The `Future` was cancelled | Handle according to the business path when the task no longer produces a result |

Example propagating the error to the caller:

```java
static int readTotal(Future<Integer> future) {
    try {
        return future.get();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Waiting for task was interrupted", e);
    } catch (java.util.concurrent.ExecutionException e) {
        throw new IllegalStateException("Task execution failed", e.getCause());
    }
}
```

`InterruptedException` pertains to the waiting thread, whereas `ExecutionException` pertains to a failure inside the task. These two cases must be distinguished so caller interruption is not mistaken for background task failure.

## 10. Managing the ExecutorService Lifecycle

An `ExecutorService` must be closed to stop accepting new tasks and release execution resources. In Java 21, `ExecutorService` implements `AutoCloseable`, so `try-with-resources` can be used:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Callable;

static void executeAndCollect() throws Exception {
    try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
        Future<?> save = executor.submit(() -> saveOrder());
        Callable<Integer> totalTask = () -> calculateTotal();
        Future<Integer> total = executor.submit(totalTask);
        Future<String> audit = executor.submit(() -> writeAuditLog(), "DONE");

        save.get();
        int amount = total.get();
        String auditStatus = audit.get();

        System.out.println(amount + " / " + auditStatus);
    }
}
```

When `close()` is called, the executor stops accepting new tasks and waits for submitted tasks to finish via orderly shutdown. If explicit management is required, `shutdown()` also stops accepting new tasks while allowing submitted tasks to complete; `shutdownNow()` attempts to stop running tasks via interruption and returns unstarted tasks, though it does not guarantee every task stops immediately.

## 11. Memory Consistency When Using Future

The Java Memory Model defines happens-before relationships for executors and futures:

- Actions in the thread submitting a task prior to submission *happen-before* any actions taken by that task.
- Actions taken by the task *happen-before* actions following a successful retrieval of its result in another thread via `Future.get()`.

Therefore, `get()` both waits for the result and establishes a synchronization point so the caller observes changes made by the task before completion. You do not need to add manual synchronization solely to pass the return value through `Future`; however, accessing shared mutable data while the task is still running still requires proper synchronization design.

## 12. Using submit() with a Virtual-Thread Executor

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()`. This executor runs each task on a virtual thread. Submitting tasks and retrieving results via `Future` remains the same as with any `ExecutorService`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Callable;

static String loadWithVirtualThread() throws Exception {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Callable<String> task = () -> loadFromService();
        Future<String> future = executor.submit(task);
        return future.get();
    }
}
```

Do not create a pool to reuse virtual threads. If you need to limit concurrent connections or requests, bound those resources with a connection pool, semaphore, or backpressure instead of bounding the number of virtual threads.

## 13. Choosing Runnable, Callable, and Future

| Requirement | Approach |
|---|---|
| Run a task without a result, but need to wait for completion or detect errors | `submit(Runnable)` and `Future<?>` |
| Run a task without a computed result, but want `get()` to return a fixed status value | `submit(Runnable, result)` |
| Compute or load a value to return to the caller | `submit(Callable<T>)` and `Future<T>` |
| Wait up to a bounded duration | `Future.get(timeout, unit)` |
| Request task cancellation | `Future.cancel(...)` and handle interruption inside the task |
| Handle many potentially blocking tasks using virtual threads | `newVirtualThreadPerTaskExecutor()` with `submit()` |

## 14. Compiling with Java 21

The `ExecutorService`, `Runnable`, `Callable`, and `Future` APIs are core Java APIs. In Java 21, `ExecutorService` can be used directly in `try-with-resources`; no preview flag is needed.

```bash
javac --release 21 -d out src/FutureSubmitDemo.java
java -cp out FutureSubmitDemo
```

Set the compiler release or toolchain to Java 21 to verify the source against the target API. Do not add `--enable-preview` for the examples in this lesson.

## 15. References

- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 API — Callable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Callable.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Runnable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runnable.html)
