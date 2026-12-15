# Error Handling, Timeouts, and the Limits of Cancellation

In Java 27, an asynchronous task can complete with a **success value**, complete with an **exception**, be **cancelled**, or still be executing after the caller has **timed out**. These states are related but not synonymous. In particular, a **CompletableFuture** completing with **TimeoutException** does not prove that the background work has stopped, and **CompletableFuture.cancel(true)** does not guarantee interrupting the thread executing the work.

This lesson belongs to the **Asynchronous Tasks** chapter and focuses on **CompletableFuture**, **CompletionStage**, **Future**, **ExecutorService**, and cooperative cancellation mechanisms in modern Java. The examples use features applicable in Java 27 without relying on legacy APIs.

Learning objectives:

- Distinguish **task errors**, **callback errors**, and **caller-side waiting errors**.
- Choose appropriately among **exceptionally()**, **handle()**, **whenComplete()**, and **exceptionallyCompose()**.
- Understand **join()**, **get()**, **get(timeout)**, and exception wrapping.
- Use **orTimeout()** and **completeOnTimeout()** without misunderstanding their ability to stop tasks.
- Know the limits of **Future.cancel(...)**, cross-stage cancellation, interruption, and cleanup.
- Intentionally design deadlines, retries, fallbacks, and backpressure.

## 1. Terminal states of CompletableFuture

A **CompletableFuture<T>** represents a result that may not yet be ready. It implements **Future<T>** and **CompletionStage<T>**, enabling both waiting for the result and chaining subsequent processing steps.

~~~text
                           INCOMPLETE
                               |
                 +-------------+-------------+
                 |                           |
                 v                           v
         NORMAL COMPLETION         EXCEPTIONAL COMPLETION
       result T (may be null)       Throwable, cancellation
                 |                           |
                 +-------------+-------------+
                               |
                           COMPLETED
~~~

The terminal state is set only once under normal operations. If multiple parties attempt to complete it concurrently, only one wins:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future = new CompletableFuture<>();

System.out.println(future.complete("first"));   // true
System.out.println(future.complete("second"));  // false
System.out.println(future.join());              // first
~~~

**isDone()** is true if the future has completed by any path, including success, exception, or cancellation. Do not treat **isDone()** as proof of business success.

~~~java
CompletableFuture<String> failed =
        CompletableFuture.failedFuture(
                new IllegalStateException("unavailable"));

System.out.println(failed.isDone());                  // true
System.out.println(failed.isCompletedExceptionally()); // true
~~~

**CompletableFuture.failedFuture(Throwable)** creates an already exceptionally completed future, very useful for representing failures or writing test examples without spawning background threads.

## 2. Sources of errors in a task chain

Errors can arise in several places:

1. **Before future creation:** invalid input data or executor task rejection.
2. **During background work:** the lambda in **supplyAsync()** or **runAsync()** throws an exception.
3. **In processing stages:** **thenApply()**, **thenCompose()**, a transformation callback, or a recovery callback fails.
4. **During I/O operations:** network timeout, file read error, unavailable connection.
5. **On the waiting side:** the thread calling **get()** is interrupted or **get(timeout)** expires.
6. **During cleanup:** closing connections, streams, or executors raises errors.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> pipeline =
        CompletableFuture.supplyAsync(() -> 24)
                .thenApply(value -> 100 / (value - 24));
~~~

The first stage can succeed with value 24. The second stage throws **ArithmeticException**, so the future returned by **thenApply()** completes exceptionally. This does **not** retroactively turn the first stage into an error.

### Normal stages skip the error path

~~~java
CompletableFuture<String> source =
        CompletableFuture.failedFuture(
                new IllegalStateException("service down"));

CompletableFuture<String> next =
        source.thenApply(value -> {
            System.out.println("Not executed");
            return value.toUpperCase();
        });
~~~

The function inside **thenApply()** does not execute because `source` has no successful result. **next** completes exceptionally and can be handled at a downstream recovery stage.

A pipeline must clearly define **which errors are recoverable and which must propagate**. Do not treat every exception as a transient error safe to retry.

## 3. Executors and where callbacks execute

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "data");
~~~

Without an executor, async tasks normally run through `CompletableFuture`'s default executor (typically associated with **ForkJoinPool.commonPool()**, subject to JDK fallback rules).

If you need control over where work runs:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    CompletableFuture<String> future =
            CompletableFuture.supplyAsync(() -> "ready", executor);

    System.out.println(future.join()); // ready
}
~~~

