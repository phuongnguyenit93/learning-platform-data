# Building a Mock Resource to Verify Close Order and Close Failures (AutoCloseable)

> **Topic:** Hands-on construction of an `AutoCloseable` resource that can record allocation/release order and deliberately trigger errors. Use it to directly verify `try-with-resources` rules in Java 17+: open left to right, close right to left, close before `catch`/`finally`, preserve the primary exception, and record close errors via `getSuppressed()`. The syntax started in Java 7 but **remains a standard mechanism of modern Java**, not a legacy API.

## 1. Learning outcomes

After this lesson, you can:

1. Write a class implementing `AutoCloseable` with an observable `close()` method.
2. Design an **ordered event log** instead of relying solely on console output or wall-clock time.
3. Simulate errors in **three distinct places**: during allocation, inside the `try` body, and during closing.
4. Predict the **primary exception type**, the **suppressed exceptions** list, and their order.
5. Write **assertions** so an incorrect result makes the test program fail, rather than just printing lines that "look right".
6. Identify ownership and lifecycle pitfalls: duplicate close, initialization outside the header, resources not successfully created, early `return`, `catch`/`finally`, and errors during `close()`.
7. Transfer the same verification strategy to unit tests for files, channels, JDBC, or custom sessions **without opening external resources just to test closing semantics**.

Approach: create a mock class `Probe`. On every open, work, or close, it appends a string to a `List<String>`. Some instances are configured so `close()` throws a predictable `IOException`. Every scenario will be run separately and compared **exactly** against the expected order.

## 2. Java mechanics the test must prove

Multi-resource structure:

```java
try (
    Resource first = acquireFirst();
    Resource second = acquireSecond();
    Resource third = acquireThird()
) {
    performWork(first, second, third);
}
```

This is an **illustrative snippet**; `Resource` and the helpers must be application-defined classes/methods. When all steps succeed, the language guarantees a sequence equivalent to:

```text
acquire first
acquire second
acquire third
perform work
close third
close second
close first
```

Reason: entries in the header are **initialized from left to right**, whereas cleanup executes **in reverse order**, like a LIFO (*last in, first out*) stack.

Resources must have a type implementing `AutoCloseable`. The method used for cleanup is `close()`. Whether the `try` body finishes normally, throws an exception, or hits `return`, Java still attempts to close the successfully initialized resources, barring abnormal termination outside normal execution guarantees (such as the process being forcibly killed).

### 2.1. Why simulate errors?

Testing only an "error-free" path is **not enough** to know resource-management code is correct. A system needs to know:

- If `B.close` throws an error, is `A.close` still called? **Yes, Java still attempts to close A.**
- If the `try` body throws an error and `B.close` also throws, which error does the caller receive? **The `try` body error is primary**, and `B.close` becomes suppressed.
- What if the `try` body is normal yet both `B.close` and `A.close` fail? **`B.close` is primary**, and `A.close` is suppressed.
- If opening A succeeds and opening B fails, is A forgotten? **No, A is closed**, provided A was successfully registered in the header.
- With an early `return`, or entering `catch`/`finally`, when does close run? **Before returning the result to the caller and before the `catch`/`finally` branches attached to that statement.**

The statements above are claims **that can be turned into executable assertions**. That is the exact goal of a mock resource.

## 3. Designing an observable `Probe` with controlled failure

A mock object should have these components:

| Component | Purpose in the test |
| --- | --- |
| `name` | Distinguishes A, B, C; does not depend on random IDs |
| `events: List<String>` | Records exact event ordering |
| `failClose` | Toggles whether `close()` throws an error per instance |
| `closed` | Detects repeated `close()` calls |
| Constructor | Records `open:A`, `open:B`... upon successful creation |
| `close()` | Records `close:A`... then optionally throws `IOException` |
| Factory `acquire(...)` | Records `acquire:A`, simulates open failure **before** returning the resource |
| `checkEvents(...)` | Compares actual vs. expected event lists |
| `checkFailure(...)` | Verifies primary type, message, and order of suppressed exceptions |

### 3.1. Why use `List<String>` instead of timestamps?

`System.nanoTime()`, timestamps, thread scheduling, or logs from multiple processes can make tests flaky and fail to prove the order of **synchronous single-threaded execution**. In this demo, everything runs on one thread; an `ArrayList` records events immediately as they happen, so list order is the exact observed order.

Each scenario uses a **fresh list** so data between tests never mixes. Log entries are fixed strings like `open:A`, `close:B`, independent of filesystem, database, locale, or memory addresses.

### 3.2. Recording "attempted to close" differs from "closed successfully"

