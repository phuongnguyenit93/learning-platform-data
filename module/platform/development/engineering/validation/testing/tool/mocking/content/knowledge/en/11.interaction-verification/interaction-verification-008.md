# BDD Style: `then–should`

## Learning Objectives

When writing Java unit tests with Mockito, we often see `verify(mock).method(...)` to verify that an interaction occurred. Mockito also offers **Behavior-Driven Development (BDD)** syntax: `then(mock).should().method(...)`. Both verify calls, yet the BDD style helps a test tell the story **initial conditions → action → expected outcome**.

In the **Interaction Verification** chapter of the module practicing test doubles and Mockito, this lesson helps you:

- Organize tests into three phases **Given – When – Then** without confusing them with Mockito's `when(...)` API.
- Use `BDDMockito.given(...).willReturn(...)` to arrange data and `BDDMockito.then(mock).should()` to verify behavior.
- Express cases for **once**, **multiple times**, **never called**, and **no interactions at all**.
- Combine `then–should` with `eq(...)`, `ArgumentCaptor`, and `InOrder` when part of the business contract.
- Know when to check **return values** instead of tying tests to internal calls that break easily on refactoring.

## 1. Given – When – Then Is a Test Structure, Not Three Mandatory Calls

BDD encourages describing behavior from the perspective of a system user:

| Phase | Question | Typical work in a unit test |
|---|---|---|
| **Given** | What context and preconditions exist? | Instantiate real SUT, create mocks/fakes, set up stubbing |
| **When** | What action is performed? | Invoke a method on the SUT |
| **Then** | What must be observed? | `assertEquals`, `assertThrows`, `then(mock).should()...` |

Simple form example:

```java
// Given: a dependency is configured with a response.
given(gateway.charge("ORD-7", 50_000L)).willReturn("TX-9");

// When: the real SUT executes the business action.
CheckoutResult result =
    service.checkout("ORD-7", 50_000L, "an@example.com");

// Then: check both the outcome and important interaction.
assertEquals("TX-9", result.paymentReference());
then(gateway).should().charge("ORD-7", 50_000L);
```

In this snippet, `given(...)` and `then(...)` are methods from `org.mockito.BDDMockito`. The word **When** is merely the name of a test arrangement phase; it is **not** a mandatory `when` function you must call. Statements like `assertEquals` still come from JUnit 5.

> **Key takeaway:** BDD changes how **testing intent** is expressed, without making Mockito run a different mechanism. `then(mock).should().method(...)` is fundamentally equivalent to `verify(mock).method(...)`.

## 2. From `Mockito.verify` to `BDDMockito.then–should`

These two forms check the same call to a mock:

```java
// Familiar Mockito style:
verify(receipts).send("an@example.com", receipt);

// BDD style:
then(receipts).should().send("an@example.com", receipt);
```

Here `receipts` must be a **Mockito-managed mock or spy**; `then(...).should()` does not turn a real Java object into a mock to record call history.

A common mapping table:

| Standard Mockito | BDDMockito | Meaning |
|---|---|---|
| `when(mock.load(id)).thenReturn(value)` | `given(mock.load(id)).willReturn(value)` | Stub a return value |
| `when(mock.load(id)).thenThrow(error)` | `given(mock.load(id)).willThrow(error)` | Stub an exception |
| `verify(mock).save(data)` | `then(mock).should().save(data)` | Exactly one matching call |
| `verify(mock, times(2)).save(data)` | `then(mock).should(times(2)).save(data)` | Strictly two matching calls |
| `verify(mock, never()).save(data)` | `then(mock).should(never()).save(data)` | Zero matching calls |
| `verifyNoInteractions(mock)` | `then(mock).shouldHaveNoInteractions()` | No interactions with mock |
| `verifyNoMoreInteractions(mock)` | `then(mock).shouldHaveNoMoreInteractions()` | No unverified interactions remain |

`should()` without arguments uses the default verification mode `times(1)`. Note that `should(times(2))` **counts calls matching the verification expression**, not necessarily every call to the mock.

