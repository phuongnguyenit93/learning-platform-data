# Distinguishing `@Mock`, `@Spy`, and Real Objects

## Learning Objectives

When writing Java unit tests with Mockito, a key choice is **which objects should run real logic and which should be replaced by test doubles**. Both `@Mock` and `@Spy` annotations are provided by Mockito, yet their default behaviors differ. An object created with `new` has another characteristic: it runs real code, but Mockito does not automatically record interactions on it.

Within *Mock Creation*, this lesson helps you:

- Distinguish the default behavior of a **real object**, a **Mockito mock**, and a **Mockito spy**.
- Know when to use `@Mock`, `@Spy`, or instantiation with `new`.
- Initialize annotations properly with **JUnit 5 + `MockitoExtension`**.
- Stub dependencies with `when(...).thenReturn(...)`, avoiding unintended real method calls when stubbing a spy.
- Use `verify(...)` and `ArgumentCaptor` when the contract requires observing interactions, while keeping tests resilient to refactoring.

## 1. Three Kinds of Objects: Same Java Type, Different Testing Behavior

Consider a small class with easily observable real behavior:

```java
class FeeCalculator {
    long total(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return subtotal + 2_000; // Fixed service fee.
    }
}
```

We have three ways to use `FeeCalculator`:

```java
FeeCalculator real = new FeeCalculator();       // Real object.
FeeCalculator mock = Mockito.mock(FeeCalculator.class);
FeeCalculator spy  = Mockito.spy(new FeeCalculator());
```

| Property | `new FeeCalculator()` | `@Mock FeeCalculator` | `@Spy FeeCalculator` |
|---|---|---|---|
| Default method behavior | **Runs real code** | **Does not run real logic**; returns default value | **Runs real code**, except stubbed methods |
| `total(10_000)` if unstubbed | `12_000` | `0` for return type `long` | `12_000` |
| Can use `when(...)` to stub with Mockito | No | Yes | Yes, but note the real method may run during stubbing |
| Can `verify(object).total(...)` | No | Yes | Yes |
| Risk of causing real side effects | Yes | Usually no, with a default mock | Yes |
| Typical purpose | **SUT** (class under test), value objects | Replace **external dependencies** | Keep part of real behavior in **legacy code**, partial behavior testing |

Common default values for unstubbed mocks include `false` for `boolean`, `0` for integer types, and `null` for many reference types. Mockito may also return empty objects for some supported types like collections. Do not rely on a blanket rule that "every object is `null`."

**Two points to remember:**

1. `@Mock` does not mean "everything the test uses is mocked." Normally, the **SUT is a real object**; its gateways, repositories, or API clients are the mocks.
2. **A Mockito spy differs from a handwritten Test Spy** in test double taxonomy: a Test Spy might merely record invocations without running real code; `Mockito.spy(...)` executes real methods by default while also allowing `verify`.

## 2. How Do Annotations Differ from Calling `mock(...)` and `spy(...)`?

`@Mock` and `@Spy` let Mockito create or prepare test fields when the framework initializes the test:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FeeCalculatorTest {
    @Mock
    FeeCalculator mockedCalculator;

    @Spy
    FeeCalculator spiedCalculator = new FeeCalculator();

    FeeCalculator realCalculator = new FeeCalculator();

    @Test
    void realObjectExecutesRealCode() {
        assertEquals(12_000, realCalculator.total(10_000));
        // verify(realCalculator).total(10_000); // Wrong: not a Mockito mock/spy.
    }

    @Test
    void mockReturnsDefaultUntilStubbed() {
        assertEquals(0, mockedCalculator.total(10_000));

        when(mockedCalculator.total(10_000)).thenReturn(15_000L);
        assertEquals(15_000, mockedCalculator.total(10_000));
        verify(mockedCalculator, org.mockito.Mockito.times(2)).total(10_000);
    }

    @Test
    void spyExecutesRealCodeAndRecordsCalls() {
        assertEquals(12_000, spiedCalculator.total(10_000));
        verify(spiedCalculator).total(10_000);
    }
}
```

For the example to run, the project needs compatible **JUnit Jupiter**, **Mockito Core**, and the **`mockito-junit-jupiter`** module. `@ExtendWith(MockitoExtension.class)` enables annotation initialization per test run and integrates Mockito's lifecycle with JUnit 5. There is no need to call `MockitoAnnotations.openMocks(this)` when already using this extension.

The following two creation styles express the same role, differing in **lifecycle management**:

```java
@Mock FeeCalculator calculatorByAnnotation;
FeeCalculator calculatorByMethod = Mockito.mock(FeeCalculator.class);

