# Connector Recovery and Detecting Source Data Gaps

## Lesson Objectives

CDC (Change Data Capture) reads changes from a database transaction log and converts them into Kafka records. The outbox pattern persists business events into the database in the same transaction as the underlying data, after which a connector emits those events to Kafka. When a worker, task, database, or Kafka experiences an outage, restarting the connector is only safe if saved offset state and source transaction logs remain valid. Beyond recovery, the system must detect missing, duplicate, or delayed events so an operator does not mistake a `RUNNING` connector for a complete data stream.

After this lesson, you will be able to:

- Distinguish worker restarts, task restarts, connector restarts, and source offset recovery.
- Explain the relationship between source database logs, the Connect offset topic, and Kafka output topics.
- Diagnose connector failures caused by workers, tasks, database log retention, schemas, or permissions.
- Recover connectors from saved offsets without arbitrarily deleting state.
- Choose among resuming, snapshotting, backfilling, or creating a new pipeline when source logs no longer retain the required position.
- Design outbox event IDs and aggregate sequences to detect duplicates and gaps.
- Monitor heartbeats, source positions, lag, replication slot/binlog retention, and task status.
- Reconcile source data against Kafka using event IDs, sequences, counts, and checksums.
- Build recovery and replay runbooks and test failure scenarios.

## 1. CDC Flow and State Types Requiring Recovery

A source connector reads changes from a database and writes them to Kafka. With transaction-log-based CDC, the general flow is:

```text
Database transaction
        |
        v
Transaction log (WAL / binlog / redo log / ...)
        |
        v
Source connector task
        |
        +----> Connect source offset
        |          (position read in source)
        v
Kafka producer
        |
        v
Kafka topic
        |
        v
Downstream consumer / projection / warehouse
```

The connector does not simply re-scan tables from scratch on every restart. It needs to know where it left off in the source to resume. In distributed Kafka Connect, source offsets are typically stored in an internal offset topic. Specific connectors may persist positions like binlog file/position, GTID, PostgreSQL LSN, SCN, or a custom structure.

### 1.1. Distinguishing Three Types of Offsets

| State | Stored in | Meaning |
|---|---|---|
| Source connector offset | Connect offset storage (distributed mode typically uses an internal offset topic) | Position the connector read/recorded in the source system |
| Kafka topic offset | Metadata of each Kafka partition | Position where records were appended in the target topic |
| Consumer group offset | Kafka `__consumer_offsets` | Position committed by a consumer group reading the topic |

These three offsets serve three distinct roles. Resetting a consumer group offset does not make a source connector re-read the database transaction log. Deleting a source connector offset does not erase records already written to Kafka. Deleting a Kafka topic does not automatically rewind the source connector to the beginning of the source log.

### 1.2. States Involved in Recovery

During an investigation, examine simultaneously:

- **Database log:** does WAL/binlog/redo log still contain the position the connector needs to read?
- **Source offset:** what source position is Connect persisting for the connector?
- **Connector/task state:** is the task `RUNNING`, `FAILED`, `PAUSED`, or unassigned?
- **Kafka output:** what are the latest partition, offset, event ID, and sequence written?
- **Consumer state:** do downstream consumers have lag, and how far have they committed?
- **Schema/metadata:** can the connector still decode schemas and transaction metadata?

A `RUNNING` connector only indicates the task is active according to the framework. It does not prove every source change was captured, the target topic lost no data, or downstream consumers processed everything.

## 2. How Do Connector, Task, and Worker Differ on Restart?

### 2.1. Worker Restart

A worker is a Kafka Connect process. When a worker stops, distributed Connect can reassign tasks to remaining active workers. Connector configs and source offsets reside in Kafka internal topics, allowing another worker to resume from saved state.

Conditions for failover to work:

- Remaining workers belong to the same Connect cluster and share `group.id`.
- Internal config/offset/status topics remain available.
- Connector plugins and dependencies are installed on the worker receiving the task.
- The new worker can reach the database, Kafka, and required secrets.
- The source log still retains the position from which the connector needs to resume.

Worker restarts usually do not require resetting source offsets. However, the task may restart and re-emit a few records around the last saved offset boundary; downstream must handle duplicates safely.

### 2.2. Task Restart

A task is the connector's unit of execution. A task can fail due to transient errors, database connectivity issues, bad data, schema problems, or plugin bugs. Restarting a task generally preserves the connector config and saved source offsets.

If the error was transient, restarting the task may suffice. If the root cause is a purged source log, expired credentials, or an incompatible schema, repeated restarts will not fix it.

### 2.3. Connector Restart

Restarting a connector stops and starts the connector's tasks under Connect's lifecycle. Use it when a connector needs to reload config or recover from connector-level errors.

Restarting does not mean resetting offsets. If the source offset remains valid, the connector typically resumes from its saved position. If the offset is no longer valid in the source log, the connector may fail on startup.

### 2.4. Pause and Resume

Pausing halts the connector via the Connect API while keeping configs and offsets intact. Resuming lets the connector continue. Pausing is useful before source/target maintenance or planned exercises, but should not be treated as an offset backup mechanism.

