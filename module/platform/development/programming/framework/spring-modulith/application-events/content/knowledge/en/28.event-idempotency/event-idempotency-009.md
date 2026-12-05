# Handling retries without duplicate side effects

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate via business facts that have occurred. When a listener, publication registry, or broker encounters an error, an event may be redelivered. Retries help the system recover, yet can also cause the same task to execute multiple times: charging twice, reserving stock twice, creating two invoices, or sending multiple identical notifications.

**Idempotency** is the property enabling an operation to be executed repeatedly while producing a business outcome equivalent to executing it once. It is the foundation for safe retries in event-driven systems. Achieving it requires consumers to recognize identical requests, record processing atomically, and protect external side effects as well.

## 1. What is idempotency?

An idempotent operation yields the same observable result when applied once or multiple times with the same identifier and input data. The idea can be expressed as:

~~~text
apply(apply(state, command), command) = apply(state, command)
~~~

Examples:

- Setting an order's status to `CONFIRMED` multiple times still yields `CONFIRMED`.
- Recording a processed event ID multiple times creates only one processing record.
- Sending a stock reservation request with the same idempotency key does not create a second reservation.
- Creating an invoice under the same business operation ID does not issue a new invoice on every retry.

Conversely, the following operations are typically not idempotent without protection:

- Deducting 100,000 VND from a balance each time a message arrives.
- Incrementing units sold by one.
- Creating a new record with a random ID every time the consumer runs.
- Sending a new email every time the listener is invoked.

Idempotency does not mean a listener runs only once. A listener may be invoked multiple times, yet repeated invocations produce no extra business side effects. The goal is a safe outcome under retries and redeliveries.

## 2. Why can an event be processed multiple times?

In distributed systems, producers and consumers do not share an end-to-end atomic transaction. Failure windows exist where one side finishes while the other does not yet know the outcome.

For example, a consumer receives a message, updates the database successfully, and then the process stops before sending an acknowledgement. The broker receives no ACK and redelivers the message. The consumer sees the same message again even though the earlier business change already committed.

Common scenarios:

- The listener throws an exception or the process stops after completing partial work.
- The publication registry has not recorded the listener as completed before an application restart.
- The publisher sends a message to the broker and loses connection before receiving a publisher confirm.
- The broker received the message, yet the publisher assumed publishing failed and resends it.
- The consumer committed to the database, yet the ACK was lost.
- The consumer timed out calling an external API without knowing whether the target service executed the request.
- An operator replays messages from a dead-letter queue or replays an event range.
- A scheduler or job reruns after a prior execution finished without persisting completion status.

This is why systems generally adopt **at-least-once delivery** semantics: messages may be delivered one or more times to reduce the risk of lost work. Consumers must be designed to handle repeated deliveries safely.

## 3. Distinguishing event ID, business key, and idempotency key

Not every identifier serves the same purpose.

| Identifier | Purpose | Example |
|---|---|---|
| Event ID | Identifies a specific event in the emitting system | UUID of OrderConfirmed |
| Business key | Identifies a business entity | orderId, invoiceNumber |
| Idempotency key | Identifies an intent/operation that must execute only once | authorize-payment:order-123 |
| Correlation ID | Links multiple messages within one flow | checkout request ID |
| Causation ID | Points to the message that directly caused the current event | command ID that triggered the event |

Event IDs are suited to preventing duplicate processing of the same message. An idempotency key can group multiple attempts of the same business operation, even if each attempt carries a different message ID.

For example, the same charge request might be emitted twice as two messages with different event IDs due to a producer-side bug. Deduplicating solely by event ID would still allow the consumer to charge twice. A stable payment operation ID or an idempotency key scoped by order and payment attempt protects the business action at a higher level.

Define the key's uniqueness scope explicitly. A key may be unique system-wide, per tenant, per consumer, per command type, or per aggregate. The scope must be tight enough that two distinct operations never accidentally share a key.

## 4. Consumer idempotency via the Inbox pattern

The inbox pattern persists received or processed messages so consumers can recognize duplicates. A minimal inbox table may include:

| Field | Meaning |
|---|---|
| `consumer_name` | Consumer owning the record |
| `event_id` | Source event identifier |
| `event_type` | Event type |
| `received_at` | Receipt timestamp |
| `processed_at` | Processing completion timestamp |
| `status` | `RECEIVED`, `PROCESSED`, or `FAILED` |
| `payload_hash` (optional) | Detects same key with differing payload |

