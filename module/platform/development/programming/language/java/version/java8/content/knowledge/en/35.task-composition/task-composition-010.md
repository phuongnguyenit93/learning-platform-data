# Error Propagation Through Chains and Independent Branches in CompletableFuture

> **Module:** Java 8 — Task Composition. This lesson analyzes how an error travels through a `CompletableFuture` chain, the difference between a dependent chain and independent branches, composition with `thenCompose`/`thenCombine`/`allOf`/`anyOf`, and where to place error handling with `exceptionally`, `handle`, and `whenComplete`. Every API used in the complete runnable program is Java 8-compatible and remains supported on modern Java.

## 1. An Error Propagates Along Dependency Edges, Not System-Wide

Suppose a program processes an order through three steps:

~~~text
Fetch order
    |
    v
Validate data
    |
    v
Calculate fee
    |
    v
Output result
~~~

This is a **dependent chain**. If the validation step fails and is not recovered, the fee-calculation step has no valid input to continue with; futures for subsequent steps typically complete **exceptionally**.

In many applications, however, one source result feeds multiple branches:

~~~text
                  Fetch source data
                        |
             +----------+-----------+
             |                      |
             v                      v
       Compute report         Send extra stats
             |                      |
           error A                success
             |                      |
             v                      v
       branch A fails        branch B stays ok
~~~

When the source **succeeds**, an error arising inside **branch A** does not automatically break the **source** or **branch B**. This is a fundamental distinction: *errors propagate downward along dependency edges*, not backward up to the source or sideways to sibling stages.

Conversely, if the **shared source** itself completes exceptionally, all dependent stages requiring a successful input can become exceptional together. Each branch can still choose its **own recovery mechanism**, producing a normal result for its own branch.

### 1.1. Three Rules to Remember

1. **Success transformations run only when their input succeeds.** `thenApply`, `thenCompose`, and `thenCombine`'s action are defined for the success path under their conditions.
2. **Each stage is its own result.** When a child stage fails, it does not alter the already-completed parent stage's result; sibling stages do not automatically fail either.
3. **Recovery creates a new stage.** `exceptionally` and `handle` can turn a failed result into a fallback value for **the path downstream of the recovery stage**, without mutating the source.

### 1.2. A Minimal Java 8 Snippet

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(10);

CompletableFuture<Integer> bad = source.thenApply(x -> {
    throw new IllegalStateException("branch A failed");
});

CompletableFuture<Integer> good =
        source.thenApply(x -> x * 3);

// bad.isCompletedExceptionally() == true.
// good.join() == 30.
// source.join() == 10.
~~~

This is an **illustrative snippet** requiring `import java.util.concurrent.CompletableFuture;`. Since `source` completed normally with `10`, both branches can run independently; the failing branch does not "poison" the other branch.

## 2. Completion States of CompletableFuture

A `CompletableFuture<T>` can be:

- **Incomplete:** result not ready yet.
- **Completed normally:** holds a result of type `T`, including `null`.
- **Completed exceptionally:** holds a `Throwable` explaining why there is no normal result.
- **Cancelled:** cancellation is a form of exceptional completion for `CompletableFuture`, with `isCancelled` available to identify it separately.

| API | Meaning |
| --- | --- |
| `isDone()` | Completed in any form |
| `isCompletedExceptionally()` | Completed exceptionally, including cancellation |
| `isCancelled()` | That future itself was cancelled |
| `complete(value)` | Attempts to lock in a normal value; returns boolean indicating success |
| `completeExceptionally(error)` | Attempts to lock in an error; returns boolean |
| `cancel(boolean)` | Attempts cancellation completion; does not promise interrupting source task |
| `join()` | Waits/reads result; can throw unchecked exceptions |
| `get()` | Waits/reads result; throws checked exceptions, including interruption |

**`isDone()==true` does not mean success.** In a pipeline, determine which stage failed and why, rather than just checking whether the final future is "done".

### 2.1. An Exception Thrown Inside a Lambda Also Makes the New Stage Exceptional

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(5);

CompletableFuture<Integer> failed = source.thenApply(x -> {
    if (x == 5) {
        throw new IllegalArgumentException("invalid value");
    }
    return x * 2;
});
~~~

This is an **illustrative snippet**. The error occurs when the `thenApply` action runs. Future `failed` receives exceptional completion; `source` stays normally completed with `5`. The line calling `thenApply` does not necessarily throw the exception directly for a caller's `try/catch`: the error is typically captured inside the dependent stage.

### 2.2. completeExceptionally vs. Throwing Inside a Stage

There are two ways a failure originates:

~~~java
CompletableFuture<String> manual = new CompletableFuture<>();
manual.completeExceptionally(
        new IllegalStateException("backend unavailable"));
~~~

and:

~~~java
CompletableFuture<String> computed =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("backend unavailable");
        });
~~~

Both produce exceptional completion. Difference: one **explicitly** sets the error from outside, while the other fails **inside the task**. Consumers normally handle either via dependent stages or `get`/`join`.

Do **not** treat `completeExceptionally` as "throw an exception right at the call line". It primarily transitions the future's outcome; invalid API arguments (such as a null Throwable) are a separate matter.

## 3. Errors Flowing Along thenApply, thenAccept, and thenRun Chains

### 3.1. A Failing Stage Causes Downstream Success-Only Actions to Be Skipped

~~~java
CompletableFuture<Integer> root =
        CompletableFuture.completedFuture(3);

CompletableFuture<Integer> failed = root
        .thenApply(x -> x + 1)
        .thenApply(x -> {
            throw new IllegalStateException("step2");
        });

CompletableFuture<Integer> next = failed
        .thenApply(x -> x * 2);

// failed and next are both exceptional.
// Action x -> x * 2 is not executed.
~~~

This is an **illustrative snippet**. The second `thenApply` throws; stage `failed` has no `Integer` value to pass forward. Stage `next` **completes exceptionally**, rather than hanging pending forever.

Similarly:

- `thenAccept` consumes the value only when upstream completes normally.
- `thenRun` runs after upstream completes normally, taking no value.
- If upstream is already exceptional, the normal actions of these stages do not execute.
- Even `thenApplyAsync` does not run a success lambda with an exception as a placeholder value.

### 3.2. Errors Do Not Alter Earlier Successful Stages

~~~java
CompletableFuture<Integer> original =
        CompletableFuture.completedFuture(5);

CompletableFuture<Integer> later = original
        .thenApply(x -> x + 1)
        .thenApply(x -> {
            throw new IllegalStateException("later failed");
        });

// original.join() is still 5.
// later.isCompletedExceptionally() can be true.
~~~

Downstream completion has no automatic "rollback" for upstream. If an earlier step wrote to a database or sent a message, `CompletableFuture` does not undo that side effect either.

### 3.3. Registering Callbacks Before or After Stage Completion

You can attach `thenApply`/`handle`/`exceptionally` before or after a future completes. When the stage is already exceptional, normal callbacks do not run, while error handlers run per contract.

**Do not write an `isDone()` polling loop to decide whether to attach an error handler.** `CompletableFuture`'s callback and dependent-stage design handles already-completed sources cleanly.

## 4. Errors in thenCompose: Depending on a Nested Inner Stage

`thenCompose` takes a function returning `CompletionStage<U>` and **flattens** it into a single result stage. This is how you chain asynchronous tasks sequentially without producing `CompletableFuture<CompletableFuture<U>>`.

### 4.1. If the Outer Stage Failed

~~~java
CompletableFuture<String> outer = new CompletableFuture<>();

