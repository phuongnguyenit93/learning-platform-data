# Static Mock Already Registered or Unclosed Resource Error

## Learning Objectives

When Java tests use Mockito to intercept `static` methods, `Mockito.mockStatic(SomeClass.class)` creates a **mocking scope that must be closed**. A fairly common error occurs when a test opens a static mock for the same class again on the **same thread** while the previous scope is still active. Mockito may report that *static mocking is already registered in the current thread*.

The issue does not necessarily lie in business logic. Often this is a **test-double lifecycle management mistake**: keeping the scope open too long, forgetting `close()`, accidentally registering overlapping scopes, or sharing fixtures across tests. Conversely, a static mock opened on the JUnit thread also **does not automatically apply** to calls executing on worker threads.

In the **Troubleshooting** chapter of the module on practicing test doubles and Mockito, you will:

- Understand what `MockedStatic<T>` is and why it differs from regular `@Mock`/`Mockito.mock(...)`.
- Recognize and safely reproduce the **static mock already registered** error without leaking scope to subsequent tests.
- Use `try-with-resources` to ensure `close()` runs even if assertions or SUT code throw exceptions.
- Distinguish `reset()`, `clearInvocations()`, `isClosed()`, and `close()` on a static mock.
- Manage static scopes properly in JUnit 5 with `@BeforeEach`/`@AfterEach` when local scopes are infeasible.
- Distinguish unclosed-scope errors from **unsupported MockMaker**, **unstubbed static calls**, **`MockitoExtension`**, or **execution on another thread**.
- Use Mockito's `MockedStatic.when(...)` and `verify(...)` properly while keeping the **real SUT**.
- Choose alternative designs like `Clock`, interfaces, and constructor injection so tests stay short, deterministic, and less fragile on refactoring.

Examples are based on **Java 17+, JUnit Jupiter 5, and Mockito supporting scoped static mocking on the JVM** (typically Mockito 5 with a compatible inline MockMaker). Exact versions, instrumentation environments, and error messages may vary across projects.

## 1. Identifying the Error Message

A typical message looks like:

```text
org.mockito.exceptions.base.MockitoException:
For com.example.LegacyTime, static mocking is already registered
in the current thread

To create a new mock, the existing static mock registration
must be deregistered
```

This is an **illustrative message example**, not a verbatim guarantee across every Mockito version.

Key takeaways from the message:

1. Mockito is attempting to **register a static mock** for a class, e.g., `LegacyTime`.
2. In the **current thread**, an active static mock registration already exists for that exact class.
3. The prior scope must be **closed/deregistered** before creating a new scope for the same class on that thread.

This message differs from the following errors:

- `MissingMethodInvocationException`: calling `Mockito.when(RealType.staticMethod())` like an instance mock call without a valid invocation.
- `UnnecessaryStubbingException`: a valid stub that went unused by the test under strictness rules.
- `MockitoException` from MockMaker/instrumentation: the runtime cannot support static mock creation at all.
- `NullPointerException` when an unstubbed static method returns an unsuitable default value that SUT code then uses.
- `AssertionError` because the SUT's future/output violates the contract.

**Do not start by editing assertions or enabling `lenient()`.** If the problem is overlapping scope registration, fix **how scopes are created and closed**.

## 2. `MockedStatic` Is a Lifecycle Resource, Not a Regular Mock Instance

Mockito is normally used like this:

```java
PriceCatalog catalog = Mockito.mock(PriceCatalog.class);

Mockito.when(catalog.priceCents("SKU-7"))
    .thenReturn(2_500L);
```

`catalog` is a **mock object**; the test passes it into the SUT via constructor and verifies calls on that object.

For static methods:

```java
MockedStatic<LegacyTime> timeScope =
    Mockito.mockStatic(LegacyTime.class);
```

`timeScope` **is not a `LegacyTime` instance**. It is a **controller** managing interception of `LegacyTime`'s static methods within an appropriate scope. This controller implements `AutoCloseable`, so it must be closed.

| Aspect | Instance mock `@Mock PriceCatalog` | `MockedStatic<LegacyTime>` |
|---|---|---|
| What the test uses | A mock instance injected into the SUT | Controller for **static calls** on a class |
| Stubbing | `when(catalog.method())` | `scope.when(() -> LegacyTime.method())` |
| Verification | `verify(catalog).method()` | `scope.verify(() -> LegacyTime.method())` |
| Scope | By instance reference | **Registered to the thread creating the scope** |
| Needs per-instance `close()`? | No, for ordinary mocks | **Yes**, for static scopes |
| Automatically passes across executors? | SUT can pass/reference mock instances | **Does not automatically propagate to worker threads** |
| Proper cleanup | Normal fixture/lifecycle completion | `try-with-resources` or `close()` on owning thread |

**Core distinction:** `Mockito.reset(instanceMock)` only changes mock instance state, whereas `scope.close()` releases the **static mocking registration**. They are not the same operation.

## 3. Scope Model: One Registration, One Owning Thread, One Lifetime

