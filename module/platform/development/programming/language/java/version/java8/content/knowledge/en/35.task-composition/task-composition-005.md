# anyOf and Handling the First Completed Result in Java

## 1. The Problem: Multiple Competing Tasks, Only Need the First Result

When building Java systems, you sometimes dispatch **multiple asynchronous tasks** at the same time and want to respond as soon as **any one task completes**:

- Query two read replicas and pick whichever response arrives first to reduce tail latency.
- Run multiple independent computations and take whichever finishes first.
- Race an I/O operation against a deadline signal.
- Read from both a cache and an external service, accepting whichever responds faster.
- Wait for one of several events to advance workflow state.

`CompletableFuture.anyOf(...)` in `java.util.concurrent` is the core tool for this pattern. This API has been supported since **Java 8** and continues to be present in modern Java.

However, a very dangerous misconception is that **`anyOf` returns the "first successful result"**. In reality, it completes when **the first input completes**, even if that input **failed or was cancelled**. A subsequent successful input **cannot repair an already-failed anyOf result**.

To use it properly, answer five questions before choosing `anyOf`:

1. **What counts as winning?** Any completion, only a successful completion, or a result meeting a quality condition?
2. **What if the first task fails?** Fail immediately, wait for another source, or retry?
3. **What type is the resulting data?** `anyOf` returns `CompletableFuture<Object>`; does the caller lose type safety?
4. **What should the remaining tasks do?** Keep running, cancel if owned, or still finish to update a cache?
5. **Is there a deadline?** Timing out while waiting for a result differs from interrupting/aborting background work.

This lesson belongs to the **"Task Composition"** section of the Java 8 track, focusing on **"anyOf and handling the first completed result"**. All concepts and APIs demonstrated still apply in modern Java; APIs added after Java 8 are explicitly noted. Complete programs use **JDK 17+** and do not rely on deprecated practices.

## 2. Exact Contract of CompletableFuture.anyOf

Signature:

```java
public static CompletableFuture<Object> anyOf(
        CompletableFuture<?>... cfs);
```

Key points of the contract:

- Input is a **varargs array of `CompletableFuture<?>`**, not generic `Future<?>` or arbitrary `CompletionStage<?>`.
- Returns **a new `CompletableFuture<Object>`**, completed when **any one of the inputs** completes.
- If the winning input **completes normally**, the returned future completes normally with the **same value**, including `null`.
- If the winning input **completes exceptionally**, the returned future also completes exceptionally; observing via `join()` typically yields `CompletionException` wrapping the cause.
- If the winning input **is cancelled**, that is also exceptional completion; the output completes exceptionally with `CancellationException` as its cause.
- If **no futures** are passed, `anyOf()` returns **an incomplete CompletableFuture**. Do not call `join()` and wait forever on that result.
- If the varargs array itself or **any element** is `null`, the API throws `NullPointerException`.
- `anyOf` **does not automatically cancel** the other futures, does not roll back their side effects, and does not guarantee completion order among concurrent inputs.

These points are part of the current `CompletableFuture` API contract, not accidental behavior of one JDK build.

### 2.1. Understanding "any": Completion, Not Success

`CompletableFuture` exhibits observable outcomes such as:

| Input A | Input B | Typical anyOf result if A completes first |
| --- | --- | --- |
| A succeeds with `"A"` | B still pending | Succeeds with `"A"` |
| A succeeds with `null` | B still pending | Succeeds with `null` |
| A throws `IllegalStateException` | B will succeed later | Fails with A's error |
| A is `cancel`led | B still working | Exceptional completion related to `CancellationException` |
| Both A and B pending | Neither completed | anyOf keeps waiting |
| A and B complete nearly simultaneously | Both have results | One input wins the completion race; no guaranteed result order |
| No inputs | — | Returned future remains incomplete |

**Attention:** If you pass multiple futures that are **already completed** before calling `anyOf`, do not treat varargs element order as a reliable selection rule. The API only promises to pick one eligible completed input, not always the first element, smallest value, or earliest timestamp.

### 2.2. Output Result Is "Locked In" After the First Win

Once a CompletableFuture has completed normally or exceptionally, a subsequent `complete(...)`/`completeExceptionally(...)` cannot alter its state through normal completion mechanisms.

Suppose A wins with `"FAST"`; B later finishes with `"SLOW"`. The `anyOf(A,B)` result stays `"FAST"`. If A wins with an exception, B succeeding later **does not recover** the output's exception.

`CompletableFuture.obtrudeValue`/`obtrudeException` exist for very specialized administrative scenarios, not as a normal way to "swap the winner"; do not use them as a recovery policy here.

## 3. Minimal Example: Controlling Who Completes First

Instead of using `Thread.sleep` and hoping one task runs "faster" under thread scheduling, explicitly create two incomplete futures:

```java
CompletableFuture<String> slow = new CompletableFuture<>();
CompletableFuture<String> fast = new CompletableFuture<>();

CompletableFuture<Object> first =
        CompletableFuture.anyOf(slow, fast);

fast.complete("FAST");   // Explicitly let fast complete first.
System.out.println(first.join());  // FAST

System.out.println(slow.isDone()); // false
slow.complete("SLOW");

System.out.println(first.join());  // Still FAST.
```

This snippet lives **inside a method** with `import java.util.concurrent.*;`. The result does not depend on scheduler races because the test controls completion timing via `complete`.

`first.join()` **can block** if all inputs are incomplete; in this example we complete `fast` before calling it, so it does not block. In production, limit calling `join()` inside callbacks and design explicit deadlines if a task might never respond.

### 3.1. Timeline Diagram

```text
Time             future fast        future slow           anyOf(fast, slow)
--------------------------------------------------------------------------------
t0               pending            pending               pending
t1               complete("FAST")   pending               complete("FAST")
t2               done               complete("SLOW")      still "FAST"
--------------------------------------------------------------------------------
```

`anyOf` lets you pick the **first completed result**, but does not promise that the **entire system** executes only one task. `slow` may still consume CPU/network and cause side effects until it finishes or is cancelled by an appropriate mechanism.

### 3.2. If A and B Actually Run on Two Executor Threads

You can write:

```java
CompletableFuture<String> fromReplicaA =
        CompletableFuture.supplyAsync(
                () -> readFromReplica("A"), executor);

CompletableFuture<String> fromReplicaB =
        CompletableFuture.supplyAsync(
                () -> readFromReplica("B"), executor);

CompletableFuture<Object> first =
        CompletableFuture.anyOf(fromReplicaA, fromReplicaB);
```

This is an **illustrative snippet**, requiring `readFromReplica` and `Executor executor` to be declared. `supplyAsync` executes the Supplier on the executor; `anyOf` only **observes completion**, without deciding which source runs first. With two replicas returning different data, the final winner depends on environment, latency, contention, and completion state.

**Do not assert the winning replica name** in a genuinely parallel test without controlling signals. To test deterministically, use `CompletableFuture.complete(...)` or `CountDownLatch` as shown in the full program below.

## 4. Error Arrives First: anyOf Can Fail Even When Another Source Succeeds

This is the single biggest trap:

```java
CompletableFuture<String> primary = new CompletableFuture<>();
CompletableFuture<String> backup = new CompletableFuture<>();

CompletableFuture<Object> first =
        CompletableFuture.anyOf(primary, backup);

primary.completeExceptionally(
        new IllegalStateException("primary down"));

backup.complete("BACKUP_OK");

// first has failed; "BACKUP_OK" does not change it.
```

