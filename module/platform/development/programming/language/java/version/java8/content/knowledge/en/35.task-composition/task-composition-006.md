# CompletableFuture.exceptionally and Error Recovery in Task Composition in Java

## 1. Why Handle Errors Directly Inside a Task Chain?

`CompletableFuture` lets you write a computation chain where each step runs only after the previous step completes:

```java
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("42")
        .thenApply(Integer::parseInt)
        .thenApply(n -> n * 2);
// result.join() == 84
```

This snippet uses `import java.util.concurrent.CompletableFuture;`. When the parse step encounters `"abc"`, `Integer.parseInt` throws `NumberFormatException`; that stage's outcome **completes exceptionally**, and downstream stages meant only for the success path do not run their success logic. Left unhandled, calling `join()` at the end throws an error, usually via `CompletionException`.

In a synchronous chain, you might picture `try/catch`. With `CompletableFuture`, the standard way to **turn a failure into a valid value** is **`exceptionally(...)`**:

```java
CompletableFuture<Integer> recovered =
    CompletableFuture.completedFuture("abc")
        .thenApply(Integer::parseInt)
        .exceptionally(error -> 0);
// recovered.join() == 0
```

`exceptionally` is not an operation that re-runs the failed step. It **registers a fallback function**; if the immediately preceding stage completed exceptionally, that function receives the error cause and produces **a replacement value of the same result type**. If the preceding stage succeeded, the value passes through without calling the fallback.

**Core lesson:** Place `exceptionally` in the right position, understand that it returns a **new stage**, identify which error types should be recovered, and choose fallbacks that do not corrupt business semantics. The `exceptionally` API has existed since **Java 8** and remains supported and appropriate in modern Java applications.

### 1.1. Success/Failure Model

```text
        Source
          |
     thenApply(A)
          |
     thenApply(B)
          |
     exceptionally(error -> fallback)
          |
          v
     Final Result Stage
        /           \
  A,B succeed     Failure before handler
       |                    |
  keep B's result       use fallback
        \                  /
         \________________/
                  |
           continue thenApply(C)
```

The diagram illustrates the **error-catching scope** of `exceptionally`: only errors occurring in **upstream stages connected to that handler** can trigger the handler. If `thenApply(C)` fails after the handler, the earlier handler cannot reach forward to catch it.

## 2. Exact Contract of `exceptionally(Function)`

On `CompletableFuture<T>`, the signature is:

```java
public CompletableFuture<T> exceptionally(
    Function<Throwable, ? extends T> fn)
```

At the `CompletionStage<T>` interface level, the return type is `CompletionStage<T>`. The function `fn` takes a `Throwable` from the source stage and returns a value **of type `T` or a subtype of `T`**. This makes `exceptionally` ideal for **recovering from errors while preserving the result type**.

Rules:

1. **Source succeeds:** handler `fn` **is not called**; the result stage receives the same success value (including `null`).
2. **Source completes exceptionally:** the handler is called with the error and can return a fallback value; if the handler **returns normally**, the result stage **succeeds** with that value.
3. **The handler itself throws:** the new result stage **completes exceptionally** with the handler's error, typically surfaced via `CompletionException` on `join()`.
4. **Source incomplete:** the new stage also has no result yet. Simply registering the handler does not finalize the source or produce an immediate fallback.
5. **Source cancelled:** cancellation is also a form of exceptional completion for `CompletableFuture`; the handler can receive it and recover depending on policy.
6. **Does not mutate the source stage:** `exceptionally` **creates a new dependent stage**; it does not alter the source's `failed` state.

Each `exceptionally` call acts like a **catch branch for the pipeline segment preceding it**, similar to a `catch` block for that computation flow, not a global exception handler for the entire JVM.

### 2.1. State Table Before and After the Handler

| Source | Does handler run? | Result from `exceptionally` |
| --- | --- | --- |
| Succeeds with `"OK"` | No | Succeeds with `"OK"` |
| Succeeds with `null` | No | Succeeds with `null` |
| Pending | Not yet | Pending |
| Failure, handler returns `"CACHE"` | Yes | Succeeds with `"CACHE"` |
| Failure, handler returns `null` | Yes | Succeeds with `null` |
| Failure, handler throws `IllegalArgumentException` | Yes | New stage fails |
| Cancelled, handler returns fallback | Can run due to exceptional completion | New stage can succeed with fallback |

"Recovering" **does not erase the fact that the source failed**: other branches waiting on the same source can still fail.

## 3. Success Case: `exceptionally` Is Skipped

```java
AtomicInteger recoveryCalls = new AtomicInteger();

CompletableFuture<String> success =
    CompletableFuture.completedFuture("READY")
        .exceptionally(error -> {
            recoveryCalls.incrementAndGet();
            return "FALLBACK";
        });

// success.join() == "READY"
// recoveryCalls.get() == 0
```

Snippet requires `AtomicInteger` and `CompletableFuture`. When the source succeeds, the fallback function is **not** called and discarded; it never runs. This matters because a fallback might perform I/O, write logs, or update metrics. Do not put work that must happen in **every case** inside `exceptionally`; use `whenComplete` or `handle` when you genuinely need to observe both branches.

### 3.1. Succeeding With `null` Is Not the Same as Failure

```java
CompletableFuture<String> withNull =
    CompletableFuture.completedFuture(null);

CompletableFuture<String> after = withNull
    .exceptionally(error -> "DEFAULT");

// after.join() == null
```

If an API allows a `null` result, `exceptionally` does not automatically convert `null` into `"DEFAULT"`. Turning a null result into a default is a **success-path data rule**, so use `thenApply(value -> value == null ? "DEFAULT" : value)` or a more explicit return type like `Optional<T>` per business contract.

Do not confuse `completedFuture(null)`, `new CompletableFuture<>()`, and `completeExceptionally(error)`. They represent **succeeded with null**, **incomplete**, and **failed**, respectively.

## 4. Failure Case: Fallback Creates a Successful Result Stage

A minimal pattern:

```java
CompletableFuture<String> original = new CompletableFuture<>();

CompletableFuture<String> recovered =
    original.exceptionally(error -> "CACHE");

original.completeExceptionally(
    new IllegalStateException("Service unavailable"));

// original.isCompletedExceptionally() == true
// recovered.isCompletedExceptionally() == false
// recovered.join() == "CACHE"
```

`completeExceptionally` publishes the source's failure. The handler turns the error into a **value of the same `String` type**, so only the `recovered` stage is normal. If a caller still holds and calls `join()` on `original`, they still encounter the error. Choosing **which stage to return** from a service is therefore an important design decision.

### 4.1. Do Not Discard the Recovered Stage

**Wrong:**