```mermaid
sequenceDiagram
    participant J as JUnit thread
    participant M as Mockito static scope
    participant W as Worker thread
    J->>M: mockStatic(LegacyTime.class)
    Note over J,M: Static mock registered on JUnit thread
    J->>M: scope.when(...).thenReturn(fixed)
    J->>J: LegacyTime.now() → stubbed
    J->>W: Executor runs LegacyTime.now()
    Note over W: Does not inherit JUnit thread's scope
    W-->>J: Real method result
    J->>M: scope.close()
    Note over J,M: Registration on JUnit thread released
    J->>J: LegacyTime.now() → real method
```

In practice, think in terms of three questions:

- **Who created the scope?** E.g., the thread running a `@Test` method or `@BeforeEach` callback.
- **Where does the static call happen?** On that same thread, or processed on a worker via `Executor`/`CompletableFuture`?
- **When is the scope closed?** Right when the test finishes, or accidentally lingering into subsequent tests?

Until you know the answers, never assume `@ExtendWith(MockitoExtension.class)` manages all static mock scopes for you.

## 4. Sample SUT: Checking Expiration Using a Legacy Clock

Suppose legacy code reads time from a static utility:

```java
import java.time.Instant;

final class LegacyTime {
    private LegacyTime() {}

    static Instant now() {
        return Instant.now();
    }
}
```

A business service must check whether a license has expired:

```java
import java.time.Instant;

record License(String id, Instant expiresAt) {}

final class LicenseService {
    boolean isExpired(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        Instant now = LegacyTime.now();
        return !license.expiresAt().isAfter(now);
    }
}
```

Business rule: if `expiresAt` is **after the current time**, the license is still valid; if equal to or before the current time, the license is expired.

Because the SUT calls `LegacyTime.now()` directly, tests may need to control time to avoid depending on the wall clock. For legacy code not yet refactorable, a scoped `MockedStatic` is appropriate. In new code, prefer injecting `Clock` (section 20).

## 5. Right Way: Bound Scope with `try-with-resources`

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LicenseServiceStaticMockTest {
    @Test
    void checksExpiryAgainstFrozenTime() {
        Instant frozen = Instant.parse("2026-01-01T10:00:00Z");
        LicenseService service = new LicenseService();

        try (MockedStatic<LegacyTime> time =
                 mockStatic(LegacyTime.class)) {

            time.when(LegacyTime::now).thenReturn(frozen);

            assertTrue(service.isExpired(
                new License(
                    "L-1",
                    Instant.parse("2026-01-01T09:59:59Z")
                )
            ));

            assertFalse(service.isExpired(
                new License(
                    "L-2",
                    Instant.parse("2026-01-01T10:00:01Z")
                )
            ));
        }
        // time.close() is called automatically, even if assertions fail.
    }
}
```

This is a valuable unit test because:

1. **`LicenseService` is the real SUT**: validation and time comparison still execute.
2. `LegacyTime.now()` is a static dependency controlled inside an **explicit scope**.
3. The test does not need to wait for real wall time or use `Thread.sleep`.
4. Upon exiting `try-with-resources`, Java calls `close()` on `time` even if the test body throws an exception.
5. Another test can open a fresh scope for `LegacyTime` on the same thread without an old registration lingering.

**Do not annotate `LegacyTime` with `@Mock LegacyTime`** expecting static calls to be intercepted. `@Mock` creates an instance mock, whereas `LegacyTime.now()` needs no instance to be called.

### Why Should You Not Merely Assert the Static Mock Returns Its Stub?

```java
try (MockedStatic<LegacyTime> time =
         mockStatic(LegacyTime.class)) {
    time.when(LegacyTime::now).thenReturn(frozen);
    assertEquals(frozen, LegacyTime.now());
}
```

This snippet only checks **Mockito's stub mechanism**, without testing `LicenseService` logic. It can help when diagnosing MockMaker, yet business tests must **call the real SUT** and assert SUT outcomes.

## 6. Safely Reproducing the "Already Registered" Error

The error can happen **right at the second `mockStatic` call**, before the test even stubs any call:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.exceptions.base.MockitoException;

class DuplicateStaticRegistrationTest {
    @Test
    void cannotRegisterSameClassTwiceOnOneThread() {
        try (MockedStatic<LegacyTime> first =
                 mockStatic(LegacyTime.class)) {

            // Same JUnit thread; first scope is still active.
            assertThrows(
                MockitoException.class,
                () -> mockStatic(LegacyTime.class)
            );
        }

        // first has been closed; a new registration on this thread is valid.
        try (MockedStatic<LegacyTime> second =
                 mockStatic(LegacyTime.class)) {
            second.when(LegacyTime::now)
                .thenReturn(java.time.Instant.EPOCH);
        }
    }
}
```

**This is a test for learning lifecycle errors**, not a mandatory production test template to retain in every project.

Key points:

- Not calling `first.when(...)` **does not make the first scope disappear**. Merely registering the scope occupies the static-mocking slot for that class on the current thread.
- `assertThrows` only proves the second registration was rejected; exact message wording may change across versions, so do not assert verbatim text.
- `first` **is always closed** by `try-with-resources`, preventing this reproduction test from breaking other tests.
- `second` opens after the first scope closed, so there is no conflict for the same class on that thread.

