# Completing CompletableFuture Asynchronously with completeAsync and Choosing an Executor

## Objectives

After this lesson, you will be able to:

- Use the two `CompletableFuture.completeAsync` overloads added in Java 9.
- Distinguish completing an existing future from creating a new future with `supplyAsync`.
- Choose an executor suited for CPU-bound work, blocking I/O, and resource isolation requirements.
- Understand how a supplier returns a value, throws an exception, or races with another completion operation.
- Handle executor task rejection and manage the executor lifecycle.
- Avoid assuming chained stages automatically run on the same executor.

## 1. What Is completeAsync Used For?

Normally, a `CompletableFuture<T>` is completed in one of the following ways:

- `complete(value)`: sets the value directly.
- `completeExceptionally(error)`: completes with an error.
- `completeAsync(supplier)`: computes the value in a task submitted to an executor and uses the result to complete the future.

Java 9 adds two overloads:

~~~java
CompletableFuture<T> completeAsync(
        Supplier<? extends T> supplier);

CompletableFuture<T> completeAsync(
        Supplier<? extends T> supplier,
        Executor executor);
~~~

Example:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

result.completeAsync(() -> loadConfiguration(), executor);
~~~

The key point is that `completeAsync` operates on an existing future and returns that same future. The supplier is invoked inside a task executed by the executor. When the supplier returns a value, the future is completed with that value; if the supplier throws an exception, the future is completed exceptionally.

The method does not return a new future representing the supplier. It returns the original `CompletableFuture` object so the caller can continue chaining stages or wait for the result.

## 2. Distinguishing completeAsync and supplyAsync

The two methods have similar purposes but different starting points:

~~~java
CompletableFuture<String> existing = new CompletableFuture<>();

// Complete an already existing object.
existing.completeAsync(() -> loadConfiguration(), executor);

// Create a new CompletableFuture from a Supplier.
CompletableFuture<String> created =
        CompletableFuture.supplyAsync(
                () -> loadConfiguration(), executor);
~~~

| Method | Input future | Returned result |
|---|---|---|
| `existing.completeAsync(supplier, executor)` | An existing future | That same future |
| `CompletableFuture.supplyAsync(supplier, executor)` | No existing future needed | A new future |

Use `completeAsync` when an API or object has already created the future and another component is responsible for providing the result later. Use `supplyAsync` when you want to create a new future directly from a value-producing task.

If the task does not return a value, `runAsync` is usually a better fit:

~~~java
CompletableFuture<Void> saved =
        CompletableFuture.runAsync(
                () -> saveData(), executor);
~~~

## 3. Choosing an Executor

The overload without an executor parameter:

~~~java
future.completeAsync(() -> calculate());
~~~

uses the default async execution facility of `CompletableFuture`. Typically that is `ForkJoinPool.commonPool()`. If the common pool does not support a parallelism level of at least two, the implementation may create a new thread for each task. Do not rely on specific thread names or thread counts of the default facility.

The overload taking an executor:

~~~java
future.completeAsync(() -> loadData(), executor);
~~~

lets the application control where the task is executed. You can use a shared thread pool, a dedicated pool for I/O, or an executor with its own bounding policy.

### 3.1. CPU-bound work

For short, non-blocking CPU computations, the common pool is often an appropriate choice if the application's workload allows sharing resources:

~~~java
CompletableFuture<Long> total = new CompletableFuture<>();

total.completeAsync(() -> calculateChecksum(data));
~~~

Do not assume every task is suitable for the common pool. A large number of blocking tasks can occupy worker threads and slow down other work sharing the pool.

### 3.2. Blocking I/O work

Reading files, calling external systems, or waiting on the network can block for a long time. Consider a dedicated executor to isolate these tasks:

~~~java
ExecutorService ioExecutor =
        Executors.newFixedThreadPool(8);

CompletableFuture<String> response =
        new CompletableFuture<>();

response.completeAsync(
        () -> callRemoteService(),
        ioExecutor);
~~~

Pool size should be based on actual load, connection limits, memory, and wait times. A pool that is too large can exhaust threads or system resources; a pool that is too small can cause long queues.

### 3.3. The executor determines the execution policy

