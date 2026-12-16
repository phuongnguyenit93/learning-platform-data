# Verifying Not Saving or Not Sending Notifications When Conditions Fail

In multi-step business workflows, **an action not occurring** is sometimes just as important as a successful action. When an order is invalid, stock is unavailable, or payment is declined, a service typically must **stop before saving the order and sending a confirmation notification**. If a test only checks that the returned status is `OUT_OF_STOCK` or `PAYMENT_DECLINED`, it can miss a serious bug: the service accidentally wrote a record or emitted an "order confirmed" notification.

Mockito expresses negative requirements using `verify(mock, never()).method(...)` or `verifyNoInteractions(mock)`. However, negative verification is only trustworthy when applied at the right **dependency boundary**, **processing stage**, and **prohibition scope**. It does not by itself prove a real database lacks a row, does not compensate for side effects already triggered, and does not automatically cover asynchronous tasks scheduled for later.

This lesson belongs to the **Business Logic Testing** chapter of the Java test doubles and Mockito practice module. The goal is to keep the real service as the *system under test* (SUT), isolate I/O ports with mocks, combine JUnit Jupiter assertions with just-enough "not saved / not sent" verification, and avoid tests that shatter on refactoring.

## 1. Defining Exactly What Is Forbidden per Branch

Start from the **business contract**, not Mockito syntax. Consider an order checkout workflow consisting of input validation, stock check, payment, order persistence, and notification:

~~~mermaid
flowchart TD
    A["Receive checkout request"] --> B{"Valid input?"}
    B -->|No| X["Throw input error<br/>DO NOT call external ports"]
    B -->|Yes| C{"Sufficient stock?"}
    C -->|No| D["OUT_OF_STOCK<br/>DO NOT pay/save/notify"]
    C -->|Yes| E{"Payment?"}
    E -->|Declined| F["PAYMENT_DECLINED<br/>DO NOT save/notify"]
    E -->|Temporary error| G["RETRY_REQUIRED<br/>DO NOT save/notify"]
    E -->|Approved| H["Save order"]
    H --> I{"Save succeeded?"}
    I -->|No| J["Propagate save error<br/>DO NOT send notification"]
    I -->|Yes| K["Send confirmation"]
    K --> L["CONFIRMED"]
~~~

Different branches carry **different prohibition levels**:

| Situation | Expected SUT outcome | What must not happen |
| --- | --- | --- |
| Invalid input | `IllegalArgumentException` | Do not check stock, do not charge, do not save, do not notify. |
| Out of stock | `OUT_OF_STOCK` | Do not charge, do not save order, do not send confirmation. |
| Payment declined | `PAYMENT_DECLINED` | Do not save order, do not send confirmation. |
| Payment gateway temporary error | `RETRY_REQUIRED` | Do not save order, do not send confirmation. |
| Order save fails | Exception propagated | Do not send confirmation; **cannot claim save was never called**. |
| Order saved, notification fails | Exception propagated | Must not infer "not saved"; requires retry/outbox policy at design level. |
| Success | `CONFIRMED` | Must have save call with right data and confirmation call. |

This table is an **illustrative contract**, not a mandatory rule for all applications. Another system might log a "failed order" to an audit sink, create a pending record, or send a separate alert. In that case, write specific negative requirements—"do not save an order in CONFIRMED state," "do not send success confirmation"—instead of banning every write activity.

## 2. Isolating the Right Boundary: Real SUT and External Ports

To test early-stop logic, we need to run the real service while avoiding calls to real inventory APIs, payment gateways, databases, and email services.

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["OrderCheckoutService<br/>Real SUT"]
    S --> I["StockPort<br/>Mockito mock"]
    S --> P["PaymentPort<br/>Mockito mock"]
    S --> R["OrderStore<br/>Mockito mock"]
    S --> N["ConfirmationSender<br/>Mockito mock"]
    I -. "production" .-> E1["Inventory API"]
    P -. "production" .-> E2["Payment API"]
    R -. "production" .-> E3["Database"]
    N -. "production" .-> E4["Email / message broker"]
~~~

Mockito mocks act here as **interaction-recording test doubles**. The SUT must be injected with the exact mock instances the test configures and verifies.

