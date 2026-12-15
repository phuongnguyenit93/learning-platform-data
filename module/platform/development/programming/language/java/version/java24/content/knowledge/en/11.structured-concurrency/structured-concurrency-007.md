# Owner Thread Rules, Scope Closing, and `StructureViolationException`

> **Chapter:** Structured Concurrency · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson explains the lifecycle, ownership, and structural integrity of `StructuredTaskScope`, focusing on three practical questions: **Who is allowed to fork/join/close? Why must `close` wait for subtasks to finish? When does `StructureViolationException` occur?** The primary examples use the **JDK 27 (JEP 533, Seventh Preview)** API; JDK 24 differences are explicitly noted for upgrading source code and avoiding applying old preview syntax to new projects.

## 1. Current Status: Structured Concurrency Is Still Preview

**Structured Concurrency has not become a standard API in Java 24 or Java 27.** It is an API family designed to bind the lifecycle of child tasks to a parent work scope, improving error control, task cancellation, observability, and `ScopedValue` sharing.

| Java Release | JEP | Status / API Shape | Significance for This Lesson |
| --- | --- | --- | --- |
| **JDK 24** | [JEP 499](https://openjdk.org/jeps/499) | **Fourth Preview**; `StructuredTaskScope<T>` is a **class**, instantiated via constructors, with `ShutdownOnFailure`/`ShutdownOnSuccess` | Understand legacy Java 24 code and owner/scope-closing rules |
| **JDK 25** | [JEP 505](https://openjdk.org/jeps/505) | **Fifth Preview**; redesigned as a **sealed interface** with `open(...)` and `Joiner` | JDK 24 source code usually needs edits to compile |
| **JDK 26** | [JEP 525](https://openjdk.org/jeps/525) | **Sixth Preview**; further refinement of join and error mechanisms | Do not assume identical signatures with JDK 25 |
| **JDK 27** | [JEP 533](https://openjdk.org/jeps/533) | **Seventh Preview**; `StructuredTaskScope<T,R,R_X extends Throwable>` | Latest API to demonstrate as of 11/2026 |

Verification sources: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [JDK 24 `StructuredTaskScope` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), and [JDK 27 `StructuredTaskScope` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

**Enduring design principle:** Run related subtasks inside **a scope with clear entry/exit boundaries**, so the parent execution does not pass the scope's end while subtasks managed by the scope are still running. **Points to check per release:** constructors, generic types, join policies, timeouts, callbacks, and checked exceptions. Because it remains preview, it may change or be withdrawn in future releases.

On **JDK 27**, compiling and running examples requires:

```text
javac --enable-preview --release 27 OwnerScopeDemo.java
java --enable-preview OwnerScopeDemo
```

These commands require **JDK 27 itself**, not simply another JDK with `--release 27` passed arbitrarily. For Java 24 preview, replace both compiler and runtime with JDK 24 and `--release 24`, and **switch source code to the JDK 24 API**. Java 24 is no longer a long-term supported runtime option; use it only for reproducing/testing the older version.

## 2. Model: A Scope Creates a Task Tree with a Bounded Lifecycle

A request may need to run two tasks in parallel: fetching a customer profile and reading inventory. Structured concurrency's goal is that both subtasks **belong to** a single request invocation; upon exiting the request, no "orphan" scope threads remain running.

```mermaid
flowchart TD
    A["Owner thread: handles request"] --> B["open scope S"]
    B --> C["fork T1: fetch profile"]
    B --> D["fork T2: read inventory"]
    C --> E["Scope S manages T1 and T2"]
    D --> E
    E --> F["Owner calls join()"]
    F --> G["Handle results / errors / cancellation"]
    G --> H["close() in try-with-resources"]
    H --> I["Exit block once subtasks have terminated"]
```

### Roles That Must Not Be Conflated

- **Owner thread**: **the exact thread that created/opened the scope**. `main` can be an owner, and a virtual thread forked inside another scope can also open its own **new child scope** and become the owner of that new scope.
- **Subtask thread**: the thread created by `fork(Callable)` or `fork(Runnable)` to run child work. Typically the API uses **virtual threads** by default.
- **Parent/child scope**: a scope opened inside a still-live scope, or a scope opened by a subtask, forming a nesting relationship. This is a **lifecycle relationship**, not merely an object-tree relationship.
- **Joiner (JDK 25+)**: determines when an outcome is satisfied, how the rest are cancelled, and whether `join()` returns a result or throws an error. `Joiner` does not change the owner thread's identity.
- **Close**: closes the scope, cancels unfinished work (if needed), and **waits for the scope's threads to terminate** before finishing the close operation.

**One scope has a single owner; multiple threads may reside in its task tree.** The fact that a subtask "belongs to" a scope does not grant that thread permission to call `close()`, `join()`, or `fork()` on **that same scope** when using the JDK 27 API.

## 3. Owner Rules in the JDK 27 API

In **JDK 27**, the `StructuredTaskScope` Javadoc states clearly:

> `fork`, `join`, and `close` may only be called by the **owner thread**, i.e., the thread that opened the scope.

| Method / Operation | Who May Call It in JDK 27? | Notes |
| --- | --- | --- |
| `StructuredTaskScope.open(...)` | Any appropriate thread | The thread calling `open` **becomes the owner of the new scope** |
| `scope.fork(Callable/Runnable)` | **Owner of that scope** | Only in the phase before `join`; scoped value bindings must be consistent |
| `scope.join()` | **Owner of that scope** | Receives outcome per policy; default is all succeed or first failure |
| `scope.close()` | **Owner of that scope** | Usually via `try-with-resources`; always waits for subtasks to finish |
| `Subtask.get()` | Per handle contract after outcome | Access after successful `join` and policy check; do not use as a substitute for `join` |
| Creating a child scope in subtask code | **Thread running the subtask** | The subtask becomes the owner of **the child scope it opens** |
| Closing parent thread's scope from a subtask | **No** | Throws `WrongThreadException` per JDK 27 Javadoc |

**Important change from JDK 24:** Java 24 Javadoc allowed `fork` to be called by **the owner or a thread within the scope tree**; `join` and `close` remained owner-only. On **JDK 25–27**, `fork` is also restricted to the owner only. Therefore, JDK 24 code where a subtask calls `parentScope.fork(...)` will throw `WrongThreadException` on JDK 27. Upgrade path: **open a child scope directly inside the subtask**, rather than manipulating the parent thread's scope.

Sources: [JDK 24 `StructuredTaskScope.fork`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 `StructuredTaskScope.fork`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

### Why Is Single Ownership the Right Constraint?

If multiple threads simultaneously decide when to fork, join, and close a single scope, state easily runs into issues:

1. Thread A thinks enough subtasks have been forked and starts computing the result.
2. Thread B forks more work, or closes the scope prematurely.
3. Child threads outlive the intended lifecycle; results or exceptions are no longer uniformly supervised.

The **single-owner** model eliminates many lifecycle race conditions. It **does not automatically synchronize** mutable data shared among subtasks: you must still follow the Java Memory Model, immutable objects, or appropriate synchronization APIs.

## 4. Correct Example on JDK 27: open → fork → join → close

Create `OwnerScopeDemo.java`, run on **JDK 27 with preview enabled**:

```java
import java.util.concurrent.StructuredTaskScope;

public class OwnerScopeDemo {
    record Dashboard(String profile, int remaining) {}

    static String fetchProfile() throws InterruptedException {
        Thread.sleep(80);             // Simulates an interruptible I/O call.
        return "customer-17";
    }

    static int fetchInventory() throws InterruptedException {
        Thread.sleep(40);
        return 12;
    }

    static Dashboard loadDashboard() throws Exception {
        // The thread executing loadDashboard() becomes the owner.
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(OwnerScopeDemo::fetchProfile);
            var inventory = scope.fork(OwnerScopeDemo::fetchInventory);

            scope.join();              // Owner waits for outcome.
            return new Dashboard(profile.get(), inventory.get());
        }                               // Owner calls close() whether body returns or throws.
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard());
        // Dashboard[profile=customer-17, remaining=12]
    }
}
```

```text
javac --enable-preview --release 27 OwnerScopeDemo.java
java --enable-preview OwnerScopeDemo
```

Explanation:

1. `StructuredTaskScope.open()` in JDK 27 returns a scope with the default policy: wait for all subtasks to succeed, or cancel the scope on subtask failure and throw `ExecutionException`.
2. `scope.fork(...)` is called twice by the **owner**, creating two subtasks (virtual threads by default). The methods return `String` and `int`; returning different types is valid with appropriate scope type inference.
3. `scope.join()` is the explicit wait point for the outcome. Upon successful join, `profile.get()` and `inventory.get()` retrieve the results.
4. `try-with-resources` calls `close()` on **the same owner** even on return or exception. The scope is not exited before subtasks it created have finished.

**Do not assume** `join()` means "every subtask returned a successful result". A Joiner may **cancel/short-circuit**, causing `join()` to complete with an outcome while some threads are still handling interruption. `close()` is the boundary guaranteeing scope-managed threads are no longer running when exiting the block.

### Handling Subtask Failures with the Default Policy

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String load() throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> { throw new IllegalStateException("remote failed"); });
        scope.fork(() -> { Thread.sleep(500); return "ok"; });
        scope.join();               // May throw ExecutionException.
        return "all good";
    } catch (ExecutionException e) {
        // e.getCause() is the error from the failed subtask.
        return "fallback for: " + e.getCause().getClass().getSimpleName();
    }
}
```

This is a **method pattern** (place inside a class to run), illustrating that subtask failures pass through `join()` as an outcome; `close()` still waits for remaining threads to stop. If child work does not respond to `interrupt`, closing can be delayed long or forever: use I/O timeouts, proper cancellation, and do not swallow interrupts.

## 5. Scope Closing Rule: Always Exit Scopes Inside-Out

**`StructureViolationException`** is a runtime exception thrown when the structured concurrency mechanism detects that **scope/binding lifetimes no longer follow proper structure**. Two cases highlighted by the Javadoc:

1. **Closing a parent scope while a child scope is still open.**
2. **Closing a scope while scoped value bindings established after opening the scope are still active** (for instance, opening a scope outside `ScopedValue.where(...).run(...)`, then closing the scope inside the binding block).

The Javadoc specifies that `close()` **closes the associated constructs before throwing `StructureViolationException`**; it may automatically close child scopes in **reverse order of opening**. Do not rely on that cleanup behavior to write improperly structured code: it prevents leaked resources, yet does not make an invalid lifecycle valid.

### 5.1. Correct: Use Nested `try-with-resources`

```java
import java.util.concurrent.StructuredTaskScope;

static String nestedScopes() throws Exception {
    try (var outer = StructuredTaskScope.open()) {
        var part = outer.fork(() -> {
            // The thread running part is the OWNER of inner, not outer.
            try (var inner = StructuredTaskScope.open()) {
                var leaf = inner.fork(() -> "leaf result");
                inner.join();
                return leaf.get();  // Inner closes before part returns its result.
            }
        });

        outer.join();
        return part.get();           // Outer closes after the subtask finishes.
    }
}
```

The natural order is **open outer → open inner → close inner → close outer**. When a child scope is opened on a child thread, the closing boundary must still finish **on inner's owner thread** before that task is considered complete.

```mermaid
sequenceDiagram
    participant O as Outer owner
    participant S as Outer subtask
    participant L as Inner subtask
    O->>O: open outer
    O->>S: outer.fork
    S->>S: open inner (S is owner)
    S->>L: inner.fork
    S->>S: inner.join()
    L-->>S: result / finish
    S->>S: inner.close()
    S-->>O: result / finish
    O->>O: outer.join()
    O->>O: outer.close()
```

### 5.2. Wrong: Closing Outer While Inner Is Still Open

```java
// WRONG illustration: do not use in applications.
var outer = StructuredTaskScope.open();
var inner = StructuredTaskScope.open();
outer.close();  // StructureViolationException: inner is not closed yet.
```

This bad snippet deliberately omits `try-with-resources` to demonstrate the error. In real code, use nested `try` blocks as in the previous example. Never write `catch (StructureViolationException ignored)` to "permit" arbitrary closing orders; the exception signals a lifecycle bug.

**Note:** `StructureViolationException` does not mean the JVM always throws immediately at the first invalid scope line. The API may detect the violation **at close or at fork**, after performing cleanup. Do not rely on when the exception is observed to assume all threads are already safe: check the `close` contract and test actual cancellation.

## 6. `ScopedValue` and the Obligation to Preserve Bindings on Fork/Close

`ScopedValue` provides a way to carry context across dynamic scopes. Since **JDK 25**, `ScopedValue` has been a standard API; meanwhile **JDK 27 Structured Concurrency remains in preview**. A scope captures the bindings in effect **when the scope is opened** so they can be inherited by its subtasks.

**Key rules:**

- Establish bindings **before opening the scope** if subtasks should inherit them.
- Fork only when **current bindings match the bindings captured when the scope was opened**; otherwise, `fork` may throw `StructureViolationException`.
- Close the scope **before exiting the binding's dynamic extent**; opening a scope outside a binding and closing it inside a new binding violates structure.
- Shared values should be **immutable**, or access must be synchronized if mutable. `ScopedValue` passes context; it does not replace locks/`volatile`.

### 6.1. Correct: Binding Wraps the Scope

```java
import java.util.concurrent.StructuredTaskScope;

public class RequestContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String withRequestId(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var first = scope.fork(() -> REQUEST_ID.get() + "/first");
                var second = scope.fork(() -> REQUEST_ID.get() + "/second");
                scope.join();
                return first.get() + ", " + second.get();
            }
        });
    }

    public static void main(String[] args) throws Exception {
        System.out.println(withRequestId("req-42"));
        // req-42/first, req-42/second
    }
}
```

```text
javac --enable-preview --release 27 RequestContextDemo.java
java --enable-preview RequestContextDemo
```

Here, `REQUEST_ID` is already bound when the owner thread calls `open()`. Every new subtask inherits that value. `scope.close()` executes before `ScopedValue.where(...).call(...)` returns and **unbinds** it.

### 6.2. Wrong: Changing Bindings After Opening Scope and Then Forking

```java
// WRONG illustration regarding binding structure.
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void badBindings() {
    try (var scope = StructuredTaskScope.open()) {
        ScopedValue.where(USER, "duke").run(() -> {
            scope.fork(() -> USER.get());
            // StructureViolationException at fork:
            // current bindings differ from bindings when scope was opened.
        });
    }
}
```

In this example, the same thread is still the owner, yet the **ambient bindings changed**, so the error is `StructureViolationException` rather than `WrongThreadException`. The fix is to move `ScopedValue.where(...)` **outside** `StructuredTaskScope.open()` as in the valid example.

### 6.3. Wrong: Closing a Scope Inside a Binding Created After the Scope

```java
// WRONG: scope opened before USER binding.
var scope = StructuredTaskScope.open();
ScopedValue.where(USER, "duke").run(() -> {
    scope.close(); // StructureViolationException at close.
});
```

The issue is not a different owner thread: it is the exact same thread, yet **the order of dynamic scopes is invalid**. Valid code must wrap `try-with-resources` inside `ScopedValue.where(...)` so the scope closes before the binding ends.

Sources: [JDK 27 `StructuredTaskScope` — Inheritance of scoped value bindings](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html), [JDK 27 `StructureViolationException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructureViolationException.html).