@Spy FeeCalculator spyByAnnotation = new FeeCalculator();
FeeCalculator spyByMethod = Mockito.spy(new FeeCalculator());
```

Annotated fields must be **initialized by Mockito** (for instance via `MockitoExtension`); simply declaring `@Mock` in a regular test without enabling this mechanism can leave the field `null`. Direct `mock(...)` and `spy(...)` calls create objects right at the execution site, so they do not require the extension solely to instantiate them.

> `@Mock` and `@Spy` in this lesson are **Mockito** annotations (`org.mockito.Mock`, `org.mockito.Spy`), not bean-management annotations from another framework.

### What Does Mockito Actually Manage?

With `@Mock`, Mockito creates a fake object to record calls, allow stubbing, and return default values when unstubbed. With `@Spy`, Mockito creates or prepares a spy object such that most methods call real code while still recording interactions.

If using `@Spy` on an already initialized field, **use the spy field itself after Mockito processes it**; do not keep a separate reference to the original object assuming both instances always share state. With `spy(realObject)`, Mockito often creates a **copy of the initial state** rather than a proxy that always delegates every call to the exact original instance.

## 3. Near-Real-World Example: Real SUT, `@Mock` Gateways

A payment service needs to call a gateway and send a notification after receiving a transaction ID. Tests should not connect to a real payment system or email service.

**Application code:**

```java
interface PaymentGateway {
    String charge(String orderId, long amount);
}

interface Notifier {
    void send(String email, String message);
}

class CheckoutService {
    private final PaymentGateway payments;
    private final Notifier notifier;

    CheckoutService(PaymentGateway payments, Notifier notifier) {
        this.payments = payments;
        this.notifier = notifier;
    }

    String checkout(String orderId, long amount, String email) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        String reference = payments.charge(orderId, amount);
        notifier.send(email, "PAID:" + reference);
        return reference;
    }
}
```

**Unit test using Mockito:**

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway payments;
    @Mock Notifier notifier;

    @Test
    void chargesAndSendsConfirmation() {
        CheckoutService service = new CheckoutService(payments, notifier);
        when(payments.charge("ORDER-7", 50_000L)).thenReturn("TXN-9");

        String reference = service.checkout(
            "ORDER-7", 50_000L, "an@example.com"
        );

        assertEquals("TXN-9", reference);
        verify(payments).charge("ORDER-7", 50_000L);
        verify(notifier).send("an@example.com", "PAID:TXN-9");
    }
}
```

Here, **`CheckoutService` is the real object** executing full logic. `payments` and `notifier` are two **mocks** injected into the constructor. `when(...).thenReturn(...)` **stubs** the gateway output; `verify(...)` checks meaningful interactions: charging payment and issuing the notification.

There is no need to `@Spy CheckoutService` to test checkout. Spying on the SUT itself can couple the test to internal calls and obscure the need to design explicit dependency interfaces.

### Does `@InjectMocks` Create a Mock of the SUT?

No. `@InjectMocks` tells Mockito to **create or find a real object and attempt to inject matching mocks/spies** into it; the object receiving injection **does not itself become a mock**.

```java
@Mock PaymentGateway payments;
@Mock Notifier notifier;
@org.mockito.InjectMocks CheckoutService service;
```

The example above can replace `new CheckoutService(payments, notifier)` when an appropriate constructor exists. However, `@InjectMocks` is not a complete dependency injection framework; with multiple constructors, ambiguous dependencies, or complex configuration, **instantiate the SUT explicitly** to make passed dependencies clear and avoid silent missing injections.