`Executor` specifies how a task is accepted and executed. This interface does not guarantee that a task always runs on a different thread. For example, a direct executor:

~~~java
Executor directExecutor = Runnable::run;

future.completeAsync(() -> "done", directExecutor);
~~~

executes the `Runnable` immediately within the `execute` call, so the supplier may run directly on the thread calling `completeAsync`. If you need a true asynchronous boundary, pass an executor with an appropriate scheduling mechanism, such as an `ExecutorService`.

## 4. What Happens When the Supplier Runs?

There are three common outcomes:

1. **The supplier returns a value:** the future is completed normally with that value.
2. **The supplier throws an exception:** the future is completed exceptionally; when calling `join()`, the caller typically receives a `CompletionException` whose cause is the supplier's exception.
3. **Another operation completes the future first:** an already set result is not overwritten by a later completion. `CompletableFuture` uses a first-completion-wins rule for normal completion operations.

Example of a failing supplier:

~~~java
CompletableFuture<String> failed = new CompletableFuture<>();

failed.completeAsync(() -> {
    throw new IllegalStateException("service unavailable");
}, executor);

try {
    failed.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    System.out.println(cause.getClass().getSimpleName());
}
~~~

Output:

~~~text
IllegalStateException
~~~

Do not use the supplier as a place to perform non-repeatable or non-ignorable side effects. If `complete`, `completeExceptionally`, or `cancel` races with the task, the supplier may have already started running while its result can no longer win against the earlier completion. Keep the supplier focused on producing the result; manage side effects with a mechanism that has its own consistency guarantees.

## 5. Handling Executor Task Rejection

An executor may reject a task, for example when a thread pool has already shut down or a bounded queue is full. When calling `execute` throws `RejectedExecutionException`, the `completeAsync` call may throw the exception on the spot and the task is not scheduled.

~~~java
Executor rejectingExecutor = command -> {
    throw new RejectedExecutionException("executor is closed");
};

CompletableFuture<String> pending = new CompletableFuture<>();

try {
    pending.completeAsync(() -> "value", rejectingExecutor);
} catch (RejectedExecutionException ex) {
    // No task has been accepted to complete the future.
    System.out.println("task rejected");
}
~~~

When the executor rejects synchronously as in the example above, the future remains incomplete. The caller needs to decide whether to retry, switch to another executor, or complete the future with an error:

~~~java
pending.completeExceptionally(
        new IllegalStateException("No executor available"));
~~~

Do not retry indefinitely when the executor has shut down or the system is overloaded. Have a retry limit, backoff, and error-handling policy suited to the application.

## 6. Complete Example with a Dedicated Executor