If you encounter this error in a suite while the isolated test PASSES, it is a clue that an earlier test may have leaked a scope **on the same worker thread**. However, test order and thread reuse depend on JUnit/runner settings; inspect the actual lifecycle rather than concluding purely from the symptom.

## 7. Wrong Pattern: Opening a Static Mock and Forgetting to Close It

An anti-pattern:

```java
// WRONG: unbounded lifetime.
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);

time.when(LegacyTime::now).thenReturn(frozen);

// ... many assertions ...
// Missing time.close().
```

**Why is this dangerous?**

- The static mock scope can stay registered on the thread running the test.
- A subsequent test calling `Mockito.mockStatic(LegacyTime.class)` on that thread can receive **already registered**.
- Calls to `LegacyTime.now()` on that thread can still receive stubbed values, causing other tests to PASS or FAIL mysteriously.
- If the test fails early via `assertThrows`/assertions/exceptions, a `close()` placed at the end of the method **is never reached**.

**Standard fix:**

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {

    time.when(LegacyTime::now).thenReturn(frozen);
    // Run real SUT and assert results here.
}
```

Just place the scope inside a block with a deterministic end point. No `Thread.sleep`, no `Mockito.reset(...)`, and no disabling strictness checks are needed.

### `close()` at the End of the Method Is Not Safe Enough

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);

time.when(LegacyTime::now).thenReturn(frozen);

// If this throws an exception, close() is never reached.
service.isExpired(invalidLicense);

time.close();
```

You can use `try/finally` to guarantee closing, yet `try-with-resources` expresses intent more clearly and is less error-prone:

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);
try {
    time.when(LegacyTime::now).thenReturn(frozen);
    service.isExpired(validLicense);
} finally {
    time.close();
}
```

Both `try-with-resources` and `try/finally` are valid as long as `close()` is guaranteed to run **on the scope-owning thread**. Never offload cleanup to another executor.

## 8. Another Cause: A Helper Silently Opens a Second Scope

Suppose a test already opened a static mock, then calls a helper that also opens the same class:

```java
void prepareFrozenClock() {
    // This helper opens its own scope; easily collides with an open scope.
    Mockito.mockStatic(LegacyTime.class);
}
```

When the caller already holds a scope:

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    prepareFrozenClock(); // May throw already registered.
}
```

**Design flaw here:** who owns the static scope? The helper created a controller without returning it for the caller to close, nor knowing whether the caller already opened one.

### Fix: Helper Configures Only the Caller-Owned Scope

```java
private void stubFrozenTime(
        MockedStatic<LegacyTime> scope,
        java.time.Instant frozen) {
    scope.when(LegacyTime::now).thenReturn(frozen);
}
```

The caller owns creation and closing:

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    stubFrozenTime(time, frozen);
    // Call real SUT.
}
```

**Rule:** only one place **owns the lifecycle**; helpers can accept the controller to configure it, never silently creating a duplicate scope for the same class. Passing the controller should normally occur **on the same thread**.

## 9. JUnit 5: `@BeforeEach` and `@AfterEach` When Shared Setup Is Needed

`try-with-resources` inside each `@Test` is the preferred option. Still, sometimes many tests in one class need a static scope prepared before every test. You can manage a field via `@BeforeEach`/`@AfterEach`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LicenseServiceWithLifecycleTest {
    private MockedStatic<LegacyTime> time;
    private LicenseService service;

    @BeforeEach
    void setUp() {
        service = new LicenseService();
        time = mockStatic(LegacyTime.class);
        time.when(LegacyTime::now).thenReturn(
            Instant.parse("2026-01-01T10:00:00Z")
        );
    }

    @AfterEach
    void tearDown() {
        if (time != null && !time.isClosed()) {
            time.close();
        }
    }

    @Test
    void expiredAtCurrentTime() {
        assertTrue(service.isExpired(
            new License(
                "L-1",
                Instant.parse("2026-01-01T10:00:00Z")
            )
        ));
    }
}
```

**Important conditions:**

- Each `@BeforeEach` must open a **fresh scope**, and `@AfterEach` closes **that specific test's** scope.
- Never store `MockedStatic` in a `static` field shared across the entire suite.
- Never call `mockStatic(LegacyTime.class)` again inside a test method when `@BeforeEach` already opened it.
- Never only call `time.reset()` in `@AfterEach`; it must be **closed**.
- Never use this shared field in multithreaded execution scenarios without controlling the owning thread.

JUnit typically runs callbacks for a test run according to its lifecycle, yet if a project uses custom extensions, parallelism, or special runners, **verify the owning thread**. The `MockedStatic` API is not designed for one thread to open a scope while another thread freely manipulates/closes the controller.

### Why Still Prefer Scopes Inside `@Test` Itself?

With `try-with-resources`, readers see immediately **where the scope opens and closes**, and tests that do not need static time remain unaffected. With `@BeforeEach`, every test in the class inherits the scope, even tests checking validation that never call `LegacyTime.now()`.

Do not place overly broad stubbing in shared setup if it can live directly inside relevant tests. That also avoids strictness errors when Mockito flags unused stubbings.

## 10. What If Setup Throws Before Cleanup?

A tricky case is opening the scope and then performing steps that may throw an exception **before the test body runs**. For example:

