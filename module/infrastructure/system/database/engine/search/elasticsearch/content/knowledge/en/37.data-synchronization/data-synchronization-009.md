# Dead-Letter Queues, Event Replay, and Sync Recovery

An Elasticsearch synchronization pipeline can encounter failures that cannot be resolved immediately when an event arrives: data violating mappings, malformed payloads, application versions unable to handle new schemas, cluster overload, or a dependent service temporarily losing connectivity. If a consumer drops messages, Elasticsearch misses data. If a consumer retries endlessly, one failing message can tie up resources and block subsequent messages.

A Dead-Letter Queue (DLQ) provides a place to hold events that have exhausted retry policies or require operator intervention. A DLQ is only part of recovery. To restore accurate synchronization, the system also needs error classification, rich context capture, root-cause remediation, controlled replay, order preservation, and reconciliation against the source.

Within Elasticsearch architectures, treat the source data as the basis for recovery and treat Elasticsearch as a projection serving search, analytics, or queries. The pipeline must be capable of reconstructing projections when subsets of events are lost, arrive out of order, or fail initial processing.

## 1. What Problem Does a DLQ Solve?

A DLQ isolates messages that cannot proceed along the normal processing path. It separates failing messages from the main stream, preserves evidence for debugging, and allows reprocessing once the underlying cause is resolved.

A DLQ does not fix data by itself, nor does it guarantee accurate synchronization on its own. A message sitting in a DLQ means the system has quarantined it; the corresponding business state in Elasticsearch likely remains out of date.

DLQs can be implemented in several forms:

| Storage | Use Case | What to Manage |
|---|---|---|
| Kafka DLQ topic | Pipelines using Kafka as message broker | Partitions, retention, access control, and original topic offsets |
| Broker dead-letter queue | Systems using RabbitMQ or brokers with dead-letter exchanges | Routing keys, dead-letter policies, TTL, and queue limits |
| Logstash Dead Letter Queue | Logstash pipelines retaining events rejected by outputs | Per-pipeline DLQ config, disk capacity, and replay input |
| Database or object storage | Long-term failure tracking, large payloads, or approval workflows | Unique keys, permissions, encryption, retention, and replay tooling |

Elasticsearch does not provide a general-purpose message queue to replace a broker. While DLQ records can be written to a separate Elasticsearch index, you must ensure the exact failure preventing writes to the target index does not also drop DLQ records. For critical pipelines, use an independent store or a proven durable write mechanism.

DLQs suit errors tied to a specific message or batch of messages. If the entire Elasticsearch cluster goes down, credentials expire, or the target index was deleted, that is a systemic failure. Dumping all messages into a DLQ during a systemic outage masks the outage and inflates replay backlogs. Pause or throttle consumers, fix the underlying issue, and resume from checkpoints.

## 2. Classifying Errors Before Retrying or Routing to DLQ

Not every error warrants retrying, and not every error belongs in a DLQ. Classify errors by root cause, system state, and whether re-executing the identical payload can succeed.

| Error Category | Examples | Recommended Action |
|---|---|---|
| Transient errors | Timeouts, brief disconnects, HTTP 429, 502, 503, or 504 | Retry with backoff; inspect cluster health and rate limits |
| Data errors | Mapping conflicts, wrong field types, invalid JSON, missing required keys | Quarantine in DLQ after confirming message-specific cause; fix data or mapping, then replay |
| Schema or version errors | Consumer lacks support for new schema, converter rejects new enum | Preserve original payload, upgrade consumer or apply controlled transform, then replay |
| Identity or ordering errors | Missing event ID, invalid source version, unexpected version conflict | Quarantine or hold for investigation; never fabricate IDs or alter versions arbitrarily |
| Configuration or permission errors | Bad credentials, missing write privileges, missing target index/alias | Stop or pause pipeline and fix configuration; avoid mass DLQ flooding |
| Business logic errors | Event violates invariants or cannot apply against current state | Quarantine, verify with source or data owner before deciding replay |

An HTTP `200` response from the Bulk API does not mean all documents succeeded. Read the `errors` flag and inspect every item's result. For example, a single batch may mix succeeded items, `429` items, and `400` mapping failures. Retrying the entire batch indiscriminately repeats completed work and keeps sending invalid payloads.

