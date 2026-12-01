# Retrying Operations with External Side Effects Without Idempotency

Retrying helps an operation recover from transient errors, yet it becomes dangerous when the operation causes side effects outside the database without *idempotency*. For example, a payment request is processed by a provider, but the response is lost. The application sees only a timeout and re-sends the request. If the retry creates a new charge, the customer can be billed twice even though the application's database transaction committed only once.

The core issue is that **a database rollback cannot undo a side effect that already happened in another system**. A timeout also does not prove the receiving system failed to execute the request. If the application retries as though the previous attempt definitely failed, it can duplicate payments, send duplicate emails, create duplicate shipments, publish duplicate messages, or grant duplicate permissions.

To retry safely, you must identify a stable business intent across all attempts, protect side effects with an idempotency key or receiver-side deduplication, persist state to recover after crashes, and distinguish definite failures from unknown outcomes. If an external system does not support idempotency, you need lookup/reconciliation mechanisms or compensating workflows; a local transaction cannot create an exactly-once guarantee for an HTTP call.

## 1. What is idempotency?

An operation is **idempotent** if executing it once or repeating it multiple times with the same intent and same data results in the same final effective state.

Examples:

- `PUT /users/42/email` setting user 42's email to a specific value can be idempotent if every call sets that same value.
- `DELETE /sessions/abc` can be idempotent if deleting an already-deleted session leaves the final state as "non-existent."
- `POST /payments` creating a new payment is typically not inherently idempotent: each call may create a distinct payment.
- `balance = balance + 10` is not idempotent: calling it twice increases the balance by 20.
- `sendEmail()` is usually not idempotent: calling it twice can send two emails.

Mathematically, a function `f` is idempotent if:

\[
f(f(x)) = f(x)
\]

In distributed systems, we care about business effect: the same payment intent must charge only once; the same event must not create two shipments; the same access-grant command must not create two records. The response may be returned multiple times, while the business effect is applied only once.

### Idempotency vs. deduplication

Two related but distinct concepts:

- **Idempotency:** repeating the same operation causes no additional change to effective state.
- **Deduplication:** identifying two submissions/deliveries with the same identifier so duplicates can be ignored.

An idempotency key is often used to implement deduplication and give an API idempotent behavior. However, deduplication is meaningful only if the identifier is stable, its uniqueness scope is accurate, and the record is retained long enough.

## 2. Why does retrying external operations easily produce duplicate side effects?

A database transaction ensures changes inside the same database commit or roll back together. An HTTP call, email, or message sent to a broker is an action in another system, outside that local transaction.

### Case A: external side effect succeeds, database rolls back

```text
BEGIN database transaction
  write order in PENDING state
  call payment provider -> provider charges successfully
  update order to PAID
  database error occurs
ROLLBACK
```

The database reverts to its pre-transaction state, yet the provider does not reverse the charge. The application may still see the order as `PENDING` while the money has already been collected.

### Case B: database commits, external side effect was never sent

```text
BEGIN database transaction
  save order as PAID
COMMIT
process crashes
confirmation email was not sent
```

The order is committed, but the notification was never sent. If the application relies solely on code running right after commit, no durable mechanism ensures the work resumes after a crash.

### Case C: provider succeeds, but response is lost

```text
Client -> Payment API: charge 500,000 VND
Payment API: creates charge and commits successfully
Network: response lost or times out
Client: does not know whether charge succeeded
Client: re-sends request
Payment API: creates a second charge
```

This is an **ambiguous outcome**. The caller does not know whether the first request executed. Retrying with a new request ID can trigger a second side effect.

### Table of failure windows

| Point of failure | What the caller knows | Risk of blind retry |
|---|---|---|
| Confirmed request was never sent over network | Receiving system could not have processed that request | Retry is usually safe if no other side effects occurred. |
| Request sent, no response received | Unknown whether the receiving system processed it | Can create duplicate side effects. |
| Receiving system succeeded, but caller lost response | Side effect already occurred; caller does not know | Retrying without a key can execute it a second time. |
| Provider returned an error confirming non-execution | Evidence exists that the operation did not occur | Can retry if the error is classified as transient. |
| Database commit succeeded, but process crashed before recording outcome at app layer | Durable outcome may already exist | Must look up by operation ID or idempotency key. |

