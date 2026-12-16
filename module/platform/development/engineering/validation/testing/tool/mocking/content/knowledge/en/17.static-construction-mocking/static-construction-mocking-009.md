# Closing Resources to Prevent Configuration Leaks Between Tests

## Learning Objectives

When Java unit tests must simulate a `static` method or a `new` call, Mockito lets you open a **temporary mocking scope** using `MockedStatic<T>` and `MockedConstruction<T>`. If you forget to close these scopes, calls in other tests may continue being intercepted and receive fake configurations. The consequences are often hard to spot: a test PASSES when run alone yet FAILS when running the entire class, or a later test cannot open a static mock for the same type.

In the **Static and Construction** chapter of the test doubles/Mockito practice module, you will:

- Understand why `MockedStatic` and `MockedConstruction` are **lifecycle-bound resources**, unlike ordinary instance mocks.
- Use `try-with-resources` to close scopes even if assertions or the code under test throw an exception.
- Check behavior inside and after the scope to prove a test **does not pollute another test's environment**.
- Know when to use `@BeforeEach`/`@AfterEach`, `finally`, `close()`, and why `reset()` is not a substitute for `close()`.
- Recognize **thread** limits, risks during parallel execution, and cases where constructors are called from asynchronous flows.
- Decide when to turn static/constructor dependencies into injected interfaces, factories, or adapters to reduce test fragility.

## 1. What Is a "Configuration Leak"?

With instance mocks, we normally create a separate object per test:

```java
PaymentGateway gateway = org.mockito.Mockito.mock(PaymentGateway.class);
```

The SUT only uses `gateway` when handed that reference. Conversely, when calling:

```java
MockedStatic<FeeSchedule> fees =
    org.mockito.Mockito.mockStatic(FeeSchedule.class);
```

Mockito registers a **static call controller** for `FeeSchedule` within the current thread's scope. If `fees` is not closed, subsequent calls to `FeeSchedule.rateBps()` on that thread can remain affected by the static mock. Likewise, `mockConstruction(Client.class)` intercepts `new Client(...)` instance creations while the scope stays active.

A typical failure chain:

```text
Test A: opens mockStatic(FeeSchedule.class)
    ↓
Test A: stubs FeeSchedule.rateBps() = 500
    ↓
Test A: forgets close()
    ↓
Test B: runs on the same worker thread
    ↓
Test B: calls FeeSchedule.rateBps() and gets the mock instead of real code
    ↓
Test B: FAILS mysteriously or PASSES for the wrong reason
```

The leak **does not necessarily occur on every run**: JUnit may use different threads, reorder tests, or run a single test in isolation. That environmental sensitivity is what makes such bugs hard to track down.

### Why do scopes differ from ordinary mocks?

| Characteristic | `@Mock` / `mock(Port.class)` | `MockedStatic<T>` | `MockedConstruction<T>` |
|---|---|---|---|
| Controlled target | One mock instance | Static calls on a class | Constructor instantiations of a class |
| Trigger point | When SUT uses the mock reference | When static call occurs within scope | When `new Type(...)` occurs within scope |
| Recommended lifecycle | Per test / fixture | **Opened and closed in an explicit scope** | **Opened and closed in an explicit scope** |
| Risk if left unclosed | No per-thread static/constructor registration mechanism | Can affect calls in later tests on the same thread | Can intercept constructors in later tests on the same thread |
| How to release | No `close()` needed for ordinary instance mocks | `close()` | `close()` |

`MockedStatic` and `MockedConstruction` are both closeable controllers. In this lesson, **closing a scope** means stopping the interception registered by that controller; it does not mean clearing all real static state in the application.

## 2. Default Principle: `try-with-resources`

The safest, shortest, and most readable approach is opening the scope right around the action under test:

```java
try (MockedStatic<FeeSchedule> mocked =
         Mockito.mockStatic(FeeSchedule.class)) {
    // Given: configure fakes only inside this scope.
    // When: call the real SUT.
    // Then: assertions and verifications before closing the scope.
}
// close() is called automatically here.
```

In Java, `try-with-resources` automatically invokes `close()` when leaving the block, even when:

- A JUnit assertion fails with `AssertionError`.
- The SUT throws an unexpected exception.
- The `try` block exits early via `return` or an exception.

