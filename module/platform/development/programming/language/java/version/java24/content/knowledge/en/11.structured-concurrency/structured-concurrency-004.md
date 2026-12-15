# `ShutdownOnFailure` and Error Propagation with `throwIfFailed`

> **Chapter: Structured Concurrency — Java 24.** In **JDK 24**, **JEP 499 (Structured Concurrency, Fourth Preview)** provides `StructuredTaskScope.ShutdownOnFailure` to run multiple subtasks and **cancel unfinished tasks if one fails**. After `join()`, `throwIfFailed()` converts a subtask failure into an error the parent task must handle. **Mandatory note when applying today (29/11/2026):** `ShutdownOnFailure` and `throwIfFailed` belong to the **historical preview API of JDK 21–24** and are **no longer in the API design from JDK 25 onward**. On **JDK 27**, Structured Concurrency is **still in preview (JEP 533)** and is used via `StructuredTaskScope.open(...)`, `Joiner`, and `join()`. The JDK 24 section below is for understanding, testing, and migrating legacy code; **starting new projects with that API is not recommended**. JDK 28 plans to finalize the feature under JEP 543 (integrated into the development branch, **not yet GA at the time of writing**).

## 1. The Problem: Multiple Tasks, One Business Outcome

Suppose an endpoint needs to fetch **account information** and **language preferences** concurrently from two services. The final result is meaningful only when **both succeed**.

If you manually spawn threads or `Future`s without a clear lifecycle protocol, several issues can arise:

- Task A fails, yet Task B keeps running, wasting resources that are no longer needed.
- The parent thread only observes errors through a `Future.get()` called later; errors from other tasks are easily missed.
- The request finishes while child tasks continue running, creating **orphan work**.
- When cancelling a request, it is unclear whether all child tasks must be awaited before returning control.

**Structured concurrency** treats a set of child tasks as **a unit with a lifecycle nested inside the parent task**. Each `StructuredTaskScope` has an **owner thread**, and closing the scope must ensure all threads belonging to the scope have finished.

```mermaid
flowchart TD
    A["Request / owner thread"] --> B["Open StructuredTaskScope"]
    B --> C["fork: fetch account"]
    B --> D["fork: fetch preferences"]
    C --> E{"Any subtask failed?"}
    D --> E
    E -->|"No"| F["join succeeds, retrieve both results"]
    E -->|"Yes"| G["Signal stop and interrupt unfinished subtasks"]
    G --> H["Owner receives error"]
    F --> I["Close scope: ensure tasks have finished"]
    H --> I
    I --> J["Request ends"]
```

This diagram illustrates the **policy when all results are required**, without promising a deterministic execution order. The timing of one subtask failing and another completing are events that can **race** against each other.

## 2. Specific JDK 24 API: `ShutdownOnFailure`

JEP 499 uses the class:

```java
java.util.concurrent.StructuredTaskScope.ShutdownOnFailure
```

This is a **preview API**. `ShutdownOnFailure` implements the following policy:

1. **Records the error of the first failing subtask** observed by the scope.
2. **Shuts down the scope** so no new tasks are started and sends an **interrupt** to still-running unfinished subtasks.
3. **Wakes up the owner** if the owner is waiting in `join()`/`joinUntil(...)`.
4. After the owner has joined, **`throwIfFailed()` throws the error** or does nothing if no subtask failed.
5. Upon exiting `try-with-resources`, **`close()` ensures waiting for remaining running subtasks to finish**, even if `join()` woke up early.

### Operations and Responsibilities

