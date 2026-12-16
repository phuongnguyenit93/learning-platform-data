# MissingMethodInvocationException and Invalid Calls Inside `when`

## Learning Objectives

When learning Mockito, the `when(...).thenReturn(...)` syntax looks simple, yet a common mistake is putting **a value or call that does not belong to a Mockito mock** inside `when`. Mockito may throw `MissingMethodInvocationException` with a message stating that `when()` requires `'a method call on a mock'`. Simply wrapping a Java method with `when` does not turn that method into a mock.

In the **Troubleshooting** chapter of the module on practicing test doubles and Mockito for Java unit tests, this lesson helps you:

- Understand **what Mockito needs to record** when executing `when(mock.method(args))`.
- Build an example reproducing `MissingMethodInvocationException` and fix it by mocking the **right dependency**.
- Distinguish errors from calling on a **real object**, a **fake**, a `static` call, a `void` method, or tests with uninitialized `@Mock` fields.
- Understand the trap where `when(spy.method())` may run the **real method**, and choose `doReturn(...).when(spy)` when needed.
- Distinguish `MissingMethodInvocationException` from `NullPointerException`, `InvalidUseOfMatchersException`, `WrongTypeOfReturnValue`, `UnfinishedStubbingException`, and `UnnecessaryStubbingException`.
- Use `Mockito.mockingDetails(...)`, JUnit 5 `MockitoExtension`, and Arrange–Act–Assert flow inspection to diagnose methodically.
- Determine when `MockedStatic` is needed, and when you should avoid mocking `final`/private or using Mockito on hard-to-test designs.
- Keep the **real SUT**, stub collaborators just enough, assert business outcomes, and verify only important side effects.

The main examples use **Java 17+, JUnit Jupiter (JUnit 5), and Mockito**. Support for `final` and static mocking also depends on the MockMaker, version, and JVM instrumentation capabilities.

## 1. Error Symptoms

A typical stack trace looks like:

```text
org.mockito.exceptions.misusing.MissingMethodInvocationException:
when() requires an argument which has to be
'a method call on a mock'.
```

Mockito's additional description may mention special methods like `final`, `private`, `equals()`, `hashCode()`, or calling a method on a **non-mock object**. Exact wording varies across versions.

**Core meaning:** at the moment Mockito processes `when(...)`, it **cannot find a valid mock call** to attach the stubbing configuration to.

This does not mean:

- Java could not find the method to call.
- The method name was misspelled in source code.
- The SUT did not call the dependency enough times during the Act phase.
- A `verify(...)` verification failed.
- Every `final` class in modern Mockito cannot be mocked.

Separate **stubbing failure during Arrange** from **SUT logic failure during Act** before editing.

## 2. Correct Mental Model for `when`

Common valid syntax:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

If `catalog` is a Mockito mock and `priceCents` is a mockable call, the general flow is:

```text
Mockito creates PriceCatalog mock
             ↓
Evaluate argument of when(...)
             ↓
catalog.priceCents("SKU-7") is intercepted by Mockito
             ↓
Mockito records the mock call that just occurred
             ↓
when(...) binds OngoingStubbing to the recorded call
             ↓
thenReturn(2_500L) declares the stubbed return value
             ↓
SUT calls mock in Act phase → receives 2_500L
```

In Java, **a method's arguments are evaluated before the method itself is called**. That means in the expression:

```java
when(someExpression()).thenReturn(value);
```

`someExpression()` has already executed **before `when` begins processing the result**. Mockito can only recognize stubbing if that evaluation produced a valid mock invocation.

If `someExpression()` merely runs real code and returns a `long`, `String`, or real object, Mockito cannot infer "replace the result of that real method in the future" solely from the returned value.

### `when` Is Not a Switch That Turns Any Call into a Mock

A wrong yet easily misunderstood case:

```java
// NOT stubbing a method on a mock.
when(42).thenReturn(100);
```

The value `42` contains no information about any mock or method invocation. Likewise:

```java
// INVALID when catalog is just a real Java object.
when(realCatalog.priceCents("SKU-7")).thenReturn(2_500L);
```

Mockito does not automatically turn `realCatalog` into a mock. You must decide **which dependency needs to be replaced**, and create the mock in the right place.

## 3. Minimal Reproduction: Passing a Real Object into `when`

Example of a pricing interface and real implementation:

```java
interface PriceCatalog {
    long priceCents(String sku);
}

final class FixedPriceCatalog implements PriceCatalog {
    @Override
    public long priceCents(String sku) {
        return "SKU-7".equals(sku) ? 2_500L : 0L;
    }
}
```

Deliberately wrong test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.MissingMethodInvocationException;

