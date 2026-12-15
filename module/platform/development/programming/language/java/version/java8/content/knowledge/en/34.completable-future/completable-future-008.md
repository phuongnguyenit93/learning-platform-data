# complete, completeExceptionally, and Completion Races in CompletableFuture

> **Module:** Java 8 — CompletableFuture. This article focuses on **actively completing a `CompletableFuture`** via `complete` or `completeExceptionally`, how multiple threads **race to establish the result**, consequences for dependent stages, exceptions, cancellation, background tasks, and testing. All primary APIs exist since Java 8 and remain the current mechanism of `java.util.concurrent.CompletableFuture`.

## 1. Core Mindset: Who Decides the Final Result?

`CompletableFuture<T>` is an object with two roles:

- **`Future<T>`:** represents a result that other code can wait on and read.
- **`CompletionStage<T>`:** allows building pipelines like `thenApply`, `thenCompose`, `handle`, `whenComplete`, or `exceptionally` to react when the result is ready.

A `CompletableFuture` can be completed by:

1. A task launched via `supplyAsync` or `runAsync`.
2. An external thread/logic calling `complete(value)`.
3. An external thread/logic calling `completeExceptionally(error)`.
4. An operation such as `cancel(...)`.
5. The outcome of a dependent stage when that stage's action finishes.

**Fundamental rule:** Among ordinary completion operations racing on **the same `CompletableFuture`**, **only the first completion operation is accepted**. Later completion attempts return `false` and **do not overwrite the established result**.

~~~text
                 Uncompleted CompletableFuture<T>
                                |
               +---------------+-----------------+
               |               |                 |
        complete(value)   completeExceptionally  cancel(...)
               |               |                 |
         value T/null       Throwable          cancellation
               |               |                 |
               +---------------+-----------------+
                                |
                       completed state
                    (single normal outcome)
                                |
                    late completion attempt
                          returns false
~~~

The diagram illustrates common completion paths; `obtrudeValue` and `obtrudeException` are **special override mechanisms**, discussed separately because they do not follow the immutable-outcome rule of normal `complete` calls.

### 1.1. Completing does not mean starting execution

`CompletableFuture<String> future = new CompletableFuture<>()` creates a future **with no result yet**, without running any task itself. By contrast, `CompletableFuture.supplyAsync(supplier)` creates a future bound to an asynchronous task.

~~~java
CompletableFuture<String> pending = new CompletableFuture<>();

// No async code ran solely from the constructor.
boolean success = pending.complete("READY");

// success == true; pending.join() returns "READY".
~~~

This is an **illustrative snippet** requiring `import java.util.concurrent.CompletableFuture;`.

A `CompletableFuture` does not have to be computed by a background CPU task. It can also act as a **promise resolved by a callback, network event, message bus, or another thread**.

### 1.2. Completion is winning a race once, not an arbitrary value setter

Once a future completes normally or exceptionally, subsequent `complete(value)` and `completeExceptionally(error)` calls return `false`. Think of them as **try to complete if still vacant**, not a setter like `AtomicReference.set`.

Safe pattern:

~~~java
boolean won = future.complete(result);
if (won) {
    // This call established the future's result.
} else {
    // The future was already completed earlier by another source.
}
~~~

This is an **illustrative snippet** with `future` and `result` already present. The boolean from `complete` describes **whether the call transitioned the future into completed state**, not the boolean value of `result` itself.

## 2. `complete(T value)`: Completing with Success

Java 8 signature:

~~~java
public boolean complete(T value)
~~~

Meaning:

- If the future is still uncompleted: transitions to **normal completion** with `value`, returns `true`.
- If the future has already completed: does not replace the result, returns `false`.
- `value` may be `null` if `T` is a reference type; `CompletableFuture<Void>` routinely uses `complete(null)` as a completion signal.
- A normally completed future causes `join()`/`get()` to return the settled value (or null).
- Eligible dependent stages can be triggered once completion occurs.

Example:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

boolean first = result.complete("OK");
boolean second = result.complete("LATE");

System.out.println(first);        // true
System.out.println(second);       // false
System.out.println(result.join()); // OK
~~~

This is an illustrative Java 8 snippet. The second call does not throw an exception just because the future is already completed; it returns `false`.

### 2.1. `complete(null)` is valid

~~~java
CompletableFuture<String> nullable = new CompletableFuture<>();

nullable.complete(null);

System.out.println(nullable.isDone());   // true
System.out.println(nullable.join() == null); // true
~~~

**Never** use `join() == null` as a signal of “no data yet”: a future can complete normally with null. To check completion state, use `isDone()`; to represent a semantically meaningful empty result, define an explicit contract such as `Optional<T>`.

For a promise signaling only that a task finished:

~~~java
CompletableFuture<Void> signal = new CompletableFuture<>();

// When the actual work completes successfully:
signal.complete(null);
~~~

This snippet illustrates a **completion signal** with no computed value to return.

### 2.2. Do not confuse `complete` with `completedFuture`

~~~java
CompletableFuture<String> a = new CompletableFuture<>();
a.complete("DONE");

CompletableFuture<String> b =
        CompletableFuture.completedFuture("DONE");
~~~

Both allow reading `"DONE"` immediately. Differences:

- `new CompletableFuture<>()` lets you hold a pending future so a callback/logic can actively call `complete` later.
- `completedFuture(value)` creates an **already-completed `CompletableFuture`** at construction time; suitable when the result is already known.
- Calling `b.complete("OTHER")` does not change `b`'s result; it returns `false`.

Do not create a pending future and immediately complete it just to replace `completedFuture` when the simple goal is holding an already-known value.

### 2.3. `isDone` does not mean success

`isDone()` returns `true` when the future finishes in any valid way: normal, exception, or cancellation.

~~~java
CompletableFuture<Integer> future = new CompletableFuture<>();

future.complete(42);

boolean done = future.isDone(); // true
boolean failed = future.isCompletedExceptionally(); // false
boolean cancelled = future.isCancelled(); // false
~~~

If you only need to know whether the future's outcome has been decided, use `isDone()`. If you need to distinguish success/exception/cancel, inspect multiple states or handle them through an appropriate pipeline.

