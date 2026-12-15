# `ShutdownOnSuccess` and Getting the First Successful Result

> **Chapter:** Structured Concurrency  
> **Module:** `JAVA_VERSION_JAVA24` — exploring Java 24 capabilities that remain valuable when developing on newer JDKs, distinguishing standard APIs from previews, proper testing, and choosing upgrade paths.  
> **Updated:** 29/11/2026. `StructuredTaskScope.ShutdownOnSuccess` belongs to **JDK 24's Structured Concurrency (Fourth Preview)**, but **is no longer the API for writing new code** on JDK 25–27. Starting in JDK 25, Java moved to the `StructuredTaskScope.open(Joiner...)` model. On **JDK 27**, the corresponding policy is **`Joiner.anySuccessfulOrThrow()`** under **Seventh Preview, JEP 533**. The new hands-on section of this lesson prioritizes the JDK 27 API and explicitly notes the `--enable-preview` requirement.

## 1. Scenario: Multiple Sources, Only One Valid Result Needed

Suppose a service receives a query and can read data from multiple independent replicas. Each replica has its own latency and risk of failure. Once **any replica supplies a valid result**, it can return immediately without waiting for all of them:

- Source A quickly returns an error.
- Source B completes successfully afterward.
- Source C is still performing I/O; C's result is no longer needed.

The **first successful result** policy has three goals: continue waiting when **a task fails**, accept **the first task that completes successfully**, and request cancellation of the remaining tasks. In Java 24, `ShutdownOnSuccess` expresses this policy; in newer preview rounds, a `Joiner` handles the policy.

```mermaid
flowchart TD
    R["Request: find one available result"] --> S["StructuredTaskScope (one scope)"]
    S --> A["Subtask A: error"]
    S --> B["Subtask B: success"]
    S --> C["Subtask C: still processing"]
    A --> W["Continue waiting for a successful result"]
    B --> J["Joiner records success"]
    J --> X["Cancel / interrupt C"]
    X --> CL["close(): wait for scope tasks to finish"]
    CL --> OUT["Return B's value"]
```

**Common pitfall:** "First successful" does not mean "first completed". If A is the first task to finish **but throws an exception**, the policy is not yet satisfied and continues waiting for B/C. "Success" here means the **`Callable` completes normally**. An HTTP 500 response returned as a normal object is still treated as a successful task **if the code does not mark it as a failure**.

## 2. API Lifecycle: Java 24, 25, 26, and 27 Do Not Share the Same Syntax

Structured Concurrency remains a **preview API** through Java 27, with no signature stability guarantee across preview rounds. Therefore, code valid on JDK 24 may not compile on JDK 25+, and code using JDK 25/26 APIs may need changes when moving to 27.