```java
@BeforeEach
void setUp() {
    time = Mockito.mockStatic(LegacyTime.class);
    initializeExternalFixture(); // May throw an exception.
}
```

If execution fails to reach planned cleanup logic, the scope risks being left open. In JUnit Jupiter, regular cleanup callbacks still execute in many setup-failure scenarios, yet **do not rely on that assumption in place of clear resource ownership**, especially when combining extensions or threads.

Ways to reduce risk:

1. **Prefer `try-with-resources` inside test methods** when a static scope serves only one scenario.
2. If using lifecycle fixtures, assign the controller to the field **immediately upon creation**, ensuring `@AfterEach` can see and close it.
3. Run unrelated/non-static setup steps **before opening the scope** whenever possible.
4. Never create a static scope inside a helper and discard the controller reference.
5. Never rely on `reset` or a global cleanup hook detached from the specific mock's lifecycle.
6. Never catch/swallow setup errors and let the test run with a scope in an ambiguous state.

## 11. How Does `close()` Differ from `reset()`?

This is the core point of this diagnostic lesson.

| API on `MockedStatic<T>` | Effect | Releases static mock registration? |
|---|---|---|
| `scope.when(...).thenReturn(...)` | Configures stubbing for static invocations | **No** |
| `scope.verify(...)` | Verifies invocations inside the scope | **No** |
| `scope.clearInvocations()` | Clears recorded invocation history | **No** |
| `scope.reset()` | Resets stubbing/interaction state of the static mock | **No** |
| `scope.isClosed()` | Reports whether the controller is closed | **No**, only inspects state |
| `scope.close()` | Closes controller, releases static mocking registration | **Yes** |

The clearest proof is resetting while the scope remains open:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class ResetIsNotCloseTest {
    @Test
    void resetDoesNotDeregisterStaticMock() {
        try (MockedStatic<LegacyTag> tag =
                 mockStatic(LegacyTag.class)) {

            tag.when(LegacyTag::value).thenReturn("STUB");
            assertEquals("STUB", LegacyTag.value());

            tag.reset();

            // Reset removed the stub, yet the scope remains active.
            assertFalse(tag.isClosed());

            // With normal default answer, unstubbed String → null.
            assertNull(LegacyTag.value());
        }

        // After close, the real method returns "REAL" again.
        assertEquals("REAL", LegacyTag.value());
    }
}
```

With the illustrative class:

```java
final class LegacyTag {
    private LegacyTag() {}

    static String value() {
        return "REAL";
    }
}
```

This test emphasizes that `reset` alters **the mock's answers**, yet **does not alter registration status**.

**Do not do:**

```java
MockedStatic<LegacyTag> tag =
    Mockito.mockStatic(LegacyTag.class);
tag.reset(); // Does not release registration.
Mockito.mockStatic(LegacyTag.class); // Can still fail with already registered.
```

The example above is an **anti-pattern** and must not be placed into a real suite without cleanup; do not run it as a normal test leaving a leaked scope behind.

## 12. Use `isClosed()` to Inspect, Not to Replace Cleanup

`isClosed()` can help when a code path is unsure whether a scope is already closed:

```java
if (time != null && !time.isClosed()) {
    time.close();
}
```

Yet distinguish clearly:

- `isClosed() == false` means this controller is still open; it **does not** prove any static call was stubbed.
- `isClosed() == true` means this controller is closed; it **does not** guarantee no other static mock registration created elsewhere exists on that thread.
- `isClosed()` does not close the scope.
- Calling `close()` repeatedly on the same controller can cause state errors; use `try-with-resources` or guards in valid cleanup.

If a test reports already registered even though the controller you are looking at is closed, search for **another controller** opened in a helper, extension, superclass, setup, or earlier test.

## 13. Failures Appearing Across Multiple Tests: Do Not Rely on Execution Order

A scenario prone to suite failures:

```java
class UnsafeTests {
    @Test
    void first() {
        // WRONG: opens scope without closing.
        Mockito.mockStatic(LegacyTime.class);
    }

    @Test
    void second() {
        // Can fail if executed after first on the same thread.
        Mockito.mockStatic(LegacyTime.class);
    }
}
```

This example only illustrates an **anti-pattern** and should not run verbatim in a suite.

JUnit Jupiter **does not guarantee** two methods run in order `first` then `second`. Furthermore, test thread reuse depends on the runner/configuration. Thus "passes alone, fails in suite" is a **clue**, not definitive proof of which exact test leaked.

Reasonable investigation steps:

1. Search related tests for every `mockStatic(LegacyTime.class)` call.
2. Check each call against `try-with-resources` or guaranteed cleanup.
3. Inspect `@BeforeEach`, `@AfterEach`, base test classes, extensions, and shared helpers.
4. Check if any scope was opened and its controller reference dropped.
5. Reproduce **in the real execution environment**, yet never fix by forcing test execution order.
6. After fixing lifecycles, re-check both the isolated test and the full suite.

**Do not use `@TestMethodOrder` to hide resource leaks.** Independent tests must never pass only when run in a fixed order.

## 14. Nested Scopes: Same Class vs. Different Targets

Error-prone pattern:

```java
try (MockedStatic<LegacyTime> outer =
         Mockito.mockStatic(LegacyTime.class)) {

    // Must not open the same class again on the same thread
    // while outer is still active.
    try (MockedStatic<LegacyTime> inner =
             Mockito.mockStatic(LegacyTime.class)) {
        // ...
    }
}
```

If a helper or test method opens the same class twice, Mockito does not treat them as auto-stacked/restored nested overrides. The second registration may be rejected.

### Fix 1: Reuse the Open Scope

```java
try (MockedStatic<LegacyTime> time =
         Mockito.mockStatic(LegacyTime.class)) {
    time.when(LegacyTime::now).thenReturn(frozen);

    runScenarioUsingSameScope(time);
}
```

Here `runScenarioUsingSameScope` is an illustrative helper that does not call `mockStatic(LegacyTime.class)` itself. Avoid making helpers depend on Mockito controllers when production design can be improved; this is strictly for organizing **test code** when a static dependency cannot be changed yet.

### Fix 2: Two Sequential, Non-Overlapping Scopes

```java
try (MockedStatic<LegacyTime> first =
         Mockito.mockStatic(LegacyTime.class)) {
    first.when(LegacyTime::now).thenReturn(earlier);
    // Scenario A.
}

