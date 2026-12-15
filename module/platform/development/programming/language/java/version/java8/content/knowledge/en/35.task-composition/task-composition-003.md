# applyToEither, acceptEither, and runAfterEither in CompletableFuture

In Java 8, `CompletableFuture` and the `CompletionStage` interface support composing multiple asynchronous tasks. The **`Either`** family of methods lets you create a follow-up step that depends on **either of two** source stages, unlike the `Both` family which waits for **both**. The three main methods in this lesson are:

- **`applyToEither(other, fn)`**: takes one `T` value from a source that completes normally, invokes `Function<T,U>` to **produce a value U**, and returns `CompletableFuture<U>`.
- **`acceptEither(other, action)`**: takes one `T` value from a source that completes normally, invokes `Consumer<T>` to **consume the value**, and returns `CompletableFuture<Void>`.
- **`runAfterEither(other, action)`**: triggers a `Runnable` when one of the two stages completes normally, **without receiving a source value**, and returns `CompletableFuture<Void>`.

All three have `...Async` overloads, including a variant taking an `Executor`. This lets programs build asynchronous pipelines, control which thread executes the next step, and express clearly when a step has completed.

**Important limitation:** *Either* does not mean "always take the first successful result and ignore an error from the other source". The official `CompletionStage` documentation states that **if a stage depends on either of two stages and one of them completes exceptionally, there is no guarantee whether the dependent stage completes normally or exceptionally**. Do not build production failover based on an assumption stronger than that contract. In addition, picking one result **does not automatically cancel** the remaining source task.

These APIs have existed since **Java 8** and **remain current in modern Java**. This lesson uses the current Oracle Java SE semantics, includes Java code using only Java 8 APIs that runs on JDK 17+, and separates newer utilities when mentioning them.

## 1. Visualizing an Either Pipeline

Two sources can run in parallel to produce information of the same type:

~~~java
CompletableFuture<String> cache = new CompletableFuture<>();
CompletableFuture<String> service = new CompletableFuture<>();

CompletableFuture<Integer> answer =
    cache.applyToEither(service, String::length);
~~~

This is **illustrative code**; it requires importing `java.util.concurrent.CompletableFuture`. `answer` will receive the string length from whichever source is selected under the completion rules, provided the Function runs normally.

~~~text
cache ----[value T]----\
                        +---- Function<T,U> ---> CompletableFuture<U>
service --[value T]----/
~~~

If both sources complete very close together, **there is no fixed priority for the left or the right**. Do not write logic that relies on variable names like `cache`/`service` or code order to predict the winner.

Three principles to keep distinct:

1. The two sources are independent stages in progress; `Either` only creates a **new dependent stage**.
2. The dependent stage completes when its **callback** completes successfully or when exceptional completion rules take effect.
3. The sources are not automatically cancelled after the dependent stage has a result.

Therefore, even when the response from cache is used, the service request may still be running, holding a network connection, or completing later.

## 2. Comparison Table of the Three APIs

| API | Callback | Reads source value? | Returns business data? | Output future type |
| --- | --- | --- | --- | --- |
| `applyToEither` | `Function<? super T,U>` | Yes | Yes, type `U` | `CompletableFuture<U>` |
| `acceptEither` | `Consumer<? super T>` | Yes | No | `CompletableFuture<Void>` |
| `runAfterEither` | `Runnable` | No | No | `CompletableFuture<Void>` |

**Selection rules:**

- Need to transform data into a new value, such as `String -> Integer` or `Response -> View` → **`applyToEither`**.
- Need to receive data to record metrics, send a notification, log, or update valid state → **`acceptEither`**.
- Only need to know "one stage completed normally", without reading the result → **`runAfterEither`**.

`Void` does not mean "the task has no completion signal". A `CompletableFuture<Void>` still indicates completion/error and can have `thenRun`/`whenComplete` attached. When it completes normally, `join()` returns `null`.

## 3. Signatures and Java 8 Generic Rules

Abbreviated signatures on `CompletableFuture<T>`:

~~~java
<U> CompletableFuture<U> applyToEither(
    CompletionStage<? extends T> other,
    Function<? super T,U> fn);

CompletableFuture<Void> acceptEither(
    CompletionStage<? extends T> other,
    Consumer<? super T> action);

CompletableFuture<Void> runAfterEither(
    CompletionStage<?> other,
    Runnable action);
~~~

These are **reference signatures**, not a standalone program. The interfaces live in `java.util.concurrent` and `java.util.function`.

**Reason for the generic difference:** `applyToEither` and `acceptEither` must pass a `T` value to the Function/Consumer, so the two sources need compatible data types. `runAfterEither` does not pass a value, so its overload takes `CompletionStage<?>`, allowing the two sources to have **different types**.

~~~java
CompletableFuture<Integer> count = new CompletableFuture<>();
CompletableFuture<String> ready = new CompletableFuture<>();

CompletableFuture<Void> flag =
    count.runAfterEither(
        ready, () -> System.out.println("one ready"));
