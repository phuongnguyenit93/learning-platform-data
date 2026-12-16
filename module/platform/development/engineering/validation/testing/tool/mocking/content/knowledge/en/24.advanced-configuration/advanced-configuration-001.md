# `MockSettings` and Customizing Configuration by Testing Goal

> **Advanced Configuration — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito helps Java unit tests isolate dependencies with mocks, stubs, fakes, and spies. For typical cases, `mock(PricingPort.class)` or `@Mock PricingPort pricing` is enough. However, special situations may require **naming a mock for diagnostics, changing the default answer, allowing stubbing only, controlling strictness, adding interfaces, creating a mock from a constructor, or collecting invocation information**. Mockito groups many of those options in `MockSettings`, usually configured with `Mockito.withSettings()`. This lesson guides you on choosing configuration **by testing goal**, rather than turning on every advanced option; the SUT must still run for real, and verification must focus on business contracts to avoid tests that break easily during refactoring.

## 1. What Problem Does `MockSettings` Solve?

An ordinary Mockito mock already has defined behaviors:

```java
PricingPort pricing = mock(PricingPort.class);
```

If a method returning a reference type is not stubbed, the mock usually returns `null` or an appropriate default value per Mockito's policy; a method returning `int` may return `0`; a `void` method causes no real side effects. Invocations are typically recorded for `verify(...)` and `ArgumentCaptor` to use.

Sometimes a test needs different behavior:

- Multiple mocks of the same type exist and error messages make it hard to tell which mock was called → **naming**.
- A mock only acts as a **stub to supply data**, with no need to record invocations → consider `stubOnly()`.
- Want more diagnostic-friendly signals when calling an unstubbed method returning an object → see `RETURNS_SMART_NULLS`.
- Testing a builder with an API like `builder.recipient(...).subject(...).build()` → consider `RETURNS_SELF`.
- A legacy test has shared stubbing configuration where some branches do not consume it → adjust **strictness at the smallest scope**, if the fixture cannot be fixed.
- Legacy code has a constructor or real methods that must partially run → see `useConstructor(...)` or spy, along with warnings about side effects.

**What does not change:** `MockSettings` only configures the **Mockito test double**. It does not automatically create a Spring bean, does not inject the mock into the SUT if the SUT calls `new` itself, does not turn a mock into a fake with business state, and does not replace JUnit assertions on the outcome.

## 2. Fundamental Syntax: `mock(Class, withSettings())`

`Mockito.withSettings()` returns a fluent builder-style configuration object:

```java
import org.mockito.Answers;
import org.mockito.MockSettings;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

MockSettings settings = withSettings()
        .name("catalog-pricing-port")
        .defaultAnswer(Answers.RETURNS_DEFAULTS);

PricingPort pricing = mock(PricingPort.class, settings);
```

It can be written concisely:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("catalog-pricing-port")
                .defaultAnswer(Answers.RETURNS_DEFAULTS));
```

Here:

- `PricingPort.class` specifies the type of the test double.
- `withSettings()` begins advanced configuration for a **specific mock**.
- `name(...)` applies a label for display in certain debug/verification messages.
- `defaultAnswer(...)` sets the response policy for invocations without matching stubbing.
- `mock(...)` creates the Mockito mock according to the configured settings.

### `withSettings()` vs. `MockitoSettings`

Do not confuse two similar-looking names:

| Component | Scope | Purpose |
| --- | --- | --- |
| `org.mockito.MockSettings` | **A single mock** created with `mock(Type.class, settings)`. | Name, default answer, stub-only, mock maker, constructor, listeners, etc. |
| `Mockito.withSettings()` | Factory/builder for creating `MockSettings`. | Fluent configuration for one mock. |
| `org.mockito.junit.jupiter.MockitoSettings` | **Test class or test method** using the JUnit 5 extension. | For example `@MockitoSettings(strictness = Strictness.STRICT_STUBS)`. |
| `@Mock(...)` | Mock declared by annotation and initialized by MockitoExtension/session. | Several common options such as name, answer, stub-only. |
| Spring Test `@MockitoBean` | Bean override in Spring's **ApplicationContext** when supported by the version. | Replaces a bean dependency in a Spring test, not just creating a local mock. |

**Remember the rule:** `MockSettings` is not synonymous with `MockitoSettings`. One describes **how to create a mock**, while the other describes the **test session policy** for JUnit + Mockito.

## 3. Choose Configuration from Need, Not from a Feature List

| Testing question | Potentially suitable configuration | When not to use |
| --- | --- | --- |
| "There are three mocks of the same interface in the log, which one failed?" | `name("payment-gateway")`. | When there is only one mock and the field name is already clear. |
| "Does the default response for an unstubbed method make the test confusing?" | `defaultAnswer(...)` with a selective policy. | Do not use complex fallbacks to hide that the test forgot to stub properly. |
| "This mock only supplies data, no need to verify?" | `stubOnly()`. | If the test will use `verify`, a captor, or analyze invocation history on that mock. |
| "Shared fixture causes unused stubs?" | First delete/move stubs; only as a last resort consider narrow lenient. | Do not disable strictness across the entire suite just to make tests green. |
| "Need a fluent method to return the builder itself?" | `RETURNS_SELF`. | Do not use if the method must return a real data type/different result value. |
| "Need to automatically create mocks at nested levels?" | `RETURNS_DEEP_STUBS` in special cases. | Do not use by default; tests easily couple to the implementation call chain. |
| "Need to run real methods with a mock object?" | Spy, `CALLS_REAL_METHODS`, or `useConstructor(...)` depending on the situation. | Do not use to replace DI design and testing a real SUT. |
| "Want to test Java serialization of a mock?" | `serializable()` if genuinely needed. | Do not use to prove production object persistence/serialization. |
| "Need to track invocations for diagnostic purposes?" | Invocation listener or verbose logging. | Do not use as an assertion mechanism replacing `verify`. |

Usually only **one or two settings with a specific reason** are needed. Complexity grows when a mock replaces too much behavior instead of focusing on dependency boundaries.

## 4. `name(...)`: Naming Mocks to Read Failures More Easily

When a test has two gateways of the same type:

```java
Gateway primary = mock(
        Gateway.class,
        withSettings().name("primary-gateway"));

Gateway fallback = mock(
        Gateway.class,
        withSettings().name("fallback-gateway"));
```

A failed verification can include the mock name, helping identify which instance is involved. In a multi-mock environment, giving business-meaningful names is more helpful than `mock1`, `mock2`.

Retrieving metadata about the mock:

```java
String name = mockingDetails(primary)
        .getMockCreationSettings()
        .getMockName()
        .toString();

