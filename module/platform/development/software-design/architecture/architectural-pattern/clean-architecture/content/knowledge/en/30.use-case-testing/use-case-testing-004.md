# Simulating Gateway Errors, Write Conflicts, and Partial-Step Failures

## Learning Objectives

After this lesson, you can:

- Design use-case unit tests to simulate gateway rejections, timeouts, and unknown outcomes.
- Simulate write conflicts caused by optimistic locking without triggering real race conditions in unit tests.
- Verify behavior when one step has already produced a side effect and a subsequent step fails.
- Verify port call order, passed arguments, compensation, and recovery tasks.
- Distinguish database transactions from sagas when a workflow spans multiple systems.

In Clean Architecture, the use case is where a business flow is orchestrated. Testing it with simulated output ports allows reproducing failures in a controlled way and verifying that the system preserves consistent state when a dependency fails. This lesson uses an order confirmation flow: reserving inventory, capturing payment, and recording order status.

## 1. Identifying Possible Points of Failure

An order confirmation flow may consist of:

1. Loading the order and checking business preconditions.
2. Calling the Inventory gateway to reserve stock.
3. Calling the Payment gateway to capture funds.
4. Saving the confirmed status using optimistic locking.

Different failures carry different meanings:

| Failure point | Example | What to verify |
|---|---|---|
| Before side effects | Order cannot be loaded or is ineligible | Do not call gateways |
| Gateway rejection | Out of stock or payment declined | Do not proceed to next step; release already-held resources if any |
| Gateway unresponsive | Timeout after sending request | Outcome may be unknown; do not assume the transaction never happened |
| Write conflict | Version in database has changed | Do not overwrite newer data; compensate completed side effects |
| Subsequent step failure | Payment captured successfully but saving order fails | Refund and release reservation, or schedule recovery |
| Compensation failure | Refund or release fails | Persist a durable recovery task and raise alerts |

Identify where side effects can arise before writing tests. A failure occurring before calling a gateway requires different behavior from a failure occurring after a provider has reserved inventory or captured funds.

## 2. Keeping Test Boundaries Aligned with Clean Architecture

The application defines the required output ports. Real adapters implement them using HTTP, SDKs, or databases; unit tests replace adapters with mocks or fakes.

Example contracts:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findPending(OrderId orderId);
    Optional<Order> findById(OrderId orderId);
    void save(Order order, long expectedVersion);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.OrderLine;
import com.acme.shop.order.domain.ReservationId;
import java.util.List;

public interface InventoryPort {
    Reservation reserve(
        OrderId orderId,
        List<OrderLine> lines,
        String idempotencyKey
    );

    void release(ReservationId reservationId, String idempotencyKey);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Money;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.PaymentId;

public interface PaymentPort {
    CaptureResult capture(
        OrderId orderId,
        Money amount,
        String idempotencyKey
    );

    void refund(PaymentId paymentId, String idempotencyKey);
}
~~~

`CaptureResult` must distinguish three outcomes because a timeout does not necessarily mean the provider has not captured the funds:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.PaymentId;

public sealed interface CaptureResult {
    record Captured(PaymentId paymentId) implements CaptureResult {}
    record Declined(String reasonCode) implements CaptureResult {}
    record Unknown() implements CaptureResult {}
}
~~~

Identifier types and the recovery port are owned by the application:

~~~java
package com.acme.shop.order.domain;

public record ReservationId(String value) {
    public ReservationId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Reservation ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.ReservationId;

public record Reservation(ReservationId id) {}
~~~

~~~java
package com.acme.shop.order.domain;

public record PaymentId(String value) {
    public PaymentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public interface RecoveryPort {
    void enqueue(RecoveryAction action);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;
import java.util.Objects;

public record RecoveryAction(
    Kind kind,
    OrderId orderId,
    ReservationId reservationId,
    PaymentId paymentId,
    String operationId
) {
    public RecoveryAction {
        Objects.requireNonNull(kind);
        Objects.requireNonNull(operationId);
        switch (kind) {
            case RECONCILE_RESERVATION, RECONCILE_ORDER ->
                Objects.requireNonNull(orderId);
            case RECONCILE_PAYMENT -> {
                Objects.requireNonNull(orderId);
                Objects.requireNonNull(reservationId);
            }
            case RELEASE_RESERVATION -> Objects.requireNonNull(reservationId);
            case REFUND_PAYMENT -> Objects.requireNonNull(paymentId);
        }
    }

    public enum Kind {
        RECONCILE_RESERVATION,
        RECONCILE_PAYMENT,
        RECONCILE_ORDER,
        RELEASE_RESERVATION,
        REFUND_PAYMENT
    }

    public static RecoveryAction reconcileReservation(
        OrderId orderId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_RESERVATION, orderId, null, null, operationId
        );
    }

    public static RecoveryAction reconcilePayment(
        OrderId orderId, ReservationId reservationId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_PAYMENT, orderId, reservationId, null, operationId
        );
    }

