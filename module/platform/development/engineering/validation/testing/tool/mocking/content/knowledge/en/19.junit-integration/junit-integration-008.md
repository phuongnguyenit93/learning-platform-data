# Combining Exception Assertions, Grouped Assertions, and Verification

> **JUnit Integration — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Java unit tests using JUnit Jupiter and Mockito often need to check **three different facets of the same scenario**: the result or exception produced by the SUT (*System Under Test*), the related properties that must all hold together, and the calls to dependencies that the SUT is allowed or forbidden to make. `assertThrows(...)`, `assertAll(...)`, and `verify(...)` answer distinct questions and should be coordinated in an appropriate order so tests remain clear and resilient to refactoring. This lesson uses mocks/stubs to isolate dependencies, assertions to validate data, `ArgumentCaptor` to inspect outgoing requests, and just-enough verification at business boundaries.

## 1. Three Layers of Assertion in One Test

Suppose a checkout service reserves inventory, charges payment, and sends a receipt. Business requirements state:

- Invalid input must be rejected **before calling any external port**.
- If inventory cannot reserve stock, the SUT must signal an error and **must not request payment**.
- If the payment gateway declines, the SUT must signal an error and **must not send a success receipt**.
- On success, the receipt must carry the right order ID, total amount, and transaction ID; the payment and notification ports must receive the right data.

We need to distinguish:

| Tool | Question the Test Is Asking | Example |
| --- | --- | --- |
| `assertThrows(ExpectedException.class, executable)` | **Did the SUT throw the expected exception type?** | Out of stock → `OutOfStockException`. |
| `assertThrowsExactly(...)` | **Is the exception type the exact class specified?** | Validation → exact `IllegalArgumentException`, no subclasses accepted. |
| `assertAll("group", ... )` | **Which independent properties must all pass together?** | Receipt has the right ID, amount, and payment reference. |
| `verify(mock).method(...)` | **Did the required interaction occur with the right arguments and count?** | `payment.charge(...)` called once. |
| `verifyNoInteractions(mock...)` | **Were forbidden ports completely untouched on this branch?** | Invalid input → no calls to inventory, payment, or email. |
| `verify(mock, never()).method(...)` | **Was one specific method never invoked?** | Do not send success notification after payment failure. |
| `ArgumentCaptor<T>` | **What exact argument did the SUT send?** | Capture `ChargeRequest` and assert its fields. |

You do not need every tool in every test. **Choose the tool based on the business question**, rather than turning every test into rigid boilerplate.

## 2. Structuring Arrange – Act – Assert – Verify

A success test has a readable structure:

```java
// Arrange — stub dependency responses, construct real SUT.
when(inventory.reserve("ORD-21", "BOOK", 2)).thenReturn(true);
when(payment.charge(any(ChargeRequest.class)))
        .thenReturn("PAY-21");

// Act — call only the SUT's public behavior.
Receipt actual = sut.checkout(validRequest());

// Assert — group related return-value properties.
assertAll("receipt",
        () -> assertEquals("ORD-21", actual.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), actual.total()),
        () -> assertEquals("PAY-21", actual.paymentId())
);

// Verify — check external boundary effects that must be protected.
verify(inventory).reserve("ORD-21", "BOOK", 2);
verify(payment).charge(any(ChargeRequest.class));
```

This is an **excerpt**; Section 6 contains the complete class, imports, and tests.

Failure branches are structured slightly differently:

```java
PaymentRejectedException failure = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

assertAll("payment failure",
        () -> assertEquals("CARD_DECLINED", failure.code()),
        () -> assertEquals("card declined", failure.getMessage())
);

verify(payment).charge(any(ChargeRequest.class));
verifyNoInteractions(notifications);
```

Here **Act sits inside the `assertThrows` lambda**. If the code throws no exception or throws the wrong type, the assertion fails. If it throws the right one, the test proceeds to assert error details and verify side effects.

### Decision flowchart

```mermaid
flowchart TD
    A[Arrange: create real SUT + stub ports] --> B{Expected scenario outcome?}
    B -->|Return value| C[Act: call SUT]
    B -->|Exception| D[Act via assertThrows]
    C --> E[assertAll on important fields]
    D --> F[Assert message / error code when part of contract]
    E --> G[Verify required effects]
    F --> G
    G --> H{Failure branch has forbidden ports?}
    H -->|Yes| I[verifyNoInteractions / never]
    H -->|No| J[Done]
    I --> J
```

## 3. `assertThrows`: Asserting Exceptions While Capturing the Error Object

JUnit Jupiter defines:

```java
<T extends Throwable> T assertThrows(
        Class<T> expectedType, Executable executable);
```

In a typical test:

```java
IllegalArgumentException failure = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalidRequest)
);

assertEquals("quantity must be positive", failure.getMessage());
```

Key points to remember:

1. The lambda `() -> sut.checkout(...)` wraps a **call to the real SUT**, not a direct call to a mock stubbed to throw.
2. `assertThrows` **returns the caught exception object** so the test can inspect error codes, messages, or causes.
3. If the code does not throw, the assertion fails.
4. If the code throws an exception **not assignable to the expected type**, the assertion fails.
5. `assertThrows(BaseException.class, ...)` accepts exceptions that are **subclasses of `BaseException`**.

### How does `assertThrowsExactly` differ?

`assertThrowsExactly(Expected.class, ...)` requires the **exact class**, rejecting subclasses. Example:

```java
// Accepts IllegalArgumentException or a subclass:
assertThrows(IllegalArgumentException.class, () -> sut.checkout(bad));

// Accepts only IllegalArgumentException itself:
assertThrowsExactly(IllegalArgumentException.class,
        () -> sut.checkout(bad));
```

Which one should you choose?

| Intent | Recommended Choice |
| --- | --- |
| Contract allows specialized subclasses of a general error type. | `assertThrows(BaseException.class, ...)` |
| API specifies the exact exception class; a subclass violates the contract. | `assertThrowsExactly(SpecificException.class, ...)` |
| Need to check message/error code/cause. | Capture the return value of either method and run assertions on it. |

In most unit tests, `assertThrows` is flexible enough. Do not enforce an exact class if subtypes are a valid API implementation. Conversely, do not assert only `RuntimeException.class` when the real requirement is `PaymentRejectedException`, because an overly broad type lets an accidental `NullPointerException` pass the test.

### Choosing the right lambda scope

Do:

```java
PaymentRejectedException error = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

verifyNoInteractions(notifications);
```

Do not cram the entire test into the lambda:

```java
// Poor test design:
assertThrows(RuntimeException.class, () -> {
    sut.checkout(validRequest());
    verify(notifications).sendReceipt(
            "buyer@example.test", "ORD-21",
            new BigDecimal("250.00"));
});
```

If you drop the specific exception type and put assertions/verifications inside the catching block, an unexpected failure from another line can be misinterpreted. A solid rule is that **the `assertThrows` lambda should wrap only the operation expected to throw**.

## 4. `assertAll`: Grouping Independent Assertions Under One Meaning

Not every failure or check involves only a single condition. After checkout, a receipt has multiple equally important properties:

```java
assertAll("checkout receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), receipt.total()),
        () -> assertEquals("PAY-21", receipt.paymentId())
);
```

Each expression is a JUnit Jupiter `Executable`. `assertAll` attempts to run **all assertions in the group**, then aggregates normal failures into a single test error (typically `MultipleFailuresError`). This helps when multiple fields are wrong: the test reports all broken fields in one run instead of stopping at the first mismatch.

### Distinguishing `assertAll` from sequential `assertEquals` calls

```java
// If ID is wrong, subsequent assertions will not run:
assertEquals("ORD-21", receipt.orderId());
assertEquals(new BigDecimal("250.00"), receipt.total());
assertEquals("PAY-21", receipt.paymentId());
```

```java
// Inside the group, JUnit continues checking the remaining fields:
assertAll("receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), receipt.total()),
        () -> assertEquals("PAY-21", receipt.paymentId())
);
```

`assertAll` **does not mean the group executes atomically**, nor does it roll back side effects. It is purely a way to **group assertions** and report multiple failures. Fatal errors such as `OutOfMemoryError` can abort execution per JUnit's handling, so never rely on an absolute "always runs everything" guarantee for arbitrary `Throwable`s.

### Group genuinely related properties

Reasonable:

```java
assertAll("payment request",
        () -> assertEquals("ORD-21", request.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), request.amount()),
        () -> assertEquals("VND", request.currency())
);
```

Less useful:

```java
// Avoid packing the SUT call, exception check,
// side-effectful verifications, and cleanup into one assertAll.
```

Keep **Arrange/Act** outside and **assertions on a single result** inside the group. When multiple independent groups are needed, nested `assertAll` blocks with clear headings work, though avoid deep nesting that makes failure messages hard to scan.

### Grouped assertions for exceptions

If a business exception carries both `code()` and a message:

```java
PaymentRejectedException error = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

assertAll("payment rejection",
        () -> assertEquals("CARD_DECLINED", error.code()),
        () -> assertEquals("card declined", error.getMessage())
);
```

There is no need for a separate group when you have only **one short assertion**. `assertAll` shines most when multiple properties of the same object are all part of the contract.

## 5. Mockito Verification: Checking Side Effects, Not Replacing Assertions

Mockito provides:

```java
verify(payment).charge(expectedCharge);
verify(notifications).sendReceipt(
        "buyer@example.test",
        "ORD-21",
        new BigDecimal("250.00")
);
```