assertEquals("primary-gateway", name);
```

This requires static imports for `Mockito.mockingDetails` and `Assertions.assertEquals`. This is **a way to inspect configuration**, not something that needs to be placed into every business unit test.

### Mock Name Does Not Affect Behavior

`name("primary-gateway")` does not:

- make dependency injection automatically pick a bean with a matching qualifier;
- change how matchers behave;
- make `verify(primary)` check invocations on `fallback`;
- supply a real business identifier for a request.

It only helps **diagnose the test object**. If the SUT receives the wrong mock instance, fix the test's wiring; renaming does not fix that problem.

## 5. `defaultAnswer(...)`: Deciding Behavior When Unstubbed

This is one of the most easily misunderstood settings.

```java
PricingPort prices = mock(
        PricingPort.class,
        withSettings().defaultAnswer(Answers.RETURNS_DEFAULTS));
```

**A default answer is not stubbing for every case.** It is used when Mockito does not find a matching stubbing for an invocation. A specific, properly declared stub can still return its own value:

```java
when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

### Common Built-in Answers

| `Answers` | Practical meaning | Pitfalls to avoid |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Default policy: zero/false/null and some empty values depending on the type. | Tests can pass by mistake if `0` is a valid business value. |
| `RETURNS_SMART_NULLS` | Attempts to provide diagnostic information when using an unstubbed returned object. | Cannot replace assertions; not guaranteed that every return type gets a smart null. |
| `RETURNS_MOCKS` | Can create mocks for some unstubbed reference values, depending on mockability. | Easily hides forgotten dependency stubbing; not a fake with real data. |
| `RETURNS_DEEP_STUBS` | Allows deep stubbing along a call chain such as `api.user().profile().name()`. | Very easily ties the test to implementation topology. |
| `RETURNS_SELF` | For methods returning a compatible type, attempts to return the mock itself to support fluent APIs. | Do not apply indiscriminately to methods that must create new business objects. |
| `CALLS_REAL_METHODS` | Uses the real method when possible instead of returning the mock default. | Real logic can hit I/O or uninitialized state. |

**There is no "best" answer for every mock.** Simple ports should use `RETURNS_DEFAULTS` with explicit stubbing; builders may need `RETURNS_SELF`; legacy partial mocks are a special case.

### Default Responses Can Distort Test Conclusions

Suppose a service calculates fees using `int discountPercent`:

```java
interface DiscountPort {
    int percentFor(String tier);
}
```

If you forget to stub:

```java
DiscountPort discounts = mock(DiscountPort.class);

int percent = discounts.percentFor("VIP"); // May be 0.
assertTrue(percent >= 0);
```

A test checking `percent >= 0` still passes even with no setup proving the VIP tier has the right rate. A better approach:

```java
when(discounts.percentFor("VIP")).thenReturn(15);

Receipt receipt = sut.checkout(vipRequest);

assertEquals(new BigDecimal("170.00"), receipt.total());
```

In the second example, `Receipt` and the SUT are hypothetical application types; what matters is that **the result actually computed by the SUT** must depend on the stubbed response. Do not use a default answer to avoid defining the necessary test data.

## 6. `RETURNS_SMART_NULLS`: Detecting Stubbing Gaps More Easily

`Answers.RETURNS_SMART_NULLS` attempts to provide default values that help explain calls missing stubbing. When a method returns a mockable reference type, a smart null can lead to an error message tied to the original invocation rather than an obscure `NullPointerException`.

```java
CustomerDirectory directory = mock(
        CustomerDirectory.class,
        withSettings()
                .name("customer-directory")
                .defaultAnswer(Answers.RETURNS_SMART_NULLS));
```

Example interface:

```java
interface CustomerDirectory {
    Customer findById(String customerId);
}

interface Customer {
    String displayName();
}
```

If the SUT calls `directory.findById("C-10")` without the test stubbing it, and then dereferences `customer.displayName()`, smart null **may** help report which invocation lacked configuration. However:

- For unmockable types or cases where Mockito chooses another response, it can still return `null`.
- Smart null does not turn a nonexistent customer into valid data.
- The SUT still needs a policy for handling `not found` according to its contract.
- Do not assert the **exact wording** of a SmartNull message because diagnostic messages can change across versions.

Distinguish between **using smart-null to find setup mistakes** and **testing the customer-not-found branch**. For the not-found branch, stub `findById("C-10")` to return `null` or `Optional.empty()` per the actual API, then assert that the SUT handles it properly.

## 7. `RETURNS_DEEP_STUBS`: Convenient, but Easily Locks In Details

A multi-level declaration example:

```java
interface AccountApi {
    CurrentAccount current();
}

interface CurrentAccount {
    Preferences preferences();
}

interface Preferences {
    String currency();
}
```

Deep stubs configuration:

```java
AccountApi api = mock(
        AccountApi.class,
        withSettings().defaultAnswer(Answers.RETURNS_DEEP_STUBS));

when(api.current().preferences().currency())
        .thenReturn("VND");

assertEquals("VND", api.current().preferences().currency());
```

The syntax is short, but carries two major risks:

1. The test is coupled to the chain `current().preferences().currency()`. If the SUT switches to receiving an injected `CurrencyPolicy` directly or changes how it looks up preferences, the test can break even though business behavior remains correct.
2. Nested mocks created by Mockito are not a meaningful state model. A passing chain does not prove data was persisted or processed correctly through a fake repository.

### A Clearer Alternative

```java
Preferences preferences = mock(Preferences.class);
CurrentAccount current = mock(CurrentAccount.class);
AccountApi api = mock(AccountApi.class);

when(api.current()).thenReturn(current);
when(current.preferences()).thenReturn(preferences);
when(preferences.currency()).thenReturn("VND");
```

It is longer, but the test clearly shows each dependency and can replace a layer with real immutable data when needed.

**Recommendation:** only consider deep stubs for APIs with chains that are hard to split immediately, and keep verification at the important "leaf" if required. If you have permission to modify production code, prefer DI design or a flatter adapter.

## 8. `RETURNS_SELF` for Fluent Builders

Suppose a builder has methods returning the same interface:

```java
interface EmailBuilder {
    EmailBuilder recipient(String address);
    EmailBuilder subject(String value);
    EmailMessage build();
}

record EmailMessage(String address, String subject) { }
```

The test needs to use the builder through a collaborator and wants fluent steps to keep returning the same object:

