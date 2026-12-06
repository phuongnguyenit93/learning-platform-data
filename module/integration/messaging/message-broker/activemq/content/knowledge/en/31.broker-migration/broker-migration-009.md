# Reconciling Counts, Duplicate Messages, Ordering, and Post-Migration Latency

> **Chapter:** Broker Migration  
> **Scope:** Verifying data integrity and business behavior after shifting message flows between ActiveMQ Classic and Artemis or between two brokers of the same kind. Focuses on event reconciliation, detecting missing/duplicate messages, checking per-key ordering, and measuring post-cutover latency. Never assume message IDs, queue counters, or global ordering remain unchanged after migration.

## 1. Why Comparing Queue Sizes Alone Is Not Enough

After migration, seeing 12,000 messages in the source queue and 12,000 in the target queue does not prove the data matches. The two queues might hold two different sets of events that happen to total the same count. Conversely, fewer messages in the target queue does not automatically mean data loss: consumers may have processed part of the backlog during cutover, some messages may have expired, or topic subscriptions may follow different semantics.

You must reconcile by **stable business event identity** against an explainable cutover boundary.

Consider an Order system where producers emit events to `orders.events`. During broker migration:

- A message might be copied/replayed to the new broker and appear twice.
- An old consumer might have received a message without committing, while the new broker also received a replay copy.
- `JMSMessageID` can change because providers assign fresh IDs on republish.
- Changed consumer concurrency can alter processing order compared to before.
- The new queue might start receiving live messages while legacy data is still importing.
- Pause times, replays, and backlog catch-up raise latency even when final counts match.

Check at least four dimensions:

| Reconciliation Dimension | Question | Primary Evidence |
| --- | --- | --- |
| **Count / event set** | Are any events missing or unexpected on target? | Stable event IDs, cutover watermark, source/target manifests |
| **Duplicates** | Was the same event stored or processed multiple times? | Event IDs, delivery counts, idempotency/inbox records |
| **Ordering** | Were events for the same aggregate/key inverted or missing sequences? | Producer-assigned ordering keys and sequence numbers |
| **Latency** | Post-cutover, how long do messages take to reach consumers and complete business work? | Producer timestamps, receive/process/commit timestamps, p50/p95/p99 |

**Principle:** queue metrics help narrow down issues; event-level reconciliation is what proves business data matches.

## 2. Establishing the Cutover Boundary and Datasets to Reconcile

### 2.1. Pick a Reproducible Watermark

Before shifting traffic, establish a watermark for each producer partition or ordering key. A watermark is the final sequence emitted by the producer and confirmed by the source broker prior to closing the stream.

Example:

```text
producerId       partition   lastCommittedSequence
orders-api-01    0            845120
orders-api-01    1            912044
orders-api-02    0            501992
orders-api-02    1            488120
```

Never rely on a single wall-clock timestamp as a watermark across multiple producer instances with potential clock skew or retries. Per-producer/partition sequences make gaps and duplicates far easier to detect.

Controlled cutover flow:

1. Stop or shift producer ingress per plan; record the timestamp and final watermark.
2. Stop consumers or wait for open transactions to finish per runbook.
3. Capture the source manifest: event ID, ordering key, sequence, payload hash, destination, and migration-eligible state.
4. Separate pending, delivering/in-flight, scheduled, expired, and DLQ messages. Never lump them into one number.
5. Resolve in-flight: commit/ACK, roll back/redeliver, or explicitly log unresolved items before moving.
6. Import/replay to the target broker; record run IDs and per-batch outcomes.
7. Enable target consumers/producers strictly in the agreed order; capture the target manifest and processing start time.
8. Keep the source read-only/fenced until acceptance criteria pass or the rollback window closes.

If producers/consumers cannot be paused, you need a dual-write/CDC protocol or sequenced capture log with watermarks. You cannot obtain a consistent snapshot merely by polling queue counts while messages are continuously sent, received, and ACKed.

### 2.2. Separating Message States

Reconciliation must clearly distinguish what state each event belongs to:

| Set | Definition | Post-Migration Expectation |
| --- | --- | --- |
| **Committed at source** | Accepted by source broker under chosen durability guarantees | Present in source manifest or accounted for by terminal state |
| **Pending** | Not yet acknowledged by a consumer | Normally must migrate/replay if in scope |
| **Delivering/in-flight** | Dispatched by broker, awaiting ACK/commit | Must be resolved or tracked separately; never treated as plain pending |
| **Acknowledged** | Confirmed by consumer | Never replay unless an intentional business replay is requested |
| **Scheduled** | Scheduled for future delivery | Preserve due times/expiration semantics or handle separately |
| **Expired** | Expired per policy | Not expected to replay as valid live messages |
| **Dead-letter/quarantine** | Moved to error storage | Reconcile separately; never blindly re-inject into main stream |
| **Filtered/excluded** | Excluded per approved migration scope | Must have documented rules and explainable counts |

**Never sum all states and compare against queue size.** Scheduled messages may not count toward pending identically across brokers; topics multiply copies per subscription; in-flight counts may be tracked separately. Your manifest must explicitly state which classes are in scope.

### 2.3. Queues and Topics Have Different Counting Units

- For a **queue**, each event routes to the queue per destination semantics, and competing consumers split processing.
- For a **topic**, each durable subscription typically holds its own queue/backlog. One publication can generate one copy per durable subscription; you cannot compare total queued messages on broker A directly against total published events on broker B.
- Artemis multicast addresses hold per-subscription queues; Classic durable topic subscriptions also maintain independent states.
- Non-durable subscriptions typically drop backlogs while offline; if zero loss across offline gaps is required, verify durable/shared subscription semantics.

For topics, manifests must key identities by `topic/address + subscription identity`, not topic name alone. With three durable subscribers, reconcile three separate subscription streams.

## 3. Use Stable Event IDs; Never Rely on JMSMessageID

### 3.1. Distinct IDs Serve Distinct Purposes

| Field | Generated By | Stable Across Republish/Migration? | Used For |
| --- | --- | --- | --- |
| `JMSMessageID` | JMS provider/broker | **Not guaranteed**; new broker may mint a new ID | Tracing a message instance within one broker |
| `JMSCorrelationID` | Application or caller | Contract-dependent; usually links request/reply | Correlating related messages |
| `eventId` | Application/producer | **Must remain unchanged** across retries, replays, and migration | Deduplication and business reconciliation |
| `producerId + partition + sequenceNo` | Producer | Must remain stable within stream | Detecting gaps, duplicates, and ordering |
| `payloadSha256` | Producer/canonicalizer | Stable only if bytes/canonicalization match | Detecting payload mutation/corruption |

An event can have different `JMSMessageID`s on source and target while remaining the exact same event if `eventId` matches. Never treat a different `JMSMessageID` as a brand-new business event, nor treat two messages sharing `JMSCorrelationID` as duplicates.

### 3.2. Metadata to Attach to Messages

A minimal event envelope should include:

```json
{
  "eventId": "01JORDER8Z5K5M3WQ8S7V0F3X1A",
  "eventType": "OrderCreated",
  "producerId": "orders-api-01",
  "partition": 0,
  "orderingKey": "order-7842",
  "sequenceNo": 845120,
  "eventCreatedAt": "2026-11-17T08:30:12.450Z",
  "schemaVersion": 3,
  "payload": {
    "orderId": "7842"
  }
}
```

If body schemas cannot be modified, place reconciliation metadata in JMS properties:

- `eventId`: unique stable ID for a business event.
- `producerId`, `partition`, `sequenceNo`: locates the event within its stream.
- `orderingKey`: key requiring order preservation (order ID, account ID, etc.).
- `eventCreatedAtEpochMs`: producer creation timestamp; used to measure age if clocks are synced.
- `payloadSha256`: hash of payload bytes under a clear canonicalization rule.
- `schemaVersion`: identifies transforms/compatibility.

Never put PII or secrets into properties merely for easier reconciliation; properties often show up in logs, consoles, and metric labels.

### 3.3. Java Jakarta JMS: Sending Stable Identity and Hash

Java 17+ example with payload serialized as UTF-8 bytes. Hashes must be computed over **the exact contract bytes**; if JSON field order varies across serializers, canonicalize before hashing.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;

