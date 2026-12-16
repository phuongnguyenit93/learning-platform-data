# Error Propagation, Timeouts, and Cancellation of Asynchronous Work

When a task runs asynchronously, calling the function can return **before the actual work finishes**. Instead of receiving a result immediately, the caller receives an object representing a future result such as `Future<T>` or `CompletableFuture<T>`. This enables concurrent processing, yet introduces three mandatory questions:

1. **If the task fails, where does the error go?** Is it propagated to subsequent steps, recovered, or silently lost?
2. **If the caller cannot wait forever, what does a timeout mean?** Merely stopping waiting, or actually stopping the task?
3. **If the user no longer needs the result, who requests cancellation, and who confirms resources have been released?**

In the **Concurrency and Parallelism** chapter of the **`FUNCTIONAL_PROGRAMMING`** module, we examine these questions through Java's language model. Thinking in **pure functions**, **immutable data**, **step composition**, and **isolating side effects** makes errors easier to propagate and reason about. Yet an asynchronous `map` or `flatMap` does not automatically manage thread lifecycles, transactions, sockets, or subtasks. That part still requires an explicit contract.

Primary examples use **Java 17** with `ExecutorService`, `Future`, and `CompletableFuture`. Code illustrates an application calling data-fetching services and does not replace timeout/cancellation mechanisms specific to HTTP clients, JDBC, or message brokers.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **normal completion**, **exceptional completion**, **timeout**, **cancellation request**, and **actual task termination**.
- Understand how `Future.get` and `CompletableFuture.join` represent and propagate exceptions.
- Compose work with `thenApply`, `thenCompose`, and `thenCombine` without swallowing errors.
- Choose rightly among `exceptionally`, `handle`, and `whenComplete`, handling errors at boundaries.
- Use `get(timeout, unit)`, `orTimeout`, `completeOnTimeout`, and **overall deadlines** without confusing ending a wait with ending a task.
- Explain the limits of `Future.cancel(true)` and `CompletableFuture.cancel(true)`, as well as the role of `Thread.interrupt()`.
- Analyze `allOf`/`anyOf` when a branch fails or stalls, organizing cleanup for remaining branches.
- Test error paths, deadlines, and cancellation without leaning heavily on sleep durations or random thread schedules.

## 2. State Model: The Future of a Computation

An asynchronous result can be viewed as states:

```mermaid
flowchart TD
    A["Pending / running"] --> B["Normal completion: T"]
    A --> C["Exceptional completion"]
    A --> D["Marked canceled"]
    A --> E["Wait timeout on caller side"]
    E --> F["Task may still be running"]
    E --> G["Caller requests cancel"]
    G --> D
```

The diagram stresses that **a wait call timing out is not necessarily the task's terminal state**. For instance, `Future.get(100, MILLISECONDS)` can throw `TimeoutException` while the task keeps running and later finishes successfully.

Three concepts to name precisely:

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Exceptional completion** | Represents a result completed with an exception | Does not mean all side effects were undone |
| **Wait timeout** | Caller waited past its budget | Does not prove the worker stopped |
| **Cancellation** | A signal/flag that the work is no longer needed | Does not guarantee the worker exited or closed resources |

A task might also return a **fallback result** upon timeout. In that case, the result object completes normally even while background work keeps running. Both lifecycles must be managed: **the result observed by the caller** and **the underlying executing work/resources**.

## 3. `Future` and `CompletableFuture`: Similarities and Differences

`Future<T>` describes a computation that may complete in the future. `ExecutorService.submit` typically returns a `Future`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newFixedThreadPool(2);

try {
    Future<Integer> result = executor.submit(() -> 21 * 2);
    System.out.println(result.get()); // 42
} finally {
    executor.shutdownNow();
}
```

`Future.get()` **blocks the calling thread** until the result is ready, the waiting thread is interrupted, or the computation fails/cancels. Plain `Future` lacks convenient composition methods to chain transformations.

`CompletableFuture<T>` implements `Future<T>` and `CompletionStage<T>`, adding composition methods:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> answer =
        CompletableFuture.completedFuture(21)
                .thenApply(value -> value * 2);

System.out.println(answer.join()); // 42
```

Here `thenApply` accepts a function `T → R`. Think of it as `map` over a future result: if the previous step succeeds, apply the function to produce a new value; if the previous step fails, the error propagates instead of running the normal transformation.

However, `CompletableFuture` **is not a fully controllable task handle**. It is primarily a **completion representation**. Work may be submitted to a separate executor; completing, timing out, or canceling a `CompletableFuture` does not guarantee the physical task has halted.

### 3.1. Result Handle and Actual Task Are Two Entities

```text
Thread/Executor running work    ───► value T or error
          │                                │
          │                                ▼
          │                        CompletableFuture<T>
          │                                │
          │                                ▼
          └─ may still run           Caller observes
             after future            success /
             times out/cancels       error / fallback
```

In I/O systems, there are also lifecycles for **HTTP requests**, **database queries**, **transactions**, **sockets**, and subtasks. Never assume they terminate merely because a `CompletableFuture` finishes.

## 4. Exceptions Inside Async Tasks Do Not Jump Directly to the Call Site

Example of a throwing `Callable`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