These two lines prove that **those calls occurred with the expected arguments**. They do not by themselves prove that the receipt returned by `checkout(...)` has the right total or payment ID. Therefore, **assert the public return outcome first**, then verify external port effects.

`verify(mock).method(...)` requires **exactly one matching call** by default; you can write `times(1)` explicitly when emphasizing the contract.

### Checking forbidden calls on failure branches

Two APIs carry different meanings:

```java
verifyNoInteractions(payment, notifications);
```

means these mocks **received zero recorded invocations**. If both payment and notifications are forbidden on the out-of-stock branch, this is the clearest statement.

```java
verify(notifications, never()).sendReceipt(
        anyString(), anyString(), any(BigDecimal.class));
```

means **this method with arguments matching these conditions** was never called. Other invocations on `notifications` could still have happened; even `sendReceipt` with arguments not matching those matchers would go undetected by this check.

**Do not replace `verifyNoInteractions` with `never()` by default.** If the entire port is forbidden, choose `verifyNoInteractions`; if only **one operation** is forbidden while other operations on the same port are permitted, use `never()` for that specific method.

### Do not overuse `verifyNoMoreInteractions`

`verifyNoMoreInteractions(mock)` requires that no **unverified** invocations remain in the mock's history; using it indiscriminately locks down interactions outside the contract. Tests can break whenever the SUT adds legitimate logging, metrics, or auxiliary queries. Use it only when **all other calls are genuinely forbidden**, not after every `verify` as a ritual.

## 6. Complete Example: JUnit Jupiter + Mockito for Checkout

The test below is self-contained, using Java 17+ (`record`), JUnit Jupiter, and `mockito-junit-jupiter`. The SUT is a real object and its three dependencies are isolated with Mockito mocks.

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface InventoryPort {
        boolean reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface NotificationPort {
        void sendReceipt(String email, String orderId,
                         BigDecimal amount);
    }

    record CheckoutRequest(
            String orderId,
            String sku,
            int quantity,
            BigDecimal unitPrice,
            String email) { }

    record ChargeRequest(
            String orderId, BigDecimal amount, String currency) { }

    record Receipt(
            String orderId, BigDecimal total, String paymentId) { }

    static final class OutOfStockException extends RuntimeException {
        private final String sku;

        OutOfStockException(String sku) {
            super("insufficient stock for " + sku);
            this.sku = sku;
        }

        String sku() {
            return sku;
        }
    }

    static final class PaymentRejectedException
            extends RuntimeException {
        private final String code;

        PaymentRejectedException(String code, String message) {
            super(message);
            this.code = code;
        }

        String code() {
            return code;
        }
    }

    static final class CheckoutService {
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final NotificationPort notifications;

        CheckoutService(
                InventoryPort inventory,
                PaymentPort payment,
                NotificationPort notifications) {
            this.inventory = inventory;
            this.payment = payment;
            this.notifications = notifications;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.email() == null
                    || request.email().isBlank()) {
                throw new IllegalArgumentException(
                        "invalid checkout request");
            }

            if (request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
            if (request.unitPrice() == null
                    || request.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException(
                        "unit price must be positive");
            }

            BigDecimal total = request.unitPrice()
                    .multiply(BigDecimal.valueOf(request.quantity()));

            if (!inventory.reserve(
                    request.orderId(),
                    request.sku(),
                    request.quantity())) {
                throw new OutOfStockException(request.sku());
            }

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total, "VND");
            String paymentId = payment.charge(charge);

            notifications.sendReceipt(
                    request.email(), request.orderId(), total);

            return new Receipt(request.orderId(), total, paymentId);
        }
    }

    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock NotificationPort notifications;

    @Captor ArgumentCaptor<ChargeRequest> chargeCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Real SUT; fake dependencies are created per test.
        sut = new CheckoutService(
                inventory, payment, notifications);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORD-21", "BOOK", 2,
                new BigDecimal("125.00"),
                "buyer@example.test");
    }

    @Test
    void success_groupsAssertionsAndVerifiesRequest() {
        // Arrange
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(any(ChargeRequest.class)))
                .thenReturn("PAY-21");

        // Act
        Receipt actual = sut.checkout(validRequest());

        // Group assertions on return-value properties.
        assertAll("receipt",
                () -> assertEquals("ORD-21", actual.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        actual.total()),
                () -> assertEquals("PAY-21", actual.paymentId())
        );

        // Verify interactions across the exact business ports.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verify(payment).charge(chargeCaptor.capture());

        ChargeRequest sent = chargeCaptor.getValue();
        assertAll("charge request",
                () -> assertEquals("ORD-21", sent.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        sent.amount()),
                () -> assertEquals("VND", sent.currency())
        );

        verify(notifications).sendReceipt(
                "buyer@example.test",
                "ORD-21",
                new BigDecimal("250.00"));
    }

    @Test
    void invalidInput_assertsExceptionAndNoInteractions() {
        CheckoutRequest invalid = new CheckoutRequest(
                "ORD-21", "BOOK", 0,
                new BigDecimal("125.00"),
                "buyer@example.test");

        // Validation must stop before any side effects.
        IllegalArgumentException failure = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.checkout(invalid));

        assertEquals("quantity must be positive",
                failure.getMessage());

        verifyNoInteractions(inventory, payment, notifications);
    }

    @Test
    void outOfStock_assertsErrorDetailsAndBlocksPayment() {
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(false);

        OutOfStockException failure = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validRequest()));

        assertAll("out of stock",
                () -> assertEquals("BOOK", failure.sku()),
                () -> assertEquals(
                        "insufficient stock for BOOK",
                        failure.getMessage())
        );

        // Inventory was queried; payment/email were never called.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verifyNoInteractions(payment, notifications);
    }

    @Test
    void paymentDeclined_mustNotSendReceipt() {
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(any(ChargeRequest.class)))
                .thenThrow(new PaymentRejectedException(
                        "CARD_DECLINED", "card declined"));

        PaymentRejectedException failure = assertThrows(
                PaymentRejectedException.class,
                () -> sut.checkout(validRequest()));

        assertAll("payment rejection",
                () -> assertEquals(
                        "CARD_DECLINED", failure.code()),
                () -> assertEquals(
                        "card declined", failure.getMessage())
        );

        // Prior interactions before the failure are valid.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verify(payment).charge(new ChargeRequest(
                "ORD-21", new BigDecimal("250.00"), "VND"));

        // However, no success receipt may be sent.
        verifyNoInteractions(notifications);
    }
}
```

### What was verified?

| Scenario | Assertion Type | Key Verification |
| --- | --- | --- |
| Success | `assertAll` on `Receipt` and `ChargeRequest`. | Reserved stock, charged exact request, and sent receipt. |
| Quantity `0` input | `assertThrowsExactly` + message assertion. | `verifyNoInteractions` on all three ports. |
| Out of stock | `assertThrows` + `assertAll` for SKU/message. | Queried inventory; never called payment or notifications. |
| Payment rejected | `assertThrows` + `assertAll` for code/message. | Reserved stock, requested charge; never sent receipt. |

The tests are **partitioned by business state**: early-failure branches do not stub ports that the SUT is forbidden to call. This works cleanly with strict stubbing and makes setup accurately reflect each scenario.

### A business limitation of this example

In the payment-rejected test, inventory was already reserved before the gateway threw an error. The illustrative SUT **does not yet implement releasing stock** or a saga/compensation protocol. The test only proves **no success receipt is sent after the failure**, and must not be interpreted as meaning the entire transaction was rolled back.

In a real application, if "release reservation when charge fails" is required, you must **implement that behavior in the SUT** (or an appropriate orchestrator) and add tests for releasing the reservation. Do not add a `release(...)` verification when the illustrative code does not yet have that API or behavior.

## 7. Why Separate Outcome Assertions from Verification?

Suppose a test only writes:

```java
sut.checkout(validRequest());

