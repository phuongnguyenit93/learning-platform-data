# Deduplication store

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate using business events with explicit contracts. When a listener processes an event, the same event may be delivered multiple times due to retries, broker redelivery, application restarts, or lost acknowledgements. If every delivery produces a new side effect, the system could reserve inventory twice, record duplicate payments, or send multiple identical notifications.

A **deduplication store** is a persistent store that records identifiers of messages a consumer has already received or processed. The consumer uses this store to distinguish whether the current delivery is the first occurrence or a copy of a previously seen event. The store works effectively only when event identifiers are stable, the deduplication scope is properly defined, and marker recording is atomically coordinated with the business effects being protected.

Deduplication is one part of idempotency design. It detects when the same message is redelivered; idempotency ensures repeated processing does not produce a different business outcome. The two concepts are related but do not replace each other: a consumer may still need to be idempotent even without a deduplication store, and a store can record messages yet fail to prevent external side effects if transactions are misdesigned.

## 1. Why are events delivered multiple times?

In an event-driven system, producers and consumers do not share a single transaction. A producer may send a message successfully yet lose the confirmation response. A consumer may finish processing and then crash before sending an ACK. The broker does not know whether the business effect occurred, so it may redeliver the message.

Common scenarios:

- The consumer processes successfully, but the connection drops before the acknowledgement reaches the broker.
- The listener throws an exception and the retry mechanism resends the message.
- The broker redelivers unacknowledged messages when a channel or consumer closes.
- An outbox dispatcher sends a message, the broker receives it, and the process stops before marking the outbox record completed.
- The Event Publication Registry recovers an incomplete publication.
- Operators replay messages from a dead-letter queue or an archive.
- A producer resends the same event because it did not receive a clear publish outcome.

Therefore, delivery is typically designed around **at-least-once** semantics: a message may be delivered one or more times until completed according to policy. Consumers must treat duplicate deliveries as normal system behavior rather than a rare edge case to ignore.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Consumer database
    P->>B: Publish event E-42
    B->>C: Deliver E-42
    C->>DB: Commit business effect
    Note over C,B: ACK lost before broker receives it
    B->>C: Redeliver E-42
    C->>DB: Query deduplication store
    DB-->>C: E-42 already completed
    C-->>B: ACK duplicate
~~~

In this example, the second delivery does not re-execute the business effect. The consumer queries the store, sees the event is already completed, and ACKs the duplicate so the broker can release the message.

## 2. How do deduplication and idempotency differ?

Deduplication answers the question: "Has this message already been processed or recorded by this consumer?" Idempotency answers the question: "If the same request is executed again, does the business outcome change again?"

| Mechanism | Responsibility | Example |
|---|---|---|
| Deduplication store | Identify the same message by ID and consumer scope | `eventId` already present in inbox |
| Idempotent handler | Ensure repeated business effects are not duplicated | Capturing the same payment reference does not charge twice |
| Unique constraint | Block duplicate records at storage level | One reservation per `commandId` |
| External API idempotency key | Help the target system recognize the same request | Resending a refund request with the same key |

A deduplication store can skip the second delivery of the same `eventId`. However, if the producer generates a new `eventId` for the same business intent, the store will not recognize it as a duplicate. Conversely, a handler can use a business key or unique constraint to guard side effects even when two events with different IDs request the same business action.

Use both layers when needed: message identity to filter delivery duplicates, and business invariants to prevent duplicate side effects under domain rules.

## 3. Defining event identity and deduplication scope

An event needs a stable ID generated once when the event is formed and preserved across retries, redeliveries, or replays of that same message. Never generate a new `eventId` on each resend.

The store must define the uniqueness scope. Using `eventId` alone as the key may be insufficient if different producers can generate the same ID. A common key consists of:

- `consumerName`: name of the handler or subscription responsible for processing;
- `eventSource`: origin of the event, if IDs are only unique per producer;
- `eventId`: message identifier assigned by the producer.

The key can be extended with tenant or subscription when tenants have separate identifier namespaces. Do not include `eventType` in the key if a single `eventId` must always represent one unique message; `eventType` is better suited for metadata validation and diagnostics.

For example, the same event may be handled independently by two consumers. Consumer **inventory-projection** needs a separate deduplication record from consumer **notification-sender**. If the store keys strictly by `eventId` globally, the first consumer could cause the second consumer to skip the event erroneously.