import jakarta.jms.MessageProducer;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class MigrationMessageMetadata {

    public static String sha256(byte[] payload) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(payload);
        return HexFormat.of().formatHex(digest);
    }

    public static void send(
            Session session,
            MessageProducer producer,
            String json,
            String eventId,
            String producerId,
            int partition,
            String orderingKey,
            long sequenceNo,
            int schemaVersion) throws Exception {

        byte[] payload = json.getBytes(StandardCharsets.UTF_8);
        TextMessage message = session.createTextMessage(json);

        message.setStringProperty("eventId", eventId);
        message.setStringProperty("producerId", producerId);
        message.setIntProperty("partition", partition);
        message.setStringProperty("orderingKey", orderingKey);
        message.setLongProperty("sequenceNo", sequenceNo);
        message.setLongProperty(
                "eventCreatedAtEpochMs", Instant.now().toEpochMilli());
        message.setIntProperty("schemaVersion", schemaVersion);
        message.setStringProperty("payloadSha256", sha256(payload));

        producer.send(message);
    }
}
```

This send helper does not manage transaction mode itself. If the session is transacted, the producer must commit; only record `source_committed` in the manifest after commit confirmation. If commit times out with an unknown outcome, mark `commit_unknown` and reconcile `eventId` before retrying.

**Never use timestamps as sequences.** Concurrent producers can emit identical timestamps, or clocks can skew. Sequences must be issued per producer partition or ordering key with proper coordination.

## 4. Designing a Traceable Reconciliation Manifest

### 4.1. One Observation per Stage

Do not merely record "source count = 100, target count = 100". Record event observations across stages:

| Stage | Example | Meaning |
| --- | --- | --- |
| `source_pending` | Event waiting in source queue at watermark | Within migration scope |
| `source_inflight` | Dispatched yet unACKed | Must be resolved separately |
| `source_dlq` | Event in source DLQ | Migrated per separate DLQ plan |
| `target_imported` | Event written to target queue | Confirms import/replay |
| `target_delivered` | Received by target consumer | Does not yet mean business commit |
| `target_processed` | Business result committed | Business terminal success |
| `excluded` | Excluded per approved rule | Explains intentional differences |

Each observation should capture `migrationRunId`, logical destination, broker side, stage, `eventId`, `producerId`, partition, ordering key, sequence, payload hash, timestamp, `JMSMessageID`, `JMSRedelivered`, and delivery count if provider-supported.

Keep `target_delivered` and `target_processed` separate. If a consumer receives a message and rolls back, a delivery observation may exist even though business work never committed. An audit DB independent of the JMS transaction may log attempts despite JMS rollbacks; never label those attempts as processed.

### 4.2. Illustrative PostgreSQL Schema

```sql
CREATE TABLE migration_observation (
    observation_id       BIGSERIAL PRIMARY KEY,
    migration_run_id    TEXT NOT NULL,
    logical_destination TEXT NOT NULL,
    broker_side         TEXT NOT NULL,
    stage               TEXT NOT NULL,
    event_id            TEXT NOT NULL,
    producer_id         TEXT,
    partition_id        INTEGER,
    ordering_key        TEXT,
    sequence_no         BIGINT,
    payload_sha256      CHAR(64),
    jms_message_id      TEXT,
    jms_redelivered     BOOLEAN,
    delivery_count      INTEGER,
    event_created_at    TIMESTAMPTZ,
    observed_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at        TIMESTAMPTZ
);

CREATE INDEX idx_migration_event
    ON migration_observation (
        migration_run_id, logical_destination, event_id
    );

CREATE INDEX idx_migration_stage
    ON migration_observation (
        migration_run_id, broker_side, stage
    );

CREATE INDEX idx_migration_order
    ON migration_observation (
        migration_run_id, logical_destination,
        producer_id, partition_id, ordering_key, sequence_no
    );
```

This table stores **multiple observations** for an event across stages and delivery attempts. Do not place a naive unique constraint on `event_id` alone, as that would discard evidence of duplicates. To guard against duplicate audit writes during audit retries, add a dedicated idempotent `observation_key` per measurement/stage/attempt.

In large systems, partition the table by `migration_run_id` or time, enforce shorter retention on raw observations, and retain aggregates longer. Restrict read access since the table can contain event IDs, correlation IDs, and sensitive metadata.

### 4.3. Reconciling Counts by Stage

```sql
SELECT
    broker_side,
    stage,
    logical_destination,
    COUNT(*) AS observation_rows,
    COUNT(DISTINCT event_id) AS distinct_events