verify(payment).charge(any(ChargeRequest.class));
```

This test can pass even if the SUT submits a request with the wrong amount, returns a wrong receipt, or emails the wrong address. `any(ChargeRequest.class)` only says some non-`null` request was sent.

Conversely, if it only asserts:

```java
Receipt receipt = sut.checkout(validRequest());
assertEquals(new BigDecimal("250.00"), receipt.total());
```

it can miss that the SUT **never requested payment at all** or sent the receipt to the wrong destination, if production code was changed yet still fabricated a receipt from local inputs.

**Focused tests often need both perspectives:** the return value and the effects at system boundaries. Still, you do not need to verify every internal helper; select only ports with real-world side effects or clear interaction contracts.

### Three-question formula

Before writing each test, write down three answers:

1. **What is the public outcome?** A value, state change, or exception?
2. **Which properties of that outcome must all hold?** Is `assertAll` helpful?
3. **Which effects must happen or be forbidden?** Use `verify` or `verifyNoInteractions` on which ports?

If you cannot identify a boundary effect worth protecting, do not force a `verify` just to use all three tools.

## 8. `ArgumentCaptor` and Grouped Assertions

When the SUT constructs a request to pass to a dependency, the test may not have a direct reference to the created object. `ArgumentCaptor` captures that request during verification:

```java
ArgumentCaptor<ChargeRequest> captor =
        ArgumentCaptor.forClass(ChargeRequest.class);

verify(payment).charge(captor.capture());

