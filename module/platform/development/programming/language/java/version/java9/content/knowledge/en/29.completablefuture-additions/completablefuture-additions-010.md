# Combining Results, Errors, Deadlines, and Cancellation with CompletableFuture

## Objectives

`CompletableFuture<T>` represents a result that can be completed in the future. When handling multiple asynchronous tasks, programs often need to combine results, chain dependent steps, recover from errors, set deadlines, or cancel a task.

The `CompletableFuture` API supports these tasks through method groups such as `thenCombine`, `thenCompose`, `allOf`, `anyOf`, `exceptionally`, `handle`, `whenComplete`, `orTimeout`, `completeOnTimeout`, and `cancel`.

The result-combining and error-handling methods have been part of CompletionStage/CompletableFuture since Java 8. Java 9 adds key utilities such as `orTimeout`, `completeOnTimeout`, `delayedExecutor`, and `failedFuture`. All of these are current APIs.

## 1. CompletableFuture and Completion State

A CompletableFuture can finish in three main ways:

- **Completed normally:** has a result value, including null if the type and contract permit.
- **Completed exceptionally:** has an exception causing the outcome to fail.
- **Cancelled:** completed exceptionally with CancellationException.

A CompletableFuture can be completed by caller code such as `complete(value)` or `completeExceptionally(error)`, or completed by an asynchronous task created via `supplyAsync`/`runAsync`.

Chaining methods return a new stage. You can continue building the pipeline without blocking a thread to retrieve intermediate results. Only use `join()` or `get()` at the boundary where the program genuinely needs the result.

## 2. Combining Two Independent Results with thenCombine

When two independent tasks each produce a result and both need to be combined, use `thenCombine`:

~~~java
CompletableFuture<Integer> price =
        CompletableFuture.supplyAsync(() -> 100);

CompletableFuture<Integer> shipping =
        CompletableFuture.supplyAsync(() -> 20);

CompletableFuture<Integer> total =
        price.thenCombine(shipping, Integer::sum);
~~~

The combining function runs only when both stages complete normally. If either stage completes exceptionally, the combined stage also completes exceptionally and the combining function does not produce a successful result.

Related variants:

| Method | Outcome after both stages complete normally |
|---|---|
| `thenCombine(other, fn)` | Combines two values into a new value |
| `thenAcceptBoth(other, action)` | Receives both values to perform an action without producing a new value |
| `runAfterBoth(other, action)` | Runs an action after both complete, without receiving values |

If you want to execute the callback asynchronously, there are `thenCombineAsync`, `thenAcceptBothAsync`, and `runAfterBothAsync` variants. You can pass a dedicated Executor to control the execution thread.

## 3. Chaining Dependent Steps with thenCompose

If the next step needs the previous step's value to initiate another asynchronous task, use `thenCompose`.

Example: fetch the customer ID first, then use that ID to load the profile:

~~~java
CompletableFuture<String> customerId =
        CompletableFuture.supplyAsync(() -> "C-100");

CompletableFuture<Customer> customer =
        customerId.thenCompose(id -> fetchCustomerAsync(id));
~~~

Suppose `fetchCustomerAsync` returns `CompletableFuture<Customer>`. thenCompose connects the returned stage into the pipeline and flattens the result.

If `thenApply` were used instead of thenCompose:

~~~java
CompletableFuture<CompletableFuture<Customer>> nested =
        customerId.thenApply(id -> fetchCustomerAsync(id));
~~~

The result is a nested CompletableFuture. Whenever the transformation function returns a CompletionStage, thenCompose is usually the right choice to continue the asynchronous chain.

Quick distinction:

- `thenApply`: transforms a value synchronously, similar to map.
- `thenCompose`: invokes another asynchronous step and flattens the stage, similar to flatMap.

## 4. Waiting for Multiple Tasks with allOf

`CompletableFuture.allOf(...)` creates a CompletableFuture<Void> that completes when all input futures complete.

~~~java
CompletableFuture<Integer> userCount = loadUserCount();
CompletableFuture<Integer> orderCount = loadOrderCount();
CompletableFuture<Integer> productCount = loadProductCount();

CompletableFuture<Void> all = CompletableFuture.allOf(
        userCount, orderCount, productCount
);

CompletableFuture<Integer> total = all.thenApply(ignored ->
        userCount.join() + orderCount.join() + productCount.join()
);
~~~

allOf does not automatically create a List containing the results. Once `all` completes normally, the program retrieves the result from each future and aggregates them into the desired data type.

If one input future completes exceptionally, the allOf future also completes exceptionally. Define a per-task error policy before aggregating if you want to preserve other successful results.

