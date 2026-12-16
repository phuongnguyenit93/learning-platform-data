# Testing Partial Success and Compensation Branches

> **Business Logic Testing — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> A Java workflow can succeed in its early steps yet fail at a later step: stock has been reserved, payment has been charged, yet a shipment cannot be scheduled. This is no longer a problem of checking a simple `true/false` return value of one call. Unit tests must prove **business state after each step**, **which effects occurred**, **which compensations must run**, and **how the application reports when compensation itself fails**. With JUnit 5 and Mockito, we can stub external ports, call the **real SUT**, use `assertThrows`/`assertAll` for outcomes and exceptions, and use `verify`, `InOrder`, or `ArgumentCaptor` to inspect interactions that genuinely belong to the contract. The goal is to test a workflow reliably without locking tests to every implementation detail.

## 1. What Is Partial Success?

**Partial success** is a situation where some operations succeeded while the rest failed or remained incomplete. The concept applies in at least two ways:

1. **A multi-step business transaction:** an order has reserved inventory and charged payment, yet fails to schedule shipment. The system must **compensate** the succeeded steps or record a state requiring follow-up.
2. **A batch of independent items:** importing 10 products results in 8 succeeding and 2 failing. The contract may allow keeping the 8 successful items and returning individual outcomes per item, **without rolling back the whole batch**.

These two cases carry **different business meanings**. Do not automatically compensate every partial success: determine whether the workflow requires **business-level all-or-nothing** or permits **an independent set of results**.

### Questions before writing tests

- Is the unit of success **the entire order**, **each item in a batch**, or **each stage**?
- Does a succeeded step leave real side effects (inventory reservation, payment transaction, shipment booking) or only compute data?
- When a later step fails, what is the **corresponding compensation action**?
- If compensation itself fails, what state must the system return so it **does not hide remaining risk**?
- Can **definitive failure** be distinguished from **unknown outcome due to timeout**?

Answering those questions before configuring Mockito helps tests protect the real contract instead of simulating an arbitrary scenario.

## 2. Compensation Is Not Database Rollback

**Compensation** is a **new business operation** intended to reverse or mitigate the effects of an earlier operation.

| Succeeded operation | Compensation possibly needed | What not to assume |
| --- | --- | --- |
| Reserved 2 items in inventory | `release(reservationId)` | Calling `release` always restores stock in every system. |
| Payment charged with payment ID | `refund(paymentId)` or `voidAuthorization(...)` per protocol. | Instant refund has the same effect as never charging. |
| Created cancellable shipment | `cancelShipment(shipmentId)` | Every shipment can be cancelled after issuance. |
| Sent confirmation email | May send a correction/retraction email. | You can "unsend" an email already in an inbox. |
| Wrote data inside an uncommitted DB transaction | Rollback via transaction manager. | DB rollback automatically undoes completed HTTP calls. |

**Rollback in a DB transaction** and **compensation across service ports** are two distinct mechanisms. In a workflow involving inventory, payments, and shipping, do not claim that `@Transactional` on a Java method automatically reverses effects from external APIs.

A compensation branch typically has intermediate states:

```mermaid
flowchart TD
    A[Valid order] --> B[Reserve stock]
    B -->|Cannot reserve| F[Failed: no effect needing compensation]
    B -->|Reserved| C[Charge payment]
    C -->|Definitively declined| R[Release reservation]
    C -->|Succeeded with payment ID| D[Schedule shipment]
    D -->|Succeeded| S[Order completed]
    D -->|Definitively failed| RF[Refund or void payment]
    RF --> RL[Release reservation]
    R --> Q{Compensation complete?}
    RL --> Q
    Q -->|Yes| X[Order failed, compensated]
    Q -->|No| Y[Needs reconciliation or follow-up]
```

The diagram describes **one policy chosen for this lesson**. Real systems may use saga orchestration, an outbox, pending reconciliation states, or another compensation sequence depending on requirements.

## 3. Choosing the Right Test Double per Boundary

Suppose an `OrderSaga` coordinates three ports:

```java
interface InventoryPort {
    Reservation reserve(String orderId, String sku, int quantity);
    void release(String reservationId);
}

interface PaymentPort {
    ChargeReceipt charge(String orderId, BigDecimal amount);
    void refund(String paymentId);
}

interface ShippingPort {
    String schedule(String orderId, String sku, int quantity);
}
```

We need to test **the orchestration code of `OrderSaga`**, not HTTP, database, or real payment gateway implementations. Therefore:

| Component | Usage in unit tests | What to prove |
| --- | --- | --- |
| `OrderSaga` | **Real object**, do not spy or mock `place(...)`. | Right success/failure branches, amount calculation, compensation, and error metadata. |
| `InventoryPort` | Mock for `reserve`/`release`; fake if multi-step inventory state is needed. | Never release if not reserved; release the right reservation when needed. |
| `PaymentPort` | Mock for `charge`/`refund`. | Never refund without a confirmed charge; refund the exact payment ID. |
| `ShippingPort` | Mock for `schedule`. | Do not schedule before prerequisites; shipping failure triggers appropriate compensation. |
| Durable business state | Fake repository or separate state-machine unit test. | States `COMPENSATED`/`RECONCILIATION_REQUIRED` if the system stores them. |
| External adapter | Separate integration/contract tests. | Real refunds, idempotency, timeouts, schemas, and infrastructure side effects. |

A normal `void` mock creates no real side effects, yet records invocations for `verify`. **Mockito verifying a `refund` call does not prove funds were actually refunded**: that belongs in the appropriate integration layer.

