# Post-Migration Replay

Post-migration replay is the process of re-reading stored events and applying them to a new consumer, projection, or data model after the system changes schema, architecture, or processing logic. Replay enables the new system to rebuild state from existing history while allowing results to be verified before shifting traffic. Because this operation affects data and side effects, it requires a reliable event source, clear checkpoints, idempotency, ordering controls, and a cutover/rollback plan.

In Spring Modulith, application events serve as communication contracts between modules. `@ApplicationModuleListener` handles events asynchronously after commit, while the Event Publication Registry tracks publication status to transactional listeners. The registry helps detect and recover incomplete publications; it is not by default an event store retaining complete history for replay months later. To replay after migration, identify an explicit historical source such as broker retention, an event store, an outbox/archive, or a snapshot combined with post-snapshot events.

## 1. When is post-migration replay needed?

Replay is typically needed when part of the system changes while historical data must be reinterpreted under the new model:

- **Event schema changes:** a new consumer needs to read V1 and V2, or old data must be converted to a new canonical model.
- **Projection/read-model changes:** table structure, aggregation rules, or display logic changed and read data must be rebuilt.
- **Module splitting or merging:** a new consumer takes over responsibilities previously owned by an old module.
- **Broker or topic migration:** messages must move from legacy infrastructure to new infrastructure without dropping events.
- **Bug fixes in processing:** old projection logic wrote incorrect data that must be recomputed from history.
- **Incident recovery:** a read model or consumer state needs rebuilding from a durable data source.

Replay is not always the right choice. If only current state needs migrating, snapshots or database migrations may be simpler. If history is incomplete, events lack necessary fields, and current sources cannot reconstruct past state, replay may yield incomplete or inaccurate results.

## 2. Distinguishing replay, retry, and resubmit

These three activities serve different purposes and must be operated separately:

| Activity | Scope | Goal |
| --- | --- | --- |
| Retry | A failed processing attempt or an incomplete message. | Re-attempt the same work after a transient failure. |
| Resubmit publication | A specific incomplete publication in publication tracking. | Re-deliver the event to transactional listeners via the framework mechanism. |
| Replay | A set of historical events by time range, partition, aggregate, or checkpoint. | Rebuild or transform consumer/projection state. |

Spring Modulith's Event Publication Registry tracks publications to listeners and their completion state. The registry can recover incomplete publications through APIs/mechanisms supported by your version, but it does not replace a complete historical source. Do not use registry tables as an event store or assume all completed events remain in the registry for replay.

In operations, explicitly distinguish whether you are retrying a failed event, resubmitting an incomplete publication, or running a migration replay. Each activity carries different checkpoints, approval gates, metrics, and side-effect risks.

## 3. Identifying event sources and replay capability

Before running a replay, inventory data sources and confirm which ones can supply the needed history.

| Source | Usable for replay? | What to verify |
| --- | --- | --- |
| Event store | Yes, if events are stored immutably and readable by stream/sequence. | Completeness, ordering, retention, legacy schemas, and checkpoints. |
| Kafka topic | Yes, within the active retention window. | Per-partition offsets, retention, compaction, keys, and read permissions. |
| RabbitMQ queue | Possibly, if messages remain in the queue or an archive. | Whether acked messages are removed, dead-letter/TTL, ordering, and exportability. |
| Outbox table | Yes, if records are retained after publishing. | Cleanup policy, publish status, event IDs, and ordering. |
| Archive/object storage | Yes, if format and metadata suffice for re-reading. | Integrity, encryption, schema versions, manifests, and ordering. |
| Event Publication Registry | Primarily for tracking incomplete publication status. | Does not retain long-term completed history or all events by default. |
| Database snapshot | Can serve as a starting point combined with post-snapshot events. | Snapshot watermark/version and consistency with subsequent events. |

