# Combining Virtual Threads with `CompletableFuture` via an Explicit Executor

## 1. Why Must an Explicit Executor Be Passed?

`CompletableFuture` represents a result that may complete in the future and lets you chain processing steps into an asynchronous pipeline. Virtual threads in Java 21 are a strong fit for running tasks involving blocking I/O, such as service calls, database queries, or file reads.

These two APIs solve two distinct parts:

- `CompletableFuture` describes dependencies, combines results, and propagates errors across steps.
- `Executor` decides where asynchronous tasks are executed. An executor that creates virtual threads will run tasks submitted to it on virtual threads.

Not every `CompletableFuture` runs on virtual threads automatically. Asynchronous overloads that do not accept an executor, such as `supplyAsync(supplier)` or `thenApplyAsync(function)`, use `CompletableFuture`'s default asynchronous execution facility (typically `ForkJoinPool.commonPool()`). Methods without the `Async` suffix, such as `thenApply`, may run on whichever thread completed the previous stage or the thread calling the completion operation.

To control the executor explicitly, pass it into the overloads accepting an `Executor` parameter:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    CompletableFuture<String> result = CompletableFuture
            .supplyAsync(() -> loadFromDatabase(), executor)
            .thenApplyAsync(this::formatResult, executor);

    System.out.println(result.join());
}
```

In this example, both the data-loading task and the formatting step are dispatched to the executor that creates virtual threads. Passing the executor at each stage is intentional; one stage's executor does not automatically become the default executor for the entire pipeline.

## 2. Creating an Executor Using Virtual Threads

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()` to create an `ExecutorService` that launches a new virtual thread for each submitted task.

```java
ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
```

This executor follows a *thread-per-task* model, not a thread pool retaining a fixed number of virtual threads for reuse. When a task is sent to the executor, a new virtual thread is created to run that task.

The executor implements `ExecutorService`, so it can be passed directly to `CompletableFuture` methods accepting an `Executor`:

```java
CompletableFuture<User> userFuture =
        CompletableFuture.supplyAsync(() -> userRepository.findById("u-42"), executor);
```

Calling `supplyAsync` schedules the `Supplier` on the executor and returns a `CompletableFuture`. The caller can continue building the pipeline without manually creating and managing individual `Thread` objects.

### 2.1. Managing the Executor Lifecycle

In Java 21, `ExecutorService` can be used with `try-with-resources`. When the `try` block ends, `close()` closes the executor and waits for submitted tasks to complete.

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    CompletableFuture<String> future = CompletableFuture.supplyAsync(
            () -> callRemoteService(), executor);

    String response = future.join();
    System.out.println(response);
}
```

Complete or wait for the pipeline before closing the executor. In server applications, an executor may be created at the application/service level and closed when the component stops; it is not necessary to create a new executor per request. When sharing an executor, clearly establish which component owns it and is responsible for closing it.

## 3. Putting Blocking I/O into `supplyAsync`

`CompletableFuture.supplyAsync` fits tasks that return a result. When passing a virtual-thread executor, the `Supplier` runs on a virtual thread and can invoke blocking APIs in a familiar sequential style.

```java
CompletableFuture<Customer> customerFuture = CompletableFuture.supplyAsync(
        () -> customerRepository.loadCustomer(customerId), virtualExecutor);
```

This pattern is useful when the database library or HTTP client in use provides a blocking API. For blocking operations where the JVM can unmount the virtual thread, the platform thread can be freed to run other virtual threads while waiting. If a virtual thread gets pinned, its carrier thread remains held; therefore, do not assume every blocking call releases the carrier in all scenarios.

There is no need to turn an already asynchronous API into a blocking task just to run it on a virtual thread. If an HTTP client already returns a `CompletableFuture` or `CompletionStage`, you can compose that stage directly. The executor passed to a continuation determines where the continuation runs; it does not change the internal executor used by the HTTP client to execute the request.

## 4. Passing the Same Executor to Each Asynchronous Stage

Each group of asynchronous methods on `CompletableFuture` typically has an overload accepting an executor. For example:

| Method | Role |
|---|---|
| `supplyAsync(supplier, executor)` | Runs a `Supplier` and produces an initial result |
| `runAsync(runnable, executor)` | Runs a `Runnable` returning no result |
| `thenApplyAsync(function, executor)` | Transforms the result of the previous stage |
| `thenComposeAsync(function, executor)` | Creates and chains another stage |
| `thenCombineAsync(other, function, executor)` | Combines two independent stages once both complete |
| `thenAcceptAsync(action, executor)` | Consumes the result without producing a new value |
| `handleAsync(function, executor)` | Handles both successful results and errors |
| `whenCompleteAsync(action, executor)` | Executes an observation action when the stage completes |
| `exceptionallyAsync(function, executor)` | Recovers from or transforms errors asynchronously |

For example, if you want the formatting step to run on a virtual thread, use `thenApplyAsync` with the executor:

```java
CompletableFuture<String> formatted = CompletableFuture
        .supplyAsync(() -> loadData(), virtualExecutor)
        .thenApplyAsync(data -> format(data), virtualExecutor);