    public static RecoveryAction reconcileOrder(
        OrderId orderId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RECONCILE_ORDER, orderId, null, null, operationId
        );
    }

    public static RecoveryAction releaseReservation(
        ReservationId reservationId, String operationId
    ) {
        return new RecoveryAction(
            Kind.RELEASE_RESERVATION, null, reservationId, null, operationId
        );
    }

    public static RecoveryAction refundPayment(
        PaymentId paymentId, String operationId
    ) {
        return new RecoveryAction(
            Kind.REFUND_PAYMENT, null, null, paymentId, operationId
        );
    }

    public boolean isPaymentReconciliationFor(OrderId id) {
        return kind == Kind.RECONCILE_PAYMENT && id.equals(orderId);
    }

    public boolean isOrderReconciliationFor(OrderId id) {
        return kind == Kind.RECONCILE_ORDER && id.equals(orderId);
    }
}
~~~

The command carries a stable operation ID for the same confirmation intent:

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;

public record ConfirmOrderCommand(OrderId orderId, String operationId) {
    public ConfirmOrderCommand {
        if (orderId == null || operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Order and operation IDs are required");
        }
    }
}
~~~

Example application exceptions for two types of persistence outcomes:

~~~java
package com.acme.shop.order.application;

public final class OrderWriteConflict extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class OrderPersistenceOutcomeUnknown extends RuntimeException {}
~~~

The remaining exceptions are simple application error types, each in its own file:

~~~java
package com.acme.shop.order.application;

public final class OrderNotFound extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class ConfirmationPending extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application;

public final class PaymentDeclined extends RuntimeException {
    public PaymentDeclined(String reasonCode) {
        super(reasonCode);
    }
}
~~~

Errors mapped by adapters from gateways are also dedicated types that the application can handle:

~~~java
package com.acme.shop.order.application.port.out;

public final class InventoryUnavailable extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class ReservationOutcomeUnknown extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class CompensationUnavailable extends RuntimeException {}
~~~

~~~java
package com.acme.shop.order.application.port.out;

public final class PaymentUnavailable extends RuntimeException {}
~~~

`Unknown` indicates that the consumer does not yet know the final outcome. For example, the provider may have processed the request while the response was lost on the network. Never automatically treat this state as `Declined`.

Persistence and gateway errors should also be mapped by adapters into types the application understands:

- `OrderWriteConflict`: version no longer matches.
- `InventoryUnavailable`: provider confirmed it cannot reserve stock.
- `ReservationOutcomeUnknown`: reservation request was sent, but the outcome is unknown.
- `CompensationUnavailable`: refund or release could not be executed.
- `OrderPersistenceOutcomeUnknown`: database connection dropped during commit, so it is unknown whether the change was persisted.

Do not leak JPA's `OptimisticLockException`, `HttpStatusCodeException`, or SDK types into the use case. The persistence adapter detects optimistic locking errors and translates them into `OrderWriteConflict`.

In real code, each public type resides in its own Java file. The listed exceptions form the application's error contract; adapters translate technical errors into these types before returning across the port.

## 3. Use Case Orchestration and Side-Effect Compensation

Before calling a gateway, the use case should load the order and verify any domain conditions checkable at that moment. This avoids reserving stock or charging money for an order that is already invalid.

Abbreviated orchestration flow example:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.ConfirmOrderCommand;
import com.acme.shop.order.application.ConfirmationPending;
import com.acme.shop.order.application.OrderNotFound;
import com.acme.shop.order.application.OrderPersistenceOutcomeUnknown;
import com.acme.shop.order.application.OrderWriteConflict;
import com.acme.shop.order.application.PaymentDeclined;
import com.acme.shop.order.application.port.out.*;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;

public final class ConfirmOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final RecoveryPort recovery;