Calling `first.join()` yields an exceptional completion; `CompletionException.getCause()` gives you `IllegalStateException`. **There is no rollback or automatic switch to backup.**

This scenario is especially common with **hedged requests**: querying a primary replica and a backup replica for low latency. If the primary **errors out faster**, using raw `anyOf` fails the request early, even though the backup would have returned valid data moments later.

### 4.1. Why Trailing `exceptionally` Is Not Enough

Suppose:

```java
CompletableFuture<Object> result =
        CompletableFuture.anyOf(primary, backup)
                .exceptionally(error -> "DEFAULT");
```

When primary fails first, the `"DEFAULT"` fallback is selected immediately **without waiting for backup**. That is valid if the business policy is "use DEFAULT on any first error", but it is **not** "find the first successful source".

If the goal is **first-success**, you need a dedicated algorithm: for each failing input, record the failure; fail only when **all** inputs have failed; let the first successful input complete the output. Section 11 presents a tested Java 17+ helper.

### 4.2. Do Not Mask Error Types

An `IllegalArgumentException` from invalid input, a `TimeoutException` from a deadline, and an authentication/authorization failure **should not by default** be treated identically. A first-success strategy only fits when the business truly allows waiting on another source after an error.

For example, during login, "one endpoint returns access denied" does not necessarily justify trying another endpoint to obtain a favorable result. Security errors or operations with side effects require dedicated policies.

## 5. Cancellation Can Also Win the Race

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the cancelled future **exceptionally** with `CancellationException`. Per `CompletableFuture`'s contract, the `mayInterruptIfRunning` parameter is not used to control interruption of the underlying task.

```java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();
CompletableFuture<Object> first = CompletableFuture.anyOf(a, b);

a.cancel(true);
System.out.println(a.isCancelled());              // true
System.out.println(first.isCompletedExceptionally()); // true
System.out.println(first.isCancelled());          // false for demo's anyOf
System.out.println(b.isDone());                   // false
```

Distinguish the two states:

- **Input a** was cancelled directly, so `a.isCancelled()` is true.
- **Output anyOf** was completed **exceptionally due to the input's failure**, typically yielding `CompletionException` containing `CancellationException`. Because output itself **was not directly cancelled**, `first.isCancelled()` is not necessarily true and in this example is false.

**Do not check only `anyOfResult.isCancelled()` to detect that an input was cancelled.** Inspect the exception/`getCause()` and your workflow's cancellation conventions.

### 5.1. Cancelling the Winner or Loser Does Not Cancel Remaining Sources

`anyOf` does not own the underlying tasks. Whether output completes normally, fails, or is cancelled:

- Other sources **can keep running**.
- Cancelling output **does not propagate backward** to cancel inputs.
- If a source is shared across multiple requests, cancelling it once one request "has enough data" can break other requests.
- An HTTP/database request may continue executing even after its wrapping CompletableFuture completes or is cancelled.

To save resources, manage **ownership** and use the real client/background-task cancellation API (when available), rather than assuming `cancel(true)` immediately aborts everything.

## 6. Empty Input Arrays, Nulls, and Null Results

### 6.1. `anyOf()` With No Inputs

```java
CompletableFuture<Object> empty = CompletableFuture.anyOf();
System.out.println(empty.isDone()); // false
```

This future **never completes on its own**, because there is no input to transition its state. Do not write:

```java
// Anti-pattern: can wait forever.
Object value = CompletableFuture.anyOf().join();
```

Validate the input count upfront:

```java
if (candidates.isEmpty()) {
    throw new IllegalArgumentException("At least one source is required");
}
```

This is a method body snippet with `candidates` passed in. If an API wishes to accept an empty list, define concrete behavior such as `CompletableFuture.failedFuture(...)` or `completedFuture(defaultValue)`, never letting the workflow hang.

### 6.2. An Input Completing With `null` Is Still Success

```java
CompletableFuture<String> one =
        CompletableFuture.completedFuture(null);
CompletableFuture<String> pending = new CompletableFuture<>();

Object result = CompletableFuture.anyOf(one, pending).join();
// result == null, no exception.
```

Do not use `value == null` to infer that a future failed. In `whenComplete((value,error)->...)`, the error indicator is **`error != null`**; a `null` value can be completely valid for normal completion.

If in your domain `null` means "not found" and you want to skip it to wait for the next source, that is an **additional policy**. Use `Optional<T>` or an outcome record with a status field to distinguish "succeeded with no data" from "valid result", and write the selection logic accordingly.

### 6.3. Do Not Pass Null Future Elements

`CompletableFuture.anyOf((CompletableFuture<?>[]) null)` or an array containing `null` causes `NullPointerException`. For caller-supplied lists, validate beforehand or use `List.copyOf` to snapshot and reject null elements.

Do not confuse **a null future reference** with **a future completing with a null result**. The former is an invalid argument; the latter can be entirely valid.

## 7. `anyOf` Returns `CompletableFuture<Object>`: Understanding Type-Safety Implications

Even when both inputs are `CompletableFuture<String>`:

```java
CompletableFuture<String> a = CompletableFuture.completedFuture("A");
CompletableFuture<String> b = new CompletableFuture<>();

CompletableFuture<Object> result = CompletableFuture.anyOf(a, b);
```

The compile-time output type is still **`CompletableFuture<Object>`**, not `CompletableFuture<String>`. Reason: `anyOf` accepts **multiple futures of different types** via varargs `CompletableFuture<?>...`.

### 7.1. If All Inputs Share One Type, Convert in a Controlled Way

```java
CompletableFuture<String> typed =
        CompletableFuture.anyOf(a, b)
                .thenApply(String.class::cast);
```

This is safe **under the application contract** when you guarantee every winning input produces a non-null `String` (or `null`, which `String.class::cast` also accepts), whereas if a differently typed input exists in the list, `ClassCastException` can arise in the dependent stage.

Do not do this:

```java
// Anti-pattern: cast unchecked by the compiler.
CompletableFuture<String> bad =
        (CompletableFuture<String>) (Object)
                CompletableFuture.anyOf(a, b);
```

This is a bad example of an unchecked generic cast; raw casting can hide runtime errors. For widely used APIs, consider a generic wrapper/helper with a uniform input contract.

### 7.2. With Multiple Sources/Types, Return a Result with a Discriminator

Suppose a **cache** vs. **remote** race. Include source metadata in the result:

```java
record Reply(String source, String body) {}

CompletableFuture<Reply> fromCache = new CompletableFuture<>();
CompletableFuture<Reply> fromRemote = new CompletableFuture<>();

CompletableFuture<Reply> first =
        CompletableFuture.anyOf(fromCache, fromRemote)
                .thenApply(Reply.class::cast);

fromCache.complete(new Reply("cache", "CACHED"));
fromRemote.complete(new Reply("remote", "FRESH"));

// first.join().source() == "cache".
```

`record` requires Java 16+, so the lesson's examples target Java 17+. The winning result identifies **which source** answered, which can be fed into metrics and logs. Carrying `source` in the output does not change `anyOf`'s error behavior: if one source **fails** first, the output still fails unless you converted errors into data beforehand.