| API in **JDK 24** | Meaning | Notes |
| --- | --- | --- |
| `new StructuredTaskScope.ShutdownOnFailure()` | Opens a scope with a stop-on-failure policy | Creates a **virtual thread** for each `fork` by default |
| `scope.fork(Callable<T>)` | Starts a subtask returning `T` | Returns `Subtask<T>`, which in JDK 24 also implements `Supplier<T>` |
| `scope.join()` | Owner waits until all subtasks finish **or a subtask fails/shuts down** | **Does not automatically throw `ExecutionException`** when a subtask fails |
| `scope.throwIfFailed()` | After join, converts the first subtask error into an error at the owner | Throws `ExecutionException` with the original error as **cause** |
| `scope.throwIfFailed(mapper)` | Converts the original error into an application-chosen exception | Mapper is invoked with the first `Throwable` |
| `scope.joinUntil(Instant)` | Join with a deadline | Can throw `TimeoutException` or `InterruptedException` |
| `scope.close()` | Closes scope, shuts down, and waits for subtasks to terminate | Does not equate to forcibly killing uncooperative tasks |

Key point: **`join()` and `throwIfFailed()` have two distinct roles in JDK 24**. `join()` is the synchronization point allowing the owner to observe completion/shutdown policy; `throwIfFailed()` is the point for **checking and propagating business errors**. Simply calling `join()` and then reading every subtask's result is **not enough**.

## 3. Correct Sequence: `fork → join → throwIfFailed → get`

Core JDK 24 snippet:

```java
try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
    Supplier<String> name = scope.fork(() -> fetchName());
    Supplier<Integer> score = scope.fork(() -> fetchScore());

    scope.join();          // Wait for all to succeed, or wake up on error.
    scope.throwIfFailed(); // Check for errors BEFORE reading results.

    // Reached only when both tasks succeeded.
    return name.get() + ": " + score.get();
}
```

`name` and `score` are handles returned by `fork`, not lazy `Supplier`s: **the subtasks are already running upon fork**. `get()` only returns the result of a successful subtask; if the subtask is incomplete, failed, or the owner has not joined, it can throw `IllegalStateException`.

**Why does order matter?** `join()` may return **before** every subtask actually terminates if a task fails and the policy shuts down the scope. `throwIfFailed()` lets the owner know an error occurred **before** calling `get()` on another subtask that may have been cancelled.

### State Table

| Situation | `ShutdownOnFailure.join()` | `throwIfFailed()` | Safe to read both `get()`? |
| --- | --- | --- | --- |
| Both succeed | Returns when complete | Does not throw | Yes |
| One subtask throws an exception | May return early after scope shutdown | **Throws `ExecutionException`** | No; do not proceed to reading results |
| Multiple subtasks fail close together | May return early | Records only **the first error** per policy | No |
| Owner interrupted during join | `join()` throws `InterruptedException` | Not called on normal execution path | No |
| `joinUntil` deadline expires | `joinUntil` throws `TimeoutException` | Not called unless application handles it explicitly | No |

**Do not use `join` assuming it behaves like `CompletableFuture.allOf` or carries errors the same way.** The JDK 24 API policy clearly separates the join step from the exception-throwing step.

## 4. Complete Example: Success and Failure with JDK 24

Create **`ShutdownOnFailure24.java`**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.function.Supplier;

public class ShutdownOnFailure24 {

    record Account(String owner, int id) {}

    static Account fetchAccount(boolean fail) throws InterruptedException {
        Thread.sleep(30);
        if (fail) {
            throw new IllegalStateException("Cannot reach Account Service");
        }
        return new Account("An", 42);
    }

    static String fetchLocale() throws InterruptedException {
        Thread.sleep(100);
        return "vi";
    }

    static String assemble(boolean fail)
            throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            Supplier<Account> account = scope.fork(() -> fetchAccount(fail));
            Supplier<String> locale = scope.fork(ShutdownOnFailure24::fetchLocale);

            scope.join();
            scope.throwIfFailed();

            // Access only when both subtasks succeed.
            return account.get().owner() + "#" + account.get().id()
                    + ", locale=" + locale.get();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println("OK: " + assemble(false));
            assemble(true);
        } catch (ExecutionException e) {
            Throwable original = e.getCause();
            System.out.println("ERROR: " + original.getClass().getSimpleName()
                    + " - " + original.getMessage());
        }
    }
}
```

**Compile and run this snippet only on JDK 24 (Fourth Preview):**

```sh
java --version
javac --version

