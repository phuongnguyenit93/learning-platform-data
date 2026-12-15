# `StructuredTaskScope` Lifecycle in `try-with-resources`

## 1. Lesson Objectives and Version Status

`StructuredTaskScope` is the API for **Structured Concurrency**, a way to organize multiple concurrent tasks into **a single unit of work with a well-defined lifecycle**. Instead of letting `Future`s or child threads outlive the calling method, the scope manages subtask creation, waiting for results, failure handling, and terminating subtasks before leaving the scope.

This lesson belongs to the **Structured Concurrency** chapter in the **JAVA_VERSION_JAVA24** module. The specific topic is **the lifecycle of `StructuredTaskScope` in `try-with-resources`**: creating a scope, `fork`, `join`, handling results, `shutdown`, and `close`, including failure, cancellation, timeout, and interrupt paths.

> **Important when applying this knowledge today (29/11/2026):** `StructuredTaskScope` in **JDK 24 is the fourth preview under JEP 499**. Starting in **JDK 25**, the API changed significantly: `StructuredTaskScope.open(...)` and `Joiner` policies replace Java 24's constructors/`ShutdownOnFailure`/`ShutdownOnSuccess`. **JDK 27 is still the seventh preview (JEP 533)**. **JEP 543 has been integrated into the JDK 28 source tree** to finalize the API, but **JDK 28 has not reached GA** as of this writing. Therefore, the Java 24 syntax below is preserved to **understand, test, and migrate Java 24 code properly**, not as a template to copy verbatim into new projects targeting JDK 27/28.

| JDK | Structured Concurrency Status | Primary Way to Open a Scope |
| --- | --- | --- |
| Java 19–20 | Incubator — JEP 428/437 | Incubator API, for historical reference only |
| Java 21–23 | Preview 1–3 — JEP 453/462/480 | `new StructuredTaskScope...` form |
| **Java 24** | **Fourth Preview — JEP 499** | **`new StructuredTaskScope<>()` or `new StructuredTaskScope.ShutdownOnFailure()`**, requires `--enable-preview` |
| Java 25 | Fifth Preview — JEP 505; **API design changed** | `StructuredTaskScope.open(...)`, `Joiner` |
| Java 26 | Sixth Preview — JEP 525 | `open(...)`, `Joiner` with signature refinements |
| **Java 27** | **Seventh Preview — JEP 533** | `open(...)`; still requires `--enable-preview` |
| **Java 28 (in development)** | **JEP 543 integrated, targeted for finalization**; not GA as of 29/11/2026 | Follows JDK 27 API, but should only be evaluated via JDK 28 EA and verified at GA |

**Principles** such as parent–child structure, `fork → join → close`, bounding subtask lifetimes, and cooperative cancellation remain useful long-term. **Do not equate those principles with Java 24 signatures that were replaced in later JDKs.**

After this lesson, you will be able to:

1. Explain who the **owner thread** is, when a scope is opened/closed, and why `close()` is a "safety boundary" rather than merely freeing an object.
2. Distinguish `fork`, `join`, `joinUntil`, `shutdown`, and `close`; understand when `Subtask.get()` or `Subtask.exception()` may be read.
3. Use `try-with-resources` properly with the three policies in **Java 24**: the plain scope, `ShutdownOnFailure`, and `ShutdownOnSuccess`.
4. Diagnose forgotten `join`, calls from a non-owner thread, timeouts, interrupts, subtasks unresponsive to cancellation, and improperly nested scopes.
5. Transition to the new style per **Java 25–27** Javadocs, while evaluating JEP 543 for Java 28 rather than relying on old preview examples.