## 3. `completeExceptionally(Throwable ex)`: Completing with an Error

Signature:

~~~java
public boolean completeExceptionally(Throwable ex)
~~~

It attempts to complete the future in **exceptional completion** state:

- While pending: stores error `ex`, returns `true`.
- Once completed: returns `false` and **does not alter the prior result**.
- `ex` **must not be null**; `completeExceptionally(null)` throws `NullPointerException`.
- The error propagates through dependent pipelines per the `CompletionStage` contract unless a subsequent stage handles and recovers it.

Example:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

boolean first = result.completeExceptionally(
        new IllegalStateException("backend unavailable"));

boolean second = result.complete("TOO_LATE");

// first == true
// second == false
// result.isDone() == true
// result.isCompletedExceptionally() == true
~~~

This is an **illustrative snippet**. Calling `completeExceptionally` does not immediately throw `IllegalStateException` at the call site; it **marks the future as completed with an error**. The error surfaces when consumers call `get`/`join` or via dependent stages.

### 3.1. Reverse order: normal wins, exception loses

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

boolean normalWon = result.complete("SUCCESS");
boolean errorWon = result.completeExceptionally(
        new IllegalStateException("late error"));

// normalWon == true
// errorWon == false
// result.join().equals("SUCCESS") == true
~~~

A late error does not magically turn into the future's error state. **However**, a late error from a task or data source may still need logging, metrics, or business handling—you cannot rely solely on the future to ensure every external error is recorded.

### 3.2. Why is `completeExceptionally(null)` unlike `complete(null)`?

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

future.complete(null); // Valid, completes normally.

// Counter-example on another future:
// future2.completeExceptionally(null); // Throws NullPointerException.
~~~

`complete(null)` is success with a null payload. `completeExceptionally(null)` has no valid throwable to represent failure and is rejected; an uncompleted future does not accept a null error.

### 3.3. Choosing a sensible `Throwable`

Although the signature accepts `Throwable`, in practice use an exception describing the cause, such as `TimeoutException`, `IOException` (when passed across appropriate boundaries), `IllegalStateException`, or a domain custom exception. Do not fail with a meaningless object just to mark failure.

For public APIs, determine which errors can occur, whether callers can retry, whether causes must be preserved, and whether normal completion carrying a `Result<T,Error>` object expresses the domain better.

## 4. How Do Errors Surface When Reading a Future?

An exceptionally completed `CompletableFuture` can be read with `get()` or `join()`, yet **their outer exception types differ**:

| Read method | Result when completed normally | Result when exceptional |
| --- | --- | --- |
| `join()` | Returns `T` or null | Typically throws `CompletionException` wrapping cause; cancellation throws `CancellationException` |
| `get()` | Returns `T` or null | Throws `ExecutionException` with root cause; has checked `InterruptedException` |
| `get(timeout, unit)` | Waits up to deadline | Besides `get`'s exceptions, may throw `TimeoutException` if wait expires |
| `getNow(fallback)` | Returns value if completed | Returns fallback while pending; can throw exception if failed |
| `handle(...)` | Function receives value + null error | Function receives null value + Throwable, can convert to another value |
| `exceptionally(...)` | Recovery does not run | Runs recovery when exceptional and can return a replacement value |

`join` handling example:

~~~java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(new IllegalStateException("boom"));

try {
    failed.join();
} catch (CompletionException ex) {
    Throwable root = ex.getCause();
    System.out.println(root.getClass().getSimpleName());
    // IllegalStateException
}
~~~

This is an **illustrative snippet** requiring `import CompletionException`. When the underlying error is already a `CompletionException`, the wrapping mechanism may preserve that wrapper; do not write code assuming strictly one wrapper layer across every error source.

`get` handling example:

~~~java
try {
    failed.get();
} catch (ExecutionException ex) {
    Throwable root = ex.getCause();
    // Handle the cause.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Propagate interruption state to caller.
}
~~~

This is an illustrative snippet. `get` has checked interruption; restore the interrupt flag if exiting the method rather than swallowing it silently.

### 4.1. Do not add `get()` just to inspect errors inside a pipeline

If logic needs to continue with asynchronous transformations, combinators like `handle` or `exceptionally` are usually clearer than calling `join()` on an executor thread and causing blocking.

~~~java
CompletableFuture<String> recovery = failed.exceptionally(
        ex -> "FALLBACK");

String usable = recovery.join();
// FALLBACK
~~~

**Very important point:** `recovery` is a **new dependent stage** completing normally. `failed` remains exceptionally completed; `exceptionally` **does not alter the source future's result**.

## 5. Propagating Results to Dependent Stages

One of the strongest reasons to use `CompletableFuture` is being able to register processing steps before or after completion.

### 5.1. Stage registered before completion

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> length =
        source.thenApply(String::length);

source.complete("DONE");

System.out.println(length.join()); // 4
~~~

`length` will yield 4 when `source` completes normally. In this example `String::length` throws no errors.

### 5.2. Stage registered after completion

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("DONE");

CompletableFuture<Integer> length =
        source.thenApply(String::length);

System.out.println(length.join()); // 4
~~~

A stage created after the future already has a result still works; the completion event is not lost like a callback listener registered too late. **You do not need to poll `isDone()` to decide whether to register** in normal pipelines.

### 5.3. Source failure skips `thenApply` transformation logic

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> derived =
        source.thenApply(String::length);

source.completeExceptionally(
        new IllegalStateException("source failed"));

// String::length is NOT invoked on a failed outcome.
// derived also completes exceptionally per contract.
~~~

If a recovery path is needed, attach `exceptionally`, `handle`, or `whenComplete` in their proper roles.

### 5.4. `exceptionally`: error path only

~~~java
CompletableFuture<String> recovered =
        source.exceptionally(ex -> "DEFAULT");

// recovered can complete normally with "DEFAULT".
~~~

This illustrative snippet continues the failed-source example. When `source` succeeds, `exceptionally` passes the normal value through without calling recovery. When `source` fails, the recovery function receives the `Throwable` and returns a replacement `T`.