```java
EmailBuilder builder = mock(
        EmailBuilder.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF));

EmailMessage message = new EmailMessage(
        "buyer@example.test", "Order ready");

when(builder.build()).thenReturn(message);

EmailMessage result = builder
        .recipient("buyer@example.test")
        .subject("Order ready")
        .build();

assertEquals(message, result);
```

`RETURNS_SELF` allows methods returning a compatible type to continue chaining on the **same mock**. It **does not automatically assemble recipient/subject values into the message**; `build()` must still be stubbed or have real behavior by design.

If you need to prove the builder constructs data correctly, the better approach is usually to **use the real builder** and assert on `EmailMessage`. `RETURNS_SELF` fits when the builder is a dependent interaction port and the test only needs it not to break mid-chain.

## 9. `stubOnly()`: Supply Responses Only, No Verification Needed

When a mock's sole role is returning data to the SUT, Mockito supports creating a **stub-only mock**:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("price-stub")
                .stubOnly());

when(pricing.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

With `stubOnly()`:

- The mock can still be configured to return data or throw exceptions.
- Invocation history is not kept for verification as in a regular mock.
- **You cannot use `verify(pricing)` normally** on a stub-only mock; Mockito will report that verification is not supported.
- Do not expect `ArgumentCaptor` to capture on a stub-only mock, because captors paired with `verify` require invocation details.
- Use it only when the goal is to **assert the SUT's output** and you do not need to verify interactions with that collaborator.

This clarifies the meaning of test doubles: a **stub** prepares data, and a **mock** checks interactions. They can share Mockito's API, but a stub-only configuration deliberately restricts verification capability.

### When Not to Enable `stubOnly()`

If the requirement says "must look up the price for the exact SKU" and you want:

```java
verify(pricing).unitPrice("BOOK");
```

then **do not choose stub-only** for `pricing`. Use a regular mock and verify what matters. Adding `stubOnly()` is not a way to automatically improve test quality; it only makes sense when interaction history is unnecessary.

## 10. Complete Example: `MockSettings` in a Checkout Unit Test

The following Java 17+ example tests a **real SUT** handling checkout. `PricingPort` provides the unit price; `PaymentPort` receives the charge request; `EventPort` receives the success event. The test uses settings **by purpose**:

- `name(...)` to name the ports.
- `defaultAnswer(Answers.RETURNS_DEFAULTS)` to state the standard mock policy explicitly.
- `stubOnly()` for a scenario that only needs a response from pricing.
- `mockingDetails(...)` to inspect the configured name for metadata illustration.
- `verify(...)`, `ArgumentCaptor`, and `verifyNoInteractions(...)` on the critical ports.

The code is a **single standalone test file**, using JUnit Jupiter, Mockito 5, and Java 17:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Answers;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutMockSettingsTest {

    interface PricingPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface EventPort {
        void publish(PaymentCaptured event);
    }

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record PaymentCaptured(
            String orderId,
            String paymentId,
            BigDecimal total) { }

    record CheckoutReceipt(
            String orderId,
            String paymentId,
            BigDecimal total) { }

    static final class PaymentRejectedException
            extends RuntimeException {
        PaymentRejectedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final PricingPort pricing;
        private final PaymentPort payment;
        private final EventPort events;

        CheckoutService(
                PricingPort pricing,
                PaymentPort payment,
                EventPort events) {
            this.pricing = Objects.requireNonNull(pricing);
            this.payment = Objects.requireNonNull(payment);
            this.events = Objects.requireNonNull(events);
        }

        CheckoutReceipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout request");
            }

            BigDecimal unit = pricing.unitPrice(request.sku());

            if (unit == null || unit.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unit
                    .multiply(BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total);

            String paymentId = payment.charge(charge);

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            events.publish(new PaymentCaptured(
                    request.orderId(), paymentId, total));

            return new CheckoutReceipt(
                    request.orderId(), paymentId, total);
        }
    }

    // Fixture factory: isolate mocks per test so mutable
    // stubbing/invocations are not shared across test cases.
    record Fixture(
            PricingPort pricing,
            PaymentPort payment,
            EventPort events,
            CheckoutService sut) { }

    static Fixture fixture() {
        PricingPort pricing = mock(
                PricingPort.class,
                withSettings()
                        .name("catalog-pricing-port")
                        .defaultAnswer(Answers.RETURNS_DEFAULTS));

        PaymentPort payment = mock(
                PaymentPort.class,
                withSettings().name("payment-gateway"));

        EventPort events = mock(
                EventPort.class,
                withSettings().name("event-publisher"));

        CheckoutService sut = new CheckoutService(
                pricing, payment, events);

        return new Fixture(pricing, payment, events, sut);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-81", "BOOK", 2);
    }

    @Test
    void mock_co_ten_va_assert_ket_qua_checkout_that() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(f.payment().charge(any(ChargeRequest.class)))
                .thenReturn("PAY-81");

        // Act: run real validation, multiplication, and orchestration.
        CheckoutReceipt actual =
                f.sut().checkout(validRequest());

        assertAll("checkout result",
                () -> assertEquals("ORD-81", actual.orderId()),
                () -> assertEquals("PAY-81", actual.paymentId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total())
        );

        // Captor only on a mock that records regular invocations.
        ArgumentCaptor<ChargeRequest> chargeCaptor =
                ArgumentCaptor.forClass(ChargeRequest.class);

        verify(f.payment()).charge(chargeCaptor.capture());

        assertEquals(
                new ChargeRequest(
                        "ORD-81", new BigDecimal("250.00")),
                chargeCaptor.getValue());

        verify(f.events()).publish(new PaymentCaptured(
                "ORD-81", "PAY-81",
                new BigDecimal("250.00")));

        // Metadata illustration; no need to assert this in every test.
        assertEquals(
                "catalog-pricing-port",
                mockingDetails(f.pricing())
                        .getMockCreationSettings()
                        .getMockName().toString());
    }

    @Test
    void stub_only_cho_pricing_nhung_verify_cong_payment() {
        PricingPort pricing = mock(
                PricingPort.class,
                withSettings()
                        .name("pricing-stub-only")
                        .stubOnly());

        PaymentPort payment = mock(PaymentPort.class);
        EventPort events = mock(EventPort.class);

        CheckoutService sut =
                new CheckoutService(pricing, payment, events);

        when(pricing.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00"))))
                .thenReturn("PAY-81");

        CheckoutReceipt actual = sut.checkout(validRequest());

        assertAll("stub-only data used by SUT",
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals("PAY-81", actual.paymentId())
        );

        // Do not call verify(pricing) or captor(pricing):
        // stubOnly does not record invocations for verification.
        verify(payment).charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00")));

        verify(events).publish(new PaymentCaptured(
                "ORD-81", "PAY-81",
                new BigDecimal("250.00")));
    }

    @Test
    void thieu_stub_gia_khong_duoc_thanh_toan() {
        Fixture f = fixture();

        // Pricing not stubbed: default answer returns null for BigDecimal.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> f.sut().checkout(validRequest()));

        assertEquals(
                "invalid catalog price", error.getMessage());

        verify(f.pricing()).unitPrice("BOOK");
        verifyNoInteractions(f.payment(), f.events());
    }

    @Test
    void du_lieu_sai_dung_truoc_tat_ca_mock() {
        Fixture f = fixture();

        CheckoutRequest invalid =
                new CheckoutRequest("ORD-81", "BOOK", 0);

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> f.sut().checkout(invalid));

        assertEquals(
                "invalid checkout request", error.getMessage());

        verifyNoInteractions(
                f.pricing(), f.payment(), f.events());
    }

    @Test
    void gateway_tu_choi_khong_phat_event_thanh_cong() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        PaymentRejectedException rejected =
                new PaymentRejectedException("declined");

        when(f.payment().charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00"))))
                .thenThrow(rejected);

        PaymentRejectedException actual = assertThrows(
                PaymentRejectedException.class,
                () -> f.sut().checkout(validRequest()));

        assertSame(rejected, actual);

        verify(f.payment()).charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00")));

        verifyNoInteractions(f.events());
    }

    @Test
    void gateway_tra_payment_id_rong_khong_phat_event() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // PaymentPort is a mock, and missing a stub could also return null;
        // here null is explicitly declared to state the scenario clearly.
        when(f.payment().charge(any(ChargeRequest.class)))
                .thenReturn(null);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> f.sut().checkout(validRequest()));

        assertEquals(
                "missing payment reference", failure.getMessage());

        verifyNoInteractions(f.events());
    }
}
```

### What Does Each Scenario Test?

| Scenario | Meaningful settings | Assertions / verification |
| --- | --- | --- |
| Successful checkout | Named mocks; standard default answer. | Real total `250.00`, exact charge request and event. |
| Pricing is stub-only | `stubOnly()` on `PricingPort`. | Assert total; verify payment/event, **do not verify pricing**. |
| Forgot to stub price | `RETURNS_DEFAULTS` provides `null` for `BigDecimal`. | SUT rejects invalid price, no charge/event. |
| Invalid input | No stubbing. | Validation happens before any dependency. |
| Payment rejected | Mock gateway intentionally throws exception. | SUT propagates failure, no success event published. |
| Payment returns blank reference | Stubs `null` to simulate error response. | SUT does not publish event when transaction ID is missing. |

**Specifically:** the example above does not try to test "whether Mockito sets the name properly" instead of business logic; metadata is only checked in one small assertion for illustration. The core remains **the real SUT returning the right result and emitting the right effects**.

### Why Not Use a Spy for `CheckoutService`?

Because `CheckoutService.checkout(...)` itself contains the logic under test. A spy can make tests care too much about internal methods or produce partial behavior. Here, creating a real SUT with injected ports is clearer. If you need to isolate another dependency, mock that port, not the method being tested.

## 11. Custom `Answer` as Default Response: Useful, but Requires Discipline

Mockito lets you pass a custom `Answer<?>` to `defaultAnswer(...)`. This is helpful if a test interface has a single method where **every undeclared call must fail immediately**, instead of silently returning `null`.

Example of a single-method `PricingPort`:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("fail-fast-pricing")
                .defaultAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);

                    throw new AssertionError(
                            "Missing price setup for SKU: " + sku);
                }));
```

