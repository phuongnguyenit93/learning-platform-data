# CompletionException, ExecutionException, and Root Cause in Task Composition (Java 8)

When composing multiple `CompletableFuture` instances, failures often surface away from where they originated. An error may arise inside a network call, travel through `thenCompose`, cause `thenCombine` or `allOf` to complete exceptionally, and finally be observed at `join()` or `get()`. At that point the stack trace may start with `CompletionException` or `ExecutionException`, while the **actual business or infrastructure error** is `IOException`, `IllegalArgumentException`, `TimeoutException`, or another exception inside `getCause()`.

Example of a failing inventory lookup step:

```text
fetchStock(sku) -> IOException("stock-service-down")
       |
       v
thenCompose -> CompletableFuture<Integer> completes exceptionally
       |
       v
downstream thenApply is not invoked
       |
       +--- join() -> CompletionException
       |                    -> IOException("stock-service-down")
       |
       +--- get()  -> ExecutionException
                            -> IOException("stock-service-down")
```

**The goal of this lesson** is to understand the **relationship between root errors, exceptional completion, wrappers at observation boundaries, task-composition behavior, cancellation, and recovery steps**. We will explore how to analyze cause chains without swallowing errors, why `allOf` does not collect every exception automatically, and how to choose `handle`, `exceptionally`, or `whenComplete`.

This lesson belongs to **Task Composition** in the **Java 8** module, using `java.util.concurrent.CompletableFuture`, `CompletionStage`, and exception types **still used in modern Java**. All complete programs compile at Java 8 level, with verified assertion checks and stdout. Post-Java-8 utilities such as `CompletableFuture.failedFuture`, `orTimeout`, or `exceptionallyCompose` are not used.

## 1. Distinguishing Three Layers: Error Source, Failed Stage, and Observer

When a lambda in a pipeline throws an exception, Java marks **the associated stage as completed exceptionally**. Downstream stages may propagate or handle the failure depending on the operator. The retrieval method at the end of the pipeline determines the **observable wrapper type**.

Three semantic layers to separate:

1. **Root error:** e.g., `IOException("stock-service-down")` or `IllegalArgumentException("invalid-code")`. It states **what broke**.
2. **Exceptional completion of a stage:** a `CompletableFuture<T>` that finished **without a successful value**. The error is stored and can propagate to dependent stages.
3. **Wrapper at the retrieval boundary:** `get()` typically throws `ExecutionException`, whereas `join()` typically throws `CompletionException`. The wrapper reflects **how the caller observed the failure**, not necessarily the business cause itself.

Calling `future.get()` does not turn an `IOException` raised by an async task into a checked `IOException` directly at the call site. It usually becomes the **cause of `ExecutionException`**.

Similarly, `future.join()` does not throw a checked `IOException` directly; it typically throws **`CompletionException`** with `IOException` as its cause.

### Checked vs. Unchecked

| Property | `ExecutionException` | `CompletionException` |
| --- | --- | --- |
| Kind | Checked exception | Unchecked, extends `RuntimeException` |
| Commonly seen at | `Future.get()` / `CompletableFuture.get()` | `CompletableFuture.join()` / `getNow()` and completion error flow |
| Has `getCause()`? | Yes | Yes |
| Sufficient alone to identify business error? | Not enough, inspect cause | Not enough, inspect cause |
| Must be declared/caught when called directly? | Yes, because checked | Not syntactically required |
| Guaranteed to always be the outermost wrapper? | No on direct cancellation | No on direct cancellation |

**Do not judge severity by the wrapper class.** Checked vs. unchecked is an API design choice; the underlying `IOException` inside either wrapper has the same nature.

## 2. get(), join(), getNow(): Same Error, Different Observation Forms

When a future succeeds:

```java
// Illustrative snippet.
CompletableFuture<Integer> done =
    CompletableFuture.completedFuture(42);

int a = done.get();  // 42, requires handling checked exceptions in caller
int b = done.join(); // 42
```

When a future fails:

```java
// Illustrative snippet, inside a method with appropriate imports.
IOException root = new IOException("inventory-down");
CompletableFuture<Integer> failed = new CompletableFuture<>();
failed.completeExceptionally(root);

try {
    failed.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    Throwable cause = e.getCause(); // usually root
}

try {
    failed.join();
} catch (CompletionException e) {
    Throwable cause = e.getCause(); // usually root
}
```

In Java 8, `getNow(valueIfAbsent)` **does not wait**. If the future is still pending, it returns the fallback value; however, if the future has **completed exceptionally**, it typically throws `CompletionException`. The fallback parameter of `getNow` **is not an error handler**.

**Special exception to remember:** when called directly on a cancelled future, `get`, `join`, and `getNow` can throw **`CancellationException` directly**; do not write code catching only the two wrappers thinking all exceptional completions are covered.

## 3. Program 1 — Same Root Cause, Two Wrappers

**`FailureBoundaryDemo.java`** creates a single `IOException`, attaches it to a future via `completeExceptionally`, and checks the wrapper class, cause type, and preservation of the exact original exception instance.

```java
import java.io.IOException;
import java.util.concurrent.*;

public class FailureBoundaryDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<Integer> success =
            CompletableFuture.completedFuture(42);

        IOException root = new IOException("inventory-down");
        CompletableFuture<Integer> failed = new CompletableFuture<>();
        failed.completeExceptionally(root);

        String getWrapper = "", joinWrapper = "";
        boolean getRootSame = false, joinRootSame = false;

        try {
            failed.get();
            throw new AssertionError("expected failure");
        } catch (ExecutionException ex) {
            getWrapper = ex.getClass().getSimpleName();
            getRootSame = ex.getCause() == root;
        }

        try {
            failed.join();
            throw new AssertionError("expected failure");
        } catch (CompletionException ex) {
            joinWrapper = ex.getClass().getSimpleName();
            joinRootSame = ex.getCause() == root;
        }

        boolean getNowFailed = false;
        try {
            failed.getNow(-1);
        } catch (CompletionException ex) {
            getNowFailed = ex.getCause() == root;
        }

        check(success.get() == 42 && success.join() == 42,
              "success");
        check("ExecutionException".equals(getWrapper)
            && "CompletionException".equals(joinWrapper),
              "wrappers");
        check(getRootSame && joinRootSame && getNowFailed,
              "root cause preserved");

        System.out.println("success=" + success.join());
        System.out.println("getWrapper=" + getWrapper);
        System.out.println("joinWrapper=" + joinWrapper);
        System.out.println("getCauseSameRoot=" + getRootSame);
        System.out.println("joinCauseSameRoot=" + joinRootSame);
        System.out.println("getNowCauseSameRoot=" + getNowFailed);
        System.out.println("PASS");
    }
}
```

