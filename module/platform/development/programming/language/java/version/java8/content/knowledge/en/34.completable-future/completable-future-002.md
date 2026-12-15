# CompletableFuture: Creating Pre-Completed or Manually Completed Futures in Java

## 1. Understanding the Two Ways to Produce Asynchronous Results

`CompletableFuture<T>` (in `java.util.concurrent`, introduced in **Java 8** and still used on modern JDKs) both fulfills the `Future<T>` contract and implements `CompletionStage<T>` to chain tasks that depend on a result. Unlike a `Future` that can only wait for a result, a `CompletableFuture` can be **completed directly** from code using `complete` or `completeExceptionally`.

Two core scenarios:

1. **Result already known:** create a `CompletableFuture` that is **already completed** immediately using `CompletableFuture.completedFuture(value)`. No thread or executor needs to be started just to return an available value.
2. **Result not yet known:** create `new CompletableFuture<T>()` in an **uncompleted** (pending) state, then let a producer call `complete(value)` on success or `completeExceptionally(error)` on failure. The completion method can be invoked by a network callback, another thread, an event handler, or regular code.

```java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("OK");

CompletableFuture<String> waiting = new CompletableFuture<>();

// When the real data arrives:
waiting.complete("DONE");
```

This is a **snippet** placed inside a method with `import java.util.concurrent.CompletableFuture;`. Both variables end up holding a result, but **the timing and authority to trigger completion** differ.

`CompletableFuture` is a **stateful container for a future result**, not “a thread.” Creating it does not mean a computation is already running in the background. To start a task on an executor, use `supplyAsync`/`runAsync` or design another producer, then bind the result to the future. Do not replace `completedFuture` with `supplyAsync(() -> value)` when `value` is already known just because the API contains the word “async.”

### 1.1. Quick API selection table

| Need | API | Has result immediately on creation? | Automatically starts work? |
| --- | --- | --- | --- |
| Already have value `T` | `CompletableFuture.completedFuture(value)` | Yes, succeeded | No |
| Already have valid `null` | `CompletableFuture.completedFuture(null)` | Yes, succeeded with `null` | No |
| Result not yet known | `new CompletableFuture<T>()` | Not yet | No |
| Supply value to pending future | `future.complete(value)` | Completes if not already completed | No; only publishes result |
| Supply error to pending future | `future.completeExceptionally(error)` | Completes exceptionally if not already completed | No |
| Want to run supplier on executor | `CompletableFuture.supplyAsync(supplier, executor)` | After task finishes | Yes, via executor |
| Want to run task returning no data | `CompletableFuture.runAsync(runnable, executor)` | After task finishes | Yes, via executor |
| Already have error, want failed future immediately | `CompletableFuture.failedFuture(error)` | Yes, exceptional | No; **Java 9+ only** |
| Already have value, want to expose only `CompletionStage` | `CompletableFuture.completedStage(value)` | Yes | No; **Java 9+ only** |

**Version note:** `completedFuture`, `new CompletableFuture`, `complete`, `completeExceptionally`, `supplyAsync`, and `runAsync` exist since Java 8. `failedFuture`, `failedStage`, `completedStage`, and `completeAsync` were added later, **starting in Java 9**. These are modern, non-deprecated APIs, though code requiring `javac --release 8` must not call them.

## 2. `completedFuture(value)`: Known Result, No Scheduling Needed

Declaration:

```java
public static <U> CompletableFuture<U> completedFuture(U value)
```

This static method creates a `CompletableFuture<U>` **already completed normally** with `value`. Immediately after creation:

- `isDone()` returns `true`.
- `join()` returns the value immediately without waiting for another producer.
- `getNow(fallback)` returns the **actual value**, not the fallback.
- Dependent continuations such as `thenApply` may run when registered or via the completing thread per `CompletableFuture` policy; **there is no guarantee every continuation is always dispatched to a separate worker thread**.
- A subsequent regular `complete(other)` call returns `false` because the future is already completed.

```java
CompletableFuture<Integer> constant =
    CompletableFuture.completedFuture(42);

System.out.println(constant.isDone()); // true
System.out.println(constant.join());   // 42

CompletableFuture<Integer> doubled =
    constant.thenApply(n -> n * 2);
// doubled.join() == 84

boolean replaced = constant.complete(100);
// false; constant.join() is still 42
```

This is a snippet inside `main` or a method; `CompletableFuture` import is required. `completedFuture` is especially suitable for cached data paths, static configuration, or a branch requiring no I/O when the public API still returns `CompletionStage<T>`.

### 2.1. Cache hit and cache miss example

Suppose a service has a cache and returns `CompletionStage<Product>`:

```java
CompletionStage<Product> loadProduct(String id) {
    Product cached = cache.get(id);
    if (cached != null) {
        return CompletableFuture.completedFuture(cached);
    }
    return remoteClient.loadProductAsync(id);
}
```

This is an **architectural snippet** requiring application-defined `Product`, `cache`, and `remoteClient`. It illustrates keeping a **uniform return type** across the fast path and the async path; there is no reason to spin up a thread for a cache hit.

Be careful if `null` is also a valid cached value: `cache.get(id) == null` could mean “key absent” or “cached null value,” depending on the collection. In that case, design the cache API appropriately (e.g., `Optional` or `containsKey` if nulls are allowed) instead of assuming null is a miss.

### 2.2. `completedFuture(null)` is completely valid

`CompletableFuture` allows **`null` as a normal completion result**:

```java
CompletableFuture<String> completedNull =
    CompletableFuture.completedFuture(null);

completedNull.isDone();          // true
completedNull.join();            // null
completedNull.getNow("DEFAULT"); // null, NOT "DEFAULT"
```

`getNow(fallback)` only returns the fallback **if the future has not completed yet**. It does not use the fallback when the future has completed with `null`. That is why `null` and the `pending` state must not be treated as synonymous. In particular, with `CompletableFuture<Void>`, normal completion routinely uses `complete(null)`, because the result carries no payload.

If a result may be absent, clearly define `null`, `Optional<T>`, or a domain result type rather than making callers guess.

### 2.3. `completedFuture` does not automatically clone or freeze values

The value `T` may be a mutable object, such as a `List<String>` or a DTO:

```java
List<String> names = new ArrayList<>();
names.add("An");

CompletableFuture<List<String>> result =
    CompletableFuture.completedFuture(names);

// result.join() receives a reference to the passed-in list.
```