If the SUT calls `unitPrice("UNKNOWN")`, the message tells you which SKU is missing setup. This is a **test fixture policy**, not a requirement that every application throw `AssertionError` when a price does not exist.

### A Very Important Trap: `when(...)` Can Trigger the Default Answer

Do not define a stub on a fail-fast mock using:

```java
// May fail immediately during ARRANGE:
// when(pricing.unitPrice("BOOK"))
//         .thenReturn(new BigDecimal("125.00"));
```

Reason: Java evaluates `pricing.unitPrice("BOOK")` **before calling `when(...)`**. If the default answer throws an exception, stubbing never reaches `thenReturn(...)`.

Use the `doReturn` form:

```java
doReturn(new BigDecimal("125.00"))
        .when(pricing).unitPrice("BOOK");
```

This form declares the response **without calling the mock's method as an argument to `when(...)`**. This is one of the cases where advanced configuration directly affects **how stubbing is written**.

### When Is a Custom Default Answer a Bad Idea?

- It contains the price/tax calculation algorithm that the test is supposed to verify on the SUT.
- It holds a large map and complex state machine equivalent to a production service.
- It interacts with the network or database itself.
- It throws exceptions even for utility methods on the mock called by test/framework code (for example, when a generic answer design lacks method differentiation).
- It is used to hide a design lacking dependency injection.

If the test requires substantial consistent state, consider a **fake implementing the interface**. If only a few input-output pairs are needed, standard `when(...).thenReturn(...)` stubbing is usually clearest.

## 12. `lenient()` and `strictness(...)`: Adjust at the Smallest Scope

Mockito strict stubbing helps detect:

1. **Unused stubbing:** the test declares a stub, but the execution path does not use it.
2. **Potential argument mismatch:** the SUT calls the same method with arguments that appear to differ from the stub expectation, when Mockito recognizes the situation.

With JUnit 5:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutTest {
    @Mock PricingPort pricing;
}
```

This is a **test session** policy. You need to import `org.mockito.junit.jupiter.MockitoSettings` and `org.mockito.quality.Strictness`.

At the level of a single stubbing:

```java
lenient().when(pricing.unitPrice("LEGACY"))
        .thenReturn(new BigDecimal("10.00"));
```

At the mock level, depending on the Mockito version:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("legacy-fixture")
                .strictness(Strictness.LENIENT));
```