This ensures a failing test **does not leave an open static/constructor mock** behind for the next test. That is why local scopes are preferable to holding `MockedStatic` in a static field shared across the test class.

## 3. Complete Example: Proving Behavior Is Restored After `close()`

We use a static function whose real return value is **deterministic**, avoiding reliance on clocks, networks, or randomness when verifying cleanup.

**Application code (Java 17+):**

```java
final class FeeSchedule {
    private FeeSchedule() {}

    static int rateBps() {
        return 200; // 200 basis points = 2%.
    }
}

final class QuoteService {
    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }
        long fee = Math.multiplyExact(subtotal, FeeSchedule.rateBps()) / 10_000;
        return Math.addExact(subtotal, fee);
    }
}
```

`QuoteService` is the **real SUT**. `FeeSchedule` is the static dependency whose return value we want to swap in one test. Do not mock `QuoteService`, as doing so would skip the pricing formula.

**JUnit 5 + Mockito (inline mock maker):**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class QuoteServiceStaticScopeTest {
    @Test
    void restoresRealStaticBehaviorWhenScopeEnds() {
        QuoteService service = new QuoteService();

        // Before opening scope: real behavior, 2% fee.
        assertEquals(102_000L, service.total(100_000L));

        try (MockedStatic<FeeSchedule> fees =
                 mockStatic(FeeSchedule.class)) {
            // Inside scope: force fee rate to 5%.
            fees.when(FeeSchedule::rateBps).thenReturn(500);

            assertEquals(105_000L, service.total(100_000L));
            fees.verify(FeeSchedule::rateBps);
        }

        // After closing scope: reverts to real static method.
        assertEquals(200, FeeSchedule.rateBps());
        assertEquals(102_000L, service.total(100_000L));
    }
}
```

This test proves **two independent facts**:

1. While the scope is open, the SUT uses the stubbed `500 bps` and returns `105_000L`.
2. Once the scope closes, `FeeSchedule.rateBps()` truly returns `200 bps` again, no longer the test's stub.

Inside the scope, `fees.verify(FeeSchedule::rateBps)` checks that the SUT called the dependency point. **Asserting the outcome** remains the primary proof of the total calculation formula; never verify calls while ignoring outputs.

**Note:** the example uses a constant-returning static method so post-scope verification is deterministic. If using `Instant.now()` or `UUID.randomUUID()`, checking "values before and after must differ" is not a reliable cleanup check; use a deterministic dependency or extract the clock/ID generator for injection.

## 4. Why Does Forgetting `close()` Cause Hard-to-Reproduce Failures?

The example below is **bad code to avoid**, not a test pattern to copy:

```java
// Do not do this: scope opened yet never closed.
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
fees.when(FeeSchedule::rateBps).thenReturn(500);
assertEquals(105_000L, new QuoteService().total(100_000L));
// Missing fees.close().
```

If another test runs on the **same thread** and calls `FeeSchedule.rateBps()`, it may keep seeing the fake value. Another test attempting to open `mockStatic(FeeSchedule.class)` on the thread holding that registration may hit an error like:

```text
static mocking is already registered in the current thread
```

When encountering this error, do not rush to add `reset()` or create more mocks. Inspect where the scope was opened, exception paths, `@BeforeEach`/`@AfterEach`, and resource closing.

A test PASSING in isolation yet FAILING when run with the full suite is a **symptom** of a potential leak or shared state, not definitive proof of a single cause. Diagnosis must examine created scopes, actual threads, and the error details.

## 5. Scopes Must Still Close When Assertions Fail

Leaks commonly happen when a test author places `close()` **after all assertions**:

```java
// Unsafe: if an assertion fails, the close line will not run.
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
fees.when(FeeSchedule::rateBps).thenReturn(500);
assertEquals(105_000L, new QuoteService().total(100_000L));
fees.close();
```

With `try-with-resources`, Java guarantees `close()` runs upon leaving the scope:

```java
try (MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class)) {
    fees.when(FeeSchedule::rateBps).thenReturn(500);
    assertEquals(105_000L, new QuoteService().total(100_000L));
}
```

If a test requires manual management for a special reason, use `try/finally`:

```java
MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class);
try {
    fees.when(FeeSchedule::rateBps).thenReturn(500);
    assertEquals(105_000L, new QuoteService().total(100_000L));
} finally {
    fees.close(); // Even if the try block fails.
}
```

In a short unit test, `try-with-resources` is usually cleaner than `try/finally`. Use the language's structural cleanup rather than hoping "the test will never fail before `close()`".

## 6. `reset()` and `clearInvocations()` Do Not Replace `close()`

Mockito offers several operations on static mock controllers, yet they serve **different purposes**:

| Operation | General effect | Ends static/constructor mocking scope? |
|---|---|---|
| `mocked.clearInvocations()` | Clears recorded invocation history | **No** |
| `mocked.reset()` | Resets stubbing/verification state of the mock controller | **No** |
| `mocked.close()` | Closes the controller, releasing scope registration | **Yes** |
| `try-with-resources` | Automatically calls `close()` when exiting the block | **Yes** |

For instance, calling `fees.reset()` may erase the `500` stub, yet **does not** cause `FeeSchedule.rateBps()` to automatically run real code again inside the scope. With the usual default answer, an unstubbed call to a method returning `int` may receive `0`.

Do not treat "the test is done using the mock" as enough to turn off interception. **Only closing the scope** ends the registration set up by `mockStatic` or `mockConstruction`.

## 7. `MockedConstruction`: Closing the `new`-Interception Scope Too

The same risk arises with **constructor mocking**. Suppose the SUT is not yet designed to accept an injected client and creates the object itself using `new`:

```java
class LegacyMessageClient {
    boolean deliver(String body) {
        throw new UnsupportedOperationException("Real delivery is not allowed here");
    }
}

