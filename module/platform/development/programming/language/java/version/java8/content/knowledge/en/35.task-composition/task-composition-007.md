# CompletableFuture.handle: Transforming Both Results and Exceptions (Java 8+)

## 1. The Problem: A Pipeline Has Two Possible Completions

In a Java service, a task loading order information may return a successful result, or complete exceptionally because a dependent service fails to respond. The application needs to **transform both outcomes** into a usable value: build a display DTO on success, or return an intentional fallback state on failure.

That is the classic use case for **CompletableFuture.handle**. This method has belonged to **CompletionStage** since Java 8 and continues to be supported in modern Java releases.

Short example:

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(21);

CompletableFuture<String> displayed =
        source.handle((value, error) ->
                error == null ? "OK:" + (value * 2) : "FALLBACK");

System.out.println(displayed.join()); // OK:42
~~~

**handle** takes **two parameters**: the normal result **value** and the exception **error**. It runs once the source stage has completed **normally or exceptionally**. The callback returns **a new value U**; that value completes the new dependent stage.

Key points to distinguish from the start:

- **handle can recover from errors**, though it is not required to recover.
- **handle can transform successful results** and change the data type.
- **If the handle callback itself throws an exception**, the stage produced by handle still completes exceptionally.
- **handle does not modify the source stage's result/error**. It creates a new stage with a new outcome.
- **handle does not by default run on another thread**. To get asynchronous scheduling, use the `handleAsync` overloads.

This lesson examines the signature, value/error flow, nulls, exception wrapping, cancellation, pipeline chaining, differences from `exceptionally`/`whenComplete`/`thenApply`, `handleAsync`, choosing fallbacks, and testing with runnable Java programs.

## 2. CompletionStage and the Signature of handle

**CompletableFuture<T>** is an implementation of **CompletionStage<T>** and **Future<T>**. It represents a result that may not yet be ready, may have succeeded, or may have completed exceptionally.

API signature, written from the perspective of a stage producing T:

~~~java
<U> CompletionStage<U> handle(
        BiFunction<? super T, Throwable, ? extends U> fn);
~~~

This is the **CompletionStage** signature. On a **CompletableFuture<T>** instance, the method implementation returns **CompletableFuture<U>**.

**BiFunction** belongs to **java.util.function** and takes two inputs and returns one result:

~~~java
U apply(T value, Throwable error);
~~~

This is a conceptual signature: in real Java code, the callback is passed as a lambda or BiFunction rather than declaring a standalone `U apply` method outside a class.

With a lambda:

~~~java
CompletableFuture<String> outcome =
        source.handle((value, error) -> {
            if (error != null) {
                return "NOT_AVAILABLE";
            }
            return "VALUE:" + value;
        });
~~~

In the snippet above, **source** is assumed to be **CompletableFuture<Integer>**. Type T = Integer; type U = String. Both the success branch and error branch return a String, so the resulting stage is `CompletableFuture<String>`.

**Difference from thenApply:** `thenApply`'s callback only receives T and only runs after normal completion. `handle`'s callback receives both the result and the exception, and is invoked with the appropriate arguments in both cases.

## 3. What Do the Two Parameters value and error Actually Receive?

When the source stage completes:

| Source outcome | `value` parameter | `error` parameter | Is `handle` called? |
| --- | --- | --- | --- |
| Normal with non-null T value | Value T | null | Yes |
| Normal with null value | null | null | Yes |
| Exceptional completion | null | Non-null Throwable | Yes |
| Incomplete | Not yet called | Not yet called | Not yet |

Note: **`value == null` does not mean the stage failed**. A `CompletableFuture` can complete normally with null:

~~~java
CompletableFuture<String> empty =
        CompletableFuture.completedFuture(null);

String status = empty.handle((value, error) ->
        error != null ? "FAILED"
                : value == null ? "SUCCESS_WITH_NULL" : value).join();
// SUCCESS_WITH_NULL
~~~

Safe rule when branching:

~~~java
if (error != null) {
    // Exceptional completion.
} else {
    // Normal completion; value may still be null.
}
~~~

If business rules forbid null results, check for null in the normal branch and convert it into an explicit domain status. Do not rely solely on **`value != null`** to conclude that source succeeded.

**Throwable error** does not always have the exact same class as the original exception thrown deeper in a pipeline callback. An error may be wrapped in **CompletionException** by a dependent stage. Reading the root cause is covered in a later section.

## 4. Comparing thenApply, exceptionally, whenComplete, and handle

| Method | When is callback called? | What does callback receive? | Can it change type T to U? | Primary goal |
| --- | --- | --- | --- | --- |
| **thenApply(fn)** | When parent succeeds | T | Yes | Transform a successful value |
| **exceptionally(fn)** | When parent fails | Throwable | No, stays T | Return a fallback of the same type T |
| **whenComplete(action)** | Both success and failure | T or null, Throwable or null | No, same type T | Observe outcome, log/record metrics |
| **handle(fn)** | Both success and failure | T or null, Throwable or null | Yes | Transform outcome into U |

**thenApply** fits when you only need to turn a valid value into another value without altering the failure path. **exceptionally** fits when you only need a same-type fallback value without transforming the success path.

**whenComplete** is suitable for observation and side effects, not designed to replace the result/error with another value. **handle** is used when you need active control to choose a new result on **both branches**.

