# Coordinating Retry Policies with Idempotency and Business Cost

## Objectives

After this lesson, you will be able to:

- Distinguish retryable errors from unknown transaction outcomes.
- Design idempotency keys and durable operation records to prevent duplicate side effects.
- Set attempt, time, and cost bounds for retries.
- Divide responsibilities among use cases, gateway adapters, and message consumers.
- Test timeouts, duplicate requests, retry exhaustion, and reconciliation.

## 1. Retrying does not mean re-executing safely

When calling an external service, a timeout does not prove the operation failed. For instance, a payment API may have already debited the account while the response was lost in transit. Sending a new payment command can trigger a second charge.

Distinguish three situations:

| Situation | What we know | Appropriate action |
| --- | --- | --- |
| **Definitely not executed** | Connection failed before the request was sent or the provider confirmed non-receipt | Can retry within budget |
| **Outcome known** | Provider returned success or a business decline | Save and return the result; do not retry |
| **Outcome unknown** | Timeout/connection drop after the request may have reached the provider | Look up by idempotency key or reconcile; do not issue a new command |

**Retrying is safe only when the operation is idempotent or has an equivalent deduplication mechanism.** An HTTP POST does not become idempotent merely because the client resends the same JSON.

## 2. An idempotency key binds to one business intent

An idempotency key identifies **one logical operation**, not one network call. For example, an order payment request keeps a stable key across all attempts:

~~~text
orderId = ORD-1042
operation = CAPTURE_PAYMENT
idempotencyKey = pay:ORD-1042:capture:v1

attempt 1 -> timeout
attempt 2 -> same key
attempt 3 -> same key
~~~

If each retry generates a new UUID, the provider may treat them as distinct payment commands. The key must be generated once, persisted durably, and reused for every attempt of the same intent.

An operation record can contain:

| Field | Role |
| --- | --- |
| operation_id | Internal ID of the operation |
| idempotency_key | Unique key within the provider/merchant scope |
| request_fingerprint | Hash of meaningful parameters; detects key reuse with a different payload |
| status | PENDING, IN_PROGRESS, UNKNOWN, SUCCEEDED, or DECLINED |
| provider_reference | Transaction identifier returned by the provider |
| result | Normalized outcome to return to the caller |
| created_at / updated_at | Tracks timing, retry window, and reconciliation |

A unique constraint within the key scope is necessary. Reusing the same key with a different payload must be rejected; otherwise, a caller could accidentally or maliciously reuse an old key to alter the amount or recipient.

**Key retention period:** retain records at least as long as clients may retry or resend commands, plus the required reconciliation window. If the provider retains idempotency keys only for a limited window, do not retry blindly after that window expires; query the transaction or escalate to manual handling per policy.

## 3. Operation state model

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> DECLINED
    IN_PROGRESS --> UNKNOWN: timeout / lost response
    UNKNOWN --> SUCCEEDED: lookup shows payment captured
    UNKNOWN --> DECLINED: provider confirms decline
    UNKNOWN --> IN_PROGRESS: confirmed unexecuted, retry same key
    IN_PROGRESS --> PENDING: failure definitely before send, can schedule retry
~~~

The UNKNOWN state is critical: it indicates the system **lacks sufficient evidence** to conclude success or failure. Never transition UNKNOWN to DECLINED simply because the HTTP request timed out.

When receiving the same command again:

1. Look up the operation by idempotency key within the merchant/operation scope.
2. Compare the request fingerprint; if different, return error KEY_REUSED_WITH_DIFFERENT_REQUEST.
3. If SUCCEEDED or DECLINED, return the saved result.
4. If IN_PROGRESS, return an in-progress status or wait for the active result; do not launch a second operation.
5. If UNKNOWN, query the provider before deciding to retry or reconcile.

Creating the record and claiming execution rights need a unique constraint/transaction or lease-based claiming so two concurrent requests cannot start two operations simultaneously.

## 4. Application and gateway contracts

The use case owns payment semantics; the gateway adapter knows provider APIs, SDKs, and error codes.

~~~java
// application/PaymentGateway.java
package example.application;

public interface PaymentGateway {
    GatewayResult charge(
        String idempotencyKey, long amountMinor, String currency
    );
    GatewayLookup lookup(String idempotencyKey);
}
~~~

~~~java
// application/GatewayResult.java
package example.application;

public sealed interface GatewayResult
    permits GatewayResult.Authorized, GatewayResult.Declined {
    record Authorized(String providerReference) implements GatewayResult {}
    record Declined(String reasonCode) implements GatewayResult {}
}
~~~

~~~java
// application/PaymentOperationStore.java
package example.application;

public interface PaymentOperationStore {
    PaymentOperation beginOrLoad(
        String idempotencyKey, String requestFingerprint
    );
    void markSucceeded(String key, String providerReference);
    void markDeclined(String key, String reasonCode);
    void markUnknown(String key);
}
~~~

