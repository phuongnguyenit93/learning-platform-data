# Historical Data Migration

When an event contract changes, the system often has to handle events that were stored earlier: records remaining in Kafka, messages in archives, payloads in an outbox, or incomplete publications in Spring Modulith. If you only upgrade event classes and serializers for new data, the application may read newly emitted events fine but fail when replaying or retrying historical data.

Historical data migration is the process of bringing old events to a new structure or storage mechanism while preserving business meaning, identity, ordering, and auditability. With Spring Modulith, distinguish between historical events stored in an application-owned event store/outbox and the internal state data of the Event Publication Registry. These two types of data have different purposes and lifecycle rules.

## 1. Why must historical events be migrated?

An `OrderPlaced` event version 1 might contain `orderId`, `occurredAt`, and `totalAmount`. Version 2 adds `currencyCode`, changes how addresses are represented, or extracts customer details into an object. New producers emit v2 payloads, while topics, archives, or databases still hold v1 payloads.

Common scenarios:

- New consumers need to read data emitted by an older application version.
- Projections must be rebuilt from historical events after changing the read model.
- Unpublished outbox data still contains payloads using the old schema.
- Messages sitting in a retry topic or DLT need processing after a bug fix.
- Event archives must be moved to a new storage format.
- The system needs to migrate brokers, topics, schema registries, or storage platforms.
- Data rules change, such as standardizing currencies, time zones, or status codes.

Without a migration plan, the application may hit deserialization errors, drop events, process duplicates, or misinterpret old data. Even a payload that deserializes cleanly is not guaranteed to remain semantically valid; for example, changing `totalAmount` from pre-tax total to post-tax total can corrupt historical reports even though the data type is unchanged.

## 2. Inventorying data sources before migration

Before converting data, list every place where old events may still reside. Do not assume only the primary topic holds historical data.

| Source | Data that may remain | What to identify |
| --- | --- | --- |
| Primary Kafka topic | Records within retention or compacted records. | Topic, partition, offset, key, timestamp, and retention. |
| Retry topic/DLT | Failed messages awaiting processing or investigation. | Volume, failure reasons, retry headers, and replay policy. |
| Application-owned outbox | Events written but unsent or retained for audit. | Delivery status, payload, event ID, and cleanup mechanism. |
| Event store/archive | Event history used for replay, audit, or rebuilds. | Format, schema version, ordering, and retention. |
| Event Publication Registry | Incomplete publications to transactional listeners. | Target listener, stored payload, and post-deploy readability. |
| Backup/export | Data copies used for recovery or analytics. | Snapshot timestamp, format, and restoration procedure. |

For each source, determine who owns the data, who has read/write/delete permissions, retention duration, how to read it, and how to restore it. Record counts by event type/schema version, time ranges, partitions, or tenants if applicable. Initial counts serve as the baseline for post-migration comparison.

Do not confuse the Event Publication Registry with a general-purpose event store. The registry tracks publication status to transactional listeners; it does not by default retain full histories of completed events for long-term replay. If full history is required, the application must have an event log, outbox archive, or storage system designed for that purpose.

## 3. Distinguishing event contracts from publication state

An event payload describes a business event that occurred. A publication record describes delivering that event to a specific listener and the completion status of that delivery.

| Data | Example | How to handle during migration |
| --- | --- | --- |
| Event contract | `OrderPlaced` v1/v2, event ID, and payload. | Convert according to defined schema/semantic migration rules. |
| Outbox record | Event waiting to be sent to the broker. | Preserve link to original event and send status; avoid duplicate publishing during transition. |
| Publication registry record | Incomplete publication to `InventoryListener`. | Ensure framework/serializer can still read it; do not manually alter internal state. |
| Consumer offset | Position read by a consumer group. | Plan separately when replaying or switching topics; do not treat as event payload. |

