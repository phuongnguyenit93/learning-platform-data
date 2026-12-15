# orTimeout and Completing with TimeoutException in Java

Java 9 adds `CompletableFuture.orTimeout(long, TimeUnit)` to set a deadline on a CompletableFuture. If the future has not completed when the deadline elapses, that future itself is completed exceptionally with `TimeoutException`.

It is important to distinguish three common ways of setting time limits:

- `orTimeout(timeout, unit)`: changes the state of the CompletableFuture; if the deadline expires before a result arrives, the future completes exceptionally with TimeoutException.
- `completeOnTimeout(value, timeout, unit)`: if the deadline expires before a result arrives, the future completes normally with a fallback value.
- `get(timeout, unit)`: only limits how long the current thread waits for the result; the future itself is not completed or cancelled merely because this wait expires.

Choosing the right API clarifies whether the timeout belongs to the shared result, a specific caller, or only a single thread's wait time.

## 1. CompletableFuture and Completion State

`CompletableFuture<T>` represents a result that may be provided in the future. A future can be:

- Incomplete: has neither a result nor an exception yet.
- Completed normally: has a value of type T, including null if the API allows it.
- Completed exceptionally: has an exception preventing the result from being provided normally.

Example of creating a future with no result yet:

~~~java
CompletableFuture<String> response = new CompletableFuture<>();
~~~

The future can be completed from another thread:

~~~java
response.complete("OK");
~~~

Or completed exceptionally:

~~~java
response.completeExceptionally(
    new IllegalStateException("Unable to fetch data")
);
~~~

Methods such as `thenApply`, `thenCompose`, `thenAccept`, and `whenComplete` allow chaining processing steps once the result is available. If a stage completes exceptionally, the error state is normally propagated down dependent stages until a step handles or recovers from the error.

A timeout is a way to ensure a future does not remain pending indefinitely. It does not itself determine why the work has not finished; it only imposes a deadline on completing the result.

## 2. orTimeout: Completing Exceptionally on Expiration

Signature:

~~~java
public CompletableFuture<T> orTimeout(
    long timeout,
    TimeUnit unit
)
~~~

This method was added in Java 9. If the CompletableFuture has not completed before the deadline, it is completed exceptionally with `TimeoutException`.

~~~java
CompletableFuture<String> response = new CompletableFuture<>();

response.orTimeout(2, TimeUnit.SECONDS);
~~~

If no thread completes `response` within that period, operations waiting on the result will receive a timeout error.

An important detail of the API contract is that `orTimeout` returns the very same CompletableFuture object it was called on. It does not create a new independent future:

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> timed = source.orTimeout(1, TimeUnit.SECONDS);

System.out.println(source == timed); // true
~~~

Because both variables reference the same object, the timeout affects everywhere holding a reference to that future. When the timeout wins the completion race, the source future is also already in the exceptionally completed state.

### Timeout and normal completion racing

Suppose a thread is loading data and a timeout is registered:

~~~java
CompletableFuture<String> result = loadAsync()
    .orTimeout(3, TimeUnit.SECONDS);
~~~

There are two possibilities:

1. The task completes before the deadline: the future holds the normal result, and the timeout can no longer change its state.
2. The deadline arrives before the task completes: the future is completed exceptionally with TimeoutException; a result arriving later cannot change that already completed state.

A CompletableFuture can only be completed once. When the result and the timeout happen nearly simultaneously, whichever completion operation succeeds first determines the final state. Do not rely on millisecond-level timing order to drive business logic.

## 3. How Is TimeoutException Observed?

`orTimeout` does not throw TimeoutException directly at the method call site. It registers exceptional completion behavior for the future. The exception is observed when waiting for the result or processing dependent stages.

### Using get()

`get()` throws `ExecutionException` when the future completes exceptionally. For a timeout caused by `orTimeout`, the cause is in `getCause()`:

~~~java
try {
    String value = future.get();
} catch (ExecutionException ex) {
    if (ex.getCause() instanceof TimeoutException) {
        System.out.println("Wait timed out");
    } else {
        throw ex;
    }
}
~~~

Distinguish between:

- `TimeoutException` is the cause for which the future completed exceptionally due to `orTimeout`.
- `ExecutionException` is the wrapper that `get()` uses to report that the future completed exceptionally.

### Using join()

