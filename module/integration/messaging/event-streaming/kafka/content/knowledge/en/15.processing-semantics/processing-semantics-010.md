# Choosing Semantics Based on Business Consequences of Event Loss or Duplication

When designing a Kafka pipeline, the key question is not merely whether the system can send and receive records. You must determine what happens if an event goes unprocessed, or if the same event is delivered and applied multiple times. These two failures have vastly different consequences depending on the business domain: losing one telemetry sample may be acceptable, whereas losing a payment transaction can cause financial discrepancies; resending an email can be annoying, while debiting an account twice causes direct harm.

Kafka provides several mechanisms to govern delivery and processing, yet no single setting guarantees end-to-end "exactly once" across every system. Semantics must be chosen at each boundary: producer sending to Kafka, broker storage and replication, consumer reading and committing offsets, and the application updating databases or calling external services. End-to-end semantics depend on how these boundaries coordinate.

## 1. Start from the consequences of loss and duplication

Before choosing settings, answer two questions for each event type:

1. If the event fails to produce a business effect, what goes wrong? Can it be ignored, recomputed, or will money, audit trails, or obligations be lost?
2. If the event produces its effect twice, what goes wrong? Can it safely overwrite the same state, or will it issue duplicate payments, create duplicate orders, or grant permissions twice?

| Data/business type | Consequence of loss | Consequence of duplication | Typically suitable design |
|---|---|---|---|
| High-frequency metrics, telemetry | A few samples missing; acceptable per SLO | Duplicate samples skew counts without event IDs | At-most-once possible on some flows; account for sampling and aggregation |
| Clickstream, user behavior | Partial loss of analytics data | Duplicate clicks distort reports | At-least-once with event IDs and dedup in analytics pipelines |
| Email/SMS/notifications | Users miss notifications | Duplicates annoy users or trigger repeated actions | At-least-once plus idempotency keys or delivery state in notification service |
| Order creation | Order does not exist despite customer submission | Two orders for the same request | Command idempotency, outbox, and consumer deduplication |
| Payments/ledgers | Missed transaction, wrong balance | Double debit/credit | Loss unacceptable; at-least-once delivery with ledger idempotency, unique business keys, and proper transactions |
| Updating read models/caches | State may turn stale | Reapplying the same update wastes resources or corrupts increments | Idempotent upserts, entity versions/sequences, and controlled replays |
| Audit/security events | Loss of evidence or investigation trail | Duplicate records add noise yet raw traces must usually remain | Prioritize zero loss; store event IDs and dedup in reporting views instead of deleting raw traces arbitrarily |

There is no one-size-fits-all choice for every topic. The same event might require at-least-once on the ingestion path while downstream read models process idempotently so final state stays unchanged upon redelivery.

## 2. Three common processing semantics

### At-most-once: at most one time, possibly zero

At-most-once prioritizes avoiding duplicate processing. The system accepts that an event may fail to take effect if an error occurs at a particular moment.

With Kafka consumers, a typical implementation commits the offset before processing the record. If the consumer commits successfully and crashes before completing business logic, the group resumes from the offset after that record. The record remains in the Kafka log, but the application may never reprocess it under that group.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Kafka
    participant DB as Database
    C->>K: poll record offset 10
    C->>K: commit offset 11
    Note over C: Process crashes before processing
    Note over DB: No business change
    C->>K: Restart, resume from offset 11
```

At-most-once fits when missing a minor data sample is preferable to processing twice. It is unsuitable when every event represents a transaction that must be fully recorded.

This semantics describes the consumer not replaying committed records. It does not by itself stop an application from calling an external API twice due to a timeout or another producer emitting the same command. If external side effects retry independently, target-side idempotency keys are still required.

### At-least-once: at least one time, duplicates possible

At-least-once prioritizes not dropping work. The consumer processes the record first and commits the offset afterward. If the application crashes after updating the database but before committing the offset, Kafka redelivers the record upon consumer restart or group rebalance. Side effects can run a second time.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Kafka
    participant DB as Database
    C->>K: poll record offset 10
    C->>DB: business update succeeds
    Note over C: Crash before committing offset
    C->>K: Restart, receives offset 10 again
    C->>DB: May apply business logic a second time
    C->>K: commit offset 11
```

At-least-once is usually the safe choice for critical events when idempotency can be built where side effects happen. Redelivering a record does not necessarily duplicate business effects if the consumer uses event IDs and the database ensures each event applies only once.

