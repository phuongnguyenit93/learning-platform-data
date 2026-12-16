# Runtime Exceptions and Business Error-Handling Branches

## 1. Why Proactively Test Exceptions?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies when writing Java unit tests. In the **Exceptions and `void` Methods** chapter, beyond testing successful outcomes, we need to answer an important question: **when a dependency throws a runtime exception, how must the service handle it and what must it never do?**

For example, a payment processing service may encounter at least three distinct scenarios:

- **Payment declined:** the payment gateway gives a valid response, but the business outcome is `DECLINED`. The service may raise a `PaymentDeclinedException` and not send a receipt.
- **Payment gateway timeout:** the service does not yet know whether the transaction completed. It may record a reconciliation/retry request and return a `RETRY_REQUIRED` status according to a defined contract.
- **Receipt sender fails:** the money may already have been accepted, but sending the notification fails. This error does not mean payment failed and requires a separate handling policy.

Unit tests with mocks help **create each failure condition accurately** and observe the service's handling branch without connecting to a real bank or email server. Mockito provides `thenThrow(...)` for value-returning calls and `doThrow(...)` for `void` methods; JUnit Jupiter provides `assertThrows(...)` to check exceptions reaching the caller. On error branches, `verify(...)` and `verifyNoInteractions(...)` help guard critical side effects.

After this lesson, you will be able to:

1. Distinguish **runtime exceptions raised by dependencies** from **business exceptions that the service decides to throw**.
2. Use `when(...).thenThrow(...)` to simulate errors from value-returning methods.
3. Use `doThrow(...).when(mock).voidMethod(...)` to simulate errors from `void` methods.
4. Write `assertThrows` tests for errors that must propagate out and result assertions for errors handled by the service.
5. Verify that notifications are not sent, data is not written, or charges are not made when an error branch forbids those actions.
6. Avoid turning a test into a mirror of internal implementation steps that makes it brittle during refactoring.

> **Scope:** the examples use Java 17+, JUnit Jupiter, and Mockito. Retry, compensation, and reconciliation rules here are simplified to focus on testing; they are not a complete implementation of a production payment system.

## 2. Identifying Business Errors, Technical Errors, and Exceptions in Java

Java distinguishes **checked exceptions** and **unchecked exceptions**. `RuntimeException` and its subclasses are **unchecked**: methods are not required to declare `throws` and callers are not required to `catch` at compile time. Classes like `IOException` are **checked exceptions** (aside from exceptions in the unchecked branch), so signatures or callers must follow Java's compilation rules.

However, **"runtime exception" does not mean "programming bug" or "technical error"**. A system may use a class extending `RuntimeException` to express a rejected business outcome; whether to use an exception or a result type like `Result` depends on the API contract.

| Scenario | Model in the example | What the service should do |
| --- | --- | --- |
| Order has an invalid amount | `IllegalArgumentException`, thrown by the service | Reject before calling dependencies |
| Payment gateway returns `DECLINED` | Valid return value | Convert to `PaymentDeclinedException` per contract and do not send receipt |
| Payment gateway throws `PaymentTimeoutException` | Runtime exception from dependency | Record reconciliation/retry request; return `RETRY_REQUIRED` |
| Receipt sender throws `ReceiptSendException` | Runtime exception from `void` method | Propagate exception outward per demo contract; do not treat as gateway timeout |
| Reconciliation recorder throws error | Runtime exception from `void` method | If uncaught, continue propagating outward |

The key point: **how each error is handled is a business decision**, and it must be stated clearly before writing `when` or `verify`. You should not catch every `RuntimeException` and return a fake success status just to make tests pass easily.

### Expected behavior flow

~~~mermaid
flowchart TD
    A["process(order)"] --> V{"Valid order?"}
    V -->|No| E["Throw IllegalArgumentException"]
    V -->|Yes| P["PaymentPort.charge(...)"]
    P -->|APPROVED| R["ReceiptSender.sendReceipt(...)"]
    R -->|Success| S["Return COMPLETE"]
    R -->|ReceiptSendException| X["Propagate receipt send error"]
    P -->|DECLINED| D["Throw PaymentDeclinedException"]
    P -->|PaymentTimeoutException| L["RetryAudit.recordRetryRequired(...)"]
    L -->|Success| T["Return RETRY_REQUIRED"]
    L -->|Throws error| U["Propagate reconciliation recording error"]
