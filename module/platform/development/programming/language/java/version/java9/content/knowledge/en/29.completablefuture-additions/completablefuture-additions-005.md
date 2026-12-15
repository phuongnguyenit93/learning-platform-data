# Using `CompletableFuture.completeOnTimeout()` to Complete with a Fallback Value

`CompletableFuture.completeOnTimeout(value, timeout, unit)` lets you set a deadline on the result of a `CompletableFuture`. If the future has not completed when the time expires, it is completed normally with the provided fallback value. As a result, the asynchronous processing chain can continue with a substitute value instead of terminating with a timeout error.

This method was added in Java 9 and remains a current API. It fits well when an application has a valid fallback result, such as cached data, default configuration, or a temporary message. Keep in mind that the method completes the future object with the fallback; it does not automatically stop the background work producing the original result.

## 1. Signature and Contract

```java
public CompletableFuture<T> completeOnTimeout(
        T value, long timeout, TimeUnit unit)
```

- `value`: the fallback value used to complete the future if the deadline arrives before the future completes.
- `timeout`: the waiting duration.
- `unit`: the unit of the duration, for example `TimeUnit.MILLISECONDS` or `TimeUnit.SECONDS`.
- Return value: the current `CompletableFuture` object itself.

The method does not create an independent future. It registers completing the current future with `value` when the time expires, if the future still has no result. Therefore, calling `completeOnTimeout()` changes the state of the future that receives the call.

## 2. What Determines the Final Result?

Normal completion from the original task and completion by timeout can race. `CompletableFuture`'s rule is that the first successful completion wins:

1. If the original task completes before the deadline, its value or exception is preserved; the fallback does not overwrite the completed result.
2. If the deadline arrives before the future completes, the future is completed normally with `value`.
3. If the future has already completed before calling `completeOnTimeout()`, the call does not change the result.
4. Once the future has completed with the fallback, a late result from the original task can no longer change that future.

The fourth point is very important: the timeout decides the result observed through the future by consumers, but it does not guarantee that the underlying computation has stopped.

## 3. Complete Example: Fallback When a Task Runs Too Long

The following example creates a task simulating a slow response. The future is given a 50 ms deadline, while the task takes about 300 ms. The result observed through the future is the fallback; the latch shows that the background task still runs to completion.

Create the file `CompleteOnTimeoutDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class CompleteOnTimeoutDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch taskFinished = new CountDownLatch(1);
        CompletableFuture<String> request = CompletableFuture.supplyAsync(() -> {
            try {
                Thread.sleep(300);
                return "server response";
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new CompletionException(ex);
            } finally {
                taskFinished.countDown();
            }
        });

        CompletableFuture<String> withFallback = request.completeOnTimeout(
                "cached fallback", 50, TimeUnit.MILLISECONDS);

        System.out.println("Same future: " + (request == withFallback));
        System.out.println("Result: " + withFallback.get());
        System.out.println("Completed exceptionally: " + withFallback.isCompletedExceptionally());
        System.out.println("Underlying task finished later: "
                + taskFinished.await(2, TimeUnit.SECONDS));

        CompletableFuture<String> alreadyCompleted = CompletableFuture.completedFuture("ready");
        alreadyCompleted.completeOnTimeout("fallback", 50, TimeUnit.MILLISECONDS);
        System.out.println("Existing result preserved: " + alreadyCompleted.get());
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all CompleteOnTimeoutDemo.java
java CompleteOnTimeoutDemo
```

Stdout output:

```text
Same future: true
Result: cached fallback
Completed exceptionally: false
Underlying task finished later: true
Existing result preserved: ready
```

`request == withFallback` is `true`, confirming that the method returns the same future. The future completes normally with `cached fallback`, so `isCompletedExceptionally()` is `false`. The source task still finishes afterward; the late `server response` result does not overwrite the fallback. The future already completed with `ready` also preserves its result.

## 4. A Fallback Is a Normal Result, Not a Timeout Error

`completeOnTimeout()` completes the future with the passed value. Because this is a normal completion, continuations such as `thenApply()`, `thenAccept()`, or `thenCompose()` continue processing the fallback just like an ordinary result:

```java
CompletableFuture<String> display = request
        .completeOnTimeout("cached response", 200, TimeUnit.MILLISECONDS)
        .thenApply(String::toUpperCase);
```

If the timeout wins, the continuation receives `CACHED RESPONSE`. If the original task completes before the deadline, the continuation receives the original result converted to uppercase. Subsequent steps do not automatically know whether the value came from the real task or the fallback; if business logic needs to distinguish them, represent the data source explicitly in the result type, such as an object with a `source` or `isFallback` field.

Do not use a fallback string that looks like real data if downstream steps need to tell the two cases apart. The substitute value should have a clear meaning under the business contract.

## 5. `completeOnTimeout()` Does Not Cancel the Original Task

This method only completes the `CompletableFuture`. It does not automatically:

- Interrupt the thread running the task.
- Cancel an HTTP request, database query, or background I/O operation.
- Stop a child process or a task submitted to an executor.
- Undo side effects that the task has already performed.

In the example, the supplier still sleeps for the full duration and runs `finally` after the future has returned the fallback. That means the background task may continue consuming threads, connections, and resources. If the task has side effects, those side effects may still occur after the caller has received the fallback.

If you need to genuinely stop the background work, use the timeout/cancellation mechanism of the API that created the task, a dedicated cancellation protocol, or an interruption mechanism that the task actively supports. Do not assume `CompletableFuture.cancel(true)` will interrupt the running thread: the `CompletableFuture` contract does not use the `mayInterruptIfRunning` parameter to control execution. Cancellation must be designed at the layer that owns the task or resource.