### 2.5. Resetting Source Offsets

Resetting/altering source offsets changes where the connector reads from the source. This operation directly impacts data:

- Setting an older offset can replay data and produce duplicates.
- Setting a newer offset can skip source changes and create gaps.
- Deleting offsets can cause the connector to reinitialize or run a snapshot depending on connector/configuration.

Only reset after determining the exact source position, affected data range, and duplicate-handling strategy. Never use an offset reset as a routine restart.

## 3. Source Offsets in Distributed Kafka Connect

### 3.1. Offset Topic

Distributed Connect persists source offsets in the topic configured by `offset.storage.topic`, typically with a `compact` cleanup policy. Offsets are keyed by source partition structures defined by the connector.

Workers read this offset when a task starts to resume from the recorded position. Never read, edit, or delete records in the internal offset topic using regular application consumers/producers.

### 3.2. Connector Identity and Offset Keys

Offsets are bound to connector identity and the source partition structure emitted by the connector. Renaming the connector, changing source identity, modifying identification settings, or switching offset storage can prevent Connect from finding previous offsets as expected.

With Debezium, identity settings such as `topic.prefix`, logical server identity, replication slot, or server ID can affect topics, positions, and how the connector reads the source. Exact semantics depend on the database connector and Debezium version.

Never change connector name, topic prefix, database identity, slot, or offset storage in the same release without understanding how the connector maps source partitions/offsets. Consult connector docs and test in staging.

### 3.3. Source Offsets Are Not Sole Proof of Delivery

Offsets are typically persisted per source task and Connect framework mechanics. Depending on the connector, batching, flush intervals, and crash timing, some records may be re-emitted. For connectors with differing guarantees, read their specific documentation; do not assume every source connector is end-to-end exactly-once.

Design downstream to tolerate duplicates via event IDs or stable business keys. For complete verification, reconcile source events against Kafka records rather than inspecting the offset topic alone.

## 4. Conditions to Resume from the Source Transaction Log

### 4.1. Log Retention Must Be Sufficient

Transaction-log-based source connectors can only resume if the database still retains the required log position. For example:

- MySQL/MariaDB: binlog file/position or GTID must still exist in binary logs.
- PostgreSQL: WAL must remain available to the replication slot/connector.
- SQL Server, Oracle, and others: corresponding log/CDC retention mechanisms must still hold the data to capture.

If the database purges logs older than the connector's source offset, the task cannot simply resume at the lost position. The connector may raise errors about missing log positions, invalidated WAL/slots, or purged binlogs.

### 4.2. Monitoring Replication Slots and WAL on PostgreSQL

With PostgreSQL logical decoding, a replication slot retains WAL required for the consumer. If the slot stays valid and the database keeps WAL, the connector can resume from `confirmed_flush_lsn`. However, an inactive slot kept down for long periods can accumulate WAL and consume disk space.

Inspect slots using a query matching your PostgreSQL version:

```sql
SELECT
    slot_name,
    plugin,
    slot_type,
    database,
    active,
    restart_lsn,
    confirmed_flush_lsn,
    wal_status,
    safe_wal_size
FROM pg_replication_slots;
```

Columns like `wal_status` and `safe_wal_size` depend on PostgreSQL version. If your version lacks them, omit them from the query and consult version-appropriate views/documentation.

Monitor:

- Does the slot exist with the exact name configured in the connector?
- Is the slot active while the connector runs?
- Does `confirmed_flush_lsn` advance over time?
- Is retained WAL growing excessively and pressuring disk?
- Has the slot been invalidated due to WAL retention limits or admin actions?

Never casually drop/recreate a replication slot used by a connector. Doing so can lose the CDC position and force a full re-snapshot/backfill.

### 4.3. Monitoring MySQL Binlogs

With MySQL, the connector needs to read binlogs from a file/position or GTID. If binlogs are purged before the connector resumes, the source position becomes invalid.

Check log status with version-appropriate statements:

```sql
SHOW BINARY LOGS;
SHOW MASTER STATUS;
```

In newer MySQL versions, statement names/metadata may change, such as `SHOW BINARY LOG STATUS`; use the syntax of the running version.

Check:

- Current binlog and list of retained files.
- Database GTID set and connector's saved position.
- Binary log expiration/purge policy.
- Disk capacity and log generation rate.
- Whether the connector has permissions to read binlogs and required metadata.

Set binlog retention longer than the maximum expected outage plus detection, triage, and recovery time. Too-short retention can prevent the connector from catching up after a lengthy outage.

### 4.4. Calculating Retention Headroom

For example, if a system generates 20 GB of binlog/WAL per day and must survive a 3-day outage, minimum retained logs exceed 60 GB—even before bursts, large transactions, and safety buffers. Use peak log rates, not just daily averages.

An operational estimate:

```text
required_log_capacity
  >= peak_log_rate_per_hour
     * (maximum_outage_hours + detection_and_recovery_hours)
     * safety_factor
```

Choose `safety_factor` based on workload volatility, disk capacity, and SLAs. This is a planning estimate, not a substitute for verifying actual database retention policies.

## 5. Diagnosing a Connector After an Incident