ChargeRequest actual = captor.getValue();
assertAll("payment command",
        () -> assertEquals("ORD-21", actual.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), actual.amount()),
        () -> assertEquals("VND", actual.currency())
);
```

Order matters:

1. **The SUT performs the call** before capture.
2. `verify(payment).charge(captor.capture())` both verifies a matching call and records the argument.
3. `getValue()` retrieves the **captured value** for use in `assertAll`.
4. Do not add another `verify(payment).charge(any(...))` once you already verified that same invocation with the captor.

When `ChargeRequest` is a `record` with appropriate equality, you can replace the entire capture with:

```java
verify(payment).charge(new ChargeRequest(
        "ORD-21", new BigDecimal("250.00"), "VND"));
```

Both forms express a similar contract here. A captor is more useful when checking **many independent fields** with clear failure messages, or when a DTO does not implement content-based `equals`.

### Captors do not snapshot mutable objects

`ArgumentCaptor` stores a reference to the object that was passed. If the SUT calls a mock and subsequently mutates the object, `getValue()` may reflect **post-mutation state**, not the state at invocation time. Use immutable DTOs (`record`s with immutable components) or capture a snapshot inside a small `Answer` if a test genuinely needs to inspect state at the exact instant of invocation.

### When should you use `argThat` instead of a captor?

A short predicate can be concise:

```java
verify(payment).charge(argThat(command ->
        command != null
        && command.amount().compareTo(
                new BigDecimal("250.00")) == 0));
```

Note that `BigDecimal.equals` compares scale too; `compareTo == 0` asserts numeric equivalence only. If currency, order ID, or scale is also part of the contract, add those conditions or use a captor with multiple assertions.

## 9. Combining `assertThrows` with `verifyNoInteractions` on Failure Branches

Throwing the right exception **is not enough** to prove there were no side effects.

Consider the invalid-input handler:

```java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalid));

assertEquals("quantity must be positive",
        error.getMessage());

verifyNoInteractions(inventory, payment, notifications);
```

If code accidentally calls `inventory.reserve(...)` before validating and then throws `IllegalArgumentException`, the exception assertion still passes, yet `verifyNoInteractions(inventory, ...)` fails. This is the practical payoff of **pairing exception assertions with verification**.

By contrast, on the out-of-stock branch:

```java
OutOfStockException error = assertThrows(
        OutOfStockException.class,
        () -> sut.checkout(validRequest()));

verify(inventory).reserve("ORD-21", "BOOK", 2);
verifyNoInteractions(payment, notifications);
```

Do not pass `inventory` into `verifyNoInteractions(...)` on this branch, because querying inventory **is required** to discover stock is unavailable.

### Choosing the right mock set for negative verification

| Context | Appropriate Check |
| --- | --- |
| Validation fails before any infrastructure operation. | `verifyNoInteractions(inventory, payment, notifications)`. |
| Queried inventory, out of stock. | `verify(inventory)...` + `verifyNoInteractions(payment, notifications)`. |
| Queried inventory and attempted charge, gateway declined. | `verify(inventory)...` + `verify(payment)...` + `verifyNoInteractions(notifications)`. |
| Logs error to an audit port, but must never send email. | Only `verifyNoInteractions(notifications)`; do not forbid valid auditing. |
| Notification port has several methods; only `sendReceipt` is forbidden. | `verify(notifications, never()).sendReceipt(...)` with contract-appropriate matchers. |

Overly broad negative verification can miss the test's intent by forbidding allowed calls. Define forbidden boundaries based on **business state**, not on a blanket "failure branch means forbid everything".

## 10. Can `assertAll` Group Verifications?

At the API level, Mockito's `verify(...)` throws an assertion error on failure, and JUnit's `assertAll` can aggregate those failures alongside JUnit assertions:

```java
assertAll("public contract",
        () -> assertEquals(new BigDecimal("250.00"),
                receipt.total()),
        () -> verify(payment).charge(expectedCharge),
        () -> verify(notifications).sendReceipt(
                "buyer@example.test", "ORD-21",
                new BigDecimal("250.00"))
);
```

**It works, yet should not be the default.** There are three reasons:

- It mixes **value assertions** with **collaborator verifications**, making test intent harder to read in larger blocks.
- If the first verification fails, later verifications still run to aggregate errors; that only makes sense when checks are genuinely independent and do not rely on each other's setup.
- If the test also uses a captor, `verify(...capture())` must finish **before** calling `captor.getValue()`; putting both into separate lambdas introduces confusing order dependencies.

A more maintainable default style:

```java
Receipt receipt = sut.checkout(validRequest());

assertAll("receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"),
                receipt.total())
);

verify(payment).charge(expectedCharge);
verify(notifications).sendReceipt(
        "buyer@example.test", "ORD-21",
        new BigDecimal("250.00"));