~~~

The diagram is the **example's contract**, not a fully resilient payment workflow. When a timeout occurs, the external transaction state may be unknown; a real implementation needs a unique transaction ID, idempotency, and reconciliation before deciding to charge again.

## 3. Application Example: PurchaseService and Three Dependency Boundaries

To keep unit tests focused on orchestration logic, we define small dependency ports. `PaymentPort` returns a payment outcome or can throw a runtime exception. `ReceiptSender` and `RetryAudit` are both `void` methods with side effects in production.

~~~java
package example.purchase;

record PurchaseOrder(String id, long totalCents) {}

enum PaymentOutcome {
    APPROVED, DECLINED
}

enum ProcessStatus {
    COMPLETE, RETRY_REQUIRED
}

interface PaymentPort {
    PaymentOutcome charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void sendReceipt(String orderId);
}

interface RetryAudit {
    void recordRetryRequired(String orderId, String reason);
}

final class PaymentTimeoutException extends RuntimeException {
    PaymentTimeoutException(String message) {
        super(message);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}

final class ReceiptSendException extends RuntimeException {
    ReceiptSendException(String message) {
        super(message);
    }
}
~~~

The service must distinguish a **payment gateway** timeout from a receipt sender failure. Therefore, `try/catch` wraps only the `payments.charge(...)` call, instead of wrapping all side effects:

~~~java
package example.purchase;

final class PurchaseService {
    private final PaymentPort payments;
    private final ReceiptSender receipts;
    private final RetryAudit audit;

    PurchaseService(
        PaymentPort payments,
        ReceiptSender receipts,
        RetryAudit audit
    ) {
        this.payments = payments;
        this.receipts = receipts;
        this.audit = audit;
    }

    ProcessStatus process(PurchaseOrder order) {
        if (order == null
                || order.id() == null
                || order.id().isBlank()
                || order.totalCents() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        PaymentOutcome outcome;
        try {
            outcome = payments.charge(
                order.id(), order.totalCents()
            );
        } catch (PaymentTimeoutException ex) {
            audit.recordRetryRequired(order.id(), ex.getMessage());
            return ProcessStatus.RETRY_REQUIRED;
        }

        if (outcome == PaymentOutcome.DECLINED) {
            throw new PaymentDeclinedException(order.id());
        }
        if (outcome != PaymentOutcome.APPROVED) {
            throw new IllegalStateException("Unexpected payment result");
        }

        receipts.sendReceipt(order.id());
        return ProcessStatus.COMPLETE;
    }
}
~~~

Reading `process(...)` from a contract perspective:

- Invalid data is blocked **before** calling any external port.
- If `DECLINED` is received, the service throws a business exception; this is **not an exception thrown by PaymentPort**.
- Only `PaymentTimeoutException` from `charge(...)` is turned into a reconciliation recording request and `RETRY_REQUIRED` status.
- `ReceiptSendException` raised in `sendReceipt(...)` is outside `try/catch`; it propagates to the caller.
- Errors in `audit.recordRetryRequired(...)` also propagate to the caller because the example defines no recovery mechanism for audit failure.

In unit tests, we do not create a real payment adapter, send emails, or write to a real audit system. We use the **real `PurchaseService` object** together with Mockito mocks for the three dependencies. Thus, the tests execute the actual branching logic without depending on I/O.

## 4. Concise Test Environment Configuration

The tests below use JUnit Jupiter (JUnit 5 or a version compatible with the running Java) and Mockito with `mockito-junit-jupiter`. If the project uses Spring Boot, test dependencies are typically managed via `spring-boot-starter-test`. In a plain Java project, you must declare compatible test dependencies, test runner, and JUnit Platform.

Example test class in `src/test/java/example/purchase/PurchaseServiceTest.java`:

~~~java
package example.purchase;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock PaymentPort payments;
    @Mock ReceiptSender receipts;
    @Mock RetryAudit audit;

    private PurchaseService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseService(payments, receipts, audit);
    }

    // The @Test methods in the sections below go here.
}
~~~

`MockitoExtension` initializes the `@Mock` fields for each test; `setUp()` builds the real service with those exact mocks. You can call `mock(PaymentPort.class)` yourself and pass it via constructor if you do not want to use the extension. **You do not need `@SpringBootTest`** to test error branches of a plain Java class.