Methods without the **Async** suffix such as **thenApply()**, **handle()**, and **whenComplete()** may run callbacks on the thread completing the stage or another thread participating in completion. They **do not necessarily create a new thread**.

~~~java
CompletableFuture<String> converted =
        source.thenApplyAsync(
                value -> transform(value),
                executor
        );
~~~

The snippet above assumes **source**, **transform(...)**, and **executor** are defined. The **Async** variant lets you specify the executor for the callback. Offload long-blocking work from the stage-completing thread when needed.

Virtual threads reduce I/O waiting overhead in many scenarios, but **they do not automatically protect shared data, provide backpressure, or fix cancellation limits**.

## 4. join() and get(): differences in error representation

When waiting on a `CompletableFuture`, two common methods are:

~~~java
String value = future.join();
// or
String value = future.get();
~~~

| State | **join()** | **get()** |
|---|---|---|
| Success | Returns result T | Returns result T |
| Normal exceptional completion | Typically throws **CompletionException** wrapping cause | Throws **ExecutionException** wrapping cause |
| Cancelled | May throw **CancellationException** directly | Throws **CancellationException** for cancelled futures |
| Waiting thread interrupted | Does not declare InterruptedException | Can throw **InterruptedException** |
| Timed wait | No timeout overload | **get(timeout, unit)** |

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<Integer> invalid =
        CompletableFuture.failedFuture(
                new IllegalArgumentException("invalid input"));

try {
    invalid.join();
} catch (CompletionException exception) {
    System.out.println(exception.getCause().getMessage());
    // invalid input
}
~~~

**get()** requires the caller to handle or declare **InterruptedException** and **ExecutionException**. **join()** does not declare those checked exceptions, making it convenient for composition, though it is not an automatic error-handling mechanism.

### Do not assume errors always have the same wrapper depth

Inside error-handling callbacks, **Throwable** may be the original exception or a **CompletionException** wrapping it, depending on how the stage was created and completed. Do not classify errors solely by checking a single outer wrapper class.

If you need the underlying cause to decide retries or fallbacks:

~~~java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable rootCause(Throwable error) {
    Throwable current = error;

    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }

    return current;
}
~~~

When logging, preserve the full **cause** chain and stack trace information rather than keeping only the innermost message.

## 5. exceptionally(): recovering with a value

**exceptionally(...)** invokes its handler only when the previous stage completes exceptionally. It produces a stage of type T, typically used to turn an error into a valid **fallback**.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> answer =
        CompletableFuture.<String>failedFuture(
                        new IllegalStateException("upstream unavailable"))
                .exceptionally(error -> "cached-value");

System.out.println(answer.join()); // cached-value
~~~

If the source succeeds, the fallback function does not run:

~~~java
CompletableFuture<String> answer =
        CompletableFuture.completedFuture("live")
                .exceptionally(error -> "cached");

System.out.println(answer.join()); // live
~~~

Use fallbacks when the business contract accepts substitute data: for example, optional configuration, still-valid cached data, or a documented degraded mode.

**Avoid silently turning every error into null or an empty string.** If the caller cannot distinguish a "real result" from a "masked failure," data bugs may surface later in hard-to-diagnose places.

### Fallback functions can throw new errors

~~~java
CompletableFuture<String> answer =
        CompletableFuture.<String>failedFuture(
                        new IllegalArgumentException("bad request"))
                .exceptionally(error -> {
                    throw new IllegalStateException(
                            "recovery failed", error);
                });
~~~

The new stage completes exceptionally due to the callback. Wrapping an error can make sense to translate semantics across API layers, though pointless repeated wrapping should be avoided.

## 6. handle(): unifying success and failure paths

**handle((value, error) -> ...)** is invoked once the source completes, whether with a value or an error, and can change the result type from T to U.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> result =
        CompletableFuture.<String>failedFuture(
                        new IllegalArgumentException("bad text"))
                .handle((value, error) ->
                        error == null ? value.length() : 0);

System.out.println(result.join()); // 0
~~~

On success, **error == null**; on failure, the callback receives the error. The success **value** may be `null` under the future's contract, so check **error**, not merely **value != null**.

### Representing errors as business data

~~~java
sealed interface LookupResult permits Found, Unavailable {}

record Found(String value) implements LookupResult {}

record Unavailable(String reason) implements LookupResult {}