`shouldHaveNoMoreInteractions()` can make tests sensitive to new interactions not belonging to requirements. Do not use it as a mandatory ending step in every test; use it only when **no further interactions allowed** is part of the contract.

## 3. End-to-End Example: Payment and Sending a Receipt

We need to test a service with this behavior:

1. If order ID, email is invalid, or amount is not positive: throw an error **before calling dependencies**.
2. If the payment gateway charges successfully: return the transaction ID and request sending a receipt.
3. If the payment gateway declines: propagate the exception and **do not send a receipt**.

The gateway and sender components are boundaries that can cause real side effects. In unit tests, use mocks for them while keeping **`CheckoutService` as the real object**.

**Application code (Java 17+):**

```java
record Receipt(String orderId, String paymentReference, long amount) {}

record CheckoutResult(String paymentReference, long chargedAmount) {}

interface PaymentGateway {
    String charge(String orderId, long amount);
}

interface ReceiptSender {
    void send(String email, Receipt receipt);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptSender receipts;

    CheckoutService(PaymentGateway gateway, ReceiptSender receipts) {
        this.gateway = gateway;
        this.receipts = receipts;
    }

    CheckoutResult checkout(String orderId, long amount, String email) {
        if (orderId == null || orderId.isBlank()
                || email == null || email.isBlank()
                || amount <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        String reference = gateway.charge(orderId, amount);
        receipts.send(email, new Receipt(orderId, reference, amount));
        return new CheckoutResult(reference, amount);
    }
}
```

The code above is enough to show what needs testing: payment must occur, the receipt must contain details from the payment result, and invalid requests must not be allowed to cause side effects.

## 4. BDD Test for the Happy Path

The example uses **JUnit Jupiter (JUnit 5)**, **Mockito Core**, and the **`mockito-junit-jupiter`** module. `MockitoExtension` initializes `@Mock` and `@Captor` fields before tests run.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceBddTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;
    @Captor ArgumentCaptor<Receipt> receiptCaptor;

    @Test
    void sendsReceiptWithPaymentReferenceAfterSuccessfulCharge() {
        // Given
        given(gateway.charge("ORD-7", 50_000L)).willReturn("TX-9");
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        CheckoutResult result = service.checkout(
            "ORD-7", 50_000L, "an@example.com"
        );

        // Then: returned business result is right.
        assertEquals(new CheckoutResult("TX-9", 50_000L), result);

        // Then: contract interactions occurred.
        then(gateway).should().charge("ORD-7", 50_000L);
        then(receipts).should().send(
            eq("an@example.com"),
            receiptCaptor.capture()
        );

        // Then: inspect data constructed and sent by the SUT.
        assertEquals(
            new Receipt("ORD-7", "TX-9", 50_000L),
            receiptCaptor.getValue()
        );
    }
}
```

Key points of the example:

- **Given:** `given(...).willReturn(...)` only controls the mock gateway's response. It **does not by itself verify** that the code used the response properly.
- **When:** the test calls the real `CheckoutService`, not `gateway.charge(...)` directly as the subject under test.
- **Then:** `assertEquals` checks the SUT's output, while `then(...).should()` checks interactions at the payment/receipt-sending boundaries.
- **Captor:** `receiptCaptor.capture()` captures a `Receipt` created by the SUT, allowing verification of specific fields instead of only checking `any(Receipt.class)`.

Because the matcher `receiptCaptor.capture()` is used for the second argument of `send`, the first email argument must also be expressed using the `eq("an@example.com")` matcher. Mixing direct literals and matchers causes Mockito to report `InvalidUseOfMatchersException`.

In this example, it can also be written more concisely:

```java
then(receipts).should().send(
    "an@example.com",
    new Receipt("ORD-7", "TX-9", 50_000L)
);
```

Because `Receipt` is a `record`, value comparison checks the components. Use `ArgumentCaptor` only when inspecting multiple fields, dynamically constructed arguments, or multiple calls makes the test genuinely clearer.

## 5. BDD Test for Failure: Do Not Send a Receipt

If the payment gateway declines, the SUT must **not** call `ReceiptSender`. This is an important interaction-verification case: sending a receipt when money was not collected violates business rules.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutDeclinedBddTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    @Test
    void doesNotSendReceiptWhenPaymentIsDeclined() {
        // Given
        given(gateway.charge("ORD-7", 50_000L))
            .willThrow(new PaymentDeclinedException("declined"));
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        PaymentDeclinedException failure = assertThrows(
            PaymentDeclinedException.class,
            () -> service.checkout("ORD-7", 50_000L, "an@example.com")
        );

        // Then
        org.junit.jupiter.api.Assertions.assertEquals(
            "declined", failure.getMessage()
        );
        then(gateway).should().charge("ORD-7", 50_000L);
        then(receipts).shouldHaveNoInteractions();
    }
}
```