A timeout only says the caller did not receive a response in time. It does not say the remote system did not execute the operation.

## 3. Antipattern: calling external services inside a transaction and retrying the whole method

An error-prone implementation:

```java
@Transactional
public void placeOrder(Order order) {
    orderRepository.insert(order);
    paymentClient.charge(order.total());
    inventoryRepository.reserve(order.items());
    orderRepository.markPaid(order.id());
}
```

Suppose `paymentClient.charge()` succeeds, and then `inventoryRepository.reserve()` hits a deadlock. The database transaction rolls back. If a retry policy invokes the entire `placeOrder()` method again, the payment provider may charge a second time.

Even without retries, holding a transaction and connection while waiting on HTTP lengthens transactions, ties up resources, and increases lock-wait and pool-exhaustion risk.

### Why doesn't rollback solve it?

`@Transactional` only manages resources supported by the transaction manager, such as a JDBC connection or JPA persistence context. It cannot automatically roll back:

- A charge already captured at a payment provider.
- An email already sent by SMTP/provider.
- A shipment already created with a carrier.
- A message already received by a broker and processed by a consumer.
- An access grant already provisioned in an external identity system.

Those systems have their own transactions and state. Coordinating across them requires idempotency, outbox/inbox, sagas, or an explicitly supported distributed protocol.

## 4. An idempotency key must represent business intent

An **idempotency key** is a stable identifier for a single business execution. Every re-submission of the same intent must reuse that exact key.

Example:

```text
Business intent: charge 500,000 VND for order-5001
Idempotency key: payment-order-5001-attempt-1

Attempt 1 -> key payment-order-5001-attempt-1
Attempt 2 -> key payment-order-5001-attempt-1
Attempt 3 -> key payment-order-5001-attempt-1
```

If attempt 1 was processed by the provider but the response was lost, attempt 2 with the same key lets the provider recognize it as the same intent and return the stored result instead of creating a new charge, provided the provider honors the idempotency contract.

### Do not generate a new key on every retry

This is a common mistake:

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    String key = UUID.randomUUID().toString(); // Wrong for the same intent.
    paymentClient.charge(key, amount);
}
```

Each iteration gets a fresh key so the provider treats them as independent requests. The key must be generated once per logical operation and persisted durably before starting any call that may cause side effects.

### Do not share one key across different intents

Conversely, do not use one shared key for every payment on an order if business logic allows genuinely distinct payment attempts. For instance, an attempt using card A fails definitively, so the customer chooses card B and creates a new payment attempt. That may be a new intent requiring a new key.

A practical rule:

- Retrying the same charge attempt: keep the same key.
- Creating a new charge attempt from a new business decision: create a new key.
- Issuing a refund is a distinct business effect: use a separate refund operation ID/key.
- Re-sending the same webhook/event: keep the same event ID.

Keys should bind to the identity of the specific business side effect, not to thread execution counts or HTTP client connection attempts.

## 5. Storing idempotency keys and outcomes server-side

An API can store one record per key to handle duplicate requests. Illustrative schema:

```sql
CREATE TABLE idempotency_records (
    scope VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(24) NOT NULL,
    response_code INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (scope, idempotency_key)
);
```

`scope` defines the uniqueness boundary, such as tenant, merchant, or operation type. `request_hash` detects reuse of the same key with a different payload. `status` tracks execution progress; `response_code` and `response_body` allow replaying the stored result.

### Request processing workflow

An API can follow these steps:

1. Read the idempotency key from the caller.
2. Normalize the payload and compute `request_hash`.
3. Attempt to claim the key via an insert protected by a unique constraint.
4. If the key already exists, compare `request_hash`.
5. If the hash differs, return a conflict error because the same key was reused for different content.
6. If the operation already completed, return the stored result.
7. If the operation is in progress, return an in-progress status or let the caller wait/poll per API contract.
8. If the key is new, execute the operation and persist the result in an appropriate transaction.

Checking with `SELECT` before `INSERT` is insufficient to arbitrate two concurrent requests. Both requests can observe the key does not exist. The unique constraint on `(scope, idempotency_key)` must be the deciding mechanism.

### Same key with a different payload must be rejected

Suppose a caller sends:

```text
Key: K-123
First payload: order=5001, amount=500000 VND
Next payload:  order=5002, amount=900000 VND
```

If the server simply looks up the key and returns the old result without checking the payload, the caller receives the outcome of a different operation, causing serious confusion. If the server executes the new payload, it breaks the meaning of an idempotency key.

Compare the request hash or invariant business fields. Reusing the same key with different content should return a clear error, typically a conflict or invalid-idempotency-key error per API contract.

## 6. Handling concurrent duplicate requests

Two requests with the same key can arrive at two application instances simultaneously. Both must not trigger external side effects.

```text
Request A                         Request B
---------                         ---------
INSERT key K -> succeeds
                                  INSERT key K -> conflict/waits