| JDK | JEP / Status | How to Get the First Successful Result | Important Notes |
|---|---|---|---|
| **24** | [JEP 499](https://openjdk.org/jeps/499) — **Fourth Preview** | `new StructuredTaskScope.ShutdownOnSuccess<T>()` → `fork(...)` → `join()` → `result()` | Scope is a class with policy subclasses; result is read via a **separate** `result()` call. |
| **25** | [JEP 505](https://openjdk.org/jeps/505) — **Fifth Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulResultOrThrow())` → `fork(...)` → `join()` | API shifted to scope interface and Joiner; `join()` returns the result. Factory name includes **Result**. On failure throws `StructuredTaskScope.FailedException`. |
| **26** | [JEP 525](https://openjdk.org/jeps/525) — **Sixth Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` → `join()` | Factory name dropped **Result**. Failed `join()` typically wraps in `StructuredTaskScope.FailedException`. |
| **27** | [JEP 533](https://openjdk.org/jeps/533) — **Seventh Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` → `join()` | Scope adds an exception type parameter; `join()` can throw **`ExecutionException`**; supports Joiner overload to choose exception type. Still **preview**. |

**Do not copy factory names across versions.** In particular, `ShutdownOnSuccess` is a historical concept to understand for upgrading Java 24, **not a class to use on JDK 27**. Likewise, Java 25's `Joiner.anySuccessfulResultOrThrow()` is not the current factory name in JDK 27.

These changes belong to the **preview library API**. Virtual threads (JDK 21+, JEP 444) are standard, but running each subtask on a virtual thread **does not make `StructuredTaskScope` a standard API**.

## 3. How `ShutdownOnSuccess` Works in JDK 24

This is a **historical snippet solely for JDK 24**; it is included for recognizing and migrating legacy Java 24 systems, not as a recommended pattern for new products.

File `LegacyShutdownOnSuccess24.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public final class LegacyShutdownOnSuccess24 {
    static String fetch(String source) throws InterruptedException {
        if (source.equals("A")) {
            throw new IllegalStateException("A unavailable");
        }
        Thread.sleep(100);
        return "Result from " + source;
    }

    static String firstSuccess()
            throws InterruptedException, ExecutionException {
        try (var scope =
                     new StructuredTaskScope.ShutdownOnSuccess<String>()) {
            scope.fork(() -> fetch("A"));
            scope.fork(() -> fetch("B"));
            scope.fork(() -> fetch("C"));

            scope.join();
            return scope.result();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(firstSuccess());
    }
}
```

In the JDK 24 model:

1. `ShutdownOnSuccess<String>` opens a scope, creating a **virtual thread** for each subtask by default.
2. `fork(...)` creates subtasks with the same `String` result type.
3. `join()` stops waiting when one subtask succeeds **or all subtasks have finished**; not only when all subtasks succeed.
4. `result()` returns the recorded successful result. If all subtasks **fail**, the method throws `ExecutionException` with a cause from **one of** the failures; it does not promise to include all errors.
5. Upon success, the scope is **shut down**: incomplete threads are sent an interrupt signal, and the owner thread may exit `join()`. However, `close()` in `try-with-resources` still waits for subtasks to actually finish.

Run this exercise **with JDK 24**:

```bash
# Only with javac and java from JDK 24
javac --enable-preview --release 24 LegacyShutdownOnSuccess24.java
java --enable-preview LegacyShutdownOnSuccess24
```

Since both B and C can succeed after a short time, the chosen source name is **not deterministic**; the result belongs to whichever successful subtask was recorded first on that run. Do not treat ordered logs as proof of scheduling order. Do not pass `--enable-preview --release 24` to JDK 27's `javac` to enable an "old preview": preview flags are only supported for the **release of the running compiler**.

## 4. Current Pattern on JDK 27: `Joiner.anySuccessfulOrThrow()`

Java 27 defines `StructuredTaskScope<T, R, R_X extends Throwable>` as a preview interface. `Joiner.anySuccessfulOrThrow()` selects the result from **any successful subtask** and cancels the scope as soon as one subtask succeeds. `join()` returns `T` directly or throws `ExecutionException` if all fail.

File `FirstSuccess27.java` — complete example **for JDK 27**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class FirstSuccess27 {
    static String failedReplica() {
        throw new IllegalStateException("Replica A failed");
    }

    static String successfulReplica() throws InterruptedException {
        Thread.sleep(80);
        return "Replica B: valid data";
    }

    static String slowReplica() throws InterruptedException {
        // Thread.sleep responds to interrupt when the scope is cancelled.
        Thread.sleep(5_000);
        return "Replica C: slow result";
    }

    static String firstSuccess()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(FirstSuccess27::failedReplica);
            scope.fork(FirstSuccess27::successfulReplica);
            scope.fork(FirstSuccess27::slowReplica);

            return scope.join();
        } // close() waits for still-running subtasks to terminate.
    }

    public static void main(String[] args) throws Exception {
        System.out.println(firstSuccess());
    }
}
```

Expected output when the runtime behaves normally:

```text
Replica B: valid data
```

In this example, only B returns successfully before C's sleep expires, so B's value is chosen. A throws an exception earlier, yet does **not** cause the scope to stop. When B succeeds, the Joiner requests cancellation of C; if C is currently in `sleep`, it receives `InterruptedException` and exits. If C has not started yet because the scope was cancelled very early, it has no result to wait for either.

**Key steps:**

- `StructuredTaskScope.open(Joiner.<String>anySuccessfulOrThrow())` selects the **any-success** policy without subclassing `ShutdownOnSuccess`.
- `scope.fork(...)` creates subtasks using virtual threads by default. Tasks can run concurrently with no fixed completion order.
- `scope.join()` returns a result immediately upon a success; otherwise it must wait for **all** subtasks to fail before throwing `ExecutionException`.
- `try-with-resources` closes the scope on all paths, and **closing does not mean merely sending an interrupt and abandoning tasks**: it waits for the scope's threads to actually finish.

### 4.1. How to Compile and Run on JDK 27

```bash
java --version
javac --version
javac --enable-preview --release 27 -Xlint:preview FirstSuccess27.java
java --enable-preview FirstSuccess27
```

Requirement: both `java` and `javac` must actually belong to **JDK 27**, not merely having JDK 27 installed somewhere on the machine. `-Xlint:preview` helps display preview usages, **not replace** `--enable-preview`. Code using preview APIs may need recompilation and source edits when upgrading to a newer JDK; do not use preview class files from one release with another release's JVM.

## 5. One Success, One Failure, or No Tasks: Semantics Table

| Situation | Outcome on JDK 24 with `ShutdownOnSuccess` | Outcome on JDK 27 with `Joiner.anySuccessfulOrThrow()` |
|---|---|---|
| A succeeds, B still running | `join()` stops; `result()` returns A. Scope shuts down B. | `join()` returns A; Joiner cancels B. |
| A fails, B continues and succeeds | Still waits for B; `result()` returns B. | Still waits for B; `join()` returns B. |
| Both A and B fail | `result()` throws `ExecutionException` after `join()`. | `join()` throws `ExecutionException`. |
| No subtasks forked | `result()` reports no result state; do not build logic around the empty case. | `join()` throws `ExecutionException` with `NoSuchElementException` as cause. |
| One subtask succeeds with `null` | A `Callable` completing normally is still considered a success. | Similarly, a `null` result can still count as success; if business logic requires non-`null`, validate inside the subtask. |
| One subtask ignores `interrupt` | `close()` may wait a long time even though `join()` already has a result. | **Still the same**; scope structure does not turn task cancellation into forcible termination. |
| Owner thread interrupted while waiting | `join()` can throw `InterruptedException`; scope must still close. | `join()` can throw `InterruptedException`; `try-with-resources` still closes the scope. |

**Do not equate "first-success" with "first acceptable business response".** In a two-HTTP-service scenario, to ignore empty responses, HTTP 500 statuses, bad checksums, or stale data, you must **produce a failure** for them *inside the callable* rather than returning an invalid value as a successful outcome.

## 6. Controlling Business-Level Success Criteria

By default, the policy only sees **task success/failure** and does not understand HTTP status codes, reliability, or data versions. The right approach is to define a **validity contract** for each subtask:

```java
// Standalone illustrative types/methods, not a complete file example.
record Candidate(String source, String payload, boolean verified) {}

static Candidate requireUsable(Candidate candidate) {
    if (candidate == null
            || !candidate.verified()
            || candidate.payload() == null
            || candidate.payload().isBlank()) {
        throw new IllegalArgumentException("Result does not meet requirements");
    }
    return candidate;
}
```

Then fork the subtasks:

```java
scope.fork(() -> requireUsable(fetchFrom("primary")));
scope.fork(() -> requireUsable(fetchFrom("replica")));
```

These two lines illustrate **wrapping** the data-fetching function `fetchFrom` in validation logic; they must be placed inside a scope with `Candidate` declared and an application-provided `fetchFrom` method. A replica returning bad data will throw an exception and **cannot win** the race merely by responding quickly.

Distinguish two policies:

| Policy | Question | Appropriate Approach |
|---|---|---|
| **First completed** | Who finishes earliest, regardless of success or error? | E.g., `CompletableFuture.anyOf`; may complete **exceptionally** if the first future fails. |
| **First successful** | Who is first to provide **a result considered successful by the callable**? | `ShutdownOnSuccess` in JDK 24 (historical), `Joiner.anySuccessfulOrThrow()` in JDK 26–27, or `ExecutorService.invokeAny` to avoid preview. |
| **All successful** | Are results from **every** subtask required? | Choose the corresponding all-successful/await-all policy; do not use any-success. |

In financial transactions, multi-warehouse updates, or any operation with irreversible side effects, **do not race multiple write commands** just for a fast response. Cancellation does not roll back already-committed transactions.

## 7. When Every Subtask Fails: Which Error Is Thrown?

On JDK 27, `Joiner.anySuccessfulOrThrow()` does not give up after the **first failure**. It throws `ExecutionException` only when **there is no successful result** after tasks can finish or when another condition like timeout occurs.

File `AllFailed27.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class AllFailed27 {
    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> {
                throw new IllegalStateException("A disconnected");
            });
            scope.fork(() -> {
                throw new IllegalArgumentException("B returned bad data");
            });

            System.out.println(scope.join()); // Will not succeed.
        } catch (ExecutionException failure) {
            System.err.println("No source succeeded");
            System.err.println("One cause: " + failure.getCause());
        }
    }
}
```

This example explains the **exception structure**, not fixing a specific cause: if both A and B fail, the Joiner may pick **one of the errors** as the cause. Do not rely on error message ordering to deduce which source failed first across all runs.

Implementation notes:

- To retain **all** failure causes, reading `ExecutionException.getCause()` alone is insufficient; design bounded error collection, logging/telemetry, or a custom Joiner. For custom Joiners on JDK 27, read the exact Javadoc on thread-safety and `onComplete` callbacks.
- To convert into a domain exception, JDK 27 supports `Joiner.<T, X>anySuccessfulOrThrow(Function<Throwable, X>)`; the parameterized factory receives the cause and produces a custom exception type, such as `CompletionException::new`. Do not drop `cause` inside the mapper.
- For requests with an empty candidate list, **validate input before creating a scope** and return a clear business message; JDK 27 defaults to throwing `ExecutionException` wrapping `NoSuchElementException` when no subtasks are forked.

## 8. Timeout and Cancellation: Termination Conditions Must Be Controlled

Waiting "until one succeeds" can hang for a very long time if every source is slow or never finishes. **Setting a timeout is a critical operational requirement**, not a secondary optimization.

### 8.1. Timeout Example on JDK 27

File `TimedFirstSuccess27.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class TimedFirstSuccess27 {
    static String slow(String source) throws InterruptedException {
        Thread.sleep(5_000);
        return source;
    }

    static String query() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow(),
                configuration ->
                        configuration.withTimeout(Duration.ofMillis(250)))) {
            scope.fork(() -> slow("A"));
            scope.fork(() -> slow("B"));
            return scope.join();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(query());
        } catch (ExecutionException failure) {
            if (failure.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Timed out waiting");
            } else {
                System.err.println("No success: " + failure.getCause());
            }
        }
    }
}
```

**In JDK 27:** `withTimeout(Duration)` starts counting from when **the scope is opened**, not when `join()` is called. When the timeout expires before any success, the scope is cancelled and the default `anySuccessfulOrThrow()` policy makes `join()` throw `ExecutionException` with cause `CancelledByTimeoutException`. The two tasks above wait via `Thread.sleep`, so they react to interruption and the scope can close promptly.

Do not use JDK 24's `joinUntil(Instant)` variant as the primary syntax on JDK 27. Use the `StructuredTaskScope.open(Joiner, configuration)` and `withTimeout` overloads of the **exact preview API version** in use.

### 8.2. What Cancellation Does **Not** Guarantee

| Expected Behavior | What the API Actually Guarantees |
|---|---|
| Joiner cancels the scope on success. | Sends cancellation/interrupt requests to unfinished subtasks and prevents starting new tasks once cancelled. |
| `join()` can return a result before all tasks finish. | The policy can short-circuit so the owner gets the outcome, yet **`close()` still waits for all subtask threads to finish**. |
| A cancelled subtask "definitely stops doing anything further". | **False.** Interruption is cooperative; the task may not respond or may already have performed side effects earlier. |
| A 250ms timeout means the entire method finishes in 250ms. | **False.** The deadline determines when the scope is cancelled; actual duration includes setup, scheduling, cleanup, and `close()` waiting time. |
| An already-sent HTTP command can be undone. | **Not automatically.** Network requests, DB writes, and external APIs require their own timeouts/cancellations/rollbacks or idempotency. |

If one task ignores interrupts and blocks indefinitely in uninterruptible I/O, `close()` can wait indefinitely even though `join()` already picked a result. When integrating HTTP clients or JDBC drivers, check the interruption/timeout capabilities of **the I/O library itself**, rather than relying solely on the scope timeout flag.

## 9. Writing Interruption-Friendly Subtasks

The snippet below illustrates a task that cooperates with cancellation while waiting:

```java
static String interruptibleWork() throws InterruptedException {
    try {
        while (true) {
            // Simulates I/O or processing step with an interrupt check point.
            Thread.sleep(200);
        }
    } finally {
        // Close owned resources, record metrics if needed.
        // Do not swallow InterruptedException and keep looping forever.
    }
}
```

In real code:

1. **Let `InterruptedException` propagate** if the callable allows it; do not use `catch (InterruptedException ignored) { }` to keep an infinite loop running.
2. If forced to translate interruption into an unchecked exception or log it, call `Thread.currentThread().interrupt()` to restore the interrupt status per upper-layer policy.
3. Use `try-with-resources` for connections/streams/responses; cleanup must be fast, bounded, and never deadlock.
4. Set dedicated timeouts for DNS, connect, read, RPC, and storage operations. A scope timeout does not replace lower-level timeouts.
5. Bound the number of sources/forked subtasks to avoid firing thousands of concurrent requests. Virtual threads save waiting overhead; they **do not eliminate connection limits, rate limits, or memory limits**.

**Hedged request design:** only issue multiple query replicas when they are read-only or idempotent, the backend has capacity for extra load, and the system measures latency/failure per branch. If a source always fails due to bad credentials, racing extra requests will not fix the root cause.

## 10. Comparison with Standard Alternatives to Avoid Preview Dependencies

Some production services must support JDK 21 or accept only standardized APIs. Java 21 standardized **virtual threads**, and `ExecutorService.invokeAny` is a long-standing, still-supported API. `invokeAny`'s policy is also to return **one successfully completed task result** and attempt to cancel the remaining tasks.

File `FirstSuccessStable21.java` (no preview needed):

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;

public final class FirstSuccessStable21 {
    static String request(String endpoint) throws InterruptedException {
        if (endpoint.equals("A")) {
            throw new IllegalStateException("A failed");
        }
        Thread.sleep(endpoint.equals("B") ? 100 : 900);
        return "Result from " + endpoint;
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Callable<String>> tasks = List.of(
                () -> request("A"),
                () -> request("B"),
                () -> request("C"));

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String result = executor.invokeAny(tasks);
            System.out.println(result);
        }
    }
}
```