### How do allOf and anyOf differ?

| Method | Completion condition | Result type |
|---|---|---|
| `allOf(futures...)` | All input futures have completed | `CompletableFuture<Void>` |
| `anyOf(futures...)` | One input future completes first | `CompletableFuture<Object>` |

`anyOf` returns the outcome of whichever future completes first, whether normally or exceptionally. Because the return type is Object, the caller must check or cast appropriately.

If the goal is to accept the first successful result while ignoring errors from other tasks, design for that explicitly by mapping each future into a result representation with an explicit status. Do not assume anyOf always means “first success”.

## 5. Error Handling: exceptionally, handle, and whenComplete

A stage that completes exceptionally propagates the error down dependent stages. There are three commonly used methods for handling errors or observing outcomes.

### exceptionally: providing a substitute value on error

~~~java
CompletableFuture<Integer> safeValue = loadValue()
        .exceptionally(error -> 0);
~~~

exceptionally is called only when the preceding stage completes exceptionally. The callback's return value becomes the normal result so the pipeline can continue.

Use it when there is a valid fallback value, such as a default cache entry or zero per business rules. Do not turn every error into a default value if doing so hides data errors or system failures.

### handle: handling both results and errors

~~~java
CompletableFuture<String> description = loadValue()
        .handle((value, error) -> {
            if (error != null) {
                return "Failed to load data";
            }
            return "Value: " + value;
        });
~~~

handle is always invoked when the preceding stage completes, whether it succeeded or failed. The callback receives both the value and the exception, then decides the new result.

Use it when the logic producing the next result must distinguish both cases. If the callback returns a normal value, the resulting stage can recover from the earlier error.

### whenComplete: observing while preserving the result

~~~java
CompletableFuture<Integer> audited = loadValue()
        .whenComplete((value, error) -> {
            if (error != null) {
                logger.error("Data load failed", error);
            } else {
                logger.info("Data loaded: {}", value);
            }
        });
~~~

whenComplete is suited for logging, metrics, or recording status. If the callback finishes normally, the preceding stage's outcome is preserved. If the callback throws an exception when the preceding stage succeeded, the new stage completes exceptionally.

Do not use whenComplete to turn an error into a fallback result; use exceptionally or handle for that purpose.

| Method | When callback runs | Can replace a successful result? | Purpose |
|---|---|---|---|
| `exceptionally` | On error | Yes, to recover with a value | Fallback |
| `handle` | On success or error | Yes | Transform both result and error into a new result |
| `whenComplete` | On success or error | Not intended to replace result; callback is for observation | Logging/metrics |

## 6. Reading and Unwrapping Exceptions Properly

There are two common ways to retrieve a result synchronously from CompletableFuture:

- `get()` declares checked exceptions such as InterruptedException and ExecutionException.
- `join()` does not require declaring checked exceptions; if the stage fails, it throws CompletionException.

Example:

~~~java
try {
    String value = future.get();
} catch (InterruptedException error) {
    Thread.currentThread().interrupt();
    // Restore interrupt status and handle stopping the task.
} catch (ExecutionException error) {
    Throwable cause = error.getCause();
    // Handle the root cause.
}
~~~

With `join()`, you can obtain the cause from `CompletionException.getCause()`. Do not merely log a generic message and lose the root cause.

If a callback in the pipeline throws an exception, dependent stages normally complete exceptionally. You can place an error-handling step at the end of the pipeline or handle errors per branch depending on business policy.

Avoid calling get/join inside an asynchronous callback just to wait for another future when you can express the relationship with thenCombine or thenCompose. Unnecessary thread blocking can reduce throughput or cause starvation in small-thread-count executors.

## 7. Setting Deadlines with orTimeout and completeOnTimeout

Java 9 adds two methods for setting timeouts directly on CompletableFuture.

### orTimeout

~~~java
CompletableFuture<String> result = fetchAsync()
        .orTimeout(2, TimeUnit.SECONDS);
~~~

If the future has not completed within the allowed time, it is completed exceptionally with TimeoutException. When using join(), the error is typically seen via CompletionException with TimeoutException as its cause.

### completeOnTimeout

~~~java
CompletableFuture<String> result = fetchAsync()
        .completeOnTimeout("fallback", 2, TimeUnit.SECONDS);
~~~

If the future has not completed on time, it is completed normally with the substitute value.

| Method | On expiration | Result state |
|---|---|---|
| `orTimeout(timeout, unit)` | Completes with TimeoutException | Exceptional |
| `completeOnTimeout(value, timeout, unit)` | Completes with fallback value | Normal |