```java
CompletableFuture<String> original = new CompletableFuture<>();
original.exceptionally(error -> "CACHE"); // return value discarded
original.completeExceptionally(
    new IllegalStateException("offline"));

// original still fails; it does not turn into "CACHE".
```

**Right:**

```java
CompletableFuture<String> original = new CompletableFuture<>();
CompletableFuture<String> safe =
    original.exceptionally(error -> "CACHE");

original.completeExceptionally(
    new IllegalStateException("offline"));
// safe.join() == "CACHE"
```

Both snippets belong inside a method; the first must not be used when expecting `original` to transform into the fallback value. Chain operators like `thenApply`/`handle`/`exceptionally` return **a new stage**; clear naming prevents confusing "already handled errors" with "created a branch capable of handling errors".

### 4.2. Recovering After the Source Has Already Failed

Registering a handler **after a future has already failed** is still valid:

```java
CompletableFuture<Integer> failed = new CompletableFuture<>();
failed.completeExceptionally(
    new IllegalArgumentException("Invalid id"));

CompletableFuture<Integer> safe =
    failed.exceptionally(error -> -1);

// safe.join() == -1
```

In implementations, the handler may execute immediately on the **registering thread** if the source is already completed. Do not assume that calling `exceptionally` after `completeExceptionally` runs the callback in a background pool.

## 5. Placement of `exceptionally` Determines Which Errors Are Caught

This is what affects correctness most during **task composition**.

### 5.1. Placed Before an Operation That Can Throw

```java
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("abc")
        .exceptionally(error -> "0")
        .thenApply(Integer::parseInt);

// thenApply throws NumberFormatException, so result fails.
// The handler before thenApply CANNOT catch that future error.
```

With `completedFuture("abc")`, the source stage is successful, so the handler **does not run**. `Integer.parseInt` throws afterward; there is no subsequent handler to recover. Calling `join()` throws an exception.

### 5.2. Placed After an Operation That Can Throw

```java
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("abc")
        .thenApply(Integer::parseInt)
        .exceptionally(error -> 0);

// result.join() == 0
```

Here the failure of `thenApply(Integer::parseInt)` is **upstream** of `exceptionally`, so the handler runs and returns `Integer 0`.

### 5.3. One Handler at the End Covers All Preceding Steps

```java
CompletableFuture<String> processed =
    CompletableFuture.completedFuture("15")
        .thenApply(Integer::parseInt)
        .thenApply(n -> n * 2)
        .thenApply(n -> "value=" + n)
        .exceptionally(error -> "UNAVAILABLE");
```

An error in any of the three steps before the handler can cause the final dependent stage to recover with `"UNAVAILABLE"`. However, such a **broad** fallback can hide **important business causes**; sometimes you should place handlers right after specific steps and distinguish recoverable errors from errors that must propagate.

A chain with **multiple handlers** creates multiple recovery boundaries. Once the first handler recovers with a value, the next handler runs only if a new error occurs in between or the earlier handler itself fails.

### 5.4. Recover Early or Late?

| Placement | Pros | Risks |
| --- | --- | --- |
| Right after a remote call | Can fall back to cache when remote fails | May mask remote errors if fallback is inappropriate |
| After parse/validate | Returns a default for permitted bad input | Easily turns invalid data into fake valid values |
| At the end of the chain | Single general exception handling point | Hard to tell which step failed; overly broad fallback |
| On each stage | Fine-grained control over error types and fallbacks | Many handlers/swallowed errors, reduced observability |
| After `allOf` | Recovers aggregate failure | Can hide which component future failed |

There is no universal rule to "always put `exceptionally` at the end" or "always right after the supplier". You must decide **which values are safe substitutes**, which errors must surface, and which parts of the pipeline are allowed to recover.

## 6. Choosing a Type-Safe and Business-Safe Fallback

`exceptionally` takes a `Throwable -> T` function. For a `CompletableFuture<Integer>`, a normal fallback must also be an `Integer`, such as `0` or `-1`. To switch to a completely different result type, use `handle` or other appropriately typed stages.

```java
CompletableFuture<Integer> failedCount = new CompletableFuture<>();
failedCount.completeExceptionally(
    new IllegalStateException("counter unavailable"));

CompletableFuture<Integer> recoveredCount =
    failedCount.exceptionally(error -> -1);
```

**But is `-1` actually safe?** A counter might use `-1` for "unknown" if the domain defines it that way. If `0` means **zero orders**, using `0` to mask a failure to fetch metrics can drive wrong business decisions. In critical domains, return a type that expresses state clearly:

- `Optional<T>` when "no value" is a valid state, **distinct from** "source unreachable".
- `Result<T,Error>` / a domain type with status so callers distinguish `SUCCESS`, `DEGRADED`, and `FAILURE`.
- Or keep exceptional completion for the caller to handle.

### 6.1. A Null Fallback Is Syntactically Valid but Needs Semantic Care

```java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(new IllegalStateException("offline"));

CompletableFuture<String> result =
    failed.exceptionally(error -> null);

// result.isCompletedExceptionally() == false
// result.join() == null
```

No `NullPointerException` happens just because the fallback returns `null`. However, `null` can fail **in the next continuation**:

```java
CompletableFuture<Integer> length =
    result.thenApply(String::length);

// NPE when thenApply runs with null; length fails.
```

If you need to represent "no data", consider `Optional.empty()`, a DTO with an explicit status, or a documented null rule checked before use.

### 6.2. Fallback Is a Value, Not a Retry

```java
CompletableFuture<String> fallback =
    remoteCall()
        .exceptionally(error -> "CACHED_VALUE");
```

This is an architectural snippet requiring an application-defined `remoteCall()` method. It **does not re-run** `remoteCall`. To retry, you must issue a **new attempt** under a bounded policy with idempotency and backoff, usually via a second `CompletionStage`. Do not chain multiple `exceptionally` calls thinking each handler resends the request.

## 7. Reading Errors Properly: `Throwable`, `CompletionException`, and `ExecutionException`

The `exceptionally(error -> ...)` lambda receives a `Throwable`. Its concrete type depends on **how upstream failed**:

- `completeExceptionally(new IOException(...))` publishes the supplied exception.
- A function in `thenApply`/`supplyAsync` throwing a `RuntimeException` can cause the dependent stage to receive the error **wrapped in `CompletionException`**.
- Combining with `allOf` or `thenCombine` can propagate errors via `CompletionException`.
- Cancellation can propagate `CancellationException` directly or wrapped on a dependent stage.

**Do not always assume `error instanceof IOException`** even if the original cause was `IOException`, because it may reside inside `error.getCause()`. Conversely, do not assume every exception has a cause.

### 7.1. `join` and `get` for API Callers

