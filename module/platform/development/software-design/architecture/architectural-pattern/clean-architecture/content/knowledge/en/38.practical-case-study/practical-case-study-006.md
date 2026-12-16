# Handling Failed Payments, Duplicate Requests, and Concurrent Updates

## Learning Objectives

After this lesson, you will be able to:

- Design a payment flow that stays safe when clients retry requests or workers process messages multiple times.
- Use an idempotency key to recognize repeated requests and detect key reuse with a different payload.
- Use optimistic concurrency so only one payment attempt can claim the right to update an order.
- Distinguish explicit payment declines from timeouts with unknown outcomes.
- Separate use cases, output ports, adapters, outbox, and recovery mechanisms according to Clean Architecture.
- Write unit tests and integration tests for critical failure scenarios.

The case study uses an online store. A customer clicks pay, a slow network causes the browser to resend the request; a worker may receive a message multiple times; while payment is processing, another process may cancel or update the order. The goal is never to charge twice, never to overwrite newer state, and never to mark an order paid when the provider has not confirmed it.

## 1. Define States and Invariants

An order has these main statuses:

| Status | Meaning | Next Action |
|---|---|---|
| `PENDING_PAYMENT` | Order awaiting payment | Start a payment attempt |
| `PAYMENT_PROCESSING` | Attempt created and waiting on provider | Wait for outcome or reconcile |
| `PAYMENT_FAILED` | Provider explicitly declined | Can retry with a new attempt |
| `PAID` | Payment confirmed | Do not create a new charge attempt |
| `CANCELLED` | Order cancelled | Do not start or complete payment as an active order |

Each payment attempt has its own ID and status: `CREATED`, `PROCESSING`, `UNKNOWN`, `SUCCEEDED`, `DECLINED`, or `COMPENSATION_PENDING`.

The domain aggregate protects the precondition for starting payment. Example method on `Order`:

~~~java
public void assertCanStartPayment() {
    if (status != OrderStatus.PENDING_PAYMENT
            && status != OrderStatus.PAYMENT_FAILED) {
        throw new OrderNotPayable(status);
    }
}
~~~

Invariants to preserve:

1. An order has at most one active payment attempt.
2. One idempotency key within the same tenant and operation represents only one request fingerprint.
3. Retrying with the same key and same payload must return the previous attempt's result.
4. Same key with a different payload must be rejected.
5. An order transitions to `PAID` only if that order's current payment attempt is confirmed by the provider.
6. A timeout does not prove the provider did not charge.
7. Duplicate events or messages must not produce duplicate side effects.

The client idempotency key, payment attempt ID, and provider idempotency key are related yet serve distinct roles:

| Identifier | Scope | Purpose |
|---|---|---|
| Client idempotency key | One API operation within a tenant | Identify retried requests |
| Payment attempt ID | One payment attempt of an order | Track attempt lifecycle and reconciliation |
| Provider idempotency key | One command sent to the payment provider | Prevent provider from capturing twice |
| Order version | One aggregate version | Detect concurrent updates |

Do not use the order ID as an idempotency key: one order can legitimately have multiple attempts after a previous one was explicitly declined.

## 2. Place Responsibilities at the Right Boundaries

The flow is divided into three parts:

1. The inbound HTTP adapter validates the request, extracts the tenant from the verified principal, reads `Idempotency-Key`, and maps to a command.
2. `SubmitPaymentUseCase` checks order status, records idempotency, creates the attempt, and writes an outbox event in a single transaction.
3. The message consumer calls an input port to process the attempt. The use case calls `PaymentGatewayPort`; the outbound adapter communicates with the provider and maps the outcome back to application types.

~~~mermaid
sequenceDiagram
    participant Client
    participant HTTP as HTTP Adapter
    participant UC as Submit Payment Use Case
    participant DB as Database + Outbox
    participant Worker as Message Consumer
    participant Pay as Payment Gateway Adapter

    Client->>HTTP: POST + Idempotency-Key
    HTTP->>UC: SubmitPaymentCommand
    UC->>DB: Claim key + CAS order + save attempt + outbox
    DB-->>UC: Commit
    UC-->>HTTP: 202 + attemptId
    HTTP-->>Client: Accepted
    Worker->>DB: Read PaymentRequested
    Worker->>Pay: Capture(attemptId as provider key)
    Pay-->>Worker: Captured / Declined / Unknown
    Worker->>UC: Apply payment outcome
    UC->>DB: CAS order + update attempt + outbox
~~~

Application defines ports according to business needs. Adapters may use Spring, JPA, HTTP clients, or message brokers, yet framework types do not enter use cases.

