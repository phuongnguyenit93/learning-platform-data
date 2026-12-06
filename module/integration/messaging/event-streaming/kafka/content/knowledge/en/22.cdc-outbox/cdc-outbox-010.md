# Deduplication, Replay, and Outbox Data Cleanup

## Objectives

The transactional outbox lets an application write business changes and events within the same database transaction. A CDC connector such as Debezium reads the transaction log and forwards outbox events to Kafka; a polling publisher can also read pending rows and send events via a Kafka producer. Both approaches can re-emit events after failures, so consumers must handle duplicates safely. The outbox table also grows continuously, requiring archival and cleanup strategies that neither lose unforwarded events nor break replay capability.

This lesson focuses on three interconnected areas:

- **Deduplication:** identifying the same event delivered multiple times and preventing duplicate side effects.
- **Replay:** re-emitting events from Kafka, DLTs, or outbox/archives to rebuild projections and recover from errors.
- **Cleanup:** purging outbox/inbox and replay data according to watermarks, retention, and audit requirements.

After this lesson, you will be able to:

- Design stable event identities across retries, CDC, DLTs, and replays.
- Distinguish producer idempotence from consumer deduplication.
- Use an inbox table to commit dedup markers and database side effects in the same transaction.
- Plan replays using a separate consumer group or replay topic.
- Determine safe conditions to delete/archive outbox rows.
- Distinguish polling outbox cleanup from CDC outbox cleanup.
- Size inbox/dedup store retention based on the replay horizon.
- Monitor backlogs, CDC lag, duplicate rates, and cleanup watermarks.

## 1. Event Lifecycle in a Transactional Outbox

In the outbox pattern, a service updates business data and inserts an outbox row in the same database transaction. When the transaction commits, both changes coexist. A relay reads the outbox and publishes events to Kafka.

```mermaid
flowchart TD
    A[Business request] --> B[Database transaction]
    B --> C[Update business tables]
    B --> D[Insert immutable outbox event]
    C --> E[Commit DB transaction]
    D --> E
    E --> F[CDC / polling relay]
    F --> G[(Kafka topic)]
    G --> H[Consumer]
    H --> I[Inbox dedup check]
    I --> J[Business side effect]
    J --> K[Commit DB transaction]
    K --> L[Commit Kafka offset]
```

The outbox resolves dual-write between the database and Kafka on the producer side. It does not guarantee each consumer receives an event strictly once. For instance, a relay may publish successfully and crash before persisting progress; on restart, the same event is sent again. Likewise, a consumer may complete its database transaction and crash before its Kafka offset commits.

Therefore, practical designs follow at-least-once delivery and rely on event IDs with idempotent consumers so side effects take effect once within the defined business scope.

## 2. Event Identity Must Be Stable

Every outbox event needs a unique ID, generated when the business event occurs and durably persisted in the outbox row. The ID must never be regenerated when the relay retries or when the event is replayed.

Illustrative outbox schema:

```sql
CREATE TABLE outbox_event (
    event_id       UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id   TEXT NOT NULL,
    event_type     TEXT NOT NULL,
    event_version  INTEGER NOT NULL,
    aggregate_seq  BIGINT,
    payload        JSONB NOT NULL,
    occurred_at    TIMESTAMPTZ NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_outbox_created_at
    ON outbox_event (created_at);

CREATE INDEX ix_outbox_aggregate
    ON outbox_event (aggregate_type, aggregate_id, aggregate_seq);
```

This is an illustrative PostgreSQL schema. Column names must match the Debezium Outbox Event Router or polling relay configuration in use. If the system needs source metadata, tenant, correlation ID, or causation ID, add them per the agreed contract.

### 2.1. Do Not Confuse ID Types

| Value | What does it identify? | Preserved during replay? |
|---|---|---|
| `event_id` | A specific business event | Yes |
| `aggregate_id` | Aggregate/domain entity emitting the event | Yes |
| `aggregate_seq` | Event order within the aggregate if provided by domain | Yes |
| Kafka topic/partition/offset | Location of one write in Kafka | Not necessarily; replaying to another topic yields a new location |
| `replay_run_id` | One replay execution | No; each replay run has a new ID |
| `consumer_name` | Dedup scope of one consumer/projection | Stable per logical consumer, can be versioned on rebuilds |

Never use `aggregate_id` as `event_id`: one aggregate legitimately emits many events. Never use Kafka offset as event ID: offsets only have meaning within one partition of one topic. Never use a payload hash as a unique ID if two events with identical payloads represent two distinct business occurrences.

### 2.2. Generate IDs in the Business Transaction

The event ID should be created once before writing the outbox row and saved in the same transaction as the business change:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID', updated_at = now()
WHERE order_id = 'ORD-1001';

INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id, event_type,
    event_version, aggregate_seq, payload, occurred_at
)
VALUES (
    '01934d4e-9b6a-7c2f-8b1a-6d3c2a7e1001',
    'Order', 'ORD-1001', 'OrderPaid', 1, 3,
    '{"orderId":"ORD-1001","status":"PAID"}'::jsonb,
    now()
);

COMMIT;
```

If the transaction rolls back, both the update and the outbox insert roll back. If it commits, the relay may send the event multiple times but always with the same `event_id`.

## 3. Producer Idempotence Does Not Replace Consumer Deduplication

Kafka producer idempotence handles retries at the producer protocol layer to reduce duplicates from request retries within a single producer session. It does not eliminate duplicates arising when applications restart, relays re-read outbox rows, or operators replay events into topics.

| Mechanism | Scope of protection | What it does not solve |
|---|---|---|
| Producer idempotence | Send retries in producer protocol by producer ID/sequence | Same event republished by another producer session or replay tool |
| Kafka transactions | Atomicity among Kafka writes and consumer offsets included in the transaction | Databases/APIs outside Kafka; business replays |
| Consumer deduplication | Side effects of a single consumer for the same event identity | Misordering, missing events, or unstable event IDs |
| Inbox pattern | Dedup marker and database side effects in the same DB transaction | Off-DB side effects without a dedicated mechanism |

Hence, enabling `enable.idempotence=true` is good producer configuration, yet insufficient for consumers to ignore duplicates. Preserve the event ID in payloads or metadata end-to-end and enforce it at the consumer.

## 4. Inbox Table for Consumer Deduplication

An inbox table stores event IDs already processed by a consumer. A unique constraint acts as the final guard against races when two deliveries of the same event arrive closely together.

PostgreSQL example:

```sql
CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_topic  TEXT,
    source_partition INTEGER,
    source_offset BIGINT,
    PRIMARY KEY (consumer_name, event_id)
);
```

`consumer_name` establishes an isolated dedup scope for each logical consumer. Two distinct projections can independently process the same event ID. When rebuilding a projection, you can use a new consumer namespace instead of deleting the active projection's inbox.

### 4.1. Writing Inbox and Side Effect in the Same Transaction

Safe sequence:

1. Start a database transaction.
2. Insert `(consumer_name, event_id)` into the inbox using an insert-if-absent operation.
3. If the insert produces no row due to a unique conflict, the event was already processed; finish the transaction and skip side effects.
4. If the insert succeeds, update projection/business tables.
5. Commit the database transaction.
6. Only after the listener finishes successfully, allow the container to commit the Kafka offset.

SQL example:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO consumer_inbox (
        consumer_name, event_id, source_topic,
        source_partition, source_offset
    )
    VALUES (
        'order-projection-v1',
        '01934d4e-9b6a-7c2f-8b1a-6d3c2a7e1001',
        'orders.events', 2, 1042
    )
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
)
UPDATE order_projection
SET status = 'PAID'
WHERE order_id = 'ORD-1001'
  AND EXISTS (SELECT 1 FROM accepted);

COMMIT;
```

The `accepted` CTE returns a row only when the inbox insert succeeds. If the event already exists in the inbox, the CTE is empty and the projection stays untouched. Inbox insert and projection update share the same transaction, so if the update fails, the inbox insert rolls back too.

Never rely on `SELECT exists` followed by `INSERT` as your sole guard: two consumers/workers can both read non-existence before either inserts. A unique constraint and `INSERT ... ON CONFLICT DO NOTHING` resolve the race inside the database.

### 4.2. Spring Service Example

```java
@Service
public class OrderProjectionService {
    private final InboxRepository inboxRepository;
    private final OrderProjectionRepository projectionRepository;

    public OrderProjectionService(
            InboxRepository inboxRepository,
            OrderProjectionRepository projectionRepository) {
        this.inboxRepository = inboxRepository;
        this.projectionRepository = projectionRepository;
    }

    @Transactional
    public boolean applyOnce(OrderPaid event, SourcePosition source) {
        boolean firstDelivery = inboxRepository.insertIfAbsent(
                "order-projection-v1",
                event.eventId(),
                source.topic(), source.partition(), source.offset());

        if (!firstDelivery) {
            return false; // Duplicate: transaction produces no new side effect.
        }

        projectionRepository.markPaid(event.orderId());
        return true;
    }
}
```

The listener acknowledges only after the service transaction completes:

With an `Acknowledgment` parameter, configure the listener container to `MANUAL` or `MANUAL_IMMEDIATE` and disable auto-commit. If using a container-managed `AckMode` such as `RECORD`, let the listener return after the service transaction finishes so the container commits according to that mode.