ExecutorService pool = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = pool.submit(() -> {
        throw new IllegalArgumentException("Invalid input");
    });

    try {
        future.get();
    } catch (ExecutionException failure) {
        System.out.println(failure.getCause().getMessage());
        // Invalid input
    }
} finally {
    pool.shutdownNow();
}
```

Exceptions thrown **on a worker thread** are captured in the async result. The caller sees them upon calling `get()`, typically wrapped in `ExecutionException`, with the cause inside `getCause()`.

Putting `try/catch` around the **submission call** is not enough to catch errors occurring **later**:

```java
try {
    Future<Integer> future = pool.submit(() -> riskyOperation());
    // Without get() or managing the result, worker errors
    // are not automatically thrown at the submit() line itself.
} catch (IllegalArgumentException ex) {
    // Cannot assume this catches errors happening inside the worker.
}
```

This illustrates the pattern with app-provided `pool` and `riskyOperation`. `submit` can still throw **immediately upon submission**, e.g., `RejectedExecutionException` if the executor rejects the task. Distinguish **submission errors** from **execution errors**.

## 5. `get`, `join`, and Exception Shapes

Java provides several ways to observe results with different error contracts:

| Method | Waits for Result? | When Task Fails | When Canceled | When Timed Out |
| --- | --- | --- | --- | --- |
| `Future.get()` | Yes, indefinitely | `ExecutionException` wrapping cause | `CancellationException` | No timeout |
| `Future.get(timeout, unit)` | Yes, up to specified time | `ExecutionException` | `CancellationException` | `TimeoutException` |
| `CompletableFuture.join()` | Yes, indefinitely | `CompletionException` typically wrapping cause | `CancellationException` when the future itself was canceled | No built-in timeout |
| `CompletableFuture.get()` | Yes | `ExecutionException` | `CancellationException` | No built-in timeout |

`get()` declares checked exceptions `InterruptedException` and `ExecutionException`. `join()` mainly throws unchecked `CompletionException`; this is convenient in some pipelines, yet **does not mean errors have been handled**.

Example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<Integer> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new NumberFormatException("Not a number");
        });

try {
    failed.join();
} catch (CompletionException error) {
    System.out.println(error.getCause() instanceof NumberFormatException);
    // true
}
```

Points to remember:

- `join` **does not** swallow errors or turn them into `Optional.empty()`.
- On a directly canceled `CompletableFuture`, `join` may throw `CancellationException` directly rather than wrapping in `CompletionException`.
- A stage **depending on a canceled stage** may complete exceptionally with `CompletionException` whose cause is `CancellationException`; do not assume `dependent.isCancelled()` is definitely `true`.
- When reporting errors to HTTP or UI, **classify causes** at an appropriate boundary; never expose raw stack traces or sensitive details to end users.

### 5.1. Deliberate Exception Unwrapping