```

If you omit the executor on the second stage:

```java
CompletableFuture<String> formatted = CompletableFuture
        .supplyAsync(() -> loadData(), virtualExecutor)
        .thenApplyAsync(data -> format(data));
```

then `thenApplyAsync` uses the default asynchronous execution facility rather than inheriting the virtual-thread executor from the first stage.

## 5. Distinguishing Methods With `Async` and Without `Async`

Methods without the `Async` suffix—such as `thenApply`, `thenAccept`, `thenCombine`, or `thenCompose`—do not guarantee that the callback runs on a virtual thread. The callback may execute on the thread that completed the previous stage or the thread invoking the completion operation if the prior stage has already finished.

```java
CompletableFuture<String> result = CompletableFuture
        .supplyAsync(() -> loadData(), virtualExecutor)
        .thenApply(data -> format(data)); // No executor specified
```

The initial `Supplier` runs on a virtual thread. However, you should not conclude that the `format` callback is guaranteed to run on a virtual thread. If execution placement is a design requirement, write:

```java
CompletableFuture<String> result = CompletableFuture
        .supplyAsync(() -> loadData(), virtualExecutor)
        .thenApplyAsync(data -> format(data), virtualExecutor);
```

Using an `Async` method is not always necessary. For a short, non-blocking callback performing only a minor transformation, a non-`Async` method can avoid unnecessary scheduling overhead. However, callbacks must not perform blocking I/O or heavy work when the executing thread is not controlled.

## 6. Combining Multiple Independent Tasks with `thenCombineAsync`

A common scenario is loading two independent data sources and combining their results. You can start both tasks using the same virtual-thread executor and combine them when both finish.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record User(String id, String name) {}
record Preferences(String theme) {}
record Dashboard(User user, Preferences preferences) {}

interface UserRepository {
    User findById(String id);
}

interface PreferencesRepository {
    Preferences findByUserId(String id);
}

static Dashboard loadDashboard(
        String userId,
        UserRepository users,
        PreferencesRepository preferences) {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        CompletableFuture<User> userFuture = CompletableFuture.supplyAsync(
                () -> users.findById(userId), executor);

        CompletableFuture<Preferences> preferencesFuture = CompletableFuture.supplyAsync(
                () -> preferences.findByUserId(userId), executor);

        CompletableFuture<Dashboard> dashboardFuture = userFuture.thenCombineAsync(
                preferencesFuture,
                Dashboard::new,
                executor);

        return dashboardFuture.join();
    }
}
```

Both independent queries can proceed concurrently. `thenCombineAsync` runs the `Dashboard` constructor only after both `userFuture` and `preferencesFuture` complete successfully; the combining function is submitted to the specified executor.

If either future completes exceptionally, the combining function normally does not run and the resulting future also completes exceptionally. You can use `handleAsync` or `exceptionallyAsync` to define the error-handling policy.

## 7. Using `thenComposeAsync` to Chain Dependent Tasks

`thenCompose` and `thenComposeAsync` fit cases where a step returns another `CompletionStage`. They avoid nested `CompletableFuture<CompletableFuture<T>>` structures.

For example, after loading a user, call an asynchronous client to fetch access permissions:

```java
CompletableFuture<User> userFuture = CompletableFuture.supplyAsync(
        () -> userRepository.findById(userId), virtualExecutor);

CompletableFuture<Permissions> permissionsFuture = userFuture.thenComposeAsync(
        user -> permissionsClient.fetchAsync(user.id()),
        virtualExecutor);
```

`thenComposeAsync` runs the function that takes the user and invokes `fetchAsync` on the passed executor. However, executing the request inside `permissionsClient` belongs to the client's implementation and may use its own executor or event loop. Passing an executor to `thenComposeAsync` does not automatically move the client's internal operations onto virtual threads.

If the client only offers a blocking API, you can use `thenApplyAsync` or `thenComposeAsync` to invoke that API on the virtual-thread executor, depending on the return type. Use `thenComposeAsync` only when the function returns a `CompletionStage`.

## 8. Handling Errors in the Pipeline

Exceptions thrown inside a `Supplier`, `Function`, or `Runnable` become exceptional completions of the corresponding stage. When calling `join()`, the failure is typically thrown as a `CompletionException`; the root cause lies in `getCause()`.

```java
CompletableFuture<String> result = CompletableFuture
        .supplyAsync(() -> loadData(), virtualExecutor)
        .thenApplyAsync(data -> transform(data), virtualExecutor)
        .exceptionallyAsync(error -> {
            Throwable cause = error.getCause() != null ? error.getCause() : error;
            logFailure(cause);
            return "fallback";
        }, virtualExecutor);
```

