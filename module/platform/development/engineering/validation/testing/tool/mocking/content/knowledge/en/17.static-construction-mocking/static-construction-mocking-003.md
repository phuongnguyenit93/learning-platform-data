# Stubbing Behavior and Verifying Static Calls

## Learning Objectives

Many Java projects call utilities via `static` methods: reading configuration, accessing the system clock, looking up rate tables, or publishing events. The `ClassName.method(...)` syntax is convenient in production, yet difficult to replace with an ordinary dependency during unit testing. Mockito provides **scoped static mocking** via `mockStatic(...)` and `MockedStatic<T>`. With it, tests can explicitly dictate the result of a static call and then verify whether that call occurred.

In the **Static and Construction** chapter of the test doubles and Mockito practice module, after this lesson you will be able to:

- Distinguish **static** calls from calls on **instance mocks** in Java.
- Use `try-with-resources` to manage the `MockedStatic<T>` lifecycle safely.
- Declare stubbing with `mocked.when(() -> Class.method(...)).thenReturn(...)` or `thenThrow(...)`.
- Verify interactions with `mocked.verify(() -> Class.method(...))`, `times(n)`, `never()`, and `verifyNoInteractions()`.
- Explain why a green test using an unstubbed static mock can be a **false positive**.
- Recognize the limits of the inline mock maker, thread scope, and parallel test pitfalls.
- Choose when to mock static methods for testing legacy code and when to redesign toward injected dependencies for more stable tests.

## 1. How Are Static Methods Different from Instance Methods?

Compare two API styles:

```java
// Static call: no instance available to pass to the SUT.
int rate = RegionalTaxRates.rateBps("VN");

// Instance call: collaborator object can be passed via constructor.
int rate = provider.rateBps("VN");
```

With an instance call, we typically create `@Mock TaxRateProvider provider`, pass it into the service, and then use `when(provider.rateBps(...))` and `verify(provider).rateBps(...)`. However, `RegionalTaxRates.rateBps(...)` belongs to the **class**, not to a specific `RegionalTaxRates` instance; `verify(someObject)` is not the way to verify it.

| Aspect | Instance method | Static method |
|---|---|---|
| Invocation syntax | `provider.rateBps("VN")` | `RegionalTaxRates.rateBps("VN")` |
| Target to mock | Instance / interface | Class containing the static method |
| How to create mock | `mock(Provider.class)`, `@Mock` | `mockStatic(RegionalTaxRates.class)` |
| How to stub | `when(provider.method()).thenReturn(...)` | `mocked.when(() -> Class.method()).thenReturn(...)` |
| How to verify | `verify(provider).method()` | `mocked.verify(() -> Class.method())` |
| Typical scope | Mock object lifetime in the test | Active `MockedStatic` scope on the relevant thread |

**Do not use** `when(RegionalTaxRates.rateBps("VN")).thenReturn(...)` as you would with an instance mock. Outside a static mock scope, `RegionalTaxRates.rateBps("VN")` is **real code**; Mockito will not capture a suitable mock invocation and may report a stubbing error or trigger side effects.

## 2. `MockedStatic<T>` and `mockStatic(...)`

Mockito supports creating a scoped static controller:

```java
import static org.mockito.Mockito.mockStatic;
import org.mockito.MockedStatic;

try (MockedStatic<RegionalTaxRates> mocked =
         mockStatic(RegionalTaxRates.class)) {

    mocked.when(() -> RegionalTaxRates.rateBps("VN"))
        .thenReturn(1_000);

    // Call the real SUT here, while the static mock is active.
}
```

Key parts to distinguish:

1. `mockStatic(RegionalTaxRates.class)` opens a **scope controlling static calls** of that class for the current thread.
2. `mocked.when(...)` specifies a concrete static invocation via a lambda.
3. `thenReturn(1_000)` defines the mock response when an actual call matches.
4. Upon leaving the `try-with-resources` block, `close()` is called automatically; subsequent static calls revert to real behavior, provided no other static mocking scope is active.

`MockedStatic` is an `AutoCloseable`. **Closing the scope properly is an essential part of test isolation**, not an optional cleanup step.

### Environment requirements

Mockito's static mocking relies on runtime bytecode interception, typically provided by the **inline mock maker**. On Mockito 5 with a standard Java JVM, inline is the default choice; older versions or a `SUBCLASS` configuration may not support `mockStatic`. Instrumentation capabilities also depend on the JDK version, Java agent, test runner, and environments like Android or native images.