class MissingInvocationReproductionTest {
    @Test
    void cannotStubPlainRealObjectWithMockitoWhen() {
        PriceCatalog realCatalog = new FixedPriceCatalog();

        assertThrows(
            MissingMethodInvocationException.class,
            () -> when(realCatalog.priceCents("SKU-7"))
                .thenReturn(3_000L)
        );
    }
}
```

Because `realCatalog` is a **real** `FixedPriceCatalog`, `priceCents("SKU-7")` runs normally and returns `2_500L`. Mockito receives the primitive boxed as `Long` and **sees no invocation on any mock**.

The test above is solely for **reproducing the error**, not a business unit testing style to adopt in projects.

### Minimal Fix: Create a Mockito Mock

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ValidPriceCatalogStubbingTest {
    @Test
    void stubsMethodOnMockitoMock() {
        PriceCatalog catalog = mock(PriceCatalog.class);

        when(catalog.priceCents("SKU-7")).thenReturn(3_000L);

        assertEquals(3_000L, catalog.priceCents("SKU-7"));
    }
}
```

This illustrates the **stubbing mechanism**. It does not prove any business logic in a service because the test calls the very mock it just stubbed.

**A better next step:** pass the mock into a **real SUT**, invoke the business method, and assert the SUT's output.

## 4. End-to-End Example: Real SUT, Mocked Dependencies

We test a quote-issuing service with these requirements:

1. Product SKU must not be empty; quantity must be positive.
2. Fetch unit price from `PriceCatalog`.
3. Invalid unit price must stop the operation before emitting audit.
4. Compute total using `Math.multiplyExact` to avoid silent overflow.
5. Send a `Quote` to the audit port and return the same data to the caller.

**Application code:**

```java
record Quote(String sku, int quantity, long totalCents) {}

interface PriceCatalog {
    long priceCents(String sku);
}

interface QuoteAudit {
    void published(Quote quote);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteAudit audit;

    QuoteService(PriceCatalog catalog, QuoteAudit audit) {
        this.catalog = catalog;
        this.audit = audit;
    }

    Quote issue(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        long unitPrice = catalog.priceCents(sku);

        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        Quote quote = new Quote(
            sku, quantity,
            Math.multiplyExact(unitPrice, quantity)
        );
        audit.published(quote);
        return quote;
    }
}
```

In unit tests:

- `QuoteService` is the **real SUT**, because we want to test validation, calculation, and the decision to emit audit.
- `PriceCatalog` is a mock because price data belongs to an external dependency.
- `QuoteAudit` is a mock because recording audit is an observable side effect without needing a real external system.
- `Quote` is a real `record`; value objects do not need mocking.

### Complete Test with `MockitoExtension`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog, audit);
    }

    @Test
    void createsCorrectQuoteAndPublishesAudit() {
        // Given: stub the RIGHT collaborator, which is a Mockito mock.
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

        // When: run real logic.
        Quote result = service.issue("SKU-7", 2);

        // Then: protect business outcome and side effect.
        Quote expected = new Quote("SKU-7", 2, 5_000L);
        assertEquals(expected, result);
        verify(catalog).priceCents("SKU-7");
        verify(audit).published(expected);
    }

    @Test
    void invalidSkuDoesNotTouchDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", 2)
        );
        verifyNoInteractions(catalog, audit);
    }

    @Test
    void missingPriceDoesNotPublishAudit() {
        when(catalog.priceCents("SKU-7")).thenReturn(0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.issue("SKU-7", 2)
        );

        verifyNoInteractions(audit);
    }
}
```

**Core of the solution:** the test **does not write** `when(service.issue("SKU-7", 2))` because `service` is a real object containing the logic under test. Instead, the test stubs `catalog`'s response, then calls `service.issue(...)` directly in the Act phase.

A test that merely asserts the exact value returned by a mock easily "PASSES due to stubbing", without testing the SUT's logic.

## 5. Confusing the SUT with a Mock: A Very Common Cause

Look at what **not to write**:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
QuoteAudit audit = mock(QuoteAudit.class);
QuoteService service = new QuoteService(catalog, audit);

// WRONG target: service is a real object.
when(service.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

Here, before `when` runs, `service.issue(...)` **actually executes**. It calls `catalog`, checks the unit price, and may throw an exception or send audit. Consequently:

- With an unstubbed mock `catalog`, `priceCents(...)` usually returns `0L`; the SUT may throw `IllegalStateException` **before `when` runs**.
- If the SUT calls no mock, or runs real code returning a value, Mockito may report `MissingMethodInvocationException`.
- If the SUT calls **an inner mock**, Mockito may record **that inner mock call** and throw a different error, such as `WrongTypeOfReturnValue` when the test tries to return a `Quote` for a `long` method.

**Do not mechanically diagnose** that every `when(realService.method())` will throw the exact same exception. The design mistake is **stubbing a real object/SUT**, while the actual exception depends on the internal execution path.

Fix: apply `when(...)` to the **mock dependency** you need to control, call the SUT separately in the Act phase, and assert the output.

## 6. First Question When Seeing the Error: What Does the Variable Point To?

A variable with an interface type **does not mean** it is a Mockito mock:

```java
PriceCatalog first = new FixedPriceCatalog();
PriceCatalog second = mock(PriceCatalog.class);