~~~

Valid: Runnable does not need to know whether count is an Integer or ready is a String.

Conversely:

~~~java
// COUNTEREXAMPLE: Incompatible types.
// ready.applyToEither(count, String::length);
~~~

If two real APIs return different types but you want to race them together, normalize them first into a domain model or `CompletionStage<CommonType>` via type-safe `thenApply`. Do not use raw types and blind casts just to silence compiler errors.

## 4. applyToEither — Using One T Value to Produce U

Example where completion order is controlled by main, independent of the scheduler:

~~~java
CompletableFuture<String> primary = new CompletableFuture<>();
CompletableFuture<String> replica = new CompletableFuture<>();

CompletableFuture<String> transformed =
    primary.applyToEither(
        replica, value -> "chosen:" + value);

replica.complete("CACHE");
primary.complete("DB");

System.out.println(transformed.join());
// chosen:CACHE
~~~

`replica.complete("CACHE")` is called before `primary.complete("DB")`; the callback is non-Async so it may execute directly on the thread completing the source. This is a deterministic demonstration of **the source that completes normally first**. When two real requests run concurrently, which stage gets chosen is not guaranteed by declaration order.

### 4.1. Changing the Result Type

~~~java
CompletableFuture<String> first =
    CompletableFuture.completedFuture("java");

CompletableFuture<String> second = new CompletableFuture<>();

CompletableFuture<Integer> length =
    first.applyToEither(second, String::length);

// length.join() == 4
~~~

The input is String and the output is Integer. The new future has type `CompletableFuture<Integer>`, so a subsequent step can use `thenApply(n -> n * 2)` without casting.

### 4.2. The Function Can Fail

~~~java
CompletableFuture<String> source =
    CompletableFuture.completedFuture("bad");

CompletableFuture<String> other = new CompletableFuture<>();

CompletableFuture<Integer> invalid =
    source.applyToEither(other, value -> {
        throw new IllegalArgumentException("cannot map");
    });
~~~

`invalid.join()` will throw `CompletionException` with cause `IllegalArgumentException`. A source completing normally **does not** mean the Function you supply always succeeds.

### 4.3. Chaining a Pipeline Without Blocking

~~~java
CompletableFuture<Integer> finalLength =
    primary.applyToEither(replica, String::trim)
           .thenApply(String::length);
~~~

This is an illustration based on the two String futures at the top of the section. Do not call `join()` between steps if you still want an asynchronous pipeline; wait only when the caller truly needs the result or return the future outward.

If the next step also produces a `CompletionStage<U>`, use `thenCompose` to avoid `CompletableFuture<CompletableFuture<U>>`.

## 5. acceptEither — Receiving T, Running a Consumer, Returning Void

`acceptEither` fits when you need to process a payload without returning a downstream business value:

~~~java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();
AtomicReference<String> seen = new AtomicReference<>("none");

CompletableFuture<Void> accepted =
    a.acceptEither(b, text -> seen.set("accepted:" + text));

a.complete("A");
b.complete("B");

accepted.join();
System.out.println(seen.get()); // accepted:A
~~~

This is an illustrative snippet requiring `AtomicReference` to be imported. `accepted.join()` only returns `null` when the consumer finishes normally; it **does not return the string "A"**.

### 5.1. Important Side Effects Must Be Tracked

The consumer may write logs, update a screen, send a notification, save data, or publish a message. If the consumer itself throws an error, the future `accepted` completes exceptionally. Do not ignore `accepted` when the side effect matters.

~~~java
CompletableFuture<String> ready =
        CompletableFuture.completedFuture("data");

CompletableFuture<String> pending = new CompletableFuture<>();

CompletableFuture<Void> failedConsumer =
    ready.acceptEither(pending, text -> {
        throw new IllegalStateException("write failed");
    });
~~~

The source succeeded, **the Consumer failed**. You must handle exceptions on the dependent stage rather than assuming "a source was chosen so it must have been delivered".

### 5.2. The Source Value Is Not Retained in a Void Future

If downstream needs the source result, `applyToEither` is a better fit. Do not write a value into a shared field just for a later stage to read it without synchronization:

~~~java
CompletableFuture<String> chosen =
    a.applyToEither(b, text -> text);

// chosen holds the payload and can be chained with thenApply/thenCompose.
~~~

In this example `a` and `b` are two `CompletableFuture<String>` instances. Passing data through the future reduces shared mutable state and improves composability and testability.

### 5.3. One Consumer Does Not Make Two Upstreams Exactly-Once

If both source tasks **send an email or write to a database** before returning a result, having `acceptEither` consume only one response does not undo the other source's side effect. For non-idempotent operations, you need transactions, idempotency keys, and deduplication where the side effect happens.

## 6. runAfterEither — Running Only a Runnable, Receiving No Result

`runAfterEither` takes a zero-argument `Runnable` callback, suitable when only a completion signal is needed:

~~~java
CompletableFuture<Integer> numbers = new CompletableFuture<>();
CompletableFuture<String> statuses = new CompletableFuture<>();
AtomicInteger notifications = new AtomicInteger();

CompletableFuture<Void> notified =
    numbers.runAfterEither(
        statuses, () -> notifications.incrementAndGet());

statuses.complete("ready");
numbers.complete(7);

notified.join();
System.out.println(notifications.get()); // 1
~~~

This is an illustrative snippet. The two sources can have different types because Runnable does not read source data.

**Distinguish clearly:**

- `runAfterEither` does not wait for **both** sources to complete.
- It does not receive `Integer` or `String`, nor does it indicate which source won.
- It does not automatically cancel the other branch.
- It is not a handler that always runs regardless of error; if you want finally-style observation of a stage, use `whenComplete`.
- When Runnable throws an exception, the dependent future completes exceptionally.

If you need both sources to complete normally, use `runAfterBoth`. If you need to observe source A even on error, use `a.whenComplete((value,error) -> ...)`. If you need to collect the status of both even on error, model the result and orchestrate explicitly.

## 7. Async Overloads: Where the Callback Runs Is Not Where Sources Run

All three methods have three variants:

~~~java
applyToEither(other, fn)
applyToEitherAsync(other, fn)
applyToEitherAsync(other, fn, executor)

acceptEither(other, action)
acceptEitherAsync(other, action)
acceptEitherAsync(other, action, executor)

runAfterEither(other, action)
runAfterEitherAsync(other, action)
runAfterEitherAsync(other, action, executor)
~~~

These lines are **illustrative API names**, not standalone Java statements.

| Usage | Where does the callback run? |
| --- | --- |
| No Async suffix | May be run by the thread completing a source or a thread performing a related completion; no promise of a separate thread |
| Async without executor | Uses the stage's default asynchronous execution facility; standard `CompletableFuture` typically uses `ForkJoinPool.commonPool()` |
| Async with executor | Scheduled via the chosen `Executor`; suitable for isolating workloads and managing concurrency |

Example with a dedicated executor:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

try {
    CompletableFuture<String> fast =
        CompletableFuture.completedFuture("FAST");
    CompletableFuture<String> slow =
        new CompletableFuture<>();

    CompletableFuture<String> processed =
        fast.applyToEitherAsync(
            slow,
            text -> text.toLowerCase(Locale.ROOT),
            pool);

    System.out.println(processed.join()); // fast
} finally {
    pool.shutdown();
}
~~~

In this example, fast is already completed while slow is pending, so the callback is scheduled with fast's result. However, do **not** assume that an Async call always creates a new thread, or that two real competing tasks will finish in the order written in code.

### 7.1. Executor Must Be Chosen Based on Workload

A Function/Consumer/Runnable may perform blocking I/O. If you put all blocking I/O onto commonPool, you risk starving the shared pool. Create an executor with **concurrency limits, queue/rejection policy, and lifecycle** appropriate for DB/network work. `Executors.newFixedThreadPool` bounds worker count, but its queue in the standard implementation can grow large/unbounded; a busy service needs explicit backpressure.

An already-shut-down executor can reject Async callbacks and cause the dependent stage to complete exceptionally. That is a **continuation scheduling failure** even though the source completed normally. Do not create a new thread pool per request and forget to shut it down; typically manage executors at the application level.

### 7.2. Async Does Not Mean Non-Blocking I/O

`CompletableFuture.supplyAsync(() -> jdbcCall())` only moves the blocking call onto a worker; synchronous JDBC still **blocks the worker**. `applyToEitherAsync` only controls where the *continuation* runs, not the I/O nature of the sources.

From Java 21 onward, virtual threads are a current option for many kinds of blocking I/O, but they **do not change Either or exceptional completion semantics**; the sample code below uses only Java 8 APIs.

## 8. Exceptional Completion: The Most Important Trap

According to the `CompletionStage` contract, the *Either* calls are specified for the **normal completion path**; at the same time, the documentation states:

> If a dependent stage depends on either of two stages, and only one of the two stages completes exceptionally, there is no guarantee whether the dependent stage will complete normally or exceptionally.

This is a critical rule and remains in current Java SE documentation.

### 8.1. Scenarios to Distinguish

| State of the two sources | What can be concluded? |
| --- | --- |
| A completes normally; B incomplete | Callback can run with A; B is not cancelled |
| B completes normally; A incomplete | Callback can run with B; A is not cancelled |
| Both sources complete normally close together | No fixed guarantee which source is used |
| A exceptional; B later normal | **No general guarantee** whether the dependent stage takes B or ends exceptionally |
| A normal; B exceptional | Do not rely on an "ignore error" rule as a framework guarantee; observe the actual stage |
| Both exceptional | No normal value to pass to callback; dependent can fail, do not rely on exception priority order |
| Selected callback itself throws | Dependent stage completes exceptionally, even though source was normal |

**Mistake to avoid:**

~~~java
CompletableFuture<String> first =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("A down");
    });