The examples here assume **Java 17+, JUnit Jupiter (JUnit 5), Mockito 5, and a JVM supporting inline static mocking**. They do not claim that every JDK class or every kind of static method can be mocked. In particular, do not attempt to mock core JVM components merely to avoid designing testable dependencies.

## 3. Sample SUT: Calculating Total Amount Using a Static Tax Table

Consider a utility class holding a simple tax table. The real data in this example is intentionally **different** from the data the unit test will stub, so we can verify that the scope has closed:

```java
final class RegionalTaxRates {
    private RegionalTaxRates() {}

    static int rateBps(String region) {
        // Simple production example: VN = 8%, other regions = 0%.
        return "VN".equals(region) ? 800 : 0;
    }
}
```

`bps` (*basis points*) means one ten-thousandth. `800 bps = 8%`, `1_000 bps = 10%`. The SUT contains the business logic to calculate the total:

```java
final class TaxQuoteService {
    long totalWithTax(String region, long subtotal) {
        if (region == null || region.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        int bps = RegionalTaxRates.rateBps(region);
        long tax = Math.multiplyExact(subtotal, bps) / 10_000;
        return Math.addExact(subtotal, tax);
    }
}
```

In a real system, `RegionalTaxRates.rateBps` might call a hard-to-replace library or read global configuration. Here, the class is kept simple so learners can focus on the static mocking mechanism. **The SUT is the real `TaxQuoteService`**; mocking this class would bypass the very formula we want to test.

## 4. Stubbing Static Results, Then Checking Output and Invocations

The following test simulates a `10%` tax rate for the `VN` region, regardless of the `8%` in the real rate table:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class TaxQuoteStaticMockTest {
    @Test
    void usesStubbedStaticRateAndVerifiesCall() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            // Given: override the exact static call needed.
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenReturn(1_000);

            // When: call the real SUT inside the scope.
            long result = service.totalWithTax("VN", 100_000L);

            // Then: protect the business result.
            assertEquals(110_000L, result);

            // Then: verify the static call had the expected argument.
            rates.verify(() -> RegionalTaxRates.rateBps("VN"));
        }

        // After closing, the static method returns to real behavior.
        assertEquals(800, RegionalTaxRates.rateBps("VN"));
    }
}
```

Three distinct pieces of evidence in the test:

- **Stubbing**: `rates.when(...).thenReturn(1_000)` arranges the test condition; this line alone **does not prove** the SUT performed the business logic.
- **Assertion**: `assertEquals(110_000L, result)` checks `TaxQuoteService`'s actual total; if the service forgets to add tax, the test fails.
- **Verification**: `rates.verify(() -> RegionalTaxRates.rateBps("VN"))` checks that the call passed `"VN"` per the contract. You only need this statement if using the exact region genuinely matters.

In a test checking only the formula, asserting the result may already suffice. Conversely, verifying a call without asserting the total allows a bug returning the wrong sum to slip through.

### What does an unstubbed static mock return?

Inside a `mockStatic(RegionalTaxRates.class)` scope using Mockito's default answer, **unstubbed static calls do not automatically run the real method**. For a method returning `int`, the unstubbed result is usually `0`. Thus, if a test calls `service.totalWithTax("SG", 100_000L)` while only stubbing `"VN"`, the calculation may unintentionally use `0 bps`.

Do not write a test expecting `100_000L` and conclude that the tax table for `"SG"` is correct. Such a test can pass due to **the mock's default value** rather than protected business logic. Explicitly stub relevant inputs, and test both positive-tax cases and edge/error cases when needed.

## 5. Verifying Invocation Counts with `times` and `never`

`MockedStatic.verify` has an overload accepting a Mockito `VerificationMode`, such as `times(n)` or `never()`. Use it when invocation count belongs to the contract being protected.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class MultipleStaticCallsTest {
    @Test
    void tracksTwoReadsWithinOneScope() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenReturn(1_000, 1_500);

            assertEquals(110_000L, service.totalWithTax("VN", 100_000L));
            assertEquals(115_000L, service.totalWithTax("VN", 100_000L));

            rates.verify(
                () -> RegionalTaxRates.rateBps("VN"),
                times(2)
            );
        }
    }
}
```

`thenReturn(1_000, 1_500)` sets **two consecutive answers in the order matching calls occur**. If a third call with that argument happens, Mockito normally keeps returning the **last answer** `1_500`. In practice, verify read counts only when the number of reads is actually required; do not force the service to call a helper exactly twice just because the current implementation happens to do so.