Compile/run on JDK 8 or later:

```bash
javac -encoding UTF-8 FailureBoundaryDemo.java
java FailureBoundaryDemo
```

If using a newer JDK and verifying **Java 8 API-only usage**:

```bash
javac --release 8 -encoding UTF-8 FailureBoundaryDemo.java
java FailureBoundaryDemo
```

**Verified stdout:**

```text
success=42
getWrapper=ExecutionException
joinWrapper=CompletionException
getCauseSameRoot=true
joinCauseSameRoot=true
getNowCauseSameRoot=true
PASS
```

Explanation:

- `completeExceptionally(root)` ends the future **without a successful value**.
- `get()` wraps the failure in `ExecutionException`.
- `join()` and `getNow()` on a failed future wrap it in `CompletionException`.
- `ex.getCause() == root` is used in this **test fixture** to prove the original error instance is preserved. In real systems, frameworks may intentionally wrap exceptions differently, so business classification should rely on **error types, error codes, and contracts**, not on every layer preserving object identity.
- `PASS` prints only if all assertions succeed.

## 4. Task Composition: Failures Do Not Stop at the Stage Where They Originate

`CompletableFuture` allows chaining multiple transformations:

```text
Stage A
   |
   v
thenApply / thenCompose
   |
   v
Stage B
   |
   v
thenApply
   |
   v
Stage C
```

If **Stage B completes exceptionally** with no recovery branch:

- A normal dependent `thenApply` usually **does not execute** its transformation function.
- Dependent stages also typically complete exceptionally due to the upstream error.
- Error-handling callbacks like `exceptionally`, `handle`, and `whenComplete` get a chance to observe the error per their contracts.
- When `get` or `join` is called at the end of the pipeline, the wrapper reflects that retrieval API.

**Do not assume Stage C still gets called with null when Stage B fails.** When an upstream stage fails, success-only `thenApply` callbacks do not receive null as a substitute by default. A valid `null` can occur when upstream **succeeds with null**, which is a completely different case.

### When thenCompose Returns an Already-Failed Future

`thenCompose` is used when a callback returns `CompletionStage<U>` or `CompletableFuture<U>`. It creates a stage that flattens the inner future's result.

```java
// Illustrative snippet; fetchStockAsync(sku) returns CompletableFuture<Integer>.
CompletableFuture<Integer> stock =
    CompletableFuture.completedFuture("A-1")
        .thenCompose(sku -> fetchStockAsync(sku));
```

If `fetchStockAsync` returns an exceptionally completed future, the future returned by `thenCompose` also fails, instead of returning a nested `CompletableFuture<CompletableFuture<Integer>>`.

**Avoid replacing this with `thenApply(key -> fetchStockAsync(key).join())`** just to unwrap a nested future: doing so can block the callback-executing thread and risk executor starvation. Use `thenCompose` for its intended purpose.

## 5. Program 2 — IOException Passing Through thenCompose, thenApply Skipped

**`ComposedFailureDemo.java`** uses a controlled failed future, independent of network or timing, to trace a cause flowing across multiple stages.

```java
import java.io.IOException;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ComposedFailureDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static CompletableFuture<Integer> fetchStock(
            String sku, IOException root) {
        CompletableFuture<Integer> failed = new CompletableFuture<>();
        failed.completeExceptionally(root);
        return failed;
    }

    public static void main(String[] args) {
        IOException root = new IOException("stock-service-down");
        AtomicInteger downstreamCalls = new AtomicInteger();

        CompletableFuture<Integer> chain =
            CompletableFuture.completedFuture("A-1")
                .thenCompose(sku -> fetchStock(sku, root))
                .thenApply(stock -> {
                    downstreamCalls.incrementAndGet();
                    return stock + 10;
                });

        Throwable cause = null;
        try {
            chain.join();
            throw new AssertionError("must fail");
        } catch (CompletionException ex) {
            cause = ex.getCause();
        }

        check(cause == root && downstreamCalls.get() == 0,
              "root preserved, success stage skipped");

        CompletableFuture<Integer> healthy =
            CompletableFuture.completedFuture(7);
        int recovered = chain.exceptionally(ex -> -1).join();
        int independent = healthy.thenApply(n -> n * 2).join();

        check(recovered == -1 && independent == 14,
              "recovery does not change other stage");

        System.out.println("composedCause=" +
            cause.getClass().getSimpleName()
            + ":" + cause.getMessage());
        System.out.println("downstreamCalls=" + downstreamCalls.get());
        System.out.println("recovered=" + recovered);
        System.out.println("independent=" + independent);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ComposedFailureDemo.java
java ComposedFailureDemo
```

**Verified stdout:**

```text
composedCause=IOException:stock-service-down
downstreamCalls=0
recovered=-1
independent=14
PASS
```

Lessons:

1. `thenCompose` connects a failing inner future into the pipeline, and the cause remains the original `IOException`.
2. Downstream `thenApply` does not run, because it only accepts **a successful value**. `downstreamCalls=0` verifies this.
3. `exceptionally` creates a **new recovered stage** returning `-1`; it does not rewrite the failure history of the existing `chain` stage.
4. An **independent** healthy future still runs and returns 14, unaffected by the other pipeline failing.
5. In real production systems, use a fallback like `-1` only when it has clear business meaning; do not silently turn infrastructure errors into "valid values".

### Which Step Failed?

In a long chain, attach context at each step boundary: step name, task/trace ID, operation kind, and non-sensitive business keys. If you wait until `join()` at the end and just log `"CompletionException"`, operators will not know whether the failure came from **pricing**, **inventory check**, **shipping**, or **persistence**.

However, you do not need `exceptionally` to **swallow every error** at each stage. Use `whenComplete` to observe failures with context, then let the failed stage propagate to a designated handler.

## 6. thenCombine: If One Side Fails, the Combining Branch Has No Values to Run

`thenCombine` pairs **two successful stages** and calls a `BiFunction` to produce a combined value:

```java
CompletableFuture<Integer> total =
    priceFuture.thenCombine(quantityFuture,
        (price, quantity) -> price * quantity);
```