javac --enable-preview --release 24 ShutdownOnFailure24.java
java --enable-preview ShutdownOnFailure24
```

Valid output:

```text
OK: An#42, locale=vi
ERROR: IllegalStateException - Cannot reach Account Service
```

Explanation:

- On `assemble(false)`, both calls succeed; `join` completes, `throwIfFailed` does nothing, and the data is combined.
- On `assemble(true)`, `fetchAccount` throws `IllegalStateException`; `ShutdownOnFailure` records the failure, shuts down, and **interrupts** `fetchLocale` if it is not yet complete.
- `throwIfFailed` throws **`ExecutionException`** wrapping the original error. The caller reads `e.getCause()` to identify the business error.
- `try-with-resources` still **waits for subtasks to finish** before exiting the scope. Do not depend on exact cancellation speed or assume `fetchLocale` is interrupted on every single run.

`Thread.sleep` only simulates interruptible I/O. When moving to real HTTP/DB calls, check the I/O API, client timeouts, cancellation support, and resource-closing policy of the library in use.

## 5. How Does `throwIfFailed()` Propagate Errors?

### Zero-Argument Form

```java
scope.join();
scope.throwIfFailed(); // throws ExecutionException
```

If there are no errors, the method **returns normally**. If a subtask failed, the scope throws `ExecutionException` with:

- `e.getCause()`: the **`Throwable` thrown by the subtask**.
- A stack trace combining the owner's error-check site and the subtask's cause. This prevents errors from being hidden in child threads.
- The selected error is the **first error recorded**, not a list of all errors; the execution order of concurrent tasks is not guaranteed.

When the application needs to classify errors:

```java
try {
    scope.join();
    scope.throwIfFailed();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof java.io.IOException) {
        // Map to dependent service unavailable error.
    }
    throw e;
}
```

This snippet assumes it is inside a method **declaring `throws ExecutionException, InterruptedException`**; whether `IOException` can appear depends on the actual `Callable`s.

### Exception Factory Form

```java
scope.join();
scope.throwIfFailed(cause ->
        new IllegalStateException("Failed to aggregate data", cause));
```

The overload `throwIfFailed(Function<Throwable, ? extends X>)` takes the **original error** as input and throws an **application-created exception**. This is useful when the service layer wants to translate subtask failures into a clear domain exception.

**Do not lose the cause** when constructing a new exception:

```java
// Avoid: loses the causal link.
scope.throwIfFailed(cause -> new IllegalStateException("Failed"));

// Better: preserve the original error as the cause.
scope.throwIfFailed(cause -> new IllegalStateException("Failed", cause));
```

In production systems, log **one context-rich error at the request boundary**, avoiding having every subtask log full stack traces and duplicating logs. Do not include tokens, personal data, or sensitive request payloads when constructing exception messages.

## 6. `joinUntil`, Timeouts, and `InterruptedException`

You can apply a deadline to waiting for subtasks in **JDK 24**:

```java
import java.time.Instant;
import java.util.concurrent.TimeoutException;