`PaymentOperation` and `GatewayLookup` are pure application DTOs (declarations omitted). Do not pass `ProviderHttpException`, SDK responses, `HttpStatus`, or JDBC exceptions into the application.

The use case must persist the outcome before returning success. For critical operations, the operation record and order state update must be committed in the same internal transaction. The provider call is an external side effect and cannot automatically participate in the database transaction.

### Condensed orchestration flow

~~~java
public PaymentOutcome execute(PayOrder command) {
    String fingerprint = fingerprintOf(
        command.orderId(), command.amountMinor(), command.currency()
    );
    PaymentOperation op = operations.beginOrLoad(
        command.idempotencyKey(), fingerprint
    );

    if (!op.requestFingerprint().equals(fingerprint)) {
        return PaymentOutcome.KEY_REUSED_WITH_DIFFERENT_REQUEST;
    }
    if (op.isTerminal()) {
        return op.savedOutcome();
    }
    if (op.isInProgressElsewhere()) {
        return PaymentOutcome.PENDING;
    }

    if (op.isUnknown()) {
        GatewayLookup lookup = gateway.lookup(op.idempotencyKey());
        if (lookup.isCompleted()) {
            return recordAndReturn(lookup.result());
        }
        if (!lookup.confirmsNotExecuted()) {
            return PaymentOutcome.PENDING_RECONCILIATION;
        }
    }

    try {
        GatewayResult result = gateway.charge(
            op.idempotencyKey(),
            command.amountMinor(),
            command.currency()
        );
        return recordAndReturn(result);
    } catch (OutcomeUnknown ex) {
        operations.markUnknown(op.idempotencyKey());
        return PaymentOutcome.PENDING_RECONCILIATION;
    }
}
~~~

This is pseudocode focused on decision order. A production implementation must atomically claim/lease the operation, store a server-computed fingerprint, handle persistence failures when recording outcomes, and verify operation ownership before calling the gateway. Never let clients supply the fingerprint or reuse another user's key.

## 5. Retry policy: classification, bounds, and backoff

Do not retry every exception. For example:

| Error/outcome | Retry? | Reason |
| --- | --- | --- |
| Invalid validation, unsupported currency | No | Resending cannot fix invalid input |
| Card declined / insufficient funds | No | Business outcome is clear |
| 401/403 due to credentials | Do not auto-retry | Permissions/configuration must be fixed |
| 429 | Conditional | Respect `Retry-After`, quota, and deadline |
| 502/503/504 or temporary network error | Conditional | Only when the command is safe to resend |
| Timeout after sending request | Inconclusive | Lookup key; retry same key only if provider guarantees idempotency |
| Circuit breaker open | Do not call immediately | Wait for recovery or return pending state |

Exponential backoff with jitter prevents multiple clients from retrying in lockstep:

~~~text
baseDelay = 200 ms
delay(attempt) = random(0, min(maxDelay, baseDelay * 2^(attempt-1)))

maxAttempts = 3
overallDeadline = 4 seconds
~~~

These numbers are examples. Choose values based on latency SLA, provider limits, and business cost. If the provider returns `Retry-After`, the adapter must honor it while still staying within the command's deadline/budget.

### Retry decorator in the adapter

~~~java
public GatewayResult charge(String key, long amount, String currency) {
    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        try {
            return provider.charge(key, amount, currency);
        } catch (ProviderFailure failure) {
            if (!failure.isTransient()
                    || !provider.supportsIdempotency()
                    || !policy.withinDeadline(attempt)
                    || attempt == policy.maxAttempts()) {
                throw translator.translate(failure);
            }
            sleeper.sleep(policy.delayWithJitter(attempt, failure.retryAfter()));
            // Every attempt reuses the exact original key and payload.
        }
    }
    throw new IllegalStateException("UNREACHABLE");
}
~~~

This snippet is adapter pseudocode: `ProviderFailure`, `policy`, `sleeper`, and `translator` are infrastructure components. For timeouts with unknown outcomes, never assume every provider supports idempotency; without that guarantee, throw `OutcomeUnknown` so the use case queries/reconciles instead of resending the command.

**Only one layer should own retrying a given call.** If the HTTP client retries 3 times, the SDK retries 3 times, and the use case retries 3 times, one operation can produce 27 requests. Pick a single coordinator, document the maximum attempts, and observe actual attempt counts.

## 6. Business cost must factor into retry decisions

Retries can increase:

- Per-call provider fees or transaction processing fees.
- Costs of sending SMS/emails, creating shipments, reserving inventory, or calling metered APIs.
- Load on databases, queues, and downstream dependencies; synchronized retries can cause cascading outages.
- User wait time and support/refund operations when outcomes are unclear.
- Risk of duplicate side effects if the provider does not implement idempotency properly.