For **must-not-be-called** cases, prefer checking at the exact boundary:

```java
// With rates scope active and the SUT already executed.
rates.verify(
    () -> RegionalTaxRates.rateBps("FORBIDDEN"),
    org.mockito.Mockito.never()
);
```

`never()` only forbids **calls matching that exact expression**; if `rateBps("VN")` occurred, verification for `"FORBIDDEN"` will still PASS. To assert that the entire class received **no static calls at all** inside the scope, use `rates.verifyNoInteractions()`.

## 6. Invalid Input: Verifying Zero Static Calls

`TaxQuoteService.totalWithTax` rejects a blank `region` before reading the tax table. Here `verifyNoInteractions()` protects meaningful behavior: do not look up the tax table when the request fails validation.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticNoInteractionsTest {
    @Test
    void rejectsBadInputBeforeReadingRate() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            assertThrows(
                IllegalArgumentException.class,
                () -> service.totalWithTax("  ", 100_000L)
            );

            rates.verifyNoInteractions();
        }
    }
}
```

Do not stub `rateBps(...)` in the test above, because the SUT **must not touch** that method. Unnecessary stubbing makes tests harder to read and may trigger strict stubbing warnings depending on configuration.

Mockito also provides `rates.verifyNoMoreInteractions()` to ensure no **unverified** static interactions remain in the scope. Use it only when forbidding other calls is genuinely part of the contract. Using it in every test creates unnecessary constraints and makes tests fail easily during refactoring.

## 7. Simulating an Exception from a Static Call

Instead of returning a rate, you can instruct the static mock to throw an error:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticFailureTest {
    @Test
    void propagatesRateLookupFailure() {
        TaxQuoteService service = new TaxQuoteService();

        try (MockedStatic<RegionalTaxRates> rates =
                 mockStatic(RegionalTaxRates.class)) {
            rates.when(() -> RegionalTaxRates.rateBps("VN"))
                .thenThrow(new IllegalStateException("rates unavailable"));

            IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> service.totalWithTax("VN", 100_000L)
            );

            assertEquals("rates unavailable", actual.getMessage());
            rates.verify(() -> RegionalTaxRates.rateBps("VN"));
        }
    }
}
```

`thenThrow(...)` specifies failure behavior for the matching static call. `assertThrows` is what proves the SUT's **error propagation** policy; `verify` confirms the exact access point. If the SUT has a rule converting the error into a different domain exception, the test should assert the **new exception type** and appropriate `cause`, rather than merely checking that Mockito threw an error.

**Java contract note:** when simulating a **checked exception** with `thenThrow`, the checked exception type must be compatible with the `throws` clause of the mocked method. Since `rateBps` does not declare `throws IOException`, you cannot arbitrarily stub `new IOException(...)`. `IllegalStateException` is an unchecked exception, so it is valid in the example above.

## 8. Mocking `void` Static Methods

A static method returning `void` can also be controlled within a scope. With the `MockedStatic.when(Verification)` API, the lambda describes the static call itself and can therefore contain a `void` method; do not write `Mockito.when(AuditTrail.record(...))` as for value-returning methods.

```java
final class AuditTrail {
    private AuditTrail() {}

    static void record(String event) {
        // Real adapter might write logs or send messages.
    }
}

final class PaymentAuditService {
    void markPaid() {
        AuditTrail.record("PAYMENT_PAID");
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticVoidTest {
    @Test
    void verifiesVoidCallAndCanStubFailure() {
        PaymentAuditService service = new PaymentAuditService();

        try (MockedStatic<AuditTrail> audit =
                 mockStatic(AuditTrail.class)) {
            audit.when(() -> AuditTrail.record("PAYMENT_PAID"))
                .thenThrow(new IllegalStateException("audit unavailable"));

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                service::markPaid
            );

            assertEquals("audit unavailable", error.getMessage());
            audit.verify(() -> AuditTrail.record("PAYMENT_PAID"));
        }
    }
}
```

With a **default static mock**, an unstubbed `void` call does not usually run the real implementation. You can simply write `audit.verify(() -> AuditTrail.record("PAYMENT_PAID"))` after calling the SUT if the goal is to verify that an audit write was requested; `thenThrow` is not needed in every test. Verifying a **static mock** does not prove the log was written to the real system—testing the adapter is a different level.

## 9. Argument Matchers in `mocked.when` and `mocked.verify`

Mockito supports argument matchers inside calls represented by `MockedStatic` lambdas:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mockStatic;