## 5. Testing the Success Branch Before Testing Failures

Let's establish a normal behavior for reference. When the payment gateway returns `APPROVED`, the service must return `COMPLETE` and send exactly one receipt request:

~~~java
@Test
void approvedPaymentSendsReceiptOnce() {
    PurchaseOrder order = new PurchaseOrder("ORD-1", 9_000L);
    when(payments.charge("ORD-1", 9_000L))
        .thenReturn(PaymentOutcome.APPROVED);

    ProcessStatus status = service.process(order);

    assertEquals(ProcessStatus.COMPLETE, status);
    verify(payments).charge("ORD-1", 9_000L);
    verify(receipts).sendReceipt("ORD-1");
    verifyNoInteractions(audit);
}
~~~

In this test:

- `when(...).thenReturn(...)` provides a fixed response; that is **stubbing**, not an assertion.
- `assertEquals(...)` checks the public outcome.
- `verify(receipts).sendReceipt(...)` verifies one matching call by default. This is a business requirement worth checking because a receipt must not be sent multiple times for a single processing run.
- `verifyNoInteractions(audit)` expresses the rule: a successful payment does not need to record a retry request.

You do not need to stub the `void` method `sendReceipt` for it to "work" on a normal Mockito mock. By default, a `void` call creates no real side effect, yet it is still recorded for verification.

## 6. Business Error Branch: DECLINED Response and Service-Thrown Exception

The payment gateway can process the request normally yet **decline the payment**. In the example contract, `PaymentPort` returns `PaymentOutcome.DECLINED`; `PurchaseService` itself turns that response into `PaymentDeclinedException`.

~~~java
@Test
void declinedPaymentThrowsBusinessExceptionAndSendsNothing() {
    PurchaseOrder order = new PurchaseOrder("ORD-2", 9_000L);
    when(payments.charge("ORD-2", 9_000L))
        .thenReturn(PaymentOutcome.DECLINED);

    PaymentDeclinedException thrown = assertThrows(
        PaymentDeclinedException.class,
        () -> service.process(order)
    );

    assertEquals("Payment declined: ORD-2", thrown.getMessage());
    verify(payments).charge("ORD-2", 9_000L);
    verifyNoInteractions(receipts, audit);
}
~~~

Why does the test need multiple checks?

1. `assertThrows(PaymentDeclinedException.class, ...)` verifies **the exception type that reached the caller**, not just that the test code ran.
2. `assertEquals(...)` checks a stable detail of the exception contract in the example: the order ID is included in the message.
3. `verifyNoInteractions(receipts, audit)` verifies **no forbidden side effects**: no success receipt sent, and no retry request recorded for a case known to be declined.

**Only use `verifyNoInteractions` on dependencies that truly must not be called.** `payments` was of course called to learn that the payment was declined, so `verifyNoInteractions(payments)` here would be wrong.

If your system chooses to return a `DECLINED` result type instead of throwing an exception, the test must adhere to that contract as well. Do not force exceptions into a service just to use `assertThrows`.

### assertThrows accepts subclasses

`assertThrows(PaymentDeclinedException.class, ...)` succeeds if the code throws that exact type or **a subclass** of the expected type. When the requirement strictly mandates the exact class, JUnit Jupiter has `assertThrowsExactly(...)`:

~~~java
assertThrowsExactly(
    PaymentDeclinedException.class,
    () -> service.process(new PurchaseOrder("ORD-2", 9_000L))
);
~~~

The illustration above assumes the `DECLINED` stubbing was already set up in the same test. Only use the `Exactly` version when the exact exception class is an important part of the contract; most tests do not need a constraint that tight.

## 7. Using thenThrow to Produce a Runtime Exception from a Value-Returning Method

When the payment gateway times out, we want **the `payments.charge(...)` dependency itself to throw an error**, rather than returning `DECLINED`. For value-returning methods, Mockito supports:

~~~java
when(payments.charge("ORD-3", 9_000L))
    .thenThrow(new PaymentTimeoutException("gateway timeout"));
~~~

This is a **runtime exception** that the test deliberately configures as the mock's response. When the service calls `charge("ORD-3", 9_000L)`, Mockito throws the exception and the real code in `PurchaseService` runs the `catch (PaymentTimeoutException ex)` branch.

