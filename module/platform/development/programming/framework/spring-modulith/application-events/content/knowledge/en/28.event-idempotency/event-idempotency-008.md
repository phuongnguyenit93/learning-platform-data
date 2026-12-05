# Business-level idempotency in Spring Modulith

In an application-event-driven system, a listener may receive the same event multiple times. Redelivery can occur when a listener fails, the application restarts, or a broker does not receive an acknowledgement even though the message arrived. If a listener performs a cumulative action such as deducting inventory, recording a payment, or creating a shipment, repeated processing can corrupt business outcomes.

**Business-level idempotency** guarantees that one logical action produces only one corresponding business result, even if the system receives the same request or event multiple times. You must define what counts as the same action, the scope of the deduplication identifier, and where processed markers are stored. In Spring Modulith, this complements the Event Publication Registry and retry mechanisms: the registry tracks event delivery, while idempotency protects the data and side effects executed by listeners.

## 1. What does idempotency mean in business terms?

An operation is idempotent if executing it once or repeating it multiple times leads to the same final business state. This can be expressed via a state transition function (f):

\[
f(f(s, x), x) = f(s, x)
\]

Where `s` is the current state and `x` is the same business request. Applying the same `x` a second time produces no further state change.

Examples:

- Setting an order's status to `CANCELLED` can be idempotent if subsequent calls produce no additional effect.
- Recording "payment received with transaction reference T" can be idempotent if transaction reference T is applied only once.
- Deducting 2 more items from inventory each time `OrderPlaced` arrives is not idempotent if the event is redelivered.
- Sending a confirmation email each time the listener runs is not idempotent if the recipient should receive only one email per action.

Idempotency is a property of the action and business rules, not merely a technique for storing `eventId`. You must answer accurately: do these two deliveries represent the same action that the customer or business intends to happen only once?

## 2. Why can an event be processed multiple times?

In a distributed system, producers, registries, brokers, and consumers do not share a single transaction. Scenarios like this can occur:

1. The listener receives `PaymentRequested`.
2. The listener calls the payment service and the service records the transaction.
3. The application stops before the Event Publication Registry records the listener as completed.
4. After the application restarts, the incomplete publication is redelivered.
5. The listener calls the payment service again.

A similar scenario happens when a broker receives a message but the acknowledgement is lost. The producer may resend because it is uncertain whether the initial send succeeded. With AMQP, a consumer may re-receive unacknowledged messages; with Kafka, records may be re-read when offsets have not committed or during consumer rebalances.

Spring Modulith's Event Publication Registry tracks publications per listener and supports detecting and recovering incomplete publications. This improves delivery reliability, yet cannot create an atomic transaction spanning the application database, broker, and all external systems. Therefore, never infer that a listener executes strictly once.

## 3. Distinguishing identifiers

A sound idempotency design does not use one identifier for every purpose. At minimum, distinguish:

| Identifier | Answers the question | Example |
| --- | --- | --- |
| `eventId` | Which event emission is this? | UUID of `PaymentRequested` |
| `publicationId` | Which listener delivery is this? | Publication for listener `payment-handler` |
| `businessOperationId` | Which logical business action is this? | Second payment attempt for order `ORD-42` |
| `correlationId` | Which messages belong to the same processing flow? | Checkout workflow ID |
| `aggregateId` | Which business entity is being modified? | `orderId` or `paymentId` |

`eventId` is useful for recognizing duplicate deliveries of the same event. However, if the producer creates a new event with a new `eventId` for the same business action, checking `eventId` will not detect that those two events represent the same operation. When you need to protect a logical action across multiple event emissions, use `businessOperationId` or a stable business key.

For example, a customer clicks the pay button twice because the UI responds slowly. Two requests may produce two events with different `eventId` values, yet both represent one payment attempt identified by `paymentAttemptId`. The payment system must recognize the key of that payment attempt rather than relying solely on the message UUID.

## 4. Defining business-scoped idempotency keys

An idempotency key must precisely identify one logical action within the business scope. A key that is too broad can block valid actions; a key that is too narrow fails to prevent duplicate operations.

Examples:

| Action | Candidate key | What to avoid |
| --- | --- | --- |
| Charge for one payment attempt | `paymentAttemptId` | Using `orderId` alone if an order allows multiple payments or installments |
| Reserve stock for one checkout | `reservationId` or `checkoutId` | Using product SKU since many orders can reserve the same product |
| Create a shipment for one delivery | `fulfillmentId` | Using `orderId` if an order has multiple parcels or shipments |
| Apply an event to a projection | `consumerName + eventId` or stream position | Using timestamp alone |
| Record an invoice | `invoiceRequestId` or unique issuance-rule key | Using customer ID if a customer has multiple invoices |