Both methods return the CompletableFuture on which they were called and can complete that future before the original task finishes. A timeout does not automatically stop HTTP requests, database queries, or underlying running work. If resources genuinely need to be stopped, use the corresponding cancellation mechanism of the underlying API.

You can place a timeout on a combined stage to bound the overall wait time:

~~~java
CompletableFuture<Integer> total = first
        .thenCombine(second, Integer::sum)
        .orTimeout(3, TimeUnit.SECONDS);
~~~

## 8. Delayed Scheduling with delayedExecutor

Java 9 adds `CompletableFuture.delayedExecutor` to create an Executor that runs a task only after a minimum delay:

~~~java
Executor delayed = CompletableFuture.delayedExecutor(
        500, TimeUnit.MILLISECONDS
);

CompletableFuture<String> later = CompletableFuture.supplyAsync(
        () -> "Started",
        delayed
);
~~~

You can pass an additional underlying Executor if you want to control where the task actually runs:

~~~java
Executor delayed = CompletableFuture.delayedExecutor(
        500,
        TimeUnit.MILLISECONDS,
        applicationExecutor
);
~~~

This is a mechanism for delaying submission of a task to an Executor. It is not a recurring schedule and does not guarantee the callback runs at the exact moment 500 ms elapses; actual timing still depends on scheduling and executor load.

If you need periodic schedules, scheduled task management, or schedule cancellation, ScheduledExecutorService is more appropriate.

## 9. Cancelling CompletableFuture and the Limits of cancel

CompletableFuture implements Future and therefore has the method:

~~~java
boolean cancelled = future.cancel(true);
~~~

If the future has not yet completed, cancel completes it exceptionally with CancellationException. The `isCancelled()` and `isCompletedExceptionally()` methods help inspect state.

A very important point: the `mayInterruptIfRunning` parameter has no effect on controlling execution in CompletableFuture. Calling `cancel(true)` does not guarantee that the thread running the supplier is interrupted. CompletableFuture may represent a task without necessarily owning or controlling the background task.

Therefore:

- Cancelling a future changes the future's completion state.
- Do not assume that an HTTP request, JDBC query, or child process has stopped.
- Invoke the background task's own cancel/abort API if that API supports it.
- Cancelling a dependent stage does not mean automatically cancelling every source stage or every related task.
- If you need to cancel an entire group of tasks, manage separate cancellation handles and clearly define a cancellation policy.

Timeout is also not a background-task cancellation mechanism. `orTimeout` only completes the future exceptionally on expiration; actual work may still continue.

## 10. Executors and Continuation Execution Threads

Methods with the `Async` suffix such as `thenApplyAsync`, `thenComposeAsync`, or `thenCombineAsync` submit the callback to an Executor. If no Executor is passed, CompletableFuture typically uses ForkJoinPool.commonPool() as the default executor for async tasks.

Methods without the Async suffix may run the callback on the thread completing the preceding stage or on the calling thread if the stage has already completed. Therefore, do not assume callbacks always run on a separate thread.

Practical rules:

- Use non-Async callbacks for short, non-blocking transformations.
- Use the Async suffix when you want to decouple the callback from the thread completing the previous stage.
- Pass a dedicated Executor for blocking tasks or those needing resource limits.
- Do not use the common pool for long blocking I/O waits if the application needs load control.
- Close application-created ExecutorService instances when they are no longer needed.
- Do not block inside callbacks by joining other futures when you can connect them via composition APIs.

Example of passing a dedicated executor:

~~~java
ExecutorService ioExecutor = Executors.newFixedThreadPool(8);

CompletableFuture<String> response = CompletableFuture.supplyAsync(
        () -> blockingCall(),
        ioExecutor
);
~~~

An executor's lifecycle belongs to the component that created it. In server applications, executors are typically managed at the application level and closed on shutdown, rather than creating a new pool per request.

## 11. Complete Runnable Example

File `CompletableFutureCombineDemo.java`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;