### 5.5. `handle`: handling both success and error

~~~java
CompletableFuture<String> classification = source.handle(
        (value, error) -> error == null ? "SUCCESS" : "ERROR");
~~~

In this example, `classification` completes normally as `"ERROR"` if the source fails, provided the action throws no exception. The existence of `classification` does not change `source`'s state.

**Do not assume `error == null` always implies a success result with a non-null value.** A future can complete normally with `null`. In that case, `handle((value,error))` receives both parameters as `null`.

### 5.6. `whenComplete`: observation, not the primary choice for recovery

~~~java
CompletableFuture<String> observed = source.whenComplete(
        (value, error) -> {
            if (error != null) {
                // Record failure metric or log.
            }
        });
~~~

`whenComplete` is typically used to observe results or release resources. If the action throws no error, the dependent stage preserves the source's completion. It **does not turn exceptional into success**. To turn a failed future into a replacement value, use `exceptionally` or `handle`.

If the `whenComplete` callback itself throws an error, the dependent stage may become exceptional; when the source was already failed, the source cause follows specific precedence rules. Minimize complex side effects or throwing callbacks inside observers.

## 6. Completion Races Between Threads: What Is Guaranteed?

This is the centerpiece of the article. Suppose two independent parties both try to settle **one `CompletableFuture`**:

- Thread A calls `future.complete(value)`.
- Thread B calls `future.completeExceptionally(error)`.

The two calls may happen nearly simultaneously. **There is no guarantee Thread A or Thread B must win**. However, the API guarantees the future's completion state is successfully set only once by ordinary completion operations.

### 6.1. Boolean return values indicate the winner

~~~java
CompletableFuture<String> f = new CompletableFuture<>();

// Two threads racing:
boolean wonA = f.complete("OK");
boolean wonB = f.completeExceptionally(
        new IllegalArgumentException("FAILED"));

// When exactly these two operations contend on an uncompleted future
// and both finish executing, exactly one boolean will be true.
~~~

This is a **concurrency logic illustration**, not an independent two-thread program. Do not hardcode expected values for `wonA` and `wonB` in a real test: ordering depends on scheduling.

When truly racing concurrently:

- If A wins: `f.join()` returns `"OK"`, and B gets `false`.
- If B wins: `f.join()` throws `CompletionException`, and A gets `false`.
- `f.isDone()` is `true` once both operations finish.
- There is no intermediate state where the future succeeds and is then overwritten by an ordinary `completeExceptionally`.

### 6.2. Races are nondeterministic; tests must check invariants

Do not write tests like:

~~~java
// Wrong for concurrency testing:
// assertEquals("OK", f.join()); // Assumes thread A always wins.
~~~

This illustrative line can legitimately fail if B wins. Instead, assert invariants:

1. Exactly **one** completion call returns `true` among the contenders.
2. The future has completed.
3. The future's value or error **matches the winning call**.
4. The losing call **did not alter the settled result**.
5. No shared mutable data suffered races outside the future itself.

### 6.3. Using `CountDownLatch` to create real contention

The full version appears in the final program. Principle:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Runnable contender = () -> {
    ready.countDown();
    try {
        start.await();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return;
    }
    // Attempt complete or completeExceptionally here.
};
~~~

This is an **illustrative code snippet** requiring `CountDownLatch`, `InterruptedException` from `java.lang`, and relevant `java.util.concurrent` imports. The test waits for both threads to be ready and then opens the `start` gate, increasing contention probability without **forcing one thread to win**.

In test code, also await `Future.get()` or thread `join` of the contending threads before reading aggregate results; otherwise the winner counter may not have finished updating.

### 6.4. Atomicity guarantees only `CompletableFuture` completion, not external business actions

Suppose before calling `complete`, each contender already:

- Sent a confirmation email.
- Inserted a DB record.
- Charged a payment system.

Even though only one `complete` returns `true`, **prior side effects may still have occurred on both threads**. `CompletableFuture` does not provide transactions, locks, exactly-once delivery, or idempotency for external side effects.

To ensure a business action executes only once, design separate mechanisms such as:

- Idempotency keys at the receiving service.
- Unique constraints/transactions in the DB.
- Atomic state machines or winner-arbitration mechanisms **before side effects**.
- Clearly separating “attempting to settle the promise” from “mutating external data.”

**Only one completion winning does not mean only one task ran.**

## 7. Racing Against an Already-Running `supplyAsync` Task

A scenario particularly easy to misunderstand:

~~~java
CompletableFuture<String> f =
        CompletableFuture.supplyAsync(() -> performWork());

// While the supplier is still running:
boolean won = f.complete("MANUAL");
~~~

This is an **illustrative snippet**, assuming `performWork()` and `CompletableFuture` import exist. When `complete("MANUAL")` wins, it locks in the result consumers see. However, that operation **is not a cancellation of the running supplier task**.

When the supplier later returns `"WORKER_RESULT"`, it tries to complete the same `CompletableFuture`, yet the value is already settled; the supplier's completion does not overwrite `"MANUAL"`.

### 7.1. The task may still execute side effects

Suppose the supplier sends a request, updates state, or writes a file. If manually completed before the supplier finishes:

- `f.join()` may return the manual value.
- The supplier may keep running until it finishes on its own.
- Side effects inside the supplier may still occur.
- A later exception inside the supplier may not become `f`'s exception if the future already completed with another value.

Therefore, do not use `complete(...)` to “kill” a heavy task, prevent duplicate requests, or abort I/O. Managing the source task's lifecycle/cancellation is **a separate problem**.

### 7.2. `completeExceptionally` also does not automatically stop the supplier

~~~java
CompletableFuture<String> f =
        CompletableFuture.supplyAsync(() -> performWork());

boolean accepted = f.completeExceptionally(
        new TimeoutException("service timeout"));
~~~

This is an **illustrative snippet** requiring `TimeoutException` and `performWork()`. The future may report an early error to callers, yet the supplier is not automatically interrupted just because `completeExceptionally` was called.