Example with a callback returning String:

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(7);

CompletableFuture<String> translated =
        source.handle((value, error) ->
                error == null ? "SEVEN:" + value : "UNAVAILABLE");
~~~

**Cannot be replaced directly with exceptionally**, because `exceptionally` on `CompletableFuture<Integer>` must provide an Integer value, not a String.

**Choose by semantics:** rather than reaching for `handle` whenever exceptions are involved, pick the API that expresses intent most clearly.

## 5. handle Converts a Successful Result to Another Type

An application example receives a numeric value from a service, while the UI needs a display string:

~~~java
CompletableFuture<Integer> amount =
        CompletableFuture.completedFuture(500);

CompletableFuture<String> text =
        amount.handle((value, error) -> {
            if (error != null) {
                return "Unable to retrieve amount";
            }
            return "Amount: " + value;
        });

System.out.println(text.join());
// Amount: 500
~~~

From **CompletableFuture<Integer>**, this converts to **CompletableFuture<String>**. Success maps to one string; failure maps to a fallback message. Both transformations are explicit inside the same callback.

A stronger design returns an **Outcome<T>** type or a DTO with status/value fields instead of a display string. Importantly, **do not mistake the String "Unable to retrieve amount" for a genuine business success**; downstream stage consumers must know it is a fallback state.

**handle runs after the parent stage finishes**; it does not recreate the request or re-invoke the source task. If you want retries, implement a dedicated policy and mechanism rather than using handle and assuming retries happen automatically.

## 6. handle Recovers Errors Into a Normal Result

A source completed exceptionally:

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<Integer> safe =
        source.handle((value, error) ->
                error == null ? value : -1);

source.completeExceptionally(
        new IllegalStateException("service-down"));

System.out.println(safe.join()); // -1
~~~

When source fails, the handle callback is invoked with **error != null**. Because the callback **returns -1 normally**, stage **safe** completes normally with -1.

**However, source itself remains completed exceptionally.**

~~~java
System.out.println(source.isCompletedExceptionally());
// true
~~~

This matters greatly in task composition: recovering on one branch does not alter the outcome of other branches registered on source.

**Fallbacks must be meaningful:** if -1 could be valid domain data, downstream stages cannot distinguish real results from fallbacks. In serious business logic, use a type carrying status, a published default, or keep propagating the error.

## 7. handle Does Not Automatically Change Other Pipeline Branches

Suppose a future fails and has two dependent stages:

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<Integer> recovered =
        source.handle((value, error) ->
                error == null ? value : -1);

CompletableFuture<Integer> skipped =
        source.thenApply(value -> value + 1);

source.completeExceptionally(
        new IllegalArgumentException("bad-input"));
~~~

Outcome:

- **recovered** completes normally with **-1** because handle recovers the error.
- **skipped** completes exceptionally: the `thenApply` callback **does not run** because source did not complete normally.
- **source** still remains completed exceptionally.

To run a `thenApply` step after recovery, chain it off **recovered**:

~~~java
CompletableFuture<Integer> continued =
        recovered.thenApply(value -> value + 10);

// continued.join() = 9
~~~

**The returned stage is the next node in the dependency graph.** Holding a reference to source and calling other methods on source creates separate branches. There is no "global exception override" from a single handle call.

## 8. Handling null Properly

**CompletableFuture.completedFuture(null)** is a normal completion. Therefore:

~~~java
CompletableFuture<String> nullable =
        CompletableFuture.completedFuture(null);

CompletableFuture<String> checked =
        nullable.handle((value, error) -> {
            if (error != null) {
                return "ERROR";
            }
            if (value == null) {
                return "EMPTY_RESULT";
            }
            return value;
        });
~~~

When source succeeds with null, the callback sees **(value=null, error=null)**. The stage returns `"EMPTY_RESULT"`, not `"ERROR"`.

Many real-world bugs stem from writing:

~~~java
// Wrong if a null result is permitted:
source.handle((value, error) ->
        value != null ? value : fallback);
~~~

If source succeeds with null, that expression still picks fallback, erasing the distinction between **data not found** and **system failure**.

Decide each case explicitly:

1. Source completed exceptionally.
2. Source succeeded with a valid non-null value.
3. Source succeeded with null (if permitted by contract).

If all three must be distinguished, a result type with an explicit status is better than sentinel values like -1, null, or `"UNKNOWN"`.

## 9. handle Callback Itself Throwing an Exception

**handle is not an infallible safe zone.** The callback can throw due to logic bugs, invalid data, or a secondary operation failing.

~~~java
CompletableFuture<Integer> stage =
        CompletableFuture.completedFuture(5)
                .handle((value, error) -> {
                    throw new IllegalArgumentException("handler-bug");
                });

System.out.println(stage.isCompletedExceptionally());
// true
~~~

Here the **source stage succeeded**, yet the **handle** callback threw, so the returned stage **completes exceptionally**.

Handling can be attached in a subsequent step:

~~~java
CompletableFuture<Integer> safe =
        stage.exceptionally(error -> -9);

// safe.join() = -9
~~~

Do not catch every Throwable and blindly convert it into 0. Some errors are programming bugs, invariant violations, resource exhaustion, or incidents that must be observed and propagated. **Error recovery requires a policy**; when safe recovery is impossible, preserve the failure branch.