## 7. Distinguishing Four Commonly Confused Lifecycle Errors

| Symptom / Error | Direct Cause | Fix |
| --- | --- | --- |
| **`WrongThreadException`** | A **non-owner** thread called `fork`/`join`/`close` on a JDK 27 scope | Only the owner calls those methods; if a subtask needs its own scope, it opens a child scope |
| **`StructureViolationException`** | Inconsistent **nested scope or scoped value binding** structure | Close in LIFO order; bind before open; close before exiting binding |
| **`IllegalStateException` at `close`** | Owner **forked** subtasks but did **not attempt `join`** before closing | Always call `join` on the active path; handle failures/interrupts properly |
| **`IllegalStateException` at `fork`/`join`** | Calling `fork` after `join`; invalid repeated `join`; or scope already closed | Maintain `open → fork* → join → close` order |
| **`InterruptedException` at `join`** | Owner interrupted while waiting for outcome | Handle cancellation, preserve interrupt policy; `close` still waits for subtasks to finish |
| **`ExecutionException` at default `join`** | A subtask failed or configured timeout expired | Inspect `getCause()`, handle by cause; do not treat this as a structural error |
| Early `Subtask.get()` or when task has not succeeded | Reading result before outcome is confirmed | Wait for policy-guided `join` before reading appropriate results |