When genuine cancellation is required, the application must separately manage task handles, cooperative cancellation, interrupts, or I/O timeouts per the technology's contract. **`CompletableFuture.cancel(true)` also does not guarantee interrupting the underlying supplier**, as section 9 explains.

### 7.3. Do not infer the completion source from the value

If a future is completed with `"MANUAL"`, callers cannot automatically tell whether the supplier ran or not unless the application designs separate state/metrics. `CompletableFuture` stores the final result, not a full audit trail of every completion attempt.

## 8. Cancellation Joining the Completion Race

`cancel(boolean mayInterruptIfRunning)` is another way to complete a `CompletableFuture` in cancelled state. For `CompletableFuture`, cancellation is handled as a form of exceptional completion with `CancellationException`.

~~~java
CompletableFuture<String> f = new CompletableFuture<>();

boolean cancelled = f.cancel(true);
boolean normalAfter = f.complete("TOO_LATE");

// cancelled == true, normalAfter == false.
// f.isCancelled() == true.
// f.isDone() == true.
// f.isCompletedExceptionally() == true.
~~~

**Important:** the `mayInterruptIfRunning` parameter **has no interrupt effect in the `CompletableFuture` implementation** per Javadoc, because it does not use interrupts to control processing. Never deduce that `cancel(true)` will immediately cut off a task running via `supplyAsync`.

### 8.1. `CancellationException` on `join`

~~~java
try {
    f.join();
} catch (CancellationException ex) {
    // Cancellation is reflected at the caller.
}
~~~

This is an **illustrative snippet** on the cancelled future from the prior example. On a **directly cancelled source future**, `join()` may throw `CancellationException` directly. On a **dependent stage** derived from that future, the error may be wrapped in `CompletionException`; handle semantics appropriately when propagating through pipelines.

### 8.2. Cancellation is not identical to a generic failure

A `TimeoutException` from `completeExceptionally` says a promise expired under application policy. `CancellationException` says the logic flow chose cancelled state. The two types may warrant different metrics, retries, or logging.

`isCompletedExceptionally()` is a broad check for exceptional completion that is true even for cancelled futures; when you need to distinguish cancellation specifically, check `isCancelled()` or handle the appropriate exception class.

### 8.3. Do not treat `cancel` as exactly-once control

If a task already sent an external request before receiving cancellation, that request may still finish processing. Cancelling the future does not roll back external transactions. Business logic must design idempotency and transactions independently.

## 9. `obtrudeValue`/`obtrudeException`: Exceptions to the “Immutable Result” Rule

Java 8 provides two specialized methods:

~~~java
future.obtrudeValue(value);
future.obtrudeException(throwable);
~~~

This is an **illustrative snippet with an existing `future`**, not a normal call to use in business flows.

- `obtrudeValue` **forces** subsequent `get`/`join` calls to see the supplied value.
- `obtrudeException` forces subsequent reads to see exceptional completion.
- Unlike `complete` and `completeExceptionally`, these two methods do not attempt to win a race and return a boolean; they are special **forcible override** mechanisms.
- Dependent stages already triggered or completed under the old result **may be inconsistent** with the new result.

### 9.1. “Split brain” consequence between root future and dependents

~~~java
CompletableFuture<String> original =
        CompletableFuture.completedFuture("FIRST");

CompletableFuture<Integer> length =
        original.thenApply(String::length);

// length already got 5 from "FIRST".
original.obtrudeValue("LONGER");

// original.join() can now be "LONGER".
// length.join() can still be 5; it does not automatically recompute.
~~~

This is an **illustrative snippet** explaining the risk. Do not use `obtrudeValue` as a regular result-update operation. It can leave dependent pipelines seeing conflicting histories, breaking assumptions of anyone reading the code.

If a bug is discovered after a future completes, it is usually better to create **a new future** or handle retries/corrections at the business layer. Only consider `obtrude` in well-understood, thoroughly tested special recovery situations.

### 9.2. Do not choose `obtrude` to “fix” a race loser

If a completion arrives late, it should receive `false`; do not use `obtrudeValue` just to make the latecomer the winner. That destroys consistency across dependent stages and does not roll back side effects that already ran.

## 10. Callback Ordering and Threading Model

### 10.1. Non-async callbacks have no fixed thread

Methods like `thenApply`, `thenAccept`, `thenRun`, and `whenComplete` have variants **without the `Async` suffix**. With `CompletableFuture`, a non-async dependent stage's action may run on the thread performing completion or another thread invoking completion, depending on execution context.

**Do not rely on thread names or callback timing order** to determine correctness. In particular, never write UI or transaction logic assuming a `thenApply` callback always runs on the main thread.

### 10.2. Async callbacks use an executor

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<Integer> transformed =
            CompletableFuture.completedFuture(3)
                    .thenApplyAsync(n -> n * 2, executor);

    System.out.println(transformed.join()); // 6
} finally {
    executor.shutdown();
}
~~~

This is an **illustrative Java 8 snippet**, requiring imports `ExecutorService`, `Executors`, and `CompletableFuture`.

`thenApplyAsync` with an explicit executor gives the application control over where the action runs. However, choosing an executor **does not change** the source future's single-winner completion rule. Without an executor argument, async methods typically rely on `CompletableFuture`'s default executor mechanism (usually involving the ForkJoin common pool), with runtime-dependent details.

### 10.3. Avoiding blocking and deadlock from executor design

Calling `join()` inside a task on an executor with a single worker, when the task needed to resolve that future is also submitted to **that very same executor**, can cause deadlock because the worker is occupied waiting.

Do not replace an entire async flow with blocking `join` chains. Prefer `thenCompose`/`thenCombine`/`handle` to connect pipelines; block only at appropriate boundaries like command-line `main`, tests, or threads dedicated to waiting.

### 10.4. Fast callbacks do not mean print order is guaranteed

Even when two stages depend on the same future, never assume they always print logs in registration order. When business order between steps must be deterministic, **chain the stages** rather than registering two independent callbacks:

~~~java
CompletableFuture<Void> ordered =
        source.thenAccept(value -> stepOne(value))
                .thenRun(() -> stepTwo());
~~~