A common test design mistake is mocking `OrderCheckoutService` itself and stubbing `checkout(...)` to return `PAYMENT_DECLINED`. Such a test only checks that Mockito answers on command; **it does not prove the service stops before saving or notifying**.

## 3. Java Model Used Throughout the Lesson

The example uses Java 17+, with `record` types to produce immutable order data with value-based `equals`.

~~~java
import java.util.Locale;
import java.util.Objects;

record CheckoutCommand(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum PaymentDecision {
    APPROVED,
    DECLINED
}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED,
    RETRY_REQUIRED
}

record CheckoutResult(String orderId, CheckoutStatus status) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface PaymentPort {
    PaymentDecision pay(String orderId, long totalCents);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ConfirmationSender {
    void sendConfirmation(String orderId, String customerId);
}

final class PaymentUnavailableException extends RuntimeException {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}
~~~

In this example, `StockPort.available(...)` only **checks availability** without reserving real stock. That keeps the focus on the "do not write / do not notify" policy after failing a condition. If a real system has a **reserve inventory** step creating side effects, you must add tests for releasing the reservation or compensating after payment failure; merely not saving the order is **not enough** to prove the whole workflow is safe.

The service executes branches in exact order:

~~~java
final class OrderCheckoutService {
    private final StockPort stock;
    private final PaymentPort payment;
    private final OrderStore orders;
    private final ConfirmationSender notifications;

    OrderCheckoutService(
            StockPort stock,
            PaymentPort payment,
            OrderStore orders,
            ConfirmationSender notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    CheckoutResult checkout(CheckoutCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        if (cmd.orderId() == null || cmd.orderId().isBlank()
                || cmd.customerId() == null
                || cmd.customerId().isBlank()
                || cmd.sku() == null || cmd.sku().isBlank()
                || cmd.quantity() <= 0 || cmd.totalCents() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        String normalizedSku = cmd.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        if (!stock.available(normalizedSku, cmd.quantity())) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.OUT_OF_STOCK
            );
        }

        final PaymentDecision decision;
        try {
            decision = Objects.requireNonNull(
                payment.pay(cmd.orderId(), cmd.totalCents()),
                "PaymentPort returned null"
            );
        } catch (PaymentUnavailableException failure) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.RETRY_REQUIRED
            );
        }

        if (decision == PaymentDecision.DECLINED) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.PAYMENT_DECLINED
            );
        }

        orders.save(new StoredOrder(
            cmd.orderId(),
            cmd.customerId(),
            normalizedSku,
            cmd.quantity(),
            cmd.totalCents()
        ));

        notifications.sendConfirmation(
            cmd.orderId(), cmd.customerId()
        );

        return new CheckoutResult(
            cmd.orderId(), CheckoutStatus.CONFIRMED
        );
    }
}
~~~

The policy here is intentionally narrow:

- **No catch-all exception handler.** Only temporary errors from the payment gateway map to `RETRY_REQUIRED`.
- If `orders.save(...)` throws an error, the subsequent `notifications.sendConfirmation(...)` call **is not executed**; the exception continues to propagate to the caller.
- If the notification call throws after saving the order, you cannot infer that the save did not happen. Production workflows may require separate outbox, idempotency, and retry mechanisms; those sit outside this unit test illustration.
- `OrderCheckoutService` is the **real code under test**. Dependencies are mocked in tests.

## 4. Three Forms of Negative Verification in Mockito

Mockito offers different APIs; choose according to business scope.

| API | Verification scope | Example goal |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | No call **matching the specified method and arguments**. | Do not send confirmation email for a specific order. |
| `verifyNoInteractions(mock)` | **Zero calls** on the mock in recorded interactions. | Do not touch the order store on the out-of-stock branch. |
| `verifyNoMoreInteractions(mock)` | No remaining **unverified** interactions after other verifications. | Rare cases where the contract forbids all additional calls. |

### `never()` means not calling the method, not doing nothing at all

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Used after the SUT has executed:
verify(orders, never()).save(any());
verify(notifications, never())
    .sendConfirmation(any(), any());
~~~

