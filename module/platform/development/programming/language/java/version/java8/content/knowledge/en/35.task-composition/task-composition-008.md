# `whenComplete` and Observing Outcomes Without Changing Result Meaning in `CompletableFuture` (Java 8+)

An asynchronous processing chain often has two **distinct** needs: (1) *transforming the result or handling errors*, and (2) *observing the result or error for logging, metrics, or tracing*. Java 8 provides `CompletableFuture.whenComplete(BiConsumer<T, Throwable>)` for the second goal. It is invoked when a stage finishes **successfully or with failure**, sees both `result` and `Throwable`, and **has no return value to alter the business result**.

More important than the API name: `whenComplete` is **not an absolute guarantee that the entire pipeline remains unchanged**. If the observation callback **returns normally**, the dependent stage receives **the same result or the same failure state** as the source stage; if the callback **throws an exception**, the dependent stage may become failed. Slow logging work also delays the pipeline if subsequent steps depend on the stage returned by `whenComplete`. Therefore, to *observe without changing result meaning*, choose the right pipeline position and keep the observation callback **short, safe, and non-throwing**.

This lesson uses `CompletableFuture`, `CompletionStage`, `BiConsumer`, `whenComplete`, `whenCompleteAsync`, `handle`, `exceptionally`, and `Executor`. The core APIs here exist since Java 8 and remain supported in modern Java. The full example compiles on JDK 17 using Java 8 functions.

## 1. What Is a Completed `CompletionStage`?

A `CompletionStage<T>` represents a processing stage that can finish in one of these states:

- **Normal:** holds a value of type `T`. That value **may be `null`**; for instance, `CompletableFuture.completedFuture(null)` is still a success.
- **Exceptional:** holds an associated exception. The exception may come from an earlier computation, `completeExceptionally(...)`, or cancelling a `CompletableFuture`.
- **Incomplete (pending):** no final result or exception yet; dependent actions do not execute until the stage finishes.

Asynchronous here means **capable of completing later**, not a promise that every callback runs on a separate thread. `whenComplete` is a dependent action governed by `CompletableFuture`'s non-async policy; `whenCompleteAsync` uses an asynchronous execution facility.

### 1.1. The Two Callback Parameters

Conceptual signature:

~~~java
CompletionStage<T> observed = stage.whenComplete(
    (value, error) -> {
        // Observe the completed stage.
    });
~~~

This is an illustrative snippet with `stage` of type `CompletionStage<T>`. `whenComplete` takes `BiConsumer<? super T, ? super Throwable>`, so the action **does not return a T value**. At runtime:

| Source outcome | `value` | `error` |
| --- | --- | --- |
| Succeeded with `"OK"` | `"OK"` | `null` |
| Succeeded with `null` | `null` | `null` |
| Failed | `null` | Non-null `Throwable` |
| Source `CompletableFuture` cancelled | Usually `null` | Exception related to `CancellationException` |

**Detect failure via `error != null`, not `value == null`.** A successful `CompletableFuture<Void>` normally has `value == null`; treating null values as failures corrupts metrics.

### 1.2. The Return Value Is a **New Stage**

Given `CompletableFuture<T> source`, the call:

~~~java
CompletableFuture<T> observed =
        source.whenComplete((value, error) -> record(value, error));
~~~

returns a **dependent** `CompletableFuture<T>`. `observed` is not `source`. The new stage completes only when the `whenComplete` action finishes. Hence any `thenApply`, `thenCompose`, or `join` attached **after `observed`** waits for the observation action as well.

`record(value,error)` here is an illustrative application-supplied function; keep it non-throwing if the goal is preserving the source outcome.

## 2. Core Contract of `whenComplete`

Suppose:

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("42");

CompletableFuture<String> observed =
        source.whenComplete((value, error) -> {
            System.out.println("saw: " + value);
        });

String result = observed.thenApply(x -> "id=" + x).join();
// id=42.
~~~

When the observation action does not throw, `observed` preserves the same `"42"`. For a failed source, the callback still runs to see the exception, and the dependent result still fails; `whenComplete` **does not recover errors**.

Specified rule table:

| Source | `whenComplete` callback | Returned stage |
| --- | --- | --- |
| Succeeds with `x` | Returns normally | Succeeds with the **same `x`** |
| Fails with `e` | Returns normally | Fails with **`e`** (per propagation rules) |
| Succeeds with `x` | Throws `logError` | **Fails with `logError`** |
| Fails with `e` | Throws `logError` | **Prioritizes source failure `e`** |

Therefore, saying **"`whenComplete` always keeps the result unchanged"** is inaccurate. The accurate statement is:

> **`whenComplete` is designed for observation; it preserves the source outcome on the dependent stage when the callback completes normally.**

The original exception takes precedence if *both source and callback* fail. This is the current `CompletionStage.whenComplete` contract, not accidental behavior of one JVM build.

