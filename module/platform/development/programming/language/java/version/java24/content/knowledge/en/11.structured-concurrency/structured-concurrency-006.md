# `joinUntil`, Deadlines, Interruption, and Cooperative Task Cancellation in Structured Concurrency

## 1. Context: One Request with Multiple Subtasks and a Shared Deadline

Suppose an API must call two services: fetching a customer profile and fetching transaction limits. The two independent tasks can run concurrently, yet the request succeeds only when **both** produce results. If one service fails or processing exceeds the time budget, the remaining child tasks **should not keep running pointlessly**.

**Structured Concurrency** treats tasks serving the same unit of work as a group whose lifecycle is bounded by a code block. The owning thread (*scope owner*) opens a scope, `fork`s tasks, `join`s per a policy, processes results, and closes the scope before exiting the block. The goal is to make error handling, cancellation, and task observability more consistent than spawning separate threads or futures.

In the `JAVA_VERSION_JAVA24` module, Java 24 introduced **Structured Concurrency (Fourth Preview)** with `StructuredTaskScope.joinUntil(Instant)`. However, **that is no longer the current API shape**: starting in JDK 25, how scopes are opened and timeouts are configured changed significantly. This lesson explains `joinUntil` for reading/maintaining JDK 24 code, while prioritizing designs and code that **remain valid on JDK 27**.

### Status by JDK (Updated 29/11/2026)