CompletableFuture<String> second =
    CompletableFuture.supplyAsync(() -> "B works");

CompletableFuture<String> result =
    first.applyToEither(second, value -> value);

// DO NOT assert that result.join() is always "B works".
~~~

This is **illustrative code with non-deterministic outcome**, not a reliable output example. Failures can depend on timing, scheduling, and implementation. Adding `Thread.sleep` creates no new guarantee.

### 8.2. When the Callback Itself Throws

`applyToEither`, `acceptEither`, and `runAfterEither` can all fail because of the callback, even when a source succeeds. Calling `join()` on a failed future typically throws unchecked `CompletionException` wrapping the root cause. `get()` can throw checked `ExecutionException`; direct cancellation can manifest as `CancellationException`. Do not catch all errors and blindly return success without recording the cause.

### 8.3. `exceptionally` Is Not Retry

`exceptionally(error -> fallback)` can turn an exceptional completion of the **dependent stage** into a fallback value, but it **does not re-run the source** and does not pick a real success from the other source once the Either future has completed exceptionally. Evaluate fallbacks according to your domain.

~~~java
CompletableFuture<String> safe =
    chosen.exceptionally(error -> "unavailable");
~~~

In this illustrative snippet, `chosen` is a previously created `CompletableFuture<String>`. The value `"unavailable"` is a business fallback, **not evidence that a replica returned valid data**.

## 9. When You Need "First Successful": A Java 8 Helper with a Clear Contract

If the requirement is **"fail only when both sources fail; one failing source must not defeat the remaining source that will succeed"**, you need more explicit success/failure coordination than the Either family provides.

Simple pattern:

~~~java
static <T> CompletableFuture<T> firstSuccessful(
        CompletableFuture<T> left,
        CompletableFuture<T> right) {

    CompletableFuture<T> result = new CompletableFuture<>();
    AtomicInteger failures = new AtomicInteger();

    BiConsumer<T, Throwable> observe = (value, error) -> {
        if (error == null) {
            result.complete(value);
        } else if (failures.incrementAndGet() == 2) {
            result.completeExceptionally(error);
        }
    };

    left.whenComplete(observe);
    right.whenComplete(observe);
    return result;
}
~~~

This is a **standalone method to place inside a class**, not a built-in `firstSuccessful` API on `CompletableFuture`. Requires importing `AtomicInteger`, `BiConsumer`, and `CompletableFuture`.

- When one source completes **normally**, `result.complete(value)` is called. A `null` value is still a normal result.
- When a source fails, atomically increment the failure count, **without** marking result as failed if only one has failed.
- When **both fail**, the second observation calls `result.completeExceptionally(error)`.
- If two callbacks race, only one `complete`/`completeExceptionally` call wins the result state.
- If sources are already completed before registering callbacks, **observation order** differs from prior physical order; the helper guarantees **first observed success / fail only when both fail**, not real-time tracking down to the nanosecond.

Example:

~~~java
CompletableFuture<String> a = new CompletableFuture<>();
CompletableFuture<String> b = new CompletableFuture<>();

CompletableFuture<String> result = firstSuccessful(a, b);

a.completeExceptionally(
    new IllegalStateException("A down"));

System.out.println(result.isDone()); // false

b.complete("B ok");
System.out.println(result.join()); // B ok
~~~

This requirement **is not guaranteed by a single `applyToEither`**. In production, add timeouts, error aggregation, logging, and source control policies.

### 9.1. Limitations of the Helper

- If A fails and B **hangs forever**, result can also hang. Set timeouts at the I/O layer and for the overall race.
- If the sources hold data of different versions, "first success" is not necessarily the right result; verify freshness.
- If both sources produce side effects, the helper does not cancel or roll back work already done.
- If you want to preserve both errors, extend error storage; in the basic pattern, the cause when both fail is the second observed error.
- Keep the non-Async `whenComplete` callback short and non-blocking; if heavy work is needed, consider an Async stage / appropriate executor.
- Scaling to N sources requires a total-source count and clear success/error rules, not a naive boolean that ignores races.

### 9.2. Is Putting `exceptionally` Fallback Before Either a Solution?

~~~java
CompletableFuture<String> safeA =
    a.exceptionally(error -> "fallback-A");

CompletableFuture<String> safeB =
    b.exceptionally(error -> "fallback-B");

CompletableFuture<String> selected =
    safeA.applyToEither(safeB, value -> value);
~~~

This converts an **error** into a **normal value**. However, if A fails very quickly, `"fallback-A"` can beat B, which was about to return a genuine success. Use this only when the fallback **is considered a valid result for early selection**; do not call it a "first real success" guarantee.

## 10. Comparing with anyOf, allOf, and the Both Family