## 4. Designing the Scenario Matrix Before Writing Stubbings

A binary `success`/`failure` pair is insufficient. With three steps **reserve → charge → ship**, organize scenarios by **the last step that succeeded**.

| Scenario | Reserve | Charge | Ship | Expected compensation | Outcome |
| --- | --- | --- | --- | --- | --- |
| Invalid input | Not called | Not called | Not called | None. | Validation error. |
| Cannot reserve stock | Failed | Not called | Not called | No reservation to release. | Out of stock. |
| Payment **definitively** declined | Succeeded | Failed | Not called | Release reservation. | Failed at payment stage. |
| Shipment scheduling **definitively** failed | Succeeded | Succeeded | Failed | Refund payment, release reservation. | Failed at shipping stage, fully compensated. |
| Refund fails yet release succeeds | Succeeded | Succeeded | Failed | Refund attempted but failed; still release. | Compensation **incomplete**. |
| Both refund and release fail | Succeeded | Succeeded | Failed | Attempt both, record both errors. | Needs follow-up/reconciliation. |
| All steps complete | Succeeded | Succeeded | Succeeded | No compensation. | Return success receipt. |

From this matrix, each test gets one clear responsibility. Specifically, **the payment-declined test does not need shipping stubbed**, and **the invalid-input test must not stub any port**. That prevents unused stubbings in `MockitoExtension` under `STRICT_STUBS`.

## 5. State Map and Compensation Order

Each intermediate result needs a distinct meaning:

```text
NEW
  ├─ validation fail → REJECTED
  └─ reserve OK → RESERVED
        ├─ payment rejected → releasing → COMPENSATED / NEEDS_RECONCILIATION
        └─ charge OK → CHARGED
              ├─ ship OK → COMPLETED
              └─ ship failed → refund → release
                    ├─ both OK → COMPENSATED
                    └─ at least one error → NEEDS_RECONCILIATION
```

In the example, the order of the two compensations after a shipping failure is **refund then release**, reversing the succeeded steps: reserve first, charge second. This is an illustrative choice; real products may require releasing inventory first or running in parallel, if the **contract** and fault tolerance allow.

When **order is a requirement**, `InOrder` verifies it. When you only need to ensure both refund and release ran without coupling timing details, two independent `verify` calls are more resilient to refactoring.

## 6. Complete Example: Java 17, JUnit 5, and Mockito

The example below presents a self-contained test file. It uses `record` (Java 17+), JUnit Jupiter, and `mockito-junit-jupiter`. Assumptions are narrowed so tests focus on **orchestration and compensation**:

- `PaymentRejectedException` means the payment gateway **definitively declined** without charging money. It does **not** represent an unknown-outcome timeout.
- `ShippingUnavailableException` means the shipment was **not created**. If shipping created a shipment yet the response was lost, a different reconciliation policy is needed.
- Successful `charge(...)` returns a `paymentId` used for refunding.
- Successful `reserve(...)` returns a `reservationId` used for releasing.
- `refund` and `release` may throw `RuntimeException`. The SUT **attempts both** when charge succeeded yet shipping failed.
- `WorkflowFailure` preserves the **root cause**, failed stage, and compensation status. If compensation fails, it records secondary errors in `getSuppressed()` instead of swallowing them.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderSagaTest {

    record Order(
            String id,
            String sku,
            int quantity,
            BigDecimal unitPrice) { }

    record Reservation(String id) { }
    record ChargeReceipt(String id) { }

    record OrderReceipt(
            String orderId, String paymentId, String shipmentId) { }

    enum FailedAt { PAYMENT, SHIPPING }

    static final class OutOfStockException extends RuntimeException {
        OutOfStockException(String message) {
            super(message);
        }
    }

    static final class PaymentRejectedException
            extends RuntimeException {
        PaymentRejectedException(String message) {
            super(message);
        }
    }

    static final class ShippingUnavailableException
            extends RuntimeException {
        ShippingUnavailableException(String message) {
            super(message);
        }
    }

    static final class WorkflowFailure extends RuntimeException {
        private final FailedAt failedAt;
        private final boolean compensationComplete;

        WorkflowFailure(
                FailedAt failedAt,
                boolean compensationComplete,
                Throwable rootCause) {
            super("workflow failed at " + failedAt, rootCause);
            this.failedAt = failedAt;
            this.compensationComplete = compensationComplete;
        }

        FailedAt failedAt() {
            return failedAt;
        }

        boolean compensationComplete() {
            return compensationComplete;
        }
    }

    interface InventoryPort {
        Reservation reserve(
                String orderId, String sku, int quantity);

        void release(String reservationId);
    }

    interface PaymentPort {
        ChargeReceipt charge(String orderId, BigDecimal total);

        void refund(String paymentId);
    }

    interface ShippingPort {
        String schedule(String orderId, String sku, int quantity);
    }

    static final class OrderSaga {
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final ShippingPort shipping;

        OrderSaga(
                InventoryPort inventory,
                PaymentPort payment,
                ShippingPort shipping) {
            this.inventory = inventory;
            this.payment = payment;
            this.shipping = shipping;
        }

        OrderReceipt place(Order order) {
            validate(order);

            // Once reservation exists, later steps need compensation.
            Reservation reservation = inventory.reserve(
                    order.id(), order.sku(), order.quantity());

            BigDecimal total = order.unitPrice().multiply(
                    BigDecimal.valueOf(order.quantity()));

            final ChargeReceipt charge;
            try {
                charge = payment.charge(order.id(), total);
            } catch (PaymentRejectedException rejected) {
                // Payment definitively did not charge:
                // release reservation; DO NOT refund.
                List<RuntimeException> compensationErrors =
                        new ArrayList<>();

                try {
                    inventory.release(reservation.id());
                } catch (RuntimeException releaseError) {
                    compensationErrors.add(releaseError);
                }

                throw failure(
                        FailedAt.PAYMENT,
                        rejected,
                        compensationErrors);
            }

            try {
                String shipmentId = shipping.schedule(
                        order.id(), order.sku(), order.quantity());

                return new OrderReceipt(
                        order.id(), charge.id(), shipmentId);
            } catch (ShippingUnavailableException shippingFailure) {
                // Reserved and charged. Try to undo both.
                List<RuntimeException> compensationErrors =
                        new ArrayList<>();

                // Example policy: refund first.
                try {
                    payment.refund(charge.id());
                } catch (RuntimeException refundError) {
                    compensationErrors.add(refundError);
                }

                // Must not skip release if refund fails.
                try {
                    inventory.release(reservation.id());
                } catch (RuntimeException releaseError) {
                    compensationErrors.add(releaseError);
                }

                throw failure(
                        FailedAt.SHIPPING,
                        shippingFailure,
                        compensationErrors);
            }
        }

        private static WorkflowFailure failure(
                FailedAt stage,
                RuntimeException rootCause,
                List<RuntimeException> compensationErrors) {

            WorkflowFailure result = new WorkflowFailure(
                    stage,
                    compensationErrors.isEmpty(),
                    rootCause);

            // Do not lose details when compensation fails.
            for (RuntimeException error : compensationErrors) {
                result.addSuppressed(error);
            }
            return result;
        }

        private static void validate(Order order) {
            if (order == null
                    || order.id() == null || order.id().isBlank()
                    || order.sku() == null || order.sku().isBlank()
                    || order.quantity() <= 0
                    || order.unitPrice() == null
                    || order.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }
        }
    }

    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock ShippingPort shipping;

    @Captor ArgumentCaptor<BigDecimal> amountCaptor;

    private OrderSaga sut;

    @BeforeEach
    void setUp() {
        sut = new OrderSaga(inventory, payment, shipping);
    }

    static Order validOrder() {
        return new Order(
                "ORD-71", "BOOK", 2,
                new BigDecimal("125.00"));
    }

    @Test
    void hoan_tat_thanh_cong_khong_can_bu_tru() {
        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenReturn("SHP-71");

        OrderReceipt receipt = sut.place(validOrder());

        // Real SUT outcome is the primary assertion.
        assertAll("order receipt",
                () -> assertEquals("ORD-71", receipt.orderId()),
                () -> assertEquals("PAY-71", receipt.paymentId()),
                () -> assertEquals("SHP-71", receipt.shipmentId())
        );

        verify(inventory).reserve("ORD-71", "BOOK", 2);
        verify(payment).charge(
                eq("ORD-71"), amountCaptor.capture());

        assertEquals(
                new BigDecimal("250.00"), amountCaptor.getValue());

        verify(shipping).schedule("ORD-71", "BOOK", 2);

        // On success, do not undo transactions.
        verify(payment, never()).refund(anyString());
        verify(inventory, never()).release(anyString());
    }

    @Test
    void dau_vao_sai_khong_duoc_goi_cong_ngoai() {
        Order invalid = new Order(
                "ORD-71", "BOOK", 0,
                new BigDecimal("125.00"));

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        assertEquals("invalid order", error.getMessage());
        verifyNoInteractions(inventory, payment, shipping);
    }

    @Test
    void het_hang_khong_thanh_toan_va_khong_bu_tru() {
        OutOfStockException outOfStock =
                new OutOfStockException("not enough stock");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenThrow(outOfStock);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.place(validOrder()));

        assertSame(outOfStock, error);
        verify(inventory).reserve("ORD-71", "BOOK", 2);

        // No Reservation to release.
        verify(inventory, never()).release(anyString());

        // No intermediate payment/shipping success.
        verifyNoInteractions(payment, shipping);
    }

    @Test
    void payment_bi_tu_choi_chi_release_khong_refund() {
        PaymentRejectedException rejection =
                new PaymentRejectedException("declined");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenThrow(rejection);

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("payment rejected",
                () -> assertEquals(
                        FailedAt.PAYMENT, failure.failedAt()),
                () -> assertTrue(failure.compensationComplete()),
                () -> assertSame(
                        rejection, failure.getCause()),
                () -> assertEquals(
                        0, failure.getSuppressed().length)
        );

        verify(inventory).release("RSV-71");

        // No confirmed payment ID to refund.
        verify(payment, never()).refund(anyString());
        verifyNoInteractions(shipping);
    }

    @Test
    void ship_that_bai_phai_refund_roi_release() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("shipping failure",
                () -> assertEquals(
                        FailedAt.SHIPPING, failure.failedAt()),
                () -> assertTrue(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        0, failure.getSuppressed().length)
        );

        // Lock order only because it is the illustrative contract.
        InOrder sequence =
                inOrder(inventory, payment, shipping);

        sequence.verify(inventory)
                .reserve("ORD-71", "BOOK", 2);
        sequence.verify(payment).charge(
                "ORD-71", new BigDecimal("250.00"));
        sequence.verify(shipping)
                .schedule("ORD-71", "BOOK", 2);
        sequence.verify(payment).refund("PAY-71");
        sequence.verify(inventory).release("RSV-71");
    }

    @Test
    void refund_loi_nhung_van_phai_release() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");
        IllegalStateException refundFailure =
                new IllegalStateException("refund unavailable");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        // refund is void so use doThrow(...).when(...).
        doThrow(refundFailure).when(payment).refund("PAY-71");

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("compensation incomplete",
                () -> assertEquals(
                        FailedAt.SHIPPING, failure.failedAt()),
                () -> assertFalse(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        1, failure.getSuppressed().length),
                () -> assertSame(
                        refundFailure, failure.getSuppressed()[0])
        );

        // Core condition: refund error does not block release.
        verify(payment).refund("PAY-71");
        verify(inventory).release("RSV-71");
    }

    @Test
    void hai_bu_tru_deu_loi_phai_ghi_nhan_ca_hai() {
        ShippingUnavailableException shipFailure =
                new ShippingUnavailableException("no carrier");
        IllegalStateException refundFailure =
                new IllegalStateException("refund unavailable");
        IllegalStateException releaseFailure =
                new IllegalStateException("inventory unavailable");

        when(inventory.reserve("ORD-71", "BOOK", 2))
                .thenReturn(new Reservation("RSV-71"));

        when(payment.charge(
                "ORD-71", new BigDecimal("250.00")))
                .thenReturn(new ChargeReceipt("PAY-71"));

        when(shipping.schedule("ORD-71", "BOOK", 2))
                .thenThrow(shipFailure);

        doThrow(refundFailure).when(payment).refund("PAY-71");
        doThrow(releaseFailure).when(inventory)
                .release("RSV-71");

        WorkflowFailure failure = assertThrows(
                WorkflowFailure.class,
                () -> sut.place(validOrder()));

        assertAll("two compensation failures",
                () -> assertFalse(failure.compensationComplete()),
                () -> assertSame(
                        shipFailure, failure.getCause()),
                () -> assertEquals(
                        2, failure.getSuppressed().length),
                () -> assertSame(
                        refundFailure, failure.getSuppressed()[0]),
                () -> assertSame(
                        releaseFailure, failure.getSuppressed()[1])
        );

        // Both were attempted, not blocked by the first failure.
        verify(payment).refund("PAY-71");
        verify(inventory).release("RSV-71");
    }
}
```

### Why is this a well-targeted unit test?

- **`OrderSaga` is real code** called in every test: validation, price multiplication, exception branches, and orchestration all run for real.
- Ports perform no I/O. Mocks `InventoryPort`, `PaymentPort`, and `ShippingPort` only return data or throw intentional exceptions.
- `assertAll` verifies **multiple meaningful properties of the outcome or failure**, while `verify` confirms external effects.
- `ArgumentCaptor<BigDecimal>` checks **the actual amount computed and passed by the SUT**, instead of merely verifying `any(BigDecimal.class)`.
- `InOrder` is used on **the branch that requires compensation order**, not mechanically across every test.
- `doThrow` fits `void refund(...)` and `void release(...)` to simulate infrastructure failures.
- `verifyNoInteractions` confirms **zero effects on forbidden ports** in early-failure branches.
- No need for `reset(mock)`, `lenient()`, or stubbing every port in `@BeforeEach`.

### Intentional limitations of the example code

`WorkflowFailure.compensationComplete()` here states that **the simulated compensation calls did not throw**. It **does not prove a real refund settled financially**, does not confirm cross-system consistency, and does not replace a durable state record.

The sample code catches **`PaymentRejectedException` and `ShippingUnavailableException` representing definitive failures**. Ambiguous errors like timeouts after sending a request are not equivalent to these two types. Furthermore, the ports return valid record IDs on success; real systems must handle missing IDs, `null` returns, or malformed responses per the adapter contract.

## 7. Testing "Do Not Compensate When Nothing Exists to Compensate"

A typical business bug is calling refund or release even when the corresponding step did not succeed.

### 7.1. Validation failure

```java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> sut.place(new Order(
                "ORD-71", "BOOK", 0,
                new BigDecimal("125.00"))));