Before restarting or resetting, gather state to determine which layer failed.

### 5.1. Check Connector and Task Status

```bash
curl http://connect-1.internal:8083/connectors
curl http://connect-1.internal:8083/connectors/orders-cdc/status
```

Inspect:

- Connector state.
- Task ID, state, and assigned worker.
- Error stack trace if a task is `FAILED`.
- Which worker holds the task.
- Timestamp of the most recent task restart.

Do not inspect only the connector state. A connector can remain registered while its task fails; or the connector might be intentionally paused.

### 5.2. Read Connector Config and Source Offsets

```bash
curl http://connect-1.internal:8083/connectors/orders-cdc/config
curl http://connect-1.internal:8083/connectors/orders-cdc/offsets
```

The source offsets endpoint exists in Kafka Connect versions supporting the offset management REST API. Check your runtime's REST API version. Offset responses follow connector-defined structures; do not interpret a field as an LSN/binlog position without knowing the format.

Save a secret-redacted config, the source offset response, and status before making changes. You will need this baseline to compare after recovery.

### 5.3. Inspect Worker Logs

Look for errors such as:

- Inability to connect to the database or Kafka.
- Authentication/authorization failures.
- Missing or purged source log position.
- Missing, inactive, or invalidated replication slot.
- Invalid binlog/GTID.
- Schema changes or converter/deserializer failures.
- Unloadable plugin classes/dependencies.
- Task timeouts, rebalances, or worker OOMs.
- Offset commit/flush failures.

Record timestamps and connector/task IDs to correlate with database logs and Kafka outputs.

### 5.4. Determine Whether the Connector Is Actually Progressing

Compare over time:

- Is the source position/LSN/GTID/binlog offset advancing?
- Are heartbeat or watermark records emitted?
- Are new records appearing on Kafka output topics?
- Is task record poll/write rate greater than zero when the source has changes?
- Is downstream consumer lag shrinking or growing abnormally?

If a task is `RUNNING` while source position stands still, distinguish between an idle source, a blocked connector, a stalled replication slot, or metrics not reflecting the connector accurately.

## 6. Safe Resume Workflow

When a worker/task fails transiently and the source log remains intact, recovery usually involves fixing the root cause and restarting the task or connector.

### 6.1. Before Restarting

1. Capture connector config, status, source offsets, and failure timestamp.
2. Verify database log retention still contains the offset position.
3. Verify Kafka internal topics and the worker cluster are healthy.
4. Verify plugins, credentials, networking, and ACLs.
5. Confirm the root cause is fixed, e.g., database recovered or secrets rotated.
6. Confirm downstream can handle duplicates.

### 6.2. Restarting the Connector

```bash
curl -X POST http://connect-1.internal:8083/connectors/orders-cdc/restart
```

The restart endpoint may offer options to include tasks depending on Kafka Connect version. For `FAILED` tasks, some versions support restarting a specific task via REST API. Check your API version and response before automating.

After restarting:

- Re-read connector/task status.
- Confirm tasks are running on valid workers.
- Observe source offsets advancing.
- Verify new records on Kafka output topics.
- Watch for duplicates and gaps via event IDs/sequences.
- Confirm lag returns to normal.

Restarting is strictly a lifecycle action. If the root cause remains unresolved, the task may fail again immediately.

### 6.3. Resuming a Paused Connector

```bash
curl -X PUT http://connect-1.internal:8083/connectors/orders-cdc/resume
```

Resuming does not reset offsets. Use it when a connector was intentionally paused and source/target conditions are ready.

## 7. When Source Logs Are Purged or Offsets Are Invalid

This scenario differs completely from a worker crash. If the source transaction log no longer holds the position the connector needs, restarting cannot reconstruct deleted log records.

### 7.1. Do Not Delete Offsets Hoping for Luck

Deleting source offsets can make the connector start according to its default/snapshot behavior. Depending on the connector, results may include:

- Re-snapshotting all captured tables.
- Starting at the current log position and skipping the gap of old changes.
- Failing because the connector refuses to initialize that way.
- Creating duplicate records alongside data already in Kafka.

Never manually delete the offset topic or internal records. Before calling offset reset APIs, understand exactly which operations the connector supports and how it behaves without offsets.

### 7.2. Recovery Options

| Situation | Common resolution | Risks to control |
|---|---|---|
| Source log sufficient, offset valid | Resume from saved offset | Minor duplicates around restart boundary |
| Offset missing, source log still sufficient | Restore offset from backup or use supported connector API | Picking wrong position creates gaps/duplicates |
| Source log purged, current tables intact | Controlled snapshot/rebootstrap or backfill | Snapshot does not recreate lost intermediate event history |
| Full history needed, source log lost | Restore backup/PITR or other audit source, then backfill | High cost and complexity; may not recover every event |
| Kafka output deleted/expired, source data intact | Backfill from source or replay via separate pipeline | Avoid mixing backfill with live stream without a watermark |
| New schema/plugin cannot read old state | Roll back plugin or migrate per connector guide | Offset/schema history may be incompatible |

### 7.3. Snapshots Do Not Equal Full Event History Recovery