A good replay source preserves at least event ID, event type, schema version, aggregate ID, aggregate version/sequence, occurred time, and payload. For partitioned brokers, also retain original topic, partition, and offset. If metadata needed to establish ordering or scope is missing, supply a manifest or conversion rule before replaying.

Do not treat archive file creation timestamps as business order. Timestamps can collide, suffer clock skew, or reflect storage time rather than event occurrence time. Prefer source-provided sequences/versions; use per-partition offsets for reading order within a partition.

## 4. Defining replay goals before reading history

Replay requires a specific goal. A run may aim to:

- build a new projection from historical events;
- convert V1 payloads into a canonical model;
- migrate data from an old topic to a new topic;
- repair a corrupted read model;
- validate a new consumer in shadow mode.

Each goal imposes different requirements on side effects. Rebuilding a projection usually writes only to the new read model; replaying to migrate brokers may only publish messages to the new destination; replaying business events through payment or notification flows can trigger real-world consequences.

Before starting, document:

1. Target consumer/projection and data owner.
2. Historical window or set of aggregates to process.
3. Input schema versions and canonical/output version.
4. Tables, topics, or external systems permitted for writes.
5. Which side effects must be disabled, mocked, or isolated in a separate outbox.
6. Completion, reconciliation, and rollback criteria.

Do not rely on a global `replay=true` flag that silently alters behavior across the entire application. Replay mode needs explicit per-handler policies tested prior to running on real data.

## 5. Preserving event identity and metadata

When replaying the same event, keep the original `eventId`, `eventType`, `occurredAt`, `aggregateId`, `aggregateVersion`, and `causationId`/`correlationId` if they belong to the contract. These values let consumers detect duplicates, reconstruct causality, and reconcile results with the source.

Replay-campaign metadata should be attached separately:

| Original metadata | Replay metadata |
| --- | --- |
| `eventId` | `replayRunId` |
| `occurredAt` | `replayedAt` |
| `aggregateVersion` | `replaySource` / `sourceCheckpoint` |
| `correlationId` | `replayOperator` or `migrationChangeId` per audit policy |
| `schemaVersion` | `transformationVersion` |

Do not replace `occurredAt` with the replay timestamp. If rerun time must be recorded, use `replayedAt`. Never issue a new event ID for the same event merely to bypass inbox/deduplication; doing so risks reapplying side effects.

If replay transforms payloads to a new schema, preserve lineage by recording `sourceSchemaVersion`, `targetSchemaVersion`, or transformation metadata in logs/manifests. Never silently overwrite original historical events if the source serves as evidence or audit records.

## 6. Versioning and payload transformation during replay

Post-migration replay often reads multiple schema versions. Consumers should decouple decoding/transformation from business logic via a canonical model.

```java
public record EventEnvelope<T>(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID aggregateId,
        long aggregateVersion,
        Instant occurredAt,
        T payload
) {}
```

```java
public CanonicalOrderEvent toCanonical(EventEnvelope<JsonNode> envelope) {
    return switch (envelope.schemaVersion()) {
        case 1 -> v1Mapper.toCanonical(envelope.payload(), envelope);
        case 2 -> v2Mapper.toCanonical(envelope.payload(), envelope);
        default -> throw new UnsupportedEventVersionException(
                envelope.eventType(), envelope.schemaVersion()
        );
    };
}
```

`CanonicalOrderEvent`, `v1Mapper`, and `v2Mapper` are illustrative abstractions. Each mapper needs tests covering realistic payloads for its version, missing fields, unknown enums, currency units, and semantics. Never fabricate missing values without reliable business rules.

Upcasting can transform V1 to V2 or convert all versions directly to a canonical model. Converting to a canonical model shields business handlers from historical schema details. However, the canonical model must retain necessary semantics; never drop essential information solely because the new schema lacks a matching field.

## 7. Checkpoints and watermarks

Replay needs to know how far it has read and processed so it can resume after failures without dropping data. A checkpoint is a confirmed progress marker; a watermark is a historical boundary chosen for a run or migration phase.

