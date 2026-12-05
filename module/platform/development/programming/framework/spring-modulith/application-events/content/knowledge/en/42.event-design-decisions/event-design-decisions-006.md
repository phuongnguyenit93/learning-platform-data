# Choosing an Outbox

When a business operation updates a database and also needs to emit an event to a broker or another system, the application must solve a consistency problem: the source data and the intent to emit the event must be recorded together. If the database commits successfully while publishing fails, the system has new data that consumers do not know about. If publishing succeeds while the database rolls back, consumers may receive an event describing a change that was never committed.

A **transactional outbox** is one option for closing that gap. The application writes the business change and an outbox record within the same database transaction. After the transaction commits, a dispatcher or CDC pipeline reads the outbox and forwards the event to the broker. This article covers when to choose an outbox, how to design and operate it, and cases where Spring Modulith application events or the Event Publication Registry are already sufficient.

## 1. The dual-write problem

Suppose the Orders module creates an order and needs to send `OrderPlaced` to Kafka so Inventory and Payments can process it. A naive implementation often looks like this:

```java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = Order.place(command);
    orders.save(order);

    kafkaTemplate.send("orders", OrderPlaced.from(order));
    return order.id();
}
```

The database and Kafka are two independent resources. A database transaction does not automatically cover writing a message to Kafka. Either execution order has a failure window:

- **Database first, broker second:** the database commits, and the process crashes before sending the message. The order exists, but consumers never receive the event.
- **Broker first, database second:** the broker receives the message, and the database transaction rolls back. Consumers process an order that was never successfully created.

This is the dual-write problem. Adding `try/catch`, in-memory retries, or calling `send()` before/after `save()` does not eliminate the crash window between the two operations.

## 2. What does a transactional outbox solve?

An outbox persists the intent to emit an event inside the exact same database transaction containing the business change. Both operations commit or roll back together:

```mermaid
flowchart TD
    A[Orders transaction] --> B[Update order]
    A --> C[Insert outbox event]
    B --> D{Database commit}
    C --> D
    D -->|Commit| E[Dispatcher or CDC reads outbox]
    D -->|Rollback| F[Neither order update nor outbox row exists]
    E --> G[Publish to broker]
    G --> H[Consumer processes event]
```

If the transaction rolls back, neither the order nor the outbox row exists. If it commits, the outbox row is durably persisted and can be sent after a process restart. The dispatcher can retry until the broker acknowledges according to policy.

An outbox does not create a distributed transaction across the database and broker. It turns sending an event into durable, recoverable work. Because the publish outcome can be indeterminate on timeouts or if the process dies after the broker receives the message, dispatchers typically provide at-least-once delivery; consumers must still be idempotent.

## 3. When should you choose an outbox?

An outbox fits when emitting an event is a mandatory consequence of a data change and losing the event would corrupt or stall the business process.

Signs to consider an outbox:

- A committed transaction must produce an event for another module/service to continue processing.
- The system cannot tolerate a gap between database commit and publishing.
- The application must recover sending after restarts or broker outages.
- Multiple destinations exist and delivery status must be tracked per target.
- Events must be retained for replay, reconciliation, or investigation.
- Direct publishing has previously caused lost events, hard-to-control duplicates, or partial-success errors.

For example, when Payments confirms a payment, the database must persist the `AUTHORIZED` state alongside the intent to emit `PaymentAuthorized`. If only the state is saved and the event is lost, Orders may wait indefinitely; if the event is emitted while the payment transaction rolls back, Orders may transition the order into an invalid state. This is a scenario where an outbox usually adds clear value.

## 4. When is an outbox not needed yet?

An outbox adds tables, a dispatcher/CDC pipeline, retries, cleanup, and operations. Do not add one merely because the system has application events.

| Scenario | Usually appropriate choice |
|---|---|
| Communication between modules in the same JVM, no need to persist events across restarts | Simple application events |
| Need to track listener publications in Spring Modulith and recover incomplete listeners | Event Publication Registry with appropriate persistence |
| Secondary notifications that can be lost without violating invariants | After-commit listeners with a simple policy may suffice |
| Sending events to a broker where the event must commit with source data | Transactional outbox or CDC on an outbox |
| System already has a suitable CDC/change stream and events can be safely derived from data changes | CDC, if semantics and schemas are controlled |
| Synchronous work within the same transaction/database | Call application service/repository directly if module boundaries permit |

