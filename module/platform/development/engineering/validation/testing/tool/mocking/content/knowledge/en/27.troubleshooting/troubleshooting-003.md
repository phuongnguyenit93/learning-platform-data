# `NeverWantedButInvoked` and `NoInteractionsWanted`

> **Troubleshooting — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito allows a Java unit test to check both **what must happen** and **what must strictly never happen**. When forbidden calls still occur, Mockito can report two easily confused errors: `NeverWantedButInvoked` and `NoInteractionsWanted`. Both relate to unexpected interactions, yet **their inspection scopes differ**. This lesson guides you through reading the message accurately, locating the real invocation, distinguishing `verify(mock, never())` from `verifyNoInteractions(mock)` and `verifyNoMoreInteractions(mock)`, and then fixing the root cause in the **SUT, test fixture, matcher, or verification timing**. The ultimate goal is business-meaningful tests, **not getting Mockito to stop reporting errors by loosely relaxing checks**.

## 1. Objectives After This Lesson

After learning, you can:

1. Explain the situation that typically causes `NeverWantedButInvoked`: a method checked with `never()` already had a matching invocation.
2. Explain the two situations that typically cause `NoInteractionsWanted`: `verifyNoInteractions(...)` encounters an existing interaction, or `verifyNoMoreInteractions(...)` encounters an unverified interaction.
3. Choose the right API to express "forbid this method", "forbid any method on this mock", or "no unexplained calls remain".
4. Analyze the error message to identify **the mock, method, arguments, and actual call location**.
5. Avoid false positives when matchers are too narrow, especially with `any(Class)`, `null`, `eq(...)`, and DTOs with unsuitable equality.
6. Avoid confusing stubbed interactions with `verify`-ed interactions across strictness configurations.
7. Diagnose interaction sources coming from `@BeforeEach`, spies, fixture setup, async tasks, or a different mock than the injected one.
8. Keep outcome assertions on the **real SUT** and place negative verification only at critical business boundaries.

The main code snippets use **Java 17+, JUnit Jupiter 5, and Mockito with `MockitoExtension`**. The sections demonstrating the two exceptions will **catch them with `assertThrows`** so the lesson compiles and runs green; in normal business tests, you do not intentionally trigger exceptions just to prove Mockito works.

## 2. Why Checking "No Interactions" Matters

Suppose an order has invalid data. The business expectation is:

```text
Validate request
    |
    +-- Invalid --> return error; DO NOT reserve stock,
    |               DO NOT charge payment, DO NOT send email
    |
    +-- Valid   --> look up price --> charge payment --> publish event
```

If a test only has:

```java
assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalidRequest));
```

it knows the SUT threw an error, yet **has not proven** that the SUT did not charge money before throwing.

You can add:

```java
verifyNoInteractions(catalog, payment, events);
```

provided these mocks were injected into **the exact SUT that just ran**. A call through side-effecting ports on the wrong branch can cause real damage in production even if the final HTTP response is still a validation error.

However, if a success-path test intentionally called `payment.charge(...)` and then wrote `verifyNoInteractions(payment)`, that is a **contradiction inside the test**. Before editing code, you must understand **what each negative assertion forbids**.

## 3. Map of Three APIs and Two Exceptions

| Mockito API | Test statement | When it can fail |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | **There must be no invocation matching this method + matchers.** | `NeverWantedButInvoked` if a matching invocation occurred. |
| `verifyNoInteractions(mock)` | **From the start of tracking history, the mock must receive zero invocations.** | `NoInteractionsWanted` if at least one call was recorded. |
| `verifyNoMoreInteractions(mock)` | **After recorded verifications, no unverified invocations remain on the mock.** | `NoInteractionsWanted` if unverified interactions remain. |

Notes:

- `never()` is a **`VerificationMode` of `verify(...)`**, not a direct call to a mock method.
- `verifyNoInteractions(...)` inspects the entire mock for **zero interaction**, not just one method.
- `verifyNoMoreInteractions(...)` inspects **unverified** invocations, which differs from requiring "the mock was never called".
- If verification fails because **arguments differed from a positive verification's expectation**, Mockito may report another error type such as `ArgumentsAreDifferent` or `WantedButNotInvoked`. Do not diagnose every verification failure as one of this lesson's two exceptions.

### Quick Decision Diagram

```mermaid
flowchart TD
    A[Test wants to check a forbidden action] --> B{Which scope is forbidden?}
    B -->|One method / one argument pattern| C[verify(mock, never).method(args)]
    B -->|All methods on mock| D[verifyNoInteractions(mock)]
    B -->|Any unverified calls after valid verifies| E[verifyNoMoreInteractions(mock)]
    C --> F{Matching invocation exists?}
    F -->|Yes| G[NeverWantedButInvoked]
    F -->|No| H[PASS]
    D --> I{Mock has any invocation?}
    I -->|Yes| J[NoInteractionsWanted]
    I -->|No| H
    E --> K{Unverified invocations remain?}
    K -->|Yes| J
    K -->|No| H
```

This is a conceptual model; details about whether stubbed invocations are marked verified can depend on strict stubbing policy and how Mockito is initialized. Do not substitute the diagram for reading the **real stack trace**.

## 4. `NeverWantedButInvoked`: A Forbidden Method Was Called

A simple scenario:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// The following test FAILS deliberately:
verify(payment, never())
        .charge(any(ChargeRequest.class));
```

Mockito recorded `charge(...)` on `payment`. Verification states that **no charge call may occur**, so it fails with `NeverWantedButInvoked`.

In Mockito's source code, this exception belongs to **verification failures**, not necessarily a sign of a production bug. The situation can stem from:

1. **Wrong SUT**: invalid data still charged before returning an error.
2. **Wrong test expectation**: a success test already charged yet still wrote `never()`.
3. **Overly broad matcher**: the test meant to forbid a specific payment, yet wrote `any()` forbidding all payments.
4. **Side-effecting setup**: `@BeforeEach` or a fixture triggered the dependency before Act.
5. **Unexpected background task**: an invocation appeared after the test submitted work.
6. **Spy running real methods** during setup and leaving invocation history.

### Reading the Meaning of the Stack Trace

Exact wording varies by Mockito version, but there are usually two location groups:

- **"Never wanted here"** or the test location: the `verify(mock, never())...` line showing **the violated expectation**.
- **"But invoked here"** or the SUT location: the line of code that actually called the forbidden method.

What needs investigation usually sits at the **actual invocation site**: is it inside `checkout(...)`, in a constructor, in a callback, or is test code itself calling the mock?

Do not look solely at the `verify` line and conclude Mockito has a "bug". It is pointing out a contradiction between **what happened** and **what the test claims must not happen**.

## 5. `never()` Only Checks Invocations **Matching the Matcher**

Suppose `payment` received one request:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));
```