```java
CompletableFuture<String> source = new CompletableFuture<>();
source.completeExceptionally(
    new IllegalStateException("down"));

try {
    source.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    // IllegalStateException in this example.
}
```

`join()` typically throws unchecked `CompletionException` with a cause on exceptional completion. `get()` from `Future` throws checked `ExecutionException` (and potentially `InterruptedException` while waiting). `get(timeout,unit)` also throws `TimeoutException` when the **wait call expires**; a wait timeout does not complete the future itself.

Direct cancellation on a future can make `join()` throw `CancellationException`, not necessarily wrapped in `CompletionException`. The calling layer must handle all of these cases per contract.

### 7.2. Controlled Unwrapping Helper

```java
static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

This is a **method snippet** requiring `CompletionException` and `ExecutionException` to be imported. It strips common wrappers to **classify the cause**. Do not unwrap every `getCause()` blindly: a business `Throwable` may wrap an internal cause while **the outer business exception itself** is what callers need to observe.

You do not need to unwrap wrappers in every handler. If you only return a fallback under a general policy, you can handle `Throwable` at a high level. When distinguishing "not found" from "permission denied", inspect the real root cause rather than relying on `getMessage()` strings.

### 7.3. Do Not Use Exception Messages as a Business Protocol

`ex.getMessage()` and stack traces can contain hostnames, URIs, access keys, file paths, or customer data. Avoid logic like `if (ex.getMessage().contains("timeout")) ...`. Classify by **exception type**, domain error code, or structured response status. Log with redaction, correlation IDs, and severity; do not send internal stack traces/causes to clients.

## 8. Handler Self-Failure: Recovery Is Not a Guarantee of Success

`exceptionally` takes a user-supplied function; that function can throw an exception:

```java
CompletableFuture<String> original = new CompletableFuture<>();
original.completeExceptionally(new IllegalStateException("offline"));

CompletableFuture<String> recovered =
    original.exceptionally(error -> {
        throw new IllegalArgumentException("fallback invalid");
    });

// recovered.isCompletedExceptionally() == true
```

On `recovered.join()`, the caller sees the handler's failure, typically via `CompletionException` with `IllegalArgumentException` as its cause. The source future **still holds the old error**, while the new dependent future holds the handler's error. You cannot assume "calling `exceptionally` always yields a safe result".

### 8.1. A Fallback Depending on Another Service Can Also Fail

```java
CompletableFuture<User> recovered =
    primaryFetch()
        .exceptionally(error -> loadBackupSynchronously());
```

This is an **architectural snippet**, with `User`, `primaryFetch`, and `loadBackupSynchronously` defined by the application. If the backup calls the network and can block for a long time, `exceptionally` here may run on the **thread completing upstream** and stall an event loop. If the backup is **asynchronous**, `exceptionally` is not the right operator to return `CompletionStage<User>` directly; look at `handle(...).thenCompose(...)` on Java 8 or `exceptionallyCompose` on Java 12+.

### 8.2. What If You Want to Preserve the Original Error When the Fallback Fails?

There is no single universal policy. You may need to:

- Store both the **primary remote cause** and **secondary cache cause** in a domain exception with two causes/metadata.
- Distinguish retryable, non-retryable, and cancelled failures.
- Never swallow a fallback failure and return an arbitrary "success" value when financial or safety impact exists.
- Ensure diagnostic information is preserved without leaking sensitive data.

`CompletionException`/`ExecutionException` are only transport mechanisms for errors across stages; **business decisions** belong to the application.

## 9. Comparing `exceptionally`, `handle`, and `whenComplete`

All three operators participate in exceptional-completion flows, but their intents differ:

| Operator (Java 8) | When source succeeds | When source fails | Primary purpose | Result type |
| --- | --- | --- | --- | --- |
| `exceptionally(fn)` | Skips `fn`, passes value through | Calls `fn(error)` to produce fallback | **Error recovery** | Preserves type `T` |
| `handle(fn)` | Calls `fn(value,null)` | Calls `fn(null,error)` | **Transform both branches** | Can become `U` |
| `whenComplete(action)` | Runs action to observe | Runs action to observe | **Observation/metrics/cleanup**, not meant to alter outcome | Preserves type `T` and prefers source outcome |

### 9.1. `handle` Can Change the Data Type

```java
CompletableFuture<String> source = new CompletableFuture<>();
source.completeExceptionally(
    new IllegalStateException("offline"));

CompletableFuture<Integer> lengthOrMinusOne =
    source.handle((value, error) ->
        error == null ? value.length() : -1);

// lengthOrMinusOne.join() == -1
```

Here the source has type `String` while the resulting stage is `Integer`. When you want to recover while **keeping `String`**, `exceptionally` usually expresses intent more clearly and concisely.

Because `handle` runs on **both branches**, check `error == null` before accessing `value`, especially when `value` can be null yet still represent a valid success. For nullable result types, `value == null` by itself does not prove an error.

### 9.2. `whenComplete` Is Not a Tool to Replace Errors with Fallbacks

```java
CompletableFuture<String> source = new CompletableFuture<>();
source.completeExceptionally(
    new IllegalStateException("offline"));

CompletableFuture<String> observed =
    source.whenComplete((value, error) -> {
        if (error != null) {
            // Log metric, clean up resources, correlation ID.
        }
    });

// observed still completes exceptionally.
```

`whenComplete` intentionally **preserves the source's outcome**. If the observation callback does not throw, the source result/error is preserved. If the callback itself throws an exception, propagation rules prioritize the **already-failed source's** error; whereas a successful source can become failed due to the callback. Do not abuse `whenComplete` for fallbacks; use `exceptionally` or `handle` when you want to **transform the result**.

### 9.3. Combining Observation Followed by Recovery

```java
CompletableFuture<String> safe =
    remoteFetch()
        .whenComplete((value, error) -> {
            if (error != null) {
                recordFailureMetric();
            }
        })
        .exceptionally(error -> "CACHE");
```

This is an **architectural snippet** requiring `remoteFetch` and `recordFailureMetric` to be defined. Recording metrics should not throw or hold the thread for long; if metrics can fail, decide whether that may affect the outcome. If logging and recovery live in the same handler, avoid double-logging across stages.

## 10. `exceptionally` Is Not `thenCompose`: Asynchronous Fallbacks

### 10.1. Why Can't You Return a `CompletableFuture` from a `T`-Returning Handler?

Suppose `CompletableFuture<String> primary` fails, and backup returns `CompletableFuture<String>`. `exceptionally` expects a **`String`**, not a `CompletableFuture<String>`:

```java
CompletableFuture<String> primary = new CompletableFuture<>();

