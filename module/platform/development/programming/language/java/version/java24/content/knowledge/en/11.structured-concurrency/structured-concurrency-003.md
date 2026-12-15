# Forking Subtasks, Joining, and Reading `Subtask` State at the Right Time

> **Version Note — 29/11/2026:** **Structured Concurrency is still a *preview* API** in **JDK 27**, in its seventh preview under [JEP 533](https://openjdk.org/jeps/533); **it is not yet a standard Java feature**. In Java 24, it was the fourth preview ([JEP 499](https://openjdk.org/jeps/499)) and had a **different API**. This lesson uses **JDK 27** syntax as the primary examples, as it is the latest release at the time of writing; to compile and run, you **must** enable `--enable-preview` **on JDK 27 itself**. For long-term deployment on JDK 25 LTS, do not copy JDK 27 code verbatim: consult JDK 25's own preview API documentation or consider stable solutions like virtual threads and `ExecutorService`.

## 1. Objective and Practical Problem

Suppose a customer profile service needs to call two independent sources **in parallel**: one returns the name, the other returns reward points. Both results are needed to build the response. We want to:

1. **Fork**: start each subtask without waiting for the previous subtask to finish.
2. **Join**: wait for the subtask group to reach the chosen completion condition, or detect failure/cancellation.
3. **Read results at the right time**: only call `Subtask.get()` after `join()` and when `state() == SUCCESS`; only call `exception()` when `state() == FAILED`.
4. **Bound lifecycle**: all subtask threads must terminate before the scope is fully closed, even upon failure or cancellation.
5. **Distinguish versions**: do not confuse JDK 24's preview API with the API in JDK 27, nor confuse preview features with standard APIs such as virtual threads (official since Java 21).

This is the *structured concurrency* model: child tasks have a direct relationship with the parent task and are grouped under a structured `StructuredTaskScope`. It makes managing errors, cancellation, wait times, and task observability cleaner than spawning separate threads and manually tracking `Future`s without a shared lifecycle.

### Lifecycle of a Scope

```text
Parent task thread (owner)
   |
   +-- open scope: StructuredTaskScope.open()
   |
   +-- fork subtask A ------> [virtual thread A] -> SUCCESS or FAILED
   |
   +-- fork subtask B ------> [virtual thread B] -> SUCCESS or FAILED
   |
   +-- join() ---------------- wait according to Joiner policy
   |                            |
   |                            +-- if cancelled: unfinished subtask -> UNAVAILABLE
   |
   +-- inspect state(), then use get()/exception() if valid
   |
   +-- close() -- wait for subtask threads to terminate
   |
   +-- continue parent work
```

**Two distinct points in time:** `join()` waits for **the Joiner's completion condition**, which may wake up early when the group is cancelled; `close()` guarantees **child threads have terminated** before exiting the scope. Therefore, after `join()`, a subtask may have state `UNAVAILABLE` if the scope was cancelled; not every subtask will have returned a result.

## 2. Current API: Why Choose JDK 27 Over Java 24 Syntax?

| Version | Status | Main API/Conventions | Compatibility |
|---|---|---|---|
| **Java 24** | **Fourth Preview**, JEP 499 | `StructuredTaskScope` is a constructor-instantiated class; previously had `ShutdownOnFailure`, `ShutdownOnSuccess`, `joinUntil`. | Do **not** treat this as sample code to copy to JDK 27; these classes/methods were redesigned. |
| **Java 25 LTS** | **Fifth Preview**, JEP 505 | API switched to `StructuredTaskScope.open(...)` and `Joiner`; `join()` follows policy, with version-25-specific preview API/exceptions. | Requires JDK 25 and preview flag; do not mistakenly use 27's new signatures/return types. |
| **Java 26** | **Sixth Preview**, JEP 525 | Further refinement of Joiner and scope contracts. | Read version 26 Javadoc if building for JDK 26. |
| **Java 27** | **Seventh Preview**, JEP 533 | `StructuredTaskScope<T,R,R_X extends Throwable>` is an **interface**; `open()`, `fork()`, `join()`, `Joiner`; `join()` can return `List<T>` and throw `ExecutionException` depending on Joiner. | This is the **latest preview API in this lesson**; must enable preview and test on JDK 27 itself. |

**Rule:** a preview feature can change across releases. Do not use `--release 25` to compile JDK 27 `StructuredTaskScope` examples; `--release 27` and `--enable-preview` must go together **when compiling on JDK 27**. Additionally, newer Java releases may change the API again.

### Key Components in JDK 27

| Component | Role |
|---|---|
| `StructuredTaskScope.open()` | Opens a scope with the **default policy**: if all subtasks succeed, `join()` returns `null`; if any subtask fails, cancels the rest and throws `ExecutionException`. |
| `scope.fork(Callable<? extends U>)` | Starts a subtask returning `U`; returns a `Subtask<U>` handle; runs on a **virtual thread** by default. |
| `scope.fork(Runnable)` | Starts work without a return value; on success, `get()` returns `null`. |
| `scope.join()` | Owner waits according to the Joiner policy; may throw `InterruptedException` and policy-defined exceptions. |
| `subtask.state()` | Observes `SUCCESS`, `FAILED`, or `UNAVAILABLE`. |
| `subtask.get()` | Reads a successful result; **not a blocking wait operation like `Future.get()`**. |
| `subtask.exception()` | Reads the cause of a failed subtask; do not use on successful or unavailable subtasks. |
| `StructuredTaskScope.Joiner` | Defines **when stop/wait conditions are met** and the return value/exception of `join()`. |
| `scope.close()` | Closes the scope; waits for live threads to terminate. Use `try-with-resources`. |

With the default `StructuredTaskScope.open()`, the generic type of the scope in JDK 27 is `StructuredTaskScope<T, Void, ExecutionException>`; type `T` lets subtasks return subtypes of `T`. When using `var` without tighter context constraints, you can fork tasks returning `String` and `Integer` in the same scope, just like Oracle's official example.

## 3. Complete Example: Fork Two Subtasks, Join, Then Get

Create **`CustomerProfileDemo.java`** on JDK 27:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class CustomerProfileDemo {
    static String fetchName() throws InterruptedException {
        Thread.sleep(70);
        return "Lan";
    }

    static int fetchPoints() throws InterruptedException {
        Thread.sleep(30);
        return 42;
    }

    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<String> name = scope.fork(CustomerProfileDemo::fetchName);
            Subtask<Integer> points = scope.fork(
                    CustomerProfileDemo::fetchPoints);

            // DO NOT call name.get() or points.get() here.
            scope.join(); // default policy: wait for both to succeed

            // After successful join: both must have state SUCCESS.
            if (name.state() != Subtask.State.SUCCESS
                    || points.state() != Subtask.State.SUCCESS) {
                throw new IllegalStateException("Unexpected subtask state");
            }
            System.out.println("Customer: " + name.get());
            System.out.println("Points: " + points.get());
        } catch (ExecutionException e) {
            System.err.println("Could not build profile: " + e.getCause());
        }
    }
}
```

Commands to run on **JDK 27 specifically**:

```bash
java -version
javac --enable-preview --release 27 CustomerProfileDemo.java
java --enable-preview CustomerProfileDemo
```

Output when both subtasks succeed:

```text
Customer: Lan
Points: 42
```

The sleep durations only simulate two independent I/O calls; **do not use `Thread.sleep` as a synchronization mechanism** in real applications. Subtask completion order does not have to match `fork` order. The reason results are printed in name-then-points order is that the **owner** prints only after `join`.

### What Happens When a Subtask Fails?

Suppose `fetchPoints()` is replaced with:

```java
static int fetchPoints() {
    throw new IllegalArgumentException("Invalid points service");
}
```

The default policy cancels the scope when a subtask fails and `join()` throws `ExecutionException`; the original error can be inspected via `getCause()`. The lines reading results after `join()` **do not** run because control jumps to `catch`. The unfinished subtask is requested to cancel via interrupt; `close()` still waits for its thread to exit.

Do not assume the remaining subtask definitely has state `FAILED`: if cancelled before producing a final outcome, its observed state may be `UNAVAILABLE`. That is why **`join`'s outcome** must be kept separate from **each individual `Subtask`'s state**.

## 4. `Subtask.State`: Three States and Valid Read Timing

In JDK 27, `Subtask.State` has exactly three values:

| `state()` | Meaning | Is `get()` valid? | Is `exception()` valid? |
|---|---|---|---|
| `SUCCESS` | Subtask completed normally, result is ready. | **Yes**, **after owner has joined** or inside an appropriate `Joiner.onComplete` callback. | **No**. |
| `FAILED` | Subtask completed with an exception/error. | **No**. | **Yes**, **after owner has joined** or inside an appropriate `Joiner.onComplete` callback. |
| `UNAVAILABLE` | No result/error published yet: e.g., still running, forked after scope was cancelled, or cancelled before completion. | **No**. | **No**. |

**Timing constraint:** `state()` may be called before `join()` for a **quick observation**, though the result may change while the subtask is running. **The owner must not call `get()`/`exception()` before `join()`**, even if `state()` happens to be `SUCCESS`/`FAILED`. A narrow exception is the `Joiner.onComplete` callback invoked by the runtime with a completed subtask; that callback checks state before fetching the outcome.

When called improperly, `get()` or `exception()` throws `IllegalStateException`, rather than **waiting** like `Future.get()`. After joining, you must still check state, because a Joiner may return when the scope is cancelled and leave several subtasks `UNAVAILABLE`.

### Safe State-Reading Pattern

The following is for code **after `scope.join()`**, inside the owner thread:

```java
switch (task.state()) {
    case SUCCESS ->
        System.out.println("Result: " + task.get());
    case FAILED ->
        System.out.println("Error: " + task.exception());
    case UNAVAILABLE ->
        System.out.println("No result available");
}
```

Conversely, the snippet below is **wrong** even if the subtask finishes very quickly:

```java
var task = scope.fork(() -> "done");
// WRONG: owner has not joined yet.
// String value = task.get(); // IllegalStateException
scope.join();
String value = task.get();    // CORRECT when task.state() == SUCCESS
```

**Do not use `get()` in a `while` polling loop to wait**, and do not use `Thread.sleep(...)` instead of `join()`. `state()` is not a synchronization signal replacing the owner join required by the Structured Concurrency contract.

## 5. Example of `SUCCESS` and `FAILED` States in the Same Scope

The default `open()` policy is **fail-fast**: when a subtask fails, `join()` throws `ExecutionException`, potentially cancelling other subtasks. Thus, if the goal is to **inspect every state, including failures**, a different policy is needed rather than trying to read every `Subtask` after a throwing `join`.

In JDK 27, `Joiner.allUntil(Predicate)` returns a **list of `Subtask`s in fork order**. The predicate receives a newly completed subtask; if it returns `true`, it requests scope cancellation. To **wait for all to succeed or fail** in an inspection example, use a predicate that always returns `false`. Thus, one failure does **not** proactively cancel its siblings.

Create **`InspectSubtasks.java`**:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class InspectSubtasks {
    public static void main(String[] args) throws InterruptedException {
        // Policy without early cancellation; join result is a list of subtasks.
        var joiner = Joiner.<Integer>allUntil(task -> false);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> 10);
            scope.fork(() -> Integer.parseInt("not a number"));

            List<Subtask<Integer>> tasks = scope.join();
            for (int i = 0; i < tasks.size(); i++) {
                var task = tasks.get(i);
                switch (task.state()) {
                    case SUCCESS ->
                        System.out.println(i + ": SUCCESS = " + task.get());
                    case FAILED ->
                        System.out.println(i + ": FAILED = "
                                + task.exception().getClass().getSimpleName());
                    case UNAVAILABLE ->
                        System.out.println(i + ": UNAVAILABLE");
                }
            }
        }
    }
}
```