Keys often combine action type and ownership scope—for example, `payment:{paymentAttemptId}` or column pair `(consumer_name, event_id)`. Storing components in separate columns makes unique constraints and queries easier than arbitrary string concatenation.

### Keys must remain stable across retries

The key is generated when the system first defines the business action and must be preserved across retries. Never generate a new UUID on each retry if those calls represent the same logical action.

Conversely, an intentional new action requires a new key. For example, a customer retrying payment after a decline and choosing another payment method may constitute a new payment attempt. Business rules must distinguish a technical retry of the same attempt from creating a new attempt.

### Do not arbitrarily use payload hashes as unique keys

A payload hash can help identify two requests with identical content, yet two valid actions sometimes have identical payloads. For example, a customer buys the same product in the same quantity twice. If a content hash is used as the unique key, the second purchase may be blocked erroneously.

A payload fingerprint is useful for checking whether an idempotency key is being reused with differing content. It should generally serve as verification data paired with the key, not automatically replace the action identifier.

## 5. Idempotent consumers with the Inbox pattern

For consumers receiving events, a common approach is storing processed event markers in an inbox or `processed_event` table. The unique key typically includes consumer name and `eventId`, because the same event can be processed by multiple independent consumers.

Example schema:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

This is an illustrative schema; UUID and timestamp column types should match your database. The unique constraint is the critical part: it protects against two instances receiving the same event almost simultaneously.

The processing flow should record the event marker and update business data in the same transaction:

1. Consumer receives the event.
2. Attempt to insert an inbox row with key `(consumer_name, event_id)`.
3. If the row already exists, treat this as a duplicate delivery and return without reapplying business logic.
4. If inserting the new row succeeds, update the read model or business data.
5. Commit both the inbox row and business changes together.

Java abstraction example:

```java
@Service
class InventoryEventHandler {

    private final ProcessedEventRepository processedEvents;
    private final InventoryRepository inventory;

    InventoryEventHandler(
            ProcessedEventRepository processedEvents,
            InventoryRepository inventory
    ) {
        this.processedEvents = processedEvents;
        this.inventory = inventory;
    }

    @Transactional
    public void on(OrderPlaced event) {
        boolean firstDelivery = processedEvents.tryRegister(
                "inventory-handler", event.eventId()
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserve(event.orderId(), event.items());
    }
}
```

`tryRegister` is an application-implemented abstraction. It must rely on an atomic insert protected by a unique constraint rather than running `SELECT` followed by `INSERT` in two unlocked steps. Depending on the database, use `INSERT ... ON CONFLICT DO NOTHING` or an equivalent mechanism returning whether the row was created.

If updating inventory fails, the transaction must roll back the inbox row too. When the event is redelivered, the consumer can retry. If the inbox write commits first and inventory updates run in another transaction, an error between the two steps can leave the event marked processed while business work remains incomplete.

## 6. Idempotency by business action

An inbox keyed by `eventId` solves redeliveries of the same event. However, two distinct events can sometimes request the same business action. In that case, enforce a constraint on the business key.

For example, an order might emit two `PaymentRequested` events with different `eventId` values because two requests were submitted almost simultaneously. If both carry the same `paymentAttemptId`, only one charge may be created.

```sql
CREATE TABLE payment_operation (
    payment_attempt_id VARCHAR(100) PRIMARY KEY,
    order_id            VARCHAR(100) NOT NULL,
    amount              DECIMAL(19, 2) NOT NULL,
    currency            CHAR(3) NOT NULL,
    status              VARCHAR(30) NOT NULL,
    provider_reference  VARCHAR(150),
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);
```

The `payment_attempt_id` primary key ensures one attempt cannot create multiple operation records. Before processing, verify that the request attributes match the existing operation. If the same key arrives with a different amount or currency, that is a business conflict requiring an error rather than silently returning the old outcome.

Statuses such as `PENDING`, `SUCCEEDED`, `DECLINED`, and `UNKNOWN` distinguish outcomes. `UNKNOWN` can be necessary when a provider call times out and it is unclear whether the provider charged the card. Never treat a timeout automatically as a confirmed failure and spawn a new attempt without reconciliation.