Generic `any()` in these two verifications can match both `null` and appropriate reference values, expressing the intent **zero calls to those methods**. By contrast, `any(StoredOrder.class)` only matches non-null `StoredOrder` instances; if there is a `save(null)` bug, negative verification using `any(StoredOrder.class)` could miss it.

If an API has multiple overloads, use **typed** matchers so Java selects the right method. Remember matchers are only for **mock calls during stubbing or verification**, not for constructing `CheckoutCommand` data.

### `verifyNoInteractions(...)` is stronger when the whole port is forbidden

~~~java
import static org.mockito.Mockito.verifyNoInteractions;

verifyNoInteractions(orders, notifications);
~~~

This means the test expects zero calls to either mock. When the store port only has `save(...)` and the notification port only has `sendConfirmation(...)`, it expresses the intent very concisely.

However, if `OrderStore` also has a `findById(...)` method and the failure branch is allowed to **read** an order, `verifyNoInteractions(orders)` becomes too strict: the real requirement may only be **do not call `save(...)`**. In that case, using `never()` on that specific method is more appropriate.

### Do not use `verifyNoMoreInteractions` out of habit

~~~java
// Can verify the business effect in the success test:
verify(orders).save(expectedOrder);

// Not strictly necessary:
// verifyNoMoreInteractions(orders, notifications);
~~~

A valid logging, metrics, or lookup interaction added during refactoring can break the test even though the business contract is unchanged. Only verify "no more interactions" when it is **a rule worth protecting**, not a dogmatic testing slogan.

## 5. JUnit Jupiter Test Suite: Clean Fixtures per Scenario

JUnit Jupiter and `MockitoExtension` create fresh mocks for each test run. Use `@BeforeEach` to assemble the real SUT with those exact mocks.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderCheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PaymentPort payment;
    @Mock OrderStore orders;
    @Mock ConfirmationSender notifications;

    private OrderCheckoutService service;

    @BeforeEach
    void setUp() {
        service = new OrderCheckoutService(
            stock, payment, orders, notifications
        );
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
            "ORD-17", "CUSTOMER-5", " sku-7 ", 2, 100_000L
        );
    }

    // The @Test methods below belong to this class.
}
~~~

In the following sections, the test methods can be placed **inside the class above**. There is no need to put all stubbings into `@BeforeEach`: each scenario stubs **only the calls it actually passes through**, making diagnosis clear and avoiding `UnnecessaryStubbingException` warnings.

## 6. Scenario 1: Invalid Input Must Not Touch Any Dependency

Input missing an order ID or having an invalid quantity must be rejected before checking stock, charging payment, saving, or notifying.

~~~java
@Test
void soLuongSaiThiKhongGoiBatKyCongTacVienNao() {
    CheckoutCommand invalid = new CheckoutCommand(
        "ORD-17", "CUSTOMER-5", "SKU-7", 0, 100_000L
    );

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    assertEquals(
        "Invalid checkout request",
        error.getMessage()
    );

    verifyNoInteractions(stock, payment, orders, notifications);
}
~~~

**Explanation:**

1. `assertThrows(...)` proves the SUT actually rejects the request.
2. `verifyNoInteractions(...)` proves no external port was asked to perform work.
3. The test **does not stub any dependency**, because by contract none may be called.

This is a reasonable example for forbidding **all interactions**. However, if business rules require auditing invalid requests via an `AuditSink` port, forbidding every dependency would no longer hold; adjust verification to match the real contract.

## 7. Scenario 2: Out of Stock Means No Payment, No Save, No Notification

When stock is insufficient, the service returns `OUT_OF_STOCK` and stops early.

~~~java
@Test
void hetHangThiDungTruocThanhToanLuuVaThongBao() {
    // Arrange: only one stock call is allowed.
    when(stock.available("SKU-7", 2)).thenReturn(false);

    // Act
    CheckoutResult actual = service.checkout(command());

    // Assert: caller sees the exact failure branch.
    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.OUT_OF_STOCK),
        actual
    );

    // Verify: downstream ports are never touched.
    verifyNoInteractions(payment, orders, notifications);
}
~~~