Snapshots usually read the current state of captured rows. They restore current table state but cannot reconstruct all intermediate changes that were subsequently overwritten or deleted.

For instance, an order transitioned `NEW -> PAID -> SHIPPED`. If a snapshot reads only the current state `SHIPPED`, downstream cannot deduce exactly when `PAID` and `SHIPPED` happened unless the database retains an audit/outbox/history table storing them.

When business logic requires full event history, retain an outbox/audit log or sufficiently long source backups/logs. Snapshotting current tables does not replace event history.

### 7.4. Snapshotting Then Resuming Streaming

For connectors supporting snapshots, the process must establish a consistent boundary between the snapshot and transaction log streaming. The connector coordinates the snapshot with a source position to avoid missing changes occurring mid-snapshot.

Details vary by connector and database. Never improvise "query table first, start binlog/WAL later" without a consistent snapshot mechanism, because concurrent changes between steps can be dropped or duplicated.

Debezium offers different snapshot modes and incremental snapshot mechanisms across connectors/versions. Check exact version docs before changing `snapshot.mode` or sending signals.

## 8. Offset Management REST API and Controlled Operations

Some Kafka Connect versions expose a REST API to read, alter, or delete source connector offsets. Endpoints and required connector states vary by version; use only after checking runtime documentation.

Common endpoints in supporting versions:

```text
GET    /connectors/{name}/offsets   Read source offsets
PATCH  /connectors/{name}/offsets   Alter source offsets
DELETE /connectors/{name}/offsets   Delete source offsets
```

Not every Connect version supports all of these endpoints. Some operations require the connector to be in `STOPPED` state; endpoints and request bodies must follow your API version's schema.

### 8.1. Sequence Before Altering/Deleting Offsets

1. Read and save current offsets.
2. Pause/stop the connector into the state required by the API.
3. Determine the exact source partition and offset needed.
4. Assess the range of records that will be replayed or skipped.
5. Verify downstream idempotency and capacity for replay volume.
6. Execute `PATCH` or `DELETE` per API version.
7. Start the connector and inspect source position/output.
8. Reconcile event IDs/sequences to confirm no gaps remain.

### 8.2. Never Edit the Internal Offset Topic Manually

The offset topic is internal state managed by Connect. Use supported REST APIs or official connector migration procedures. Modifying records directly can corrupt source partition/offset structures, compaction keys, or recovery state.

### 8.3. When Rewinding Offsets Is Needed

Rewinding offsets to replay is only safe if:

- Source logs still retain data back to the target position.
- The time/event range to replay is known.
- Downstream enforces deduplication/idempotency.
- There is a clear way to know when replay finishes and transitions to the live stream.
- Metrics distinguish replayed events from new events.

When re-emitting into the same topic, new records get new Kafka offsets even when representing the same business events. Event IDs must stay unchanged so downstream detects duplicates.

## 9. Designing Outboxes for Reconciliation and Recovery

The outbox pattern stores events in the database within the same transaction as business updates. CDC connectors read outbox rows and emit them to Kafka.

### 9.1. Why Does an Outbox Improve Recovery?

Transaction logs may only be retained for a limited window. An outbox table with longer retention or archival provides an audit source to reconcile business events, especially after connector outages.

An outbox does not make a connector immune to data loss. It creates a durable event record in the database so the connector can re-read or a backfill process can recover retained events.

### 9.2. Recommended Outbox Schema

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    aggregate_sequence BIGINT NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (aggregate_type, aggregate_id, aggregate_sequence)
);

CREATE INDEX idx_outbox_created_at
    ON outbox_events (created_at);
```

This is a reference PostgreSQL schema. Adjust `UUID`/`JSONB`/`TIMESTAMPTZ` types for your database. The unique constraint on aggregate sequence catches business producers writing duplicate sequences for the same entity.

### 9.3. Business Update and Outbox Insert in the Same Transaction

```sql
BEGIN;

UPDATE orders
SET status = 'PAID', version = version + 1
WHERE order_id = 'ORD-101';

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    aggregate_sequence,
    event_type,
    payload,
    occurred_at
)
VALUES (
    '8c3e7b8e-5d6f-4b4c-8a7e-0c4e5a1b2c3d',
    'Order',
    'ORD-101',
    7,
    'OrderPaid',
    '{"orderId":"ORD-101","status":"PAID"}',
    CURRENT_TIMESTAMP
);