```java
@KafkaListener(topics = "orders.events", groupId = "order-projection")
public void onOrderPaid(ConsumerRecord<String, OrderPaid> record,
                        Acknowledgment acknowledgment) {
    SourcePosition source = new SourcePosition(
            record.topic(), record.partition(), record.offset());

    projectionService.applyOnce(record.value(), source);
    acknowledgment.acknowledge();
}
```

This example assumes the service is invoked through a Spring proxy so `@Transactional` takes effect. The method returns after the database transaction commits; only then does the listener acknowledge Kafka. If the process crashes between DB commit and Kafka offset commit, the event is redelivered, the inbox catches the duplicate, and the side effect does not repeat.

### 4.3. Inbox Does Not Make Off-DB Side Effects Atomic

If a consumer sends an email or calls a REST API before writing to the inbox, a crash can cause duplicate sends. If it writes to the inbox first and then calls the API, a crash can mark it processed while the API never executed. An inbox is atomic only with operations inside the same database transaction.

For external side effects, use idempotency keys supported by the target service, a consumer-side transactional outbox, or a workflow/saga with retries and reconciliation. Never claim end-to-end exactly-once solely because an inbox table exists.

## 5. Dedup Scope and Retention

Deduplication only works while the marker remains present. If inbox rows are purged after 7 days while operations may replay 30-day-old events, replays can trigger side effects again.

Inbox retention should be at least as long as the longest horizon over which an event can return:

\[
T_{inbox} \geq \max(T_{Kafka\ replay}, T_{DLT\ retention}, T_{outbox\ replay}, T_{backup\ restore}) + T_{safety}
\]

Where:

- `T_Kafka replay`: how far back operators can reset/replay from topics.
- `T_DLT retention`: how long the DLT retains events for redrive.
- `T_outbox replay`: how long events remain replayable in the outbox/archive.
- `T_backup restore`: maximum age of data that may be restored and re-emitted.
- `T_safety`: safety margin for incidents, investigations, and cleanup schedules.

If the system allows indefinite replays from archives, finite inbox retention cannot guarantee absolute deduplication. In that case, keep a long-term dedup ledger or make side effects idempotent by business state/sequence so stale events cannot be misapplied.

Never purge the inbox on a fixed schedule just because the table grew large. Tie cleanup to agreed replay policies, Kafka/DLT retention, backup windows, and recovery capabilities.

## 6. What Is Replay and When Is It Needed?

Replay means reading and reprocessing existing events. It is commonly used to:

- Rebuild read models/search indexes after schema or projection logic changes.
- Recover data after consumer errors or fixed business logic bugs.
- Re-drive records from a DLT after fixing payloads/consumers.
- Migrate data to a new pipeline.
- Reconcile data after a synchronization incident.

Replay differs from retry. A retry reattempts a failed execution within the same workflow; replay intentionally re-reads a historical range, potentially including many events previously processed successfully.

Before replaying, define:

1. Replay source: Kafka topic, DLT, outbox table, or archive.
2. Scope: entire topic, partition, offset range, timestamp range, or event ID list.
3. Replay target: existing consumer group, new group, replay topic, or new projection.
4. Which side effects are safe to re-execute.
5. How to preserve event identity, ordering, rate limits, and auditing.
6. Stop criteria, rollback plan, and post-replay reconciliation.

## 7. Replaying from Kafka Using a Separate Consumer Group

A safe way to rebuild a projection is running a new consumer group from the earliest offset still retained by Kafka. The new group has its own committed offsets so it does not disturb the progress of the consumer group serving production.

Example configuration:

```properties
group.id=order-projection-rebuild-20261120
enable.auto.commit=false
auto.offset.reset=earliest
isolation.level=read_committed
```

`auto.offset.reset=earliest` applies only when a group has no committed offsets or its existing offset is invalid; it does not reset a group that already has offsets. New consumers only read data still retained under the topic's retention/compaction settings. With compacted topics, replay does not necessarily restore every historical change; it may only contain the latest state per key.

### 7.1. When to Reset Offsets on an Existing Group?

Resetting an existing group impacts live consumers and can cause all events in the range to be re-read. Do this only after stopping every group member, recording current offsets, defining exact topics/partitions/ranges, and having an idempotency plan.

Dry run first:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-projection \
  --topic orders.events \
  --reset-offsets --to-earliest --dry-run