## 3. Success Example: Logging Without Transforming `T`

~~~java
CompletableFuture<String> lookup =
        CompletableFuture.completedFuture("order-42");

CompletableFuture<String> observed = lookup.whenComplete(
        (value, error) -> {
            if (error == null) {
                System.out.println("loaded " + value);
            } else {
                System.out.println("lookup failed: " + error);
            }
        });

String result = observed.thenApply(id -> "confirmed:" + id).join();
// confirmed:order-42.
~~~

**Dependency execution flow**:

~~~text
lookup: "order-42"
        |
        v
whenComplete: records success, value unchanged
        |
        v
thenApply: "confirmed:order-42"
~~~

Here the value is transformed by **`thenApply`**, not `whenComplete`. The `whenComplete` callback can update a success metric, compute duration from pre-recorded timestamps, or log with a correlation ID. If the callback throws, the subsequent `thenApply` does not run because it receives a failed stage.

### When the Success Result Is Null

~~~java
CompletableFuture<String> empty =
        CompletableFuture.completedFuture(null);

String state = empty.whenComplete((value, error) -> {
    if (error == null) {
        System.out.println("successful completion, value=" + value);
    }
}).handle((value, error) -> error == null ? "success" : "failure").join();
// success.
~~~

Do not use `if (value != null)` as the sole condition for logging success. For `CompletableFuture<Void>`, null is the normal result.

## 4. Observing Errors Without **Swallowing Errors**

A failed stage can be created via:

~~~java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(
        new IllegalStateException("db unavailable"));
~~~

Attach an observation callback:

~~~java
CompletableFuture<String> observed = failed.whenComplete(
    (value, error) -> {
        if (error != null) {
            System.out.println("operation failed: " + error.getMessage());
        }
    });
~~~

If the action does not throw, `observed` stays **failed**. Both `observed.join()` and dependent stages requiring success reflect that failure. `whenComplete` does not turn the error into a fallback string.

To genuinely recover:

~~~java
String result = failed
        .whenComplete((value, error) -> {
            if (error != null) System.out.println("recorded failure");
        })
        .exceptionally(error -> "fallback")
        .join();
// fallback.
~~~

**`exceptionally`** is the stage that picks a replacement value on error. To map **both** success and error branches, use `handle`; to switch conditionally to a new asynchronous task, pick an appropriate composition API (`thenCompose` or a supported recovery API).

### Error-Source Principles

The `Throwable error` argument may be the raw error or a wrapping `CompletionException` depending on the source stage and how the error propagated. Do not hardcode a single check like `error instanceof IllegalStateException` across every pipeline if an upper stage wrapped it in `CompletionException`. When analyzing logs, inspect `getCause()` in a controlled way and record both exception type and stack trace; **do not assume `error.getCause()` always exists**.

`join()` typically throws unchecked `CompletionException` for exceptional completion; `get()` uses checked `ExecutionException` and can throw `InterruptedException`. For cancelled sources, `CancellationException` must also be considered. Do not call `join()` on the source itself **inside** the callback to "find the error"; the callback already receives both parameters.

## 5. Dangerous Case: The Observation Callback Throws an Error

Suppose business logic succeeded:

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("42");

CompletableFuture<String> observed = source.whenComplete(
        (value, error) -> {
            throw new IllegalArgumentException("metrics down");
        });
~~~

`source` still succeeds with `"42"`, yet **`observed` fails** because the observation action threw. If subsequent business steps are chained **after `observed`**, the pipeline can fail solely because metrics/logging failed. That contradicts the goal of "observing without changing result meaning".

Conversely, if `source` already failed with `IllegalStateException("db unavailable")` and the callback throws `IllegalArgumentException("logger down")`, the dependent stage per spec **prioritizes the source error `db unavailable`**. Do not assume the logger error replaces the source error, nor rely on the logger error necessarily being attached as `suppressed` on the original Throwable.

**Mitigation:** handle recording errors right inside the callback under an explicit policy so the observation action completes normally when telemetry is **best-effort**. Do not abuse `catch(Throwable)` to hide fatal JVM errors; catch known runtime exceptions from logging/metrics clients.

~~~java
CompletableFuture<String> safe = source.whenComplete((value, error) -> {
    try {
        metricsClient.recordOutcome(error == null);
    } catch (RuntimeException telemetryError) {
        // Best-effort policy: report via a safe fallback channel;
        // never let telemetry failures override the business outcome.
    }
});
~~~

This is an **integration snippet**, assuming `metricsClient` is a provided dependency and `source` is a `CompletableFuture<String>`. Decide upfront whether losing metrics/logs is acceptable under audit requirements; for mandatory auditing, do not pretend it is best-effort observation.

**Do not infer that "not throwing" means "no external impact".** The callback still executes side effects; if it mutates a mutable result object, writes to a database, or modifies shared state, business semantics can change even though `CompletableFuture` returns the same reference. Use immutable DTOs, snapshots, or read-only inspection to reduce risk.