### Exactly-once: effect counted once within a defined scope

Exactly-once means an outcome is committed once within a scope controlled by the system. In Kafka, transactions can combine output records and consumer offsets within the same Kafka transaction. This supports exactly-once consume-transform-produce inside Kafka: outputs and offsets either commit together or abort together.

Exactly-once in Kafka does not automatically encompass relational databases, HTTP APIs, email providers, or external payment systems. If an application updates a database and then commits a Kafka offset in two separate transactions, a crash window still exists between the two operations. To guarantee cross-system business integrity, you need appropriate transaction boundaries, outbox/inbox, unique constraints, or target-system API idempotency.

| Semantics | Priority | Accepted risk | Typical consumer implementation |
|---|---|---|---|
| At-most-once | Avoid reprocessing | Processing may be missed | Commit offset before side effect |
| At-least-once | Do not drop work | Processing may repeat | Complete side effect then commit offset |
| Exactly-once within Kafka | Atomic outputs and offsets in Kafka | Depends on transactions and isolation | Send outputs + commit input offsets in the same Kafka transaction |
| Effectively-once in business logic | Final business state unchanged on redelivery | Requires idempotency/dedup design and durable markers | At-least-once delivery + inbox/unique keys/transactions at target system |

"Effectively-once" typically describes the business outcome achieved through idempotency rather than a Kafka mode replacing the three core semantics.

## 3. View the entire pipeline rather than a single setting

An event often crosses multiple boundaries:

```mermaid
flowchart LR
    A[Business command] --> B[Application / Outbox]
    B --> C[Kafka producer]
    C --> D[Kafka topic + replication]
    D --> E[Consumer + offset]
    E --> F[Database / API / side effect]
```

Each boundary has distinct failure modes:

| Boundary | Question to decide | Related mechanisms |
|---|---|---|
| Command entering service | Do client retries create two business operations? | Idempotency keys, command IDs, unique constraints |
| Database writing business state and event | What if DB commits but Kafka publish fails? | Transactional Outbox or CDC |
| Producer to broker | What if broker appends but ACK is lost? | `acks`, retries, producer idempotence, replication |
| Broker storage | Do acknowledged events survive broker failure? | Replication factor, ISR, `min.insync.replicas` |
| Consumer processing and offset commit | What if side effect succeeds but commit fails? | At-least-once + consumer idempotency or Kafka transactions |
| Consumer calling external system | What if target API executes request but response is lost? | Target-side idempotency keys, request ledger, workflow state |

If even one stage provides only at-least-once, the overall pipeline can still produce duplicates even when producer idempotence is enabled. Conversely, a successful producer send does not mean consumers have completed business work.

Consumer-side at-least-once begins to matter only after the record is written to Kafka. If a source service commits its database yet fails to publish the event, consumers cannot recover a record that never entered the topic. Thus, database-originated flows typically need Outbox/CDC; retention must also be long enough for consumers to recover before records expire.

## 4. Producer: protecting writes into Kafka

The producer is responsible for sending records to brokers. For critical events, commonly considered settings include:

```properties
acks=all
enable.idempotence=true
retries=2147483647
delivery.timeout.ms=120000
max.in.flight.requests.per.connection=5
```

Meaning:

- `acks=all`: leader waits for acknowledgment from the current ISR set.
- `enable.idempotence=true`: Kafka uses producer IDs and sequences to detect retries of the same batch, avoiding duplicate appends from protocol retries within supported bounds.
- `retries`: allows the client to retry on retryable errors; `delivery.timeout.ms` caps total send duration.
- `max.in.flight.requests.per.connection`: when idempotence is enabled, capped at 5 to preserve producer sequence/ordering guarantees.

Combined with topic/broker `min.insync.replicas`, producers can reject writes when in-sync replicas fall below the minimum threshold. This is an intentional trade-off: the system accepts temporary write unavailability to uphold its data safety bar.

Producer idempotence does **not** deduplicate two independent `send()` calls for the same event. If the application retries a command and constructs a new `ProducerRecord`, Kafka can append a new record. Stable `commandId` and `eventId` are needed to handle duplicates at the business layer.

### ACK does not confirm business completion

A producer ACK indicates Kafka processed the write request per acknowledgment settings. It does not indicate:

- Whether a consumer has polled the record.
- Whether a consumer has committed the offset.
- Whether a database has updated.
- Whether an email/payment API executed its side effect.