Compile/run:

```bash
javac --enable-preview --release 27 InspectSubtasks.java
java --enable-preview InspectSubtasks
```

Output:

```text
0: SUCCESS = 10
1: FAILED = NumberFormatException
```

Here, the loop iterates over the list **after `scope.join()`**; each `switch` branch calls only the method valid for that state. Even if the second subtask finishes **earlier** than the first, the list produced by `allUntil` is still ordered by **fork order**, not completion order.

**Do not blindly use `allUntil(task -> false)` in a service that must fail fast.** It deliberately waits for all tasks even when one has already failed. When every result is required to succeed in order to construct a response, the default policy or `allSuccessfulOrThrow()` makes more sense.

### Early Cancellation Can Produce `UNAVAILABLE`

Change the predicate to:

```java
var joiner = Joiner.<Integer>allUntil(
        task -> task.state() == Subtask.State.FAILED);
```

When a task fails, the joiner requests cancellation of remaining tasks. `scope.join()` may return before all threads actually finish; the returned list may contain `UNAVAILABLE` for a task that had not reported an outcome at cancellation time. **Do not assume `UNAVAILABLE` will always appear**: actual runtime timing determines which tasks manage to complete. Both `SUCCESS` and `FAILED` are states published **before cancellation**; there is no separate `CANCELLED` state in the enum.