executes operation
saves result
COMMIT
                                  reads completed record
                                  returns stored result
```

The unique constraint ensures only one request claims the key. The other request handles the duplicate according to the record's state.

If the operation is very short and its effects live entirely inside the same database, claiming the key and updating business data can happen in one transaction. However, if an external provider must be called, do not keep a database transaction open while waiting on the provider. Use a stateful operation record processed by a separate worker.

### Long-lived operation states

A state machine might look like:

```text
NEW -> IN_PROGRESS -> SUCCEEDED
             |
             +------> FAILED_FINAL
             |
             +------> UNKNOWN / RECONCILIATION_REQUIRED
```

- `NEW`: intent persisted, not yet sent externally.
- `IN_PROGRESS`: worker is processing, usually with a lease/owner.
- `SUCCEEDED`: confirmed outcome received and persisted durably.
- `FAILED_FINAL`: provider confirmed a non-retryable failure per policy.
- `UNKNOWN`: request may have been executed, but no definite outcome exists yet.
- `RECONCILIATION_REQUIRED`: requires querying the provider or manual intervention before re-sending.

Never mark `FAILED_FINAL` solely because the caller timed out. A timeout after sending a request must usually be treated as an unknown outcome until proven otherwise.

## 7. Leveraging external provider idempotency

Many payment and service APIs support idempotency keys, though exact contracts vary. Before relying on it, read the provider's documentation and verify:

- Whether the key is passed in a header or a body field.
- The uniqueness scope of the key: account, merchant, endpoint, or provider-wide.
- How long the provider retains the key and result.
- How the same key with a different payload is handled.
- Whether concurrent requests with the same key are serialized.
- Whether duplicate responses return the original response, current state, or a conflict code.
- Which error types are cached in the idempotency record.
- Whether a lookup API exists by key or merchant reference.

Conceptual example:

```http
POST /payments
Idempotency-Key: payment-order-5001-attempt-1
Content-Type: application/json

{
  "orderId": "order-5001",
  "amount": 500000,
  "currency": "VND"
}
```

On timeout, retries must preserve the exact `Idempotency-Key` and payload. Do not assume the provider keeps keys forever. If a key expires after a retention window, a late retry could be treated as a new operation. Record key creation timestamps and design reconciliation aligned with the provider's retention window.

### Provider idempotency does not replace internal state

Even when a provider supports keys, the application still needs to persist operation ID, key, payload hash, status, and provider reference. If the process crashes, a subsequent worker must know which key to reuse and which operation to look up.

Do not generate a key only in a local variable and hope a post-restart retry will reuse it. Keys must be persisted alongside business intent in a database or other durable store before performing side effects.

## 8. Using a transactional outbox to persist external call intent

A safe way to decouple database transactions from HTTP calls is the **transactional outbox**. Within the same transaction, the application updates business data and inserts a command/event into an outbox table. A separate worker reads the outbox after commit and performs the external call.

Example when creating an order requiring payment:

```sql
BEGIN;