try (MockedStatic<LegacyTime> second =
         Mockito.mockStatic(LegacyTime.class)) {
    second.when(LegacyTime::now).thenReturn(later);
    // Scenario B.
}
```

`earlier`/`later` are `Instant` variables defined by the test. These are **two sequential phases** inside one method. If they represent two independent behaviors, writing **two separate `@Test` methods** is still easier to read and diagnose.

## 15. Another Thread: Static Scope Does Not Automatically Propagate to Workers

Mockito scoped static mocking is bound to the **thread that created the scope**. A static call running on an executor worker does not automatically inherit the JUnit thread's stubbing.

Use a static class with a stable real return value to observe:

```java
final class LegacyTag {
    private LegacyTag() {}

    static String value() {
        return "REAL";
    }
}
```

Deterministic test without `Thread.sleep`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockWorkerBoundaryTest {
    @Test
    void scopeDoesNotAutomaticallyApplyToWorker()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            try (MockedStatic<LegacyTag> tag =
                     mockStatic(LegacyTag.class)) {
                tag.when(LegacyTag::value).thenReturn("STUB");

                assertEquals("STUB", LegacyTag.value());

                CompletableFuture<String> result =
                    CompletableFuture.supplyAsync(
                        LegacyTag::value, worker
                    );

                assertEquals(
                    "REAL", result.get(2, TimeUnit.SECONDS)
                );
            }
        } finally {
            worker.shutdownNow();
        }
    }
}
```

**This is not an "already registered" error.** The test opened a scope cleanly on the JUnit thread, yet the call inside the worker was not intercepted. Without recognizing this boundary, a test author might bump timeouts or open a second scope in the wrong place, compounding the problem.

The long-term fix is usually **injecting a replaceable dependency** (`Clock`, `Supplier`, factory, interface) instead of trying to control every thread through a static controller.

**Never use a `MockedStatic` controller from another thread** for stubbing/verification/cleanup; this API is not designed as a thread-safe shared controller.

## 16. `MockitoExtension` Does Not Auto-Close Manually Created Scopes

A common misconception:

```java
@ExtendWith(MockitoExtension.class)
class MyTest {
    @Mock PriceCatalog catalog;

    @Test
    void something() {
        Mockito.mockStatic(LegacyTime.class);
        // Forgot close().
    }
}
```

`MockitoExtension` initializes/manages **Mockito mocks from annotations/parameters**, strictness, and appropriate sessions. It **does not turn manually called `mockStatic(...)` calls into auto-closed resources**.

If a test calls `Mockito.mockStatic(...)` manually, you still must **own and close the controller**. Having `@Mock` or `@InjectMocks` in the same class does not alter that rule.

Likewise:

- `Mockito.reset(catalog)` does not release `MockedStatic<LegacyTime>`.
- `Mockito.clearInvocations(catalog)` does not release static registrations.
- `Mockito.framework().clearInlineMocks()` is not a normal per-test lifecycle policy to replace `scope.close()`.
- `@DirtiesContext` belongs to Spring context management, not standard handling of static mocks registered on a test thread.

When unsure whether a test uses an instance mock or a static controller, check the **variable's type** and where `mockStatic` is called.

## 17. Static Mocks and Construction Mocks: Shared Resource Traits

Mockito also offers `MockedConstruction<T>` to control `new T(...)` calls within an appropriate scope.

```java
try (MockedConstruction<LegacyClient> clients =
         Mockito.mockConstruction(LegacyClient.class)) {
    // new LegacyClient(...) calls within the right scope/thread
    // can be intercepted by Mockito.
}
```

This is a **lifecycle controller**, so it also needs `close()`. However, do not conflate the three tools:

| Tool | What does it replace? | Cleanup |
|---|---|---|
| `@Mock LegacyClient client` | A dependency **instance** | Normal test lifecycle |
| `MockedStatic<LegacyTime>` | **Static** calls within the right scope/thread | `close()` |
| `MockedConstruction<LegacyClient>` | Intercepted **`new client`** calls within the right scope/thread | `close()` |