verifyNoInteractions(inventory, payment, shipping);
```

This is a **zero-effects** contract for invalid input. If the SUT accidentally reserves before validating, the test fails even if the final exception type matches.

### 7.2. Inventory reservation failure

```java
when(inventory.reserve("ORD-71", "BOOK", 2))
        .thenThrow(new OutOfStockException("not enough stock"));

assertThrows(
        OutOfStockException.class,
        () -> sut.place(validOrder()));

verify(inventory, never()).release(anyString());
verifyNoInteractions(payment, shipping);
```

Because `reserve` definitively failed, there is no reservation ID to release. Conversely, if an API could **reserve stock successfully yet throw due to a lost response**, that situation needs a different reconciliation approach. Never assume "an exception was thrown, so surely no side effect occurred."

### 7.3. Payment definitively declined

```java
when(payment.charge(eq("ORD-71"), any(BigDecimal.class)))
        .thenThrow(new PaymentRejectedException("declined"));
```

In the example, the test still needs to **release the reservation**, yet not refund because there is no payment ID. If the gateway returns a "pending" or "unknown" status, do not use a definitively-declined scenario to conclude refund behavior is safe.

## 8. Distinguishing the Root Cause from Compensation Errors

An anti-pattern that loses diagnostic information:

```java
try {
    payment.refund(charge.id());
} catch (RuntimeException error) {
    throw error; // Loses shipping failure context and skips release.
}
```

In a compensation workflow, **secondary errors must not bury the original error**. If refund fails and release also fails, there must be a way to keep both so operators know which steps remain unfinished.

In the main example:

```java
WorkflowFailure failure = assertThrows(
        WorkflowFailure.class,
        () -> sut.place(validOrder()));