Primary sources: [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499), [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html), [JDK 24 Javadoc — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

## 2. Why Does a Task Scope Need a Bounded Lifecycle?

Suppose a request must query two services in parallel and combine their results:

```text
Request (owner)
  ├─ Subtask A: load customer info
  └─ Subtask B: load access permissions
       ↓
    Aggregate results
       ↓
    Return response
```

If you manually spawn threads or `CompletableFuture`s without handling every exception path, the request might finish while A/B keep running, or A might fail while B continues wasting resources. Structured Concurrency introduces a **tree structure**: subtasks belong to a scope opened by an owner, and the owner can only exit the scope after its child threads have terminated.

```mermaid
flowchart TD
    A[Owner opens scope in try-with-resources] --> B[scope.fork A]
    B --> C[scope.fork B]
    C --> D[scope.join or joinUntil]
    D --> E{Result and policy}
    E -->|Sufficient success| F[Owner reads Subtask.get]
    E -->|Error, timeout, or interrupt| G[Handle error / cancellation]
    F --> H[Automatic scope.close]
    G --> H
    H --> I[Interrupt unfinished subtasks and WAIT for child threads to terminate]
    I --> J[Owner continues outside try]
```

This diagram illustrates the **lifecycle structure**, not the actual completion order. A and B execute concurrently; `ShutdownOnFailure` or `ShutdownOnSuccess` policies may let `join` wake up **before all subtasks actually stop**, yet **`close` still waits** for remaining threads to terminate.

### 2.1. What Is the Owner Thread?

The **owner** is the thread that calls the constructor creating the `StructuredTaskScope` on JDK 24. Depending on the constructor, each `fork(Callable)` starts **a dedicated virtual thread** by default. `fork` returns a `StructuredTaskScope.Subtask<T>`, a handle for tracking the subtask's result; it is **not** a `Future` and not synonymous with `Thread`.

The JDK 24 Javadoc enforces an **owner-only** rule for `join`/`joinUntil` and `close`. However, `fork` and `shutdown` can be called by **the owner or a thread contained within the scope (including child scopes)**, subject to structural and scoped-value binding checks. Threads completely outside this hierarchy must not interact with the scope. Do not pass a scope to an arbitrary thread to call `join()` or `close()`; doing so throws `WrongThreadException`. Subtasks may open their own **child scopes** on their own threads; this is part of a valid parent–child structure.

### 2.2. Why Must `try-with-resources` Be Used?

`StructuredTaskScope` implements `AutoCloseable`. When you write:

```java
try (var scope = new StructuredTaskScope<Object>()) {
    // fork, join, read results
} // Java automatically calls scope.close() even if the try block throws an exception
```

The JVM executes `close()` on both the **normal path** and **abnormal paths** (e.g., an error when creating tasks, an exception from result-processing code, or the owner being interrupted). This ensures child tasks are not simply left behind after the parent request exits the scope. However, **`close` can wait for a very long time** if a subtask refuses to terminate when interrupted.

## 3. Java 24 Lifecycle: `open → fork → join → results → close`

### 3.1. Actions and Valid Conditions

| Step | Operation on JDK 24 | Meaning and Things to Remember |
| --- | --- | --- |
| **Create** | `new StructuredTaskScope<Object>()` | Owner is the current thread; creates virtual threads by default |
| **Fork** | `scope.fork(callable)` | Starts a subtask, spawns a thread running `Callable.call()`, returns `Subtask<T>` |
| **Join** | `scope.join()` | Owner waits for all subtasks to complete, or for scope shutdown/owner interruption |
| **Read results** | `subtask.state()`, `subtask.get()`, `subtask.exception()` | Owner must call `join` first; only call `get` when state is `SUCCESS`, `exception` when `FAILED` |
| **Early shutdown** | `scope.shutdown()` | Prevents starting new tasks, sends interrupts to unfinished threads, wakes owner waiting in `join` |
| **Close** | `scope.close()` implicitly at end of `try` | Shuts down if needed, then **waits for all child threads to fully stop**, then releases the scope |

`join()` **does not close the scope**; `shutdown()` **is not synonymous with `close()`**. In particular, in a plain Java 24 scope, a failing subtask **does not automatically make `join` throw the subtask's error**; after `join`, the owner must inspect each `Subtask.State` or use the `ShutdownOnFailure` policy when fail-fast behavior is needed.

### 3.2. Three States of `Subtask`

Java 24 defines:

- **`SUCCESS`:** the subtask completed normally and its result can be retrieved with `get()`, even if the result is `null`.
- **`FAILED`:** the subtask completed with an exception, accessible via `exception()`.
- **`UNAVAILABLE`:** no result or exception is available yet, including when not yet finished, finished after the scope was shut down, or forked when the scope was already shut down.

**There is no separate `CANCELLED` state in JDK 24's `Subtask.State` enum.** Do not assume "every subtask after `scope.shutdown` is `FAILED`"; an interrupted task that finishes late may have state `UNAVAILABLE` depending on the policy and timing.

For the **owner**, the Javadoc requires calling `join`/`joinUntil` after `fork` before invoking `get()` or `exception()`. Reading `get()` before `join` throws `IllegalStateException`, even if you think the subtask has already finished. This prevents processing results based on nondeterministic timing.

## 4. Example 1 — Plain Scope with `try-with-resources` on JDK 24

Create `ScopeLifecycle24.java`:

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class ScopeLifecycle24 {
    private static String loadProfile() throws InterruptedException {
        Thread.sleep(100); // represents an I/O wait operation
        return "user-42";
    }

    private static Integer loadPermissionCount() throws InterruptedException {
        Thread.sleep(80);
        return 3;
    }

    public static void main(String[] args) throws InterruptedException {
        try (var scope = new StructuredTaskScope<Object>()) {
            Subtask<String> profile = scope.fork(
                    ScopeLifecycle24::loadProfile);
            Subtask<Integer> permissions = scope.fork(
                    ScopeLifecycle24::loadPermissionCount);

            scope.join(); // owner waited for both subtasks

            if (profile.state() == Subtask.State.SUCCESS
                    && permissions.state() == Subtask.State.SUCCESS) {
                System.out.println(profile.get() + " / " + permissions.get());
            } else {
                System.out.println("Some subtasks failed");
            }
        } // close called automatically; no subtasks remain running afterward
        System.out.println("scope closed");
    }
}
```

On **JDK 24**:

```bash
java --version
javac --version
javac --enable-preview --release 24 ScopeLifecycle24.java
java --enable-preview ScopeLifecycle24
```

Expected logical output:

```text
user-42 / 3
scope closed
```

Because `Thread.sleep` illustrates a waiting task, the two subtasks may execute concurrently; there is no guarantee on the exact timing each task is scheduled. `try-with-resources` ensures the scope is closed even if an exception occurs. To quickly test a single file on JDK 24, you can also use:

```bash
java --enable-preview --source 24 ScopeLifecycle24.java
```

**Preview configuration:** In `javac`, use `--enable-preview` together with `--release 24` or `-source 24`. The runtime also requires `--enable-preview` when running preview classes. Newer JDKs cannot "re-enable Java 24 preview APIs" via `--release 24 --enable-preview`; you must build against the API and rules **of the target JDK**.

## 5. Example 2 — Fail-Fast Scope: `ShutdownOnFailure`

In many requests, **both results are required**; if one task fails, the other task's result becomes useless. Java 24 provides `StructuredTaskScope.ShutdownOnFailure` to **record the first error**, interrupt incomplete tasks, and wake up the owner waiting in `join`.

Create `FailurePolicy24.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class FailurePolicy24 {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var account = scope.fork(() -> {
                Thread.sleep(40);
                return "account-A";
            });
            var balance = scope.fork(() -> {
                Thread.sleep(80);
                return 150;
            });

            scope.join().throwIfFailed();

            // Reached only if no subtask failed
            System.out.println(account.get() + " / " + balance.get());
        }
    }
}
```

Run on JDK 24 with:

```bash
javac --enable-preview --release 24 FailurePolicy24.java
java --enable-preview FailurePolicy24
```

If you replace the body of `balance` with `throw new IllegalStateException("service unavailable");`, `scope.join()` can wake up upon detecting the failure, and `throwIfFailed()` throws an `ExecutionException` containing the subtask's exception as its `cause`. `close()` still runs on the exception path and **waits** for the remaining threads to finish. You can catch `ExecutionException` outside the `try` block to map it to an appropriate HTTP status code or attach a correlation ID.

**Two misconceptions to avoid:** `ShutdownOnFailure`'s `join()` can **return early**, which does not mean all tasks stopped immediately. Furthermore, **interrupt is not "kill thread"**: running code must handle interruption properly. A subtask stuck in uninterruptible native I/O can prolong `close`.

### 5.1. Timeout: `joinUntil(Instant)` Is Not a Hard Deadline for `close`

Java 24 example:

```java
import java.time.Instant;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