If the callback must perform heavy I/O, throwing is not the only reason to consider an Executor; blocking behavior matters too.

## 10. CompletionException, Root Cause, and Avoiding Blind Unwrapping

In CompletableFuture, an error from an earlier callback may travel through dependent stages wrapped in a **CompletionException** holding a cause. Calling **join()** on an exceptionally completed future typically throws CompletionException (except cases like direct cancellation per contract).

Example:

~~~java
CompletableFuture<Integer> parsed =
        CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt);
~~~

**NumberFormatException** occurs during parsing; the dependent stage completes exceptionally. A handler attached afterward may receive a Throwable wrapping the cause.

When root-cause classification is genuinely needed, unwrap in a controlled way:

~~~java
static Throwable root(Throwable error) {
    while ((error instanceof CompletionException
            || error instanceof ExecutionException)
            && error.getCause() != null) {
        error = error.getCause();
    }
    return error;
}
~~~

This is a **class method** requiring `import java.util.concurrent.*;`. It only peels off common wrappers and stops when no cause remains; it is not a mandatory rule for every application.

**Not every Throwable needs unwrapping.** If a service contract defines a specific exception type, honor that contract. In logs or client responses, never expose raw stack traces or internal messages that could contain sensitive data.

**Do not erase the distinction between transient and permanent errors.** A timeout might justify a cached fallback; an authentication/authorization error usually must not quietly turn into "successful" data.

## 11. Cancellation Is Also a Form of Exceptional Completion

**CompletableFuture.cancel(...)** transitions an incomplete future to cancelled state with `CancellationException`. For CompletableFuture, cancellation is treated as a form of exceptional completion.

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<String> observed =
        source.handle((value, error) ->
                error == null ? "OK" : "CANCELLED_OR_FAILED");

source.cancel(false);

System.out.println(observed.join());
// CANCELLED_OR_FAILED
System.out.println(source.isCancelled());
// true
~~~

**handle can still run** after source cancellation, because its callback triggers on exceptional completion. However, if the handler returns a normal fallback value, **the new stage can complete normally**, even though source was cancelled.

Thus you should not convert every cancellation into "success" if users or services genuinely need to distinguish **cancelled** from **transient failure**.

**Cancellation mechanics note:** cancelling a CompletableFuture does not automatically stop running upstream work, undo side effects, or guarantee interrupting a worker thread. Applications need a separate resource-cancellation protocol if execution itself must stop.

In production code, to handle cancellation differently from other failures, check the exception type per contract after considering wrappers rather than assuming `error != null` always has the same cause.

## 12. How handle, exceptionally, and whenComplete Differ in Outcome Transformation

Three common error-handling methods:

**exceptionally** runs only on error, returning a fallback **of the same type T**:

~~~java
CompletableFuture<Integer> safe =
        CompletableFuture.completedFuture("invalid")
                .thenApply(Integer::parseInt)
                .exceptionally(error -> -1);
~~~

**handle** runs on both outcomes, and can return **U different from T**:

~~~java
CompletableFuture<String> outcome =
        CompletableFuture.completedFuture("invalid")
                .thenApply(Integer::parseInt)
                .handle((value, error) ->
                        error == null ? "NUMBER:" + value : "INVALID_NUMBER");
~~~

**whenComplete** runs on both outcomes, but is designed to **observe**, not replace the outcome:

~~~java
CompletableFuture<Integer> observed =
        CompletableFuture.completedFuture(4)
                .whenComplete((value, error) ->
                        System.out.println("observed: " + value));
~~~

If source completes exceptionally, `whenComplete` normally returns a stage preserving the source's error outcome (aside from contract-defined exception precedence rules if the observer itself throws).

| Feature | exceptionally | whenComplete | handle |
| --- | --- | --- | --- |
| Error path only | Yes | No | No |
| Runs on both success and error | No | Yes | Yes |
| Can return a different type than T | No | No | Yes |
| Primarily used for logging/metrics | No | Yes | No |
| Designed to recover/change outcome | Yes, error branch | No | Yes, both branches |
| If callback throws | Returned stage fails | Depends on source and error-priority rules | Returned stage fails |

**whenComplete is not identical to a try's finally block** in every respect. It observes completion, yet can still produce a failed stage if the observer throws; and it does not manage resources or roll back side effects automatically.

## 13. Placement of handle in a Chain Changes Semantics

The same operation handles errors differently depending on where `handle` is placed.

**Handle before a subsequent step:**

~~~java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("bad")
                .thenApply(Integer::parseInt)
                .handle((value, error) ->
                        error == null ? value : -1)
                .thenApply(value -> value + 10);

// result.join() = 9
~~~

Here the parse error is converted to -1; the subsequent `thenApply` **runs normally** with fallback -1.

**Handle before a step that can throw:**

~~~java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("bad")
                .handle((value, error) ->
                        error == null ? value : "0")
                .thenApply(Integer::parseInt);

// result.join() throws because "bad" is not a number.
~~~

In the second example, `handle` does not fix `"bad"` because the initial source completed normally, so the parse error arises **after handle** and is not caught by the earlier handler.

**Lesson:** `handle` only observes the outcome of **the stage it is directly attached to**, not every future stage created later. To handle a parse error, attach the handler **after** the parse or adjust the pipeline structure.

## 14. Complete Java 17 Program: Success, Error, Null, Cancellation