```

When you truly need **multiple independent interaction errors reported in a single run**, you can group verifications separately with a clear heading, while still keeping the SUT call and data capture outside beforehand.

## 11. Avoiding False Positives When Testing Exceptions

A test checking for just any exception easily creates a false sense of security:

```java
// Too broad if the contract is payment rejection:
// assertThrows(RuntimeException.class,
//         () -> sut.checkout(validRequest()));
```

If the SUT throws `NullPointerException` due to forgetting to stub a return value, the test above still passes because `NullPointerException` is a `RuntimeException`. Catch the **specific business exception type**:

```java
PaymentRejectedException failure = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest()));

assertEquals("CARD_DECLINED", failure.code());
```

### Do not over-assert error messages when they are not part of the contract

There are two levels:

- **Stable business details:** `code() == "CARD_DECLINED"`, resource IDs, or structured causes.
- **Presentation message strings:** subject to localization, wording tweaks, or added context.

If an exact message is specified by the API, `assertEquals(...)` fits. If the message is only for debugging, check a meaningful substring or skip asserting exact wording. Do not make tests break over punctuation or phrasing changes that do not alter behavior.

### Distinguishing SUT exceptions from test-assertion failures

`assertThrows` catches exceptions thrown by its **executable block**. If the executable accidentally includes `verify(...)` or other assertions, failures can originate from the wrong place. Keep it wrapping **only a single SUT call** (or a narrow operation genuinely expected to throw).

For `CompletionStage`/`CompletableFuture` tasks, exceptions may be wrapped in `CompletionException` when calling `join()`; tests must distinguish the outer wrapper from `getCause()` when the async API contract works that way. Do not write `assertThrows(PaymentRejectedException.class, () -> future.join())` if the API actually wraps the exception.

## 12. `MockitoExtension`, Strict Stubbing, and Test Lifecycle

Consistent test structure keeps all three checking layers reliable:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock NotificationPort notifications;
    @Captor ArgumentCaptor<ChargeRequest> chargeCaptor;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                inventory, payment, notifications);
    }
}
```

With modern JUnit 5 + Mockito, `MockitoExtension` automatically initializes mocks/captors and manages strict stubbing. Unused stubs can trigger `UnnecessaryStubbingException`; invocations mismatching stubs can trigger `PotentialStubbingProblem`, depending on context.

### Why not stub everything inside `@BeforeEach`?

Misguided intent:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(inventory, payment, notifications);

    // Not every test reaches inventory and payment.
    when(inventory.reserve("ORD-21", "BOOK", 2))
            .thenReturn(true);
    when(payment.charge(any(ChargeRequest.class)))
            .thenReturn("PAY-21");
}
```

The validation test calls no ports, yet both stubs exist and can be flagged as **unused** when the strict session ends.

Better: let `@BeforeEach` only instantiate the SUT, then **stub locally per test branch**. The out-of-stock branch stubs only inventory; the payment-rejected branch stubs both inventory and payment; invalid input stubs nothing.

Do not apply `lenient()` or `reset(...)` broadly to mask unused stubs. `reset` also erases invocation history and stubbings, making tests harder to read and potentially hiding clues to bugs. Creating independent fixtures per test and declaring only needed data is far easier to maintain.

### Mock, stub, fake, and spy in this example

- `InventoryPort` and `PaymentPort` act as **stubs** when `when(...).thenReturn/thenThrow` prepares responses, and as **mocks** when tests `verify` interactions.
- `NotificationPort` is a mock observing side effects; unstubbed `void` methods on a Mockito mock perform no real side effect by default.
- A **fake** (such as an in-memory inventory) can make sense when tests read/write stock state across multiple operations; asserting fake state is often more stable than verifying an entire internal call sequence.
- A **spy** on a real object can invoke real methods and trigger side effects. There is no need to spy the SUT in this example; test the real SUT with injected dependencies.

## 13. When Does Verification Make Tests Brittle?

A success test might include dozens of checks:

```java
verify(inventory).reserve(...);
verify(payment).charge(...);
verify(notifications).sendReceipt(...);
// verify logger, metric, formatter, mapper, helper,
// and verifyNoMoreInteractions(...) on all of them...
```

Suppose the SUT changes a pricing helper or adds a metric while outputs and real side effects remain correct. Internal verifications break needlessly.

Choose **business boundaries** to check:

| Behavior | Should You Assert/Verify? | Reason |
| --- | --- | --- |
| Returned total amount | Assert with JUnit. | Public, stable output. |
| Returned transaction ID | Assert with JUnit. | Important data for caller. |
| Request sent to payment gateway | Verify or capture when truly needed. | Financially significant effect. |
| No receipt sent if charge fails | `verifyNoInteractions` on notification port. | Protects failure invariant. |
| Internal formatter called once | Usually unnecessary. | Implementation detail. |
| Logger writes a debug message | Usually unnecessary. | Not part of checkout contract. |
| Order **reserve → charge → send receipt** | `InOrder` if that sequence is a business constraint. | Protects required side-effect ordering. |

**Do not use `InOrder` merely because you have three mocks.** If ordering is an important contract, verify the essential milestones; otherwise, independent verifications are far less brittle.

## 14. Splitting Scenarios into Focused Tests

An "all-in-one" test checking invalid input, out of stock, charge failure, and success is hard to maintain because each branch requires different stubbing. Split them:

```text
checkout_success()
  → assertAll(receipt)
  → verify charge + notification

