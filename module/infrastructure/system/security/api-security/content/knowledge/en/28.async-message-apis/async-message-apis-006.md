# Ordering, Replay, and Idempotent Consumers

Asynchronous APIs typically accept a request, write a message to a broker, and process it in another worker or service. This decouples load and reduces response latency, but introduces challenges less common in synchronous request/response flows: messages can arrive late, out of order, or multiple times; consumers can crash mid-processing; or an operator may replay historical data to recover a system. If a consumer processes the same message repeatedly or applies an older event after a newer one, business data can become corrupted, payments can be duplicated, or resource state can revert backward.

**Ordering, replay, and idempotent consumers** are three interconnected aspects of reliable message processing. Ordering defines which sequence invariants must be preserved; replay is the controlled re-delivery of messages for recovery or reprocessing; and idempotent consumers ensure that redelivered or replayed messages do not cause unintended duplicate side effects.

Within `SECURITY_API_SECURITY`, a message must be treated as untrusted input until producer identity, integrity, schema, tenant, and action authorization are verified. Idempotency does not replace authorization; a validly signed event may already be expired under business rules or no longer permitted. Every consumer must validate source, scope, and state before modifying data.

## 1. Why Can Messages Arrive Late, Duplicated, or Out of Order?

Brokers and consumers typically prioritize fault tolerance and throughput. When retries, multiple partitions, multiple workers, or flaky networks are involved, the order observed at a consumer may differ from the order emitted by producers.

Common causes:

- A producer sends a message, misses the ACK due to a timeout, and resends even though the broker already stored the first copy.
- The broker redelivers a message when a consumer finishes processing but crashes before ACKing/committing the offset.
- Multiple consumers concurrently process messages belonging to the same aggregate.
- A message goes to a retry queue or dead-letter queue and returns after newer messages.
- Consumers process messages in parallel and finish in a different order than received.
- Network partitions, broker failovers, or rebalances alter delivery timing.
- An operator replays older events to recover data or fix a bug.
- Producers emit events from multiple instances with unsynchronized clocks or out-of-order transaction commits.

Example of an order with two events:

```text
OrderCreated(version=1)
OrderCancelled(version=2)
```

If a consumer receives `OrderCancelled` first and then `OrderCreated`, a naive consumer that simply overwrites state with whichever event arrived last could transition the order from `CANCELLED` back to `CREATED`. This is an ordering bug; deduplication alone cannot fix it because both events are valid and have distinct IDs.

### 1.1. Distinguishing Key Concepts

| Concept | Meaning | Problem Solved |
|---|---|---|
| Delivery semantics | Whether the broker/producer delivers a message once or possibly multiple times | Duplicate delivery |
| Processing semantics | How many times a consumer applies the business logic | Duplicate or lost side effects |
| Ordering | Sequence relationships among messages | Older events overwriting newer ones |
| Replay | Re-delivering stored or previously processed messages | Recovery, backfill, and controlled reprocessing |
| Idempotency | Re-executing the same operation does not alter outcome unexpectedly | Safety under retries/replays |
| Authorization | Whether the principal is permitted to perform the action at processing time | Valid messages triggering unauthorized actions |

Avoid collapsing everything into the phrase "exactly once." A broker may provide exactly-once semantics within a narrow boundary, yet external side effects—databases, emails, payment providers, or HTTP callbacks—still require dedicated idempotency and transaction design.

## 2. Choosing the Required Ordering Scope

Not every system needs global ordering. Global ordering limits parallelism and is usually unnecessary. Identify which aggregate or resource actually needs sequential processing.

Examples:

- Events for the same order must follow version order.
- Transactions on the same account may require sequential ordering to compute balances.
- Events for two independent customers can be processed in parallel.
- Email notifications may not require strict ordering if they do not mutate state.

### 2.1. Global Ordering

Global ordering means every message in a stream is processed in a single strict sequence. While easy to reason about, it often requires a single partition or a single sequential consumer, reducing throughput and creating a bottleneck. Use it only when business logic genuinely requires one system-wide sequence.

### 2.2. Per-Key / Per-Aggregate Ordering

More commonly, ordering is enforced per key, such as `orderId`, `accountId`, or `tenantId + resourceId`. Producers route the same key to the same partition; the broker preserves order within a partition; consumers process sequentially within a partition or prevent concurrent execution for the same key.

```text
partition = hash(aggregate_id) % partition_count
```