If either input stage completes exceptionally, the resulting stage can complete exceptionally; **the BiFunction is not invoked with a placeholder error value**. If both fail or complex races occur, do not rely on which error gets picked as the representative cause unless the API/application defines a contract for it.

Likewise, `thenAcceptBoth`, `runAfterBoth`, and other success-only combinators must not be treated as error-handling branches.

**Important limitation:** `thenCombine` does not collect a list of errors from both tasks for the caller to inspect. If the business requires reporting *all* independent validation errors, map each result into a success/failure value before combining, or build a separate collector.

## 7. allOf: A Task Barrier, Not a List of Error Causes

`CompletableFuture.allOf(f1, f2, f3)` returns a **`CompletableFuture<Void>`** that completes once all provided futures have completed. If one or more futures complete exceptionally, the aggregate future also completes exceptionally, typically observed via `CompletionException` with a single cause.

What **allOf does not do by itself**:

- It does not return a `List<T>` of all results.
- It does not gather a list of every input's exception.
- It does not define a single complete "combined root cause" when multiple inputs fail.
- It does not automatically create a retry strategy, stop I/O, or compensate side effects.

If you need to know **which individual tasks failed**, keep references to each future and inspect their states/causes after completion, or map each into a `Result<T>` to aggregate safely.

### What If Multiple Errors Occur Simultaneously?

Do not assert that `allOf` must pick the chronologically first error or the earliest element in the argument list. The API should not be used as a deterministic "priority error selector" when multiple futures fail. If business error precedence matters, enforce it **in application logic**.

## 8. anyOf: Whichever Completes First Decides the Outcome

`CompletableFuture.anyOf(f1, f2, ...)` returns a `CompletableFuture<Object>` that completes with the **result or exception of whichever future completes first**.

If one future completes exceptionally **before** the others, `anyOf` can complete exceptionally even though remaining tasks may succeed later. Therefore:

- `anyOf` is a **completion race**, not a "wait for first success" operator.
- Other tasks are not automatically cancelled just because `anyOf` completed.
- If multiple futures are already completed or finish nearly simultaneously, do not build business logic assuming an unguaranteed ordering.
- If you want the "first successful result", build dedicated logic tracking each branch's failure and explicitly selecting the winning success.

Especially in orchestration, never read a `CompletionException` from `anyOf` and assume **all tasks** failed.

## 9. Program 3 — Failures Across thenCombine, allOf, and anyOf

**`AggregateFailureDemo.java`** uses **exactly one failing future** and one succeeding future to observe cause propagation deterministically; `anyOf` also includes a pending future so there is no ambiguous race among completed results.

```java
import java.io.IOException;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class AggregateFailureDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        IOException root = new IOException("price-down");
        CompletableFuture<Integer> price = new CompletableFuture<>();
        price.completeExceptionally(root);

        CompletableFuture<Integer> quantity =
            CompletableFuture.completedFuture(3);
        AtomicBoolean combinerRan = new AtomicBoolean(false);

        CompletableFuture<Integer> combined = price.thenCombine(
            quantity, (p, q) -> {
                combinerRan.set(true);
                return p * q;
            });

        boolean combineCause = false;
        try {
            combined.join();
        } catch (CompletionException ex) {
            combineCause = ex.getCause() == root;
        }

        CompletableFuture<Void> all = CompletableFuture.allOf(
            price, quantity);
        boolean allCause = false;
        try {
            all.join();
        } catch (CompletionException ex) {
            allCause = ex.getCause() == root;
        }

        CompletableFuture<Integer> stillPending = new CompletableFuture<>();
        CompletableFuture<Object> any = CompletableFuture.anyOf(
            stillPending, price);
        boolean anyCause = false;
        try {
            any.join();
        } catch (CompletionException ex) {
            anyCause = ex.getCause() == root;
        }

        check(combineCause && allCause && anyCause,
              "aggregation cause");
        check(!combinerRan.get(), "combiner not executed");
        check(!stillPending.isDone(), "anyOf does not complete source");

        System.out.println(
            "thenCombineCauseSameRoot=" + combineCause);
        System.out.println("combinerRan=" + combinerRan.get());
        System.out.println("allOfCauseSameRoot=" + allCause);
        System.out.println("anyOfCauseSameRoot=" + anyCause);
        System.out.println("pendingSourceStillPending=" +
            !stillPending.isDone());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 AggregateFailureDemo.java
java AggregateFailureDemo
```

**Verified stdout:**

```text
thenCombineCauseSameRoot=true
combinerRan=false
allOfCauseSameRoot=true
anyOfCauseSameRoot=true
pendingSourceStillPending=true
PASS
```

**Explanation:**

- `thenCombine` does not invoke the multiplication function when the price future failed.
- `allOf` completes exceptionally because one of the two input futures failed.
- `anyOf` completes exceptionally from `price`, because the other branch was still pending when `anyOf` was created.
- `anyOf` does not complete or cancel `stillPending`.
- In **this specific fixture**, the cause across all three resulting stages references the same `IOException`; in complex orchestrations, inspect the cause chain and do not assume every layer preserves object identity in all combinations.
- When multiple inputs fail concurrently, read each future individually if you need the full list of causes.

## 10. Cause Chains: Not Always Just One Wrapper Layer

A library may have already wrapped an error before completing a future. Example:

```text
CompletionException
  -> ExecutionException
      -> IOException("gateway-503")
```

When calling `join()`, the stored `CompletionException` wrapper itself may be rethrown. When calling `get()`, the API may wrap it in `ExecutionException`, whose direct cause is still an inner `ExecutionException`. Therefore:

- `ex.getCause()` is **one step** down the cause chain, not always the final error.
- Do not classify errors solely by checking `ex.getCause() instanceof IOException` once across every pipeline.
- Conversely, do not peel off every kind of wrapper indiscriminately: a business exception wrapping an internal cause can carry important semantics.
- Keep the **outer exception** for stack traces/call boundaries, and use the unwrapped version for **classification** when genuinely needed.

### Function to Unwrap Known Wrappers

An illustrative helper for `CompletableFuture` exceptions:

```java
// Illustrative helper; import java.util.concurrent.*.
static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    int depth = 0;

    while ((current instanceof CompletionException
         || current instanceof ExecutionException)
         && current.getCause() != null
         && current.getCause() != current) {
        if (++depth > 32) {
            throw new IllegalStateException("cause cycle?");
        }
        current = current.getCause();
    }
    return current;
}
```