```

Once verified, run `--execute` within a prepared maintenance window. Never reset production group offsets just to test a replay. For a new group, no offset reset is needed before starting; use `auto.offset.reset=earliest`.

### 7.2. Rebuilding Projections Without Disrupting Production

A common procedure:

1. Create a new projection table, e.g., `order_projection_v2`.
2. Create a new consumer group `order-projection-v2-rebuild`.
3. Read from the earliest retained offset and apply events into projection v2.
4. Monitor lag until it catches up with live traffic.
5. Reconcile counts, totals, statuses, and business invariants.
6. Cut read traffic over to projection v2 in a rollback-safe way.
7. Retain the old projection for an observation period before decommissioning.

The inbox for the new projection should use its own namespace, such as `order-projection-v2`. Never delete the active projection v1's inbox just to let v2 re-read events.

## 8. Replaying from a DLT or Replay Topic

DLTs typically hold events that exhausted retries or cannot be processed automatically. After fixing the bug, operators can re-drive records back to the main topic or a dedicated replay topic.

When republishing:

- Preserve the original `event_id`, `event_type`, `event_version`, `aggregate_id`, `occurred_at`, and original payload unless an approved migration step applies.
- Record `replay_run_id`, `replayed_at`, DLT source, and source coordinates in headers/audit metadata.
- Keep the Kafka key by aggregate to preserve desired partitioning.
- Consumers still enforce inbox deduplication; already-succeeded events can be skipped.
- If payloads need patching, preserve the original and log the migration/version/actor for auditing.

Example replay headers:

```text
event-id: 01934d4e-9b6a-7c2f-8b1a-6d3c2a7e1001
replay-run-id: replay-20261120-ops-01
replayed-at: 2026-11-20T11:30:00Z
replay-source: orders.DLT
original-topic: orders.events
original-partition: 2
original-offset: 1042
```

Never replace `event_id` with `replay_run_id`. Minting a new event ID per replay prevents the inbox from recognizing duplicates and can repeat side effects. `replay_run_id` identifies the execution; `event_id` identifies the original event.

### 8.1. Controlled Replay Topics

A topic like `orders.replay` can serve as a dedicated re-drive channel. Clearly define which consumers subscribe, whether separate transforms/ACLs apply, whether original keys are preserved, and when replay data expires. Do not let production consumers subscribe simultaneously to both the main topic and the replay topic without a dedup and ordering strategy.

If the same event is consumed concurrently from both the main topic and replay topic, the two copies can reach the consumer in different orders. The inbox blocks duplicate side effects but does not fix business order by itself. For sequenced events, consumers must check sequence/version and handle late arrivals per policy.

## 9. Replaying from Outbox / Archive

The outbox serves as an original event source if full payloads and metadata remain stored. A replay job can read a selected event range and publish it to a replay topic. Ensure the replay job does not contend with the regular relay over pending rows.

When replaying from an archive:

- Store original payload, event ID, event type/version, aggregate ID/sequence, and timestamp.
- Store source metadata such as database/table, export time, and checksums for verification.
- Define a clear range with a manifest recording event counts and timeframe.
- Publish with original keys and original event IDs.
- Attach separate replay run metadata.
- Rate-limit to avoid overwhelming production consumers or brokers.
- Reconcile read, sent, received, duplicate, and error counts.

Never replay by blindly copying raw database rows to Kafka if schema/outbox formats changed without a migration. Replay jobs must deserialize under the original schema/version and apply controlled migrations where needed.

## 10. Ordering During Replay

Kafka guarantees ordering within a single partition, not across an entire topic. When an aggregate's events must be applied sequentially, preserve the aggregate ID as the Kafka key and consider domain-issued `aggregate_seq`.

Example:

| Aggregate | Sequence | Event |
|---|---:|---|
| `ORD-1001` | 1 | `OrderCreated` |
| `ORD-1001` | 2 | `OrderPaid` |
| `ORD-1001` | 3 | `OrderShipped` |

Consumers can validate sequence:

- `seq == last_seq + 1`: apply event.
- `seq <= last_seq`: stale/duplicate event; skip or audit per policy.
- `seq > last_seq + 1`: gap detected; pause aggregate, retry, or request backfill.

Never rely on timestamps alone for absolute ordering because clocks can skew. If an older event is replayed after a newer event, sequence catches stale events. If a business operation can be reapplied over current state, define explicit merge/compensation rules.

Increasing partition count or changing partitioners alters key mappings. When replays require per-aggregate ordering, preserve a compatible partitioning strategy or execute a planned migration.

## 11. Outbox Cleanup: Polling Relay vs. CDC Relay

No single cleanup query fits every outbox. How rows are confirmed published depends on the relay.

| Model | Progress signal | Cleanup condition |
|---|---|---|
| Polling publisher | Row status such as `PENDING`, `IN_FLIGHT`, `PUBLISHED`, or lease/attempt metadata | Clean up only rows confirmed published, past audit/replay retention, and holding no active lease |
| CDC/Debezium | Source offset/log position such as LSN, binlog/GTID, or SCN; connector/task progress | Clean up only after connector has read and persisted progress past the insert transaction, while keeping retention/recovery windows intact |
| Archive + replay | Manifest/archive watermark and checksum | Delete online copy only after archive is verified and replay policy allows |

Never treat Kafka consumer offsets as the outbox cleanup watermark. Consumer offsets belong to topic-partitions; CDC source offsets belong to the database transaction log; polling publishers maintain their own state in the database.

## 12. Cleanup with a Polling Publisher

A polling publisher typically reads unpublished rows, sends Kafka records, and updates status. The order must be **Kafka send confirmed first, then mark published**. Marking published before sending risks losing events on crash. Crashing after send succeeds and before status updates may resend the event; event IDs and consumer inboxes handle duplicates.

### 12.1. Status and Lease Schema

Example extension of an outbox table for a polling relay:

```sql
ALTER TABLE outbox_event
    ADD COLUMN delivery_status TEXT NOT NULL DEFAULT 'PENDING',
    ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN lease_owner TEXT,
    ADD COLUMN lease_until TIMESTAMPTZ,
    ADD COLUMN published_at TIMESTAMPTZ;