assertFalse(Mockito.mockingDetails(first).isMock());
assertTrue(Mockito.mockingDetails(second).isMock());
```

The snippet above requires the appropriate JUnit and Mockito imports. `Mockito.mockingDetails(...)` is a diagnostic tool:

```java
import org.mockito.MockingDetails;
import org.mockito.Mockito;

MockingDetails details = Mockito.mockingDetails(catalog);

System.out.println("isMock = " + details.isMock());
System.out.println("isSpy  = " + details.isSpy());
```

If the variable is not a mock, do not try to force `when` to accept it. Inspect where the object was created and how dependencies were passed into the SUT.

### "Is It a Mock?" Table

| Object | Typical `mockingDetails(obj).isMock()` | Can regular `when(obj.method())` be used? |
|---|---|---|
| `new FixedPriceCatalog()` | `false` | **No** |
| Hand-written fake implementing `PriceCatalog` | `false` | **No**; a fake has its own real behavior |
| `Mockito.mock(PriceCatalog.class)` | `true` | **Yes**, on supported methods |
| Initialized `@Mock` field | `true` | **Yes**, on supported methods |
| `Mockito.spy(realCatalog)` | `true` | Possible, **but the real method may run during stubbing** |
| Real SUT `new QuoteService(...)` | `false` | **No** |
| Scoped `MockedStatic<T>` | It is a controller, not a `T` instance | Use `scope.when(...)`, not `when(T.staticMethod())` directly |

Remember that **mock**, **stub**, **fake**, and **spy** are distinct test double roles. A hand-written fake is a real Java object; Mockito cannot intercept calls on a fake with `when(fake.method())` if the fake is not a Mockito mock.

## 7. Uninitialized `@Mock` Field: A Closely Related Error

The following test class lacks Mockito integration:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;

class BrokenTest {
    @Mock PriceCatalog catalog;

    @Test
    void quote() {
        // WRONG: field may still be null.
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
    }
}
```

In a JUnit Jupiter test without the proper extension/initialization, `catalog` can remain `null`. When Java evaluates `catalog.priceCents(...)`, it throws **`NullPointerException`**, not necessarily `MissingMethodInvocationException`.

**Proper fix:**

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class WorkingTest {
    @Mock PriceCatalog catalog;

    @Test
    void quote() {
        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
        assertEquals(2_500L, catalog.priceCents("SKU-7"));
    }
}
```

This snippet uses `@Test`, `when`, and `assertEquals` imports matching earlier examples.

Valid alternatives:

- Create mocks directly with `Mockito.mock(PriceCatalog.class)`.
- If not using `MockitoExtension`, initialize annotations with `MockitoAnnotations.openMocks(this)` in test lifecycle and **close the returned `AutoCloseable`** during cleanup.
- Use `MockitoSession` when manual session/strictness configuration is needed; finish properly with `finishMocking()`.

**Do not initialize the same `@Mock` field with both `MockitoExtension` and `openMocks(this)` just to "be sure" mocks exist.** Double initialization can leave the SUT holding a different instance than the one the test stubs.

## 8. `static` Methods: `when(Type.method())` Is Not Enough

Suppose:

```java
final class RegionalVat {
    private RegionalVat() {}

    static int percent(String region) {
        return "VN".equals(region) ? 8 : 0;
    }
}

final class VatQuoteService {
    long totalCents(String region, long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long tax = Math.multiplyExact(
            subtotalCents, RegionalVat.percent(region)
        ) / 100;
        return Math.addExact(subtotalCents, tax);
    }
}
```

Wrong:

```java
// DOES NOT create a static mock; the static method runs for real.
when(RegionalVat.percent("VN")).thenReturn(10);
```

Calling `RegionalVat.percent("VN")` is a normal Java static call returning `8`; Mockito does not intercept it merely because `when` wraps it.

### When Legacy Code Cannot Be Refactored Yet: `MockedStatic`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class VatQuoteServiceStaticMockTest {
    @Test
    void stubsStaticMethodInsideExplicitScope() {
        assertEquals(8, RegionalVat.percent("VN"));

        try (MockedStatic<RegionalVat> vat =
                 mockStatic(RegionalVat.class)) {
            vat.when(() -> RegionalVat.percent("VN"))
                .thenReturn(10);

            long total =
                new VatQuoteService().totalCents("VN", 100_000L);

            assertEquals(110_000L, total);
            vat.verify(() -> RegionalVat.percent("VN"));
        }

        // Scope closed: real method runs again.
        assertEquals(8, RegionalVat.percent("VN"));
    }
}
```

**Key difference:** `vat.when(() -> ...)` operates on the **scoped static mock controller**. This is not `Mockito.when(RegionalVat.percent(...))`.

Things to remember:

- Use `try-with-resources` so `close()` runs even when assertions fail.
- Static mock scope is **bound to the thread that created it**, and does not automatically propagate to worker threads used by an executor.
- Unstubbed static methods may return mock default values while the scope is open; avoid letting tests pass accidentally on `0`/`null`.
- If refactoring is possible, a `VatRateProvider` or constructor-injected adapter is usually easier to test than static mocking.

Mockito 5 on the JVM generally supports inline mocking, yet static mock capability still depends on the environment/MockMaker; **do not conclude every failure to mock a static method is `MissingMethodInvocationException`**.

## 9. `void` Methods: Cannot Be Placed Inside `when` as a Value-Returning Expression

Another error—**not the same exception**—appears right at compile time:

```java
interface QuoteAudit {
    void published(Quote quote);
}

// WRONG, fails to compile: a void method produces no value.
// when(audit.published(quote)).thenThrow(new RuntimeException());
```

You cannot pass a `void` call as a value expression to `when(T)`. For `void` methods on a mock, use `doThrow`, `doAnswer`, or `doNothing` when warranted.

Complete example testing audit failure:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteAuditFailureTest {
    @Mock PriceCatalog catalog;
    @Mock QuoteAudit audit;

    @Test
    void propagatesAuditFailure() {
        Quote expected = new Quote("SKU-7", 2, 5_000L);

        when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
        doThrow(new IllegalStateException("audit unavailable"))
            .when(audit).published(expected);

        QuoteService service = new QuoteService(catalog, audit);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.issue("SKU-7", 2)
        );

        assertEquals("audit unavailable", error.getMessage());
        verify(audit).published(expected);
    }
}
```

If `published(...)` needs no special behavior, a regular Mockito mock **already does nothing** for `void` calls; usually you just need `verify(audit).published(expected)` after Act, without writing redundant `doNothing`.

## 10. Spy: Calls Inside `when(spy.method())` Can Run Real Code

A Mockito spy is a test double capable of calling real behavior. On a spy, `when(spy.method())` can **execute the real method during the Arrange phase** before `thenReturn` is reached.

Example:

```java
final class UninitializedPriceBook {
    long lookup(String sku) {
        throw new IllegalStateException("Price book not initialized");
    }
}
```

Test showing both stubbing styles:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class SpyStubbingTest {
    @Test
    void whenOnSpyCanInvokeRealMethodDuringArrange() {
        UninitializedPriceBook book =
            spy(new UninitializedPriceBook());

        // Real lookup() runs before when can record the stub.
        assertThrows(
            IllegalStateException.class,
            () -> when(book.lookup("SKU-7")).thenReturn(2_500L)
        );
    }

    @Test
    void doReturnAvoidsInvokingRealMethodDuringStubbing() {
        UninitializedPriceBook book =
            spy(new UninitializedPriceBook());

        doReturn(2_500L).when(book).lookup("SKU-7");

        assertEquals(2_500L, book.lookup("SKU-7"));
    }
}
```

If you get an exception from real code inside `when(spy.method())`, **it is not necessarily `MissingMethodInvocationException`**: the cause is that the real method executed while stubbing. `doReturn(...).when(spy).method(...)` is an appropriate way to handle it when executing the real method during Arrange is unwanted.

Still, if you have to spy an object with complex I/O just to test a service, reconsider the design. It is usually better to mock **dependencies** and keep the SUT real. Spies should not become a way to bypass testable design boundaries.

## 11. Special Methods and `MockMaker` Limitations

The `MissingMethodInvocationException` message sometimes mentions `final`, `private`, `equals()`, or `hashCode()`. Read the message in **version context**, rather than applying an outdated rule across all cases.

| Case | What to know | What to check |
|---|---|---|
| Call on real object | No valid Mockito invocation | Mock dependency or use real fake without `when` |
| Static method called directly | Does not go through an instance mock | `MockedStatic` or adapter |
| `private` method | Cannot be called directly from outside the class in normal Java | Test via public API; extract logic if needed |
| `equals()`, `hashCode()` | Have special rules; should not be stubbed like business methods | Use real value objects and assertions |
| `final` class/method | Mockito 5 supports many cases via inline mock maker | Check `MockMaker`, instrumentation, and exact error |
| Special JVM classes/types | May be restricted by modules/classloaders/native methods | Extract an adapter or change seam |
| Non-public/incompatible superclass method | Some combinations have interception limits | Check method visibility and framework version |

**Regarding `final`:** older docs or stack traces may state Mockito cannot mock `final` methods. That reflects earlier subclass mock maker configurations. In modern Mockito, many `final` classes/methods are supported; if the environment selects another mock maker or instrumentation is unavailable, errors may differ. **Do not diagnose `MissingMethodInvocationException` solely from seeing the keyword `final`.**

**Regarding `private` methods:** unit tests should normally target the SUT's **public behavior**. If a private block is overly complex, extract it into a clear collaborator to test through its contract; avoid jumping to reflection to force Mockito to stub internal details.