| API | Trigger / data | Result |
| --- | --- | --- |
| `applyToEither` | One of two sources normal, Function receives one T | Future U |
| `acceptEither` | One of two sources normal, Consumer receives one T | Future Void |
| `runAfterEither` | One of two sources normal, Runnable receives no T | Future Void |
| `thenCombine` | Both sources normal, BiFunction receives T and U | Future V |
| `thenAcceptBoth` | Both sources normal, BiConsumer receives T and U | Future Void |
| `runAfterBoth` | Both sources normal, Runnable receives no data | Future Void |
| `CompletableFuture.anyOf` | One future in the set completed, **including exceptional** | Future Object |
| `CompletableFuture.allOf` | All futures in the set completed | Future Void, does not collect a list of values |

### 10.1. `anyOf` Differs Clearly in Errors and Data Type

~~~java
CompletableFuture<Integer> fast = new CompletableFuture<>();
CompletableFuture<String> slow = new CompletableFuture<>();

CompletableFuture<Object> any =
    CompletableFuture.anyOf(fast, slow);

fast.complete(7);
slow.complete("late");

System.out.println(any.join()); // 7
~~~

`anyOf` allows futures of different types but returns `Object`; type safety is needed when reading. If the first source to complete does so with an exception, `anyOf` can complete exceptionally right away. It **has no contract** to "wait for a normal result".

### 10.2. `allOf` Does Not Return Source Values

~~~java
CompletableFuture<String> x =
    CompletableFuture.completedFuture("X");

CompletableFuture<String> y =
    CompletableFuture.completedFuture("Y");

CompletableFuture<Void> barrier =
    CompletableFuture.allOf(x, y);

barrier.join(); // Returns null when completed normally.
~~~

If you need a combined value, `x.thenCombine(y, (a,b) -> a+b)` expresses intent better. If you need errors and results from multiple sources, use `handle` to create an outcome model and coordinate.

## 11. Choosing for the Problem: Read One Replica or Wait for Both?

### 11.1. Two Services Returning the Same Response Type

~~~java
CompletableFuture<Response> primary =
    CompletableFuture.supplyAsync(
        () -> readFromPrimary(), ioExecutor);

CompletableFuture<Response> backup =
    CompletableFuture.supplyAsync(
        () -> readFromBackup(), ioExecutor);

CompletableFuture<View> view =
    primary.applyToEither(
        backup, response -> toView(response));
~~~

This is **pseudocode** (`Response`, `View`, and functions are supplied by the application). You must evaluate the failure policy. If one source can fail fast while the other may succeed, consider the firstSuccessful helper instead of misinterpreting `applyToEither`.

### 11.2. Security Checks Requiring Both Results

If two mandatory checks are required, `runAfterEither` is **wrong** because it only needs one normal stage; use `thenCombine`, `thenAcceptBoth`, or `runAfterBoth` depending on whether values are needed.

### 11.3. Events Needing Only a Single Signal

Two stages may return different types, while downstream only needs to know that one of them completed normally: `runAfterEither` fits. If downstream needs to know which source won and its payload, **tag the source inside type T** and use `acceptEither`/`applyToEither`, rather than guessing from thread names.

## 12. Null and Void in Either

A `CompletableFuture<String>` can complete **normally with null**:

~~~java
CompletableFuture<String> nullable =
    CompletableFuture.completedFuture(null);
CompletableFuture<String> pending =
    new CompletableFuture<>();

CompletableFuture<String> result =
    nullable.applyToEither(
        pending,
        s -> s == null ? "NULL" : s);

// result.join() is "NULL".
~~~

Here null is **not** an error or incomplete state. `acceptEither` can receive null, so the Consumer must check if null is unacceptable. `runAfterEither` does not read T, so it does not care whether the source value is null.

`Void` in `acceptEither`/`runAfterEither` represents the future of the action; `join() == null` is normal when the action succeeds. To check status before joining, use `isDone`/`isCompletedExceptionally` as needed rather than inferring from null.

## 13. Cancellation, Timeouts, and the Losing Branch

### 13.1. No Automatic Cancellation of the Remaining Source

Once the dependent stage completes, the two sources remain independent futures. A slow source may continue using CPU, DB connections, or network, or complete with an exception after you already have the desired result.

`CompletableFuture.cancel(true)` can complete the future itself with `CancellationException`. However, per `CompletableFuture`'s contract, the `mayInterruptIfRunning` parameter **does not control interruption of the computation**. Thus it is **unlikely to stop real I/O** or roll back an already-sent request. Stopping a source requires cooperative cancellation/timeout APIs on the client/driver and proper side-effect management.

### 13.2. Wait Timeout Is Not Task Timeout

Java 8 has `get(timeout, TimeUnit.SECONDS)`:

~~~java
try {
    String response = result.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller will wait no longer.
}
~~~

This is an illustrative snippet requiring `result` to be a String future, and the enclosing method must handle or declare `InterruptedException` and `ExecutionException`. `get(timeout)` **only limits how long the caller waits**; it does not cancel the two sources.

Starting in **Java 9**, `orTimeout` and `completeOnTimeout` exist, but those two methods affect the **future's state** on expiration and do not promise to stop the underlying task. Do not include them in code claiming to use only Java 8 APIs.