final class AnnouncementService {
    boolean announce(String body) {
        LegacyMessageClient client = new LegacyMessageClient();
        return client.deliver(body);
    }
}
```

The following unit test uses `MockedConstruction<LegacyMessageClient>` to intercept `new LegacyMessageClient()` calls made **inside the scope**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

class AnnouncementConstructionScopeTest {
    @Test
    void interceptsConstructionOnlyWithinTheScope() {
        AnnouncementService service = new AnnouncementService();

        try (MockedConstruction<LegacyMessageClient> constructed =
                 mockConstruction(
                     LegacyMessageClient.class,
                     (mock, context) ->
                         when(mock.deliver("HELLO")).thenReturn(true)
                 )) {

            assertTrue(service.announce("HELLO"));

            // constructed() contains mocks created by new within the scope.
            assertEquals(1, constructed.constructed().size());
            verify(constructed.constructed().get(0)).deliver("HELLO");
        }

        // Scope closed: new LegacyMessageClient() creates real object again.
        assertThrows(
            UnsupportedOperationException.class,
            () -> service.announce("HELLO")
        );
    }
}
```

`MockedConstruction.constructed()` gives the list of mock instances created in the scope to verify interactions if that is part of the contract. After closing, `new` calls are no longer intercepted by that controller.

**Design note:** do not write tests merely asserting that the SUT called `new LegacyMessageClient()` if business requirements do not mandate a specific instantiation mechanism. That is usually an **implementation detail** that easily breaks during refactoring. In the example above, `assertTrue(service.announce(...))` is the more direct assertion; counting created instances mainly aids illustration and mechanism diagnostics.

### What if the real constructor has side effects?

Do not mock the constructor of every class just because `new` appears. Consider it only when legacy code instantiates a hard-to-isolate client/resource or as a transitional step before extracting the dependency. For new designs, inject the client or a factory instead of forcing unit tests to rely on bytecode instrumentation.

## 8. Opening Scope in `@BeforeEach`, Closing in `@AfterEach`