public class Timeout24 {
    public static void main(String[] args) throws Exception {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var slow = scope.fork(() -> {
                Thread.sleep(5_000);
                return "slow-response";
            });

            // Absolute deadline computed at the time of waiting.
            scope.joinUntil(Instant.now().plusMillis(200)).throwIfFailed();
            System.out.println(slow.get());
        } catch (TimeoutException timeout) {
            System.out.println("request timed out");
        }
    }
}
```

On JDK 24, `joinUntil` throws `TimeoutException` if the deadline is exceeded; when the `try` block exits, `close` shuts down and waits for unfinished subtasks. If subtasks respect interruption, the extra wait time is usually small, but **there is no guarantee the request will exit at exactly 200 ms**. For network/DB tasks, configure timeouts in the I/O library itself, an overall deadline, and client cancellation; `joinUntil` does not replace all those timeouts.

## 6. Example 3 — `ShutdownOnSuccess`: Stop Once a Valid Result Is Available

Another use case is querying multiple **interchangeable** sources: taking the first successful result from a cache/CDN and a fallback service. Java 24 provides `ShutdownOnSuccess<T>`:

```java
import java.util.concurrent.StructuredTaskScope;

public class FirstSuccess24 {
    public static void main(String[] args) throws Exception {
        try (var scope = new StructuredTaskScope.ShutdownOnSuccess<String>()) {
            scope.fork(() -> {
                Thread.sleep(70);
                return "primary";
            });
            scope.fork(() -> {
                Thread.sleep(100);
                return "fallback";
            });

            scope.join();
            String selected = scope.result();
            System.out.println("winner=" + selected);
        } // close waits for interrupted tasks to actually finish
    }
}
```

This example prints one successful result; under normal conditions `primary` will likely win, **but "primary" is not guaranteed** on every machine because scheduling is nondeterministic. If all subtasks fail, `result()` throws `ExecutionException`. Subtasks no longer needed are **requested** to stop via interrupt; `close()` still ensures the scope is not exited while child threads are running.

**Policy comparison for Java 24:**

| Policy | Condition under which `join()` may return | What does the owner read after `join`? | Condition for cancelling remaining subtasks |
| --- | --- | --- | --- |
| `new StructuredTaskScope<T>()` | All complete, or scope shut down / owner interrupted | Each `Subtask.State`, then valid `get`/`exception` | Does not automatically shut down merely because one subtask throws |
| `new StructuredTaskScope.ShutdownOnFailure()` | All complete **or** first failure detected | `throwIfFailed()`, then read `Subtask.get()` if successful | On subtask failure, scope shuts down and interrupts unfinished tasks |
| `new StructuredTaskScope.ShutdownOnSuccess<T>()` | First success **or** all fail | `result()`, or exception when none succeeded | Once a successful result arrives, scope shuts down and interrupts other tasks |

All of the above must still be placed inside `try-with-resources`, letting `close` perform the final wait for termination.

## 7. What Does `close()` Do When Leaving `try`?

This is the core of the **structured lifecycle**:

1. **`close` requests shutdown** if the scope is not already shut down: blocks new threads from starting in the scope and sends interrupts to unfinished running threads.
2. **Waits for all child threads of the scope to finish**, even if `join` woke up early due to a policy or interruption.
3. **Protects structure**: `close` must be called by the owner; forgetting `join` after forking, closing nested scopes out of order, or violating scoped-value structure can cause `close` to throw an exception **after performing cleanup**.
4. Returns control to the owner **only after** child threads have completed.

### 7.1. Why Does `close` Not Replace `join`?

**Wrong:** trying to use `close` as the sole wait mechanism:

```java
// CODE INTENTIONALLY VIOLATING THE SCOPE PROTOCOL (JDK 24)
try (var scope = new StructuredTaskScope<Object>()) {
    scope.fork(() -> {
        Thread.sleep(100);
        return "work";
    });
    // Forgot scope.join().
} // close still cleans up, but then throws IllegalStateException
```

The Java 24 Javadoc specifies that **the owner must execute `join`/`joinUntil` after forking**. Otherwise, `close()` still shuts down/waits for subtasks, and then throws `IllegalStateException`. Thus, `close` is **not** a valid replacement for `join` on the normal execution path. An exception thrown **before `join` is reached** still triggers cleanup via `try-with-resources`, but account for the possibility of an additional `IllegalStateException` in exception handling.

**Correct:**

```java
try (var scope = new StructuredTaskScope<Object>()) {
    var subtask = scope.fork(() -> "ready");
    scope.join();
    System.out.println(subtask.get());
}
```

### 7.2. `shutdown` Does Not Immediately Erase a Subtask

`scope.shutdown()` differs from `scope.close()`:

- `shutdown()` **initiates** cancellation: prevents new work, interrupts unfinished threads, and wakes up the owner in `join`.
- `close()` **ends** the lifecycle: guarantees waiting until child threads actually stop.
- Do not conclude that a subtask has cancelled just because `isShutdown()` returns `true`; inspect its state and the task code's responsiveness to interrupts.

**In `try-with-resources`**, `close()` is still invoked if the owner throws an exception at any point in the block, yet a subtask that **ignores interrupts** can delay or block scope closing. There is no safe, valid way to forcibly terminate an arbitrary Java thread.

### 7.3. Exceptions in the Block vs. Exceptions on Close

`try-with-resources` follows Java's exception mechanism: if the `try` body throws an exception and `close()` also throws, the exception from `close` typically becomes a **suppressed exception** on the primary exception. Therefore, when seeing indirect errors from **forgetting `join`** or **structure violations**, check `getSuppressed()` as well rather than looking only at the first exception.

## 8. Ownership, Nested Scopes, Scoped Values, and Observability

### 8.1. Wrong Owner Thread

**Do not** do the following:

```java
// Code illustrating a wrong-owner call, catching the error to observe it.
// Place inside a method declaring throws InterruptedException,
// after importing java.util.concurrent.StructuredTaskScope.
try (var scope = new StructuredTaskScope<Object>()) {
    var subtask = scope.fork(() -> "done");
    Thread helper = Thread.ofVirtual().start(() -> {
        try {
            scope.join(); // RUNTIME ERROR: helper is not the scope owner
        } catch (java.lang.WrongThreadException expected) {
            System.out.println("join from wrong owner");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    });
    helper.join();
    scope.join(); // CORRECT: owner performs join
    System.out.println(subtask.get());
}
```

This snippet demonstrates that `scope.join()` belongs to the **owner**, so calling it from an independent helper throws `WrongThreadException` even though the helper is a virtual thread. A thread **created by the scope or belonging to a child scope** may call `fork`/`shutdown` per the JDK 24 Javadoc, but **must not call `join` or `close` on behalf of the owner**. When only two concurrent tasks are needed, the most readable approach is still having the owner coordinate `fork → join → close`.

### 8.2. Nested Scopes Must Close in the Proper Order

A subtask can be the owner of a **child scope** it creates itself. To run multi-level child tasks, open and close scopes in a tree and finish within `try-with-resources` blocks. Closing a scope while nested scopes belonging to the same owner are still open, or changing scoped-value bindings out of order, can trigger `StructureViolationException`. Do not store a scope in a field and pass it to a callback to be closed at an indeterminate time.

In Java 24, **Scoped Values (JEP 487)** were also in preview and can be **structurally inherited** by `StructuredTaskScope` subtasks. When opening a scope, the owner's bindings are captured for use by subtasks; `close` ensures they do not outlive the parent binding's scope. From JDK 25 onward, Scoped Values were standardized via JEP 506, while **Structured Concurrency continued evolving independently**; verify the status and signatures for the exact JDK version.

### 8.3. Observability and Testing

Thread dumps in newer JDKs support viewing **relationships between owner and subtasks** (visibility depends on the tool, JDK version, and dump format). For example, you can capture a thread dump via:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Key metrics to inspect: **scope creation rate**, concurrent subtask count, latencies from `fork` to `join`, timeout rate, failure rate, time `close` spends waiting for cancellation, live thread count, and interrupt responsiveness. JFR and thread dumps help locate hangs, but do not prove business-level correctness without result tests.

## 9. Common Error Diagnostic Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Subtask.get()` throws `IllegalStateException` | Owner read before `join` or subtask is not `SUCCESS` | Call `join`, check `state()`, then read |
| `close()` throws `IllegalStateException` | Owner forked but did not call `join`/`joinUntil` | Ensure `join` on the normal path; check suppressed exceptions on error paths |
| `WrongThreadException` | Non-owner thread called `join`/`close`, or a thread outside the scope tree called `fork`/`shutdown` | Keep `join`/`close` on the owner; only allow owner/contained threads to `fork` and `shutdown` per Javadoc |
| `join()` returned but child threads are still running | `ShutdownOnFailure`/`ShutdownOnSuccess` shut down early | `close` still waits; verify interrupt responsiveness |
| `joinUntil(...)` throws `TimeoutException` | `Instant` deadline arrived before join condition was met | Catch error, clean up via `try-with-resources`, and apply dedicated downstream timeouts |
| Closing scope takes unusually long | Subtask blocked in native I/O or ignores cancellation | Fix blocking point, add timeouts/interruptible I/O; do not treat `close` as "kill" |
| `StructureViolationException` | Improperly nested scopes or scoped values | Preserve LIFO closing order; do not let scope escape its lexical block |
| `class StructuredTaskScope.ShutdownOnFailure not found` on JDK 25+ | Java 24 API **changed** | Migrate to `StructuredTaskScope.open(...)` and `Joiner` policies of target JDK |
| `--enable-preview` fails to enable Java 24 examples on JDK 27 | Preview is **per release**, with no backward API compatibility guarantee | Recompile and update code per JDK 27 Javadoc |
| Application is slow despite virtual threads | External service, locks, connection pool, or blocking I/O | Distinguish throughput/latency/resource limits; do not blame the scope for everything |

## 10. Upgrading: Keep the Concepts, Replace with the New JDK's Exact API

### 10.1. The Java 25 Turning Point

Starting with **Java 25 (JEP 505)**, `StructuredTaskScope` no longer has Java 24's public constructors and nested policy classes. Instead, the API uses **`StructuredTaskScope.open(...)`** and **`StructuredTaskScope.Joiner`**. `join()` carries the scope's outcome, and fail-fast policy is handled differently from JDK 24's `join().throwIfFailed()`. Versions 26/27 continued modifying `Joiner` signatures, return types, and exceptions. Therefore, **do not** upgrade the Java runtime while leaving Java 24 source code untouched.

### 10.2. Separate Example for Java 27 — Do Not Use to Run on Java 24

**Example illustrating only the JDK 27 (JEP 533) API shape:**

```java
import java.util.concurrent.StructuredTaskScope;

public class Scope27 {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var left = scope.fork(() -> "left");
            var right = scope.fork(() -> 27);

            scope.join(); // on JDK 27 may throw ExecutionException
            System.out.println(left.get() + " / " + right.get());
        }
    }
}
```

On **JDK 27**, try:

```bash
javac --enable-preview --release 27 Scope27.java
java --enable-preview Scope27
```

Sample output: `left / 27`. This example uses **`StructuredTaskScope.open()`**, not the old `ShutdownOnFailure`. The Java 27 Javadoc describes the scope as a **sealed interface with three type parameters** `<T, R, R_X extends Throwable>`, where the third parameter binds to `join`'s exception. Remember to read **the exact documentation** when porting code for Java 25, 26, or 27: do not lump them together as "one identical `open` API".

### 10.3. JDK 28: JEP 543 Integrated, Not Yet GA

JEP 543 was **integrated into the JDK 28 development branch in October 2026** to make Structured Concurrency a standard API **no longer in preview**, based on the Java 27 API design. As of **29/11/2026**, the latest released GA version is **JDK 27**, so:

- When writing documentation for **Java 24**, always retain the **Fourth Preview** label and Java 24 constructor patterns.
- When **deploying today** on JDK 27, preview must still be enabled and tested against JEP 533.
- When trying **JDK 28 Early Access**, check the actual Javadoc/build and treat it as an experimental environment; **do not describe JDK 28 as an already-released GA version**.
- Once JDK 28 reaches GA, prioritize reading the release specification to decide on removing preview flags and finalizing integrations.

In production systems needing stability that cannot yet depend on a preview API, keep business flows using **virtual threads (final since Java 21)** and `Executors.newVirtualThreadPerTaskExecutor()`, using `Future.get()`/`cancel(true)` inside `try-with-resources`, while explicitly checking results, timeouts, cancellation, and ensuring task completion. However, `ExecutorService` **does not automatically provide full structured concurrency policies like `StructuredTaskScope`**; the replacement must be designed and tested so subtasks are not leaked. Falling back to manual thread creation without lifecycle management is not recommended.

### 10.4. Checklist When Reviewing a Scope

1. **Record the exact JDK version and JEP**: JDK 24/499, 25/505, 26/525, 27/533, or JDK 28 EA/543.
2. **Verify the owner** opens the scope, calls `join`, and calls `close`; `fork`/`shutdown` may be called by the owner or a contained thread in the scope (on JDK 24), but never hand the scope to an arbitrary thread or delegate closing to another thread.
3. **Fork first, join later:** do not read `Subtask.get()` prematurely; do not treat `close` as a substitute for `join`.
4. **Pick the right policy:** all results, fail-fast, or first-success; do not mix Java 24 `ShutdownOn...` signatures with 25+ `Joiner`.
5. **Address cooperative cancellation:** subtasks must return/exit promptly after interruption; apply timeouts to HTTP/DB/native APIs as needed.
6. **Maintain closing order of nested scopes**, handle suppressed exceptions too, and ensure scoped-value bindings do not escape scope.
7. **Test failure paths:** one subtask fails, all fail, one subtask hangs, owner interrupted, timeout, and exceptions thrown between forks.
8. **Compile/run on the target JDK**, using the right `--enable-preview` for still-preview releases; measure latency, resources, and retry/cancellation paths.

## 11. Official Documentation and Version-Specific Sources

1. [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): **Java 24** scope and goal of bounding subtask lifetimes.
2. [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): guide to creating scopes in `try-with-resources`, `fork`, `join`, and the two common policies.
3. [Java 24 Javadoc — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `join`, `joinUntil`, `shutdown`, `close`, owner-only rules, and nesting structure.
4. [Java 24 Javadoc — ShutdownOnFailure](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html), [ShutdownOnSuccess](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html), [Subtask](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): Java 24 states and policies.
5. [Oracle JDK 25 — Structured Concurrency](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html) and [Java 25 Javadoc — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): **milestone shifting the API to `open` and `Joiner`**.
6. [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), [Java 27 Javadoc — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **JEP 533 — Seventh Preview**, current GA status.
7. [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543) and [OpenJDK review of JEP 543 implementation](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html): finalization integrated into **JDK 28 in development**, not synonymous with Java 28 GA.