| Version | JEP | Status and API Points to Remember |
| --- | --- | --- |
| **JDK 24** | [JEP 499](https://openjdk.org/jeps/499) | **Fourth Preview**. `new StructuredTaskScope.ShutdownOnFailure()`, `fork`, `joinUntil(Instant)`, `throwIfFailed()`, `shutdown()`. |
| **JDK 25 LTS** | [JEP 505](https://openjdk.org/jeps/505) | **Fifth Preview**. API shifted to `StructuredTaskScope.open(...)`, `Joiner`, and timeout configuration at scope opening; **do not carry over JDK 24's `joinUntil` usage verbatim**. |
| **JDK 26** | [JEP 525](https://openjdk.org/jeps/525) | **Sixth Preview**, further adjustments to scope, joiner, and timeout design. |
| **JDK 27** | [JEP 533](https://openjdk.org/jeps/533) | **Seventh Preview**. Uses `StructuredTaskScope.open(...)`, `join()`, `Configuration.withTimeout(Duration)`, `Joiner`. **Still not final**. |

**Current adoption note:** JDK 25 is an LTS release, yet **Structured Concurrency remains preview in both JDK 25 and JDK 27**. When using these APIs, enable `--enable-preview` for the exact compile/runtime version and re-verify API signatures on every JDK upgrade. Do not treat this as a standardized Java SE API like Java 24's Stream Gatherers or Class-File API.

Lesson objectives:

1. Understand `joinUntil(Instant)` in **JDK 24** and how it translates to **timeout at `open(...)`** on current JDKs.
2. Distinguish **absolute deadline**, **relative timeout**, **subtask failure**, **owner interruption**, and **scope cancellation**.
3. Write child tasks that **cancel cooperatively** via `Thread.interrupt()`, release resources, and avoid swallowing `InterruptedException`.
4. Grasp the critical boundary: **`join()`/`joinUntil()` may stop waiting per policy, but `close()` still waits for unfinished subtasks**.
5. Test timeouts, failures, races, and interruption, and pick non-preview alternatives when long-term compatibility is required.

## 2. Four Concepts That Must Not Be Conflated

| Concept | Meaning | What It Does **Not** Guarantee |
| --- | --- | --- |
| **Deadline** | An absolute point in time, e.g., the request's `Instant deadline`. | Does not automatically send a stop signal to subtasks. |
| **Timeout** | An allowed duration from a start time, e.g., `Duration.ofMillis(300)` when opening a scope. | Does not force code running inside subtasks to stop before that mark. |
| **Interruption** | A signaling mechanism via `Thread`'s interrupt status; many blocking APIs throw `InterruptedException` in response. | Not a mechanism to forcibly kill threads or roll back transactions. |
| **Cancellation** | A policy indicating subtasks should no longer continue and **interrupting** unfinished subtasks. | Does not guarantee a thread stuck in an uninterruptible operation will exit immediately. |

When a subtask fails, the *all successful or throw* policy can cancel remaining subtasks. When a timeout expires, the scope is cancelled and incomplete subtasks receive a stop request. When the **waiting owner** is interrupted, `join` throws `InterruptedException`; the `try-with-resources` block then closes the scope, cancels running subtasks, and waits for termination.

```mermaid
flowchart TD
    A["Owner opens scope with timeout"] --> B["Fork service A + service B"]
    B --> C["join according to policy"]
    C --> D{"Group outcome"}
    D -->|All succeed| E["Use results"]
    D -->|One subtask fails| F["Joiner requests group cancellation"]
    D -->|Timeout| G["Scope cancelled; join reports timeout error"]
    D -->|Owner interrupted| H["join throws InterruptedException"]
    E --> I["close scope"]
    F --> I
    G --> I
    H --> I
    I --> J["Wait for remaining subtasks to finish"]
    J --> K["Exit work scope"]
```

**Core point:** A deadline states **when to stop waiting for a result**; cancellation requests that **child tasks stop working**; and `close` guarantees **the structured lifecycle**. These three are related, not identical.

## 3. Java 24: Understanding `joinUntil(Instant)` Properly (JDK 24 Only)

On JDK 24, `StructuredTaskScope.ShutdownOnFailure` is a built-in policy: when a subtask fails, the scope **shuts down**, interrupts unfinished subtasks, and wakes the owner. The owner uses:

```java
scope.joinUntil(deadline);
scope.throwIfFailed();
```

Calling `joinUntil(Instant)` waits until **all subtasks finish**, **a subtask failure shuts down the scope**, **the scope is shut down**, **the owner is interrupted**, or **the deadline arrives**, whichever occurs first.

- **Completed within deadline:** `joinUntil` returns; `throwIfFailed` does not throw if subtasks succeeded; then read results.
- **Subtask fails:** `ShutdownOnFailure` shuts down the scope and wakes the owner; after `joinUntil`, you must call `throwIfFailed()` to propagate the error cause to the caller. `joinUntil` **does not automatically turn every subtask failure into `TimeoutException`**.
- **Deadline expires:** `joinUntil` throws `java.util.concurrent.TimeoutException`; this **does not mean subtasks have finished stopping**. `close()` will shut down and wait for completion when leaving `try-with-resources`.
- **Owner interrupted:** `joinUntil` throws `InterruptedException`. Let the scope close cleanly and propagate/cancel properly; never silently use unverified results.

### 3.1. Complete Example for Java 24

The following **`JoinUntilJdk24Demo.java`** file is **specifically for JDK 24 preview**, not code to compile with JDK 27:

```java
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;

public final class JoinUntilJdk24Demo {
    private static String request(String service, long delayMillis)
            throws InterruptedException {
        Thread.sleep(delayMillis); // task cooperating with interruption
        return service + "-ok";
    }

    static String fetchBoth()
            throws InterruptedException, ExecutionException, TimeoutException {
        // Deadline computed before opening the scope and forking tasks.
        Instant deadline = Instant.now().plusMillis(500);

        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            Supplier<String> user = scope.fork(() -> request("user", 80));
            Supplier<String> quota = scope.fork(() -> request("quota", 120));

            scope.joinUntil(deadline);
            scope.throwIfFailed();

            // Read results only after join and failure check.
            return user.get() + " | " + quota.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetchBoth());
    }
}
```

Use **JDK 24 itself**:

```bash
java -version
javac -version
javac --enable-preview --release 24 JoinUntilJdk24Demo.java
java --enable-preview JoinUntilJdk24Demo
```

When the machine is not overloaded, expected output:

```text
user-ok | quota-ok
```

The example's execution time **has no hard SLA**, since scheduling latency depends on the system. To test timeouts, change one task to `Thread.sleep(2000)` while keeping the 500 ms deadline. The owner can then receive `TimeoutException`, the scope closes, and the sleeping task reacts to interrupt. Ultimately, timeout triggering still depends on execution timing and scheduling.

**Do not** use this snippet for new development on JDK 25/26/27. In those versions, `StructuredTaskScope`'s API changed; `joinUntil` and the `ShutdownOnFailure`/`ShutdownOnSuccess` subclasses are no longer the current model.

### 3.2. Common Mistake in JDK 24

```java
// INSUFFICIENT: ignoring subtask errors after joinUntil.
scope.joinUntil(deadline);
// owner assumes both succeeded and reads results...
```

`joinUntil` only finishes the policy-guided wait; you must check policy failures with `throwIfFailed()` before using results. Conversely, if `joinUntil` itself throws `TimeoutException`, do not call `get()` on incomplete subtasks' results.

## 4. Java 27: Current Approach Using `withTimeout(Duration)` and `join()`

On JDK 27, **`StructuredTaskScope` is a preview interface**. Open a scope with `StructuredTaskScope.open(...)`, set a timeout via `withTimeout(Duration)`, fork subtasks, and call `join()`.

For two tasks **both returning `String`**, use the `Joiner.<String>allSuccessfulOrThrow()` policy:

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(Duration.ofMillis(500)))) {

    scope.fork(() -> fetchUser());
    scope.fork(() -> fetchQuota());

    List<String> results = scope.join();
    // If both succeed, results preserves fork order.
}
```

Differences compared to JDK 24:

- **`joinUntil(Instant)` disappears from this workflow**. The timeout is configured when `open`ing the scope and starts counting **from when the scope is opened**, without waiting until `join()` is called.
- With `allSuccessfulOrThrow()`, `join()` **returns `List<String>`** if every subtask succeeds; if any subtask fails, `join()` throws `ExecutionException`.
- If the timeout triggers, the scope is cancelled; `join()` throws **`ExecutionException` with cause `StructuredTaskScope.CancelledByTimeoutException`** for this policy. Do not catch `TimeoutException` directly as in the JDK 24 snippet.
- `join()` can also throw **`InterruptedException` if the waiting owner is interrupted**, independent of any subtask failure.
- `close()` still waits for running subtasks, even when `join()` already returned via a short-circuit policy or threw an exception.

### 4.1. Standalone Example for JDK 27

Save as **`DeadlineScopeJdk27Demo.java`**:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class DeadlineScopeJdk27Demo {
    static String callService(String name, long millis)
            throws InterruptedException {
        try {
            // Simulates an interruptible blocking task.
            Thread.sleep(millis);
            return name + "-ok";
        } catch (InterruptedException ex) {
            System.out.println(name + ": cancelled cooperatively");
            throw ex;
        } finally {
            // If per-request resources exist, release them here.
        }
    }

    static List<String> fetchBoth(Duration timeout)
            throws InterruptedException, ExecutionException {
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                config -> config.withTimeout(timeout))) {

            scope.fork(() -> callService("user", 80));
            scope.fork(() -> callService("quota", 140));

            return scope.join();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(fetchBoth(Duration.ofMillis(500)));
        } catch (ExecutionException ex) {
            if (ex.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.out.println("Request timed out");
            } else {
                System.out.println("A subtask failed: " + ex.getCause());
            }
        }
    }
}
```

Compile and run on **JDK 27 itself**:

```bash
java -version
javac -version
javac --enable-preview --release 27 DeadlineScopeJdk27Demo.java
java --enable-preview DeadlineScopeJdk27Demo
```

Expected output when given sufficient execution time:

```text
[user-ok, quota-ok]
```

To observe timeout, reduce `Duration.ofMillis(500)` to `Duration.ofMillis(40)`. When a timeout actually occurs, the scope interrupts unfinished subtasks and the owner enters the `Request timed out` branch. Message ordering from subtasks **is not guaranteed** since tasks run concurrently.

**Version note:** This example uses **JEP 533 / Java 27 Seventh Preview**, specifically the parameterized `Joiner<T, R, R_X>` type and `CancelledByTimeoutException`. When building on JDK 25 or 26, check the Javadoc for **that exact version**; do not assume JDK 27 preview signatures are strictly source-compatible with earlier preview rounds.

### 4.2. Case of Two Different Result Types

If one subtask returns `Customer` and the other returns `Quota`, we need individual handles. **JDK 27** supports the default `StructuredTaskScope.open()` which waits for all to succeed or fails fast:

```java
// Illustrated inside a method on JDK 27, assuming fetchCustomer/fetchQuota exist.
try (var scope = StructuredTaskScope.open()) {
    var customerTask = scope.fork(() -> fetchCustomer());
    var quotaTask = scope.fork(() -> fetchQuota());

    scope.join();  // both succeed or throws ExecutionException
    return new Result(customerTask.get(), quotaTask.get());
}
```

This is illustrative code, not a standalone file: `Customer`, `Quota`, `Result`, and the two fetch methods must be defined by the application. `StructuredTaskScope.open()` directly supporting different result types is convenient on **JDK 27**. If a timeout is needed, use the `open(config -> config.withTimeout(...))` overload. Do not reuse JDK 24's `StructuredTaskScope.ShutdownOnFailure`.

## 5. Absolute Deadlines Across Multi-Layer Processing Systems

A request deadline is often an **absolute `Instant`**: "the whole request must finish before 14:30:00.000". If each layer sets `Duration.ofSeconds(1)` from scratch, the whole request can far exceed its budget because the timer is **reset** at every layer.

On JDK 24, `joinUntil(deadline)` accepts an absolute timestamp directly. On JDK 27, `withTimeout(Duration)` takes the **remaining time** computed when opening the scope:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeoutException;

static Duration remainingBudget(Instant deadline) throws TimeoutException {
    Duration remaining = Duration.between(Instant.now(), deadline);
    if (remaining.isZero() || remaining.isNegative()) {
        throw new TimeoutException("deadline already expired");
    }
    return remaining;
}
```

Then:

```java
Duration remaining = remainingBudget(requestDeadline);

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(remaining))) {

    scope.fork(() -> callServiceA());
    scope.fork(() -> callServiceB());
    return scope.join();
}
```

This is **integration illustrative code**: `requestDeadline`, `callServiceA()`, and `callServiceB()` are defined by the application.

Implementation principles:

1. **The entire request shares one deadline**, or uses an explicit sub-budget allocation policy.
2. At each scope creation step, compute the **remaining time**; do not reset a full-length timeout at every layer.
3. Verify `remaining` is **positive** before opening the scope; an already-expired deadline must fail fast to avoid forking unnecessary work.
4. `withTimeout` counts from **when the scope is opened**. Time spent calling `fork`, building task lists, and processing before `join` all consume the budget.
5. `Instant.now()` relies on wall-clock time; for ultra-precise elapsed duration measurement, consider `System.nanoTime()`/an appropriate clock, and avoid hand-rolling arithmetic prone to `long` overflow. For API-supplied deadlines, distinguish absolute timestamps from durations.
6. A scope timeout **does not replace HTTP/JDBC client, socket, or database timeouts**. Configure those limits individually so child tasks can release connections.

**Important:** This deadline bounds **waiting for a useful result**, without guaranteeing a hard bound that the method containing `try-with-resources` will always return before the deadline. `close()` still must wait for subtasks to finish.

## 6. Interruption: Cancellation Signals Require Cooperative Subtask Handling

`Thread.interrupt()` is a signal in Java, not "kill thread". Many blocking APIs like `Thread.sleep(...)`, `BlockingQueue.take()`, or `Condition.await()` throw `InterruptedException` when waiting is cancelled. CPU-bound tasks can also poll the interrupt flag at appropriate points.

### 6.1. For Blocking Tasks

Safe pattern:

```java
String fetchWithCleanup() throws InterruptedException {
    Resource resource = openResource();  // hypothetical application class
    try {
        return blockingOperation(resource); // should support cancellation/timeout
    } catch (InterruptedException ex) {
        // Propagating InterruptedException, not swallowing the signal.
        throw ex;
    } finally {
        resource.close(); // clean up resources even on cancellation
    }
}
```

This is an **illustrative pattern**, not a standalone file: `Resource` and `blockingOperation` must be defined in your project. If only cleanup is needed, you can omit the `catch` block and let `InterruptedException` propagate naturally while `finally` still runs.

When **unable to propagate a checked exception** yet the policy requires stopping, it is standard to write:

```java
try {
    interruptibleOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // restore status cleared when thrown
    throw new IllegalStateException("operation interrupted", ex);
}
```

Do not "catch `InterruptedException`, log it, and loop forever". Doing so prolongs cancellation and can even prevent `close()` from ever completing if the task keeps working.

### 6.2. For CPU-Bound Tasks

```java
long countUntilInterrupted(long limit) throws InterruptedException {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("CPU task cancelled");
        }
        total += i;
    }
    return total;
}
```

The example checks the flag on every iteration for clarity; in high-performance loops, **check periodically** at a controlled batch size to balance overhead against cancellation latency. The logic above does not address `long` overflow for large `limit`; choose numeric ranges or `Math.addExact` if business requirements demand it.

### 6.3. Work That Does Not Respond Quickly to Interrupts

- Native/JNI/foreign function calls lacking an appropriate cancellation path.
- External I/O or drivers lacking timeouts/interruption support.
- Busy-wait code, custom locks, or loops ignoring the interrupt flag.
- Already-sent remote operations; local interruption **does not guarantee** the remote server stops or rolls back.

For these libraries, use network/database-layer timeouts, driver-specific cancellation mechanisms (if supported), and ensure **idempotency** of write commands. No Structured Concurrency mechanism guarantees automatic rollback.

## 7. Distinguishing Policy Cancellation, Subtask Failures, and Owner Interruption

### 7.1. Group Policy Cancellation

In JDK 27:

- `Joiner.allSuccessfulOrThrow()`: requires **all** results; if one subtask fails, the scope cancels remaining tasks and `join()` throws `ExecutionException`.
- `Joiner.anySuccessfulOrThrow()`: requires only **one** successful result; once obtained, the scope cancels unneeded tasks. If all fail, `join()` throws `ExecutionException`.
- `Joiner.awaitAllSuccessfulOrThrow()`: suitable when subtasks return different types and the owner holds `Subtask` handles; `join()` does not return a list of values.
- `Joiner.allUntil(predicate)`: custom policy for conditional stopping; requires explicit design for unavailable results and errors.

**Choose policies by business semantics**, not merely "what runs fastest". For example, a request updating two backends that both must succeed must not use `anySuccessfulOrThrow` and ignore the second backend.

### 7.2. Owner Interrupted

Suppose the main request-handling thread is interrupted while waiting in `join()`. `join()` throws `InterruptedException` and clears the interrupt status upon throwing; exiting `try-with-resources` invokes scope `close()`, cancelling and awaiting incomplete tasks.

Handling options:

- **Propagate** `InterruptedException` if the method declares `throws InterruptedException`, letting the caller decide how to handle the request.
- If converting to an unchecked exception or failure result, **restore the interrupt flag** at the appropriate boundary via `Thread.currentThread().interrupt()` and preserve the cause.
- Do not access `Subtask.get()` without a successful `join` and policy confirmation that the subtask completed successfully.
- Do not open a new scope to "retry just in case" without verifying the request still has deadline budget and the operation is safe to retry.

### 7.3. Why Cancellation Does Not Always Respond Fast

When a policy cancels a scope, it interrupts unfinished child threads. `join()` may return/throw because a **group outcome decision** has been reached, yet `close()` still **waits for threads to actually terminate**.

Timeline example:

```text
t=0ms      scope.open -> fork A, fork B
t=40ms     A fails -> Joiner decides group failure
t=40ms     scope cancel -> interrupt B
t=41ms     owner join() throws ExecutionException
t=41ms     try-with-resources begins close()
t=46ms     B handles interrupt, closes resources, exits
t=46ms     close completes; caller catches error
```

These timestamps merely **illustrate the sequence**, not a JVM-guaranteed time bound. If B ignores interrupts, `close()` can wait much longer, or even indefinitely. That is **by design for structured lifetimes**, not a bug in `join()`.

## 8. Should You Manually Call `shutdown()` or `cancel()`?

**Separate by version:**

- In **JDK 24**, `StructuredTaskScope.shutdown()` is public API, and `ShutdownOnFailure` automatically shuts down upon detecting a failure. With that policy, **manual `shutdown()` is usually unnecessary** because the policy already does it; `close()` also shuts down the scope if needed.
- In **JDK 27**, the API moved to **`Joiner`/scope cancellation**. Do not copy `scope.shutdown()` verbatim into version 27 expecting it to compile. Policy outcomes and `withTimeout` automatically trigger appropriate cancellation; when the owner exits the block, `close()` handles cancelling the rest and waiting.
- Never call `Thread.stop()`, and do not treat `Subtask` handles as `Future`s for `Future.cancel(true)`: they have different models and lifecycles.

For "cancel other tasks when one succeeds", choose **`Joiner.anySuccessfulOrThrow()`** rather than writing a supervisor thread calling `interrupt()` on workers. For complex cancellation policies, design a custom `Joiner` with a thread-safe contract and race tests; never use a static variable to coordinate scopes across different requests.

### 8.1. Owner Lifecycle and Structured Scope Rules

JDK 27 rules:

1. The thread **opening the scope** owns it.
2. Only the owner may call `fork()`, `join()`, and `close()` on that scope; do not pass a scope to a background thread to close.
3. Fork subtasks **before** `join()`. Once joined, do not fork additional subtasks into the same scope.
4. Call `join()` after forking to get the outcome; skipping it can cause `close()` to throw `IllegalStateException` after cleanup.
5. Use `try-with-resources` to guarantee cleanup on exceptions; **do not treat `close()` as instantaneous cancellation**.

If a subtask needs to spawn its own child task group, it can **open a nested scope** on its own thread and close it before returning, keeping clear task-tree boundaries. This aids tracking and cleanup responsibility, not a guarantee every subtask finishes before a deadline.

## 9. Deterministic Testing of Deadlines, Failures, and Interruption

Test both happy paths and adverse cases, without relying on `Thread.sleep(100)` to assert an absolute schedule. When testing coordination deterministically, use `CountDownLatch`/`BlockingQueue`/`Phaser` to synchronize events, with fallback timeouts so tests never hang forever.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Both succeed | Two tasks complete within budget | JDK 27 `allSuccessfulOrThrow` returns list in **fork order**, not necessarily completion order. |
| One task fails | A throws exception, B is blocking | JDK 27 `join` throws `ExecutionException`, B receives interrupt if unfinished; `close` waits for B to exit. |
| Timeout expires | Timeout shorter than required duration | Scope cancels; `join` throws `ExecutionException` with cause `CancelledByTimeoutException` for default/allSuccessfulOrThrow policy. |
| JDK 24 timeout | `joinUntil` reaches `Instant deadline` before completion | Direct `TimeoutException`; closing scope performs cleanup. |
| Owner interruption | Interrupt owner while in `join` | `InterruptedException`; scope then closes and remaining subtasks are requested to stop. |
| Subtask ignores interrupt | B catches `InterruptedException` and keeps looping | `close` is delayed; test must have a safety cap to avoid hanging CI. |
| Already-expired deadline | `Duration.between(now, deadline) <= 0` | Rejected **before** forking, avoiding wasted work. |
| Two subtasks fail nearly simultaneously | Use synchronization to induce a race | Do not rely on a fixed failure order; use proper logging/correlation. |
| One subtask had external side effects | A writes to DB, B fails afterward | Cancelling B/A **does not automatically roll back**; requires business-level transactions/compensation/idempotency. |
| Thousands of concurrent requests | Independent scope per request | Never share mutable `Joiner` or task state across scopes; bound backend resources. |

For demo code, timing checks can be used, **without asserting `close` returns at the exact timeout threshold**. To test cleanup, have the subtask emit a signal after releasing its resource and verify that signal arrives before the scope-enclosing method returns.

### 9.1. Observing the Task Tree

Structured concurrency lets thread dumps/JFR represent **owner → subtasks** relationships more clearly than unbounded futures. When debugging:

- Name scopes via `withName(...)` configuration (JDK 27), or log with a request ID.
- Observe active subtask counts, blocking operations, and cleanup wait times.
- Inspect thread dumps/JFR when `close()` waits too long: which subtask is ignoring interrupts or still holding resources?
- Distinguish *timeout outcome* in `join` from *end-to-end latency* after `close`.
- Bound HTTP/database concurrency with connection pools, semaphores, or backpressure; **do not pool virtual threads to limit resources**.

## 10. Stable Alternative When Previews Are Not Accepted

For systems requiring **Java 21/25 LTS without enabling preview**, you can use `Executors.newVirtualThreadPerTaskExecutor()` (virtual threads finalized in JDK 21) combined with `ExecutorService.invokeAll(..., timeout, unit)` or timed `Future.get`. This is a standard, stable API, though **you must manage the future group, errors, and cancellation yourself**, without `StructuredTaskScope`'s full contract.

Self-contained executor example on **JDK 21+**, requiring no preview:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StableDeadlineFallback {
    static String fetch(String id, long millis) throws InterruptedException {
        Thread.sleep(millis);
        return id + "-ok";
    }

    static List<String> fetchBoth(long timeoutMillis)
            throws InterruptedException, ExecutionException, TimeoutException {
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        List<Callable<String>> tasks = List.of(
                () -> fetch("user", 80),
                () -> fetch("quota", 140)
        );

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            // invokeAll(timeout) cancels incomplete tasks upon expiration.
            List<Future<String>> futures =
                    executor.invokeAll(tasks, timeoutMillis, TimeUnit.MILLISECONDS);

            // Do not call get() on a cancelled future.
            if (futures.stream().anyMatch(Future::isCancelled)) {
                throw new TimeoutException("request timed out");
            }

            return List.of(futures.get(0).get(), futures.get(1).get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetchBoth(500));
    }
}
```