The following verification **can PASS**:

```java
verify(payment, never()).charge(
        new ChargeRequest(
                "ORD-OTHER", new BigDecimal("250.00")));
```

Reason: the test only forbade **a `ChargeRequest` for `ORD-OTHER`**; the actual invocation was for `ORD-31` and **did not match**.

**Therefore, `never()` alone does not prove the mock was never called.**

If the requirement is "must not call `charge` with any request":

```java
verify(payment, never()).charge(any());
```

If the stronger requirement is "the payment port must have **zero interactions of any kind**":

```java
verifyNoInteractions(payment);
```

Choose the API based on **business meaning**, not because one API's name sounds stricter.

### `any(Class)` and `null` Values

An easy trap to miss:

```java
verify(payment, never())
        .charge(any(ChargeRequest.class));
```

In modern Mockito, `any(ChargeRequest.class)` matches **non-null** arguments of the appropriate type. If the SUT accidentally calls `payment.charge(null)`, this verification **does not catch that call**.

If the goal is to forbid every `charge` invocation, including `null`:

```java
verify(payment, never()).charge(any());
```

or use a matcher that also allows `null` when you want to state the type explicitly:

```java
verify(payment, never())
        .charge(nullable(ChargeRequest.class));
```

`nullable(...)` and `any()` here serve to illustrate widening the matcher. If you want to forbid **every method** on the payment mock, `verifyNoInteractions(payment)` is the less ambiguous statement.

## 6. `NoInteractionsWanted` When Using `verifyNoInteractions(...)`

Example:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// FAILS: the mock already had at least one invocation.
verifyNoInteractions(payment);
```

`verifyNoInteractions` declares that from when the mock was created / its history was reset up until the check, **Mockito must have recorded zero calls**.

Unlike `never()`, it does not ask about a specific method or arguments. It also catches other interactions:

```java
payment.lookupStatus("PAY-31");

// Forbidden because lookupStatus is also an interaction.
verifyNoInteractions(payment);
```

The `lookupStatus(...)` example is a hypothetical method on a richer payment API; in the complete Java example in section 10, `PaymentPort` only has the `charge(...)` method.

### Does a Previous Verification "Erase" an Interaction?

No. Calling `verify(...)` **marks** the invocation as verified, yet **does not delete** it from the mock's interaction history.

```java
PaymentPort payment = mock(PaymentPort.class);
ChargeRequest request = new ChargeRequest(
        "ORD-31", new BigDecimal("250.00"));

payment.charge(request);

verify(payment).charge(request);

// STILL FAILS:
// having verified it does not mean the mock never received an invocation.
verifyNoInteractions(payment);
```

If you want to know **whether any unverified calls remain**, that is the job of `verifyNoMoreInteractions(payment)`, not `verifyNoInteractions(payment)`.

### When Should `verifyNoInteractions` Be Used?

- Input data is rejected **before any I/O**.
- A feature flag is off and the SUT **must not use the gateway**.
- A cache hit must completely bypass a specific network port, if that is the contract.
- After payment is declined, the **notification port** must not be called.
- An unauthorized command **must produce no external effects**.

Do not use it on mocks acting as **valid data readers** when reading still had to happen before handling an error. For instance, an invalid-price branch may have called `catalog.unitPrice(...)` yet must not call payment or publisher; `verifyNoInteractions(catalog)` would be wrong there.

## 7. `NoInteractionsWanted` When Using `verifyNoMoreInteractions(...)`

This is the second case of the same exception.

```java
CatalogPort catalog = mock(CatalogPort.class);
PaymentPort payment = mock(PaymentPort.class);

catalog.unitPrice("BOOK");
payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// Explained the catalog invocation:
verify(catalog).unitPrice("BOOK");

// The payment invocation STILL remains unverified:
verifyNoMoreInteractions(catalog, payment);
```

`verifyNoMoreInteractions(...)` does not mean "no calls happened"; it means **no unaccounted-for interactions remain** after the appropriate verifications.

A **Mockito-valid** pattern:

```java
verify(catalog).unitPrice("BOOK");
verify(payment).charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