`then(receipts).shouldHaveNoInteractions()` requires **no calls at all** to the `receipts` mock. Since a receipt must not be sent at all if payment fails, this is a sensible business requirement.

When only forbidding **one specific type of notification** while still permitting other interactions, use `should(never())` to verify that call instead of banning all interactions:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;

// Example: check no receipt was sent to this address.
then(receipts).should(never()).send(
    eq("an@example.com"),
    any(Receipt.class)
);
```

`should(never())` applies only to **calls matching the arguments**; other calls may still have happened. Meanwhile, `shouldHaveNoInteractions()` checks the entire mock without specifying methods or matchers.

## 6. BDD Test for Invalid Input

Invalid input must be rejected **before connecting to payment or sending notifications**. No gateway stubbing is needed in this case:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class CheckoutValidationBddTest {
    @Test
    void rejectsInvalidAmountWithoutCallingCollaborators() {
        // Given
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptSender receipts = mock(ReceiptSender.class);
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("ORD-7", 0, "an@example.com")
        );

        // Then
        then(gateway).shouldHaveNoInteractions();
        then(receipts).shouldHaveNoInteractions();
    }
}
```

In this test, `assertThrows` checks the validation rule; the two `then(...).shouldHaveNoInteractions()` statements check **no side effects occurred**. This is a valid reason to verify **zero interactions**, rather than just hoping a test passes on mock default values.

## 7. `should(times(n))`: When Call Count Is the Contract

With `should()`, a matching call is expected **strictly once**. When a service has retry logic or limits sending attempts, we can specify the call count explicitly:

```java
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.times;

// After the SUT actually tries sending twice in a retry scenario:
then(receipts).should(times(2)).send(
    "an@example.com",
    new Receipt("ORD-7", "TX-9", 50_000L)
);
```

The code above **assumes the SUT of a retry scenario called `send` twice**; the sample `CheckoutService` in previous sections does not retry itself, so do not put this snippet into that class's tests. `times(2)` makes sense when capping attempt count is part of the contract.

Other modes such as `atLeastOnce()` and `atMost(n)` should only be selected according to what system users expect. For instance, `atLeastOnce()` is too broad and will miss duplicate notification bugs if the true requirement is "send strictly once."

## 8. `InOrder`: Check Ordering Only When Ordering Matters

In payment business logic, **charging before sending a receipt** is a meaningful sequence. If a test genuinely needs to protect this sequence, Mockito allows combining `InOrder` with BDD syntax:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

// After CheckoutService.checkout(...) succeeded:
InOrder ordered = inOrder(gateway, receipts);