CompletableFuture<Integer> derived =
        outer.thenCompose(value ->
                CompletableFuture.completedFuture(value.length()));

outer.completeExceptionally(
        new IllegalArgumentException("outer error"));

// The function in thenCompose is not called.
// derived also completes exceptionally.
~~~

This is an **illustrative snippet**. If outer has no successful result, there is no `value` to choose the next stage along the normal path.

### 4.2. If the thenCompose Function Throws

~~~java
CompletableFuture<Integer> derived =
        CompletableFuture.completedFuture("x")
                .thenCompose(value -> {
                    throw new IllegalStateException("composer failed");
                });
~~~

This is an **illustrative snippet**. `derived` becomes exceptional because the action creating the inner stage threw. Generic types can still be inferred from the assignment context; in complex code, declare parameter or return types explicitly if the compiler needs help.

### 4.3. If the Inner Stage Failed

~~~java
CompletableFuture<Integer> composed =
        CompletableFuture.completedFuture(4)
                .thenCompose(x -> {
                    CompletableFuture<Integer> inner =
                            new CompletableFuture<>();
                    inner.completeExceptionally(
                            new UnsupportedOperationException("inner"));
                    return inner;
                });

// composed.isCompletedExceptionally() == true.
~~~

**The inner stage's error is reflected through the composed stage**, not hidden inside a nested future that callers forget to await. Still, an inner future may continue executing side effects if completed exceptionally from outside; composition does not automatically cancel source tasks.

### 4.4. Difference from thenApply

~~~java
CompletableFuture<CompletableFuture<Integer>> nested =
        CompletableFuture.completedFuture(4)
                .thenApply(x -> CompletableFuture.completedFuture(x * 2));

CompletableFuture<Integer> flat =
        CompletableFuture.completedFuture(4)
                .thenCompose(x -> CompletableFuture.completedFuture(x * 2));
~~~

This is an **illustrative snippet**. `thenApply` returns a **nested** future, whereas `thenCompose` returns a **flattened** future. This matters for error handling: if you accidentally keep a nested future and check only the outer one, you can miss inner failures.

## 5. Handling Errors With exceptionally: Recovery Placement Defines Scope

`exceptionally(Function<Throwable, ? extends T>)` returns a **new stage**:

- If the source stage **succeeds**, the value passes through; the recovery lambda does not run.
- If the source stage is **exceptional**, the lambda is called and can return a fallback `T`.
- If the recovery lambda **throws an exception**, the returned stage stays exceptional with the new error.
- It **does not mutate** the source stage's state and **does not automatically recover sibling branches**.

### 5.1. Early Recovery and Late Recovery Are Not Equivalent

~~~java
CompletableFuture<Integer> input = new CompletableFuture<>();

CompletableFuture<Integer> early = input
        .exceptionally(ex -> 5)
        .thenApply(x -> x + 1);

CompletableFuture<Integer> late = input
        .thenApply(x -> x * 2)
        .exceptionally(ex -> -7);

input.completeExceptionally(
        new IllegalArgumentException("bad input"));

// early.join() == 6.
// late.join() == -7.
// input remains completed exceptionally.
~~~

**Explanation:**

- `early` applies fallback 5 **before** `+1`, so the transformation runs and returns 6.
- `late` places fallback **after** multiplication; since multiplication is skipped when `input` fails, the fallback result is -7.
- Both are **independent branches** starting from `input` with different recovery policies.
- Neither branch makes `input` succeed again.

If a step requires real data to have business meaning, consider **not** recovering early with an arbitrary number like 0 or 5. Place fallbacks per contract, not merely to keep the pipeline from throwing.

### 5.2. exceptionally Handles Errors on the Stage It Attaches To

Example:

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> recovered = source.exceptionally(
        error -> "DEFAULT");
~~~

If source failed, `recovered` can succeed with `DEFAULT`. However:

~~~java
CompletableFuture<Integer> otherBranch =
        source.thenApply(String::length);
~~~

`otherBranch` still becomes exceptional if source failed. **Recovering one branch does not "cure" other branches sharing the same source.**

### 5.3. exceptionally Does Not Have to Go Only at the End

Recovery can be placed:

- **Early:** when downstream steps should run on the fallback.
- **Late:** when transformations should be skipped and a final fallback returned.
- **Per branch:** when branches have independent fallback policies.
- **After `allOf`/`thenCombine`:** to handle aggregate errors, though branch-specific details may be lost unless child futures are kept.

Placement decides which actions **actually run**, and whether errors are observed/logged at the right moment.

### 5.4. Exception Inside Recovery

~~~java
CompletableFuture<String> bad = new CompletableFuture<>();
CompletableFuture<String> recoveryFailed = bad.exceptionally(error -> {
    throw new IllegalStateException("fallback unavailable");
});

bad.completeExceptionally(
        new IllegalArgumentException("original"));
~~~

This is an **illustrative snippet**. `recoveryFailed` becomes exceptional with the recovery exception. `bad` retains its original failure reason. If both causes must be preserved, the application must define custom logging/exception wrapping; do not assume every framework preserves a full error tree automatically.

## 6. handle and whenComplete: Two Tools With Different Goals

### 6.1. handle Can Turn Both Success and Failure Into New Data

`handle(BiFunction<T,Throwable,U>)` is invoked when the source stage completes **normally or exceptionally**. It receives:

- `value` if there is a normal result; may be null if the future succeeded with null.
- `error` when exceptional; normally null on success.
- Result `U` returned by the callback, creating a new dependent stage.

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<String> status = source.handle(
        (value, error) -> error == null
                ? "SUCCESS:" + value
                : "FAILED");

source.completeExceptionally(
        new IllegalStateException("problem"));

// status.join().equals("FAILED") == true.
~~~

**Advantage:** `handle` can **change the result type** from `T` to `U`, unlike `exceptionally` which only returns a fallback of the same type `T`.

### 6.2. handle Can Produce a New Error

If `handle`'s lambda throws, **handle's dependent stage** becomes exceptional; the source stage retains its old outcome. Do not use `handle` with fallible side effects if you only intend to observe.

### 6.3. whenComplete Is for Observation, Not a Recovery Operator

`whenComplete(BiConsumer<T,Throwable>)` can inspect both result and error:

~~~java
CompletableFuture<String> observed = source.whenComplete(
        (value, error) -> {
            if (error != null) {
                // Record metrics, trace, or log.
            }
        });
~~~

If the callback completes normally, `observed` normally preserves source's success/failure outcome. `whenComplete` **has no replacement return value** like `handle`; to return a fallback, choose `exceptionally` or `handle`.

### 6.4. When the Observer Also Throws: Precedence Rules

An easy point of confusion:

- If source **succeeded**, yet the `whenComplete` observer throws, the **stage returned by whenComplete** becomes exceptional with the observer's error.
- If source was **already exceptional** and the observer also throws, the returned stage **keeps source's error as the prioritized cause** per the `CompletionStage` contract; do not expect the observer's error to replace the original cause.

Illustrative example:

~~~java
CompletableFuture<Integer> good =
        CompletableFuture.completedFuture(9);

CompletableFuture<Integer> observedGood = good.whenComplete(
        (value, error) -> {
            throw new IllegalStateException("observer");
        });

// observedGood failed because of "observer".

CompletableFuture<Integer> fail = new CompletableFuture<>();
CompletableFuture<Integer> observedFail = fail.whenComplete(
        (value, error) -> {
            throw new IllegalStateException("observer");
        });

fail.completeExceptionally(
        new IllegalArgumentException("original-error"));