COMMIT;
```

If the transaction commits, both business state and the outbox event exist. If it rolls back, neither is persisted. This eliminates direct dual writes between the database and Kafka on the request path.

### 9.4. Debezium Outbox Event Router

Debezium offers the Outbox Event Router SMT to map outbox rows into Kafka records. Exact settings depend on Debezium version and database connector. A general example:

```properties
transforms=outbox
transforms.outbox.type=io.debezium.transforms.outbox.EventRouter
transforms.outbox.table.field.event.id=event_id
transforms.outbox.table.field.event.key=aggregate_id
transforms.outbox.table.field.event.type=event_type
transforms.outbox.table.field.event.payload=payload
```

Field names and routing options must align with your outbox schema and Event Router version. If the SMT routes topics by `aggregate_type` or event type, document topic and key rules to maintain per-aggregate ordering.

### 9.5. Do Not Clean Up Outbox Rows Too Early

Deleting rows right after the connector emits events can leave no source data for backfill after a prolonged outage. Cleanup designs must consider:

- Whether the source connector has read and committed offsets past the row.
- Maximum outage duration to withstand.
- Investigation and recovery time.
- Downstream retention/replay windows.
- Audit and regulatory requirements.
- Whether archives/backups allow retrieving older events.

You can retain outbox rows in the database for a window and then archive/drop partitions on schedule. Cleanup should rely on reliable watermarks/checkpoints, not row age alone.

## 10. Detecting Gaps Using Event IDs and Sequences

### 10.1. Event IDs Detect Duplicates, Sequences Detect Gaps

Unique event IDs reveal when the same logical event appears multiple times. Monotonically increasing per-aggregate sequences reveal when an event in the chain is missing or arrives out of order.

Example event for an order:

```json
{
  "eventId": "evt-ord-101-7",
  "aggregateType": "Order",
  "aggregateId": "ORD-101",
  "aggregateSequence": 7,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-20T09:30:00Z",
  "data": {
    "status": "PAID"
  }
}
```

If a consumer already processed sequence 5 and then receives 7, sequence 6 may be missing or arriving late. Do not immediately conclude data loss; check ordering, partitions, retries, and event filters first.

### 10.2. Sequences Need a Well-Defined Scope

A global sequence across every row in the database is usually hard to maintain and unnecessary. A common model is per-aggregate/entity sequence:

- `aggregate_id` identifies the entity.
- `aggregate_sequence` increments atomically in the transaction updating the entity.
- The outbox row is written in the same transaction with the new sequence.
- The Kafka key uses `aggregate_id` so events for the same entity route to the same partition under a stable partitioner.

Per-aggregate sequences verify event ordering for a single order or account. They do not establish a global order between two distinct aggregates.

### 10.3. Not Every Jump Is a Lost Event

Sequences can skip numbers when:

- The connector only captures specific tables or operation types.
- An SMT filter drops events conditionally.
- Some sequence increments are consumed by internal updates that emit no events.
- Events route to a different topic.
- A consumer subscribes to only a subset of topics/partitions.
- An event arrives late or retries after a newer event.

For sequence gaps to be meaningful, the contract must specify that every sequence in that scope produces an event the consumer is expected to receive. If filtering exists, maintain a stream-specific sequence or a way to identify skippable sequences.

### 10.4. Persisting Sequence State on the Consumer

Example tables tracking per-aggregate progress:

```sql
CREATE TABLE aggregate_projection_checkpoint (
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    last_sequence BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (aggregate_type, aggregate_id)
);