`join()` declares no checked exceptions. When the future completes exceptionally, it throws `CompletionException`; the cause can be retrieved via `getCause()`.

~~~java
try {
    String value = future.join();
} catch (CompletionException ex) {
    if (ex.getCause() instanceof TimeoutException) {
        System.out.println("Future timed out");
    } else {
        throw ex;
    }
}
~~~

Do not catch every CompletionException and treat it as a timeout. A future can also fail due to IOException, a business error, a programming bug, or another exception.

## 4. Comparing orTimeout, completeOnTimeout, and get(timeout)

All three APIs relate to time limits, but they have different effects:

| API | On expiration | Is the future modified? | Observed outcome |
|---|---|---|---|
| `orTimeout(t, unit)` | Completes exceptionally with TimeoutException | Yes, on the future itself | Timeout error |
| `completeOnTimeout(value, t, unit)` | Completes normally with value | Yes, on the future itself | Fallback value |
| `get(t, unit)` | Calling thread stops waiting and receives TimeoutException | No | The future may still complete later |

### completeOnTimeout: using a substitute value

Signature:

~~~java
public CompletableFuture<T> completeOnTimeout(
    T value,
    long timeout,
    TimeUnit unit
)
~~~

This method has also been available since Java 9 and also returns the same future it is called on. If the future has not completed before the deadline, it is completed normally with the provided value.

~~~java
CompletableFuture<String> response = loadAsync()
    .completeOnTimeout("Default data", 2, TimeUnit.SECONDS);
~~~

This is a good choice when the application accepts a fallback result, such as using default configuration or displaying cached data if a service responds too slowly.

Only use a fallback value when it is meaningful to the business logic. If a timeout should be treated as an error so the caller layer can retry, report failure, or record an incident, using `orTimeout` represents the state more accurately.

### get(timeout, unit): limiting only the caller's wait time

~~~java
try {
    String value = future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    System.out.println("Current thread waited past the deadline");
}
~~~

If `get(timeout, unit)` throws TimeoutException, that does not mean the future has completed exceptionally. The future may still be pending and another thread can still call `complete(value)` afterward.

Use `get(timeout, unit)` when you only need to bound the current thread's wait time without altering the shared result of the future.

## 5. orTimeout Does Not Automatically Stop Background Work

This is the most important limitation when using timeouts with asynchronous tasks.

~~~java
CompletableFuture<String> work = CompletableFuture.supplyAsync(() -> {
    performSlowOperation();
    return "done";
});

work.orTimeout(1, TimeUnit.SECONDS);
~~~

After one second elapses, the future may complete exceptionally with TimeoutException while `performSlowOperation()` is still running. The timeout changes the state of the CompletableFuture; it does not automatically send a stop signal to the code executing inside the Supplier, does not automatically close sockets, and does not automatically cancel database queries.

Therefore, distinguish between:

- **Result timeout:** the caller stops waiting for a normal result after the deadline.
- **Work cancellation:** requesting the running task to stop executing and release resources.

These two are not synonymous. If you need to actually cancel the work, you must use the cancellation mechanism of the underlying API itself, such as cancelling an HTTP request, closing an awaiting resource, passing a cancellation token, or managing an ExecutorService Future that can be cancelled according to the task's policy.

As for `CompletableFuture.cancel(true)`, the `mayInterruptIfRunning` parameter is not used to control execution in the CompletableFuture implementation. You should not rely on `cancel(true)` to reliably interrupt a running Supplier.

## 6. Setting Timeouts on Shared Futures and copy()

Because `orTimeout` modifies the very future it is called on, be careful when multiple components hold the same reference:

~~~java
CompletableFuture<Response> shared = service.fetchAsync();

// This call also sets the timeout for everywhere using shared.
shared.orTimeout(2, TimeUnit.SECONDS);
~~~

If each caller needs its own deadline, you can create an independent future with `copy()` and set the timeout on the copy:

~~~java
CompletableFuture<Response> callerView = shared.copy()
    .orTimeout(2, TimeUnit.SECONDS);
~~~

`copy()` has also been available since Java 9. The copy will reflect the result or error of the source future when the source completes. If callerView times out, the source future does not time out because of it; the underlying work can still complete and deliver the result to other callers.

This approach isolates the completion state of the caller's future from the state of the source future. It still does not automatically stop the background task when callerView expires.

## 7. Handling Timeouts in a CompletionStage Chain