This is a conceptual model. Use the actual partitioning/keying features of your broker. If partition counts change, key-to-partition mappings can shift; account for ordering impacts when scaling topics.

### 2.3. Choosing the Right Key

An overly broad key such as `tenantId` funnels all of a tenant's events into one partition, creating hotspots. An overly narrow key such as `eventId` scatters events for the same order, breaking per-order ordering. Choose keys matching the aggregate whose invariants must be protected.

| Business Domain | Suitable Key |
|---|---|
| Order lifecycle | `orderId` |
| Account balance | `accountId` |
| Shipment status | `shipmentId` or `orderId` depending on model |
| Tenant configuration | `tenantId` if all tenant changes must serialize |
| Independent notifications | May not require aggregate ordering |

Never pick a key purely for convenience if it does not match the business invariant. If two aggregates must update atomically together, partition ordering alone does not give distributed transactions; use workflows/sagas or appropriate transaction boundaries.

## 3. Message Identification and Metadata

Messages need sufficient metadata for consumers to verify origin, correlate operations, detect duplicates, and enforce ordering.

Conceptual schema example:

```json
{
  "messageId": "msg-01J...",
  "eventType": "order.cancelled",
  "schemaVersion": 2,
  "occurredAt": "2026-11-18T12:30:15.123Z",
  "publishedAt": "2026-11-18T12:30:15.410Z",
  "producer": {
    "service": "order-service",
    "environment": "production"
  },
  "tenantId": "tenant-15",
  "aggregate": {
    "type": "order",
    "id": "order-8421",
    "version": 7
  },
  "operationId": "op-cancel-8421",
  "correlationId": "corr-01J...",
  "causationId": "msg-order-cancel-requested",
  "payload": {
    "reasonCode": "CUSTOMER_REQUEST"
  }
}
```

This is an illustrative example. Include only necessary fields; never embed access tokens, API keys, passwords, private keys, or unnecessary personal data. `tenantId`, `producer`, and `aggregate.version` must be populated from trusted server-side context, never copied raw from client inputs.

### 3.1. Message ID vs. Event ID

`messageId` identifies a single publish/envelope instance. `eventId` identifies the underlying business event. Depending on architecture, they may match, but rules must be explicit:

- Do retries of the same event preserve the same `eventId`?
- Can one event be wrapped into multiple messages across multiple topics?
- Do consumers deduplicate by event ID, message ID, or operation ID?
- Does replay assign a new message ID or keep the original ID?

Business deduplication typically requires a stable identifier for the event or operation across deliveries and replays. If every retry generates a brand-new ID, consumers cannot recognize it as the same action.

### 3.2. Aggregate Version / Sequence Numbers

Producers can attach a monotonically increasing `aggregateVersion` for each change to an aggregate. Consumers track the last applied version and check:

- `incomingVersion == currentVersion + 1`: next expected event; apply it.
- `incomingVersion <= currentVersion`: stale or duplicate event; verify if already applied or audit.
- `incomingVersion > currentVersion + 1`: gap detected; wait, retry, fetch a snapshot, or request missing replay.

Versions must be allocated atomically where the aggregate is owned. Never rely on timestamps alone as sequence numbers, as clock skew, precision limits, and concurrent writers can cause timestamps to disagree with commit order.

## 4. Ordering at the Producer and Broker

Consumers cannot fix every ordering flaw if producers emit events inconsistently. Producers should create events only after business changes commit, with versions/sequences from the source of truth.

### 4.1. Transactional Outbox

If database updates and message publishing are separate operations, failures cause divergence:

- Database commits, publish fails: consumers miss the change.
- Publish succeeds, database rolls back: consumers receive an event for a nonexistent change.
- Producer times out after broker receipt and retries: duplicate publish.

Transactional Outbox resolves database-broker inconsistency by writing business state and the outbox record in the same transaction:

1. Update the aggregate and increment its version.
2. Insert the outbox event with event ID, aggregate key, and version.
3. Commit the transaction.
4. Publisher reads the outbox and sends the message.
5. Mark the outbox record published; if it crashes, it may resend.
6. Consumers deduplicate because the publisher may redeliver the same event.

An outbox typically provides at-least-once publication, not automatic single-execution at consumers. Outbox publisher ordering must also be designed: never publish version 8 before version 7 for the same aggregate if consumers rely on publish order.

### 4.2. Multi-Instance Publishers