## 12. Argument Matchers: Do Not Confuse Matcher Errors with Invocation Errors

Mockito offers `eq(...)`, `anyString()`, `anyInt()`, and many matchers. They are used **inside a recorded mock call**, not as ordinary data passed arbitrarily.

Valid example:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

With a multi-parameter interface:

```java
interface RegionalCatalog {
    long priceCents(String sku, int tier);
}

// Both arguments use matchers.
when(regionalCatalog.priceCents(eq("SKU-7"), anyInt()))
    .thenReturn(2_500L);
```

Wrong example:

```java
// WRONG: one argument matcher and one literal mixed in the same call.
// when(regionalCatalog.priceCents(anyString(), 1))
//     .thenReturn(2_500L);
```

That case usually throws `InvalidUseOfMatchersException`, not `MissingMethodInvocationException`. Fix by using `eq(1)` for the remaining argument once a matcher is used.

Also never do:

```java
// Wrong semantics: anyString() does not generate an input String.
String input = anyString();
service.issue(input, 2);
```

Matchers are Mockito's condition-recording mechanism, not test data generators. Pass real data like `"SKU-7"` when calling the SUT.

### Passing the Mock Without a Call Is Also Invalid

```java
// Wrong: no method was called on the mock to record.
when(catalog).thenReturn(catalog);
```

Even though `catalog` is a Mockito mock, passing **the mock object itself** differs from calling **a method on the mock**. `when(...)` needs an invocation to bind stubbing to, not merely a value of the mock's type.

## 13. Similar Exceptions with Different Causes

When fixing errors, rely on the **actual exception name in the stack trace** rather than guessing from a `when(...)` line.

| Exception or symptom | Common scenario | Approach |
|---|---|---|
| `MissingMethodInvocationException` | `when` received no valid mock method call | Verify the target is really a mock and the method is intercepted |
| `NullPointerException` | `@Mock` field uninitialized or async/stub returned `null` | Check `MockitoExtension`, fixture, and return values |
| `UnfinishedStubbingException` | Started `when(...)` without finishing `thenReturn/thenThrow`, or bad nested stubbing | Complete stubbing, split complex expressions |
| `InvalidUseOfMatchersException` | Matcher used in wrong place or mixed with literals | Match all arguments in the same call consistently |
| `WrongTypeOfReturnValue` | Returned wrong type for stubbed method, sometimes from stubbing inner mock calls via real SUT | Check which method was actually recorded |
| `UnnecessaryStubbingException` | Valid stubbing unused by the test under strictness | Remove unused stub, move to the right test |
| `NotAMockException` | Called `verify(realObject)` or mock-only API on a real object | Verify mock collaborators, assert SUT output |
| Compile error with `void` | Passed `void` call into `when(T)` | Use `doThrow/doAnswer`, or verify after Act |
| `MockitoException` involving MockMaker | Cannot create static/final/construction mock in this environment | Check JVM, instrumentation, MockMaker, configuration |
| JUnit `AssertionError` | Outcome/interactions did not match assert/verify | Inspect actual business behavior |

For example, if the real error is `UnnecessaryStubbingException`, "replacing every `when` with `doReturn`" does not resolve the unused stub. If the real error is `NullPointerException`, reading a `MissingMethodInvocationException` guide alone will not initialize `@Mock` fields.

## 14. Step-by-Step Debugging, Avoiding Random Trial-and-Error

When hitting an error on a `when(...)` line:

1. **Read the first exception and full stack trace.** Do not look only at the line highlighted by the IDE; the error may have occurred while Java evaluated `when`'s argument.
2. **Identify the target variable receiving the call.** Is it a dependency created by `mock(...)`, an initialized `@Mock` field, a spy, a fake, or the real SUT?
3. **Check it is not `null`.** If `null`, look for missing `MockitoExtension`/setup before touching matchers.
4. **Check `Mockito.mockingDetails(target).isMock()`**, when the target is valid and inspectable.
5. **Check the method kind:** value-returning instance method, `void`, `static`, private, final, or special like `equals`?
6. **Split complex expressions.** Never write `when(service.methodThatCallsOtherMocks())` when trying to stub a dependency.
7. **Verify Arrange/Act order.** Stub mocks first, then call the real SUT. With spies, check if real code ran during Arrange.
8. **Verify matchers.** If one matcher is used in the mock call, are all other arguments matched consistently?
9. **Build a minimal reproduction**, keeping one mock, one method, and one `when`. If that passes, expand gradually to find the difference.
10. **Do not lower strictness or unconditionally reset mocks** to mask an error caused by targeting the wrong object to stub.

### Quick Diagnostic Flowchart