When classifying errors, a helper can unwrap `CompletionException` and `ExecutionException`:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable unwrap(Throwable error) {
    Throwable current = error;

    while ((current instanceof CompletionException ||
            current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }

    return current;
}
```

This illustrative helper belongs inside a class. Never **unwrap every `Throwable.getCause()` unconditionally**, because business exceptions sometimes wrap causes while the outer error type itself carries meaningful domain semantics to preserve.

## 6. Error Propagation Through `thenApply` and `thenCompose` Chains

Consider the pipeline:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> number =
        CompletableFuture.supplyAsync(() -> "not-an-int")
                .thenApply(Integer::parseInt)
                .thenApply(value -> value * 2);
```

`Integer.parseInt` throws `NumberFormatException`. Because stage two does not complete normally, `value -> value * 2` **does not run**. The final result is an exceptionally completed future.

```mermaid
flowchart LR
    A["supplyAsync → String"] --> B["thenApply: parseInt"]
    B -->|Success| C["thenApply: × 2"]
    B -->|NumberFormatException| D["Result chain completes exceptionally"]
    C --> E["Integer result"]
```

This is `CompletionStage`'s **default error propagation**. Normal computation steps do not manually check prior stages for errors. Still, **when and where to turn errors into responses or fallbacks** remains an application design decision.

### 6.1. `thenApply` vs. `thenCompose`

`thenApply` maps `T` to `U`:

```java
CompletableFuture<Integer> length =
        CompletableFuture.completedFuture("functional")
                .thenApply(String::length);
```

If the transform returns a future, `thenApply` creates a **nested future**:

```java
CompletableFuture<CompletableFuture<Integer>> nested =
        CompletableFuture.completedFuture("functional")
                .thenApply(text ->
                        CompletableFuture.supplyAsync(text::length)
                );
```

`thenCompose` flattens into **one result future**:

```java
CompletableFuture<Integer> flat =
        CompletableFuture.completedFuture("functional")
                .thenCompose(text ->
                        CompletableFuture.supplyAsync(text::length)
                );
```

Like `map` vs. `flatMap`, `thenCompose` avoids carrying `CompletableFuture<CompletableFuture<U>>` across layers.

Do not equate it completely with an ideal Monad: Java callbacks can throw exceptions, cause side effects, return `null` where the API requires a valid `CompletionStage`, and depend on executor timing. Respect actual Java contracts when reasoning with composition laws.

### 6.2. `thenCombine` When Both Branches Must Succeed

`thenCombine` runs the normal combiner only when **both branches** succeed:

```java
CompletableFuture<Integer> price =
        CompletableFuture.completedFuture(100_000);

CompletableFuture<Integer> shipping =
        CompletableFuture.completedFuture(30_000);

CompletableFuture<Integer> total =
        price.thenCombine(shipping, Integer::sum);

System.out.println(total.join()); // 130000
```

If either branch completes exceptionally, the combined result completes exceptionally too; `Integer::sum` is not called on the success path. **Do not infer** that the other branch was canceled or stopped. Cancellation, retries, and cleanup must be managed separately.

## 7. Observe, Recover, or Map Errors to Values?

Three frequently confused methods are `whenComplete`, `exceptionally`, and `handle`.

| Method | Runs on Success? | Runs on Failure? | Return Type Shape | When to Use |
| --- | --- | --- | --- | --- |
| `whenComplete((value, error) -> ...)` | Yes | Yes | Preserves original result/error if observer callback does not throw | Lightweight metrics/logging/cleanup |
| `exceptionally(error -> fallback)` | No | Yes | Same result type; can **recover** to success | Policy-approved fallbacks |
| `handle((value, error) -> result)` | Yes | Yes | Can change type; **maps** both value and error | Translating into business outcomes |

### 7.1. `whenComplete` Observes, Does Not Automatically Recover

```java
CompletableFuture<Integer> observed = number.whenComplete(
        (value, error) -> {
            if (error != null) {
                System.err.println("Failed: " + unwrap(error));
            }
        }
);

// If number failed, observed remains failed.
// observed.join() will not automatically return 0.
```

This observer callback has the side effect of writing to stderr. If `whenComplete`'s own callback throws, completion behavior can also be affected per contract; never treat logging as "guaranteed never to fail."

### 7.2. `exceptionally` Returns a Fallback and Can Mask Errors

```java
CompletableFuture<Integer> recovered = number.exceptionally(
        error -> 0
);

System.out.println(recovered.join()); // 0
```

This is **recovery**: downstream consumers only seeing `0` can no longer tell parsing failed. This fits only when `0` is a business-approved fallback.

What to avoid:

```java
// Dangerous in payment applications:
// .exceptionally(error -> PaymentResult.success())
```

That turns every failure — timeouts, network errors, bad data, and bugs — into "success." Unless business rules explicitly permit it, let errors propagate or map them into **a clearly typed error outcome**.

### 7.3. `handle` Maps Errors Into Business Domain Outcomes

Java 17 supports `sealed interface`, allowing explicit outcome modeling:

```java
sealed interface QuoteOutcome
        permits QuoteReady, QuoteUnavailable {}

record QuoteReady(long amountVnd) implements QuoteOutcome {}

record QuoteUnavailable(String reason) implements QuoteOutcome {}
```

At the boundary:

```java
CompletableFuture<QuoteOutcome> outcome =
        fetchQuoteAsync()
                .<QuoteOutcome>handle((quote, error) -> {
                    if (error == null) {
                        return new QuoteReady(quote.amountVnd());
                    }

                    Throwable cause = unwrap(error);

                    if (cause instanceof java.util.concurrent.TimeoutException) {
                        return new QuoteUnavailable("TIMEOUT");
                    }

                    if (cause instanceof java.util.NoSuchElementException) {
                        return new QuoteUnavailable("NOT_FOUND");
                    }

                    throw new java.util.concurrent.CompletionException(cause);
                });
```

This is a **structural example**: `fetchQuoteAsync()` and `quote` are app-defined, and `unwrap` is from the previous section. Unexpected errors propagate upward instead of accidentally turning into success values.

**Important separation:** `handle` transforms the **result representation** into a value. It does not automatically retry, cancel HTTP requests, or undo database writes.

## 8. `Future.get` Timeout: Stopping Waiting Without Canceling

With `Future`:

```java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Future<String> pending = executor.submit(() -> remoteCall());

try {
    String value = pending.get(200, TimeUnit.MILLISECONDS);
    use(value);
} catch (TimeoutException timeout) {
    // Caller waited over 200 ms.
    // pending may still be running!
}
```

This illustrates usage where `executor`, `remoteCall`, and `use` are app-supplied.

`TimeoutException` only means **`get` did not receive a result within the specified time**. Afterward, the worker can keep running, holding connections or causing side effects. If the result is no longer needed, consider:

- Sending a **cancellation request** via `pending.cancel(true)`.
- Configuring timeouts on the underlying HTTP client, database driver, or I/O operation.
- Designing resource cleanup/closing per task contract.
- Avoiding immediate retries without knowing whether the old task may still write data.

Notably, `Future.get(timeout)` **blocks the calling thread** while waiting. Inside event loops or high-throughput threads, synchronous waiting can defeat async architecture goals.

### 8.1. InterruptedException Is a Different Signal From Timeout

`Future.get()` can throw `InterruptedException` when the **waiting thread** is interrupted. This is neither `TimeoutException` nor necessarily proof the worker canceled.

In code responsible for cleanup, standard handling is:

```java
try {
    return pending.get(200, TimeUnit.MILLISECONDS);
} catch (InterruptedException interrupted) {
    pending.cancel(true);
    Thread.currentThread().interrupt(); // Restore caller's interrupt flag.
    throw interrupted;
}
```

This sits in a method declaring `throws InterruptedException`. Restoring the interrupt flag prevents upper layers from losing the signal. Calling `cancel(true)` requests stopping the task, **not a guarantee it has stopped**.

## 9. `orTimeout` and `completeOnTimeout` on CompletableFuture

`CompletableFuture` provides two convenience methods (Java 9+):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> a = fetchAsync()
        .orTimeout(300, TimeUnit.MILLISECONDS);

CompletableFuture<String> b = fetchAsync()
        .completeOnTimeout("FALLBACK", 300, TimeUnit.MILLISECONDS);
```

Here `fetchAsync()` represents an app function returning `CompletableFuture<String>`.

| Method | If Time Expires Before Completion | Future State | Automatically Stops Background Task? |
| --- | --- | --- | --- |
| `orTimeout(t, unit)` | Completes exceptionally with `TimeoutException` | **Exceptional completion** | **No** |
| `completeOnTimeout(value, t, unit)` | Completes normally with `value` | **Normal completion** | **No** |

Both methods **mutate the target `CompletableFuture` instance and return that same instance**; they do not create an independent timeout copy like adding `thenApply`.

```java
CompletableFuture<String> original = fetchAsync();
CompletableFuture<String> same = original.orTimeout(
        300, TimeUnit.MILLISECONDS
);

System.out.println(original == same); // true
```

This matters if `original` is shared among multiple consumers. Attaching `orTimeout` directly to it can cause **all consumers sharing that future** to observe the timeout, not just one branch wanting a shorter deadline.

### 9.1. Race Between Completion and Timeout

If work finishes before the timeout, the real value or error wins. If the timeout completes the future first, the worker's later result **cannot overwrite the completed state**.

```text
Worker finishes first  → future holds worker's result
Timer completes first  → future holds TIMEOUT or FALLBACK
```

Even after expiration, **the worker may run to completion**. Hence `orTimeout` caps **how long callers wait on the future**, not total execution time of underlying resources.

### 9.2. When Is a Fallback Dangerous?

A fallback works for non-critical features like product recommendations:

```java
CompletableFuture<List<String>> recommendations =
        loadRecommendationsAsync()
                .completeOnTimeout(
                        List.of(),
                        200,
                        TimeUnit.MILLISECONDS
                );
```

Yet in payment confirmation or inventory updates, returning `"SUCCESS"` on timeout **lies about state**: the server may have executed, not executed, or execute late. When an effect's outcome is unknown, use states like **UNKNOWN/PENDING** with reconciliation or idempotency instead of fabricating a definitive success or failure.

## 10. Canceling Work: Canceled Result vs. Stopped Worker

`Future.cancel(boolean mayInterruptIfRunning)` issues a **cancellation request**:

```java
boolean accepted = pending.cancel(true);
```

- If the task has not started and can be canceled, the executor may prevent it from starting.
- If running, `true` permits **interrupting the executing thread** per Future implementation.
- If already done, `cancel` usually changes nothing.
- `cancel` returning `true` does not prove the worker exited its code or released all resources.

Tasks must **cooperate with stop requests**: CPU loops can check interrupt status; `sleep` and some blocking calls throw `InterruptedException`; I/O libraries may provide separate cancel mechanisms or ignore interrupts.

### 10.1. InterruptedException and Cooperative Contracts

```java
import java.util.concurrent.TimeUnit;

static String slowWork() throws InterruptedException {
    for (int i = 0; i < 50; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Cancellation requested");
        }

        TimeUnit.MILLISECONDS.sleep(20);
    }

    return "done";
}
```

This function has **stop points**: checking `isInterrupted()` and calling interrupt-aware `sleep`. After `Future.cancel(true)` sends an interrupt, the task has a chance to exit.

If catching `InterruptedException` inside a worker for logging or cleanup, **propagate the signal** per contract or restore the flag with `Thread.currentThread().interrupt()` if unable to rethrow. Never catch, ignore, and continue side effects silently.

An uncooperative task:

```java
static long expensiveLoop() {
    long result = 0;

    for (long i = 0; i < 500_000_000L; i++) {
        result += i; // Ignores cancellation signals.
    }

    return result;
}
```

Once running, this task can run to completion even though its Future is marked canceled. Do not rely on `cancel(true)` to "force-kill threads."

### 10.2. `CompletableFuture.cancel(true)` Has Different Limits

In `CompletableFuture`, `cancel(boolean)` completes the future exceptionally with `CancellationException`. The `mayInterruptIfRunning` argument **has no interrupting effect on running work** in this implementation, because interrupts are not used to control `CompletableFuture` execution.

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> slowBlockingOperation());

future.cancel(true);

// future.isCancelled() may be true,
// yet the supplier is not guaranteed stopped.
```