public class CompletableFutureCombineDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> price =
                CompletableFuture.completedFuture(100);
        CompletableFuture<Integer> delivery =
                CompletableFuture.completedFuture(20);

        int total = price.thenCombine(delivery, Integer::sum).join();
        System.out.println("combined total: " + total);

        String greeting = CompletableFuture.completedFuture("An")
                .thenCompose(name ->
                        CompletableFuture.completedFuture("Hello " + name))
                .join();
        System.out.println("composed: " + greeting);

        CompletableFuture<Integer> one =
                CompletableFuture.completedFuture(10);
        CompletableFuture<Integer> two =
                CompletableFuture.completedFuture(20);
        CompletableFuture.allOf(one, two).join();
        System.out.println("allOf sum: " + (one.join() + two.join()));

        Object firstAvailable = CompletableFuture.anyOf(
                CompletableFuture.completedFuture("ready"),
                new CompletableFuture<String>()
        ).join();
        System.out.println("anyOf: " + firstAvailable);

        CompletableFuture<Integer> failed =
                CompletableFuture.failedFuture(
                        new IllegalArgumentException("invalid")
                );
        System.out.println("exceptionally: "
                + failed.exceptionally(error -> -1).join());
        System.out.println("handle: "
                + failed.handle((value, error) ->
                        error == null ? value : 0).join());

        int observed = CompletableFuture.completedFuture(5)
                .whenComplete((value, error) ->
                        System.out.println("whenComplete observed: " + value))
                .join();
        System.out.println("whenComplete result: " + observed);

        CompletableFuture<Integer> fallback =
                new CompletableFuture<Integer>()
                        .completeOnTimeout(-1, 20, TimeUnit.MILLISECONDS);
        System.out.println("completeOnTimeout: " + fallback.join());

        try {
            new CompletableFuture<String>()
                    .orTimeout(20, TimeUnit.MILLISECONDS)
                    .join();
        } catch (CompletionException error) {
            System.out.println("orTimeout: "
                    + error.getCause().getClass().getSimpleName());
        }

        CompletableFuture<String> cancelled = new CompletableFuture<>();
        cancelled.cancel(false);
        System.out.println("isCancelled: " + cancelled.isCancelled());

        String delayed = CompletableFuture.supplyAsync(
                () -> "started",
                CompletableFuture.delayedExecutor(10, TimeUnit.MILLISECONDS)
        ).join();
        System.out.println("delayedExecutor: " + delayed);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all CompletableFutureCombineDemo.java
java CompletableFutureCombineDemo
~~~

Standard output:

~~~text
combined total: 120
composed: Hello An
allOf sum: 30
anyOf: ready
exceptionally: -1
handle: 0
whenComplete observed: 5
whenComplete result: 5
completeOnTimeout: -1
orTimeout: TimeoutException
isCancelled: true
delayedExecutor: started
~~~

The example uses already completed futures so combined results are deterministic, then creates separate incomplete futures for timeout and cancellation. The timeouts are short for illustration; in real applications, choose deadlines based on service requirements and system capacity.

## 12. Common Mistakes and Checklist

| Mistake | Cause | How to handle |
|---|---|---|
| Using thenApply when the callback returns a future | Creates nested CompletableFutures | Use thenCompose |
| Using thenCombine for dependent steps | thenCombine fits two independent sources | Use thenCompose if the next step needs the prior step's result |
| Thinking allOf returns a list of results | allOf only returns CompletableFuture<Void> | Retrieve each result after allOf completes |
| Thinking anyOf always picks the first successful result | The first completed future may have failed | Build an explicit error-handling policy |
| Using whenComplete to recover from errors | whenComplete mainly observes results | Use exceptionally or handle |
| Swallowing all exceptions with a default value | Can mask system failures | Only recover from identified errors and log remaining ones |
| Calling join/get inside a callback to wait for another stage | Blocks threads and can cause starvation | Use thenCombine/thenCompose to chain stages |
| Thinking orTimeout stops the supplier | Timeout only completes the future | Invoke the background task's cancel mechanism if available |
| Thinking cancel(true) always interrupts the thread | CompletableFuture does not use this parameter to control tasks | Design separate cancellation for background resources |
| Using the common pool for all blocking tasks | Can stall the shared pool | Pass a dedicated Executor |
| Ignoring CompletionException's cause | Loses the original error cause | Check getCause() and log thoroughly |

Before finalizing a pipeline, determine:

- Whether tasks are independent or dependent on each other.
- Whether to wait for all results or just the first result.
- Which errors are recoverable and what substitute values are valid.
- Whether to log errors with whenComplete or transform outcomes with handle.
- Whether deadlines apply to one task or the entire chain.
- Whether timeouts need to cancel background activity or merely return an outcome on time.
- Which executor fits CPU-bound versus blocking I/O work.
- Who is responsible for closing executors and related resources.

Combining CompletableFutures effectively requires clearly distinguishing result merging, dependent task chaining, error recovery, and lifecycle control. When each API is used properly, asynchronous pipelines become easier to read, have clear deadlines, and avoid confusing future completion with actually stopping real work.