This is an **illustrative snippet**, assuming `stepOne`, `stepTwo`, and `source` exist. Once the first stage succeeds, the next runs along the dependency chain. Never promise ordering among sibling callbacks lacking a dependency edge.

## 11. Manual Timeout in Java 8 Is a Completion Race

Common pattern:

- The real task tries to complete with a result.
- A timer tries to complete exceptionally with `TimeoutException`.
- Whichever arrives **first** atomically is accepted.
- The latecomer receives `false`.
- Timeout winning **does not automatically cancel the real task**.

Java 8 can implement the timer with `ScheduledExecutorService`:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
CompletableFuture<String> result = new CompletableFuture<>();

ScheduledFuture<?> timeoutTask = scheduler.schedule(
        () -> result.completeExceptionally(
                new TimeoutException("deadline reached")),
        2, TimeUnit.SECONDS);

result.whenComplete((value, error) ->
        timeoutTask.cancel(false));

// Outside the snippet, also shut down the scheduler and manage the task source.
// scheduler.shutdown();
~~~

This is an **illustrative snippet** (not a self-running program): requires `ScheduledExecutorService`, `Executors`, `ScheduledFuture`, `CompletableFuture`, `TimeoutException`, `TimeUnit`. The timer may win or lose depending on the result source and scheduling. `whenComplete` is used to cancel the unneeded timer once the future completes.

In real use, ensure schedulers and resources are released, especially under high request rates. You need a scalable timer setup rather than spinning up a separate thread per request needlessly.

### 11.1. Be careful with methods newer than Java 8

In newer JDKs, `orTimeout`, `completeOnTimeout`, and `completeAsync` also exist. However, they **are not APIs in original Java 8**. If the lesson or system must run with `--release 8`, use Java 8 mechanisms like `ScheduledExecutorService`, or intentionally raise the target.

**Current guidance:** When a system already runs on a modern JDK, newer APIs can be used appropriately; when code must maintain Java 8 compatibility, do not call post-Java-8 methods expecting them to compile.

### 11.2. Timing is a business decision

If the task and timer finish nearly simultaneously, which one wins can be unpredictable. If business rules require a strict clock deadline (e.g., once past the deadline it always counts as failed even if the result callback arrives at the same instant), check timestamps/deadlines inside a single decision mechanism rather than relying only on runnable scheduling order.

## 12. Complete Java 8 Example with Real Contention and Stable Stdout

The following program demonstrates:

1. Normal completion followed by a second completion attempt.
2. Stages registered both before and after `source` has completed.
3. Exceptional completion, `join`/`get` exceptions, and recovery.
4. Valid `complete(null)`, and `completeExceptionally(null)` rejected.
5. **Two threads genuinely racing** between normal and exceptional completion; independent of which thread wins.
6. Cancellation beating a late normal completion.
7. Manual `complete` winning while an async supplier **has started but not yet finished**; the supplier still runs its code.

Save as **`CompletionRaceDemo.java`**. All methods used exist since Java 8. It does not print worker thread names or random winner values; stdout prints only stable invariants.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class CompletionRaceDemo {
    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<String> normal = new CompletableFuture<>();
        CompletableFuture<Integer> dependent = normal.thenApply(String::length);
        System.out.println("normal first = " + normal.complete("DONE"));
        System.out.println("normal second = " + normal.complete("IGNORED"));
        System.out.println("normal join = " + normal.join());
        System.out.println("dependent before = " + dependent.join());
        System.out.println("dependent after = "
                + normal.thenApply(String::length).join());

        CompletableFuture<String> failed = new CompletableFuture<>();
        System.out.println("exception first = "
                + failed.completeExceptionally(
                        new IllegalStateException("boom")));
        System.out.println("normal after exception = "
                + failed.complete("TOO_LATE"));
        System.out.println("failed flag = "
                + failed.isCompletedExceptionally());
        try {
            failed.join();
        } catch (CompletionException ex) {
            System.out.println("join cause = "
                    + ex.getCause().getClass().getSimpleName());
        }
        try {
            failed.get();
        } catch (ExecutionException ex) {
            System.out.println("get cause = "
                    + ex.getCause().getClass().getSimpleName());
        }
        System.out.println("recovered = "
                + failed.exceptionally(ex -> "FALLBACK").join());

        CompletableFuture<String> nullable = new CompletableFuture<>();
        System.out.println("complete null = " + nullable.complete(null));
        System.out.println("nullable join null = " + (nullable.join() == null));

        CompletableFuture<String> invalid = new CompletableFuture<>();
        try {
            invalid.completeExceptionally(null);
        } catch (NullPointerException ex) {
            System.out.println("null throwable rejected = true");
        }
        System.out.println("invalid still pending = " + !invalid.isDone());

        CompletableFuture<String> race = new CompletableFuture<>();
        CompletableFuture<String> outcome = race.handle(
                (value, error) -> error == null ? "NORMAL" : "ERROR");
        AtomicInteger successes = new AtomicInteger(0);
        AtomicReference<String> winningKind = new AtomicReference<>();
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService competitors = Executors.newFixedThreadPool(2);
        try {
            Future<?> normalTask = competitors.submit(() -> {
                ready.countDown();
                await(start);
                if (race.complete("VALUE")) {
                    successes.incrementAndGet();
                    winningKind.set("NORMAL");
                }
            });
            Future<?> errorTask = competitors.submit(() -> {
                ready.countDown();
                await(start);
                if (race.completeExceptionally(
                        new IllegalArgumentException("error"))) {
                    successes.incrementAndGet();
                    winningKind.set("ERROR");
                }
            });
            await(ready);
            start.countDown();
            normalTask.get();
            errorTask.get();
        } finally {
            start.countDown();
            competitors.shutdown();
        }
        System.out.println("race successes = " + successes.get());
        System.out.println("race settled = " + race.isDone());
        System.out.println("race winner consistent = "
                + winningKind.get().equals(outcome.join()));

        CompletableFuture<String> cancelled = new CompletableFuture<>();
        System.out.println("cancel first = " + cancelled.cancel(true));
        System.out.println("complete after cancel = "
                + cancelled.complete("LATE"));
        System.out.println("isCancelled = " + cancelled.isCancelled());
        System.out.println("cancel exceptional = "
                + cancelled.isCompletedExceptionally());
        try {
            cancelled.join();
        } catch (CancellationException ex) {
            System.out.println("join cancelled = CancellationException");
        }

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        AtomicBoolean workerRan = new AtomicBoolean(false);
        ExecutorService worker = Executors.newSingleThreadExecutor();
        CompletableFuture<String> running = CompletableFuture.supplyAsync(() -> {
            started.countDown();
            await(release);
            workerRan.set(true);
            return "SUPPLIER_RESULT";
        }, worker);
        try {
            await(started);
            boolean won = running.complete("MANUAL");
            release.countDown();
            worker.shutdown();
            if (!worker.awaitTermination(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("worker did not stop");
            }
            System.out.println("manual completion won = " + won);
            System.out.println("manual result = " + running.join());
            System.out.println("supplier code still ran = " + workerRan.get());
        } finally {
            release.countDown();
            worker.shutdownNow();
        }
    }
}
~~~