## 6. Distinguishing `whenComplete`, `handle`, `exceptionally`, and `thenApply`

| API | Runs on success? | Runs on failure? | Callback return value | Primary role |
| --- | --- | --- | --- | --- |
| `thenApply(Function<T,U>)` | Yes | No | `U` | Transform successful value |
| `thenAccept(Consumer<T>)` | Yes | No | `void` | Consume result for side effect on success path; dependent stage is usually `Void` |
| `thenRun(Runnable)` | Yes | No | `void` | Run action taking no result on success |
| `whenComplete(BiConsumer<T,Throwable>)` | Yes | Yes | `void` | Observe both result and error, preserving source outcome if action does not throw |
| `handle(BiFunction<T,Throwable,U>)` | Yes | Yes | `U` | **Map** both success and failure into a new outcome |
| `exceptionally(Function<Throwable,T>)` | No (on success path) | Yes | `T` | Return fallback result on failure |

Success example:

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(5);

int transformed = source.thenApply(x -> x * 2).join();
// 10.

int observed = source.whenComplete((x, error) -> {
    if (error == null) System.out.println("received=" + x);
}).join();
// 5, not 10.

String handled = source.handle((x, error) ->
        error == null ? "value=" + x : "failed").join();
// value=5.
~~~

On the failure branch, `thenApply` does not run and the dependent stage receives the error, whereas `whenComplete` still runs to record the failure. `handle` can return `"failed"` to **turn failure into success**, while `exceptionally` fits fallbacks restricted to the error branch.

### 6.1. `whenComplete` Is Not a `finally` That Can Arbitrarily Rewrite Data

One can liken `whenComplete` to cleanup or `finally`: it sees both outcomes. Yet it differs from a normal `finally` block because the callback belongs to a **dependent stage**, whose execution schedule follows the completion model and executor. If the action throws, consequences follow the `CompletionStage` specification.

Do not treat `whenComplete` as a transaction boundary. If a step truly must commit an audit log before returning a response to a customer, model it as **a business operation with failure handling**, proper retries/idempotency/transactions—do not insert a best-effort `whenComplete` and claim the audit is guaranteed saved.

### 6.2. Order Before and After Observation Makes a Difference

~~~java
CompletableFuture<String> result = fetchAsync()
    .thenApply(this::validate)
    .whenComplete(this::recordOutcome)
    .thenApply(this::formatResult);
~~~

This is an **illustration inside a service** with `fetchAsync`, `validate`, `recordOutcome`, and `formatResult` defined by the application. Assuming each step follows contract and `recordOutcome` does not throw:

- `whenComplete` sees the result **after validate** as well as errors from preceding steps.
- If `formatResult` itself fails, the `recordOutcome` callback above **does not observe that error**, because it sits **before** formatting.
- To observe the entire computation, attach `whenComplete` at the end of the chain being tracked.
- If the callback throws, `formatResult` afterward does not run because it receives a failed stage.

Observer placement defines the **scope of results** observed; do not log `"request finished successfully"` at a stage where subsequent steps can still fail.

## 7. `whenCompleteAsync`: Where the Callback Runs Does Not Mean Bypassing the Pipeline

`whenCompleteAsync` has two overloads:

~~~java
CompletableFuture<T> observed =
        source.whenCompleteAsync((value, error) -> audit(value, error));

CompletableFuture<T> observedOnPool =
        source.whenCompleteAsync((value, error) -> audit(value, error),
                                 observerExecutor);
~~~

This is an illustrative snippet with `source`, `audit`, and `observerExecutor` supplied by the application.

- `whenComplete(...)` is **non-async**. By `CompletableFuture`'s policy, the action may run on the source-completing thread or another thread participating in completion; if the stage is already done upon registration, it may run immediately during registration. **Do not rely on a specific thread name.**
- `whenCompleteAsync(action)` uses the stage's **default asynchronous execution facility**. For standard `CompletableFuture`, this is typically `ForkJoinPool.commonPool()` per the docs; do not assume every environment has enough common-pool capacity or identical worker names.
- `whenCompleteAsync(action, executor)` uses the supplied `Executor`. You can dedicate a separate telemetry executor with controlled resources, queues, and rejection policy.

**Important:** `whenCompleteAsync` still returns a stage that **depends on the callback finishing**. If you write:

~~~java
CompletableFuture<String> result = source
        .whenCompleteAsync((value, error) -> audit(value, error), auditPool)
        .thenApply(this::nextBusinessStep);
~~~

then `nextBusinessStep` **waits for the audit callback to complete**. The `Async` suffix only states how the action is scheduled; it **does not guarantee** that a slow callback will not delay dependent branches.

Conversely, if you want a branched-off observer:

~~~java
CompletableFuture<String> source = fetchAsync();

CompletableFuture<String> auditBranch = source.whenCompleteAsync(
        (value, error) -> audit(value, error), auditPool);

CompletableFuture<String> businessBranch =
        source.thenApply(this::nextBusinessStep);
~~~

`businessBranch` does not depend directly on `auditBranch`, so a slow audit callback is **not a completion prerequisite** for `businessBranch`. Still, both branches can contend for shared resources and have no guaranteed execution order. If callers discard `auditBranch`, callback errors may go unhandled. If auditing requires durability, do **not** model it as an unmanaged fire-and-forget branch.

### 7.1. Do Not Block the Common Pool With Heavy Logging

Do not place long-blocking I/O, unbounded semaphore waits, or `join()` on reverse-dependent futures inside a callback running on a bounded pool. Such actions increase latency, saturate threads, and can deadlock poorly structured designs.

If logging requires I/O, consider async logging with explicit backpressure/queue policies or a dedicated telemetry pipeline. Isolating an executor **does not replace** timeouts, queue limits, or rejection handling.

### 7.2. An Executor Can Reject Tasks

If `executor.execute(...)` rejects the task, the dependent stage may complete exceptionally; the callback is not guaranteed to have run. Thus you can never unconditionally promise "observation callbacks always execute" during app shutdown, executor shutdown, or overload. For best-effort metrics, make data-loss policies explicit; for mandatory audits, persist audit messages via a durable architecture.

## 8. An Explicit `whenCompleteAsync` Example With an Executor

~~~java
ExecutorService observerPool =
        Executors.newSingleThreadExecutor(
            task -> new Thread(task, "audit-executor"));

try {
    CompletableFuture<String> source =
            CompletableFuture.completedFuture("42");

    CompletableFuture<String> observed = source.whenCompleteAsync(
        (value, error) -> {
            System.out.println("callback thread=" +
                    Thread.currentThread().getName());
        },
        observerPool);

    String sameValue = observed.join();
    // When action does not throw, sameValue = "42".
} finally {
    observerPool.shutdown();
}
~~~

This Java example requires `import java.util.concurrent.*;`. Supplying a `ThreadFactory` naming threads `audit-executor` gives deterministic thread naming; real applications should manage executor lifecycle, monitor queues, and never create a pool per request.

`observed.join()` waits for the `whenCompleteAsync` action to finish, demonstrating that observation is a dependent link. Do not rely on `shutdown()` alone meaning every task finished; here `join()` confirms the observation stage completed before closing the pool.

## 9. Observing Cancellation Properly

`CompletableFuture.cancel(...)` is modeled as **exceptional completion** with `CancellationException`. The `whenComplete` callback is invoked with `error != null` when cancellation reaches the observed stage.

~~~java
CompletableFuture<String> source = new CompletableFuture<>();

CompletableFuture<String> observed = source.whenComplete(
        (value, error) -> {
            if (error instanceof CancellationException) {
                System.out.println("cancelled");
            }
        });

source.cancel(false);
~~~

Points to distinguish:

- `source.isCancelled()` reflects the cancellation state of `source` itself.
- The dependent stage `observed` may complete exceptionally with `CompletionException` wrapping `CancellationException`; do not assume every dependent reports `isCancelled() == true`.
- `cancel(true)` on `CompletableFuture` does not guarantee interrupting a running thread; `mayInterruptIfRunning` does not control interrupting processing per this class's implementation contract.
- Cancelling a future does **not** roll back already-started side effects (DB writes, HTTP calls, logs).
- If your task has its own cancellation token, model cancellation and cleanup rules explicitly in the domain rather than relying solely on `whenComplete` logs.

## 10. Success, Failure, and Null Branches in Observation Logic

A callback can classify outcomes like this:

~~~java
CompletableFuture<String> observed = source.whenComplete(
        (value, error) -> {
            if (error == null) {
                metrics.incrementSuccess();
            } else if (error instanceof CancellationException) {
                metrics.incrementCancelled();
            } else {
                metrics.incrementFailed();
            }
        });
~~~

Here `metrics` is an application-supplied dependency. If `metrics.increment...()` can throw, the snippet above does **not** yet satisfy outcome preservation; you need a best-effort policy or a separate reliable telemetry channel.

Do not check `value == null` to decide failure, because `CompletableFuture<Void>` and null-returning successes are valid. Do not assume every `Throwable` directly satisfies `instanceof CancellationException`: in pipelines, a `CompletionException` may wrap the cause. When accurate source-cancellation counts are needed, decide whether you are measuring "source cancelled" or "dependent stage failed due to cancellation".

### 10.1. For Success, What Is Enough to Log?

Typical observation fields include task identifier, correlation/trace ID, duration measured via an appropriate clock, outcome category, and error type. Avoid logging raw payloads containing sensitive data. Do not rely on `value.toString()` for large DTOs, which can fail or leak data.