// observedFail still has the source error "original-error".
~~~

Key takeaway for logging: an observer should not throw merely because the metrics backend is temporarily down, unless you **intentionally** want observer failures to fail the dependent stage. Keep `whenComplete` actions small, non-blocking, and properly guarded against errors.

### 6.5. Decision Table for the Three Tools

| Goal | `exceptionally` | `handle` | `whenComplete` |
| --- | --- | --- | --- |
| Runs on success | Does not run recovery; passes value through | Yes | Yes |
| Runs on failure | Yes | Yes | Yes |
| Can return a new result | Yes, same type `T` | Yes, arbitrary type `U` | No; observation |
| Used to produce a fallback | Yes | Yes | Not directly |
| Keeps source unchanged | Yes | Yes | Yes |
| Callback itself throws | New stage exceptional | New stage exceptional | Behavior depends on source outcome |
| Used for logging/metrics | Possible, though suboptimal if only observing | Possible | Usually appropriate |

A useful design rule: `whenComplete` **observes**, `exceptionally` **recovers from errors**, and `handle` **reads and transforms both outcomes**.

## 7. Independent Branches Sharing One Source

### 7.1. Source Succeeds, One Branch Fails

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<Integer> report = source.thenApply(value -> {
    throw new IllegalStateException("report failed");
});

CompletableFuture<Integer> statistics =
        source.thenApply(value -> value * 3);

source.complete(10);

// source.join() == 10.
// report.isCompletedExceptionally() == true.
// statistics.join() == 30.
~~~

This is an **illustrative snippet**. `report` and `statistics` are sibling dependent futures. An error inside `report` **does not** affect `statistics`'s result; `source` retains value 10.

### 7.2. Recovering One Branch Leaves the Other Untouched

~~~java
CompletableFuture<Integer> reportFallback =
        report.exceptionally(error -> 20);

// reportFallback.join() == 20.
// report stays failed.
// statistics stays 30.
~~~

Recovery is a new child stage only along `report -> reportFallback`.

### 7.3. Shared Source Fails: Multiple Branches Can Fail Together

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();

CompletableFuture<Integer> a = source.thenApply(x -> x + 1);
CompletableFuture<Integer> b = source.thenApply(x -> x * 3);

source.completeExceptionally(
        new IllegalStateException("source failed"));

// Both a and b can complete exceptionally.
// The x -> ... functions are not called.
~~~

**Difference:** Here the error belongs to the **common ancestor**. All downstream stages requiring success receive no value. To handle per branch, attach handlers on each branch; to share **one common fallback** for both, place recovery on an intermediate stage and have both branches depend on that **recovered stage**.

### 7.4. Branching Before vs. After Recovery

~~~text
Approach A: shared recovery

              root (may fail)
                    |
              exceptionally
                    |
            fallback result
               /         \
              /           \
          branch A      branch B


Approach B: per-branch recovery

              root (may fail)
               /         \
              /           \
          branch A      branch B
             |             |
         recover A     recover B
~~~

In **Approach A**, one fallback policy is shared, fitting when all branches agree on the same fallback value. In **Approach B**, each branch decides independently whether to skip, retry, return a default, or turn the error into data.

**Neither approach is universally better.** Check whether branches have independent goals and side effects.

## 8. Combining Two Results With thenCombine and Both-Family Variants

`thenCombine(other, fn)` runs `fn` only when **both inputs complete normally**. It is commonly used when results from two independent tasks are required.

~~~java
CompletableFuture<Integer> price = new CompletableFuture<>();
CompletableFuture<Integer> tax = new CompletableFuture<>();

CompletableFuture<Integer> total =
        price.thenCombine(tax, (p, t) -> p + t);
~~~

This is an **illustrative snippet**.

### 8.1. One Branch Fails: Combiner Is Not Invoked

~~~java
price.completeExceptionally(
        new IllegalStateException("price unavailable"));
tax.complete(8);

// total completes exceptionally.
// (p,t)->p+t does not run.
~~~

If `price` has no valid value, the combiner lacks two `Integer`s. However, **`tax` is not automatically cancelled** because `price` failed; it can still complete normally and hold `8`.

The exact instant the combined stage transitions to done when one input fails depends on completion mechanics and input states; **do not rely on catching the combined exception** as a cancellation mechanism for remaining work. Design cancellation/lifecycle separately if needed.

### 8.2. Recovering a Failing Branch Before Combining

~~~java
CompletableFuture<Integer> safePrice =
        price.exceptionally(error -> 0);

CompletableFuture<Integer> safeTotal =
        safePrice.thenCombine(tax, (p, t) -> p + t);

// If price failed and tax succeeded with 8,
// safeTotal can return 8 under the fallback price=0 policy.
~~~

This is an **illustrative snippet**. Fallback `0` might suit an optional component yet be **wrong** if missing a real price causes an invalid charge. Technical mechanics must align with business decisions.

### 8.3. Recovering After Combining

~~~java
CompletableFuture<Integer> displayTotal =
        total.exceptionally(error -> -1);
~~~

Here the fallback applies to **the entire combined result**, not just `price` errors. To classify each source's error individually, attach handlers to each branch before combining or keep the child futures to read their causes.

### 8.4. thenAcceptBoth and runAfterBoth

`thenAcceptBoth` and `runAfterBoth` also require both upstreams to complete normally to run their action. They differ in how many values reach the callback and the resulting stage type, usually `Void`:

- `thenAcceptBoth(other,(a,b)->...)` receives both values.
- `runAfterBoth(other,()->...)` runs when both complete normally, receiving no values.

If either upstream fails, the normal callback does not run and downstream reflects the error per contract.

## 9. allOf: Waiting on Many Futures and Receiving Exceptional Completion

`CompletableFuture.allOf(f1,f2,f3)` returns `CompletableFuture<Void>`:

- Completes after **all** provided futures complete.
- If all complete normally, the aggregate completes normally with `null`.
- If **at least one** future completes exceptionally, the aggregate also completes exceptionally.
- Does not automatically merge values from the futures into a list.
- Does not automatically stop/cancel remaining branches when one branch fails.

### 9.1. Example With One Failing Branch and One Later-Completing Branch

~~~java
CompletableFuture<String> a =
        CompletableFuture.completedFuture("A");
CompletableFuture<String> b = new CompletableFuture<>();
CompletableFuture<String> c = new CompletableFuture<>();

CompletableFuture<Void> all = CompletableFuture.allOf(a, b, c);

b.completeExceptionally(
        new IllegalStateException("b failed"));

// all is not done yet while c is pending.

c.complete("C");

// all completes exceptionally.
// c.join() still returns "C".
~~~

This is an **illustrative snippet** with no external tasks running. In real code, `allOf` is not a fail-fast mechanism stopping all sources: it is specified to complete **when all** have completed.

### 9.2. allOf Does Not Collect All Exceptions Into a List

If multiple inputs fail, `allOf` completes exceptionally yet **does not promise to build a collection of every error cause**. Do not rely on `allOf.join()` to obtain every branch's failure. It can throw a `CompletionException` corresponding to one cause per spec.

To get complete results:

- Keep references to each future.
- Attach `handle`/`whenComplete` individually on each branch to record status and cause.
- Wait for all stages that have been **mapped to safe results**, then inspect the aggregated data.

### 9.3. Pattern for Collecting All Branch Results Without Losing Errors

~~~java
CompletableFuture<String> safeA = a.handle(
        (value, error) -> error == null ? "A=" + value : "A=ERROR");