Compile with **JDK 21 or later** (targeting 21 to support Java 21):

```bash
javac --release 21 StableDeadlineFallback.java
java StableDeadlineFallback
```

Compared to Structured Concurrency, this snippet:

- `invokeAll` cancels incomplete futures when the timeout expires, but does not have the same *failure-first* mechanism as `Joiner.allSuccessfulOrThrow()`: if one task fails early while another runs long, `invokeAll` can keep waiting until tasks finish or timeout.
- `Future.get()` throws `ExecutionException` if a task fails; retry or cancelling remaining tasks must be designed explicitly if business requirements demand it.
- `ExecutorService.close()` inside `try-with-resources` **can also wait for remaining tasks to stop**, so it must not be treated as a hard real-time cutoff.
- `Thread.sleep` illustrates interruptible blocking; external APIs like HTTP/JDBC require client/driver-side timeouts.
- A per-request executor may fit small examples, while complex apps must evaluate executor lifecycle, observability, and overhead. **Do not pool virtual threads to throttle resources**; to cap concurrent requests, use semaphores/connection pools.

This is a **preview-free option**; it is not a 1:1 semantic replacement. Do not treat `Future` and `StructuredTaskScope.Subtask` as the same abstraction.

## 11. Dangerous Misconceptions

| Misconception | Correct Rule |
| --- | --- |
| "`joinUntil` is the standard JDK 27 API." | It belongs to the JDK 24 preview. JDK 27 uses `open(...)`, `withTimeout(Duration)`, and `join()`. |
| "JDK 25 is LTS so Structured Concurrency is final." | JDK 25 is **Fifth Preview**, and JDK 27 is still **Seventh Preview**. |
| "Once timeout expires, the entire method and all threads stop immediately." | Timeout cancels the scope; `close()` still waits on subtasks unresponsive to interrupt. |
| "`cancel` is like killing a thread or rolling back a transaction." | It is a **cooperative cancellation** request, guaranteeing neither instant stop nor I/O/DB rollback. |
| "Calling `joinUntil` or `join` alone is enough without reading outcomes." | JDK 24 requires `throwIfFailed` with ShutdownOnFailure; JDK 27 handles result/`ExecutionException` per Joiner. |
| "`TimeoutException` is thrown directly in all Java versions." | JDK 24 `joinUntil` throws `TimeoutException`; common JDK 27 policies throw `ExecutionException` with cause `CancelledByTimeoutException`. |
| "Catching and ignoring `InterruptedException` makes programs fault-tolerant." | Swallowing interrupts can render requests uncancellable and block `close` forever. |
| "When `join()` returns, subtasks have actually terminated." | With short-circuit policies, `join` may return as the scope cancels; `close` still waits for running threads. |
| "Using `Duration.ofSeconds(1)` at every layer preserves a 1-second request SLA." | Each scope measures timeout from **open**; propagate remaining deadline/budget across layers. |
| "JDK 24's `Scope.shutdown()` applies on JDK 27." | APIs changed across previews; use current Joiner/cancellation/close on JDK 27. |
| "All subtasks return results in completion order." | `Joiner.allSuccessfulOrThrow` returns a list in **fork order**; execution order is not guaranteed. |
| "`ExecutorService.invokeAll` is Structured Concurrency." | It is a stable future-based solution; responsibilities and cancellation policies differ from structured scopes. |