Commands:

```bash
javac --release 21 FirstSuccessStable21.java
java FirstSuccessStable21
```

`ExecutorService.invokeAny` attempts to cancel unneeded tasks once a result is selected. `ExecutorService.close()` waits for live tasks to finish per executor rules; cancellation remains cooperative. This program demonstrates a stable path for Java 21+ without using preview APIs on older runtimes.

| Criterion | Java 24 `ShutdownOnSuccess` | Java 27 `Joiner.anySuccessfulOrThrow` | Java 21+ `ExecutorService.invokeAny` |
|---|---|---|---|
| Feature status | **Historical preview**, should not be used for new source code. | **Current preview**, JEP 533. | **Standard API**, still supported. |
| Organization | Scope with policy subclass; `result()` after `join()`. | Scope with Joiner; `join()` returns result directly. | Executor manages tasks; `invokeAny` returns result. |
| Required outcome | One successful task. | One successful task. | One successful task. |
| Tolerates a task failure | Waits for remaining tasks. | Waits for remaining tasks. | Waits for remaining tasks. |
| Cancels unneeded tasks | Yes, requests interrupt/shutdown. | Yes, requests cancel/interrupt. | Yes, attempts to cancel remaining futures. |
| Subtask–scope lifecycle relationship | Lexically bound to `try-with-resources`; owner handles `join/close`. | Similar, explicit in structured concurrency. | Executor must be closed/lifecycle-managed; fewer structural constraints. |
| Timeout | JDK 24's `joinUntil(Instant)`. | `withTimeout(Duration)` when opening scope. | `invokeAny(tasks, timeout, unit)`. |
| Compatibility | JDK 24 preview, not applicable to newer JDKs. | Requires JDK 27 and preview flag. | No preview needed; fits Java 21+ baselines. |