With Spring Modulith's Event Publication Registry, pending publications may be reprocessed after a new application version is deployed. If the serializer depends on Java class names, packages, or structure, changing event classes can render old payloads undeserializable. Verify compatibility before deployment and use APIs/mechanisms supported by the running framework version.

Do not update internal registry tables directly to force pending publications to completed or to rewrite payloads. Doing so can corrupt event delivery state and break recovery capabilities.

## 4. Choosing an appropriate migration strategy

Not every old event needs immediate rewriting. Choose a strategy based on data volume, replay frequency, compatibility, and audit requirements.

| Strategy | Approach | Suitable when |
| --- | --- | --- |
| Upcast on read | Keep original payload; transform old schema to current model when reading. | Large datasets, need to preserve originals, or rarely re-read. |
| Batch rewrite | Read in batches, transform, and write to a new store or update via a safe process. | Wanting to standardize stored data before switching systems. |
| Replay/rebuild | Read historical events and apply them to a new projection or read model. | Needing to rebuild read state from a replayable event source. |
| Dual-read | Consumers temporarily understand both old and new schemas. | Rolling deployments where producers and consumers run different versions. |
| Dual-write/dual-publish | During transition, write to both old and new destinations under controlled mechanisms. | Migrating brokers/topics or downstream systems needing cutover time. |
| Snapshot + delta | Load a snapshot at a watermark, then apply events after the watermark. | Large history where replaying everything from scratch is undesirable. |

Upcasting on read generally reduces risk because original data stays untouched. Batch rewriting can simplify read paths later, though it requires backups, verification, and a rollback plan. Replay suits rebuildable projections, but is safe only when historical events are complete and have clear ordering rules.

## 5. Defining the target schema and transformation rules

Before writing a migration, define the target schema, meaning of every field, data types, units, nullability, and default values. Every transformation must have explicit rules for missing or invalid data.

Example v1 event:

```json
{
  "eventType": "orders.order-placed",
  "schemaVersion": 1,
  "eventId": "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10",
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
    "totalAmount": 149.90
  }
}
```

Schema v2 adds currency:

```json
{
  "eventType": "orders.order-placed",
  "schemaVersion": 2,
  "eventId": "5c3e9b0d-6a74-4d3d-9a63-8f3c8a3e2f10",
  "data": {
    "orderId": "e2a1c5a4-3d62-4d0e-8e65-2a7a2c7a9c10",
    "totalAmount": 149.90,
    "currencyCode": "VND"
  }
}
```

Never infer `VND` automatically if historical data could belong to other currencies. If the currency cannot be determined, look it up from an authoritative source or route the record to quarantine for resolution. Assigning wrong defaults lets the migration finish while corrupting data meaning.

A target schema should carry stable metadata such as `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `producer`, `correlationId`, `causationId`, and aggregate version if business logic needs it. Preserve the original event ID and original business timestamp when transforming; store the migration timestamp in separate metadata.

## 6. Version-chained upcasting

Upcasting converts old payloads to the current representation on read. Split migrations into small steps, such as v1 → v2 and v2 → v3, rather than writing one large transformation that is hard to test.

```mermaid
flowchart LR
    V1[Event v1] --> U12[Upcaster v1 to v2]
    V2[Event v2] --> U23[Upcaster v2 to v3]
    U12 --> V2N[Normalized v2]
    V2N --> U23
    U23 --> V3[Current event v3]
    V3 --> C[Current consumer]
```

Illustrative example of an application-owned JSON upcaster:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

class OrderPlacedV1ToV2 {

    ObjectNode upcast(JsonNode source) {
        ObjectNode target = source.deepCopy();
        JsonNode dataNode = target.get("data");

        if (!(dataNode instanceof ObjectNode data)) {
            throw new InvalidHistoricalEventException("Missing event data");
        }

        if (!data.hasNonNull("currencyCode")) {
            throw new MissingCurrencyException(
                    target.path("eventId").asText());
        }

        target.put("schemaVersion", 2);
        return target;
    }
}
```