Never mark an order as "paid" simply because the producer received an ACK for `PaymentRequested`. That ACK confirms only the Kafka write per producer settings.

## 5. Consumer: processing and commit order defines the failure window

For standard consumers, there are two main orders:

### Commit first, process later

```java
// Consumer config: enable.auto.commit=false
ConsumerRecords<String, OrderCreated> records =
    consumer.poll(Duration.ofMillis(500));

// At-most-once: commit before side effects.
consumer.commitSync();

for (ConsumerRecord<String, OrderCreated> record : records) {
    orderProjection.apply(record.value());
}
```

If the process stops after `commitSync()` but before `apply()`, events are skipped on the next read. Use this only when the business tolerates lost processing.

### Process first, commit later

```java
ConsumerRecords<String, OrderCreated> records =
    consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, OrderCreated> record : records) {
    orderProjection.applyIdempotently(record.value());
}

// At-least-once: commit only after processing succeeds.
consumer.commitSync();
```

If the process stops after `applyIdempotently()` succeeds but before committing, records may be redelivered. The processing method must ensure repeated invocations cause no extra business impact.

Both snippets illustrate ordering. Real-world applications must handle per-record errors, multiple partitions, and contiguously completed offsets. Never commit a position higher than records still in flight when using worker threads or parallel processing.

### Disable auto commit when control is needed

```properties
enable.auto.commit=false
```

When auto commit is enabled, the consumer can commit positions periodically without tying commits directly to side-effect completion. For critical processing, typically disable auto commit and commit explicitly after business conditions are met.

## 6. Idempotency: making reprocessing produce no extra effect

At-least-once is usually chosen when losing events is unacceptable. To tolerate duplicates, consumers need a stable event identifier and must record processing alongside side effects inside an appropriate transaction.

Event example:

```json
{
  "eventId": "evt-7f91",
  "eventType": "PaymentCaptured",
  "paymentId": "pay-1042",
  "orderId": "order-1042",
  "amount": 125000,
  "currency": "VND"
}
```

The database can use an inbox table:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the same database transaction:

1. Insert `(consumer_name, event_id)` into `processed_events`.
2. If the unique key already exists, the event was applied earlier; skip the side effect and the Kafka offset may be committed.
3. If the insert succeeds, update business tables.
4. Commit the database transaction.
5. After the transaction succeeds, commit the Kafka offset.

If the DB transaction rolls back, both the inbox marker and business changes roll back. If the DB committed but the consumer crashes before committing the offset, Kafka redelivers the event; the unique constraint recognizes the event was already processed and prevents a second side effect.

Never check only with a `SELECT` before inserting. Two concurrent consumers or requests could both see the event as absent. Unique constraints/database transactions are the reliable synchronization layer.

### Idempotent updates and entity versions

Some read models can use idempotent upserts instead of an inbox table. For example, events carry `entityVersion`; consumers apply updates only when the incoming version exceeds the current version. This ignores older or duplicate events, provided version rules per aggregate are well-defined and system timestamps are not substituted for business sequences when clocks can drift.

For additive operations like debiting funds, incrementing counts, or adding points, repeating an addition is not idempotent. Deduplicate by event ID or use a ledger with a unique business transaction ID.

### Spring Kafka and offset commit timing

With listener containers, `AckMode` determines when the container records offsets after the listener succeeds. Without transactions, common modes include:

| AckMode | General behavior | Trade-off |
|---|---|---|
| `RECORD` | Commits offset after each record listener succeeds | Smaller replay window; more frequent commits |
| `BATCH` | Commits offset after all records in a poll batch succeed | Better commit efficiency; errors may redeliver the batch per error handler |
| `MANUAL` | Listener calls `Acknowledgment.acknowledge()`; container applies manual-mode commit semantics | Application controls ack timing and must avoid acking before side effects |
| `MANUAL_IMMEDIATE` | Requests immediate commit when acknowledged on the consumer thread | More direct control, but must adhere to threading and container contracts |

Container factory configuration example:

```java
factory.getContainerProperties().setAckMode(
    ContainerProperties.AckMode.RECORD);
```

`RECORD` or `BATCH` only controls when the container commits offsets. They do not make database updates and Kafka offset commits one atomic transaction. If a listener updates the DB and the process dies before offset commit, records can still be redelivered; use inbox/unique constraints inside the same DB transaction. When using a Kafka transaction manager, the container can send offsets into the Kafka transaction, yet that transaction is atomic only with Kafka operations inside that transaction.