CompletableFuture<String> safeB = b.handle(
        (value, error) -> error == null ? "B=" + value : "B=ERROR");
CompletableFuture<String> safeC = c.handle(
        (value, error) -> error == null ? "C=" + value : "C=ERROR");

CompletableFuture<Void> safelyAll =
        CompletableFuture.allOf(safeA, safeB, safeC);

safelyAll.join();

String summary = safeA.join() + "," + safeB.join() + "," + safeC.join();
// "A=A,B=ERROR,C=C"
~~~

This is an **illustrative snippet** continuing `a,b,c` from section 9.1. `handle` converts each outcome into an explicit label; the aggregate over **safe stages** completes normally unless these handlers throw. The original `b` remains exceptional, not turned back into success.

**Do not hide errors in real applications:** replace `"B=ERROR"` with a result type carrying error code/cause if you need auditing, retries, or full reporting.

### 9.4. allOf With an Empty Array

`CompletableFuture.allOf()` with no arguments returns a CompletableFuture **already completed normally** with `null`. Do not confuse this with empty `anyOf()` in the next section.

## 10. anyOf: Outcome of the First Completed Future, Including Errors

`CompletableFuture.anyOf(f1,f2,...)` returns `CompletableFuture<Object>`. It completes when one input completes and adopts **the same outcome** as that selected input:

- If the reflected first input is **success**, the aggregate succeeds.
- If the reflected first input is **exception**, the aggregate becomes exceptional.
- Other inputs are not automatically cancelled or stopped.
- The result type is `Object`, requiring type control when inputs differ.

~~~java
CompletableFuture<String> fast = new CompletableFuture<>();
CompletableFuture<String> slow = new CompletableFuture<>();

CompletableFuture<Object> first =
        CompletableFuture.anyOf(fast, slow);

fast.completeExceptionally(
        new IllegalArgumentException("fast failed"));

slow.complete("LATER_OK");

// first is already exceptional.
// slow.join() is still "LATER_OK".
~~~

This is an **illustrative snippet** with explicit completion order. **`anyOf` does not mean "take the first successful result"**. If a failing branch completes early, the `anyOf` result can fail even if another branch succeeds afterward.

### 10.1. How anyOf Differs from thenCombine

| Tool | Composition condition | On error |
| --- | --- | --- |
| `thenCombine` | Both complete normally to run combiner | Combined stage exceptional, combiner skipped |
| `allOf` | All inputs have completed | Aggregate exceptional if any input failed |
| `anyOf` | One input has completed | Aggregate takes the selected input's outcome, including error |
| `thenCompose` | Source succeeds then follows an inner stage | Outer/inner errors reflected on flattened stage |

If you need to "race for **one success** while ignoring early failures", design stateful orchestration to count failures, select a winning success, handle **all-failed**, and stop unnecessary tasks under an explicit lifecycle. Do not swap in `anyOf` hoping it skips exceptions automatically.

### 10.2. anyOf With an Empty Array

`CompletableFuture.anyOf()` with no arguments returns an **incomplete** future. Where runtime code must never hang forever, handle the empty-input case upfront. Never call `join()` on an empty race without a contract or timeout.

## 11. "Either" Does Not Mean "Any Branch, Including Errors"

`applyToEither`, `acceptEither`, and `runAfterEither` use the concept of "normal completion of either of two inputs" to run their callback per Javadoc.

Example:

~~~java
CompletableFuture<String> a =
        CompletableFuture.completedFuture("A");
CompletableFuture<String> b =
        CompletableFuture.completedFuture("B");

CompletableFuture<String> chosen = a.applyToEither(
        b, String::toLowerCase);
~~~

This is an **illustrative snippet**. The callback receives one normal result and returns a transformed value, though you must not demand specifically A or B when both are already completed and the runtime may pick either eligible candidate.

**Be cautious with races between exceptional completion and normal completion:** do not interpret `applyToEither` as a retry strategy that always waits for a success, especially when one branch fails early or both fail. Specific error handling must be checked against the `CompletionStage` contract and target JDK. If business logic requires "first successful result" semantics, define explicit completion rules and test concurrency rather than guessing.

### 11.1. When the Either Callback Throws

Even after an input succeeds, `applyToEither`'s callback `fn` itself can throw an exception; the dependent stage then becomes exceptional. Thus **source success** never guarantees **success of all descendants**.

## 12. Cancellation and Errors Across Branches

`CompletableFuture.cancel(...)` marks a future as cancelled, and for CompletableFuture this is treated as **exceptional completion** with `CancellationException`. Dependent stages requiring success can complete exceptionally with a cancellation cause.

~~~java
CompletableFuture<Integer> source = new CompletableFuture<>();
CompletableFuture<Integer> child = source.thenApply(x -> x + 1);

source.cancel(true);

// source.isCancelled() == true.
// child.isCompletedExceptionally() == true.
// child may have isCancelled() == false because cancel was not called directly on child.
~~~

This is an **illustrative snippet**.

### 12.1. Does Cancelling a Child Cancel the Source?

Not automatically. Calling `child.cancel(...)` decides **child's** completion, without propagating backward to `source` to abort upstream computation by default. Other sibling stages can keep running and completing.

Thus, if a UI view no longer needs a result, cancelling one dependent future does not guarantee stopping the upstream network request or other views' processing.

### 12.2. cancel(true) Does Not Promise Interrupting the Supplier

`CompletableFuture` does not directly manage the lifecycle of all tasks that complete it. Per Javadoc, the `mayInterruptIfRunning` parameter **has no effect on interrupting CompletableFuture's computation**. If real I/O cancellation is required, manage task handles, cooperative interruption/cancellation, request cancellation, and timeouts at the relevant layer.

### 12.3. Cancellation Errors Through Dependents May Be Wrapped

A directly cancelled future can make `join()` throw `CancellationException`. However, a child completed exceptionally due to parent cancellation usually sees a `CompletionException` with cause `CancellationException`. When logging causes, unwrap appropriately rather than assuming every cancelled stage has the same outer exception class.

### 12.4. Do Not Equate Cancellation With Business-Rule Failure

Cancellation may mean the user stopped waiting, a task was closed, or a timeout policy triggered; a business failure may mean invalid data. A broad handler catching `Throwable` can misclassify everything as the same retryable error. Classify properly to decide logs, retries, warnings, and control flow.

## 13. Exception Wrapping: get, join, and Root Cause

### 13.1. get and join Have Different Wrapper Types

For a future completed exceptionally with `IllegalArgumentException`:

~~~java
CompletableFuture<Integer> bad = new CompletableFuture<>();
bad.completeExceptionally(
        new IllegalArgumentException("bad input"));
~~~

When reading:

~~~java
try {
    bad.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    // cause is usually IllegalArgumentException.
}
~~~

~~~java
try {
    bad.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    // cause is usually IllegalArgumentException.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Preserve interrupt status for higher layers.
}
~~~

These are **illustrative snippets**, requiring `CompletionException` and `ExecutionException` imports. `join()` avoids checked exceptions without **making errors disappear**. `get()` throws checked `InterruptedException`; never silently swallow interruption.

### 13.2. Errors Can Be Wrapped Across Multiple Layers

As an exception passes through multiple dependent stages, callbacks and adapters may wrap a cause in `CompletionException`. **Do not rely on an exact wrapper count** to identify domain errors. Unwrap standard wrappers in a controlled way for diagnostics, keeping in mind:

- Unwrap only wrapper types defined by your system contract.
- Do not flatten every `Throwable` into a meaningless generic business type.
- Preserve the original cause/stack trace when logging or forwarding errors.
- Avoid infinite loops if encountering an unusual exception graph.