Sample Bulk API response containing one failed item:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v1",
        "_id": "p1_abc",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "products-v1",
        "_id": "p1_def",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price]"
        }
      }
    }
  ]
}
```

The consumer must handle each item individually: the first succeeded; the second needs investigation or DLQ quarantine. In production, read the full `error` object and returned metadata to apply the right policy rather than relying solely on the outer HTTP status code.

Status `409` also requires contextual classification. With external versioning, a version conflict may indicate a late old event or a same-version replay—an expected outcome when stored state is already newer. Yet two differing payloads sharing the same version may indicate a source bug. Never blindly route every `409` to the DLQ or silently drop it without inspection.

## 3. Designing Bounded Retries

Retries resolve errors that can self-heal. A retry policy needs caps on attempt count, total elapsed wait time, progressive backoff, and explicit stop conditions. Never retry infinitely inside a synchronous loop, as one broken message can pin a worker forever.

### Exponential Backoff and Jitter

A common formula for attempt `n` is:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

You can apply full jitter by picking a random wait interval between 0 and `d_n`. Jitter keeps multiple consumers from retrying simultaneously the moment a cluster recovers. When servers return `Retry-After`, honor that value per client policy.

Illustrative configuration:

```yaml
retry:
  max-attempts: 6
  base-delay: 500ms
  max-delay: 30s
  max-elapsed-time: 3m
  jitter: full
  retryable-statuses:
    - 429
    - 502
    - 503
    - 504