If an event is only used to refresh a rebuildable cache, a simpler mechanism may suffice. If the event serves as business evidence or triggers side effects that cannot be dropped, stronger durability is required.

## 5. Distinguish Application Event, Event Publication Registry, and Outbox

These three concepts are related but serve different purposes:

| Mechanism | Primary responsibility | Scope |
|---|---|---|
| Spring application event | Delivers events between publishers and listeners in the application context | Internal to the application |
| Event Publication Registry | Tracks publications to listeners managed by Spring Modulith; persistence implementations can store state for recovery | Lifecycle of listener publications |
| Transactional outbox | Stores the intent to send a message inside the source data transaction | Source database to broker/external systems |
| Broker | Transports and stores messages per broker semantics | Across processes/services |
| Inbox | Records processed events so consumers prevent duplicates | Consumer side |

The Event Publication Registry is not automatically a general-purpose transactional outbox for every broker destination. The registry tracks publications to listeners within Spring Modulith. An outbox typically manages messages to be dispatched to one or more external destinations. Depending on the architecture, both mechanisms can coexist, though two uncoordinated retry layers without clear ownership should be avoided.

If the application only needs internal listeners and the registry already meets recovery requirements, do not build a parallel custom outbox. If you must guarantee that broker dispatch intent commits alongside source data, establish an explicit outbox/CDC boundary.

## 6. Choosing a polling dispatcher vs. CDC

After an outbox row commits, there are two common ways to deliver the event to a broker.

| Approach | How it works | Advantages | Costs/limitations |
|---|---|---|---|
| Polling | A worker periodically queries unsent rows | Easy to understand, easy to implement, minimal extra infrastructure | Generates periodic queries, needs claiming/leasing and polling interval tuning |
| CDC | A tool reads the database transaction log/change stream and emits changes | Reduces polling queries, low latency in some setups | Requires connectors, log read permissions, schema/config management, and CDC operations |

Polling is usually a strong starting point for small-to-medium systems or when you want to keep dispatcher control inside the application. CDC fits high-volume workloads where the database provides solid log capture and the organization already has operational maturity with Debezium or an equivalent platform.

CDC does not eliminate the need for an outbox schema or consumer idempotency. CDC still needs to recognize row inserts, distinguish new events from delivery-status updates, manage offsets, and handle schema evolution. If a connector captures every update on the outbox table, avoid re-emitting messages when a dispatcher merely updates `published_at` or `status`.

## 7. Designing an outbox record

An outbox record should store enough information for the dispatcher to send the event without re-reading mutable domain state:

```sql
CREATE TABLE event_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT,
    event_type VARCHAR(160) NOT NULL,
    schema_version INTEGER NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL,
    payload JSON NOT NULL
);

CREATE INDEX idx_event_outbox_created
    ON event_outbox (created_at);
```

Key fields:

- `event_id`: stable identifier of the event across retries/replays.
- `aggregate_type`, `aggregate_id`: supports routing and tracing to the business source.
- `aggregate_version`: supports ordering or gap detection when needed.
- `event_type`: stable contract name, independent of arbitrary class names.
- `schema_version`: selects the appropriate reader/mapper.
- `occurred_at`: when the business occurrence happened.
- `created_at`: when the outbox row was written.
- `payload`: immutable snapshot sufficient for consumer processing.

`JSON`, UUID, and timestamp types must be adapted to your database engine. Do not store JPA entities or object graphs. Avoid putting tokens, passwords, or unnecessary personal data in payloads. If an event references large files, consider object storage with references, checksums, and appropriate retention.

## 8. Storing delivery state

A simple `published` column may suffice when there is a single destination and minimal requirements. When retries, concurrent claiming, or multiple destinations are needed, use a separate delivery table:

```sql
CREATE TABLE event_outbox_delivery (
    event_id UUID NOT NULL,
    destination VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    lease_owner VARCHAR(160),
    lease_until TIMESTAMP,
    published_at TIMESTAMP,
    last_error_code VARCHAR(120),
    PRIMARY KEY (event_id, destination),
    FOREIGN KEY (event_id) REFERENCES event_outbox(event_id)
);
```