An illustrative helper in the complete runnable program:

~~~java
static String rootCause(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current.getClass().getSimpleName()
            + ": " + current.getMessage();
}
~~~

This is an **illustrative method snippet inside a class**, not a standalone file.

### 13.3. When the Success Value Is null

`complete(null)` creates a success. In `handle((value,error))`, both value and error can be null. Therefore:

~~~java
CompletableFuture<String> f =
        CompletableFuture.completedFuture(null);

String label = f.handle((value, error) ->
        error == null ? "SUCCESS" : "FAILED").join();

// label == "SUCCESS".
~~~

Do not use `value == null` to conclude a stage failed. Check `error` and the output data contract.

## 14. Complete Java 8 Example: Chains, Branches, Composition, and Error Collection

Save the entire program below as **ErrorPropagationDemo.java**. It uses only futures completed with fixed data and synchronous callbacks, so stdout does not depend on thread scheduling, wall-clock time, or timezone. The program was verified using `javac --release 8`.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ErrorPropagationDemo {
    static String rootCause(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current.getClass().getSimpleName() + ": " + current.getMessage();
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger skipped = new AtomicInteger();
        CompletableFuture<Integer> original = new CompletableFuture<>();
        CompletableFuture<Integer> chainFailed = original
                .thenApply(x -> x + 1)
                .thenApply(x -> {
                    throw new IllegalStateException("step2");
                });
        CompletableFuture<Integer> skippedStage = chainFailed.thenApply(x -> {
            skipped.incrementAndGet();
            return x * 2;
        });
        CompletableFuture<Integer> chainRecovered =
                skippedStage.exceptionally(error -> -1);
        original.complete(3);
        System.out.println("chain root = " + original.join());
        System.out.println("chain failed = "
                + chainFailed.isCompletedExceptionally());
        System.out.println("chain skipped calls = " + skipped.get());
        System.out.println("chain recovered = " + chainRecovered.join());

        CompletableFuture<Integer> failedInput = new CompletableFuture<>();
        CompletableFuture<Integer> recoverEarly =
                failedInput.exceptionally(error -> 5)
                        .thenApply(x -> x + 1);
        CompletableFuture<Integer> recoverLate =
                failedInput.thenApply(x -> x * 2)
                        .exceptionally(error -> -7);
        failedInput.completeExceptionally(
                new IllegalArgumentException("input"));
        System.out.println("early recovery = " + recoverEarly.join());
        System.out.println("late recovery = " + recoverLate.join());
        System.out.println("source still failed = "
                + failedInput.isCompletedExceptionally());

        CompletableFuture<Integer> forkRoot = new CompletableFuture<>();
        CompletableFuture<Integer> badBranch = forkRoot.thenApply(x -> {
            throw new IllegalStateException("branch-A");
        });
        CompletableFuture<Integer> goodBranch =
                forkRoot.thenApply(x -> x * 3);
        CompletableFuture<Integer> recoveredBranch =
                badBranch.exceptionally(error -> 20);
        forkRoot.complete(10);
        System.out.println("fork root = " + forkRoot.join());
        System.out.println("fork branch A failed = "
                + badBranch.isCompletedExceptionally());
        System.out.println("fork branch B = " + goodBranch.join());
        System.out.println("fork recovered A = " + recoveredBranch.join());

        CompletableFuture<Integer> left = new CompletableFuture<>();
        CompletableFuture<Integer> right = new CompletableFuture<>();
        AtomicInteger combineCalls = new AtomicInteger();
        CompletableFuture<Integer> combination = left.thenCombine(
                right, (a, b) -> {
                    combineCalls.incrementAndGet();
                    return a + b;
                });
        left.completeExceptionally(new IllegalStateException("left"));
        right.complete(8);
        System.out.println("combine failed = "
                + combination.isCompletedExceptionally());
        System.out.println("combine action calls = " + combineCalls.get());
        System.out.println("independent right = " + right.join());

        CompletableFuture<Integer> composed =
                CompletableFuture.completedFuture(4)
                        .thenCompose(x -> {
                            CompletableFuture<Integer> inner =
                                    new CompletableFuture<>();
                            inner.completeExceptionally(
                                    new UnsupportedOperationException("inner"));
                            return inner;
                        });
        System.out.println("compose failed cause = "
                + composed.handle((value, error) ->
                        rootCause(error)).join());

        CompletableFuture<String> allA =
                CompletableFuture.completedFuture("A");
        CompletableFuture<String> allB = new CompletableFuture<>();
        CompletableFuture<String> allC = new CompletableFuture<>();
        CompletableFuture<Void> all =
                CompletableFuture.allOf(allA, allB, allC);
        allB.completeExceptionally(
                new IllegalStateException("all-B"));
        System.out.println("all before last done = " + all.isDone());
        allC.complete("C");
        System.out.println("all after last failed = "
                + all.isCompletedExceptionally());
        System.out.println("all cause = " + all.handle(
                (unused, error) -> rootCause(error)).join());
        System.out.println("all independent C = " + allC.join());

        CompletableFuture<String> safeA =
                allA.handle((value, error) ->
                        error == null ? "A=" + value : "A=ERROR");
        CompletableFuture<String> safeB =
                allB.handle((value, error) ->
                        error == null ? "B=" + value : "B=ERROR");
        CompletableFuture<String> safeC =
                allC.handle((value, error) ->
                        error == null ? "C=" + value : "C=ERROR");
        CompletableFuture.allOf(safeA, safeB, safeC).join();
        System.out.println("aggregate statuses = "
                + safeA.join() + "," + safeB.join() + "," + safeC.join());

        CompletableFuture<String> first = new CompletableFuture<>();
        CompletableFuture<String> second = new CompletableFuture<>();
        CompletableFuture<Object> any =
                CompletableFuture.anyOf(first, second);
        first.completeExceptionally(
                new IllegalArgumentException("first-error"));
        second.complete("LATER_OK");
        System.out.println("any failed = "
                + any.isCompletedExceptionally());
        System.out.println("any cause = "
                + any.handle((value, error) -> rootCause(error)).join());
        System.out.println("any independent second = " + second.join());

        CompletableFuture<Integer> good =
                CompletableFuture.completedFuture(9);
        CompletableFuture<Integer> observeGood = good.whenComplete(
                (value, error) -> {
                    throw new IllegalStateException("observer");
                });
        System.out.println("observer on good = "
                + observeGood.handle((value, error) ->
                        rootCause(error)).join());

        CompletableFuture<Integer> fail =
                new CompletableFuture<>();
        CompletableFuture<Integer> observeFail = fail.whenComplete(
                (value, error) -> {
                    throw new IllegalStateException("observer");
                });
        fail.completeExceptionally(
                new IllegalArgumentException("original-error"));
        System.out.println("observer on failure = "
                + observeFail.handle((value, error) ->
                        rootCause(error)).join());

        CompletableFuture<Integer> canceled = new CompletableFuture<>();
        CompletableFuture<Integer> cancelChild =
                canceled.thenApply(x -> x + 1);
        canceled.cancel(true);
        System.out.println("source canceled = " + canceled.isCancelled());
        System.out.println("child canceled = " + cancelChild.isCancelled());
        System.out.println("child exceptional = "
                + cancelChild.isCompletedExceptionally());
        System.out.println("child cause = "
                + cancelChild.handle((value, error) ->
                        rootCause(error)).join());

        CompletableFuture<Integer> failedRead = new CompletableFuture<>();
        failedRead.completeExceptionally(
                new IllegalArgumentException("read-error"));
        try {
            failedRead.join();
        } catch (CompletionException error) {
            System.out.println("join wrapper = "
                    + error.getClass().getSimpleName());
        }
        try {
            failedRead.get();
        } catch (ExecutionException error) {
            System.out.println("get wrapper = "
                    + error.getClass().getSimpleName());
        }
    }
}
~~~