If multiple publisher instances read the same outbox, use claims/leases or partition by aggregate so the same aggregate is not published out of order. Sequences/locking, database advisory locks, or broker partition keys can be used depending on the system. Claims must have expiries so another publisher can recover after a crash.

Do not hold database transactions open while waiting on slow broker calls. Typically, claim a short batch, publish, and update status; consumer idempotency handles crashes between publishing and marking published.

### 4.3. Broker Partitions and Ordering Guarantees

Check your broker's exact guarantees: ordering is often guaranteed only within a single partition or queue, not across partitions or topics. Producers must supply consistent keys, and consumers must not parallelize messages within a partition in ways that invert order if strict ordering is required.

During rebalances, failovers, or partition count changes, verify how the broker preserves offsets and order. Never assume publish order across two independent producer instances matches business order unless producers synchronize versions/sequences.

## 5. Processing Messages in Order at the Consumer

Several strategies exist. Choose based on the impact of stale or missing events.

### 5.1. Sequential Per Partition

Consumers process messages sequentially within a partition and commit/ack only after finishing. This leverages broker ordering, though one slow message can block subsequent messages in that partition (head-of-line blocking).

For concurrency, run partitions or keys in parallel while keeping each aggregate sequential. Ensure two workers never process the same aggregate simultaneously.

### 5.2. Optimistic Version Checks

Consumers can update state conditioned on the expected current version:

```sql
UPDATE orders
SET status = 'CANCELLED', version = 7
WHERE id = 'order-8421'
  AND tenant_id = 'tenant-15'
  AND version = 6;
```

If 0 rows are updated, the event may be stale, have a gap, target a missing object, or violate tenant scope. Consumers must distinguish these cases using internal state and policy, without leaking sensitive details in public responses.

Version checks prevent stale events from overwriting newer state. Still, define how failed updates behave: bounded retries, snapshot fetch, quarantine, or business error reporting.

### 5.3. Buffering Early Arrivals

If version 9 arrives while current version is 7, version 9 may be buffered briefly while waiting for version 8. Buffers must cap event count, memory size, and wait duration. If the gap is not filled in time, trigger resync/replay or quarantine.

Never buffer messages in memory unboundedly waiting for a lost event. Bounded buffers and timeouts protect resources.

### 5.4. Snapshots vs. State-Delta Events

Some events carry changes (`OrderAddressChanged`), while others carry full state snapshots (`OrderSnapshotUpdated`). Snapshot events may allow skipping older versions if a newer version arrives, provided the snapshot is complete and semantics allow it. Delta events generally require strict sequence because dropping one corrupts the final state.

Never apply a blanket "last-writer-wins by timestamp" rule to every event type. In finance, inventory, or ledgers, every movement and invariant matters; older events cannot simply be dropped because a newer one exists.

## 6. What Is an Idempotent Consumer?

An idempotent consumer means processing the same logical operation multiple times produces no extra side effects beyond the defined outcome. This is critical because brokers and distributed systems commonly use at-least-once delivery.

Examples:

- Receiving `payment.capture.requested` twice must not capture funds twice.
- Receiving duplicate `invoice.created` events must not create two invoices.
- Receiving duplicate `subscription.cancelled` webhooks must not issue repeated cancellations or emails.
- Replaying `account.debited` must not deduct the balance again.

Idempotency does not necessarily mean returning identical response bytes on every call. It means repeating the operation causes no duplicate side effects and leaves final state consistent with the contract. Consumers can return `already_processed`, cached results, or safely skip duplicates.

### 6.1. Deduplication Keys

Choose a stable key such as:

```text
consumer_name + producer_id + event_id
```

or:

```text
tenant_id + operation_id + action
```

Keys must be scoped tightly enough to avoid collisions across tenants or providers. Never use a raw payload hash alone if two distinct valid actions can share identical payloads. Never use delivery attempt IDs since each retry receives a new one.

### 6.2. Inbox / Deduplication Tables