With Kafka, offsets track progress per partition. A checkpoint can be a vector:

| Topic | Partition | Contiguously processed offset |
| --- | ---: | ---: |
| `orders-v1` | 0 | 1250 |
| `orders-v1` | 1 | 980 |
| `orders-v1` | 2 | 1442 |

Do not use a single global offset for a multi-partition topic. When processing in parallel, commit checkpoints only up to the highest contiguously completed offset; never commit past in-flight or earlier failed records.

For aggregate-based event stores, checkpoints may track the last sequence per stream or a global position if the event store truly provides global ordering. For segmented archive files, manifests must record sequence/partition ranges and checksums.

Advance checkpoints only after target writes commit durably. Recording a checkpoint before updating the projection risks skipping events on crash. Updating the projection first and crashing before saving the checkpoint causes re-reads; hence consumers must remain idempotent.

## 8. At-least-once delivery and idempotency in replay

Do not assume replay is exactly-once. A process can stop after writing target data yet before saving the checkpoint. The next run will re-read those events. The standard safe model is at-least-once combined with idempotency.

Common mechanisms:

- An inbox with unique key `(consumer_name, event_id)` to detect already-applied events.
- Projection upserts keyed by aggregate ID that accept only newer aggregate versions.
- Unique constraints on business keys to prevent duplicate records.
- Persisting projection updates and checkpoints inside the same transaction when both live in the same database.
- Storing `replayRunId` to distinguish campaigns and support audits, without substituting it for `eventId`.

Example version-guarded upsert:

```sql
INSERT INTO order_summary (
    order_id, status, total_amount, source_version, updated_at
)
VALUES (
    :order_id, :status, :total_amount, :source_version, CURRENT_TIMESTAMP
)
ON CONFLICT (order_id) DO UPDATE
SET status = EXCLUDED.status,
    total_amount = EXCLUDED.total_amount,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE order_summary.source_version < EXCLUDED.source_version;
```

This uses illustrative PostgreSQL syntax. For delta events, version comparison alone may be insufficient if skipping an intermediate event loses an effect. Ensure contiguous sequences, event-ID inboxes, or full latest snapshots matching your semantics.

## 9. Preserving order during replay

Ordering matters when events represent sequential state transitions of the same aggregate. For example, `OrderCreated`, `OrderConfirmed`, and `OrderShipped` must be interpreted in business order. Replaying out of order can produce invalid state or cause handlers to reject events.

Key principles:

- Preserve ordering within each aggregate stream or partition per the source contract.
- Use aggregate version/sequence to detect missing, duplicate, or out-of-order events.
- Do not assume timestamps provide a reliable total order.
- When processing concurrently, shard by aggregate key or commit only up to the highest contiguous completed sequence.
- If a gap is detected, halt/quarantine the aggregate or fetch an authoritative snapshot; never silently skip gaps.

Kafka guarantees ordering within a partition, not globally across partitions. If producers use aggregate ID as the message key, events for the same aggregate stay in one partition under the topic configuration. When partition counts or keying strategies change, re-evaluate ordering assumptions before replaying.

## 10. Replaying concurrently with live traffic

A major challenge is that the system continues emitting new events while replaying history. Without clear boundaries, events occurring during the transition can be missed or applied twice.

### Approach 1: Brief write pause

1. Pause relevant publishers or commands creating events.
2. Record the source's final watermark.
3. Replay up to the watermark.
4. Reconcile the projection with source data.
5. Switch consumers/traffic to the new system.
6. Resume publishers.

This approach is easy to reason about but introduces downtime or write restrictions. It fits only when replay duration is short and business tolerates a pause.

### Approach 2: Snapshot plus catch-up

1. Capture a consistent snapshot at watermark `W`.
2. Build the new projection from the snapshot.
3. Replay events with sequence/position greater than `W`.
4. While catching up, keep recording new events in the durable source.
5. Once the new projection nears the head position and lag is within threshold, cut over traffic.