// Inside ShutdownOnFailure try-with-resources:
scope.joinUntil(Instant.now().plusSeconds(2));
scope.throwIfFailed();
```

`joinUntil` can:

- Return when all subtasks finish or when the scope shuts down due to an error.
- Throw `TimeoutException` if the deadline arrives before a result is ready.
- Throw `InterruptedException` if the owner is interrupted.

When an exception causes execution to exit `try-with-resources`, **`close()` must still wait** for subtasks to stop; this can **exceed the deadline** if child tasks do not cooperate with interruption. Therefore, **the `joinUntil` deadline is not a hard bound on total request time**.

### Child Tasks Must Cooperate on Cancellation

```java
static String queryService() throws InterruptedException {
    // Example simulating an interruptible operation.
    Thread.sleep(2_000);
    return "DONE";
}
```

If lower-level code catches `InterruptedException`, you can:

- **Propagate** `InterruptedException` when the signature allows; or
- **Restore the interrupt flag** with `Thread.currentThread().interrupt()` and then exit work per the application contract.

Do not write an infinite loop `while (true) { try { Thread.sleep(...); } catch (InterruptedException ignored) {} }` in a subtask: it can prevent the scope from ever finishing `close()`.

### Policy-Based Cancellation vs. Forcibly Stopping Threads

`ShutdownOnFailure` sends an **interrupt** to running threads, but **does not** guarantee that a waiting native operation, socket driver, or third-party library will stop immediately. Good practice coordinates:

1. Request/scope-level deadline.
2. HTTP/DB/queue client timeouts.
3. Subtask interrupt handling.
4. Cleanup via `try-with-resources` inside each subtask.
5. Metrics tracking cancelled requests and time from cancellation until all subtasks actually terminate.

## 7. Owner Thread, Closing the Scope, and Structural Integrity

Structured concurrency is not just an easier way to spawn virtual threads. It establishes **ownership and lifecycle rules**:

- **Owner thread** is the thread that created the scope; `join` and `close` are performed only by the owner. Violations can throw `WrongThreadException`.
- The scope must be **closed** before the enclosing method considers the work complete. Use `try-with-resources`.
- Once subtasks are forked, the owner must invoke `join`/`joinUntil` per contract before reading outcomes; otherwise, `get` can throw `IllegalStateException` and closing the scope can report protocol misuse.
- Subtasks can open **nested scopes**. Scopes form a parent-child tree, allowing lifetimes and certain contexts to be managed structurally.
- Closing a scope **waits for subtasks to actually finish** before the owner exits the block. This is an advantage for correctness, and also why subtasks uncooperative with cancellation are dangerous.

```mermaid
sequenceDiagram
    participant P as Owner
    participant S as ShutdownOnFailure scope
    participant A as Subtask A
    participant B as Subtask B
    P->>S: Open try-with-resources
    P->>S: fork(A), fork(B)
    S->>A: Run virtual thread
    S->>B: Run virtual thread
    P->>S: join()
    A-->>S: Throw exception
    S->>B: Interrupt if still running
    S-->>P: join wakes up
    P->>S: throwIfFailed()
    S-->>P: ExecutionException(cause=A's error)
    P->>S: close()
    Note over P,S: Wait for B to actually terminate
    S-->>P: Scope closed
```

**Be careful:** `ShutdownOnFailure` is just one **policy**. Use it when **all subtasks must succeed**. When only the fastest successful result is needed, **JDK 24**'s `ShutdownOnSuccess` policy has a different meaning; the newer API has corresponding `Joiner`s. Do not use fail-fast for work that must record every event or guarantee completion of each task.

## 8. Comparison with `Future`, `CompletableFuture`, and `ExecutorService`

| Aspect | `ShutdownOnFailure` in JDK 24 | `Future`/`ExecutorService` | `CompletableFuture` |
| --- | --- | --- | --- |
| Task scope | Subtasks reside within a lexical scope | Requires managing executor and individual futures | Can build async chains that outlive the calling scope |
| Cancellation when a subtask fails | Policy automatically shuts down and interrupts unfinished subtasks | Usually must manually `cancel(true)` remaining futures | Has its own completion rules; `cancel` does not equate to interrupting all running tasks |
| Errors | `throwIfFailed` delivers error to owner as `ExecutionException` | `Future.get()` throws `ExecutionException` per future | Often uses `CompletionException`/`ExecutionException` depending on access API |
| Lifecycle end | `close` waits for subtasks to actually finish | Caller is responsible for closing/awaiting executor | Does not inherently tie the whole chain's lifetime to the calling scope |
| API stability | **JDK 24 preview, replaced in JDK 25+** | **Standard, stable API** | **Standard, stable API** |

Not every async workflow should be converted to structured concurrency. **Long-lived background workers** or work dispatched to independent queues may need `ExecutorService`, schedulers, or message brokers with separate lifecycles. Structured concurrency fits **subtasks tightly bound to a single request/call**, where the parent outcome is only meaningful once subtasks are resolved.

## 9. API Status from Java 24 to Current Java

This section determines how to apply knowledge **without becoming outdated**.

| JDK | JEP | Status | Error Handling in the API |
| --- | --- | --- | --- |
| Java 21 | JEP 453 | First Preview | `ShutdownOnFailure` + `throwIfFailed` |
| Java 22 | JEP 462 | Second Preview | Same policy-class model |
| Java 23 | JEP 480 | Third Preview | Same policy-class model |
| **Java 24** | **JEP 499** | **Fourth Preview** | `new ShutdownOnFailure()`, `join()`, **`throwIfFailed()`** |
| **Java 25 LTS** | **JEP 505** | **Fifth Preview**, **major API change** | `StructuredTaskScope.open(...)` + `Joiner`, **errors via `join()`**, had `FailedException` |
| Java 26 | JEP 525 | Sixth Preview | `open` + `Joiner`; signature/return type changes relative to Java 25 |
| **Java 27** | **JEP 533** | **Seventh Preview** | `open()`/`Joiner`; **`join()` throws `ExecutionException`** under default policy |
| Java 28 (in development) | JEP 543 | **Finalization plan integrated**, **not yet GA as of 29/11/2026** | Expected final API matches JDK 27; do not treat experimental builds as production releases |

**Important migration warning:** you cannot copy `new StructuredTaskScope.ShutdownOnFailure()` or `scope.throwIfFailed()` into Java 25, 26, or 27 code and expect it to compile. They were replaced by **`StructuredTaskScope.open` and `Joiner` policies**. `FailedException` existed in Java 25/26 previews, but **is not the default error type of Java 27**; Java 27 uses `ExecutionException` and has a third generic type parameter for the exception thrown by `join()`. Always consult **the exact version's Javadoc**.

At the time of writing, JDK 27 is a newer GA release, though **not LTS**. Java 25 LTS makes more sense for update lifecycles if your vendor supports it; **choose versions based on maintenance policies, patches, and which preview APIs the application accepts**.

## 10. Replacement API in Java 27: Errors Emerge from `join()`

This is the **pattern to learn for currently used JDKs**, not a syntactic variant of `ShutdownOnFailure`. With **JDK 27 preview**, `StructuredTaskScope.open()` creates a scope whose default policy **waits for all subtasks to succeed or stops when one fails**, and `join()` **directly throws `ExecutionException`**.

Create **`Scope27Demo.java`**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class Scope27Demo {
    record Result(String account, int points) {}

    static String fetchAccount() throws InterruptedException {
        Thread.sleep(50);
        return "An";
    }

    static int fetchPoints(boolean fail) throws InterruptedException {
        Thread.sleep(30);
        if (fail) {
            throw new IllegalArgumentException("Could not fetch points");
        }
        return 100;
    }

    static Result query(boolean fail)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var account = scope.fork(Scope27Demo::fetchAccount);
            var points = scope.fork(() -> fetchPoints(fail));

            scope.join(); // JDK 27: throws ExecutionException when a subtask fails.

            // Runs only when join succeeds; no throwIfFailed().
            return new Result(account.get(), points.get());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(query(false));
            query(true);
        } catch (ExecutionException e) {
            System.err.println("Source error: " + e.getCause());
        }
    }
}
```

**Commands to use when compiler and runtime are genuinely JDK 27:**

```sh
javac --enable-preview --release 27 Scope27Demo.java
java --enable-preview Scope27Demo
```

Expected output includes `Result[account=An, points=100]` and an error message citing `IllegalArgumentException`; internal scheduler/interrupt events have no fixed log order.

### When to Use Modern `Joiner`?

In JDK 27, the default policy of `open()` corresponds to a joiner like **`awaitAllSuccessfulOrThrow()`**. When you need to customize the policy, use `StructuredTaskScope.Joiner`:

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

// JDK 27 snippet, inside a method that may throw Exception.
try (var scope = StructuredTaskScope.open(Joiner.<String>allSuccessfulOrThrow())) {
    scope.fork(() -> "left");
    scope.fork(() -> "right");

    java.util.List<String> results = scope.join();
    System.out.println(results); // [left, right]
}
```

In Java 27:

- `Joiner.awaitAllSuccessfulOrThrow()`: requires **all** to succeed, returns `null` from `join`, and the caller holds onto `Subtask` handles to get results.
- `Joiner.allSuccessfulOrThrow()`: requires **all** to succeed, returns **`List<T>`** in `fork` order; suitable when subtasks share the same type `T`.
- `Joiner.anySuccessfulOrThrow()`: requires **one** successful result; may cancel remaining tasks.

Do not use the list above to assume joiner names/return types in **Java 25** are identical to Java 27; the previews had significant API changes across releases.

## 11. JDK 24 vs. JDK 27 Comparison: Avoid Mixing Methods

| Need | Java 24 — JEP 499 | Java 27 — JEP 533 |
| --- | --- | --- |
| Open scope and fail-fast policy | `new StructuredTaskScope.ShutdownOnFailure()` | `StructuredTaskScope.open()` |
| Create subtask | `scope.fork(callable)` | `scope.fork(callable)` |
| Wait and detect failing subtask | `scope.join(); scope.throwIfFailed();` | **`scope.join();`** — throws `ExecutionException` |
| Customize exception on subtask failure | `scope.throwIfFailed(cause -> new MyException(cause))` | `Joiner.awaitAllSuccessfulOrThrow(cause -> new MyException(cause))` when opening scope |
| Receive results | `Subtask`/`Supplier.get()` handles after success | `Subtask.get()` after successful `join`, or result returned directly from `Joiner` |
| Deadline | `scope.joinUntil(Instant)` | Configure `withTimeout(Duration)` at `open`; timeout reported via `join()` outcome |
| Build/run flags | `--enable-preview --release 24` / `--enable-preview` | `--enable-preview --release 27` / `--enable-preview` |
| Already-compiled preview code | Java 24 preview class-file | **Must recompile from source** for Java 27 |

A **Java 24 preview `.class` file (major 68, minor 65535)** cannot be moved to a Java 25–27 JVM and run simply by adding `--enable-preview`. Preview class files are tied to their release. When upgrading, **update the API in source code**, recompile, and run tests.

## 12. Tests to Run Before Putting Into Production

| Test | How to Trigger | Expectation |
| --- | --- | --- |
| Both subtasks succeed | Mock two services returning data | Owner receives full results |
| A fails first | A throws `IllegalArgumentException` | Scope reports error and sends interrupt to remaining task if still running |
| B fails first | B throws `IOException` | Cause is B's error; do not assume completion order |
| Two failures close together | Both tasks can throw | Rely only on **first recorded failure** policy; do not assume deterministic ordering |
| Slow interruptible subtask | `sleep`, wait, or cancellable I/O | Scope exits and resources are closed after cancellation |
| Uncooperative subtask | Mock driver blocking and ignoring interrupt | Assess risk of `close` hanging; resource timeouts are mandatory |
| Caller interrupted | Interrupt owner during `join` | `InterruptedException` handled properly; subtasks cleaned up |
| Deadline | Use JDK 24 `joinUntil` or JDK 27 `withTimeout` | Timeout reported properly; no hard-deadline promise if task is uncooperative |
| Wrong preview flags | Omit `--enable-preview` or use wrong compiler release | Compiler/runtime fails in a controlled manner |
| Migration to new API | Clean build from source on JDK 27 | No remaining `ShutdownOnFailure`/`throwIfFailed`; `join()` propagates errors properly |

Do not test cancellation by **simply waiting a fixed duration and hoping the thread stopped**. Use `CountDownLatch`, mock tasks with explicit wait conditions, test-level timeouts, and verify proper resource cleanup to reduce test flakiness.

## 13. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "Java 24's `join()` automatically throws subtask errors." | With **JDK 24** `ShutdownOnFailure`, you must call **`throwIfFailed()` after `join()`** |
| "`ShutdownOnFailure` is the current Java 27 API." | **False**: replaced by `open` + `Joiner` since JDK 25 |
| "`throwIfFailed` returns the subtask's result." | **False**: returns `void`, only checks/throws errors |
| "Shutdown kills all child threads immediately." | **False**: cancels via **interrupt**, requiring subtask cooperation |
| "`join()` returned, meaning all child threads have stopped." | It can return early on error; **`close()` is what waits for all subtasks to terminate** |
| "If one subtask fails, the scope returns all errors." | Fail-fast policy keeps **the first error**, not automatically aggregating all |
| "Virtual threads or JEP 491 make cancellation instantaneous." | Unmounting from a carrier thread is different from responding to interrupt/cancellation |
| "Java 28 is already GA because JEP 543 is integrated." | **Not true as of 29/11/2026**: Integrated is a development state, not a GA release |
| "Java 24 preview runs on Java 27 with just a flag." | **False**: preview bytecode is version-bound and the API changed |
| "Structured concurrency is required for Stream Gatherers, Class-File API, or AOT." | **False**: these are independent Java capabilities |

## 14. Adoption and Upgrade Checklist

- [ ] Confirmed **a request requires all results**, making fail-fast an appropriate choice.
- [ ] For **JDK 24** code, used `fork → join → throwIfFailed → get` and `try-with-resources` properly.
- [ ] Preserved the subtask's **cause** when mapping exceptions; did not lose causal stack traces.
- [ ] Handled **`InterruptedException`**, timeouts, cancellation, and cleanup in I/O libraries.
- [ ] Did not assume `close` immediately stops an uncooperative subtask.
- [ ] Did not share mutable state across subtasks without an explicit synchronization protocol.
- [ ] When migrating to Java 25/26/27, **rewrote API calls per the exact version's Javadoc**; did not copy replaced `ShutdownOnFailure` classes.
- [ ] Verified `--enable-preview`, `--release`, JDK compiler, and runtime match for each version.
- [ ] Recompiled **source code** and tested fail-fast, timeout, interrupt, logging, and real resources.
- [ ] For production, selected a JDK **still receiving patches**, clearly assessed preview API risks, and planned transition to the final version once GA.

**Conclusion:** JDK 24's `ShutdownOnFailure` and `throwIfFailed()` express an enduring rule: **child tasks must be owned, awaited, cancelled, and reported as a single unit of work**. However, **API names and error-throwing timing changed** starting in JDK 25; in current designs, use **`StructuredTaskScope.open(...)`, `Joiner`, and `join()`** for your target JDK rather than relying on old preview syntax.

## Official References

- [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): JDK 24 specification and policies.
- [Java SE 24 — `StructuredTaskScope.ShutdownOnFailure`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): `join`, `throwIfFailed`, `joinUntil`, error semantics.
- [Java SE 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `fork`, `close`, tree structure, owner, and cancellation.
- [Java SE 24 — `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): `Supplier<T>`, `get`, `state`, `exception`.
- [Oracle Java 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): guide based on JDK 24 preview API.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): design shift to `open`/`Joiner` in JDK 25.
- [Java SE 25 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `Joiner`, `FailedException` in version 25.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): preview status in JDK 27.
- [Java SE 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `join`, `ExecutionException`, timeout, and ownership.
- [Java SE 27 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `awaitAllSuccessfulOrThrow`, `allSuccessfulOrThrow`, `anySuccessfulOrThrow` policies.
- [Oracle Java 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): guide to the current API and error handling.
- [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalization plan in the JDK 28 branch; distinguish **Integrated** vs. **GA**.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): choosing non-LTS/LTS JDKs and support for deployment environments.