INSERT INTO orders (id, status, total_amount)
VALUES (:orderId, 'PENDING_PAYMENT', :amount);

INSERT INTO payment_operations (
    operation_id, order_id, idempotency_key,
    request_hash, status, created_at
)
VALUES (
    :operationId, :orderId, :stableKey,
    :requestHash, 'NEW', CURRENT_TIMESTAMP
);

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :eventId, :orderId, 'ChargePaymentRequested', :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

After commit, a worker reads the command and calls the payment provider using the persisted idempotency key. Upon receiving the response, the worker opens a new transaction to update `payment_operations`, `orders`, and write a result event to the outbox if needed.

The benefit is that order state, payment operation, and provider-call intent are saved together. If the process crashes right after commit but before calling the provider, the outbox remains for another worker to pick up.

### An outbox publisher can still send duplicates

An outbox does not make outbound calls exactly-once. A worker might:

1. Send the request to the provider successfully.
2. Have the provider create the charge.
3. Crash before marking the outbox item as sent.
4. Have another worker re-read the outbox and re-send.

Therefore, the worker must use the same idempotency key for the same operation. If the receiver is a message broker, consumers need an inbox/dedup. If the provider supports neither idempotency nor lookup, an outbox guarantees the intent is retried; it does not by itself prevent duplicate side effects.

### Do not hold a transaction while calling the provider

Workers should claim the command in a short transaction, commit the status/lease, call the provider outside the transaction, and then open another transaction to save the outcome. Do not hold row locks and connections across the HTTP request duration.

Leases need a timeout so another worker can recover if the old worker dies. If a lease expires while the old worker is still running, both could call the provider; a stable idempotency key at the provider is an essential safeguard. A fencing token/version can prevent an old worker from overwriting newer state in the database.

## 9. Combining with an inbox on the receiving side

If side effects are published as messages to a broker, consumers should use the inbox pattern:

1. Receive an event with a stable `event_id`.
2. Within a database transaction, insert an inbox record with a unique key.
3. If the event is new, apply the business update in the same transaction.
4. Commit the database.
5. Only after commit, ACK the broker.

If the consumer crashes after commit but before ACK, the broker redelivers the event. The unique constraint in the inbox identifies the duplicate and avoids applying the business update a second time.

An inbox protects changes inside the same database transaction. If the consumer also calls an external API, sends an email, or creates a shipment, that downstream side effect still needs its own idempotency or subsequent outbox.

## 10. When the provider does not support idempotency

Not every external service provides idempotency keys. For example, traditional SMTP has no universal mechanism ensuring an email is sent only once; a legacy API may accept only `POST` creations without offering lookup by client reference.

In such cases, evaluate lookup capabilities and risk levels:

### Use a unique client reference

If the provider lets you send a merchant reference or external reference, generate a stable value for the logical operation and use it to query after timeouts. If the provider enforces a unique constraint on that reference, it can act as deduplication. Verify this is a real provider guarantee, not merely an unconstrained metadata field.

### Query before re-sending

When the outcome is uncertain, call a lookup API by reference to check whether the operation already exists. If found as succeeded, update internal state accordingly. If the provider returns "not found," retry only if the lookup contract guarantees sufficient consistency and no indexing lag could hide a newly created operation.

### Periodic reconciliation

For payments or shipments, internal operations can be reconciled against provider reports or APIs. Records stuck in `UNKNOWN` too long are routed to a reconciliation queue. Never automatically submit a new charge just because a response was missed.

### Accept at-least-once or at-most-once per business rules

If neither deduplication nor lookup is possible, make an explicit choice:

- Retry to prioritize not losing the operation, accepting duplicate risk.
- Do not retry to prioritize avoiding duplicate side effects, accepting the risk that the first attempt never ran.

This is a business trade-off, not a problem solvable merely by raising timeouts. For payments, emails, or high-cost actions, reconciliation or manual intervention is typically required instead of automatic decisions based on timeouts.

## 11. Compensation is not rollback