### 13.3. A Selected Future Does Not Guarantee Exactly-Once in Distributed Systems

If both sources **write an order** or **transfer money**, picking one response does not prevent the other source from completing its side effect. With hedged requests for idempotent reads, control latency, quota, and load; for write operations, you need explicit idempotency keys and transaction/outbox policies.

## 14. Shared Mutable State, Happens-Before, and Deadlock

`CompletableFuture` protects its own completion state; `CompletionStage` defines happens-before relationships between stage submission and dependent stage execution per its contract. However, it **does not make a shared `ArrayList` or `counter++` thread-safe**.

~~~java
int[] counter = {0};

CompletableFuture<Void> one =
    CompletableFuture.runAsync(() -> counter[0]++);

CompletableFuture<Void> two =
    CompletableFuture.runAsync(() -> counter[0]++);

CompletableFuture.allOf(one, two).join();
~~~

This is a **counterexample**. Both tasks can read the same counter and overwrite each other, losing increments.

Instead:

~~~java
AtomicInteger counter = new AtomicInteger();

CompletableFuture<Void> one =
    CompletableFuture.runAsync(() -> counter.incrementAndGet());

CompletableFuture<Void> two =
    CompletableFuture.runAsync(() -> counter.incrementAndGet());

CompletableFuture.allOf(one, two).join();
// counter.get() == 2 if there are no other writers.
~~~

In `acceptEither` and `runAfterEither`, callbacks must also respect thread safety of any written resource. For a local variable updated only by a callback, consider returning the result via the future instead of creating shared state.

### Avoid Blocking a Pool by Waiting on a Task in the Same Pool

~~~java
// COUNTEREXAMPLE — do not run verbatim:
ExecutorService single = Executors.newSingleThreadExecutor();

CompletableFuture<String> outer =
    CompletableFuture.supplyAsync(() -> {
        CompletableFuture<String> inner =
            CompletableFuture.supplyAsync(
                () -> "inner", single);
        return inner.join();
    }, single);
~~~

Outer holds the only worker while waiting for inner, which needs that same worker, so it can deadlock. Use `thenCompose` or structure dependencies without blocking. An Either method **does not fix** a wait cycle on a small executor.

## 15. Complete Java Program and Deterministic Output

Save the program as **`EitherStageDemo.java`**. The program uses Java 8 APIs and compiles on JDK 17+. It explicitly calls `complete` in order inside main, without sleep or assumptions about thread speed. The `applyToEitherAsync` part uses a dedicated executor and one already-completed source, yielding reproducible output.

~~~java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.BiConsumer;

public class EitherStageDemo {

    static <T> CompletableFuture<T> firstSuccessful(
            CompletableFuture<T> left,
            CompletableFuture<T> right) {
        CompletableFuture<T> result = new CompletableFuture<>();
        AtomicInteger failures = new AtomicInteger();

        BiConsumer<T, Throwable> observer = (value, error) -> {
            if (error == null) {
                result.complete(value);
            } else if (failures.incrementAndGet() == 2) {
                result.completeExceptionally(error);
            }
        };

        left.whenComplete(observer);
        right.whenComplete(observer);
        return result;
    }

    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            // 1. applyToEither: transform T into U.
            CompletableFuture<String> primary =
                    new CompletableFuture<>();
            CompletableFuture<String> replica =
                    new CompletableFuture<>();

            CompletableFuture<String> applied =
                    primary.applyToEither(
                        replica,
                        s -> "chosen:"
                            + s.toUpperCase(Locale.ROOT));

            replica.complete("cache");
            primary.complete("db");

            System.out.println("apply=" + applied.join());
            System.out.println("sources="
                    + primary.join() + "/" + replica.join());

            // 2. acceptEither: Consumer<T>, returns Void.
            CompletableFuture<String> a =
                    new CompletableFuture<>();
            CompletableFuture<String> b =
                    new CompletableFuture<>();
            AtomicReference<String> seen =
                    new AtomicReference<>("none");

            CompletableFuture<Void> accepted =
                    a.acceptEither(
                        b, s -> seen.set("received:" + s));

            a.complete("A");
            b.complete("B");

            System.out.println("acceptNull="
                    + (accepted.join() == null));
            System.out.println("acceptSeen=" + seen.get());

            // 3. runAfterEither: sources have different types.
            CompletableFuture<Integer> countStage =
                    new CompletableFuture<>();
            CompletableFuture<String> statusStage =
                    new CompletableFuture<>();
            AtomicInteger runs = new AtomicInteger();

            CompletableFuture<Void> ran =
                    countStage.runAfterEither(
                        statusStage, () -> runs.incrementAndGet());

            statusStage.complete("ready");
            countStage.complete(7);

            System.out.println("runNull=" + (ran.join() == null));
            System.out.println("runCount=" + runs.get());