A consumer can record processed events in an inbox table:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    producer_id VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    result_code VARCHAR(50),
    PRIMARY KEY (consumer_name, producer_id, event_id)
);
```

When receiving a message, inside the same transaction:

1. Authenticate the message and verify producer/tenant.
2. Insert the inbox key.
3. On unique conflict, the message was already processed; do not execute side effects again.
4. If insert succeeds, verify authorization, version, and business invariants.
5. Apply business changes.
6. Write outbox events if downstream messages must be emitted.
7. Commit the transaction, then ACK/commit the offset.

The inbox record and business update must share the same transaction when using the same database. If the inbox commits in a separate transaction beforehand, a crash in between marks the message processed without applying the side effect. Conversely, committing the side effect without the inbox record lets retries duplicate the side effect.

### 6.3. Pseudo-Code Example

```java
@Transactional
public ProcessResult consume(OrderCancelled event, VerifiedProducer producer) {
    authorization.requireCanPublishEvent(producer, event.type());
    tenantPolicy.requireTenantMatch(producer, event.tenantId());

    boolean firstDelivery = inboxRepository.insertIfAbsent(
        "billing-consumer", producer.id(), event.eventId());

    if (!firstDelivery) {
        return ProcessResult.duplicate();
    }

    Order order = orderRepository.findByIdAndTenantId(
        event.orderId(), event.tenantId())
        .orElseThrow(OrderNotFoundException::new);

    if (event.aggregateVersion() != order.version() + 1) {
        throw new OrderingGapException();
    }

    order.cancel(event.reasonCode());
    orderRepository.save(order);
    outboxRepository.save(BillingEvent.from(order));

    return ProcessResult.applied();
}
```

This is a conceptual example. The ordering of inbox insertion and version checks must align with your transaction and retry policies. When an ordering gap rolls back the transaction, the inbox insert must also roll back so the message can be retried later. Never catch the exception and commit the inbox record as though the event succeeded.

## 7. ACK, Offset Commits, and Transaction Boundaries

Consumers typically follow three steps: receive message, execute business logic, and ACK/commit offset. Their ordering determines loss vs. duplication risk.

### 7.1. ACK Before Committing the Business Transaction

If a consumer ACKs a message and the database transaction then rolls back or the process crashes before committing, the broker considers the message complete and will not redeliver it, resulting in lost work.

### 7.2. Commit Business State Before ACK

If the database commits successfully and the consumer crashes before ACKing, the broker may redeliver. This is a duplicate delivery; inbox/idempotency logic must prevent duplicate side effects.

### 7.3. Choosing a Safe Ordering

When side effects reside in the consumer's database, commit business state + inbox/outbox in one transaction before ACKing/committing the offset. If a crash occurs after commit and before ACK, redelivery is caught by deduplication.

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver event E
    C->>D: Begin transaction
    C->>D: Insert inbox key E
    C->>D: Apply business update + outbox
    D-->>C: Commit success
    C->>B: ACK / commit offset
    Note over B,C: If crash before ACK, E may be redelivered
    B->>C: Redeliver E
    C->>D: Inbox key already exists
    C-->>B: ACK duplicate, no repeated side effect
```

For external side effects like payment providers, email, or HTTP callbacks, a database transaction cannot commit atomically with the external system. Use provider operation IDs/idempotency keys, state machines, outboxes, and reconciliation. Never claim end-to-end exactly-once simply because a broker supports transactional producers.

## 8. "Exactly-Once" and Practical Limits

"Exactly once" only holds within narrow boundaries, such as a transaction between a broker and its offsets or inside a stream processor. When a message triggers database writes, payments, emails, and external APIs, different systems have separate transaction boundaries.

Common guarantees:

| Delivery Model | Meaning | Consumer Requirement |
|---|---|---|
| At-most-once | Messages are never redelivered; may be lost on failure | Accept loss risk or run reconciliation |
| At-least-once | Messages are retried until ACKed; duplicates possible | Idempotency/deduplication mandatory |
| Broker-scoped exactly-once | Broker/stream transactions limit duplicates within supported scope | Still requires idempotency for external side effects |
| Effectively-once business processing | Duplicates detected and side effects never repeated | Stable operation IDs, atomic inbox/state, or provider idempotency |

Practical designs typically achieve effectively-once business outcomes through at-least-once delivery combined with idempotent processing. Document guarantee boundaries, dedup key retention, and failure behavior when the idempotency store is unavailable.

## 9. Replay: Legitimate Uses and Risks

Replay means re-delivering stored or previously received messages for recovery, backfills, consumer bug fixes, or projection rebuilds. It is a powerful operational tool that carries serious risks if left uncontrolled.

Legitimate use cases:

- Recovering messages after fixing a consumer bug.
- Rebuilding read models/projections from an event log.
- Backfilling a new field or initializing a new consumer.
- Replaying dead-lettered messages after fixing the root cause.
- Reconciling data across services after an outage.