Some older codebases may show:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings().lenient());
```

`MockSettings.lenient()` is a historical API and may be marked deprecated in newer Mockito versions; when using modern Mockito, prefer `strictness(Strictness.LENIENT)` for the mock if you truly must relax an entire mock, or better yet, **`lenient()` for a single stub**.

### Order of Priority for Resolving Strictness

1. **Remove unused stubs** from the test.
2. **Move stubs from `@BeforeEach` into the tests that actually need them**.
3. **Fix data/matchers** to match the arguments the SUT is supposed to send.
4. **Use `doReturn`/`willReturn`** if declaring multiple responses for the same method causes a later `when` to be confused with an invocation.
5. **Only then consider lenient**, and document why the legacy fixture has a stub unused in certain scenarios.

Do not apply:

```java
@MockitoSettings(strictness = Strictness.LENIENT)
```

across the entire class just because one shared stub causes a warning. Doing so weakens the value of strict stubbing for other tests and can hide argument misuse or missed real behavior.

### `LENIENT` Does Not Cure Every Mockito Error

It does not:

- turn an ordinary mock into a Mockito spy;
- automatically inject a Mockito mock into a Spring context;
- fix `NotAMockException` when you `verify` a Spring AOP proxy;
- make `verify(stubOnlyMock)` supported;
- fix mock creation errors for final classes when the mock maker does not support it;
- turn default return data into a valid business contract.

When you see an error, determine whether it is a **stubbing strictness error**, **mock creation error**, **wiring error**, or **business assertion error** before adjusting settings.

## 13. `extraInterfaces(...)`: Using One Object Under Multiple Interfaces

Some legacy APIs require the same instance to serve as the primary service while also providing a secondary interface:

```java
interface Gateway {
    String send(String payload);
}

interface DiagnosticView {
    String diagnosticId();
}
```

Mockito can create a mock implementing an additional interface:

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().extraInterfaces(DiagnosticView.class));

assertTrue(gateway instanceof DiagnosticView);

DiagnosticView diagnostics =
        (DiagnosticView) gateway;

when(diagnostics.diagnosticId()).thenReturn("DIAG-1");
```

Points to note:

- The created object is still **a single mock**, though it can be viewed through multiple interfaces.
- You do not need to create two mocks and assume they share state.
- You must cast to the additional interface when using it outside the primary declared type.
- `extraInterfaces` **does not alter production implementations**; it only shapes the test double.

### When Not to Use It?

If requiring one object to implement two interfaces stems from a confusing API design, it may be better to split the interface or build a clearer adapter. Do not add extra interfaces to a mock just to pass a runtime type check when the SUT should really receive a dependency with a smaller contract.

## 14. `serializable()`: Serializable Mock, Not a Production Persistence Test

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().serializable());
```

Depending on the mock type, mock maker, fields, and related stubbing, Mockito can provide a mock that supports Java serialization. However:

- `serializable()` does not mean every mocked object or stub value will serialize successfully.
- It does not prove production DTOs have a stable schema.
- It does not prove data survives restarts or is stored properly by a database.
- Serialization across classloaders, JVM versions, or library versions has its own constraints.

If the goal is to test a JSON API, use real DTOs and a real JSON serializer in an appropriate test. If the goal is persistence, use repository/DB integration tests. `serializable()` is only reasonable when an **infrastructure test itself** needs a mock compatible with Java serialization.

## 15. `useConstructor(...)`: Mock Needing to Run the Real Constructor

In some legacy cases, a class has state that must be initialized via its constructor before a real method can run. Mockito supports constructor selection in `MockSettings`:

```java
static class LegacyCounter {
    private final int start;

    LegacyCounter(int start) {
        this.start = start;
    }

    int initialValue() {
        return start;
    }
}

LegacyCounter counter = mock(
        LegacyCounter.class,
        withSettings()
                .useConstructor(7)
                .defaultAnswer(Answers.CALLS_REAL_METHODS));

assertEquals(7, counter.initialValue());
```

The example illustrates **requesting the real constructor to execute** and allowing `initialValue()` to run real logic on the mock instance instead of just returning a default.

### Why Be Cautious?

A production constructor may:

- open a socket or database connection;
- read files or environment variables;
- register static/global state;
- spawn threads;
- emit events;
- call overridable methods during initialization.

When using `useConstructor(...)`, a test can trigger **real side effects** right in setup. If the goal is merely to test `CheckoutService` using a client, a clearer solution is to **inject the client's interface** and create a normal interface mock.

### How `useConstructor` Differs from Spy

- `useConstructor(...)` controls how the mock is created and which constructor is called; it can be combined with `CALLS_REAL_METHODS`.
- `spy(realObject)` works from an already created object. A Mockito spy typically relies on state copied from the original object, rather than always live-delegating to the exact original instance.
- Both can execute real code and therefore require care regarding side effects.

If you are testing the business logic of a class, it is usually best to **use the real object** with mock/fake dependencies rather than mocking the class itself and enabling `CALLS_REAL_METHODS`.

## 16. `spiedInstance(...)` and Partial Mocks

Mockito can create a spy with the familiar syntax:

```java
LegacyCounter real = new LegacyCounter(7);
LegacyCounter partial = spy(real);
```

`MockSettings.spiedInstance(...)` is intended for advanced spy configuration cases, though code is usually easier to read with `spy(real)` when no other special options are needed.

### The Trap of `when(spy.method())`

With a spy or a mock calling real methods, the syntax:

```java
// May execute the real method WHILE setting up stubbing:
// when(partial.initialValue()).thenReturn(10);
```

can execute the real method before Mockito finishes stubbing. If the method accesses the network, database, or invalid state, test setup fails.

Use:

```java
doReturn(10).when(partial).initialValue();
```

when you want to stub without invoking the real method during Arrange.

**Rule:** partial mocking is a tool for legacy code or characterization tests with a clear reason. It should not be the first choice in place of dependency injection.

## 17. Mock Makers and Configuration by JVM Capabilities

Mockito has multiple mock generation mechanisms (*mock makers*). In environments supporting Mockito 5, the inline mock maker is typically the default, though a project may choose another configuration or run on a JVM with restricted instrumentation.

`MockSettings` in supported Mockito versions can also select a mock maker **for a specific mock**, for example via `mockMaker(...)`. Options such as inline, subclass, or proxy mock makers have different limits:

| Mock maker approach | Typically suitable for | Important limitations |
| --- | --- | --- |
| Inline | Needing to mock final classes/final methods or advanced capabilities in supported JVMs. | Depends on instrumentation/agent and runtime environment. |
| Subclass | Mocking via subclassing, usually straightforward for non-final classes/interfaces. | Cannot mock final classes or final methods in the same way. |
| Proxy | Interface mocking based on JDK proxies in supported environments. | Not a tool for mocking arbitrary concrete classes. |

This is a **foundational technical choice**, not a tuning knob to fix tests with wrong results. If the environment reports a mock maker error:

1. Check the **Mockito version** and corresponding dependencies.
2. Check the JDK version and agent/instrumentation environment.
3. Check whether the target class is final/sealed/native or has unsupported characteristics.
4. Consider mocking an **interface** instead of a concrete class with heavy infrastructure.
5. Do not switch the entire suite to a different mock maker just to fix one test without understanding the impact.

Do not confuse `MockSettings.mockMaker(...)` with **MockedStatic** or **MockedConstruction**: the latter two are scoped mechanisms for intercepting static/constructor calls with their own lifecycle and are not automatically enabled by changing an object's mock maker.

## 18. Invocation Listeners, Logging, and Diagnostic Settings

Mockito has advanced hooks for observing invocations, such as:

- `invocationListeners(...)`: receive notifications when invocations occur per the listener mechanism.
- `stubbingLookupListeners(...)`: for diagnosing stubbing lookup.
- `verificationStartedListeners(...)`: hooks for tools observing verification.
- `verboseLogging()`: increases log output when the mock is called, in supported versions.

These APIs are usually meant for **testing tools, frameworks, or difficult investigations**, not as default configuration for every unit test.

### Listeners Are Not Business Assertions

Suppose the requirement is "when charge succeeds, publish an event":

```java
verify(events).publish(new PaymentCaptured(
        "ORD-81", "PAY-81",
        new BigDecimal("250.00")));