This is an illustrative example, not an automatic Spring Modulith upcaster API. In practice, validate the schema version, reject unsupported versions, check data types, and leave original payloads intact. If supplementary data lookup is needed, use an authoritative source and record which data source/version was used.

Upcasters should be deterministic: the same payload and rules must yield the same result. Avoid calling APIs that depend on current mutable state or using `Instant.now()` to replace old business timestamps, as replaying at a different time would produce different outputs.

## 7. Preserving identity, ordering, and metadata

Migration should not create a new business event when the goal is merely changing how an old event is represented. Preserve essential metadata:

- `eventId`: keep unchanged for idempotency and historical reconciliation.
- `eventType`: preserve the business identifier or map via a versioned name table if the event type changes.
- `occurredAt`: retain the original business timestamp.
- `aggregateId` and `aggregateVersion`: preserve the ordering of aggregate changes.
- `correlationId` and `causationId`: preserve causal links between events.
- Partition key: preserve routing rules so events for the same aggregate do not unexpectedly split streams.
- Tenant/business scope: preserve data boundaries across customers or organizations.

Add `migratedAt`, `migrationRunId`, `sourceSchemaVersion`, or `transformVersion` in separate metadata to trace the transformation process. Do not overwrite `occurredAt` with the migration time.

With Kafka, ordering is guaranteed only within a partition. When migrating to a new topic, preserve keys and examine how the partitioner maps keys if the partition count changes. Old offsets cannot be used directly as new offsets in the target topic; maintain a checkpoint mapping by source partition/offset or by event ID/aggregate version.

## 8. Checkpointed batch migration

For large datasets, do not load all events into memory and convert them in one shot. Process in bounded batches and save a checkpoint after each batch is durably persisted.

A general workflow:

1. Select a clear data range or starting position.
2. Read a batch in a deterministic order.
3. Validate schema version and record integrity.
4. Transform payloads according to source version.
5. Write results to the target keeping the event ID/idempotency key intact.
6. Verify write counts and outcomes.
7. Commit the checkpoint after batch data is durable.
8. Continue to the next batch.

```mermaid
flowchart TD
    A[Read checkpoint] --> B[Read historical batch]
    B --> C[Validate schema and metadata]
    C --> D[Transform/upcast]
    D --> E{Record valid?}
    E -->|No| Q[Quarantine and log error]
    E -->|Yes| W[Idempotent write to target]
    W --> V[Reconcile batch]
    V --> K[Commit checkpoint]
    K --> N{More data?}
    N -->|Yes| B
    N -->|No| F[Migration complete]
    Q --> N
```

Checkpoints must reflect durably written data. Updating the checkpoint before target writes complete risks skipping records on restart. If target writes succeed before the checkpoint commits, the batch may rerun; therefore writes must be idempotent.

With Kafka, checkpoints can store source topic, partition, and offset. With databases, use monotonically increasing keys or stable cursors. Never use source broker offsets to seek directly on the target topic.

## 9. Idempotency and handling reruns

Migrations must tolerate restarts, timeouts, and batch retries. A record may be reprocessed if the process stops between writing to the target and saving the checkpoint.

Techniques:

- Use `eventId` as a unique key in the target.
- Store `sourceLocation` such as topic/partition/offset or archive key for traceability.
- Use a unique constraint on event ID and transform version.
- Persist transformed results and migration state in the same transaction when sharing a database.
- Across separate brokers, use idempotent writes and strictly ordered checkpoints.
- Never mint a new event ID merely when retrying migration of the same record.

Example migration tracking table:

```sql
CREATE TABLE event_migration_record (
    migration_run_id VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    source_version INTEGER NOT NULL,
    target_version INTEGER NOT NULL,
    source_location VARCHAR(500) NOT NULL,
    migrated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (migration_run_id, event_id)
);
```