**Do not confuse with `CompletableFuture.anyOf`:** that API completes with the **first future to finish**, which may be a failure. If you need "at least one success", you must build error-ignoring logic manually; `invokeAny` or an any-success Joiner expresses this problem directly.

## 11. Reasonable Scope of Use in Applications

### 11.1. When to Consider Any-Success

- Reading interchangeable data from multiple replicas sharing the same data contract.
- Querying multiple independent lookup services where only one result passing validation is needed.
- Trying multiple computational approaches **without mutating external data**, choosing the first result meeting criteria.
- Combining hedged reads with per-request lower timeouts and an overall deadline.

### 11.2. When to Avoid It

- Write transactions to multiple backends without idempotency/rollback.
- Needing to aggregate all sources to make a correct decision; use an all-success policy instead of any-success.
- One source is fast but differs in quality; the "first" result may not be the "best".
- Depending on uncancellable tasks or libraries that often block indefinitely; closing the scope may delay the whole request.
- Deploying on Java 21 or environments disallowing previews; pick standard APIs and test under that baseline.

### 11.3. Tests to Perform

| Test Case | Expectation |
|---|---|
| **One success, one failure** | Does not fail merely because an error arrived early; returns the successful task's result. |
| **Two successes** | Returns **one** successful result; do not hardcode order in tests unless the scheduler is controlled. |
| **All fail** | Throws an exception to the owner; preserves needed error details; does not wait forever. |
| **Empty input** | Validated beforehand; JDK 27 default policy yields `ExecutionException`/`NoSuchElementException` if left empty. |
| **Success containing invalid business value** | Callable treats it as a failure, allowing another source to be chosen. |
| **Timeout** | Distinguish Joiner timeouts from business errors; do not assert the method returns at the exact deadline. |
| **Interrupt** | Tasks react cooperatively, `close()` finishes in bounded time, and resources are freed. |
| **Racing many tasks** | Rate limits, connection pools, and memory stay bounded; no uncontrolled load spikes. |
| **JDK upgrade** | Recompile with the target JDK's API/flags; test binaries and compiler errors, especially 24→25→26→27. |
| **Operational observability** | Request IDs/correlation, metrics for winner/loser, errors, and timeouts; do not depend on log order. |