This is a snippet (requires imports `List`, `ArrayList`, `CompletableFuture`). `CompletableFuture` guarantees safe publication of the completion state under concurrency rules, but **does not automatically make `names` immutable**, nor does it deep-copy elements. If the producer keeps mutating `names` from multiple threads, synchronization rules or an immutable snapshot are still required.

## 3. `new CompletableFuture<T>()`: Creating a Promise Without a Result Yet

`new CompletableFuture<>()` creates an **uncompleted** future. Continuations can be registered right away, but they cannot receive a value until some party invokes a completion operation.

```java
CompletableFuture<String> promise = new CompletableFuture<>();

boolean before = promise.isDone(); // false
String fallback = promise.getNow("WAITING"); // "WAITING"

CompletableFuture<Integer> lengthStage =
    promise.thenApply(String::length);

// No data yet: lengthStage cannot compute the length yet.
boolean dependencyBefore = lengthStage.isDone(); // false

boolean first = promise.complete("JAVA");  // true
boolean second = promise.complete("OTHER"); // false

String finalValue = promise.join();         // "JAVA"
int length = lengthStage.join();            // 4
```

This illustrative snippet uses `CompletableFuture`. It demonstrates three important properties:

1. `getNow` **does not wait** and **does not complete the future**; it only reads the state at the moment of the call.
2. `thenApply` creates a **dependent stage** to transform the result when the source completes; it does not complete the source itself.
3. The first `complete` takes effect; a subsequent `complete` does not replace the already locked-in normal result.

### 3.1. Why is “manual completion” needed?

A common use case is **wrapping a callback-based API** with `CompletionStage`. Legacy APIs invoke a callback after reading a device, receiving a network response, or getting authorization. New code wants to use operators like `thenApply`, `thenCompose`, and `exceptionally` instead of passing nested callbacks.

Diagram:

```text
Service invokes async function
            |
            v
CompletableFuture<T> PENDING --------> Returns CompletionStage<T> to caller
            |                                     |
            |                                     +-- thenApply(...)
            |                                     +-- exceptionally(...)
            |
Third party invokes callback(value, error)
            |
      +-----+------------------+
      |                        |
   error == null          error != null
      |                        |
  complete(value)         completeExceptionally(error)
      |                        |
   SUCCESS                   FAILURE
      |                        |
      +---- dependent stages are triggered --------+
```

This model acts as a *promise* (the producer has the authority to determine the result; the consumer has the ability to wait/chain). Calling the constructor **is not** starting a task. If no producer ever calls completion, the future can remain **pending indefinitely**.

## 4. `complete(value)`: Normal Completion Under First-Wins Semantics

Signature:

```java
boolean complete(T value)
```

If the future has not completed, `complete` sets the value and returns **`true`**. If it has already completed (succeeded, failed, or cancelled), it returns **`false`** and does not overwrite the decided result.

```java
CompletableFuture<String> answer = new CompletableFuture<>();

boolean first = answer.complete("A");   // true
boolean second = answer.complete("B");  // false

answer.join(); // "A"
```

A future may have multiple parties calling `complete` nearly simultaneously (for instance, a success callback and a timeout arriving together). **Only one party wins in setting the state**; you should not rely on a specific thread winning without controlling event ordering.

### 4.1. Completing with `null` is not an error completion

```java
CompletableFuture<Void> signal = new CompletableFuture<>();

CompletableFuture<String> after =
    signal.thenApply(ignored -> "FINISHED");

boolean marked = signal.complete(null); // true
String text = after.join();               // "FINISHED"
```

With `CompletableFuture<Void>`, `complete(null)` is the way to represent success **without a payload**, such as finishing a write operation, completing an event, or receiving an ACK. Never use `completeExceptionally(null)`: the error argument must be a non-null `Throwable` object.

### 4.2. `complete` only settles the future; it does not guarantee side effects stopped

If a computation is running in parallel and another thread calls `complete("fallback")` first, the future may receive the fallback. That **does not automatically cancel the running computation**. The producer must still manage lifecycle, cancellation, or discarding late data according to its own architecture.

Scenario example:

```text
T1: Start request from server
T2: Timeout policy decides to use fallback; complete("cached")
T3: Network callback returns; complete("remote") -> false

Future holds "cached", yet I/O may have run until T3.
```

This is an **illustrative timeline**, not an ordering guaranteed by Java. In the reverse case, where the network callback wins before timeout, the timeout callback receives `false` from its completion attempt and cannot overwrite the result.

### 4.3. Only one completion succeeds, but callbacks may have their own side effects

Continuations like `thenApply`, `thenAccept`, or `whenComplete` may perform logging or update state outside the future. The first-wins rule only guarantees **the completion state of the future**, not database transactions or that external side effects run exactly once across other retries.

For business actions like payments, issuing vouchers, or sending emails: **do not use `complete(...) == true` as a substitute for idempotency keys and transactions** in your system. A settled future does not mean external systems were processed exactly once.

## 5. `completeExceptionally(Throwable)`: Reporting Failure to Consumers

When a producer encounters an error, it should not stay silent and leave the promise pending. Use:

```java
CompletableFuture<String> data = new CompletableFuture<>();

boolean success = data.completeExceptionally(
    new IllegalStateException("Remote service unavailable"));
// success == true

boolean anotherCompletion = data.complete("OK");
// false; the error is already settled
```

`completeExceptionally` is an **exceptional terminal completion**: `isDone()` returns `true`, and `isCompletedExceptionally()` returns `true`. It does **not** mean the future remains “unfinished” because an error occurred. The future has a final result, and that result is a **failure**.

### 5.1. A failed future differs from a successful future containing a `Throwable`

These two expressions are different:

```java
CompletableFuture<Throwable> errorAsValue =
    CompletableFuture.completedFuture(
        new IllegalArgumentException("bad"));
// Normal success; the value T is a Throwable.

CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(
    new IllegalArgumentException("bad"));
// Exceptional failure; join/get throws an error.
```

To represent “a business result that is an error while the API itself succeeded,” you can use a sealed result model/`Either`/domain type depending on context; that is a different design from `CompletableFuture`'s **exceptional completion**.

### 5.2. Recovering with `exceptionally` and `handle`

`exceptionally` creates **a new stage** to turn a failure into a fallback value. It does not cure the error state of the source future:

```java
CompletableFuture<Integer> original = new CompletableFuture<>();

CompletableFuture<Integer> recovered =
    original.exceptionally(error -> -1);

original.completeExceptionally(
    new IllegalArgumentException("invalid"));

boolean sourceFailed = original.isCompletedExceptionally();
// true

int value = recovered.join(); // -1
```