This schema is illustrative only. If the same event can go through multiple migration runs, define the unique key to match your goal: preventing repeated conversion within a single run versus preventing duplicate writes to the target store across all runs. Storing the transform version tells you which rules converted each record.

## 10. Quarantining unconvertible records

Do not halt the entire batch over a single bad record, yet do not silently drop it either. Create a quarantine stream to retain the original payload and failure reason.

Information to record:

- Event ID and event type if readable.
- Source location: topic/partition/offset, database key, or archive location.
- Source schema version.
- Transform version and migration run ID.
- Error category, exception type, and sanitized diagnostic details.
- Original payload or a reference to secure storage.
- Manual resolution status and resolution timestamp.

Common error types:

| Error | Handling approach |
| --- | --- |
| Unsupported schema version | Add an upcaster or hold the record until a compatible version is deployed. |
| Missing required field | Query an authoritative source or route for manual resolution. |
| Unknown enum value | Map using approved business rules or quarantine. |
| Corrupted payload | Keep original copy, investigate producer source, and do not guess repairs. |
| Invariant violation | Cross-check aggregate history and canonical data sources. |

Quarantine is not a place to hide errors out of sight. Track record counts, oldest record age, resolution workflows, and alerts when backlogs accumulate.

## 11. Migrating to rebuild projections/read models

A common reason to re-read event history is building a new projection or fixing an existing one. Before replaying, confirm that the historical source contains all required events and old schemas remain convertible.

Two common approaches:

**Full replay:** create an empty projection, read events in required order from the beginning, and apply each event. This is straightforward if history is moderate and events are complete.

**Snapshot + delta:** load a write-model snapshot at watermark `W`, then replay events after `W`. This reduces processing time but requires a consistent watermark so changes are neither missed nor double-applied.

A rebuild workflow using a new projection table:

1. Create the new versioned projection table/namespace.
2. Select the source snapshot and watermark.
3. Backfill the snapshot or replay events up to the watermark.
4. Capture new events generated after the watermark.
5. Apply deltas according to aggregate version and idempotency keys.
6. Compare the new projection data with an authoritative source.
7. Switch query services to the new projection once criteria are met.
8. Retain the old projection for the defined rollback window.

Do not rebuild directly on a live production table without preventing queries from seeing mixed old/new states. Shadow tables or versioned projections make cutover cleaner.

## 12. Migrating events across brokers or topics

When moving from an old topic/broker to a new topic/broker, manage both historical data and newly emitted events during migration.

A possible strategy:

1. Create the target topic/namespace and configure schema/ACL/retention.
2. Start copying history with checkpoints.
3. Simultaneously capture new events emitted after the watermark or use a controlled outbox/dual-publish mechanism.
4. Verify record counts, keys, headers, schemas, and per-aggregate ordering.
5. Move consumers to the new target by group and monitor lag.
6. Stop old producers/consumers once the new target has caught up.
7. Retain the old source for the rollback window before deprecating it.

Dual-publishing can create duplicates if the same event goes to both targets or one send succeeds while the other fails. Consumers need idempotency by event ID; the cutover procedure must define which target is authoritative at every point in time.

With Kafka, source offsets and target offsets belong to two independent logs. Never copy numeric offsets mechanically. Use migration checkpoints or mappings by event ID/aggregate version to determine what data has moved and where target consumers should start.

## 13. Expand-contract and safe cutover

Historical data migration often needs coordination with producer and consumer upgrades. An expand-contract sequence reduces risk when multiple versions run concurrently:

1. **Expand reader:** deploy consumers that can read both old and new schemas.
2. **Prepare target:** create target topics/tables/schemas and access permissions.
3. **Backfill:** move historical data in batches with checkpoints.
4. **Catch up:** transfer new events occurring after the watermark.
5. **Validate:** reconcile counts, sequences, business invariants, and projection state.
6. **Cut over:** switch readers/producers to the new target according to plan.
7. **Observe:** monitor deserialization errors, lag, duplicates, quarantine, and pending publications.
8. **Contract:** retire old schemas/targets only after rollback and replay windows expire.