then(gateway).should(ordered).charge("ORD-7", 50_000L);
then(receipts).should(ordered).send(
    eq("an@example.com"),
    any(Receipt.class)
);
```

This checks the **relative order** of two interactions across the registered mocks. Do not use `InOrder` to assert the order of every helper or data-read operation if that order is not a requirement. A valid refactoring may change internal order without breaking business outcomes.

If the goal is simply "sent the right receipt after charging succeeded," the test in section 4 with outcome assertions and `then(...).should()` may already suffice. Add ordering checks when you want to protect the **charge-then-send rule**, not merely because the API lets you.

## 9. BDD Stubbing for `void` Methods and Spies

`given(mock.method()).willReturn(value)` fits methods **with return values**. For `void` methods, you cannot pass `send(...)` directly into `given(...)`. Mockito provides BDD syntax in the form **`willDoNothing()`**, **`willThrow(...)`**:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.willThrow;

// ReceiptSender.send(...) returns void.
willThrow(new IllegalStateException("mail service unavailable"))
    .given(receipts)
    .send(eq("an@example.com"), any(Receipt.class));
```

In the example above, the error type is an **unchecked exception**, matching the `void send(...)` signature which declares no checked exception. If you try `willThrow(new IOException(...))` for a method without `throws IOException`, Mockito rejects it because a **checked exception does not match the contract**.

For pure mocks, `void` methods **do nothing** by default; there is no need for `willDoNothing()` just to recreate default behavior. With spies, `willDoNothing().given(spy).someVoidMethod(...)` can prevent real methods from causing side effects, though consider mocking the dependency outright when the goal is isolating I/O.

Specifically with spies, `given(spy.realMethod()).willReturn(value)` can still **invoke the real method during the Given phase**. To stub a spy without running that method during setup, use the form:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.willReturn;
import static org.mockito.Mockito.spy;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<String>());

// given(names.get(0)).willReturn("An") would call the real get(0)
// and throw IndexOutOfBoundsException since the list is empty.
willReturn("An").given(names).get(0);
assertEquals("An", names.get(0));
```

This is a concrete example of the BDD syntax corresponding to `doReturn("An").when(names).get(0)`. Mockito does not call the real `get(0)` when configuring the stub with `willReturn(...).given(...)`. The BDD syntax does not eliminate the other risks of partial mocking: unstubbed methods still run real logic.

## 10. When BDD Tests Become Brittle: "Just-Enough" Verification

BDD style does not force you to use `then(...).should()` in every test. A test can be completely valid when **Then has only assertions** on the output:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculator {
    int discount(int subtotal) {
        return subtotal / 10;
    }
}

class DiscountCalculatorBddTest {
    @Test
    void calculatesTenPercentDiscount() {
        // Given
        DiscountCalculator calculator = new DiscountCalculator();

        // When
        int discount = calculator.discount(1_000);

        // Then
        assertEquals(100, discount);
    }
}
```

The example above illustrates a pure algorithm with a real `DiscountCalculator`. Because there are no side effects or interaction contracts, adding mocks only makes the test harder to read.

Signs a BDD test is over-verifying:

- After asserting business outcomes, the test also calls `then(...).should()` for every repository or helper call, even though those calls can change freely during refactoring.
- Using `shouldHaveNoMoreInteractions()` on every mock just to "be clean," causing tests to fail when a valid call is added.
- Using `InOrder` to lock down the sequence of internal calculation steps not specified in the contract.
- Having only `then(mock).should().method(...)` without checking necessary outputs; for instance, the gateway returns the right transaction ID while the SUT returns the wrong one, yet the test can still pass.
- Using `anyString()` or `any(Receipt.class)` on critical arguments, preventing the test from catching wrong email, ID, or amount.

Classify clearly **observable behavior** vs. **implementation details**:

| What needs protection | Usually appropriate check | Avoid |
|---|---|---|
| `CheckoutService` returns the right transaction ID | `assertEquals(expected, result)` | Only verifying the gateway was called |
| Do not send receipt if charging fails | `then(receipts).shouldHaveNoInteractions()` | Only asserting the exception while ignoring side effects |
| Receipt must be sent to exact email with right data | `then(receipts).should().send(...)` or captor | `anyString()` for email when email is part of the contract |
| Retry at most three times | `then(gateway).should(times(3)).charge(...)` if SUT retries | `atLeastOnce()` when a limit must exist |
| A helper called twice due to current code structure | Usually **no need to verify** | Coupling to internal call counts |

### BDD Still Needs External Outcome Testing