## 7. Integrating with Spring Modulith listeners

Spring Modulith lets publishers and listeners communicate via application events. Example publisher emitting an event inside a business transaction:

```java
public record PaymentRequested(
        UUID eventId,
        UUID orderId,
        UUID paymentAttemptId,
        BigDecimal amount,
        String currency
) {}
```

```java
@Service
class CheckoutService {

    private final ApplicationEventPublisher events;

    CheckoutService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void requestPayment(
            UUID orderId,
            UUID paymentAttemptId,
            BigDecimal amount,
            String currency
    ) {
        events.publishEvent(new PaymentRequested(
                UUID.randomUUID(),
                orderId,
                paymentAttemptId,
                amount,
                currency
        ));
    }
}
```

A listener can use `@ApplicationModuleListener` to handle events using Spring Modulith's listener mechanism:

```java
@Component
class PaymentRequestedListener {

    private final PaymentApplicationService payments;

    PaymentRequestedListener(PaymentApplicationService payments) {
        this.payments = payments;
    }

    @ApplicationModuleListener
    void on(PaymentRequested event) {
        payments.process(event);
    }
}
```

Inside `PaymentApplicationService`, use `paymentAttemptId` to protect the charge action. `eventId` is still used to record event deliveries in the inbox. The two keys solve two different problems: one event redelivered multiple times, and multiple events representing the same payment attempt.

The Event Publication Registry tracks publications to listeners. If a listener throws an exception, the publication can remain incomplete and be recovered according to configuration. If the listener completed the business effect yet the process stopped before the registry recorded completion, the listener may be called again. The inbox and business key ensure that the repeat call does not create another charge or unintended data mutation.

## 8. External side effects and database transaction limits

A database transaction cannot by itself guarantee atomicity for an HTTP call to a payment gateway, email sender, or shipping API. The following can happen:

- The provider executed the operation, yet the application timed out before receiving the response.
- The application received a success response, yet stopped before saving state to the database.
- The database committed, yet the request to the provider was never sent.

Do not hold a database transaction open for a long time waiting on an external system under the assumption that both systems will commit or roll back together. Rely on provider idempotency mechanisms, operation state persistence, and reconciliation workflows.

### Sending idempotency keys to the provider

If the provider supports an idempotency key, send the stable business operation key, such as `paymentAttemptId`. When a request is retried with the same key and content, the provider can return the result of the prior operation instead of charging again. Review how long the provider retains keys, their scope, and how the provider handles the same key with a different payload.

Not every API supports idempotency keys. If the provider does not, the application needs a mechanism to check transaction status by merchant reference, reconcile transactions, or run an appropriate compensating business workflow. You cannot fabricate exactly-once execution on an external system solely by storing an event ID in an internal database.

### Outboxes and workflows

If an integration request must be dispatched after the business transaction commits, a Transactional Outbox can persist the outgoing request in the same transaction as data changes. A worker sends outbox records to the provider or broker and marks the outcome. Sending can repeat when acknowledgements are uncertain, so target-side idempotency is still required.

For multi-step flows such as payment, inventory reservation, and shipping, use a saga/process manager to track state, timeouts, retries, and compensating actions. Idempotency protects each step; the saga coordinates the lifecycle of the entire workflow. Both mechanisms complement each other.

## 9. Handling the same key with a different payload

An idempotency key is meaningful only when bound to specific content and context. If a second request reuses an existing key with a different amount, currency, order, or operation type, the system must detect a conflict.

An idempotency record may store:

- Business key and operation type.
- Principal or tenant owning the operation.
- Fingerprint of meaningful request fields.
- Processing status and determined outcome.
- Creation, completion, and expiration timestamps.

When receiving the same key again:

1. If the fingerprint matches and the operation is completed, return the stored outcome or skip the duplicate event.
2. If the fingerprint matches and the operation is in progress, wait, return an in-progress status, or let the retry policy retry later.
3. If the fingerprint differs, return a conflict error and log in a controlled manner.
4. If the prior operation failed, decide according to the state machine whether the same operation can retry or a new attempt must be created.

Do not store full sensitive payloads merely for comparison. Compute a fingerprint from canonicalized business fields and protect data according to system security policies.

## 10. Idempotency states and concurrent processing

In multi-instance deployments, two requests with the same key can arrive concurrently. Checking "does it already exist?" before inserting is unsafe if two transactions both read that it does not exist.