For HTTP clients, database drivers, or I/O libraries, prefer configuring the client/driver's own timeout to bound the underlying resources. `completeOnTimeout()` can supplement the result policy for the caller, but it does not replace transport-layer timeouts.

## 6. Comparing `completeOnTimeout()`, `orTimeout()`, and `get(timeout, unit)`

| API | Result on expiration | Effect on the future |
| --- | --- | --- |
| `completeOnTimeout(value, timeout, unit)` | Completes normally with `value` | Completes the current future itself |
| `orTimeout(timeout, unit)` | Completes exceptionally with `TimeoutException` | Completes the current future itself |
| `get(timeout, unit)` | The `get` call throws `TimeoutException` if no result is ready | Does not complete or modify the future merely because this wait expires |

Use `completeOnTimeout()` when a fallback is a valid business result. Use `orTimeout()` when exceeding the deadline must be treated as an error and error-handling steps need to receive `TimeoutException`.

`get(timeout, unit)` only bounds the duration of the current wait. If it throws `TimeoutException`, the future can still continue running and complete later. This differs from `completeOnTimeout()` and `orTimeout()`, as both of the latter change the completion state of the future.

Both `completeOnTimeout()` and `orTimeout()` return the same future. Do not apply both independent timeout policies to the same future and expect a deterministic outcome: whichever timeout action completes first will win. Choose a single clear policy for each future.

## 7. Handling When the Original Task Completes Exceptionally

`completeOnTimeout()` only provides the fallback if the future has not yet completed. If the original task completes exceptionally before the deadline, that exception is preserved; the fallback does not automatically replace an error that has already occurred.

Conversely, if the timeout completes the future with the fallback first, a late exception from the source task cannot change the already completed future's state. This can cause the late error not to be observed through that future. If you need to track errors or the status of the background task after timeout, record them on a separate monitoring channel.

Exception-handling steps such as `exceptionally()`, `handle()`, or `whenComplete()` still follow the actual state of the future. When the fallback is used, the pipeline takes the normal-result branch; when the original task fails before the deadline, the pipeline takes the exceptional branch.

## 8. When Is the Fallback Value Evaluated?

The first parameter is a value of type `T`, not a `Supplier<T>`. Java evaluates the argument expression before calling the method:

```java
future.completeOnTimeout(createFallback(), 200, TimeUnit.MILLISECONDS);
```

`createFallback()` runs immediately when the method call expression is evaluated, even if the future later completes with the real result before the deadline. `completeOnTimeout()` delays when the future completes, not when the fallback argument is constructed.

Therefore, pass an already available fallback value or a cheap expression. If constructing the fallback is expensive and you only want to do it after the deadline expires, you need to design a separate scheduling mechanism using an executor/scheduler and handle the completion race explicitly; `completeOnTimeout()` does not accept a supplier for that purpose.

`CompletableFuture` allows a `null` result, so the API does not turn a null fallback into some other default value. However, if subsequent steps require non-null data, pass a non-null fallback or represent the missing state with an explicit data type.

## 9. Timeout Duration and Unit Selection

Always choose a readable unit that matches the deadline:

```java
future.completeOnTimeout(fallback, 250, TimeUnit.MILLISECONDS);
future.completeOnTimeout(fallback, 5, TimeUnit.SECONDS);
```

A timeout is a scheduling mechanism, not a real-time clock guaranteeing that the callback runs at an exact nanosecond. System load, scheduling, and thread execution availability can make the actual completion time later than the intended deadline. Treat this as a logical time bound on the result, not a strict CPU timing guarantee.

Pass a valid `TimeUnit` and avoid unitless numbers. Too short a timeout can cause the fallback to win frequently due to scheduling overhead or system load; choose the deadline based on SLAs and the actual characteristics of the task.

## 10. Common Design Mistakes

- **Thinking the method returns a new future:** it returns the current future itself and changes that future's state.
- **Thinking the timeout stops the source task:** it only completes the future; the background task may continue.
- **Using the fallback as if it were guaranteed to be real data:** continuations do not automatically distinguish a fallback from a source result.
- **Using a fallback to hide all exceptions:** errors occurring before the deadline are preserved; `completeOnTimeout()` does not replace exception handling.
- **Creating an expensive fallback in the argument:** the fallback expression is evaluated immediately when the method is called.
- **Combining `completeOnTimeout()` and `orTimeout()` on the same future:** both actions race for completion; only the first one to win takes effect.
- **Using `get(timeout, unit)` and thinking the future has timed out:** only that wait is bounded; the future can still complete later.
- **Ignoring late side effects:** the source task may continue writing data or calling services after the caller has received the fallback.

## 11. Adoption Workflow

1. Determine a deadline matching business requirements and the time unit.
2. Choose a fallback with clear meaning and compatible with type `T`.
3. Decide whether timeout is a normal result (`completeOnTimeout`) or an error (`orTimeout`).
4. Check whether the source task continues consuming resources or producing side effects after timeout.
5. If background work must stop, configure timeout/cancellation on the API executing the task; do not rely solely on future completion.
6. If callers need to know whether a fallback was used, include the result source in the data type instead of guessing from the value.
7. Test all three scenarios: the task completes before the deadline, the timeout wins, and the source task completes exceptionally.

`CompletableFuture.completeOnTimeout()` is a way to provide a fallback value for an asynchronous result when the future has not completed on time. Use it when a fallback is an acceptable normal outcome; at the same time, manage the source task lifecycle separately, because completing the future does not mean the underlying work has been cancelled.