Create the file **CompleteAsyncDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class CompleteAsyncDemo {

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "complete-demo"));

        try {
            CompletableFuture<String> target = new CompletableFuture<>();
            AtomicReference<String> supplierThread = new AtomicReference<>();

            CompletableFuture<String> returned = target.completeAsync(() -> {
                supplierThread.set(Thread.currentThread().getName());
                return "ready";
            }, executor);

            String value = target.get(5, TimeUnit.SECONDS);

            System.out.println("same future = " + (returned == target));
            System.out.println("value = " + value);
            System.out.println("supplier thread = " + supplierThread.get());

            CompletableFuture<String> failed = new CompletableFuture<>();
            failed.completeAsync(() -> {
                throw new IllegalStateException("boom");
            }, executor);

            try {
                failed.join();
                throw new AssertionError("Expected exceptional completion");
            } catch (CompletionException ex) {
                System.out.println("supplier failure = "
                        + ex.getCause().getClass().getSimpleName());
            }

            Executor rejectingExecutor = task -> {
                throw new RejectedExecutionException("closed");
            };

            CompletableFuture<String> rejected = new CompletableFuture<>();
            boolean rejectedSynchronously = false;

            try {
                rejected.completeAsync(
                        () -> "never scheduled", rejectingExecutor);
            } catch (RejectedExecutionException expected) {
                rejectedSynchronously = true;
            }

            System.out.println("executor rejection thrown = "
                    + rejectedSynchronously);
            System.out.println("rejected future still pending = "
                    + !rejected.isDone());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out CompleteAsyncDemo.java
java -cp out CompleteAsyncDemo
~~~

Exact output:

~~~text
same future = true
value = ready
supplier thread = complete-demo
supplier failure = IllegalStateException
executor rejection thrown = true
rejected future still pending = true
~~~

The example shows:

- The method returns the exact future object that was created.
- The supplier runs on a thread managed by the dedicated executor.
- An exception from the supplier is stored in the future and appears as the cause of `CompletionException`.
- An executor rejecting a task can cause the `completeAsync` call to throw `RejectedExecutionException` synchronously; the future is not completed by that task.
- The executor is shut down after the tasks have completed.

## 7. Chaining Stages and Choosing an Executor for Each Step

The executor used to run the supplier of `completeAsync` does not automatically become the default executor for all chained stages.

Example:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

result.completeAsync(() -> loadUser(), ioExecutor)
      .thenApply(user -> formatUser(user))
      .thenApplyAsync(user -> enrichUser(user), cpuExecutor);
~~~

Distinguish among:

- `thenApply` is a stage without the `Async` suffix; the action may run on the thread that completed the previous stage or on the thread registering the stage if the future is already completed.
- `thenApplyAsync` schedules the action asynchronously using the default async facility if no executor is passed.
- `thenApplyAsync(action, executor)` uses the specified executor for that stage.

If the next step also needs to run on a specific pool, pass the executor at that stage itself. Do not infer that the entire pipeline will run on `ioExecutor` simply because the first supplier was submitted to it.

## 8. Managing the Executor Lifecycle

An executor can be a shared application resource. Clearly define who owns it and who has the authority to shut it down:

- If a method creates its own `ExecutorService`, that method or its owning component must shut it down when it is no longer needed.
- If the executor is injected from outside or shared across the application, do not shut it down after a single task.
- `shutdown()` stops accepting new tasks while giving already accepted tasks a chance to finish.
- `shutdownNow()` requests stopping running tasks and returns waiting tasks; whether tasks actually stop depends on how they respond to interrupts.
- Always handle the case where a task is rejected after the executor has shut down.

Do not create a new thread pool per request without an explicit lifecycle and bounding policy. Creating too many pools increases thread overhead, complicates monitoring, and can overload the application.

## 9. Common Mistakes

### Using completeAsync when you need to create a new future

`completeAsync` completes an existing future. Use `supplyAsync` if you need to create a new future from a supplier.

### Thinking completeAsync always runs on another thread

A direct executor can execute the task immediately on the calling thread. Choose an executor with scheduling if thread separation is required.

### Putting large blocking work on the common pool

Common pool workers can become occupied by blocking I/O. Consider a dedicated pool and concurrency limits.

### Thinking a failing supplier throws directly at the join call site

The supplier's exception is stored in the future. `join()` throws `CompletionException`; inspect `getCause()` to find the original error.

### Ignoring RejectedExecutionException

An executor can reject a task immediately when `completeAsync` is called. Handle rejection at the task submission boundary and decide how to complete or retry the future.

### Assuming an incomplete future guarantees the supplier will win

Another operation may complete or cancel the future before the supplier finishes running. Design the pipeline around the first-completion-wins rule and avoid side effects that are unsafe under races.

### Thinking chained stages use the same executor

One stage's executor does not automatically apply to subsequent stages. Specify an executor on each `Async` stage where control is needed.

### Shutting down a shared executor

Only the component that owns an executor should manage its shutdown. Do not call `shutdown()` on a pool shared by other components.

## 10. Checklist

- [ ] Determined whether the future to complete already exists or needs to be created.
- [ ] Chose `completeAsync` or `supplyAsync` for the right purpose.
- [ ] Understood that the overload without an executor uses the default async facility.
- [ ] Selected an executor suitable for CPU-bound or blocking I/O work.
- [ ] Verified how the supplier returns values and handles exceptions.
- [ ] Accounted for races between the supplier, complete, completeExceptionally, and cancel.
- [ ] Handled `RejectedExecutionException` when the executor rejects a task.
- [ ] Specified an executor on each `Async` stage that requires control.
- [ ] Identified who owns and shuts down the ExecutorService.
- [ ] Compiled and run the example with JDK 17.