Sometimes several tests in one class share the same static mock setup. JUnit 5 allows opening/closing around each test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class QuoteServiceWithLifecycleTest {
    private MockedStatic<FeeSchedule> fees;

    @BeforeEach
    void openScope() {
        fees = mockStatic(FeeSchedule.class);
    }

    @AfterEach
    void closeScope() {
        if (fees != null) {
            fees.close();
            fees = null;
        }
    }

    @Test
    void quotesWithConfiguredRate() {
        fees.when(FeeSchedule::rateBps).thenReturn(300);
        assertEquals(103_000L, new QuoteService().total(100_000L));
    }

    @Test
    void quotesWithDifferentConfiguredRate() {
        fees.when(FeeSchedule::rateBps).thenReturn(500);
        assertEquals(105_000L, new QuoteService().total(100_000L));
    }
}
```

Each test gets a controller opened in `@BeforeEach` and closed in `@AfterEach`, so the `300` and `500` stubs are not shared on a single mock living across the entire class.

However, understand the conditions for this approach:

- `MockedStatic` is **thread-local**; using and closing the scope must match the owning thread. Avoid shifting test execution onto background threads assuming the scope follows automatically.
- `@AfterEach` must close the resource even when the test FAILS; never place cleanup after an assertion that might throw.
- If a complex setup opens multiple resources before failing, structure cleanup so already-opened resources are closed, or keep scopes local with `try-with-resources`.
- **Do not** use `@BeforeAll` to keep a `MockedStatic` open across multiple tests unless there is a very specific reason and you understand the lifecycle/thread implications thoroughly. For independent tests, that is usually risky.

**Practical recommendation:** if only one or two tests need a static mock, use `try-with-resources` **right inside each test**. It lets readers see precisely where fake behavior starts and ends.

## 9. Thread-Local Does Not Mean "Cannot Leak"

Mockito's standard scoped static/constructor mocking is tied to the **thread that created the scope**. This carries two simultaneous implications:

1. A scope on thread A **does not automatically apply** to static/`new` calls executing on thread B.
2. If forgotten unclosed, the scope can **remain active on thread A itself**, even when JUnit reuses thread A to run another test.

| Scenario | What to keep in mind |
|---|---|
| Two sequential tests on the same worker thread | A scope left unclosed by the previous test can affect the next test |
| JUnit running in parallel across multiple threads | Do not rely on execution order or assume a scope on one thread applies to another thread |
| `CompletableFuture.supplyAsync(...)` calls a static method | Worker thread typically does not belong to the scope opened on the test thread |
| `new Client()` executes on a background thread | `MockedConstruction` on the test thread does not necessarily intercept object creation on the background thread |
| Passing `MockedStatic` to another thread to `verify`/`close` | Unsafe per the controller's thread-local contract |

This does not mean Mockito "globally mocks static methods" for every test in the process. Leak risks center on **lifetime/ownership** of the thread-scoped registration, along with real side effects that may occur. Therefore, reducing test parallelism just to mask cleanup bugs is not the real fix.

If the SUT contains asynchronous logic, consider injecting `Clock`, `Supplier`, a factory, or a client interface so the mock is passed as an explicit **reference** into the task, rather than relying on thread-bound static registrations.

## 10. Cleanup Is Not a Rollback of All Global State

Suppose a class has a mutable static field or a real method writing to a shared cache. `close()` only ends **Mockito's mocking interception**; it **does not automatically restore** all application mutations:

```java
final class GlobalFlags {
    static boolean maintenance;
}
```

If a test sets `GlobalFlags.maintenance = true`, closing another `MockedStatic` will not reset `maintenance` back to `false`. You must isolate/reset such state explicitly in the fixture, or design away shared static state.

Likewise, if a static mock is created with a default answer allowing **real methods to run** in unstubbed cases, side effects from real code are not rolled back automatically by Mockito. `try-with-resources` manages interception lifetime, not cleanup of files, transactions, thread pools, or real network resources.

## 11. Designing to Avoid Reliance on Static/Constructor Mocks

The long-term solution is usually turning the point of control into an explicit dependency. For example, removing the direct `FeeSchedule.rateBps()` call from the calculator:

```java
interface FeeRateProvider {
    int rateBps();
}

final class StaticFeeRateAdapter implements FeeRateProvider {
    @Override
    public int rateBps() {
        return FeeSchedule.rateBps();
    }
}

final class InjectableQuoteService {
    private final FeeRateProvider rates;

    InjectableQuoteService(FeeRateProvider rates) {
        this.rates = rates;
    }

    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }
        return Math.addExact(
            subtotal,
            Math.multiplyExact(subtotal, rates.rateBps()) / 10_000
        );
    }
}
```

The test uses an interface mock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class InjectableQuoteServiceTest {
    @Test
    void calculatesUsingInjectedFeeProvider() {
        FeeRateProvider rates = mock(FeeRateProvider.class);
        when(rates.rateBps()).thenReturn(500);
        InjectableQuoteService service = new InjectableQuoteService(rates);

        assertEquals(105_000L, service.total(100_000L));
    }
}
```