CREATE TABLE consumed_event_ids (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    aggregate_sequence BIGINT NOT NULL,
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (aggregate_type, aggregate_id, aggregate_sequence)
);
```

Inside one database transaction, the consumer checks event ID/sequence, updates the projection, and updates the checkpoint. Unique constraints prevent two workers from applying the same event due to race conditions or redelivery.

If a projection initializes from a snapshot, seed the checkpoint with the sequence/watermark corresponding to that snapshot. Otherwise, the first post-snapshot event with sequence greater than 1 can trigger a false gap even though earlier events are already reflected in the snapshot.

## 11. Consumer Logic Example for Detecting Duplicates and Gaps

Java pseudocode illustrating the rules:

```java
void handle(OutboxEvent event) {
    Gap detectedGap = database.inTransaction(tx -> {
        long last = tx.loadLastSequence(
            event.aggregateType(), event.aggregateId()
        );

        if (tx.eventAlreadyConsumed(event.eventId())) {
            return null; // Duplicate from replay/redelivery.
        }

        if (event.aggregateSequence() <= last) {
            tx.recordLateOrDuplicate(event);
            return null;
        }

        if (event.aggregateSequence() > last + 1) {
            return new Gap(
                event.aggregateType(), event.aggregateId(),
                last + 1, event.aggregateSequence() - 1
            );
        }

        tx.applyProjection(event);
        tx.insertConsumedEvent(event);
        tx.updateLastSequence(event, event.aggregateSequence());
        return null;
    });

    if (detectedGap != null) {
        // Record gap audit in a separate transaction so it is not rolled back with the handler.
        gapRepository.recordInIndependentTransaction(detectedGap);
        throw new SequenceGapException(event.aggregateId());
    }
}
```

This is pseudocode, not a specific database API. `Gap` and `gapRepository` are illustrative types/adapters. Gaps are written in an independent transaction so investigative audit data is not rolled back when the handler throws an exception. In real implementations, lock the checkpoint row or use optimistic concurrency/versioning so two threads do not process the same aggregate simultaneously. When a sequence gap appears, retry/backoff while waiting for the missing event; if the deadline expires, route to an investigation/backfill queue rather than silently ignoring it.

Never commit Kafka offsets past a gapped record if business policy requires in-order processing. Conversely, throwing exceptions forever without a retry/DLT policy can stall the entire partition. Define clearly how later events are buffered/held and how missing events are replayed.

## 12. Heartbeats, Watermarks, and Source Positions

### 12.1. Heartbeats

Heartbeat records indicate the connector is still emitting liveness/progress signals even when business tables have low write activity. With Debezium, heartbeats can be configured to emit periodic records carrying source metadata depending on connector/version.

Heartbeats help distinguish:

- The source genuinely has no business changes.
- The connector is running yet failing to read/write progress.
- The Kafka output path or task is disrupted.

A heartbeat does not prove every row was captured. It is strictly a liveness/progress signal per connector semantics.

### 12.2. Source Positions and Transaction Metadata

Many CDC connectors include source position metadata such as LSN, binlog file/position, GTID, SCN, transaction ID, or timestamp. Preserve this metadata in records or headers to support:

- Tracing records back to source transactions.
- Comparing where the connector has read against the current database position.
- Detecting stalled offsets.
- Investigating record ordering and transaction boundaries.

Never compare raw LSN/position values across different databases or distinct connector identities as if on one common scale. Source positions are database- and connector-specific formats.

### 12.3. Lag Differs from Gap

**Lag** is the delay between a change occurring at the source and the position processed by the connector/consumer. A **gap** is an expected event or sequence missing from the stream.

A connector with high lag yet zero lost events can catch up and recover completely. Conversely, a connector with zero lag that skipped a range of source logs due to a wrong offset still has a gap.

Never rely on a single lag metric to claim data completeness.

## 13. Reconciling the Source with Kafka

### 13.1. Reconciling by Event ID

With an outbox, event ID is the best reconciliation key between the database and Kafka. An audit job can fetch event IDs in the outbox over a time window and compare them against event IDs observed in the topic/warehouse.

Useful metrics:

- Total outbox rows per time window.
- Unique event IDs observed in Kafka.
- Event IDs missing in Kafka.
- Duplicate event IDs in Kafka.
- Events landed in Kafka but not yet processed downstream.
- Events currently pending or in backfill.

If a topic uses compaction or short retention, scanning the live topic cannot prove no historical events were ever missed. You need an audit store/warehouse or independent consumer checkpoints.

### 13.2. Reconciling by Sequence

For each aggregate, compare:

```text
Database/outbox:  1, 2, 3, 4, 5, 6, 7
Kafka observed:   1, 2, 3,    5, 6, 7
                              ^
                         missing sequence 4