Compile with a JDK supporting `--release 8`:

~~~bash
javac --release 8 CompletionRaceDemo.java
java CompletionRaceDemo
~~~

**Compiled and verified stdout:**

~~~text
normal first = true
normal second = false
normal join = DONE
dependent before = 4
dependent after = 4
exception first = true
normal after exception = false
failed flag = true
join cause = IllegalStateException
get cause = IllegalStateException
recovered = FALLBACK
complete null = true
nullable join null = true
null throwable rejected = true
invalid still pending = true
race successes = 1
race settled = true
race winner consistent = true
cancel first = true
complete after cancel = false
isCancelled = true
cancel exceptional = true
join cancelled = CancellationException
manual completion won = true
manual result = MANUAL
supplier code still ran = true
~~~

### 12.1. Why does the race print deterministic output?

Both contenders wait on `start` before attempting completion. Which thread wins and which loses **is not predicted upfront**. The program only prints:

- `race successes = 1`: exactly one call returned `true`.
- `race settled = true`: the future eventually completed.
- `race winner consistent = true`: the outcome observed via `handle` matches the completion kind recorded by the winning contender.

After `normalTask.get()` and `errorTask.get()`, both runnables have finished so reads from `AtomicInteger`/`AtomicReference` used for verification are valid. The result does not depend on which thread the JVM picked or log ordering. **Never use `Thread.sleep` to “try” creating a race**, as sleep is only relative time and creates no synchronization barrier.

### 12.2. Why did manual completion not stop the supplier?

`started` is only decremented after the worker has started running the lambda. Main awaits `started`, calls `running.complete("MANUAL")` while the worker is still waiting on `release`, and then releases the worker. The worker proceeds to set `workerRan = true` and returns `SUPPLIER_RESULT`. Since the future already completed with `MANUAL`, the late supplier result does not replace it.

This serves as direct in-program evidence that **completion of a future** and **lifecycle/side effects of the source task** are two distinct dimensions.

### 12.3. Why does `failed` remain failed after `exceptionally`?

`exceptionally` creates a **new future** representing recovery without mutating the source. The program calls `failed.exceptionally(...).join()` and receives `FALLBACK`, while `failed.isCompletedExceptionally()` remains `true`, matching the outcome after `completeExceptionally`.

## 13. Common Mistakes and Fixes

### Mistake 1 — Thinking `complete` is a value-replacing setter

Once the future is completed, `complete(other)` returns `false` and leaves the value unchanged. **Fix:** check the boolean and define who owns permission to resolve the promise.

### Mistake 2 — Ignoring the boolean return across multiple completion sources

When there are two callbacks/network responses/timers, ignoring the return causes code to falsely log “completed” for both. **Fix:** identify the winner via the boolean and attach winner-specific side effects only at the proper design point.

### Mistake 3 — Thinking `completeExceptionally` throws an exception at the call site

It normally **stores the Throwable as the completion outcome**. Consumers reading the future via `join/get` or dependent stages encounter the exceptional completion. **Fix:** check the outcome rather than expecting an exception from `completeExceptionally(ex)` itself (apart from invalid API arguments like `ex == null`).

### Mistake 4 — Calling `completeExceptionally(null)`

`Throwable` must not be null. **Fix:** construct a meaningful exception; if this is a value-free success outcome, use `complete(null)` per contract.

### Mistake 5 — Using `isDone` as a sign of success

`isDone` is true even when completed exceptionally or cancelled. **Fix:** handle the result/exception or check `isCompletedExceptionally` and `isCancelled` as needed.

### Mistake 6 — Assuming `join` and `get` throw the same exception type

`join` typically wraps errors in `CompletionException`, whereas `get` uses `ExecutionException` and checked interruption. **Fix:** pick the right API and catch layer.

### Mistake 7 — Using `complete` to stop a running supplier

`complete` only tries to decide the future's outcome; it does not cancel tasks. **Fix:** design cooperative cancellation or manage task handles/executors separately.

### Mistake 8 — Thinking `cancel(true)` guarantees interrupting a `CompletableFuture` task

In `CompletableFuture`, the interrupt flag does not operate as a mechanism to stop the underlying computation. **Fix:** do not rely on `cancel` to roll back I/O or stop ongoing side effects.

### Mistake 9 — Assuming a latecomer wins via `completeExceptionally`

The outcome is established once by ordinary completion methods. **Fix:** use the boolean return to distinguish winners/losers and handle late errors per business rules if needed.

### Mistake 10 — Writing concurrency tests requiring Thread A to always win

Scheduling is non-deterministic. **Fix:** test invariants (“exactly one completion wins”, “outcome matches winner”) instead of asserting a specific winning thread.

### Mistake 11 — Executing side effects before deciding the winner

Two contenders could both send emails or write to a DB before only one `complete` succeeds. **Fix:** design idempotency/transactions and arbitrate ownership before side effects whenever possible.

### Mistake 12 — Ignoring dependent stages once the source is already completed

You can register `thenApply` or `handle` both before and after completion. **Fix:** use `CompletionStage` directly; no polling loop checking `isDone` is needed.