try (MockedStatic<RegionalTaxRates> rates =
         mockStatic(RegionalTaxRates.class)) {
    rates.when(() -> RegionalTaxRates.rateBps(anyString()))
        .thenReturn(1_000);

    long quote = new TaxQuoteService().totalWithTax("VN", 100_000L);

    rates.verify(() -> RegionalTaxRates.rateBps(anyString()));
    assertEquals(110_000L, quote);
}
```

Here `anyString()` matches **non-null** strings. However, a broad matcher can make the test pass even if the SUT passes `"WRONG-REGION"`. If the **exact region code** is part of the contract, stub or verify with `"VN"`, or use a sufficiently strict semantic matcher.

Standard Mockito rules still apply: if a static call has multiple parameters and you use a matcher for one argument, the remaining arguments must also be matchers (e.g., `eq("VN")`). Do not use matchers outside Mockito's context as a way to produce real data. When overloads exist, choose typed matchers so Java selects the right signature.

## 10. Lifecycle and Thread Pitfalls

**Static mocking is scoped and tied to the thread creating the scope**. That is a critical difference from passing a mock via a constructor.

| Scenario | Risk | Recommended practice |
|---|---|---|
| Creating `MockedStatic` and forgetting `close()` | Mock scope stays active on that thread; other tests may be affected | Always use `try-with-resources` |
| Calling SUT after scope has closed | Static calls revert to real code | Keep **Act and Then** inside the scope |
| Calling SUT on another thread or via `CompletableFuture` | Scope created on the test thread does not automatically apply to worker threads | Inject mocked dependencies, or test at the right thread/boundary |
| Overlapping another static mock of the same class on the same thread while the old scope is active | Mockito may report a static mock is already registered for that class | Close the previous scope before opening another |
| Multiple tests running in parallel and relying on global static state | Confusing results if relying on order or shared state | Design independent tests, do not share scopes across threads |
| Configuring `CALLS_REAL_METHODS` and forgetting unstubbed methods can run for real | Unexpected I/O or side effects | Use the default static mock and explicitly stub needed behavior |

`MockedStatic` should not be passed arbitrarily between threads; operating on a scope from a thread other than the one that created it is not guaranteed to be safe. If production code runs asynchronously, mocking static methods on the JUnit thread may **not intercept** calls on a worker thread. That is usually a signal to extract the static dependency behind an easily injectable interface.

### Why is `try-with-resources` better than manual `@AfterEach`?

A `try-with-resources` block closes `MockedStatic` even if an assertion fails or throws an exception. `@AfterEach` can still be appropriate if a test genuinely needs a scope across lifecycle phases, though it requires managing fields and careful cleanup. For **one behavior in one test**, a local scope is usually easier to read, clear in scope, and far less likely to leak mocks.

Do not use `reset` as a substitute for `close()`: resetting stubbing/interactions is not the same as **unregistering** the static mock on the thread.

## 11. When Static Mocking Is Temporary, an Adapter Is Long-Term

Static mocking is useful when legacy code or an SDK forces `Class.method(...)`. However, it can make tests depend on bytecode instrumentation, Mockito versions, and threading conditions. When actively designing new code, try moving the dependency behind an interface:

```java
interface TaxRateProvider {
    int rateBps(String region);
}

final class StaticTaxRateAdapter implements TaxRateProvider {
    @Override
    public int rateBps(String region) {
        return RegionalTaxRates.rateBps(region);
    }
}

final class InjectableTaxQuoteService {
    private final TaxRateProvider rates;

    InjectableTaxQuoteService(TaxRateProvider rates) {
        this.rates = rates;
    }

    long totalWithTax(String region, long subtotal) {
        if (region == null || region.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid quote");
        }
        int bps = rates.rateBps(region);
        return Math.addExact(
            subtotal, Math.multiplyExact(subtotal, bps) / 10_000
        );
    }
}
```

Testing the service no longer needs a static mock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class InjectableTaxQuoteServiceTest {
    @Test
    void usesInjectedRate() {
        TaxRateProvider rates = mock(TaxRateProvider.class);
        when(rates.rateBps("VN")).thenReturn(1_000);
        InjectableTaxQuoteService service =
            new InjectableTaxQuoteService(rates);

        assertEquals(110_000L, service.totalWithTax("VN", 100_000L));
    }
}
```