### 7.3. When Using CompletionStage Instead of CompletableFuture

`anyOf` accepts `CompletableFuture<?>` directly. One of your APIs might return `CompletionStage<T>`:

```java
CompletionStage<String> serviceA = requestA();
CompletionStage<String> serviceB = requestB();

CompletableFuture<Object> first = CompletableFuture.anyOf(
        serviceA.toCompletableFuture(),
        serviceB.toCompletableFuture());
```

This is an illustrative snippet with existing `requestA/requestB`. `toCompletableFuture()` converts per the `CompletionStage` contract; an external implementation may return a future reflecting the same completion properties, **not necessarily the upstream object itself** that you are allowed to complete/cancel arbitrarily.

**Avoid relying on guarantees not promised by the API** such as "definitely returns the same instance", "cancelling the output cancels the network call", or "every CompletionStage is backed by a CompletableFuture you own".

## 8. Comparison with `allOf` and `applyToEither`

| API | Primary completion condition | Result type | Auto-cancels other branch? | Meaning |
| --- | --- | --- | --- | --- |
| `CompletableFuture.anyOf(a,b,...)` | Any single input completes, **including errors** | `CompletableFuture<Object>` | No | **First completion** |
| `CompletableFuture.allOf(a,b,...)` | **All** inputs complete; if any fails, output fails | `CompletableFuture<Void>` | No | **Barrier** |
| `stageA.applyToEither(stageB,fn)` | One stage completes **normally** to run fn, with CompletionStage error rules | `CompletionStage<U>` | No | Two branches, transform one normal value |
| `stageA.acceptEither(stageB,action)` | One normal completion to execute action | `CompletionStage<Void>` | No | Observe/consume one value |
| `stageA.runAfterEither(stageB,action)` | One normal completion, no result needed | `CompletionStage<Void>` | No | Run next step |
| Custom `firstSuccess` helper | One input **succeeds**, or **all inputs fail** | `CompletableFuture<T>` | Not automatically | **First successful result** |

### 8.1. `allOf` Differs Even with Only Two Inputs

```java
CompletableFuture<Integer> a = new CompletableFuture<>();
CompletableFuture<Integer> b = new CompletableFuture<>();
CompletableFuture<Void> all = CompletableFuture.allOf(a, b);

a.complete(2);
System.out.println(all.isDone()); // false, still waiting for b.

b.complete(3);
System.out.println(all.isDone()); // true.
int sum = all.thenApply(ignored -> a.join() + b.join()).join();
// sum == 5.
```

`allOf` waits for both, whereas `anyOf` can complete as soon as a=2. `allOf` **does not return a list of results**; keep the component futures to read after the barrier. On failure, `allOf` completes exceptionally rather than "waiting for all and returning a structured list of errors".

### 8.2. `applyToEither` Does Not Replace Every First-Success Policy

By API description, `applyToEither` uses a **normal completion result** from one of two stages of type T to invoke the function. However, when one stage fails, exceptional completion combination is governed by `CompletionStage` rules; **do not rely on it as a guaranteed algorithm that ignores all errors and fails only when both fail**.

If the requirement clearly states **"if any source fails, keep waiting for the remaining sources, and fail only when all fail"**, use an explicit first-success mechanism like section 11.

### 8.3. `anyOf` Does Not Create an Executor

`CompletableFuture.anyOf` is a completion combinator. It **does not create threads to run sources**, does not turn `CompletableFuture.completedFuture(...)` into parallel I/O, and does not choose an executor for sources. Source tasks must be launched with their own APIs: `supplyAsync`, async HTTP clients, callbacks, schedulers, etc.

## 9. Distinguishing "First Completion" from "First Successful Response"

Two business requirements sound similar yet differ completely:

**Requirement A: "Whichever source reports status first, respond immediately, even if it's an error."**

- `anyOf` fits.
- A fast failure can end the entire request quickly.
- Useful for handling the earliest event or racing against a deadline.

**Requirement B: "Prefer the fastest valid data; if one source fails, keep waiting for the others. Fail only when all sources fail."**

- Raw `anyOf` **does not satisfy this**.
- Needs a **first-success** helper tracking each source's completion.
- If a source succeeds with `null` when null is unacceptable, treat it as **"no valid result"** under a separate policy.

Diagram:

```text
Source A: ---- fail -------------------------
Source B: ---------- success("DATA") --------

anyOf(A, B): -------- X (fails from A), no auto-recovery

firstSuccess(A, B): -------- waits --------> "DATA"
```

When both fail:

```text
Source A: ---- fail ----------
Source B: -------- fail ------

firstSuccess(A, B): ---------- FAIL (no successful source left)
```

If the overall request deadline expires before any source responds, you also need a separate **deadline**. The first-success helper only solves the completion condition, not timeouts.

## 10. Modeling Outcomes When Both Success and Failure Need Observation

Another strategy is **turning each source's error into data** before running `anyOf`, so the output does not complete exceptionally when one raw source fails. Example:

```java
record Outcome<T>(String source, T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<String> raw = someAsyncCall();

CompletableFuture<Outcome<String>> observed =
        raw.handle((value, error) ->
                new Outcome<>("primary", value, error));
```

This is an **illustrative snippet**; `someAsyncCall` must be defined by the service. Because `handle` receives both normal and exceptional completions, `observed` completes normally with an `Outcome` (unless the `handle` callback itself throws).

When passing multiple `observed` futures into `anyOf`:

- Output contains **information about the first completion**.
- It may be a **failed** `Outcome`, without making `anyOf` complete exceptionally since `handle` converted the error into data.
- Callers can decide to wait further, log, or return an error based on `Outcome.succeeded()`.

**Do not infer** that merely wrapping with `handle` gives you a first-success algorithm. `anyOf` over `Outcome`s still picks the **first Outcome to arrive**, even if `error != null`. Continuing to wait after an error requires an **orchestration algorithm** like `firstSuccess`.

### 10.1. Distinguishing Errors Per Source

If you need to audit all failures, collect an `Outcome<T>` per source, combine via `allOf`, and return a collection containing every source's status. If you only need the first result yet want to log remaining sources, attach `whenComplete` to each source under a thread-safe logging mechanism.

Do not log the same Throwable indiscriminately at every stage; that can emit duplicate logs for one upstream failure.

## 11. Building a Simple, Correct `firstSuccess` Helper for Multiple Same-Type Sources

When the requirement is **waiting for the first successful source**, create a returned `CompletableFuture<T>` and register a callback on each input:

- When a source **succeeds**, attempt `winner.complete(value)`.
- When a source **fails**, increment the failure count.
- Only when **failure count equals total sources**, complete the output exceptionally.
- Once output has succeeded, later error callbacks do not alter it.
- Do not automatically cancel remaining sources.

Java 17+ code:

```java
static <T> CompletableFuture<T> firstSuccess(
        List<? extends CompletableFuture<? extends T>> candidates) {
    Objects.requireNonNull(candidates);

    // Snapshot the list while rejecting null future elements.
    List<? extends CompletableFuture<? extends T>> snapshot =
            List.copyOf(candidates);

    if (snapshot.isEmpty()) {
        throw new IllegalArgumentException(
                "At least one source required");
    }

    CompletableFuture<T> winner = new CompletableFuture<>();
    AtomicInteger failures = new AtomicInteger();

    for (CompletableFuture<? extends T> source : snapshot) {
        source.whenComplete((value, error) -> {
            if (error == null) {
                winner.complete(value);
            } else if (failures.incrementAndGet() == snapshot.size()) {
                winner.completeExceptionally(
                        new IllegalStateException(
                                "All sources failed", error));
            }
        });
    }
    return winner;
}
```

