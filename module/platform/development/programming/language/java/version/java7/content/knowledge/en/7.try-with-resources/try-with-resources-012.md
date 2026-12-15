# Testing Both Happy and Failure Paths of `try-with-resources` in Java

## 1. Lesson Objectives

`try-with-resources` (since Java 7, still used in Java 17+) automatically closes resources implementing `AutoCloseable` upon exiting the `try` block. Correct syntax **is not enough**: tests must prove that resources close properly both when work succeeds and when exceptions occur at any stage.

What needs to be proven:

1. **Happy path:** open the resource, use it, close it **exactly once along the tested execution path**, and return normal results.
2. **Error in the `try` body:** still closes the resource without swallowing the primary exception.
3. **Error in `close()`:** exceptions from the closing operation are not silently ignored.
4. **Both `try` body and `close()` fail:** the exception from the `try` body is primary; the error from `close()` is preserved in `getSuppressed()`.
5. **Multiple resources:** closed **in reverse order** of successful declaration/initialization, even if one `close()` throws an error.
6. **Error during resource initialization:** previously successfully opened resources are still closed; the `try` body does not run.
7. **Other exit paths:** `return`, `null` resources, and `catch`/`finally` timing also need testing according to code risk.
8. **Verify both state and exceptions:** do not merely ask "was an error thrown?", also assert event order, exact primary exception object, and suppressed exceptions.

This lesson presents a test matrix and a **standalone Java 17+ program requiring no JUnit or external libraries**. In real projects, these checks can be translated to a framework such as JUnit Jupiter.

## 2. Understand the Mechanism Before Writing Tests

Basic syntax:

```java
try (Resource resource = openResource()) {
    use(resource);
}
```

This is **illustrative code**; `Resource` must have a type compatible with `AutoCloseable`, while `openResource()` and `use(...)` are application-defined methods.

Order summary:

1. **Initialize** resources from left to right.
2. **Run the `try` body** if all required initializers complete normally.
3. **Close** initialized resources, from right to left.
4. If `try-with-resources` has `catch`/`finally`, those handlers run **after** the block's resource closing completes.
5. Propagate normal completion, `return` values, or exceptions per language rules.

Two aspects are frequently under-tested:

- **Primary and secondary errors:** when the `try` body already threw exception A and `close()` throws exception B, A continues propagating and B resides in `A.getSuppressed()`. Failing to inspect suppressed exceptions can miss cleanup errors.
- **Close order and state:** with `try (A a = ...; B b = ...)`, `b.close()` occurs before `a.close()`. If initializing `b` fails, `a` still needs to be closed; never assume the `try` body ran.

`try-with-resources` does not guarantee every implementer has an idempotent `close()`. Calling `close()` manually in the `try` body and letting auto-close run again can cause errors. The tests below use fake resources to observe the exact close calls performed by `try-with-resources`.

## 3. Designing the Test Matrix

| Scenario | Simulated Failure | What Must Be Verified |
| --- | --- | --- |
| 1. Success | None | `open → use → close`; no exception |
| 2. `try` body fails | Throw a specific `IOException` in body | Still calls `close`; exception caught by caller **is the exact** thrown instance |
| 3. Only `close()` fails | Normal body, `close()` throws `IOException` | Primary exception has close message; no secondary suppressed exception |
| 4. Both body and `close` fail | Throw errors in both places | Primary exception remains body error; exactly one suppressed exception from `close` |
| 5. Two resources succeed | None | Open A then B; close B then A |
| 6. Both `close` calls fail | Both closes throw errors | B (closed first) is primary exception; A's close error is in suppressed |
| 7. Second resource initialization fails | Opening A succeeds; opening B throws; `close(A)` also fails | Body does not run; B's initialization exception is primary; A's close error is suppressed |
| 8. `return` inside `try` body | No error | `close` happens **before** caller receives the return value |
| 9. One resource is `null` | `null` resource alongside a real resource | Body still runs; `close()` not called for `null`; real resource still closes |
| 10. With `catch` and `finally` | Error in `try` body | Order is close resource → `catch` → `finally` |

These tests **directly verify key branches of the specification**, rather than merely asserting that a few lines executed. In real applications, add branches matching your resource contracts: timeouts, connection-open errors, file-write failures, network disconnects, rollbacks, layered resources, or return outcomes when `close` also fails.