checkout_invalid_quantity()
  → assertThrowsExactly(validation)
  → verifyNoInteractions(all dependencies)

checkout_out_of_stock()
  → assertThrows(out of stock)
  → verify inventory
  → verifyNoInteractions(payment, notification)

checkout_payment_rejected()
  → assertThrows(payment rejected)
  → assertAll(error code + message)
  → verify charge attempted
  → verifyNoInteractions(notification)
```

Each test guards **one clear business branch**, so when it fails, the test name, assertion, or verification immediately pinpoints the cause.

### Do you need to test every possible exception?

Not necessarily. Pick **contract-level failure modes**: validation, out of stock, gateway rejection, or forbidden side effects. Do not write a test for every accidental exception an implementation could throw such as `NullPointerException` or `ArrayIndexOutOfBoundsException`, unless the system defines an explicit handling policy for them.

## 15. When Testing Asynchronous Code

With an asynchronous SUT, wait for completion before asserting or verifying. Hypothetical API example:

```java
CompletableFuture<Receipt> future =
        asyncCheckout.checkout(validRequest());

// Wait for the protocol to complete so results and invocations settle.
Receipt result = future.join();

assertAll("receipt",
        () -> assertEquals("ORD-21", result.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), result.total())
);

verify(payment).charge(any(ChargeRequest.class));
```

This is a **different illustrative skeleton** from the synchronous `CheckoutService` in Section 6; `asyncCheckout` assumes an SUT method returning `CompletableFuture<Receipt>`.

If the future completes exceptionally:

```java
CompletionException wrapped = assertThrows(
        CompletionException.class,
        () -> future.join()
);

assertInstanceOf(PaymentRejectedException.class, wrapped.getCause());
verifyNoInteractions(notifications);
```

This requires importing `java.util.concurrent.CompletionException` and `Assertions.assertInstanceOf`. This illustrates the case where `join()` wraps exceptions in `CompletionException`; specific async API contracts may vary.

**Caution:** `future.join()` only guarantees the future completed; if the SUT spawns additional "fire-and-forget" effects outside the future, verifying immediately can still race. API design must expose completion signals for contractually guaranteed effects. `Thread.sleep(...)` is not reliable synchronization.

## 16. Common Pitfalls and Better Approaches

| Pitfall or Anti-Pattern | Problem | Better Approach |
| --- | --- | --- |
| `assertThrows(RuntimeException.class, ...)` is too broad. | Unrelated bugs can make the test pass. | Catch the exact business exception. |
| `assertThrows` lambda contains multiple check steps. | Unclear which step threw. | Wrap only the operation expected to throw. |
| `assertAll` mixes interdependent Arrange/Act/Verify steps. | Hard-to-read failures, ambiguous order dependencies. | Group assertions on the same result after Act. |
| Only verifying `payment.charge(any())`. | Does not confirm the request carried the right amount. | Use captor, `eq`, or `argThat` matching the contract. |
| Only asserting exception on invalid input. | Could have called external ports before throwing. | Pair with `verifyNoInteractions`. |
| Calling `verifyNoInteractions(inventory)` on out-of-stock branch. | Inventory is allowed and required to be queried. | Verify inventory; forbid payment/notifications. |
| Putting all stubs in `@BeforeEach`. | Unused stubs fail under strictness. | Stub per test. |
| Calling `verifyNoMoreInteractions` in every test. | Locks down unimportant calls. | Verify contract-level effects only. |
| Using captor before running SUT. | No matching invocation to capture yet. | Act → verify/capture → assert. |
| Spying the SUT and stubbing the method under test. | Real logic never executes. | Use real SUT and mock ports. |
| Treating `assertAll` as rollback or atomic execution. | It only aggregates assertion failures. | Design state/transactions in SUT and test separately. |
| Not awaiting asynchronous completion. | Verification runs before side effects occur. | Wait deterministically for results/completion. |

### An easily missed case: mock exceptions left unhandled by the SUT

If a test declares:

```java
when(payment.charge(any(ChargeRequest.class)))
        .thenThrow(new PaymentRejectedException(
                "CARD_DECLINED", "card declined"));