Confirming `then(receipts).should().send(...)` only proves the **SUT called the mock** with matching arguments. It **does not prove a real email reached an inbox**. Sending over SMTP, HTTP, databases, or message brokers requires proper integration tests with real adapters.

Likewise, Mockito does not automatically validate whether a test checks the right requirements. If you stub `given(gateway.charge(...)).willReturn("TX-9")` and only verify the gateway was called, a bug like `return new CheckoutResult("WRONG", amount)` can slip through. Asserting on `CheckoutResult` is what protects the SUT's output.

## 11. Checklist When Writing Tests in BDD

1. **Name the behavior:** `doesNotSendReceiptWhenPaymentIsDeclined` is clearer than `testCheckout2`.
2. **Clear Given:** stub only dependencies the SUT actually uses; avoid sprawling stubs or accidentally relying on `null`/`0` defaults.
3. **When invokes only the behavior under test:** keep the SUT real, mock external dependencies.
4. **Then checks the contract:** assert outcomes/state first; verify interactions when they carry business meaning.
5. **Choose matchers just tight enough:** concrete values or `eq` for IDs/emails; captors when inspecting SUT-created objects.
6. **Check negative cases:** e.g., must not send a receipt when payment is declined.
7. **Do not measure quality by number of `should()` lines:** a good test catches necessary bugs without turning red on valid refactors.

You can also apply **manual mutation checking**: temporarily remove the `receipts.send(...)` call in the success branch. The test in section 4 must FAIL on `then(receipts).should().send(...)`. Or change the transaction ID inside `CheckoutResult`; the `assertEquals` test must FAIL. After observing, **restore the correct code** and confirm the tests PASS. Each mutation exposes a different kind of contract.

## 12. Self-Check Knowledge

**Question 1.** Which syntax is equivalent in meaning to `verify(notifier).send(email, message)`?

**Answer:** `then(notifier).should().send(email, message)`, with `then` imported from `org.mockito.BDDMockito`. Both require one matching call.

**Question 2.** In the Given–When–Then structure, must `BDDMockito.given(...)` and `BDDMockito.then(...)` appear in every test?

**Answer:** No. Given–When–Then is a way of organizing content; for pure functions, Given may only construct data and Then only need `assertEquals`.

**Question 3.** A test needs to protect **no calls at all** to sender when payment fails. What should be used?

**Answer:** `then(sender).shouldHaveNoInteractions()`. If forbidding only one specific call, use `then(sender).should(never()).send(...)`.

**Question 4.** What does `then(gateway).should(times(2)).charge("ORD-7", 50_000L)` check?

**Answer:** Strictly two `charge` calls with matching arguments. Use only if invocation count is a requirement, such as a retry limit.

**Question 5.** Can you write `given(sender.send(...)).willThrow(error)` for a `void`-returning `send`?

**Answer:** No. For `void`, use `willThrow(error).given(sender).send(...)`, and checked exceptions must be compatible with the method's `throws` clause.

**Question 6.** Why might `then(receipts).should().send(anyString(), any(Receipt.class))` be insufficient for the receipt-sending requirement?

**Answer:** It does not verify **the right email and receipt contents**. If arguments are part of the contract, use concrete comparisons, `eq`, or `ArgumentCaptor`.

### Takeaways

- **Given – When – Then** is a way of telling a test story: preconditions → action → outcome.
- `BDDMockito.given(...).willReturn(...)` is **stubbing**; `BDDMockito.then(mock).should()...` is **verification**. They do not replace JUnit assertions.
- `then(mock).should()` is equivalent in meaning to `verify(mock)`; `should(times(n))`, `should(never())`, and `shouldHaveNoInteractions()` express different interaction contracts.
- Verify the **real SUT** on business outcomes and meaningful side effects; avoid verifying every helper or using `shouldHaveNoMoreInteractions()` unnecessarily.
- `ArgumentCaptor`, matchers, and `InOrder` are supplementary tools when data or order is part of the contract, not mandatory elements in every BDD test.