In multi-service workflows, a **saga** uses *compensating actions* when a later step fails. Example:

```text
Create order
   -> Charge payment
      -> Reserve inventory
         -> Create shipment
```

If creating the shipment fails after payment was charged, the system can issue a refund command. A refund is a brand-new business side effect that can itself fail or sit pending; it does not erase the charge history as if the charge never happened.

A saga requires:

- Durable state for each step.
- Stable IDs for each command/operation.
- Idempotency for both forward actions and compensating actions.
- Bounded retries and an `UNKNOWN` state when outcomes are uncertain.
- Reconciliation when providers respond slowly or outcomes cannot be determined.
- Monitoring and alerting for stuck sagas.

Do not automatically call refund multiple times with fresh keys after timeouts. A refund is also a side effect and needs its own idempotency key for the same refund intent.

## 12. Designing a state machine for external operations

An external operation should have explicit states rather than just a `sent` boolean:

```text
NEW
 |
 v
IN_PROGRESS
 |       \
 |        \ timeout / connection lost after sending
 |         v
 |       UNKNOWN
 |         |
 |         +---- query provider --------> SUCCEEDED
 |         |
 |         +---- confirmed failure -----> FAILED_FINAL
 |         |
 |         +---- still unclear ---------> RECONCILIATION_REQUIRED
 |
 +---- provider confirms success -------> SUCCEEDED
 |
 +---- permanent error -----------------> FAILED_FINAL
 |
 +---- definite transient error --------> RETRY_WAIT
                                          |
                                          v
                                       IN_PROGRESS
```

Never transition `UNKNOWN` straight back to `NEW` and generate a new key. Query or resume with the same idempotency key per the provider's contract.

A schema can store:

```sql
CREATE TABLE external_operations (
    operation_id VARCHAR(120) PRIMARY KEY,
    business_reference VARCHAR(160) NOT NULL,
    provider VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    provider_reference VARCHAR(160),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(80),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_provider_idempotency
        UNIQUE (provider, idempotency_key)
);
```

States and unique scope must be tailored to the provider. Do not assume a provider key is globally unique across the system if the contract only guarantees uniqueness within a merchant account or endpoint.

## 13. Java: keeping the key stable across attempts

A simple example showing the key must be generated before the retry loop and stored durably:

```java
public PaymentResult charge(PaymentOperation operation) {
    // operation.idempotencyKey was persisted earlier with the operation.
    String key = operation.idempotencyKey();

    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
            return paymentProvider.charge(
                key,
                operation.amount(),
                operation.currency(),
                operation.orderReference()
            );
        } catch (DefinitelyNotProcessedException ex) {
            if (attempt == MAX_ATTEMPTS) {
                throw ex;
            }
            backoffWithJitter(attempt);
        } catch (AmbiguousOutcomeException ex) {
            return reconcileOrRetrySameKey(operation, ex);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is an illustrative skeleton, not a complete implementation. `DefinitelyNotProcessedException` should be thrown only when the client has proof the request was not executed. `AmbiguousOutcomeException` requires querying the provider or retrying with the same key per the idempotency contract. Never generate a new key inside the loop.

### Do not blindly retry an entire use case

Separate retryable database transactions from external operations that carry their own identity and state. If a database transaction fails after the provider succeeded, re-execution must look up or reuse the same operation/key rather than creating a new payment.

A sound architecture might look like:

```text
PlaceOrder use case
  ├─ Transaction A: create order + payment operation + outbox
  ├─ Commit
  └─ Payment worker
       ├─ call provider with stable idempotency key
       └─ Transaction B: save outcome + update order + outbox result