Here `slowBlockingOperation()` is a placeholder task. To actually stop execution, retain the **handle of the underlying task**, use the I/O client's cancel API, or pass a **cancellation token** checked by the worker.

Never say "we called `CompletableFuture.cancel(true)`, so the HTTP request was definitely aborted." That conclusion is unfounded.

## 11. Standalone Java 17 Example: Future With Timeout and Cancellation Request

The program below shows all responsibilities together:

- Submit a task via `ExecutorService`.
- Wait for the result within a time budget.
- On timeout, call `Future.cancel(true)`.
- If the waiting thread is interrupted, preserve the interrupt signal.
- At program end, shut down the **owned** executor.

Save as `FutureTimeoutCancellationDemo.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTimeoutCancellationDemo {

    record Quote(String id, long amountVnd) {}

    static Quote readQuote(String id) throws InterruptedException {
        // Simulate multi-step task with cooperative cancellation points.
        for (int step = 0; step < 20; step++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Worker interrupted");
            }

            TimeUnit.MILLISECONDS.sleep(50);
        }

        return new Quote(id, 150_000L);
    }

    static Quote getWithin(
            ExecutorService executor,
            String id,
            Duration timeout
    ) throws InterruptedException, ExecutionException, TimeoutException {
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        Future<Quote> pending =
                executor.submit(() -> readQuote(id));

        try {
            return pending.get(
                    timeout.toNanos(),
                    TimeUnit.NANOSECONDS
            );
        } catch (TimeoutException timeoutError) {
            pending.cancel(true); // Request task stop.
            throw timeoutError;
        } catch (InterruptedException interrupted) {
            pending.cancel(true);
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            try {
                Quote quote = getWithin(
                        pool,
                        "O-101",
                        Duration.ofMillis(100)
                );

                System.out.println("Received: " + quote);
            } catch (TimeoutException timeout) {
                System.out.println("Timed out; cancellation requested");
            }
        } finally {
            pool.shutdownNow(); // Does not guarantee every task stops instantly.
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

Because the simulated task takes roughly one second, a 100 ms call typically hits the timeout branch. **Never build correctness tests relying on threads always running at exact scheduled timestamps**; if a machine pauses or environments vary, event ordering can change.

### 11.1. Why Does the Example Not Close the Pool Inside `getWithin`?

`getWithin` **borrows** the executor from outside. It does not own the pool's lifecycle, so it does not call `shutdown`. `main` **creates** the pool and owns closing it in `finally`.

In server applications, an executor may be managed by the framework/container. Never call `shutdownNow` on a shared pool just because **one HTTP request** expired. Cancel only the tasks created for that request and let the executor's owner manage pool lifecycle.

### 11.2. What Happens If the Worker Does Not Cooperate?

If `readQuote` calls a blocking library ignoring interrupts, `cancel(true)` marks the Future canceled while the thread keeps occupying resources. You also need connection-level timeouts, resource-closing mechanisms, or library-supported cancellation APIs.

Designing **wait budgets** must accompany designing **resource-usage budgets**, preventing overload from piles of caller-timed-out tasks still running in the background.

## 12. Standalone Java 17 Example: CompletableFuture Error Propagation and Timeout

This second example focuses on **composing results** and **classifying errors at the boundary**. It does not assume `orTimeout` interrupts the supplier.

Save as `CompletableFutureBoundaryDemo.java`:

```java
import java.util.NoSuchElementException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CompletableFutureBoundaryDemo {

    record Quote(String id, long amountVnd) {}

    sealed interface QuoteResult
            permits QuoteSuccess, QuoteNotFound, QuoteTimedOut {}

    record QuoteSuccess(Quote quote) implements QuoteResult {}

    record QuoteNotFound(String id) implements QuoteResult {}

    record QuoteTimedOut(String id) implements QuoteResult {}

    static Throwable unwrap(Throwable error) {
        Throwable current = error;

        while ((current instanceof CompletionException ||
                current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }

        return current;
    }

    static CompletableFuture<Quote> loadQuote(
            ExecutorService executor,
            String id
    ) {
        return CompletableFuture.supplyAsync(() -> {
            if ("MISSING".equals(id)) {
                throw new NoSuchElementException("Unknown order: " + id);
            }

            return new Quote(id, 150_000L);
        }, executor);
    }

    static CompletableFuture<QuoteResult> query(
            ExecutorService executor,
            String id
    ) {
        CompletableFuture<Quote> loaded = loadQuote(executor, id);

        // orTimeout mutates 'loaded' state itself if expired.
        return loaded
                .orTimeout(500, TimeUnit.MILLISECONDS)
                .<QuoteResult>handle((quote, error) -> {
                    if (error == null) {
                        return new QuoteSuccess(quote);
                    }

                    Throwable cause = unwrap(error);

                    if (cause instanceof NoSuchElementException) {
                        return new QuoteNotFound(id);
                    }

                    if (cause instanceof TimeoutException) {
                        return new QuoteTimedOut(id);
                    }

                    // Do not mask all errors as "not found".
                    throw new CompletionException(cause);
                });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            QuoteResult found = query(executor, "O-101").join();
            QuoteResult missing = query(executor, "MISSING").join();

            System.out.println(found);
            // QuoteSuccess[quote=Quote[id=O-101, amountVnd=150000]]

            System.out.println(missing);
            // QuoteNotFound[id=MISSING]
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Key takeaways:

1. `loadQuote` models an executor-backed task; in real apps, it could be an HTTP/database adapter with its own timeout.
2. `orTimeout` sets a **wait limit** on `loaded`. On expiration, `TimeoutException` maps to `QuoteTimedOut` in `handle`.
3. `NoSuchElementException` maps to `QuoteNotFound`; that is an **application decision**, not a universal rule that every `NoSuchElementException` means an order is missing.
4. Errors outside those two expected types keep propagating, preventing "fake success" values.
5. `query` returns `CompletableFuture<QuoteResult>`, keeping the API async for callers; `main` calls `join` only at the demo boundary.

The example intentionally omits slow I/O simulation. If a task runs over 500 ms, `QuoteTimedOut` is only the caller-observed outcome; do not assume the supplier stopped.

## 13. Overall Deadline Differs From Per-Hop Timeouts

Suppose an HTTP request has an **800 ms** budget and calls two services:

```text
Request starts
   ├── call A (may take 600 ms)
   └── call B (may take 600 ms)
Total budget: 800 ms from start
```

If processed sequentially giving **800 ms to A** and another **800 ms to B**, total elapsed time can exceed the request budget. Each wait obeys its local timeout while violating the **overall deadline**.

One strategy computes a **fixed deadline** and passes **remaining time** to later steps:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static long remainingNanos(long deadlineNanos)
        throws TimeoutException {
    long remaining = deadlineNanos - System.nanoTime();

    if (remaining <= 0L) {
        throw new TimeoutException("Overall deadline exceeded");
    }

    return remaining;
}
```

When a request begins, store:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(800);
```

After each step, call `remainingNanos(deadline)` instead of **re-granting a fresh 800 ms**.

`System.nanoTime()` suits measuring **elapsed intervals** within one process, rather than wall-clock `currentTimeMillis()` which can jump. The snippet assumes finite budgets small enough not to wrap `nanoTime` unexpectedly. In real libraries, encapsulate deadline math and overflow/clock edge cases under clear contracts.

### 13.1. Two Futures Sharing One Deadline

Sketch for two tasks `a` and `b` submitted roughly simultaneously:

```java
Future<String> a = executor.submit(() -> fetchA());
Future<String> b = executor.submit(() -> fetchB());

long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(800);

try {
    String first = a.get(
            remainingNanos(deadline),
            TimeUnit.NANOSECONDS
    );

    String second = b.get(
            remainingNanos(deadline),
            TimeUnit.NANOSECONDS
    );

    process(first, second);
} finally {
    if (!a.isDone()) a.cancel(true);
    if (!b.isDone()) b.cancel(true);
}
```

Here `executor`, `fetchA`, `fetchB`, and `process` are app-supplied; the enclosing method must declare or handle exceptions thrown by `get`.

**Right idea:** A and B share one deadline. If A burns most of the budget, B only gets the remaining budget. `finally` requests cancellation of unfinished work once results are no longer needed.

**Limitation:** `finally` does not wait for workers to exit, does not close I/O sockets directly, and cannot prevent late side effects.

### 13.2. Multi-Layer Timeouts

A request may require three layers of bounds:

- **End-to-end deadline** of the use case: total time budget for one request.
- **Per-dependency timeouts:** connect timeout, read/response timeout, or query timeout.
- **Cleanup/cancel budget:** budget for releasing resources once results are unneeded.

No single setting replaces all three. An outer `CompletableFuture.orTimeout` cannot substitute for an HTTP client timeout if an outbound request keeps occupying a connection.

## 14. Multiple Tasks: `allOf` and `anyOf` Do Not Cancel Sibling Branches

`CompletableFuture.allOf` creates a future completing when all inputs complete, failing if any input fails:

```java
CompletableFuture<Price> price = loadPriceAsync();
CompletableFuture<Stock> stock = loadStockAsync();

CompletableFuture<Void> both =
        CompletableFuture.allOf(price, stock);
```

This illustrates app-defined `Price`, `Stock`, and loader functions. `allOf` returns `CompletableFuture<Void>`, so reading values requires querying each future:

```java
CompletableFuture<Offer> offer = both.thenApply(ignored ->
        new Offer(price.join(), stock.join())
);
```

Since `thenApply` runs only when `both` succeeds, those `join` calls need no further waiting. However, if one branch fails:

- `both` completes exceptionally per `allOf` contract once all inputs finish.
- **Other branches are not automatically canceled**.
- If branches run costly I/O that shouldn't linger, implement **fail-fast, deadlines, and cancellation at orchestration level** instead of expecting `allOf` to do it.

`CompletableFuture.anyOf` completes when **any single future** completes:

```java
CompletableFuture<Object> firstCompleted =
        CompletableFuture.anyOf(primary, backup);
```

- If the first completed future **fails**, `anyOf` may fail too, even if the other branch later succeeds.
- `anyOf` **does not** mean "first success."
- `anyOf` **does not** automatically cancel losing branches.

If you want **first success**, build logic ignoring failures while hopeful branches remain, defining stop conditions, overall deadlines, and cancellation/resource cleanup. For side-effecting calls, racing two requests "for the fastest answer" can cause **both requests to execute the effect**.

### 14.1. Canceling a Dependent Future Does Not Cancel the Source

`CompletableFuture` builds dependent stages via `thenApply` or `thenCompose`. Canceling the last stage does not automatically cancel upstream stages, HTTP requests, or sibling tasks down the tree.

```java
CompletableFuture<String> source = fetchAsync();
CompletableFuture<Integer> transformed =
        source.thenApply(String::length);

transformed.cancel(true);

// Do not infer source is canceled or the worker stopped.
```

When building multi-branch workflows, track **who owns task handles**, **which branches remain needed**, and **which branches must receive stop signals** when the coordinator aborts.

## 15. Cancellation Tokens and Task Lifecycle Ownership

When the environment does not support safe forced cancellation, a **cancellation token** lets coordinators signal workers to check and exit at safe points.

Minimal example:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    void check() {
        if (cancelled.get()) {
            throw new CancellationException("Cancellation requested");
        }
    }

    boolean isCancelled() {
        return cancelled.get();
    }
}
```

Worker checks between units of work:

```java
static long calculateBatch(
        List<Integer> input,
        CancellationToken token
) {
    long sum = 0L;

    for (int value : input) {
        token.check();
        sum = Math.addExact(sum, value);
    }

    return sum;
}
```

`AtomicBoolean` ensures thread-safe visibility of the signal. Yet this remains a **cooperative mechanism**:

- If a task blocks on non-interruptible I/O, it cannot check the token until I/O returns.
- Tokens do not close sockets, transactions, or executors by themselves.
- If loop work units are huge, cancellation responsiveness can lag.
- If cancellation arrives after an irreversible side effect, tokens cannot undo that effect.

For I/O cancellation, combine tokens with the **library's native cancellation API** and **source timeouts**. Reliable systems distinguish "cancellation requested," "cancellation acknowledged," and "guaranteed no further side effects."

## 16. Functional Core and Imperative Shell in Async Tasks

Functional programming separates **pure data computation** from **world interaction**.

Suppose quoting requires:

```text
HTTP/DB adapter ──► Immutable input prices
                           │
                           ▼
                  Pure quote calculation
                           │
                           ▼
                    Immutable result
                           │
                           ▼
               Send/persist/respond (effect)
```

A pure function:

```java
record PriceLine(long unitPriceVnd, int quantity) {}

static long subtotal(List<PriceLine> lines) {
    return lines.stream()
            .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceVnd(), line.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

If `lines` holds immutable values, this function cares nothing about which worker thread runs it. It tests directly and splits cleanly. Yet a wrapper:

```java
CompletableFuture<Long> total = loadLinesAsync()
        .thenApply(QuoteFunctions::subtotal);
```

still carries **I/O risks** from `loadLinesAsync`. `QuoteFunctions` and `loadLinesAsync` are illustrative APIs; wrapping a calculation in `CompletableFuture` does not turn the whole workflow pure.

### 16.1. Errors as Data vs. Exceptions

When missing data is a valid branch, return `Optional<T>` or an immutable outcome type. When failures are expected distinguishable states, a `sealed interface` works well:

```java
sealed interface LoadOutcome
        permits Loaded, NotFound, TimedOut {}

record Loaded(String value) implements LoadOutcome {}
record NotFound(String key) implements LoadOutcome {}
record TimedOut(String key) implements LoadOutcome {}
```

Yet **unexpected infrastructure failures** should still propagate or be classified separately. Never write `exceptionally(error -> new NotFound(...))` for all `Throwable`s, which disguises connection drops, cancellations, and bugs as "not found."

With typed error results, pure business transformations can compose cleanly **after** adapter boundaries classify failures accurately. That is where Functor/Monad or `Result`/`Either` thinking shines; Java's `CompletableFuture` alone does not define business error semantics.

## 17. Timeouts, Cancellation, and Retries With Side Effects

For **read** operations, retrying transient errors is often safe. For **write/order/payment** operations, a timeout tells nothing about whether the side effect occurred.

Dangerous example:

```text
1. Send CreateOrder O-100 to server.
2. Client waits 300 ms and times out.
3. Server actually created the order, but response was delayed.
4. Client retries with a new CreateOrder request.
5. Two orders / double charges may result.
```

For safe retries, design:

- **Idempotency keys** or write protocols ensuring duplicate requests do not execute twice.
- **Unknown state (UNKNOWN)** upon timeout for side effects.
- **Bounded retries**, backoff/jitter, and rate control.
- **Overall deadline** instead of granting full time budgets per attempt.
- **Cancellation/cleanup** of prior attempts where possible, without assuming cancellation prevents late effects.
- **Status reconciliation** with the target system when business accuracy requires it.

`CompletableFuture.exceptionally` only supplies fallback values or remaps errors; it **does not** implement idempotent retries.

### 17.1. Cancellation Must Have an Owner

Work can stop for many reasons:

- User navigates away or client disconnects.
- API gateway hits its deadline.
- Use case hits a fatal error and no longer needs sibling branches.
- Application is shutting down.

A clear design tracks **which tasks belong to a request**, where stop signals originate, how errors are logged, and where resources close. Never launch subtasks "fire-and-forget" and lose track of them just by dropping `Future` references.

Modern Java releases also explore structured concurrency models binding subtask lifetimes to parent scopes. However, **Java 17 examples here assume no stable `StructuredTaskScope`**, so manage handles and executors explicitly.

## 18. Testing Error Paths, Timeouts, and Cancellation

Concurrency tests break easily if relying on `Thread.sleep(100)` expecting fixed scheduling. Prefer **controllable futures**, synchronization primitives like `CountDownLatch`, and verifying final contracts.

### 18.1. Testing Error Propagation Without Threads

`CompletableFuture.failedFuture` (Java 9+) creates an already-failed result:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean called = new AtomicBoolean(false);

CompletableFuture<Integer> failed =
        CompletableFuture.<String>failedFuture(
                new IllegalArgumentException("bad input")
        ).thenApply(value -> {
            called.set(true);
            return value.length();
        });

try {
    failed.join();
    throw new AssertionError("Expected failure");
} catch (CompletionException error) {
    if (!(error.getCause() instanceof IllegalArgumentException)) {
        throw new AssertionError("Wrong cause", error);
    }
}

if (called.get()) {
    throw new AssertionError("thenApply should not run after failure");
}
```

This tests the **propagation contract**: downstream stages skip the success path on source failure. No sleep, no guessing worker threads.

### 18.2. Testing Error Recovery

```java
CompletableFuture<Integer> recovered =
        CompletableFuture.<Integer>failedFuture(
                new IllegalStateException("unavailable")
        ).exceptionally(error -> 42);

if (recovered.join() != 42) {
    throw new AssertionError("Fallback not applied");
}
```

This proves the fallback applies in the simulated scenario. It **does not** prove returning `42` is the right business policy in production.

### 18.3. Testing Timeout Without Long-Sleeping Tasks

Use an incomplete future:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CompletableFuture<String> neverCompleted =
        new CompletableFuture<>();

neverCompleted.orTimeout(20, TimeUnit.MILLISECONDS);

try {
    neverCompleted.join();
    throw new AssertionError("Expected timeout");
} catch (CompletionException error) {
    if (!(error.getCause() instanceof TimeoutException)) {
        throw new AssertionError("Wrong failure", error);
    }
}
```

This waits briefly for the timer to fire, yet **launches no arbitrary worker task** to simulate slowness. In real test suites, set test-framework timeouts to avoid infinite hangs under overloaded CI or bugs.

### 18.4. Testing Cancellation Requests and Actual Task Cleanup

`Future.isCancelled() == true` only checks **Future status**, not whether the task cleaned up. To verify interruption handling:

1. Use `CountDownLatch` to confirm the task started.
2. Call `Future.cancel(true)`.
3. Have the worker catch `InterruptedException` and mark cleanup in `finally`.
4. Wait on the cleanup signal with a bounded deadline.
5. If testing real I/O, use a cancellation-aware test adapter and verify resources closed.

Avoid tests asserting `CompletableFuture.cancel(true)` interrupts suppliers; that is **not part of its contract**.

## 19. Pragmatic Decision Table

| Need | API/Technique to Consider | Limit to Remember |
| --- | --- | --- |
| Wait for one result with local deadline | `Future.get(timeout, unit)` | Timeout only stops waiting |
| Cap a `CompletableFuture` with timeout failure | `orTimeout` | Completes same future; does not stop worker |
| Return fallback on timeout | `completeOnTimeout` | Can hide ongoing background execution |
| Observe failure without intending recovery | `whenComplete` | Callback itself can still cause side effects/throw |
| Recover with a suitable fallback value | `exceptionally` | Never swallow errors blindly |
| Classify into domain outcomes | `handle` | Does not retry or cancel work |
| Compose two dependent async steps | `thenCompose` | Cancellation does not fully propagate automatically |
| Wait for all branches | `allOf` | Does not cancel siblings when one fails |
| Pick first completed branch | `anyOf` | First finished may be a failure |
| Request stopping an `ExecutorService.submit` task | `Future.cancel(true)` | Best effort; worker must cooperate |
| Mark `CompletableFuture` canceled | `CompletableFuture.cancel` | Does not interrupt supplier |
| Cancel multi-step CPU work | Interrupt/token checked at safe points | Not forced preemption |
| Cancel network/DB work | Client/driver's own timeout/cancel | Depends on infrastructure contract |
| Enforce total cap across steps | Deadline + remaining budget | Do not grant fresh full timeouts per hop |
| Critical writes with retries | Idempotency, outbox/reconciliation | Timeout does not mean write failed |
| Release executor | Pool owner calls shutdown | Never shut down shared pools per request |

## 20. Common Misconceptions

**"`Future.get(timeout)` throwing timeout means the task stopped."** False. `get` only stops waiting; the worker may keep running.

**"`orTimeout` automatically calls `cancel(true)`."** False. It completes the `CompletableFuture` exceptionally with a timeout without forcing underlying task cancellation.

**"`completeOnTimeout` returned fallback, so old I/O definitely stopped."** False. The result representation completed, while background work may continue.

**"`CompletableFuture.cancel(true)` interrupts workers like `FutureTask`."** False. `mayInterruptIfRunning` has no interrupt effect in `CompletableFuture`.

**"`Future.cancel(true)` returning true guarantees no further side effects."** False. It reflects acceptance/state of the cancellation request, not confirmation of physical stop or rollback.

**"Exceptions inside `supplyAsync` are caught by try/catch around the `supplyAsync` call."** Not necessarily. Exceptions thrown by the supplier become exceptional completions; submission errors are separate.

**"`join()` is just `get()` by another name."** Not quite. They differ in wrapped exception types and checked vs. unchecked declarations.

**"`exceptionally` is good for returning success on every error."** False. That masks timeouts, cancellations, bugs, and infrastructure failures.

**"`whenComplete` handles errors."** False. It mainly observes; outcomes can remain exceptional.

**"`allOf` cancels siblings when one future fails."** False. Branch tracking and work ownership are required.

**"`anyOf` returns the first success."** False. The first completed future may be failed or canceled.

**"Canceling the final stage cancels all prior stages and network requests."** False. Cancellation propagation must be wired explicitly using actual task handles and APIs.

**"Retrying after timeout is safe for all operations."** False. For side effects, timeout can leave state UNKNOWN; idempotency and reconciliation are needed.

**"Using lambdas/futures achieves purity."** False. Functions can depend on mutable state, I/O, or clocks, and callbacks run across threads.

**"Replacing every deadline with `Thread.sleep` makes valid tests."** Unreliable. Tests should control completion and assert contracts rather than relying on random schedules.

## 21. Practice Exercises

### Exercise 1 — Classifying State

An API call takes 800 ms, yet the caller runs `future.get(100, MILLISECONDS)` and catches `TimeoutException`. Answer:

1. Has the future definitely completed?
2. Has the worker definitely stopped?
3. Should a write operation be retried immediately?
4. If the result is no longer needed, what cancellation/cleanup mechanisms should be considered?

**Hint:** Neither worker completion nor side-effect absence follows from a wait timeout. Retrying writes requires idempotency contracts.

### Exercise 2 — Error Propagation Through a Pipeline

```java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("invalid")
                .thenApply(Integer::parseInt)
                .thenApply(value -> value + 10);
```

When `result.join()` runs, what happens? Is `value -> value + 10` called? Add `exceptionally` returning `0`, then discuss when `0` is a valid fallback.

### Exercise 3 — Comparing Three Error Handlers

Create a failed `CompletableFuture<String>` with `failedFuture`. Use `whenComplete` to log the failure, `exceptionally` to return a fallback, and `handle` to build a `Succeeded/Failed` status record. Explain return types and effects of each step.

### Exercise 4 — Two Timeout Approaches

An incomplete `CompletableFuture<String>` has:

```java
future.orTimeout(100, TimeUnit.MILLISECONDS);
```

In a separate test:

```java
future.completeOnTimeout("STALE", 100, TimeUnit.MILLISECONDS);
```

State what `join()` produces when timeout wins the race, whether the original future is mutated, and whether the background task must stop. Run both experiments on **two independent future instances**, because timeout methods mutate the target future.

### Exercise 5 — Future.cancel and Interrupts

A task runs a CPU loop ignoring interrupt flags. Why can `Future.cancel(true)` make `get()` throw `CancellationException` while CPU stays busy? Add `Thread.currentThread().isInterrupted()` checks at safe points and place resource cleanup in `finally`.

### Exercise 6 — Overall Budget

A use case has a 600 ms deadline calling service A then B. After A, 150 ms remain. If B has a max configured timeout of 500 ms, what wait budget should be passed? Why does granting a fresh 500 ms or 600 ms violate the end-to-end contract?

**Guiding Answer:** Wait on B at most for the **remaining time**, typically no more than 150 ms; also deduct budget for any remaining steps if required.

### Exercise 7 — allOf and anyOf

Two tasks `primary` and `backup` run concurrently. `primary` fails fast; `backup` succeeds later.

1. Does `anyOf(primary, backup)` necessarily return `backup`'s success?
2. Does `allOf(primary, backup)` automatically cancel `backup`?
3. What policies on errors, deadlines, cancellation, and side effects are needed for a "first success" design?

### Exercise 8 — Errors as Data

Design a three-state result type `Ready(value)`, `TimedOut`, and `NotFound` for a price-lookup API. Write `handle` classifying `TimeoutException` and business not-found errors while letting unexpected exceptions propagate. Clearly contrast **read timeouts** with **payment update operations having unknown status**.

### Exercise 9 — Schedule-Independent Tests

Write tests verifying:

- `thenApply` does not run when upstream fails.
- `handle` converts expected errors into a domain value.
- `orTimeout` signals `TimeoutException` on an incomplete future.
- `Future.cancel(true)` interrupts a worker with stop points, and the worker runs cleanup.

Use `failedFuture`, `CountDownLatch`, and deadline-bounded signals, avoiding assertions like "task definitely started within 1 ms."

### Self-Check Question

**If `CompletableFuture.orTimeout(200, MILLISECONDS)` causes the caller to receive `TimeoutException`, can we conclude the supplier, HTTP request, or DB transaction has stopped?**

**No.** `orTimeout` only completes the future exceptionally if still incomplete. Stopping work and releasing resources require dedicated cancellation/timeout mechanisms supported by the task or adapter; if the task has side effects, external state after timeout may still be undetermined.

## 22. Summary

**Error propagation, timeouts, and cancellation are three distinct contracts.** `CompletableFuture` composes transformations and propagates exceptional completions; `Future.get(timeout)` bounds waiting; `orTimeout` bounds how long an incomplete future remains pending; and `cancel` is only one piece of a cancellation policy tied to workers, resources, and real effects.

When designing with functional programming, place business logic inside pure functions, keep output states explicit, and keep I/O at owned boundaries. Use **overall deadlines** across chains, classify errors before returning fallbacks, and never forget that **a finished future does not prove background work has stopped**.

From there, asynchronous workflows become clearer to reason about: **which errors propagate, which errors are handled, how long to wait, who may request stopping, who actually cleans up, and which side effects may still land late**. Those questions govern the reliability of concurrent and parallel applications far beyond picking concise API calls.