assertSame(originalShippingFailure, failure.getCause());
assertFalse(failure.compensationComplete());

Throwable[] compensationErrors = failure.getSuppressed();
assertEquals(2, compensationErrors.length);
```

`originalShippingFailure` and the stubbed data in this snippet correspond to `hai_bu_tru_deu_loi_phai_ghi_nhan_ca_hai`.

### What information must be preserved in real production?

| Information | Why it matters |
| --- | --- |
| `orderId` and correlation/request ID | Correlates every step across one workflow. |
| `reservationId` | Identifies the exact reservation to release or inspect. |
| `paymentId` | Identifies the right transaction to refund, avoiding misdirected refunds. |
| First failed step and cause | Separates business failures from connectivity failures. |
| Requested compensations | Knows whether refund/release were already attempted. |
| Confirmation status of each compensation | Prevents treating "called" as "settled." |
| Reconciliation-needed state | Prevents declaring an order safely failed while funds/stock remain unresolved. |

In real systems, this information typically needs to be **durably persisted**, not merely held inside an HTTP request's exception. Orchestration unit tests only protect the logic producing that information; integration or workflow tests must check that data is saved and recoverable.

## 9. `InOrder`: Locking Order Only When It Is the Contract

The example chose reverse compensation order: **refund first, release second**.

```java
InOrder ordered = inOrder(inventory, payment, shipping);

ordered.verify(inventory)
        .reserve("ORD-71", "BOOK", 2);
ordered.verify(payment)
        .charge("ORD-71", new BigDecimal("250.00"));
ordered.verify(shipping)
        .schedule("ORD-71", "BOOK", 2);
ordered.verify(payment).refund("PAY-71");
ordered.verify(inventory).release("RSV-71");
```

`InOrder` should only protect steps with **genuine ordering constraints**: never charge before reserve succeeds, never refund before obtaining a payment ID, and follow a specific undo policy if required.

If the workflow permits both compensations to run independently or in parallel, ordered verification creates brittle tests. In that case use:

```java
verify(payment).refund("PAY-71");
verify(inventory).release("RSV-71");
```

and assert appropriate state/behavior. Avoid `verifyNoMoreInteractions(...)` across all mocks unless every extra invocation truly violates the contract.

### `InOrder` also does not prove external compensation completed

It confirms **invocation order recorded by Mockito**, not that the refund settled or inventory updated in the DB. Proving real external state requires integration/contract tests, or asserting state stored in a transparent fake/state store.

## 10. `ArgumentCaptor`: Compensating the Right ID, Not Just "Called"

An overly broad verification:

```java
verify(payment).refund(anyString());
verify(inventory).release(anyString());
```

only proves the SUT called both methods with non-null strings, without proving the right target was compensated.

For simple IDs, verify literals:

```java
verify(payment).refund("PAY-71");
verify(inventory).release("RSV-71");
```

If IDs are generated dynamically or passed inside a multi-field DTO, use captors:

```java
ArgumentCaptor<String> refundId =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> releaseId =
        ArgumentCaptor.forClass(String.class);

verify(payment).refund(refundId.capture());
verify(inventory).release(releaseId.capture());

assertAll("compensation targets",
        () -> assertEquals("PAY-71", refundId.getValue()),
        () -> assertEquals("RSV-71", releaseId.getValue())
);
```

When checking `BigDecimal` amounts or multi-field requests, captors are especially valuable. For a fixed ID, `verify(mock).method("ID")` is usually cleaner. Use captors to **read actual arguments from invocations that occurred**, not to stub or mask mismatches.

### Captors do not prove a task runs only once across retries

`verify(payment).refund("PAY-71")` by default checks one matching invocation **within one test execution**. It does not guarantee a distributed system handles duplicate events, queue retries, or resent requests later. For idempotency requirements, design **idempotency keys**, state ledgers, or idempotent API operations, and test repeated calls explicitly.

## 11. Compensation Failure Is Also a Business Scenario

Suppose shipping fails and refund throws an exception too:

```java
doThrow(new IllegalStateException("refund unavailable"))
        .when(payment).refund("PAY-71");
```

If orchestration code wrote:

```java
payment.refund(charge.id());
inventory.release(reservation.id());
```

then `inventory.release(...)` **would never execute** when refund throws. That risks holding stock indefinitely even though refund already failed.

The main example deliberately separates them:

```java
try {
    payment.refund(charge.id());
} catch (RuntimeException refundError) {
    compensationErrors.add(refundError);
}

try {
    inventory.release(reservation.id());
} catch (RuntimeException releaseError) {
    compensationErrors.add(releaseError);
}
```

Because the two `try` blocks are separate, **refund failure does not block release**. Tests must check:

1. Returned exception records the **original `SHIPPING` step**.
2. `compensationComplete() == false`, avoiding a false claim of safe compensation.
3. `getCause()` remains the shipping failure.
4. `getSuppressed()` contains the refund failure (and possibly the release failure).
5. `verify(inventory).release("RSV-71")` confirms release was still attempted.

**Never swallow compensation errors and return success.** If you must avoid throwing an exception to the caller, a result like `NEEDS_RECONCILIATION` with transaction references can also work; what matters is that the status **never misleads** the caller into thinking everything succeeded cleanly.

## 12. Partial Success in an **Independent Batch** Differs from Saga Compensation

A batch processing multiple items can be designed to **continue after one item fails** and **keep the items that succeeded**.

Suppose the API looks like:

```java
interface ItemWriter {
    void write(String sku);
}