An illustrative schema:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(160) NOT NULL,
    event_source VARCHAR(240) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    event_type VARCHAR(240) NOT NULL,
    payload_hash VARCHAR(128),
    received_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP,
    status VARCHAR(32) NOT NULL,
    PRIMARY KEY (consumer_name, event_source, event_id)
);
~~~

The primary key expresses that an event is recorded only once within the scope of one consumer and one source. **payload_hash** can be used to detect cases where a producer reuses the same ID with different content. Never use a hash as the unique identifier instead of `eventId`, because two identical payloads can still represent two valid business events occurring at different times.

## 4. Choosing keys based on the event contract

If the application uses CloudEvents, the **source** and **id** pair is a natural identifier for recognizing an event. If an internal contract guarantees `eventId` uniqueness system-wide, a single `eventId` combined with `consumerName` may be used. What matters is that producer and consumer agree on the uniqueness scope.

Document in the contract:

- Who generates `eventId` and at what moment.
- Whether the ID is unique system-wide, per producer, or per tenant.
- Whether retries preserve the ID.
- Whether replays preserve the original ID or create a new event.
- Which consumers maintain separate deduplication scopes.
- How long the store retains processed markers.

Do not use `aggregateId` as event identity. A single aggregate can emit many events over its lifecycle. If `orderId` is used as the deduplication key, `OrderPlaced` could cause `OrderShipped` or `OrderCancelled` to be misclassified as duplicates. `aggregateId` is a business correlation key; `eventId` is the identifier of a specific occurrence.

If events carry a per-aggregate sequence/version, it can also be stored to detect stale or out-of-order events. Sequence serves ordering and progression checks; it does not replace `eventId` because a consumer can receive multiple event types under the same sequence policy.

## 5. Recording the inbox and business effect in the same transaction

For handlers that only modify data within a single database, the safest approach is recording the event marker and business changes in the same transaction. Both operations must commit together or roll back together.

Processing flow:

1. The consumer receives the event and validates the envelope.
2. Inside the transaction, attempt to insert the consumer/source/`eventId` key into the inbox.
3. If the insert succeeds, this is the first processing attempt; execute the business changes.
4. Mark the inbox record completed in the same transaction.
5. Commit the transaction, and only then let the listener ACK according to container semantics.
6. If the insert fails because the key already exists, check the status and handle the duplicate per policy.

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Start transaction"]
    B --> C["Insert inbox key"]
    C --> D{"Insert succeeded?"}
    D -->|No| E["Already exists: check status"]
    E --> F["Skip side effect"]
    F --> G["ACK duplicate"]
    D -->|Yes| H["Perform business update"]
    H --> I["Mark inbox COMPLETED"]
    I --> J["Commit"]
    J --> K["ACK message"]
~~~

If the transaction rolls back, both the inbox row and business changes roll back. The next delivery can retry from scratch. If the transaction commits but the ACK is lost, the next delivery finds the inbox already completed and skips the side effect.

Never mark an event as `COMPLETED` before updating business state. If the store commits the processed marker while the business effect fails, redeliveries will be skipped and the data will never be updated. Conversely, if the business effect commits first and the inbox is written in a separate transaction, a crash in between can duplicate the side effect.

## 6. Implementing concurrency-safe insert-if-absent

Two consumer instances may receive the same event almost simultaneously. Both read the store, find no record, and proceed to process it. A `SELECT`-then-`INSERT` pattern cannot prevent race conditions without proper locking or constraints.

Use a unique constraint as the final guard. The repository should provide an atomic insert-if-absent operation based on the database engine's syntax. PostgreSQL example:

~~~sql
INSERT INTO consumer_inbox (
    consumer_name,
    event_source,
    event_id,
    event_type,
    received_at,
    status
)
VALUES (
    :consumer_name,
    :event_source,
    :event_id,
    :event_type,
    CURRENT_TIMESTAMP,
    'PROCESSING'
)
ON CONFLICT (consumer_name, event_source, event_id) DO NOTHING
RETURNING event_id;
~~~

If the statement returns `eventId`, the current transaction has claimed processing rights. If no row is returned, the key already exists. The consumer must read the existing state and determine whether the duplicate is already completed, still processing, or needs recovery.

**ON CONFLICT** syntax is PostgreSQL-specific. For other database engines, use an equivalent insert-if-absent mechanism or handle unique constraint errors without unintentionally marking the transaction rollback-only. Never rely solely on Java-layer checks because multiple instances can still execute concurrently.