`handle((value,error) -> ...)` runs logic on both success and failure and can return a new result type. `whenComplete((value,error) -> ...)` is suitable for observing/logging behavior; by design it **preserves the source's result state** if the callback succeeds, and is not the primary tool for replacing errors with fallbacks.

**Do not treat `exceptionally` as “making the source future no longer failed.”** It creates a dependent stage. If a caller still calls `join` on `original`, the caller still receives the exception.

### 5.3. `join()` and `get()` report errors in different forms

When a future is completed with `completeExceptionally(new IllegalArgumentException(...))`:

- `join()` throws unchecked **`CompletionException`** wrapping the cause (typically in `getCause()`).
- `get()` throws checked **`ExecutionException`** wrapping the cause; it may also throw `InterruptedException` while waiting.
- `get(timeout, unit)` may also throw `TimeoutException` **when the wait time expires while the future is still uncompleted**.
- `getNow(fallback)` on an exceptionally completed future **does not return the fallback**, but throws an exception per the future's contract.

```java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(new IllegalStateException("broken"));

try {
    failed.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    // cause is typically IllegalStateException("broken")
}
```

This is a snippet inside a method (requires imports `CompletionException`, `CompletableFuture`). Do not send raw `ex.getMessage()` directly to end users if the message contains internal system details or remote stack traces.

## 6. Creating an Already-Failed Future: Java 8 vs. Java 9+ Differences

Java 8 does not have the static factory `failedFuture(Throwable)`. The standard pattern is:

```java
static <T> CompletableFuture<T> failedFutureJava8(Throwable error) {
    CompletableFuture<T> promise = new CompletableFuture<>();
    promise.completeExceptionally(error);
    return promise;
}
```

This is a **method snippet** to place inside a class; it can be reused when an application must compile against Java 8 APIs. When an error is already known from a synchronous validation step but the API signature requires returning a future, this lets you **return a failed future** rather than throwing at the top of the method if the contract is “all errors are returned via CompletionStage.”

Since **Java 9**, Java provides this directly:

```java
CompletableFuture<String> failed =
    CompletableFuture.failedFuture(
        new IllegalArgumentException("invalid input"));

CompletionStage<String> failedOnlyStage =
    CompletableFuture.failedStage(
        new IllegalStateException("unavailable"));
```

This is a **Java 9+** snippet and must not be placed into `javac --release 8` examples. Both methods create **exceptionally completed** results without scheduling any background code.

Java 9 also introduced `completedStage(value)` for cases that are already successful while exposing only the `CompletionStage` surface. In Java 8, one way to express the API is to **return type `CompletionStage<T>`** from a `CompletableFuture.completedFuture(value)`, though the actual object can still be a `CompletableFuture` if a consumer tries to cast it; this is an **API design boundary**, not a security barrier for completion rights.

### 6.1. Key version table

| API | Available since | Meaning |
| --- | --- | --- |
| `CompletableFuture.completedFuture` | Java 8 | Pre-completed with success |
| `new CompletableFuture<>()` | Java 8 | Create pending promise |
| `complete`, `completeExceptionally` | Java 8 | Manual completion |
| `supplyAsync`, `runAsync` | Java 8 | Launch tasks to create a future |
| `thenApply`, `thenCompose`, `exceptionally`, `handle` | Java 8 | Chaining and recovery |
| `get`, `join`, `getNow` | Java 8 | Retrieving/awaiting result |
| `completedStage`, `failedFuture`, `failedStage` | Java 9 | Additional factories |
| `completeAsync` | Java 9 | Schedule supplier to complete **an existing future** |
| `orTimeout`, `completeOnTimeout` | Java 9 | Complete upon deadline if not done earlier |
| `delayedExecutor` | Java 9 | Delay task submission to an executor |
| `Future.resultNow`/`exceptionNow` | Java 19 | Query state/result under the new Future contract |

Do not equate “APIs added after Java 8” with “deprecated APIs”: these Java 9+ APIs **are still current**, though they require the corresponding JDK version.

## 7. Chaining Futures Before and After Completion

One benefit of `CompletableFuture` is that consumers can **register follow-up work even before the producer has a result**.

```java
CompletableFuture<String> pending = new CompletableFuture<>();

CompletableFuture<Integer> lengths =
    pending.thenApply(String::length);

CompletableFuture<String> labels =
    lengths.thenApply(n -> "length=" + n);

// Complete the source only after registration.
pending.complete("JAVA");

// lengths.join() == 4
// labels.join()  == "length=4"
```

There are three stages: the `pending` source, the length stage, and the label stage. A dependent stage can only compute once the preceding stage has an appropriate result; failures normally propagate to dependent stages unless recovered.

When the source **is already completed**, registering `thenApply` is still valid:

```java
CompletableFuture<String> ready =
    CompletableFuture.completedFuture("java");

CompletableFuture<String> upper =
    ready.thenApply(String::toUpperCase);

// upper.join() == "JAVA"
```

The code is a snippet; for locale-sensitive transformations in business logic, prefer `String.toUpperCase(Locale.ROOT)` or an explicit locale. `thenApply` does not “force thread creation”; by default it is **non-async**.

### 7.1. `thenApply` differs from `thenCompose`

If the callback transforms a value into **a regular value**, use `thenApply`:

```java
CompletableFuture<Integer> len =
    CompletableFuture.completedFuture("abc")
        .thenApply(String::length);
// CompletableFuture<Integer>
```

If the callback **returns another future/stage**, use `thenCompose` to flatten the chain:

```java
CompletableFuture<String> chain =
    CompletableFuture.completedFuture("a")
        .thenCompose(s ->
            CompletableFuture.completedFuture(s + "b"));
// CompletableFuture<String>, not Future<Future<String>>
```

The `thenCompose` pattern is especially important when a manual producer only starts inside the callback of another source. Do not create nested futures and force callers to call `join().join()` when what you really need is a chained workflow.

### 7.2. Observing completion vs. transforming results

- `thenApply(Function<T,U>)`: handles **success** and returns `U`.
- `thenAccept(Consumer<T>)`: acts on the successful result, returns `CompletableFuture<Void>`.
- `thenRun(Runnable)`: runs after success without receiving the result.
- `whenComplete(BiConsumer<T,Throwable>)`: observes success or failure; the returned stage attempts to preserve the source's result/error.
- `handle(BiFunction<T,Throwable,U>)`: handles both success and failure, producing a value `U`.
- `exceptionally(Function<Throwable,T>)`: recovers only the failure branch with a value `T`.

If the producer calls `completeExceptionally`, **success-only** continuations will not run their success logic; corresponding dependents normally complete exceptionally. Place error handlers at the final stage where recovery is desired and decide where to log errors to avoid duplicate logging.