### Mistake 13 — Thinking `exceptionally` fixes the source future

`exceptionally` creates a recovery dependent stage; the source stays exceptional. **Fix:** retain a reference to the recovered stage if callers want the fallback value.

### Mistake 14 — Using `whenComplete` to recover errors by returning a value

`whenComplete` takes a `BiConsumer` and returns no replacement value; the lambda's return type is void. **Fix:** use `handle`/`exceptionally` when converting failed into success.

### Mistake 15 — Confusing a `null` success with a missing result

`complete(null)` is valid. **Fix:** use `isDone` or a result type to express state; do not use a null payload as a signal that the Future is still pending.

### Mistake 16 — Assuming non-Async callbacks always run on the same thread

The JDK promises no fixed thread for non-async dependent actions. **Fix:** when a specific thread/executor is required, use Async variants with an explicit executor and avoid scheduling assumptions.

### Mistake 17 — Blocking `join` inside a single-thread executor causing deadlock

If the task needed to resolve the future sits in the same executor occupied by the thread waiting on `join`, no worker can advance it. **Fix:** use non-blocking composition and avoid dependency cycles.

### Mistake 18 — Using `obtrudeValue` to patch a late result

`obtrudeValue` forces a new result, yet dependents that already computed from the old result may not recompute. **Fix:** avoid this mechanism in normal flows; create a new future for retries/corrections.

### Mistake 19 — Forgetting to stop schedulers/executors in tests

Unstopped threads can keep processes alive or leak resources. **Fix:** `shutdown`/`shutdownNow` in `finally` when the application owns the executor; close resources per lifecycle.

### Mistake 20 — Using Java 9+ timeouts when targeting Java 8

`orTimeout`, `completeOnTimeout`, and `completeAsync` do not exist in Java 8. **Fix:** when targeting Java 8 use appropriate schedulers/mechanisms, or raise the JDK baseline and state it clearly.

### Mistake 21 — Confusing exceptional completion with cancellation

Both fall under unsuccessful outcomes; `CancellationException` has distinct meaning and `isCancelled` checks for it specifically. **Fix:** classify outcomes semantically, avoiding treating every failure as identical retries.

### Mistake 22 — Assuming “only one completion wins” equals exactly-once processing

The API protects only **one future**. It does not guarantee a background task ran once, external side effects ran once, or messages were consumed once. **Fix:** rely on idempotency keys, unique DB keys, transactions, and proper queue mechanisms.

## 14. API Selection Table by Goal

| You want to | Appropriate API | Key thing to remember |
| --- | --- | --- |
| Settle value if not yet completed | `complete(value)` | Boolean `true` if this call settled it |
| Settle error if not yet completed | `completeExceptionally(error)` | Non-null `Throwable` |
| Immediately create a future with a value | `completedFuture(value)` | No need for `new` + `complete` |
| Register transformation on success | `thenApply`/`thenCompose` | Does not run normal action if source failed |
| Turn failure into fallback | `exceptionally` | Creates a new stage; source remains failed |
| Handle success/error uniformly | `handle` | Receives both value and error |
| Observe completion without actively recovering | `whenComplete` | Not a recovery operator |
| Read result, accepting blocking | `get`/`join` | Different exception wrapping; manage blocking |
| Wait with timeout when reading | `get(timeout,unit)` | Wait timeout does not auto-cancel supplier |
| Actively signal cancellation | `cancel(...)` | Does not guarantee interrupting running task |
| Execute dependent action on an executor | `thenApplyAsync(...,executor)` | Does not change completion winner rules |
| Expire a promise on Java 8 | `ScheduledExecutorService` + `completeExceptionally` | Completion race; manage timer and task source |
| Force-replace result even after completion | `obtrudeValue`/`obtrudeException` | Risks inconsistent dependent states; avoid normally |

## 15. Implementation and Testing Checklist

### 15.1. When designing manual `CompletableFuture`s

1. Who **creates** the future? Who holds references authorized to call `complete`?
2. How many sources can complete it? Main callback, timeout, cancel, retry, shutdown?
3. When source A wins, does late source B need specific logging or metrics?
4. Do **late errors** that the future cannot overwrite still need handling?
5. Is `complete(null)` semantically valid in the business domain?
6. Is the `Throwable` guaranteed non-null?
7. How do consumers distinguish success/exception/cancel paths?
8. Could the real task still be running even though the future completed?
9. Who is responsible for stopping/releasing the task, network call, or executor?
10. Are external side effects protected by idempotency or transactions?
11. Should dependent stages use `thenApply`, `handle`, `whenComplete`, or `exceptionally`?
12. Are there blocking callbacks or circular dependencies risking deadlock?
13. Is an explicit Executor needed for dependent stages?
14. Do tests verify concurrency invariants without assuming a fixed winner?
15. Have races among normal/exception/cancel and timeouts been tested?
16. Is there tracing to distinguish the **winner** from **late attempts**?
17. Is `obtrude` truly necessary, or can a fresh future be used?
18. If targeting Java 8, have methods added in JDK 9+ been avoided?

### 15.2. Recommended unit/integration test cases

| Case | Expected |
| --- | --- |
| Pending future receives `complete("OK")` | `true` and `join()=="OK"` |
| Calling `complete` a second time | `false`; first result unchanged |
| `complete(null)` | `true`, `join()==null`, `isDone` true |
| `completeExceptionally(error)` | `true`; `isCompletedExceptionally` true |
| Calling normal after exception | `false`; exception remains the outcome |
| Calling exception after normal | `false`; normal remains the outcome |
| `completeExceptionally(null)` | `NullPointerException`; pending future remains uncompleted |
| `join` on failed future | `CompletionException` or contract-specified exception type |
| `get` on failed future | `ExecutionException` with cause |
| `exceptionally` after failure | New stage returns fallback |
| Non-throwing `whenComplete` observer | Completion still propagates to next stage |
| Dependent registered before completion | Triggered after source completes |
| Dependent registered after completion | Triggered; result not missed |
| Two threads racing normal/exception | Exactly one winner; outcome matches |
| Cancel wins then `complete` called | `complete` returns `false`; cancelled status |
| Running supplier + manual `complete` | Supplier may keep running; future keeps manual outcome |
| Timeout timer vs. result | Only one ordinary completion accepted |
| Long-running executor | Properly shut down with no thread leaks |
| Repeated concurrency test | Invariants stable across iterations without assuming winner |