The "static mocking already registered" error concerns **duplicate static mock registration of the same class on a thread**, not having a normal `@Mock LegacyClient` in the same test. When using construction mocking, likewise avoid overlapping scopes with unclear ownership and understand thread boundaries.

## 18. Similar Errors with Different Fixes

| Symptom | Possible cause | Handling |
|---|---|---|
| `static mocking is already registered in the current thread` | Scope for the **same class** is still open on the current thread | Locate prior scope, close via `try-with-resources`/`close()` |
| `MissingMethodInvocationException` on `when(LegacyTime.now())` | No static controller created; real method ran directly | Use `scope.when(LegacyTime::now)` |
| Cannot create static mock on the first attempt | MockMaker/JVM instrumentation does not support that class/method | Check Mockito/JDK/MockMaker, move to injected seam |
| Static stub returns `null` unexpectedly | Inside scope yet method unstubbed; default answer returned | Stub exact method/arguments needed |
| Worker call receives real value | Scope opened on JUnit thread, does not propagate to worker | Inject dependency or structure test on right thread |
| Scope stays open despite `reset()` | Reset does not deregister | Call `close()` |
| Test A PASSES, Test B fails in suite | Prior test may have leaked scope on reused thread | Audit all `mockStatic` calls and cleanup |
| Closing scope on another thread throws confusing error | Controller is thread-confined | Create, use, and close on the same thread |
| `MockitoException` on repeated close | Controller may already be closed | Single owner closes once, use `try-with-resources` |
| `verify(mock)` misses static invocation | Used instance verify API for static call | `scope.verify(() -> StaticType.method())` |
| `UnnecessaryStubbingException` | Unused stub under strictness | Delete unused stub; never use `lenient` for scope leaks |
| Test still "closes scope" yet static call ran for real | Task ran on another thread or after scope closed | Check execution timing and thread |

**Do not "fix" everything with one trick.** Identify the exact exception, which class is mocked, and **on which thread and at what time** the static call occurs.

## 19. Diagnostic Workflow for Duplicate Registration Errors

A workflow you can apply immediately when seeing the message in CI or IDE:

1. **Read the first stack trace.** Identify the class passed to `mockStatic(Target.class)`.
2. **Search every place creating a scope for that class** in the failing test, helpers, `@BeforeEach`, base tests, and extensions.
3. **Separate scope creation from scope configuration.** `scope.when(...)` is not a new registration; `Mockito.mockStatic(...)` is a registration.
4. **Identify threads.** Is an old scope still alive on the same thread, or is the bug a static call from a worker skipping the mock?
5. **Check cleanup.** Is `close()` guaranteed via `try-with-resources` or `finally`?
6. **Inspect exception paths.** Can assertion failures, `assertThrows`, future timeouts, or setup failures bypass a manual `close()`?
7. **Check `reset`.** If code merely called `reset()` and opened a new scope, fix it to close the prior scope first.
8. **Isolate a minimal test.** Use a simple static class like `LegacyTag`, one scope, and one invocation to verify the environment.
9. **Fix ownership, not test order.** Every scope needs one clear owner and close point.
10. **Re-run the test and suite per project workflow**, confirming tests run independently without leaking into other cases.

### Decision Diagram

```mermaid
flowchart TD
    A["mockStatic(Target) fails"] --> B{"Message says already registered?"}
    B -->|Yes| C["Find prior scope on the same thread"]
    C --> D{"Guaranteed close present?"}
    D -->|No| E["try-with-resources / finally"]
    D -->|Yes| F["Find helper / setup opening second scope"]
    B -->|No| G{"MockMaker / instrumentation?"}
    G -->|Runtime error| H["Check JVM/Mockito/MockMaker"]
    G -->|No| I["Check static stubbing and threads"]
    E --> J["Re-run test and suite"]
    F --> J
    H --> J
    I --> J
```

The diagram helps categorize failures, not replace evidence from the specific stack trace. When the runtime cannot support static mocking on the first attempt, adding `close()` will not suddenly enable instrumentation.

## 20. Better Design: Inject `Clock` Instead of Mocking Static Time

When production code can be changed, `java.time.Clock` is usually far better than static mocking for time:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class LicenseServiceWithClock {
    private final Clock clock;

    LicenseServiceWithClock(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        return !license.expiresAt().isAfter(Instant.now(clock));
    }
}
```

**Production wiring:**

```java
LicenseServiceWithClock service =
    new LicenseServiceWithClock(Clock.systemUTC());
```

**Unit test needing zero Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LicenseServiceWithClockTest {
    @Test
    void usesFixedClockWithoutStaticMocking() {
        Clock frozen = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        LicenseServiceWithClock service =
            new LicenseServiceWithClock(frozen);

        assertTrue(service.isExpired(
            new License(
                "L-1",
                Instant.parse("2026-01-01T09:00:00Z")
            )
        ));

        assertFalse(service.isExpired(
            new License(
                "L-2",
                Instant.parse("2026-01-01T11:00:00Z")
            )
        ));
    }
}
```

Benefits:

- No `MockedStatic` to open or close.
- Zero risk of duplicate static mock registrations.
- Time input is an explicit dependency; tests are deterministic.
- Independent of which thread opened any scope when the service uses the injected `Clock` and passes it to workers.
- Refactoring logic without altering behavior is less likely to break mock setup.