### 7.1. Missing `join` Still Requires Cleanup

```java
// WRONG in JDK 27: forked without joining.
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        Thread.sleep(200);
        return "done";
    });
} // close(): cancels and awaits subtask, THEN throws IllegalStateException.
```

Using `try-with-resources` **does not waive the responsibility to call `join`**. `close()` cleans up safely and then throws `IllegalStateException` to flag that a required protocol step was skipped.

Notably, if the body already threw another exception, `close()` is called automatically; Java may attach any exception from `close` as a **suppressed exception** on the primary error. When investigating, check **both `Throwable.getCause()` and `Throwable.getSuppressed()`**. Do not assume the absence of a top-level `StructureViolationException` means no violation occurred.

### 7.2. Another Thread Cannot Close the Scope "On Behalf" of the Owner

```java
// WRONG: outer was opened by owner on thread A.
try (var scope = StructuredTaskScope.open()) {
    var child = scope.fork(() -> {
        // If attempting scope.close() or scope.join() here:
        // -> WrongThreadException because child runs on thread B.
        return 42;
    });
    scope.join();
    System.out.println(child.get());
}
```

Do not pass a `StructuredTaskScope` to another executor and ask that executor to `close()` it. Pass **data/work** instead, and let the chosen owner thread manage the entire scope lifecycle. The owner rule protects structure even when child threads are virtual threads.