## 12. Deployment Checklist and Exercises

### Pre-Release Checklist

- [ ] Identify the **actual JDK** for compile, tests, and runtime; enable `--enable-preview` for the exact version if using Structured Concurrency.
- [ ] Pick the right policy: **all successful**, **any successful**, or custom policy.
- [ ] Establish one **shared deadline** for the whole request; sub-scopes use remaining budget.
- [ ] Ensure every subtask has **interrupt checks**, I/O/driver timeouts, and resource cleanup.
- [ ] Avoid infinite retries when `InterruptedException` occurs.
- [ ] Logs/metrics distinguish *subtask failure*, *timeout*, *owner interruption*, and *cancelled sibling*.
- [ ] Never assume business side effects are rolled back merely because a task was cancelled.
- [ ] Test `close()` when a subtask responds slowly to interrupts; have a risk mitigation plan.
- [ ] Bound scarce resources via connection pools/semaphores, never by pooling virtual threads.
- [ ] When upgrading preview JDKs, **recompile** and update APIs per target Javadoc/JEP; never run old preview bytecode directly on a new JDK.

### Practice Exercises

1. In the **JDK 24** example, set `deadline = Instant.now().plusMillis(40)` and increase one task to 500 ms. Observe `TimeoutException` and `close`; explain why there is no absolute completion time.
2. In the **JDK 27** example, change the 500 ms timeout to 40 ms. Catch `ExecutionException` and verify `getCause()` is `CancelledByTimeoutException`; explain the difference from JDK 24.
3. Have subtask A throw `IllegalStateException` after 30 ms and B sleep for 2 seconds. Confirm the `allSuccessfulOrThrow` policy cancels B and the owner sees A's error if it occurs before timeout.
4. Modify B to **swallow `InterruptedException` and keep running for 1 more second** (only in an isolated test). Measure `close` duration, then fix it properly with propagate/cleanup.
5. Create an `Instant requestDeadline` and two nested scopes. Have each layer recompute `Duration.between(now, deadline)` without resetting the timeout. Test the already-expired deadline case.
6. Simulate owner interruption using controlled synchronization (`CountDownLatch`); observe `join` throwing `InterruptedException` and scope cleanup. Avoid tests relying purely on sleep.
7. Compare JDK 21's stable fallback `ExecutorService.invokeAll` against JDK 27's Joiner: if one task fails immediately while another is slow, when do the two approaches cancel?
8. For a task making HTTP or JDBC calls, configure client/driver timeouts and connection pool limits. Explain why scope `withTimeout` does not replace those limits.