Complete test:

~~~java
@Test
void gatewayTimeoutRecordsRetryAndReturnsPending() {
    PurchaseOrder order = new PurchaseOrder("ORD-3", 9_000L);
    when(payments.charge("ORD-3", 9_000L))
        .thenThrow(new PaymentTimeoutException("gateway timeout"));

    ProcessStatus status = service.process(order);

    assertEquals(ProcessStatus.RETRY_REQUIRED, status);
    verify(payments).charge("ORD-3", 9_000L);
    verify(audit).recordRetryRequired(
        "ORD-3", "gateway timeout"
    );
    verifyNoInteractions(receipts);
}
~~~

Notable point: **the test does not use `assertThrows`** because the contract specifies that `PurchaseService` **catches** `PaymentTimeoutException` and returns `RETRY_REQUIRED`. If the test wrote `assertThrows(PaymentTimeoutException.class, () -> service.process(order))`, it would fail against correct code; the exception only occurs **inside the dependency** and is already handled by the service.

This is an important distinction between:

| Configured call | What the unit test needs to observe |
| --- | --- |
| `payments.charge(...)` **throws** `PaymentTimeoutException` | Service translates the error into `RETRY_REQUIRED` and requests recording reconciliation |
| `service.process(...)` **throws outward** `PaymentDeclinedException` | Caller receives the right exception; forbidden side effects do not occur |
| `receipts.sendReceipt(...)` **throws** `ReceiptSendException` | Does the service propagate that error outward per the contract? |

### When you need to check details passed through an error branch

With two simple parameters, `verify(audit).recordRetryRequired("ORD-3", "gateway timeout")` is sufficient. If the reason is generated dynamically and the test only cares about essential content, you can use `ArgumentCaptor`:

~~~java
ArgumentCaptor<String> reason =
    ArgumentCaptor.forClass(String.class);

verify(audit).recordRetryRequired(
    eq("ORD-3"), reason.capture()
);

assertTrue(reason.getValue().contains("timeout"));
~~~

This snippet replaces the literal audit verification in the test above; do not use both at the same time unnecessarily. Because `capture()` is an argument matcher, the order ID parameter must also use `eq("ORD-3")`. The captor gives us **the data passed to the mock**; it does not prove that the real audit system successfully logged it.

## 8. Using doThrow for void Methods

Suppose the payment gateway already approved the transaction, but the receipt sender encounters an error. Because `ReceiptSender.sendReceipt(...)` is `void`, you cannot write:

~~~java
// Does not compile: when(...) requires a value-returning expression.
when(receipts.sendReceipt("ORD-4"))
    .thenThrow(new ReceiptSendException("mailer unavailable"));
~~~

With Mockito, use the `doThrow(...).when(mock).voidMethod(...)` family of methods:

~~~java
doThrow(new ReceiptSendException("mailer unavailable"))
    .when(receipts)
    .sendReceipt("ORD-4");
~~~

When the service calls `sendReceipt("ORD-4")`, Mockito throws `ReceiptSendException`. This is not "real receipt sending broken", but **a test condition created at the boundary**.

~~~java
@Test
void receiptFailurePropagatesAfterApprovedPayment() {
    PurchaseOrder order = new PurchaseOrder("ORD-4", 9_000L);
    when(payments.charge("ORD-4", 9_000L))
        .thenReturn(PaymentOutcome.APPROVED);
    doThrow(new ReceiptSendException("mailer unavailable"))
        .when(receipts).sendReceipt("ORD-4");

    ReceiptSendException thrown = assertThrows(
        ReceiptSendException.class,
        () -> service.process(order)
    );

    assertEquals("mailer unavailable", thrown.getMessage());
    verify(payments).charge("ORD-4", 9_000L);
    verify(receipts).sendReceipt("ORD-4");
    verifyNoInteractions(audit);
}
~~~

**Two important things:**

- `verify(receipts).sendReceipt("ORD-4")` still succeeds even though the mock threw an error on the call. Mockito records **that an interaction was performed**; ending the call with an exception does not erase it from history.
- The test above **does not prove that the payment was reversed** or that an email was actually sent. `payments.charge(...)` already returned `APPROVED` before the failure in `receipts`; if production needs a compensation mechanism, there must be a separate contract, code, and tests for that mechanism.