When needing IDs, external service calls, or configuration lookups, the same principle applies: inject an `IdGenerator`, `Supplier`, factory, or adapter interface instead of calling static APIs everywhere.

## 21. Combining `Clock` with Mockito for Other Side Effects

Dropping static mocks does not mean abandoning Mockito. You still mock **other boundaries**:

```java
interface ExpirationNotifier {
    void notifyExpired(String licenseId);
}

final class LicenseMonitor {
    private final Clock clock;
    private final ExpirationNotifier notifier;

    LicenseMonitor(Clock clock, ExpirationNotifier notifier) {
        this.clock = clock;
        this.notifier = notifier;
    }

    void inspect(License license) {
        if (license == null || license.expiresAt() == null) {
            throw new IllegalArgumentException("Invalid license");
        }

        if (!license.expiresAt().isAfter(
                java.time.Instant.now(clock))) {
            notifier.notifyExpired(license.id());
        }
    }
}
```

Unit test:

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.mock;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LicenseMonitorTest {
    @Test
    void notifiesExpiredLicenseOnly() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        ExpirationNotifier notifier = mock(ExpirationNotifier.class);
        LicenseMonitor service = new LicenseMonitor(clock, notifier);

        service.inspect(new License(
            "L-1", Instant.parse("2026-01-01T09:59:59Z")
        ));

        verify(notifier).notifyExpired("L-1");
    }

    @Test
    void doesNotNotifyFutureLicense() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
        );
        ExpirationNotifier notifier = mock(ExpirationNotifier.class);
        LicenseMonitor service = new LicenseMonitor(clock, notifier);

        service.inspect(new License(
            "L-2", Instant.parse("2026-01-01T11:00:00Z")
        ));

        verifyNoInteractions(notifier);
    }
}
```

Here `Clock` is a real dependency with fixed time, while `ExpirationNotifier` is a Mockito mock representing a side effect. Tests protect the **decision to send notifications**, not how the service reads time via static methods.

This combination is usually clearer than mocking `Instant.now()` and a batch of static utilities, especially when code runs asynchronously.

## 22. Should Static Mocks Be Used to Verify Every Call?

The answer is **no**. If the goal is simply computing expiration, asserting the `isExpired(...)` outcome usually suffices. Do not add by default:

```java
time.verify(LegacyTime::now, Mockito.times(1));
```

Whether the clock is read **once or twice** can change during refactoring while outcomes remain right. Verify call counts only when truly part of the contract—for example, an external source bills per call or a timestamp must be sampled once for business consistency.

When a static method causes side effects like writing files or sending messages, verification may be needed to protect "send only once". Yet **mock verification only confirms the intercepted call**, not that the real external system received data.

Use `ArgumentCaptor`, Mockito instance mocks, or fakes at appropriate ports when inspecting outgoing payloads. Static mocking is not the only—and rarely the best—way to isolate external dependencies.

## 23. Why `reset` or `clearInvocations` Cannot Fix Brittle Tests

Suppose a broken test does:

```java
MockedStatic<LegacyTime> time =
    Mockito.mockStatic(LegacyTime.class);
time.when(LegacyTime::now).thenReturn(frozen);

time.clearInvocations();
time.reset();