Use a unique constraint or atomic insert so only one transaction wins the right to create the operation. The competing transaction must read current state and decide whether to return the existing result, wait for the operation, or report a conflict.

A simple state machine may include:

```text
ABSENT
  |
  | create operation with idempotency key
  v
IN_PROGRESS
  |                 \
  | success          \ retryable failure
  v                   v
COMPLETED          RETRYABLE_FAILURE
  |                   |
  | repeated request  | retry same operation
  v                   v
return cached result IN_PROGRESS

Non-recoverable errors can transition to FAILED or NEEDS_REVIEW.
```

Never leave an `IN_PROGRESS` record dangling indefinitely. Store start timestamps, leases/timeouts, or mechanisms to detect abandoned operations. However, a timeout is not proof that an external side effect did not occur; before re-running the operation, check provider status or use the same idempotency key with the provider.

## 11. Idempotency for projections and read-model updates

Projections receive events over time and update read models. Some updates are naturally idempotent; others are not.

| Update type | Example | Risk on repetition | Protection |
| --- | --- | --- | --- |
| Absolute state assignment | `status = PAID` | Usually unchanged result for same event | Check version or event ID to avoid overwriting newer events |
| Cumulative update | `total += amount` | Value grows multiple times | Inbox or sequence checkpoint |
| Record creation | Insert invoice | Can create duplicate records | Unique business key and conflict handling |
| State transition | `PENDING -> PAID` | Can repeat side effects if transition reruns | Conditional state transition and operation tracking |
| Sending notifications | Send email/SMS | User receives duplicates | Notification key, outbox, and provider key if available |

For events carrying absolute state, watch out for older events arriving late and overwriting newer state. For example, `OrderShipped` arrives before `OrderPaid` due to asynchronous processing; assigning `PAID` afterward could regress status. Use aggregate versions, sequences, or conditional state transitions to reject stale events.

For delta events such as `QuantityIncreased(+2)`, inspecting current value alone cannot tell whether the delta was already applied. Event IDs, business operation IDs, or sequences are required to identify application.

## 12. Retention of idempotency records

Idempotency works only while deduplication markers remain present. If records are deleted too early, a replayed old message or late retry request can execute the action again.

Retention duration should reflect:

- Maximum retry window of clients and brokers.
- Topic/queue or event store retention.
- Window during which publications can be replayed or projections rebuilt.
- Reconciliation window of external providers.
- Business and regulatory rules on transaction history.

For financial operations, transaction history and business operation keys may need to be kept longer than API idempotency cache durations. Separate long-lived business outcome data from short-term inbox tables. Do not delete transaction history merely because the message retry window has expired.

When pruning an inbox, verify that no source can redeliver older events within that scope. If a source can replay full history, use a rebuild strategy with a dedicated generation or a sufficiently long-lived deduplication store so current data is not corrupted.

## 13. Idempotency keys for APIs and commands

Business-level idempotency often begins right at the command boundary. For example, a payment creation API may accept an `Idempotency-Key` header. The server stores the key along with principal, request fingerprint, and outcome.

Typical API rules include:

- Same key, same content, completed: return the stored outcome.
- Same key, same content, currently processing: return an appropriate status or instruct the client to retry later.
- Same key, different content: return a conflict error per API contract.
- New key: create a new operation per business rules.

Scope keys by tenant or user when required by business rules. If you use a global key string without verifying the principal, two customers could accidentally or intentionally collide on the same key. Never treat an idempotency key as an authentication secret; always enforce operation authorization.

The server should store deterministic outcomes such as operation ID, status, and required response fields. Storing full HTTP responses containing tokens or sensitive data is not necessary. Clearly document how long clients may retry and how long the server retains keys.

## 14. Security and data ownership

Idempotency records may contain order identifiers, customer IDs, transactions, or request fingerprints. Protect this data as business data:

- Allow only the module owning the operation to create and update corresponding records.
- Enforce database unique constraints to protect invariants even across multiple instances.
- Scope keys by tenant or principal when needed.
- Never log tokens, sensitive payment details, or full payloads.
- Restrict access to inbox tables and operation records.
- Apply appropriate retention and auditing for critical operations.
- Prevent consumers from directly modifying operation states belonging to other modules; communicate via published events or APIs.

Idempotency is a business invariant. Place constraints where the data or side effect is owned rather than relying entirely on a shared cache layer writable by any module.

## 15. Testing idempotency

Tests must verify the final business outcome when the same action is submitted or delivered multiple times, including concurrency and mid-flight failures.