This is a **method** requiring `import java.util.*;`, `import java.util.concurrent.*;`, and `import java.util.concurrent.atomic.*;`. It appears in the complete program in section 17.

### 11.1. Why Use `AtomicInteger`?

Callbacks of the futures can run on different threads. `AtomicInteger.incrementAndGet()` counts failed sources without lost updates. `CompletableFuture.complete` also handles completion races: only the first completion takes effect, and subsequent calls return false.

The code uses `List.copyOf` (Java 10+) to prevent the caller from mutating the list length while callbacks run. It **only snapshots the list**; it does not clone or cancel the futures.

### 11.2. Null Policy in the Helper

This version treats `error == null` as **success**, even if `value == null`. That is valid CompletableFuture semantics. If the application wants "accept only non-null", define `value == null` as an unsatisfactory outcome and handle it separately—while clearly distinguishing domain policy from API contract.

### 11.3. When All Fail, Which Cause Is Selected?

To keep the demo straightforward, the helper throws an `IllegalStateException("All sources failed", error)` keeping the **last callback's error** as cause. It **does not automatically collect every cause**. In production, you can record each source's failure and aggregate them in a custom exception, `getSuppressed()`, or a `Result` object holding a failure list, depending on audit/observability needs.

Do not assume error order is fixed when sources are genuinely concurrent.

### 11.4. Limitations of This Helper

The helper is intentionally **an illustration of an orchestration pattern**, not a full framework:

- Does not issue requests or bound the number of sources; the caller owns launching work.
- No automatic retries, backoff, or circuit breaking.
- Does not auto-cancel losing sources; if needed, do so after checking ownership.
- Applies no deadline; if all inputs remain pending forever, output remains pending.
- Does not guarantee picking the "physically earliest timestamp" under concurrent callbacks; the winner is whichever success callback completes the output first.
- Does not deduplicate the same future appearing twice in the list; validate uniqueness upfront if double-counting must be prevented.
- Does not solve non-idempotent side-effect systems such as duplicate payments.

For applications requiring weighted source priority, quorums, merging multiple results, or preferring the freshest version, use a dedicated model—"first-success" is no longer the entire requirement.

## 12. Handling Deadlines and Timeouts When Racing Multiple Sources

A request often needs a **maximum time limit**: "wait up to 500 ms for the first result". This is a related problem, distinct from `anyOf` itself.

### 12.1. `orTimeout` Completes the CompletableFuture Itself

Starting in Java 9:

```java
CompletableFuture<String> request = startRequest();

CompletableFuture<String> bounded =
        request.orTimeout(500, TimeUnit.MILLISECONDS);
```

This is an **illustrative snippet**, with `startRequest` supplied by the application. `orTimeout` returns the **same request future** and arranges to complete it exceptionally with `TimeoutException` if it is still incomplete when the timeout expires.

**Crucial point:** if `request` is shared across multiple branches, `orTimeout` **does not create an independent timeout wrapper**. It mutates completion of the input itself. Other branches waiting on that request can be affected as well.

Similarly, `completeOnTimeout(value, timeout,unit)` (Java 9+) completes **that future itself** with a fallback value on expiration, rather than aborting the background task.

### 12.2. Using a Deadline Future to Race Against the Result

If you want to leave the source's completion untouched and only let **the workflow finish when the deadline hits**, create a separate deadline signal:

```java
CompletableFuture<String> deadline = new CompletableFuture<>();

CompletableFuture.delayedExecutor(
        500, TimeUnit.MILLISECONDS)
        .execute(() -> deadline.completeExceptionally(
                new TimeoutException("Deadline exceeded")));

CompletableFuture<Object> winner =
        CompletableFuture.anyOf(actualRequest, deadline);
```

This is an **illustrative snippet** where `actualRequest` is an already-started `CompletableFuture<String>`, and `TimeoutException`/`TimeUnit` must be imported. `delayedExecutor` exists since Java 9.

Here:

- `actualRequest` finishes first → winner receives its result or error.
- `deadline` finishes first → winner fails due to the deadline.
- `actualRequest` is **not automatically cancelled** just because the deadline won.
- The scheduled task may still run its callback after the request has already finished; code can check `winner.isDone()` to skip unnecessary side effects.
- Use an application-appropriate scheduling/cleanup mechanism rather than spawning unbounded deadline callbacks.

If you want **first-success with a deadline**, attach the deadline to the output of the first-success helper (or a separate wrapper) per policy, instead of calling `anyOf` directly on raw sources and hoping fast failures are ignored.

### 12.3. `get(timeout,unit)` Only Bounds Caller Wait Time

`future.get(500, TimeUnit.MILLISECONDS)` throws `TimeoutException` to the caller if waiting expires, without **automatically completing the future exceptionally**. Unlike `orTimeout`.

In servers, avoid blocking request threads unnecessarily; use composition and deadlines at appropriate boundaries. In command-line tools or genuinely blocking APIs, a single `get(timeout)` at the exit boundary can make sense.

## 13. Hedged Requests: A Latency-Reduction Technique That Isn't Free

**Hedging** sends the same read operation to multiple replicas/endpoints to reduce the risk of a single replica suffering high tail latency.

Example:

```text
Request user/42
   |
   +---- Replica A ------------- result?
   |
   +---- Replica B ----- result?   <-- completes first
   |
   +---- Selector (anyOf / firstSuccess per policy)
```

If the policy is **first response regardless of error**, `anyOf` fits. If you want **first successful data**, use a first-success helper or a specialized library with that contract. Even then, risks remain:

1. **Doubled cost:** Two requests consume connections, bandwidth, CPU, and backend capacity.
2. **Not all operations are idempotent:** Sending two payment or write commands can execute two side effects, even if the caller only reads one response.
3. **Stale data:** A faster replica might not be the most up to date; "faster" does not mean "more accurate".
4. **Rate-limit pressure:** Aggressive hedging amplifies load precisely when the backend is already slow.
5. **Losers keep running:** `anyOf` does not cancel network calls or roll back; cancellation requires ownership and underlying API support.
6. **Winner may not reflect physical completion time:** callback scheduling can influence the winner when completions are very close.

A practical strategy may **send the backup request only after the primary exceeds a latency threshold**, rather than always sending both immediately. Thresholds, concurrency caps, staleness trade-offs, and metrics are application policies, not built into `anyOf`.

### 13.1. When You Need to Know Which Source Won

Do not return only the body; return a value with metadata:

```java
record Reply(String source, String body) {}
```

Logs can record `source`, latency, timeouts, and error codes. When multiple branches share a mutable object for counters, use thread-safe collectors/metrics and do not rely on callback log order.

## 14. Executors, Threads, and When Callbacks Can Run

`anyOf` does not execute Suppliers, so you must understand the lifecycle of its inputs:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

CompletableFuture<String> a =
        CompletableFuture.supplyAsync(() -> fetchA(), executor);
CompletableFuture<String> b =
        CompletableFuture.supplyAsync(() -> fetchB(), executor);