// Still not closed → registration remains active.
```

An author might see the next test still failing and try adding more resets or clears. Yet those two operations only alter **stubbing/histories**; they never close the static scope.

Even after fixing to `close()`, consider why the test needed static mocking in the first place:

- Is the dependency a clock? Use `Clock`.
- Is the dependency IDs/random? Inject a controllable generator.
- Is the dependency a client accessed via a static global holder? Create an injected adapter/interface.
- Is the dependency hard-to-edit legacy code? Keep scoped mocks temporary, local, and guaranteed to close.

**Fixing the root cause has two levels:**

1. **Fix lifecycle immediately:** ensure every scope closes along every path.
2. **Improve design where appropriate:** reduce static mocking needs with explicit seams.

Never use `reset` as random trial-and-error until the suite turns green.

## 24. Mutation Exercises: Check Whether Tests Catch the Right Bugs

### Mutation A — Forgetting to Close the Scope

In section 5's test, temporarily replace `try-with-resources` with an uncleaned `mockStatic`. The isolated test may still PASS, while a suite reusing threads can throw "already registered".

**Do not commit this mutation to the repository.** Restore `try-with-resources` right away; the goal is only to understand leak risk, not add resource-leaking tests to regular suites.

### Mutation B — `reset` Instead of `close`

```diff
- time.close();
+ time.reset();
```

Registration is not released. If a new static mock for the same class is opened later on that thread, it will fail again. `reset` **is not** a resource-cleanup operation.

### Mutation C — Removing the Time Stub

```diff
- time.when(LegacyTime::now).thenReturn(frozen);
```

Inside an open static mock scope with default answers, an unstubbed `LegacyTime.now()` returns `null`. `LicenseService` tests can throw `NullPointerException` when comparing `expiresAt.isAfter(now)`. This is a **missing stub** error, not a duplicate registration error.

### Mutation D — Inverting Expiration Logic

```diff
- return !license.expiresAt().isAfter(now);
+ return license.expiresAt().isAfter(now);
```

Tests for `expired` and `not expired` must FAIL because business logic is inverted. That is why we assert **the real SUT**, not merely whether Mockito returns the stubbed value.

### Mutation E — Moving the Call to a Worker Thread

If the SUT moves `LegacyTime.now()` into a `CompletableFuture.supplyAsync(...)` running on another worker, a static scope opened on the JUnit thread **does not intercept** that call. The test must control the executor/completion or better yet inject `Clock`.

**After each mutation, restore the correct code.** Never create order-dependent tests just to reproduce leaks.

## 25. Checklist Before Closing a "Static Mock Already Registered" Issue

1. **Exact stack trace:** does the message say "already registered in the current thread" or something else?
2. **Exact class:** which class has duplicate `mockStatic` calls?
3. **Count registration points:** do tests, helpers, setup, base classes, or extensions open scopes for the same class?
4. **Is there a single clear owner?** The caller creates the controller and knows when to close it.
5. **Use `try-with-resources` or `finally`** to close on every path.
6. **Never use `reset`/`clearInvocations` instead of `close`.**
7. **Never open the same class twice while the first scope is still open** on the same thread.
8. **Never share controllers across threads**, and do not assume static stubs apply to workers.
9. **Do not rely on test order** or thread reuse as part of the test contract.
10. **If using `@BeforeEach`, ensure `@AfterEach` closes the scope** across all reasonable paths.
11. **Do not merely test that the static stub itself works:** call the real SUT, assert outputs/exceptions, and verify necessary side effects.
12. **Consider refactoring with `Clock`/adapters/factories**, especially if multiple tests hit scope issues.
13. **Distinguish MockMaker errors from lifecycle errors**, avoiding irrelevant JVM flags or disabling strictness.
14. **Re-run isolated tests and the full suite** per project workflow; do not treat file writes alone as full QA verification.

## 26. Knowledge Self-Check

**Question 1.** Why can a second `Mockito.mockStatic(LegacyTime.class)` call on the same thread fail even if the first scope stubbed no methods?

**Answer:** Because **static mocking registration** occurred when opening the first scope. Stubbing does not determine whether the scope occupies the slot. Close the first scope before registering the same class again.

**Question 2.** Does `MockitoExtension` auto-close every `MockedStatic` controller created manually inside a test?

**Answer:** No. Tests must manage controller lifecycles explicitly, preferring `try-with-resources` or proper cleanup.

**Question 3.** Does `scope.reset()` release a static registration?

**Answer:** No. `reset` clears stubbings/history, whereas `scope.close()` closes the controller and deregisters the static mocking scope.

**Question 4.** A test uses `@BeforeEach` to create `MockedStatic`, then a test method creates another scope for the same class. What is the issue?

**Answer:** Two overlapping registrations on the same thread. Reuse the controller created by setup or drop the setup scope so each test uses `try-with-resources`.

**Question 5.** Why does test A PASS alone while test B reports already registered in the full suite?

**Answer:** A scope from an earlier test may have leaked and the thread was reused. That is only a hypothesis; inspect scope creation/closing and test runner config rather than relying on test order.

**Question 6.** Does a static mock on the JUnit thread apply to `CompletableFuture.supplyAsync(..., worker)`?

**Answer:** Not automatically. Mockito static/construction mock scopes are bound to the thread that created them; workers run real code unless an appropriate dependency-replacement mechanism is used.

**Question 7.** Can `MockedStatic.isClosed()` substitute for `close()`?

**Answer:** No. `isClosed()` only observes whether the controller was closed; it never releases registration.

**Question 8.** Why is `Clock.fixed(...)` usually better than mocking `LegacyTime.now()` for expiration tests?

**Answer:** `Clock` is an injected dependency requiring no scoped static mocking, risking no duplicate registrations, and passing to workers via standard Java references.

**Question 9.** Does a passing `verify(mock)` prove the real message broker/email server received the data?

**Answer:** No. It only confirms interaction with the mock; integration/contract tests are needed when out-of-process connectivity and processing are requirements.

**Question 10.** If `LegacyTime.now()` returns `null` while a static scope is open, does that guarantee the scope closed?

**Answer:** No. The scope may **still be open** yet unstubbed, causing Mockito to return its default answer. Once a scope closes on its owning thread, the real method normally executes again.

### Key Takeaways

- **"Static mocking is already registered in the current thread"** usually means **another scope for the same class is still open on that thread**.
- `MockedStatic<T>` is a **lifecycle controller**, not an `@Mock` instance; use `try-with-resources` or `close()` on the owning thread.
- **`reset()` and `clearInvocations()` do not replace `close()`**; they never deregister static mocks.
- `MockitoExtension` does not auto-clean manual `mockStatic(...)` calls; tests must manage ownership and closing points.
- Static scopes **do not automatically propagate to worker threads**; in async code, check execution threads, future completion, and cleanup.
- For business logic, **keep the SUT real, stub dependencies just enough, and assert outcomes**; do not over-verify merely because a static mock exists.
- Long-term, **injecting `Clock`, factories, or interfaces** makes tests deterministic and avoids global/static interception lifecycle hazards.