## 4. When Is `@Spy` Useful?

One practical reason to use a spy is testing **legacy code that is hard to decouple**: one method contains the logic to test, while another method needs to be replaced with a controlled value.

```java
class LegacyPriceService {
    int lookupTaxRate() {
        // Illustrates a real method that might depend on the environment.
        return 10;
    }

    int totalAfterTax(int subtotal) {
        return subtotal + subtotal * lookupTaxRate() / 100;
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class LegacyPriceServiceTest {
    @Spy LegacyPriceService service = new LegacyPriceService();

    @Test
    void calculatesWithControlledTaxRate() {
        doReturn(20).when(service).lookupTaxRate();

        assertEquals(120, service.totalAfterTax(100));
    }
}
```

In this test, `totalAfterTax(...)` runs **real logic**; only `lookupTaxRate()` returns the stubbed value. This is **partial mocking**, which can serve as a reasonable transitional step when maintaining legacy code.

In new designs, extract `lookupTaxRate()` into an interface like `TaxPolicy` and inject it into the service. The test then uses **`@Mock TaxPolicy` + `new PriceService(taxPolicy)`**, which is usually simpler and less coupled to implementation details.

## 5. Biggest Pitfall: `when(spy.method())` Can Run the Real Method

With a default mock, `when(mock.method())` does not run real logic. With a spy, Java must **call `spy.method()` before Mockito registers the stubbed result**, so the real method can throw an error, write data, or perform I/O right during the arrange phase.

Example with an empty list:

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

List<String> names = spy(new ArrayList<>());

// Do not execute the following line: real get(0) throws IndexOutOfBoundsException.
// when(names.get(0)).thenReturn("An");

// Does not call real get(0) during stub setup.
doReturn("An").when(names).get(0);
```

Choosing the right syntax:

| Object | Commonly used | Reason |
|---|---|---|
| `@Mock` with non-void method | `when(mock.method()).thenReturn(value)` | Does not call real logic on a default mock |
| `@Spy` with non-void method | `doReturn(value).when(spy).method()` | Avoids executing the real method **when stubbing** |
| `@Spy` with `void` method to suppress | `doNothing().when(spy).method()` | Prevents side effects of the stubbed call |
| Mock/spy that should throw a defined error | `doThrow(exception).when(...).method()` when appropriate | Controls error branches |

`doReturn(...).when(spy)...` does not stop **all** spy methods from running real code; unstubbed calls can still cause side effects. Therefore, never wrap a production repository, HTTP client, or real email sender in a spy expecting the test to be isolated.

## 6. `verify`, Matchers, and `ArgumentCaptor`: Use in the Right Place

You can `verify` both **mocks** and **spies** because Mockito records invocations on both. Calling `verify` on a real object not managed by Mockito is invalid (typically throwing `NotAMockException`).

In the `CheckoutService` example, if the contract requires knowing the exact notification sent, we can use `@Captor`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutMessageTest {
    @Mock PaymentGateway payments;
    @Mock Notifier notifier;
    @Captor ArgumentCaptor<String> messageCaptor;

    @Test
    void sendsMessageContainingTransactionReference() {
        when(payments.charge("ORDER-7", 50_000L)).thenReturn("TXN-9");
        CheckoutService service = new CheckoutService(payments, notifier);

        service.checkout("ORDER-7", 50_000L, "an@example.com");

        verify(notifier).send(
            eq("an@example.com"),
            messageCaptor.capture()
        );
        assertEquals("PAID:TXN-9", messageCaptor.getValue());
    }
}
```

`eq("an@example.com")` is an **argument matcher**. In a verified or stubbed call, once you use a matcher for one argument, use matchers for the remaining arguments per Mockito's API, such as `eq(...)` alongside `capture()`. `ArgumentCaptor` is helpful when the argument is constructed inside the SUT and needs multiple properties checked; for two simple strings, `verify(notifier).send("an@example.com", "PAID:TXN-9")` is more concise.

`verify(mock)` defaults to asserting **one matching invocation**. `times(n)`, `never()`, and `atLeastOnce()` are useful when invocation counts are a business requirement. Do not verify every helper just because you can; valid refactoring can easily break the test even while external behavior stays correct.