### 7.3. One Join, Then Handle Outcome

JDK 27 allows calling `join()` **once** to retrieve the result or exception, **except** when the previous call threw `InterruptedException`. Do not use `join` in a multi-iteration polling loop. If you need status monitoring before join, use appropriate telemetry/data rather than violating the protocol.

**Correct:** after all `fork`s, the owner calls `join`, reads the policy result, and closes the scope. **Wrong:** forking after join, calling join repeatedly to "wait longer", or reading results before having an outcome.

## 8. Cancelling Subtasks, Interrupts, and Risk of `close` Hanging

When a scope is cancelled (e.g., a subtask fails under the default policy), the API attempts to **interrupt** unfinished subtasks. However, **`Thread.interrupt` is a cooperative request**, not a forced kill command; child code might be waiting on uninterruptible I/O or looping while ignoring the interrupt signal.

`close()` in JDK 27 **waits for all threads created by the scope to terminate**, even when `join()` already threw `ExecutionException` or was interrupted. Thus, if a subtask never finishes, **`close` can wait indefinitely**. Structure enforces lifecycle bounds and makes errors observable, yet does not replace real timeouts, deadlines, cancellation handling, and backpressure.

### Pattern for an Interrupt-Cooperative Subtask

```java
static String cancellableWork() throws InterruptedException {
    for (int attempt = 0; attempt < 10; attempt++) {
        // Simulated I/O wait; Thread.sleep throws InterruptedException when interrupted.
        Thread.sleep(100);
    }
    return "done";
}
```