When logging exceptions, log stack traces/causes per security policy and structured logging standards. Avoid dumping the full stack trace at every stage, since one error passing through multiple `whenComplete` stages would duplicate logs.

## 11. From "Observation" to "Without Changing Meaning": Invariants to Maintain

A good observer design checks:

1. **Normal:** `source.join()` and `observed.join()` return the same `T` result when the callback does not throw.
2. **Exceptional:** source errors still reach callers/recovery handlers without being turned into a fallback by the observer.
3. **Null success:** the observer records success when `error == null`.
4. **Callback failure:** understand that callback failures can fail the dependent stage; do not call it safe unless handled.
5. **Timing:** slow callbacks can delay stages chained after them; if branched, do not assume completion order.
6. **Concurrency:** thread-safe side effects; never mutate an unsynchronized shared `ArrayList` from concurrent callbacks.
7. **Data immutability:** the observer must not mutate DTOs or data structures used by the business branch.
8. **Operations:** executors have lifecycles, queues, circuit breakers, or appropriate telemetry mechanisms.
9. **Data sensitivity:** logs/metrics never expose tokens, credentials, or private info beyond permitted scope.
10. **Mandatory policies:** required audits must not rely on a single best-effort callback.

## 12. Standalone Java Program: Verifying Both Outcomes and Observer Failures

Create **`WhenCompleteObservationDemo.java`**. The program uses `CompletableFuture` APIs available since Java 8 and runs on JDK 17+. Futures produce known results, logs do not depend on common-pool thread names, and the `whenCompleteAsync` section uses a dedicated executor named `audit-executor`. The program also self-verifies invariants with `check(...)` and prints `all checks passed` only on success.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.*;

public class WhenCompleteObservationDemo {
    static CompletableFuture<String> fail(String message) {
        CompletableFuture<String> future = new CompletableFuture<>();
        future.completeExceptionally(new IllegalStateException(message));
        return future;
    }