```

Mockito is only **simulating a dependency failure**. Whether the SUT handles the error, translates the error code, rolls back, or propagates the exception **must be verified through real SUT execution**. Do not conclude "the SUT handles failures properly" just because `thenThrow` fires. In Section 6's example, the SUT propagates `PaymentRejectedException` to the caller; the test records that behavior and confirms no receipt is sent. A different retry or compensation policy requires its own production code and tests.

## 17. Checklist for Every New Unit Test

1. **Identify the contract:** for this input, what return value or exception is right? Which effects are permitted?
2. **Use the real SUT**, replacing only dependency ports with mocks, stubs, or fakes.
3. **Minimal Arrange:** stub only calls this branch actually uses.
4. **Act on one public behavior:** for failures use `assertThrows` or `assertThrowsExactly`.
5. **Assert structured error details** (meaningful code/fields) without over-relying on presentation messages.
6. **For outcomes with multiple key fields**, use `assertAll` to aggregate failures and aid diagnosis.
7. **Verify mandatory effects**: charging payment, sending email, publishing events, or reserving stock.
8. **Use `verifyNoInteractions` for completely forbidden ports**, without forbidding legitimate ports.
9. **If only one method is forbidden**, consider `never()` with appropriate matchers.
10. **Use `ArgumentCaptor` when the SUT builds a request needing inspection**, then assert its fields; do not capture instead of asserting.
11. **Do not lock internal helpers/logging** with verifications when they are outside the contract.
12. **Read and fix strict stubbing errors** rather than enabling `lenient()` suite-wide.
13. **Keep fixtures isolated per test** and await async tasks deterministically.
14. **Check that tests actually catch bugs**, e.g., temporarily altering an amount, skipping sending a receipt, or causing a side effect before validation to see the right assertion/verification fail (mutation testing where workflow permits).

## 18. Self-Check

**1. Does `assertThrows` return the caught exception so the test can inspect it?**  
Yes. It returns the thrown exception instance matching the expected type. You can then use `assertEquals` or `assertAll` to check error code, message, and cause per contract.

**2. How does `assertThrows(IllegalArgumentException.class, ...)` differ from `assertThrowsExactly(...)`?**  
`assertThrows` accepts subtypes of the expected class; `assertThrowsExactly` requires the exact class.

**3. Why keep only a single SUT call inside the `assertThrows` lambda?**  
To be certain the exception came from the operation under test, not from an assertion or verification placed inside the same lambda.

**4. Does `assertAll` make production operations execute like a database transaction?**  
No. It groups JUnit assertions and aggregates multiple failures; it does not roll back side effects or guarantee atomicity.

**5. After catching `OutOfStockException`, should you verify payment did not happen?**  
If the contract forbids charging when out of stock, yes. Use `verifyNoInteractions(payment)`; inventory was still queried, so do not forbid all interactions with inventory.

**6. The invalid-input branch must not touch any external port. Which checks apply?**  
`assertThrows` or `assertThrowsExactly` for the validation error, followed by `verifyNoInteractions(inventory, payment, notifications)`.

**7. Does `verify(payment).charge(any(ChargeRequest.class))` prove the charged amount is right?**  
No. It only confirms some request of that type was passed. Use an expected request object, `argThat`, or `ArgumentCaptor` with assertions.

**8. Must `verify(...)` be placed inside `assertAll(...)`?**  
No. It is usually more readable to group assertions on the return value, then verify interactions below. Only group verifications when checks are genuinely independent and error aggregation provides real value.

**9. Why not stub payment inside a validation test?**  
Because the validation branch must stop before payment; a payment stub goes unused and triggers strict stubbing warnings. Arrange should match the branch under test.

**10. If the SUT returns the right `Receipt` without calling `payment.charge(...)`, is asserting the receipt enough?**  
No, if the requirement is to actually request payment. You must verify the payment port as a separate business side effect.

**11. If `PaymentRejectedException` was thrown, can you conclude stock was released?**  
No. The exception only shows payment failed; stock release or compensation must be implemented and tested separately.

**12. In async APIs, what does `CompletableFuture.join()` typically throw when a task fails?**  
Normally a `CompletionException` wrapping the root cause (aside from special cases like cancellation). Tests should check both the outer type and its cause per contract, while awaiting completion before verifying.

**13. Are `verifyNoInteractions` and `never()` equivalent?**  
No. `verifyNoInteractions` forbids all invocations on the specified mock(s), whereas `never()` forbids only invocations matching a specific method/argument pattern.

**14. What is the single most important principle when combining JUnit and Mockito?**  
**Assert observable SUT behavior first, then verify critical side effects.** For failure branches, pair the right exception type with forbidding disallowed side effects; for success branches, use `assertAll` for related fields and a captor when inspecting constructed requests.

**Conclusion:** `assertThrows` verifies **failure paths**, `assertAll` checks **multiple properties of a result or exception**, and Mockito `verify`/`verifyNoInteractions` checks **effects at dependency boundaries**. Following the **Arrange → Act → Assert → Verify** order, stubbing per branch, avoiding overly broad matchers, and not locking down internal interactions ensures Java unit tests both catch business bugs and withstand refactoring.