The unique constraint is usually placed on the pair `(consumer_name, event_id)`. This allows multiple independent consumers to process the same event while ensuring each consumer applies it only once.

Processing flow:

1. Consumer receives the event.
2. Inside a database transaction, attempt to record the event ID in the inbox.
3. If the key already exists in a processed state, skip side effects and finish successfully.
4. If this is the first time, apply the business changes.
5. Mark the inbox record `PROCESSED` in the same transaction.
6. Commit the transaction.
7. Only after successful processing, send acknowledgement according to transport semantics.

Critically, inbox recording, domain updates, and completion marking must reside in the same local transaction. If the transaction rolls back, both the inbox row and business changes roll back; the message can be redelivered and the consumer can retry from scratch.

### Example table schema

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    event_type VARCHAR(200) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

This schema illustrates a database supporting UUIDs and timezone-aware timestamps. Adjust data types and syntax for your database engine.

### Atomic recording with PostgreSQL

You can use `INSERT ... ON CONFLICT DO NOTHING` to claim an event atomically:

~~~sql
INSERT INTO processed_events (
    consumer_name,
    event_id,
    event_type,
    processed_at
)
VALUES (
    :consumerName,
    :eventId,
    :eventType,
    CURRENT_TIMESTAMP
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
~~~

If the number of inserted rows is 1, this transaction claimed processing rights for the event. If 0, the event was claimed previously and the consumer can skip it. Claiming and domain updates must share the same transaction. This syntax is PostgreSQL-specific; other databases can use `MERGE`, insert-ignore, or an equivalent mechanism.

Never merely query whether the event ID exists before inserting. Two concurrent consumers can both read that it does not exist and both execute the side effect. Unique constraints and atomic claims are the final barrier against race conditions.

## 5. Avoid unprotected check-then-act

Error-prone pattern:

~~~java
if (!processedEvents.exists(event.eventId())) {
    account.debit(event.amount());
    processedEvents.save(event.eventId());
}
~~~

Two threads can both run `exists` and both receive `false`. Both debit the account before one hits a unique constraint error when saving the event ID. If balance updates committed in another transaction, a double effect has already occurred.

Use one of these mechanisms:

- Insert into the inbox with a unique constraint before modifying domain state, in the same transaction.
- Lock the record or use optimistic locking/versioning so only one process applies the state transition.
- Use a conditional update statement and check the affected row count.
- Use a time-bounded claim/lease mechanism for long-running work outside a transaction, paired with fencing tokens to prevent stale workers from writing.

Do not rely on in-memory checks, `synchronized`, or JVM-local locks to protect consumers running across multiple instances.

## 6. Idempotent consumer example with Spring

The following example shows a listener updating a projection and recording the event ID in the same transaction. The claim repository must be implemented with an atomic insert and unique constraint as shown above.

~~~java
@Component
class OrderConfirmedListener {

    private final ProcessedEventStore processedEvents;
    private final OrderProjectionRepository projections;

    OrderConfirmedListener(
        ProcessedEventStore processedEvents,
        OrderProjectionRepository projections
    ) {
        this.processedEvents = processedEvents;
        this.projections = projections;
    }

    @Transactional
    public void on(OrderConfirmed event) {
        boolean firstDelivery = processedEvents.claim(
            "order-projection",
            event.eventId(),
            "OrderConfirmed"
        );

        if (!firstDelivery) {
            return;
        }

        projections.markConfirmed(
            event.orderId(),
            event.version()
        );
    }
}
~~~

This is a conceptual example; `claim` must return a result backed by the row count of an atomic insert. Do not implement `claim` as separate `exists` and `save` calls. The transaction manager must cover both the inbox and projection repositories. If the two repositories use independent datasources or transaction managers, atomicity is no longer guaranteed.

If the listener is invoked by Spring Modulith, the Event Publication Registry can track publications. The registry manages event delivery state to listeners; the inbox remains responsible for protecting business side effects when listeners are invoked again.

## 7. Idempotency with state transitions

Some operations can be designed to be idempotent directly at the domain level. For instance, setting an order's status to `CONFIRMED` only when the current status is `PAID`:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = :orderId
  AND status = 'PAID';
~~~

The first execution may update one row. A repeat invocation when the status is already `CONFIRMED` updates 0 rows. The consumer must distinguish:

- Transitioned state successfully.
- Target state was already reached earlier, making the retry a valid no-op.
- Current state is invalid for transitioning, requiring investigation or business-rule handling.

Do not treat every 0-row update as a success. The `orderId` might not exist or the current state might conflict. Read or verify the outcome against business rules.

For versioned events, apply only newer snapshots:

~~~sql
UPDATE order_projection
SET status = :status,
    version = :incomingVersion
WHERE order_id = :orderId
  AND version < :incomingVersion;
~~~

This statement prevents older events from overwriting newer snapshots. For delta events such as incrementing quantities, skipping lower versions could drop a step; verify contiguous sequences or store each applied event.

## 8. Idempotency for APIs and commands

Idempotency keys are especially valuable when clients or services calling APIs can retry on timeouts. The server stores outcomes by key so repeated calls return the result of the first call.

An idempotency record may contain:

- Key generated by the client or caller.
- Scope including tenant, user, endpoint, or operation type.
- Request fingerprint/hash.
- Status: `IN_PROGRESS`, `COMPLETED`, or `FAILED`.
- HTTP status and response payload to return.
- Creation and expiration timestamps.
- Related business operation ID.

Workflow:

1. Client sends request with an idempotency key.
2. Server atomically claims the key within the defined scope.
3. If the key does not exist, server records the request fingerprint and starts processing.
4. If the key is already `COMPLETED` and the fingerprint matches, return the stored result.
5. If the key is `IN_PROGRESS`, return an in-progress status or instruct the caller to retry later.
6. If the same key arrives with a different payload, reject it because the caller is misusing the key.
7. Once processing completes, store the outcome and mark `COMPLETED`.

For example, if the same key `payment-order-123` is resent with the same amount and currency, the server returns the same payment operation. If the caller reuses that key with a different amount, the server must report a conflict rather than treating it as the same operation.

Never generate a new idempotency key on each retry. The key must be generated once for a business intent and kept stable across attempts.

## 9. External side effects and database transaction limits

The inbox pattern protects changes within the same database transaction well. However, if a listener both updates a database and calls an external service, email provider, or payment gateway, that HTTP call cannot participate in the database's ACID transaction.

Example:

1. Consumer writes to the inbox.
2. Consumer calls the payment gateway to capture funds.
3. Payment gateway succeeds.
4. Process crashes before the database commits.
5. Message is redelivered and consumer calls capture again.

If the payment gateway does not support idempotency, the customer may be charged twice.

Ways to handle this:

**Use the target service's idempotency key.** Send the same operation key on every retry. The target service returns the result of the first execution.

**Extract the side effect into an outbox command.** Inside the local transaction, write the inbox, update state, and write a command to the outbox. A worker dispatches the command to the external service after commit. The worker can retry; the command needs a stable idempotency key.

**Use progress states.** Persist `REQUESTED`, `IN_PROGRESS`, `SUCCEEDED`, or `FAILED`. After a timeout, query operation status on the target service before deciding to resend.

**Reconciliation.** If the target service provides neither an idempotency API nor a status lookup API, implement a reconciliation workflow to determine whether the side effect occurred before retrying.

Never mark a message completed merely because an HTTP request was dispatched. Explicitly define when a business action is considered successful and how ambiguous outcomes are handled.

## 10. Outbox and Inbox working together

Outbox protects the publishing side: the intent to send a message is persisted in the same transaction as business changes. Inbox protects the receiving side: processed events are recorded in the same transaction as internal side effects.

Typical flow:

1. Producer updates domain state and writes to the outbox in one transaction.
2. Relay reads the outbox and publishes the message.
3. Broker may deliver the message one or more times.
4. Consumer claims the event ID in the inbox.
5. Consumer updates domain state and marks processed within a transaction.
6. Consumer ACKs after the transaction commits.

Outbox does not stop brokers from delivering duplicates. Inbox does not guarantee a message leaves the producer. The two patterns address opposite sides of the same flow and are commonly combined.

~~~mermaid
flowchart TD
    A[Producer transaction] --> B[Update domain]
    B --> C[Write outbox]
    C --> D[Commit]
    D --> E[Relay publish]
    E --> F[Broker]
    F --> G[Consumer receives event]
    G --> H[Claim event ID in inbox]
    H --> I{Already processed?}
    I -- Yes --> J[Ack duplicate]
    I -- No --> K[Apply domain change]
    K --> L[Mark inbox processed]
    L --> M[Commit]
    M --> N[Ack message]
~~~

If the process stops before the consumer commits, both the inbox and domain changes roll back. If the process stops after commit yet before ACK, the broker redelivers; the consumer detects the duplicate and ACKs without repeating side effects.

## 11. Event Publication Registry in Spring Modulith

Spring Modulith's Event Publication Registry tracks publications of application events to listeners. With suitable persistence, the registry enables the application to detect incomplete publications and recover event delivery after listener failures or process restarts.

The registry does not guarantee by itself that all side effects execute only once. A listener can be invoked again when a publication is resubmitted or when completion has not yet been recorded. Therefore:

- Listeners must be idempotent when performing side effects.
- Keep event IDs stable across retries.
- Write to the inbox in the same transaction as domain updates.
- Do not call external APIs without idempotency or reconciliation mechanisms.
- Monitor incomplete publications and recurring errors.
- Distinguish a publication delivered to a listener from completed downstream business work.

When a listener runs after commit, the original business transaction has already completed. Changes inside the listener require their own appropriate transaction. When the inbox and domain updates share a transaction manager, the consumer commits them as one unit. If the listener fails, the listener transaction rolls back and the publication can be retried per policy.

## 12. Safe retries and error classification

Idempotency makes retries safer, yet does not mean every error should be retried indefinitely.

| Error type | Handling approach |
|---|---|
| Timeout or transient connection drop | Retry with exponential backoff and jitter |
| Rate limit or downstream overload | Slow down, honor `Retry-After` if provided, and retry within limits |
| Invalid payload | Quarantine or dead-letter; do not retry continuously |
| Unsupported schema version | Route to compatibility handling or investigation |
| Permanent business error | Record failure outcome and apply domain rules |
| Configuration or permission error | Alert and fix configuration before bulk retries |

A retry strategy should define maximum attempts, wait intervals, jitter, and dead-lettering. When replaying from a DLQ, preserve the original event ID or operation key. Generating a new key during replay can prevent the deduplication layer from recognizing the same business intent.

Unprocessable poison messages will clog queues if requeued continuously. Quarantine messages, record the reason, and provide a controlled replay procedure once the root cause is fixed.

## 13. Retention of idempotency records

Inbox records or idempotency keys must persist longer than the window during which the system may receive the same operation again.

Base retention on:

- Maximum retry windows at producer and broker.
- Message TTL and dead-letter queue retention.
- Window during which operators are allowed to replay.
- Client/API gateway retry windows.
- Audit requirements and business regulations.
- Potential replays from event archives or backups.

If inbox records are deleted too early, a replayed old message may execute side effects again. If stored indefinitely, deduplication tables grow without bound. You can partition by time, archive, or batch-prune, while ensuring every possible late copy remains covered within the calculated retention window.

For payments, refunds, invoices, or financial operations, protection windows may need to outlive ordinary message TTLs. Do not use a single retention period across all consumers when risk profiles differ.

## 14. Different payloads sharing the same idempotency key

If the same key appears with a different payload, never silently treat it as a valid duplicate. This may indicate caller misuse of keys, an event emission bug, or data tampering.

You can store a request hash or payload fingerprint:

- Same key, same fingerprint, `COMPLETED` status: return the stored result.
- Same key, same fingerprint, `IN_PROGRESS` status: return an in-progress status or retry instructions.
- Same key, different fingerprint: reject and log/audit.
- Same event ID with differing event type or aggregate ID: quarantine as an identity contract violation.

Do not store sensitive raw payloads solely for comparison. Hashing a canonicalized representation or key business fields may suffice depending on requirements. Canonicalization must be consistent regarding field ordering, timestamp formatting, currency representation, and null handling.

## 15. Idempotency and event ordering

Idempotency prevents duplicate effects of the same operation. It does not guarantee different events are processed in order.

For example, `OrderShipped` may arrive before `OrderConfirmed`. Both events carry different IDs, so the inbox permits processing both. Consumers still need per-aggregate sequences/versions or conditional state transitions to prevent order status from regressing.

Principles:

- Use event ID to deduplicate the same message.
- Use aggregate version or sequence to check ordering.
- Use a state machine to accept only valid state transitions.
- Handle early-arriving events via waiting inbox, retries, or reconciliation.
- Do not rely on timestamps alone as an ordering mechanism.
- Preserve idempotency keys across retries, redeliveries, and DLQ replays.

## 16. Testing idempotency

Tests must prove that delivering the same event multiple times triggers side effects only once.

Cases to verify:

1. Deliver the same event twice sequentially.
2. Deliver the same event concurrently from multiple consumer instances.
3. Process stops after domain update yet before ACK.
4. Transaction rolls back after claiming the inbox.
5. Broker redelivery after connection loss.
6. Two different event IDs sharing the same business operation key.
7. Same idempotency key with a different request payload.
8. Retry after the idempotency record has expired.
9. Replay message from DLQ.
10. Timeout on external API call when target-service outcome is unknown.
11. Out-of-order events or stale versions.
12. Consumer restart while an operation is `IN_PROGRESS`.

Verify business outcomes, inbox row counts, external service call counts, and final state. Simply checking that the listener throws no exception is insufficient.

Conceptual test example:

~~~java
@Test
void duplicateEventMustNotApplyProjectionTwice() {
    var event = orderConfirmedEvent();

    listener.on(event);
    listener.on(event);

    assertThat(projectionRepository.countFor(event.orderId()))
        .isEqualTo(1);
}
~~~

Real tests should run against a real database or suitable transactional test setup to verify unique constraints and rollbacks. A mock repository cannot prove database concurrency protection.

## 17. Observability and operations

Monitoring idempotency helps detect both normal retries and producer/consumer bugs.

| Metric | Meaning |
|---|---|
| Duplicate event count | Number of times a consumer received an already-processed event |
| Idempotency hit rate | Ratio of requests served with cached outcomes |
| Inbox insert conflict | Number of claims failing because the key already existed |
| In-progress age | Duration an operation has remained in processing state |
| Retry count/rate | Retry frequency by event type |
| Dead-letter count | Quarantined messages |
| External API duplicate response | Target service returning the result of an earlier operation |
| Inbox table size | Growth rate of deduplication data |
| Reconciliation mismatch | Count of operations needing reconciliation |

Logs should include `eventId`, partially masked `idempotencyKey` if needed, `consumerName`, `aggregateId`, `correlationId`, and claim outcome. Never log tokens, payment details, or sensitive payloads.

When duplicate rates spike abnormally, inspect publisher confirms, ACKs, timeouts, retry policies, and connections. Duplicates are not necessarily errors in an at-least-once system; what matters is that consumers handle them safely and rates stay within expectations.

## 18. Decision flowchart on event receipt

~~~mermaid
flowchart TD
    A[Consumer receives event] --> B[Validate event and key]
    B --> C[Claim event ID in inbox]
    C --> D{Claim succeeded?}
    D -- No --> E{Payload/key consistent?}
    E -- Yes --> F[Already processed: skip side effects and ack]
    E -- No --> G[Quarantine and alert]
    D -- Yes --> H[Check state/version]
    H --> I{Valid state transition?}
    I -- No --> J[Wait, reconcile, or quarantine]
    I -- Yes --> K[Apply domain update]
    K --> L[Mark status processed]
    L --> M[Commit transaction]
    M --> N[Ack message]
~~~

Claiming the inbox, updating domain state, and marking processed must share the same transaction. If any step fails before commit, the transaction rolls back so the message can be retried. If commit succeeds yet ACK fails, the redelivery follows the duplicate branch.

## 19. Implementation checklist

- [ ] Every event carries a stable event ID.
- [ ] Retryable operations have appropriate idempotency keys or business operation keys.
- [ ] Key uniqueness scope is clearly defined.
- [ ] Inbox has a database unique constraint.
- [ ] Key claim and domain update execute in the same transaction.
- [ ] No check-then-act without concurrency protection.
- [ ] Duplicates with the same key yet different payloads are detected.
- [ ] External side effects use target-service idempotency keys or reconciliation.
- [ ] Outbox is used when outgoing message intents must share a transaction.
- [ ] Consumer ACKs after protected work completes.
- [ ] Retries have backoff, jitter, limits, and dead-lettering.
- [ ] Inbox retention is long enough for retry and replay windows.
- [ ] Event ordering is protected separately via versions/sequences when needed.
- [ ] Tests cover sequential duplicates, concurrency, rollbacks, and crash windows.
- [ ] Metrics cover duplicates, retries, in-progress items, and reconciliation.

## 20. Principles for retrying without duplicate side effects

In a Spring Modulith system, the publication registry tracks application event delivery to listeners and supports recovering incomplete publications. Because listeners can be re-invoked, idempotency must be protected at the business layer using event IDs, inboxes, unique constraints, transactions, and proper state transitions.

For messages sent to brokers, combine an outbox on the publishing side with an inbox on the receiving side. For external side effects, use stable idempotency keys supported by the target service or add progress states and reconciliation. Retain deduplication records across the entire retry/replay window while testing failure windows and concurrent execution.

Safe retries do not require messages to be delivered strictly once. They require every repeated delivery to converge to the same business outcome, produce no extra side effects, and remain recoverable when a step fails.