    public ConfirmOrderService(
        OrderRepository orders,
        InventoryPort inventory,
        PaymentPort payments,
        RecoveryPort recovery
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
        this.recovery = recovery;
    }

    public void execute(ConfirmOrderCommand command) {
        Order order = orders.findPending(command.orderId())
            .orElseThrow(OrderNotFound::new);

        order.assertCanConfirm();
        long expectedVersion = order.version();

        Reservation reservation;
        try {
            reservation = inventory.reserve(
                order.id(),
                order.lines(),
                command.operationId() + ":reserve"
            );
        } catch (ReservationOutcomeUnknown unknown) {
            recovery.enqueue(
                RecoveryAction.reconcileReservation(
                    order.id(), command.operationId()
                )
            );
            throw new ConfirmationPending();
        }

        CaptureResult result;
        try {
            result = payments.capture(
                order.id(),
                order.total(),
                command.operationId() + ":capture"
            );
        } catch (PaymentUnavailable unavailable) {
            releaseOrSchedule(reservation, command.operationId());
            throw unavailable;
        }

        if (result instanceof CaptureResult.Declined declined) {
            releaseOrSchedule(reservation, command.operationId());
            throw new PaymentDeclined(declined.reasonCode());
        }

        if (result instanceof CaptureResult.Unknown) {
            recovery.enqueue(
                RecoveryAction.reconcilePayment(
                    order.id(), reservation.id(), command.operationId()
                )
            );
            throw new ConfirmationPending();
        }

        var captured = (CaptureResult.Captured) result;
        order.confirm(
            reservation.id(), captured.paymentId(), command.operationId()
        );

        try {
            orders.save(order, expectedVersion);
        } catch (OrderWriteConflict conflict) {
            boolean sameOperationAlreadyCommitted = orders.findById(order.id())
                .filter(current -> current.wasConfirmedBy(command.operationId()))
                .isPresent();
            if (sameOperationAlreadyCommitted) {
                return;
            }
            refundOrSchedule(captured.paymentId(), command.operationId());
            releaseOrSchedule(reservation, command.operationId());
            throw conflict;
        } catch (OrderPersistenceOutcomeUnknown unknown) {
            recovery.enqueue(
                RecoveryAction.reconcileOrder(order.id(), command.operationId())
            );
            throw new ConfirmationPending();
        }
    }

    private void releaseOrSchedule(
        Reservation reservation,
        String operationId
    ) {
        try {
            inventory.release(
                reservation.id(), operationId + ":release"
            );
        } catch (CompensationUnavailable failure) {
            recovery.enqueue(
                RecoveryAction.releaseReservation(
                    reservation.id(), operationId
                )
            );
        }
    }

    private void refundOrSchedule(PaymentId paymentId, String operationId) {
        try {
            payments.refund(paymentId, operationId + ":refund");
        } catch (CompensationUnavailable failure) {
            recovery.enqueue(
                RecoveryAction.refundPayment(paymentId, operationId)
            );
        }
    }
}
~~~

Types like `ConfirmOrderCommand`, `Reservation`, `RecoveryAction`, and exceptions are illustrative application/domain contracts. `RecoveryPort` must provide durable persistence for recovery tasks. In a real implementation, compensation lists cannot be kept only in memory: the process could crash immediately after the provider has created a side effect.

For timeouts during inventory reservation or payment capture, a stable per-operation idempotency key is required. Reconciliation queries the provider for transaction status using that key or provider reference before deciding whether to proceed, refund, or release inventory. Never issue a new request with a different key simply because the first call timed out.

`PaymentUnavailable` is only for errors where the adapter knows for certain the capture command was not executed. If the request might have reached the provider, the adapter must return `CaptureResult.Unknown` so the use case awaits reconciliation; never throw `PaymentUnavailable` for an ambiguous timeout.

Similarly, if the database connection drops during commit, the client may not know whether the transaction committed. This is `OrderPersistenceOutcomeUnknown`, distinct from `OrderWriteConflict` where it is certain the expected version could not be written. Do not refund or release immediately when commit status is unknown; re-read the order status by order ID / operation ID before deciding.