At the `Callable` boundary, you can let `InterruptedException` propagate out for the scope to handle. If the API design forces catching the error:

```java
static String workWithCleanup() {
    try {
        return cancellableWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Release local resources if any.
        throw new IllegalStateException("Work cancelled", e);
    }
}
```

Never catch `InterruptedException` and **loop infinitely** or keep sleeping unconditionally, as that defeats cancellation. If cleanup itself could take very long, evaluate timeouts and cancellation in the underlying I/O library.

### Timeout in the JDK 27 API

JDK 27 configures timeouts **from when the scope is opened**:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

static String withTimeout() throws Exception {
    try (var scope = StructuredTaskScope.open(
            cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
        var task = scope.fork(() -> {
            Thread.sleep(100);
            return "ok";
        });
        scope.join();
        return task.get();
    }
}
```

If a timeout occurs while waiting for subtasks, the default `join` may throw `ExecutionException` with **`CancelledByTimeoutException` as its cause**. Even after a timeout occurs, `close` still must wait for subtasks to stop; it is **not a hard guarantee on exit time** if a subtask refuses to cancel.

On **JDK 24**, the old API used `joinUntil(Instant)`; on **JDK 27**, use `open(config -> config.withTimeout(Duration))`. Do not copy `joinUntil` calls verbatim across preview versions.

Sources: [JDK 27 `StructuredTaskScope` — Configuration and close](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

## 9. JDK 24 Code Requiring Migration When Upgrading to Newer JDKs

**JDK 24 (JEP 499) example for reading legacy code**, not recommended syntax for JDK 27 projects:

```java
// Applies only to JDK 24 preview API.
import java.util.concurrent.StructuredTaskScope;

static String fetchBoth24() throws Exception {
    try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
        var a = scope.fork(() -> "A");
        var b = scope.fork(() -> "B");
        scope.join();
        scope.throwIfFailed();
        return a.get() + b.get();
    }
}
```

Equivalent expression in **JDK 27 (JEP 533)**:

```java
// JDK 27 preview API; requires --enable-preview.
import java.util.concurrent.StructuredTaskScope;