Therefore, a retry budget is not just a technical number. Decide based on **the value and consequences of the operation**:

| Operation | Recommended policy |
| --- | --- |
| Reading exchange rates/configuration | Short retries with deadline; whether stale data is acceptable depends on SLA |
| Payment/charging | Durable key, lookup unknown outcomes, retry same key within retention window |
| Sending notification email | Outbox + consumer dedup; accept at-least-once at transport |
| Creating shipment | Idempotency key by order/shipment; lookup shipment before recreating |
| Time-limited inventory hold | Idempotent reservation ID and expiry; do not retry past hold expiration |

Stop retrying when recovery benefit is smaller than cost or when the deadline expires. An operation can transition to `PENDING_RECONCILIATION` and be resolved asynchronously rather than holding an HTTP request open indefinitely.

## 7. Outbox, inbox, and the limits of "exactly once"

When a use case must both update a database and emit a message:

1. Write the business state and outbox record in the same database transaction.
2. A worker reads the outbox and sends the message with a stable event ID.
3. If sending succeeds but the worker crashes before marking it sent, the message may be redelivered.
4. The consumer records the event ID in an inbox/dedup table with a unique constraint and applies the side effect inside an appropriate transaction.

Transports typically provide **at-least-once** delivery and cannot automatically guarantee exactly-once business effects. An idempotent consumer ensures repeated delivery does not produce extra business outcomes. If the final side effect targets an external provider, use the provider's idempotency key or an appropriate lookup/reconciliation workflow.

## 8. Testing retry conditions and idempotency

### Unit test: same key returns saved result

~~~java
@Test
void repeatedCommandReturnsSavedPaymentWithoutSecondCharge() {
    var gateway = new FakePaymentGateway();
    var operations = new FakePaymentOperationStore();
    var useCase = new PayOrderUseCase(operations, gateway);
    var command = payOrder("ORD-1042", "pay:ORD-1042:capture:v1");

    var first = useCase.execute(command);
    var repeated = useCase.execute(command);

    assertEquals(first, repeated);
    assertEquals(1, gateway.chargeCalls());
}
~~~

### Unit test: key cannot be reused with a different payload

~~~java
@Test
void sameKeyWithDifferentAmountIsRejected() {
    var gateway = new FakePaymentGateway();
    var useCase = new PayOrderUseCase(
        new FakePaymentOperationStore(), gateway
    );
    useCase.execute(payOrder("ORD-1042", "key-1", 1000));

    var result = useCase.execute(payOrder("ORD-1042", "key-1", 9000));

    assertEquals(
        PaymentOutcome.KEY_REUSED_WITH_DIFFERENT_REQUEST, result
    );
    assertEquals(1, gateway.chargeCalls());
}
~~~

### Essential integration tests

| Test case | Required evidence |
| --- | --- |
| Provider timeout after processing | Lookup with the same key returns the existing transaction, no second charge |
| Two concurrent requests with the same key | Only one operation claims execution and calls the provider |
| Two different payloads using the same key | Second request is rejected |
| 429/503 | Bounded retries, honors `Retry-After` and deadline |
| Declined/validation error | No retry |
| Retry budget exhausted | Clear error/pending transition, no infinite loop |
| Provider key retention expired | No blind retry; triggers lookup/reconciliation |
| Outbox redelivery | Consumer creates no duplicate business effect |

Unit tests verify use case decisions and retry policies. Integration tests with a provider sandbox or a stub capable of simulating post-processing timeouts are needed to prove communication behavior; pure mock tests cannot verify a real provider's idempotency semantics.

## 9. Design checklist

- [ ] Every business intent has a stable, durably persisted idempotency key.
- [ ] Keys are scoped per merchant/operation; fingerprints prevent reuse with different payloads.
- [ ] `UNKNOWN` state is kept distinct from `DECLINED`/`FAILED`.
- [ ] Retries apply only to recoverable errors and operations safe to repeat.
- [ ] Max attempts, deadline, backoff/jitter, and `Retry-After` handling are configured.
- [ ] Multiple layers do not multiply retries unexpectedly.
- [ ] Provider idempotency retention exceeds the retry/replay window, or a lookup workflow exists.
- [ ] Fees, quotas, system load, and user wait time are accounted for.
- [ ] Outbox/inbox or deduplication guards against message redelivery.
- [ ] Logs/metrics track operation IDs and attempts without exposing secrets or sensitive payment data.

## Key takeaways

**Retries control recoverability; idempotency controls the impact of repetition; business budgets control the cost paid.** All three must be designed together. Use stable keys, persist operation states, distinguish unknown outcomes, bound retries, and reconcile whenever outcomes cannot be determined.

No retry mechanism by itself turns an external side effect into exactly-once. Provider contracts, idempotency persistence, internal transactions, and tests covering post-processing timeouts together create a reliable workflow.