FROM migration_observation
WHERE migration_run_id = 'cutover-2026-11-17'
GROUP BY broker_side, stage, logical_destination
ORDER BY logical_destination, broker_side, stage;
```

`observation_rows` may exceed `distinct_events` because an event can have multiple delivery attempts or observation retries. To count stored message instances in a queue, snapshot stages must be recorded **once per stored instance at snapshot time**, not per consumer delivery.

Compute missing event IDs from source pending:

```sql
WITH source_set AS (
    SELECT DISTINCT event_id
    FROM migration_observation
    WHERE migration_run_id = 'cutover-2026-11-17'
      AND broker_side = 'source'
      AND stage = 'source_pending'
      AND logical_destination = 'orders.events'
),
target_set AS (
    SELECT DISTINCT event_id
    FROM migration_observation
    WHERE migration_run_id = 'cutover-2026-11-17'
      AND broker_side = 'target'
      AND stage = 'target_imported'
      AND logical_destination = 'orders.events'
)
SELECT event_id
FROM source_set
EXCEPT
SELECT event_id
FROM target_set;
```

This returns event IDs present in the source manifest yet absent from the target import manifest. Run the reverse query `target_set EXCEPT source_set` to detect out-of-scope events or overlapping replay runs.

If source manifests cover both `source_pending` and `source_inflight`, resolve those two stages separately before comparing. Never include already-acknowledged or expired events in the expected target set unless the migration contract explicitly mandates replaying them.

### 4.4. Detecting Duplicates in Target

```sql
SELECT
    logical_destination,
    event_id,
    COUNT(*) AS stored_instances
FROM migration_observation
WHERE migration_run_id = 'cutover-2026-11-17'
  AND broker_side = 'target'
  AND stage = 'target_imported'
GROUP BY logical_destination, event_id
HAVING COUNT(*) > 1
ORDER BY stored_instances DESC;
```

These are **duplicate message instances** at import snapshot. To find duplicate business processing, query stage `target_processed` and ensure each event produces only one valid business commit; audit attempts may repeat, requiring an idempotency key on the business/inbox table.

### 4.5. Detecting Payload Mismatches

```sql
SELECT
    s.event_id,
    s.payload_sha256 AS source_hash,
    t.payload_sha256 AS target_hash
FROM migration_observation s
JOIN migration_observation t
  ON t.migration_run_id = s.migration_run_id
 AND t.logical_destination = s.logical_destination
 AND t.event_id = s.event_id
WHERE s.migration_run_id = 'cutover-2026-11-17'
  AND s.broker_side = 'source'
  AND s.stage = 'source_pending'
  AND t.broker_side = 'target'
  AND t.stage = 'target_imported'
  AND s.payload_sha256 IS DISTINCT FROM t.payload_sha256;