Inside `close()`, the event `close:A` is recorded **before** throwing the error. Thus the log proves Java **called close**, not that a real-world resource was completely released. With real APIs, `close()` can fail; applications must analyze exception types and resource state rather than concluding "close ran so it definitely succeeded".

### 3.3. Checking for duplicate closes

`AutoCloseable` **does not guarantee every implementation allows closing multiple times without consequences**. In the mock, a second `close()` call is detected via `closed` and throws `IllegalStateException`. This is a design choice of **`Probe`** to help tests catch double-close. It is not a rule that Java always throws this exact exception when repeatedly closing a real resource.

## 4. Complete program: six scenarios with assertions

The following program is **standalone, runs on JDK 17+**, and requires no external testing libraries. It includes both the mock resource and the test suite. Save everything to `ResourceLifecycleLab.java`.

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ResourceLifecycleLab {
    static final class Probe implements AutoCloseable {
        final String name;
        final List<String> events;
        final boolean failClose;
        boolean closed;

        Probe(String name, List<String> events, boolean failClose) {
            this.name = name;
            this.events = events;
            this.failClose = failClose;
            events.add("open:" + name);
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                throw new IllegalStateException("double-close:" + name);
            }
            closed = true;
            events.add("close:" + name);
            if (failClose) {
                throw new IOException("close-failed:" + name);
            }
        }
    }

    static Probe acquire(String name, List<String> events,
                         boolean failOpen, boolean failClose) throws IOException {
        events.add("acquire:" + name);
        if (failOpen) {
            throw new IOException("open-failed:" + name);
        }
        return new Probe(name, events, failClose);
    }

    static void checkEvents(String scenario, List<String> actual, String... expected) {
        if (!actual.equals(Arrays.asList(expected))) {
            throw new AssertionError(scenario + " expected=" +
                    Arrays.toString(expected) + " actual=" + actual);
        }
        System.out.println("PASS " + scenario + ": " + String.join(" | ", actual));
    }

    static String detail(Throwable error) {
        return error.getClass().getSimpleName() + ":" + error.getMessage();
    }

    static void checkFailure(Throwable error, String primary,
                             String... suppressed) {
        if (error == null || !detail(error).equals(primary)) {
            throw new AssertionError("primary expected=" + primary + " actual=" + error);
        }
        Throwable[] actual = error.getSuppressed();
        if (actual.length != suppressed.length) {
            throw new AssertionError("suppressed count: " + actual.length);
        }
        for (int i = 0; i < actual.length; i++) {
            if (!detail(actual[i]).equals(suppressed[i])) {
                throw new AssertionError("suppressed[" + i + "]=" + detail(actual[i]));
            }
        }
        System.out.println("primary=" + detail(error));
        for (Throwable child : actual) {
            System.out.println("suppressed=" + detail(child));
        }
    }

    static void normal() throws IOException {
        List<String> events = new ArrayList<>();
        try (Probe a = new Probe("A", events, false);
             Probe b = new Probe("B", events, false);
             Probe c = new Probe("C", events, false)) {
            events.add("body");
        }
        checkEvents("normal", events,
                "open:A", "open:B", "open:C", "body",
                "close:C", "close:B", "close:A");
    }

    static void bodyFailure() {
        List<String> events = new ArrayList<>();
        Throwable error = null;
        try (Probe a = new Probe("A", events, true);
             Probe b = new Probe("B", events, true)) {
            events.add("body");
            throw new IllegalStateException("body-failed");
        } catch (Exception caught) {
            error = caught;
        }
        checkEvents("body-error", events,
                "open:A", "open:B", "body", "close:B", "close:A");
        checkFailure(error, "IllegalStateException:body-failed",
                "IOException:close-failed:B", "IOException:close-failed:A");
    }

    static void closeFailure() {
        List<String> events = new ArrayList<>();
        Throwable error = null;
        try (Probe a = new Probe("A", events, true);
             Probe b = new Probe("B", events, true)) {
            events.add("body");
        } catch (Exception caught) {
            error = caught;
        }
        checkEvents("close-error", events,
                "open:A", "open:B", "body", "close:B", "close:A");
        checkFailure(error, "IOException:close-failed:B",
                "IOException:close-failed:A");
    }

    static void initializationFailure() {
        List<String> events = new ArrayList<>();
        Throwable error = null;
        try (Probe a = acquire("A", events, false, true);
             Probe b = acquire("B", events, true, false);
             Probe c = acquire("C", events, false, false)) {
            events.add("body");
        } catch (Exception caught) {
            error = caught;
        }
        checkEvents("init-error", events,
                "acquire:A", "open:A", "acquire:B", "close:A");
        checkFailure(error, "IOException:open-failed:B",
                "IOException:close-failed:A");
    }

    static String earlyReturn(List<String> events) throws IOException {
        try (Probe a = new Probe("A", events, false);
             Probe b = new Probe("B", events, false)) {
            events.add("return");
            return "OK";
        }
    }

    static void returnFlow() throws IOException {
        List<String> events = new ArrayList<>();
        String result = earlyReturn(events);
        events.add("caller:" + result);
        checkEvents("return", events,
                "open:A", "open:B", "return",
                "close:B", "close:A", "caller:OK");
    }

    static void catchFinally() throws IOException {
        List<String> events = new ArrayList<>();
        try (Probe a = new Probe("A", events, false);
             Probe b = new Probe("B", events, false)) {
            events.add("body");
            throw new IllegalArgumentException("bad input");
        } catch (IllegalArgumentException caught) {
            events.add("catch");
        } finally {
            events.add("finally");
        }
        checkEvents("catch-finally", events,
                "open:A", "open:B", "body",
                "close:B", "close:A", "catch", "finally");
    }

    public static void main(String[] args) throws IOException {
        normal();
        bodyFailure();
        closeFailure();
        initializationFailure();
        returnFlow();
        catchFinally();
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 --release 17 ResourceLifecycleLab.java
java ResourceLifecycleLab
```

**Exact stdout** (verified by compiling and executing with the JDK):

```text
PASS normal: open:A | open:B | open:C | body | close:C | close:B | close:A
PASS body-error: open:A | open:B | body | close:B | close:A
primary=IllegalStateException:body-failed
suppressed=IOException:close-failed:B
suppressed=IOException:close-failed:A
PASS close-error: open:A | open:B | body | close:B | close:A
primary=IOException:close-failed:B
suppressed=IOException:close-failed:A
PASS init-error: acquire:A | open:A | acquire:B | close:A
primary=IOException:open-failed:B
suppressed=IOException:close-failed:A
PASS return: open:A | open:B | return | close:B | close:A | caller:OK
PASS catch-finally: open:A | open:B | body | close:B | close:A | catch | finally
```

**Meaning of `PASS`:** Each `PASS` line is printed **after `checkEvents` confirms every event matches position by position**. If the order differs, the function throws `AssertionError` and execution does not finish as above. `checkFailure` also confirms the primary exception and suppressed list. This is a genuine test, not merely illustrative log printing.

**Demo limitation:** all simulated cases use fixed message strings for easy comparison. For exceptions from real APIs, do not rely strictly on `getMessage()` text, as messages can vary by driver, platform, or version. When testing systems, prefer checking **type, contract state, cause, and meaningful side effects**; compare messages only when the message itself is part of a contract you control.

## 5. Reading scenario 1 output: forward init, reverse close

The `normal()` scenario creates three `Probe` instances in the same header:

```java
try (Probe a = new Probe("A", events, false);
     Probe b = new Probe("B", events, false);
     Probe c = new Probe("C", events, false)) {
    events.add("body");
}
```

This is an **excerpt from the full program in Section 4** and does not compile standalone. The constructors append `open:A`, `open:B`, `open:C` to the log. After the body, Java calls `c.close()`, `b.close()`, `a.close()` in exact reverse order.

| Step | Event | Explanation |
| --- | --- | --- |
| 1 | `open:A` | First resource created |
| 2 | `open:B` | Second resource created |
| 3 | `open:C` | Third resource created |
| 4 | `body` | Work begins and completes |
| 5 | `close:C` | Last declared resource closed |
| 6 | `close:B` | Middle resource closed |
| 7 | `close:A` | First declared resource closed |

**What the test proves:** LIFO policy, not the time a variable was last used. If you swap the declaration positions of A and C, the open and close orders change accordingly. Using resources inside the body in a different order **does not change** the close order established by the header.

## 6. Scenario 2: body fails, both `close()` calls also fail

In `bodyFailure()`:

- A and B are created; both have `failClose = true`.
- The body throws `IllegalStateException("body-failed")`.
- Java closes B first; `B.close` throws `IOException("close-failed:B")`.
- Java still attempts to close A; `A.close` throws `IOException("close-failed:A")`.
- The exception from the body is preserved as **primary**.
- The two cleanup `IOException`s are stored as **suppressed**, in order B then A.

Observed output:

```text
PASS body-error: open:A | open:B | body | close:B | close:A
primary=IllegalStateException:body-failed
suppressed=IOException:close-failed:B
suppressed=IOException:close-failed:A
```

### 6.1. What does primary exception mean?

Primary is the main `Throwable` object delivered to the outer handler. In this case, it is `IllegalStateException` from the `try` body. `close()` does not replace that object with a resource-closing `IOException`. Someone diagnosing the failure still sees the initial root cause of the failed work.

`Throwable.getSuppressed()` returns an array containing exceptions that occurred **when Java closed resources while a primary already existed**. Thanks to this mechanism, a cleanup error does not silently erase the body error.

### 6.2. Why continue closing A when `B.close` throws an error?

If it stopped right at `B.close`, A could still hold a file/socket/connection. Java continues attempting to close already initialized and registered resources in reverse order. Subsequent errors are recorded as suppressed if a primary exists.

**Distinction:** the `close:A` log entry only proves `A.close` was invoked. In the test, `failClose = true` means the call also threw an error. With real resources, cleanup can sometimes release only partially; closing was **attempted**, which does not mean every handle was successfully released.

### 6.3. Suppressed differs from cause

- **`getCause()`** describes a causal chain between exceptions, typically set when wrapping: `new DomainFailure("...", original)`.
- **`getSuppressed()`** records secondary exceptions arising during cleanup when a primary already exists.
- In this scenario, no constructor wrapped the body error; the two close errors live in `getSuppressed()`, **not** in `getCause()` of `IllegalStateException`.

Do not search for close errors by traversing only `getCause()`. In standard stack traces, Java prints `Suppressed: ...` lines to distinguish them.

## 7. Scenario 3: body succeeds, yet resources fail to close

In `closeFailure()`, the body only records `body` and throws no exception. Afterward:

1. `B.close` runs first and throws `IOException("close-failed:B")`. Since there was no primary from the body, B's close error becomes **primary**.
2. `A.close` is still called and throws `IOException("close-failed:A")`; this error becomes **suppressed** on B's error.
3. The outer handler receives B's error, with A attached.

```text
PASS close-error: open:A | open:B | body | close:B | close:A
primary=IOException:close-failed:B
suppressed=IOException:close-failed:A
```

**Important takeaway:** the body throwing no error **does not mean the entire try-with-resources succeeded**. A method with an expected `return` can also be replaced by an exception from `close()`; the caller does not necessarily receive a successful result if cleanup fails.

For output files, buffered writers, database cursors, or resources needing a flush, errors from close can be critical. When designing services, agree on whether a close failure marks the whole operation as failed. `try-with-resources` reports errors per language rules; business-level decisions belong to the application.

## 8. Scenario 4: opening B fails, already-opened A is still closed

`initializationFailure()` uses the `acquire` factory:

```java
static Probe acquire(String name, List<String> events,
                     boolean failOpen, boolean failClose) throws IOException {
    events.add("acquire:" + name);
    if (failOpen) {
        throw new IOException("open-failed:" + name);
    }
    return new Probe(name, events, failClose);
}
```

This is an **excerpt from the full program**, logging the `acquire` event before potentially throwing. Sequence in the test:

- `acquire("A", ..., false, true)` is called; A is created and logs `open:A`.
- `acquire("B", ..., true, false)` is called; it logs `acquire:B` and throws `IOException("open-failed:B")` **before returning B**.
- Java does not run acquiring C, and **does not run the body**.
- A was successfully initialized in the header, so Java calls `A.close`. `A.close` is configured to throw `IOException("close-failed:A")`.
- The error opening B is **primary**; the error closing A is **suppressed**.

```text
PASS init-error: acquire:A | open:A | acquire:B | close:A
primary=IOException:open-failed:B
suppressed=IOException:close-failed:A
```

**No `open:B`, `acquire:C`, or `body`:** these are things you must test **did not happen**, not just test events that did happen. The program checks the entire list, so an extra event fails the test.

### 8.1. What if a constructor allocates internally and then fails?

Suppose a factory opens a file descriptor and then throws an exception **before returning the `AutoCloseable` object**. Because the object was not successfully constructed/registered in the header, Java cannot take over managing it. The factory/constructor must clean up the internal resources it already allocated.

Thus, two layers of responsibility differ:

- `try-with-resources` guarantees closing **resources successfully registered** in the header when a later step fails.
- Each factory/constructor must guarantee **cleaning up its own partial allocations** if it cannot return a complete resource.

Do not conclude that putting every `new SomeResource(...)` in the header automatically handles all leaks inside constructors.

### 8.2. Why acquire resources directly inside the header?

If you open A and B outside and then write `try (a; b)`, an error while creating B happens **before** the try-with-resources statement begins. A may be left behind. When resources belong to the same task, placing acquisitions directly in the header usually protects partial-initialization error paths well.

The `try (existingVariable)` form is valid only since Java 9 for `final` or *effectively final* variables; it remains valid syntax in modern Java, but watch out for **the cleanup gap before `try`**.

## 9. Scenario 5: early `return` still closes before the caller receives the value

The `earlyReturn(...)` method does:

```java
static String earlyReturn(List<String> events) throws IOException {
    try (Probe a = new Probe("A", events, false);
         Probe b = new Probe("B", events, false)) {
        events.add("return");
        return "OK";
    }
}
```

This is a **compilable excerpt from the program in Section 4**, with `Probe` and imports present. Because `Probe.close()` declares `throws IOException`, the method declares `throws IOException` even though in this scenario both A and B are configured to close without error.

Stdout:

```text
PASS return: open:A | open:B | return | close:B | close:A | caller:OK
```

At the moment the method reaches `return "OK"`, Java still must execute closing B then A. Only when cleanup finishes normally does the caller receive the string and record `caller:OK`.

In real programs, exits like `break`, `continue`, or an exception also trigger cleanup per `try-with-resources` rules. If close throws an exception, `return` may not complete as expected; therefore do not test only "reached the return statement" while ignoring close errors.

## 10. Scenario 6: `close()` runs before `catch` and `finally`

Code snippet:

```java
try (Probe a = new Probe("A", events, false);
     Probe b = new Probe("B", events, false)) {
    events.add("body");
    throw new IllegalArgumentException("bad input");
} catch (IllegalArgumentException caught) {
    events.add("catch");
} finally {
    events.add("finally");
}
```

This is an **excerpt inside `catchFinally()` of the full program**. It confirms exactly:

```text
PASS catch-finally: open:A | open:B | body | close:B | close:A | catch | finally
```

That means:

- The `try` body throws `IllegalArgumentException`.
- Java closes B, then A.
- **Only afterward** does it enter the matching `catch`.
- `finally` of the same statement runs after `catch`.

This matters if you want to log cleanup state inside `catch`: by the time `catch` runs, Java **has already attempted** to close the resources managed by the statement.

**Do not misunderstand:** `finally` here can still throw a new exception and alter the exit path. Java does not guarantee all logic in `finally` is harmless. When you only need to close an `AutoCloseable`, manually writing `close` in `finally` is usually unnecessary.

## 11. Compilation, assertions, and quality checks

### 11.1. Why use a custom `AssertionError`?

`checkEvents` and `checkFailure` explicitly throw `AssertionError` when actual results differ from expectations. They **do not** use Java's `assert` statement, which depends on enabling `-ea` when running the JVM. Thus running `java ResourceLifecycleLab` suffices to verify all conditions.

In projects using JUnit 5, you can replace them with `assertEquals`/`assertThrows`/`assertArrayEquals` and run via a test runner, yet this lesson **does not depend on testing libraries outside the JDK**. Scenarios are reproducibly runnable in any JDK 17+ environment.

### 11.2. What the assertions prove

| Scenario | What the assertion must verify |
| --- | --- |
| Normal | A/B/C opened, body runs, C/B/A closed; no extra events |
| Body failure | Body is primary, B/A close still called, suppressed in B→A order |
| Close-only failure | `B.close` is primary, `A.close` is suppressed |
| Partial initialization | Acquire B happened, no open B/C; A was closed |
| Early return | B/A closed before caller observes `OK` |
| Catch + finally | B/A closed before catch and finally |
| No duplicate close | Each resource in the example has only one close event; mock guards against repeated calls |
| Error details | Exact class, test-created message, and suppressed count/order |

**A test that only prints logs is weaker than assertions.** If you change `checkEvents` to `System.out.println(events)`, the program still succeeds even when the order is wrong. Keep exact comparisons and make CI fail on regressions.

### 11.3. Why no sleep, threads, or real resources are needed

This test verifies **Java's structural closing semantics**, which are synchronous rules. No `Thread.sleep`, network latency, database transactions, or wall-clock time are needed. Using a fake source makes tests fast, isolated, non-flaky, and easy to trace.

When moving to file/JDBC integration tests, add separate tests to confirm real API behavior, such as data written or connections returned to a pool. Mocks do not prove every driver or filesystem works properly.

## 12. Extending the mock: testing close-exactly-once

In the program, `Probe.closed` detects repeated `close()` calls. You can add a separate **intentionally failing** test:

```java
List<String> events = new ArrayList<>();
Probe probe = new Probe("X", events, false);
probe.close();
probe.close(); // Mock throws IllegalStateException("double-close:X").
```

This is a **snippet to place in a method with `Probe` available and `IOException` declared/handled**. Do not put this snippet in the normal `main` run because it intentionally ends in an error. Goal: demonstrate how a mock class can turn double-close into a diagnostic signal.

**Important:** when using `try (Probe p = ...)`, **do not** manually call `p.close()` in the body expecting the JVM to automatically know it is closed. Exiting scope, Java still calls `close()`, resulting in a second call. With a guarded mock, this is caught. In real resources, duplicate closing may do nothing, throw an error, or affect state; there is no single uniform behavior across all `AutoCloseable`s.

### 12.1. What if you want an idempotent `close()`?

You can design a custom resource so the second `close()` call is a no-op. Example:

```java
@Override
public void close() throws IOException {
    if (closed) {
        return;
    }
    closed = true;
    events.add("close:" + name);
    if (failClose) {
        throw new IOException("close-failed:" + name);
    }
}
```

This is **alternative code for study**, placed inside a `Probe` class with corresponding fields. Notice the snippet sets `closed = true` before cleanup completes. With real resources, "already attempted to close" can differ from "successfully closed", so design an appropriate state machine (open/closing/closed/failed) instead of mechanically copying this logic.

## 13. Extending the mock: closing when a resource is `null`

Java allows resource expressions evaluating to `null`, and the auto-close mechanism **does not call `close()` on null**. For example:

```java
Probe absent = null;
try (absent) {
    events.add("body");
}
```

This is a **Java 9+ snippet** using a `final`/effectively final variable `absent`, with `events` available inside a suitable method. It does not throw `NullPointerException` merely because the resource is null when closing. However, **calling a method on null inside the `try` body** can still trigger `NullPointerException`. In API design, do not rely on null resources as a "normal way" to skip cleanup when conditional branches can express the logic clearly.

If the variable is **reassigned**, it is no longer effectively final so `try (absent)` is invalid. The syntax for pre-declared resources was added in Java 9; for resources declared in the header, `try (Probe absent = null)` works under Java 7+ syntax.

## 14. Extending verification for resource-opening errors

In `acquire`, the `failOpen` flag is checked **before the constructor returns `Probe`**. This is a simple setup, yet sufficient to verify the rule for cleaning up prior resources.

Additional scenarios can be created:

- `A.open` fails immediately: events contain only `acquire:A`; no registered resources to close.
- `A.open` succeeds, `B.open` fails, `A.close` succeeds: primary is `open-failed:B` and suppressed is empty.
- `A.open` and `B.open` succeed, `C.open` fails, `B.close` and `A.close` both fail: primary is `open-failed:C`, suppressed are `close-failed:B` then `close-failed:A`.
- A/B/C all open successfully yet `B.close` fails: B is the first cleanup error **only if `C.close` succeeds**, or becomes suppressed on the prior error if `C.close` already threw.

A clean testing method uses a parameterized table with columns `failOpenA/B/C`, `failCloseA/B/C`, `bodyFailure`, and then asserts the expected event sequence, primary, and suppressed exceptions. Avoid generating random scenarios without knowing expected outputs; test deterministically first before expanding to property-based testing if an appropriate framework is used.

### 14.1. When open fails before returning the object

If a file handle or socket is allocated **inside a constructor** and the constructor throws an error, `try-with-resources` cannot close an object it never successfully received. To verify that layer, the factory needs a separate test for internal cleanup. Do not use `initializationFailure()` on the mock to conclude every real-world constructor is leak-free.

## 15. A note on `close()`'s checked exception type

`AutoCloseable.close()` on the general interface declares `throws Exception`. `Probe` overrides it as `close() throws IOException`, which is a **narrower** checked exception type, valid under overriding rules.

Why do `normal()`, `earlyReturn()`, and `catchFinally()` in the program declare `throws IOException` even when `failClose` is not set? The compiler inspects **the possibility of throwing exceptions from the `close` method signature**, not just the runtime value of `failClose`.

If `Probe` declares:

```java
@Override
public void close() {
    events.add("close:" + name);
}
```

then this specific `close` throws no checked exception, and code using only that resource may omit `throws IOException` for cleanup reasons. However, other calls inside the `try` body must still be evaluated independently. Catching errors via `catch (Exception)` in the mock is a choice of the test program; real applications should catch exception types matching their scope of responsibility.

**Do not use `catch (Throwable)` by default in business logic** to "catch everything". `Error` usually indicates issues that should not be recovered at ordinary layers. Test suites may use specific assertion APIs, but never alter production error-handling policies because of that.

## 16. Common confusion among primary, suppressed, and cause

| Question | Correct understanding |
| --- | --- |
| Body throws error then close also throws: which exception reaches `catch`? | Normally the **body exception** (primary) |
| Body is normal, close B then A both throw: which exception reaches `catch`? | **`B.close`** (first close in LIFO order) is primary |
| `B.close` throws, is A still closed? | Java still attempts to close A |
| Where do close errors live when a primary already exists? | `primary.getSuppressed()` |
| Does a close error automatically become `primary.getCause()`? | No. Cause and suppressed are two separate relationships |
| Does calling `close()` prove release succeeded? | No, if close throws an error or the resource has complex state |
| Is every `AutoCloseable.close()` idempotent? | No |
| Can event timestamps infer order better than a list? | Unnecessary for this synchronous flow; a list is deterministic |
| Must you run `java -ea` to check the program in this lesson? | No; the code uses `throw new AssertionError` directly |

**Technical note:** with special `Throwable` types constructed with suppression disabled, `getSuppressed()` may not reflect close errors in the usual way. The exceptions created in the demo (`IOException`, `IllegalStateException`) use standard suppression. When developing custom resources, avoid reusing the same `Throwable` instance across multiple throws in hard-to-control ways.

## 17. Verification in real applications: mocks vs. integration tests

**Unit tests with `Probe`** can confirm:

- Your client code uses `try-with-resources` with the intended scope.
- `close()` is called in the expected order.
- Failure branches still close opened resources.
- Exceptions from body/close are prioritized and attached as suppressed per Java semantics.

**However, it does not by itself confirm:**

- A file was durably flushed to disk.
- A channel/socket completed asynchronous tasks.
- A JDBC connection was returned to the pool without leaking or a transaction committed.
- A third-party class implements `close()` per its published contract.

For files, add an integration test writing a temporary file inside `try`, then reading it back and deleting via reliable cleanup. For JDBC, create a test database, call the DAO, and inspect active/idle connection counts or transaction status per the pool's API. For custom resources, verify final state or release counts. Mocks are the layer for **verifying order and error paths**, not a replacement for all system checks.

### 17.1. Do not test against production logs when a better option exists

Production logs may be processed asynchronously, batched, or reformatted. In unit tests, injecting an internal `List<String>`/event sink into the resource makes data much easier to assert than scraping `stdout`. Across multiple threads, replace `ArrayList` with a thread-safe recorder per test needs, and do not assume ordering across unsynchronized threads.

### 17.2. Mocks verify close attempts, not ownership

A resource closed in the right order that **is not owned by the method** can still be a design bug. For instance, if a caller lends a stream and the callee inadvertently wraps it in `try-with-resources`, the caller can no longer continue using it. Unit tests for ownership must verify who holds closing responsibility, not just count calls.

## 18. Common mistakes when building mock resource tests

| Mistake | Why it is problematic | Fix |
| --- | --- | --- |
| Only printing `open/close` with no assertions | Test still "passes" when order is wrong | Compare full event list, throw `AssertionError` on mismatch |
| Using timestamps and `sleep` to determine single-thread order | Introduces noise, slows tests | Use `List<String>` recording in execution order |
| Testing only an error-free body | Misses close/initialization failures | Have independent body, close, and init failure cases |
| Assuming `B.close` failing prevents `A.close` | Misreading LIFO and suppression mechanics | Assert `A.close` still happens |
| Checking only the primary message | Misses resource-closing errors | Assert `getSuppressed()` as well |
| Confusing close errors with `getCause()` | Debugging fails to find suppressed errors | Inspect both relationships separately |
| Calling `close()` manually inside the body of a managed resource | Java still closes when exiting scope, risking double-close | One owner, one lifetime-management mechanism |
| Opening A, B outside the header before `try (a; b)` | If `B.open` throws, A may leak before scope | Acquire in the header or clean up before `try` |
| Mock test has no way to trigger errors | Cannot test close-failure branches | Use a deterministic `failClose` flag |
| Throwing the same exception object repeatedly from multiple sites | Hard to determine primary/cause/suppressed; edge cases | Create a new exception per failure |
| Assuming a failing constructor is auto-closed by `try` | Object was never successfully registered | Factory handles cleanup of internal allocations |
| Comparing raw driver/filesystem messages | Tests break easily across environments | Assert type/status/cause; messages only when self-controlled |
| Confusing test `AssertionError` with user errors | Test failure gets turned into a business response | Let test runner/CI report the failure |
| Treating mocks as a substitute for real integration | Misses driver, transaction, or filesystem bugs | Add integration tests at necessary boundaries |
| Closing resources before async work finishes | Tasks use an already closed handle | Design lifetime to match completion |

## 19. Practical exercises with guided solutions

**Exercise 1 — Reorder A/B/C.**  
In `normal()`, declare order `C, A, B`; adjust expected events.

**Answer:** Constructors record `open:C`, `open:A`, `open:B`; after the body, closes occur in `B`, `A`, `C`. The order in which you reference resources inside the body does not matter.

**Exercise 2 — `B.close` fails, `A.close` succeeds.**  
Run a normal body with `Probe A` having `failClose=false` and `Probe B` having `failClose=true`.

**Answer:** Timeline `open:A → open:B → body → close:B → close:A`. Primary is `IOException("close-failed:B")`. `getSuppressed()` has no error from A.

**Exercise 3 — `A.close` fails, `B.close` succeeds.**  
Set `A.failClose=true`, `B.failClose=false`.

**Answer:** Still closes B before A; because `B.close` succeeds, `A.close`'s error becomes primary. Suppressed is empty.

**Exercise 4 — Opening C fails after A/B succeed.**  
Use `acquire("A", ..., false, true)`, `acquire("B", ..., false, true)`, and `acquire("C", ..., true, false)`.

**Answer:** Has `acquire:C` but no `open:C`/`body`. Closes B, A. Primary is `IOException("open-failed:C")`, suppressed in order `close-failed:B`, `close-failed:A`.

**Exercise 5 — Body throws error, close succeeds.**  
Set `failClose=false` for both A/B, yet throw `IllegalStateException` in the body.

**Answer:** Body exception is primary, suppressed is empty; both close events still appear.

**Exercise 6 — Body succeeds, yet `return` and close fail.**  
In `earlyReturn()`, configure `B.failClose=true`.

**Answer:** The body reaches `return "OK"` but `B.close` throws `IOException`, so the caller does not receive `OK` as in a successful run. A is still attempted to close. Design a caller test that catches the exception and asserts the exact type.

**Exercise 7 — The `null` case.**  
Set the last resource to `null` and run the `try` block.

**Answer:** Java does not call `close()` on a `null` value; other resources still close in reverse order. If the `try` body calls a method on `null`, an independent `NullPointerException` can occur.

**Exercise 8 — Duplicate close.**  
In the body, call `a.close()` manually and let `try-with-resources` finish.

**Answer:** With `Probe` in this lesson, the second close triggers `IllegalStateException("double-close:A")`. Exact repeated-close semantics depend on the implementation; do not rely on a different resource happening not to error.

**Exercise 9 — Observing `catch`/`finally`.**  
Add `catch` and `finally` events to a scenario with multiple resources.

**Answer:** Resources close before entering `catch`/`finally` of the same `try-with-resources` statement. Assert the entire timeline, not just the last line.

**Exercise 10 — Writing production-style unit tests.**  
Turn `Probe` into a resource `Lease implements AutoCloseable`. Inside `close()`, call `release()` on a mock lease provider. Write tests for a successful release, a failed release, and when prior work also failed.

**Guided solution:** measure release count; do not close caller-owned resources; assert primary/suppressed when simultaneous failures occur, and assert cleanup is attempted even when work throws an exception.

**Exercise 11 — Self-extension.**  
Change `Probe.close()` to `throws Exception` (the broad type of `AutoCloseable`), then recompile the methods declaring `throws IOException`. Observe where the compiler forces wider handling or declarations.

**Guided solution:** This is the effect of **the checked exception type in `close`'s signature**, not a change in close order. When only I/O errors actually occur, declaring a more specific `throws IOException` keeps the API clearer.

**Exercise 12 — Designing a test matrix.**  
Tabulate flags `failOpen`, `failClose`, and `bodyFailure`, selecting combinations with clear expected outcomes: all succeed; first/middle/last init failure; body error; close error; body+close error; return+close error.

**Guided solution:** For each row, write three expected outputs: **event sequence**, **primary type/message**, **ordered suppressed list**. A test passes when all three match together.

## 20. Checklist for immediate application in code review

- Is there a class implementing `AutoCloseable` whose `close()` performs real cleanup and is easy to trace?
- Does the mock record events **in constructor/factory and in close**, not just in the body?
- Does each scenario have an independent list and assert **both exact order and count** of events?
- Did an initialization failure occur **before the resource was returned** or was it a failure closing an already existing resource? The two situations must be distinguished.
- Are already initialized resources attempted to close in LIFO order when another resource fails?
- Are body exceptions, close exceptions, and init exceptions verified accurately for primary/suppressed?
- Does each scope-owned resource have one place responsible for closing? Is there risk of double-close or closing a borrowed resource?
- Which checked exception does the `close()` API declare, and how does it affect method `throws`?
- Do tests run on the target JDK and fail via real assertions rather than relying only on `stdout`?
- Beyond unit tests, are necessary integration tests in place for real files/channels/JDBC?

## 21. Official reference documentation

- [Java Language Specification 17 — §14.20.3, try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization/closing order, completion, and suppression.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` signature, lifecycle contract, and idempotence note.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `getCause()`, and error details.
- [Java SE 17 — IOException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/IOException.html): checked I/O exception used to simulate close failure.
- [Java SE 17 — List](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html): event list used for assertions.

**Remember:** To verify `AutoCloseable`, make resources **observable** (log events), **failable** (fail open/close), and **assertable** (assert timeline + primary + suppressed). When those three conditions are met, you can prove with a Java 17+ program that **opening runs forward, closing runs in reverse, cleanup continues on error, and primary exceptions are never lost** — rules that remain applicable in modern Java.