## 7. Transactional Outbox: keeping databases and Kafka in sync

A service frequently updates a database and emits events. Writing to the DB and sending to Kafka as two independent operations leaves two windows:

- DB commit succeeds but Kafka publish fails: business state changed without an event.
- Kafka publish succeeds but DB rolls back: downstream receives an event for a nonexistent change.

Transactional Outbox stores business changes and outgoing events in the same database transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 'order-1042';

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
) VALUES (
    'evt-7f91', 'order-1042', 'OrderConfirmed',
    '{"orderId":"order-1042"}', CURRENT_TIMESTAMP
);

COMMIT;
```

A relay or CDC reads the outbox and publishes events to Kafka. If the relay sends successfully and dies before marking the row published, the event may be resent. Because `eventId` was generated and persisted once in the outbox, consumers can deduplicate redeliveries.

Outbox generally provides at-least-once publication with stable event identity. It bridges consistency between the source database and the intent to emit events; consumers still need idempotency to handle relay retries.

## 8. Exactly-once in Kafka via transactions

Kafka transactions fit consume-transform-produce pipelines where both input and output live in Kafka. Applications can write output records and input offsets in the same transaction:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Transactional producer
    participant K as Kafka
    C->>K: poll input records
    P->>K: beginTransaction
    P->>K: produce output records
    P->>K: sendOffsetsToTransaction(input offsets)
    P->>K: commitTransaction
    Note over K: Output and input offsets commit together
```

Downstream consumers need:

```properties
isolation.level=read_committed
```

to read only data from committed transactions. Consumers using `read_uncommitted` can see records from uncommitted or aborted transactions.

Consumers participating in transactional consume-transform-produce flows must also disable auto commit so offsets are saved only through transactions:

```properties
enable.auto.commit=false
isolation.level=read_committed
```

Transactional producers require a stable `transactional.id` per logical producer instance:

```properties
transactional.id=order-transformer-0
enable.idempotence=true
acks=all
```

Every concurrently running producer must have its own transactional ID. When the same logical instance restarts, reuse its ID so Kafka can fence the older session; never share one ID across two independent instances.

Illustrative Java pseudo-code:

```java
producer.initTransactions();

while (running) {
    ConsumerRecords<String, InputEvent> records =
        consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        continue;
    }

    producer.beginTransaction();
    try {
        for (ConsumerRecord<String, InputEvent> record : records) {
            OutputEvent output = transform(record.value());
            producer.send(new ProducerRecord<>(
                "derived.events", record.key(), output));
        }

        Map<TopicPartition, OffsetAndMetadata> offsets =
            nextOffsetsFor(records);

        producer.sendOffsetsToTransaction(
            offsets, consumer.groupMetadata());
        producer.commitTransaction();
    }
    catch (Exception ex) {
        producer.abortTransaction();
        throw ex;
    }
}
```

`nextOffsetsFor(records)` is an application function computing the next contiguously processed offset per partition. For example, commit only the offset past the last contiguously completed record; never skip over an in-flight record. This pseudo-code focuses on transaction boundaries; production code must handle fencing, timeouts, abort/commit errors, and proper resource closing.

Kafka transactions do not cover database updates or HTTP API calls. If code calls a database before committing the Kafka transaction, a crash can still leave the DB modified while the Kafka transaction aborts. Use Outbox/Inbox or idempotent workflows for systems outside Kafka.

## 9. Choosing semantics for each business category

### Telemetry and metrics

If events are CPU/memory samples emitted thousands of times per second and losing a few samples does not alter decisions, at-most-once can reduce retry/commit overhead. If metrics drive billing or audits, never apply a "losing samples is fine" assumption; ensure proper ingestion and sample identifiers.

### Notifications

Losing a notification can leave users unaware of order status; duplicating one can send multiple emails/SMS. Typically choose at-least-once to avoid omissions, then have the notification service use `(eventId, channel, recipient)` or a business key as an idempotency key. For external providers, pass idempotency keys if supported and persist delivery status.

### Payments and ledgers

Never use at-most-once for recording monetary transactions. At-least-once delivery combined with an idempotent ledger usually fits: each transaction carries a unique `paymentId` or `transactionId`; the database enforces a unique constraint; ledger entries and idempotency markers share the same transaction. When calling external payment gateways, use provider-side idempotency keys and reconcile status on ambiguous timeouts.