`releaseOrSchedule` and `refundOrSchedule` intentionally catch compensation failures. If persisting the recovery task itself can fail, the system needs another durable mechanism such as a transactional outbox, durable workflow, or monitored recovery queue. Never report that the workflow was compensated successfully after merely logging an error.

## 4. Simulating Gateway Errors Before Side Effects Occur

Use mocks or fakes to make a gateway throw deterministic errors. Tests must prove that the use case stops at the right place and does not invoke subsequent ports.

The test methods below belong to `ConfirmOrderServiceTest`. Mockito initializes the shared mocks and service for each test:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.*;
import com.acme.shop.order.application.port.out.*;
import com.acme.shop.order.domain.PaymentId;
import com.acme.shop.order.domain.ReservationId;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import java.util.Optional;

import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ExtendWith(MockitoExtension.class)
final class ConfirmOrderServiceTest {
    @Mock OrderRepository orders;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payments;
    @Mock RecoveryPort recovery;

    ConfirmOrderService service;

    @BeforeEach
    void setUp() {
        service = new ConfirmOrderService(orders, inventory, payments, recovery);
    }

    // The illustrative test methods in the following sections live in this class.
}
~~~

`OrderFixtures` is the project's test factory creating a valid `Order` in pending confirmation state. Gateway exceptions are assumed to be runtime exceptions mapped by adapters.

Example: Inventory confirms it cannot reserve stock:

~~~java
@Test
void inventoryUnavailableStopsBeforePaymentAndPersistence() {
    var order = OrderFixtures.pendingOrder();
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(
        eq(order.id()), anyList(), anyString()
    )).thenThrow(new InventoryUnavailable());

    assertThrows(
        InventoryUnavailable.class,
            () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verifyNoInteractions(payments);
    verify(orders, never()).save(any(), anyLong());
    verifyNoInteractions(recovery);
}
~~~

This test checks both the error result and the absence of subsequent side effects. If the use case still calls `Payment` after `Inventory` rejects, the test fails even if the final exception matches.

Additional tests can cover failures when loading the order or when `assertCanConfirm()` fails: `Inventory`, `Payment`, and `Recovery` must not be called.

If `Inventory` already reserved stock but the `Payment` adapter is certain that the capture request was not executed, the use case must release the reservation:

~~~java
@Test
void paymentUnavailableReleasesReservationBeforeReturningFailure() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenThrow(new PaymentUnavailable());

    assertThrows(
        PaymentUnavailable.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(inventory).release(eq(reservation.id()), endsWith(":release"));
    verify(orders, never()).save(any(), anyLong());
}
~~~

For a reservation timeout, the adapter should map it to `ReservationOutcomeUnknown`. The use case schedules reconciliation and does not call `Payment`:

~~~java
@Test
void unknownReservationOutcomeSchedulesReconciliationBeforePayment() {
    var order = OrderFixtures.pendingOrder();
    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenThrow(new ReservationOutcomeUnknown());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.kind() == RecoveryAction.Kind.RECONCILE_RESERVATION
            && order.id().equals(action.orderId())
    ));
    verifyNoInteractions(payments);
    verify(orders, never()).save(any(), anyLong());
}
~~~

## 5. Simulating Payment Declined After Inventory Reservation

When `Inventory` has reserved stock but `Payment` returns `Declined`, the use case must release the reservation. The order must not be saved as confirmed.

~~~java
@Test
void paymentDeclinedReleasesReservationAndDoesNotSaveOrder() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Declined("CARD_DECLINED"));

    assertThrows(
        PaymentDeclined.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(inventory).release(
        eq(reservation.id()),
        endsWith(":release")
    );
    verify(orders, never()).save(any(), anyLong());
    verify(payments, never()).refund(any(), anyString());
}
~~~

In an explicit decline scenario, there is no successful payment to refund. The required action is releasing the reservation. If releasing also fails, the use case records a recovery task for retry and monitoring.

## 6. Simulating Timeouts with Unknown Outcomes

A timeout does not prove the provider did not process the request. For payments, tests must verify that the system does not refund a payment whose status is unknown and does not prematurely release stock if that decision depends on the payment outcome.