Compile command with a JDK supporting `--release 8` (e.g., JDK 17+):

~~~bash
javac --release 8 ErrorPropagationDemo.java
java ErrorPropagationDemo
~~~

**Exact JDK-verified stdout:**

~~~text
chain root = 3
chain failed = true
chain skipped calls = 0
chain recovered = -1
early recovery = 6
late recovery = -7
source still failed = true
fork root = 10
fork branch A failed = true
fork branch B = 30
fork recovered A = 20
combine failed = true
combine action calls = 0
independent right = 8
compose failed cause = UnsupportedOperationException: inner
all before last done = false
all after last failed = true
all cause = IllegalStateException: all-B
all independent C = C
aggregate statuses = A=A,B=ERROR,C=C
any failed = true
any cause = IllegalArgumentException: first-error
any independent second = LATER_OK
observer on good = IllegalStateException: observer
observer on failure = IllegalArgumentException: original-error
source canceled = true
child canceled = false
child exceptional = true
child cause = CancellationException: null
join wrapper = CompletionException
get wrapper = ExecutionException
~~~

### 14.1. Explaining the Chain Result Group

- `original` succeeds with 3. The `+1` step finishes, and the next step throws `IllegalStateException("step2")`.
- `chainFailed` is exceptional; `skippedStage`'s lambda does not run, so `skipped.get()==0`.
- `chainRecovered` gets `-1` via `exceptionally`, while `source` and `chainFailed` preserve their respective outcomes.

### 14.2. Explaining Recovery Placement

- `recoverEarly` turns the error into 5 **before** adding 1, returning 6.
- `recoverLate` skips multiplying by 2 and returns fallback `-7` because recovery occurs **afterward**.
- `failedInput` stays failed, showing handlers create new stages without mutating sources.

### 14.3. Explaining Sibling Branches

- `forkRoot` succeeds with 10.
- `badBranch` throws, so it becomes exceptional.
- `goodBranch` multiplies by 3 and succeeds with 30.
- `recoveredBranch` handles branch A's failure as 20. Neither `source` nor branch B is altered.

### 14.4. Explaining Combining Two Sources and thenCompose

- `left` failed, `right` succeeded with 8: `thenCombine` does not run the combiner, so `combineCalls==0` and the combined stage fails.
- `composed` failed because the inner stage returned by `thenCompose` completed exceptionally. `rootCause` reveals `UnsupportedOperationException: inner`.

### 14.5. Explaining allOf and anyOf

- `allOf` is not completed while `allC` is pending, even though `allB` already failed. After `allC.complete("C")`, the aggregate fails from `allB` in this single-error example.
- `allC` still succeeds, showing `allOf` does not cancel siblings.
- `safeA/safeB/safeC` use `handle` to produce three readable outcomes and wait for all of them.
- `anyOf` failed when `first` completed exceptionally first; `second` later completed with `LATER_OK` without changing the aggregate's outcome.

### 14.6. Explaining Callbacks, Cancellation, and Exception Wrapping

- `whenComplete` on success where the observer throws fails the returned stage with the observer's error.
- `whenComplete` on a failed source where the observer also throws prioritizes the source's error.
- `canceled` was cancelled directly, whereas `cancelChild` receives propagated error state without necessarily having `isCancelled()==true`.
- `join` and `get` read a failed future through different wrappers: `CompletionException` and `ExecutionException`.

**Verification scope:** This is a deterministic example of `CompletableFuture` semantics, not a performance benchmark or multi-threaded callback ordering test. The code runs in one process without network or database calls.

## 15. Common Error-Propagation Mistakes

### Mistake 1 — Thinking One Branch Failing Breaks All Other Branches

When `source` succeeds, an error inside branch A propagates only down A's descendants, not backward to `source` or sideways to branch B. **Fix:** trace the dependency graph accurately; keep branch-specific handlers when needed.

### Mistake 2 — Thinking a Shared Source Failing Affects Only One Branch

If `source` fails, all branches requiring `source` to succeed receive no value. **Fix:** recover at an intermediate source if a shared policy is desired, or recover each branch individually.

### Mistake 3 — Assuming thenApply Runs Even When Upstream Failed

No. `thenApply` is the success path. **Fix:** use `exceptionally`/`handle` to process exceptional completions instead of expecting normal transforms to run on a `Throwable`.

### Mistake 4 — Ignoring Where exceptionally Is Placed

Early recovery lets downstream steps run on the fallback; late recovery skips intermediate transforms. **Fix:** sketch the chain graph before choosing handler placement.

### Mistake 5 — Thinking exceptionally Mutates the Source

No. It creates a dependent stage. **Fix:** retain the reference to the recovered stage when downstream needs the fallback.

### Mistake 6 — Using Only whenComplete to Turn Errors Into Success

`whenComplete` returns no value; if the observer does not throw, the old outcome passes through. **Fix:** use `handle` or `exceptionally` when recovery is needed.

### Mistake 7 — Observer Throwing on a Successful Source

The stage returned by `whenComplete` can fail from the observer's exception, breaking the pipeline despite successful business computation. **Fix:** logger/metrics observers should handle their own errors.

### Mistake 8 — Thinking an Observer Throw Overrides an Already-Failed Source Error

When the source is already exceptional, `whenComplete` rules prioritize the source's error on the returned stage. **Fix:** do not rely on an observer throwing to replace an existing cause.

### Mistake 9 — Thinking thenCompose Hides Inner Future Errors

`thenCompose` flattens stages; inner errors pass through the flattened stage. **Fix:** use `thenCompose` instead of `thenApply` returning a nested future when the real outcome must be awaited.

### Mistake 10 — Thinking thenCombine Runs When One Branch Fails

The combiner requires **both** inputs to complete normally. **Fix:** define per-branch fallbacks before combining or aggregate recovery after combining.

### Mistake 11 — Thinking allOf Is Fail-Fast and Stops Other Tasks

`allOf` waits for all inputs to complete per contract; it does not auto-cancel or interrupt other sources. **Fix:** manage cancellation, deadlines, and task lifecycles separately.

### Mistake 12 — Thinking allOf Collects Every Error Cause

The aggregate does not promise a list of all failures. **Fix:** transform each input with `handle`/status objects before aggregating reports.

### Mistake 13 — Using anyOf to Wait for the First Success

`anyOf` can lock in an exception from an early-completing branch. **Fix:** if first-success is needed, build orchestration that explicitly skips early errors and handles all-failed.

### Mistake 14 — Calling Empty anyOf() and Indefinitely Calling join

With no inputs, the result future stays incomplete. **Fix:** validate input lists before composing and define empty-input behavior.

### Mistake 15 — Confusing Empty allOf() With Empty anyOf()

Empty `allOf()` is already completed normally with `null`; empty `anyOf()` stays pending. **Fix:** test both boundary cases.

### Mistake 16 — Treating Cancellation Like Every Other Business Error

Cancellation carries distinct semantics, often skipping retries/error alerts. **Fix:** inspect `CancellationException` and `isCancelled` on the relevant stage.

### Mistake 17 — Believing Cancelling a Child Cancels the Source and Siblings