`Joiner.onComplete(...)` is a callback invoked by subtask threads, so predicates and custom code in callbacks must be **thread-safe**; multiple callbacks can run concurrently. Predicates should be short and avoid complex business logic.

## 6. When You Do Not Need Handles: Joiners Returning Results

For multiple subtasks with the **same return type**, JDK 27 provides `Joiner.<T>allSuccessfulOrThrow()`. Unlike keeping individual handles, `join()` on this scope directly returns a **`List<T>`** in fork order if all succeed; if any subtask fails, it throws `ExecutionException` and cancels unneeded tasks.

Dedicated example:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class SuccessfulResultsDemo {
    static List<String> loadNames()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            scope.fork(() -> "An");
            scope.fork(() -> "Bình");
            return scope.join(); // JDK 27: List<String>, not Stream
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadNames());
    }
}
```

Run on JDK 27 with `--enable-preview` as in the previous example; the result is `[An, Bình]`. When using a joiner that returns results directly, the caller does not need `Subtask.get()`. For **different result types**, use the default `StructuredTaskScope.open()` and keep individual `Subtask<U>` handles as in Section 3.

Other current policies:

| JDK 27 Joiner | `join()` Result | When to Use |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | `null` if all succeed; `ExecutionException` on error. | Need individual handles that may have **different types**, read after join. |
| `allSuccessfulOrThrow()` | `List<T>` if all succeed, in fork order. | Multiple homogeneous `Callable<T>`, need every result. |
| `anySuccessfulOrThrow()` | A single `T` value from a successful subtask; cancels remaining siblings. | Race equivalent sources, need only **one** valid response. |
| `allUntil(predicate)` | `List<Subtask<T>>`, which may include `UNAVAILABLE`. | Inspect states or define custom cancellation criteria. |

**Do not confuse result types across versions:** **JDK 25** Structured Concurrency docs describe `allSuccessfulOrThrow()` as returning a **stream of `Subtask`s**; **JDK 27** docs describe `List<T>`. When upgrading preview JDKs, update `join()` callers and `Subtask` access accordingly, not just the version number in compile commands.

## 7. Scope Owner, Closing, Cancellation, and Interruption Handling

### Who Is the Owner?

The **owner** is the thread that called `StructuredTaskScope.open(...)`. Per the JDK 27 API:

- The owner opens and closes the scope, calls `fork()`, `join()`, and handles results.
- Subtasks run on their own threads; by default these are **virtual threads**.
- Do not hand the scope to an arbitrary thread to call `join()` or `close()`; owner-restricted operations can throw `WrongThreadException`.
- Do not call `fork()` after `join()`, and do not skip `join()` after forking before closing the scope.
- Scopes can be nested inside subtasks to form a task tree and inherit `ScopedValue` per the JDK contract (shared values should be immutable or properly synchronized).

**Recommended structural pattern:**

```java
try (var scope = StructuredTaskScope.open()) {
    var first = scope.fork(() -> firstCall());
    var second = scope.fork(() -> secondCall());

    scope.join(); // may return or throw per policy
    // Read results with proper state guards here.
} // automatic close, preventing child threads from outliving this lifecycle
```

This is an illustrative skeleton, since `firstCall`/`secondCall` are application-provided methods; full Java files are in Sections 3, 5, and 6.

### `join()` Does Not Replace `close()`

`join()` may wake up as soon as the policy is satisfied, e.g., "one subtask failed" or "one successful result arrived" — **this does not mean siblings have fully stopped**. When a scope is cancelled, the runtime requests still-running subtasks to stop (typically via `interrupt`). `close()` **waits** for those threads to terminate before leaving the `try` block.

If a subtask ignores interruption or performs uninterruptible I/O, closing the scope can wait for a very long time, or even indefinitely. Therefore:

- Inside subtasks, prefer I/O operations that support interruption and timeouts.
- If receiving `InterruptedException` when work cannot continue, let it propagate or restore the interrupt flag after cleanup; do not silently swallow it.
- Do not write a busy-wait `while(true)` loop that ignores the interrupt status.
- Configure **both scope timeouts and network/database client timeouts** when real deadlines are needed.
- Do not return a `Subtask` out of the scope for another consumer to call `get()` before the owner joins; better to extract result data after joining.

### Timeouts on JDK 27

Configuration includes the overload `open(config -> config.withTimeout(Duration))`. Time starts counting from when the **scope is opened**; if it expires before or during `join()`, the scope is cancelled. Under JDK 27's default policy, `join()` throws `ExecutionException` whose **cause** is `StructuredTaskScope.CancelledByTimeoutException`.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static void withDeadline() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofMillis(200)))) {
        scope.fork(() -> {
            Thread.sleep(1_000);
            return "slow";
        });
        scope.join();
    } catch (ExecutionException failure) {
        if (failure.getCause()
                instanceof StructuredTaskScope.CancelledByTimeoutException) {
            System.out.println("Processing timed out");
        } else {
            System.out.println("Subtask failed: " + failure.getCause());
        }
    }
}
```