Create **`HandleOutcomesDemo.java`**:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class HandleOutcomesDemo {
    static Throwable root(Throwable error) {
        while ((error instanceof CompletionException
                || error instanceof ExecutionException)
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    public static void main(String[] args) {
        CompletableFuture<Integer> success =
                CompletableFuture.completedFuture(21);
        CompletableFuture<String> mapped =
                success.handle((value, error) ->
                        error == null ? "OK:" + (value * 2) : "FALLBACK");
        System.out.println("success mapped: " + mapped.join());

        CompletableFuture<Integer> failure = new CompletableFuture<>();
        CompletableFuture<String> recovered =
                failure.handle((value, error) ->
                        error == null ? "OK:" + value : "FALLBACK:0");
        CompletableFuture<Integer> skipped =
                failure.thenApply(value -> value + 1);
        failure.completeExceptionally(
                new IllegalStateException("service-down"));
        System.out.println("failed recovered: " + recovered.join());
        System.out.println("source still failed: "
                + failure.isCompletedExceptionally());
        System.out.println("thenApply skipped: "
                + skipped.isCompletedExceptionally());

        CompletableFuture<String> nullValue =
                CompletableFuture.<String>completedFuture(null)
                        .handle((value, error) ->
                                error == null && value == null
                                        ? "SUCCESS_NULL" : "OTHER");
        System.out.println("normal null: " + nullValue.join());

        CompletableFuture<String> parsed =
                CompletableFuture.completedFuture("not-a-number")
                        .thenApply(Integer::parseInt)
                        .handle((value, error) ->
                                error == null ? "PARSED:" + value
                                        : "ERROR:" + root(error)
                                                .getClass().getSimpleName());
        System.out.println("parse failure: " + parsed.join());

        AtomicInteger calls = new AtomicInteger();
        CompletableFuture<Integer> handlerFailed =
                CompletableFuture.completedFuture(5)
                        .handle((value, error) -> {
                            calls.incrementAndGet();
                            throw new IllegalArgumentException("handler-bug");
                        });
        System.out.println("handler ran: " + calls.get());
        System.out.println("handler failed: "
                + handlerFailed.isCompletedExceptionally());
        System.out.println("handler recovery: "
                + handlerFailed.exceptionally(error -> -9).join());

        CompletableFuture<Integer> next =
                failure.handle((value, error) ->
                        error == null ? value : -1)
                        .thenApply(value -> value + 10);
        System.out.println("continued after recovery: " + next.join());

        CompletableFuture<Integer> cancelled = new CompletableFuture<>();
        CompletableFuture<String> afterCancel =
                cancelled.handle((value, error) ->
                        error == null ? "OK" : "CANCELLED");
        cancelled.cancel(false);
        System.out.println("cancellation handled: " + afterCancel.join());
        System.out.println("original cancelled: " + cancelled.isCancelled());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac HandleOutcomesDemo.java
java HandleOutcomesDemo
~~~

**Verified compiled and run stdout:**

~~~text
success mapped: OK:42
failed recovered: FALLBACK:0
source still failed: true
thenApply skipped: true
normal null: SUCCESS_NULL
parse failure: ERROR:NumberFormatException
handler ran: 1
handler failed: true
handler recovery: -9
continued after recovery: 9
cancellation handled: CANCELLED
original cancelled: true
~~~

### Why Are the Results Reliable?

- **completedFuture** produces fixed results with no network.
- **completeExceptionally** is explicitly called after registering dependents, ensuring the failure branch is exercised.
- **thenApply on a failed source does not run**, so the `skipped` stage is marked completed exceptionally.
- **handle on a failed source still runs**, and can return a fallback.
- **nullValue** demonstrates that a **null result does not mean failure**.
- **parse failure** demonstrates retrieving the cause from a failing callback.
- **handlerFailed** proves a handler can throw an exception itself; the callback ran once, yet the resulting stage fails.
- **continued after recovery** proves a `thenApply` after a handler receives the recovered value.
- **cancelled** proves a handler can turn cancellation into a new successful stage while source stays cancelled.

**Do not copy arbitrary sentinel fallbacks like -1/-9 into production if the domain forbids sentinels.** They were chosen to show data flow on the console and make testing easy.

## 15. When Are handleAsync and an Executor Needed?

**handle** has no Async suffix and does not guarantee running the callback on a separate worker thread. CompletableFuture's policy for non-async callbacks allows the thread completing the previous stage or a thread invoking completion to execute the callback; for already-completed stages, the callback may execute around registration time.

Variants:

~~~java
source.handle(fn);
source.handleAsync(fn);
source.handleAsync(fn, executor);
~~~

This is **illustrative signature code** with `source`, `fn`, and `executor` defined in the application.

- **handle(fn):** non-async callback mechanism; promises no specific thread.
- **handleAsync(fn):** uses CompletableFuture's default asynchronous execution facility.
- **handleAsync(fn, executor):** schedules the callback using the Executor you supply.

For standard CompletableFuture, default Async methods typically use **ForkJoinPool.commonPool()**, or the fallback described in JDK docs when the common pool lacks sufficient parallelism. In subclass implementations, `defaultExecutor` may be overridden.

**Async does not mean each callback gets a brand-new thread**, and it does not guarantee ordering across independent branches. An Executor may use a thread pool, queue, or other scheduling mechanism. If the callback performs blocking I/O, do not let it run on the JVM's shared common pool by default.

**For costly side effects:** choose a managed Executor, bound load, monitor backlog, set timeouts, and prevent duplicate retries; merely adding the Async suffix does not create backpressure.

## 16. Java 17 Program: handleAsync, whenComplete, and exceptionally

Create **`HandleAsyncDemo.java`**:

~~~java
import java.util.concurrent.*;

public class HandleAsyncDemo {
    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newSingleThreadExecutor(task ->
                        new Thread(task, "recovery-worker"));
        try {
            CompletableFuture<Integer> source = new CompletableFuture<>();
            CompletableFuture<String> recovered =
                    source.handleAsync((value, error) -> {
                        System.out.println("handle thread: "
                                + Thread.currentThread().getName());
                        return error == null ? "OK:" + value : "FALLBACK";
                    }, executor);
            source.completeExceptionally(
                    new IllegalStateException("offline"));
            System.out.println("async result: " + recovered.join());

            CompletableFuture<String> success =
                    CompletableFuture.completedFuture(8)
                            .handleAsync((value, error) ->
                                    error == null ? "DOUBLE:" + (value * 2)
                                            : "ERROR", executor);
            System.out.println("async success: " + success.join());

            CompletableFuture<Integer> triggered =
                    CompletableFuture.completedFuture("17")
                            .thenApply(Integer::parseInt);
            CompletableFuture<String> observed =
                    triggered.whenComplete((value, error) ->
                            System.out.println("observer value: " + value
                                    + " error: " + (error != null)))
                            .handle((value, error) ->
                                    error == null ? "RESULT:" + value
                                            : "ERROR");
            System.out.println("observed result: " + observed.join());

            CompletableFuture<Integer> broken = new CompletableFuture<>();
            CompletableFuture<Integer> stillBroken =
                    broken.whenComplete((value, error) ->
                            System.out.println("failure observed: "
                                    + (error != null)));
            CompletableFuture<Integer> fallback =
                    stillBroken.exceptionally(error -> 11);
            broken.completeExceptionally(new IllegalArgumentException("bad"));
            System.out.println("observer preserves failure: "
                    + stillBroken.isCompletedExceptionally());
            System.out.println("exceptionally fallback: " + fallback.join());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Run commands:

~~~bash
javac HandleAsyncDemo.java
java HandleAsyncDemo
~~~

**Verified stdout:**

~~~text
handle thread: recovery-worker
async result: FALLBACK
async success: DOUBLE:16
observer value: 17 error: false
observed result: RESULT:17
failure observed: true
observer preserves failure: true
exceptionally fallback: 11
~~~

**Analysis:**

- The single-thread executor names its thread **recovery-worker**, letting us verify where the `handleAsync` callback runs in this sample.
- The handler handles a failed stage and returns `"FALLBACK"`, while source remains failed.
- The handler on a successful stage returns **DOUBLE:16**, showing handle transforms the success branch as well.
- `whenComplete` sees the successful parse result 17 and observes it without altering the value.
- `whenComplete` on a failed stage sees `error != null`, while **stillBroken remains completed exceptionally**.
- `exceptionally` on `stillBroken` turns the error into 11 without changing `stillBroken`'s state.

The program calls **executor.shutdown()** in `finally` to manage executor lifecycle. **join** is placed at test checkpoints where waiting is required, not inside callbacks to unwittingly block the pool.

## 17. Handler Returning Another CompletionStage: Use thenCompose

**handle** is a **value transformation**. If the callback returns **CompletableFuture<U>**, handle's U value becomes **another future**, producing a nested future:

~~~java
CompletableFuture<CompletableFuture<String>> nested =
        source.handle((value, error) ->
                lookupAsync(error == null ? value : "backup"));
~~~

This is **illustrative code**, where `source` is `CompletableFuture<String>` and `lookupAsync(String)` returns `CompletableFuture<String>` defined by the application.

To get a flattened result stage, use **thenCompose**:

~~~java
CompletableFuture<String> flattened =
        source.handle((value, error) ->
                lookupAsync(error == null ? value : "backup"))
                .thenCompose(Function.identity());
~~~

**Why is this useful?** If a request fails and you want to try reading from an asynchronous cache, the handle callback can select a **CompletionStage for a fallback task**. Flattening is needed rather than calling `join` inside `handle`.

**Do not call `lookupAsync(...).join()` directly inside the handler** just to remove one future layer, as it blocks the callback thread and makes the pipeline unsafe on small pools.

Modern Java also provides **exceptionallyCompose** (since Java 12) specifically to recover the error branch with a `CompletionStage`, though it does not transform the success branch to U like `handle`. This lesson demonstrates the Java 8-compatible **handle + thenCompose** combination.

## 18. Runnable Java 8 Program: handle and thenCompose

Create **`HandleComposeJava8Demo.java`**:

~~~java
import java.util.concurrent.*;
import java.util.function.Function;

public class HandleComposeJava8Demo {
    static CompletableFuture<String> lookupAsync(String key) {
        return CompletableFuture.completedFuture("lookup:" + key);
    }

    public static void main(String[] args) {
        CompletableFuture<String> first =
                CompletableFuture.completedFuture("order-7");
        CompletableFuture<CompletableFuture<String>> nested =
                first.handle((value, error) ->
                        lookupAsync(error == null ? value : "backup"));
        CompletableFuture<String> flat =
                first.handle((value, error) ->
                        lookupAsync(error == null ? value : "backup"))
                        .thenCompose(Function.identity());
        System.out.println("nested: " + nested.join().join());
        System.out.println("flattened: " + flat.join());

        CompletableFuture<String> failed = new CompletableFuture<String>();
        CompletableFuture<String> recovered =
                failed.handle((value, error) ->
                        lookupAsync(error == null ? value : "backup"))
                        .thenCompose(Function.identity());
        failed.completeExceptionally(new IllegalArgumentException("bad"));
        System.out.println("async fallback: " + recovered.join());
        System.out.println("source failed: "
                + failed.isCompletedExceptionally());
    }
}
~~~

Compile and run with JDK 8+:

~~~bash
javac HandleComposeJava8Demo.java
java HandleComposeJava8Demo
~~~

**Stdout verified with `javac --release 8`:**

~~~text
nested: lookup:order-7
flattened: lookup:order-7
async fallback: lookup:backup
source failed: true
~~~

This combines **handle to pick the branch** and **thenCompose to flatten**. `lookupAsync` in this example returns an already-completed future to keep output deterministic; in a real project, it can be an async cache or service API.

**Version note:** the Java syntax and APIs in this program exist since Java 8; if you want to use `exceptionallyCompose`, note that it was added after Java 8 and requires at least Java 12+.

## 19. Distinguishing Intentional Fallbacks from Swallowing Errors

An external call failure can fall into several categories:

| Outcome type | Example | Potentially appropriate policy |
| --- | --- | --- |
| Success | Loaded 20 rows of data | Map to DTO, compute, continue |
| Business not-found | Valid empty list | Keep normal result, do not turn into infrastructure error |
| Transient failure | Cache offline | May return backup data if eligible |
| Input error | Malformed ID | Return validation error, do not silently use fake data |
| Authorization error | Missing access permission | Do not turn into "loaded successfully" just because a default exists |
| Cancellation | User aborted task | Usually preserve cancelled state |
| Programming bug | NullPointerException from bug | Observe, fix bug; do not swallow by default |

**handle lets you choose**, but it does not make business decisions for you. Fallbacks such as -1, 0, `"UNKNOWN"`, or `List.of()` can prevent downstream from distinguishing genuine success from fallback data.

A clean design is returning a result type carrying a **status**:

~~~java
record ViewResult(String status, String payload) {}

CompletableFuture<ViewResult> displayed =
        serviceResult.handle((value, error) ->
                error == null
                    ? new ViewResult("OK", String.valueOf(value))
                    : new ViewResult("DEGRADED", "Temporarily unavailable"));
~~~

This is an **illustrative Java 17+ in-method snippet**: `ViewResult` is a class-level record, and `serviceResult` is an application-provided `CompletableFuture`. It is not a full runnable program. In a production contract, `status` can be an enum for stronger typing than strings.

**Do not leak sensitive exception messages to clients.** Record metrics/logs in a protected internal system, and return a stable error code or safe fallback to users.

## 20. When Should You Rethrow the Error Instead of Returning a Fallback?

Not every error is validly recoverable. If a handler must preserve the failure path, throw an appropriate exception from the callback:

~~~java
CompletableFuture<String> processed =
        source.handle((value, error) -> {
            if (error != null) {
                throw new CompletionException(error);
            }
            return "OK:" + value;
        });
~~~

This is **illustrative code** with an appropriately typed `source`. Using `CompletionException` to represent pipeline errors can make sense, but **avoid pointlessly double-wrapping CompletionException**. A common pattern is:

~~~java
if (error instanceof CompletionException) {
    throw (CompletionException) error;
}
throw new CompletionException(error);
~~~

The snippet above belongs to the branch where **`error != null`** is already known. When rethrowing, check whether the exception is already wrapped and whether you want to preserve the original error type/cause for callers.

**When the handler itself throws an exception**, the stage returned by `handle` fails. This keeps the pipeline on the failure path instead of returning misleading default data.

**Do not use blanket `catch(Throwable)` to convert even critical failures into success.** Handling policies must separate recoverable errors from failures requiring alerts or aborting.

## 21. Timeouts, Retries, and Idempotency Are Not Solved Automatically by handle

**handle only observes the source stage's outcome.** It does not set deadlines, stop I/O, retry network requests, or roll back side effects.

Java 9+ adds APIs like **orTimeout** and **completeOnTimeout** on `CompletableFuture`. Understand how they affect the receiving future's completion and apply the right policy:

- **orTimeout** completes the future exceptionally with `TimeoutException` if not done before the deadline.
- **completeOnTimeout** completes the future normally with a fallback value on timeout if not done.
- **handle** can decide how to present the timeout outcome after the stage finishes, without automatically aborting background tasks.
- If an external task has side effects, a future-level timeout does not guarantee the external system stops in time.

Illustrative Java 9+ example:

~~~java
CompletableFuture<String> timed =
        serviceFuture.orTimeout(2, TimeUnit.SECONDS);

CompletableFuture<String> outcome =
        timed.handle((value, error) ->
                error == null ? value : "UNAVAILABLE");
~~~

This is an **illustrative in-method snippet**: `serviceFuture` is an application-supplied `CompletableFuture<String>` with `import java.util.concurrent.*;`. **orTimeout returns the same CompletableFuture it was called on**, without creating an isolated copy. If other branches depend on the same source, understand the impact when `orTimeout` completes that source.

**Retry** is a separate operation: issuing a new request when permitted, configuring attempt counts, backoff, total deadline, and idempotency. Do not write a `thenApply`/`handle` calling `join` on a future from the same small executor in ways that risk deadlock.

## 22. Concurrency Issues, Races, and Determinism

A source `CompletableFuture` can be completed by another thread. A `handle` callback triggers per completion policy, so never rely on lucky timing:

- If source is incomplete, the callback is registered and waits for the outcome.
- If source is already completed, the callback may execute very close to registration.
- With non-async methods, the callback's execution thread is not guaranteed to be any fixed thread.
- With `handleAsync`, the callback is submitted to the corresponding executor; if the executor rejects work, scheduling itself can cause exceptional completion.
- If multiple threads try to `complete`/`completeExceptionally`/`cancel` the same future, by CompletableFuture's contract **only the first completion wins**.

**Testing recommendation:** use `completedFuture`, `new CompletableFuture`, and call `completeExceptionally`/`cancel` explicitly; never use `Thread.sleep` with guessed durations to "wait for the handler". When waiting for completion is required, use the returned stage, `join`, or proper synchronization primitives.

Independent dependent stages have no guaranteed execution order merely from code registration order. To make step B wait for step A, chain **A.handle(...).thenApply(...)** or use appropriate composition methods.

## 23. Test Matrix for handle and Its Variants

| Test case | Source | Expectation |
| --- | --- | --- |
| Normal value success | `complete(21)` | `handle` invoked, returns `"OK:42"` |
| Error | `completeExceptionally(...)` | `handle` invoked, returns `"FALLBACK:0"` |
| Source after recovery | Original failed source | Still `isCompletedExceptionally = true` |
| Other `thenApply` branch | Same failed source | `thenApply` callback skipped |
| Success with null | `completedFuture(null)` | `error` is null and `value` is null |
| Previous stage callback throws | Bad `Integer.parseInt` | Handler receives error, can map to value |
| `handle` callback itself throws | Handler throws `IllegalArgumentException` | Stage returned by `handle` fails |
| Handler chained with `thenApply` | Error recovered to `-1` | Subsequent `thenApply` receives `-1` and returns `9` |
| Cancelled source | `cancel(false)` | Handler can change outcome; source stays cancelled |
| `handleAsync` with executor | Failed source | Callback runs on provided executor |
| `whenComplete` observing error | Failed source | Observed stage stays failed unless action alters via exception rules |
| Trailing `exceptionally` | Failed source | Returns same-type fallback |
| `handle` returns Future | Callback calls `lookupAsync` | Needs `thenCompose` to flatten |
| Domain-invalid fallback | Authorization failure | Must not fabricate fake "success" |
| Multiple callbacks on same source | Source completes | Do not rely on registration order |
| Rethrow | Handler does not recover | Returned stage continues completing exceptionally |

**Test both values and error types.** Asserting only that `join` does not throw is insufficient; an unreasonable fallback also makes `join` return normally while hiding failure signals.

With JUnit or another test framework, verify **isCompletedExceptionally**, the new stage's Throwable/cause, callback invocation counts via `AtomicInteger`, and returned domain status.

## 24. Common Mistakes When Using handle

1. **Thinking `handle` only runs on failure** — in fact, the callback is also called when source succeeds.
2. **Thinking `value == null` means error** — source can complete normally with null.
3. **Thinking `handle` mutates the source stage** — it creates a new stage; source retains its original outcome.
4. **Using `handle` to return a fallback for every error** — can mask authorization errors, bugs, and cancellations.
5. **Returning defaults easily confused with real data** — use explicit result/status types instead.
6. **Placing `handle` before a fallible step expecting it to catch later errors** — a handler only handles the outcome of the stage it attaches to.
7. **Using `whenComplete` to change the result** — `whenComplete` is designed to observe, not translate outcomes.
8. **Confusing `exceptionally` as able to change T to a different U** — `exceptionally` preserves the same type T.
9. **Confusing `handle` with `thenApply`** — `thenApply` only runs on the success path.
10. **Calling `join` inside a callback to wait for another task** — can block the pool or deadlock.
11. **Using `handleAsync` without noticing the default executor** — the common pool may be serving other workloads.
12. **Believing `handleAsync` always spawns a new thread** — the executor controls scheduling.
13. **Forgetting to shut down a custom `ExecutorService`** — can leak resources or keep the JVM alive.
14. **Ignoring errors thrown by the handler itself** — the final stage can complete exceptionally.
15. **Unwrapping throwables blindly all the way down without checking contract** — can lose error context or misclassify exception types.
16. **Returning a `CompletionStage` from `handle` without flattening** — leads to nested futures or blocking joins.
17. **Assuming cancelling a future immediately stops all background work** — CompletableFuture does not manage full cancellation of underlying tasks.
18. **Treating timeout as rollback** — external tasks may keep running and causing side effects.
19. **Relying on log print counts to prove branches ran in order** — tests should synchronize on completions, not sleep.
20. **Exposing raw exception messages to clients** — can leak operational details or sensitive data.

## 25. Exercises and Solutions

### Exercise 1 — Choosing handle or thenApply?

**Prompt:** From `CompletableFuture<Integer>`, double the number on success, or return String `"ERROR"` on failure.

**Answer:** **handle**, because both outcomes must be handled and a String returned:

~~~java
CompletableFuture<String> status =
        future.handle((value, error) ->
                error == null ? "OK:" + (value * 2) : "ERROR");
~~~

In the illustrative snippet, `future` is `CompletableFuture<Integer>`.

### Exercise 2 — Null Result

**Prompt:** `source` succeeds with null; what does the `handle` callback receive?

**Answer:** **(value=null, error=null)**. Do not use a null value to conclude source failed.

### Exercise 3 — Does Recovering an Error Modify Source?

**Prompt:** `source` fails, `source.handle(...)` returns -1; is `source.isCompletedExceptionally()` still true?

**Answer:** **Yes**. The new stage is normal with -1, while `source` is unchanged.

### Exercise 4 — thenApply After Recovery

**Prompt:** `source` fails; `handle` returns -1; what does a subsequent `thenApply(n -> n + 10)` return?

**Answer:** **9**, because the handler converted the error into a normal completion at the intermediate stage.

### Exercise 5 — thenApply vs. handle

**Prompt:** `source` fails and both methods are registered directly on `source`. Which callback runs?

**Answer:** The **handle** callback runs to handle the error; the **thenApply** callback does not run because the source stage did not succeed.

### Exercise 6 — Does whenComplete Change the Outcome?

**Prompt:** `source` fails, and a `whenComplete` observer logs without throwing. Does the returned stage succeed?

**Answer:** **No**. Without special behavior, the returned stage continues carrying the error from `source`.

### Exercise 7 — Handler Throws Itself?

**Answer:** The stage returned by `handle` **completes exceptionally**, even if the original source succeeded.

### Exercise 8 — Asynchronous Fallback

**Prompt:** The `handle` callback must call `cacheAsync` and receives a `CompletionStage` from the cache.

**Answer:** Use **handle(...).thenCompose(Function.identity())**; if only the error branch needs it and Java 12+ is allowed, consider `exceptionallyCompose`.

### Exercise 9 — Choosing an Executor

**Prompt:** The handler needs blocking I/O; should you leave `handleAsync()` on the default common pool?

**Answer:** Not by default. Consider an asynchronous API or a dedicated Executor with load limits and timeouts; `Async` does not make blocking I/O non-blocking.

### Exercise 10 — Cancellation

**Prompt:** `source.cancel(false)`, and `handle` returns `"CANCELLED"` normally. Is `isCancelled()` still true on the source stage?

**Answer:** **Yes**, because the handler does not alter `source`'s completion.

### Exercise 11 — Distinguishing Parse Errors from Service Errors

**Prompt:** One callback `Integer.parseInt` throws `NumberFormatException`, while another request returns a network error. Should both return the same fallback 0?

**Answer:** Not automatically. Check the error type and contract. Invalid input parsing usually should report an error; network failures may have a permitted fallback.

### Exercise 12 — Where to Wait?

**Prompt:** Should you call `join` directly inside `handle` to wait for another task on the same small pool?

**Answer:** Usually no. Use asynchronous composition (`thenCompose`, dependent stages) and wait only at boundaries where synchronous results are genuinely needed, avoiding blocking/deadlock.

## 26. Summary and Official Documentation

**12 takeaways to remember:**

1. **handle(BiFunction<T,Throwable,U>)** runs when the parent stage completes normally **or exceptionally**.
2. Success branch: **error == null**, though value may still be null.
3. Error branch: **error != null**, value is normally null.
4. **A callback returning U normally** completes the new stage normally — enabling error-to-fallback recovery.
5. **handle does not mutate source**; other branches from source still receive the original outcome.
6. **A handle callback throwing** causes the stage returned by handle to complete exceptionally.
7. **thenApply** is success-only; **exceptionally** is error-only with the same type T.
8. **whenComplete** observes both outcomes without being designed to change the result.
9. **Placement of handle in the pipeline** determines which step's error it catches and handles.
10. **handleAsync** uses the default executor or an explicitly supplied executor; it does not guarantee spawning a new thread.
11. **handle + thenCompose** fits when converting an outcome into an asynchronous task and flattening it.
12. **Fallbacks require a business contract**: do not mechanically swallow critical errors, authorization failures, cancellations, or programming bugs.

**Oracle Java SE 25 Documentation (currently supported):**

- **CompletionStage** — semantics of `handle`, `handleAsync`, `whenComplete`, `exceptionally`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html
- **CompletableFuture** — implementation, completion, cancellation, executors, and `join`/`get`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **BiFunction** — two-argument, single-result callback: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/BiFunction.html
- **CompletionException** — wrapper for asynchronous errors: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionException.html
- **Executor** and **ExecutorService** — execution policy and lifecycle: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- **ForkJoinPool** — common pool used by many Async overloads: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html

**Versions:** `handle`, `handleAsync`, `exceptionally`, `whenComplete`, and `thenCompose` exist since Java 8 and remain applicable in modern Java. The main demos use JDK 17+; the `handle + thenCompose` demo was compiled targeting Java 8. Any post-Java-8 APIs mentioned are marked with their version to avoid confusion.