// Does not compile (type mismatch): handler needs String, backup returns Future<String>.
// CompletableFuture<String> wrong =
//     primary.exceptionally(error -> asyncBackup());
```

This snippet illustrates a type error, with `asyncBackup()` defined by the application. Do not solve it with `backup.join()` inside the handler: doing so **blocks the thread** running the handler and can hang if both depend on the same event loop/executor.

### 10.2. Java 8: `handle` Produces a Stage, Then `thenCompose` Flattens It

```java
static CompletableFuture<String> withAsyncFallback(
        CompletableFuture<String> source, String key) {
    return source.handle((value, error) ->
        error == null
            ? CompletableFuture.completedFuture(value)
            : fetchBackupAsync(key)
    ).thenCompose(Function.identity());
}
```

This is a **method snippet**, requiring `CompletableFuture`, `Function`, and an application-supplied `fetchBackupAsync(key)` returning `CompletableFuture<String>`.

How it works:

1. `handle` runs on success or failure, choosing between **an already-valued stage** and the **backup stage**.
2. The intermediate type is a stage of a stage, conceptually `CompletableFuture<CompletableFuture<String>>`.
3. `thenCompose(Function.identity())` flattens it into a single final `CompletableFuture<String>`. Do not use `thenApply(Function.identity())` because plain apply leaves a nested result.
4. Backup is invoked only on the failure branch. If backup also fails, the final stage still fails—there is no third fallback unless the application defines one.

This pattern uses only **Java 8** APIs without blocking any thread to obtain the backup.

### 10.3. Java 12+: `exceptionallyCompose` Expresses Stage Fallbacks Directly

Java **12** introduced `CompletionStage.exceptionallyCompose` and its async variants for concise syntax:

```java
CompletionStage<String> safe =
    primary.exceptionallyCompose(
        error -> fetchBackupAsync("A7"));
```

This is a **Java 12+** snippet, where `primary` is `CompletionStage<String>` and `fetchBackupAsync` is defined in the application. The fallback function returns a `CompletionStage<String>`; the operator composes that stage's result automatically. If upstream succeeds, backup does not run.

The **`exceptionallyComposeAsync`** variants (Java 12+) run the backup-selection logic on the default async executor or a specific executor; you must still distinguish **invoking the supplier/handler** from **backup's actual I/O work**. An API like `fetchBackupAsync` may use its own client executor or event loop.

**Do not use `exceptionallyCompose` in code targeting `javac --release 8`**. It is a current API, but it was added after Java 8.

### 10.4. What If the Fallback Also Fails?

```java
CompletionStage<String> result = primary
    .exceptionallyCompose(error -> backupAsync())
    .exceptionally(error -> "NO_DATA");
```

This is a Java 12+ snippet requiring `backupAsync()` to be defined by the application. The second handler can intercept errors from either primary or backup, yet this logic **intentionally hides both errors** with `"NO_DATA"`. Do this only when the contract permits, and ensure sufficient observability into primary/backup failure rates.

## 11. Async Execution: Who Runs the Recovery Function?

`exceptionally` is a **non-async** operator. By `CompletableFuture`'s contract, actions of non-async continuations may run on the thread completing the source or a caller involved in completion. There is no promise it will always run on the ForkJoin common pool.

```java
CompletableFuture<String> promise = new CompletableFuture<>();

CompletableFuture<String> recovered =
    promise.exceptionally(error -> expensiveFallback());

// The thread completing promise may have to run expensiveFallback().
```

This is a snippet requiring `expensiveFallback`. If a network callback calls `completeExceptionally` and the fallback executes a long synchronous DB lookup, you can **block the callback thread**. Consequences include high latency, stalled event loops, or overloading a constrained thread with extra CPU work.

### 11.1. Java 8: Use `handleAsync(..., executor)` to Recover on an Executor

```java
ExecutorService executor =
    Executors.newFixedThreadPool(2);

try {
    CompletableFuture<String> source = new CompletableFuture<>();
    CompletableFuture<String> safe =
        source.handleAsync((value, error) ->
            error == null ? value : "FALLBACK", executor);

    source.completeExceptionally(
        new IllegalStateException("offline"));

    String result = safe.join(); // "FALLBACK"
} finally {
    executor.shutdown();
}
```

This is an in-method snippet requiring `ExecutorService`, `Executors`, and `CompletableFuture`. `handleAsync` runs both success and error cases on the supplied executor, so it is **not identically optimal** to a handler that runs only on the failure branch. Still, it is the straightforward way in **Java 8** when you need control over where recovery logic runs.

If the executor is shut down or rejects tasks, the dependent stage may complete exceptionally per the executor's policy; do not assume having an executor guarantees successful recovery.

### 11.2. Java 12+: `exceptionallyAsync`

`exceptionallyAsync(fn)` and `exceptionallyAsync(fn, executor)` (Java **12+**) express error-only recovery while **scheduling the error handler** asynchronously. They differ from `exceptionallyComposeAsync`: the former returns a value `T`, whereas the latter returns a `CompletionStage<T>`.

```java
CompletionStage<String> safe =
    primary.exceptionallyAsync(
        error -> "FALLBACK", recoveryExecutor);
```

This is a **Java 12+ snippet**, requiring `primary` of type `CompletionStage<String>` and an application-managed `recoveryExecutor` of type `Executor`. These methods **do not exist in Java 8**, though they are supported in modern Java.

### 11.3. Do Not Block a Pool With `join()` Inside the Handler

```java
CompletableFuture<String> risky =
    primary.exceptionally(error -> backupAsync().join());
```

This snippet illustrates **what to avoid**. It turns an asynchronous backup into a **synchronous block**. It can cause starvation if the completion handler and backup share a small executor, especially in complex chains or event loops.

Prefer `handle + thenCompose` (Java 8) or `exceptionallyCompose` (Java 12+) to maintain non-blocking composition.

## 12. Cancellation and Timeouts: Do Not Blindly Recover Every Error

### 12.1. Cancellation Is Also Exceptional Completion

`CompletableFuture.cancel(false)` or `cancel(true)` can complete an unfinished future with `CancellationException`. A dependent `exceptionally` stage can run and return a fallback:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> safe =
    source.exceptionally(error -> "CANCEL_FALLBACK");

source.cancel(false);

// source.isCancelled() == true
// safe.join() == "CANCEL_FALLBACK"
```

However, **should cancellation be turned into success?** Usually **no**, if the user requested to abort the operation. `CancellationException` should be distinguished from transient network errors replaceable by cache.

To preserve cancellation:

```java
CompletableFuture<String> safe = source.exceptionally(error -> {
    Throwable cause = unwrapCompletion(error);
    if (cause instanceof CancellationException) {
        throw (CancellationException) cause;
    }
    return "CACHE";
});
```

This snippet requires `unwrapCompletion` and `CancellationException`. It intentionally **rethrows** cancellation so the new stage remains failed. In complex designs, move cancellation policy to a dedicated orchestration layer rather than deciding in every stage.