This is a **method snippet**: place it inside a class and call it from `main` to try it out. On timeout, the `Thread.sleep` subtask responds to interruption; `close()` still waits for the subtask to exit. **Do not use `joinUntil(Instant)` from Java 24 examples** — that is older preview syntax. A custom `Joiner` may have a different timeout policy, so always check the documentation of the Joiner you are using.

## 8. Common Misconceptions When Reading `state()`

| Practice / Claim | Problem | Right Way |
|---|---|---|
| "After forking, call `subtask.get()`; it will wait just like `Future.get()`." | **Wrong:** `Subtask.get()` is not a waiting method; an owner calling it before join gets `IllegalStateException`. | Owner calls `scope.join()` first, then checks `SUCCESS`, then `get()`. |
| "`state() == SUCCESS` before join lets the owner call `get` right away." | **Wrong timing** even if the result is already ready. | Wait for owner join; narrow exception is only inside an appropriate `Joiner.onComplete` callback. |
| "Call `exception()` on every subtask after join to check for errors." | `exception()` throws `IllegalStateException` if state is not `FAILED`. | `switch(state())`, only access `exception()` when `FAILED`. |
| "`UNAVAILABLE` definitely means the task was cancelled successfully." | It might simply still be running; after cancellation it may mean no outcome was published. | Use it to denote **no result/error available**, without inferring when the thread died. |
| "Default `join()` always waits for all even when an error occurs." | Default policy cancels on failure and may return early. | Separate policy waiting semantics from `close()` waiting for thread termination. |
| "After a failed `join()`, just call `get()` on all subtasks." | Siblings might not have succeeded or might be `UNAVAILABLE`. | Handle `ExecutionException`; to inspect each state, use an appropriate Joiner. |
| "Subtasks are printed in completion order." | Completion order is nondeterministic; `allUntil` returns the list in **fork** order. | Sort/combine per business requirements after join. |
| "`StructuredTaskScope` is final in Java 24/27." | **Wrong:** Both JEP 499 and JEP 533 are preview features. | Note the preview version, enable flags, and plan for upgrade costs. |
| "You can use JDK 27 preview on JDK 25 just by passing `--release 25`." | Preview APIs change and only work with the exact compiler version supporting them. | Compile with `--release 27 --enable-preview` on JDK 27; write separate code if targeting JDK 25. |