```mermaid
flowchart TD
    A[Consumers read old and new schemas] --> B[Prepare new target]
    B --> C[Backfill history]
    C --> D[Catch up new events]
    D --> E[Reconcile data and invariants]
    E --> F{Cutover criteria met?}
    F -->|No| D
    F -->|Yes| G[Switch traffic to new target]
    G --> H[Observe and keep rollback path]
    H --> I[Rollback window expires]
    I --> J[Retire old source support]
```

Define cutover criteria beforehand, for example: zero missing records, matching per-partition counts, no unexpected gaps in aggregate versions, quarantined records resolved or accepted, consumer lag below threshold, and sample business flows matching the source.

## 14. Verifying migration results

Do not merely check that the job finished running. Verify that target data is equivalent in both volume and business meaning.

Verification layers:

- **Count reconciliation:** counts of read, successfully converted, quarantined, and written records must reconcile.
- **Identity reconciliation:** event IDs are neither lost nor newly generated outside policy.
- **Position reconciliation:** source checkpoints did not skip ranges; partitions/offsets or cursors are recorded.
- **Schema validation:** all target payloads conform to the target schema version.
- **Sequence validation:** aggregate versions/sequences show no unexpected gaps or out-of-order violations.
- **Semantic validation:** currencies, units, statuses, timestamps, and nullability retain accurate meaning.
- **Projection comparison:** order totals, balances, statuses, or business metrics match authoritative sources.
- **Replay validation:** sample flows can be re-read and produce the expected results.

Payload hashing is useful only when comparing the same canonical representation. When schemas change, JSON hashes may differ due to field ordering or formatting without indicating business data differences. Compare on normalized fields and business invariants.

Save a migration report by run ID, timestamp, transform version, source range, target location, counts, and reconciliation results. This report aids investigation or resuming migration after an interruption.

## 15. Rollback and recovery when migration fails

Before starting, know where you can revert to and which data was modified. If only upcasting on read, rollback usually means deploying an older reader compatible with the original data. If data was rewritten in place, rollback requires backups or change logs sufficient to restore.

Key principles:

- Keep originals or restorable backups before rewriting.
- Record checkpoints and transform versions to identify the converted scope.
- Do not delete the old source immediately after copying succeeds.
- Use shadow tables/topics so readers can switch back to the old source.
- If dual-publishing was active, define how to handle events emitted while both targets operated simultaneously.
- Check duplicates and idempotency before re-running after a rollback.
- Resume from a checkpoint only after confirming the previous batch's target writes are durable.

Rolling back code does not automatically revert data already written to brokers or databases. A separate reverse migration, backup restore, or projection rebuild from an authoritative source may be needed. Never delete new events just to make offsets look like they did before migration.

## 16. Security, privacy, and retention

Historical events may contain personal data or transaction details whose retention policies have changed. Migration is an opportunity to review what data actually needs to be kept and who is allowed to read it.

- Read and write only fields required by the target contract.
- Mask or strip sensitive data per approved policy.
- Preserve required audit metadata without copying credentials or secrets.
- Protect export files, staging tables, quarantine stores, and backups like primary data.
- Restrict access permissions and retention durations for intermediate data.
- Audit who executed the migration, when, its scope, and its results.
- Determine how data erasure requests will be executed across source, target, archives, and copies under applicable regulations.

Do not log full payloads in migration logs when event ID, source location, and error category suffice for investigation. Quarantine payloads must be secured and have their own retention policy.

## 17. Operating and observing migrations

Migrations may run for hours or days. Metrics are needed for progress, throughput, and errors, alongside detailed logs for per-record troubleshooting.