To reduce nondeterminism in concurrency tests, use `CountDownLatch`, `Phaser`, or mock transports that control execution flow rather than relying solely on `Thread.sleep(n)` and asserting which task wins. Sleep examples in this lesson are illustrative, not SLAs or scheduling guarantees.

## 12. Self-Assessment Exercises

**Exercise 1 — Reading the policy correctly.** A fails after 10 ms, B succeeds after 50 ms, C succeeds after 200 ms. Will JDK 24's `ShutdownOnSuccess` and JDK 27's `Joiner.anySuccessfulOrThrow` immediately return A's error? **Hint:** No; both keep looking for a success, and B has a chance to win if it actually completes before C.

**Exercise 2 — Fixing migration.** Given Java 24 code `new StructuredTaskScope.ShutdownOnSuccess<String>()` → `join()` → `result()`, write the JDK 27 version using `StructuredTaskScope.open(Joiner.<String>anySuccessfulOrThrow())` → `join()`, and update `ExecutionException` handling accordingly. **Hint:** Do not keep `result()` in the new source.

**Exercise 3 — Business error.** An HTTP client receives `Response(status=503, body="unavailable")` from a callable that completes normally. Why might the policy still choose that response? **Hint:** It only sees **callable completion**, not HTTP semantics. Change the task to throw if the status is unsuccessful.