**Note:** `CompletableFuture.cancel(true)` does not guarantee interrupting the producer; the `mayInterruptIfRunning` parameter does not directly interrupt the task in this class's implementation. Exceptional completion and stopping real I/O are two different things.

### 12.2. Wait Timeout Differs from Timeout Failing the Future

In Java 8:

```java
try {
    String result = future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Only this get call timed out waiting.
    // The future may still be pending, and exceptionally has not run.
}
```

Snippet requires `future`, `TimeUnit`, `TimeoutException`, and handling the other checked exceptions (`InterruptedException`, `ExecutionException`) at the method level.

`get(timeout, unit)` throws `TimeoutException` to the **waiting caller**, without **automatically calling `completeExceptionally` on the future**. Therefore, an `exceptionally` attached to the future **does not necessarily run just because a timed `get` timed out**.

Starting in **Java 9**, there are:

- `orTimeout(timeout, unit)`: if the future is not done by the deadline, **completes that future itself exceptionally** with `TimeoutException`, allowing recovery handlers to run.
- `completeOnTimeout(value, timeout, unit)`: if incomplete, **completes that future itself normally** with the fallback, so a trailing `exceptionally` does not run for timeouts converted into successes.

Neither cancels the underlying I/O. Manage timeouts/cancellation at the network client or true work source to avoid leaking sockets, threads, and external resources after the wrapper future finishes.

## 13. Composing Multiple Tasks: `thenCombine`, `allOf`, and Error Branches

Because this lesson belongs to **Task Composition**, you need to understand how errors move across branches.

### 13.1. `thenCombine`: Requires Both to Succeed

```java
CompletableFuture<Integer> price =
    CompletableFuture.completedFuture(100);

CompletableFuture<Integer> discount = new CompletableFuture<>();
discount.completeExceptionally(
    new IllegalStateException("discount unavailable"));

CompletableFuture<Integer> total = price
    .thenCombine(discount, (p, d) -> p - d)
    .exceptionally(error -> 100);

// total.join() == 100
```

`thenCombine` requires both sources to apply the combining function. If one source fails, the combined stage fails, and `exceptionally` **on the combined stage** supplies a fallback.

**However**, if you only want "if promo fails, treat discount as 0", it is often better to place recovery **directly on the discount branch before combining**:

```java
CompletableFuture<Integer> safeDiscount =
    discount.exceptionally(error -> 0);

CompletableFuture<Integer> total =
    price.thenCombine(safeDiscount, (p, d) -> p - d);
// total.join() == 100
```

The second approach distinguishes a **price error** (which should block the transaction) from a **discount error** (which can fall back to 0). A handler on the combined result can accidentally mask price errors too, producing wrong prices.

### 13.2. `allOf`: One Branch Failing Fails the Aggregate

```java
CompletableFuture<String> first =
    CompletableFuture.completedFuture("A");
CompletableFuture<String> second = new CompletableFuture<>();
second.completeExceptionally(new IllegalStateException("B failed"));

CompletableFuture<Void> all =
    CompletableFuture.allOf(first, second);

CompletableFuture<String> outcome = all
    .thenApply(ignored -> "ALL_OK")
    .exceptionally(error -> "AGGREGATE_FALLBACK");
```

`allOf` completes once all input futures finish; if any fails, it completes exceptionally. `exceptionally` on `allOf` **receives one representative error**, **not a list of every error** if multiple branches failed. To aggregate errors from all branches, collect results/errors per future individually—for example, mapping each outcome to a success/failure DTO before `allOf`.

Do not silently conclude that the remaining sources **were cancelled** when `allOf` fails. `allOf` does not stop remote tasks; manage resources/cancellation per business logic.

### 13.3. `anyOf` Is Not "Fastest Success"

`CompletableFuture.anyOf` completes when **one of the futures** completes, taking the winning branch's success or failure state. If one source fails quickly, `anyOf` can report an error even if another source would succeed moments later. Attaching `exceptionally` to `anyOf` can trigger a fallback prematurely.

If business logic needs the **first successful result**, build an intentional success selector (and define a policy when all sources fail), rather than assuming `anyOf` always picks success. Likewise, do not treat cancelling the aggregate as an automatic mechanism to stop all sources.

### 13.4. Recovery Placement Changes Composition Semantics

```text
A --------\
           thenCombine --> exceptionally  : fallback for errors of the whole aggregate
B --------/

A ----------------------\
                         thenCombine       : fallback only for B's errors
B --> exceptionally ----/
```

When data branches carry different business weights, choosing whether to place handlers **on a specific branch** or **after composition** is critical.

## 14. Distinguishing Fallback, Retry, and Circuit Breaker

Three concepts often appear together yet are distinct:

- **Fallback:** replaces a failure with **another value** or **another stage**. `exceptionally` and `exceptionallyCompose` fulfill this role.
- **Retry:** **re-executes** an operation under a policy governing attempt count, backoff, timeout, and idempotency. Simply attaching a handler does not retry.
- **Circuit breaker:** avoids sending more calls to a failing dependency based on statistics/state; may fail fast or return a fallback immediately depending on application design.

### 14.1. Retries Must Be Bounded

An anti-pattern:

```java
// Illustrates a design flaw only: unbounded retries.
CompletableFuture<String> endless =
    remoteCall().exceptionally(error -> remoteCall().join());
```

It only runs the backup once in the snippet rather than truly looping endlessly, yet putting such logic into unbounded recursion or using the same blocking `join` pattern can congest or take down the dependency. The right approach sets a **maximum retry count**, delay with jitter, timeouts, cancellation, and retries only genuinely transient errors.

For payment POSTs or side-effecting operations, retries must carry **idempotency** or transactional guarantees; do not rely solely on `CompletableFuture` completion mechanics.

### 14.2. Avoid Unmonitored Fallback Cascades

```text
Primary fails -> Backup A fails -> Backup B fails -> "EMPTY"
```

This can be a useful architecture if the domain tolerates degraded data. However, if every failure turns into `"EMPTY"` with no metrics, the system may falsely display "no data available" when the system is actually **unreachable**.

Define clearly:

- Which errors are recoverable and which must propagate.
- Which values are permitted as fallbacks.
- Timeouts for primary and backup.
- Maximum concurrency / executor resources.
- Metadata indicating degraded state for UI, logs, SLOs, and alerts.
- When fallbacks must be disabled to prevent stale data beyond safe limits.

## 15. Runnable Java Program: All Recovery Branches

The **Java 8-compatible** example below avoids `failedFuture` (Java 9+) and `exceptionallyCompose`/`exceptionallyAsync` (Java 12+). All outcomes are deterministic; only one illustrative async task runs on a dedicated executor, and the program calls `join` before printing so stdout does not depend on thread scheduling.