Here `verifyNoInteractions(stock)` would be **wrong**, because querying stock is a required step. If accurate SKU and quantity routing is also an important contract requirement, you can add:

~~~java
verify(stock).available("SKU-7", 2);
~~~

However, it is not mandatory to verify every stock call in every test. The status assertion combined with zero calls to the three downstream ports already provides the primary evidence for "stop when out of stock."

A bug like "the service still calls payment when stock returns false" will fail `verifyNoInteractions(payment)`, even if the final status is still `OUT_OF_STOCK`. That is why output assertions and negative verifications **complement each other**.

## 8. Scenario 3: Declined Payment Means No Save and No Notification

Unlike out of stock, when payment is declined the service **must have called payment** before stopping. Therefore, `verifyNoInteractions(payment)` must not be applied.

~~~java
@Test
void thanhToanTuChoiThiKhongLuuVaKhongGuiXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.DECLINED);

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult(
            "ORD-17", CheckoutStatus.PAYMENT_DECLINED
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

This test protects two things:

- **Right output:** payment declined → `PAYMENT_DECLINED`.
- **No forbidden effects:** no `save(...)` and no `sendConfirmation(...)`.

Do not write `when(orders.save(...))` because the method returns `void` and this branch **must never call the store**. Similarly, do not write `doNothing().when(notifications).sendConfirmation(...)`: a `void` method on a mock already causes no real effect, and what we want to prove is **zero calls**.

If you do not want to forbid all methods on both ports (for example, the store is still allowed to look up records), replace verification with the narrower form:

~~~java
import static org.mockito.Mockito.never;

verify(orders, never()).save(any());
verify(notifications, never())
    .sendConfirmation(any(), any());
~~~

In both approaches, `verify` runs **after** `service.checkout(...)`. Placing verification before the Act step proves nothing about what the SUT avoids doing: at that moment, the SUT has not even run.

## 9. Scenario 4: Temporary Payment Error Still Means No Save or Notification

An exception from the payment gateway differs from a `DECLINED` result. The sample service catches `PaymentUnavailableException` and translates it into `RETRY_REQUIRED`.

~~~java
@Test
void congThanhToanLoiThiTraRetryVaKhongLuuKhongGui() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L)).thenThrow(
        new PaymentUnavailableException("Gateway unavailable")
    );

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult(
            "ORD-17", CheckoutStatus.RETRY_REQUIRED
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

Because the SUT **already handles** this exception type, the test does not use `assertThrows(PaymentUnavailableException.class, ...)` on `service.checkout(...)`. If another service's contract requires the error to propagate out, check the exception directly instead.

Also do not disable strict stubbing just because mocks are uncalled: in this branch, `stock.available(...)` and `payment.pay(...)` are both **called**, while `orders` and `notifications` need no stubbing.

A test that only asserts `RETRY_REQUIRED` could let a bug slip through where a buggy service saves a "pending order as confirmed" or sends a confirmation email. Negative verification on both ports catches the disallowed side effects.

## 10. Scenario 5: Save Failure Only Forbids Notification

This is an important distinction: when `orders.save(...)` is called and throws an exception, **you cannot say "save was never called."** We only know that the notification statement positioned after it does not run if execution halts at the exception.

For `void` methods, configure throwing an exception with `doThrow(...).when(mock).method(...)`:

~~~java
@Test
void luuDonNemLoiThiKhongGuiThongBaoXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.APPROVED);

    doThrow(new StorageUnavailableException("Storage down"))
        .when(orders).save(any());

    StorageUnavailableException error = assertThrows(
        StorageUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Storage down", error.getMessage());

    // Save was called; MUST NOT call verifyNoInteractions(orders)!
    verify(orders).save(new StoredOrder(
        "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
    ));

    // Must not send success confirmation after save throws.
    verifyNoInteractions(notifications);
}
~~~

With Mockito, `doThrow(...)` only makes the **mock method throw an exception**. It does not verify whether the database rolled back a transaction. A real adapter might write data and fail afterward (such as an error during commit or a network drop after the server processed the request). Therefore:

- `verify(orders).save(...)` proves **the save command was requested by the SUT**.
- `verifyNoInteractions(notifications)` proves the SUT **did not request sending a confirmation** along this synchronous call path.
- You cannot conclude "the database has no record" from a mock alone. If rollback or transaction atomicity is required, write an **integration test** with a real database and transaction, or an appropriate outbox/compensation design.

The belief that "because an exception occurred, all preceding effects were undone" is **false** unless a transaction/rollback mechanism enforces it.

## 11. Success Scenario as a Control Case

For failure-branch tests to be meaningful, include at least one **success-branch** test. It confirms that when all conditions pass, the SUT actually is permitted and required to call save and notify.

~~~java
@Test
void duDieuKienThiLuuDungDonVaGuiXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.APPROVED);

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED),
        actual
    );

    verify(orders).save(new StoredOrder(
        "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
    ));
    verify(notifications).sendConfirmation(
        "ORD-17", "CUSTOMER-5"
    );
}
~~~

Because `StoredOrder` is a `record`, Mockito can compare exact data via `equals`. If the SUT builds a complex object without a suitable `equals`, you can use `ArgumentCaptor` to read the payload from `save(...)`:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<StoredOrder> saved =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(orders).save(saved.capture());

assertEquals("SKU-7", saved.getValue().sku());
assertEquals(100_000L, saved.getValue().totalCents());
~~~

A captor here is **an alternative verification style** to `verify(orders).save(expectedOrder)`; there is no need to run both just to check the same thing twice. In failure branches with **no save call**, a captor provides no better negative evidence than `never()`/`verifyNoInteractions(...)`.

### What if notification fails after saving?

In the designed sequence, `orders.save(...)` runs **before** `notifications.sendConfirmation(...)`. If the notifier throws an exception, the save call has already occurred. Therefore, do not write a test expecting "not saved" for this branch.

~~~java
// Illustrative snippet inside a test succeeding up to the send step.
// Assumes stock/payment stubs are already configured for APPROVED.
doThrow(new IllegalStateException("Email service unavailable"))
    .when(notifications)
    .sendConfirmation("ORD-17", "CUSTOMER-5");

assertThrows(
    IllegalStateException.class,
    () -> service.checkout(command())
);

// Current contract: save was already requested before send failed.
verify(orders).save(new StoredOrder(
    "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
));
~~~

If business rules require "a saved order must **eventually** send confirmation even if email temporarily fails," a retry/outbox/idempotency policy is needed; a synchronous `verify(...)` test cannot prove delivery guarantees in a distributed environment.

## 12. Matchers and Prohibition Scope: Traps That Let Bugs Slip Through

### Forbidding one specific ID does not necessarily forbid all notifications

Suppose a test writes:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Only forbids notifying for this exact orderId:
verify(notifications, never()).sendConfirmation(
    eq("ORD-17"), anyString()
);
~~~

If the SUT mistakenly sends `"ORD-18"`, the verification above still passes, even though the business requirement is **send no confirmation at all** on the failure branch.

When the contract forbids all notifications, write:

~~~java
verifyNoInteractions(notifications);
// Or, if only forbidding the confirmation method:
verify(notifications, never()).sendConfirmation(any(), any());
~~~

Negative checks must be wide **enough to catch bugs**, yet not so wide as to forbid other valid interactions. That is why you choose `never()` or `verifyNoInteractions(...)` by contract rather than habit.

### `any(Class)` differs from `any()` on `null`

~~~java
verify(orders, never()).save(any(StoredOrder.class));
~~~

This line only negates saving a **non-null** `StoredOrder`. It does not mean "no `save(...)` call at all" if the SUT could call `save(null)`. When you need to check all interactions on the port, `verifyNoInteractions(orders)` is clearest. When only forbidding the save method, `verify(orders, never()).save(any())` fits the illustrative interface.

### Do not mix matchers and raw literals

~~~java
// WRONG if using anyString() for one parameter,
// while leaving a raw literal in the other parameter:
// verify(notifications, never())
//     .sendConfirmation("ORD-17", anyString());
~~~

When any argument in a mock call uses a matcher, use matchers for **all arguments**:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;

verify(notifications, never()).sendConfirmation(
    eq("ORD-17"), anyString()
);
~~~