**Not all `close()` APIs are identical:** `AutoCloseable.close()` may declare `throws Exception`, whereas `Closeable.close()` declares `throws IOException`. Tests must simulate the exception types actually declared by the target API rather than assuming every resource throws only `IOException`.

## 4. Building an Observable Test Resource

A useful test double (fake resource) needs:

- An identifier name like A, B to verify order.
- An event list `List<String>` recording `open`, `use`, `close`.
- Flags to simulate failures on **open** and on **close**.
- A `close()` method that records the event first before optionally throwing an exception.
- Closed state or detection of post-close usage, when required by the problem.
- No dependency on real filesystems, networks, sleep timers, thread scheduling, or logger stdout.

Concept:

```java
static final class Resource implements AutoCloseable {
    private final String name;
    private final List<String> events;
    private final boolean failOnClose;
    private boolean closed;

    Resource(String name, List<String> events, boolean failOnClose) {
        this.name = name;
        this.events = events;
        this.failOnClose = failOnClose;
    }

    void use() {
        if (closed) {
            throw new IllegalStateException("already closed");
        }
        events.add("use:" + name);
    }

    @Override
    public void close() throws IOException {
        events.add("close:" + name);
        closed = true;
        if (failOnClose) {
            throw new IOException("close:" + name);
        }
    }
}
```

This is a **component placed inside the complete test class in section 5**, not a standalone file. A dedicated `open(...)` factory records the open event and allows throwing before constructing the object, enabling testing of **resource initialization failures**.

**Why record events instead of just checking a `closed` flag?** A flag only shows final state; it cannot prove the **order** between two closes, cannot detect `close` being called twice if state is already `true`, and does not show whether `catch` ran before or after cleanup. An event sequence provides direct evidence for these checks.

## 5. Complete Java 17+ Program: 10 Standalone Tests