Risks:

- Side effects such as payment captures, emails, or permission grants execute again.
- Older events overwrite newer state.
- Messages from one tenant are replayed into another consumer or tenant.
- Replay bypasses authorization or skips current validation rules.
- Operators run replay tools without approval or auditing.
- High-volume replays overload databases, workers, or downstream APIs.
- Older event schemas are misparsed by newer consumer versions.

Operational replay is not the same as a replay attack. Operational replay is intentional, authorized, and scoped; a replay attack resends an earlier valid message/request to repeat an unauthorized action or bypass freshness checks. Both require event IDs, timestamps, idempotency, and clear policies, though operational replays may use dedicated controlled modes.

## 10. Designing Controlled Replay

### 10.1. Separate Replay Tooling from Public APIs

Never let Internet clients send `replay=true`, alter offsets, or call internal endpoints to arbitrarily replay messages. Replay is a high-risk operational action restricted to specifically authorized roles or services.

A replay request should specify:

- Actor/operator or automation identity.
- Permitted consumer and topic/stream.
- Specific time window, partition, offset, or event IDs.
- Tenant/resource scope where applicable.
- Reason and incident/change reference.
- Replay mode: projection rebuild, retry failed events, or re-run business commands.
- Batch size, rate limit, concurrency, and deadline.
- Approval/dual control whenever replay can trigger financial or privileged side effects.

Never give operators a single button to blindly replay an entire production topic. Tools should preview scope, estimated count, side-effect types, and applicable policies before execution.

### 10.2. Replay Modes and Side Effects

Distinguish modes explicitly:

| Mode | Purpose | Side Effects |
|---|---|---|
| Projection rebuild | Reconstruct read models from event history | Writes only to projection/rebuild target; never sends payments/emails |
| Retry failed delivery | Retry events never successfully processed | Can trigger side effects; requires idempotency |
| Historical backfill | Compute new derived data from past events | Writes new data per migration plan; never re-executes old commands |
| Business command replay | Re-execute business commands | High risk; requires approval, idempotency, and state validation |

When merely rebuilding read models, run the consumer in projection-only mode or write into a fresh read model and swap after verification. Never re-invoke payment gateways or send emails simply because old events appear in the stream.

### 10.3. Replay Markers and Provenance

Metadata such as `replayRunId`, `replayedBy`, `replayedAt`, `sourceEventId`, or `replayReason` can be attached at the envelope/telemetry layer. This metadata must be populated by a trusted replay service, never taken from client-supplied payloads. Consumers use it to select defined policies, but must never skip authentication, authorization, or integrity checks simply because a message is tagged as a replay.

Preserve the original event ID so deduplication recognizes the same logical event. To identify a specific replay execution, use a separate `replayRunId`. Never mutate the event ID to bypass deduplication, as that can cause side effects to run again.

### 10.4. Rate Limits and Blast Radius

Replays need bounded batches, concurrency, and throughput. Replay per tenant, partition, or time slice; monitor downstream capacity and auto-halt if error rates or latencies exceed thresholds. Support pause/resume and checkpoints so replays can continue without repeating side effects.

## 11. Authorization and Trust Boundaries at the Consumer

Broker authentication only verifies which workload connected to the broker or queue. It does not prove every message in the queue is authorized to modify every object.

Consumers must verify:

1. Is the producer/workload authorized to publish this event type to this topic/queue?
2. Are message integrity and schema version valid?
3. Are the tenant ID and resource reference verified against producer context?
4. Is the event/command within this consumer's processing scope?
5. Is the action still valid under the current business state?
6. If the message represents a user action, does the delegation context have a valid issuer, audience, scope, and expiry?
7. Is the replay operator/service authorized for that consumer, tenant, and event range?

Never trust `userId`, `role`, `tenantId`, or `isAdmin` simply because they appear in the message body. When user attribution is needed, use verified signed delegations/tokens or audit context issued by a trusted producer. Trace/correlation IDs are strictly for linking logs, never for granting permissions.

### 11.1. Publish and Consume Permissions

Broker ACLs should restrict which workloads can publish or consume which topics. Split topics by trust boundary and data sensitivity when needed. Avoid service accounts with read/write access to all topics. Still, broker ACLs do not replace consumer policies; a producer allowed to emit `order.updated` could still send a cross-tenant payload or an outdated event version.

### 11.2. Schema Validation and Payload Integrity