verifyNoMoreInteractions(catalog, payment);
```

Yet this should only be the **test contract** if every other invocation is genuinely forbidden. If the SUT later adds a legitimate audit call to the same mock, `verifyNoMoreInteractions` can break the test even though business behavior remains right.

### When Is It Useful?

For instance, a payment gateway must only be called to **charge a single request**, never unexpectedly calling `cancel` or `refund`. If the API contains multiple methods, `verifyNoMoreInteractions(payment)` after `verify(payment).charge(...)` can be a reasonable safety constraint.

For a read-only catalog or a logger that may add telemetry, locking down all interactions makes tests brittle. Usually it is better to **verify meaningful methods** rather than forbidding every remaining interaction.

## 8. Direct Comparison of the Three Statements

Suppose the mock `gateway` received exactly one call `charge(orderA)` and no other methods:

| Statement | Outcome | Why |
| --- | --- | --- |
| `verify(gateway, never()).charge(orderA)` | Fails → `NeverWantedButInvoked`. | The forbidden call matches the exact request that happened. |
| `verify(gateway, never()).charge(orderB)` | Passes. | No `charge` invocation matches `orderB`. |
| `verify(gateway, never()).refund(any())` | Passes if a `refund` method exists and wasn't called. | Only forbids `refund`, not `charge`. |
| `verifyNoInteractions(gateway)` | Fails → `NoInteractionsWanted`. | Gateway already has the `charge` interaction. |
| `verifyNoMoreInteractions(gateway)` | Fails → `NoInteractionsWanted` if `charge` wasn't verified. | The `charge` interaction is still unverified. |
| `verify(gateway).charge(orderA); verifyNoMoreInteractions(gateway)` | Passes if no unverified invocations remain. | `charge` was accounted for and there are no extra calls. |
| `verify(gateway).charge(orderA); verifyNoInteractions(gateway)` | Fails → `NoInteractionsWanted`. | Verification does not erase history. |

**These are three distinct contracts.** You cannot fix the error properly without determining which contract the test wants to protect.

## 9. What Counts as an Interaction in Mockito?

Mockito tracks calls **on mocks/spies** it manages. Inside a test, an interaction can come from:

1. The SUT calling a dependency after injection.
2. Another mock method called inside `@BeforeEach`.
3. A test helper calling a mock while preparing fixtures.
4. An event listener or callback using the mock.
5. A spy calling a real method or a Mockito-tracked method.
6. An async worker calling a dependency later than when the test thought the work finished.

### Does Declaring a Stubbing Count as a Business Interaction?

Distinguish clearly:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

is **Mockito stubbing syntax**. It contains a call on the mock while defining the stub, yet Mockito treats the setup invocation under stubbing semantics; in normal mock tests, it is not treated as a business call you must `verify` once merely because you wrote `when(...)`.

Conversely:

```java
catalog.unitPrice("BOOK");
```

after setup, when actually called by the SUT or test, is an interaction recorded for verification.

With a **spy**, `when(spy.method())` can run the **real method** right in Arrange and cause side effects, or even invocations on another collaborator. Use `doReturn(...).when(spy).method(...)` when you want to avoid running the real method while setting up a stub.

### Is `verify(...)` a New Interaction?

The Mockito statement `verify(mock)...` is an operation that **inspects invocation history**, not a business call equivalent to the SUT calling a dependency. It can mark an invocation as verified for `verifyNoMoreInteractions`.

### `verifyNoInteractions(...)` and Invocations in `@BeforeEach`

If setup itself calls the mock:

```java
@BeforeEach
void setup() {
    payment = mock(PaymentPort.class);

    // This is an invocation, not just stub setup!
    payment.charge(new ChargeRequest(
            "ORD-SETUP", BigDecimal.ONE));
}
```

then inside the test:

```java
verifyNoInteractions(payment);
```

will fail even though **the Act part of the test never called `payment`**. That situation should not be fixed immediately with `clearInvocations(payment)`. First, fix the fixture so it **does not call real/mock dependencies as unintended business actions**.

## 10. Complete Example: Java 17 + JUnit 5 + Mockito

The example below includes **a self-contained test class** with a real `CheckoutService` SUT. It illustrates both green business tests and tests that **deliberately catch diagnostic exceptions** so learners can compare them.

### Business Contract of `CheckoutService`

- Input missing a valid order ID, SKU, or quantity must be rejected **before calling catalog, payment, and events**.
- Catalog returns a valid price; SUT multiplies price by quantity and rounds to two decimal places.
- Payment is only called after computing a valid total.
- Payment explicitly declined → SUT propagates the exception; **do not publish success event**.
- Payment returns an invalid reference → SUT throws an error; **do not publish success event**.
- Payment succeeds → publish exact `OrderPaid` and return receipt with matching data.
- When illustrating diagnostic failures, the test **intentionally writes a verification contradicting what occurred**, then uses `assertThrows` to catch the specific Mockito exception.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.mockito.exceptions.verification.NeverWantedButInvoked;
import org.mockito.exceptions.verification.NoInteractionsWanted;

@ExtendWith(MockitoExtension.class)
class CheckoutVerificationDiagnosticsTest {

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record OrderPaid(
            String orderId,
            String paymentId,
            BigDecimal amount) { }

    record CheckoutReceipt(
            String orderId,
            String paymentId,
            BigDecimal amount) { }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface EventPort {
        void publish(OrderPaid event);
    }

    static final class PaymentDeclinedException
            extends RuntimeException {

        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final PaymentPort payment;
        private final EventPort events;

        CheckoutService(
                CatalogPort catalog,
                PaymentPort payment,
                EventPort events) {
            this.catalog = catalog;
            this.payment = payment;
            this.events = events;
        }

        CheckoutReceipt checkout(CheckoutRequest request) {
            // Validate before any interaction with external ports.
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null
                    || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid price");
            }

            BigDecimal total = unitPrice
                    .multiply(
                            BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest command = new ChargeRequest(
                    request.orderId(), total);

            String paymentId = payment.charge(command);

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment id");
            }

            events.publish(new OrderPaid(
                    request.orderId(),
                    paymentId,
                    total));

            return new CheckoutReceipt(
                    request.orderId(),
                    paymentId,
                    total);
        }
    }

    @Mock CatalogPort catalog;
    @Mock PaymentPort payment;
    @Mock EventPort events;

    private CheckoutService sut;

    @BeforeEach
    void setup() {
        // Real SUT injected with the exact three mocks.
        sut = new CheckoutService(catalog, payment, events);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-31", "BOOK", 2);
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-31", new BigDecimal("250.00"));
    }

    private void stubSuccessfulCheckout() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenReturn("PAY-31");
    }

    @Test
    void input_sai_khong_co_bat_ky_tuong_tac_nao() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-31", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", failure.getMessage());

        // No port should be used on the validation branch.
        verifyNoInteractions(catalog, payment, events);
    }

    @Test
    void checkout_thanh_cong_khong_con_tuong_tac_thua() {
        stubSuccessfulCheckout();

        CheckoutReceipt receipt = sut.checkout(validRequest());

        // Business value assertions before interaction verification.
        assertAll("checkout receipt",
                () -> assertEquals(
                        "ORD-31", receipt.orderId()),
                () -> assertEquals(
                        "PAY-31", receipt.paymentId()),
                () -> assertEquals(
                        new BigDecimal("250.00"),
                        receipt.amount())
        );

        verify(catalog).unitPrice("BOOK");
        verify(payment).charge(expectedCharge());
        verify(events).publish(
                new OrderPaid(
                        "ORD-31", "PAY-31",
                        new BigDecimal("250.00")));

        // Passes because those invocations have been verified.
        // Only use when forbidding all other interactions is the contract.
        verifyNoMoreInteractions(catalog, payment, events);
    }

    @Test
    void payment_bi_tu_choi_khong_publish_event() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("declined");

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenThrow(declined);

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);

        // A charge attempt happened, so DO NOT write:
        // verifyNoInteractions(payment).
        verify(payment).charge(expectedCharge());

        // Forbid publishing the event (method) on the error branch.
        verify(events, never()).publish(any());

        // In this example EventPort only has publish, and
        // no other event may appear.
        verifyNoInteractions(events);
    }

    @Test
    void gia_khong_hop_le_khong_goi_payment_hoac_event() {
        when(catalog.unitPrice("BOOK")).thenReturn(null);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals("invalid price", failure.getMessage());

        // Catalog WAS called to fetch the price.
        verify(catalog).unitPrice("BOOK");

        // Payment and events must not be called at all.
        verifyNoInteractions(payment, events);
    }

    @Test
    void minh_hoa_NeverWantedButInvoked_co_chu_dich() {
        stubSuccessfulCheckout();

        CheckoutReceipt receipt = sut.checkout(validRequest());
        assertEquals("PAY-31", receipt.paymentId());

        // Solely for LEARNING the error type: this expectation is
        // DELIBERATELY WRONG, because the success path did charge.
        NeverWantedButInvoked diagnostic = assertThrows(
                NeverWantedButInvoked.class,
                () -> verify(payment, never()).charge(any()));

        assertNotNull(diagnostic.getMessage());

        // In real business tests: DO NOT catch Mockito
        // exceptions just to keep a wrong verification.
    }

    @Test
    void minh_hoa_NoInteractionsWanted_khi_yeu_cau_zero() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // Deliberately wrong: payment clearly received charge.
        NoInteractionsWanted diagnostic = assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoInteractions(payment));

        assertNotNull(diagnostic.getMessage());
    }

    @Test
    void minh_hoa_NoInteractionsWanted_khi_con_call_chua_verify() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // Only verified catalog; payment and event remain.
        verify(catalog).unitPrice("BOOK");

        NoInteractionsWanted diagnostic = assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoMoreInteractions(
                        catalog, payment, events));

        assertNotNull(diagnostic.getMessage());

        // Test deliberately omitted verifying event. In practice,
        // add meaningful verifications or drop the
        // "no more interactions" constraint if not in the contract.
    }

    @Test
    void matcher_never_qua_hep_co_the_bo_sot_charge() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // PASSES because ORD-OTHER was never charged.
        verify(payment, never()).charge(
                new ChargeRequest(
                        "ORD-OTHER",
                        new BigDecimal("250.00")));

        // Yet payment WAS called! Proven by catching
        // the zero-interactions check failure.
        assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoInteractions(payment));
    }

    @Test
    void thieu_payment_id_khong_phat_event() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenReturn("");

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "missing payment id", failure.getMessage());

        verify(payment).charge(expectedCharge());
        verifyNoInteractions(events);
    }
}
```