CompletableFuture<LookupResult> result =
        CompletableFuture.supplyAsync(() -> "item-42")
                .<LookupResult>handle((value, error) ->
                        error == null
                                ? new Found(value)
                                : new Unavailable("lookup failed"));
~~~

**LookupResult** forces callers to handle both possibilities explicitly. However, if the system needs alerting or root-cause analysis, log the `Throwable` at the appropriate layer; do not collapse every error into one generic reason and lose the original failure.

**handle() can also throw exceptions**, for instance if the callback body fails. It does not guarantee the pipeline succeeds from that point onward.

## 7. whenComplete(): observation, not fallback

**whenComplete(...)** suits logging, telemetry, or lightweight cleanup when there is no intent to alter the source's outcome.

~~~java
CompletableFuture<String> observed =
        CompletableFuture.completedFuture("OK")
                .whenComplete((value, error) -> {
                    if (error == null) {
                        System.out.println("completed=" + value);
                    } else {
                        System.err.println("failed=" + error);
                    }
                });

System.out.println(observed.join());
~~~

Output:

~~~text
completed=OK
OK
~~~

If the source failed, **whenComplete** does not turn the error into a success value. If the observation callback throws an exception when the source succeeded, the resulting stage can fail due to the callback; if the source already failed, the source error takes precedence per **whenComplete**'s contract.

Do not perform long-blocking I/O inside the callback without understanding which thread executes it. If heavy logging must be offloaded:

~~~java
future.whenCompleteAsync(
        (value, error) -> logResult(value, error),
        loggingExecutor
);
~~~

The example assumes **logResult(...)** and **loggingExecutor** are already defined.

## 8. exceptionallyCompose(): recovering with another stage

When recovery requires another asynchronous task, **exceptionallyCompose(...)** accepts a function returning **CompletionStage<T>** and chains it into the pipeline.

~~~java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> fetchPrimary() {
    return CompletableFuture.failedFuture(
            new IllegalStateException("primary unavailable"));
}

static CompletableFuture<String> fetchBackup() {
    return CompletableFuture.completedFuture("backup-value");
}

static CompletableFuture<String> fetchWithBackup() {
    return fetchPrimary()
            .exceptionallyCompose(error -> fetchBackup());
}
~~~

Result:

~~~java
System.out.println(fetchWithBackup().join()); // backup-value
~~~

**exceptionallyCompose() does not automatically retry the failed task.** It simply runs the recovery function you supply. In this example, that function calls **fetchBackup()**.

Comparison:

- **thenCompose(fn)** runs when the source succeeds, taking the value and chaining the next stage.
- **exceptionallyCompose(fn)** runs on the error path and chains a recovery stage.
- **exceptionally(fn)** converts an error into a **value T**, not a new stage.

**Async** variants can be appropriate when the callback requires a specific executor.

## 9. Error-handling API selection table

| Method | When source succeeds | When source fails | Goal |
|---|---|---|---|
| **exceptionally(fn)** | Skips fn, keeps value | Calls fn to provide T | Direct fallback |
| **handle(fn)** | Calls fn with value and error=null | Calls fn with error info | Transform either path into U |
| **whenComplete(action)** | Observes value | Observes error | Logging/telemetry, preserves source outcome semantics |
| **exceptionallyCompose(fn)** | Keeps value | Calls fn returning CompletionStage<T> | Asynchronous fallback |
| **thenApply(fn)** | Transforms T to U | Skips fn, propagates error path | Success value processing |
| **thenCompose(fn)** | Chains next async task | Skips fn, propagates error path | Success-path composition |

They can be combined at specific business boundaries:

~~~java
CompletableFuture<String> result =
        fetch()
                .whenComplete((value, error) ->
                        recordMetric(error))
                .exceptionally(error -> "cached")
                .thenApply(String::strip);
~~~

This example assumes **fetch()** and **recordMetric(...)** exist. It forms an **observe → recover → transform** pipeline. If the goal is "callers must know the system failed," omit the fallback at this layer and let the error propagate upward.

## 10. Classify errors before retrying or falling back

Not all errors are handled the same way.

| Situation type | Handling to consider |
|---|---|
| Invalid input data | Return a structured error; usually do not retry the same input |
| Transient connection error | Bounded retry with backoff and deadline |
| Quota exhausted or overload rejection | Backpressure; handle according to service policy |
| Timeout | Verify actual state; consider stopping wait, stopping task, or fallback |
| **CancellationException** | Typically honor cancellation intent; do not blindly convert to success |
| **NullPointerException** from a bug | Fix the bug; do not mask with a generic fallback |
| Severe environment error | Do not turn every `Error` into a normal business result |