`InvalidUseOfMatchersException` is a matcher-usage error, **unrelated** to the business bug of whether a notification occurred.

## 13. When Do Negative Tests Become Overly Strict?

Testing "not saved / not sent" aims to protect a **business invariant**, not to freeze every internal step.

For example, suppose a new version of `OrderStore` adds `exists(String orderId)` to check for duplicate orders before charging. On a failure branch, **reading** to verify the order ID may be valid, even though `save(...)` remains strictly forbidden.

If an old test wrote:

~~~java
verifyNoInteractions(orders);
~~~

it will fail once the service adds `orders.exists(...)`. If the real requirement is "do not **write** the order," a better test is:

~~~java
verify(orders, never()).save(any());
~~~

Conversely, if security rules dictate that when validation fails the service **must not touch the database even to read**, `verifyNoInteractions(orders)` is the right choice.

Verification level selection table:

| Business requirement | Appropriate verification | Avoid |
| --- | --- | --- |
| Invalid input must not access any port | `verifyNoInteractions(allPorts)` | Redundantly stubbing and verifying each method one by one. |
| Failed payment must not write order, reads still allowed | `verify(orders, never()).save(any())` | `verifyNoInteractions(orders)` if the port is allowed to read. |
| Out of stock must not charge or notify | `verifyNoInteractions(payment, notifications)` | `verifyNoInteractions(stock)` since stock must be queried. |
| Save error must never send confirmation | `verifyNoInteractions(notifications)` | `verifyNoInteractions(orders)` because the save call happened. |
| Notification sent only once on success | `verify(notifications).sendConfirmation(id, customerId)` | `times(n)` on unrelated internal methods. |
| Entire workflow must create zero side effects | Check each appropriate port **and** integration test real resources | Relying solely on mocks to conclude real DB state. |

Every verification should answer a question expressible as a business requirement. If a check exists only because it is easy to call in Mockito, consider removing it.

## 14. Known Limitations: Transactions, Side Effects, and Asynchrony

### 14.1. Zero mock interactions is not zero real-system effects

`verifyNoInteractions(orders)` proves **the test recorded no calls on the `orders` mock** during the test run. This is meaningful if the SUT actually uses that exact mock. It does not prove that another bean, static helper, or background job did not write data via another path.

To increase confidence:

- Inject ports into the SUT via constructor.
- Do not let the SUT instantiate a database or email adapter with `new` outside the test's control.
- Keep side-effecting ports explicit; do not hide I/O inside domain objects.
- Write integration/contract tests for real adapters, DB transactions, outboxes, or brokers where needed.

### 14.2. Mocks do not prove rollback

If a repository mock throws an exception, it cannot fully simulate transaction isolation, commit, rollback, or cases where the database writes data yet the client loses connection. Tests should verify the **service's policy at collaborator boundaries**, without inferring physical database results.

For distributed operations, the intent "send only after saving succeeds" often needs an outbox or equivalent mechanism to avoid lost or duplicate notifications. A Mockito test here is **one layer** of evidence, not an end-to-end system guarantee.

### 14.3. `verifyNoInteractions` immediately after async submission is insufficient

Suppose the service submits email sending to an executor:

~~~java
CompletableFuture<Void> sendTask = asyncService.checkoutAsync(command);

// Insufficient: the task may not have run yet when verify executes.
verifyNoInteractions(notifications);
~~~

The test could pass simply because the worker thread had not been scheduled yet, and the email is still sent **after the test ends**. Never use arbitrary `Thread.sleep(...)` to "wait just in case."

When testing async workflows, control completion using a pending `CompletableFuture`, fake executor, or controllable scheduler. Perform negative verification **only after the business flow responsible for that effect has completed per contract**, and recognize that a completed future still does not automatically cover detached (*fire-and-forget*) tasks unless the design links them.

Principle example:

~~~java
// Conceptual skeleton: asyncService is defined so the future
// represents the entire workflow and all intended side effects.
CompletableFuture<CheckoutResult> done =
    asyncService.checkoutAsync(command);

CheckoutResult actual = done.join();
assertEquals(CheckoutStatus.PAYMENT_DECLINED, actual.status());