### Why Can the Test File Above Run Green?

- Real business tests check **the SUT's outputs** and appropriate interactions.
- Three diagnostic demo tests are named `minh_hoa_...` and **use `assertThrows(...)` to deliberately catch Mockito exceptions**. They serve to teach the mechanism, not as a production testing pattern to replicate.
- Test `matcher_never_qua_hep_co_the_bo_sot_charge` proves that an argument-specific `never` verification **can pass even when the mock has other interactions**.
- `@BeforeEach` only constructs the real SUT; it never calls mock methods itself. Thus `verifyNoInteractions(...)` in the validation test has a clean meaning.
- Each test only stubs the data it uses, avoiding unnecessary strict stubbing errors.
- Separate ports highlight negative scope: **catalog may have been called**, whereas **payment and events must not have been called** on the invalid-price branch.

### Do Not Equate Diagnostic Tests with Business Tests

In a normal product test, if:

```java
verify(payment, never()).charge(any());
```

throws `NeverWantedButInvoked`, **fix the expectation or the SUT**. Do not wrap it in:

```java
assertThrows(
        NeverWantedButInvoked.class,
        () -> verify(payment, never()).charge(any()));
```

just to turn a red test green. `assertThrows` with a Mockito exception is used in the example above **to demonstrate the library**, not to assert business rules.

## 11. Reading the Error Through Three Questions

When encountering `NeverWantedButInvoked` or `NoInteractionsWanted`, determine:

**Question A: What did the test forbid?**

- `never()`: an invocation matching method + arguments.
- `verifyNoInteractions`: any interaction with the mock.
- `verifyNoMoreInteractions`: any remaining unverified interaction.

**Question B: Where did the invocation occur?**

- Inside the real business method?
- Inside `@BeforeEach`, a factory, or a callback while building fixtures?
- Inside a spy's real method?
- On another thread or in an event listener?
- On a different mock than the one you thought the SUT used?

**Question C: Is that invocation valid according to the contract?**

- **Invalid**: fix the SUT, keep the negative verification.
- **Valid**: fix the test so it does not forbid correct behavior.
- **Not part of the contract**: consider removing overly strict verification.
- **Caused by fixture**: fix the fixture or test isolation.
- **Arrived late due to async**: synchronize check timing rather than guessing with `sleep`.

### Example Interpreting Two Coexisting Lines

```text
Wanted: payment.charge(...) should never have happened
Actual: CheckoutService.checkout(...) called payment.charge(...)
```

If the test is checking invalid validation, this may be a bug in the SUT's validate/charge order.

But if the test is checking a **successful** checkout, charging is mandatory behavior, so the `never()` expectation is the bug.

## 12. Diagnostic Technique with `mockingDetails(...)`

Mockito provides an API to inspect mock details:

```java
import static org.mockito.Mockito.mockingDetails;

String report = mockingDetails(payment).printInvocations();
System.out.println(report);
```

The diagnostic report helps you see:

- Which methods were called.
- Which arguments were passed.
- Invocation locations in test/SUT code.
- Relationships between invocations and stubbing/verification where Mockito has that information.

You can inspect structured details:

```java
var details = mockingDetails(payment);

boolean isMockitoMock = details.isMock();
boolean isSpy = details.isSpy();
int invocationCount = details.getInvocations().size();
int stubbingCount = details.getStubbings().size();
```

This snippet uses `var` (Java 10+) and the appropriate Mockito API. **Do not turn an invocation metadata counter into a primary assertion** when `verify(...)` expresses the contract more clearly.

For example:

```java
verify(payment, times(1))
        .charge(expectedCharge());
```

is more direct than asserting the size of `getInvocations()`, because `getInvocations()` can contain other methods and stays at a lower level than the contract.

### Using the Report to Distinguish "Extra Call" from "Wrong Matcher"

Suppose the report shows:

```text
payment.charge(ChargeRequest[orderId=ORD-31, amount=250.00])
```

yet the test wrote:

```java
verify(payment, never()).charge(
        new ChargeRequest(
                "ORD-OTHER", new BigDecimal("250.00")));
```

Verification does not fail, yet the requirement "do not charge any order" is still violated. The report reveals **the test matcher was too narrow**, not that Mockito lost an invocation.

### Be Careful Printing Invocations Containing Sensitive Data

Do not use real payment tokens, passwords, or customer info in fixtures. `printInvocations()` and verification messages can print `toString()` of requests, inadvertently exposing sensitive data into CI logs. In this lesson, IDs like `ORD-31` or `PAY-31` are dummy data only.

## 13. `WantedButNotInvoked` Differs from This Lesson's Two Errors

Sometimes learners see a message containing the word "wanted" and conclude it is `NeverWantedButInvoked`.

Three distinct scenarios:

```java
// Demanding at least one charge when none happened:
// usually belongs to WantedButNotInvoked.
verify(payment).charge(expectedCharge());
```

```java
// Forbidding charge yet it happened:
// NeverWantedButInvoked.
verify(payment, never()).charge(any());
```

```java
// Forbidding all interactions or unverified interactions:
// NoInteractionsWanted.
verifyNoInteractions(payment);
verifyNoMoreInteractions(payment);
```