A handler like:

~~~java
future.exceptionally(error -> "default");
~~~

can turn even a **cancellation** path into success unless filtered by condition. When a caller explicitly requested cancellation, that behavior is often wrong.

**Do not classify errors solely by message text.** Rely on exception types, cause chains, stable error codes, and the called service's contract.

## 11. Waiting timeout: get(timeout, unit)

**Future.get(timeout, unit)** bounds how long **the calling thread waits for a result**. It does not complete or cancel the future itself.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CompletableFuture<String> pending = new CompletableFuture<>();

try {
    pending.get(50, TimeUnit.MILLISECONDS);
} catch (TimeoutException exception) {
    System.out.println("Caller stopped waiting");
}

System.out.println(pending.isDone()); // false
~~~

This future has not been completed by anyone, so a timed wait expires. After **TimeoutException** from **get(timeout)**, the future remains incomplete.

Besides `TimeoutException`, **get(timeout)** may throw **InterruptedException**, **ExecutionException**, or **CancellationException** depending on circumstances.

**Conclusion:** a timeout at the wait point is a caller policy, not an order to halt the work.

## 12. orTimeout(): completing the CompletableFuture itself with an error

**CompletableFuture.orTimeout(timeout, unit)** arranges to complete **the target future itself** with **TimeoutException** if it is still incomplete when the deadline expires.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CompletableFuture<String> pending = new CompletableFuture<>();

CompletableFuture<String> timed =
        pending.orTimeout(50, TimeUnit.MILLISECONDS);

System.out.println(timed == pending); // true

try {
    timed.join();
} catch (CompletionException exception) {
    System.out.println(
            exception.getCause() instanceof TimeoutException); // true
}
~~~

Consequences:

- If the source completes before the deadline, the source result is preserved.
- If the timeout wins, the future completes exceptionally.
- **orTimeout() returns the same CompletableFuture instance**, not an independent future.
- Dependent stages can receive the timeout error path.
- **The underlying running task is not automatically interrupted or stopped** just because the future timed out.

### When using a shared future

~~~java
CompletableFuture<String> shared = fetchShared();

shared.orTimeout(1, TimeUnit.SECONDS);
~~~

If **shared** is used by multiple callers, a timeout set by caller A can affect caller B. When callers have separate timeouts, create separate result boundaries; even then, a dependent stage or copied completion **does not automatically stop the source work** upon expiration.

## 13. completeOnTimeout(): completing with a fallback

**completeOnTimeout(value, timeout, unit)** supplies a **fallback success value** if the future has not completed by the deadline.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> pending = new CompletableFuture<>();

pending.completeOnTimeout(
        "temporarily unavailable",
        50,
        TimeUnit.MILLISECONDS
);

System.out.println(pending.join()); // temporarily unavailable
~~~

This method also returns **the same source future**.

| Mechanism | On expiration | Mutates future state? | Stops background task? |
|---|---|---|---|
| **get(timeout, unit)** | Caller receives TimeoutException | No | No |
| **orTimeout(...)** | Future completes exceptionally with TimeoutException | Yes | No |
| **completeOnTimeout(...)** | Future completes normally with fallback | Yes | No |

Choose **completeOnTimeout()** when a replacement value is valid under the contract. For payments, order creation, or writes with side effects, timing out does not mean "definitely not executed" or "safe to treat as default success."

## 14. Timeout does not mean work has stopped

Consider an outgoing request:

~~~text
Background task: calling external system ----------> may still be running
                   |
                   +-- After 500 ms: CompletableFuture times out
                   |
Caller: stops waiting and returns fallback response
~~~

The background task may continue writing data, sending emails, or completing a transaction after the caller has moved on.

Design consequences:

1. Retrying after a timeout can cause **duplicate side effects**.
2. Timeouts at the `CompletableFuture` layer do not replace socket, HTTP client, or driver timeouts.
3. Resource ownership and closing authority must be clearly defined.
4. For critical operations, use an **idempotency key**, request state, or actual outcome verification before retrying.
5. When a callback is no longer needed, you may skip processing its result, but ignoring a result **differs** from stopping already-started work.

Never use **isCompletedExceptionally()** on a future to infer that an external transaction rolled back.