## 7. Which Object to Choose Based on Test Goal?

| Situation | Usually suitable choice | Why? |
|---|---|---|
| Testing business logic of `CheckoutService` | **Real object** `new CheckoutService(...)` | Runs the logic needing protection |
| Avoiding real charges or emails in unit tests | **`@Mock`** for `PaymentGateway` and `Notifier` | Isolates external side effects, supports stub/verify |
| Need readable repository data without hitting a real DB | **`@Mock`** repository or in-memory fake | Provides deterministic data |
| Testing legacy code, keeping real `totalAfterTax()` while replacing `lookupTaxRate()` | **`@Spy`** as a transitional measure | Partially stubs behavior |
| Testing an immutable value object or pure algorithm | **Real object** | No Mockito needed |
| Only checking whether `send(...)` was called | **`@Mock` + `verify`** or a recording Test Spy | No need to execute the real method |

### Common Mistakes When Learning Mockito

**1. Mocking the SUT itself:** `@Mock CheckoutService service` and asserting `service.checkout(...)` usually tests only configured fake behavior, not real checkout logic. Instantiate a real SUT and mock its **dependencies**.

**2. Spying on components with side effects:** `@Spy EmailSender sender` might send real emails if the test calls `send(...)`. Use a mock when the test's job is to isolate sending.

**3. Carelessly using `when(...)` on a spy:** stubbing can execute real code before `thenReturn(...)`. Choose `doReturn(...)` when stubbing a spy without running the real method during the arrange step.

**4. Forgetting to activate Mockito annotations:** declaring `@Mock` does not initialize fields without the extension or corresponding initialization mechanism; the test can hit a `NullPointerException` from the fixture.

**5. Writing tests that only `verify` internal calls:** tests can turn red when restructuring code even if outcomes are right. Prioritize assertions on **business outcomes and state**; verify only at boundaries with interaction contracts.

**6. Overusing `@InjectMocks` to hide constructors:** when an object has multiple dependencies, one line `new CheckoutService(payments, notifier)` shows readers exactly how the test assembles the SUT.

## 8. Self-Check

**Scenario A:** You write `@Mock FeeCalculator calculator` and call `calculator.total(10_000)` without stubbing. Is the default result `12_000`?

**Answer:** No. For return type `long`, a default mock returns `0`; the fee-adding logic does not run.

**Scenario B:** You write `@Spy FeeCalculator calculator = new FeeCalculator()`. What does `calculator.total(10_000)` return when unstubbed?

**Answer:** `12_000`, because a spy executes real methods by default. Mockito can record the call for `verify`.

**Scenario C:** A test needs to verify the gateway charges exactly once, and must never trigger a real charge. Should you use `@Mock` or `@Spy` for the gateway?

**Answer:** Use `@Mock`. Stub the transaction ID and `verify(gateway).charge(...)`; do not put a spy on a production gateway.

**Scenario D:** `@Mock` is declared, but at runtime the field is `null`. What should you check?

**Answer:** Check whether `MockitoExtension` is enabled via `@ExtendWith(MockitoExtension.class)` (or the corresponding Mockito initialization mechanism).

**Scenario E:** You want to replace the return value of a spy method without calling real logic while stubbing. Which syntax fits?

**Answer:** `doReturn(value).when(spy).method()`. Other unstubbed methods still execute real code.

### Key Takeaways

- **Real objects** run real logic and Mockito does not automatically record their invocations.
- **`@Mock`** creates a test double that does not run real logic by default; suited for isolating dependencies and checking interactions.
- **`@Spy`** runs real logic by default while supporting stub/verify; mainly suited for intentional partial mocking situations.
- With JUnit 5, use **`@ExtendWith(MockitoExtension.class)`** to initialize Mockito-annotated fields.
- Stub spies carefully with the **`doReturn` / `doThrow` / `doNothing`** family when you need to avoid real calls at setup time.
- To keep tests resilient to refactoring, **check business outcomes first**, and verify interactions when those interactions are part of the contract.