### Read models and caches

If events carry new state alongside entity versions, consumers can upsert by version. Duplicates of the same version do not alter the result; older versions do not overwrite newer ones. For delta events like `balance += 100`, deduplicate before applying the increment.

### Audit trails

Prioritize zero event loss and preserve provenance. If duplicate events occur, keep the raw log for investigations and deduplicate in views/reporting by event ID. Deleting raw records just because they look "duplicate" can destroy essential evidence.

## 10. Retries, poison events, and Dead Letter Topics

Retries handle transient errors like database unavailability or HTTP 503. However, retries do not automatically make a consumer exactly-once. If a side effect succeeded while the response was lost, retrying can repeat the effect.

Error classification:

| Error type | Examples | Handling |
|---|---|---|
| Transient errors | DB timeout, HTTP 503, intermittent broker/network outage | Retry with backoff, bounded count/duration, and preserved idempotency key |
| Permanent data errors | Schema-invalid payload, missing required fields | Route to DLT after capturing full investigation context |
| Business errors needing intervention | Locked account, invalid order status | Retry per business policy or route to manual intervention workflow |
| Prolonged infrastructure outage | Extended database disconnect | Pause/backpressure, circuit breaker, or bounded retries |

When moving records to a Kafka DLT, ensure the DLT record publishes successfully before committing the source offset. If DLT publishing and offset commits are not atomic, DLT duplicates or source redeliveries remain possible; DLT consumers should keep event IDs and process idempotently. For Kafka-to-Kafka flows requiring atomicity, Kafka transactions can combine DLT publishing and source offset commits.

Do not treat a DLT as a place to "hide" failing events from sight. Store original topic/partition/offset, event ID, exception class, timestamp, retry count, and routing reason. Maintain procedures to repair data and replay DLTs once root causes are resolved.

## 11. Ordering is also part of semantics

Kafka guarantees ordering within one partition, not globally across multiple partitions. If `OrderCreated`, `PaymentCaptured`, and `OrderShipped` must stay ordered for the same order, use `orderId` as the key so events for that order land in the same partition.

Retry topics or async processing can allow later events to finish before earlier ones. If strict ordering is required by the business:

- Partition by aggregate key.
- Preserve processing order within each partition or manage sequences/versions.
- Never commit offsets past earlier records still in flight.
- On retry, avoid diverting an old event onto a separate path that lets newer events jump ahead if that breaks business rules.
- Have consumers check aggregate versions and reject or hold out-of-order events.

At-least-once combined with ordering does not automatically yield correct results under uncontrolled concurrency. Semantics must encompass delivery, commits, idempotency, and application ordering.

## 12. Decision table based on business consequences

| Question | If "yes" | Design direction to consider |
|---|---|---|
| Does losing an event cause harm or violate audits? | Yes | Avoid at-most-once; use at-least-once or Kafka transactions within supported scope |
| Does repeating a side effect cause financial loss/double grants/duplicate sends? | Yes | Require idempotency keys, unique constraints, or ledger/inbox |
| Are both inputs and outputs inside Kafka? | Yes | Consider Kafka transactions and `read_committed` |
| Must database updates happen alongside emitting events? | Yes | Transactional Outbox/CDC on write side; Inbox on receive side |
| Must external APIs be called? | Yes | Use target-side idempotency keys, workflow state, and timeout reconciliation |
| Can data be recomputed from other sources? | Yes | Lighter semantics may suffice on some flows, but validate rebuild capability |
| Is per-entity ordering mandatory? | Yes | Key-based partitioning, sequences/versions, and sequential per-entity processing |

Document decisions as a contract per event type: whether loss is allowed, which key detects duplicates, which side effects are protected, when offsets commit, maximum retry duration, and who handles DLTs.

## 13. Monitoring to verify semantics in production

Do not watch consumer lag alone. Measure signals showing whether the system is dropping or duplicating work:

| Signal | What it reveals |
|---|---|
| Producer error/retry rates and delivery timeouts | Whether writes to Kafka are failing or slowing down |
| Under-replicated partitions and ISR shrinks | Whether replication safety has degraded |
| Consumer lag and commit failures | Whether consumers are falling behind or failing to persist progress |
| Duplicate event ID / inbox conflict counts | How many redeliveries are being caught |
| Business unique-key conflicts | Whether duplicate commands or side effects hit business boundaries |
| DLT rate and oldest DLT age | Whether failing events are piling up or forgotten |
| Outbox oldest unpublished age | Whether DB events are stuck before publishing |
| Transaction abort/timeout rates | Whether Kafka transactions frequently fail to commit |
| Ordering/version gaps | Whether consumers receive out-of-order events or missing sequences |

Define business SLOs such as payment recording rate, outbox publish latency, duplicate notification rate, or unresolved DLT count. Zero consumer lag does not prove every transaction applied exactly once.

## 14. Lab: verifying loss and duplication

Create topic `orders.events`, consumer group `payment-service`, and a test database containing a `processed_events` table with unique key `(consumer_name, event_id)`.

1. Send an event with `eventId=evt-1` and process with at-least-once: update the DB, then intentionally stop the consumer before committing the offset.
2. Restart the consumer, verify Kafka redelivers `evt-1`, and confirm the inbox prevents a second side effect.
3. Try committing the offset before updating the DB and stop the consumer; observe that the event is not reprocessed under that group.
4. Enable producer idempotence and simulate internal retries; distinguish same-batch retries from two independent `send()` calls.
5. Implement Outbox: write the order and event in one DB transaction; stop the relay after ACK but before marking published; verify the consumer receives the same event ID and deduplicates.
6. For Kafka-to-Kafka flows, use a transactional producer to send outputs and input offsets in the same transaction; verify `read_committed` consumers do not see aborted outputs.
7. Send a schema-invalid payload to the DLT and verify the source offset commits only after DLT publishing succeeds per chosen policy.
8. Measure duplicate counts, commit failures, consumer lag, and DLT age in each scenario.

Perform fault injection only in lab environments. Never stop production databases, brokers, or consumers to test failure windows.

## 15. Pre-deployment design checklist

- Identify the concrete consequences of losing an event and processing an event twice.
- Choose at-most-once, at-least-once, or Kafka transactions per boundary rather than slapping one label onto the whole system.
- Configure producer `acks`, idempotence, retries, timeouts, and replication to match durability requirements.
- Disable auto commit when offset commits must align with processing outcomes.
- Commit offsets after side effects finish when choosing at-least-once.
- Use stable event IDs and inbox/unique constraints to handle duplicates.
- Use command idempotency to stop client retries from creating new business operations.
- Use Outbox/CDC when databases and Kafka must reflect the same change.
- Use Kafka transactions when atomic outputs and input offsets are needed inside Kafka.
- Use target-system idempotency keys for external APIs and maintain timeout reconciliation workflows.
- Define ordering via partition keys, aggregate versions, and retry policies.
- Maintain bounded retries, DLTs, monitoring, and replay procedures.
- Test crashes in every window: before side effect, after side effect, before offset commit, and after commit.

## 16. Common misconceptions

- **Assuming at-least-once means zero duplicates:** it accepts redelivery to avoid omissions; consumers must be idempotent.
- **Assuming at-most-once deletes Kafka records:** records can still sit in the topic; the group committed past them so the app will not reprocess them.
- **Assuming producer idempotence protects databases:** it only handles duplicate retries in the producer protocol within Kafka.
- **Assuming a producer ACK means the event was processed:** ACK confirms only the write request to Kafka per configuration.
- **Assuming Kafka transactions cover SQL transactions:** Kafka transactions are atomic only across Kafka operations included in that transaction.
- **Assuming Outbox yields exactly-once publication:** relays can republish; stable event IDs and consumer dedup protect side effects.
- **Assuming DLTs allow committing source offsets before publishing:** if DLT publishing fails, events can drop out of processing.
- **Assuming the same Kafka key deduplicates automatically:** multiple records with the same key still append with distinct offsets.
- **Assuming low consumer lag proves business accuracy:** lag does not reveal duplicate side effects or events skipped after early commits.
- **Assuming exactly-once is a system-wide toggle:** guarantees must be defined by transaction boundaries and participating systems.

Choosing processing semantics is a business risk decision. When event loss causes major harm, favor at-least-once or transactions within supported scopes and make side effects idempotent. When duplicates cause damage, enforce event/command IDs, unique constraints, inboxes, and target-side idempotency keys. Only when boundaries, failure windows, and recovery paths are explicitly defined do Kafka configurations form a verifiable guarantee.