This function **strips only specific wrappers**: `CompletionException` and `ExecutionException`. It is not promoted as a one-size-fits-all solution for every JVM `Throwable`. The depth limit guards against malformed or cyclic chains; for untrusted data or strict audit paths, use an identity set to detect general cycles instead of only a depth limit.

**Security note:** do not return `getMessage()` of a root exception directly to clients, as it can expose URLs, file paths, SQL, infrastructure details, or sensitive data. Classify to produce safe error codes/messages; keep details in access-controlled logs.

## 11. Program 4 — Nested Wrappers and Root IOException

**`DiagnosticUnwrapDemo.java`** deliberately constructs a `CompletionException → ExecutionException → IOException` chain to show why calling `getCause()` once can be insufficient.

```java
import java.io.IOException;
import java.util.concurrent.*;

public class DiagnosticUnwrapDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static Throwable unwrapCompletion(Throwable error) {
        Throwable current = error;
        int depth = 0;
        while ((current instanceof CompletionException
             || current instanceof ExecutionException)
             && current.getCause() != null
             && current.getCause() != current) {
            if (++depth > 32) {
                throw new IllegalStateException("cause cycle?");
            }
            current = current.getCause();
        }
        return current;
    }

    public static void main(String[] args) {
        IOException root = new IOException("gateway-503");
        ExecutionException intermediate = new ExecutionException(root);
        CompletionException prewrapped = new CompletionException(intermediate);
        CompletableFuture<String> future = new CompletableFuture<>();
        future.completeExceptionally(prewrapped);

        Throwable observedGet = null, observedJoin = null;
        boolean joinSameInstance = false;

        try {
            future.get();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new AssertionError(ex);
        } catch (ExecutionException ex) {
            observedGet = ex;
        }

        try {
            future.join();
        } catch (CompletionException ex) {
            observedJoin = ex;
            joinSameInstance = ex == prewrapped;
        }

        check(observedGet instanceof ExecutionException,
              "get wrapper");
        check(observedJoin instanceof CompletionException,
              "join wrapper");
        check(joinSameInstance, "join preserves original wrapper");
        check(unwrapCompletion(observedGet) == root,
              "get unwrap root");
        check(unwrapCompletion(observedJoin) == root,
              "join unwrap root");

        System.out.println("getWrapper=" +
            observedGet.getClass().getSimpleName());
        System.out.println("getDirectCause=" +
            observedGet.getCause().getClass().getSimpleName());
        System.out.println("joinWrapper=" +
            observedJoin.getClass().getSimpleName());
        System.out.println("joinSameInstance=" + joinSameInstance);
        System.out.println("unwrappedRoot=" +
            unwrapCompletion(observedJoin).getClass().getSimpleName()
            + ":" + unwrapCompletion(observedJoin).getMessage());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 DiagnosticUnwrapDemo.java
java DiagnosticUnwrapDemo
```

**Verified stdout:**

```text
getWrapper=ExecutionException
getDirectCause=ExecutionException
joinWrapper=CompletionException
joinSameInstance=true
unwrappedRoot=IOException:gateway-503
PASS
```

This is an **important counterexample** to the assumption "after `get`, one `getCause()` call is always enough". The direct cause of `get()`'s wrapper in this fixture is **`ExecutionException`**, and `IOException` sits deeper.

**Do not blindly unwrap every error.** For instance, a business exception whose cause is `SQLException` may need to keep the business exception's contextual information. This function strips only wrappers **specifically belonging to completion boundaries**.

## 12. Recovery Operators: Handling an Error Does Not Erase It from History

In a pipeline, you can:

- **Observe** errors: write logs, update metrics.
- **Recover:** turn an error into a valid replacement result.
- **Transform outcome:** create a type representing both success and failure.
- **Keep failing:** propagate the original exception to upstream callers.
- **Cancel:** handle cancellation as a separate state if the domain requires it.

Three common Java 8 methods:

| Method | Callback invoked when | What can it do? |
| --- | --- | --- |
| `exceptionally(Function<Throwable, ? extends T>)` | Stage completes with error | Return a fallback of type T |
| `handle(BiFunction<T,Throwable,U>)` | Success **or** error | Map to another type U or the same type |
| `whenComplete(BiConsumer<T,Throwable>)` | Success **or** error | Observe/side effect, **does not replace value or recover automatically** |

### exceptionally — Recovering in Appropriate Cases

```java
CompletableFuture<Integer> safe =
    priceFuture.exceptionally(error -> {
        // Return fallback only if business policy permits.
        return -1;
    });
```

When `priceFuture` fails, stage `safe` completes **successfully** with `-1`. However, the original `priceFuture` remains **failed**. If `-1` could be mistaken for a real price, replace it with a domain-appropriate `Result`/`Optional`/error type rather than swallowing it.

### handle — Converting Both Paths Into One Result Type

```java
CompletableFuture<String> result =
    priceFuture.handle((value, error) ->
        error == null ? "VALUE:" + value : "FAILED");
```

`handle` always gets a chance to observe the result and can produce a different type, such as a `Result<Price>` holding success/failure status rather than an illustrative string. If the `handle` callback itself throws, the new stage fails again.

### whenComplete — Observing Without Handling

```java
CompletableFuture<Integer> observed =
    priceFuture.whenComplete((value, error) -> {
        if (error != null) {
            // Write logs and metrics per policy.
        }
    });
```

`whenComplete` usually fits for **recording context** without turning a data failure into a successful result. If the observer callback throws an exception, the outcome depends on upstream state and `whenComplete` rules; ideally observers should never break the flow over an unnecessary logging error.

### Recovery Placement Affects the Pipeline

```text
stage A (failed)
    |
    +-- exceptionally -> stage B succeeds with fallback
                              |
                              +-- thenApply continues running

stage A (failed)
    |
    +-- whenComplete  -> stage C still fails
                              |
                              +-- thenApply is normally skipped
```

So before inserting `exceptionally` into a composed chain, determine clearly: **are downstream steps allowed to run on the fallback?** If not, only observe and let the error propagate.

## 13. Cancellation: Does Not Always Go Through the Two Usual Wrappers

In Java 8, `CompletableFuture.cancel(mayInterruptIfRunning)` completes the future via cancellation. When called directly on **the cancelled future itself**:

- `future.join()` can throw `CancellationException` directly.
- `future.get()` can throw `CancellationException` directly.
- `future.getNow(default)` does not return the default and can also throw `CancellationException`.

However, if you create a dependent stage:

```java
CompletableFuture<Integer> source = new CompletableFuture<>();
CompletableFuture<Integer> dependent =
    source.thenApply(x -> x + 1);

source.cancel(true);
```

then `dependent.get()` typically throws **`ExecutionException` with cause `CancellationException`**; `dependent.join()` typically throws **`CompletionException` with cause `CancellationException`**. Where you observe determines the wrapper.

### cancel(true) Does Not Mean Stopping a Thread

For `CompletableFuture`, the `mayInterruptIfRunning` parameter **is not used to control interruption of the computation** per the Javadoc contract. Therefore, a cancelled future does not guarantee underlying I/O or CPU work actually stops. Stopping background work requires designing appropriate cancellation/interruption/timeout mechanisms where the work runs.

**Do not automatically retry cancellation like an IOException.** Cancellation may be an intentional user or system action; retry policies must distinguish them.

## 14. Program 5 — Observer, Recovery, and Cancellation on Dependent Stages

**`RecoveryAndCancellationDemo.java`** shows clearly that `whenComplete` does not recover, `exceptionally` and `handle` can recover, and direct cancellation differs from dependent error wrappers.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class RecoveryAndCancellationDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        IllegalArgumentException root =
            new IllegalArgumentException("invalid-code");
        CompletableFuture<Integer> failed = new CompletableFuture<>();
        failed.completeExceptionally(root);

        AtomicBoolean observed = new AtomicBoolean(false);
        CompletableFuture<Integer> watched =
            failed.whenComplete((value, error) -> {
                observed.set(error != null);
            });

        boolean stillFailed = false;
        try {
            watched.join();
        } catch (CompletionException ex) {
            stillFailed = ex.getCause() == root;
        }

        int byExceptionally =
            failed.exceptionally(error -> -1).join();
        String byHandle = failed.handle((value, error) ->
            error == null ? "VALUE:" + value : "FAIL:" +
                error.getClass().getSimpleName()).get();

        CompletableFuture<Integer> canceled = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
            canceled.thenApply(x -> x + 1);
        canceled.cancel(true);

        boolean directCancelled = false;
        boolean dependentWrapped = false;

        try {
            canceled.join();
        } catch (CancellationException ex) {
            directCancelled = true;
        }

        try {
            dependent.get();
        } catch (ExecutionException ex) {
            dependentWrapped =
                ex.getCause() instanceof CancellationException;
        }

        check(observed.get() && stillFailed,
              "whenComplete observed not repaired");
        check(byExceptionally == -1
           && "FAIL:IllegalArgumentException".equals(byHandle),
              "explicit fallback");
        check(directCancelled && dependentWrapped,
              "cancellation forms");

        System.out.println("observed=" + observed.get());
        System.out.println("whenCompleteStillFailed=" + stillFailed);
        System.out.println("exceptionally=" + byExceptionally);
        System.out.println("handle=" + byHandle);
        System.out.println("directCancellation=" + directCancelled);
        System.out.println("dependentExecutionCauseCancellation=" +
            dependentWrapped);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 RecoveryAndCancellationDemo.java
java RecoveryAndCancellationDemo
```

**Verified stdout:**

```text
observed=true
whenCompleteStillFailed=true
exceptionally=-1
handle=FAIL:IllegalArgumentException
directCancellation=true
dependentExecutionCauseCancellation=true
PASS
```

Explanation:

1. The `whenComplete` callback observed the error: `observed=true`. Yet the observer's future still fails: `whenCompleteStillFailed=true`.
2. `exceptionally` produces a recovered stage with `-1`.
3. `handle` converts the outcome into an explanatory string used in the fixture.
4. `join()` on a directly cancelled future receives `CancellationException`.
5. `get()` on a dependent of a cancelled source receives `ExecutionException` with cause `CancellationException`.
6. Errors and cancellation are **distinct domain states**, even though both can appear as exceptional completion.

## 15. TimeoutException: Two Different Sources

From the caller's perspective, distinguish:

### A. Waiter Timed Out

```java
CompletableFuture<String> pending = new CompletableFuture<>();

try {
    pending.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException e) {
    // Caller waited beyond limit.
}
```

`TimeoutException` here is thrown **directly by `get(timeout)`** because the future did not complete within the allowed time. It **does not mark the future as failed**, does not cancel I/O, and does not prove side effects stopped.

### B. The Task Itself Completed Exceptionally Due to a Deadline

```java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(
    new TimeoutException("service-deadline"));
```

Here the future completed exceptionally with a root `TimeoutException`. When reading:

- `failed.get()` throws `ExecutionException` with cause `TimeoutException`.
- `failed.join()` throws `CompletionException` with cause `TimeoutException`.

Both scenarios mention "timeout", yet **handling differs**: in case A the caller timed out waiting while the task stays alive; in case B the task itself terminated in failure.

**Java 8 compatibility:** `CompletableFuture.orTimeout` and `completeOnTimeout` are not Java 8 APIs. If you need deadlines in a Java 8 pipeline, use `ScheduledExecutorService` or library I/O timeouts alongside cancellation and resource cleanup policies rather than relying solely on `get(timeout)`.

## 16. Program 6 — Caller Timeout vs. Root TimeoutException

**`CallerTimeoutVsRootTimeoutDemo.java`** uses no sleep. It verifies wait timeout at duration 0 while the future stays pending afterward, then explicitly completes the future with a root `TimeoutException`.

```java
import java.util.concurrent.*;

public class CallerTimeoutVsRootTimeoutDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<String> pending = new CompletableFuture<>();

        boolean waitTimedOut = false;
        try {
            pending.get(0, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            waitTimedOut = true;
        }
        boolean stillPending = !pending.isDone();

        TimeoutException root =
            new TimeoutException("service-deadline");
        pending.completeExceptionally(root);

        boolean getWrappedTimeout = false;
        boolean joinWrappedTimeout = false;

        try {
            pending.get();
        } catch (ExecutionException ex) {
            getWrappedTimeout = ex.getCause() == root;
        }

        try {
            pending.join();
        } catch (CompletionException ex) {
            joinWrappedTimeout = ex.getCause() == root;
        }

        check(waitTimedOut && stillPending,
              "wait timeout not completion");
        check(getWrappedTimeout && joinWrappedTimeout,
              "root timeout is different");

        System.out.println("callerTimedOut=" + waitTimedOut);
        System.out.println("futureStillPendingAfterWait=" + stillPending);
        System.out.println("getWrappedRootTimeout=" + getWrappedTimeout);
        System.out.println("joinWrappedRootTimeout=" + joinWrappedTimeout);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CallerTimeoutVsRootTimeoutDemo.java
java CallerTimeoutVsRootTimeoutDemo
```

**Verified stdout:**

```text
callerTimedOut=true
futureStillPendingAfterWait=true
getWrappedRootTimeout=true
joinWrappedRootTimeout=true
PASS
```

Lesson: when the caller times out waiting, the future may still be incomplete and the real result may arrive later. For side-effecting APIs like payments or order creation, retrying immediately after a caller timeout can create duplicate work. Use idempotency keys or task-status queries.

## 17. Interruption: Do Not Confuse with Exceptional Completion of a Task

`Future.get()` and `CompletableFuture.get()` can throw **`InterruptedException`** when the waiting thread is interrupted. This is a **signal to the waiting thread**, not necessarily a root error with which the future completed.

In synchronous code:

```java
// Illustrative snippet.
try {
    return future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Wait interrupted", ex);
} catch (ExecutionException ex) {
    throw new IllegalStateException(
        "Asynchronous stage failed", ex.getCause());
}
```

The above is **one illustrative option** for a service that cannot declare `InterruptedException`. Actual contracts may require rethrowing `InterruptedException` or reporting domain cancellation. The goal is **never swallowing the interrupt flag**.

`join()` does not declare checked `InterruptedException`, and may keep waiting until the future completes even if the thread is interrupted. That does not make `join` better everywhere: if request cancellation/shutdown must respond quickly, design the waiting boundary or pipeline accordingly.

**Do not confuse `Thread.join()` with `CompletableFuture.join()`.** Two methods share a name in two different APIs.

## 18. Preserving Root Causes When Translating Errors Between Layers

An adapter might translate technical errors into business errors:

```java
// Illustrative snippet, not a standalone class.
Throwable root = unwrapCompletion(error);

if (root instanceof IllegalArgumentException) {
    // Return validation error per contract.
} else if (root instanceof java.io.IOException) {
    // Return infrastructure error or apply controlled retry policy.
} else {
    // Record unknown failure, do not swallow.
}
```

When throwing a new exception, preserve the cause:

```java
throw new IllegalStateException("Order pipeline failed", root);
```

For logging, include at least:

- Operation and stage name (e.g., `fetchStock`, `reserveInventory`, `calculatePrice`).
- Correlation/trace ID and loggable business keys.
- Observed wrapper type and post-processing root cause.
- Enough stack trace to diagnose; not just `"CompletionException"`.
- A bounded error-classification metric, avoiding putting raw exception messages (high cardinality) into tags/labels.

**Do not log and rethrow the same error at every stage** if that makes one failure look like multiple independent incidents. Establish a few meaningful contextual logging/metrics points, then handle centrally at boundaries.

### "Root Cause" Is Not Always Singular

- In a linear chain with one exception, the root chain typically has one initial error.
- In `allOf` with **multiple independently failing tasks**, there can be **multiple causes**; `allOf.join()` does not provide a complete list automatically.
- Whenever recovery throws a new exception, the original error can be lost unless attached via cause/suppressed.
- When a logger/observer itself throws, avoid accidentally replacing an important cause.

So do not force complex orchestrations into a single "root cause string" that discards information from other branches. If the product needs per-branch reconciliation, collect **each task's result**.

## 19. Designing a Result Type When Collecting All Failures

A helpful approach is **converting both successes and failures into values**, then running `allOf` over the futures already recovered into `Result` objects. Architectural sketch:

```text
Task A ------ handle(value,error) ---> ResultA
Task B ------ handle(value,error) ---> ResultB
Task C ------ handle(value,error) ---> ResultC
                                      |
                                      v
                    allOf(ResultA, ResultB, ResultC)
                                      |
                                      v
                 Aggregate successes + each task's error
```

Idea:

```java
// Illustrative snippet: domain-specific Result<T>,
// not a standalone program.
CompletableFuture<Result<Order>> safeOrder =
    orderFuture.handle((value, error) ->
        error == null
            ? Result.success(value)
            : Result.failure(unwrapCompletion(error)));
```

In real code, define `Result<T>` explicitly or use a chosen library type; Java 8's `java.util.concurrent` does not provide a standard `Result` class with those two factories.

**Pros:** each branch holds its own outcome so you do not lose all exceptions just because `allOf` has one wrapper. **Cons:** converting every exception into data risks masking severe errors or cancellations; classify and specify outcomes clearly.

### allOf Does Not Cancel Other Tasks

If one task fails, do not assume the others have stopped. Independent side effects may still run. In ordering systems, define a consistent policy: wait for remaining results, compensate/roll back, and establish the source of truth for the final outcome.

## 20. Impact of Placement Order for exceptionally/handle

Compare two chains:

**A. Early recovery**

```java
// Illustrative, futures already defined by application.
CompletableFuture<Integer> a =
    lookupFuture.exceptionally(ex -> 0)
                .thenApply(n -> n + 1);
```

If lookup fails, `exceptionally` returns 0, `thenApply` runs and produces 1. This may be desirable if 0 means "none in stock", yet very dangerous if 0 is mistaken for real inventory.

**B. Late recovery only**

```java
CompletableFuture<Integer> b =
    lookupFuture.thenApply(n -> n + 1)
                .exceptionally(ex -> -1);
```

If lookup fails, `thenApply` is skipped and the final stage returns -1. A different contract from A. If `thenApply` itself throws, B also recovers at the end. Recovery placement decides **which errors are caught** and **which steps keep running**.

**Do not slap `exceptionally(ex -> null)` on every stage just so "the pipeline never throws".** Masked errors can become `NullPointerException` steps later, making the original cause harder to trace.

## 21. When Should get/join Appear in Task Composition?

In a proper task-composition pipeline, do not call `get`/`join` inside callbacks:

```java
// Avoid if lookupAsync() returns CompletableFuture.
CompletableFuture<Integer> blocked =
    keyFuture.thenApply(key -> lookupAsync(key).join());
```

This blocks the callback's thread and can cause starvation/deadlock on bounded executors. Replace with:

```java
CompletableFuture<Integer> composed =
    keyFuture.thenCompose(key -> lookupAsync(key));
```

Here `keyFuture`/`lookupAsync` are application components, so these two snippets are **illustrative snippets, not standalone programs**.

Appropriate places to call `get`/`join`:

1. CLI or `main` waiting for the whole process before exiting.
2. A synchronous adapter that must return a value under a deadline contract.
3. Unit/integration tests waiting to assert, with anti-hang safeguards.
4. A clearly designed boundary bridging an asynchronous API to a synchronous API.

On HTTP request threads, event loops, or high-concurrency executors, think carefully before blocking.

## 22. Distinguishing Error Wrappers from Business Errors in User Interfaces

In real systems, never surface verbatim errors like:

```text
java.util.concurrent.CompletionException:
  java.io.IOException: gateway-503
```

to user screens. Instead:

- Pick appropriate error codes, e.g., `validation_error`, `upstream_unavailable`, `operation_cancelled`, `request_timeout`.
- Log stack traces/causes in access-controlled storage.
- For cancellations initiated by the user, do not mechanically label them "system error".
- For timeouts, distinguish "caller timed out waiting while work may still be running" from "task failed due to deadline".
- When multiple independent futures fail, return structured per-item errors when the contract requires it, rather than just a single `allOf` message.

**Do not fabricate causes from the wrapper.** `CompletionException` is only an error transport; classification must rely on the recorded cause and stage/domain context.

## 23. Exception Propagation Test Matrix

| Test | Scenario | Expectation |
| --- | --- | --- |
| Successful future | `completedFuture(42)` | Both `get` and `join` return 42 |
| Direct root `IOException` | `completeExceptionally(root)` | `get`: `ExecutionException`, `join`: `CompletionException` |
| `getNow` on failed future | Already exceptional | `CompletionException`, default not used |
| `thenApply` after failure | Upstream failed | Success callback does not run |
| `thenCompose` returns failed future | Async function returns failed future | Dependent completes exceptionally |
| `thenCombine` one branch fails | One completed, one failed | Combiner does not run |
| `allOf` one branch fails | All inputs completed | `allOf` result fails |
| `allOf` multiple branches fail | Two independent failures | Do not assume `allOf` collects all causes |
| `anyOf` one failed and one pending | Failed already done | `anyOf` fails; pending not auto-cancelled |
| `anyOf` multiple racing branches | Competing completions | Do not assume fixed outcome order |
| Prewrapped `CompletionException` | `CompletionException` wrapping `ExecutionException` | `join` may keep existing wrapper |
| Nested wrappers | `CompletionException → ExecutionException → IOException` | Unwrap cleanly to root |
| `whenComplete` on failure | Non-throwing observer | Failure recorded, stage remains failed |
| `exceptionally` on failure | Callback returns fallback | New stage succeeds if callback does not throw |
| `handle` on failure | Callback maps outcome | New stage has corresponding type/value |
| Directly cancelled future | `source.cancel(true)` | `source.join()` throws `CancellationException` |
| Dependent after cancel | `source.thenApply()` | `dependent.get()` can have cause `CancellationException` |
| Caller timeout | `pending.get(0, MILLISECONDS)` | Direct `TimeoutException`, future still pending |
| Root timeout | `completeExceptionally(new TimeoutException)` | `get`/`join` wrap cause |
| `get` interrupted | Waiting thread interrupted | `InterruptedException`, does not mean stage failed |
| `join` interrupted | Thread in `join` interrupted | No checked `InterruptedException` |
| Competing completions | Two `complete`/`completeExceptionally` calls | One wins completion state |
| Fault in observer | `whenComplete` callback throws | Check resulting stage policy |
| Java 8 compatibility | Compile `--release 8` | No Java 9+ APIs used |

**Prefer deterministic fixtures** to test wrappers/causes, such as a `CompletableFuture` completed with `completeExceptionally` right inside the test. For real concurrency, use `CountDownLatch`/synchronization and bounded test timeouts rather than arbitrary `Thread.sleep`.

## 24. Common Design Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Logging only `CompletionException` | Real error unknown | Inspect cause chain, keep stack trace |
| Catching `ExecutionException` when calling `join()` | Wrong wrapper for `join` | Catch `CompletionException`/`CancellationException` |
| Catching `CompletionException` assuming cancel is handled | Direct cancellation can throw `CancellationException` | Handle cancellation explicitly |
| Calling `getCause()` only once across all pipelines | Root error may be nested multiple layers | Controlled unwrap of known wrappers |
| Unwrapping every `Throwable` to the bottom and discarding context | Loses stage/domain info | Keep outer exception, unwrap only to classify |
| Catching `Exception` and returning null | Masks errors as fake success | Map errors to explicit domain results |
| Assuming `allOf` gathers every exception | Loses failures from other branches | Collect each stage individually |
| Assuming `anyOf` waits for first success | An exception can win the race | Design dedicated first-success logic |
| Calling `join` inside `thenApply` | Blocks executor callback | Use `thenCompose` |
| Recovering every stage with `exceptionally(ex -> null)` | Loses original error, causes later failures | Recover per policy |
| Using `whenComplete` as a fallback | Observer does not alter outcome | Use `exceptionally`/`handle` |
| Using `cancel(true)` thinking the task definitely stops | May only cancel future state | Cooperative cancellation/I/O abort |
| Using `get(timeout)` as the task's deadline | Caller stops waiting while work continues | Dedicated task deadline |
| Retrying after caller timeout without idempotency | Side effects can duplicate | State tracking / idempotency keys |
| Swallowing `InterruptedException` | Breaks shutdown/cancellation | Restore flag or propagate |
| Using Java 9+ `failedFuture` in Java 8 lesson | Fails to compile on Java 8 | `new CompletableFuture` + `completeExceptionally` |
| Using Java 9+ `orTimeout` in Java 8 | Incompatible with Java 8 target | `get(timeout)` or scheduler |
| Testing only one failure branch in real orchestration | Misses concurrent failures | Test multiple failures and collect separately |
| Assuming `CompletionException` cause is always `IOException` | Depends on failing stage | Verify actual root type |
| Using exception messages as metric labels | High cardinality, leaks data | Use bounded error codes/classes |

## 25. Practice Exercises and Answers

**Exercise 1 — Choosing wrappers.** A future completes exceptionally with `IOException`. Which wrappers typically appear when calling `get()` and `join()`?

**Answer:** `get()` throws `ExecutionException`, `join()` throws `CompletionException`; `getCause()` yields the original `IOException`.

**Exercise 2 — Failing `thenCompose`.** An inventory-lookup step returns a failed future. Does the subsequent `thenApply(stock -> stock + 1)` run with `stock=null`?

**Answer:** No. It is skipped due to upstream exceptional completion, unless an earlier recovery step produced a successful value.

**Exercise 3 — `allOf` with multiple errors.** Three parallel tasks, two fail. Does `allOf.join()` automatically return both exceptions?

**Answer:** No. `allOf` completes exceptionally, yet it is not a structure collecting all errors. If all are needed, collect each future's outcome.

**Exercise 4 — `anyOf` failing first.** One branch returns a good result after 500 ms, while the other completes with an error earlier. Should you trust `anyOf` to wait for the succeeding branch?

**Answer:** No. `anyOf` can complete immediately with the error from whichever branch finished first. First-success requires a different design.

**Exercise 5 — Nested wrappers.** An error is wrapped as `CompletionException(ExecutionException(IOException))`. Is calling `getCause` once after catching `join` enough to identify `IOException`?

**Answer:** No. You may need to unwrap known wrappers down to `IOException`, while keeping the outer exception for debugging.

**Exercise 6 — `whenComplete`.** A `whenComplete` log callback is called when upstream fails. Does that mean the stage succeeded?

**Answer:** No. `whenComplete` normally observes and forwards the error without creating a recovery value.

**Exercise 7 — Cancellation.** Source is cancelled, and a dependent stage throws `ExecutionException` with cause `CancellationException`. Should you treat it as `IOException` and retry?

**Answer:** No. Classify cancellation semantically, checking the cancellation request and underlying work state.

**Exercise 8 — Waiter timeout.** `get(timeout)` throws `TimeoutException`. Are you certain the task stopped or the future completed exceptionally?

**Answer:** No. Only the caller's wait timed out; you need a policy for managing continuing work.

**Exercise 9 — Timeout as cause.** A future is failed with `completeExceptionally(new TimeoutException("service-deadline"))`. When calling `get()`, what is the outermost exception?

**Answer:** Typically `ExecutionException` with cause `TimeoutException`; distinct from a direct `TimeoutException` thrown by `get(timeout)` on a pending future.

**Exercise 10 — Recovery placement.** Do `lookup.exceptionally(ex -> 0).thenApply(n -> n+1)` and `lookup.thenApply(n -> n+1).exceptionally(ex -> -1)` behave identically when lookup fails?

**Answer:** No. The first recovers to 0 early so the next step runs and yields 1; the second skips the transform and recovers at the end to -1.

**Exercise 11 — Blocking callback.** A callback returns `CompletableFuture`. Should you use `thenCompose` or `thenApply(x -> async(x).join())`?

**Answer:** `thenCompose` to chain asynchronously, avoiding unnecessary blocking of the callback thread.

**Exercise 12 — Root causes in APIs.** A controller catches `CompletionException` with cause `IOException`. Should you send the verbatim message/stacktrace to the client?

**Answer:** No. Map the root cause to a safe error code, log cause/context appropriately, and retain traces for diagnostics.

## 26. Self-Check Questions

**1. Is ExecutionException checked or unchecked?**  
Checked. It is typically thrown by `Future.get`.

**2. Is CompletionException checked or unchecked?**  
Unchecked (`RuntimeException`).

**3. Do get and join return the same value on success?**  
Yes, the same value `T`.

**4. Which exception typically carries the root error when calling get on a failed stage?**  
`ExecutionException`; read `getCause`.

**5. Which exception typically carries the root error when calling join on a failed stage?**  
`CompletionException`; read `getCause`.

**6. Is CancellationException always wrapped?**  
No. Calling directly on a cancelled future can throw `CancellationException` directly.

**7. Does thenApply run when upstream fails?**  
No, unless an earlier recovery stage produced a success.

**8. What problem does thenCompose solve?**  
Flattening async steps returning `CompletionStage`/`CompletableFuture` without creating nested futures.

**9. Does allOf automatically return a List of error causes?**  
No.

**10. Does anyOf wait for the first success?**  
No; it follows whichever future completes first, including exceptional completion.

**11. When is multi-level unwrapping needed?**  
When nested `CompletionException`/`ExecutionException` wrappers obscure the root cause.

**12. Does whenComplete turn a failed stage into a successful one?**  
No, it primarily observes the result.

**13. How do exceptionally and handle differ?**  
`exceptionally` creates a fallback on error; `handle` handles both value and error and can change the result type.

**14. Does a direct TimeoutException from get(timeout) mean the future completed with an error?**  
No.

**15. Why shouldn't you call join inside every thenApply?**  
It can block the executor, cause starvation or deadlock, and defeat the benefits of composition.

**16. When the root error is IOException wrapped in CompletionException, what should retries be based on?**  
Root cause, business error semantics, and retry/idempotency policy—not merely the wrapper.

## Official Java SE 8 Documentation

- [CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html) — `completeExceptionally`, `get`, `join`, `getNow`, `thenCompose`, `thenCombine`, `allOf`, `anyOf`, `cancel`.
- [CompletionStage](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html) — contracts for composing and propagating results/errors between stages.
- [Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html) — `get`, `get(timeout)`, `cancel`, and interruption contract.
- [CompletionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionException.html) — unchecked wrapper for exceptional completion.
- [ExecutionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ExecutionException.html) — checked wrapper at `Future.get`.
- [CancellationException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CancellationException.html) — cancellation state and propagation.
- [TimeoutException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeoutException.html) — wait timeout or timeout chosen by task as cause.
- [TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html) — time units for `get(timeout)`.
- [InterruptedException](https://docs.oracle.com/javase/8/docs/api/java/lang/InterruptedException.html) — controlling interruption of waiting threads.

**Remember:** in `CompletableFuture`, the exception seen at `get()`/`join()` is usually an **exceptional completion wrapper**, not the original business error. To diagnose a composed pipeline properly, identify the **source stage**, preserve the **cause chain**, understand the rules of `thenCompose`/`thenCombine`/`allOf`/`anyOf`, distinguish **cancellation** from **timeouts**, and apply recovery intentionally. Preserve original error semantics, never swallow errors with meaningless fallbacks, and block only at boundaries that truly require synchronization.