```

If sequence 4 landed on another partition or topic per routing rules, that is not a system-wide gap. Audits must understand the routing contract and consumer scope.

### 13.3. Reconciling by Counts / Checksums

When event IDs/sequences are unavailable, compare counts, aggregate sums, or checksums per partition/time window. This detects overall discrepancies though it does not pinpoint which exact event is missing.

Examples:

- Row counts per day and event type.
- Total monetary amounts per currency and day.
- Min/max timestamps.
- Checksums bucketed by primary key.
- Insert/update/delete counts per operation.

Counts can legitimately differ due to filters, tombstones, snapshots, retention, or differing capture timestamps. Align snapshot/watermarks and transform rules before drawing conclusions.

### 13.4. Watermarks for Reconciliation Windows

Establish a watermark indicating all events prior to a source boundary have been processed by the connector. Watermarks can be based on source positions, transaction metadata, heartbeats, or confirmed sequences.

Close a reconciliation window only when:

- Connector source position has passed the watermark.
- Kafka output holds the required records.
- Consumers/audit pipelines have processed up to the corresponding point.
- Maximum latency and late-arrival windows have elapsed.

Never rely on `created_at` alone as a watermark if transactions can commit late or node clocks are unsynchronized.

## 14. Handling Duplicates and Ordering During Recovery

### 14.1. Duplicates Around Offset Boundaries

After a crash, a connector may re-emit the last records whose offsets were unconfirmed. Downstream must handle duplicates:

- Use stable event IDs.
- Use upserts by business key when semantics permit.
- Use an inbox table with a unique constraint.
- Never mint a new event ID when replaying the same logical event.

### 14.2. Ordering

Kafka guarantees order only within a single partition. When events for the same aggregate use a stable key, they land in the same partition and maintain partition append order. However:

- Replaying/backfilling into a topic can append new records at new offsets.
- Two producers/connectors writing concurrently can alter relative ordering.
- Dual-publishing to two topics creates no global ordering.
- Changing keys/partition counts can move entities to different partitions.

To preserve business order, rely on aggregate sequences and consumer checkpoints rather than timestamps alone.

### 14.3. Parallel Backfill Alongside Live CDC

Backfilling from current database tables while live CDC runs can interleave old and new records. Establish a clear watermark boundary:

1. Establish a consistent source snapshot/LSN or timestamp.
2. Run the backfill up to that boundary.
3. Stream live CDC from after that boundary per connector capabilities.
4. Or write backfill into a separate topic and merge by event ID/sequence.
5. Reconcile for zero gaps/duplicates before cutover.

Never rely solely on row timestamps if the database does not guarantee a consistent snapshot at that timestamp.

## 15. Scenario-Based Recovery Runbooks

### 15.1. Worker Crashed, Source Log Intact

1. Recover the worker or let another worker pick up the task.
2. Confirm internal topics and plugins are ready.
3. Inspect connector/task status.
4. If tasks do not auto-resume, restart tasks/connectors per REST API version.
5. Verify source offsets resume advancing.
6. Monitor duplicates and downstream lag.

### 15.2. Task Failed Due to Database/Network

1. Check database health, connection limits, DNS, TLS, and credentials.
2. Fix the connectivity issue.
3. Verify source log retention remains sufficient.
4. Restart the task or connector.
5. Verify source position, heartbeats, and output topics.

### 15.3. Replication Slot or Binlog Position Lost

1. Stop the restart loop to avoid log noise and unnecessary load.
2. Record the last source offset and error stack trace.
3. Check whether database backups/PITR/audit/outbox suffice for backfill.
4. Choose snapshot/rebootstrap or recovery from an audit source.
5. Use a new connector identity/topic if rebootstrap data needs isolation.
6. Establish a watermark to stitch backfill with the live stream.
7. Reconcile event IDs/sequences before cutover.

### 15.4. Kafka Output Topic Deleted or Expired Data

1. Determine whether source logs/outbox retain enough data to re-emit.
2. Identify consumer groups and how far downstream has processed.
3. Choose a dedicated backfill topic or controlled replay into the existing topic.
4. Keep original event IDs and add replay metadata if needed.
5. Pause or coordinate the live stream to avoid out-of-order mixing.
6. Reconcile output and consumer state.

### 15.5. Connector Running, Yet Audit Detects Gaps

1. Identify missing sequence/event IDs and affected aggregate/time window.
2. Inspect SMT filters, table include/exclude lists, routing, and topic subscriptions.
3. Check source log retention and whether offsets jumped past the suspect range.
4. Check task errors, DLTs, converters, and schema failures.
5. Locate missing events in the outbox/audit/backups or alternate sources.
6. Backfill the exact missing events, preserving original event IDs and sequences.
7. Re-run reconciliation and verify downstream checkpoints.

## 16. Monitoring and Alerting

Monitor these signal groups:

| Group | Metrics/signals | What to detect |
|---|---|---|
| Connect runtime | Worker membership, connector/task state, restart count | Worker/task failures or repeated rebalances |
| Source progress | Last source position, offset commit time, heartbeat age | Stalled connector |
| Database retention | Retained WAL bytes, slot lag, binlog age/available files | Imminent log purge or disk exhaustion |
| Kafka output | Record write rate, partition end offsets, error rate | Zero output despite source changes |
| Data quality | Duplicate event IDs, sequence gaps, invalid payloads | Duplicates, missing events, or broken contracts |
| Downstream | Consumer lag, processing rate, checkpoints | Events in Kafka not yet processed |
| Outbox | Pending row count, oldest unpublished age, cleanup watermark | Stale backlog or premature cleanup |

### 16.1. Suggested Alerts

- Source offset stops advancing while database changes occur.
- Heartbeat overdue per SLA.
- WAL/binlog retention headroom falls below target outage duration.
- Replication slot inactive or retained WAL grows abnormally.
- Connector/task `FAILED` or restarting repeatedly.
- Sink/source error rate spikes.
- Sequence gap persists beyond the late-arrival window.
- Duplicate event IDs exceed threshold.
- Outbox oldest row age grows steadily.
- Kafka output rate is zero while source change rate is positive.

Alerts must account for low-traffic hours and legitimate filters. For example, having no business records for a few minutes is not necessarily an error if the source is truly idle; heartbeats help distinguish that case.

## 17. Testing Recovery and Gap Detection

Rehearse a CDC pipeline before production incidents happen.

| Test scenario | Outcome to verify |
|---|---|
| Kill worker while connector captures | Task reassigns and resumes from saved source offset |
| Kill task mid-batch | May redeliver; downstream creates no duplicate business effects |
| Short database connection outage | Connector retries/recovers; source position does not jump |
| Source log nearing retention limit | Alert fires before offset becomes invalid |
| Purge source log in test environment | Connector reports clear error; runbook picks proper snapshot/backfill |
| Restart connector after pause | Resumes at exact source position without unintended reset |
| Replay one event twice | Event ID/inbox catches the duplicate |
| Omit one sequence in fixture | Gap detector flags exact aggregate and sequence |
| Event arrives late after newer sequence | Late-arrival policy handles it without prematurely marking permanent loss |
| Alter source schema | Connector handles per policy; never drops records silently |
| Delete/expire Kafka output topic in test | Backfill process recreates data and reconciles cleanly |

Tests should verify the database, source offsets, Kafka output, and downstream projections. Checking REST status alone is insufficient.

## 18. Common Mistakes and Anti-Patterns

| Anti-pattern | Consequence | Better practice |
|---|---|---|
| Resetting consumer group offset to fix source connector | Does not alter Connect source offsets | Inspect the connector's own source offsets |
| Deleting internal offset topic | Loses progress for multiple connectors | Use REST offset API or supported recovery procedures |
| Restarting repeatedly after source log purge | Tasks fail in a loop without recovering data | Stop retries and choose snapshot/backfill |
| Dropping replication slot to free WAL | Loses CDC position | Assess slot lag and retention first; drop only during planned migrations |
| Shrinking binlog/WAL retention below outage SLA | Connector cannot resume after long outage | Size retention headroom by peak log rate |
| Assuming snapshot rebuilds full event history | Loses intermediate state transitions | Retain outbox/audit logs or log backups to recover history |
| Checking only connector `RUNNING` | Gaps or stalled output can still exist | Cross-check source position, heartbeats, and event sequences |
| Using timestamps as proof of ordering | Clock skew and commit delays scramble order | Use aggregate sequences/source transaction metadata |
| Using global sequence on filtered streams | Triggers false-positive gaps | Scope sequences appropriately to the stream |
| Cleaning outbox immediately after publish | Loses backfill source during connector outage | Retain/archive per replay and audit windows |
| Backfilling alongside live stream without watermark | Old/new events interleave, causing duplicates or gaps | Use consistent snapshots and cutover watermarks |
| Minting new event IDs on replay | Downstream fails to recognize duplicates | Preserve original event IDs |
| Assuming Kafka transactions span the database | DB and Kafka states can diverge | Use inbox/outbox and idempotency |

## 19. Sample Recovery Runbook

When alerted that a CDC connector stopped or events are suspected missing, follow this sequence:

1. **Isolate:** identify the connector, task, worker, database, topics, and incident start time.
2. **Preserve evidence:** save secret-redacted config, task status, source offsets, worker logs, and metrics.
3. **Classify failure:** worker/task/network, authentication, purged source log, schema/plugin, or output topic.
4. **Check source:** confirm WAL/binlog/slot/LSN/GTID still holds the position the connector needs.
5. **Check target:** confirm Kafka topics, partitions, replication, ACLs, and retention.
6. **Pick action:** restart/resume if offsets are valid; snapshot/backfill if source log is lost; alter offsets only after calculating gaps/duplicates.
7. **Execute safely:** stop tasks when required by the API, never delete internal topics, log all offsets before/after.
8. **Verify progress:** source position, heartbeats, Kafka output, and task status must advance.
9. **Reconcile:** verify event IDs, aggregate sequences, counts/checksums, and downstream checkpoints.
10. **Close incident:** update retention, alerts, runbooks, and cleanup policies to prevent recurrence.

## 20. Design and Operations Checklist

- Source offsets are clearly distinguished from Kafka topic offsets and consumer group offsets.
- Distributed Connect internal topics are protected, backed up/monitored, and never edited manually.
- Connector identity/source partitions remain stable across restarts and upgrades.
- Source database log retention exceeds outage + detection + recovery window.
- PostgreSQL replication slots or MySQL binlogs are monitored for lag/retention.
- Metrics track source position, heartbeat age, and Kafka output progress.
- Event IDs are stable and per-aggregate sequences exist if gap detection is needed.
- Sequence scope aligns with table/topic filters and routing.
- Outbox inserts share the same transaction as business updates.
- Outbox cleanup enforces watermarks, retention, and archival.
- Downstream implements inbox/deduplication and idempotent side effects.
- Procedures exist for resume, snapshot, backfill, and offset alters per failure mode.
- Never reset offsets or drop replication slots before assessing impact.
- Backfill and live CDC coordinate via a watermark/cutover plan.
- Audits reconcile event IDs/sequences and counts/checksums.
- Drills cover worker crashes, task failures, source log purges, and replays.

## 21. Self-Check Questions

1. How does a source connector offset differ from a consumer group offset?
2. How do worker restarts, task restarts, and source offset resets differ in impact?
3. Why can a worker restart a task yet fail to read a purged binlog/WAL?
4. How does a PostgreSQL replication slot retain WAL, and what risks arise when it stays inactive?
5. What details must be checked before restarting a source connector?
6. Why can't a snapshot of current tables reconstruct complete event history?
7. When should you resume, snapshot, backfill, or create a new connector/topic?
8. What is the offset management REST API used for, and why check its version?
9. How do event IDs and aggregate sequences differ in detecting duplicates vs. gaps?
10. Why does a sequence jump not always mean an event was lost?
11. How do heartbeats help distinguish an idle source from a stalled connector?
12. How does lag differ from a gap?
13. Which fields should an outbox event contain to support recovery and auditing?
14. Why shouldn't outbox rows be cleaned up too early?
15. How do you backfill alongside live CDC without breaking ordering?
16. Why is checking connector status `RUNNING` insufficient to confirm data completeness?

## Conclusion

CDC recovery begins by distinguishing worker/task states, source offsets, source transaction logs, and Kafka outputs. When source logs remain intact, a connector can usually resume from saved offsets; when WAL/binlog has been purged, a watermarked snapshot or backfill plus reconciliation is needed, as restarts cannot recover lost logs. The outbox provides durable event history for auditing and replay; event IDs identify duplicates, while aggregate sequences detect gaps within the proper scope. Combining retention headroom, heartbeats, source positions, audits, and runbooks enables teams to spot gaps early and recover safely.