## 8. Concurrency: Multiple Producers Trying to Settle One Future

`CompletableFuture` guarantees that only **one of the competing actors** calling `complete`, `completeExceptionally`, or `cancel` can claim the initial completion state. Suppose two callbacks arrive from two parallel sources:

```java
CompletableFuture<String> firstResult = new CompletableFuture<>();

// Thread/callback A:
boolean wonA = firstResult.complete("primary");

// Thread/callback B:
boolean wonB = firstResult.complete("backup");
```

This is a **snippet**, not a complete multithreaded program. To know who won, inspect the `boolean` return values at runtime; never guess it will always be `primary` or `backup`. If the code above runs **sequentially**, `wonA=true` and `wonB=false`; if run **concurrently**, the order depends on scheduling and must be designed around the “first successful completion wins” rule.

### 8.1. Do not make correctness depend on the second `complete` call

```java
if (!promise.complete(result)) {
    // Someone else has already settled the state.
    // Late data can be discarded or an idempotent metric recorded.
}
```

This is a snippet within a scope containing `promise` and `result`. Never call `obtrudeValue` simply because `complete` returned `false`; `obtrudeValue` is a forcible override tool reserved for **exceptional recovery scenarios**, because dependent stages may have already run with the earlier result while later callers see the new value. It is unsuitable for normal completion flows.

### 8.2. No guarantee callbacks run in registration order

When there are multiple independent continuations on the same future, do not rely on them running in the order they were added. If A must run before B, build a **dependency relationship**:

```java
CompletableFuture<String> source =
    CompletableFuture.completedFuture("data");

CompletableFuture<String> ordered =
    source.thenApply(s -> s + "-A")
          .thenApply(s -> s + "-B");
// ordered.join() == "data-A-B"
```

This is a causally ordered dependency chain. Two separate `source.thenApply(...)` calls do not create an ordering constraint between those continuations.

### 8.3. Publishing a result does not make a mutable object thread-safe

If `T` is an object with mutable fields and the producer modifies it after calling `complete(value)`, the consumer may observe a mutating state. `CompletableFuture` **coordinates when the result becomes available**, but does not replace synchronization rules when multiple threads mutate data. Prefer immutable DTOs, defensive copies, or clear ownership designs.

## 9. Cancelling a Future: `cancel` Is Not Stopping a Thread

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the future **exceptionally with `CancellationException`** if it is not yet completed. Unlike some traditional `Future` implementations, `CompletableFuture` **has no direct control over the producer's work**; the `mayInterruptIfRunning` parameter **has no effect in interrupting** the task in this implementation.

```java
CompletableFuture<String> task = new CompletableFuture<>();

boolean cancelled = task.cancel(false); // true
boolean done = task.isDone();           // true
boolean cancelledFlag = task.isCancelled(); // true
boolean exceptional = task.isCompletedExceptionally(); // true
```

`task.join()` at this point throws `CancellationException`; it does not “wait until the producer fully stops.” If the producer is running external I/O, cancelling the future does not automatically close the socket or abort the HTTP request; you must add an explicit cancellation API provided by the actual task.

### 9.1. `isDone()` does not mean success

Three terminal states are visible via `isDone() == true`:

- **Normal success**, including returning `null`.
- **Exceptional completion** via `completeExceptionally` or a callback error.
- **Cancellation** via `cancel` (a form of exceptional completion).

Therefore, never write `if (f.isDone()) return f.join();` assuming everything certainly succeeded. `join` can throw `CompletionException` or `CancellationException`.

### 9.2. Be careful with the boolean return value when calling `cancel` multiple times

`complete` returns `true` strictly when that call transitions the future from pending to done. By contrast, `cancel` is specified to return `true` whenever **the future is currently cancelled**, so cancelling an already-cancelled future may still return `true`. Do not use `cancel` as an exact counter of state transitions; if you need to measure a single transition, design dedicated state/metrics.

## 10. `getNow`, `join`, `get`: Reading Results Properly

| API | Pending future | Succeeded | Failed/Cancelled |
| --- | --- | --- | --- |
| `isDone()` | `false` | `true` | `true` |
| `getNow(defaultValue)` | Returns `defaultValue` immediately | Returns result, including `null` | Throws appropriate exception |
| `join()` | **Waits** for completion | Returns result | Typically `CompletionException` or `CancellationException` |
| `get()` | **Waits** for completion, interruptible | Returns result | `ExecutionException` or `CancellationException` |
| `get(timeout,unit)` | Waits up to allotted time | Returns result if ready | May throw `TimeoutException`/completion error |

### 10.1. Do not call `join()` prematurely on the thread that must complete the future

The following is an **anti-pattern** that risks hanging:

```java
CompletableFuture<String> promise = new CompletableFuture<>();

// Wrong if the same thread has no other producer:
String result = promise.join();  // waits forever
promise.complete("READY");        // never reaches this line
```

This is an illustrative snippet **not to be run**. `join` blocks the current thread until the future completes. If the `complete` line can only be reached by that same thread after `join`, no completion will ever arrive to unblock it.

**Right approach:** set up the producer/register callbacks first; let an event loop or another thread complete it, and at the consumer layer prefer returning `CompletionStage` for non-blocking chaining instead of blocking.

### 10.2. Waiting timeout vs. completing a future on timeout

In Java 8, you can use:

```java
try {
    String value = promise.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Calling thread timed out waiting.
    // promise may STILL be pending and complete later.
}
```

This is a snippet inside a method; you must add handling or appropriate `throws` declarations for `InterruptedException` and `ExecutionException`, along with importing `TimeUnit` and `TimeoutException`. `get(timeout,unit)` **does not determine the future's result** on timeout; it only limits how long **that call** waits.

Since Java 9, `future.orTimeout(...)` can **complete that future itself exceptionally** if no result arrives before the deadline, while `future.completeOnTimeout(defaultValue,...)` completes that future itself **normally with a fallback** if unfinished. Both APIs return the **same future** and do not automatically stop background work. In systems with real I/O, consider timeouts at the underlying client/request level rather than just completing the wrapper future and leaving resources unattended.

### 10.3. `getNow` is not an `Optional` or a waiting method

`getNow(valueIfAbsent)` returns the fallback if not done, yet the fallback can **collide with a real value**. It is not an unambiguous status check:

```java
CompletableFuture<String> pending = new CompletableFuture<>();
String value = pending.getNow("WAITING"); // "WAITING"

// If the producer later calls complete("WAITING"),
// the identical result string cannot tell which read was the fallback.
```