The snapshot and watermark must be mutually consistent. If the snapshot does not reflect exact state at `W`, replay may miss or double-apply a slice of changes.

### Approach 3: Shadow consumer

Run the new consumer in parallel writing to a new projection while the old consumer serves read traffic. Compare outputs, latency, and errors over an adequate observation window. Shadow consumers must never send emails, charge money, or trigger unintended side effects.

Do not let two consumers write to the same target table without explicit ownership rules, idempotency, and version-conflict handling. Using separate projections/tables makes comparison and rollback safer.

## 11. Separating projection replay from business side effects

An event handler may perform multiple tasks: updating a projection, sending an email, issuing an invoice, calling a payment API, or emitting downstream events. When replaying history to rebuild a read model, you usually want only to recompute the projection; re-running all side effects can cause real-world harm.

Separate responsibilities:

- Projection handlers update read data only and are safe to rebuild.
- Business process handlers act on new commands/events per business rules.
- Notification/payment adapters run only for new business requests with appropriate idempotency keys.
- Events emitted by migration/replay carry distinct metadata and explicit policies.

If handlers cannot be separated, enforce an explicit replay policy to disable or mock disallowed side effects. Do not rely on ad-hoc environment variables without testing and auditing. Any side effect permitted during replay must be idempotent, scope-limited, and thoroughly logged.

## 12. Replay and Spring Modulith

Spring Modulith provides in-process application event publication and module-scoped listeners. With `@ApplicationModuleListener`, listeners run asynchronously after commit via the framework mechanism; the Event Publication Registry tracks publications to listeners.

For migration replay:

- If the goal is resubmitting an incomplete publication, use the public APIs/mechanisms of `EventPublicationRegistry` for your Spring Modulith version.
- If the goal is replaying full history, read events from an event store, broker, outbox/archive, or purpose-built snapshot/history store.
- If legacy events remain in the publication registry, new code must either deserialize them or handle/quarantine them prior to resubmission.
- If creating a new projection, prefer a dedicated target listener/consumer to avoid overwriting a projection serving live traffic.
- Monitor incomplete publications separately from replay backlogs and broker consumer lag.

Do not update internal Event Publication Registry tables directly to trigger replays or mark publications completed. The registry is a publication-tracking mechanism, not a general migration tool.

## 13. Controlled replay workflow

An operational procedure should break down into resumable phases:

### Phase A — Preparation

1. Define the replay goal, event scope, and target consumers.
2. Verify historical source completeness, access permissions, and retention.
3. Identify supported schema versions and transformation code.
4. Specify allowed, disabled, and mocked side effects.
5. Create a replay run ID, manifest, and initial checkpoints.
6. Choose rate limits, concurrency, timeouts, and stop criteria.

### Phase B — Dry run

1. Read a representative sample covering every event type/version.
2. Deserialize and upcast payloads.
3. Verify aggregate IDs, sequences, event IDs, and required fields.
4. Estimate expected record counts and error categories.
5. Execute against a test projection or read-only mode.
6. Reconcile results against the source and confirm zero out-of-scope side effects.

### Phase C — Executing replay

1. Read by partition/stream/sequence from chosen checkpoints.
2. Apply deterministic, repeatable transformations.
3. Persist projections/inboxes and checkpoints under appropriate transactions.
4. Rate-limit throughput to avoid overloading databases or brokers.
5. Route unprocessable records to quarantine/DLQ with original metadata.
6. Record progress per replay run and data source.

### Phase D — Reconciliation and cutover

1. Confirm reading reached the target watermark.
2. Confirm no partitions/aggregates were skipped.
3. Reconcile counts, aggregates, versions, and sample business cases.
4. Check live consumer lag and catch up on newly arrived events.
5. Switch read traffic or consumer ownership per plan.
6. Monitor errors and keep rollback readiness during the defined window.