Save the following code verbatim into **`TryWithResourcesPathTests.java`**. Each test function uses a fresh event list, preventing cross-test interference. The program uses `check(...)` throwing `AssertionError`, **independent of the JVM `-ea` flag** (unlike Java's native `assert` statement).

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class TryWithResourcesPathTests {

    @FunctionalInterface
    interface Action {
        void run() throws Exception;
    }

    static final class Resource implements AutoCloseable {
        private final String name;
        private final List<String> events;
        private final boolean failOnClose;
        private boolean closed;

        Resource(String name, List<String> events, boolean failOnClose) {
            this.name = name;
            this.events = events;
            this.failOnClose = failOnClose;
        }

        void use() {
            if (closed) {
                throw new IllegalStateException("already closed");
            }
            events.add("use:" + name);
        }

        @Override
        public void close() throws IOException {
            events.add("close:" + name);
            closed = true;
            if (failOnClose) {
                throw new IOException("close:" + name);
            }
        }
    }

    static Resource open(String name, List<String> events,
                         boolean failOnOpen, boolean failOnClose)
            throws IOException {
        events.add("open:" + name);

        if (failOnOpen) {
            throw new IOException("init:" + name);
        }

        return new Resource(name, events, failOnClose);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkEvents(List<String> actual, String... expected) {
        check(actual.equals(List.of(expected)),
                "events " + actual + " != " + List.of(expected));
    }

    static IOException expectIo(Action action) throws Exception {
        try {
            action.run();
        } catch (IOException e) {
            return e;
        }
        throw new AssertionError("Expected IOException");
    }

    // 1. Happy path: open, use, close.
    static void success() throws Exception {
        List<String> events = new ArrayList<>();

        try (Resource resource = open("A", events, false, false)) {
            resource.use();
        }

        checkEvents(events, "open:A", "use:A", "close:A");
    }

    // 2. try body fails: still closes; original error is not replaced.
    static void bodyFailure() throws Exception {
        List<String> events = new ArrayList<>();
        IOException original = new IOException("body");

        IOException caught = expectIo(() -> {
            try (Resource resource = open("A", events, false, false)) {
                resource.use();
                throw original;
            }
        });

        check(caught == original, "body exception must stay primary");
        check(caught.getSuppressed().length == 0,
                "unexpected suppressed");
        checkEvents(events, "open:A", "use:A", "close:A");
    }

    // 3. Body succeeds yet close fails: close error reaches caller.
    static void closeFailure() throws Exception {
        List<String> events = new ArrayList<>();

        IOException caught = expectIo(() -> {
            try (Resource resource = open("A", events, false, true)) {
                resource.use();
            }
        });

        check(caught.getMessage().equals("close:A"),
                "wrong close failure");
        check(caught.getSuppressed().length == 0,
                "unexpected suppressed");
        checkEvents(events, "open:A", "use:A", "close:A");
    }

    // 4. Both body and close fail: body is primary, close is suppressed.
    static void bodyAndCloseFailure() throws Exception {
        List<String> events = new ArrayList<>();
        IOException body = new IOException("body");

        IOException caught = expectIo(() -> {
            try (Resource resource = open("A", events, false, true)) {
                throw body;
            }
        });

        check(caught == body, "body should be primary");
        check(caught.getSuppressed().length == 1,
                "need one suppressed");
        check(caught.getSuppressed()[0].getMessage().equals("close:A"),
                "wrong suppressed close");
        checkEvents(events, "open:A", "close:A");
    }

    // 5. Two resources: close in reverse order.
    static void closeOrder() throws Exception {
        List<String> events = new ArrayList<>();

        try (Resource first = open("A", events, false, false);
             Resource second = open("B", events, false, false)) {
            first.use();
            second.use();
        }

        checkEvents(events,
                "open:A", "open:B", "use:A", "use:B",
                "close:B", "close:A");
    }

    // 6. Both closes fail: close B is primary, close A is suppressed.
    static void multipleCloseFailures() throws Exception {
        List<String> events = new ArrayList<>();

        IOException caught = expectIo(() -> {
            try (Resource first = open("A", events, false, true);
                 Resource second = open("B", events, false, true)) {
                events.add("body");
            }
        });

        check(caught.getMessage().equals("close:B"),
                "B is primary close failure");
        check(caught.getSuppressed().length == 1,
                "need A suppressed");
        check(caught.getSuppressed()[0].getMessage().equals("close:A"),
                "A suppressed");
        checkEvents(events,
                "open:A", "open:B", "body", "close:B", "close:A");
    }

    // 7. Opening B fails: body does not run, still closes already-opened A.
    static void initializationFailure() throws Exception {
        List<String> events = new ArrayList<>();

        IOException caught = expectIo(() -> {
            try (Resource first = open("A", events, false, true);
                 Resource second = open("B", events, true, false)) {
                events.add("body");
            }
        });

        check(caught.getMessage().equals("init:B"),
                "init failure must be primary");
        check(caught.getSuppressed().length == 1,
                "A close must be suppressed");
        check(caught.getSuppressed()[0].getMessage().equals("close:A"),
                "wrong initialization suppression");
        checkEvents(events, "open:A", "open:B", "close:A");
    }

    // 8. return in try: close happens before caller receives result.
    static String earlyReturn(List<String> events) throws IOException {
        try (Resource resource = open("A", events, false, false)) {
            events.add("return");
            return "ok";
        }
    }

    static void earlyReturnTest() throws Exception {
        List<String> events = new ArrayList<>();
        check(earlyReturn(events).equals("ok"), "wrong result");
        checkEvents(events, "open:A", "return", "close:A");
    }

    // 9. null resource skipped on close, real resource still closed.
    static void nullResource() throws Exception {
        List<String> events = new ArrayList<>();

        try (Resource missing = null;
             Resource live = open("A", events, false, false)) {
            check(missing == null, "expected null");
            events.add("body");
            live.use();
        }

        checkEvents(events, "open:A", "body", "use:A", "close:A");
    }

    // 10. Resource closes before outer catch and finally.
    static void catchFinallyOrder() throws Exception {
        List<String> events = new ArrayList<>();

        try (Resource resource = open("A", events, false, false)) {
            throw new IOException("body");
        } catch (IOException e) {
            events.add("catch");
        } finally {
            events.add("finally");
        }

        checkEvents(events, "open:A", "close:A", "catch", "finally");
    }

    public static void main(String[] args) throws Exception {
        success();
        System.out.println("PASS success");

        bodyFailure();
        System.out.println("PASS body-failure");

        closeFailure();
        System.out.println("PASS close-failure");

        bodyAndCloseFailure();
        System.out.println("PASS body-and-close-failure");

        closeOrder();
        System.out.println("PASS close-order");

        multipleCloseFailures();
        System.out.println("PASS multiple-close-failures");

        initializationFailure();
        System.out.println("PASS initialization-failure");

        earlyReturnTest();
        System.out.println("PASS early-return");

        nullResource();
        System.out.println("PASS null-resource");

        catchFinallyOrder();
        System.out.println("PASS catch-finally-order");

        System.out.println("ALL TESTS PASSED: 10");
    }
}
```

Run with JDK 17 or newer:

```bash
javac TryWithResourcesPathTests.java
java TryWithResourcesPathTests
```

**Exact stdout of the test suite when all checks pass:**

```text
PASS success
PASS body-failure
PASS close-failure
PASS body-and-close-failure
PASS close-order
PASS multiple-close-failures
PASS initialization-failure
PASS early-return
PASS null-resource
PASS catch-finally-order
ALL TESTS PASSED: 10
```

Each `PASS` line is printed **only after** the corresponding test function completes successfully. If an expectation fails, `check` throws `AssertionError`, halting the program and **not** printing `ALL TESTS PASSED: 10`. Thus, this output is not `PASS` lines printed unconditionally without running actual checks.

The `Resource` here is only a **test double**: it opens no real files or sockets. Precisely for that reason, event ordering and exceptions can be verified deterministically without system dependencies. Real production classes also need integration tests covering file permissions, connections, transaction validity, timeouts, and real object contracts.

## 6. Detailed Explanation of Each Key Path

### 6.1. Happy Path: Check Closing, Not Just Output Results

`success()` must observe exactly:

```text
open:A
use:A
close:A
```

If production code returns the right data yet forgets to close a file or socket, a test comparing only output data can **pass falsely**. Checking close events or internal test-double state directly protects the resource-release contract.

Do not merely count `close()` calls without catching manual calls in code: if someone adds `resource.close()` inside the `try` body, the program may accidentally call `close()` **twice**. The event list exposes that behavior.

### 6.2. Body Failure: Primary Error Must Stay Intact, Close Still Runs

In `bodyFailure()`, the test creates the instance beforehand:

```java
IOException original = new IOException("body");
```

Then throws that exact object inside the `try` body. Expectations:

- Caller receives the **same object**: `caught == original`.
- Order remains `open:A → use:A → close:A`.
- No suppressed exception when `close()` completes normally.

This is a stronger check than merely seeing an `IOException` or an identical message. It proves `try-with-resources` **does not wrap or replace the original error** when closing succeeds.

### 6.3. Close-Only Failure: `close()` Can Be the Primary Exception

In `closeFailure()`, the `try` body runs normally yet `close()` throws `IOException("close:A")`. Because **no exception was previously waiting to propagate**, the close error itself is the error reaching the caller.

A test covering only body failures without covering `close()` failures can completely miss this class of bugs. Simulate it deliberately using a flag on the test double.

### 6.4. Body Failure and Close Failure: `suppressed` Instead of Losing the Cause

In `bodyAndCloseFailure()`:

1. The `try` body throws `IOException("body")`.
2. The JVM still calls `close()`.
3. `close()` throws `IOException("close:A")`.
4. The `"body"` exception remains primary; `"close:A"` is added to the suppressed list.

The test proves:

```java
check(caught == body, "body should be primary");
check(caught.getSuppressed().length == 1,
        "need one suppressed");
check(caught.getSuppressed()[0].getMessage().equals("close:A"),
        "wrong suppressed close");
```

**Cause and suppressed are not the same.** `getCause()` expresses a causal relationship between exceptions, while `getSuppressed()` preserves secondary errors set aside to prioritize the primary exception. In this example, the close error **does not automatically become `getCause()`** of the body error.

### 6.5. Multiple Resources: Must Verify Exact Close Order

With:

```java
try (Resource first = open("A", events, false, false);
     Resource second = open("B", events, false, false)) {
    first.use();
    second.use();
}
```

Expected:

```text
open:A
open:B
use:A
use:B
close:B
close:A
```

`try-with-resources` follows **last-opened, first-closed** for successfully initialized resources. Closing order can be critical when one resource depends on another.

**Do not assert only that both closed**: the sequence `close:A, close:B` closes the same set of resources yet in the **wrong order**.

### 6.6. Multiple `close()` Calls All Fail

If the `try` body is normal and both `B.close()` and `A.close()` throw errors:

- `B.close()` is called first, so B's error is **primary**.
- `A.close()` is still attempted afterward; A's error becomes **suppressed** on B's error.
- The test must prove a `close:A` event still occurred, because failure closing B **does not cause Java to skip closing A**.

This is an edge case easily missed if you only simulate close failures on a single resource.

### 6.7. Mid-Header Initialization Failure

Consider:

```java
try (Resource first = open("A", events, false, true);
     Resource second = open("B", events, true, false)) {
    events.add("body");
}
```

In this example:

1. A opens successfully.
2. `open("B", ...)` records the attempt to open B and then throws `IOException("init:B")` **before returning** a B object.
3. The `try` body **does not run** because the resource specification never completed.
4. Java still calls `A.close()`. In the test, `A.close()` also throws `IOException("close:A")`.
5. The error opening B **remains primary**, and A's close error is suppressed.

Expected:

```text
open:A
open:B
close:A
```

There is no `body` and no `close:B`, because **B never finished initializing into a registered resource**.

Beyond testing the second resource failing to open, in applications with more resources, test open failures at the first, middle, and last positions. That proves previously opened resources are properly cleaned up.

### 6.8. `return` and Non-Exception Exits

`return` inside `try` **does not skip cleanup**:

```java
static String earlyReturn(List<String> events) throws IOException {
    try (Resource resource = open("A", events, false, false)) {
        events.add("return");
        return "ok";
    }
}
```

The `earlyReturnTest()` test confirms the order:

```text
open:A
return
close:A
```

The caller receives `"ok"` only after closing has completed successfully. If `close()` throws an exception while the `try` body is about to `return`, the `close()` exception can prevent the call from **returning a value**. This is a useful extra branch to test in APIs with early returns.

Similarly, if `break` or `continue` exits the body and leaves the `try-with-resources` block, resources are still closed per the construct's semantics.

### 6.9. `null` Resource Still Allows the `try` Body to Run

In `nullResource()`, one resource is `null` and another is a valid object. Java **skips `close()` for the `null` resource**, not the entire `try` block.

The test proves that `live` is used while no close event occurs for `missing`. If code inside the `try` body invokes a method on `missing`, `NullPointerException` still occurs: `try-with-resources` only avoids calling `close()` on a `null` reference during cleanup; it does not turn `null` into a valid object.

### 6.10. Cleanup Must Happen Before `catch`/`finally`

`catchFinallyOrder()` throws an exception in the `try` body, expecting:

```text
open:A
close:A
catch
finally
```

This ensures handlers do not run while resources are still waiting to be closed within that same `try-with-resources` construct. If handler logic needs data before closing, collect the needed information **inside the `try` body** and pass independent values, rather than attempting to use a closed resource.

## 7. Porting These Tests to JUnit Jupiter

The standalone test suite above requires zero dependencies. In real Java projects using JUnit Jupiter, each function can be turned into a separate `@Test`, replacing `check` and `checkEvents` with assertions bearing clear failure messages.

Example **test method placed inside a test class**, assuming `Resource` and `open(...)` exist in the fixture and the project has configured JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void bodyExceptionWinsWhenCloseAlsoFails() {
    List<String> events = new ArrayList<>();
    IOException body = new IOException("body");

    IOException caught = assertThrows(IOException.class, () -> {
        try (Resource resource = open("A", events, false, true)) {
            throw body;
        }
    });

    assertSame(body, caught);
    assertEquals(1, caught.getSuppressed().length);
    assertEquals("close:A",
            caught.getSuppressed()[0].getMessage());
    assertEquals(List.of("open:A", "close:A"), events);
}
```

This is an **illustrative snippet, not a standalone Java file**: imports go at the top of the file; `@Test` and the method go inside a test class; the fixture must declare or import `Resource` and `open(...)`. When applying in real code, check project dependency configuration, version, and test engine.

Key assertions:

- `assertThrows(...)` checks the exception type reaching the caller.
- `assertSame(...)` checks the **exact original exception instance**.
- `assertEquals(...)` checks messages or the count of suppressed exceptions.
- `assertIterableEquals(...)` or `assertEquals(List.of(...), events)` checks operation **order**.
- `assertDoesNotThrow(...)` can be used for the happy path, though a separate assertion is still needed to verify the resource was closed.

**Avoid writing only `assertThrows(IOException.class, ...)` for every failure case.** That alone does not prove the resource closed, the closing order, which exception was primary, or which suppressed exceptions were preserved.

## 8. Testing Real Resources vs. Test Doubles: When to Use Which?

### 8.1. Unit Tests: Fake Resources for Order and Exceptions

Use fake resources like `Resource` in section 5 when you need precise control over **rare cases**:

- Closing a resource throws an exception.
- Multiple resources all throw errors while closing.
- An initializer throws an error after another resource opened successfully.
- Closing order and handler order.
- `null` resources and early-return paths.

These scenarios are difficult to reproduce reliably with real files or sockets. Test doubles make tests **fast, deterministic, and environment-independent**.

### 8.2. Integration Tests: Verifying Real API Contracts

For `Files.newBufferedReader(path)`, `Files.newOutputStream(path)`, sockets, or JDBC, also test what test doubles cannot guarantee:

- Happy path actually reads/writes the right content and properly closes resources.
- Failure paths do not leave connections/streams open past the permitted scope.
- Close failure behavior and exceptions of the real API, if safely reproducible.
- Resource ownership order when wrappers also close underlying streams.
- Cleanup when external libraries manage transactions or connection pools.

For file tests, create temporary paths and directories using your test framework's mechanism (such as `@TempDir` in JUnit Jupiter), never hardcoded paths or real user files. Test production code against real resources, yet never use timing/sleep as sole proof of closing.

### 8.3. Behaviors to Test per Specific Contract

`AutoCloseable.close()` **does not guarantee** every implementation is safe to call repeatedly, nor does every resource expose an `isClosed()` state. Hence an integration test should observe state through the resource's published API or reasonable fakes/instrumentation, rather than assuming you can query "closed" on every resource.

If a wrapper owns the underlying stream, test whether closing the wrapper closes the underlying stream as expected; avoid putting both the wrapper and the underlying stream in the same header when repeated closing is not guaranteed safe.

## 9. Common Test Design Mistakes

| Insufficient Test Approach | Risk | Fix |
| --- | --- | --- |
| Asserting only returned data | Fails to detect leaked resources | Record `close` events / measure state per contract |
| Testing only the happy path | Misses cleanup bugs on exception paths | Simulate body failure, close failure, and both |
| Checking only exception class | Unknown whether the original error was kept | `assertSame` on original exception when appropriate |
| Checking only `getMessage()` | Fails to notice missing suppressed exceptions | Assert `getSuppressed()` and each error's type/message |
| Asserting "both A and B closed" while ignoring order | Misses wrong closing order | Assert exact `close:B → close:A` |
| Not testing second initializer failure | May miss cleanup of the first resource | Simulate B failing to open, check A still closes |
| Testing with public files/network and timing | Flaky, environment-dependent, hard to trigger close errors | Unit test with test doubles; isolated integration tests |
| Using Java `assert` while forgetting `-ea` | Assertions may not run | Use JUnit assertions or `check` throwing `AssertionError` |
| `catch (Exception e) { }` inside a test | Swallows exceptions, making tests falsely "PASS" | Assert expected exceptions; unexpected errors must fail the test |
| Printing `PASS` before checks | Reports false results | Print `PASS` **only after** checks |
| Tests sharing one mutable event list | Tests interfere and hide bugs | Give each test a fresh fixture/event list |
| Asserting fixed line numbers in stack traces | Brittle across refactors or compilers | Test cause/suppressed relationships, not full stack-trace strings |

**Note:** `java -ea` enables Java's `assert` keyword, yet `-ea` is not required to run the `check(...)` calls in the complete example. When porting to JUnit, JUnit assertions always execute under the test framework regardless of `-ea`.

## 10. Advanced Scenarios to Add Based on Application Needs

The 10-case test suite above covers foundational behavior. Specific systems may also need:

1. **`close()` throws during `return`:** test that the close exception propagates; the caller does not receive the pending return value.
2. **First initializer fails:** no prior resource to close; the `try` body does not run.
3. **Third initializer fails:** already-opened A and B must close in order B then A; close errors are suppressed per rules.
4. **Resource implementing `AutoCloseable` throws a broad checked exception:** check `throws` or `catch` signatures accordingly instead of forcing all errors to `IOException`.
5. **Multiple suppressed exceptions:** verify the list contains all close errors produced in cleanup order.
6. **Body throws an unchecked exception:** `RuntimeException` is also an abrupt exit and must still trigger cleanup.
7. **Application translates exceptions into business types:** check the wrapper has the right `cause` while the cause's suppressed errors are not lost.
8. **Pre-declared resource** (`try (existing)`, Java 9+): check the resource still closes on exit; the variable stays in the outer scope yet must not be assumed usable after closing.
9. **Logging system:** log exceptions only at appropriate boundaries, ensuring the logger receives the `Throwable` when stack trace, cause, and suppressed are needed; avoid duplicate logging across all layers.

These items are **extension ideas**; the standalone test suite in section 5 actually verifies the 10 core scenarios and does not claim to cover every advanced branch.

## 11. Self-Check Questions

**Question 1.** If the `try` body throws `IOException A`, and `close()` throws `IOException B`, which error does the caller receive?  
**Answer:** A is primary. B is inside `A.getSuppressed()`; tests should assert the exact **object A** and exact suppressed B.

**Question 2.** Two resources A and B open successfully, and B fails to close first; does Java still attempt to close A?  
**Answer:** Yes. Closing proceeds for the remaining initialized resources; if A also fails to close and there was no `try`-body error, A's error can be suppressed onto B's close error.

**Question 3.** Initializing B fails after A already opened; does the `try` body run?  
**Answer:** No. A is closed, while B has no successfully registered resource to close from the failed initialization.

**Question 4.** Does a test that merely sees `assertThrows(IOException.class, ...)` succeed prove there is no resource leak?  
**Answer:** No. You must verify close events or resource state, including ordering when multiple resources exist.

**Question 5.** Does `return` inside a `try-with-resources` body skip `close()`?  
**Answer:** No. Java runs cleanup before the caller receives the result; if cleanup throws an error, the return may not happen.

**Question 6.** If one resource is `null`, does Java skip the entire `try` body and all other resources?  
**Answer:** No. It only skips calling `close()` on the `null` resource. Other initializers and the `try` body still run if there are no other errors.

**Question 7.** Why use events like `open:A, close:A` instead of just printing `PASS`?  
**Answer:** Because events confirm actual cleanup behavior, catching missing/duplicate closes and wrong closing orders.

## 12. Project Application Checklist

Before considering a method using `try-with-resources` adequately tested, verify:

- [ ] Happy path checks both return results **and** resource closing.
- [ ] Error in `try` body still closes resources, and the original error is not lost.
- [ ] Error in `close()` when body succeeds is properly propagated/resolved.
- [ ] Simultaneous body error and close error: primary and suppressed are accurate.
- [ ] Two or more resources close in reverse order.
- [ ] One failing `close()` does not block cleanup of earlier resources.
- [ ] Mid-header initialization error: earlier opened resources are cleaned up, body does not run.
- [ ] `return` or early-exit paths do not skip cleanup.
- [ ] `null` cases are tested per the application's input contract.
- [ ] `catch`/`finally` execute after corresponding cleanup.
- [ ] Tests are independent, deterministic, do not swallow exceptions, and do not depend on timing or shared mutable state.
- [ ] Integration tests cover real production resource behavior.

## 13. Conclusion and Official Documentation

**Testing `try-with-resources` is not just checking whether the right result is returned or an exception is thrown.** The goal is to prove the **resource lifecycle** is correct across both normal and abnormal paths, and that all exceptions needed for diagnosis are preserved. The most effective unit-testing tool is a **fake resource with an event log and controllable failures**, combined with assertions for **close order, primary exception, suppressed exceptions, and caller behavior**.

Current reference documentation:

- [Java Language Specification 17, `14.20.3 — `try`-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization, reverse closing order, close errors, suppressed exceptions, and block completion modes.
- [Java SE 17 API — `AutoCloseable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract, exception types, and idempotence notes.
- [Java SE 17 API — `Throwable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getSuppressed()`, `getCause()`, and diagnostic info.
- [JUnit Jupiter User Guide — Assertions](https://docs.junit.org/current/user-guide/#writing-tests-assertions): how to write unit tests with `assertThrows`, `assertEquals`, and `assertSame` in JUnit-based projects.