## 15. Future.cancel(...) and CompletableFuture.cancel(...)

**Future.cancel(boolean mayInterruptIfRunning)** expresses a cancellation request under the `Future` contract. For futures returned by **ExecutorService.submit(...)**, **cancel(true)** may request interrupting the thread executing the task if it is running; even then, immediate termination is not guaranteed.

**CompletableFuture.cancel(mayInterruptIfRunning)** differs crucially: the boolean parameter **is not used to control interruption** of the computation. It completes the future in a cancelled state with **CancellationException** if not already completed otherwise.

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> pending = new CompletableFuture<>();

boolean cancelled = pending.cancel(true);

System.out.println(cancelled);             // true
System.out.println(pending.isCancelled()); // true
System.out.println(pending.isDone());      // true

try {
    pending.join();
} catch (CancellationException exception) {
    System.out.println("Future cancelled");
}
~~~

The result **cancelled=true** describes the future's state; **it does not prove a background thread was interrupted**.

| Aspect | Executor-submitted Future (implementation-dependent) | CompletableFuture |
|---|---|---|
| **cancel(false)** | Cancels without requesting thread interrupt | Completes with cancellation |
| **cancel(true)** | May request interrupt if task is running | Boolean does not control interruption |
| Guarantees immediate task stop? | No | No |
| Caller reading cancelled future | Typically receives CancellationException | Receives CancellationException |
| To truly stop work | Task must cooperate with signal | Needs an external cancellation mechanism outside the future |

Do not generalize one library's or framework's cancellation behavior as a universal rule for every `Future`.

## 16. Cancellation across stages does not propagate fully in both directions

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> source = new CompletableFuture<>();

CompletableFuture<Integer> dependent =
        source.thenApply(String::length);

source.cancel(false);
~~~

When `source` is cancelled, **thenApply(String::length)** does not run its value transformation. The dependent stage completes exceptionally along `source`'s cancellation path. Calling **dependent.join()** may represent the failure as a **CompletionException** wrapping **CancellationException** as its cause:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;

try {
    dependent.join();
} catch (CompletionException exception) {
    System.out.println(
            exception.getCause() instanceof CancellationException);
    // true
}
~~~

**Cancelling the dependent does not automatically cancel the source.** Likewise, cancelling an aggregate future does not automatically cancel all component tasks.

If you need to cancel a group of tasks, retain handles to each genuinely cancellable task and establish a cancellation policy across the pipeline.

### Respecting cancellation during error recovery

~~~java
CompletableFuture<String> recovered =
        source.exceptionally(error -> "fallback");
~~~

Such a broad handler can mask cancellation intent by producing a normal success value. If cancellation must reach the caller, classify the cause and preserve the cancellation path instead of returning an unconditional fallback.

## 17. InterruptedException and cooperative cancellation

Certain waiting operations such as **Thread.sleep()**, **BlockingQueue.take()**, or **Future.get()** can throw **InterruptedException** when the thread is interrupted.

Example with an executor-created `Future`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<?> task = executor.submit(() -> {
        try {
            Thread.sleep(10_000);
            System.out.println("Completed normally");
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            System.out.println("Cancellation signal observed");
        }
    });

    task.cancel(true);
}
~~~

If the task has started and is waiting inside **sleep()**, the interrupt request can cause `sleep` to throw `InterruptedException`. If cancellation happens before the task starts, the task body may not run at all; log order and line count are non-deterministic.

Pattern when `InterruptedException` cannot be propagated directly:

~~~java
try {
    performBlockingOperation();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    return;
}
~~~

The snippet assumes **performBlockingOperation()** declares `InterruptedException`. Whenever **throws InterruptedException** can be declared, propagating the exception to the caller is usually clearer.

**Never swallow InterruptedException** in an infinite loop: doing so can prevent the system from shutting down cleanly.

## 18. When work does not cooperate with interruption

A CPU-bound loop or an I/O call that ignores interruption can continue running even after a `Future` has been cancelled.

~~~java
static long calculateUntilInterrupted() {
    long sum = 0;

    while (!Thread.currentThread().isInterrupted()) {
        sum++;
    }

    return sum;
}
~~~

This example only illustrates checking the interrupt flag. In real programs, loops need an actual computational goal and termination condition; avoid busy loops just to wait for signals.

**Thread.interrupted()** reads and clears the current thread's interrupt flag, whereas **Thread.currentThread().isInterrupted()** checks it without clearing it.