### Is doNothing necessary?

On a regular Mockito mock, an unstubbed `void` method **does nothing** by default:

~~~java
ReceiptSender receipts = mock(ReceiptSender.class);

receipts.sendReceipt("ORD-5");
verify(receipts).sendReceipt("ORD-5");
~~~

Therefore, `doNothing().when(receipts).sendReceipt("ORD-5")` is usually **redundant** stubbing. Using `doNothing()` makes more sense when working with a spy or when needing to configure an explicit sequence of behaviors across calls.

## 9. Testing Invalid Data: Errors Must Occur Before Side Effects

If the order is invalid, the service must not call the payment gateway, must not send a receipt, and must not write an audit:

~~~java
@Test
void invalidOrderFailsBeforeTouchingDependencies() {
    PurchaseOrder invalid = new PurchaseOrder("ORD-0", 0L);

    IllegalArgumentException thrown = assertThrows(
        IllegalArgumentException.class,
        () -> service.process(invalid)
    );

    assertEquals("Invalid order", thrown.getMessage());
    verifyNoInteractions(payments, receipts, audit);
}
~~~

Here, **there is no need to stub** any mock. If a test stubs a payment outcome and then the code rejects the order before calling the gateway, `MockitoExtension` in strict mode can report **unnecessary stubbing**. That report helps catch redundant setup.

This test illustrates why **exceptions** and **negative interaction checks** must be combined. `assertThrows` alone could stay green even if the service accidentally sent a charge request before validating the data. For a risky operation, `verifyNoInteractions(payments, receipts, audit)` confirms the condition "no external side effects".

When only **one** action is forbidden, `verify(mock, never()).method(...)` may express it more accurately. `verifyNoInteractions(mock)` forbids **any interaction** with that mock. Choose the verification matching the requirement to avoid forbidding other calls that are legitimately allowed.

## 10. What If the Error-Handling Branch's Own void Method Throws an Exception?

In the timeout branch, `RetryAudit.recordRetryRequired(...)` is also a `void` method. We can simulate a failure from the audit system using `doThrow`:

~~~java
@Test
void auditFailurePropagatesWhenRecordingRetry() {
    PurchaseOrder order = new PurchaseOrder("ORD-5", 9_000L);
    when(payments.charge("ORD-5", 9_000L))
        .thenThrow(new PaymentTimeoutException("gateway timeout"));
    doThrow(new IllegalStateException("audit unavailable"))
        .when(audit)
        .recordRetryRequired("ORD-5", "gateway timeout");

    IllegalStateException thrown = assertThrows(
        IllegalStateException.class,
        () -> service.process(order)
    );

    assertEquals("audit unavailable", thrown.getMessage());
    verify(payments).charge("ORD-5", 9_000L);
    verify(audit).recordRetryRequired(
        "ORD-5", "gateway timeout"
    );
    verifyNoInteractions(receipts);
}
~~~

In the example, `PurchaseService` has no `try/catch` for `audit.recordRetryRequired(...)`, so the audit exception propagates out. **This test should not expect `RETRY_REQUIRED`**, because `process(...)` exited via exception before reaching the `return` line.

In a real application, if recording reconciliation fails while the system must still preserve transaction information, a reliable design is needed (such as durable storage, retry, outbox, or out-of-band reconciliation) along with corresponding integration tests. Unit tests with mocks only verify **the class's orchestration logic**.

## 11. thenThrow, doThrow, doAnswer, and Checked Exceptions

### Choosing syntax by method type

| Need | Common syntax | Notes |
| --- | --- | --- |
| **Value-returning** method needs to throw an error | `when(mock.method(...)).thenThrow(exception)` | Clear and natural |
| **`void`** method needs to throw an error | `doThrow(exception).when(mock).voidMethod(...)` | Cannot use `when(voidCall)` |
| Spy or call where stubbing might execute the real method | `doThrow(...).when(spy).method(...)` | Avoids calling the real method during setup |
| Response varies by parameters | `thenAnswer(invocation -> ...)` or `doAnswer(...)` | Use only when response logic is simple and intentional |
| A call throws an error the first time, succeeds the next | Chain `thenThrow(...).thenReturn(...)` | Fits when **per-call behavior itself** is what needs testing |

Example of a value-returning method with two consecutive responses:

~~~java
when(payments.charge("ORD-6", 9_000L))
    .thenThrow(new PaymentTimeoutException("temporary failure"))
    .thenReturn(PaymentOutcome.APPROVED);
~~~

The two responses above apply to **two calls matching the same set of arguments**. They do not automatically make `PurchaseService.process(...)` try calling a second time, because the current service code only makes one `charge(...)` call per `process(...)` invocation. Do not write a "retry" test using only a response chain and then conclude the service implemented retry; to test retry, the real code must perform retry and the test must observe that behavior.

An example of an input-dependent response:

~~~java
when(payments.charge(anyString(), anyLong()))
    .thenAnswer(invocation -> {
        long amount = invocation.getArgument(1, Long.class);
        if (amount > 100_000L) {
            throw new PaymentTimeoutException("simulated timeout");
        }
        return PaymentOutcome.APPROVED;
    });
~~~

`getArgument(1, Long.class)` retrieves the second argument (the `long` value boxed as `Long`). If a test only needs one order ID and one exception, `thenThrow(...)` is simpler; there is no need to use `Answer` to rebuild a whole fake system.

### Checked exceptions must match the signature

Because `PaymentPort.charge(...)` **does not declare checked exceptions**, Mockito does not allow stubbing it with an arbitrary checked exception:

~~~java
// Invalid with the example's charge(...) signature:
// Mockito will report that the checked exception is invalid for this method.
when(payments.charge("ORD-7", 9_000L))
    .thenThrow(new java.io.IOException("I/O error"));
~~~

To test `IOException`, you need an interface that actually declares `throws IOException`, or handle that error inside the adapter and convert it into a contract exception such as `PaymentTimeoutException`. With `RuntimeException` and its subclasses, Java does not require declaring `throws`.

### A spy can invoke real code right during stubbing

With `spy(realObject)`, the syntax `when(spy.method()).thenThrow(...)` can **call the real method at setup time**, before the Act step. If the method performs I/O or mutates state, the test becomes unpredictable. When a spy is truly needed, consider `doThrow(...).when(spy).method(...)`. Do not spy directly on `PurchaseService` itself just to control a private/helper method; separating dependencies at boundaries usually yields more readable and less fragile tests.

## 12. What assertThrows Can and Cannot Prove

JUnit Jupiter provides `assertThrows(ExpectedType.class, executable)`. If the executable:

- **Throws the expected exception or a subtype:** the assertion succeeds and returns the exception for further checks.
- **Throws no exception:** the assertion fails.
- **Throws a different type that is not a subtype:** the assertion fails.

Example:

~~~java
PaymentDeclinedException thrown = assertThrows(
    PaymentDeclinedException.class,
    () -> service.process(order)
);

assertEquals("Payment declined: ORD-2", thrown.getMessage());
~~~

`assertThrows` **executes the lambda exactly once**; if you later call `service.process(order)` again to verify the message, you may accidentally create extra calls to dependencies. Inspect the interaction history **after the single execution in the lambda**, rather than re-running the action just to check more things.

`assertThrows` does not by itself prove:

- That no external operation was performed before the exception appeared.
- That database state was rolled back.
- Which dependency the exception originated from.
- That a retry request or external notification has completed.

Those require additional state assertions, `verify`, fakes, or integration tests depending on the contract.

### When you need to check cause

In a system, a service may wrap a technical exception into a domain exception:

~~~java
try {
    return externalCall();
} catch (PaymentTimeoutException ex) {
    throw new PaymentProcessingException("Cannot process payment", ex);
}
~~~

If the real code has a contract to **preserve the original cause**, the test can do:

~~~java
PaymentProcessingException thrown = assertThrows(
    PaymentProcessingException.class,
    () -> service.process(order)
);

assertInstanceOf(PaymentTimeoutException.class, thrown.getCause());
~~~

These code snippets only illustrate an alternative design option: `externalCall` and `PaymentProcessingException` would need to be defined if implemented; **do not paste them verbatim into Section 3's `PurchaseService`**, because the current service handles timeout with `RETRY_REQUIRED`. The goal is to distinguish **catching/translating an exception** from **propagating an exception as-is**.

## 13. Verifying Just Enough Interactions So Tests Are Not Brittle

Error branches are where order or absence of side effects matters. However, you should not verify every call just because you can.