## 13. Official Sources and Takeaways

- [OpenJDK JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): syntax, policies, and `joinUntil` in **JDK 24**.
- [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): fork/join/close operations and `ShutdownOnFailure`.
- [Oracle JDK 24 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `joinUntil(Instant)`, `shutdown`, `close`.
- [Oracle JDK 24 — `StructuredTaskScope.ShutdownOnFailure` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): `joinUntil` and `throwIfFailed`.
- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): API transition in JDK 25.
- [OpenJDK JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): updates in JDK 26.
- [OpenJDK JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): latest status in **JDK 27** at the time of writing.
- [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): current open/fork/join/close workflow and policies.
- [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html), [`Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `withTimeout`, `join` results, and cancellation.
- [Oracle JDK 27 — `Thread` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): interruption semantics and virtual threads.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): finalized virtual threads API and foundation for preview-free alternatives.

**Takeaway:** `joinUntil(Instant)` is useful for understanding and maintaining **JDK 24's Structured Concurrency preview**, but is not the current API on JDK 27. With Java 27, use `StructuredTaskScope.open(... withTimeout(Duration))` alongside `join()` and an appropriate `Joiner`; on timeout, common policies report `ExecutionException` with cause `CancelledByTimeoutException`. Task cancellation still **relies on interruption and subtask cooperation**, and `close()` **must wait for subtasks to finish**. Through JDK 27, Structured Concurrency remains in preview, so if you need a stable API on Java 21/25 without enabling preview, use `ExecutorService`/`Future` utilities and enforce a controlled cancellation policy manually.