### 15.3. A meaningful way to test races

1. Create an uncompleted `CompletableFuture`.
2. Create two contenders on two real threads.
3. Use `CountDownLatch` to confirm both are ready.
4. Open the same gate so both attempt `complete`/`completeExceptionally`.
5. Wait for both contenders to finish via `Future.get()`.
6. Count `true` return values with `AtomicInteger`, expecting exactly 1.
7. Compare actual outcome with the winning contender without guessing the thread.
8. Repeat for multiple rounds if stress-testing; never treat one passing run as proving the entire system is race-free.

## 16. Self-Check Questions and Answers

**Q1.** Two threads concurrently call `complete("A")` and `completeExceptionally(ex)` on a pending future. Who wins?

**Answer:** Cannot be predicted from thread names or source-code order. One ordinary completion is accepted first; later calls return `false`.

**Q2.** Does calling `complete("OK")` and then a second `complete("NEW")` modify the value?

**Answer:** No. The second call returns `false` and the first result is preserved.

**Q3.** Does `completeExceptionally(ex)` throw `ex` directly to the caller?

**Answer:** No. It attempts to set the future's state to exceptional; consumers encounter the error when reading or in the pipeline, not at the method call site, unless the API input itself is invalid.

**Q4.** What does `completeExceptionally(null)` do?

**Answer:** Throws `NullPointerException` because the throwable must be non-null. A pending future does not complete from an invalid call.

**Q5.** Is `complete(null)` valid?

**Answer:** Yes. The future completes normally with null; `isDone()` is `true`.

**Q6.** Does `isDone()` prove the future succeeded?

**Answer:** No. Exceptions and cancellations also make `isDone()` true.

**Q7.** Why do `join()` and `get()` on a failed future catch errors differently?

**Answer:** `join` uses unchecked `CompletionException` along many failure paths; `get` uses checked `ExecutionException` and also throws `InterruptedException`.

**Q8.** Does `exceptionally` turn a failed source into a success?

**Answer:** No. It creates a **new dependent stage** that can complete with a fallback; the source is not altered.

**Q9.** Is `whenComplete` the best operator for returning a fallback value?

**Answer:** No. Use `handle` or `exceptionally`; `whenComplete` is primarily for observing completion.

**Q10.** If manual `complete` wins while `supplyAsync` is still running, is the supplier automatically stopped?

**Answer:** No. It may keep running and cause side effects, though its later result will not replace the already-completed future.

**Q11.** Does `cancel(true)` guarantee interrupting a `CompletableFuture` supplier?

**Answer:** No. Under the `CompletableFuture` contract, the `mayInterruptIfRunning` parameter is not used to control interrupting the source task.

**Q12.** How should the outcome of two contenders be tested when either can win?

**Answer:** Assert exactly one `true` boolean, source completed, and outcome matching the winner; do not assert a specific contender won.

**Q13.** Does a successful `complete` call guarantee an external task sent only one email?

**Answer:** No. The future manages completion state, not exactly-once side effects; idempotency or transactions are required.

**Q14.** Is using `obtrudeValue` to fix a result after completion safe for dependent stages?

**Answer:** Not necessarily. Dependents that already ran with the old result may not recompute, causing inconsistent outcomes.

**Q15.** Can `thenApply` be registered after the source has completed?

**Answer:** Yes. The stage still processes the settled result; completion is not “missed” like a one-shot event.

**Q16.** Do `completeAsync` and `orTimeout` exist in original Java 8?

**Answer:** No. Those are post-Java-8 methods; when targeting Java 8, solutions based on Java 8 APIs are needed.

**Q17.** If a timer calls `completeExceptionally` and wins before a success callback, can the success callback reset the future to normal?

**Answer:** No; the success callback calling `complete` will get `false`. However, external tasks/side effects still require separate management.

**Q18.** When reading an available result without waiting, does `getNow(fallback)` always return `fallback` if the future failed?

**Answer:** No. When a future has failed, `getNow` can throw the exceptional completion; the fallback applies only while still pending.

## 17. Summary

- **`complete(value)`** attempts normal completion; **`completeExceptionally(error)`** attempts exceptional completion. Both return a boolean indicating whether the call was **accepted**.
- **Only one ordinary completion wins** on the same pending `CompletableFuture`; late completions do not change the result.
- **`complete(null)` is valid**, while **`completeExceptionally(null)` throws `NullPointerException`**.
- **`isDone` does not mean success**. `isCompletedExceptionally` reflects abnormal outcomes; cancellation has its own status.
- **`get`/`join` differ in exception representation**; dependent stages can recover with `exceptionally`/`handle` or observe via `whenComplete`.
- **Dependent stages registered both before and after completion are processed** per contract.
- **Races must test invariants**, never assuming which thread wins. `CountDownLatch` and `AtomicInteger` help verify this.
- **Completing a future does not stop a running supplier** or roll back side effects. `cancel(true)` also does not guarantee interrupting a `CompletableFuture` task.
- **`obtrudeValue`/`obtrudeException` are special overrides** risking inconsistent dependents; avoid them in normal flows.
- **Timeouts on Java 8** can be built using a scheduler racing against the result; manage lifecycles separately.
- The primary APIs in this article remain current in modern Java. Avoid assuming threads, callback ordering, or exactly-once behavior from a completion boolean.

### Official References

- [Oracle Java SE 8 — CompletableFuture: complete, completeExceptionally, cancel, obtrude](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 8 — CompletionStage](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html)
- [Oracle Java SE 8 — Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html)
- [Oracle Java SE 8 — CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 8 — ExecutorService](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 8 — ScheduledExecutorService](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ScheduledExecutorService.html)
- [Oracle Java SE 25 — CompletableFuture (Current API)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