| Diagnostic | Brief meaning |
| --- | --- |
| `WantedButNotInvoked` | A positive verification demanded an invocation, yet no matching invocation was found. |
| `NeverWantedButInvoked` | A `never()` verification forbade an invocation, yet a matching invocation was found. |
| `NoInteractionsWanted` | A zero/no-more interactions check detected disallowed interactions within its scope. |
| `TooManyActualInvocations` | Positive cardinality verification saw more calls than allowed. |
| `ArgumentsAreDifferent` | A relevant invocation occurred, yet arguments differed from expectations per Mockito's reporting scenario. |
| `UnnecessaryStubbingException` | An unused stubbing exists in a strict stubbing session. |
| `PotentialStubbingProblem` | Mockito strict stubbing identified a potential parameter mismatch with a stub. |

**Do not fix the wrong error.** If you have `WantedButNotInvoked`, the issue may be a missing call or wrong matcher; switching to `verifyNoInteractions` is not a substitute.

## 14. `verifyNoMoreInteractions` Does Not Mean "Every Interaction Must Be Verified"

An anti-pattern:

```java
CheckoutReceipt result = sut.checkout(validRequest());

assertEquals(
        new BigDecimal("250.00"), result.amount());

verify(catalog).unitPrice("BOOK");
verify(payment).charge(expectedCharge());
verify(events).publish(any(OrderPaid.class));

verifyNoMoreInteractions(catalog, payment, events);
```

This snippet can make sense if the test is guarding **these exact three operations and strictly no others**. Yet it also makes the test brittle if:

- Catalog later reads once more for cache checking without changing the total.
- Event port adds a product-approved audit event.
- The implementation uses batch lookup instead of a single call.
- Helpers are refactored into auxiliary methods on the same port.

**Ask before adding `verifyNoMoreInteractions`:** is every invocation outside those `verify` lines truly a business or safety violation?

If the answer is no, then just:

```java
verify(payment).charge(expectedCharge());

verify(events).publish(new OrderPaid(
        "ORD-31", "PAY-31",
        new BigDecimal("250.00")));
```

and asserting on `CheckoutReceipt` may suffice. There is no need to lock down the entire catalog history.

### Reasonable Exception: Sensitive Side-Effecting Ports

For an interface controlling access permissions or money transfers, the contract may demand **only one exact command**. In that case `verifyNoMoreInteractions` on **that specific sensitive port** helps ensure no extra charge/refund/cancel calls slip in.

Conversely, `verifyNoMoreInteractions(logger)` is rarely valuable because changing logging during refactoring does not invalidate business rules.

## 15. `Strictness.STRICT_STUBS` and Stubbed Interactions

`MockitoExtension` normally uses strict stubbing control. In compatible `Strictness.STRICT_STUBS` configurations, Mockito can **treat invocations matching a stubbing as already verified for `verifyNoMoreInteractions(...)`**.

For example:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

sut.checkout(validRequest());

// In a STRICT_STUBS session, a stubbed invocation
// may be automatically marked verified for
// verifyNoMoreInteractions(...).
```

Therefore, you cannot simply deduce that "if there was a catalog call without writing `verify(catalog)...`, it will **definitely** throw `NoInteractionsWanted`" in every Mockito session. The outcome depends on **strictness and whether that invocation matched a stub**.

In the complete example test, the `NoInteractionsWanted` case from `verifyNoMoreInteractions(...)` is demonstrated through **`events.publish(...)`, which was neither stubbed nor verified**, so it does not depend on whether a price-returning invocation was auto-verified.

### How to Avoid Depending on Strictness Details

- When the contract requires a call, write an explicit `verify(...)`.
- When you want to forbid all interactions, write `verifyNoInteractions(...)` on the appropriate mock.
- When intending to use `verifyNoMoreInteractions(...)`, understand the exact interactions the test wants to exclude.
- Do not disable strict stubbing or enable `lenient()` broadly just to change the error type.
- Do not use a `NoInteractionsWanted` error as "proof" that `MockitoExtension` mismanages mocks; inspect the invocation list first.

## 16. `ignoreStubs(...)` and Ways of Hiding Interactions

Mockito provides the API:

```java
verifyNoMoreInteractions(
        ignoreStubs(catalog, payment));
```

`ignoreStubs(...)` can mark invocations corresponding to stubbings as verified so `verifyNoMoreInteractions` skips them. However:

1. It **mutates verification state on the mock**.
2. It does not mean ignoring every unexpected interaction.
3. It does not prove business outcomes are correct.
4. It is easily abused to work around a test verifying too many read methods.
5. With `STRICT_STUBS`, some auto-verification of stubbed invocations already occurs, so understand actual policy before using it.

If the goal is "catalog can be read as many times as needed, as long as charging is right", **drop `verifyNoMoreInteractions(catalog)`** instead of forcing `ignoreStubs(catalog)` just to turn the test green.

### `clearInvocations(mock)` vs. `reset(mock)`

Mockito also has:

```java
clearInvocations(payment);
reset(payment);
```

They are **not default fixes** for `NoInteractionsWanted`.

- `clearInvocations(...)` erases recorded invocation/verification history while preserving stubbing.
- `reset(...)` erases both history and stubbing, returning the mock to an almost fresh state.

If used right before `verifyNoInteractions(...)`, a test might pass because it **erased the evidence** of a wrong side effect, not because the SUT was fixed.

Use them only when a test genuinely has **two independent phases** and cannot create separate mocks or a cleaner fixture. In most unit tests, creating fresh mocks per test and not calling dependencies during setup is clearest.

## 17. `verify(mock, only())` and Checking Exactly One Interaction

Mockito also has the verification mode:

```java
verify(payment, only()).charge(expectedCharge());
```

It expresses that **the verified invocation is the sole interaction on the mock** under `only()` semantics. This is concise when the contract requires only a single call with that exact method/arguments on a mock.

Differences:

- `verify(payment, never()).charge(...)`: forbids a matching invocation.
- `verifyNoInteractions(payment)`: forbids all invocations.
- `verify(payment, only()).charge(...)`: requires that invocation and forbids any other interaction on the mock.
- `verify(payment).charge(...); verifyNoMoreInteractions(payment)`: requires the verified invocation and checks no unexplained interactions remain, while allowing you to verify additional methods if the contract requires them.

Do not use `only()` if the payment mock has other permitted read or write methods. When a mock has multiple required interactions, verifying each effect and then considering `verifyNoMoreInteractions` expresses intent better.

## 18. `verifyNoInteractions` in Tests with Multiple Mocks

Suppose the SUT has:

```java
CheckoutService sut =
        new CheckoutService(catalog, payment, events);