            // 4. Async: callback runs via executor.
            CompletableFuture<String> fast =
                    CompletableFuture.completedFuture("FAST");
            CompletableFuture<String> pending =
                    new CompletableFuture<>();

            CompletableFuture<String> async =
                    fast.applyToEitherAsync(
                        pending,
                        s -> s.toLowerCase(Locale.ROOT),
                        executor);

            System.out.println("async=" + async.join());
            pending.complete("LATE");

            // 5. Null is a valid normal result.
            CompletableFuture<String> nullable =
                    CompletableFuture.completedFuture(null);
            CompletableFuture<String> never =
                    new CompletableFuture<>();

            System.out.println("nullResult="
                    + nullable.applyToEither(
                        never,
                        s -> s == null ? "NULL" : s).join());

            // 6. Custom first-success: one source failing
            // does not yet fail the result.
            CompletableFuture<String> fail =
                    new CompletableFuture<>();
            CompletableFuture<String> healthy =
                    new CompletableFuture<>();
            CompletableFuture<String> robust =
                    firstSuccessful(fail, healthy);

            fail.completeExceptionally(
                new IllegalStateException("down"));

            System.out.println("robustWaiting="
                    + !robust.isDone());

            healthy.complete("RECOVERED");
            System.out.println("robust=" + robust.join());

            // 7. When both fail, helper reports the second error.
            CompletableFuture<String> failA =
                    new CompletableFuture<>();
            CompletableFuture<String> failB =
                    new CompletableFuture<>();
            CompletableFuture<String> bothFailed =
                    firstSuccessful(failA, failB);

            failA.completeExceptionally(
                new IllegalStateException("A down"));
            failB.completeExceptionally(
                new IllegalArgumentException("B down"));

            System.out.println("bothFailed="
                    + bothFailed.isCompletedExceptionally());

            try {
                bothFailed.join();
            } catch (CompletionException ex) {
                System.out.println("failureCause="
                    + ex.getCause().getClass().getSimpleName());
            }

            // 8. anyOf does not require the same type.
            CompletableFuture<Integer> firstAny =
                    new CompletableFuture<>();
            CompletableFuture<String> secondAny =
                    new CompletableFuture<>();
            CompletableFuture<Object> any =
                    CompletableFuture.anyOf(firstAny, secondAny);

            firstAny.complete(7);
            secondAny.complete("late");
            System.out.println("anyResult=" + any.join());

            // 9. thenCombine needs both results.
            CompletableFuture<String> x =
                    CompletableFuture.completedFuture("X");
            CompletableFuture<String> y =
                    CompletableFuture.completedFuture("Y");

            System.out.println("bothCombined="
                    + x.thenCombine(y, (l, r) -> l + r).join());

            // 10. Consumer itself throws an error.
            CompletableFuture<String> ready =
                    CompletableFuture.completedFuture("ok");
            CompletableFuture<String> waiting =
                    new CompletableFuture<>();

            CompletableFuture<Void> bad =
                    ready.acceptEither(waiting, value -> {
                        throw new IllegalArgumentException(
                            "consumer failed");
                    });