CompletableFuture<Object> first = CompletableFuture.anyOf(a, b);
```

This is an illustrative snippet with external `fetchA/fetchB`. In real applications, the executor's lifecycle must be managed; once results are used, ensure tasks terminate or follow a completion policy, and shut down the pool via its proper owner.

### 14.1. Non-Async Callbacks Can Run on Upstream Completion Threads

`first.thenApply(v -> ...)` may run immediately if `first` is already done, or execute on the thread that triggered completion. **Do not assume** callbacks always run on a fixed named thread.

If processing the winner is CPU-heavy or blocking, you can use:

```java
CompletionStage<String> rendered =
        first.thenApplyAsync(value -> render(value), executor);
```

Illustrative snippet where `render` returns `String`. `thenApplyAsync(..., executor)` requests scheduling on the chosen executor, but **does not make `render` non-blocking**. A blocking task still occupies that thread.

### 14.2. Avoid Deadlock on a Tight Shared Pool

Do not call `join()` on an incomplete child future inside a callback holding the last thread of the very executor that child needs. Use `thenCompose` to chain async work without blocking:

```java
CompletableFuture<String> first = callFirstAsync();

CompletionStage<Result> result =
        first.thenCompose(value -> callNextAsync(value));
```

This is an illustrative example with `Result` and service-defined methods. Writing `thenApply(value -> callNextAsync(value).join())` can block the callback, reduce concurrency, and risk deadlock.

### 14.3. Receiving a Result Does Not Stop Source Tasks

A `whenComplete` callback on the loser can still run after the caller has already returned an HTTP response for the winner. If it updates shared state or emits notifications, those side effects **still happen**. Even when you ignore the loser's result, manage lifecycle and logging appropriately.

## 15. Exceptions, join, get, and Cause Wrapping

An exceptionally completed `CompletableFuture` can be observed via:

- `join()`: throws unchecked `CompletionException`, or `CancellationException` if **that future itself** was cancelled directly.
- `get()`: per `Future`, can throw checked `ExecutionException` / `InterruptedException`; if cancelled directly, can throw `CancellationException`.
- `whenComplete((value,error)->...)`: observer receiving the error on exceptional completion; does not recover on its own.
- `handle((value,error)->...)`: creates a dependent that can convert completion into a structured result.
- `exceptionally(error -> fallback)`: recovers an error with a fallback value.
- `exceptionallyCompose(error -> asyncFallback())`: from Java 12+, recovers using another async stage.

Specifically with `anyOf`, if an input is cancelled or fails, the output typically carries `CompletionException` related to the input's cause. Inspect `getCause()` when handling errors, rather than building business logic on the exception's **message string**.

### 15.1. `whenComplete` Is Not `catch`

```java
CompletableFuture<Object> observed =
        CompletableFuture.anyOf(primary, backup)
                .whenComplete((value, error) -> {
                    if (error != null) {
                        System.err.println("first completion failed");
                    }
                });
```

This is an illustrative snippet with `primary/backup` declared. `whenComplete` only observes; if upstream fails, the dependent still fails (aside from cases where the callback itself introduces another exception per contract). To recover, use `exceptionally`/`handle` or first-success coordination matching your policy.

### 15.2. Recovering Too Early Changes Race Semantics

If you write:

```java
CompletableFuture<String> normalizedA =
        primary.exceptionally(error -> "DEFAULT_A");
CompletableFuture<String> normalizedB =
        backup.exceptionally(error -> "DEFAULT_B");

CompletableFuture<Object> first =
        CompletableFuture.anyOf(normalizedA, normalizedB);
```

then an error from one input turns into `DEFAULT_*`, and `anyOf` can pick that fallback before the other input's real result arrives. That is an intentional **policy** ("A failing counts as A's default result"), not first-success in the sense of selecting only a genuine success.

Clearly distinguish **business success**, **technical success**, **fallback value**, and **failure**.

## 16. Deterministic Testing Without Thread.sleep

Concurrency tests that assume one request takes 20 ms and another takes 50 ms tend to become **flaky** when CPU load shifts or the scheduler reorders threads. Instead:

### 16.1. Control Completion Timing

```java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();
CompletableFuture<Object> race = CompletableFuture.anyOf(a, b);