## 14. Checkpoints and replay progress example

A checkpoint should identify source, scope, last contiguously processed position, and replay run. Example state structure:

```java
public record ReplayCheckpoint(
        UUID replayRunId,
        String sourceName,
        String streamOrTopic,
        int partition,
        long lastCompletedPosition,
        Instant updatedAt
) {}
```

This is an illustrative model. For aggregate-based event stores, checkpoint keys can be aggregate ID and sequence. For multi-partition sources, maintain a separate checkpoint per partition. When consumers process concurrently, record `lastCompletedPosition` only up to the highest contiguously finished offset.

Update checkpoints atomically with projections when both live in the same database transaction. If the checkpoint store lives in a separate system, design for at-least-once delivery and idempotency; never assume two independent writes commit together.

A replay run should also maintain a manifest containing:

- source identity and time/sequence/offset range;
- input schema versions and transformation version;
- target projection/topic;
- start and end timestamps;
- counts of events read, applied, skipped, failed, and quarantined;
- final checkpoint per partition/stream;
- archive checksums or integrity metadata if applicable.

## 15. Handling failed events during replay

Replay may encounter corrupted payloads, unsupported schemas, aggregate version gaps, deleted reference data, or transient database failures. Categorize them:

| Error category | Recommended handling |
| --- | --- |
| Transient failure | Bounded retries with backoff; hold checkpoint before incomplete event. |
| Unsupported schema | Quarantine with secured raw payload, event ID, and schema version; update mapper and replay. |
| Invalid payload | Do not fabricate repairs; log root cause and request source remediation. |
| Sequence gap | Halt aggregate/partition per policy or fetch an authoritative snapshot. |
| Duplicate | Inbox/version check detects and skips safely. |
| Historical business violation | Route to exception workflow; do not force old events through incompatible new rules. |

Never advance a checkpoint past a failed event if doing so drops necessary changes. If policy permits skipping an event, record the skip decision in the manifest/audit log with justification and assessed impact.

## 16. Post-replay reconciliation

Reaching the end of the source does not guarantee target data is accurate. Reconcile across multiple dimensions:

- Events read equal events classified as applied, duplicate, approved-skip, or quarantined.
- Zero offset/sequence gaps exist across the target range.
- Rebuilt aggregate counts match the source.
- Total quantities, monetary sums, or critical business invariants match rules.
- Projection versions are not below the expected watermark.
- Zero out-of-scope side effects occurred.
- Live consumers dropped zero events during cutover.

For large datasets, reconcile by partition, date, tenant, or aggregate range. Use checksums/canonical representations where feasible. Categorize discrepancies before deciding whether to rerun the entire range or a targeted slice.

## 17. Cutover and rollback

Before cutover, keep the old projection serving read traffic while the new projection is built and validated. Once the new projection reaches the watermark and passes reconciliation, switch query services or routing to the new projection reversibly.

A blue-green strategy:

1. Create `order_summary_v2` or a new projection namespace.
2. Replay history into V2.
3. Catch up on live events after the watermark.
4. Compare V1 and V2 over the same data range.
5. Switch read traffic to V2.
6. Monitor errors and latency; retain V1 during the rollback window.
7. Delete V1 only after the rollback window expires and audit records are archived.

Rolling back read traffic is far simpler than rolling back side effects. If replay sent emails, captured payments, or created external transactions, flipping a database pointer will not undo them. Therefore, isolate and guard side effects before executing replay.

## 18. Security and sensitive data during replay

Replay often reads large volumes of historical data and may move payloads into new environments. Protect data throughout:

- Grant least-privilege source read and target write permissions to replay workers.
- Never copy sensitive payloads into logs, consoles, tickets, or manifests.
- Use TLS and encryption at rest for archives, brokers, and databases.
- Protect decryption keys via KMS/secret managers; never embed keys in events.
- Enforce retention limits on replay copies and quarantine stores per data policy.
- Audit who initiated the run, scope, `replayRunId`, and cutover actions.
- Never replay production data into lower-security environments without masking/tokenization.