```

Each branch has its own allowed region:

| Business branch | Catalog | Payment | Event |
| --- | --- | --- | --- |
| Invalid input | **Must not be called** | **Must not be called** | **Must not be called** |
| Null/negative price | Called once by design. | **Must not be called** | **Must not be called** |
| Payment declined | Catalog must return price. | **Has charge attempt**. | **Must not publish** |
| Payment returns blank ID | Catalog returns price. | Has charge attempt. | **Must not publish** |
| Success | Catalog returns price. | Charge succeeds. | Publish `OrderPaid`. |

From there, the tests write:

```java
// Invalid request:
verifyNoInteractions(catalog, payment, events);
```

```java
// Invalid catalog price:
verify(catalog).unitPrice("BOOK");
verifyNoInteractions(payment, events);
```

```java
// Payment declined:
verify(payment).charge(expectedCharge());
verifyNoInteractions(events);
```

There is no single `verifyNoInteractions(allMocks)` statement valid for **every branch**. The difference lies at the **point of failure**.

## 19. Mockito Boundaries: Mock, Spy, Fake, and Spring Proxy

### Mockito-Created Mock

`verifyNoInteractions(mock)` and `verify(mock, never())` require an object managed by Mockito.

```java
PaymentPort payment = mock(PaymentPort.class);

assertTrue(mockingDetails(payment).isMock());
```

### Hand-Written Fake

A fake is a real Java object:

```java
final class FakePaymentPort implements PaymentPort {
    private final List<ChargeRequest> charges =
            new ArrayList<>();

    @Override
    public String charge(ChargeRequest request) {
        charges.add(request);
        return "PAY-FAKE";
    }

    List<ChargeRequest> charges() {
        return List.copyOf(charges);
    }
}
```

To know whether the fake charged, assert its state directly:

```java
FakePaymentPort fake = new FakePaymentPort();
// SUT used fake in the test.
assertTrue(fake.charges().isEmpty());
```

**Do not call `verifyNoInteractions(fake)`:** a fake is not a Mockito mock; you may hit `NotAMockException`, not `NoInteractionsWanted`.

### Spy

`spy(realObject)` is a Mockito spy capable of running real methods. When code calls a spy, both **Mockito interactions** and **real method side effects** can occur. A `verifyNoInteractions(spy)` test can fail because setup called a method on the spy, even if the business Act never touched it.

If you just want the SUT to use a simple real data service, use a **real object or fake**, not necessarily a spy.

### Spring AOP Proxy

In Spring, `@Autowired PaymentPort` may be a Spring AOP proxy. It is not automatically a Mockito mock. You must check:

```java
boolean isMockitoMock =
        Mockito.mockingDetails(bean).isMock();
```

If the bean is just a regular Spring proxy, `verifyNoInteractions(bean)` may report `NotAMockException`. Verify the real mock dependency injected into the right place, or test advice effects at the appropriate Spring layer.

**Distinguish three errors:** mock had a forbidden interaction → `NeverWantedButInvoked`/`NoInteractionsWanted`; non-Mockito object → `NotAMockException`.

## 20. Async and Interactions Appearing "Too Early" or "Too Late"

An asynchronous test can easily fall into this trap:

```java
CompletableFuture<Receipt> future =
        sut.checkoutAsync(request);

verifyNoInteractions(events);

Receipt result = future.join();
```

`verifyNoInteractions(events)` may execute **before** or **after** the event-publishing callback starts, depending on the executor. The test result becomes flaky, without necessarily proving the SUT is wrong.

### Goal: "Not Published Before Task Runs"

Inject `Executor` and use a queued fake:

```java
final class ManualExecutor implements Executor {
    private final Deque<Runnable> tasks =
            new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.addLast(command);
    }

    void runNext() {
        tasks.removeFirst().run();
    }
}
```

When the test has not called `runNext()` yet:

```java
CompletableFuture<Receipt> pending =
        sut.checkoutAsync(request);

verifyNoInteractions(events);

executor.runNext();

assertTrue(pending.isDone());
verify(events).publish(expectedEvent);
```

This is a **design skeleton with a hypothetical async SUT**, not the `checkoutAsync` method from section 10's example. It demonstrates controlling timing rather than relying on `Thread.sleep`.

### Goal: "No Extra Publish After Completion"

With a real executor:

```java
Receipt receipt = future.get(2, TimeUnit.SECONDS);

verify(events).publish(expectedEvent);
```

Await the exact **business completion point**. Not every background event automatically finishes when an outer future completes if the SUT spawns another fire-and-forget task; the async contract must define the completion boundary.

### Does Mockito `timeout(...)` Replace Executor Control?

`verify(events, timeout(500)).publish(...)` can help in some asynchronous interaction tests, yet it **waits in wall-clock time** and has limits. It does not make tests deterministic like a manual executor, does not prove no interaction occurred **after** that duration, and does not replace proper synchronization/waiting mechanisms.

### Do Not Reset Mocks While Workers Are Still Running

If a test calls `reset(events)` or `clearInvocations(events)` while a worker is still using the mock, invocation history can be mutated at an unpredictable time. Stop/await tasks or design fixtures so no worker outlives the test.

## 21. Distinguishing Stubbing Errors from Verification Errors

A common setup mistake:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

CheckoutReceipt result =
        sut.checkout(validRequest());
```

If the SUT unexpectedly calls `unitPrice("PEN")`, depending on strictness and test layout, Mockito may:

- detect `PotentialStubbingProblem` due to argument mismatch;
- return a default value causing the SUT to throw an error;
- finish the test with `UnnecessaryStubbingException` if the stub for `BOOK` went unused.

That is **not necessarily** `NeverWantedButInvoked` or `NoInteractionsWanted`, even if you ultimately see an unwanted call.

### Correct Diagnostic Sequence

1. Check the **first exception class** reported.
2. Read the failing assertion or verification.
3. Read the actual invocations and arguments.
4. Check whether stubbing matches.
5. Check whether the mock is the exact reference injected into the SUT.
6. Check whether the expectation describes the **contract** or merely the current implementation.
7. Only adjust Mockito strictness if the root cause truly involves strict stubbing.

Do not enable `lenient()` to cure `NeverWantedButInvoked`: `lenient` governs strict stubbing policy; **it does not make an actual invocation "never have happened"**.

## 22. Anti-Patterns When Handling These Two Exceptions