record ItemResult(
        String sku, boolean accepted, String errorCode) { }

static final class ItemRejectedException extends RuntimeException {
    ItemRejectedException(String message) {
        super(message);
    }
}

static final class BatchImporter {
    private final ItemWriter writer;

    BatchImporter(ItemWriter writer) {
        this.writer = writer;
    }

    List<ItemResult> importItems(List<String> skus) {
        List<ItemResult> results = new ArrayList<>();

        for (String sku : skus) {
            try {
                writer.write(sku);
                results.add(new ItemResult(sku, true, null));
            } catch (ItemRejectedException rejected) {
                results.add(new ItemResult(
                        sku, false, rejected.getMessage()));
            }
        }
        return List.copyOf(results);
    }
}
```

The snippet uses `java.util.List` and `java.util.ArrayList`. It assumes only `ItemRejectedException` is continuable; other unknown technical errors are **not caught**. The contract states that one rejected item **does not cancel items already processed successfully**.

A JUnit 5 + Mockito test for this behavior:

```java
ItemWriter writer = mock(ItemWriter.class);
BatchImporter sut = new BatchImporter(writer);

doThrow(new ItemRejectedException("INVALID_SKU"))
        .when(writer).write("PEN");

List<ItemResult> results = sut.importItems(
        List.of("BOOK", "PEN", "ERASER"));

assertEquals(List.of(
        new ItemResult("BOOK", true, null),
        new ItemResult("PEN", false, "INVALID_SKU"),
        new ItemResult("ERASER", true, null)
), results);

verify(writer).write("BOOK");
verify(writer).write("PEN");
verify(writer).write("ERASER");
```

The output data proves **the first and last items were accepted while the middle item was rejected**, rather than only checking call counts. Mockito verification shows all three requests were sent to the writer per contract. This example has no `refund` or `release` because the batch policy permits partial success.

### Comparison table between the two policies

| Criterion | Order Saga | Independent multi-item batch |
| --- | --- | --- |
| Unit of success | Entire single-order workflow. | Each individual item in the list. |
| When a later step/item fails | May need to compensate earlier steps. | Can continue other items and keep succeeded ones. |
| Public outcome | Receipt, or error carrying compensation state. | List of `ItemResult` or per-item report. |
| Using Mockito to verify | Refund/release exact IDs, no forbidden effects. | Remaining items still processed, per-item errors reflected. |
| Risk if tested poorly | Missed refunds, stuck reservations, wrong status reported. | Losing valid results, stopping batch early, or misreporting item counts. |

Do not automatically add compensation in a batch just because one item failed. **Business policy** determines the degree of all-or-nothing.

## 13. Trap: Payment Timeout Does Not Equal Payment Declined

An important real-world issue: a payment gateway may receive a `charge` request, process the transaction, and then **lose connection before returning a payment ID**. If the SUT sees a timeout and assumes "not charged," it might release stock while funds remain held.

Distinguish:

- **Definitive failure:** the gateway confirmed the transaction did not occur (`PaymentRejectedException` in the example).
- **Definitive success:** the gateway confirmed the charge and returned a payment ID.
- **Unknown outcome:** timeouts, lost responses, or pending statuses do not prove success or failure.

| Charge outcome | Can refund immediately? | Appropriate handling |
| --- | --- | --- |
| Definitively declined, no charge | No transaction to refund. | Release reservation. |
| Succeeded with payment ID | Can refund via API. | Refund exact ID if next step fails. |
| Unknown outcome | **Cannot infer from exception alone.** | Query status by idempotency key, store pending, reconcile, and retry under control. |

A good unit test suite should test the **unknown-outcome branch** if the real system has that response type. However, design explicit state and APIs for it; do not stretch `PaymentRejectedException` in the example to mean "every payment error is a decline."

### Idempotency matters more than `verify` counts in a single run

Suppose a refund request was processed yet the response was lost. If a retry sends another refund, problems can arise depending on the API. A solution typically requires:

- Stable idempotency keys for each charge/refund/release operation.
- Durable records tracking attempts and outcomes.
- APIs supporting status lookup or guaranteeing repeated operations do not duplicate effects.
- Retry/backoff policies with bounded attempts.
- Reconciliation mechanisms if outcomes remain unclear.

Unit tests can verify **the same idempotency key was used across retries** or that a fake ledger does not create duplicate rows. Integration/contract tests must prove real behavior with the adapter/gateway. `times(1)` inside one method does not magically deliver cross-system exactly-once processing.

## 14. When Should a Stateful Fake Be Used?

If the system has an `OrderRepository` storing `RESERVED`, `CHARGED`, `COMPENSATED`, and `NEEDS_RECONCILIATION` states, an in-memory fake can help assert the **final** state instead of verifying every `save(...)` call.

Minimal interface and fake example:

```java
enum OrderStatus {
    NEW, RESERVED, CHARGED,
    COMPLETED, COMPENSATED, NEEDS_RECONCILIATION
}

interface OrderStatusStore {
    void put(String orderId, OrderStatus status);
    OrderStatus get(String orderId);
}

final class InMemoryOrderStatusStore implements OrderStatusStore {
    private final Map<String, OrderStatus> states =
            new HashMap<>();

    @Override
    public void put(String orderId, OrderStatus status) {
        states.put(orderId, status);
    }

    @Override
    public OrderStatus get(String orderId) {
        return states.get(orderId);
    }
}
```

Requires importing `java.util.Map` and `java.util.HashMap`. This is an **extended design option**, not an existing dependency in Section 6's complete `OrderSaga`. If the SUT actually uses `OrderStatusStore`, tests can create a fresh fake per case and check:

```java
assertEquals(
        OrderStatus.NEEDS_RECONCILIATION,
        store.get("ORD-71"));