Validate event type, schema version, size, required fields, and business data before processing. When messages cross trust boundaries or the broker does not guarantee origin, use signatures/MACs or appropriate integrity controls. Never deserialize untrusted payloads into arbitrary polymorphic classes; restrict type registries and parsers.

## 12. Out-of-Order, Duplicate, and Stale Events

Consumers must distinguish three cases:

- **Duplicate:** the same event ID/operation has already been applied.
- **Stale:** an event has a version less than or equal to the current version, likely superseded by newer state.
- **Gap:** an incoming event has a version higher than the next expected version.

Do not lump all three together as simple duplicates.

| Condition | Reference Action |
|---|---|
| Event ID already in inbox | ACK duplicate, do not repeat side effects |
| Version < current and event already processed | ACK stale/duplicate, record metric |
| Version < current and event ID missing | Investigate replay/out-of-order; ignore if event semantics permit |
| Version == current + 1 | Apply transactionally |
| Version > current + 1 | Buffer/retry/resync/quarantine per policy |
| Same version but different payload | Alert on integrity/producer bug; never pick one arbitrarily |

For full-snapshot events, newer snapshots may be applied while older ones are ignored per contract. For delta or ledger events, dropping an event causes data loss; recover the gap rather than keeping only the latest state.

## 13. Dead-Letter Queues and Poison Messages

Messages can fail repeatedly due to bad schemas, invalid data, unavailable dependencies, or consumer bugs. After bounded retries, move them to a dead-letter queue (DLQ) for investigation.

DLQs must:

- Preserve original event ID, producer, tenant, schema version, and causation/correlation metadata.
- Record reason codes and delivery counts; avoid storing unnecessary secrets.
- Enforce dedicated read/replay permissions, operator auditing, and explicit retention.
- Limit payload sizes and access, as DLQs may hold sensitive data.
- Never automatically replay the entire DLQ on a timer without classifying root causes.

A poison message is one that always fails consumer processing. Retrying without backoff or limits can stall partitions or cause retry storms. Separate transient from permanent errors; schema/authentication errors should generally not retry indefinitely. For transient errors, retry with backoff and jitter; for permanent errors, quarantine/DLQ and alert.

Never silently discard a failing message if it represents a financial movement or critical event. Run reconciliation or data remediation workflows to preserve invariants.

## 14. Retention and Lifecycle of Deduplication State

Inbox/deduplication records must be retained long enough to cover all supported redeliveries, retries, and operational replays. Purging dedup records too early allows replays of older events to repeat side effects.

Retention design must account for:

- Broker retention and how far back messages can be replayed.
- Producer/provider retry windows.
- DLQ retention and operator replay horizons.
- Disaster recovery and backup restores.
- External provider idempotency windows.
- Data retention and privacy obligations.

If event history is kept for years while the inbox keeps only a few days, historical replays will no longer be deduplicated. In that scenario, use projection-only replay modes, intentionally versioned consumer namespaces, or business ledgers that check side effects directly. Never purge inbox rows merely to save storage without understanding the replay horizon.

Deduplication stores can be partitioned or archived by time and consumer, provided unique semantics hold across the permitted replay window. For financial side effects, a business ledger or unique operation constraint provides longer-lived protection than a short-term inbox.

## 15. Schema Evolution and Replaying Historical Data

Newer consumers may need to read messages produced months earlier. Schema versions must be explicitly managed:

- Messages carry `schemaVersion` or versioned content types.
- Consumers support versions still within the retention/replay window.
- Adapters/upcasters convert older schemas into current internal models.
- Never assume new fields exist in historical events.
- Never reinterpret old semantics simply by renaming a field.
- Test replays with fixtures representing historical schemas.

If an older event schema had a security flaw, do not blindly trust the data simply because it already sits in the broker. Verify producer/integrity to the extent possible, quarantine unverifiable events, and apply current policies before executing side effects.

Never mutate historical event contents inside an event store just to "patch" schemas. Use audited upcasters/adapters or migrations to preserve data provenance.

## 16. Idempotent Message Handling Example with Spring

One pattern separates the listener from the transactional application service. The listener verifies the envelope, delegates to the transactional service, and ACKs via container configuration upon success.

```java
@Component
class OrderEventListener {
    private final OrderEventConsumer consumer;

    OrderEventListener(OrderEventConsumer consumer) {
        this.consumer = consumer;
    }

    @KafkaListener(topics = "order-events", groupId = "billing-v2")
    public void onMessage(ConsumerRecord<String, OrderEvent> record) {
        VerifiedMessage<OrderEvent> message =
            messageVerifier.verify(record);
        consumer.process(message);
    }
}
```