**Exercise 4 — Cancellation.** A subtask catches `InterruptedException` and continues an infinite loop. How might `join()`'s return and `close()`'s duration differ? **Hint:** A winner may already be selected, yet execution cannot exit `try-with-resources` because the loser refuses to stop.

**Exercise 5 — Timeout.** Create a JDK 27 scope with `withTimeout(Duration.ofMillis(100))` and two tasks sleeping 5 seconds. Predict the cause of `ExecutionException`. **Hint:** `StructuredTaskScope.CancelledByTimeoutException` if no success occurred before expiration; `close` still waits for tasks to respond to interruption.

**Exercise 6 — Standard API.** Convert an any-success example to `Executors.newVirtualThreadPerTaskExecutor().invokeAny(tasks)` for an app that must run on JDK 21. **Hint:** Keep timeouts, validation, interruption handling, and resource cleanup; no `--enable-preview` needed.

## 13. Common Errors and Troubleshooting Guide

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ShutdownOnSuccess cannot be resolved` on JDK 27 | Using a changed JDK 24 preview API. | Switch to `StructuredTaskScope.open(Joiner.anySuccessfulOrThrow())`. |
| `anySuccessfulResultOrThrow()` not found on JDK 27 | Copied Java 25 factory name. | Use `anySuccessfulOrThrow()` per JDK 27 Javadoc. |
| `FailedException` does not exist on JDK 27 | Exception type changed from JDK 25/26 preview. | Handle default Joiner's `ExecutionException` or use a factory with an exception mapper. |
| Compiler reports API is preview | Missing `--enable-preview` or wrong release compiler. | On JDK 27: `javac --enable-preview --release 27`; run with `java --enable-preview`. |
| Task A fails first, result still comes from B | **Expected** under first-success. | Consider the scope failed only when no task can succeed. |
| Returns an HTTP 500 error response | Callable completed normally without marking response as failed. | Validate response **inside the callable** and throw when data fails requirements. |
| All tasks fail but not all causes are visible | Default Joiner puts one cause into `ExecutionException`. | Record telemetry per task or use a controlled error-collecting policy. |
| `join()` returns fast but method returns slowly | `close()` is waiting on a task not stopping after interrupt. | Check I/O interruption, sub-scope timeouts, deadlocks, and cleanup. |
| Times out yet fails to exit scope | A task is uncooperative with cancellation or cleanup blocks. | Avoid unbounded operations, set dedicated timeouts, fix interrupt-swallowing code. |
| Winner result varies across runs | Completion order depends on scheduling/latency. | Do not write tests requiring a fixed winner without controlling inputs. |
| "First" future fails when using `anyOf` | `CompletableFuture.anyOf` uses first-completion. | Use `invokeAny` or a first-success Joiner; do not conflate the two policies. |

## 14. Practical Conclusions Through Java 27

In **JDK 24**, `StructuredTaskScope.ShutdownOnSuccess<T>` was the preview solution for "multiple tasks, only **one successful result** needed". It differs from racing for the **first task to finish**, because earlier failures do not end the race. Once a success occurs, the scope requests remaining tasks to interrupt; closing the scope still waits for them to actually terminate.

On **JDK 27**, the equivalent capability moved to **`Joiner.anySuccessfulOrThrow()`** with `StructuredTaskScope.open(...)`, where `join()` returns the result or throws `ExecutionException`. This remains a **preview**, so enable flags for the exact version and be prepared to update source code as the JDK evolves the API. For software requiring standard APIs and Java 21+ support, `ExecutorService.invokeAny` with a virtual-thread executor remains an applicable option. In either direction, correctness lies in **defining success, handling timeouts, cooperating with interruption, managing side effects, and testing on the target runtime**.

## 15. Official Documentation

1. [Oracle JDK 24 — `StructuredTaskScope.ShutdownOnSuccess<T>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html) — historical first-success policy, `join()`, `result()`, and interruption.
2. [Oracle JDK 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — lifecycle, owner, shutdown, close, errors, and timeouts in Fourth Preview.
3. [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499) — Java 24 status.
4. [OpenJDK — JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — API shift to `Joiner` in JDK 25.
5. [Oracle JDK 25 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — JDK 25's `anySuccessfulResultOrThrow()` factory.
6. [OpenJDK — JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) and [Oracle JDK 26 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `anySuccessfulOrThrow()`, `FailedException`.
7. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — JDK 27 status.
8. [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `open`, `fork`, `join`, `close`, virtual threads, and timeout.
9. [Oracle JDK 27 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — `anySuccessfulOrThrow`, errors when all tasks fail/no tasks forked, timeout, and exception mapper.
10. [Oracle JDK 27 — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `invokeAny` and executor lifecycle management (standard API alternative).
11. [Oracle JDK 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — standard `newVirtualThreadPerTaskExecutor()`.
12. [Oracle JDK 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — how to enable preview features for the exact release.

> **Testing limitations:** Every `StructuredTaskScope` example labeled JDK 24 or JDK 27 must be run with its corresponding JDK; they are not a single source valid across all preview versions verbatim. The commands are explained for STEP 4 lesson construction and do not replace academic QA cycles and integration testing on real systems.