Possible statuses include `PENDING`, `IN_FLIGHT`, `RETRY`, `PUBLISHED`, `FAILED`, and `SKIPPED` per policy. With dual publishing, each destination has its own delivery row so a destination that already succeeded is not re-sent merely because another destination failed.

You do not necessarily need every field shown in the example. The design must answer: which worker currently holds the row, when the lease expires, when the next attempt is due, which destinations have acknowledged, and what category of error occurred last.

## 9. Writing the outbox in the business transaction

The application service updates the aggregate and appends the outbox record in the same transaction:

```java
@Service
class OrderManagement {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final Clock clock;

    OrderManagement(
        OrderRepository orders,
        OutboxRepository outbox,
        Clock clock
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        var event = OrderPlaced.from(
            UUID.randomUUID(),
            order,
            clock.instant()
        );
        outbox.append(OutboxMessage.from(event));

        return order.id();
    }
}
```

`OutboxRepository` must share the same database and transaction manager as `OrderRepository`. If the two repositories write to different databases, atomicity is no longer guaranteed. The event ID is generated prior to appending and persisted immutably in the outbox.

You can simultaneously publish an internal application event for listeners within the same modular monolith. In that case, define which listeners are served by the application event and which are served by the broker to avoid executing the same side effect twice. Using an outbox does not require routing all internal communication through a broker.

## 10. Batch polling dispatcher

A dispatcher typically operates in three phases:

1. Claim a batch of deliveries that are `PENDING` or due for retry.
2. Send messages to the broker outside the claim transaction.
3. On confirmation, update delivery to `PUBLISHED`; on error, schedule a retry or transition to `FAILED`.

Do not hold database transactions and row locks while waiting on slow network calls. You can claim rows via a lease in a short transaction, commit the lease, send the messages, and then update statuses in a separate transaction.

Pseudo SQL to claim rows (exact syntax depends on the database):

```sql
SELECT event_id, destination
FROM event_outbox_delivery
WHERE status IN ('PENDING', 'RETRY')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
ORDER BY next_attempt_at, event_id
FOR UPDATE SKIP LOCKED;
```

`SKIP LOCKED` support varies across databases and versions. Workers must limit batch sizes, update `lease_owner`/`lease_until`, and commit the claim before sending. If a worker dies, the lease expires so another worker can take over.

## 11. Sending messages and handling indeterminate outcomes

After the broker confirms receipt, the dispatcher marks the delivery published. However, a crash window remains that sequential steps cannot completely eliminate:

1. The broker receives the message and sends confirmation.
2. The process terminates before updating the delivery row to `PUBLISHED`.
3. The lease expires, and another worker re-sends the same event.

Therefore, duplicates are an expected possibility. An outbox typically guarantees that committed intent is not lost and allows retries; it does not guarantee the broker receives only a single copy. Consumers need an Inbox/unique constraint or idempotency key to protect business effects.

`PUBLISHED` must have precise semantics. A Kafka producer ack or RabbitMQ publisher confirm proves only that the broker acknowledged publication per configuration; it does not prove the final consumer has completed business processing.

## 12. Retries and error classification

Not all errors should be retried the same way:

| Error | Action |
|---|---|
| Timeout/connection reset | Retry with exponential backoff and jitter |
| Broker temporarily unavailable | Keep delivery pending/retry and alert as backlog grows |
| Wrong authentication/ACL | Cap retries, alert, and fix configuration |
| Invalid payload/schema | Quarantine or mark `FAILED`; do not retry indefinitely |
| Destination does not exist | Fix topology or route configuration before replaying |
| Confirmation timeout, unknown outcome | Retry with the same event ID; consumer deduplicates |

Policies need a max attempt count or max elapsed time, `next_attempt_at`, error codes, and an intervention procedure. Exponential backoff with jitter prevents multiple workers from hammering the broker simultaneously right as it recovers.

Do not delete rows when retries are exhausted. Retain sufficient payload and metadata for investigation/replay; if payloads are sensitive, apply separate retention and access controls. Once the root cause is fixed, perform an audited replay keeping the original event ID intact.

## 13. Ordering per aggregate

Multi-worker outbox polling can cause events for the same aggregate to be dispatched out of order if workers claim concurrently or if one event retries longer than the next event.

If ordering is a business requirement:

- Attach `aggregate_id` and `aggregate_version` to the event.
- Claim per aggregate or only send the next version once the previous version has been confirmed.
- Use the aggregate ID as the Kafka key or appropriate routing key.
- Consumers verify sequences and detect stale events or gaps.
- Require ordering only within the necessary scope, typically a single aggregate.

Do not lock the entire outbox to enforce global ordering if the business only requires per-order/account ordering. Global ordering reduces parallelism and creates a bottleneck.

## 14. Outbox with multiple destinations

When the same event must go to both a legacy and a new broker, or to multiple integrated systems, do not use a single shared `published` column. Store delivery state per destination:

```mermaid
flowchart TD
    A[Business transaction] --> B[One canonical outbox event]
    B --> C[Delivery: legacy]
    B --> D[Delivery: new]
    C --> E[Legacy broker]
    D --> F[New broker]
    E --> G[Mark legacy published]
    F --> H[Mark new published]
```

If legacy succeeds and new fails, retry only new. Both paths keep the canonical event ID for reconciliation and deduplication. If wire contracts differ, the dispatcher/adapter maps from the canonical event to each schema without creating a new business event identity.

## 15. Polling vs. CDC in detail

### Polling dispatcher

Advantages include simple implementation, clear per-delivery state visibility, and no need to read database transaction logs. It fits when event volume is moderate, latencies of a few hundred milliseconds to a few seconds are acceptable, and the database can serve outbox queries.

Costs include periodic queries, indexes for pending states, lease/claim coordination, and cleanup. Polling too frequently loads the database; polling too infrequently increases delivery latency. Tune based on throughput, backlog, and SLAs.

### CDC connector

CDC reads the database transaction log and emits committed changes. With Debezium, an outbox event router can transform outbox rows into messages. This reduces polling queries and leverages the transaction log, but requires operating connectors, offsets, schema history, permissions, and monitoring.

CDC must distinguish event inserts from delivery-status updates. An outbox status update should not accidentally re-emit the same event. Typically, an append-only event table is designed specifically for CDC, while delivery state is managed by the connector or another table depending on architecture.

CDC does not eliminate duplicates. A connector can replay events after restarts or offset recovery; consumers still require idempotency.

## 16. Outbox in a Spring Modulith application

Spring Modulith provides application events and the Event Publication Registry to track publications to listeners. When an application only communicates across modules within the same process, a registry with suitable persistence may be enough.

When events must be sent to an external broker and dispatch intent must commit with source data, you can add a transactional outbox at the integration boundary. The business module still emits a clear event contract; the application service or adapter writes an outbox row in the source transaction; the dispatcher forwards the row to the broker.

An illustrative layout:

```text
orders/
├── api/
├── events/
│   └── OrderPlaced.java
├── application/
│   └── PlaceOrder.java
└── persistence/
    ├── OrderRepository.java
    └── OutboxRepository.java

integration/
├── outbox/
│   ├── OutboxDispatcher.java
│   └── OutboxDeliveryRepository.java
└── kafka/
    └── OrderKafkaPublisher.java
```

This is a reference layout, not a mandatory structure. Ensure the transaction writing domain state and outbox records shares the same datasource/transaction manager. Do not let the Orders module depend on `KafkaTemplate`, topics, or schema registry details.

## 17. Should you use the Event Publication Registry instead of an outbox?

Be precise about what needs to be guaranteed:

- If you need to track whether a Spring Modulith listener has completed and recover incomplete publications, the Event Publication Registry is purpose-built for that.
- If you need to record broker-dispatch intent in the same business database transaction, a transactional outbox is the right pattern.
- If events are externalized via Spring Modulith integrations, inspect how the integration uses the registry, persistence, and retries in your exact version; do not infer behavior from annotation names alone.
- If the registry already provides sufficient persistence/recovery for a specific use case, avoid adding an outbox merely to duplicate state.

The two mechanisms can complement each other, provided there is a single authoritative state source per step. For example, the registry tracks internal listeners; the outbox tracks delivery to Kafka. If both retry the same dispatch without coordination, the system can suffer retry amplification and make it unclear which message was sent.

## 18. Consumer-side idempotency

Consumers should store processed event IDs in an Inbox within the same transaction as business state:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(160) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When an event arrives:

1. Attempt to insert `(consumer_name, event_id)`.
2. If the key already exists, treat it as an already-processed duplicate.
3. If the insert succeeds, apply the business change.
4. Commit the Inbox and business state together.