Application service:

```java
@Service
class OrderEventConsumer {

    @Transactional
    public void process(VerifiedMessage<OrderEvent> message) {
        authorization.requireProducerCanPublish(
            message.producer(), message.eventType());
        tenantPolicy.requireAllowedTenant(
            message.producer(), message.tenantId());

        if (!inbox.insertIfAbsent(
                "billing-v2", message.producerId(), message.eventId())) {
            return;
        }

        OrderEvent event = message.payload();
        Order order = orders.findByIdAndTenantId(
            event.orderId(), message.tenantId())
            .orElseThrow(OrderNotFoundException::new);

        order.apply(event, message.aggregateVersion());
        orders.save(order);
        outbox.append(BillingEvent.from(order));
    }
}
```

This is an illustrative example, not a complete Kafka configuration. Configure ACK/offset commits to match transaction boundaries and handle deserialization failures, retries/DLQs, and rebalances. `messageVerifier` must verify producer, integrity, and schema; `authorization` and `tenantPolicy` must rely on verified trust context. `inbox`, business updates, and `outbox` must share the same database transaction for database-level atomicity.

Never swallow an ordering gap exception and ACK as success. If the consumer should retry, the transaction containing the inbox insert must roll back; if it should quarantine, explicitly record error state and audit before ACKing/DLQing per policy.

## 17. Testing Ordering, Replay, and Idempotency

Tests must cover normal delivery, duplicates, out-of-order arrivals, crash windows, and operational replays.

| Scenario | Expected Result |
|---|---|
| Same event ID delivered twice | Business side effect occurs only once |
| Crash after DB commit before ACK | Redelivery recognized; no repeated side effect |
| Crash before DB commit | Transaction rolls back; message can be retried |
| ACK before business commit in failure test | Test exposes message-loss risk; production config avoids wrong order |
| Version 2 arrives before version 1 | Consumer buffers/retries/resyncs or applies snapshot policy; state never regresses |
| Version gap never fills | Timeout, alert, and quarantine/resync; no infinite wait |
| Same version with different payload | Alerted/quarantined; never arbitrarily overwritten |
| Replay already-processed event | Does not re-trigger payments, emails, or permission grants |
| Projection-only replay | Rebuilds projection only; triggers no external side effects |
| Replay from DLQ | Enforces operator authorization, auditing, and idempotency |
| Wrong producer or invalid signature | Rejected prior to business side effects |
| Spoofed tenant ID | Rejected or mapped via trusted context |
| Event type not owned by consumer | Rejected/quarantined per policy |
| Legacy schema message | Handled by adapter or quarantined with reason |
| Replay after inbox retention expires | Side effects still guarded by policy/ledger or replay bounded |
| Retry storm / poison message | Retry budget, backoff, and DLQ protect consumer |
| Consumer rebalance/scaling | Per-aggregate ordering remains intact |
| Two workers handle same aggregate | Lock/version constraint prevents conflicting concurrent writes |
| Operator replays wrong tenant/range | Authorization blocks; no out-of-scope replay |

### 17.1. Fault Injection

Deliberately inject crashes at each boundary:

1. After broker delivery but before starting the transaction.
2. After inserting into the inbox but before the business update.
3. After the business update but before the outbox insert.
4. After transaction commit but before ACK.
5. After an external provider performs a side effect but before the consumer records the result.

Verify each point produces a deterministic outcome: rollback, retry, deduplication, provider idempotency, or reconciliation. This uncovers gaps that happy-path unit tests miss.

### 17.2. Property / Invariant Tests

For financial or inventory domains, verify invariants across arbitrary delivery orders:

- Balance is never debited twice for the same operation ID.
- Sum of debits/credits matches the ledger.
- Aggregate versions never decrease.
- An order never regresses from a terminal state to an earlier state.
- One webhook/event creates at most one fulfillment or refund.
- Every applied event belongs to the right tenant and an authorized producer.

Generate multiple permutations and duplicates to verify the consumer preserves invariants rather than testing only an ideal sequence.

## 18. Monitoring and Operational Runbooks

Track these metrics:

- Consumer lag and oldest message age.
- Duplicate delivery counts and dedup hit rate.
- Ordering gaps and stale events per aggregate or topic.
- Retry counts, retry delays, and DLQ volume.
- Processing latency, transaction rollbacks, and ACK latency.
- Inbox/outbox backlog and publish latency.
- Replay run count, actor/operator, event range, and throughput.
- Side effects prevented by idempotency or provider duplicate checks.
- Messages rejected due to producer, signature, schema, tenant, or authorization failures.
- Share of legacy schema versions and consumer adapter usage.

A replay runbook should include:

1. Identify the incident/root cause and affected consumers.
2. Determine event range, tenant, partition, and schema versions.
3. Select projection rebuild, failed-delivery retry, or business replay.
4. Estimate message volume and potential side effects.
5. Verify operator permissions/approvals and generate a replay run ID.
6. Run a small canary/batch and observe deduplication, ordering, and downstream load.
7. Scale in bounded batches; pause if metrics breach thresholds.
8. Reconcile outcomes and archive an audit report.

Never use replay to paper over an ununderstood data bug. If a consumer bug corrupted a ledger or double-charged payments, run a reconciliation/compensation plan before replaying.

## 19. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming brokers guarantee global ordering | Aggregate events arrive out of order | Define ordering scope and partition keys |
| Using timestamps as sole sequence | Clock skew and concurrent writes corrupt order | Atomically allocated aggregate version/sequence |
| ACKing before business commit | Crash causes lost processing | Commit inbox/state/outbox, then ACK |
| Relying only on broker exactly-once | External side effects can still repeat | DB/provider idempotency and reconciliation |
| Generating new event ID on each retry | Deduplication fails to recognize duplicates | Stable event/operation ID |
| Writing inbox outside business transaction | May mark processed without updating state or vice versa | Atomic inbox + business state + outbox |
| Replaying by changing event IDs | Bypasses dedup and repeats side effects | Preserve source event ID, use separate `replayRunId` |
| Replaying all events into business consumers | Resends payments/emails or stale commands | Projection-only mode and replay policies |
| Unbounded gap buffering | Exhausts memory and stalls partitions | Bounded buffers, timeouts, and resync |
| Auto-replaying DLQ indefinitely | Poison messages and retry storms | Error classification, retry budgets, and operator workflows |
| Trusting payload tenant/user | Cross-tenant processing or spoofed attribution | Verified producer/delegation and tenant mapping |
| Dedup retention shorter than replay horizon | Replayed old events repeat side effects | Align retention or bound replays/use ledgers |

## 20. Ordering, Replay, and Idempotent Consumer Review Checklist

- [ ] Aggregates/invariants needing ordering are identified; global ordering is avoided unless required.
- [ ] Producers use consistent partition keys and atomically allocated sequences/versions.
- [ ] Messages include stable event ID, producer ID, tenant, schema version, and correlation/causation metadata.
- [ ] Outbox writes share the transaction with business state; publishers handle duplicates and ordering.
- [ ] Consumers verify producer, message integrity, schema, tenant, and authorization before side effects.
- [ ] Consumers use stable inbox/deduplication keys atomic with business updates.
- [ ] Version checks handle duplicates, stale events, and gaps distinctly.
- [ ] ACKs/offset commits occur only after durable transactions per chosen semantics.
- [ ] External side effects use provider idempotency keys, operation state, or reconciliation.
- [ ] Replay is separated from public APIs and enforces operator permissions, scope, reason, approval, and auditing.
- [ ] Replay modes separate projection rebuild, retry delivery, backfill, and business commands.
- [ ] Replays preserve the source event ID and assign a separate `replayRunId`.
- [ ] DLQs, retries, poison messages, and bounded queues have explicit policies.
- [ ] Inbox/dedup retention covers retry, DLQ, replay, and disaster recovery horizons.
- [ ] Schema evolution supports historical messages or controlled quarantine.
- [ ] Tests cover duplicates, out-of-order delivery, crash windows, replays, tenant isolation, and side effects.
- [ ] Monitoring tracks lag, duplicates, ordering gaps, DLQs, replay throughput, and authorization failures.

Ordering defines which business sequences must be preserved; replay enables controlled recovery or reprocessing; idempotent consumers protect side effects when messages are redelivered. Combining aggregate keys/versions, transactional outboxes, inbox deduplication, clear transaction boundaries, consumer-side authorization, and audited replay workflows allows asynchronous systems to tolerate retries and recover cleanly without corrupting state or repeating sensitive actions.