If you need to distinguish pending/success/failure, design explicit states or use appropriate continuations. Do not use a sentinel that easily collides with user data without a contract.

## 11. Wrapping Callbacks into `CompletionStage`: Practical Application

A useful strategy in systems mixing callbacks and Futures is to **keep `CompletableFuture` inside the adapter layer** and expose only `CompletionStage` to callers.

Example of a callback-style client:

```java
interface AsyncLookup {
    void lookup(String id,
                BiConsumer<String, Throwable> callback);
}

static CompletionStage<String> lookupAsStage(
        AsyncLookup client, String id) {
    CompletableFuture<String> promise = new CompletableFuture<>();

    try {
        client.lookup(id, (value, error) -> {
            if (error != null) {
                promise.completeExceptionally(error);
            } else {
                promise.complete(value);
            }
        });
    } catch (RuntimeException error) {
        promise.completeExceptionally(error);
    }

    return promise;
}
```

This is an **in-class snippet** requiring imports `CompletionStage`, `CompletableFuture`, and `BiConsumer`, with `AsyncLookup` defined by the application. It shows:

- Both success and failure **complete the promise**.
- The callback may be invoked after the adapter method has already returned the stage.
- The callback might be called **multiple times** due to an SDK bug; first-wins prevents overwriting completion.
- If **registering the callback itself throws synchronously**, the adapter also completes the future exceptionally.
- Callers only see `CompletionStage`, a better interface for conveying chaining rather than inviting consumers to call `complete`. However, in Java 8, the interface type is not a strict security mechanism if the underlying implementation can still be downcast.

**Understand the callback contract:** `value == null` might be a valid result or a protocol error; `error != null` must be a meaningful `Throwable`. If an SDK passes both a non-null result and a non-null error to the callback, the adapter must prioritize or reject per the source contract rather than guessing.

### 11.1. Do not turn a callback into a separate thread unnecessarily

`new CompletableFuture<>()` and `complete` simply connect the result to the consumer. SDK callbacks already run on a thread/event loop chosen by the SDK; there is no default need to call `CompletableFuture.supplyAsync(() -> waitForCallback())` to wait on the callback by blocking. Standard callback wrapping converts legacy APIs into the continuation model **without tying up a worker just to sit and wait**.

### 11.2. Resources and lifetime

If the callback is never invoked, the promise remains pending forever; dependent actions can retain references to inputs, request contexts, or large objects. You must design timeouts, cancellation of underlying I/O, listener cleanup, and metrics for long-pending promises. `CompletableFuture` itself cannot “auto-release” an external listener registration merely because the caller drops its reference.

### 11.3. Callback errors and distinguishing error states

If the callback just called `completeExceptionally`, callers can use:

```java
lookupAsStage(client, id)
    .exceptionally(error -> "FALLBACK")
    .thenAccept(value -> {
        // Process the value after recovery or normal success.
    });
```

This is a snippet assuming `lookupAsStage` and variables `client`, `id` exist. Design truly appropriate fallbacks; never swallow arbitrary errors with a `"FALLBACK"` string in critical workflows without safe logging/monitoring.

## 12. How `supplyAsync` Differs from Pre-Completed or Manual Futures

Three approaches are often confused:

```java
// A. Result already known:
CompletableFuture<Integer> a =
    CompletableFuture.completedFuture(10);

// B. Let an external callback decide when the result arrives:
CompletableFuture<Integer> b = new CompletableFuture<>();
// callback later calls b.complete(value) or completeExceptionally(error)

// C. Run a supplier asynchronously itself:
CompletableFuture<Integer> c =
    CompletableFuture.supplyAsync(() -> expensiveComputation());
```

This is a snippet: `expensiveComputation()` must exist in the application. In approach C, `supplyAsync` **schedules the supplier**, and the future gets a result when the supplier runs; if the supplier throws an exception, the future completes exceptionally.

### 12.1. Threads and executors of non-async continuations

`thenApply`/`whenComplete` without the `Async` suffix may be executed by the thread **completing the future** or another thread participating in completion per contract. Therefore:

```java
CompletableFuture<String> p = new CompletableFuture<>();

CompletableFuture<String> transformed =
    p.thenApply(value -> expensiveTransform(value));

// p.complete(...) may trigger transformed on the thread completing p.
```

This is a snippet with `expensiveTransform` defined by the application. **Not every non-async action is forced onto a background thread pool.** If the callback originates on an event loop or HTTP response thread, running heavy CPU work inside a non-async continuation can stall the callback path.

### 12.2. Use `thenApplyAsync(..., executor)` when work isolation is needed

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<String> p = new CompletableFuture<>();
    CompletableFuture<String> stage =
        p.thenApplyAsync(
            text -> text.toUpperCase(Locale.ROOT),
            executor);

    p.complete("java");
    System.out.println(stage.join()); // JAVA
} finally {
    executor.shutdown();
}
```

This is a snippet inside a method with `ExecutorService`, `Executors`, `Locale`, `CompletableFuture`. Choosing a dedicated executor gives resource control when needed; under high request volume, queue limits, concurrency, and shutdown still need management. `join` in the snippet is only to illustrate retrieving the result; in non-blocking request handlers, prefer returning and chaining the stage.

Overloads like `thenApplyAsync(fn)` without an executor default to `CompletableFuture`'s async execution facility (typically based on the ForkJoin common pool per JDK policy), which should not be treated as a dedicated per-request pool. Never create a new executor on every business method call and forget to shut it down.

### 12.3. Java 9's `completeAsync` is not the same as `supplyAsync`

`CompletableFuture.supplyAsync(supplier)` creates **a new future** representing the scheduled computation. Since **Java 9**, `existingFuture.completeAsync(supplier[, executor])` schedules a supplier to **attempt to complete an existing future**, then returns that same future. If another producer completes it first, the settled result still wins under first-wins.

Do not use `completeAsync` in Java 8; if a project uses modern Java and chooses this API, be aware of the race between the scheduled supplier and other `complete` calls.

## 13. Complete Java Program: Pre-Completed Success, Pending, Error, and Callback

The example below uses only **Java 8** APIs and can compile with `javac --release 8` on JDKs supporting that option. It uses fixed inputs for deterministic stdout without relying on wait times, random thread scheduling, or external services.

Create the file **CompletableFutureCompletionDemo.java**:

```java
import java.util.Locale;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.BiConsumer;

public class CompletableFutureCompletionDemo {
    interface Lookup {
        void find(String key,
                  BiConsumer<String, Throwable> callback);
    }