| Metric | Purpose |
| --- | --- |
| Records scanned | Total records read from the source. |
| Records transformed | Total records successfully converted. |
| Records written | Total records durably written to target. |
| Quarantine count | Records that could not be converted automatically. |
| Batch duration/throughput | Processing speed and efficiency. |
| Checkpoint position | Confirmed source progress. |
| Retry/error count | Transient and transformation errors. |
| Source/target lag | Gap between newest data in source and target. |
| Reconciliation mismatch | Discrepancies in counts or business invariants. |

Logs should include `migrationRunId`, `transformVersion`, `eventId`, source location, source/target schema versions, batch ID, and outcome. Avoid putting event IDs or aggregate IDs in metric labels due to high cardinality; use logs for individual record queries and metrics for aggregation by run, event type, or partition.

Set alerts for stalled migrations, frozen checkpoints, spiking quarantine rates, target write errors, or reconciliation mismatches. A job that appears running while writing zero additional records must also be detected.

## 18. Testing migrations before running in production

Before migrating production data, test on representative copies and fixtures covering all stored event versions.

Required test scenarios:

- Reading and transforming payloads for every supported schema version.
- Handling missing fields, unknown enums, corrupted payloads, and unsupported versions.
- Running the same batch twice without creating duplicates.
- Stopping the process between writing and updating the checkpoint, then resuming.
- Verifying `eventId`, `occurredAt`, aggregate version, and partition key are preserved accurately.
- Verifying replay builds projections conforming to business invariants.
- Simulating temporary target broker/database unavailability.
- Testing quarantine handling and resumption once failed records are resolved.
- Reconciling target data against source across samples and critical aggregates.
- Testing rollback or switching queries back to the old source.

Migration tests should use anonymized data or synthetic fixtures if historical payloads contain sensitive data. Never use production as a testing ground for conversion logic.

## 19. Common mistakes

- Migrating only the primary topic while forgetting retry topics, DLT, outbox, and archives.
- Treating the Event Publication Registry as an event store holding complete history.
- Editing internal Spring Modulith tables directly to rewrite payloads or force publication completion.
- Generating new event IDs for historical records, breaking idempotency and reconciliation.
- Replacing the original `occurredAt` with the migration timestamp.
- Arbitrarily assigning defaults to unknown fields, corrupting data semantics.
- Migrating the entire dataset inside a single transaction or loading everything into memory.
- Committing checkpoints before target data is durably written.
- Neglecting idempotency, causing batch reruns to produce duplicate records.
- Copying events to a new topic while reusing old offsets as target offsets.
- Dual-publishing without authoritative rules and duplicate protection.
- Deleting the old source before rollback/replay windows expire.
- Comparing only counts without verifying sequences and business invariants.

## Historical data migration checklist

- [ ] Inventoried topics, retry/DLT, outbox, archives, pending registry entries, and backups.
- [ ] Identified owners, retention, read/write permissions, and authoritative sources.
- [ ] Documented target schema and transformation rules clearly.
- [ ] Selected upcast, batch rewrite, replay, or snapshot + delta based on requirements.
- [ ] Preserved event ID, `occurredAt`, aggregate version, and causal metadata.
- [ ] Configured migration batch size, checkpointing, and idempotency.
- [ ] Quarantined failed records rather than silently dropping them.
- [ ] Handled Event Publication Registry through compatible mechanisms/supported APIs.
- [ ] Evaluated partition keys, ordering, and offsets when switching brokers/topics.
- [ ] Defined expand-contract steps, cutover criteria, and rollback plan.
- [ ] Implemented reconciliation for counts, identity, sequences, and business invariants.
- [ ] Secured intermediate data, backups, and quarantine per policy.
- [ ] Added metrics/logs for progress, checkpoints, errors, and mismatches.
- [ ] Tested migration on representative data and verified rerun safety.

Historical data migration is a long-lived data change, not just a JSON transformation. When sources are fully inventoried, schema and semantic rules are explicit, batches are checkpointed and idempotent, cutovers are verifiable, and original data is preserved for the required window, a Spring Modulith system can reliably read, retry, and replay old events across many upgrades.