CREATE INDEX ix_outbox_pending
    ON outbox_event (delivery_status, created_at);
```

CDC outboxes usually do not update per-row delivery status; these status columns are mainly for polling relays. With Debezium, updating to `PUBLISHED` generates extra change records and increases write amplification, so add it only for an explicit operational need.

### 12.2. Claiming a Batch with a Lease

Workers can claim batches in short transactions, commit the claim, and then publish outside the DB transaction:

```sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM outbox_event
    WHERE delivery_status = 'PENDING'
       OR (delivery_status = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event o
SET delivery_status = 'IN_FLIGHT',
    lease_owner = 'relay-03',
    lease_until = now() + interval '2 minutes',
    attempt_count = attempt_count + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.*;

COMMIT;
```

Once the claim commits, the worker sends records to Kafka and awaits broker acknowledgement per producer policy. For each succeeded record, update:

```sql
UPDATE outbox_event
SET delivery_status = 'PUBLISHED',
    published_at = now(),
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND delivery_status = 'IN_FLIGHT'
  AND lease_owner = 'relay-03';
```

If sending fails, release the lease or let it expire so another worker retries. If a worker crashes after Kafka acknowledgement yet before updating `PUBLISHED`, the row is reclaimed and resent as a duplicate. This is an intentional at-least-once window; never flip the order to mark-published before send.

Leases must exceed expected batch processing duration or be renewed while the worker stays active. If a lease is too short, a second worker may claim rows while the first is still publishing. Use a lease owner/token and conditional update so an older worker cannot overwrite a newer worker's state.

### 12.3. Cleaning Up Published Rows

After the retention/replay window passes, delete in batches. PostgreSQL example:

```sql
WITH expired AS (
    SELECT event_id
    FROM outbox_event
    WHERE delivery_status = 'PUBLISHED'
      AND published_at < now() - interval '14 days'
    ORDER BY published_at
    LIMIT 5000
)
DELETE FROM outbox_event o
USING expired e
WHERE o.event_id = e.event_id;
```

`14 days` and the batch size are just examples and must derive from replay/audit requirements and database load. Delete only `PUBLISHED` rows; never delete `PENDING`, actively leased `IN_FLIGHT`, or unknown-status rows. If events need longer replayability, archive before deleting.

Batch deletes limit transaction duration and locking. Monitor table bloat, vacuum/compaction, and write amplification; at high volume, time-based partitioning with detaching/dropping expired partitions can be cheaper than row-by-row deletion.

## 13. Cleanup with a CDC / Debezium Outbox

With a CDC relay, the database transaction log is the progress source. Debezium reads insert events from WAL/binlog/redo log and writes source offsets to resume after restarts. Outbox rows are typically append-only; there is no need to update `published=true` per event.

Cleanup must verify at least:

1. The connector/task is healthy and not in an abnormal snapshot/recovery state.
2. Source offsets are durably persisted past the transaction commit containing the outbox inserts to purge.
3. Row retention satisfies audit, replay, and investigation requirements.
4. Database log retention/replication slot/binlog retention suffices for connector recovery if interrupted.
5. Archives or backups can restore payloads if replay beyond online retention is needed.

CDC source offsets represent positions in the transaction log, not individual outbox row IDs or offsets. A safe watermark cannot be inferred solely from `MAX(created_at)` or Kafka consumer lag. Combine connector progress, database log position, supported outage durations, and snapshot strategies.

### 13.1. Do Not Delete by Wall-Clock Age While Connector Lags

If a connector stops for a long time, outbox rows may still be needed for audit/snapshot/recovery. With log-based CDC, deleting a table row does not erase a change event already in WAL/binlog; however, premature cleanup can destroy data needed for snapshots/re-snapshots, archives, or replays. If the database log truncates before the connector catches up, the connector may fail to recover from old source offsets.

Alert when source lag or replication slot/binlog retention approaches thresholds. Never run destructive cleanup while the connector is failed, source offsets are unknown, a snapshot is running, or database logs are at risk of loss.

### 13.2. Delete Changes and Outbox Event Router

Deleting outbox rows creates additional database changes. Depending on the connector, Debezium version, and Event Router configuration, deletes/tombstones should not be treated as new business events. Verify exact delete behavior for your connector/SMT version and confirm output topics do not mistakenly emit cleanup records as business events.

Never enable transforms/filters based on generic assumptions across versions. Test inserts, updates (if any), deletes, and tombstones in staging before running production cleanup. If the outbox table is append-only, consider dropping partitions past a watermark instead of emitting massive row deletes.

### 13.3. Partitioned Outbox

At high event volumes, partitioning the table by `created_at` lets cleanup detach/drop old partitions. Conditions include:

- The partition has passed the CDC safety watermark and replay/audit retention.
- No active transactions are still writing into that partition.
- Archival/checksums are complete if historical retention is required.
- Schemas/connectors continue functioning cleanly when partitions detach/drop.
- Drop schedules do not discard events from late-committing transactions or backdated timestamps.

Never partition solely by day if events can arrive late or business timestamps do not match commit times. Use database row creation timestamps and explicit late-event handling rules.

## 14. Archiving Before Cleanup

If long-term replay or auditing is needed, archive outbox events before deleting them from the online database. Archives can live in object storage, a data lake, or a longer-retention topic; choose a readable, verifiable format.

An archive manifest should record:

- Source database/table and exported time range/ID range.
- Event counts and counts per event type/partition if applicable.
- Checksums/hashes of files or batches.
- Schema/event versions and serializer/encoding.
- Export timestamp, job ID, and operator/system identity.
- Post-upload verification status and object location.

Clean up online copies only after archive upload succeeds, checksums verify, and periodic restore/replay tests prove the data remains deserializable. An existing object that cannot be deserialized is not a usable archive.

Never archive secrets or PII beyond retention purpose. Apply encryption, access controls, retention/legal holds, and personal data erasure policies to archives just as to databases.

## 15. Cleaning Up Inbox and Dedup Ledgers

An inbox can grow proportionally to the total events processed by consumers. Several management strategies exist:

| Strategy | When appropriate | Risks |
|---|---|---|
| TTL by `processed_at` | Replay horizon is finite and controlled | Replaying events older than TTL can re-trigger side effects |
| Time-based partitioning | Very large inbox requiring periodic drops | Partition retention must never be shorter than replay horizon |
| Long-term marker retention | Side effects must never repeat and events may replay indefinitely | Storage growth; requires archiving/partitioning |
| New namespace rebuild | Creating a new projection while old stays live | Extra storage during parallel run |

PostgreSQL batch deletion example for expired inbox rows:

```sql
WITH expired AS (
    SELECT consumer_name, event_id
    FROM consumer_inbox
    WHERE processed_at < now() - interval '90 days'
    ORDER BY processed_at
    LIMIT 10000
)
DELETE FROM consumer_inbox i
USING expired e
WHERE i.consumer_name = e.consumer_name
  AND i.event_id = e.event_id;
```

`90 days` is illustrative. Run cleanup only when replay policies, DLTs, outbox/archives, and backup restores all have horizons shorter than inbox retention plus a safety margin. If that cannot be proven, do not delete dedup markers yet.

## 16. Handling Crash Windows and Duplicates

Design for these failure windows up front:

| Crash timing | What can happen | Safeguard |
|---|---|---|
| DB transaction commits before relay reads | Outbox row stays pending/unread by CDC | Relay resumes from durable state/offsets |
| Kafka send succeeds, polling relay hasn't marked published | Event gets resent | Preserve event ID, consumer inbox dedupes |
| Debezium publishes, source offset not yet flushed | Connector may re-read and republish on restart | Consumer dedupes by event ID |
| Consumer DB commits, Kafka offset not yet committed | Consumer receives event again | Inbox and side effect share DB transaction |
| Replay publishes, replay job hasn't saved checkpoint | Replay batch may resend | Stable event ID, idempotent checkpoint, replay audit |
| Cleanup archive uploaded but unverified | Online copy must stay | Clean up only after checksum/restore verification |
| Inbox rows cleaned up too early | Old replay re-executes side effects | Base retention on replay horizon, not table size alone |

At-least-once accepts duplicates to avoid losing events. The goal is ensuring duplicates cause no unintended side effects and operators can trace every redelivery.

## 17. Rate-Limited and Bounded Replays

Replays can compete for resources with live traffic. Throttle throughput and monitor impact on production consumers.

Limits to apply:

- Records/second and bytes/second.
- Number of concurrent partitions.
- Number of in-flight workers/producers.
- Bounded queues and pause/resume when sinks slow down.
- Replay duration limits or per-batch time windows.
- Stop thresholds when error rates, consumer lag, or DB load exceed limits.

Never accelerate replays beyond target database capacity. If replaying into a production consumer group, replay backlog can spike lag and delay fresh events. For projection rebuilds, a new group and new target table are usually easier to control.

Replay jobs should checkpoint by partition or source event ID. Checkpoints do not replace event IDs; if a job crashes after publishing and before checkpointing, the batch resends and consumers dedupe.

## 18. DLT Replay Workflow Example

Suppose `OrderPaid` landed in `orders.DLT` due to a consumer schema bug. After deploying a consumer supporting the new schema:

1. Select DLT records by timestamp or event ID.
2. Verify the root cause is fixed and the new consumer handles the payload.
3. Generate `replay_run_id` and record a manifest of expected record counts.
4. Republish payloads with original keys, preserving `event_id` and business metadata.
5. Add replay run headers and source coordinates.
6. Rate-limit and monitor consumer lag/error/DLT counts.
7. Reconcile counts read, published, deduplicated, and succeeded.
8. Mark the replay run complete only when every record has a final status or enters an exception list.

Do not purge the original DLT immediately after replay publishing. Keep the DLT for investigation retention and until consumer processing is verified. If a replay fails, operators must be able to resume from checkpoints or start a new run without losing the original source.

## 19. Monitoring and Alerting

| Metric | Meaning | Alert when |
|---|---|---|
| Outbox row count | Events remaining in online table | Continuously growing or nearing capacity |
| Oldest pending age | Age of unpublished row in polling relay | Exceeds publish delay SLO |
| In-flight lease age | Worker holds row without finishing | Leases repeatedly expire or stall |
| Publish attempts/failures | Retries and Kafka send errors | Spikes or same event retries too long |
| Debezium source lag | Gap between source log position and connector progress | Approaching WAL/binlog retention limits |
| Kafka consumer lag | Consumer falling behind output | Replay drives lag past threshold |
| Duplicate detection count | Events skipped by inbox | Unusual spike indicating relay restart/replay loop |
| Inbox table size/oldest marker | Storage and dedup horizon | Nearing capacity or cleanup violating retention policy |
| Replay throughput/errors | Speed and errors of replay run | Errors/lag/DB load exceed stop threshold |
| Cleanup rows/latency | Deleted row count and cleanup duration | Abnormal transactions/locks/bloat |

For CDC, also monitor replication slot retained WAL or binlog age/space, connector task status, and source offset persistence. A `RUNNING` connector does not guarantee safe lag; watch actual progress and trends.

## 20. Practice Lab: Inbox Dedup, Replay, and Cleanup

Labs can use PostgreSQL, Kafka, and Debezium Outbox Event Router or a polling relay. The goal is proving duplicates do not create a second side effect and cleanup never deletes needed events.

### 20.1. Create Business Row and Outbox Row

1. Create `orders`, `outbox_event`, and `consumer_inbox` tables per examples.
2. In one transaction, create/update an order and insert an event with a stable UUID.
3. Commit and verify the outbox row exists.
4. Use a CDC connector or polling relay to emit the event to `orders.events`.
5. Verify the key is `aggregate_id` and the payload contains `event_id`.

### 20.2. Send the Same Event Twice

1. Republish the same payload and same `event_id`.
2. Consumer processes the first delivery: inbox insert succeeds, projection update commits.
3. Consumer receives the second delivery: inbox unique constraint flags duplicate, projection is not updated again.
4. Confirm duplicate counter increments and business state stays unchanged.

### 20.3. Crash Between DB Commit and Kafka Offset Commit

1. Stop the listener right after the service transaction commits but before acknowledgment/offset commit.
2. Restart the same consumer group.
3. Verify the event is redelivered.
4. The inbox detects the event was already processed and the listener safely acknowledges without repeating side effects.

### 20.4. Replay Using a New Group

1. Create a new projection table and inbox namespace.
2. Run a new consumer group from the earliest retained offset.
3. Replay events by key/partition with throttled throughput.
4. Reconcile the new projection against the live projection or source database.
5. Switch read traffic after verifying results.

### 20.5. Watermarked Cleanup

1. With a polling relay, mark published events after Kafka ack succeeds.
2. Archive older events and verify checksums.
3. Clean up only `PUBLISHED` events past retention.
4. With CDC, verify source connector progress and database log retention before deleting/dropping partitions.
5. Retain inbox markers for at least the approved replay horizon.
6. Test replaying an event still in the archive to verify the workflow works.

Record row counts before/after cleanup, watermarks, connector source positions, replay manifests, duplicate counts, and reconciliation results.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Minting a new event ID per relay retry | Consumers treat same event as a new one | Store ID in outbox and keep unchanged on retries |
| Using producer idempotence instead of an inbox | Duplicates from restarts/replays still execute side effects | Deduplicate by event ID at consumers |
| Writing inbox after side effect in another transaction | Crashes can repeat side effects | Keep inbox and DB side effects in same transaction |
| Using `SELECT exists` as dedup guard | Races across workers | Unique constraint + insert-if-absent |
| Purging inbox with TTL shorter than replay horizon | Replaying old events re-triggers side effects | Size retention to all replay and backup sources |
| Marking published before Kafka send | Crashes lose events | Wait for Kafka ack before marking published |
| Holding DB transactions open during long Kafka waits | Locks and transaction bloat | Claim with lease, publish outside transaction, update status after ack |
| Cleaning CDC outbox solely by `created_at` | Deletes data needed for snapshots/recovery/audits | Use source progress, log retention, and replay/archive policies |
| Confusing consumer offset with CDC source offset | Wrong cleanup watermark chosen | Track each offset type in its proper system |
| Replaying into live production group unannounced | Duplicate side effects and lag spikes | New group or planned maintenance/reset with dry run |
| Minting new event IDs during replay | Inbox fails to detect duplicates | Keep original ID, attach separate replay run ID |
| Parallel replays breaking ordering | Aggregates receive events out of order | Keep key/sequence and cap concurrency per partition/aggregate |
| Dropping outbox partitions before archive verification | Loses historical replayability | Archive, verify checksums, and test restores before cleanup |

## 22. Production Checklist

- [ ] Every event has a stable `event_id` generated inside the business transaction.
- [ ] Outbox stores full payload and metadata sufficient for replay.
- [ ] Consumers enforce a unique inbox key on `(consumer_name, event_id)` or equivalent identifier.
- [ ] Inbox insert and database side effects share the same DB transaction.
- [ ] Kafka offsets are committed only after the DB transaction succeeds.
- [ ] Off-DB side effects use appropriate idempotency keys/outboxes/sagas.
- [ ] Producer idempotence scope is understood and not substituted for consumer dedup.
- [ ] Replays define source, range, target, replay run ID, rate limits, and stop criteria.
- [ ] Replays preserve event ID, aggregate key/sequence, and business timestamps.
- [ ] Projection rebuilds use a dedicated group/namespace with reconciliation.
- [ ] Polling relays mark published only after Kafka acknowledgement.
- [ ] CDC cleanup relies on connector/source progress, log retention, and snapshot/recovery policies.
- [ ] Outbox/archives maintain manifests, checksums, and restore/replay tests.
- [ ] Inbox retention is no shorter than replay/DLT/outbox/backup horizons.
- [ ] Cleanup runs in batches/partitions while monitoring locks, bloat, and disk usage.
- [ ] Dashboards track outbox age, CDC lag, duplicates, inbox size, replays, and cleanup.
- [ ] Crash tests cover DB commit, Kafka publish, offset commit, and cleanup boundaries.

## 23. Self-Check Questions

1. Why can a transactional outbox still emit the same event multiple times?
2. How does producer idempotence differ from consumer inbox deduplication?
3. Why must `event_id` be generated and stored alongside the outbox row?
4. Why must the inbox insert and database side effect share the same transaction?
5. Why is a unique constraint safer than `SELECT exists` in a dedup flow?
6. If a consumer commits to the DB yet crashes before committing its Kafka offset, what happens on restart?
7. Why must inbox retention cover the longest replay horizon?
8. What are the benefits of rebuilding projections with a new consumer group?
9. Which metadata must a DLT replay preserve and which metadata should it add anew?
10. Why must replays preserve Kafka keys and aggregate sequences?
11. How does polling outbox cleanup differ from CDC outbox cleanup?
12. Why shouldn't Kafka consumer offsets serve as the watermark for deleting outbox rows?
13. What conditions must be met before dropping an outbox partition?
14. Why do archives need manifests/checksums and restore tests?
15. When can inbox markers be safely cleaned up?

## References

- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html): Outbox Event Router config, event ID, aggregate key, and payload.
- [Debezium — PostgreSQL Connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html): logical decoding, replication slots, source offsets, and WAL retention.
- [Debezium — MySQL Connector](https://debezium.io/documentation/reference/stable/connectors/mysql.html): binlog, GTID, and CDC connector recovery.
- [Apache Kafka — Producer Configurations](https://kafka.apache.org/documentation/#producerconfigs): idempotent producer and delivery settings.
- [Apache Kafka — Transactions](https://kafka.apache.org/documentation/#transactions): atomic writes and consume-transform-produce in Kafka.
- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): `auto.offset.reset`, committed offsets, and isolation level.

> The outbox ensures business changes and events are written in the same database transaction; the inbox protects consumer side effects from duplicates. Replays must preserve event identity and ordering, and cleanup should only run once source progress, replay horizons, and archives are verified safe.