| Scenario | What to verify |
| --- | --- |
| Same event ID delivered twice | Listener applies the business change only once |
| Different event IDs, same business operation ID | Business action executes only once |
| Same key, same payload concurrently | Unique constraint lets only one operation win; competing request reads appropriate state |
| Same key, different payload | System reports a conflict and does not erroneously return cached outcome |
| Failure before database commit | Inbox and business changes roll back together |
| Failure after external side effect before saving outcome | Retry uses same provider key or reconciliation without creating a new side effect |
| Listener finishes but registry has not marked publication | Redelivery does not duplicate business impact |
| Older event arrives after newer event | Version/state transition prevents read-model regression |
| Record retention expires | Retention policy prevents unexpected replays from causing duplicates |
| Two instances process concurrently | Locks/unique constraints protect invariants |

For databases, run integration tests verifying real unique constraints and transaction rollbacks. For external providers, use a sandbox or test double supporting idempotency keys to simulate timeouts after the provider recorded the request. Tests that only mock an `exists()` method do not prove race-condition safety.

## 16. Observability and operations

Idempotency makes retries safer, yet observability is still needed to spot anomalous keys or stuck operations.

Useful signals:

- Duplicate events/requests skipped per consumer and operation type.
- Count of same-key differing-fingerprint occurrences.
- Count of operations stuck in `IN_PROGRESS` past threshold.
- Count of `UNKNOWN` operations requiring provider reconciliation.
- Retry rates, duplicate delivery rates, and unique constraint errors.
- Age of incomplete inbox records or oldest open operation.
- External side effects confirmed by providers per idempotency key.

Logs should include `eventId`, `businessOperationId`, consumer name, aggregate ID, correlation ID, and operation status. Never use individual IDs as high-cardinality metric labels; group by operation type, consumer, or cause. For financial operations, maintain an audit trail of who or which flow created the operation and how state changed.

When an operation enters `UNKNOWN`, operators must cross-check provider references, external transactions, and internal state before permitting a retry. Never mark all timed-out operations `FAILED` without knowing whether the side effect actually occurred.

## 17. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `eventId` for all business logic | Two events with different IDs for the same action still duplicate side effects | Add a business operation key |
| Generating a new idempotency key on every retry | System treats retries as new actions | Keep key stable across the attempt lifecycle |
| Using `orderId` for all payments | Erroneously blocks valid subsequent payments | Use `paymentAttemptId` or properly scoped key |
| Only `SELECT` before `INSERT` | Two instances can both pass the check | Unique constraint and atomic insert |
| Committing inbox before business changes | Event may be treated as processed while business work failed | Same transaction |
| Calling provider without idempotency key | Timeouts can cause duplicate charges or orders | Use provider keys or reconciliation |
| Treating timeouts as guaranteed failures | Spawns new attempts when the prior one succeeded | Use `UNKNOWN` status and query outcome |
| Deleting inbox too soon | Replayed old events can reapply effects | Align retention with actual replay windows |
| Assuming registry guarantees exactly-once | Side effects can still repeat at external boundaries | Enforce idempotency where business actions execute |
| Testing only single happy-path execution | Misses duplicates, concurrency, and crash windows | Test repeats, concurrency, and mid-flight failures |

## 18. Workflow for adopting idempotency in a module

When implementing idempotency for an application-event flow, proceed in order:

1. Identify which business actions must take effect only once.
2. Distinguish `eventId`, publication ID, aggregate ID, and business operation ID.
3. Choose an idempotency key with the right scope, stability across retries, and ability to distinguish new actions.
4. Place unique constraints or operation storage inside the module owning the invariant.
5. On consumers, write the inbox and internal data changes in the same transaction.
6. For external side effects, use provider idempotency keys, outboxes, or reconciliation workflows.
7. Handle in-progress, succeeded, retryable-failure, and unknown states.
8. Set retention long enough to cover retries, replays, and reconciliation workflows.
9. Test duplicate events, duplicate business commands, payload conflicts, concurrency, and crash windows.
10. Monitor duplicate suppression, stuck operations, and unknown outcomes in operations.

Business-level idempotency ensures an action preserves its intended meaning even when events or requests are redelivered multiple times. When keys accurately represent logical actions, deduplication data is durably persisted, internal changes commit atomically, and external side effects have proper confirmation mechanisms, Spring Modulith can recover publications without duplicating business outcomes.