~~~java
@Test
void unknownPaymentOutcomeSchedulesReconciliation() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Unknown());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.isPaymentReconciliationFor(order.id())
    ));
    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
    verify(orders, never()).save(any(), anyLong());
}
~~~

This is a pending-reconciliation state, neither final success nor final failure. A recovery worker checks the payment status using the idempotency key; only after learning the outcome does it decide whether to confirm the order or compensate the reservation.

## 7. Simulating Write Conflicts After Gateway Success

Optimistic locking is often implemented with a `version` column. The database adapter runs a conditional update:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    reservation_id = :reservationId,
    payment_id = :paymentId,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion;
~~~

If the number of updated rows is 0, the version changed or the record is no longer eligible. The adapter translates that situation into `OrderWriteConflict`. Never overwrite newer data with a stale version.

In unit tests, there is no need to run two concurrent transactions. Simulate the output port throwing `OrderWriteConflict` to verify the use case's reaction:

~~~java
@Test
void writeConflictAfterCaptureTriggersRefundAndRelease() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(orders.findById(order.id())).thenReturn(Optional.empty());
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        OrderWriteConflict.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(payments).refund(
        eq(paymentId),
        eq("op-1:refund")
    );
    verify(inventory).release(
        eq(reservation.id()),
        eq("op-1:release")
    );
    verify(inventory).reserve(
        eq(order.id()), eq(order.lines()), eq("op-1:reserve")
    );
    verify(payments).capture(
        eq(order.id()), eq(order.total()), eq("op-1:capture")
    );
}
~~~

If a concurrent request already committed the same operation ID, the current call must not refund the payment used by that request:

~~~java
@Test
void sameOperationAlreadyCommittedIsTreatedAsSuccess() {
    var pending = OrderFixtures.pendingOrder();
    var confirmed = OrderFixtures.confirmedBy(pending.id(), "op-1");
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(pending.id())).thenReturn(Optional.of(pending));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(pending), anyLong());
    when(orders.findById(pending.id())).thenReturn(Optional.of(confirmed));

    service.execute(new ConfirmOrderCommand(pending.id(), "op-1"));

    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
}
~~~

This test proves that when saving fails after capturing payment, the use case attempts to refund the money and release the stock. A separate persistence adapter integration test should use a real database or Testcontainers to verify that the versioned statement actually detects conflicts.

Before compensating, the use case re-reads the order to check whether a concurrent request with the same operation ID already confirmed the order successfully. If the same intent was already committed, treat the current request as a duplicate and do not refund/release the used transaction. Only if the order was updated by a different operation should the side effects of the current operation be compensated. Therefore, the operation ID must remain stable across retries and be persisted alongside the confirmation result.

The `Order` domain entity needs to store the operation ID when transitioning to confirmed status and provide the `wasConfirmedBy(operationId)` check. This is data supporting use-case idempotency, not a flag inferred by an adapter.

Re-reading must use a transaction able to see the latest commit; do not use a stale snapshot from the transaction that encountered the conflict. In systems with strict isolation, opening a new read transaction may be necessary before deciding on compensation.

If `save` loses its connection during commit, the commit outcome may be unknown. Tests must ensure the use case schedules re-reading the order status rather than rushing to refund or release:

~~~java
@Test
void unknownDatabaseCommitSchedulesOrderReconciliation() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new OrderPersistenceOutcomeUnknown())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        ConfirmationPending.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.isOrderReconciliationFor(order.id())
    ));
    verify(payments, never()).refund(any(), anyString());
    verify(inventory, never()).release(any(), anyString());
}
~~~

## 8. Testing That Compensation Can Also Fail

Never assume compensation operations always succeed. Test each branch:

- If refund fails, a refund task must be created for retry.
- If release fails, a release task must be created for retry.
- One failed compensation must not prevent attempting the remaining compensation.
- Recovery tasks must carry the operation ID, resource ID, and idempotency key so retries are safe.

For example, when refund fails while release succeeds, the test verifies that recovery receives the exact refund task and inventory is still released. When recovery storage is unavailable, the failure must be surfaced via telemetry/alerts and durable recovery procedures; never swallow the exception.