```

already expresses the contract directly. Adding a listener to record every invocation of `events` and manually counting calls in a secondary list usually creates unnecessary complexity.

If there is a need for **test-suite instrumentation**, a listener can be helpful to report deeper details. However, you must handle:

- the listener registration scope;
- sensitive data that may appear in arguments;
- invocations occurring during setup/stubbing;
- overhead and thread-safety;
- lifecycle when tests run in parallel.

### Excessive Logging Can Expose Fixture Data

With `verboseLogging()`, method arguments such as emails, tokens, and payment details can enter logs. In tests, use dummy fixtures, control log levels, and never log real secrets. Increasing logging is a diagnostic technique, **not something that makes a mock behave more accurately**.

## 19. What Can Be Declared with `@Mock` Instead of `withSettings()`?

When using `MockitoExtension`, several common settings can be written directly on the annotation:

```java
@ExtendWith(MockitoExtension.class)
class SampleTest {

    @Mock(name = "catalog")
    PricingPort pricing;

    @Mock(answer = Answers.RETURNS_SMART_NULLS)
    CustomerDirectory customers;

    @Mock(stubOnly = true)
    FeatureFlags flags;
}
```

`FeatureFlags` is a hypothetical interface, such as `boolean enabled(String key)`. This snippet illustrates **how to declare**, not a complete SUT.

Use `@Mock` when:

- The mock is a fixed field on the test.
- Annotation settings are expressive enough.
- `MockitoExtension` already manages the lifecycle.

Use `mock(Type.class, withSettings()...)` when:

- Each test needs to create a **different configuration**.
- You need to create mocks dynamically in a test fixture or factory.
- You need to combine multiple settings that the annotation does not expose or makes awkward.
- You want to state the name/answer/stub-only explicitly right at object creation.

Do not simultaneously declare `@Mock PricingPort pricing` and another `pricing` mock created via `withSettings()` and lose track of which mock was injected into the SUT. **A dependency must have the exact reference used by the SUT**; verification on an uninjected mock says nothing about the SUT.

## 20. Distinguishing Per-Mock Settings from Per-Test Strictness

The scopes can be illustrated as follows:

```mermaid
flowchart TD
    A[JUnit Jupiter test] --> B[MockitoExtension / MockitoSession]
    B --> C[Test session strictness]
    C --> D[Mock A: PricingPort]
    C --> E[Mock B: PaymentPort]
    C --> F[Mock C: EventPort]
    D --> G[MockSettings: name / defaultAnswer / stubOnly]
    E --> H[MockSettings: name / defaultAnswer]
    F --> I[MockSettings: name / defaultAnswer]
    C --> J[Stubbing check rules at end of test]
    J --> K[Unused stub / potential mismatch when detected]
```

When you see `PotentialStubbingProblem` or `UnnecessaryStubbingException`, ask:

1. **Is the SUT using the right mock?** The test might have created mock A while the SUT received injected mock B.
2. **Was a stub given the wrong argument?** For example, `"vip"` differs from `"VIP"`.
3. **Is there an extra stub in `@BeforeEach`?**
4. **Are there multiple `when(...)` calls for the same method with different arguments?** Consider `doReturn`.
5. **Does the mock have `stubOnly()`?** Later verification may not be supported.
6. **Is there a custom default answer?** `when(mock.method())` during Arrange may invoke it.
7. **Is the test relaxing strictness across the whole class to hide a specific bug?**

Only change a setting when the actual cause is **mock configuration**. If the SUT sends the wrong request or skips business logic, fix the SUT and assertions; settings are not the answer.

## 21. From Goal to Configuration: Selection Scenarios

### Scenario A — Check a Calculation Without Caring How Many Times Data Is Fetched

**Goal:** price from dependency must be `125.00`; SUT computes two items as `250.00`.

```java
PricingPort prices = mock(
        PricingPort.class,
        withSettings().stubOnly());

when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

// Assert SUT result; DO NOT verify on prices.
```

Good when unit price is a **mocked input** and the price-lookup interaction is not a critical contract.

### Scenario B — Must Send the Exact Payment Request

**Goal:** cannot charge the wrong amount or order ID.

```java
PaymentPort payment = mock(
        PaymentPort.class,
        withSettings().name("payment-gateway"));

// After SUT runs:
verify(payment).charge(new ChargeRequest(
        "ORD-81", new BigDecimal("250.00")));
```

Do not use `stubOnly()` on payment because invocation history is required for verification.

### Scenario C — Debug a Dependency with a Complex API

**Goal:** know which invocation has not been stubbed.

```java
CustomerDirectory directory = mock(
        CustomerDirectory.class,
        withSettings()
                .name("customer-directory")
                .defaultAnswer(Answers.RETURNS_SMART_NULLS));
```

This is a **diagnostic** tool; it does not mean every business branch should rely on smart-null.

### Scenario D — Builder with a Long Chain

**Goal:** mock builder does not stop early when methods return the builder itself.

```java
EmailBuilder builder = mock(
        EmailBuilder.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF));