    static String outcome(CompletableFuture<?> future) {
        try {
            return "ok: " + future.join();
        } catch (CompletionException ex) {
            Throwable cause = ex.getCause();
            return "error: " + cause.getClass().getSimpleName()
                    + ": " + cause.getMessage();
        } catch (CancellationException ex) {
            return "cancelled";
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        CompletableFuture<String> source = CompletableFuture.completedFuture("42");
        CompletableFuture<String> observed = source.whenComplete((value, error) -> {
            events.add("observed: " + value + ", error=" + error);
        });
        String result = observed.thenApply(s -> "id=" + s).join();
        System.out.println(events.get(0));
        System.out.println("pipeline: " + result);
        System.out.println("source unchanged: " + source.join());

        CompletableFuture<String> failed = fail("db unavailable");
        AtomicReference<String> seenFailure = new AtomicReference<>();
        CompletableFuture<String> failedObserved = failed.whenComplete((value, error) -> {
            seenFailure.set(error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        });
        String propagated = outcome(failedObserved);
        System.out.println("failure observed: " + seenFailure.get());
        System.out.println("failure propagates: " + propagated);

        CompletableFuture<String> successfulObserverCrash = source.whenComplete(
            (value, error) -> { throw new IllegalArgumentException("metrics down"); });
        System.out.println("observer throws on success: " +
                outcome(successfulObserverCrash));
        System.out.println("original still: " + outcome(source));

        CompletableFuture<String> failingObserverCrash = failed.whenComplete(
            (value, error) -> { throw new IllegalArgumentException("logger down"); });
        System.out.println("observer throws on failure: " +
                outcome(failingObserverCrash));

        AtomicInteger failureMetric = new AtomicInteger();
        String recovered = failed
                .whenComplete((value, error) -> { if (error != null) failureMetric.incrementAndGet(); })
                .exceptionally(ex -> "fallback").join();
        String handled = failed.handle((value, error) ->
                error == null ? value : "handled").join();
        System.out.println("exceptionally recovers: " + recovered);
        System.out.println("handle maps failure: " + handled);

        CompletableFuture<String> cancelled = new CompletableFuture<>();
        AtomicReference<String> cancelledSeen = new AtomicReference<>();
        CompletableFuture<String> afterCancel = cancelled.whenComplete(
                (value, error) -> cancelledSeen.set(
                        error.getClass().getSimpleName()));
        cancelled.cancel(false);
        String cancelledOutcome = outcome(afterCancel);
        System.out.println("cancel observed: " + cancelledSeen.get());
        System.out.println("dependent after cancel: " + cancelledOutcome);

        ExecutorService observerPool = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "audit-executor"));
        try {
            CompletableFuture<String> asyncObserved =
                    source.whenCompleteAsync((value, error) -> {
                        System.out.println("async callback thread: " +
                                Thread.currentThread().getName());
                    }, observerPool);
            System.out.println("async result: " + asyncObserved.join());
            check(asyncObserved.join().equals(source.join()),
                    "async observation changed result");
        } finally {
            observerPool.shutdown();
        }

        check(failureMetric.get() == 1, "failure metric missing");
        check(failedObserved.isCompletedExceptionally(), "failure swallowed");
        check(seenFailure.get().startsWith("IllegalStateException"),
                "failure invisible");
        check(successfulObserverCrash.isCompletedExceptionally(),
                "observer failure invisible");
        check(outcome(failed).contains("db unavailable"),
                "original failure changed");
        check(cancelled.isCancelled(), "cancelled source was not cancelled");
        check(outcome(failingObserverCrash).contains("db unavailable"),
                "original failure lost");
        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 WhenCompleteObservationDemo.java
java WhenCompleteObservationDemo
~~~

**Reference stdout**, verified on a JVM with fixed inputs:

~~~text
observed: 42, error=null
pipeline: id=42
source unchanged: 42
failure observed: IllegalStateException: db unavailable
failure propagates: error: IllegalStateException: db unavailable
observer throws on success: error: IllegalArgumentException: metrics down
original still: ok: 42
observer throws on failure: error: IllegalStateException: db unavailable
exceptionally recovers: fallback
handle maps failure: handled
cancel observed: CancellationException
dependent after cancel: error: CancellationException: null
async callback thread: audit-executor
async result: 42
all checks passed
~~~

### Explanation of Key Lines

1. `observed: 42, error=null`: the callback sees the successful value and no exception. `pipeline: id=42` comes from `thenApply` after observation, not the `whenComplete` callback.
2. `source unchanged: 42`: the source future still completed successfully.
3. `failure observed: IllegalStateException: db unavailable`: the source error is passed into the `Throwable` argument. `failure propagates` shows the stage returned by `whenComplete` still fails.
4. `observer throws on success`: the observer throws `IllegalArgumentException`, failing the **dependent stage**; `original still: ok: 42` proves `source` still succeeded.
5. `observer throws on failure`: both source and observer fail; the source error `db unavailable` takes precedence on the dependent stage.
6. `exceptionally recovers: fallback` and `handle maps failure: handled`: these two APIs **transform the outcome**, unlike `whenComplete`'s observation role.
7. `cancel observed` sees `CancellationException`; `dependent after cancel` receives exceptional completion, representable as `CompletionException` with a cancellation cause.
8. `async callback thread: audit-executor` proves the action ran on the supplied executor; `async result: 42` confirms the success value is preserved.
9. The `check(...)` assertions confirm observer outputs, source errors, callback exceptions, cancellation, and the async branch all match contract.

### What the Demo Deliberately Does Not Promise

- This example runs on an already-completed source and does **not** claim non-async callbacks always run on the thread calling `whenComplete`.
- It does not guarantee callbacks execute if an executor rejects tasks, the machine shuts down, or the process terminates.
- An exception may carry a `CompletionException` wrapper in other pipelines; `getClass().getSimpleName()` in the example is stable because the source was failed directly via `completeExceptionally`.
- The example uses `ArrayList` for a non-async action attached to an already-completed future along a simple path; when multiple callbacks run concurrently on other threads, use thread-safe structures or isolated context.
- `whenComplete` does not provide transactional durability guarantees for observability data; choose a different audit architecture if once-only/zero-loss recording is required.

## 13. Practice: Placing Observation Properly to Avoid Distorting Results

### 13.1. Tracking the Final Outcome of a Pipeline

Suppose three async steps: fetch profile, normalize, compute total. To record a metric reflecting the **entire** business operation, attach the callback after the final step:

~~~java
CompletableFuture<Integer> pipeline =
    CompletableFuture.completedFuture("12")
        .thenApply(Integer::parseInt)
        .thenApply(x -> x * 2)
        .whenComplete((value, error) -> {
            if (error == null) {
                System.out.println("pipeline succeeded");
            } else {
                System.out.println("pipeline failed");
            }
        });

System.out.println(pipeline.join());
// pipeline succeeded
// 24
~~~

This example uses an immediately completed source and a non-throwing action; stdout shows observing the final outcome and then reading the result. To track individual steps, attach observers at each boundary, labeling `stepName` accurately so you never report full-transaction success prematurely.

### 13.2. Placing the Observer Before or After a Fallback?

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
source.completeExceptionally(new IllegalStateException("service unavailable"));

// Track original error before recovery:
CompletableFuture<String> a = source
    .whenComplete((value, error) -> {
        if (error != null) System.out.println("original attempt failed");
    })
    .exceptionally(error -> "fallback");

// Track outcome after recovery:
CompletableFuture<String> b = source
    .exceptionally(error -> "fallback")
    .whenComplete((value, error) -> {
        if (error == null) System.out.println("final result is available");
    });
~~~

Both `a.join()` and `b.join()` yield `"fallback"` if callbacks do not throw, **yet what gets observed differs**. In branch A, the observer sees the source failure. In branch B, the observer sees the successfully recovered result. A metrics system often needs to measure **failed attempts** and **ultimately failed requests** as two separate metrics rather than collapsing them into one flag.

### 13.3. Do Not Lose Trace Context

When a callback runs via `whenCompleteAsync(..., executor)`, thread-bound context like MDC/`ThreadLocal` **does not automatically transfer** to the new thread. If a correlation ID is needed, pass it explicitly via an immutable captured variable, or use your framework's official context propagation mechanism.

~~~java
String correlationId = "req-42";
CompletableFuture<String> source =
        CompletableFuture.completedFuture("ok");

CompletableFuture<String> observed = source.whenComplete(
    (value, error) -> {
        String outcome = error == null ? "success" : "failure";
        System.out.println(correlationId + ": " + outcome);
    });
~~~

This example does not rely on `ThreadLocal` or sensitive data. In real systems, manage log lifecycle and size limits. Do not log entire result payloads just because the callback receives them.

## 14. Common Design Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Thinking `whenComplete` is always a completely "invisible" observer | A throwing callback can fail the dependent stage | Observation actions should finish normally; test observer errors |
| Using `whenComplete` to return a fallback | `BiConsumer` does not return `T` | `exceptionally` or `handle` |
| Using `handle` just to log and returning a makeshift value | Can accidentally alter result/error | `whenComplete` when only observing |
| Using `thenAccept` to observe failures too | Only runs on success | `whenComplete` for both |
| Classifying `value == null` as failure | Null/`Void` successes miscounted | Check `error != null` |
| Calling `whenComplete` then using only `source`, thinking observer finishes first | Two branches have no dependency waiting on observer | Track `observed` or design telemetry separately |
| Using `whenCompleteAsync` thinking downstream does not wait for callback | `whenCompleteAsync` stage completes after callback | Branch separately if telemetry is not a business prerequisite |
| Running heavy I/O logging on completion thread | Stalls the task-completing thread | Short callback; dedicated executor/telemetry pipeline |
| Using unsynchronized shared `ArrayList` across concurrent callbacks | Race conditions, wrong metrics | Thread-safe counters/dedicated queues |
| Callback mutating a mutable result DTO | Business branch sees mutated data | Read-only observation or snapshots/immutability |
| Assuming `whenComplete` always runs on the registering thread | Non-async policy promises no fixed thread | Do not rely on thread names; use executor when needed |
| Assuming `whenCompleteAsync` always runs on the same commonPool | Implementations/default facilities have their own policies | Supply an executor when control is needed |
| Not handling executor rejection | Telemetry may not run and dependent fails | Manage queues, rejection, and shutdown |
| Placing `whenComplete` before fallible stages while logging "request succeeded" | Wrong metric scope | Place after the full business scope being measured |
| Placing observer after fallback and calling it source error rate | Errors were already recovered | Observe before fallback to measure attempt failures |
| Swallowing all `Throwable` in observer including fatal VM errors | Hides critical failures | Targeted catch policy/safe monitoring |
| Treating `CancellationException` as direct cancellation of every dependent | Cancellation may be wrapped as a dependency failure | Track source, unwrap in a controlled way |
| Calling `join()` on the future awaiting the current callback | Can block or deadlock | Use the `value` and `error` parameters already provided |
| Treating a fire-and-forget observer as lossless auditing | Process crash/rejection can drop logs | Design durable audit/outbox if mandatory |
| Logging tokens, passwords, full requests, or sensitive payloads | Data leaks | Redaction and minimal telemetry schemas |
| Unit testing only the success case | Misses source errors, callback errors, and cancellations | Full test matrix |

## 15. Self-Practice Exercises with Solutions

### Exercise 1 — Preserving Success

What does `CompletableFuture.completedFuture(10).whenComplete((v,e)-> System.out.println(v)).join()` return?

**Answer:** The number `10`. The action sees 10 and returns normally, so the dependent stage preserves the same result. The void return of `System.out.println` does not change `T`.

### Exercise 2 — Failed Source

A stage completes exceptionally with `IllegalStateException("network")`. The `whenComplete` callback only logs and returns. Does `join()` on the dependent stage return a fallback or throw?

**Answer:** It throws exceptional completion; `whenComplete` does not recover. Use `exceptionally(ex -> fallback)` if returning a fallback value is intended.

### Exercise 3 — Logger Also Throws

Source succeeded with `"OK"`, yet the `whenComplete` callback throws `IllegalArgumentException("log failed")`. Which stage fails?

**Answer:** The dependent stage returned by `whenComplete` fails with the callback's exception; source `"OK"` remains successful.

### Exercise 4 — Two Errors Simultaneously

Source fails with `IllegalStateException("business")`, and the callback throws `IllegalArgumentException("log")`. Which error does the stage returned by `whenComplete` prioritize?

**Answer:** By the `CompletionStage` contract, **the source error takes precedence**. Do not assume the callback error is guaranteed to appear in `suppressed`.

### Exercise 5 — Succeeding With Null

Is `CompletableFuture.completedFuture(null)` a failure because the callback sees `value == null`?

**Answer:** No. `error == null` is the signal that the callback saw success. This is normal for many `CompletableFuture<Void>` stages.

### Exercise 6 — Choosing `handle` or `whenComplete`

You need to turn every error into the string `"unavailable"` for UI display, and every success into `"available: " + value`. Which API fits?

**Answer:** `handle((v,e) -> e == null ? "available: " + v : "unavailable")` because it **returns a new value** for both states; `whenComplete` is only for observation.

### Exercise 7 — Slow Callback on the Main Branch

A request has the pipeline `fetch().whenCompleteAsync(audit,pool).thenApply(render)`. Audit takes 4 seconds; fetch returns immediately. Must render wait for audit?

**Answer:** Yes, because `thenApply(render)` depends on the stage returned by `whenCompleteAsync`. If the business branch should not wait for audit, branch dependents separately off `fetch()`, while still managing error monitoring and telemetry durability.

### Exercise 8 — Observing Errors Before vs. After Recovery

Why do `source.whenComplete(observe).exceptionally(recover)` and `source.exceptionally(recover).whenComplete(observe)` produce different metrics?

**Answer:** The first observer sees the original error, while the second sees the recovered result if recovery succeeded. Both can be valid, but they measure different metrics.

### Exercise 9 — Cancellation

Does cancelling a `CompletableFuture` mean the `whenComplete` callback definitely runs with `error == null` and `value == null`?

**Answer:** No. Cancellation is exceptional completion; the callback receives an error related to `CancellationException`. Dependent stages may wrap it in `CompletionException`. Cancellation does not roll back side effects.

### Exercise 10 — Observing Without Mutating Mutable Data

A stage returns a mutable `List<String>`. The `whenComplete` callback calls `list.clear()` without throwing. Does the stage preserve the result per contract?

**Answer:** In terms of `CompletableFuture` completion, the stage still holds the same object reference; **yet the list's contents were mutated**. Thus "observing without changing meaning" requires read-only callbacks or snapshots/immutable types.

## 16. Code Review Checklist

- [ ] Is `whenComplete` used only for observation, not recovery or result transformation?
- [ ] Can the callback throw; if so, are consequences for dependent stages handled?
- [ ] Do source failures still reach callers/recovery per contract?
- [ ] Are source success, failure, null success, and cancellation tested?
- [ ] When both source and callback fail, is it understood that the source error takes precedence?
- [ ] Are `handle`, `exceptionally`, `thenApply`, `thenAccept`, and `whenComplete` properly distinguished?
- [ ] Is the observer placed before or after fallback to match the intended metric scope?
- [ ] Is the observer placed after all steps that should be measured as one operation?
- [ ] If using `whenCompleteAsync`, does the executor have lifecycle, backpressure, and rejection policies?
- [ ] Is blocking I/O avoided inside non-async callbacks / completion threads?
- [ ] Should the business branch truly wait for the observation action, or should dependencies be branched?
- [ ] When branching, are error tracking and telemetry reliability defined?
- [ ] Are observer side effects thread-safe without mutating DTOs or shared state?
- [ ] Is code free of dependencies on thread names or ordering across unconstrained branches?
- [ ] Does error logging handle `CompletionException` and cancellation per specific source?
- [ ] Is logged data restricted/redacted to prevent leaking sensitive info?
- [ ] Do mandatory audits have a reliable storage architecture rather than a single best-effort callback?
- [ ] Have the Java code and stdout results been compiled, run, and verified in practice?

**Conclusion:** `CompletableFuture.whenComplete` is a tool for **observing both success and failure without actively mapping the result**, not an error-handling method. When the callback completes normally, the returned stage preserves the source's result or failure; when the callback throws, the dependent stage may fail differently from the source. `whenCompleteAsync` controls where the observer runs without eliminating the waiting dependency. To preserve business semantics, keep callbacks short and safe, never mutate mutable results, and place observers at the right measurement boundary.

### Currently Supported Official Documentation

- [`CompletionStage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html): `whenComplete` and `whenCompleteAsync`; source-error precedence rules, distinguishing `handle` and `exceptionally`.
- [`CompletableFuture` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): dependent stage implementation, non-async/async policies, `join`/`get`, cancellation, and executors.
- [`BiConsumer` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/BiConsumer.html): callback taking two arguments and returning no value.
- [`CompletionException` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html): wrapper for exceptional completion of stages.
- [`Executor` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executor.html): running tasks and admission policies.
- [`CancellationException` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CancellationException.html): representing future cancellation.