`exceptionallyAsync` runs only when the preceding stage completes exceptionally. It can return a fallback value to complete the pipeline normally. If you want to handle both success and failure in a single function, use `handleAsync`.

```java
CompletableFuture<String> result = source.handleAsync((value, error) -> {
    if (error != null) {
        return "failed: " + error.getMessage();
    }
    return "value: " + value;
}, virtualExecutor);
```

`whenCompleteAsync` is suited for logging, metrics, or observing the outcome without altering the original normal/exceptional result. If the `whenCompleteAsync` callback itself throws an exception, the returned stage can complete exceptionally.

## 9. `join`, `get`, Timeouts, and Cancellation

`join()` waits for the result and throws an unchecked `CompletionException` when the future completes exceptionally. `get()` also waits for the result but declares checked `InterruptedException` and `ExecutionException`, making it suitable when the caller needs to handle interruption per the `Future` contract.

Avoid calling `join()` or `get()` prematurely between steps when stages can be chained using `thenApplyAsync`, `thenComposeAsync`, or `thenCombineAsync`. Waiting should happen only at the boundary where a synchronous result is required, such as the top-level caller or response handler.

You can set a time limit with `orTimeout` or provide a fallback value with `completeOnTimeout`:

```java
import java.util.concurrent.TimeUnit;

CompletableFuture<Response> responseFuture = CompletableFuture
        .supplyAsync(() -> callService(), virtualExecutor)
        .orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` completes the future exceptionally with `TimeoutException` if the deadline elapses before a result arrives. It does not guarantee that the underlying I/O operation has stopped.

Similarly, `CompletableFuture.cancel(true)` completes the future with `CancellationException`; the `mayInterruptIfRunning` parameter is not used to control interrupting the running task in the `CompletableFuture` implementation. Therefore, do not rely on `cancel(true)` to stop a virtual thread performing blocking I/O. If work needs to stop, design timeouts and cancellation via the I/O API, explicit interruption, or a cancellation token that the task actively checks.

## 10. Virtual Threads Fit I/O, Not Faster CPU

Virtual threads help scale the number of concurrent tasks when many tasks frequently wait on I/O. They do not increase CPU compute capacity. If a stage performs continuous compression, encryption, or heavy calculation, running that stage on a virtual thread does not create additional CPU cores.

A common design is:

- Use a virtual-thread executor for blocking I/O tasks.
- Use an executor bounded appropriately to CPU core count for CPU-bound work.
- Use a semaphore, connection pool, rate limiter, or service-layer limits to protect databases and external services.

`newVirtualThreadPerTaskExecutor()` is not a concurrency limiter. It can create a very large number of virtual threads if the application submits huge numbers of tasks. Virtual threads have lower overhead than platform threads, yet they still consume resources, and downstream services still have real capacity limits.

## 11. Common Design Mistakes

| Practice | Issue | Remedy |
|---|---|---|
| Passing the executor only to `supplyAsync`, then calling `thenApplyAsync` without an executor | The later stage uses the default async facility | Pass the executor explicitly to every async stage you want to control |
| Assuming `thenApply` always runs on a virtual thread | Non-async stages can run on the completing thread or calling thread | Use `thenApplyAsync(..., executor)` when executor placement must be specified |
| Using virtual threads for all CPU-bound calculations | Virtual threads do not increase CPU capacity | Use an appropriate executor for CPU-bound work |
| Treating a virtual-thread executor like a task-limiting pool | The executor creates one virtual thread per task | Limit concurrency at downstream resources or with a semaphore |
| Creating an executor per small step and never closing it | Can leak resources and complicate lifecycle management | Scope the executor properly and close it at the right time |
| Calling `join()` between every stage | Breaks pipeline asynchrony and can block calling threads | Chain stages and wait at the final boundary |
| Relying on `cancel(true)` to interrupt running I/O | `CompletableFuture` does not use this flag to interrupt tasks | Use execution-API timeouts/cancellation and design cooperative task stopping |
| Expecting the continuation executor to control an async HTTP client too | The client may use its own executor/event loop | Check the client's executor contract; distinguish callbacks from internal I/O |

## 12. Official References

- [Java SE 21 API — `CompletableFuture`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async methods, executor overloads, default async facility, completion, timeouts, and cancellation.
- [Java SE 21 API — `Executor`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html): task execution contract.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle management and `close()`.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor()` and executor factories.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): design and official status of virtual threads in Java 21.

When combining `CompletableFuture` with virtual threads, treat the executor as an execution choice for each asynchronous stage. Pass the virtual-thread executor into the `Async` overloads you need to control, use composition to express dependencies, combine independent tasks with `thenCombineAsync`, and manage the executor lifecycle explicitly. That lets you leverage virtual threads for blocking I/O while preserving error propagation, timeouts, and application resource bounds.