| Hasty fix | Why it is dangerous | Sensible fix |
| --- | --- | --- |
| Delete all `never()` calls after `NeverWantedButInvoked`. | Can drop safety constraints, such as never charging on invalid input. | Classify the invocation as valid or a bug, then fix the right place. |
| Replace `verifyNoInteractions(payment)` with `verify(payment, never()).charge(eq(someId))`. | A narrow matcher can miss charges for other IDs. | If all payment calls are forbidden, keep `verifyNoInteractions`. |
| Call `reset(payment)` right before assertion. | Erases evidence of an interaction. | Fix SUT/fixture or split test phases. |
| Call `clearInvocations(...)` to avoid errors. | Hides earlier invocations without protecting the contract. | Use only in multi-phase tests with clear reason. |
| Add `verifyNoMoreInteractions(...)` to every mock. | Valid refactors easily break tests. | Place only on ports where extra interactions must be forbidden. |
| Enable `lenient()` after a negative verification failure. | Does not fix the cause and can hide other stub errors. | Separate strictness from interaction verification. |
| Change `any()` to `eq("OTHER")` so `never()` passes. | Narrows the prohibition, letting real invocations slip past. | Matchers must reflect the exact forbidden scope. |
| Ignore `null` in matchers. | `any(Type.class)` does not match `null`. | Use `any()`/`nullable(Type.class)` if all arguments must be forbidden. |
| Add `Thread.sleep(...)` before `verifyNoInteractions`. | Tests still depend on execution scheduling and can fail even more. | Inject an executor or await the right completion milestone. |
| Verify on a spy or fake without distinguishing. | Spies have real history/side effects; fakes are not Mockito mocks. | Use the right double and assertion style. |
| Catch Mockito exceptions in business tests to turn them green. | The contract violation still exists. | Catch only in examples learning how the framework works. |
| Read only the message without checking the invocation stack trace. | Can fix the wrong location. | Trace from the actual method call site back to the SUT branch condition. |

## 23. An Actionable Investigation Workflow

When encountering either exception, proceed sequentially:

### Step 1 — Note the Exact Exception Class

```text
NeverWantedButInvoked
NoInteractionsWanted
WantedButNotInvoked
PotentialStubbingProblem
UnnecessaryStubbingException
NotAMockException
```

Each name leads to a different check. Do not misread any "wanted" message as a single error type.

### Step 2 — Read the Failing Verification Line

For example:

```java
verify(payment, never()).charge(any());
```

From this, deduce the test is **forbidding all charges**, not forbidding all interactions on `payment`.

### Step 3 — Cross-Check Real Invocations

Inspect the stack trace or:

```java
System.out.println(
        mockingDetails(payment).printInvocations());
```

Find the exact method, request, order ID, and call site.

### Step 4 — Review the Branch Contract

For instance, an `invalid_checkout` test forbidding charges makes sense. A `successful_checkout` test forbidding charges is very likely a wrong test.

### Step 5 — Check Setup, Stubbing, and Mock Lifecycle

Was any mock called in `@BeforeEach`? Did a spy call a real method during `when(...)`? Is an async worker still running? Was one mock created while the SUT received another?

### Step 6 — Choose a Meaningful Fix

- Fix validation ordering in the SUT if charging happened too early.
- Remove overly broad verification if the invocation is valid behavior.
- Use `verifyNoInteractions(...)` if the entire mock genuinely must not have been called.
- Use `never()` with matchers covering the exact forbidden scope.
- Use `verifyNoMoreInteractions(...)` **selectively**, not universally.
- Keep assertions on the SUT's return values.

### Step 7 — Test Another Data Variant

If you just fixed a "do not charge on invalid input" bug, also test:

- `quantity == 0`;
- blank `orderId`;
- null/negative price;
- payment returning a blank ID;
- a valid request still charging properly and publishing the event.

The goal is protecting **behavioral boundaries**, not just silencing a single stack trace.

## 24. Decision Table by Test Type

| Business goal | Prefer | Avoid |
| --- | --- | --- |
| Invalid input → do not use any dependency | `assertThrows(...)` + `verifyNoInteractions(allPorts)`. | Asserting only the exception without checking side effects. |
| Catalog returns bad price → no charge, no publish | `verify(catalog).unitPrice(...)` + `verifyNoInteractions(payment, events)`. | `verifyNoInteractions(catalog)` when the SUT had to look up the price. |
| Payment declined → do not publish event | `assertSame(declined, cause)` + `verifyNoInteractions(events)`. | `verifyNoInteractions(payment)` since a charge attempt occurred. |
| Forbid one sensitive method while allowing another on the same mock | `verify(mock, never()).method(matcher)`. | `verifyNoInteractions(mock)` when valid lookups still occur. |
| Forbid all charges regardless of ID | `verify(payment, never()).charge(any())`. | Too-narrow `never().charge(eq("OTHER"))`. |
| Forbid all interactions on payment | `verifyNoInteractions(payment)`. | `never()` on just one signature if the mock has other methods. |
| No side effects beyond verified commands | Key `verify(...)` + `verifyNoMoreInteractions(sensitivePort)`. | Adding `verifyNoMoreInteractions` to logger/catalog needlessly. |
| Async not run yet, must have no events | Manual executor + assert before `runNext`. | `Thread.sleep` or checking at arbitrary worker timing. |
| Debug source of unexpected call | Stack trace + `mockingDetails(...).printInvocations()`. | Wiping invocation history to hide the error. |

## 25. Pre-Commit Checklist for Tests with Negative Verification

1. Is **the SUT a real object** injected with the right Mockito mocks?
2. **Is the test forbidding one method or the whole mock?** Did you choose `never`/`verifyNoInteractions` accordingly?
3. **Do `never()` matchers cover all forbidden requests?**
4. **If `null` can appear**, did you avoid the `any(Class)` trap?
5. **Is `verifyNoMoreInteractions` truly part of the contract**, or is it locking down internal details?
6. **Do you need to verify valid invocations before calling `verifyNoMoreInteractions`?**
7. **Did you distinguish `verifyNoInteractions` from `verifyNoMoreInteractions` after the mock was called?**
8. **Does the test check the SUT's return values/exceptions with JUnit?**
9. **Does the validation branch check that no side effects occurred?**
10. **Does the post-catalog error branch forbid payment/events without wrongly forbidding catalog?**
11. **Does the payment-declined branch allow the charge attempt while forbidding the success event?**
12. **Is stubbing placed in the test that uses it, avoiding unused stubs?**
13. **Was any mock called inside `@BeforeEach` or a fixture helper?**
14. **Did any spy run a real method while setting up `when(...)`?**
15. **Is any async worker still running when verification begins?**
16. **Are mocks and beans genuine Mockito mocks, not fakes or plain Spring proxies?**
17. **Did you read the stack trace of the actual invocation**, not just the assertion line?
18. **Did you enable `lenient` or call `reset` to hide errors?** If so, reconsider.
19. **Do negative assertions protect contracts robustly across refactors?**
20. **Are interactions with financial/irreversible effects guarded more strictly than helper queries?**

## 26. Practice Exercises

### Exercise 1 — Fixing `NeverWantedButInvoked` in Validation

Suppose the SUT is broken:

```java
CheckoutReceipt checkout(CheckoutRequest request) {
    payment.charge(new ChargeRequest(
            request.orderId(), BigDecimal.ZERO));

    if (request.quantity() <= 0) {
        throw new IllegalArgumentException("invalid checkout");
    }

    // ...
}
```

The test uses `verify(payment, never()).charge(any())` and fails. Fix the SUT to **validate completely before calling `payment`**, then keep the negative verification. Try both quantity 0 and blank `orderId`.