Cancellation does not propagate backward to parents or sideways to siblings. **Fix:** cancel source tasks explicitly when the business truly no longer needs them.

### Mistake 18 — Thinking cancel(true) Definitely Interrupts supplyAsync

`CompletableFuture` does not use that flag to stop underlying processing. **Fix:** control tasks/I/O/executors via their specific APIs.

### Mistake 19 — Calling join Mid-Nonblocking-Chain and Causing Deadlock

If the same small executor must run the task completing the future that a worker is blocked waiting on via `join`, the system can deadlock. **Fix:** compose non-blockingly using `thenCompose`/`thenCombine`/`handle`.

### Mistake 20 — Swallowing InterruptedException from get

`get()` can be interrupted. **Fix:** handle cancellation policy or restore interrupt status appropriately.

### Mistake 21 — Losing Root Causes After Multiple Wrapping Layers

`CompletionException` and `ExecutionException` can wrap business errors. **Fix:** unwrap in a controlled way, preserve stack traces/causes, and log at appropriate boundaries.

### Mistake 22 — Thinking isDone() Means Success

`isDone` is true for failures and cancellations too. **Fix:** inspect the actual outcome or use handlers to interpret states properly.

### Mistake 23 — Using Fake Fallback Values for Critical Data

If a product price does not exist, falling back to 0 can produce wrong payments. **Fix:** recover only when business rules allow; otherwise preserve exceptional completion and return a contract-compliant error.

### Mistake 24 — Exposing Raw Throwables in Public APIs

Internal exceptions can contain sensitive details or stack traces. **Fix:** classify and map to safe error codes/messages at boundaries; log full causes internally where permitted.

### Mistake 25 — Writing Side Effects Before Recovery and Expecting Recovery to Roll Them Back

`CompletableFuture` does not transactionally undo earlier email/DB/network actions. **Fix:** use transactions, idempotency keys, or sagas/compensation per business requirements.

### Mistake 26 — Brittle Assertions on Sibling Callback Ordering

Two sibling stages can run on arbitrary threads at unpredictable times. **Fix:** test values and invariants, never asserting log order unless an explicit dependency chain exists.

### Mistake 27 — Using Async Methods Without Controlling the Executor

`thenApplyAsync` or `supplyAsync` may use the default executor; for blocking workloads, resources may be unsuitable. **Fix:** choose an explicit executor per workload and manage shutdown.

### Mistake 28 — Using Post-Java-8 APIs on a Java 8 Baseline

`failedFuture`, `orTimeout`, and `completeOnTimeout` were added after Java 8; `exceptionallyCompose`/`exceptionallyAsync` are also absent in Java 8. **Fix:** when targeting Java 8, use `new CompletableFuture` + `completeExceptionally`, `ScheduledExecutorService`, and `handle/thenCompose`; if using a newer JDK, state the baseline explicitly.

## 16. Designing Safe Error Pipelines in Real Applications

### 16.1. Classify Errors at Boundaries

Not all exceptions share the same policy:

| Failure category | Example | Common policy |
| --- | --- | --- |
| Input validation | `IllegalArgumentException`, business validation | Do not auto-retry the same data |
| Transient network | Temporary timeout, flaky connection | Bounded retry if idempotent |
| Authorization | Invalid access rights | Fail fast, controlled notification |
| Cancellation | User stopped waiting | Cancel/release resources if possible |
| Downstream unavailable | DB/external service error | Controlled fallback or fail per SLA |
| Programming bug | NPE inside lambda | Alert/monitor; do not swallow and fake success |

A global `exceptionally(error -> defaultValue)` can hide severe programming bugs. Classify root causes where sufficient context exists and recover only situations with genuine solutions.

### 16.2. Log at Boundaries, Avoid Duplicate Logging at Every Stage

If the same error travels through 5 stages, attaching `whenComplete` to log the full stack trace at each stage produces 5 identical records. Pick a few meaningful boundaries:

- When the I/O source fails, record request/correlation ID context.
- When converting an error to a fallback, record the policy applied.
- At API exit, map domain errors into safe encoded responses.

Propagate **correlation IDs** or tracing context via an appropriate library rather than assuming `ThreadLocal` context flows automatically across async callbacks.

### 16.3. Do Not Lose Errors When Collecting Branches

An illustrative result structure:

~~~java
final class BranchResult<T> {
    final T value;
    final Throwable error;

    private BranchResult(T value, Throwable error) {
        this.value = value;
        this.error = error;
    }

    static <T> BranchResult<T> success(T value) {
        return new BranchResult<>(value, null);
    }

    static <T> BranchResult<T> failure(Throwable error) {
        return new BranchResult<>(null, error);
    }
}
~~~

This is a **separate illustrative class** to be placed in an appropriate Java file when used. Each branch can map its outcome to `BranchResult` via `handle`, followed by `allOf` on the result-holding futures. The key is **keeping both value and error** to decide once all branches report in.

### 16.4. Do Not Treat Async Errors as "No Result"

`null` can be a valid success per contract. If an API needs to distinguish:

- Business object absent (not found).
- Task failed.
- Task cancelled.
- Task incomplete.

Express these via explicit result types/error policies instead of collapsing all of them into `null` or `"N/A"`.

### 16.5. Retries Must Consider Idempotency

A branch may fail after a side effect succeeded remotely while the ack failed. Immediate retry can cause duplicates. `CompletableFuture` only carries outcomes and does not guarantee the real operation never ran. Before retrying, define transaction boundaries, idempotency keys, backoff, and rollback/compensation capabilities.

## 17. API Selection Table by Dependency Relationship

| Intent | Use | Error notes |
| --- | --- | --- |
| Transform after one source succeeds | `thenApply` | Upstream error → action does not run |
| Continue async task sequentially | `thenCompose` | Inner stage errors propagate to flattened stage |
| Wait for two normal results and combine | `thenCombine` | Either side fails → combiner does not run |
| Wait for all futures to finish | `allOf` | Any side fails → aggregate fails, no error list |
| Receive the first completed outcome | `anyOf` | Can receive an early branch's exception |
| Recover error with same-type fallback | `exceptionally` | Early vs. late placement changes downstream pipeline |
| Handle both success and failure, optionally changing type | `handle` | Handler throws → new stage fails |
| Observe error/value | `whenComplete` | Observer can affect returned stage outcome if it throws |
| Determine failure type on blocking read | `get`/`join` | Different exception wrappers |
| Create a failed future using Java 8 APIs | `new CompletableFuture` + `completeExceptionally` | `failedFuture` exists only on newer JDKs |
| Execute action with explicit executor | `thenApplyAsync(...,executor)` | Changes execution context only, not error rules |
| Cancel a dependent future | `cancel` on child | Does not cancel source/siblings automatically |
| Wait for non-failing branch even if sibling failed | Keep each branch future | Do not read only the `allOf` aggregate |

## 18. Checklist for Testing Chain and Branch Error Propagation