```

**Do not put business state-decision logic into the fake** in place of the SUT: the fake only stores and reads states. The SUT itself must decide when to transition to `COMPENSATED` or `NEEDS_RECONCILIATION`.

A `HashMap` fake lacks real transactions, locks, or durability. If workflow state must survive restarts, write integration tests with a real repository and proper durability strategies.

## 15. Stubbing and Strictness per Scenario

A validation test calls no dependencies:

```java
@Test
void invalid_input_does_not_call_ports() {
    assertThrows(IllegalArgumentException.class,
            () -> sut.place(invalidOrder));

    verifyNoInteractions(inventory, payment, shipping);
}
```

Avoid putting stubbings for reserve, charge, and shipping in `@BeforeEach`. Under `MockitoExtension` with `Strictness.STRICT_STUBS`, unused stubs can trigger `UnnecessaryStubbingException`. Per-branch local stubbing keeps tests precise and failure messages clear.

### `thenThrow`, `doThrow`, and `Answer`

| Tool | Use when | Example |
| --- | --- | --- |
| `when(mock.method()).thenReturn(value)` | Value-returning method, simulating success. | `reserve(...)` returns `Reservation`. |
| `when(mock.method()).thenThrow(error)` | Value-returning method, simulating failure. | `schedule(...)` throws definitive failure. |
| `doThrow(error).when(mock).voidMethod(...)` | `void` method needing failure simulation. | `refund(paymentId)` throws error. |
| `thenAnswer(invocation -> ...)` | Response depends on arguments and stays small and clear. | Gateway stub returns ID derived from order ID. |
| Stateful fake | Dependency needs consistent state across multiple calls. | `OrderStatusStore` or simple inventory. |

Do not build a whole refund/release state machine inside multiple `Answer`s when you are trying to test **the SUT's own state machine**. Doing so can duplicate flawed business logic on both sides so tests still pass.

### Matchers must be strict enough

```java
verify(payment).refund("PAY-71");
```

is usually better than:

```java
verify(payment).refund(anyString());
```

if the goal is ensuring the right transaction is refunded. Similarly, `verify(inventory).release("RSV-71")` protects the exact reservation. `anyString()` should not be used just to "avoid mismatches."

For `BigDecimal`, `equals` checks scale too. If the requirement is only comparing **numerical value**, you can use `argThat(amount -> amount != null && amount.compareTo(expected) == 0)` instead of `eq(expected)`; if scale is part of the currency contract, keep the exact matcher.

## 16. Anti-Patterns and Dangerous False Positives

### 16.1. Mocking the orchestrator method itself

```java
OrderSaga sut = mock(OrderSaga.class);

// If you stub place() and assert that value,
// real reserve/charge/compensation code never runs.
```

Tests meant to protect orchestration **must call the real SUT**, never stub `place(...)`.

### 16.2. Catching only the exception without checking compensation

```java
assertThrows(WorkflowFailure.class,
        () -> sut.place(validOrder()));