For an event involving only local database work, the transaction inserting the inbox row, updating business data, and marking completion can be kept very short. Avoid holding database locks while calling external APIs or waiting on a broker.

## 7. Handler example with Spring

A Spring Modulith listener can forward the event to an application service that runs inside a transaction:

~~~java
@Component
class InventoryEventListener {

    private final InventoryEventHandler handler;

    InventoryEventListener(InventoryEventHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        handler.handle(event);
    }
}
~~~

Service handling deduplication and inventory changes:

~~~java
@Service
class InventoryEventHandler {

    private final InboxRepository inbox;
    private final InventoryRepository inventory;

    InventoryEventHandler(
            InboxRepository inbox,
            InventoryRepository inventory) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void handle(OrderConfirmed event) {
        boolean firstDelivery = inbox.tryInsert(
            "inventory-handler",
            event.source(),
            event.eventId(),
            "OrderConfirmed"
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserve(
            event.orderId(),
            event.items()
        );

        inbox.markCompleted(
            "inventory-handler",
            event.source(),
            event.eventId()
        );
    }
}
~~~

**tryInsert** must be implemented using an insert-if-absent operation backed by a unique constraint; do not implement it as an `exists`-then-`save` pair lacking concurrency protection. Both the `inbox` and `inventory` repositories must participate in the same transaction manager to guarantee atomicity.

This example assumes the event is handled via a local transaction and `reserve` performs no side effects outside the database. If the listener runs asynchronously, the transaction must begin on the application service invoked through a Spring proxy; avoid self-invocation that bypasses `@Transactional`. Actual listener and transaction configuration should match the Spring Modulith version in use.

## 8. Do you need a PROCESSING status or just a COMPLETED marker?

For short processing where all side effects live inside the same database transaction, you can simply store a single inbox record as part of the successful processing transaction. Inserting the record, applying business changes, and marking completion all commit together. When the transaction rolls back, no processed marker remains.

For long-running work or when separating claiming from execution, the store can manage statuses:

| Status | Meaning |
|---|---|
| PROCESSING | A worker has claimed the event and is currently processing it |
| COMPLETED | Business effects have completed |
| RETRYABLE_FAILURE | Processing failed due to a recoverable cause |
| REQUIRES_REVIEW | Requires investigation or manual intervention |
| ABANDONED | Previous claim lease expired and another worker should take over |

In a claim-based model, add **owner_token**, **lease_until**, **attempt_count**, and **last_error**. A worker may mark completion only while it still holds a valid claim. Leases enable recovery when a worker dies, though renewal control and fencing/versioning are required so an old worker cannot overwrite a new worker's result after lease expiration.

Never leave a `PROCESSING` status permanently if processes can crash. A `PROCESSING` record must have an explicit lease or recovery mechanism. Otherwise, duplicate deliveries may be skipped forever even though the original task never completed.

## 9. Side effects outside the database

Database deduplication cannot automatically form an atomic transaction with an external API, email server, or payment system. For example, a consumer calls a payment gateway, the gateway charges the card, and the response times out. If the consumer has not marked the inbox `COMPLETED`, the message may be redelivered and the charge request may repeat.

Do not solve this by holding a database transaction open while calling an external API. Instead, coordinate the mechanisms:

1. Inside the transaction, claim the event and write the outgoing command to an outbox.
2. Commit inbox, business state, and outbox together.
3. A dispatcher sends the command externally after commit.
4. Pass a stable `commandId` or idempotency key to the target API.
5. Persist the response result and command status.
6. If the outcome is unknown, query status using the same idempotency key before attempting a new action.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as Database
    participant O as Outbox dispatcher
    participant X as External API
    C->>DB: Inbox + business state + outbox
    DB-->>C: Commit
    O->>DB: Claim command
    O->>X: Request with idempotency key
    X-->>O: Result or timeout
    O->>DB: Save result / status
~~~

If the target API does not support idempotency keys, design operation states and reconciliation. When a timeout occurs, never assume the API did not execute merely because the consumer received no response. Query by business reference or reconcile with the target system before resending.

## 10. Deduplication store and the Event Publication Registry

Spring Modulith's Event Publication Registry and a consumer deduplication store serve different purposes.

The Event Publication Registry tracks publications of application events to transactional listeners. It helps determine whether a publication is completed or still incomplete and supports recovery according to persistence configuration. The registry focuses on the event delivery lifecycle inside the application.

The deduplication store lives on the consumer side. It records that an event has been processed by a consumer to prevent duplicate side effects when the event is redelivered. The store is typically keyed by consumer and event identity and committed together with the business data mutated by the handler.

Both mechanisms can coexist:

- The registry tells the application whether a listener publication still needs processing.
- The inbox lets the listener recognize an event already processed in a prior delivery.
- A listener may receive the same event after a publication is resubmitted; the inbox ensures the redelivery does not execute side effects a second time.
- A completed publication does not prove by itself that external side effects outside the database succeeded properly; handlers still need idempotency.

Do not use the registry in place of an inbox if consumers need business-level side-effect protection. Likewise, do not treat an inbox as a replacement for the publication registry when the application needs to track incomplete publications.

## 11. Retention and how long to keep deduplication markers

A deduplication store must retain markers long enough to cover every possible redelivery window. If records are deleted too early, an old message from a retry queue, dead-letter queue, or replay may be processed again as if new.

Retention duration should account for:

- Message retention of the broker or event log.
- Maximum retry duration and backoff schedule.
- How long messages may stay in a dead-letter queue.
- Window during which operators are permitted to replay events.
- Maximum consumer lag and outage recovery time.
- Business audit or regulatory retention requirements.

For events with financial impact or critical resource creation, a short TTL alone may not suffice. You may need long-term idempotency key retention or a business ledger/unique constraint to prevent duplicate side effects even after inbox rows are pruned.

Data cleanup should run in bounded batches, emit metrics, and be resumable after errors. Do not delete `PROCESSING` or `RETRYABLE_FAILURE` records purely due to age; inspect leases and actual state first. `COMPLETED` records can be archived or purged once past retention and no valid replay path remains.

## 12. Replays, backfills, and rebuilding projections

Intentional replays differ from unintended redeliveries. When rebuilding a read model, you may need to reprocess the entire event history. If you reuse the same `consumerName` and event identity, the deduplication store will skip all previously processed events.

One strategy is creating a new consumer identity/version, such as **order-summary-v2**, with its own deduplication namespace. The new consumer builds the projection from scratch in a separate namespace or table, and read traffic switches over once data is verified. This preserves the deduplication markers of the currently serving consumer.

If you need to rerun an event to repair data, establish a controlled replay procedure: identify the event, reason, target consumer, side-effect scope, and how to avoid resending emails, charging cards, or re-reserving inventory. Never delete inbox rows arbitrarily to force reprocessing. For business operations with non-repeatable side effects, create a new corrective command with its own business key and audit trail instead of replaying the original event directly.

Replays must preserve provenance. Logs and audits should distinguish original delivery, broker redelivery, operator replay, and projection rebuild. You may add a replay batch ID or processing generation to operational metadata; do not alter the original `eventId` if it still represents the same event.

## 13. Handling the same eventId with a different payload

If a producer reuses an `eventId` for a different payload, the consumer must not silently treat it as a valid duplicate. This is a contract violation or emission bug that can cause data loss.

You can store a payload hash alongside the inbox record. When encountering an existing key:

- Matching hash: likely a valid duplicate delivery of the same payload.
- Differing hash: record an identity collision or producer contract violation; quarantine the message and alert.

Compute the hash over a stable representation or canonicalized contract fields. Do not compare raw JSON strings if serializers can alter property order or whitespace. If a canonical representation is needed, specify the canonicalization algorithm and version explicitly.

Do not store full sensitive payloads in the store purely for comparison. Store the hash, `eventType`, `schemaVersion`, and metadata needed for investigation; restrict access permissions and retention.

## 14. Ordering and deduplication

Deduplication does not guarantee events are processed in order. A consumer may receive event `E2` before `E1`; the store recognizes both as new messages because their `eventId` values differ. If business logic depends on order, add per-aggregate sequence/version fields and application rules.

For example, an `Order` at version 10 emits `OrderAddressChanged` and at version 11 emits `OrderShipped`. If the consumer receives version 11 first, it might update the projection and then apply version 10, reverting state backward. Consumers should check version, buffer early events, or apply only newer state depending on event semantics.

Useful fields include:

- `aggregateId`: the related business entity;
- `aggregateVersion`: version resulting from the event;
- `eventId`: unique identifier of the event;
- `occurredAt`: business occurrence timestamp;
- `correlationId`: workflow link.

If events are deltas requiring sequential application, store the processed sequence and apply the next event only when the version matches. If events are state snapshots, older versions can be ignored under explicit rules. Do not rely on timestamps alone as total order when clock skew or multiple producers exist.

## 15. Observing and operating a deduplication store

A deduplication store needs telemetry to distinguish normal duplicates, identity errors, and processing backlogs.

Metrics should include:

- Total events received per consumer and `eventType`.
- Successful inbox inserts.
- Duplicates skipped.
- Identity collisions caused by same ID with differing payloads.
- `PROCESSING` records past their lease.
- Retryable failures and manual reviews.
- Age of the oldest incomplete record.
- Event processing duration and inbox storage latency.
- Records archived/purged.

Do not use `eventId`, `orderId`, or `customerId` as metric tags due to high cardinality. Record those identifiers in structured logs and traces. Logs should include `consumerName`, `eventSource`, `eventId`, `eventType`, outcome, attempt, and `correlationId`; avoid logging payloads or secrets.

A dashboard can display duplicate rate by consumer, expired claims, identity collisions, and backlog age. A sudden spike in duplicates may indicate broker redeliveries, lost ACKs, aggressive retry policies, or frequent consumer restarts. Duplicates by themselves are not necessarily errors; identity collisions or duplicated side effects require immediate investigation.

## 16. Testing a deduplication store

Tests must verify both the store and the business effect. Merely asserting that the repository returns "already exists" does not prove two deliveries cannot produce duplicate side effects.

Required scenarios:

1. **First delivery:** a new event is inserted into the inbox and the business effect commits.
2. **Duplicate delivery:** the same consumer/source/`eventId` does not re-execute the business effect.
3. **Different consumer:** the same event is processed independently by two distinct consumers.
4. **Concurrent duplicate:** two instances receive the same event simultaneously, yet only one transaction applies the business effect.
5. **Rollback:** if the business update fails, the inbox claim also rolls back so a retry can reprocess.
6. **Crash after commit before ACK:** broker redelivery does not repeat the side effect.
7. **Retryable failure:** the event can be retried per policy without being marked completed prematurely.
8. **Expired lease:** a worker dies while `PROCESSING` and another worker can safely take over.
9. **Payload mismatch:** same event identity with a different payload is quarantined and alerted.
10. **Retention:** records are not deleted before the retry/replay horizon ends.
11. **Replay:** a consumer rebuild uses a separate identity/version and does not trigger unintended side effects.
12. **External side effect:** an external API receives the same idempotency key across attempts or is reconciled before resending.
13. **Ordering:** an older event does not regress aggregate state.
14. **Multi-tenant:** the same `eventId` across two independent sources or tenants is not erroneously deduplicated when the contract permits it.

In Spring Modulith, test listeners and transactions under realistic configurations, including resubmitted publications. Concurrency tests should use a real database or suitable integration environment to verify unique constraints and transaction isolation. Mocking a single repository does not prove behavior when two consumers run concurrently.

## 17. Checklist for implementing a deduplication store

When adding deduplication for a consumer, follow this order:

1. Identify the side effects to protect and the module owning the data.
2. Finalize event identity: source, `eventId`, consumer scope, and tenant if applicable.
3. Create the inbox table with a unique constraint on the identity key.
4. Implement atomic insert-if-absent rather than relying solely on `exists`-then-`save`.
5. For local database processing, write the inbox and business changes in the same transaction.
6. For long-running work or external APIs, use claim/lease, outbox, and target-system idempotency keys.
7. Define retry policies, poison messages, manual review, and `PROCESSING` recovery.
8. Set retention based on retry horizons, broker retention, and replay policies.
9. Separate consumer identity/version when rebuilding projections or running intentional replays.
10. Add metrics, logs, alerts, and reconciliation procedures.
11. Test duplicates, concurrency, rollbacks, crashes, retention, replays, and side effects.

A deduplication store enables a consumer to recognize when an event has already been processed within its scope. When event identity is stable, store keys reflect the proper consumer scope, and the inbox and business effects commit atomically, duplicate deliveries can be safely acknowledged without repeating side effects. For operations extending beyond the database, combine outboxes, idempotency keys, and reconciliation to protect the entire workflow. This is the foundation for keeping Spring Modulith application events reliable across retries, redeliveries, restarts, and replays.