Create **CompletableFutureExceptionalRecoveryDemo.java**:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public class CompletableFutureExceptionalRecoveryDemo {
    static <T> CompletableFuture<T> failed(Throwable error) {
        CompletableFuture<T> future = new CompletableFuture<>();
        future.completeExceptionally(error);
        return future;
    }

    static String causeType(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException ||
                current instanceof ExecutionException) &&
                current.getCause() != null) {
            current = current.getCause();
        }
        return current.getClass().getSimpleName();
    }

    static CompletableFuture<String> backup(String key) {
        return CompletableFuture.completedFuture("backup:" + key);
    }

    static CompletableFuture<String> fallbackStageJava8(
            CompletableFuture<String> primary, String key) {
        return primary.handle((value, error) ->
            error == null
                ? CompletableFuture.completedFuture(value)
                : backup(key)
        ).thenCompose(Function.identity());
    }

    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();
        CompletableFuture<String> success =
            CompletableFuture.completedFuture("ORIGINAL")
                .exceptionally(error -> {
                    calls.incrementAndGet();
                    return "FALLBACK";
                });
        System.out.println("Success passes: " + success.join());
        System.out.println("Recovery calls on success: " + calls.get());

        CompletableFuture<String> primary = new CompletableFuture<>();
        CompletableFuture<String> recovered =
            primary.exceptionally(error -> "CACHED");
        System.out.println("Recovered pending before: " + recovered.isDone());
        System.out.println("Primary exceptional completion: " +
            primary.completeExceptionally(new IllegalStateException("offline")));
        System.out.println("Recovered value: " + recovered.join());
        System.out.println("Primary still exceptional: " +
            primary.isCompletedExceptionally());
        System.out.println("Recovered exceptional: " +
            recovered.isCompletedExceptionally());

        try {
            primary.join();
        } catch (CompletionException error) {
            System.out.println("Original join cause: " + causeType(error));
        }
        try {
            primary.get();
        } catch (ExecutionException error) {
            System.out.println("Original get cause: " + causeType(error));
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AssertionError(error);
        }

        CompletableFuture<Integer> early =
            CompletableFuture.completedFuture("not-a-number")
                .exceptionally(error -> "0")
                .thenApply(Integer::parseInt);
        CompletableFuture<Integer> late =
            CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt)
                .exceptionally(error -> 0);
        System.out.println("Early handler misses later error: " +
            early.isCompletedExceptionally());
        System.out.println("Late handler recovers: " + late.join());

        CompletableFuture<String> nullSource =
            failed(new IllegalStateException("offline"));
        CompletableFuture<String> nullFallback =
            nullSource.exceptionally(error -> null);
        System.out.println("Null fallback is success: " +
            !nullFallback.isCompletedExceptionally());
        System.out.println("Null fallback is null: " +
            (nullFallback.join() == null));

        CompletableFuture<String> handlerSource =
            failed(new IllegalStateException("offline"));
        CompletableFuture<String> handlerFailure =
            handlerSource.exceptionally(error -> {
                throw new IllegalArgumentException("invalid fallback");
            });
        System.out.println("Handler failure is exceptional: " +
            handlerFailure.isCompletedExceptionally());
        try {
            handlerFailure.join();
        } catch (CompletionException error) {
            System.out.println("Handler failure cause: " + causeType(error));
        }

        CompletableFuture<String> handleSource =
            failed(new IllegalStateException("offline"));
        CompletableFuture<Integer> handled =
            handleSource.handle((value, error) ->
                error == null ? value.length() : 77);
        System.out.println("handle changes type: " + handled.join());

        AtomicInteger observed = new AtomicInteger();
        CompletableFuture<String> observedSource =
            failed(new IllegalStateException("offline"));
        CompletableFuture<String> observedStage =
            observedSource.whenComplete((value, error) ->
                observed.incrementAndGet());
        System.out.println("whenComplete observer calls: " + observed.get());
        System.out.println("whenComplete remains failed: " +
            observedStage.isCompletedExceptionally());

        CompletableFuture<String> cancelled = new CompletableFuture<>();
        CompletableFuture<String> cancellationRecovery =
            cancelled.exceptionally(error -> "CANCEL_FALLBACK");
        System.out.println("Cancel succeeded: " + cancelled.cancel(false));
        System.out.println("Source cancelled: " + cancelled.isCancelled());
        System.out.println("Cancellation recovered value: " +
            cancellationRecovery.join());

        CompletableFuture<String> backupPrimary =
            failed(new IllegalStateException("backend down"));
        System.out.println("Composed backup: " +
            fallbackStageJava8(backupPrimary, "A7").join());
        System.out.println("Composed success: " +
            fallbackStageJava8(
                CompletableFuture.completedFuture("LIVE"), "A7").join());

        CompletableFuture<Void> all = CompletableFuture.allOf(
            CompletableFuture.completedFuture("OK"),
            failed(new IllegalStateException("one dependency failed")));
        System.out.println("allOf recovery: " +
            all.thenApply(ignored -> "ALL_OK")
               .exceptionally(error -> "AGGREGATE_FALLBACK").join());

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> asyncSource =
                failed(new IllegalStateException("down"));
            CompletableFuture<String> asyncRecovery =
                asyncSource.handleAsync((value, error) ->
                    error == null ? value : "EXECUTOR_FALLBACK", executor);
            System.out.println("handleAsync recovery: " + asyncRecovery.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile and run on a modern JDK (the `--release 8` option ensures no post-Java-8 APIs are used):

```bash
javac --release 8 -encoding UTF-8 CompletableFutureExceptionalRecoveryDemo.java
java CompletableFutureExceptionalRecoveryDemo
```

**Exact stdout:**

```text
Success passes: ORIGINAL
Recovery calls on success: 0
Recovered pending before: false
Primary exceptional completion: true
Recovered value: CACHED
Primary still exceptional: true
Recovered exceptional: false
Original join cause: IllegalStateException
Original get cause: IllegalStateException
Early handler misses later error: true
Late handler recovers: 0
Null fallback is success: true
Null fallback is null: true
Handler failure is exceptional: true
Handler failure cause: IllegalArgumentException
handle changes type: 77
whenComplete observer calls: 1
whenComplete remains failed: true
Cancel succeeded: true
Source cancelled: true
Cancellation recovered value: CANCEL_FALLBACK
Composed backup: backup:A7
Composed success: LIVE
allOf recovery: AGGREGATE_FALLBACK
handleAsync recovery: EXECUTOR_FALLBACK
```

### 15.1. Group-by-Group Output Explanation

- **First two lines:** The source succeeded with `"ORIGINAL"`, so `exceptionally` did not run and `AtomicInteger` stayed 0. This proves the handler is only for the failure path.
- **Pending then failing:** `recovered.isDone()` is initially `false`. Once `primary.completeExceptionally(...)` is called, the handler returns `"CACHED"`. The source remains exceptional while the new stage succeeds.
- **`join` vs `get`:** On a failed source, `join()` uses `CompletionException` and `get()` uses `ExecutionException`; the code inspects the underlying cause of both without comparing raw error messages.
- **Handler placement:** `exceptionally` placed **before** `Integer.parseInt` cannot recover an error occurring later; placed **after** parse, it returns 0.
- **Null fallback:** Returning `null` from the handler can complete the stage normally; that is not a pending state.
- **Handler throws:** Recovery ran but failed itself; the recovery stage carries the new `IllegalArgumentException`.
- **`handle` vs `whenComplete`:** `handle` produces an `Integer` value of 77; `whenComplete` increments the counter once without altering the source's error.
- **Cancellation:** Cancellation is exceptional completion, so the handler can convert it into a fallback. The example does this to demonstrate the contract, **not as a recommendation to swallow cancellations in production**.
- **Stage-based fallback:** `fallbackStageJava8` uses `handle` + `thenCompose`; for a failed source it fetches `"backup:A7"`, while a succeeding source keeps `"LIVE"`.
- **`allOf`:** When one dependency fails, the aggregate fails; `exceptionally` on the aggregate turns it into `"AGGREGATE_FALLBACK"`.
- **Executor:** `handleAsync` with a dedicated executor returns `"EXECUTOR_FALLBACK"`, guaranteed complete via `join` before printing. The executor is shut down afterward.

## 16. Designing Error Recovery in Real Applications

### 16.1. Recover Only Permitted Errors

Consider a shipping-rate API: if the quoting service temporarily fails to respond, using a cached rate with a valid TTL may be acceptable. However, if the failure is **unauthorized**, **invalid signature**, **invalid payment amount**, or **cancelled by the user**, do not turn everything into a default rate.

A classification pattern:

```java
CompletableFuture<String> safe =
    primary.exceptionally(error -> {
        Throwable cause = unwrapCompletion(error);
        if (cause instanceof IllegalArgumentException) {
            throw new CompletionException(cause); // unrecoverable error
        }
        return "CACHED"; // valid only if contract permits
    });
```

This snippet requires `primary`, the `unwrapCompletion` helper, and importing `CompletionException`; it only illustrates **having a rethrow branch**, not a rule that `IllegalArgumentException` is always unrecoverable. In production, define domain exception taxonomies and explicit policies rather than blindly catching/recovering `Throwable`.

### 16.2. Telemetry Before and After Recovery

Once a future is recovered, downstream may see only **success**. Therefore, an "error rate" metric that only counts exceptional completions at the final stage can miss backend failures that were masked by fallbacks.

Track separately:

- `primary_failure_count`: how often the primary source fails.
- `fallback_success_count`: how often fallback delivers a result.
- `fallback_failure_count`: how often fallback also fails.
- `degraded_response_count`: responses that technically succeeded but at lower quality.
- Latency, in-flight task count, executor saturation, and actual network client timeouts.

Do not throw errors from metrics/loggers when `whenComplete`'s intent is purely observation; if guaranteed log delivery is required, design a dedicated transaction/queue.

### 16.3. Preserving Error Details Without Leaking Them

Do not send `Throwable.toString()`, full stack traces, or remote response bodies to end users. An API can return an error code like `REMOTE_UNAVAILABLE`, a `DEGRADED` status, or a domain object, while internal logs retain correlation IDs and redacted details.

If the fallback fails, consider retaining the original error as cause/suppressed inside the error object when needed for audits. Avoid erasing all traces by returning `null` for every exception.

### 16.4. Resource Coordination for Asynchronous Fallbacks

A fallback can generate extra load right when the primary is failing en masse, triggering a **retry storm** or overloading the backup. Ensure:

- Limits on open requests/connections to the backup.
- I/O timeouts and an overall request deadline.
- Not holding a worker thread just to `join()` an asynchronous backup.
- Circuit breakers or load shedding if the backup also saturates.
- Handling late callbacks and listener cleanup.
- Never creating an `ExecutorService` per request and forgetting `shutdown`.

`exceptionally` handles **result flow**, not distributed-system resource policies.

## 17. Common Mistakes to Avoid

### 17.1. Thinking `exceptionally` Runs on Success

No. `exceptionally` invokes the recovery function only when the **source stage completes exceptionally**. To run on both branches, use `handle` or `whenComplete` as appropriate.

### 17.2. Thinking the Handler Mutates the Source Future

No. It returns a **new stage**, while the source still holds the error. Retain or return the `recovered` stage to callers.

### 17.3. Placing the Handler Before the Throwing Step

`exceptionally(...).thenApply(parse)` cannot catch errors from `parse`. Place the handler **after** the segment needing recovery or branch appropriately.

### 17.4. Returning a Fallback of the Wrong Type `T`

`CompletableFuture<Integer>.exceptionally(error -> "zero")` does not type-check. Return an `Integer` value or change types with `handle`/another domain model.

### 17.5. Returning `null` Thinking It Means Pending

`exceptionally(error -> null)` creates a stage **succeeding with null**. Subsequent continuations that do not check for null can throw NPE.

### 17.6. Inspecting Cause via Message Strings

Errors in dependent stages may be wrapped in `CompletionException`. Check error types/causes appropriately instead of relying on `ex.getMessage().contains(...)`.

### 17.7. Catching Every Cancellation and Returning Success

Cancellation usually means the user or task was aborted. Recover only if the domain explicitly permits it; otherwise rethrow/propagate.

### 17.8. Treating `get(timeout,unit)` Expiration as a Failed Future

Incorrect. `TimeoutException` may belong only to the **waiting call**; the future remains pending. Distinguish this from `orTimeout`/`completeOnTimeout` (Java 9+), which finalize the future.

### 17.9. Treating `exceptionally` as Retry

It does not automatically re-run the supplier or I/O. Retries require re-invoking the task under a strategy with bounded attempts, backoff, and idempotency.

### 17.10. Blocking with `backupAsync().join()` Inside the Handler

Can cause starvation or deadlock on bounded executors. Use `handle(...).thenCompose(...)` in Java 8 or `exceptionallyCompose` (Java 12+).

### 17.11. Confusing `whenComplete` with Recovery

`whenComplete` is primarily for observing results/errors. To replace an error with a result, use `exceptionally` or `handle`.

### 17.12. Forgetting Errors Thrown by the Handler Itself

If the fallback throws an exception, the expected recovered stage becomes exceptional. Test both **source failure** and **fallback failure**, not only the happy path.

### 17.13. Assuming Non-Async Continuations Always Run in the Background

`exceptionally` may run on the thread completing upstream. For heavy work, use an executor or an appropriate composition API.

### 17.14. Assuming `allOf` Automatically Collects All Error Causes

`allOf` provides exceptional completion of the aggregate stage, not a complete report of every source error. To report all errors, collect each branch's outcome individually.

### 17.15. Using `exceptionallyCompose` in Java 8

`exceptionallyCompose` and `exceptionallyAsync` exist since Java 12; do not use them in Java 8 source. `failedFuture`/`orTimeout` exist since Java 9. Distinguish **modern APIs** from **APIs available in your build target**.

### 17.16. Swallowing Critical Errors With Constants

Returning `0` for payment-check failures or `"EMPTY"` for unreachable data can corrupt system semantics. Use fallbacks only when the domain explicitly allows degraded mode.

## 18. Decision Table

| Scenario | Appropriate solution | Watch out for |
| --- | --- | --- |
| Value already succeeded, keep as-is | No handler needed, or pass-through `exceptionally` | Handler does not run |
| Remote fails, cached fallback available | `exceptionally(error -> cached)` | Check TTL / cache policy |
| Handler needs to convert `T` to `U` | `handle((value,error) -> ...)` | Runs on both states |
| Only log error and forward | `whenComplete((value,error) -> ...)` | Do not throw from logger |
| Backup returns `CompletionStage<T>` in Java 8 | `handle(...).thenCompose(...)` | Do not block with `join` |
| Backup returns stage in Java 12+ | `exceptionallyCompose(...)` | Distinguish fallback path |
| Recovery needs dedicated executor in Java 8 | `handleAsync(..., executor)` | Runs both branches on executor |
| Error-only recovery running async in Java 12+ | `exceptionallyAsync(...)` | Manage executor |
| Need the root cause | Inspect `CompletionException.getCause()` | Do not rely on message text |
| Source future cancelled | Check for `CancellationException` | Do not swallow cancellations by default |
| Wait timeout in Java 8 | `get(timeout, TimeUnit)` | Future is not completed automatically |
| Recover branch B's error in `thenCombine` | Wrap B with `exceptionally` before combining | Do not mask A's errors |
| Recover aggregate error of `allOf` | Handler on aggregate | Cannot infer all causes |
| Need retry with backoff | Separate retry workflow | Do not treat `exceptionally` as retry |
| High accuracy: payment/permission | Preserve failure or use domain result | Do not fabricate fake success |
| Unit testing recovery | Manually completed/failed futures | Avoid sleep/race dependencies |

## 19. Self-Practice Questions and Answers

**1.** Does `exceptionally` run when the source stage succeeds with `null`?  
**Answer:** No. That is still a normal completion.

**2.** Does `exceptionally(error -> -1)` turn an already-failed source future into a successful one?  
**Answer:** No. It creates a **dependent stage** that succeeds with `-1` if the handler returns normally.

**3.** Why does `completedFuture("abc").exceptionally(...).thenApply(Integer::parseInt)` still fail?  
**Answer:** The parse error happens **after the handler**; the handler only saw the preceding stage's successful `"abc"`.

**4.** Difference between `exceptionally` and `handle`?  
**Answer:** `exceptionally` calls its callback only on failure and preserves type `T`; `handle` calls its callback on both success and failure and can produce type `U`.

**5.** Is `whenComplete` the primary way to replace a failure with a fallback?  
**Answer:** No; it is mainly for observation and normally preserves the source outcome.

**6.** If the fallback function throws `IllegalArgumentException`, does the recovered stage succeed?  
**Answer:** No. It fails with the handler's error, typically seen via `CompletionException` on `join`.

**7.** Is `error` in `exceptionally` always the original root exception?  
**Answer:** No. It may be a `CompletionException` wrapping the cause; inspect wrappers/causes as appropriate.

**8.** Does `CompletableFuture.cancel(true)` guarantee interrupting running I/O?  
**Answer:** No. Cancellation on `CompletableFuture` does not mean cancelling producer resources.

**9.** Is `exceptionally(error -> null)` a syntax error or exceptional completion?  
**Answer:** Neither. It can **succeed with null**, provided the result type is a reference type.

**10.** When `get(timeout,unit)` times out, is the future's `exceptionally` guaranteed to run?  
**Answer:** No. The `get` call can throw `TimeoutException` locally while the future remains pending.

**11.** If a backup returns a future in Java 8, how do you avoid `join`?  
**Answer:** Use `handle` to pick the stage (success/backup) and then `thenCompose` to flatten.

**12.** Which version introduced `exceptionallyCompose`?  
**Answer:** Java 12, supported on modern JDKs.

**13.** How do `exceptionallyAsync` and `exceptionallyComposeAsync` differ in fallback return type?  
**Answer:** The former returns a value `T`; the latter returns a `CompletionStage<T>` to compose.

**14.** In `thenCombine`, if the discount branch fails while price is valid, where should the fallback go if only discount is allowed to fail?  
**Answer:** Place `exceptionally` on the discount branch **before** `thenCombine`.

**15.** Does `allOf` provide a complete list of all source errors?  
**Answer:** No. To collect every error, collect each source's outcome individually.

**16.** Why shouldn't you return `0` for every failure reading a monetary amount?  
**Answer:** Because `0` can be interpreted as a real amount of zero when the data source actually failed, leading to wrong decisions.

**17.** To run a fallback on an executor in Java 8, what is the closest API?  
**Answer:** `handleAsync(..., executor)` (runs for both success and failure), or design non-blocking composition using the backup's executor.

**18.** Why is monitoring error rates only at the final stage insufficient when using `exceptionally`?  
**Answer:** Many upstream errors have been converted into successful results, so you need metrics for primary failures, fallback successes, and degraded responses.

## 20. Official Documentation and API Versions

All primary APIs covered in this lesson remain actively maintained. Features added after Java 8 are marked clearly so readers do not confuse **"Java 8-compatible"** with **"modern Java"**:

- [`CompletionStage` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html): `exceptionally`, `handle`, `whenComplete`, propagation, `thenCompose`, and `Since: 12` for `exceptionallyAsync`/`exceptionallyCompose`.
- [`CompletableFuture` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `completeExceptionally`, `join`, `get`, `isCompletedExceptionally`, `cancel`, `allOf`, `anyOf`, and non-async continuation policy.
- [`CompletionException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionException.html): unchecked wrapper for failures in pipelines.
- [`ExecutionException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutionException.html): failure reported via `Future.get`.
- [`Future` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeouts, cancellation, and waiting for results.
- [`ExecutorService` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle-managed executor for `handleAsync` and continuations.