verifyNoInteractions(orders, notifications);
~~~

If `checkoutAsync(...)` completes only once every step capable of writing/sending has finished, the test has grounds for negative verification. If it merely means "request accepted and will process later," the test must await the completion signal defined by the design or inspect data at the corresponding boundary.

### 14.4. Do not reset mocks to erase traces of a bug

Calling `Mockito.reset(mock)` right before negative verification can make a broken test pass falsely by erasing interaction history. The same happens if the test creates mock A while the SUT uses mock B: verifying A says nothing about B's real activity.

Do not use `reset(...)` or `clearInvocations(...)` just to fix a failing test. Prefer fresh mocks per test and verify the exact instance injected.

## 15. Using an In-Memory Fake When You Need to Check Final State

Sometimes a simple fake is easier to understand than verifying many methods. For example, an in-memory order store:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved = new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> allSaved() {
        return List.copyOf(saved);
    }
}
~~~

A test can inject `InMemoryOrderStore` instead of a Mockito mock and assert:

~~~java
// Snippet used inside a test where SUT is injected with the fake store.
CheckoutResult result = service.checkout(command);

assertEquals(CheckoutStatus.PAYMENT_DECLINED, result.status());
assertEquals(List.of(), store.allSaved());
~~~

This is a **fake-state assertion**. It proves the fake contains no records after execution, whereas `verify(mock, never()).save(...)` proves the method was never called. The two approaches have similar goals yet are not completely identical:

- A fake might silently ignore an invalid `save(...)` call without storing it; asserting an empty list **does not necessarily** prove the method was never called.
- A Mockito mock fits when **the call itself being forbidden** is what must be protected.
- A fake fits when final data state and the fake's behavioral rules are what must be observed.

If a test uses a mutable fake, instantiate a fresh fake for every scenario or clean state properly. Never share lists/maps across tests and create execution-order dependencies.

## 16. Common Errors and How to Resolve Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Test passes even though SUT writes data | Only asserted status, did not verify forbidden effects. | Add `never()` or `verifyNoInteractions(...)` on the right port. |
| `Wanted but not invoked` when verifying success action | SUT missed the branch, wrong mock instance, or unexpected arguments. | Check inputs/stubbing and the injected instance. |
| `NeverWantedButInvoked` | A forbidden call occurred on the mock. | Read the stack trace to locate the call path; determine if business bug or overly strict verification. |
| `NoInteractionsWanted` | `verifyNoInteractions(...)` encountered an invocation. | If that call is valid, narrow to `never()` on the forbidden method. |
| `UnnecessaryStubbingException` | Stub was configured but the scenario never used it. | Only stub steps the service actually reaches; avoid applying `lenient()` by habit. |
| `InvalidUseOfMatchersException` | Mixing matchers and raw literals or using matchers outside Mockito. | Use `eq(...)` for literals when matchers are needed, or omit matchers if possible. |
| "Not saved" test fails on save-throws-error branch | Service **did call** `save(...)`, which then threw an exception. | Only forbid notification after failure; distinguish invoking save from physically persisting. |
| Negative test passes yet email sends after test ends | Async task had not finished when verified. | Control completion/scheduler and verify at the proper synchronization boundary. |
| Test passes because it verified an unused mock | SUT was constructed with a different dependency instance. | Use constructor injection; build SUT with the test's mocks. |
| Test breaks after adding logging or read-only call | `verifyNoInteractions` or `verifyNoMoreInteractions` too broad. | Forbid only business actions that truly must not occur. |
| Mockito passes yet DB still contains a record | A real adapter, background task, or transaction ran outside mocks. | Integration tests and inspect actual I/O architecture. |

One critical anti-pattern: **never place `verifyNoInteractions(...)` right after Arrange** and treat it as proof. At that point the SUT has not run, so the test merely confirms the mock's initial empty state.

## 17. Case Study Exercise: Course Enrollment and Acceptance Notification

An `EnrollmentService` collaborates with:

~~~java
interface EligibilityPort {
    boolean eligible(String studentId, String courseId);
}