```

That line does not show **whether refund/release ran** or whether compensation errors were swallowed. Add assertions on error metadata and verify the required ports.

### 16.3. Always calling refund in every failure branch

If payment never succeeded or no payment ID exists, refunding can be meaningless or hazardous. Payment-rejected tests should verify `never().refund(...)`.

### 16.4. First compensation failure blocks subsequent compensations

If refund fails and release is never called, state worsens. When the contract requires **best effort on both**, tests must confirm **both were attempted** even when the first threw.

### 16.5. Hiding the root cause behind a refund exception

The root failure is shipping unavailability; refund failure is supplemental context. Throwing only the refund exception leaves the caller blind to why the saga entered compensation. Keep the root cause and attach secondary errors, or return a structured result.

### 16.6. Equating "called refund" with "money was refunded"

Mockito only records invocations. Whether the gateway accepted the refund, settled funds, or achieved eventual consistency must be tested outside orchestration unit tests.

### 16.7. Sprinkling `verifyNoMoreInteractions` everywhere

Makes tests brittle when the SUT adds tracing, auditing, or another legitimate call. Verify only interactions genuinely permitted or forbidden.

### 16.8. Forgetting idempotency on retries

A request may be processed twice via queues, worker restarts, or timeouts. If compensation is not idempotent, a single passing test does not ensure safety. Design and test retries/idempotency per contract.

### 16.9. Assuming every Java exception means one business error

A buggy `NullPointerException` is not automatically "payment rejected." The example code catches meaningful definitive exceptions. Unexpected errors, timeouts, and missing data need explicit strategies rather than funneling every `RuntimeException` into the same compensation branch.

### 16.10. Testing only full-batch success or full-batch failure

For batches allowing partial success, omitting a **success – failure – success** scenario can miss bugs that abort processing early or drop already-succeeded items.

## 17. Effect-Matrix Test Design Process

Apply this to a multi-step workflow:

1. **List every external effect**: reserve, charge, schedule, refund, release.
2. **Identify the commit point of success** for each effect and its proof data: reservation ID, payment ID, shipment ID.
3. **Mark definitive failure points** and unknown-outcome situations.
4. **Define the corresponding compensation** when earlier effects succeeded and a later step fails.
5. **Determine whether compensation order is mandatory**; only use `InOrder` when it is.
6. **Design structured results/errors**: succeeded, failed & compensated, incomplete compensation, needs reconciliation.
7. **Instantiate the real SUT and mock/fake dependency boundaries**; never mock the state machine itself.
8. **Stub minimally per matrix row**, avoiding unused setup for other branches.
9. **Invoke the public API**, asserting output or exception and error metadata.
10. **Verify required and forbidden interactions**, especially refund/release with exact IDs.
11. **Inject failures into each compensation action**, ensuring a refund failure does not block release and secondary errors are recorded.
12. **Verify retries, idempotency, and durable state** at the appropriate layer if the workflow runs distributed.
13. **Evaluate test brittleness**: drop helper verifications, keep business guarantees.
14. **Separate orchestration unit tests from gateway integration/contract tests**, as each layer proves different properties.

## 18. Practice Exercises

### Exercise 1: Cancel reservation when payment is declined

Add a test for `PaymentRejectedException`. Assert:

- `failedAt() == PAYMENT`.
- `compensationComplete() == true` when release succeeds.
- `release("RSV-71")` was called.
- `refund(...)` was not called, and `shipping` had no interactions.

Explain why there is no successful payment ID to refund.

### Exercise 2: Two independent compensation errors

Configure both `refund("PAY-71")` and `release("RSV-71")` to throw errors. The test must prove:

- The SUT **attempted both operations**.
- The root cause remains `ShippingUnavailableException`.
- Both secondary errors are preserved, not lost.
- The outcome is **not marked compensation complete**.

### Exercise 3: Batch allowing partial success

With the list `["BOOK", "PEN", "ERASER"]`, configure the writer to reject `"PEN"`. Assert:

- Two items are accepted.
- One item is rejected with the error code.
- `"ERASER"` is still processed after `"PEN"` fails.
- `"BOOK"` is not automatically rolled back if requirements allow partial success.

### Exercise 4: Unknown charge outcome

Design an additional `PENDING_RECONCILIATION` outcome for a payment gateway timeout. Do not assume charged or uncharged. Determine:

- Which idempotency key is needed?
- Should inventory keep the reservation until reconciliation?
- When is refund/release permitted?
- Which state must be durably persisted?
- What belongs in orchestration unit tests vs. integration tests?

This is an **open** design exercise; there is no single policy across all payment providers.

## 19. Self-Check Questions

**1. An order reserved stock and charged payment, yet failed to schedule shipment. Is this full success?**  
No. This is **partial success**; the workflow must compensate or move to a follow-up state per contract.

**2. After `refund` fails, should `release` be skipped?**  
No, if policy requires attempting both compensations. Write separate try/catch blocks so refund failure does not block release.

**3. Why is `verify(payment).refund(anyString())` weaker than `verify(payment).refund("PAY-71")`?**  
It only confirms a refund occurred with a non-null string, without proving the exact charged transaction was refunded.

**4. Should `InOrder` appear in every Saga test?**  
No. Use it only when interaction order is part of the contract. If two compensations are allowed independently, separate `verify` calls are more resilient.

**5. Is `verifyNoInteractions(payment, shipping)` appropriate when `reserve` definitively fails?**  
Yes, if no reservation exists and the contract requires stopping before payment/shipping.

**6. Should you refund when payment times out with no payment ID?**  
You cannot decide from a timeout alone. You need an outcome-confirmation policy, idempotency key, and reconciliation.

**7. Why shouldn't you only assert that `WorkflowFailure` was thrown?**  
Because it does not prove compensation ran properly or no forbidden effects slipped through. Add error-state assertions and appropriate verifications.

**8. When none of the mocked compensation calls throw exceptions, can you claim real money was refunded?**  
No. Mockito only simulates and records invocations. Real gateway behavior requires other tests.

**9. How does `ArgumentCaptor` help on compensation branches?**  
It lets you inspect the actual payment ID, reservation ID, or DTO passed by the SUT to the port and assert the right target was compensated.

**10. What is the difference between Saga partial success and batch partial success?**  
A Saga generally must return the entire workflow to a consistent state via compensation; an independent batch can keep successful items and return individual results per item.

**11. If `@BeforeEach` always stubs every port, what problem can arise?**  
Validation or early-failure branches leave many stubs unused; `STRICT_STUBS` can raise unnecessary-stubbing warnings. Stub locally per scenario.

**12. Why must a refund error be preserved alongside the original shipping error?**  
Because callers and operations teams need to know both **why the workflow failed** and **which compensation step failed**. Swallowing or overwriting the root cause makes reconciliation difficult.

**13. Can a fake repository be used to test the `NEEDS_RECONCILIATION` state?**  
Yes, if the real SUT decides and writes the state through that interface. The fake only stores and reads state without performing business logic on behalf of the SUT.

**14. Does `times(1)` guarantee a refund runs only once in a distributed system?**  
No. It only verifies invocations within a test run. You need idempotency, state persistence, and proper retry/replay tests.

**15. Which test level should be used to verify real refunds and database transactions?**  
Integration/contract tests with controlled adapters, gateways, and data; Mockito unit tests focus on orchestration and choosing the right interactions.

**Conclusion:** Testing partial success is not just throwing an exception and calling `verify` a few times. You must **identify which steps truly succeeded**, **which side effects must be compensated**, **how compensation failures are exposed**, and **which states require reconciliation**. Use JUnit assertions to protect **real SUT** outcomes, Mockito mocks/spies/fakes at the proper boundaries, `ArgumentCaptor` to verify exact data, and `InOrder` only when sequence is part of the contract. For independent batches, do not mechanically undo valid successes; for cross-service Sagas, never confuse "called compensation" with "external systems were safely restored."