            try {
                bad.join();
            } catch (CompletionException ex) {
                System.out.println("consumerError="
                    + ex.getCause().getClass().getSimpleName());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 EitherStageDemo.java
java EitherStageDemo
~~~

**Expected output:**

~~~text
apply=chosen:CACHE
sources=db/cache
acceptNull=true
acceptSeen=received:A
runNull=true
runCount=1
async=fast
nullResult=NULL
robustWaiting=true
robust=RECOVERED
bothFailed=true
failureCause=IllegalArgumentException
anyResult=7
bothCombined=XY
consumerError=IllegalArgumentException
~~~

### Why the Output Is Deterministic

1. `replica.complete("cache")` occurs before `primary.complete("db")` on main; the apply result is `chosen:CACHE`.
2. The primary source still completes, so `sources=db/cache` proves the Either stage does not cancel the other branch.
3. A completes before B; `acceptEither`'s Consumer writes `received:A`. The future returns Void, so `acceptNull=true`.
4. `runAfterEither` on Integer/String triggers Runnable when status completes. The counter increments once; `ran.join()` returns null normally.
5. `fast` is already completed while `pending` is not; the Async variant runs the callback via executor to convert `FAST` to `fast`.
6. One source completes normally with null; the Function checks for null and returns `NULL`.
7. The `firstSuccessful` helper sees one exception so it stays pending; after healthy succeeds, it returns `RECOVERED`.
8. With two errors completed sequentially by main, the helper captures the cause from the second error `IllegalArgumentException`. **This is the helper's policy**, not an error ordering promised by the built-in Either family.
9. `anyOf` returns Integer 7 as Object; `thenCombine` returns `XY` because it receives both strings.
10. `acceptEither`'s Consumer throws IllegalArgumentException; the error is inside the dependent future's CompletionException.

The example uses `try/finally` to shut down the executor and only prints results once required completions have occurred. It **does not create a race relying on `Thread.sleep`** and intentionally makes no claims about the output of directly using `applyToEither` when one source is exceptional and the other is normal.

## 16. Common Mistakes

1. **Treating `applyToEither` as unconditionally "first successful".** When one source is exceptional, the documentation does not guarantee the dependent completes normally; use a helper with an explicit policy if needed.
2. **Using `acceptEither` and expecting the Future to return T.** It returns `Void`; to keep T/U, use `applyToEither`.
3. **Using `runAfterEither` to read which source won.** Runnable does not receive T; tag the payload and use Consumer/Function.
4. **Using `runAfterEither` when both must finish.** Use `runAfterBoth` or `thenCombine`.
5. **Passing two sources of different types to `applyToEither`.** They need compatible T; `runAfterEither` takes `CompletionStage<?>`.
6. **Assuming the left side always wins.** There is no priority in a race; test against actual outcomes and business constraints.
7. **Using `Thread.sleep` to "control" completion order.** Sleep creates no guarantee; create incomplete futures and call `complete` deterministically in unit tests.
8. **Thinking the Async suffix creates a new thread every time.** It uses a facility/executor; it can be a shared pool with its own policy.
9. **Blocking an executor by calling `join` on a task in the same small executor.** Can cause starvation/deadlock; use non-blocking composition.
10. **Ignoring the future returned by Consumer/Runnable.** Callbacks can fail; monitor results/exceptions.
11. **Treating `anyOf` as "first success".** It can complete exceptionally right away from a failing source.
12. **Thinking `allOf` automatically returns a list of results.** It returns a Void Future; combine or read each result after a successful barrier.
13. **Believing the losing source auto-cancels.** It does not; manage I/O timeouts/cancellation and resources.
14. **Believing `cancel(true)` guarantees interrupting the task.** With CompletableFuture, the boolean does not control interruption; cancellation is typically observed as `CancellationException`.
15. **Duplicating non-idempotent side effects.** Both requests can still execute their work even if only one response is used; use transactions/idempotency.
16. **Confusing null with incomplete.** A future can complete normally with null; handle per domain rules.
17. **Abusing commonPool for blocking I/O.** Separate executors and apply concurrency limits/backpressure.
18. **No timeout.** If one source fails and the other hangs, a first-success helper can wait forever; caller timeouts do not stop I/O automatically.
19. **Unsynchronized shared mutable state.** CompletableFuture's thread safety does not protect your `HashMap`/`ArrayList`/counter.
20. **Using hedging on versioned data.** Fastest is not always freshest/most accurate; if quorum/freshness is needed, coordinate sufficient data or verify further.

## 17. Design and Testing Checklist

- Have you clarified whether the business requires **Either**, **Both**, **anyOf**, or **first successful**?
- Do the two sources of `applyToEither` and `acceptEither` have compatible T types?
- Does the callback after a source completes need T? Does it produce U or only perform a side effect?
- Is it clear that `CompletableFuture<Void>` is a completion future, not a future holding T?
- Have you tested A normal before B, B normal before A, and both normal nearly simultaneously?
- Have you tested one source exceptional then the other normal, and both exceptional per your actual policy?
- Have you handled cases where the continuation's Function/Consumer/Runnable itself throws?
- Are `join/get` used properly at boundaries where the caller needs results, rather than arbitrarily blocking mid-pipeline?
- Have you chosen an appropriate executor for heavy or blocking callbacks and managed lifecycle/rejection?
- When true first-success is needed, does the helper bound wait time, observe errors, and avoid losing critical errors?
- How are the remaining source tasks resolved/cancelled after a winner? Does cancellation actually abort I/O?
- Are the data returned by both sources semantically equivalent and fresh?
- Are duplicate side effects prevented with idempotency keys?
- Have you tested a source completing normally with null, since null is not an exceptional signal?
- Are thread-safe counters/collections used in callbacks, avoiding concurrent writes to the same mutable buffer?
- Do you remember that `orTimeout` and `completeOnTimeout` belong to Java 9+, while the Either family exists since Java 8?
- Do tests verify output deterministically using manually completed futures in controlled order rather than thread names or sleep?

**Conclusion:** `applyToEither` **transforms the result from one of two sources**, `acceptEither` **consumes the result from one of two sources**, and `runAfterEither` **runs an action without needing source data**. They are useful task-composition tools, but not a complete primitive for "first-success failover" in the presence of exceptions. Correctness depends on exceptional completion contracts, executor choices, side-effect semantics, timeouts, and managing the losing branch. These principles remain applicable in modern Java.

## Official Documentation

- [Oracle Java SE 26 — CompletionStage: Either/Both, exceptional completion, and memory consistency](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [Oracle Java SE 26 — CompletableFuture: applyToEither, acceptEither, runAfterEither, Async, anyOf, allOf, cancel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 26 — ExecutorService: executor lifecycle and resource management](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 26 — ForkJoinPool and commonPool](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Oracle Java SE 26 — Function/Consumer/BiConsumer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/package-summary.html)