For I/O, choose APIs offering **connection timeouts**, **read timeouts**, or explicit resource-closing methods. Interruption is a useful mechanism, not a substitute for external system contracts.

## 19. Resource cleanup and executor ownership

If a task opens a stream or connection, the task itself or the owning component must close that resource per contract.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

static CompletableFuture<String> loadFile(
        Path path, Executor executor) {

    return CompletableFuture.supplyAsync(() -> {
        try {
            return Files.readString(path);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }
    }, executor);
}
~~~

**Files.readString(...)** manages its file-reading resource internally per contract. When opening a **BufferedReader** or stream yourself, use **try-with-resources inside the task**.

**Cancelling the returned CompletableFuture does not prove file reading has stopped.** Stopping I/O requires relying on mechanisms supported by the actual task and resource.

### Avoid closing an executor inside a method that returns a future

~~~java
static CompletableFuture<String> startWork() {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        return CompletableFuture.supplyAsync(
                () -> slowOperation(), executor);
    }
}
~~~

This example assumes **slowOperation()** exists. This structure defeats immediate return: **ExecutorService.close() waits for tasks to finish** before leaving the `try-with-resources` block. For async APIs, manage the executor at the service level or in a component whose lifetime outlives a single call.

Closing resources after a timeout requires a clear policy for tasks still using them; closing a connection borrowed from another component without ownership can also cause errors.

## 20. Bounded retry, backoff, and idempotency

**Retry means creating a new execution attempt**, not attaching a fallback callback onto the already-failed future.

~~~java
CompletableFuture<String> failed =
        CompletableFuture.failedFuture(
                new IllegalStateException("unavailable"));

CompletableFuture<String> fallback =
        failed.exceptionally(error -> "cached");
~~~

**fallback** returns a substitute value; **it does not rerun the failed task**.

Retries should include:

- **Maximum attempt limits** and an overall deadline.
- **Error classification** to avoid retrying invalid inputs.
- **Backoff**, potentially with jitter when many callers retry concurrently.
- **Idempotency** for operations with side effects.
- **Cancellation checks** to stop scheduling new attempts once the caller abandons the request.
- **Concurrency limits** so retries do not amplify overload.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;

Executor delayed =
        CompletableFuture.delayedExecutor(100, TimeUnit.MILLISECONDS);

CompletableFuture<String> later =
        CompletableFuture.supplyAsync(() -> "next-attempt", delayed);
~~~

**delayedExecutor(...)** only delays scheduling the start of a task; it does not decide when to retry, manage deadlines, or cancel previous attempts.

In particular, a timeout on a write request **does not prove the earlier write never executed**. Retries require status verification or idempotency keys to avoid duplicate records.

## 21. allOf(), anyOf(), and multiple concurrent tasks

**CompletableFuture.allOf(...)** creates an aggregate stage completing once all component futures complete. If any component fails, the aggregate stage completes exceptionally per contract.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> first =
        CompletableFuture.completedFuture("A");

CompletableFuture<String> second =
        CompletableFuture.completedFuture("B");

CompletableFuture<Void> all =
        CompletableFuture.allOf(first, second);

all.join();
System.out.println(first.join() + second.join()); // AB
~~~

**allOf()** returns **CompletableFuture<Void>** and does not construct a result list itself. Once the aggregate succeeds, component futures can be read afterward.

**anyOf(...)** completes with **the first future to complete**, whether success or error. It **does not** automatically skip errors to find the first success.

~~~java
CompletableFuture<Object> earliest =
        CompletableFuture.anyOf(first, second);
~~~

If a timeout is attached to the aggregate stage:

~~~java
CompletableFuture<Void> combined =
        CompletableFuture.allOf(first, second);

combined.orTimeout(1, TimeUnit.SECONDS);
~~~

Timing out `combined` **does not automatically cancel component tasks**. Those tasks can still run and produce side effects. For multi-branch workloads, define when to discard results, how to request branch cancellation, and how to release resources.

## 22. Overall deadlines and load limits

Suppose a request has a 2-second deadline:

~~~text
Caller deadline: 2 seconds
       |
       +-- Check cache
       |
       +-- Call service A
       |
       +-- If needed, call service B
       |
       +-- Aggregate results
~~~

If each step waits 2 full seconds on its own, total elapsed time can exceed the caller's deadline. Propagate **remaining time** or a shared deadline across steps.