b.complete("B");
assert "B".equals(race.join());
a.complete("A");
assert "B".equals(race.join());
```

This is an illustrative snippet inside a method; Java's `assert` can be **disabled unless run with `-ea`**, so production tests should use JUnit assertions or a helper throwing `AssertionError` as in the program below. Results are deterministic because we control completion.

### 16.2. Control Truly Asynchronous Tasks with CountDownLatch

`CountDownLatch` allows two tasks to run on an executor while waiting on signals. The test releases B's latch first, waits for `anyOf` to return B, and only then releases A. It simulates a race while **completion order is deterministic** instead of relying on sleep.

Be sure to release **all latches in `finally`**, otherwise a failed assertion could leave the pool hanging forever. The full program below follows this rule.

### 16.3. Check Errors and Cancellation by Type

Tests should verify:

- `join` of a failed `anyOf` has an appropriate cause.
- An early-failing input makes the output exceptional, even if another input succeeds later.
- An early-cancelled input makes the output exceptional, while other sources remain uncancelled.
- A null-succeeding input makes the output complete normally with null.
- An empty input set must not be `join`ed without completion.
- first-success does not fail just because one source fails, yet fails when **all sources fail**.
- Do not assert callback/log ordering for sources not coordinated by signals.

## 17. Complete Java 17+ Program: anyOf, First-Success, Errors, and Real Concurrency

Create **`AnyOfFirstCompletionDemo.java`** below. The program uses `CompletableFuture.complete` to establish deterministic ordering for logic tests, then uses `ExecutorService` + `CountDownLatch` for a real two-task race. No external libraries are needed, and it does not depend on CPU speed.

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class AnyOfFirstCompletionDemo {
    record Reply(String source, String body) {}

    static void check(boolean good, String label) {
        if (!good) {
            throw new AssertionError(label);
        }
    }

    static <T> CompletableFuture<T> firstSuccess(
            List<? extends CompletableFuture<? extends T>> candidates) {
        Objects.requireNonNull(candidates);

        List<? extends CompletableFuture<? extends T>> snapshot =
                List.copyOf(candidates);
        if (snapshot.isEmpty()) {
            throw new IllegalArgumentException(
                    "At least one source required");
        }

        CompletableFuture<T> winner = new CompletableFuture<>();
        AtomicInteger failures = new AtomicInteger();
        for (CompletableFuture<? extends T> source : snapshot) {
            source.whenComplete((value, error) -> {
                if (error == null) {
                    winner.complete(value);
                } else if (failures.incrementAndGet()
                        == snapshot.size()) {
                    winner.completeExceptionally(
                            new IllegalStateException(
                                    "All sources failed", error));
                }
            });
        }
        return winner;
    }

    static String awaitGate(CountDownLatch latch, String result) {
        try {
            latch.await();
            return result;
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new CompletionException(error);
        }
    }

    public static void main(String[] ignored) throws Exception {
        // 1. Fastest result wins and is locked in.
        CompletableFuture<String> slow = new CompletableFuture<>();
        CompletableFuture<String> fast = new CompletableFuture<>();
        CompletableFuture<Object> first =
                CompletableFuture.anyOf(slow, fast);

        fast.complete("FAST");
        check(first.join().equals("FAST"), "fast wins");
        System.out.println("firstCompleted=" + first.join());
        System.out.println("loserStillPending=" + !slow.isDone());

        slow.complete("SLOW");
        System.out.println("winnerUnchanged=" + first.join());

        // 2. Source fails first, later source succeeds: anyOf still fails.
        CompletableFuture<String> failing = new CompletableFuture<>();
        CompletableFuture<String> eventual = new CompletableFuture<>();
        CompletableFuture<Object> failedRace =
                CompletableFuture.anyOf(failing, eventual);

        failing.completeExceptionally(
                new IllegalStateException("endpoint down"));
        eventual.complete("LATE_SUCCESS");

        boolean causeConfirmed = false;
        try {
            failedRace.join();
        } catch (CompletionException error) {
            causeConfirmed =
                    error.getCause() instanceof IllegalStateException;
        }
        check(causeConfirmed, "exception first");
        System.out.println("firstExceptionIsIllegalState=" +
                causeConfirmed);
        System.out.println("lateSuccessDoesNotRepair=" +
                failedRace.isCompletedExceptionally());

        // 3. Cancelling one input: anyOf completes exceptionally.
        CompletableFuture<String> toCancel = new CompletableFuture<>();
        CompletableFuture<String> second = new CompletableFuture<>();
        CompletableFuture<Object> cancelRace =
                CompletableFuture.anyOf(toCancel, second);

        toCancel.cancel(true);
        boolean cancelWin = false;
        try {
            cancelRace.join();
        } catch (CompletionException error) {
            cancelWin = error.getCause()
                    instanceof CancellationException;
        } catch (CancellationException error) {
            cancelWin = true;
        }
        check(cancelWin, "cancellation first");
        System.out.println("cancellationWins=" + cancelWin);
        System.out.println("otherStillPendingAfterCancel=" +
                !second.isDone());
        System.out.println("anyOfIsCancelled=" +
                cancelRace.isCancelled());
        second.complete("too late");

        // 4. Empty input has no completions.
        CompletableFuture<Object> noCandidates =
                CompletableFuture.anyOf();
        System.out.println("emptyAnyOfDone=" + noCandidates.isDone());

        // 5. Null can be a successful result.
        CompletableFuture<String> presentNull =
                CompletableFuture.completedFuture(null);
        CompletableFuture<String> never = new CompletableFuture<>();
        System.out.println("nullCanWin=" +
                (CompletableFuture.anyOf(
                        presentNull, never).join() == null));

        // 6. Result with source metadata and Reply type.
        CompletableFuture<Reply> remote = new CompletableFuture<>();
        CompletableFuture<Reply> cache = new CompletableFuture<>();
        CompletableFuture<Reply> taggedWinner =
                CompletableFuture.anyOf(remote, cache)
                        .thenApply(Reply.class::cast);

        cache.complete(new Reply("cache", "CACHED"));
        remote.complete(new Reply("remote", "FRESH"));
        Reply tag = taggedWinner.join();
        System.out.println("taggedWinner=" +
                tag.source() + ":" + tag.body());

        // 7. first-success helper ignores single-source failure.
        CompletableFuture<String> primary = new CompletableFuture<>();
        CompletableFuture<String> backup = new CompletableFuture<>();
        CompletableFuture<String> success =
                firstSuccess(List.of(primary, backup));

        primary.completeExceptionally(
                new IllegalArgumentException("failed"));
        System.out.println("firstSuccessPendingAfterFailure=" +
                !success.isDone());
        backup.complete("BACKUP");
        System.out.println("firstSuccessValue=" + success.join());

        // 8. Helper fails when ALL sources fail.
        CompletableFuture<String> e1 = new CompletableFuture<>();
        CompletableFuture<String> e2 = new CompletableFuture<>();
        CompletableFuture<String> allFailed =
                firstSuccess(List.of(e1, e2));

        e1.completeExceptionally(new IllegalArgumentException("a"));
        e2.completeExceptionally(new IllegalArgumentException("b"));
        boolean allFailedRejected = false;
        try {
            allFailed.join();
        } catch (CompletionException error) {
            allFailedRejected = error.getCause()
                    instanceof IllegalStateException;
        }
        check(allFailedRejected, "all failures propagate");
        System.out.println("allFailuresRejected=" +
                allFailedRejected);

        // 9. allOf is a barrier, not a race.
        CompletableFuture<Integer> a = new CompletableFuture<>();
        CompletableFuture<Integer> b = new CompletableFuture<>();
        CompletableFuture<Void> barrier =
                CompletableFuture.allOf(a, b);

        a.complete(2);
        System.out.println("allOfWaitsForB=" + !barrier.isDone());
        b.complete(3);
        System.out.println("allOfSum=" +
                barrier.thenApply(v -> a.join() + b.join()).join());

        // 10. Either on two stages of the same type.
        CompletableFuture<String> good =
                CompletableFuture.completedFuture("OK");
        CompletableFuture<String> pending = new CompletableFuture<>();
        System.out.println("eitherNormal=" +
                good.applyToEither(
                        pending, String::toLowerCase).join());

        // 11. Two real tasks running on an executor.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch releaseA = new CountDownLatch(1);
        CountDownLatch releaseB = new CountDownLatch(1);
        try {
            CompletableFuture<String> workA =
                    CompletableFuture.supplyAsync(
                            () -> awaitGate(releaseA, "A"), pool);
            CompletableFuture<String> workB =
                    CompletableFuture.supplyAsync(
                            () -> awaitGate(releaseB, "B"), pool);
            CompletableFuture<Object> live =
                    CompletableFuture.anyOf(workA, workB);

            releaseB.countDown();
            check(live.join().equals("B"), "real async race");
            System.out.println("controlledAsyncWinner=" + live.join());
        } finally {
            releaseA.countDown();
            releaseB.countDown();
            pool.shutdown();
            check(pool.awaitTermination(
                    5, TimeUnit.SECONDS), "pool terminates");
        }

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Compile and run:

```bash
javac AnyOfFirstCompletionDemo.java
java AnyOfFirstCompletionDemo
```

**Exact expected stdout:**

```text
firstCompleted=FAST
loserStillPending=true
winnerUnchanged=FAST
firstExceptionIsIllegalState=true
lateSuccessDoesNotRepair=true
cancellationWins=true
otherStillPendingAfterCancel=true
anyOfIsCancelled=false
emptyAnyOfDone=false
nullCanWin=true
taggedWinner=cache:CACHED
firstSuccessPendingAfterFailure=true
firstSuccessValue=BACKUP
allFailuresRejected=true
allOfWaitsForB=true
allOfSum=5
eitherNormal=ok
controlledAsyncWinner=B
ALL CHECKS PASSED
```

### 17.1. "First Completion" Result Group

- `firstCompleted=FAST`: we explicitly completed fast first so the winner is deterministic.
- `loserStillPending=true`: output completing **does not cancel** slow.
- `winnerUnchanged=FAST`: when slow completes later, the output is already locked in.
- `firstExceptionIsIllegalState=true`: the first failing input fails `anyOf`; `join()` lets us inspect the cause.
- `lateSuccessDoesNotRepair=true`: an eventually succeeding source later cannot turn an already-failed output into success.

### 17.2. Cancellation and Null Group

- `cancellationWins=true`: `cancel(true)` on an input gives the output an exceptional completion.
- `otherStillPendingAfterCancel=true`: the other future is not automatically cancelled.
- `anyOfIsCancelled=false`: output was not cancelled directly; it **reports exceptional completion** from the input's cancellation cause.
- `emptyAnyOfDone=false`: no source completes, so the output future stays pending.
- `nullCanWin=true`: a future succeeding with null is a normal completion, not an error.

### 17.3. Type and First-Success Group

- `taggedWinner=cache:CACHED`: source-tagged data reveals which source answered.
- `firstSuccessPendingAfterFailure=true`: the helper intentionally **keeps waiting** after primary fails.
- `firstSuccessValue=BACKUP`: the succeeding backup is used, matching the first-success policy.
- `allFailuresRejected=true`: if both fail, the helper reports failure instead of waiting forever.

### 17.4. Coordination and Executor Group

- `allOfWaitsForB=true`: after only a completes, `allOf` remains pending.
- `allOfSum=5`: barrier completes once both a and b are ready, allowing 2+3.
- `eitherNormal=ok`: `applyToEither` handles normal completion with String data from an already-completed stage.
- `controlledAsyncWinner=B`: two real tasks run on a dedicated pool; B's latch is released first while A waits until `finally`, making result B deterministic.
- `ALL CHECKS PASSED`: all assertions and pool shutdown succeeded.

## 18. Test Matrix When Designing a Race

| Test | Setup | Must assert |
| --- | --- | --- |
| Source B succeeds first | A=pending, B.complete("B") | anyOf returns B |
| Source A completes later | B already won | anyOf remains B |
| Source A fails first | A.completeExceptionally; B will succeed | anyOf remains failed |
| Source A cancelled | A.cancel | anyOf exceptional, B not auto-cancelled |
| Future returns null result | completedFuture(null) | anyOf normal with null |
| Empty input set | anyOf() | output pending, do not call indefinite join |
| Input contains null future | anyOf(a,null) | NullPointerException |
| Multiple same-type futures | CompletableFuture<String> | Output still CompletableFuture<Object> |
| Sources with metadata | CompletableFuture<Reply> | Read Reply.source() and body() |
| allOf after one success | A done, B pending | Barrier not done |
| allOf after two successes | A done, B done | Barrier completes |
| applyToEither with one normal | A completedFuture, B pending | Callback handles A |
| firstSuccess after one failure | A failed, B pending | Output pending |
| firstSuccess after one success | A failed, B success | Output has B's value |
| firstSuccess all fail | A failed, B failed | Output exceptional |
| Two tasks running in parallel | CountDownLatch controls completion | Deterministic winner, no sleep |
| Deadline earlier than response | Deadline future fails first | Race reports TimeoutException cause |
| Cancelling output does not cancel input | output.cancel | Input not auto-cancelled backward |
| Non-idempotent workload | Two requests write same transaction | Must have idempotency/ownership, no blind hedging |

### 18.1. Beware of `join()` When Inputs Have No Completion Signal

A broken unit test like this can hang:

```java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();