```mermaid
flowchart TD
    A["when(...) line fails"] --> B{"Is target null?"}
    B -->|Yes| C["Initialize @Mock / check fixture"]
    B -->|No| D{"Mockito mock or spy?"}
    D -->|No| E["Do not call when on real objects; mock the dependency"]
    D -->|Yes| F{"Method static / void / special?"}
    F -->|Static| G["MockedStatic or adapter"]
    F -->|Void| H["doThrow / doAnswer or verify"]
    F -->|Other| I{"Did spy run real method?"}
    I -->|Yes| J["Consider doReturn().when(spy)"]
    I -->|No| K["Check matchers, MockMaker, and nested calls"]
```

The diagram is a **checking sequence**, not a substitute for the actual exception name. For example, a spy is still a mock per `mockingDetails.isMock()`, yet carries the extra risk of executing real code during Arrange.

## 15. When the Error Lies in a Nested Call Inside `when`'s Argument

A subtle trap is calling a real SUT method **that calls a mock internally**:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
QuoteAudit audit = mock(QuoteAudit.class);
QuoteService realService = new QuoteService(catalog, audit);

// WRONG: the author thinks they are stubbing QuoteService.
when(realService.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

While evaluating `realService.issue(...)`, the service calls `catalog.priceCents(...)`. Mockito may record the **most recent call on the `catalog` mock**. When the test tries `thenReturn(new Quote(...))`, it supplies a `Quote` for a method returning `long`, potentially producing `WrongTypeOfReturnValue`. Yet with the example's logic, the unstubbed `catalog` mock also returns `0L`, so the service can throw `IllegalStateException` before `when` even runs.

**The solution remains unchanged:** do not stub the real SUT. Fix to:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

Quote actual = realService.issue("SKU-7", 2);

assertEquals(new Quote("SKU-7", 2, 5_000L), actual);
```

If a real object genuinely must have a method overridden in a test (a special legacy case), consider a **spy** or extracting a dependency, rather than treating `when(realObject.method())` as an implicit spy.

## 16. Do Not Fix the Error by Mocking the SUT Itself

A way to "make errors go away" that misses the point:

```java
QuoteService service = mock(QuoteService.class);

when(service.issue("SKU-7", 2))
    .thenReturn(new Quote("SKU-7", 2, 5_000L));

assertEquals(
    new Quote("SKU-7", 2, 5_000L),
    service.issue("SKU-7", 2)
);
```

This snippet no longer throws `MissingMethodInvocationException` because `service` is now a Mockito mock. However, it **does not execute** `QuoteService.issue(...)` logic: no validation, no calculation, no catalog lookup, no audit emitted.

The test only proves that **Mockito returns the exact value the test stubbed**. It can PASS even if the real implementation is completely broken.

**Principle:** choose mock boundaries by responsibility:

- Repositories, HTTP clients, event publishers, clock/ID generators, external gateways: can be mocked/faked when isolation is needed.
- DTOs/records/value objects, pure calculation logic: usually use real objects.
- The SUT containing the business rules under test: **keep real**.
- Spies: only with a concrete reason and understanding that real methods can run.

Trading `MissingMethodInvocationException` for a fake green test is not fixing the test.

## 17. Errors Not Inside `when` Yet Easily Blamed on It

### 17.1. Method Is Mocked Yet Receives the Wrong Argument

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

Quote quote = service.issue("SKU-8", 2);
```

The `when` syntax here is **valid**. Yet the SUT calls `"SKU-8"`, missing the stub, so the mock may return `0L` and the service throws `IllegalStateException`. Under `STRICT_STUBS`, certain mismatches may be reported as `PotentialStubbingProblem` depending on context.

Do not fix by blindly changing `"SKU-7"` to `anyString()`; passing the wrong SKU might be the exact bug to catch. Inspect the SUT's inputs.

### 17.2. Valid Stub That Goes Unused

```java
@BeforeEach
void setUp() {
    service = new QuoteService(catalog, audit);
    when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
}
```

If a validation test runs `service.issue(" ", 2)`, it does not look up prices. With `MockitoExtension` and appropriate strict stubbing, the test can throw `UnnecessaryStubbingException` **after the validation assertion already PASSED**.

Fix: have `@BeforeEach` only instantiate the SUT, and stub prices inside tests that actually use them. `lenient()` has valid use cases, yet is **not** the default fix for unused setup.

### 17.3. Method Called on Another Thread

With Mockito **instance mocks**, workers can use the same injected mock reference. However, finish stubbing before submitting the task and verify **after the future completes**.

With `MockedStatic` or `MockedConstruction`, scoped interception is bound to the thread that opened the scope and **does not automatically carry over to worker threads**. If the test opens a static mock on the JUnit thread while the SUT invokes the static method on an executor worker, the stubbed response may not apply. That is a **mock scope issue**, not necessarily `MissingMethodInvocationException`.

A more durable design for async code is usually injecting a `Clock`, factory, interface, or executor rather than relying on cross-thread static mocking.

## 18. Negative-Path Tests Need No Pointless Stubs

A good validation test normally **never calls `when`**:

```java
@Test
void invalidQuantityNeverReadsCatalog() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.issue("SKU-7", 0)
    );

    verifyNoInteractions(catalog, audit);
}
```

`verifyNoInteractions` here carries business meaning: invalid requests must neither read prices nor emit audit. It is not just counting internal calls for fun.

A missing-price test can explicitly stub **price 0**, rather than relying on the mock's default `long 0`:

```java
when(catalog.priceCents("SKU-7")).thenReturn(0L);

assertThrows(
    IllegalStateException.class,
    () -> service.issue("SKU-7", 2)
);
verifyNoInteractions(audit);
```

Explicit stubbing helps readers see **which failure branch** the test is targeting. But if validation already rejects the input before calling any mock, do not stub an unused value.

## 19. When Does `ArgumentCaptor` Help Diagnose Wrong Calls?

Once stubbing is valid and the SUT ran, if the error lies in the **data sent to a mock**, `ArgumentCaptor` is more useful than randomly changing `when` lines.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After service.issue("SKU-7", 2):
ArgumentCaptor<Quote> captor =
    ArgumentCaptor.forClass(Quote.class);

verify(audit).published(captor.capture());

Quote published = captor.getValue();
assertEquals("SKU-7", published.sku());
assertEquals(2, published.quantity());
assertEquals(5_000L, published.totalCents());
```

This is an **additional Then snippet** inside a test with an appropriate fixture. It does not replace `when` and does not directly "fix" `MissingMethodInvocationException`; it helps inspect **the arguments the SUT emitted**.

Since `Quote` is a `record` with value-based `equals`, `verify(audit).published(expected)` is usually even shorter. Do not add a captor when comparing objects is already clear enough.

## 20. Mutation Exercises: Do the Tests Catch Broken Logic?

After fixing stubbing properly, temporarily mutate the SUT logic and run the corresponding tests. The goal is to confirm the tests protect the contract, not merely that `when` stopped throwing.

### Mutation A — Wrong Total Calculation

```diff
- Math.multiplyExact(unitPrice, quantity)
+ unitPrice + quantity
```

Test `createsCorrectQuoteAndPublishesAudit` must FAIL because the result is no longer `5_000L`. Value assertions on `Quote` catch this; there is no need to verify internal arithmetic steps.

### Mutation B — Omitting Audit

```diff
- audit.published(quote);
  return quote;
```

The outcome assertion can still PASS, yet `verify(audit).published(expected)` must FAIL. Because audit emission is part of the contract, verification is appropriate.

### Mutation C — Removing Validation

```diff
- if (sku == null || sku.isBlank() || quantity <= 0) {
-     throw new IllegalArgumentException("Invalid quote request");
- }
```

Test `invalidSkuDoesNotTouchDependencies` must FAIL because the expected exception is gone or the SUT touched catalog and audit despite invalid input.

### Mutation D — Stubbing the SUT Instead of the Dependency

```diff
- when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
+ when(service.issue("SKU-7", 2))
+     .thenReturn(new Quote("SKU-7", 2, 5_000L));
```

The test may fail due to real code executing during Arrange, `MissingMethodInvocationException`, or another exception depending on the path. The lesson is to inspect the **mock target**, rather than assuming one single exception.

**After each mutation, restore the correct code.** If tests still PASS when the SUT has been mocked completely, they are not proving business logic.

## 21. Quick-Fix Reference Table by Code Pattern

| Error-causing pattern | Why it is wrong | Recommended way |
|---|---|---|
| `when(new RealCatalog().priceCents("x"))` | Call on real object | `PriceCatalog catalog = mock(...); when(catalog.priceCents("x"))...` |
| `when(realService.issue(...))` | Stubbing real SUT; may run logic and touch inner mocks | Stub mock dependencies, then call `realService.issue(...)` |
| `when(RegionalVat.percent("VN"))` | Static call is not intercepted | `MockedStatic` with `scope.when(() -> ...)` |
| `when(audit.published(q))` | `void` cannot be passed as an expression | `doThrow(...).when(audit).published(q)` or `verify` |
| `when(spy.lookup("x"))` runs real I/O | Spy can run real method during stubbing | `doReturn(v).when(spy).lookup("x")` |
| `@Mock` missing extension/init | Field may be null | `@ExtendWith(MockitoExtension.class)` or create mock directly |
| `when(catalog).thenReturn(catalog)` | No method invocation | `when(catalog.priceCents("x")).thenReturn(v)` |
| `anyString()` outside mock invocation | Matcher in wrong context | Pass concrete data when calling SUT |
| Stubbing a method the SUT never calls | Valid stubbing yet unused | Place stub in the test/arguments that need it |
| `mock(QuoteService.class)` to avoid error | Test no longer runs SUT logic | Keep SUT real; mock collaborators |
| `verify(realService)` | `verify` requires a Mockito mock/spy | Assert SUT outputs, verify mock dependencies |

When fixing, make **one targeted change addressing the root cause**. Do not simultaneously change matchers, enable lenient, add resets, and mock every class, or you will not know what actually resolved the issue.

## 22. Checklist Before Concluding the Error Is Fixed

1. **There is exactly one real SUT** containing the business logic under test.
2. **Every normal `when(...)`** wraps a call on a supported Mockito mock/spy.
3. **`@Mock` fields are initialized**, not just annotated.
4. **No `static` calls stubbed as instance calls**; if static mocking is unavoidable, scope and close properly.
5. **No `void` methods inside `when`**; use `doThrow/doAnswer` when needed and `verify` after Act.
6. **Spies are stubbed intentionally**; consider `doReturn` to avoid executing real methods during Arrange.
7. **Do not rely on outdated assumptions about `final` methods**; check MockMaker, JDK, instrumentation, and actual exceptions.
8. **Matchers are in valid positions**, not mixed with literals in the same invocation without appropriate `eq`.
9. **Stubbing lives in the test that needs it**, without unused stubs from shared setup.
10. **Act actually calls the SUT**, not merely calling a mock and asserting your own stubbed answer.
11. **Then asserts outputs/exceptions and key side effects**, without verifying every internal helper.
12. **Run the test alone and the whole class** to catch fixture state / scope leaks, and let dedicated QA verify remaining workflow requirements.

## 23. Knowledge Self-Check

**Question 1.** Why can `when(new FixedPriceCatalog().priceCents("SKU-7"))` throw `MissingMethodInvocationException`?

**Answer:** Because Java executes the method on the real object and returns a `long`. Mockito records no call on any mock to bind the stubbing to.

**Question 2.** Does putting `@Mock` on a field automatically initialize it in JUnit 5?

**Answer:** No. You need `MockitoExtension`, `openMocks`, `MockitoSession`, or an explicit mock creation method. If the field remains `null`, `NullPointerException` usually occurs when calling a method on it.

**Question 3.** When a service is constructed with `new QuoteService(mockCatalog, mockAudit)`, should you stub `service.issue(...)` or `mockCatalog.priceCents(...)`?

**Answer:** Stub `mockCatalog.priceCents(...)`. `QuoteService` must run for real to test validation, calculation, and audit.

**Question 4.** Does `when(RegionalVat.percent("VN")).thenReturn(10)` automatically mock a static method?

**Answer:** No. Use `try (MockedStatic<RegionalVat> scope = mockStatic(...))` and `scope.when(() -> RegionalVat.percent("VN"))` when scoped static mocking is needed.

**Question 5.** Why can `when(spy.lookup("x"))` throw an exception from real code?

**Answer:** A spy can invoke the real method while Java evaluates the argument to `when`. `doReturn(value).when(spy).lookup("x")` avoids executing the real method at stubbing time.

**Question 6.** What kind of error does `when(audit.published(q))` cause for a `void` method?

**Answer:** It is invalid Java syntax at compile time, not a typical `MissingMethodInvocationException` case. To stub an error on `void`, use `doThrow(...).when(audit).published(q)`.

**Question 7.** Is `when(catalog.priceCents(anyString(), 1))` guaranteed valid?

**Answer:** No, and `priceCents` in the main example only takes one parameter. For a method that actually takes two parameters, if one argument uses a matcher like `anyString()`, the remaining argument must also use a matcher like `eq(1)`. Violating this typically throws `InvalidUseOfMatchersException`.

**Question 8.** Can Mockito 5 mock `final` methods?

**Answer:** In many cases yes, with the inline mock maker on compatible JVMs. Do not mechanically apply limitation messages from older versions; inspect your MockMaker and specific error.

**Question 9.** If a test mocks the SUT and stubs `issue(...)` to assert the same result, does it protect pricing calculation logic?

**Answer:** No. The SUT's logic never runs. Keep the SUT real and mock boundary dependencies.

**Question 10.** How do `MissingMethodInvocationException` and `UnnecessaryStubbingException` differ?

**Answer:** The first means **there was no valid mock call to attach stubbing to**. The second happens when a stubbing was created validly yet **went unused by the test** under strictness rules.

### Key Takeaways

- `when(...)` requires **a valid method call on a Mockito mock**, not an arbitrary value or a method on a real object.
- **Java evaluates arguments before calling `when`**; thus a real SUT, static method, or spy can execute real code during Arrange.
- Stub **dependencies**, never mock the entire SUT just to make errors vanish; assert real outcomes and verify meaningful side effects.
- For `static` use **scoped `MockedStatic`**; for `void` use **`doThrow/doAnswer`** or `verify`; for spies consider **`doReturn`**.
- `@Mock` fields must be properly initialized; distinguish `NullPointerException`, matcher exceptions, wrong return types, and unused stubbing from `MissingMethodInvocationException`.
- Diagnose via **stack trace + mock target + method kind + minimal reproducer**, rather than fixing with lenient/reset/overly broad matchers.
- Good unit tests use mocks/stubs/fakes/spies in their proper roles and **verify interactions just enough**, catching bugs without breaking on every refactor.