| Business-valuable requirement | What the test should check | Constraints usually unnecessary |
| --- | --- | --- |
| Invalid order must not be charged | `verifyNoInteractions(payments)` | Verifying each internal validation step |
| Declined payment must not send receipt | `verifyNoInteractions(receipts)` | Forbidding every getter or value object |
| Timeout must record reconciliation request | `verify(audit).recordRetryRequired(id, reason)` | Verifying internal string-formatting order |
| Send receipt only when approved | Assert result and verify `sendReceipt` on success branch | Verifying every amount-calculation helper |
| Receipt failure must not become "payment timeout" | `assertThrows(ReceiptSendException.class, ...)` | Enforcing current private method names/code branches |

**Verify order** only when the contract truly requires ordering. For example, sending a receipt before the payment gateway returns `APPROVED` is wrong behavior. This can be checked with Mockito `InOrder`:

~~~java
InOrder orderOfCalls = inOrder(payments, receipts);

orderOfCalls.verify(payments).charge("ORD-1", 9_000L);
orderOfCalls.verify(receipts).sendReceipt("ORD-1");
~~~

This snippet only illustrates checking order after `service.process(...)` has run on the success branch. If the initial verifications and business status already express the requirement sufficiently, there is no need to add `InOrder` just to lock down every implementation step.

**Do not overuse `verifyNoMoreInteractions(...)`.** It is appropriate when the contract forbids any unverified calls, but if a valid operation is added in the future, an overly strict test will break even though user-facing behavior has not changed.

### Note on transactions and atomicity

Mocks have no real transactions. When `ReceiptSender` throws an error after `PaymentPort` returns `APPROVED`, the test only knows **the order and interactions inside `PurchaseService`**. If the system must guarantee "either everything succeeds, or nothing happens", an appropriate transaction, outbox, or saga design is needed and must be tested in an integration environment capable of observing real state. Do not use a `verify` call to claim that rollback occurred.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Targeted fix |
| --- | --- | --- |
| `when(receipts.sendReceipt(...))` does not compile | `sendReceipt` returns `void` | Use `doThrow(...).when(receipts).sendReceipt(...)` |
| `assertThrows` test fails with "nothing was thrown" | Service **catches** the exception and returns a result | Assert `RETRY_REQUIRED` status along with the audit interaction |
| `PaymentTimeoutException` is not simulated | `thenThrow` stubbed the wrong order ID or amount | Check arguments; stub accurately; leverage strict stubbing |
| `verifyNoInteractions(receipts)` fails | Service sent receipt on the wrong branch | Check business conditions and when sending occurs |
| Mockito reports `Wanted but not invoked` | Service did not call mock or injected the wrong instance | Check Arrange/Act, constructor, and parameters |
| `verifyNoInteractions(payments)` fails in DECLINED test | Gateway had to be called to get the declined response | Only forbid dependencies that cause disallowed side effects |
| Test using `thenThrow(new IOException(...))` errors | Checked exception is invalid for the method | Use an appropriate contract exception, or update the interface if a checked exception is needed |
| Redundant stub reported by MockitoExtension | Validation branch ended before using the stub | Remove unnecessary stubbing; do not rush to use `lenient()` |
| Test blurs the difference between DECLINED and timeout | Conflates business errors with technical errors | Write separate tests with expected responses/exceptions and outcomes |
| Test checks rollback using only `verify` | Mock does not simulate real transactions | Use a stateful fake or integration test |
| Test re-runs `service.process(...)` after `assertThrows` | Repeats the action and creates extra interactions | Run only once; verify recorded history immediately |

When a failure condition does not behave as predicted, read the **first application-related cause** in the stack trace, then check all three factors: the stubbing arguments, the real code's catch/throw branches, and the injected mock instance. Do not fix it by putting `any()` on all parameters or disabling strict stubbing before understanding the cause.

## 15. Practice Exercises

**Exercise A — business exception:** Stub the payment gateway to return `DECLINED` for order `ORD-8` with amount `11_000` cents. Write a test asserting `PaymentDeclinedException` and that neither `ReceiptSender` nor `RetryAudit` is called. Why is `assertThrows` alone not enough proof?

**Exercise B — timeout:** Stub `payments.charge("ORD-9", 11_000L)` to throw `PaymentTimeoutException("slow gateway")`. Verify the service returns `RETRY_REQUIRED`, the audit receives the exact order ID/reason, and the receipt sender is not called. Should you write `assertThrows(PaymentTimeoutException.class)` on `service.process(...)`?