1. Source completes normally; second stage throws.
2. Stages after the failing stage **do not run** normal lambdas.
3. Source and stages before the failing stage preserve original results.
4. End-of-chain recovery returns a correctly typed fallback.
5. Early recovery supplies data to downstream transforms.
6. One branch failing after source success **does not** break siblings.
7. Failure in a **shared source** affects all dependent branches requiring success.
8. Recovering one branch **does not** alter source or siblings.
9. `thenCompose` reflects outer failures, composer failures, and inner failures.
10. `thenCombine` action does not run when any input fails.
11. Merging two branches uses **domain-valid** fallbacks, never dangerous fake prices.
12. `allOf` is not done while an input remains pending.
13. `allOf` fails if at least one input fails.
14. `allOf` does not auto-cancel remaining inputs.
15. Per-input success/failure collected via `handle` before aggregation.
16. `anyOf` receives an early-completing input's failure even if another input succeeds later.
17. Empty input lists have explicit policies for `allOf` and `anyOf`.
18. `whenComplete` observers do not throw on normal production paths.
19. When an observer throws on success, the dependent stage receives the observer's error.
20. When an observer throws on failure, the original error takes precedence.
21. Parent cancelled → child reflects exceptional completion; do not assume child automatically has `isCancelled()==true`.
22. Child cancel does not auto-cancel parent or siblings.
23. `get` and `join` catch appropriate wrappers and interruption.
24. Test futures succeeding with `null`, never inferring failure.
25. Retry/timeout tests do not assume fixed callback/thread winners.
26. Tests leave no executor threads alive after completion.
27. Where I/O exists, verify idempotency, transactions, and cleanup separately.
28. If targeting Java 8, verify compilation with `--release 8`.

### 18.1. Short Value-Check Cases

| Test | Key result |
| --- | --- |
| `completedFuture(3).thenApply(x->x+1)` | 4 |
| Transform lambda throws | Dependent stage exceptional |
| `failed.exceptionally(e->5)` | New stage returns 5 |
| Recovery after failed transform | Blocked transform does not run |
| Two siblings on source 10 | One can fail while the other returns 30 |
| `thenCombine` one side fails | Combiner skipped |
| `thenCompose` inner fails | Flattened stage fails |
| `allOf` one failed, one pending | Incomplete until all done |
| `allOf` all inputs done, one failed | Aggregate exceptional |
| `anyOf` failure before success | Aggregate exceptional |
| `whenComplete` success + observer error | Observed stage fails |
| `whenComplete` source error + observer error | Observed stage preserves source error |
| Parent cancel | Dependent stage exceptional |
| `join` reading failed future | `CompletionException` normally |
| `get` reading failed future | `ExecutionException` |

## 19. Self-Check Exercises and Answers

**Q1.** What does `source.thenApply(f).thenApply(g)` do if `f` throws an exception?

**Answer:** `f`'s stage becomes exceptional; action `g` does not run and `g`'s stage normally completes exceptionally due to the upstream failure.

**Q2.** Does a failure at stage `g` turn an earlier `source` stage into failed?

**Answer:** No. Completion only propagates downward to dependent stages, without overwriting ancestor outcomes.

**Q3.** Two sibling branches share a successful source. A fails in its action; can B still succeed?

**Answer:** Yes. A's error does not automatically fail B.

**Q4.** If the shared source fails, do two `thenApply` siblings run their callbacks?

**Answer:** No, because both require source to complete normally; both can complete exceptionally and each branch can recover individually.

**Q5.** Do `exceptionally` placed before and after `thenApply` always produce the same result?

**Answer:** No. When source fails, earlier recovery can provide a fallback for `thenApply` to run on; later recovery skips the transform and returns its fallback.

**Q6.** Does `exceptionally` change a failed source's state to success?

**Answer:** No. It creates a new dependent stage holding the recovered result.

**Q7.** If `thenCompose` returns a failed inner future, what happens to the outer flattened stage?

**Answer:** The stage returned by `thenCompose` also becomes exceptional with the inner stage's failure.

**Q8.** When one input of `thenCombine` fails, does the combiner `BiFunction` run?

**Answer:** No. It runs only when both inputs succeed.

**Q9.** Does `allOf` stop other futures when one future fails?

**Answer:** No. It waits for all futures to complete, and the aggregate fails if any input failed; source tasks must be managed separately.

**Q10.** Can you obtain every error cause across all branches from `allOf.join()` alone?

**Answer:** No guarantee. Observe/collect each child future with `handle` or an equivalent mechanism.

**Q11.** Does `anyOf` wait for the first successful branch?

**Answer:** No. An earlier exceptional completion can also lock in failure for the aggregate.

**Q12.** How do `allOf()` and `anyOf()` with 0 inputs differ?

**Answer:** `allOf()` returns a normally completed future with `null`; `anyOf()` returns a still-pending future.

**Q13.** How do `handle` and `whenComplete` differ?

**Answer:** `handle` returns a new result (potentially of a different type), fitting recovery/transformation; `whenComplete` is for observation and preserves the original outcome if the callback finishes normally.

**Q14.** What happens with `whenComplete` on a successful source when the observer throws?

**Answer:** The stage returned by `whenComplete` can fail with the observer's exception; the successful source stays unchanged.

**Q15.** What happens with `whenComplete` on an already-failed source when the observer also throws?

**Answer:** By contract, the source error takes precedence on the returned dependent stage.

**Q16.** If parent is cancelled, does child necessarily have `isCancelled()==true`?

**Answer:** No. Child may complete exceptionally with `CompletionException` wrapping `CancellationException`, while child itself was not directly cancelled.

**Q17.** When using `get` or `join` to catch a business exception inside a failed future, what should you do?

**Answer:** Catch the corresponding wrapper (`ExecutionException`, `CompletionException`, or `CancellationException`) and inspect `getCause()` per policy; restore the interrupt flag when catching `InterruptedException`.

**Q18.** Should you use a single `exceptionally(e -> null)` to hide all errors?

**Answer:** Not by default. It can turn serious errors into null successes, leaving callers unaware of failures. Do so only when null is a valid fallback by contract.

**Q19.** What problem can a `whenComplete` logging errors at every stage cause?

**Answer:** Logging the same error repeatedly, increasing load and muddying traces; pick sensible boundaries.

**Q20.** Why does cancelling a dependent future not necessarily cancel the source task?

**Answer:** `CompletableFuture` does not implement backward cancellation along dependencies, and `cancel(true)` does not guarantee interrupting source execution.

## 20. Summary

- **Errors propagate along dependency edges:** a failed ancestor makes success-only descendants skip their actions; a failed descendant does not alter ancestors or siblings.
- **Recovery is a new stage:** `exceptionally` and `handle` change the outcome of the pipeline **downstream of the recovery point**, without turning a failed source into success.
- **Recovery placement matters:** early recovery feeds fallbacks into transforms; late recovery skips transforms and handles the combined failure.
- **`thenCompose` flattens async stages** and surfaces inner-stage failures on the final result.
- **`thenCombine` requires both inputs to succeed**; one side failing prevents the combiner from running without stopping the other side.
- **`allOf` waits for all inputs to finish** and fails if at least one branch fails; it does not promise collecting all exceptions or cancelling sources.
- **`anyOf` adopts the outcome of the first completed future**, including exceptional ones; it is not a first-success combinator.
- **`handle` can transform both success and failure**, while **`whenComplete` is mainly for observation**, avoiding throwing observers.
- **Cancellation** is exceptional completion, yet does not automatically halt source execution or propagate backward/sideways to siblings.
- **`join` and `get` differ in exception wrapping**; to understand domain errors, preserve causes and unwrap in a controlled way.
- This lesson uses Java 8 APIs still supported on modern JDKs; post-Java-8 methods are distinguished to avoid compatibility mistakes.

### Official References

- [Oracle Java SE 8 — CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 8 — CompletionStage](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html)
- [Oracle Java SE 8 — Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html)
- [Oracle Java SE 8 — CompletionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionException.html)
- [Oracle Java SE 8 — ExecutionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ExecutionException.html)
- [Oracle Java SE 25 — CompletableFuture (still-supported API)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 25 — CompletionStage](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html)