```

The two database transactions have clear boundaries. The worker can resume after a crash while preserving the same external operation identity.

## 14. Retry only appropriate errors and enforce bounds

Idempotency prevents duplicating side effects, but it does not mean every error should be retried infinitely.

| Error type | Typically suitable handling |
|---|---|
| Validation/authentication error | Do not retry the same request; fix data or credentials. |
| Provider business rejection (e.g., insufficient funds) | Record terminal failure per contract; do not blindly retry. |
| Rate limit with `Retry-After` | May retry with the same key after the allowed time if deadline permits. |
| Connection error confirmed before sending request | Safe to retry with the same key. |
| Timeout after request may have reached provider | Treat as `UNKNOWN`; query or retry with the same key if provider guarantees idempotency. |
| Provider `5xx` | Do not assume non-execution; check contract and use same key/lookup. |
| Database deadlock when saving provider outcome | Retry a fresh database transaction; do not create a new external operation. |
| Idempotency key reused with different payload | Stop and raise an error; do not retry with wrong payload or auto-generate a new key. |

A retry policy should include:

- Maximum attempt count.
- Overall deadline and per-attempt timeout.
- Exponential backoff with jitter.
- Error classification into transient, permanent, and ambiguous.
- Same key for the same logical side effect.
- Reconciliation for unknown outcomes.
- Metrics and alerts for stuck operations or exhausted retry budgets.

## 15. Retention period for idempotency records

Idempotency protects only while the record exists and the provider still remembers the key. If the application deletes records after one day while messages can be replayed after a week, the same event can be processed again.

Retention periods should account for:

- Maximum retry window of clients and workers.
- How long messages can sit in a broker or DLQ.
- Operational replay windows.
- Provider idempotency-key retention period.
- Reconciliation and dispute/chargeback timelines.
- Consequences of a duplicated side effect.

For payments/ledgers, a durable business key may need to outlive short-term idempotency caches. For instance, a unique constraint on `(order_id, payment_attempt_id)` or `provider_reference` can prevent duplicate ledger entries within the domain.

Do not delete idempotency records merely to reclaim space without an archival/retention policy and replay controls. If a provider's key retention window has expired, do not automatically re-send an old operation without checking its status first.

## 16. Measuring and observing external retries

Track logical operations and individual attempts separately. Useful metrics:

- Number of external operations created.
- Number of attempts sent to providers.
- Number of duplicate requests deduplicated by providers.
- Number of operations in `UNKNOWN` state.
- Number of operations requiring reconciliation.
- Number of operations succeeding after retries.
- Number of operations exhausting attempts/deadlines.
- Elapsed time from `NEW` to `SUCCEEDED`.
- Age of unusually long-lived `IN_PROGRESS` or `UNKNOWN` operations.
- Count of idempotency key re-submissions and their outcomes.
- Count of payload hash mismatches for the same key.

Logs/traces should include operation ID, masked idempotency key if needed, provider reference, attempt number, error class, request hash, and correlation ID. Never log card numbers, secrets, access tokens, or sensitive payloads.

Dashboards should separate provider errors from database persistence errors. For example, a provider charge succeeding while the order-update transaction fails is a different situation from a provider rejecting a charge. If both are lumped into `payment_failed`, operators might re-submit the charge and double-bill the customer.

## 17. Testing failure windows

A happy-path test does not prove retries are safe. Simulate crashes and timeouts at points where the caller could lose visibility of the outcome.

### Provider succeeds, response is lost

1. Fake provider receives key `K` and records a successful charge.
2. Fake provider intentionally closes the connection or times out after recording the side effect.
3. Worker retries with the same key `K`.
4. Fake provider returns the result of the original charge.
5. Verify only one charge exists in the provider ledger.

### Provider succeeds, worker crashes before saving outcome

1. Worker sends request with key `K`.
2. Provider creates the charge.
3. Worker stops before the transaction saving `SUCCEEDED`.
4. Lease expires and another worker claims the operation.
5. New worker looks up or re-sends with the same key `K`.
6. Verify no second charge exists and the database eventually records the right provider reference.

### Two requests with the same idempotency key arrive concurrently

1. Send two requests with identical scope, key, and payload.
2. Synchronize so both attempt to claim nearly simultaneously.
3. Verify the unique constraint allows only one operation to be created.
4. The other request receives the existing outcome or an in-progress status.
5. Verify the provider executed only one side effect.

### Same key with different payload

Send the same key with a different amount or order reference. Verify the server returns a conflict and does not create a second operation.

### Database rollback after external success

Let the provider succeed, then intentionally fail the outcome-recording transaction. Verify the operation transitions to reconciliation/retry with the same key; no new key is generated.

### Duplicate outbox publish

Let a worker send a message successfully and crash before marking the outbox published. After redelivery, verify the consumer inbox or provider idempotency prevents duplicate business effects.

Tests should use a fake provider with an explicit ledger and idempotency behavior, alongside integration tests against a provider sandbox whenever external contracts must be verified.

## 18. Common mistakes

- **Generating a new idempotency key on every retry:** providers treat each attempt as a new operation and may duplicate charges/emails/shipments.
- **Calling external services inside a transaction and retrying the whole method:** database rollback does not undo external side effects.
- **Treating timeouts as definite failures:** the request may already have executed; the outcome must be treated as unknown.
- **Marking an operation failed immediately on connection loss:** the provider may have succeeded and the response was lost.
- **Using the same key for different payloads:** can return the wrong result or break the idempotency contract.
- **Checking keys with SELECT then INSERT:** two concurrent requests can both pass; a unique constraint and atomic insert-if-absent are required.
- **Storing keys only in memory:** a process restart loses keys and later retries create new operations.
- **Assuming an outbox alone guarantees exactly-once:** publishers can send duplicates after crashes; consumers/providers still need deduplication.
- **Assuming an inbox protects subsequent HTTP calls:** an inbox protects only changes within the same database transaction.
- **Treating refunds like rollbacks:** a refund is a new side effect that can also time out or be duplicated.
- **Deleting idempotency records too early:** late replays or retries can trigger the side effect again.
- **Retrying every error:** business/permanent errors do not disappear on retry; retries can increase load and side effects.
- **Failing to reconcile `UNKNOWN` states:** operations can remain stuck between "executed" and "not recorded."

## 19. Workflow for designing safe retries on a side effect

Before allowing retries on an external operation, answer:

1. What is the exact side effect: charge, refund, email, shipment, access grant, or message publish?
2. Which logical operation ID represents a single business intent?
3. Where is the idempotency key generated and persisted before the first call?
4. Does the provider support idempotency; what are its key scope, retention, and payload-matching rules?
5. If the provider lacks support, is there a sufficiently reliable merchant reference or lookup API?
6. Which errors prove the request was not processed, and which leave an ambiguous outcome?
7. On a post-send timeout, under what policy does the system query vs. retry with the same key?
8. Which unique constraint arbitrates two concurrent requests sharing the same key?
9. How are `IN_PROGRESS`, `UNKNOWN`, `SUCCEEDED`, and `FAILED_FINAL` states stored?
10. Which database transaction records intent, outcome, and outbox entries?
11. Does retry logic enforce bounded attempts, deadlines, backoff, and jitter?
12. If a worker crashes after the side effect but before saving the outcome, how does the next worker recover?
13. Do inbox/provider deduplication protect redeliveries?
14. How long are records retained, and how are replays/DLQs handled?
15. If the outcome cannot be determined, who or what process performs reconciliation?

If you cannot answer the questions about stable identity and unknown outcomes, do not automatically retry a high-cost or high-impact side effect. Add lookup, idempotency, or manual handling mechanisms first.

## 20. Conclusion

Retrying an operation with external side effects without idempotency can duplicate payments, emails, shipments, permissions, or messages. A timeout does not prove a request was not executed; a database rollback cannot undo side effects that already occurred in another system.

Create a stable idempotency key for each business intent and reuse that key across all retries. Persist keys, request hashes, statuses, and results durably; use unique constraints to arbitrate duplicate requests; reject the same key with differing payloads. A transactional outbox persists external call intent alongside database changes, while an inbox lets consumers deduplicate incoming messages. Even so, outbox/inbox alone do not produce end-to-end exactly-once: providers must support idempotency or lookup, and operations with uncertain outcomes require reconciliation. Bound your retries, classify errors, keep operation states explicit, and test crash/timeout windows to ensure one business intent never produces multiple side effects.