// Anti-pattern: no thread/source completes a or b.
// Object result = CompletableFuture.anyOf(a, b).join();
```

To test properly, create futures and **complete them intentionally**, or run tasks on an executor with proper timeouts. Do not use indefinite join in tests unless you have proven a source definitely emits a signal.

### 18.2. Beware of `orTimeout` on Shared Futures

Tests should verify whether an output timeout **affects the source itself** or only a wrapper. When calling `orTimeout` on a shared input, the same future object's completion is mutated. With a separate deadline future, the input can still complete after the deadline wins. The two designs have different consequences for other consumers.

## 19. Common Mistakes and Fixes

### Mistake 1: Thinking `anyOf` means "first successful result"

**Wrong:** a fast-failing endpoint is ignored automatically. **Right:** any first completion, including errors. To wait for success, use a dedicated first-success policy.

### Mistake 2: Thinking `anyOf` auto-cancels the remaining tasks

**Wrong:** the winner finishing stops the losers. **Fix:** manage ownership/cancellation at the real task/client level, avoiding cancelling shared sources.

### Mistake 3: Calling `anyOf()` on an empty list and then `join()`

**Wrong:** output remains pending. **Fix:** validate inputs or define a fallback/`failedFuture` for empty sets.

### Mistake 4: Ignoring the `Object` return type

**Wrong:** raw-casting to `CompletableFuture<String>` expecting compiler protection. **Fix:** type-uniform wrappers, checked casts, or a common `Reply`/`Outcome` design.

### Mistake 5: Confusing a null result with failure

**Wrong:** `value == null` means error. **Fix:** use `error != null` to detect exceptional completion; define a separate domain policy for missing data.

### Mistake 6: Not knowing which input won

**Wrong:** storing only the value leaves you unable to explain latency or stale data sources. **Fix:** tag the source before racing and log structured metadata.

### Mistake 7: Treating varargs order as priority order

**Wrong:** `anyOf(a,b,c)` always picks a if a already has a result. **Fix:** do not assume ordering among already-completed/concurrent completions; if priority is needed, write a policy-based selector.

### Mistake 8: Using `anyOf` when all results are required

**Wrong:** taking only one result when two are needed. **Fix:** `thenCombine` or `allOf` to wait for all.

### Mistake 9: Treating `applyToEither` as general first-success

**Wrong:** hoping all error scenarios are skipped until a good result arrives. **Fix:** read the exceptional completion contract and use a tested first-success helper.

### Mistake 10: Placing `exceptionally` right after anyOf and assuming backup was tried

**Wrong:** the fallback can be chosen before backup finishes. **Fix:** decide whether you want an immediate fallback or first-success and implement accordingly.

### Mistake 11: Cancelling a future with `cancel(true)` and assuming the network was aborted

**Wrong:** CompletableFuture does not guarantee interrupting background work. **Fix:** HTTP/database client cancellation APIs and explicit, measured cleanup.

### Mistake 12: Attaching `orTimeout` to a shared future without realizing mutation

**Wrong:** assuming a new independent timeout stage was created. **Fix:** consider a deadline wrapper when mutating upstream is disallowed.

### Mistake 13: Hedging non-idempotent writes

**Wrong:** sending two order-creation commands and taking the "fastest response" thinking only one executed. **Fix:** limit hedging to read-only/idempotent operations, or enforce strict idempotency keys/transaction policies.

### Mistake 14: Unbounded concurrency

**Wrong:** firing thousands of hedged requests simultaneously. **Fix:** rate limits, semaphores, bounded executors/queues, and tail-latency monitoring.

### Mistake 15: Using `Thread.sleep` to test which source wins

**Wrong:** races vary with CPU/scheduler/CI load. **Fix:** use incomplete futures and `CountDownLatch` to control completion.

### Mistake 16: Blocking a pool thread with `join()` mid-graph

**Wrong:** creating a child on the same pool and waiting on it inside a callback; risks starvation/deadlock. **Fix:** chain with `thenCompose` and wait only at boundaries that genuinely need synchronous results.

### Mistake 17: Forgetting about loser errors

**Wrong:** logging only the winner while losers fail silently; loses operational visibility. **Fix:** attach appropriate `whenComplete`/metrics per source while avoiding double logging.

### Mistake 18: Counting failures with an unsynchronized shared int

**Wrong:** callbacks from multiple sources increment the same variable across threads. **Fix:** `AtomicInteger` or appropriate synchronization.

### Mistake 19: Not handling the case where all sources fail

**Wrong:** a first-success helper only handles success, leaving the output pending forever when all fail. **Fix:** count exceptional completions and fail once no viable sources remain, or apply a deadline.

### Mistake 20: Not managing side effects after the winner returns

**Wrong:** a loser updates shared state later, leaving users seeing inconsistent state. **Fix:** clear ownership, idempotency, cancellation, and business transaction boundaries.

## 20. Practice Exercises and Answers

**Exercise 1.** A fails at 10 ms, B succeeds at 20 ms. What does `anyOf(A,B)` return?

**Answer:** Exceptional completion with A's error; B's later result does not change the output.

**Exercise 2.** A completes normally with `null` at 10 ms, B succeeds with `"OK"` at 20 ms. What does `anyOf` return?

**Answer:** Normal completion with `null`. To skip nulls, a dedicated policy and algorithm are required.

**Exercise 3.** Given an empty `List<CompletableFuture<String>> futures`. Is calling `CompletableFuture.anyOf()` followed by `join` safe?

**Answer:** No. With no sources, the output stays incomplete and `join` can wait forever.

**Exercise 4.** Does `CompletableFuture.anyOf(a,b)` return `CompletableFuture<String>` when both a and b are String futures?

**Answer:** No. Its signature returns `CompletableFuture<Object>`; you can apply `thenApply(String.class::cast)` when all inputs are guaranteed to share that type.

**Exercise 5.** Does `anyOf` automatically cancel the connection to the losing replica?

**Answer:** No. You must use the client's request/cancellation management with proper ownership.

**Exercise 6.** An input is cancelled via `cancel(true)` first. Does the `anyOf` output future necessarily have `isCancelled()==true`?

**Answer:** No. The output can complete exceptionally with `CompletionException` wrapping `CancellationException`; distinguish a cancelled source from an output completed due to source cancellation.

**Exercise 7.** Does `allOf` with a done and b pending complete?

**Answer:** Not yet. It is a barrier waiting for all sources to complete, unlike `anyOf`.

**Exercise 8.** To use either of two same-type results when normal and map it to U, what is the API name?

**Answer:** `applyToEither` is the corresponding API; you must still understand error rules and not assume it replaces general first-success.

**Exercise 9.** Want to wait for the first successful source when one source has already failed. Can you use `anyOf` directly?

**Answer:** No. Use a first-success helper or orchestration with a contract to keep waiting for other sources after errors.

**Exercise 10.** If two sources succeed nearly simultaneously, can you always assert source A wins?

**Answer:** No, unless the test controls completion order via signals. Scheduling order is not a business-logic guarantee.

**Exercise 11.** Why attach `source` to the `Reply` result?

**Answer:** To know which source responded, analyze latency and data quality, power logs/metrics, and identify which replica produced stale data.

**Exercise 12.** Does `orTimeout` on a CompletableFuture create a new independent wrapper?

**Answer:** No. It completes and returns **that CompletableFuture itself** when the timeout condition triggers.

**Exercise 13.** Does `get(timeout,unit)` automatically fail the future when waiting expires?

**Answer:** No. It bounds the caller's wait time; the future can stay pending and complete later.

**Exercise 14.** Can `anyOf` be used to race an HTTP request against a deadline?

**Answer:** Yes, if the deadline is represented by a separate CompletableFuture completed at the deadline. However, when the deadline wins, the background HTTP request is not auto-cancelled.

**Exercise 15.** Is picking the first result when two money-transfer commands race safe?

**Answer:** Not if each command can execute its own side effect. Choosing one output does not erase the losing transaction; you need idempotency, transaction design, and ownership.

**Exercise 16.** A first-success helper only counts failures; when does it report an error?

**Answer:** When **all sources** report failure. As long as at least one source remains pending, it keeps waiting; an earlier succeeding source wins.

**Exercise 17.** If the app wants to accept a result only when its value is fresh enough, are `anyOf` or basic first-success sufficient?

**Answer:** Not yet. You need a predicate/data-version check and custom acceptance logic; "first completed" does not mean "most valid".

**Exercise 18.** Should you call `join()` on `anyOf` inside a `supplyAsync` callback on a single-thread pool?

**Answer:** Not if the `anyOf` sources also need that thread; it can deadlock. Use composition and wait at proper boundaries.

## 21. Pre-Implementation Design Checklist

- [ ] Does the business need **first completion** or **first success**? Have you stated the policy in one clear sentence?
- [ ] If the first failure occurs, should output fail immediately, fall back, or wait for other sources?
- [ ] Is normal completion with `null` distinguished from domain "not found"?
- [ ] Have empty inputs, null future elements, and already-completed inputs been handled?
- [ ] Do you account for the `CompletableFuture<Object>` return type and avoid unchecked casts?
- [ ] If you need to know who won, is source metadata attached to the result?
- [ ] Do you avoid assuming a stable winner order when multiple sources complete concurrently?
- [ ] When all results are required, are `allOf`/`thenCombine` used instead of `anyOf`?
- [ ] If using `applyToEither`, have exceptional semantics been verified rather than guessed?
- [ ] Are timeouts/deadlines in place so `join()` never waits forever on a hanging source?
- [ ] Are you aware `orTimeout`/`completeOnTimeout` mutate the CompletableFuture itself?
- [ ] Do you avoid assuming `cancel(true)` always interrupts or aborts background I/O?
- [ ] For losers, are ownership, cancellation, resource cleanup, and metrics defined?
- [ ] Is hedging restricted to read/idempotent operations or protected against double side effects?
- [ ] Are concurrent sources bounded with appropriate rate limits/backpressure?
- [ ] Is there an appropriate executor, proper lifecycle shutdown, and no blocking of the last pool thread?
- [ ] Does a first-success helper handle **all failures**, null results, multi-threaded callbacks, and deadlines?
- [ ] Do unit tests control completion with futures/latches instead of sleep?
- [ ] When inspecting exceptions at boundaries, do you examine cause rather than JVM message strings?
- [ ] Are errors from losing sources observed if needed for observability/audit?

## Official References (Still Applicable)

1. [Oracle Java SE 26 — CompletableFuture: anyOf, allOf, cancellation, complete, completeExceptionally, join, orTimeout, completeOnTimeout, delayedExecutor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
2. [Oracle Java SE 26 — CompletionStage: applyToEither, thenCompose, thenCombine, handle, whenComplete, exceptionally, and exceptional completion rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
3. [Oracle Java SE 26 — Future: get, timeouts, cancellation, state, and result-waiting contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html)
4. [Oracle Java SE 26 — ExecutorService: shutdown, awaitTermination, and resource management](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
5. [Oracle Java SE 26 — CompletionException and cause when completion fails](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html)
6. [Oracle Java SE 26 — CountDownLatch for coordinating order in asynchronous tests](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)

**Takeaway:** `CompletableFuture.anyOf` is a race for the **first completion**, **not by default** the **first successful result**. Errors and cancellations can win; the output is `CompletableFuture<Object>`; losing sources do not stop automatically. Choose `anyOf` only when it matches the business requirement; if you need first-success, explicitly orchestrate and test ignoring failures, handling all-failed, deadlines, data types, idempotency, and resources.