    static CompletionStage<String> adapt(Lookup lookup, String key) {
        CompletableFuture<String> promise = new CompletableFuture<>();
        try {
            lookup.find(key, (value, error) -> {
                if (error != null) {
                    promise.completeExceptionally(error);
                } else {
                    promise.complete(value);
                }
            });
        } catch (RuntimeException error) {
            promise.completeExceptionally(error);
        }
        return promise;
    }

    public static void main(String[] args) {
        CompletableFuture<String> ready =
            CompletableFuture.completedFuture("READY");

        System.out.println("Already done: " + ready.isDone());
        System.out.println("Already value: " + ready.join());
        System.out.println("Already map: "
            + ready.thenApply(s -> s + "!").join());
        System.out.println("Ready recomplete: "
            + ready.complete("OVERRIDE"));

        CompletableFuture<String> pending = new CompletableFuture<>();
        CompletableFuture<Integer> length =
            pending.thenApply(String::length);

        System.out.println("Pending done: " + pending.isDone());
        System.out.println("Pending getNow: "
            + pending.getNow("WAITING"));
        System.out.println("Dependent done before: "
            + length.isDone());

        System.out.println("Complete first: "
            + pending.complete("JAVA"));
        System.out.println("Complete second: "
            + pending.complete("OTHER"));
        System.out.println("Promise value: " + pending.join());
        System.out.println("Dependent length: " + length.join());

        CompletableFuture<String> completedNull =
            CompletableFuture.completedFuture(null);
        System.out.println("Completed null done: "
            + completedNull.isDone());
        System.out.println("Null getNow is null: "
            + (completedNull.getNow("DEFAULT") == null));

        CompletableFuture<Integer> failure = new CompletableFuture<>();
        CompletableFuture<Integer> recovered =
            failure.exceptionally(error -> -1);

        System.out.println("Exceptional first: "
            + failure.completeExceptionally(
                new IllegalArgumentException("invalid")));
        System.out.println("Exceptional second: "
            + failure.complete(7));
        System.out.println("Failure done/ex: "
            + failure.isDone() + "/"
            + failure.isCompletedExceptionally());
        System.out.println("Recovered: " + recovered.join());

        try {
            failure.join();
        } catch (CompletionException error) {
            System.out.println("join cause: "
                + error.getCause().getClass().getSimpleName());
        }

        try {
            failure.get();
        } catch (ExecutionException error) {
            System.out.println("get cause: "
                + error.getCause().getClass().getSimpleName());
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            System.out.println("get was interrupted");
        }

        CompletableFuture<String> cancelled =
            new CompletableFuture<>();
        System.out.println("Cancel first: "
            + cancelled.cancel(false));
        System.out.println("Cancel status: "
            + cancelled.isCancelled() + "/"
            + cancelled.isCompletedExceptionally());
        try {
            cancelled.join();
        } catch (CancellationException error) {
            System.out.println("Cancel join: CancellationException");
        }

        CompletableFuture<Void> signal = new CompletableFuture<>();
        CompletableFuture<String> afterSignal =
            signal.thenApply(ignored -> "SIGNALLED");
        System.out.println("Complete signal: "
            + signal.complete(null));
        System.out.println("Void continuation: "
            + afterSignal.join());

        Lookup successful = (key, callback) ->
            callback.accept("profile:" + key, null);
        Lookup unsuccessful = (key, callback) ->
            callback.accept(null,
                new IllegalStateException("unavailable"));

        System.out.println("Bridge normal: "
            + adapt(successful, "alice")
                .toCompletableFuture().join());
        System.out.println("Bridge recovered: "
            + adapt(unsuccessful, "bob")
                .exceptionally(error -> "FALLBACK")
                .toCompletableFuture().join());

        ExecutorService executor =
            Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> manual = new CompletableFuture<>();
            CompletableFuture<String> transformed =
                manual.thenApplyAsync(
                    text -> text.toLowerCase(Locale.ROOT),
                    executor);

            System.out.println("Async complete: "
                + manual.complete("JAVA"));
            System.out.println("Async result: "
                + transformed.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile and run in the directory containing the file. On JDK 9+, `--release 8` can be added to verify Java 8 API compatibility:

```bash
javac --release 8 -encoding UTF-8 CompletableFutureCompletionDemo.java
java CompletableFutureCompletionDemo
```

**Exact stdout:**

```text
Already done: true
Already value: READY
Already map: READY!
Ready recomplete: false
Pending done: false
Pending getNow: WAITING
Dependent done before: false
Complete first: true
Complete second: false
Promise value: JAVA
Dependent length: 4
Completed null done: true
Null getNow is null: true
Exceptional first: true
Exceptional second: false
Failure done/ex: true/true
Recovered: -1
join cause: IllegalArgumentException
get cause: IllegalArgumentException
Cancel first: true
Cancel status: true/true
Cancel join: CancellationException
Complete signal: true
Void continuation: SIGNALLED
Bridge normal: profile:alice
Bridge recovered: FALLBACK
Async complete: true
Async result: java
```

### 13.1. Explaining notable points

1. `completedFuture("READY")` has `isDone()==true` immediately on creation; `thenApply` applies to the successful result and returns a stage with `"READY!"`. Calling `complete("OVERRIDE")` does not alter `ready` because it is already completed.
2. `pending` is not finished yet, so `getNow("WAITING")` returns the fallback immediately; `length` depends on `pending`'s result and cannot complete before its source.
3. `pending.complete("JAVA")` returns `true` and lets the dependent compute length 4. The subsequent `complete("OTHER")` returns `false`; the result stays `"JAVA"`.
4. `completedFuture(null)` demonstrates that `null` can be a genuine success result. `getNow("DEFAULT")` does not use the fallback once completed, even when the result is null.
5. `completeExceptionally` settles the failure; `isDone` is still true. The `recovered` stage was created before the failure was published, so it receives fallback `-1`. The source future remains failed: `join()` throws `CompletionException`, `get()` throws `ExecutionException`, both with cause `IllegalArgumentException`.
6. `cancel(false)` transitions the pending future to cancelled/exceptional. `join()` throws `CancellationException`; this does not prove an external worker thread stopped.
7. `CompletableFuture<Void>` completes via `complete(null)` to send a payload-free success signal, after which the dependent returns `"SIGNALLED"`.
8. The `adapt` adapter converts callbacks into `CompletionStage`, with both success and error branches. The callbacks in this program are invoked **synchronously for deterministic stdout**; the adapter still works by design if a real SDK invokes the callback asynchronously elsewhere.
9. The `thenApplyAsync` continuation takes an explicit `ExecutorService`. The executor thread may run at a different time, but `transformed.join()` ensures we print the exact result after the continuation completes; no scheduling-order assumptions are needed.
10. `executor.shutdown()` is called in `finally` to release the executor; the program does not use the default common pool for this separate continuation.

## 14. Production Design: Avoiding Forever-Pending Futures and Lifecycle Bugs

Creating manual promises demands higher responsibility than `completedFuture`: the producer must **always have a completion path** or appropriate timeout/cancellation and resource cleanup policies.

### 14.1. The “every branch completes” rule

```java
CompletableFuture<Result> promise = new CompletableFuture<>();
try {
    Result result = executeOperation();
    promise.complete(result);
} catch (Exception error) {
    promise.completeExceptionally(error);
}
```

This is a snippet with `Result` and `executeOperation()` supplied by the application. It illustrates the principle, though if the entire computation runs **synchronously**, creating a manual future may bring little benefit; use `completedFuture` after computing or adjust the contract appropriately.

When wrapping callbacks, audit every path: success callback, error callback, exception during listener registration, timeout, underlying cancellation, connection closing before callback, callback invoked multiple times, callback never invoked. One forgotten branch can leave `join/get` elsewhere waiting forever.

### 14.2. Two layers of timeout to distinguish

1. **Waiting-for-result timeout:** `get(timeout, TimeUnit)` in Java 8 only terminates the waiting call on timeout.
2. **Whole task/promise timeout:** `orTimeout` or `completeOnTimeout` (Java 9+) can decide future completion even if the producer has not responded, yet does not guarantee stopping I/O. Real client-level timeouts/cancellations are needed to avoid holding sockets/connections open.

In Java 8, a scheduler/`ScheduledExecutorService` can be used to schedule calling `promise.completeExceptionally(new TimeoutException(...))`, but you must **cancel the scheduled task and clean up resources** once a result arrives; a wrapper future setting its own timeout without controlling the background task can cause leaks and late side effects. This is a custom design option, not something you must hand-write when the library already supports timeouts.

### 14.3. Consequences of calling `complete` before registering continuations

Registering a continuation **after a future has already completed** is allowed; however, if the continuation is heavy and lacks the `Async` suffix, it may execute immediately on the registering thread per execution policy. If the application needs to avoid heavy CPU blocks even on the cache-hit branch, use `thenApplyAsync(..., executor)` where appropriate rather than assuming “completedFuture is cheap so every continuation is cheap.”

### 14.4. Do not expose completion authority inadvertently

If service code exposes:

```java
public CompletableFuture<Result> fetchResult() { /* ... */ }
```

callers see `complete`/`completeExceptionally` methods and might try to mutate state. If consumers only need composition, you can expose:

```java
public CompletionStage<Result> fetchResult() { /* ... */ }
```

This is an **illustrative signature**; `Result` and implementation are omitted. `CompletionStage` helps express the **API intent** of chaining without handing out result-production rights; however, in Java 8, callers may know the underlying implementation is `CompletableFuture` and try casting, so this is **not a security boundary**. When a more controlled minimal stage surface is needed on Java 9+, see `minimalCompletionStage()`/`completedStage()`; when shared state mutation must be prevented, design proper ownership, wrappers, or copies.

### 14.5. Idempotency, cancellation, and resource management

When a callback arrives twice, the second `complete` returns `false`. That keeps the *result slot* consistent, but does not automatically resolve transactions, retry costs, subscription cleanup, or external side effects. The producer should record the first completion and disarm listeners/timers per the source API.

If the consumer cancels the future, the producer needs its own protocol to stop work (if the API supports it), and must still account for callbacks arriving after cancellation no longer being able to complete the future. Do not build a network cancellation system solely on `CompletableFuture.cancel(true)`.

## 15. Common Mistakes and Fixes

### 15.1. Using `supplyAsync` just to wrap a constant

**Wrong:** `supplyAsync(() -> 42)` for an already-known value, wasting scheduling overhead. **Right:** `completedFuture(42)` when no async computation needs to run.

### 15.2. Thinking `new CompletableFuture<>()` runs work by itself

**Wrong:** creating a promise and calling `join()` without setting up a producer. **Right:** register a callback/producer or use `supplyAsync` to actually schedule computation.

### 15.3. Calling `join()` before `complete()` on the same thread

**Wrong:** `join` blocks forever and never reaches `complete`. **Right:** arrange an independent producer, return `CompletionStage`, or attach continuations without blocking.

### 15.4. Assuming `completedFuture(null)` is pending

**Wrong:** seeing `getNow("fallback") == null` and concluding the future is unfinished. **Right:** the future completed successfully with `null`; check state or define an unambiguous result type.

### 15.5. Calling `complete` twice and expecting the second to overwrite

**Wrong:** `future.complete("second")` replaces the first result. **Right:** first completion wins; check the boolean return value and handle late arrivals. Do not use `obtrudeValue` as a shortcut.

### 15.6. Treating `isDone()` as success

**Wrong:** cancelled/failed futures still have `isDone()==true`. **Right:** handle normal/exceptional/cancellation states; `join/get` can throw exceptions.

### 15.7. Calling `completeExceptionally(null)`

**Wrong:** passing null as the error. **Right:** pass a real `Throwable`; for payload-free success, use `complete(null)` on `CompletableFuture<Void>`.

### 15.8. Thinking `exceptionally` fixes the source future itself

**Wrong:** the source future failed, so after `exceptionally` it becomes successful. **Right:** `exceptionally` returns a recovered dependent stage; the source stays exceptional.

### 15.9. Using `getNow(fallback)` as an error detector

**Wrong:** assuming it always returns the fallback when missing or failed. **Right:** it returns the fallback for pending, the real value for success (including null), and throws an exception for failed/cancelled.

### 15.10. Assuming `cancel(true)` guarantees interrupting the worker

**Wrong:** an isolated `CompletableFuture` has control over the producer. **Right:** cancellation is a form of exceptional completion; the background task needs a real cancellation API.

### 15.11. Forgetting to distinguish Java 8 from Java 9+

**Wrong:** using `failedFuture`, `completedStage`, `orTimeout`, or `completeAsync` in code built with `--release 8`. **Right:** use `new CompletableFuture` + `completeExceptionally`, `completedFuture`, and Java 8-compatible timeout mechanisms, or raise the API level if the project allows.

### 15.12. Letting a callback fail to ever complete the promise

**Wrong:** completing only on success while omitting errors or cases where a listener is never triggered. **Right:** ensure `complete`/`completeExceptionally` across all paths, plus timeouts and cleanup.

### 15.13. Failing to control heavy work inside non-async continuations

**Wrong:** assuming `thenApply` always runs on a background pool. **Right:** it may run on the thread completing the future; heavy work needs an appropriate executor and load limiting.

### 15.14. Forgetting to clean up executors

**Wrong:** creating `Executors.newSingleThreadExecutor()` per request and never closing it. **Right:** use application-lifecycle-managed executors, shut down per policy, and avoid unbounded thread/queue creation.

### 15.15. Trusting completion means the whole system transacted successfully

**Wrong:** using `complete(true)` to assert that database/email/network definitely committed once. **Right:** the future only represents the result published by the producer; transaction/idempotency guarantees must be enforced by the business layer and external systems.

## 16. Application Checklist

Before deciding to create a pre-completed or manually completed future, check:

1. **Is the result genuinely known already?** If yes, choose `completedFuture`.
2. **Is there a computation to execute?** If yes, consider `supplyAsync`/`runAsync` with an appropriate executor.
3. **Is the result determined by an external callback?** If yes, use a manual promise with `complete`/`completeExceptionally`.
4. **Does every path have completion?** Handle success, error, registration exceptions, timeouts, and cancellation.
5. **Is `null` meaningful?** Distinguish successful null from pending.
6. **Have races been considered?** First to settle wins; `complete`'s boolean must be checked if late data matters.
7. **Should callers only observe or be allowed to complete?** Consider returning `CompletionStage`, ownership, and wrappers.
8. **Are there heavy continuations?** Avoid blocking event loops; use async variants with managed executors.
9. **Is there a risk of `join` causing deadlock?** Never block the sole thread capable of completing the source.
10. **Which exception will callers receive?** Distinguish `CompletionException`, `ExecutionException`, and `CancellationException`.
11. **Do waiting timeout and task timeout differ?** Check whether the timeout merely stops waiting or truly stops the work.
12. **Are there side effects outside the Future?** Real transactions/idempotency are needed, not just first-wins.
13. **Which Java version are you targeting?** Java 8 for `completedFuture`/`complete`; Java 9+ adds factories/timeouts.
14. **Have you tested completion both before and after registration?** Both ready and pending branches must work properly.
15. **Have you tested null, failure, cancel, duplicate callbacks, and late responses?** These are the cases that commonly cause production bugs.

## 17. Self-Practice Questions and Answers

**1.** Does `CompletableFuture.completedFuture(42)` create a new thread?  
**Answer:** No. It creates an already-completed future with 42, needing no supplier execution.

**2.** Does `new CompletableFuture<String>()` start any work?  
**Answer:** Not yet. It only creates a pending promise; a producer/callback or execution mechanism is needed.

**3.** What does `complete("A")` followed by `complete("B")` yield?  
**Answer:** The future holds `"A"`; the first call returns `true` and the second returns `false` when run sequentially as shown.

**4.** Is `complete(null)` on `CompletableFuture<Void>` valid?  
**Answer:** Yes; it is a normal payload-free completion.

**5.** What does `completedFuture(null).getNow("fallback")` return?  
**Answer:** `null`, because the future is already completed. Fallback is only for pending futures.

**6.** Does `completeExceptionally(new IOException())` make `isDone() == true`?  
**Answer:** Yes. The future has ended exceptionally; `isCompletedExceptionally()==true`.

**7.** What exceptions do `join()` and `get()` throw if completed exceptionally with `IllegalArgumentException`?  
**Answer:** Typically `CompletionException` and `ExecutionException` respectively, wrapping the cause; `get` can also throw `InterruptedException` while waiting.

**8.** Does the `CompletableFuture.failedFuture` factory exist in Java 8?  
**Answer:** No. Use `new CompletableFuture<>()` + `completeExceptionally`; the factory debuted in Java 9.

**9.** If `promise.thenApply(...)` is created before `promise.complete(...)`, will it run?  
**Answer:** Yes; the continuation is triggered when the promise completes successfully.

**10.** Does `exceptionally` change the state of the failed source future?  
**Answer:** No. It creates a dependent stage receiving the fallback when the source fails.

**11.** Does `get(timeout,unit)` timing out cause the future itself to fail?  
**Answer:** No. It throws `TimeoutException` for that call; the future may complete later.

**12.** Since which Java version do `orTimeout` and `completeOnTimeout` exist?  
**Answer:** Java 9. They settle the future itself on timeout if unfinished, but do not automatically cancel underlying I/O.

**13.** Does `cancel(true)` guarantee interrupting the producer thread?  
**Answer:** Not with `CompletableFuture`; the interrupt flag has no effect in this implementation.

**14.** Should `CompletableFuture` be exposed to consumers that do not need completion rights?  
**Answer:** Usually consider returning `CompletionStage` to express intent. In Java 8, this is not an absolute permissions sandbox.

**15.** When two callbacks both call `complete`, can both return `true`?  
**Answer:** Not for two competing calls trying to settle the same initial future; only one pending→completed transition wins.

**16.** Why avoid `CompletableFuture.supplyAsync(() -> callbackWait())` just to sit waiting for a callback?  
**Answer:** It can tie up a waiting thread uselessly; wrapping the callback with a manual promise lets the stage complete when the event arrives.

**17.** If one callback completes the future and another callback arrives late, what should be done?  
**Answer:** Check that `complete(...)` returns `false` and handle the late arrival/cleanup per the SDK's rules; do not use `obtrudeValue` by default.

**18.** Is a non-async `whenComplete` guaranteed to run on a different thread from the one calling `complete`?  
**Answer:** No. It may run on the thread performing completion or the registering caller; use `whenCompleteAsync(..., executor)` if execution placement needs control.

## 18. Official API Documentation (Current)

Current Java SE documentation used to verify contracts. APIs added after Java 8 are marked in the text; legacy APIs are not needed to implement the core patterns:

- [`CompletableFuture` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `completedFuture`, `complete`, `completeExceptionally`, `join`, `getNow`, cancellation, policies for non-async actions, and `obtrudeValue`.
- [`CompletionStage` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html): `thenApply`, `thenCompose`, `handle`, `whenComplete`, `exceptionally`, and dependent stage rules.
- [`Future` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get`, timed get, cancellation, completion states, and memory consistency contracts.
- [`ExecutorService` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): scheduling/running tasks with lifecycle-managed executors.
- [`CompletionException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionException.html): representing failures when using `join` and completion stages.
- [`ExecutionException` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutionException.html): failures when calling `Future.get`.