You can set a timeout before chaining processing steps:

~~~java
CompletableFuture<User> user = loadUserAsync(userId)
    .orTimeout(2, TimeUnit.SECONDS)
    .thenApply(this::validateUser);
~~~

If loading the user times out, the `thenApply` step does not run with a normal value; the resulting stage completes exceptionally and the error is propagated forward.

### Recovering specifically from timeout with exceptionally

`exceptionally` creates a dependent stage and lets you turn an error into a fallback value:

~~~java
CompletableFuture<String> response = loadAsync()
    .orTimeout(2, TimeUnit.SECONDS)
    .exceptionally(error -> {
        Throwable cause = error;
        while (cause instanceof CompletionException
                && cause.getCause() != null) {
            cause = cause.getCause();
        }

        if (cause instanceof TimeoutException) {
            return "fallback";
        }

        throw new CompletionException(cause);
    });
~~~

This example recovers only from TimeoutException. Other errors continue to propagate wrapped in CompletionException so real errors are not accidentally hidden.

### handle and whenComplete

- `handle((value, error) -> ...)` handles both normal results and errors and can produce a replacement value.
- `whenComplete((value, error) -> ...)` is suited for logging or observing the outcome; it is not an API meant for error recovery.

If the goal is only to record the timeout, you can use whenComplete:

~~~java
future.whenComplete((value, error) -> {
    if (error != null) {
        System.err.println("Future completed with error: " + error);
    }
});
~~~

When you need to distinguish a timeout from other errors, check the cause after unwrapping CompletionException.

## 8. Choosing Deadlines and Placing Timeouts Properly

Some practical guidelines:

1. Place timeouts at the boundary of operations with a clear business deadline, such as service calls, queries, or request handling.
2. Choose an appropriate unit via `TimeUnit`, such as MILLISECONDS, SECONDS, or MINUTES.
3. Set each step's timeout less than or equal to the overall request deadline if the application has a total deadline.
4. Do not set a timeout that is too short for work whose processing time naturally fluctuates.
5. Record timeouts separately from business errors and infrastructure errors for accurate monitoring.
6. If retrying, compute the remaining time within the overall deadline; do not let each retry consume the entire initial timeout.
7. If work actually needs to stop, combine the timeout with the cancellation mechanism of the underlying service or background task.

The timeout instant is when the system triggers the exceptional completion action. When callbacks or result-observing threads actually run depends on execution scheduling; do not treat a timeout as a guarantee that all threads have stopped at an exact millisecond.

## 9. Runnable Java Example

The following example verifies:

- `orTimeout` returns the same object and completes exceptionally.
- `completeOnTimeout` provides a default value.
- `get(timeout, unit)` times out waiting without modifying the future.
- `copy()` allows setting an independent timeout on a caller's future.
- `exceptionally` recovers specifically from TimeoutException.
- A background Supplier still completes after the future has timed out.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CompletableFutureTimeoutExample {
    public static void main(String[] args) throws Exception {
        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletableFuture<String> timed = pending.orTimeout(
            80, TimeUnit.MILLISECONDS
        );
        System.out.println("orTimeout returns same future="
            + (pending == timed));

        try {
            timed.get(2, TimeUnit.SECONDS);
        } catch (ExecutionException ex) {
            System.out.println("orTimeout cause="
                + ex.getCause().getClass().getSimpleName());
        }
        System.out.println("timed exceptionally="
            + timed.isCompletedExceptionally());

        CompletableFuture<String> fallback = new CompletableFuture<>();
        fallback.completeOnTimeout("fallback", 50, TimeUnit.MILLISECONDS);
        System.out.println("completeOnTimeout value="
            + fallback.get(2, TimeUnit.SECONDS));

        CompletableFuture<String> waitOnly = new CompletableFuture<>();
        try {
            waitOnly.get(50, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            System.out.println("get timeout="
                + ex.getClass().getSimpleName());
        }
        System.out.println("future done after get timeout=" + waitOnly.isDone());
        waitOnly.complete("later");
        System.out.println("future result after completion=" + waitOnly.get());

        CompletableFuture<String> sharedSource = new CompletableFuture<>();
        CompletableFuture<String> callerView = sharedSource.copy()
            .orTimeout(50, TimeUnit.MILLISECONDS);
        try {
            callerView.get(2, TimeUnit.SECONDS);
        } catch (ExecutionException ex) {
            System.out.println("copy timeout cause="
                + ex.getCause().getClass().getSimpleName());
        }
        System.out.println("source still pending=" + !sharedSource.isDone());
        sharedSource.complete("source value");
        System.out.println("source result=" + sharedSource.join());

        CompletableFuture<String> recovered = new CompletableFuture<String>()
            .orTimeout(50, TimeUnit.MILLISECONDS)
            .exceptionally(error -> {
                Throwable cause = error;
                while (cause instanceof CompletionException
                        && cause.getCause() != null) {
                    cause = cause.getCause();
                }
                if (cause instanceof TimeoutException) {
                    return "fallback after timeout";
                }
                throw new CompletionException(cause);
            });
        System.out.println("recovered value="
            + recovered.get(2, TimeUnit.SECONDS));

        CompletableFuture<String> running = CompletableFuture.supplyAsync(() -> {
            try {
                Thread.sleep(250);
                System.out.println("supplier finished");
                return "work result";
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new CompletionException(ex);
            }
        });

        CompletableFuture<String> runningTimed =
            running.orTimeout(40, TimeUnit.MILLISECONDS);
        try {
            runningTimed.get(2, TimeUnit.SECONDS);
        } catch (ExecutionException ex) {
            System.out.println("running timeout cause="
                + ex.getCause().getClass().getSimpleName());
        }

        Thread.sleep(350);
        System.out.println("underlying supplier completed after timeout");
    }
}
~~~

Save in the file `CompletableFutureTimeoutExample.java`, compile and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all CompletableFutureTimeoutExample.java
java CompletableFutureTimeoutExample
~~~

Exact stdout output:

~~~text
orTimeout returns same future=true
orTimeout cause=TimeoutException
timed exceptionally=true
completeOnTimeout value=fallback
get timeout=TimeoutException
future done after get timeout=false
future result after completion=later
copy timeout cause=TimeoutException
source still pending=true
source result=source value
recovered value=fallback after timeout
running timeout cause=TimeoutException
supplier finished
underlying supplier completed after timeout
~~~

Analysis:

1. `orTimeout` returns the same future object and completes the future exceptionally when expired.
2. `get()` receives ExecutionException; the underlying cause is TimeoutException.
3. `completeOnTimeout` completes normally with the string `fallback`.
4. `get(timeout, unit)` throws TimeoutException for the wait call, but `waitOnly.isDone()` remains false. The future can still be completed later with `complete("later")`.
5. Timeout on the `callerView` copy does not complete `sharedSource`. The source future can still receive a normal result.
6. `exceptionally` receives the timeout error and converts it into a fallback value; other errors continue propagating.
7. The Supplier of `supplyAsync` prints `supplier finished` after the future has already timed out. This proves that timeout does not automatically stop background work.

## 10. Common Mistakes

- **Thinking orTimeout only makes the calling thread stop waiting:** false. It completes the CompletableFuture itself exceptionally.
- **Thinking orTimeout creates a new future:** false. It returns the same object; other references also see the timeout state.
- **Using get(timeout) and assuming the future has failed:** false. Only the wait timed out; the future can still complete later.
- **Using completeOnTimeout when a timeout must be an error:** a default value can hide service outages if business logic needs to know about timeouts.
- **Assuming orTimeout automatically cancels an HTTP request or query:** false. You must invoke the underlying API's cancellation mechanism if you want to actually stop the work.
- **Catching every ExecutionException and treating it as TimeoutException:** check `getCause()` to distinguish timeouts from other errors.
- **Catching every CompletionException and returning a fallback:** this can mask programming bugs or business errors; only recover from identified causes.
- **Setting a timeout on a shared future without noticing aliasing:** other callers can be affected because orTimeout modifies the source future itself.
- **Setting per-caller timeouts by modifying the source future:** use `copy().orTimeout(...)` if you need to isolate each caller's timeout state.
- **Relying on timeout to release resources:** timeout does not replace finally, close, cancellation, or background task cleanup mechanisms.

## 11. Official References

- [CompletableFuture — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): contracts of `orTimeout`, `completeOnTimeout`, `copy`, `get`, `join`, `cancel`, and error-handling stages.
- [CompletionStage — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html): stage chaining and result/error propagation.
- [TimeUnit — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units used in timeouts.
- [Future — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): waiting, timeout, and task cancellation contracts.