## 9. Avoiding Preview Dependencies: The Stable Alternative

Structured Concurrency offers great design value, yet because it remains **preview in JDK 27**, widely distributed libraries or projects needing compatibility with **JDK 25 LTS / JDK 21 LTS** should consider **stable virtual threads and `ExecutorService`** (virtual threads have been official since [JEP 444](https://openjdk.org/jeps/444), Java 21).

Example **without Structured Concurrency** and **without `--enable-preview`**, running on JDK 21+:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StableVirtualThreadDemo {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> name = executor.submit(() -> "Lan");
            Future<Integer> points = executor.submit(() -> 42);

            try {
                // Future.get() WAITS if the task is not yet complete;
                // unlike StructuredTaskScope.Subtask.get().
                System.out.println(name.get() + ": " + points.get());
            } catch (InterruptedException | ExecutionException e) {
                name.cancel(true);
                points.cancel(true);
                throw e;
            }
        }
    }
}
```

Compile/run on JDK 25 (or 21 if targeting 21):

```bash
javac --release 21 StableVirtualThreadDemo.java
java StableVirtualThreadDemo
```

**Real difference:** `ExecutorService` and `Future` are stable, but the application must **manually** define cancellation policies, error coordination, results, and lifecycle; `Future.get()` waits on each task individually and does not combine them via a `Joiner`. The example cancels in `catch` to avoid forgetting siblings, yet it is **not an exact replica** of Structured Concurrency semantics. If using a preview API in production, have a JDK upgrade strategy and test before every preview change.

### Relation to Other Java 24 Capabilities

- **Virtual threads:** make I/O-bound waiting more efficient in many cases; `StructuredTaskScope` uses virtual threads by default, but **the two features have different stability statuses**. Pinning improvements in Java 24 (JEP 491) do not turn Structured Concurrency into a standard API.
- **Stream Gatherers / Class-File API:** both are official since Java 24; do not pass preview flags just to call them. Do not confuse their "final" status with Structured Concurrency.
- **AOT and post-quantum cryptography:** belong to separate capability areas with their own APIs/options and testing requirements; they do not govern when reading `Subtask` is valid.

## 10. Testing and Upgrade Checklist

| Scenario | What to Observe |
|---|---|
| Both tasks succeed | With default `open()`, `join()` returns normally; afterward both `Subtask.state()` are `SUCCESS`, and `get()` returns the expected values. |
| One task throws an exception | Default scope cancels siblings and `join()` throws `ExecutionException` whose `cause` is the original error; must not proceed assuming `get()` works on all handles. |
| One subtask already finished **before** `join` | `state()` may be `SUCCESS`, yet owner **still must not call `get()` before joining**. |
| Joiner that does not cancel on failure | Using `allUntil(task -> false)`, after `join` the returned list may contain both `SUCCESS` and `FAILED`; call `get()`/`exception()` according to state. |
| Joiner cancels early | Tasks that did not publish outcomes in time may be `UNAVAILABLE`; do not call `get()` or `exception()` on them. |
| Timeout | With JDK 27's default policy, verify `ExecutionException.getCause()` is `CancelledByTimeoutException`; `close()` still waits for subtasks to exit. |
| Owner interrupted | `join()` can throw `InterruptedException`; handle cleanup and interruption per contract. |
| Subtask unresponsive to interrupt | `close()` risks prolonged waiting; verify I/O timeouts and cancellation support in each real client. |
| Running on JDK 25 instead of 27 | Do not assume preview code cross-compiles; check `StructuredTaskScope` signatures, Joiner, `join` result, and exceptions **in version 25 Javadoc**. |

To verify real output and performance, do not rely on `println` order from virtual threads: thread scheduling is nondeterministic. Verify **observable invariants** (result set, error types, permitted read timing, tasks terminated after close). For real I/O, add **deadlines, logging, metrics, context propagation, connection limits, and cancellation tests**. `jcmd` can provide thread dumps to inspect task structure, but dump output is only a diagnostic aid, not a substitute for tests.

### Self-Check Questions

1. Why can the owner read `subtask.state()` before `join()` and still not be allowed to call `subtask.get()`, even if state is already `SUCCESS`?
2. If a subtask fails in a scope using the default policy, what does `join()` throw on **JDK 27**? When should `getCause()` be inspected?
3. With `allUntil(task -> false)`, why can `SUCCESS` and `FAILED` both appear after `join()` instead of `join` throwing an error?
4. Does `UNAVAILABLE` mean the thread has completely stopped, or simply that an outcome is not available? Which component ensures child threads have stopped before the parent continues outside the scope?
5. Why are `ExecutorService`'s `Future.get()` and `StructuredTaskScope`'s `Subtask.get()` not mechanically interchangeable?
6. Why is Java 24 code using `new StructuredTaskScope.ShutdownOnFailure()` not current guidance for JDK 27? Which documentation and mechanism should you transition to?
7. For a service calling two backends, when should you choose `allSuccessfulOrThrow` versus `anySuccessfulOrThrow`? How must a cancelled task react to interruption?

## 11. Official Documentation and Verification References

- [Oracle — Structured Concurrency, JDK 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): `open`, `fork`, `join`, `Joiner`, timeout, and exception handling examples in the current preview.
- [Oracle — `StructuredTaskScope` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): three-type-parameter interface, owner management, default policy, `open`, `fork`, `join`, and `close`.
- [Oracle — `StructuredTaskScope.Subtask` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): rules on **when** `get()` and `exception()` may be called.
- [Oracle — `Subtask.State` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html): `SUCCESS`, `FAILED`, and `UNAVAILABLE`.
- [Oracle — `StructuredTaskScope.Joiner` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, `allUntil`, typed results, and exceptions.
- [Oracle — Preview List JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): confirms Structured Concurrency is **still preview**, not a stable API.
- [OpenJDK — JEP 533, Seventh Preview](https://openjdk.org/jeps/533): JDK 27 preview design.
- [Oracle — Structured Concurrency, JDK 25](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): **only** for porting code or supporting JDK 25 specifically; do not mix version 25 examples with version 27.
- [OpenJDK — JEP 505, Fifth Preview](https://openjdk.org/jeps/505), [JEP 525, Sixth Preview](https://openjdk.org/jeps/525), [JEP 499, Fourth Preview](https://openjdk.org/jeps/499): historical milestones distinguishing changed APIs, not recommendations to use old syntax.
- [OpenJDK — JEP 444, Virtual Threads](https://openjdk.org/jeps/444): **official concurrency option since Java 21** if the project does not accept preview dependencies.

**Takeaway:** **Fork** starts subtasks, **join** is the synchronization point per scope policy, and **`Subtask.get()` is not a blocking wait**. Once the owner has called `join()`, only call `get()` if `state() == SUCCESS`, only call `exception()` if `state() == FAILED`, and read neither when `UNAVAILABLE`. **JDK 27 still uses a preview API**, so the sensible adoption path today is evaluating the benefits, accepting the `--enable-preview` requirement, and preparing to test and adapt when upgrading the JDK.