If data was erased under valid compliance requests, replay must not resurrect that data from old events without evaluating erasure policies and retention obligations. Maintain suppression/tombstone rules or transformations that strip restricted data.

## 19. Replay metrics and observability

Every replay run should measure:

- events read per second and events applied per second;
- counts of applied, duplicate, skipped, failed, and quarantined events;
- latest checkpoint/offset per partition or stream;
- lag relative to watermark and live head;
- deserialization, transformation, and projection write latencies;
- retry counts, exhausted retries, and oldest failing event age;
- suppressed versus permitted side effects;
- reconciliation results and cutover duration.

Logs/traces should include `replayRunId`, `eventId`, event type, schema version, aggregate ID/version, source position, transformation version, and outcome. Do not use unique IDs as high-cardinality metric labels; keep them in controlled logs for tracing.

Alerts should focus on stalled replays, non-decreasing lag, rising schema errors, frozen checkpoints, missing partition data, or quarantine counts exceeding thresholds. When collectors fail to read sources or checkpoints, surface an observability error rather than reporting zero backlog.

## 20. Pseudo-code example for a replay worker

```java
public void replay(ReplayRange range, ReplayRun run) {
    for (SourceRecord record : source.readFrom(range, run.checkpoint())) {
        CanonicalEvent event = decoder.toCanonical(record);

        try {
            target.applyIdempotently(event, run.id(), record.position());
            checkpointStore.markCompleted(record.position());
            metrics.applied(event.type());
        } catch (TransientReplayException exception) {
            metrics.failed("transient");
            throw exception; // keep checkpoint before incomplete position
        } catch (UnsupportedSchemaException exception) {
            quarantine.store(record, run.id(), exception.code());
            metrics.quarantined(event.type());
            throw exception; // requires explicit decision on whether skipping is allowed
        }
    }
}
```

This pseudo-code illustrates control flow, not a drop-in production implementation. In production, ensure `target.applyIdempotently` and the checkpoint share appropriate transaction boundaries; if the checkpoint store lives in a separate database, accept potential re-reads and rely on idempotency. Quarantining and throwing also needs explicit policy: hold the checkpoint to stop at the failing event, or log an approved skip and advance. Never automatically skip all schema errors.

## 21. Checklist before post-migration replay

- [ ] Replay goal and target consumer/projection are clearly defined.
- [ ] Historical source is complete with appropriate retention and read access.
- [ ] Replay is distinguished from Event Publication Registry retry/resubmit.
- [ ] Event ID, schema version, aggregate version, and source position are preserved.
- [ ] Transformations/upcasters exist for every supported schema version.
- [ ] Checkpoints/watermarks are tracked per partition or stream.
- [ ] Consumers are idempotent; duplicates and crash windows are accounted for.
- [ ] Aggregate ordering and sequence gaps are explicitly handled.
- [ ] Side effects outside projections are disabled, mocked, or idempotency-protected.
- [ ] Dry runs, shadow projections, and rate limits are configured.
- [ ] Live traffic is coordinated via snapshot/watermark/catch-up.
- [ ] Quarantine, retry policies, and audited skip rules are in place.
- [ ] Counts, versions, totals, and business data are reconciled.
- [ ] Cutover/rollback, retention, and sensitive data protections are defined.
- [ ] Per-run metrics and investigative logs are available.

Post-migration replay lets systems rebuild projections or migrate consumers to new contracts while preserving business history. In Spring Modulith, distinguish incomplete publications tracked by the Event Publication Registry from historical replay sourced from event stores, brokers, outboxes, or archives. By preserving event identity, controlling schema conversions, checkpointing accurately by source, processing idempotently, and isolating side effects from rebuilds, migrations can be rerun, reconciled, and cut over safely.