interface TuitionPort {
    boolean paymentSucceeded(String studentId, String courseId);
}

interface EnrollmentStore {
    void save(String studentId, String courseId);
}

interface AcceptanceNotifier {
    void sendAcceptance(String studentId, String courseId);
}
~~~

Policy:

- Student **ineligible**: return `INELIGIBLE`, do not charge tuition, do not save enrollment, do not send acceptance notification.
- Tuition **unpaid**: return `PAYMENT_PENDING`, do not save enrollment, do not send acceptance notification.
- Eligible and tuition paid: save enrollment and send notification; return `ENROLLED`.
- Saving enrollment throws an error: must not send acceptance notification, yet cannot claim `save(...)` was never called.

**Requirements:**

1. Write the `INELIGIBLE` branch test with `when(eligibility.eligible(...)).thenReturn(false)`, assert status, and `verifyNoInteractions(tuition, store, notifier)`.
2. Write the `PAYMENT_PENDING` test: eligibility `true`, tuition `false`, assert status, and verify no save or notification occurred.
3. Write the success test with `verify(store).save(studentId, courseId)` and `verify(notifier).sendAcceptance(...)`.
4. Use `doThrow(...)` on `void` method `store.save(...)`; write `assertThrows(...)` and prove the notifier was never called.
5. If `EnrollmentStore` adds `find(...)`, explain when to use `verify(store, never()).save(any(), any())` instead of `verifyNoInteractions(store)`.
6. If `AcceptanceNotifier.sendAcceptance(...)` executes asynchronously, which completion signal must be awaited to test non-delivery reliably?
7. Does a test verifying the real database has no record after transaction rollback belong to Mockito unit tests or integration tests?

**Hint for the unpaid branch:**

~~~java
when(eligibility.eligible("ST-7", "COURSE-2"))
    .thenReturn(true);
when(tuition.paymentSucceeded("ST-7", "COURSE-2"))
    .thenReturn(false);

// Run the real EnrollmentService to get status in the Act step.
assertEquals(EnrollmentStatus.PAYMENT_PENDING, result.status());

// If both ports must not be used in this branch:
verifyNoInteractions(store, notifier);
~~~

This snippet is a **guide skeleton**, assuming `EnrollmentService` and `EnrollmentStatus` have already been defined by the learner in the exercise. When writing the complete test, invoke the real service and assign `result` before assertions. Do not treat this skeleton as a standalone compilable class.

## 18. Checklist Before Concluding "Not Saved / Not Sent"

- **Specific requirement:** Which failure branch must stop? Which method, on which object, and during which stage is forbidden?
- **Real SUT:** Does the test run the real service with the exact injected mocks?
- **Outcome:** Is the caller-observable status/exception asserted?
- **Negative effect:** Is **the right port** verified not to save or notify after the Act step?
- **Prohibition level:** Is `never()` used on the specific method when other methods on that port are allowed?
- **No `null` leaks:** Do matchers cover wrong-argument or `null` calls if the contract forbids all calls?
- **No boundary confusion:** A save-throwing-exception branch *did* call `save(...)`; does the test avoid a wrong `verifyNoInteractions(orders)`?
- **No redundant stubbing:** Are responses mocked only for steps the SUT actually visits?
- **Independent fixtures:** Does each test have clean mocks/SUT without using `reset(...)` to wipe history under check?
- **Async:** Is workflow completion awaited per contract instead of verifying prematurely or sleeping arbitrarily?
- **Real side effects:** If you need to know the database rolled back or an email never left the system, are there separate integration/contract tests?
- **Sufficient yet durable:** Does every verification protect a business invariant without locking tests to logging, metrics, or arbitrary call order?

**Remember:** To protect the rule "when conditions fail, **do not save** or **do not send notification**," write a scenario with **clear inputs**, run the real SUT, assert the failure outcome, and verify the forbidden effect on the right Mockito mock. Choose `never()` when forbidding a single method and `verifyNoInteractions(...)` when forbidding an entire port. Always distinguish **method not called**, **method called and threw**, **real data rolled back**, and **async task not yet run**. These distinctions keep Java unit tests effective at protecting business logic while remaining resilient during refactoring.