**Exercise C — void:** After the mock gateway returns `APPROVED`, use `doThrow` to make `ReceiptSender.sendReceipt("ORD-10")` throw `ReceiptSendException`. Verify the exception reaches the caller and confirm the payment gateway was called beforehand.

**Exercise D — error before side effects:** Create a `PurchaseOrder` with total amount 0. Check `IllegalArgumentException` and `verifyNoInteractions(payments, receipts, audit)`. Why is no stubbing needed in the Arrange section?

**Exercise E — audit failure:** On the timeout branch, configure `RetryAudit.recordRetryRequired(...)` to throw `IllegalStateException`. Which exception should the test expect to come out of `process(...)`? Is `RETRY_REQUIRED` returned?

**Exercise F — failure-then-success chain:** Configure `when(payments.charge("ORD-11", 11_000L)).thenThrow(...).thenReturn(APPROVED)`. If `service.process(order)` is called once, what is the result? If called a second time, what should you keep in mind about the safety of repeating transactions in a real application?

**Exercise G — explaining checked error:** Why is `thenThrow(new IOException(...))` invalid if `PaymentPort.charge` does not declare a checked exception? Propose ways to represent infrastructure failures through the port's contract.

**Exercise H — test maintainability:** A colleague wants `verifyNoMoreInteractions(payments, receipts, audit)` after every test and wants to check the call order of all methods. Point out which constraints truly protect business behavior and which constraints could make tests brittle during refactoring.

### Guided Answers

| Exercise | Key points to grasp |
| --- | --- |
| A | `assertThrows(PaymentDeclinedException.class, ...)` and `verifyNoInteractions(receipts, audit)`; an exception alone does not prove absence of side effects |
| B | Timeout is caught and turned into `RETRY_REQUIRED`; verify audit and forbid sending receipt, do not use `assertThrows` on the service |
| C | `doThrow(...).when(receipts).sendReceipt(...)`; exception propagates out and the mock call can still be verified |
| D | Validation runs before dependencies; no stubbing is needed |
| E | Audit failure is uncaught so `IllegalStateException` propagates out; the `return RETRY_REQUIRED` line does not execute |
| F | First call requests reconciliation, next call gateway returns APPROVED; **do not infer** safe retry when the real transaction might already have been processed |
| G | Checked exceptions must belong to the method's `throws`; the port can declare a checked exception or translate errors into a defined runtime exception |
| H | Only verify side effects or ordering belonging to the contract; do not lock down every internal call |

## 16. Pre-Completion Test Checklist

- [ ] I have classified the scenario: invalid input, business rejection, timeout, or failing `void` dependency.
- [ ] I know which method **throws** the exception and which method **catches/translates** the exception.
- [ ] For non-void, I use `thenThrow` for intentional failures.
- [ ] For void, I use `doThrow` when an error is needed, not `when(voidCall)`.
- [ ] Runtime exceptions in stubbing match the method's contract.
- [ ] Tests use `assertThrows` only when the exception must propagate out to the caller.
- [ ] When the service handles the exception, I assert the **handling result** along with necessary interactions.
- [ ] I verified which side effects must occur and which side effects are forbidden on the error branch.
- [ ] No redundant stubbing is created for error branches blocked before I/O.
- [ ] The service is not called again unintentionally during verification.
- [ ] I do not treat mock interactions as proof of real payment, email, transaction, or rollback.
- [ ] Verifications express an observable contract, without coupling every helper during refactoring.

### References

- [Mockito API — `when`, `thenThrow`, `doThrow`, `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito API — `OngoingStubbing`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/OngoingStubbing.html)
- [Mockito API — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — testing exceptions](https://docs.junit.org/current/user-guide/)
- [Java SE — `RuntimeException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/RuntimeException.html)

---

**Key takeaway:** First define **the contract of each error branch**. Use `thenThrow` to simulate runtime exceptions from value-returning methods, `doThrow` for `void` methods, `assertThrows` when exceptions need to reach the caller, and result assertions when the service actively handles the error. Combine selective `verify` checks to ensure required side effects happen and dangerous side effects are prevented, while keeping tests resilient when implementations are refactored.