### Exercise 2 — Two Ways to Trigger `NoInteractionsWanted`

Create a `PaymentPort` mock, call `charge(...)` once, and:

1. Check `verifyNoInteractions(payment)` — why does it fail?
2. Check `verifyNoMoreInteractions(payment)` before verifying — why can it fail?
3. Call `verify(payment).charge(expected)` then `verifyNoMoreInteractions(payment)` — what changes?
4. Call `verifyNoInteractions(payment)` after verifying — why does it still fail?

### Exercise 3 — Narrow Matcher Making Negative Verification Pass

After calling `charge(ORD-31)`, write `verify(payment, never()).charge(ORD-OTHER)`. Passing does not mean zero charges occurred. Fix it to:

```java
verify(payment, never()).charge(any());
```

if the requirement is not to charge any order, or use `verifyNoInteractions(payment)` if the whole port is forbidden.

### Exercise 4 — Isolating Fixture Causes

In `@BeforeEach`, deliberately call a method on a mock. Then put `verifyNoInteractions(mock)` in a test with no Act. Observe where the stack trace points. Fix it by **removing the invocation from the fixture**, without using `reset` to mask it.

### Exercise 5 — Debugging an Async Worker

Use a queued `ManualExecutor`. Before `runNext`, assert `verifyNoInteractions(events)`. After `runNext`, verify the expected event. Explain why this test is more deterministic than waiting with `Thread.sleep(100)`.

### Exercise 6 — Avoiding Over-Locking Catalog

A service originally read the catalog once, yet after refactoring reads it twice while keeping the output identical. Find:

```java
verifyNoMoreInteractions(catalog);
```

and determine whether it genuinely belongs to the contract. If not, remove it and keep total-amount assertions along with payment verification.

## 27. Self-Check Questions

**1. When is `NeverWantedButInvoked` thrown?**  
When `verify(mock, never()).method(matcher)` detects an invocation that already happened matching what the test forbade.

**2. Which APIs can `NoInteractionsWanted` come from?**  
Typically from `verifyNoInteractions(...)` if the mock already had an interaction, or `verifyNoMoreInteractions(...)` if unverified invocations remain.

**3. Does `verify(mock, never()).charge(eq(requestA))` prove payment never charged anything?**  
No. It only proves no charge **matching `requestA`** occurred. A charge with another request may have happened.

**4. If all methods on a mock are forbidden, what should be used?**  
`verifyNoInteractions(mock)` when the mock genuinely must never have received any invocation.

**5. How does `verifyNoMoreInteractions` differ from `verifyNoInteractions`?**  
One checks **no unverified invocations remain**; the other checks **zero invocations at all**, even verified ones.

**6. Does an already `verify`-ed invocation disappear from history?**  
No. Therefore `verifyNoInteractions` still sees that the mock was called.

**7. Why can `any(ChargeRequest.class)` miss a `charge(null)` invocation?**  
Match forms like `any(Class)` in modern Mockito do not match `null`. Use `any()` or `nullable(ChargeRequest.class)` when needing to cover `null` too.

**8. Should the null-price branch call `verifyNoInteractions(catalog)`?**  
No, if the SUT queried the catalog to discover the price was null. Forbid `payment`/`events`, while `catalog` was allowed to be called.

**9. Should the payment-declined branch forbid all payment interactions?**  
No, because a charge attempt occurred. You must forbid the success event and verify the gateway exception.

**10. Should `verifyNoMoreInteractions` appear at the end of every Mockito test?**  
No. It easily locks onto implementation details and makes tests brittle when valid new interactions are added.

**11. When should `verifyNoMoreInteractions` be used on payment?**  
When the contract genuinely forbids any other payment command besides the verified ones, such as no extra charges/refunds.

**12. How does `MockitoExtension` with strict stubbing affect `verifyNoMoreInteractions`?**  
Under `STRICT_STUBS`, some stub-matching invocations may be auto-marked verified for no-more-interactions checks. Do not assume every un-`verify`-ed invocation will cause an error.

**13. Should you call `reset(mock)` right before `verifyNoInteractions(mock)` to make a test pass?**  
No. It erases invocation evidence as well as stubbing, potentially hiding bugs.

**14. What does `clearInvocations(mock)` keep and erase?**  
It erases invocation history while keeping stubbing; it is likewise not a default bug-fixing measure.

**15. Can a hand-written Java fake object use `Mockito.verifyNoInteractions(fake)`?**  
Not normally. A fake is not a Mockito mock; assert the fake's state or effects instead.

**16. Why can a Spring AOP proxy report `NotAMockException`?**  
Because a regular Spring proxy is not a Mockito mock. Verify the actual Mockito-managed mock/spy.

**17. Should you trust a `verifyNoInteractions` result before an async task finishes?**  
It is insufficient to conclude the whole workflow had no interactions. Define a completion boundary or control the executor.

**18. How does `mockingDetails(mock).printInvocations()` help?**  
It helps locate called methods, arguments, and invocation sites to distinguish SUT bugs from wrong matchers/fixtures.

**19. If a test expects a call to happen yet none happened, how does the error usually differ?**  
It is likely `WantedButNotInvoked`, not `NeverWantedButInvoked`.

**20. Does `lenient()` make a forbidden invocation valid?**  
No. It pertains to strict stubbing policy; it neither erases history nor changes `never()`.

**21. Why can a test pass with `never()` yet still have a bad interaction?**  
Because the matcher was too narrow: the test forbade one specific method/argument while the actual invocation fell outside that scope.

**22. Should business tests use `assertThrows(NeverWantedButInvoked.class, ...)`?**  
Usually no. That is only appropriate in examples learning Mockito; production tests must fix the broken SUT or verification.

**23. What is the most important piece of information in the error message?**  
The **actual invocation** site, the called method/arguments, and the violated verification; from there, compare against the branch contract.

**24. What is the core rule for using negative verification?**  
**Forbid the exact behavior that is truly forbidden, on the right mock, at the right time.** Do not make tests green by narrowing matchers, wiping history, or deleting all negative assertions.

**Conclusion:** `NeverWantedButInvoked` and `NoInteractionsWanted` both warn of **interactions violating expectations**, yet they answer two different questions: **"Should this method/argument never have been called?"** and **"Should this mock have zero interactions, or no unverified interactions left?"**. When diagnosing, examine stack traces, matchers, fixtures, strictness, and async timing; keep the real SUT with JUnit assertions to protect business outcomes. Use `never()` for a forbidden method/request group, `verifyNoInteractions` when the whole dependency must stay untouched, and `verifyNoMoreInteractions` selectively when forbidding extra calls. That is how to use Mockito just enough without creating tests brittle to refactoring.