```

If message-building logic is what needs testing, a **real builder** is usually better.

### Scenario E — Legacy Test with Shared Stubs

**Goal:** a legacy fixture that cannot be split immediately.

```java
lenient().when(pricing.unitPrice("LEGACY"))
        .thenReturn(new BigDecimal("10.00"));
```

Choose only when there is a clear reason, and prioritize cleaning up the fixture to remove lenient later.

### Scenario F — Run Part of the Real Methods

**Goal:** characterization test for an old class that is hard to refactor.

```java
LegacyCounter counter = mock(
        LegacyCounter.class,
        withSettings()
                .useConstructor(7)
                .defaultAnswer(Answers.CALLS_REAL_METHODS));
```

Use carefully; real constructors/methods can cause side effects outside the test.

## 22. Traps When Mixing Spies, Deep Stubs, and Strict Stubbing

Some issues arise not from one wrong setting, but from **combining too many settings**:

- Spy/`CALLS_REAL_METHODS` can run real methods during `when(...)` stubbing.
- Deep stubs create multiple nested mocks; tests struggle to know **which instance** was verified.
- Lenient mocks can mask unused/mismatch signals.
- `stubOnly()` deliberately omits invocation history; you cannot tack on verification on that mock and expect it to work.
- Custom default answers may return new mocks for unstubbed calls, inadvertently making tests **fail to notice a dependency missing data**.
- `extraInterfaces` and special mock makers can depend on runtime capabilities.
- Verbose logging/listeners can produce noisy output or events beyond what the test needs to assert.

**Design recommendation:** a mock should only provide data or observe boundaries. If a test needs to combine `RETURNS_DEEP_STUBS`, `CALLS_REAL_METHODS`, multiple `Answer`s, `lenient`, and listeners just to get through a business method, that is usually a signal that **dependencies are too tightly coupled**. Consider smaller interfaces, factories, adapters, or fakes with transparent state.

## 23. When Settings Are Not Enough and Architecture Must Change

### SUT Creates Its Own Dependency with `new`

```java
class CheckoutService {
    Receipt checkout() {
        Gateway gateway = new HttpGateway();
        // ...
        return null;
    }
}
```

If the test creates:

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().name("fake-gateway"));
```

the SUT **will not automatically use** that mock because it instantiated `HttpGateway` itself. No setting on a local mock makes Java `new` inside the SUT switch references.

A better approach:

```java
class CheckoutService {
    private final Gateway gateway;

    CheckoutService(Gateway gateway) {
        this.gateway = gateway;
    }
}
```

Then instantiate the **real SUT** with the mocked gateway injected. Construction mocking can be a temporary option for hard-to-edit legacy code, but should not replace DI when refactoring is possible.

### SUT Calls Global Static Helpers

`MockSettings` for one object does not intercept `LegacyUtils.calculate(...)`. If a test needs to control a static call, consider an adapter/factory; `MockedStatic` is a separate tool with its own scope and lifecycle.

### SUT Runs on Another Thread

Mock settings do not synchronize `CompletableFuture` or executors. If `verify` runs before the worker finishes, the test can still be flaky. Inject an `Executor`/scheduler or await future completion with a timeout; do not use `lenient` or `verboseLogging` to fix races.

### Spring AOP Proxy

A regular Spring proxy does not become a Mockito mock just because of `@Autowired`. `verify(proxy)` can throw `NotAMockException`. Verify the **right mock dependency** or identify the appropriate spy target rather than using `withSettings()` as a substitute for Spring bean setup.

## 24. Diagnosing Errors by Symptom

| Symptom | Cause worth checking | How to fix |
| --- | --- | --- |
| `NotAMockException` on `verify(bean)` | Bean is a real object or Spring AOP proxy, not a Mockito mock. | Verify the right mock; test at the right layer. |
| `CannotVerifyStubOnlyMock` or similar message | Mock was created with `stubOnly()`. | Remove stub-only if verification is truly needed; otherwise assert SUT output. |
| `UnnecessaryStubbingException` | Test has an unused stub, often from overly broad setup. | Remove/move the stub; do not enable lenient broadly. |
| `PotentialStubbingProblem` | Invocation arguments differ from a stub on the same method under appropriate strictness. | Compare inputs, matchers, overloads, `doReturn` across branches. |
| `NullPointerException` from SUT after mock call | Method is unstubbed or returns `null` via default answer. | Stub proper data or guard the SUT per contract. |
| `AssertionError` right in Arrange | Custom default answer throws when `when(mock.method())` is evaluated. | Use `doReturn` or change the setup approach. |
| Mock of final class cannot be created | Mock maker/JVM does not support the case. | Check runtime, mock maker, or extract an interface. |
| Invocations missing on test verify | Verifying a different mock, using `stubOnly()`, or async task has not run yet. | Check references, lifecycle, and timing. |
| Deep chain stubbing too long | Nested mocks and coupling to the call chain. | Extract a seam/dependency or use a fake. |
| Spy calls network during Arrange | `when(spy.method())` runs the real method. | `doReturn/doThrow`, and avoid spying infrastructure when possible. |

Do not fix every error with `defaultAnswer(RETURNS_MOCKS)`, `lenient()`, or `verboseLogging()`. These settings can change the symptom without fixing the root cause.

## 25. A Safe Workflow for Choosing `MockSettings`

```mermaid
flowchart TD
    A[Test needs a dependency mock] --> B{Only need to stub data?}
    B -->|Yes| C{Need to verify invocations on that mock?}
    C -->|No| D[Consider stubOnly]
    C -->|Yes| E[Ordinary mock]
    B -->|No| E
    D --> F{Issues when unstubbed?}
    E --> F
    F -->|Yes| G[Prefer stubbing right data, then consider defaultAnswer]
    F -->|No| H{Special options needed?}
    G --> H
    H -->|Name for debugging| I[name]
    H -->|Fluent builder| J[RETURNS_SELF]
    H -->|Legacy real methods| K[Spy/useConstructor, watch side effects]
    H -->|No| L[Keep configuration minimal]
    I --> M[Call real SUT, assert results]
    J --> M
    K --> M
    L --> M
    M --> N[Verify contract-level interactions]
    N --> O[Diagnose strictness without relaxing unnecessarily]
```

### Goals of the Flowchart

- Do not start with `withSettings().lenient()`.
- Do not pick deep stubs just because a chain is long.
- Do not use stub-only if you will verify.
- Do not pick a partial mock if you can actually construct the real SUT with fake/mock dependencies.
- Do not forget to test the **business outcome** after configuring the mock.

## 26. Code Review Checklist