An interface mock needs no `MockedStatic`, does not require tests to manage instrumentation scopes, and can be passed along with tasks if concurrency design calls for it. In exchange, production adds an interface and adapter/wiring. This choice pays off when the static API is an **environmental dependency or has side effects**; there is no need to wrap every pure operation like `Math.max`.

For constructors, a `ClientFactory` or `Supplier<LegacyMessageClient>` also lets the SUT receive its dependency instead of calling `new` directly. If tasks run on worker threads, an explicitly passed factory is far easier to control than thread-scoped constructor mocking.

## 12. Leak-Prevention Checklist When Using Mockito Scoped Mocks

Before finishing a test that uses `mockStatic` or `mockConstruction`, check:

1. **Where is the scope?** Does it wrap only the needed Arrange/Act/Assert, or extend into other tests?
2. **Who owns the resource?** A local variable in `try-with-resources` or a field with clear cleanup in `@AfterEach`?
3. **Are there error paths before closing?** Failing assertions, SUT exceptions, and setup failures must not leave an open scope.
4. **Is the SUT running on the right thread?** Mocks opened on the test thread may not apply inside an executor.
5. **Is a second scope for the same class opened before the first closes?** That can trigger a registration error.
6. **Does the test check the real SUT outcome?** Stubbing and verification do not replace business assertions.
7. **Must all static/constructor calls stay mocked?** If not, dependency injection reduces reliance on instrumentation.
8. **Does cleanup cover state outside Mockito?** Files, mutable static caches, or real transactions need their own cleanup policies.

A helpful diagnostic experiment in a learning environment: intentionally remove `close()` in a tiny test, re-run two tests using the same static class on the same thread, and observe the error or wrong output; **then restore `try-with-resources` immediately**. Never commit intentionally leaking code to an official test suite.

## 13. Knowledge Self-Check

**Question 1.** Why is `try (MockedStatic<FeeSchedule> fees = mockStatic(FeeSchedule.class)) { ... }` safer than writing `fees.close()` after assertions?

**Answer:** `try-with-resources` guarantees closing the scope even if an assertion fails or the SUT throws an exception. A `close()` placed after assertions can be skipped.

**Question 2.** After calling `fees.reset()`, does `FeeSchedule.rateBps()` automatically call the real method?

**Answer:** No. `reset()` resets the mock's state; it does not end the static mocking registration. `close()` is needed to exit the scope.

**Question 3.** Does `MockedConstruction<LegacyMessageClient>` keep intercepting `new LegacyMessageClient()` after leaving `try-with-resources`?

**Answer:** No. A closed scope stops interception applied by that controller; the real constructor can operate again.

**Question 4.** Why might test A forgetting to close `MockedStatic` only affect test B when they run on the same worker thread?

**Answer:** Mockito's static mocking is scoped to the thread creating the scope. Other threads do not automatically inherit that registration; the same thread retains the scope if unclosed.

**Question 5.** After closing `MockedStatic`, does a `GlobalFlags.maintenance` field mutated directly by the test automatically revert to its old value?

**Answer:** No. Closing a scoped mock does not roll back global mutable application state. Separate cleanup or a design eliminating shared state is needed.

**Question 6.** When should `mockConstruction` be replaced with an injected factory?

**Answer:** When the SUT must run across multiple threads, checking the constructor is a brittle implementation detail, or you want tests free from reliance on inline instrumentation. A factory/interface puts the boundary under direct control.

### Takeaways

- `MockedStatic` and `MockedConstruction` are **scopes that must be closed**, not ordinary instance mocks.
- Using **`try-with-resources`** per test is the safest default; `finally` or `@AfterEach` should only be used when a different lifecycle is needed and must still close completely.
- `reset()`, `clearInvocations()`, and dropping Java references **do not** replace `close()`.
- Scoped mocking is usually tied to a **thread**; forgetting to close can pollute subsequent tests on the same thread, whereas code running on another thread may not receive the stubs.
- Closing the scope returns static/constructor execution to normal, yet **does not automatically undo** side effects or global application state.
- Prioritize assertions on the **real SUT**, verify meaningful interactions, and consider injecting adapters/factories whenever static or constructor mocking becomes complex.