static String fetchBoth27() throws Exception {
    try (var scope = StructuredTaskScope.open()) {
        var a = scope.fork(() -> "A");
        var b = scope.fork(() -> "B");
        scope.join(); // Default joiner throws ExecutionException if a subtask fails.
        return a.get() + b.get();
    }
}
```

| Task | JDK 24 | **JDK 27** |
| --- | --- | --- |
| Instantiate default scope | `new StructuredTaskScope<>()` | `StructuredTaskScope.open()` |
| "All succeed or report error" | `new StructuredTaskScope.ShutdownOnFailure()` + `join` + `throwIfFailed` | `StructuredTaskScope.open()` + `join` (reports failure by default) |
| "First successful result" | `new StructuredTaskScope.ShutdownOnSuccess<T>()` | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` |
| Timeout | `joinUntil(Instant)` | `open(cf -> cf.withTimeout(Duration))` |
| Custom policy | Subclass `StructuredTaskScope`, override `handleComplete` | Implement `Joiner` per new contract |
| Permission to call `fork` | Owner **or contained thread** | **Owner only** |
| Permission to call `join`/`close` | **Owner only** | **Owner only** |
| Scope closing structure | LIFO; `StructureViolationException` | **Still LIFO**; `StructureViolationException` |
| Preview flag | Yes, on **JDK 24** | Yes, on **JDK 27** |

**Why check migration early?** Sources compiled with Java 24 preview APIs typically have class-file **`major=68, minor=65535`**, runnable only on a **Java 24 JVM with preview enabled**. A JDK 27 JVM is not permitted to load preview bytecode from another release. You must **update the source code and recompile** on JDK 27, not merely tweak `--enable-preview` or swap `JAVA_HOME`.

Also do not assume Structured Concurrency is a standard API simply because **virtual threads were standardized in Java 21**, **Stream Gatherers/Class-File API were standardized in Java 24**, or **Scoped Values were standardized in Java 25**. These are **independent features with different support lifecycles**.

## 10. Structural Testing and Practical Observability

### Test Matrix for Code Using Scopes

| Test Case | What to Verify |
| --- | --- |
| Owner opens, forks two subtasks, joins, closes in order | No structural exceptions; accurate results |
| One subtask throws an exception | `join` delivers proper exception/cause per joiner; other subtasks cancelled per policy |
| Owner interrupted while joining | `InterruptedException` raised; `close` still waits for tasks to stop |
| Subtask ignores interrupt | Close is delayed; system needs I/O timeouts and mitigation |
| Subtask calls parent's `scope.close()` | `WrongThreadException` on JDK 27 |
| Owner calls `fork` after `join` | `IllegalStateException` |
| Scope forked tasks without attempting join | `close` cleans up and then throws `IllegalStateException` |
| Closing outer while inner is still open | `StructureViolationException`; investigate nested scope structure |
| Forking when scoped bindings differ from open time | `StructureViolationException` |
| Opening scope before binding then closing inside binding | `StructureViolationException` |
| `ScopedValue` inheritance in proper order | Subtasks observe expected value; scope closes before binding exits |
| Unmodified JDK 24 source run on JDK 27 toolchain | API/compile or preview-version errors; have migration plan |

For **tests intentionally throwing exceptions**, run them in dedicated test cases to assert exception types. Never leave invalid examples in production code expecting "the system to self-heal". For concurrency tests, use `CountDownLatch` or `Semaphore` to coordinate ordering; avoid tests relying on `Thread.sleep` and assuming fair scheduling.

### Observing the Scope Tree with JDK Tools

When using structured concurrency, JSON thread dumps help visualize relationships between threads/task scopes and owner threads (exact structure depends on the JVM). Run:

```text
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Look for scope names, virtual threads, joining threads, and unfinished subtasks. On JDK 27, you can name scopes/thread factories via `StructuredTaskScope.open(cf -> ...)` configuration to ease analysis; see [Oracle Java 27 — Scope Hierarchies and Observability](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

A thread dump is only a **point-in-time snapshot**, not proof against race conditions or lifecycle bugs across all runs. Combine it with request ID logging, join/close timings, cancelled task counts, downstream timeouts, and load testing.

## 11. Pre-Production Checklist

- [ ] Identify the **target JDK version**; as of 11/2026 Structured Concurrency is **still preview on JDK 27**.
- [ ] Use exact version-specific `StructuredTaskScope` signatures; do not mix JEP 499 and JEP 533.
- [ ] Enable `--enable-preview` at both **compiler and runtime** when actually using this API.
- [ ] Maintain **one clear owner** per scope; the owner controls fork, join, and close.
- [ ] Use `try-with-resources` and ensure **join after fork** on active execution paths.
- [ ] Close nested scopes in **reverse opening order**; subtasks open and close their own scopes.
- [ ] Bind `ScopedValue` **before opening the scope**, fork under the same bindings, and close before bindings exit.
- [ ] Properly distinguish `WrongThreadException`, `StructureViolationException`, `IllegalStateException`, and subtask errors.
- [ ] Subtasks must respond to interrupts/timeouts to avoid hanging `close` indefinitely.
- [ ] Test failures, cancellation, timeouts, nested scopes, scoped bindings, and performance on the **actual runtime**.
- [ ] If the project requires stable APIs or the JDK lacks Structured Concurrency preview, use standard `java.util.concurrent` components like `ExecutorService`, `Future`, and `CompletableFuture`, managing cancellation/lifecycle closing manually under an explicit contract.

## 12. Review Questions and Reasoning Scenarios

**1. Is the owner the "main thread" or "the thread that creates the scope"?** It is the thread that **opens the scope**. A child virtual thread can open another scope and become the owner of **that scope**.

**2. In JDK 27, is it valid for a subtask to call `parent.fork(...)` to add more work?** No. `fork` on the parent scope may only be called by the parent's owner. A subtask can **open its own child scope** and fork inside it.

**3. Why does `close()` sometimes throw `IllegalStateException` even after cleaning up?** Because the owner forked tasks without attempting `join` before closing. The API forces the program to acknowledge the outcome rather than silently abandoning subtasks.

**4. How does `StructureViolationException` differ from `WrongThreadException`?** `WrongThreadException` checks the **calling thread's identity**; `StructureViolationException` checks **structural ordering of scopes / scoped-value bindings**.

**5. `join()` throws `ExecutionException`; will `close()` skip waiting for remaining threads?** No. Close always waits for subtasks managed by the scope to finish; if they do not respond to cancellation, closing can wait a long time.

**6. Can JDK 24's `new StructuredTaskScope.ShutdownOnFailure()` code compile unmodified on JDK 27?** Not under the new API. In JDK 27 use `StructuredTaskScope.open()` (which has a failure policy by default) or `open(Joiner...)`; consult the documentation for the exact release.

## Official References

1. [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499) and [JDK 24 `StructuredTaskScope` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): JDK 24 model, owner restrictions, and scope closing.
2. [JEP 505 — Fifth Preview](https://openjdk.org/jeps/505), [JEP 525 — Sixth Preview](https://openjdk.org/jeps/525), [JEP 533 — Seventh Preview](https://openjdk.org/jeps/533): API changes across recent releases.
3. [JDK 27 `StructuredTaskScope` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): owner, lifecycle, `join`, `close`, cancellation, scoped values, `StructureViolationException`.
4. [JDK 27 `StructureViolationException` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructureViolationException.html): structural errors in the preview API.
5. [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): open/fork/join/close mechanisms, joiners, configuration, and task-tree observability.
6. [JDK 27 `ScopedValue` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): scoped bindings and sharing across child threads.
7. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) and [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): verifying **Fourth Preview** and **Seventh Preview**.
8. [Java SE 27 — Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): interruption semantics and cooperative requirement for thread cancellation.

> **Takeaway:** Structured Concurrency is a **preview API** through JDK 27; the enduring rules are **a scope with a defined owner, controlled forking, joining for outcomes, close waiting for subtasks, and nested closing of scopes/bindings**. `WrongThreadException` reports a wrong-thread operation; `StructureViolationException` reports breaking scope/binding structure. When upgrading from Java 24, migrate to the target version's API and re-test the entire protocol rather than merely swapping the JDK runtime.