Do not perform `exists` followed by `save` without a unique constraint; two concurrent workers could both observe that the event does not exist yet. If the consumer calls a payment gateway, email service, or external API, maintain a stable idempotency key at the target system or operation state/reconciliation, because database transactions cannot roll back external side effects.

## 19. Cleanup and retention

Outbox data is operational data, yet should not be kept indefinitely without an archival purpose. Define:

- Delete events only after every mandatory destination is `PUBLISHED` or resolved per policy.
- Retain data long enough for replay, reconciliation, and investigation.
- Archive payloads if long-term audit/replay is required.
- Partition by time if the table grows rapidly.
- Delete in small batches to avoid long locks and oversized transactions.
- Preserve necessary error metadata before removing delivery rows.
- Do not delete unresolved `FAILED` rows merely to shrink backlog counts.

Outbox and consumer Inbox retention must align with broker retention, DLQ retention, retry windows, and replay capabilities. If the Inbox is purged earlier than the window in which an event can be replayed, business effects can repeat.

## 20. Security and data in payloads

The outbox usually resides in the business database and may be accessible to DBAs, backups, CDC connectors, and dispatchers. Payloads must follow the same data protection principles as message brokers:

- Store only fields consumers need.
- Never store passwords, tokens, credentials, or secrets.
- Encrypt databases/backups and secure CDC/broker connections.
- Restrict outbox read permissions; dispatchers need only the required privileges.
- Mask or tokenize personal data whenever possible.
- Never dump full payloads into logs when publishing fails.
- Enforce retention and deletion policies suited to the stored data.

Event contracts should remain stable and lean. If a consumer needs sensitive data, consider passing a reference to an authorized API rather than replicating sensitive data across multiple brokers and outboxes.

## 21. Outbox observability

An outbox is only useful if operations can spot backlogs and stuck deliveries. Metrics to monitor:

- Counts of `PENDING`, `IN_FLIGHT`, `RETRY`, and `FAILED` rows.
- Age of the oldest pending row.
- Publish latency from `created_at` to `published_at`.
- Attempt counts and errors by destination/event type.
- Expired leases or failed worker claims.
- Dispatcher throughput and batch utilization.
- Count of duplicates deduplicated by consumers.
- Consumer lag and DLQ size on the broker.
- Count of quarantined events or items needing intervention.

Logs/traces should carry `eventId`, `aggregateId`, `aggregateVersion`, destination, attempt, and correlation ID. Do not use unique IDs as high-cardinality metric labels; keep them in logs/traces. Set alerts on backlog age and SLAs rather than raw row counts alone.

## 22. Testing the outbox

Tests must prove atomicity, delivery, duplicate handling, and recovery:

| Scenario | Expected outcome to verify |
|---|---|
| Business transaction commits | Domain row and outbox row both exist |
| Business transaction rolls back | Neither domain update nor outbox row exists |
| Dispatcher publishes successfully | Delivery transitions to confirmed status |
| Broker unavailable | Delivery remains pending/retry without losing the event |
| Broker receives message but confirm is lost | Can resend with the same event ID; consumer does not repeat side effects |
| Process terminates after broker confirm | Recovery resumes and safely tolerates duplicates |
| Two workers claim concurrently | No rows lost; leasing/locking works accurately |
| One destination fails | Other already-succeeded destinations are not needlessly retried |
| Malformed event schema | Quarantined/failed per policy |
| Ordering | Aggregate versions are sent/applied according to rules |
| Cleanup | Does not purge pending events or events within the replay window |

Use integration tests with the target database engine to verify transactions, unique constraints, `SKIP LOCKED`, or locking semantics. Use Testcontainers for the broker when verifying serializers, routing, confirms, and consumers. Mock publishers are suitable only for testing orchestration decisions, not proving the broker receives messages.

## 23. Example atomicity test

A critical test forces an error after the application service saves both the order and the outbox, then verifies that both roll back:

```java
@Test
void rollsBackOrderAndOutboxTogether() {
    assertThatThrownBy(() -> transactionTemplate.execute(status -> {
        orderManagement.placeOrder(command);
        throw new ForcedRollbackException();
    })).isInstanceOf(ForcedRollbackException.class);

    assertThat(orders.existsById(command.orderId())).isFalse();
    assertThat(outbox.existsByEventId(command.eventId())).isFalse();
}
```