## 3. Design Command, Idempotency, and Output Ports

The command carries information already validated by the inbound adapter. `PaymentMethodRef` is a system-managed payment method token; never pass raw card numbers into application.

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.shared.domain.TenantId;
import com.acme.shop.payment.domain.PaymentMethodRef;
import com.acme.shop.payment.domain.IdempotencyKey;

public record SubmitPaymentCommand(
    TenantId tenantId,
    OrderId orderId,
    PaymentMethodRef paymentMethod,
    IdempotencyKey idempotencyKey
) {}
~~~

Idempotency records are scoped by tenant and operation. The fingerprint is a stable hash of the fields that affect request semantics, such as order ID and payment method reference:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.application.IdempotencyScope;
import com.acme.shop.payment.application.PaymentSubmission;
import com.acme.shop.payment.application.RequestFingerprint;
import com.acme.shop.payment.domain.IdempotencyKey;

public interface IdempotencyPort {
    ClaimResult claim(
        IdempotencyScope scope,
        IdempotencyKey key,
        RequestFingerprint fingerprint
    );

    void storeAccepted(
        IdempotencyScope scope,
        IdempotencyKey key,
        PaymentSubmission response
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.application.PaymentSubmission;

public record ClaimResult(
    Status status,
    PaymentSubmission replay
) {
    public enum Status {
        ACQUIRED,
        REPLAY,
        KEY_REUSED_WITH_DIFFERENT_REQUEST
    }

    public static ClaimResult acquired() {
        return new ClaimResult(Status.ACQUIRED, null);
    }

    public static ClaimResult replay(PaymentSubmission response) {
        return new ClaimResult(Status.REPLAY, response);
    }

    public static ClaimResult keyReused() {
        return new ClaimResult(Status.KEY_REUSED_WITH_DIFFERENT_REQUEST, null);
    }
}
~~~

`IdempotencyScope`, `RequestFingerprint`, and `PaymentSubmission` are internal application types. `claim` must be an atomic operation backed by a unique key; never implement it as a separate `SELECT` followed by an `INSERT` because two requests could both see no existing record.

In a database adapter, you can use `INSERT ... ON CONFLICT DO NOTHING` on the primary key `(tenant, operation, key)`, then read the existing record and compare `request_hash`. If the first transaction is still in flight, the second transaction waits for the unique constraint to resolve; once the first commits, the later request receives the stored response. `claim` and `storeAccepted` run in the same transaction so a record without a response is never committed in a half-baked state.

The data types used in this example can be defined concisely as follows. The fingerprint factory generates a SHA-256 hash from a canonical representation of the semantically significant fields; never store payment credentials:

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.shared.domain.TenantId;

public record IdempotencyScope(String tenantId, String operation) {
    public static IdempotencyScope payment(TenantId tenantId) {
        return new IdempotencyScope(tenantId.value(), "submit-payment");
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.payment.domain.PaymentMethodRef;

public record RequestFingerprint(String sha256) {
    public static RequestFingerprint forPayment(
        OrderId orderId, PaymentMethodRef method
    ) {
        String canonical = orderId.value() + "\n" + method.value();
        return new RequestFingerprint(FingerprintHasher.sha256(canonical));
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;

public record PaymentSubmission(PaymentAttemptId attemptId, Status status) {
    public enum Status { ACCEPTED }

    public static PaymentSubmission accepted(PaymentAttemptId attemptId) {
        return new PaymentSubmission(attemptId, Status.ACCEPTED);
    }
}
~~~

`FingerprintHasher` is a pure helper using SHA-256 from the Java standard library. `TenantId` and `OrderId` are domain value objects. `PaymentAttemptId` and `PaymentMethodRef` reject blank values; `IdempotencyKey` restricts allowed characters and caps length at 120 characters.

~~~java
package com.acme.shop.payment.application;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class FingerprintHasher {
    private FingerprintHasher() {}

    static String sha256(String canonicalValue) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonicalValue.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record PaymentAttemptId(String value) {
    public PaymentAttemptId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment attempt ID is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record PaymentMethodRef(String value) {
    public PaymentMethodRef {
        if (value == null || !value.matches("[A-Za-z0-9._:-]{1,200}")) {
            throw new IllegalArgumentException("Payment method reference is required");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record IdempotencyKey(String value) {
    public IdempotencyKey {
        if (value == null || !value.matches("[A-Za-z0-9._:-]{1,120}")) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

public record ProviderIdempotencyKey(String value) {
    public static ProviderIdempotencyKey from(PaymentAttemptId id) {
        return new ProviderIdempotencyKey("payment-attempt-" + id.value());
    }
}
~~~

~~~java
package com.acme.shop.payment.domain;

import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;

public record PaymentAttempt(
    PaymentAttemptId id,
    OrderId orderId,
    Money amount,
    PaymentMethodRef paymentMethod
) {
    public static PaymentAttempt create(
        PaymentAttemptId id,
        OrderId orderId,
        Money amount,
        PaymentMethodRef paymentMethod
    ) {
        return new PaymentAttempt(id, orderId, amount, paymentMethod);
    }
}
~~~

Remaining output ports:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.domain.TenantId;
import java.util.Optional;

public interface OrderPaymentPort {
    Optional<Order> findForPayment(OrderId orderId, TenantId tenantId);

    boolean startPayment(
        OrderId orderId,
        TenantId tenantId,
        long expectedVersion,
        PaymentAttemptId attemptId
    );

    PaymentCompletionResult markPaidIfCurrentAttempt(
        OrderId orderId,
        PaymentAttemptId attemptId
    );

    boolean markFailedIfCurrentAttempt(
        OrderId orderId,
        PaymentAttemptId attemptId
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

public enum PaymentCompletionResult {
    UPDATED,
    ALREADY_APPLIED_BY_SAME_ATTEMPT,
    ORDER_CHANGED
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;

public interface PaymentAttemptPort {
    void save(PaymentAttempt attempt);
    PaymentAttempt get(PaymentAttemptId attemptId);
    boolean tryAcquireProcessing(PaymentAttemptId attemptId);
    boolean isFinal(PaymentAttemptId attemptId);
    void markSucceeded(PaymentAttemptId attemptId, String providerReference);
    void markDeclined(PaymentAttemptId attemptId, String reasonCode);
    void markUnknown(PaymentAttemptId attemptId);
    void markCompensationPending(
        PaymentAttemptId attemptId, String providerReference
    );
}
~~~

`tryAcquireProcessing` uses a time-bounded lease so only one worker processes an attempt at a time. If a worker crashes, the lease expires so another worker can resume. `isFinal` returns `true` only for `SUCCEEDED` or `DECLINED`. `tryAcquireProcessing` only grants a lease for `CREATED`, `UNKNOWN`, or `PROCESSING` whose lease has expired; it must reject `COMPENSATION_PENDING` so an attempt that already captured funds and requires a refund is not sent for capture again. Compensation has its own consumer and provider idempotency key, such as `refund:<paymentAttemptId>`; never reuse the capture key for a refund command.

These output ports import `PaymentAttempt` and `PaymentAttemptId` from the payment domain. `PaymentGatewayPort` also accepts domain types along with the application-generated idempotency key:

~~~java
package com.acme.shop.payment.application.port.out;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.ProviderIdempotencyKey;

public interface PaymentGatewayPort {
    GatewayResult capture(
        PaymentAttempt attempt,
        ProviderIdempotencyKey providerKey
    );
}
~~~

~~~java
package com.acme.shop.payment.application.port.out;

public record GatewayResult(
    Outcome outcome,
    String providerReference,
    String reasonCode
) {
    public enum Outcome { CAPTURED, DECLINED, UNKNOWN }

    public static GatewayResult captured(String reference) {
        return new GatewayResult(Outcome.CAPTURED, reference, null);
    }

    public static GatewayResult declined(String reason) {
        return new GatewayResult(Outcome.DECLINED, null, reason);
    }

    public static GatewayResult unknown() {
        return new GatewayResult(Outcome.UNKNOWN, null, null);
    }
}
~~~

~~~java
package com.acme.shop.shared.application.port.out;

import java.util.function.Supplier;

public interface TransactionBoundary {
    <T> T required(Supplier<T> work);
}
~~~

`TransactionBoundary` lets application request a transaction without depending on framework annotations or transaction APIs. `OutboxPort` persists events in the same transaction as business data:

~~~java
package com.acme.shop.shared.application.port.out;

public interface OutboxPort {
    void append(IntegrationEvent event);
}
~~~

~~~java
package com.acme.shop.shared.application.port.out;

public interface IntegrationEvent {}
~~~

`IntegrationEvent` is an internal marker type for messages stored in the outbox. `PaymentRequested`, `ReconcilePaymentRequested`, and `RefundOrReconcileRequested` are concrete event types; the outbox adapter serializes them into message broker payloads.

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.Money;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record PaymentRequested(
    PaymentAttemptId attemptId,
    OrderId orderId,
    Money amount
) implements IntegrationEvent {
    public static PaymentRequested from(PaymentAttempt attempt) {
        return new PaymentRequested(
            attempt.id(), attempt.orderId(), attempt.amount()
        );
    }
}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record ReconcilePaymentRequested(
    PaymentAttemptId attemptId
) implements IntegrationEvent {}
~~~

~~~java
package com.acme.shop.payment.application;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.IntegrationEvent;

public record RefundOrReconcileRequested(
    PaymentAttemptId attemptId,
    String providerReference
) implements IntegrationEvent {}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.application.SubmitPaymentCommand;
import com.acme.shop.payment.application.PaymentSubmission;

public interface SubmitPaymentUseCase {
    PaymentSubmission execute(SubmitPaymentCommand command);
}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.domain.PaymentAttemptId;

public interface ProcessPaymentAttemptUseCase {
    void execute(PaymentAttemptId attemptId);
}
~~~

~~~java
package com.acme.shop.payment.application.port.in;

import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.payment.application.port.out.GatewayResult;

public interface RecordPaymentOutcomeUseCase {
    void execute(PaymentAttemptId attemptId, GatewayResult result);
}
~~~

## 4. Accept Requests Idempotently

The use case performs the following steps inside a single transaction:

1. Build the scope and fingerprint from the command.
2. Claim the idempotency key.
3. If an existing request has the same fingerprint, return the stored response.
4. If the key was already used with a different fingerprint, report a conflict.
5. Read the order within the matching tenant and verify the domain allows payment.
6. Create a payment attempt.
7. Use the order version to claim `PAYMENT_PROCESSING` via compare-and-set.
8. Save the attempt, outbox event, and idempotent response.

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.order.domain.Order;
import com.acme.shop.payment.application.*;
import com.acme.shop.payment.application.port.in.SubmitPaymentUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.OutboxPort;
import com.acme.shop.shared.application.port.out.TransactionBoundary;
import java.util.UUID;

public final class SubmitPaymentService implements SubmitPaymentUseCase {
    private final OrderPaymentPort orders;
    private final PaymentAttemptPort attempts;
    private final IdempotencyPort idempotency;
    private final OutboxPort outbox;
    private final TransactionBoundary transactions;

    public SubmitPaymentService(
        OrderPaymentPort orders,
        PaymentAttemptPort attempts,
        IdempotencyPort idempotency,
        OutboxPort outbox,
        TransactionBoundary transactions
    ) {
        this.orders = orders;
        this.attempts = attempts;
        this.idempotency = idempotency;
        this.outbox = outbox;
        this.transactions = transactions;
    }

    @Override
    public PaymentSubmission execute(SubmitPaymentCommand command) {
        return transactions.required(() -> {
            var scope = IdempotencyScope.payment(command.tenantId());
            var fingerprint = RequestFingerprint.forPayment(
                command.orderId(), command.paymentMethod()
            );

            ClaimResult claim = idempotency.claim(
                scope, command.idempotencyKey(), fingerprint
            );

            if (claim.status() == ClaimResult.Status.REPLAY) {
                return claim.replay();
            }
            if (claim.status()
                    == ClaimResult.Status.KEY_REUSED_WITH_DIFFERENT_REQUEST) {
                throw new IdempotencyKeyReuse();
            }

            Order order = orders.findForPayment(
                command.orderId(), command.tenantId()
            ).orElseThrow(OrderNotFound::new);

            order.assertCanStartPayment();

            long expectedVersion = order.version();
            PaymentAttempt attempt = PaymentAttempt.create(
                new PaymentAttemptId(UUID.randomUUID().toString()),
                order.id(), order.total(), command.paymentMethod()
            );

            if (!orders.startPayment(
                    order.id(), command.tenantId(), expectedVersion, attempt.id())) {
                throw new ConcurrentOrderUpdate();
            }

            attempts.save(attempt);
            outbox.append(PaymentRequested.from(attempt));

            PaymentSubmission accepted =
                PaymentSubmission.accepted(attempt.id());

            idempotency.storeAccepted(
                scope, command.idempotencyKey(), accepted
            );

            return accepted;
        });
    }
}
~~~

Crucially, `startPayment`, saving the attempt, writing the outbox, and storing the idempotent response commit together. If compare-and-set fails, the transaction rolls back both the new claim and the outbox; the client receives a conflict and can inspect the order's state before deciding whether to send a new request.

`OrderNotFound`, `OrderNotPayable`, `IdempotencyKeyReuse`, and `ConcurrentOrderUpdate` are typed domain/application errors. The inbound adapter maps them to appropriate HTTP responses; the use case never throws `HttpStatusException` or depends on Spring MVC.

If the same key and payload are submitted twice, the second request receives the same `attemptId`; it does not create a new attempt or outbox event. If the same key is sent with a different order or payment method, application rejects it because the client is misusing the key.

The HTTP adapter typically returns `202 Accepted` along with the attempt ID because the provider processes asynchronously. The client polls payment status via an order/attempt status endpoint. A key reused with a different payload or an order unable to start a new attempt can map to HTTP 409; missing or malformed requests can map to HTTP 400.

## 5. Prevent Concurrent Updates with Optimistic Concurrency

The persistence adapter implements `startPayment` with a conditional update statement. SQL example:

~~~sql
UPDATE orders
SET status = 'PAYMENT_PROCESSING',
    active_payment_attempt_id = :attemptId,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion
  AND status IN ('PENDING_PAYMENT', 'PAYMENT_FAILED');
~~~

If zero rows are updated, the order's version changed, it is no longer in a payable status, or it does not belong to the tenant. Only one request with the stale version can win. Two requests with different idempotency keys targeting the same order cannot both create active payment attempts.

When payment completes, the adapter also uses compare-and-set:

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = :orderId
  AND status = 'PAYMENT_PROCESSING'
  AND active_payment_attempt_id = :attemptId;
~~~

If the update succeeds, the adapter returns `UPDATED`. If no row is updated, the adapter re-reads status and `active_payment_attempt_id`: if the order is already `PAID` by the same attempt, it returns `ALREADY_APPLIED_BY_SAME_ATTEMPT`; if the order was cancelled or another attempt is active, it returns `ORDER_CHANGED`. The classification read must observe the latest committed state, such as using `READ COMMITTED` or a new read transaction. Keep `active_payment_attempt_id` after `PAID` to recognize redelivered success messages. Distinguishing these two cases is vital: a duplicate capture message must never trigger a mistaken refund for an already-completed payment.

An update returning `ORDER_CHANGED` means the order is no longer in processing for this attempt. For example, the customer or staff cancelled the order while the provider was processing. Do not overwrite the newer status with `PAID`. If the provider already captured funds, record a durable compensation/reconciliation task to refund or handle manually.

When the provider explicitly declines, the failure update must also respect the order's current state:

~~~sql
UPDATE orders
SET status = 'PAYMENT_FAILED',
    version = version + 1
WHERE id = :orderId
  AND status = 'PAYMENT_PROCESSING'
  AND active_payment_attempt_id = :attemptId;
~~~

## 6. Send Commands to the Provider and Handle Unknown Outcomes

The message consumer is an inbound adapter; it calls `ProcessPaymentAttemptUseCase`. The use case reads the attempt, acquires a processing lease if needed, and calls `PaymentGatewayPort`. The provider idempotency key must stay stable per payment attempt ID:

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.payment.application.port.in.ProcessPaymentAttemptUseCase;
import com.acme.shop.payment.application.port.in.RecordPaymentOutcomeUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.payment.domain.ProviderIdempotencyKey;

public final class ProcessPaymentAttemptService
        implements ProcessPaymentAttemptUseCase {
    private final PaymentAttemptPort attempts;
    private final PaymentGatewayPort gateway;
    private final RecordPaymentOutcomeUseCase outcomes;

    public ProcessPaymentAttemptService(
        PaymentAttemptPort attempts,
        PaymentGatewayPort gateway,
        RecordPaymentOutcomeUseCase outcomes
    ) {
        this.attempts = attempts;
        this.gateway = gateway;
        this.outcomes = outcomes;
    }

    @Override
    public void execute(PaymentAttemptId attemptId) {
        if (attempts.isFinal(attemptId)) {
            return;
        }
        if (!attempts.tryAcquireProcessing(attemptId)) {
            return;
        }

        PaymentAttempt attempt = attempts.get(attemptId);
        GatewayResult result = gateway.capture(
            attempt,
            ProviderIdempotencyKey.from(attempt.id())
        );

        outcomes.execute(attempt.id(), result);
    }
}
~~~

`ProcessPaymentAttemptService` calls another application input port to record the outcome. `RecordPaymentOutcomeService` is responsible for updating the order, attempt, and outbox within a single transaction:

~~~java
package com.acme.shop.payment.application.service;

import com.acme.shop.payment.application.port.in.RecordPaymentOutcomeUseCase;
import com.acme.shop.payment.application.port.out.*;
import com.acme.shop.payment.application.RefundOrReconcileRequested;
import com.acme.shop.payment.application.ReconcilePaymentRequested;
import com.acme.shop.payment.domain.PaymentAttempt;
import com.acme.shop.payment.domain.PaymentAttemptId;
import com.acme.shop.shared.application.port.out.OutboxPort;
import com.acme.shop.shared.application.port.out.TransactionBoundary;

public final class RecordPaymentOutcomeService
        implements RecordPaymentOutcomeUseCase {
    private final PaymentAttemptPort attempts;
    private final OrderPaymentPort orders;
    private final OutboxPort outbox;
    private final TransactionBoundary transactions;

    public RecordPaymentOutcomeService(
        PaymentAttemptPort attempts,
        OrderPaymentPort orders,
        OutboxPort outbox,
        TransactionBoundary transactions
    ) {
        this.attempts = attempts;
        this.orders = orders;
        this.outbox = outbox;
        this.transactions = transactions;
    }

    @Override
    public void execute(PaymentAttemptId attemptId, GatewayResult result) {
        transactions.required(() -> {
            if (attempts.isFinal(attemptId)) {
                return null;
            }

            PaymentAttempt attempt = attempts.get(attemptId);
            switch (result.outcome()) {
                case CAPTURED -> {
                    PaymentCompletionResult completion = orders.markPaidIfCurrentAttempt(
                        attempt.orderId(), attemptId
                    );
                    if (completion != PaymentCompletionResult.ORDER_CHANGED) {
                        attempts.markSucceeded(
                            attemptId, result.providerReference()
                        );
                    } else {
                        attempts.markCompensationPending(
                            attemptId, result.providerReference()
                        );
                        outbox.append(new RefundOrReconcileRequested(
                            attemptId, result.providerReference()
                        ));
                    }
                }
                case DECLINED -> {
                    orders.markFailedIfCurrentAttempt(
                        attempt.orderId(), attemptId
                    );
                    attempts.markDeclined(attemptId, result.reasonCode());
                }
                case UNKNOWN -> {
                    attempts.markUnknown(attemptId);
                    outbox.append(new ReconcilePaymentRequested(attemptId));
                }
            }
            return null;
        });
    }
}
~~~

If the order was cancelled or another attempt became active, `markPaidIfCurrentAttempt` returns `ORDER_CHANGED` (instead of updating). The use case records a compensation status and an outbox event; the recovery worker will reconcile with the provider and refund if funds were captured. For a decline, the attempt is recorded as final; the order transitions to `PAYMENT_FAILED` only if it still belongs to that attempt.

Provider outcomes must be clearly distinguished:

- `CAPTURED`: provider confirmed funds were captured.
- `DECLINED`: provider explicitly declined; no funds were captured.
- `UNKNOWN`: timeout or dropped connection left the client unsure whether the provider processed the request.

For `UNKNOWN`, do not mark `PAYMENT_FAILED` and do not create a new attempt. Move the attempt to a reconciliation-pending state, query the provider using the same provider key, or retry with the same key. If the provider does not support idempotency, look up by provider reference before retrying; if indeterminate, route to a manual resolution queue rather than risking a double charge.

The adapter maps timeouts where the request may have reached the provider to `UNKNOWN`. Errors occurring before the request ever leaves the process—where it is certain the provider never received the command—can be retried according to technical retry policy. Never lump both cases into a generic exception that marks payment as failed.

For `DECLINED`, update the order to `PAYMENT_FAILED` only when `active_payment_attempt_id` still matches. A customer wanting to try again submits a new request with a new client idempotency key, creating a new attempt. Reusing the old key always replays the old attempt.

For `CAPTURED`, transition the order to `PAID` via compare-and-set. If the order state has already changed, do not overwrite it; mark the attempt as needing compensation and write `RefundOrReconcileRequested` to the outbox. The outbox guarantees recovery work is not lost if the process crashes midway.

Outbox events should have a stable event ID or unique key per attempt ID, event type, and generation. This prevents repeated `UNKNOWN` recordings from generating floods of duplicate reconciliation tasks. Consumers must still be idempotent because the broker may redeliver the same event.

## 7. Failure Scenario Analysis

| Scenario | Correct Response | State / Side Effect |
|---|---|---|
| Same key, same payload | Replay old response | No new attempt created |
| Same key, different payload | Return conflict | Provider is not called |
| Two different keys for same order concurrently | Only one CAS wins | One active attempt; the other request conflicts |
| Provider explicitly declines | Record decline | Order `PAYMENT_FAILED`; can retry with new key |
| Provider times out, unknown outcome | Reconcile or retry with same provider key | Attempt remains pending; not treated as final failure |
| Worker receives message twice | Deduplicate attempt and provider key | Does not capture twice |
| Order cancelled before payment finishes | `markPaid` CAS fails | Does not overwrite `CANCELLED`; if captured, compensate |
| DB fails after provider captures | Reconcile by attempt/provider key | Does not create another payment attempt |

A database transaction cannot span the payment provider. The outbox ensures durable command emission; idempotency guards against duplicate submissions; reconciliation and compensation handle unknown outcomes or already-applied external side effects. No SQL rollback command can automatically undo funds captured in an external system.

## 8. Write Unit Tests for Idempotency and Concurrency

The test snippets below are methods inside a JUnit 5 test class; Mockito mocks and fixtures are created in setup. Unit tests use a fake transaction that runs the callback directly, while integration tests use a real transaction manager:

~~~java
import com.acme.shop.shared.application.port.out.TransactionBoundary;
import java.util.function.Supplier;

final class DirectTransactionBoundary implements TransactionBoundary {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

### Repeated Request with the Same Key

The test verifies that the second request receives the exact prior response and creates no new attempt or outbox event:

~~~java
@Test
void replaysExistingSubmissionForSameIdempotencyKey() {
    var previous = PaymentSubmission.accepted(
        new PaymentAttemptId("attempt-17")
    );
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.replay(previous));

    var response = service.execute(COMMAND);

    assertEquals(previous, response);
    verifyNoInteractions(orders, attempts, outbox);
}
~~~

### Key Reused with a Different Payload

~~~java
@Test
void rejectsSameKeyWithDifferentRequestFingerprint() {
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.keyReused());

    assertThrows(
        IdempotencyKeyReuse.class,
        () -> service.execute(COMMAND)
    );

    verifyNoInteractions(orders, attempts, outbox);
}
~~~

### Two Concurrent Requests for the Same Order

Simulate an order read at a stale version where CAS fails:

~~~java
@Test
void rollsBackSubmissionWhenOrderVersionWasChanged() {
    when(idempotency.claim(SCOPE, KEY, FINGERPRINT))
        .thenReturn(ClaimResult.acquired());
    when(orders.findForPayment(ORDER_ID, TENANT_ID))
        .thenReturn(Optional.of(pendingOrderWithVersion(8)));
    when(orders.startPayment(
        eq(ORDER_ID), eq(TENANT_ID), eq(8L), any(PaymentAttemptId.class)
    )).thenReturn(false);

    assertThrows(
        ConcurrentOrderUpdate.class,
        () -> service.execute(COMMAND)
    );

    verifyNoInteractions(outbox);
    verify(attempts, never()).save(any());
}
~~~

Unit tests verify orchestration branches. Integration tests must verify that a real transaction rolls back the idempotency claim when CAS fails; otherwise, a dangling claim record could block retries.

## 9. Test Timeout, Decline, and Compensation

### Timeout Is Not Treated as a Decline

~~~java
@Test
void passesUnknownProviderOutcomeToOutcomeUseCase() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.tryAcquireProcessing(ATTEMPT_ID)).thenReturn(true);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(gateway.capture(
        eq(attempt), eq(ProviderIdempotencyKey.from(ATTEMPT_ID))
    )).thenReturn(GatewayResult.unknown());

    service.execute(ATTEMPT_ID);

    verify(outcomes).execute(ATTEMPT_ID, GatewayResult.unknown());
    verify(attempts, never()).markDeclined(any(), anyString());
}
~~~

### Provider Decline Updates Only the Active Attempt

In the `RecordPaymentOutcomeService` test, stub `markFailedIfCurrentAttempt` to return `true`, then verify the attempt is recorded as `DECLINED` and the order is not marked `PAID`:

~~~java
@Test
void recordsDeclineOnlyForTheActiveAttempt() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markFailedIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(true);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.declined("CARD_DECLINED")
    );

    verify(attempts).markDeclined(ATTEMPT_ID, "CARD_DECLINED");
    verify(attempts, never()).markSucceeded(any(), anyString());
    verify(orders, never()).markPaidIfCurrentAttempt(any(), any());
}
~~~

A declined attempt is final; duplicate messages must become no-ops.

### Timeout Is Recorded as Pending Reconciliation

~~~java
@Test
void recordsUnknownOutcomeAndWritesReconciliationEvent() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);

    outcomeService.execute(ATTEMPT_ID, GatewayResult.unknown());

    verify(attempts).markUnknown(ATTEMPT_ID);
    verify(outbox).append(argThat(event ->
        event instanceof ReconcilePaymentRequested
    ));
    verify(orders, never()).markFailedIfCurrentAttempt(any(), any());
}
~~~

### Provider Capture Succeeds After Order Status Changed

First, handle a duplicate capture message when the order is already `PAID` by that exact attempt. The `ALREADY_APPLIED_BY_SAME_ATTEMPT` result is an already-recorded success, not a conflict requiring a refund:

~~~java
@Test
void duplicateCaptureForSameAttemptDoesNotScheduleRefund() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markPaidIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(PaymentCompletionResult.ALREADY_APPLIED_BY_SAME_ATTEMPT);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.captured("provider-ref-91")
    );

    verify(attempts).markSucceeded(ATTEMPT_ID, "provider-ref-91");
    verify(attempts, never()).markCompensationPending(any(), anyString());
    verifyNoInteractions(outbox);
}
~~~

If the order was cancelled or another attempt took over, the outcome is `ORDER_CHANGED` and must take the compensation branch:

~~~java
@Test
void doesNotOverwriteConcurrentCancellationAfterProviderCapture() {
    when(attempts.isFinal(ATTEMPT_ID)).thenReturn(false);
    when(attempts.get(ATTEMPT_ID)).thenReturn(attempt);
    when(orders.markPaidIfCurrentAttempt(ORDER_ID, ATTEMPT_ID))
        .thenReturn(PaymentCompletionResult.ORDER_CHANGED);

    outcomeService.execute(
        ATTEMPT_ID,
        GatewayResult.captured("provider-ref-91")
    );

    verify(outbox).append(argThat(event ->
        event instanceof RefundOrReconcileRequested
    ));
    verify(attempts).markCompensationPending(
        ATTEMPT_ID, "provider-ref-91"
    );
}
~~~

This test protects a critical scenario: the provider already captured funds, yet the order was cancelled or moved to another state. The system must not revert the order back to `PAID`; it must emit recoverable compensation work.

## 10. Integration Tests and Data Constraints

Unit tests do not prove unique constraints, transaction isolation, or compare-and-set actually work. Use a real test database (such as Testcontainers with PostgreSQL) to verify:

- Unique constraint on `(tenant_id, operation, idempotency_key)`.
- Two transactions claiming the same key create only one idempotency record.
- Two transactions using different keys for the same order version allow only one `startPayment` to succeed.
- When `startPayment` fails, the idempotency claim, payment attempt, and outbox event in that transaction all roll back.
- Outbox events commit together with order and attempt state updates.
- Worker retries of the same attempt always send the same provider idempotency key.
- Consumer receiving an already-processed event again creates no additional capture.

Example constraint structure:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(80) NOT NULL,
    operation       VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    response_json   TEXT,
    created_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, idempotency_key)
);
~~~

Idempotency records must be retained at least longer than the client retry window and the period during which the provider can accept retries. Deleting records too early can let an old request create a new attempt. Never store payment credentials or card data in the fingerprint; store only the hash of the request data needed for comparison.

## 11. Review Checklist

- [ ] Idempotency key is scoped by tenant and operation.
- [ ] Request fingerprint distinguishes the same key with a different payload.
- [ ] Idempotency claim is executed atomically via a unique constraint.
- [ ] Order transitions to `PAYMENT_PROCESSING` via optimistic CAS.
- [ ] Attempt, idempotency response, and outbox event commit in the same transaction.
- [ ] Provider key is stable per payment attempt ID.
- [ ] Timeouts are handled as unknown outcomes.
- [ ] Only an explicit decline permits creating a new retry attempt.
- [ ] Payment outcome updates the order only if the attempt is still the active attempt.
- [ ] Compensation/reconciliation is durably recorded when the order has changed.
- [ ] Unit tests and database integration tests cover duplicate requests and concurrent updates.

## 12. Applied Exercise

A customer sends `POST /orders/{id}/payments` but receives no response, so they click pay again. At the same time, a worker processes the payment event twice. An operations agent might cancel the order while the provider is returning a result. Sometimes the provider returns a decline, and sometimes the request times out even though the provider may have captured funds.

Design and test the flow using Clean Architecture.

In your solution:

1. Define the order and payment attempt states.
2. Design the idempotency scope, request fingerprint, and replay rules.
3. Write the use case that creates the attempt, performs CAS on the order version, and writes the outbox in a single transaction.
4. Show how the worker uses the payment attempt ID as the provider idempotency key.
5. Write tests for duplicate requests, key reuse, CAS failure, and unknown timeouts.
6. Describe how to handle the case where payment capture succeeds after the order was cancelled.
7. Propose integration tests proving unique constraints, transaction rollback, and optimistic locking against a real database.

A sound design must preserve a consistent outcome regardless of client retries, duplicate message delivery, or concurrent order changes; every external side effect needs idempotency and a clear reconciliation/compensation path.