```

These values are only a starting baseline. Tune them for cluster latency, load, source throughput, and business SLAs. If retries occur at multiple layers simultaneously—such as HTTP client retries, Elasticsearch client retries, and message consumer retries—total attempts can multiply unexpectedly. Define one unified retry budget and track attempt counts across layers.

### In-Place Retries vs. Retry Topics

In-place retries hold the current message and sleep before retrying. This is simple to build, though it blocks subsequent messages in the same partition or worker, especially when brokers enforce per-partition ordering.

Retry topics or delayed queues move failed messages to a separate wait queue with a scheduled retry timestamp. This unblocks the main consumer, though it can alter processing order. If events for the same entity are sequential deltas, keep them partitioned by key and enforce lower-version-first ordering, or detect sequence gaps and wait for missing events.

Never send transient failures straight to the DLQ after a single failure. Use retry topics or bounded retry schedules first; escalate to the DLQ only once the retry budget is exhausted or the error is verified non-retryable.

### Backpressure and Circuit Breakers

When Elasticsearch returns frequent `429` responses, the cluster is likely under heavy load. Aggressive retries make matters worse. Consumers should lower concurrency, throttle bulk rates, pause ingestion, or trip a circuit breaker at defined thresholds. Once the cluster recovers, ramp load back gradually while watching queue lag, write rejections, heap, disk, and latency.

If configuration errors like `401` or `403` hit every message, halt the pipeline and alert immediately. Do not turn an authorization failure into thousands of DLQ records.

## 4. Designing Rich DLQ Records

A DLQ record must give operators everything needed to reproduce the failure, trace the source message, fix the cause, and replay safely. Storing raw payloads alone is not enough.

Sample envelope for a Kafka DLQ topic or dedicated failure store:

```json
{
  "dlq_id": "consumer-products:evt-8f21",
  "event_id": "evt-8f21",
  "consumer_name": "products-indexer-v2",
  "source": {
    "topic": "product-events",
    "partition": 4,
    "offset": 91822,
    "message_key": "tenant-7:product-1007",
    "published_at": "2026-11-29T08:30:00Z"
  },
  "event": {
    "schema_version": 3,
    "source_version": 42,
    "type": "ProductUpdated",
    "payload": {
      "tenant_id": "tenant-7",
      "product_id": "product-1007",
      "price": "invalid-value"
    }
  },
  "target": {
    "index_alias": "products-write",
    "routing": "tenant-7"
  },
  "failure": {
    "category": "DATA_MAPPING",
    "error_type": "mapper_parsing_exception",
    "message": "failed to parse field [price]",
    "first_failed_at": "2026-11-29T08:31:00Z",
    "last_failed_at": "2026-11-29T08:34:00Z",
    "attempt_count": 6,
    "consumer_version": "2.4.1"
  },
  "trace_id": "trace-71d2",
  "status": "QUARANTINED"
}
```

Essential fields typically include:

- Original payload and headers, preserving data types and encoding.
- Event ID, business key, source version, and schema version.
- Source topic/queue, partition, offset or delivery tag, message key, and publish timestamp.
- Consumer name, application version, pipeline, and target index/alias.
- Routing, ingest pipeline, or parameters needed to replay the write operation.
- Error category, code, sanitized message, attempt count, and first/last failure timestamps.
- Trace ID or correlation ID linking publisher, broker, and consumer logs.

Never store credentials, access tokens, or secrets inside DLQ records. If payloads carry personal or sensitive data, enforce encryption, restricted access, retention limits, and erasure workflows. Stack traces may expose internal paths or sensitive values; store a sanitized summary in the DLQ and keep full diagnostics in access-controlled logging systems.

DLQ keys should help identify duplicates—for instance, combining consumer name and event ID. However, if the same event fails multiple times for distinct reasons, keep an attempt history or separate failure records rather than overwriting earlier evidence. The DLQ should also track resolution status, approver, remediation reason, and replay timestamp.

## 5. Preventing Message Loss When Routing to a DLQ

Consumers typically execute two separate operations: writing the message to the DLQ and acknowledging/committing the message on the source broker. Committing before the DLQ write is durable risks crashing in between and losing the message. Writing to the DLQ before committing risks crashing before commit, causing redelivery and duplicate DLQ entries.

Follow this core principle: acknowledge the source message only after either normal processing succeeds or the DLQ record is durably persisted. Because both steps may not share a single transaction, design for duplicates and deduplicate via idempotency keys.

In Kafka, when the DLQ producer and consumer offset commits target the same Kafka cluster, Kafka transactions can wrap publishing to the DLQ topic and committing source offsets into one transaction. This avoids half-completed state within Kafka. Even then, Elasticsearch writes remain outside that Kafka transaction, so consumers still require stable document IDs, source versions, and safe retries.

Without shared transactions, write the DLQ record with a deterministic key, await durable persistence confirmation, and then commit the offset. If a crash duplicates the DLQ record, replay tooling must deduplicate by event ID and consumer name. On other brokers, verify supported acknowledgement and dead-letter routing semantics and trace the exact acknowledgement point.

Avoid routing dead-lettered messages straight back into the failing queue. A DLQ loop replays failing messages endlessly and exhausts system resources. A DLQ should be a distinct quarantine destination with alerting and separate consumption tooling.

## 6. Investigating and Fixing Root Causes Before Replay

Replaying malformed data without fixing the root cause simply triggers another failure. Before replaying, determine the error category and blast radius.

A triage workflow typically includes:

1. **Scope identification:** Locate affected consumer, topic, partition, offset, event ID, tenant, source version, and target index.
2. **Error grouping:** Separate transient errors from mapping, schema, business data, authorization, and ordering issues.
3. **Impact sizing:** Determine whether failures affect one event, one tenant, one schema version, or the whole pipeline; locate related events quarantined around the same time.
4. **Source verification:** Inspect the raw payload, current source state, and version history in the source of truth.
5. **Remediation:** Update mappings/indexes, deploy compatible consumers, repair source data via audited flows, or fix configuration.
6. **Testing:** Replay a representative sample in a test environment or isolated target index.
7. **Replay approval:** Verify transformation rules, versions, routing, target index, and rate limits.

For mapping errors, inspect indexed field types and compatibility with incoming values. An already-mapped field often cannot change types in place; you may need to create a new index with corrected mappings and reindex or backfill. Never weaken mappings solely to accept bad values without checking the data contract.

For new schema errors, preserve the original payload and schema version. Implement explicitly versioned converters transforming older schemas into the format understood by current consumers. Never mutate DLQ payloads in place without retaining the original payload, operator identity, and transformation rule.

For source data bugs, coordinate with data owners to fix records or emit corrective events with newer versions. Never artificially assign a newer source version to an older payload; doing so lets stale data beat fresh data under external versioning.

## 7. Safe, Resumable Replay

Replay reintroduces quarantined events back into processing. Replay tooling should run as a dedicated consumer or job with checkpoints, rate limits, and audit logs. Do not change the event ID during replay; a replayed event still represents the same business change.

### Preserving Identity and Context

Replays must preserve or faithfully reproduce:

- Event ID and business keys.
- Original source version and schema version.
- Document ID generation rules, routing, and destination index.
- Event timestamp and correlation ID when part of the data contract.
- Deduplication state and attempt history.

If payload transformation is necessary, record the converter version and store both original and transformed payloads. Never mint new event IDs merely to bypass deduplication. When business logic genuinely produces a new change, the source must issue a new event with a new ID and version.

### Using Source Versions to Prevent Overwriting Newer Data

Suppose a product document currently has `source_version=50`, while a DLQ event carries version 47. During replay, writing with external version 47 is rejected by Elasticsearch because stored state is newer. This is usually the right outcome: stale events must not overwrite newer state.

If replaying event version 51, the write can succeed. When stored and event versions are equal, compare event IDs and payloads to distinguish a replay of the same event from conflicting contents. Use `external_gte` only when the source guarantees a version maps strictly to one immutable payload.

For delta events—such as incrementing stock by 3—you cannot skip an event just because a higher version exists if that prior delta was never applied. Detect sequence gaps, replay in exact order, or reconstruct state from a source snapshot. External versioning blocks stale writes but cannot reconstruct skipped cumulative additions.

### Replaying in Small Batches

A replay run should proceed through these steps:

1. Select a DLQ subset by error category, time range, tenant, or schema version.
2. Check counts and run a dry-run verifying target index, routing, converter, and expected event count.
3. Run a small canary batch, inspect every Bulk item result, and verify written documents.
4. Ramp batch size and concurrency gradually within Elasticsearch capacity.
5. Persist checkpoints after each completed group; never mark DLQ records succeeded before writes are confirmed.
6. Halt automatically if error rates, latency, queue lag, or write rejections exceed thresholds.
7. Mark status `REPLAYED` only after verifying outcomes; keep full history and evidence.

Sample DLQ lifecycle states:

```text
QUARANTINED
    -> TRIAGED
    -> READY_TO_REPLAY
    -> REPLAYING
    -> REPLAYED