```

Hash differences can result from payload mutation, encoding changes, or non-canonical serialization. Verify hashes are calculated on identical representations; never "patch" hashes just to make reports green. If migration includes an approved schema transform, record `source_hash`, `target_hash`, transform version, and mapping to validate by contract rather than demanding identical hashes.

## 5. Reconciling Duplicate Messages: Distinguishing Three Kinds of Duplicates

The term "duplicate" often conflates three distinct phenomena:

1. **Duplicate instance:** multiple stored copies carrying the same `eventId` inside one queue/target subscription.
2. **Duplicate delivery:** the same message redelivered multiple times due to rollbacks, timeouts, or connection drops; normal at-least-once behavior.
3. **Duplicate business effect:** the same event causing business side effects to commit multiple times; a bug that must be blocked by idempotency.

| Observation | Migration Bug? | Remediation |
| --- | --- | --- |
| One `eventId`, two `JMSMessageID`s at target import | Possible duplicate instance from replay; check manifest | Deduplicate by `eventId` if contract allows |
| Same `JMSMessageID`, `JMSRedelivered=true` on retry | Typically redelivery, not two stored copies | Inspect rollbacks/ACKs and delivery counts |
| Two inserts of same `eventId` into business table | Duplicate business effect | Unique constraint/inbox idempotency, reconcile side effects |
| Same `eventId` with differing payload hashes | Severe data mismatch or unrecorded transform | Halt replay, inspect source/target bytes and schemas |
| Same `eventId` across multiple durable topic subscriptions | Potentially valid pub/sub semantics | Reconcile per individual subscription identity |

### 5.1. Consumer-Side Idempotency

Example PostgreSQL inbox schema:

```sql
CREATE TABLE processed_event (
    event_id       TEXT PRIMARY KEY,
    payload_sha256 CHAR(64) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Inside the same DB transaction as the business update, insert `eventId` before applying side effects:

```sql
INSERT INTO processed_event(event_id, payload_sha256)
VALUES (:event_id, :payload_sha256)
ON CONFLICT (event_id) DO NOTHING;
```

The application must inspect the affected row count:

- Insert succeeded: fresh event; proceed with business updates inside the same DB transaction.
- Conflict: event already processed; compare hashes. If hashes match, safely skip duplicate delivery; if hashes differ, raise an incident rather than silently ignoring.
- Business updates and inbox insert must commit in the same DB transaction to avoid marking an event processed before side effects complete.

Local JMS transactions and DB transactions are **not automatically atomic** together. Where two-resource atomicity is required, use XA/JTA or transactional inbox/outbox patterns; when using an inbox, coordinate consumer ACK/retries so messages are not lost if DB commits yet JMS commit fails.

## 6. Reconciling Ordering: Verify Only Where Ordering Is Contracted

### 6.1. Do Not Assume Global Ordering

Increasing consumer concurrency, using prefetch, retrying messages, or switching brokers can alter queue-wide observed order. Multiple producers also lack a natural total order.

Usually ordering is only required per **ordering key**:

- `orderId`: events belonging to the same order.
- `accountId`: balance changes on the same account.
- `aggregateId`: an aggregate's event stream.
- `partition`: a producer-serialized shard/partition.

Valid example:

```text
order-100:  sequence 1 -> 2 -> 3 -> 4
order-200:  sequence 1 -> 2 -> 3

Interleaving across orders does not matter:
order-100/1, order-200/1, order-200/2,
order-100/2, order-100/3, order-200/3, order-100/4
```

Violation example if the contract requires per-`orderId` order:

```text
order-100: 1 -> 3 -> 2 -> 4
                 ^ inversion
```

Use producer-issued `sequenceNo` for the same ordering key; never rely on `JMSMessageID` or timestamps to infer ordering.

### 6.2. Queries to Detect Inversions

If an audit table logs every successful business processing step:

```sql
WITH ordered_events AS (
    SELECT
        logical_destination,
        ordering_key,
        producer_id,
        partition_id,
        event_id,
        sequence_no,
        processed_at,
        LAG(sequence_no) OVER (
            PARTITION BY logical_destination,
                         ordering_key,
                         producer_id,
                         partition_id
            ORDER BY processed_at, observation_id
        ) AS previous_sequence
    FROM migration_observation
    WHERE migration_run_id = 'cutover-2026-11-17'
      AND broker_side = 'target'
      AND stage = 'target_processed'
)
SELECT *
FROM ordered_events
WHERE sequence_no < previous_sequence
ORDER BY logical_destination, ordering_key, processed_at;
```

Gap detection query (valid only when sequences are strictly contiguous per partition/key without valid filtering):

```sql
WITH ordered_events AS (
    SELECT
        ordering_key,
        producer_id,
        partition_id,
        sequence_no,
        LAG(sequence_no) OVER (
            PARTITION BY ordering_key, producer_id, partition_id
            ORDER BY sequence_no
        ) AS previous_sequence
    FROM migration_observation
    WHERE migration_run_id = 'cutover-2026-11-17'
      AND broker_side = 'target'
      AND stage = 'target_processed'
)
SELECT *
FROM ordered_events
WHERE previous_sequence IS NOT NULL
  AND sequence_no > previous_sequence + 1;
```

If events were filtered, expired, or haven't reached consumers yet, a gap does not necessarily mean lost data. Check against source manifests/watermarks before concluding. When multiple producers emit for the same ordering key, you need a shared sequencer/partition owner; per-producer sequences do not create a total order across producers.

### 6.3. Post-Cutover Sequence Checks

For each ordering key/partition, produce a summary table:

| Key | Source Last Sequence | Target Max Sequence | Missing Sequence | Inversion | Conclusion |
| --- | ---: | ---: | --- | --- | --- |
| `order-100` | 120 | 120 | None | None | PASS |
| `order-200` | 88 | 88 | 86 | None | Investigate gap |
| `account-9` | 501 | 501 | None | 500 before 499 | Investigate inversion |

Never demand global order across keys if business contracts do not require it. If total order is truly required, maintain an appropriate single-consumer/partition serialization strategy; scaling consumers cannot preserve global ordering.

## 7. Measuring Post-Migration Latency

### 7.1. Breaking Latency into Segments

Do not just measure "message timestamp to now". Track these timestamps:

- `eventCreatedAt`: producer created the business event.
- `sourceAcceptedAt` (if captured): source broker confirmed message receipt.
- `targetImportedAt`: event written to target.
- `consumerReceivedAt`: target consumer received the message.
- `businessCommittedAt`: business side effects committed.

From these, compute:

```text
migration_gap = targetImportedAt - sourceAcceptedAt
queue_wait    = consumerReceivedAt - targetImportedAt
handler_time  = businessCommittedAt - consumerReceivedAt
end_to_end    = businessCommittedAt - eventCreatedAt
```

Timestamps must rely on synchronized clocks (NTP/PTP) or a reliable timebase. Clock skew between source/target hosts can produce negative or distorted latencies; never "clamp to 0" and call the metrics valid. For handler duration inside a single process, use `System.nanoTime()`.

### 7.2. Broker Timestamps Are Not Business Event Times

`JMSTimestamp` is set by the provider upon send per delivery timestamp settings. When replayed to a new broker, broker timestamps can change. Therefore:

- Preserve producer-created `eventCreatedAt` inside a custom property/body.
- Store `sourceAcceptedAt` and `targetImportedAt` in external audits if measuring migration gaps.
- Never overwrite `eventCreatedAt` with replay timestamps.
- Record `replayAt`/`migrationRunId` separately to distinguish original business event age from replay age.

### 7.3. Percentiles and Baselines

Measure at minimum:

| Metric | Meaning |
| --- | --- |
| End-to-end p50/p95/p99 | Time from event creation to business commit |
| Queue wait p50/p95/p99 | Time from target import to consumer receive |
| Handler duration p50/p95/p99 | Consumer processing duration |
| Oldest message age | Age of the oldest unprocessed message |
| Migration gap | Time from source acceptance to target import |
| ACK/commit rate | Completed messages per second |
| Redelivery rate | Fraction of non-initial delivery attempts |

Never rely solely on averages; p99 can degrade severely even while averages look fine. Compare against pre-migration baselines under equal workloads, payload sizes, consumer concurrency, persistence, and downstream capacity.

PostgreSQL query for end-to-end p50/p95/p99:

```sql
SELECT
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (processed_at - event_created_at)) * 1000
    ) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (processed_at - event_created_at)) * 1000
    ) AS p95_ms,
    percentile_cont(0.99) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (processed_at - event_created_at)) * 1000
    ) AS p99_ms
FROM migration_observation
WHERE migration_run_id = 'cutover-2026-11-17'
  AND broker_side = 'target'
  AND stage = 'target_processed'
  AND event_created_at IS NOT NULL
  AND processed_at IS NOT NULL;
```

Exclude records missing timestamps, inspect for clock skew, and compare strictly within matching cohorts. An older replayed batch will naturally show high end-to-end age even when target broker queue wait is tiny; report these two metrics separately.

## 8. Java Consumer: Accurately Recording Delivery and Business Completion

The example below illustrates reading metadata and timing handler duration. `businessStore.processIdempotently(...)` represents an inbox/idempotent DB transaction; only record `target_processed` after the business transaction commits.

```java
import java.time.Instant;

import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageListener;

public final class ReconciliationListener implements MessageListener {

    private final BusinessStore businessStore;
    private final AuditStore auditStore;

    public ReconciliationListener(
            BusinessStore businessStore,
            AuditStore auditStore) {
        this.businessStore = businessStore;
        this.auditStore = auditStore;
    }

    @Override
    public void onMessage(Message message) {
        long started = System.nanoTime();

        try {
            String eventId = message.getStringProperty("eventId");
            String producerId = message.getStringProperty("producerId");
            String orderingKey =
                    message.getStringProperty("orderingKey");
            long sequenceNo = message.getLongProperty("sequenceNo");
            String payloadHash =
                    message.getStringProperty("payloadSha256");

            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing stable eventId");
            }

            boolean redelivered = message.getJMSRedelivered();
            int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                    ? message.getIntProperty("JMSXDeliveryCount")
                    : -1; // Never infer delivery count solely from redelivered flag.

            Instant receivedAt = Instant.now();

            // Record attempt separately; attempts can repeat on JMS rollback.
            auditStore.recordDeliveryAttempt(
                    eventId, producerId, orderingKey, sequenceNo,
                    payloadHash, message.getJMSMessageID(),
                    redelivered, deliveryCount, receivedAt);

            // Must be idempotent by eventId. Method returns after DB commit.
            businessStore.processIdempotently(
                    eventId, payloadHash, message);

            long handlerNanos = System.nanoTime() - started;
            auditStore.recordBusinessCommitted(
                    eventId, Instant.now(), handlerNanos);

        } catch (JMSException exception) {
            throw new IllegalStateException(
                    "Cannot read JMS metadata", exception);
        } catch (RuntimeException exception) {
            // With a transacted listener container, let exception propagate
            // so the container rolls back per configuration.
            throw exception;
        }
    }
}
```

This listener illustrates a transacted Spring/JMS container pattern. With `AUTO_ACKNOWLEDGE`, exception and redelivery semantics vary by provider; to ACK strictly after processing, configure a transacted session/container and verify rollback behavior.

`AuditStore` should record attempts outside the business completion transaction. If the audit store commits independently and the JMS transaction rolls back, an event can legitimately accumulate multiple attempt rows. However, never record business completion prior to the actual business DB transaction commit.

**Transaction boundary note:** local JMS transactions and separate DB transactions are not atomic together. If `businessStore` uses a DB and the listener uses a local JMS transaction, a crash between DB commit and JMS commit causes redelivery; the unique inbox key prevents duplicate work. For true cross-resource atomicity, design XA/JTA with tested recovery or use outbox/inbox patterns.

## 9. Distinguishing Broker Metrics Between Classic and Artemis

Do not map counter names 1:1 assuming identical semantics.

| Goal | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Messages waiting in queue | `QueueSize` | `MessageCount` |
| Dispatched yet unACKed messages | `InFlightCount` | `DeliveringCount` |
| Active consumers | `ConsumerCount` | `ConsumerCount` |
| Messages added | `EnqueueCount` | `MessagesAdded` |
| Messages acknowledged | `DequeueCount` | `MessagesAcknowledged` |
| Inspecting payloads | JMX QueueView/browser or JMS `QueueBrowser` | Console/Jolokia/`QueueControl` browse or JMS `QueueBrowser` |

Broker counters are diagnostic signals, not substitutes for event manifests. `QueueSize` and `MessageCount` may account differently for scheduled, paged, or in-flight states. Queue names may also change when moving from Classic destinations to Artemis addresses + queues.

For **topics**, measure each durable subscription/queue individually. Never compare a single topic publish count to the sum across multiple subscription queues without accounting for fan-out multipliers.

## 10. Post-Migration Acceptance Criteria

Acceptance criteria must be locked by business and operations owners before cutover. The template below shows structure, not universal SLAs:

| Check | Sample PASS Condition | On FAIL |
| --- | --- | --- |
| Event coverage | Every in-scope event in source manifest has a target observation or explained terminal state | Halt traffic expansion; locate missing event IDs |
| Unexpected target events | Zero out-of-scope events except newly opened producer writes past watermark | Check for dual-write, replay overlap, wrong destinations |
| Duplicate stored instances | Zero duplicates beyond approved replay/at-least-once tolerances | Halt replay; deduplicate by event ID |
| Business duplicate effects | Unique inbox/business keys prevented repeated side effects | Reconcile and remediate business data |
| Payload integrity | Hashes match, or transform versions/mappings are approved | Stop consumers on mismatched events |
| Ordering | Zero gaps/inversions within contracted ordering scopes | Inspect partitioning, message groups, consumer concurrency |
| Latency | p95/p99 within agreed SLOs post warm-up | Throttle ingress, scale bottlenecked capacity |
| DLQ/expiry | Counts and causes explained, no unexpected spikes | Inspect redelivery policies/schemas/consumers |
| Recovery | Reconnects/restarts drop zero events and cause zero duplicate business effects | Keep source fenced, roll back, or run targeted reconciliation |

Do not demand zero duplicate deliveries in an at-least-once system across valid rollbacks/reconnects. The critical goal is **zero duplicate business effects** and full accounting of any duplicate instances.

### 10.1. Phased Gates

Acceptance can be staged into gates:

- **Gate 1 — Import:** source manifest matches target imported; payload hashes valid; zero unexplained missing IDs.
- **Gate 2 — Canary processing:** small batch processes cleanly; per-key ordering and idempotency pass.
- **Gate 3 — Traffic ramp:** ramp traffic in steps; monitor ACK rates, queue age, p95/p99, and DLQs.
- **Gate 4 — Source retirement:** retire source only after backlogs/in-flight resolve, audit completes, and rollback window closes.

If Gate 1 fails, never open target consumers to full traffic. If Gate 2/3 detects duplicates or ordering violations, throttle/close traffic and keep the source reconcilable.

## 11. Step-by-Step Reconciliation Runbook

1. **Lock scope:** source/target brokers, destination mappings, durable subscriptions, message classes, and migration run ID.
2. **Lock watermarks:** per producer/partition; capture source committed, pending, in-flight, DLQ, scheduled, and expired.
3. **Build source manifest:** event ID, sequence, ordering key, payload hash, and original destination.
4. **Transfer data:** log batch IDs, source counts, target accepted counts, retries/exceptions, and checkpoints.
5. **Build target manifest:** same observation schema at stage `target_imported`.
6. **Compute set differences:** source minus target for missing; target minus source for unexpected.
7. **Check duplicates:** target duplicate instances; duplicate deliveries; business duplicate effects.
8. **Check payloads:** hashes or approved transform mappings per event ID.
9. **Check order:** sequence gaps/inversions per ordering key/partition.
10. **Check latency:** migration gap, queue wait, handler time, end-to-end p50/p95/p99.
11. **Run canary and traffic ramp:** enforce acceptance gates; halt immediately on unexplained loss, payload mismatch, or business duplicates.
12. **Archive evidence:** query results, manifests, dashboards, change tickets, operators, timestamps, and decisions.
13. **Retire source:** after business owner sign-off and rollback window closure.

## 12. Mistakes That Skew Migration Reports

- **Comparing queue sizes only:** two queues with equal counts can hold completely different event IDs.
- **Using `JMSMessageID` as primary key:** new brokers can mint new IDs on republish.
- **Treating every redelivery as a duplicate message:** redelivery is another delivery attempt of the same message.
- **Confusing duplicate instances with duplicate business effects:** idempotent consumers prevent repeated side effects.
- **Checking global order:** multiple producers/consumers have no global order contract.
- **Using timestamps as sequences:** clock skew and concurrent producers corrupt order.
- **Ignoring durable topic subscriptions:** fan-out makes queue counts differ from publish counts.
- **Lumping in-flight into pending:** hides whether events were already handed to consumers.
- **Counting ACKs as business completions:** ACKs can fire before DB commits if transaction boundaries are wrong.
- **Measuring latency via `JMSTimestamp` after replay:** broker timestamps may reset on replay.
- **Tracking averages instead of p95/p99:** hides tail latency degradation.
- **Running source and target consumers concurrently without idempotency:** causes duplicate processing during overlaps.
- **Deleting source as soon as target counts match:** lacks event-level proof and violates the rollback window.

## 13. Reconciliation Completion Checklist

- [ ] Destination mappings and individual durable topic subscriptions defined.
- [ ] Migration run ID and per-producer/partition watermarks established.
- [ ] Source manifest separates pending, in-flight, acknowledged, scheduled, expired, and DLQ.
- [ ] Every business event carries a stable `eventId`, independent of `JMSMessageID`.
- [ ] Producer/consumer observations capture sequence, ordering key, and payload hash.
- [ ] Source minus target and target minus source queries executed.
- [ ] Duplicate instances, duplicate deliveries, and duplicate business effects reported separately.
- [ ] Payload mismatches investigated or covered by approved transform mappings.
- [ ] Ordering verified per key/partition without imposing unfounded global ordering.
- [ ] p50/p95/p99 latency broken into migration gap, queue wait, and handler time.
- [ ] Clock synchronization and source/target timestamps verified.
- [ ] DLQ, expiry, scheduled, and non-durable topic behaviors reconciled.
- [ ] Canary processing and traffic ramp pass acceptance gates.
- [ ] Business owner signed off before retiring source.
- [ ] Evidence, audits, and rollback window records retained per policy.

## References

1. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): message headers/properties, delivery, acknowledgment, and durable subscriptions.
2. [Jakarta Messaging API — Message](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message): `JMSMessageID`, `JMSCorrelationID`, `JMSTimestamp`, `JMSRedelivered`, and properties.
3. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): destination statistics and queue management.
4. [ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `QueueControl` and address/queue metrics.
5. [ActiveMQ Artemis — Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): broker, address, queue, and runtime metrics.
6. [ActiveMQ Artemis — Clustering](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): routing, redistribution, and topology behavior.
7. [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): `COUNT(DISTINCT ...)` and `percentile_cont`.