The advantage is that the service has **explicit dependencies**, unit tests do not require instrumentation of static classes, and the same test double can be used across environments. In exchange, you add an abstraction and production wiring. There is no need to wrap every pure, deterministic, side-effect-free static function (such as `Math.max` or custom string-normalization helpers); it is usually better to **call pure functions for real** and assert the outcome.

For the system clock or ID generation, consider injecting `Clock`, an `IdGenerator`, or `Supplier<String>` rather than directly mocking `System.currentTimeMillis()`, `UUID.randomUUID()`, or a hard-to-intercept platform API. Tests will rely less on Mockito setup and handle edge cases more easily.

## 12. Mistakes to Avoid

| Symptom | Possible cause | Fix |
|---|---|---|
| `MissingMethodInvocationException` when using `when(Class.staticMethod())` | Static call not expressed through `MockedStatic` | Create a `mockStatic` scope, use `mocked.when(() -> Class.staticMethod())` |
| `verify(mock).method()` does not reflect static calls | Standard `verify` API is for instance mocks | Use `mocked.verify(() -> Class.staticMethod())` |
| Test suddenly runs real code after a `try` block | Scope closed before SUT execution | Place the SUT invocation inside the scope |
| Another test is affected by a static mock from a prior test | Forgot to close `MockedStatic` | Use `try-with-resources` and avoid sharing scopes |
| Error saying mock maker does not support static mocks | Using SUBCLASS, restricted JVM/agent, or old configuration | Check Mockito/JDK version and instrumentation mechanism |
| `verifyNoInteractions` FAILS even though result assertion PASSES | SUT did call static, or test accidentally called static inside scope | Distinguish calls used for stubbing, verification, and SUT calls; check the true contract |
| `assertEquals(0, ...)` PASSES even though unstubbed | Mock returns default value instead of real code | Stub relevant inputs and include tests distinguishing right/wrong behavior |
| Test verifies every internal static helper | Over-verification makes tests brittle on refactor | Prioritize outputs; only verify interactions that are truly contractual |

## 13. Knowledge Self-Check

**Question 1.** Why is `Mockito.verify(RegionalTaxRates.class)` not the way to verify `rateBps(...)` calls?

**Answer:** `verify` normally takes an instance mock, whereas `RegionalTaxRates.rateBps` is a static method of the class. Use `MockedStatic<RegionalTaxRates>` and then `mocked.verify(() -> RegionalTaxRates.rateBps(...))`.

**Question 2.** What is the short and safe way to open and close a static mock in a test?

**Answer:** `try (MockedStatic<Type> mocked = mockStatic(Type.class)) { ... }`. `close()` is called automatically when leaving the scope, even if an assertion throws an error.

**Question 3.** A test stubbed `rateBps("VN")` but the SUT called `rateBps("SG")` and received `0`. What should be checked?

**Answer:** The `"SG"` call did not match the stub, so Mockito returned the default `int` value in the static mock. Review the test input, stub or verify the correct region, and assert results that distinguish incorrect behavior.

**Question 4.** How do you verify a static call occurred exactly twice?

**Answer:** `mocked.verify(() -> RegionalTaxRates.rateBps("VN"), times(2))`, with `times` from `Mockito`. Only use this if the call count is part of the contract.

**Question 5.** Does a `mockStatic` scope created on the JUnit thread automatically apply to static calls on another thread?

**Answer:** No. Mockito's static mocking is scoped to the thread that created the scope, so asynchronous code must be designed and tested carefully; injecting dependencies is usually better.

**Question 6.** If the unit under test only calls the pure, deterministic `Math.max(a, b)`, should you static-mock `Math` for the test?

**Answer:** Usually no. Use the real `Math.max` and assert the output. Static mocking is better suited when isolating a static dependency with side effects or uncontrollable behavior.

### Takeaways

- `mockStatic(Type.class)` opens a scope for static mocking; use `try-with-resources` so the scope **always closes**.
- `mocked.when(() -> Type.method(args)).thenReturn(value)` declares behavior; `mocked.verify(() -> Type.method(args))` verifies invocations.
- `times(n)`, `never()`, and `verifyNoInteractions()` check different requirements regarding invocation counts and presence of interactions.
- Default static mocks can return **default values** for unstubbed calls; stubbing does not replace assertions on SUT results.
- `MockedStatic` scope is bound to the **thread** and depends on mock maker/JVM capabilities, not a universal solution for every static API.
- Static mocking is helpful for legacy code; for new designs, **dependency injection or adapters** usually make tests easier to understand, free of side effects, and less brittle during refactoring.