**System.nanoTime()** is suitable for measuring **elapsed durations** on a monotonic clock, not as a calendar timestamp. When converting a deadline into an API timeout, recalculate the remaining budget and handle already-expired cases.

### Timeouts do not replace backpressure

Even if every `CompletableFuture` has **orTimeout(...)**, background tasks may continue running after callers abandon their results. Under rapidly increasing task volume, result-side timeouts may fail to reduce load on external systems.

Combine:

- **Concurrency limits**, such as via `Semaphore` or bounded connection pools.
- **Bounded queues** or rejection policies.
- **I/O-layer timeouts** (network, database, HTTP client).
- **Cooperative cancellation** and cleanup.
- **Request deadlines**.
- **Metrics** for successes, failures, timeouts, cancellations, and tasks still running post-timeout.

Virtual threads reduce waiting costs, yet **they do not make external resources like sockets, database connections, or rate limits infinite**.

## 23. Standalone comprehensive example

Save the program below as **AsyncFailureDemo.java**. The example uses incomplete futures instead of long-sleeping tasks to simulate timeouts with deterministic output independent of background thread timing.

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class AsyncFailureDemo {
    private AsyncFailureDemo() {}

    public static void main(String[] args) throws Exception {
        // 1. Recover when source fails.
        CompletableFuture<String> recovered =
                CompletableFuture.<String>failedFuture(
                                new IllegalStateException("service down"))
                        .thenApply(String::toUpperCase)
                        .exceptionally(error -> "cached");

        System.out.println("recovered=" + recovered.join());

        // 2. handle() maps error to a different result type.
        CompletableFuture<Integer> handled =
                CompletableFuture.<String>failedFuture(
                                new IllegalArgumentException("bad input"))
                        .handle((value, error) ->
                                error == null ? value.length() : 0);

        System.out.println("handled=" + handled.join());

        // 3. whenComplete() observes and preserves initial value.
        CompletableFuture<String> observed =
                CompletableFuture.completedFuture("OK")
                        .whenComplete((value, error) ->
                                System.out.println("observed=" + value));

        System.out.println("result=" + observed.join());

        // 4. Recover using another future.
        CompletableFuture<String> backup =
                CompletableFuture.<String>failedFuture(
                                new IllegalStateException("remote down"))
                        .exceptionallyCompose(error ->
                                CompletableFuture.completedFuture("local"));

        System.out.println("backup=" + backup.join());

        // 5. Timeout on get() does not complete the future.
        CompletableFuture<String> waiting = new CompletableFuture<>();

        try {
            waiting.get(20, TimeUnit.MILLISECONDS);
        } catch (TimeoutException exception) {
            System.out.println("get timeout, done=" + waiting.isDone());
        }

        // 6. orTimeout() completes the future itself with TimeoutException.
        CompletableFuture<String> timed = new CompletableFuture<>();
        boolean sameInstance =
                timed.orTimeout(20, TimeUnit.MILLISECONDS) == timed;

        System.out.println("same-instance=" + sameInstance);

        try {
            timed.join();
        } catch (CompletionException exception) {
            System.out.println("orTimeout="
                    + (exception.getCause() instanceof TimeoutException));
        }

        // 7. completeOnTimeout() supplies a fallback value.
        CompletableFuture<String> fallback = new CompletableFuture<>();

        fallback.completeOnTimeout(
                "default", 20, TimeUnit.MILLISECONDS);

        System.out.println("completeOnTimeout=" + fallback.join());

        // 8. Cancel source and observe dependent stage.
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
                source.thenApply(String::length);

        System.out.println("cancelled=" + source.cancel(true));

        try {
            source.join();
        } catch (CancellationException exception) {
            System.out.println("source cancelled");
        }

        try {
            dependent.join();
        } catch (CompletionException exception) {
            System.out.println("dependent-cause-is-cancellation="
                    + (exception.getCause()
                            instanceof CancellationException));
        }
    }
}
~~~

Expected output:

~~~text
recovered=cached
handled=0
observed=OK
result=OK
backup=local
get timeout, done=false
same-instance=true
orTimeout=true
completeOnTimeout=default
cancelled=true
source cancelled
dependent-cause-is-cancellation=true
~~~

Explanation:

1. **thenApply(...)** is skipped when the source fails; **exceptionally(...)** provides the fallback.
2. **handle(...)** can convert an error into a success value of another type.
3. **whenComplete(...)** only observes without altering the success value.
4. **exceptionallyCompose(...)** supplies a separate recovery stage.
5. **get(timeout)** expires, yet the source future remains incomplete.
6. **orTimeout()** and **completeOnTimeout()** mutate **the future itself** if the timeout wins.
7. **cancel(true)** marks `source` as cancelled without proving any background task was interrupted.
8. The dependent stage skips its success function and inherits exceptional completion from `source`.

The example involves no network or database calls. Real systems must add I/O timeouts, task execution management, error observability, and contract-driven side-effect handling.

## 24. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| **exceptionally(error -> null)** for all errors | Failures are masked; `null` breaks later stages | Use meaningful fallbacks or a `Result` type |
| Using **whenComplete()** to recover | Does not convert failures to successes | Use `exceptionally`/`handle`/`exceptionallyCompose` |
| Logging only the exception message | Loses cause chain and stack trace | Preserve the `Throwable` and cause chain |
| Assuming **get(timeout)** stops the task | Caller stops waiting while task continues | Use dedicated cancellation/I/O timeouts |
| Applying **orTimeout()** to a shared future | One caller can trigger timeout for others | Create separate completion boundaries |
| Using **completeOnTimeout()** for operations needing exact confirmation | Turns "unknown outcome" into a fake success | Design explicit unknown/pending states |
| Assuming **CompletableFuture.cancel(true)** interrupts threads | Boolean is ignored for interruption in `CompletableFuture` | Manage execution `Future` handles or cancellation tokens |
| Assuming cancelling a dependent stage cancels the source | No automatic bidirectional propagation | Manage lifecycles across the whole task group |
| Retrying immediately after a write timeout | Side effects may duplicate | Use idempotency and status checks |
| Swallowing `InterruptedException` | Tasks fail to stop promptly | Propagate or restore interrupt flag |
| Using virtual threads to fix data races | Thread kind does not change data safety | Use proper synchronization and concurrent structures |
| Closing executor inside a future-returning method | **close()** may wait for tasks, breaking asynchrony | Manage executors at the service level |
| Running long blocking I/O in non-Async callbacks | Stalls the stage-completing thread | Offload heavy work to an appropriate executor |
| Using **Thread.sleep()** to wait for completion | Does not prove work finished | Use `Future.get`/`join`/latches |
| Ignoring executor task rejection errors | Callbacks/tasks never get scheduled | Handle rejections and shutdown lifecycle |

## 25. Checklist for Java 27 asynchronous APIs

Before exposing a method returning **CompletableFuture<T>** or using it in a pipeline, verify:

- Are success outcomes clearly specified? Is `null` valid?
- Are errors classified into **recoverable**, **non-recoverable**, and **cancellation**?
- Are **exceptionally()**, **handle()**, **whenComplete()**, and **exceptionallyCompose()** chosen for their intended roles?
- Do callbacks preserve cause chains and diagnostic context?
- Does timeout limit **caller wait time** or **future completion state**?
- Could a timeout accidentally be applied to a **shared future** across multiple callers?
- After a timeout, can background tasks and side effects continue running?
- If real task stopping is required, is there an **execution `Future`**, cancellation token, interrupt, or appropriate I/O API?
- Do tasks check cancellation signals, release resources, and honor `InterruptedException`?
- Do retries have **bounds, backoff, deadlines, and idempotency**?
- Are `allOf`/`anyOf` used with accurate semantics without assuming automatic child cancellation?
- Are concurrency and backlogs bounded, even when using virtual threads?
- Which executor runs tasks and callbacks; who owns and closes it?
- Are corresponding timeouts configured at the HTTP/database/file I/O layer?
- Have success, failure, timeout, cancellation, retry, and shutdown paths been tested?

## Conclusion

In Java 27, **error handling**, **timeouts**, and **cancellation** are three distinct mechanisms. **exceptionally()** supplies a recovery value, **handle()** processes both paths, **whenComplete()** observes, and **exceptionallyCompose()** allows fallback via another asynchronous task.

**get(timeout)** limits only wait duration. **orTimeout()** and **completeOnTimeout()** can complete the `CompletableFuture` itself after a deadline, yet **do not guarantee stopping running work**. Crucially, **CompletableFuture.cancel(true)** does not send an interrupt to the task thread based on the boolean parameter.

A reliable asynchronous system combines **deadlines, real I/O-layer timeouts, cooperative cancellation, resource management, load limits, safe retries, and error observability**. The state of a `CompletableFuture` is not final proof of which side effects did or did not occur in external systems.