Other terminal or retry paths:
    TRIAGED -> REJECTED
    REPLAYING -> QUARANTINED (if replay fails)
```

Every replay run should record `replay_run_id`, initiating user/service, timestamp, filters, converter version, target alias, and results. This answers which events replayed, which remain pending, and which replay introduced new failures.

### Avoiding Infinite Replay Loops

If a replay fails again, do not automatically append a duplicate DLQ copy and re-trigger replays endlessly. Update attempt history, preserve the same event ID, and return its status to quarantine. Enforce automatic replay limits; cases requiring data fixes or approvals must stop for owner decisions.

If replaying back into the main processing pipeline, attach replay source metadata so failing messages do not loop endlessly into new DLQ entries. Never use replay flags to bypass validation or idempotency checks.

## 8. Incremental Sync Recovery

Incremental recovery works when checkpoints or missing event ranges are known and the source still retains full change history.

Follow this sequence:

1. Fix the issue that halted consumers or routed messages to the DLQ.
2. Determine the last safely processed checkpoint and the earliest potentially missed checkpoint.
3. Verify broker or outbox retention still covers all events in that range.
4. Replay from the checkpoint or select matching DLQ records in scope.
5. Enforce stable document IDs and source versions so older records cannot overwrite newer state.
6. Monitor consumer lag, replayed event counts, version conflicts, and Bulk API failures.
7. Reconcile source against Elasticsearch after catching up.

Checkpoints must reflect true processing boundaries. In Kafka, a committed offset represents what a consumer claimed it handled; it does not prove every Elasticsearch document was written if the app committed prematurely. If a consumer processes records concurrently within a partition, track completion order or persist custom checkpoints so incomplete earlier messages are never skipped.

When replaying from a broker, avoid rewinding offsets on a production consumer group if doing so affects other consumers or triggers unintended wide replays. Use a dedicated backfill/replay consumer group filtered by partition and offset, writing to the same index under idempotent rules. Ensure replays do not race out of order against live streams.

For transactional outbox or CDC sources, anchor checkpoints on log sequences, binlog positions, or equivalent tokens. Never infer checkpoints from consumer arrival times, since delays and retries distort order.

## 9. Full Resync and Index Rebuilds

When event history has expired, DLQs were lost, checkpoints are untrustworthy, or widespread drift is found, message-by-message replay may not suffice. You must rebuild the Elasticsearch projection from the authoritative source.

### Snapshot Restore vs. Full Resync

Restoring an Elasticsearch snapshot recovers cluster/index state backed up at a specific point in time. This fits disaster recovery when restoring indexes or clusters. If the snapshot already held drifted data, restoring preserves that drift.

Full resync re-reads authoritative data from the source system and rebuilds documents. This fits schema changes, mapping fixes, ingestion logic updates, or ensuring projections reflect current source state. Both approaches can pair together: restore snapshots to bring infrastructure back online, then reconcile or resync drifted segments.

### Snapshot Plus CDC to Avoid Missing Changes

A rebuild process can combine a consistent snapshot with CDC:

1. Pick an exact, identifiable source point or checkpoint `T0`.
2. Capture all changes occurring after `T0` via CDC or an outbox.
3. Read the source snapshot at `T0` and bulk-index into a new index.
4. Apply events occurring after `T0` in order while keeping source versions.
5. Continue consuming CDC until the new index catches up with the live stream.
6. Reconcile counts, keys, versions, and checksums per partition.
7. Switch read/write aliases to the new index via atomic alias operations once verified.
8. Retain the old index during the agreed rollback window, then clean up per retention policy.

Crucially, the snapshot and CDC stream must share a consistent boundary. Reading a snapshot while the source keeps changing without a shared checkpoint risks missing or double-applying updates. Duplicates are handled by idempotency; missing events must be prevented by proper snapshot/CDC alignment.

### Rebuilding with a New Index and Alias

Never make breaking mapping changes in place on a live serving index. Create a new index—such as `products-v2`—with verified mappings and settings. Backfill data, catch up CDC, reconcile, and switch the read alias to the new index. If using a write alias, switch it in coordination so all writers target the new index.

Alias actions can combine `remove` and `add` in one request to swap endpoints atomically at the cluster-state level:

```http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add":    { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add":    { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

This example assumes both aliases exist and all writers target aliases. Check real cluster configs, permissions, routing, ingest pipelines, and whether any service still writes directly to physical index names before swapping. A stray writer targeting `products-v1` keeps mutating the old index post-cutover.

If rollback is required, verify whether the old index still receives writes and how post-cutover mutations will sync back. Simply flipping aliases back does not automatically copy new changes from the new index into the old one.

## 10. Reconciliation After Replay or Resync

A technically completed replay does not yet prove data accuracy. Validate outcomes across multiple layers.

| Check | How It Is Performed | Purpose |
|---|---|---|
| Record counts | Count by tenant, entity type, or key range | Spot missing records or unexpected spikes |
| Key sets | Compare business keys between source and Elasticsearch | Identify missing or extra documents |
| Source versions | Compare per-entity versions | Detect stale documents lagging behind source |
| Checksums | Hash normalized business fields | Catch differing payloads despite matching counts |
| Remaining DLQ | Count by status, error type, and age | Confirm quarantined backlog was handled |
| Consumer lag | Compare checkpoint against latest source position | Confirm pipeline caught up |

When comparing checksums, enforce identical field ordering and normalize dates, decimals, nulls, and Unicode. Never hash arbitrary JSON strings whose serialization order may vary. On large indexes, partition reconciliation by tenant, hash buckets, or key ranges so partial reruns are easy.

When querying right after bulk indexing, account for Elasticsearch's refresh interval. A written document may not yet appear in search results immediately. Never assume data was lost simply because an instant search query missed it; separate write acknowledgements from post-refresh search visibility. Use `refresh=wait_for` only where read-after-write visibility is strictly required, as overuse hurts throughput.

Persist reconciliation results with run ID, checkpoints, index name, timestamp, and key scope. Unresolved discrepancies must have assigned owners and tracking states rather than stopping at an aggregate number.

## 11. DLQ Observability and Operations

Treat a DLQ as an active work queue with age, depth, and status tracking. A flat DLQ holding months-old failed messages still represents significant risk.

Monitor these indicators:

- Total DLQ records and arrival rate over time.
- Age of the oldest unhandled record.
- Breakdowns by error category, consumer, schema version, tenant, and target index.
- Retry rate, average attempt count, and retry success rate.
- Replay throughput, replay failure rate, and estimated recovery time.
- Consumer lag, checkpoints, and events skipped due to version conflicts.
- Elasticsearch bulk item errors, `429` counts, indexing latency, write rejections, and cluster health.
- Processed events awaiting reconciliation.

Base alerts on both growth rate and backlog age. A trickle of DLQ records can occur normally in large systems, whereas records aging past SLAs or sudden spikes in one error category require immediate action.

Set retention long enough for investigation and recovery while bounding disk growth via cleanup policies. Before deleting any DLQ record, verify it was successfully replayed, explicitly rejected with justification, or archived per regulations. Never purge records merely due to age without assessing recovery impact.

## 12. Sample Recovery Runbook

When noticing a rapid DLQ spike or source-to-Elasticsearch drift, operators can follow this sequence:

1. **Stabilize the pipeline:** Check cluster, broker, consumer, and source health; throttle or pause consumers if facing systemic errors.
2. **Isolate scope:** Identify start time, affected consumer, tenant, index, schema version, partition, and checkpoint.
3. **Preserve evidence:** Confirm DLQ persistence is durable, capture logs and metadata, and never alter or delete raw payloads.
4. **Pick a recovery strategy:** Retry transient failures, run selective DLQ replays, re-read CDC, or execute a full source resync.
5. **Fix and test:** Fix mappings, converters, permissions, or source data; verify with a representative event sample.
6. **Recover under control:** Run canary batches, apply rate limits, monitor every Bulk item, and save replay checkpoints.
7. **Reconcile:** Compare keys, versions, checksums, lag, and remaining DLQ entries.
8. **Close incident:** Document root cause, data scope, replayed counts, remaining discrepancies, and preventive actions.

Illustrative pseudocode for consumer decision flow:

```text
result = write_event_to_elasticsearch(event)

if result.success:
    acknowledge_source_message()
else:
    category = classify(result, event)

    if category == TRANSIENT and retry_budget_available(event):
        schedule_retry_with_backoff(event)
    elif category == SYSTEMIC:
        pause_or_throttle_consumer()
        raise_operational_alert()
    else:
        persist_dlq_record(event, result, category)
        wait_until_dlq_is_durable()
        acknowledge_source_message()
```

This illustrates the conceptual flow. In production implementations, `schedule_retry` must ensure messages are never acknowledged before retry schedules persist durably; `persist_dlq_record` must handle crashes between DLQ writes and source acknowledgements; and Bulk API handling must classify per item rather than applying one outcome to the entire request.

## 13. Common Mistakes

- **Routing every error to the DLQ:** Config mistakes or cluster outages flood the DLQ and obscure systemic failures. Classify errors first.
- **Infinite retries:** Poison messages tie up workers and stall partitions. Enforce retry budgets, backoff, and time caps.
- **Committing offsets before persisting DLQ records:** Crashes drop messages permanently. Acknowledge only after main success or durable DLQ writes.
- **Checking only the Bulk API HTTP status:** Requests return success even when individual items fail. Check every item.
- **Replaying payloads without preserving event IDs:** Breaks deduplication and triggers duplicate side effects. Preserve event identity.
- **Replaying stale events over newer state:** Regresses document versions. Enforce source versions and ordering rules.
- **Replaying deltas out of order:** Cumulative increments or state transitions corrupt outcomes. Recover in order or rebuild from snapshots.
- **Mutating original payloads in place:** Destroys evidence and prevents reproduction. Preserve raw originals, converter versions, and audit trails.
- **Dumping the whole DLQ into production at once:** Causes write rejections and degrades live traffic. Use canaries, rate limits, and checkpoints.
- **Assuming snapshot restores fix drift:** Snapshots can bake in prior drift. Reconcile or full-resync from the source of truth.
- **Swapping aliases before backfill catches up with CDC:** Post-snapshot changes go missing. Verify checkpoints and lag before cutover.
- **Deleting DLQ records immediately on replay dispatch:** Replays can fail afterward. Close records only after verified outcomes and saved audits.

## 14. Pre-Production Design Checklist

Before launching a pipeline into production, confirm:

1. Which errors retry, which route to the DLQ, and which systemic errors pause consumers?
2. Where are retry budgets, backoff, jitter, concurrency, and circuit breakers configured?
3. Does the DLQ capture original payload, event ID, source version, schema version, offset, routing, error details, and trace ID?
4. Are source messages acknowledged only after confirmed Elasticsearch writes or durable DLQ writes?
5. Are duplicate DLQ entries handled safely if crashes happen between DLQ writes and offset commits?
6. Do replays support dry runs, canaries, rate limits, checkpoints, audits, and emergency kill switches?
7. Do replays preserve original event IDs, document IDs, source versions, and routing?
8. Are delta events recovered in strict order or rebuilt from snapshots?
9. Is there a full-resync plan when event retention or checkpoints expire?
10. Do snapshots and CDC share a consistent boundary so changes are never dropped?
11. Are new indexes verified for mappings, counts, keys, versions, and checksums prior to alias swap?
12. Does the DLQ have retention, access control, encryption, backlog-age alerts, and assigned owners?

A well-designed recovery pipeline can explain where every event sits, why it failed, when it was last retried, and how to bring it back to a valid state. Combining durable DLQs, bounded retries, idempotent replays, clear checkpoints, and reconciliation against the source enables Elasticsearch to recover from failures without silently dropping or regressing data.