This is illustrative pseudocode. Real tests must adapt event ID generation, transaction propagation, and repository APIs. What must be proven is that both operations share the same transaction manager/datasource and do not leave half-completed results.

## 24. Decision matrix

| Question | If the answer is Yes | Recommended direction |
|---|---|---|
| Event serves only internal listeners? | No external broker needed | Application event; add Publication Registry if recovery is needed |
| Listener publications need tracking/recovery? | Spring Modulith-managed listeners exist | Event Publication Registry persistence |
| Event must go to a broker and cannot be lost after DB commit? | Atomic intent required | Transactional outbox or CDC on outbox |
| System already has a CDC platform and team can operate it? | Yes | Consider CDC instead of a polling dispatcher |
| Moderate throughput, minimal extra infrastructure desired? | Yes | Polling dispatcher |
| Same event must go to multiple destinations? | Yes | Per-destination outbox delivery state |
| Side effects might run again? | Duplicates possible | Consumer Inbox/idempotency mandatory |
| Event is merely a rebuildable cache hint? | Losing the event breaks no invariants | An outbox may not be necessary |

## 25. Mistakes when applying an outbox

- **Assuming an outbox gives exactly-once:** dispatchers can still resend after indeterminate outcomes.
- **Wrapping network publishing in the DB transaction:** holds locks/connections too long and still leaves failure windows.
- **A single `published` column for multiple destinations:** cannot recover partial successes accurately.
- **No lease/claim mechanism:** multiple workers can process the same row or contend over data.
- **Infinite retries:** backlogs and broker load grow unchecked.
- **No consumer-side idempotency:** duplicates trigger repeated side effects.
- **CDC emitting delivery-status updates:** can cause loops or re-publish events.
- **Premature cleanup:** loses replay/reconciliation capability or deletes unsent events.
- **Payloads containing large entities:** increases storage, coupling, and data exposure risk.
- **Using an outbox for every application event:** adds complexity without proportional value.

## 26. Steps to introduce an outbox

1. Identify which events are mandatory consequences of business transactions.
2. Identify the module owning the source data and the transaction manager.
3. Design a small event contract with event ID, type, and schema version.
4. Create the outbox schema and per-destination delivery state.
5. Write domain state and outbox rows in the same transaction.
6. Choose polling or CDC based on throughput, latency, and operational readiness.
7. Design claiming/leasing, retries, failure classification, and cleanup.
8. Ensure idempotent consumers and ordering policies when required.
9. Add metrics, alerts, replay tooling, and runbooks.
10. Test rollbacks, broker outages, confirmation timeouts, restarts, and duplicates.

## 27. Outbox selection checklist

- [ ] Is emitting the event a mandatory consequence of the business transaction?
- [ ] Would losing the event after commit corrupt or stall the business process?
- [ ] Do current application events/Publication Registry already satisfy durability/recovery?
- [ ] Does the outbox row share the same datasource and transaction manager as source data?
- [ ] Are event ID and payload generated once and kept stable across retries?
- [ ] Does the schema include event type, version, aggregate ID/version, and required timestamps?
- [ ] Is delivery state tracked independently per destination when needed?
- [ ] Does the dispatcher use safe claiming/leasing without holding DB locks across network waits?
- [ ] Do retries have backoff, limits, and quarantine/manual recovery?
- [ ] Do consumers have an Inbox/idempotency and unique constraints?
- [ ] Is ordering guaranteed within the aggregate scope if the business requires it?
- [ ] Does cleanup/retention avoid deleting pending events or events needed for replay?
- [ ] Do payloads and access controls meet security requirements?
- [ ] Are metrics, alerts, reconciliation, and runbooks in place?
- [ ] Do integration tests prove atomicity, duplicate safety, and recovery?

Choose an outbox when the application must ensure that the intent to emit an event commits alongside source data changes and can recover delivery after failures. With Spring Modulith, application events and the Event Publication Registry are often sufficient for internal module-to-module communication; a transactional outbox fits when events must reach a broker or multiple destinations with explicit durability. Choose polling or CDC according to scale and operational capability, then pair delivery state, bounded retries, consumer idempotency, and observability to keep the system reliable without adding needless complexity.