1. **Does the configuration have a clear business or diagnostic reason?**
2. **Are you mocking dependencies rather than mocking the SUT itself?**
3. **If only data is needed**, is a plain `mock()` sufficient, or does `stubOnly()` provide real benefit?
4. **If verification is needed**, does the mock record invocations and is that exact reference injected into the SUT?
5. **Does `name(...)` reflect its role** rather than a generic name?
6. **Does `defaultAnswer(...)` mask missing stubs or return invalid fake data?**
7. **If using smart-null**, is it understood that not every reference type is guaranteed to be mocked?
8. **If using deep stubs**, can it be replaced with a smaller interface or explicit mocks?
9. **If using `RETURNS_SELF`**, does the builder have compatible return types for chaining?
10. **If using a custom `Answer`**, are side effects or business algorithms being copied into the test?
11. **If the default answer can throw**, is `doReturn` used when declaring stubs?
12. **If using `stubOnly()`**, are `verify`/captors accidentally called on that mock?
13. **If lenient is present**, can the unused stub be removed or moved to a dedicated test?
14. **Are per-mock `MockSettings` and JUnit 5 `@MockitoSettings` clearly distinguished?**
15. **If using a spy/real constructor**, are there hard-to-control side effects?
16. **If using a special mock maker**, do the dependencies and JVM support it?
17. **If enabling verbose logging/listeners**, is sensitive data being written out?
18. **If the test needs Spring AOP/static/async**, is the right tool used instead of futilely tweaking mock settings?
19. **Are assertions on the real SUT's result present**, or does the test merely prove Mockito returns what was stubbed?
20. **Is verification minimal and contract-driven**, avoiding locking down helpers or unnecessary ordering?

## 27. Self-Check Questions

**1. How do `MockSettings` and `@MockitoSettings` differ?**  
`MockSettings` describes how to create **one Mockito mock**, such as its name, default answer, or stub-only mode. `@MockitoSettings` configures MockitoExtension policies at the **test/class level**, typically strictness.

**2. When is `name("payment-gateway")` useful?**  
When there are multiple mocks or error messages make it hard to identify which object is involved. It only improves diagnostics; it does not change references or how DI works.

**3. In what scenario can `RETURNS_DEFAULTS` cause a test to pass mistakenly?**  
When a method returning a primitive such as `int` defaults to `0`, and `0` is still a valid value that lets an overly broad assertion pass. Stub data intentionally and assert SUT outcomes.

**4. Does `RETURNS_SMART_NULLS` automatically create real return objects for everything?**  
No. It is a diagnostic strategy for certain unstubbed values, depending on mockable types; it is neither a business data factory nor a guarantee that every return type is non-null.

**5. Why can `RETURNS_DEEP_STUBS` make tests brittle?**  
Because the test knows internal chain details `api.a().b().c()`. Refactoring to a simpler port can break the test even when external behavior is unchanged.

**6. Does `RETURNS_SELF` make `builder.build()` automatically generate the right object?**  
No. It helps certain fluent methods return the mock itself, while `build()` needs real behavior or separate stubbing per the contract.

**7. How does `stubOnly()` differ from an ordinary mock?**  
It allows stubbing but does not retain invocation history for verification; do not use `verify` or captors on a stub-only mock.

**8. If a test must verify `pricing.unitPrice("BOOK")`, should `stubOnly()` be enabled?**  
No. Use an ordinary mock. Only choose stub-only if interactions on that dependency do not need to be checked.

**9. Why can a throwing custom default answer cause `when(mock.method())` to fail immediately?**  
Java evaluates the mock call before `when(...)` executes. Use `doReturn(...).when(mock).method(...)` to avoid triggering the default answer during Arrange.

**10. Should `Strictness.LENIENT` be enabled on every mock to avoid `UnnecessaryStubbingException`?**  
No. Remove or move unused stubs to the tests that need them; lenient should only be an exception with a clear reason and limited scope.

**11. Does `serializable()` prove production data is durably persisted?**  
No. It configures serialization capability on the test double where supported, and does not replace integration tests with real storage or DTOs.

**12. What does `extraInterfaces(...)` change?**  
It creates a single mock that can also implement the specified additional interfaces. It does not create two independent mocks and does not modify production classes.

**13. What risk does `useConstructor(...)` carry?**  
It can execute the real constructor, performing I/O, reading the environment, or mutating global state. Use it only when needed and with controlled side effects.

**14. Why is `when(spy.method())` sometimes dangerous?**  
It can invoke the real method right during stubbing. `doReturn`/`doThrow` is generally preferred for spies when you want to avoid side effects during Arrange.

**15. Is a mock maker the same mechanism as `MockedStatic` and `MockedConstruction`?**  
No. A mock maker is the mechanism that generates mocks; static/construction mocking are separate scoped APIs for intercepting calls. Their capabilities also depend on the mock maker/JVM.

**16. Can a listener replace `verify(payment).charge(...)`?**  
It should not. Listeners are instrumentation/debugging tools; `verify` directly expresses the interaction contract.

**17. If the SUT calls `new Gateway()` itself, does creating `mock(Gateway.class, withSettings()...)` automatically replace it?**  
No. The SUT must receive the mock via DI/factory, or use a dedicated constructor-interception solution for legacy code.

**18. If `verify(bean)` throws `NotAMockException` in a Spring test, should you increase strictness?**  
No. Check whether the bean is a Mockito mock or a regular Spring AOP proxy; verify the right mock at the dependency boundary.

**19. When a test only asserts that a mock returns stubbed data without calling the SUT, what is the problem?**  
It tests Mockito's mechanics instead of business logic. The test must call the real SUT, assert the result, and verify necessary effects.

**20. What is the single most important principle for choosing `MockSettings`?**  
**Configure the minimum needed for the exact goal**: name mocks when debugging requires it, change the default answer when justified, choose stub-only only when not verifying, preserve strictness to catch bad setups, and avoid partial/deep mocks whenever clear dependency injection is possible.

**Conclusion:** `MockSettings` expands Mockito's test double capabilities, but **a test does not get better just by having more settings**. For most Java unit tests, a real SUT injected with simple mocks/stubs/fakes, assertions on results, and just-enough verification remain the most durable choice. When advanced options are truly needed, use `withSettings().name(...)` for diagnostics, `defaultAnswer(...)` for well-understood fallbacks, `stubOnly()` for read-only dependencies, or narrowly scoped legacy/strictness options. Always check **which mock the SUT actually uses**, understand JUnit lifecycles, and avoid letting advanced configuration hide business bugs or create tests that break easily during refactoring.