~~~java
@Test
void failedRefundIsScheduledAndDoesNotPreventInventoryRelease() {
    var order = OrderFixtures.pendingOrder();
    var reservation = new Reservation(new ReservationId("r-17"));
    var paymentId = new PaymentId("pay-91");

    when(orders.findPending(order.id())).thenReturn(Optional.of(order));
    when(orders.findById(order.id())).thenReturn(Optional.empty());
    when(inventory.reserve(any(), anyList(), anyString()))
        .thenReturn(reservation);
    when(payments.capture(any(), any(), anyString()))
        .thenReturn(new CaptureResult.Captured(paymentId));
    doThrow(new CompensationUnavailable())
        .when(payments).refund(eq(paymentId), anyString());
    doThrow(new OrderWriteConflict())
        .when(orders).save(same(order), anyLong());

    assertThrows(
        OrderWriteConflict.class,
        () -> service.execute(new ConfirmOrderCommand(order.id(), "op-1"))
    );

    verify(recovery).enqueue(argThat(action ->
        action.kind() == RecoveryAction.Kind.REFUND_PAYMENT
            && paymentId.equals(action.paymentId())
    ));
    verify(inventory).release(eq(reservation.id()), endsWith(":release"));
}
~~~

## 9. Distinguishing Unit Tests, Integration Tests, and Saga Tests

| Test type | What to prove | Suitable tools |
|---|---|---|
| Use-case unit test | Port call ordering, error branches, compensation, skipping subsequent steps | Fakes, Mockito, JUnit |
| Adapter test | Mapping timeouts, HTTP 4xx/5xx, provider errors into application errors | WireMock or HTTP mock server |
| Persistence integration test | Real optimistic locking and transactions | Testcontainers, test database |
| Workflow/saga test | Retries, reconciliation, compensation across steps and runs | Fake clock, durable workflow tests, message tests |
| End-to-end test | Key flows with wired adapters | Staging or integration environment |

Unit tests simulating conflicts with exceptions are appropriate for verifying use-case orchestration. They do not prove that the database implements optimistic locking properly; that is the responsibility of persistence integration tests.

## 10. Principles for Testing Failures

1. **Verify both outcomes and interactions.** Asserting the exception alone is insufficient; verify which ports were called, which were not, and what arguments were passed.
2. **Use stable idempotency keys.** Retries or compensations must never create duplicate transactions.
3. **Distinguish definite failures from unknown outcomes.** A timeout may occur after the provider has already executed the side effect.
4. **Do not rely on database transactions to assume external system rollback.** Local rollbacks cannot automatically undo payment or inventory providers.
5. **Compensation must be retryable.** Persist recovery tasks durably, track status, and alert on overdue tasks.
6. **Do not mock domain logic.** Use real domain objects to verify invariants; mock boundary dependencies.

## 11. Review Checklist

- [ ] Tests cover gateway rejections, gateway timeouts, and unknown outcomes.
- [ ] Errors prior to side effects do not call downstream ports.
- [ ] Payment decline after reservation releases the reservation.
- [ ] Optimistic locking conflict after capture refunds and releases.
- [ ] Failed compensation creates a retryable recovery task.
- [ ] Every external operation carries an appropriate idempotency key.
- [ ] Timeouts are not treated as proof that the provider never processed the request.
- [ ] Persistence adapters translate database errors into application errors.
- [ ] Unit tests and integration tests divide responsibilities properly.
- [ ] Tests verify state, side effects, ordering, and port invocation counts.

## 12. Practical Exercise

An order confirmation use case executes three steps: reserving stock in Inventory, capturing payment via Payment, and updating the order in the database. In production, Payment sometimes times out; sometimes Payment succeeds but the database reports an optimistic-lock conflict. Occasionally, a refund also cannot execute immediately.

Design a test suite following Clean Architecture.

In your solution:

1. Identify the output ports and error types adapters must map.
2. Write a test for Inventory rejection and prove Payment is not called.
3. Write a test for Payment decline after reservation and verify the reservation is released.
4. Write a test for a Payment timeout with unknown outcome and verify the use case schedules reconciliation.
5. Simulate `OrderWriteConflict` after Payment succeeds; verify refund and release.
6. Simulate a failed refund; verify a recovery task is recorded and can be retried.
7. Describe the integration test needed to prove optimistic locking works with a real database.

A sound design makes clear which step produced a side effect, which step needs compensation, when reconciliation must be awaited, and how tests prove the use case never leaves inconsistent business state when a dependency fails.
