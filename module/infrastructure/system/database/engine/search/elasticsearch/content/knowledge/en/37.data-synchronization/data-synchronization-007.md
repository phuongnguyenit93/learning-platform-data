# Backfilling Initial Data in Parallel with Update Streams

When introducing Elasticsearch into a system that already holds data, millions of initial documents must often be loaded while the application continues creating, updating, and deleting source data. Loading this historical data is called **backfill**. Subsequent changes are typically forwarded via Change Data Capture (CDC), a transactional outbox, or an equivalent synchronization mechanism.

The primary challenge is keeping each document's latest state accurate while both streams operate concurrently. If the backfill writes an older snapshot after CDC already wrote a newer update, fresh data gets overwritten. If CDC starts only after backfill finishes, changes occurring during the historical load can be missed. You must establish a common point of consistency, preserve per-entity change ordering, handle duplicates safely, and switch applications to the new index only after verifying completeness.

## 1. Architecture for Backfill Combined with Update Streams

A typical architecture includes these components:

- **Source of truth:** The database or business system that owns the data.
- **Snapshot/backfill reader:** Reads data state at a consistent point in time and splits it into batches.
- **CDC/outbox reader:** Collects inserts, updates, and deletes occurring after the snapshot point.
- **Durable checkpoint:** Stores read positions and processing progress so work can resume after failures.
- **Elasticsearch bulk writer:** Writes documents in batches to the destination index.
- **Validation and cutover:** Compares data, waits for CDC catch-up, and switches the alias or read configuration.

```mermaid
flowchart TD
    DB[(Source database)] -->|consistent snapshot at T0| BF[Backfill reader]
    DB -->|CDC starting from log position T0| CDC[CDC capture]
    BF --> BQ[Backfill batches]
    CDC --> CQ[Durable CDC log / queue]
    BQ -->|bulk + source version| ES[(Elasticsearch index v2)]
    CQ -->|ordered events + source version| ES
    BQ --> CP[Checkpoint store]
    CQ --> CP
    ES --> V[Validation and lag check]
    CP --> V
    V -->|complete data, lag near 0| CUT[Atomic alias cutover]
    CUT --> APP[Application reads new index]
```

The diagram shows two streams targeting the destination index. To prevent backfill from overwriting newer updates, enforce one of two mechanisms: buffer CDC in a durable queue and replay it after backfill finishes, or apply a source version/ordering guard so every write is compared by data version. Running two writers concurrently without either mechanism is unsafe.

## 2. Establishing the Consistency Point T0

Before reading the snapshot, determine **watermark T0**: the position in the transaction log or change stream at which the source snapshot is consistent. Depending on the technology, this watermark may be a database log sequence number (LSN), binlog file/position, SCN, offset, or checkpoint token.

High-level sequence:

1. Start CDC capture and record the consistent log position `T0` using the connector/database snapshot mechanism.
2. Create a consistent snapshot reflecting source state at that exact `T0`.
3. Begin backfilling from that snapshot.
4. Keep durably storing all CDC events after `T0` while backfill runs.
5. After backfill finishes, replay CDC from `T0` to bring the index to the latest state; or process concurrently with backfill if a reliable source version guard is in place.

Never derive `T0` by reading the application clock and using current wall-clock time as the boundary. Machine clocks, open transactions, and commit delays can leave gaps or overlaps between the snapshot and CDC. Always use the consistent snapshot mechanism supported by the connector/database.

### If the Source Does Not Support Log-Position-Aligned Snapshots

Alternative approaches may be needed:

- Pause writes briefly to take a snapshot and record a watermark.
- Use a transactional outbox written within business transactions, then backfill and replay the outbox by sequence.
- Use snapshot isolation / repeatable read alongside the documented CDC protocol for your database.
- Accept an additional reconciliation/catch-up pass, while clearly defining how any missed changes are detected.

Never treat an ordinary multi-hour `SELECT` query as a consistent snapshot unless the database guarantees the corresponding isolation level.

## 3. Preparing the Destination Index Before Backfill

Create the destination index with predefined mappings, analyzers, shards/replicas, and lifecycle policies. Avoid letting dynamic mapping infer types from the first few documents, because the initial batch may not represent all data.

Example creating a new index:

```http
PUT products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "30s"
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" },
      "updated_at": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

The shard, replica, and refresh interval values are examples; choose them based on storage size, throughput, fault tolerance, and search visibility needs. `source_version` is a source-issued version number used to compare change ordering on the same document. Never substitute Elasticsearch's `_seq_no` for the source version, because `_seq_no` only reflects operation ordering inside an Elasticsearch shard.

Create stable aliases for the application, such as `products-read` and `products-write`. Initially, existing aliases can keep pointing to the old index; switch aliases only after validation. If direct writes must go to `v2` during backfill, writers must target the destination index name or a dedicated configured write alias.

## 4. Designing Document Keys and Source Versions

Every source record must map to a stable Elasticsearch `_id`. For instance, `product_id` from the database serves as `_id`. Never generate a random ID on each backfill or CDC replay, because separate changes to the same entity would produce separate documents.

Alongside the ID, include a comparable version:

| Field | Requirement |
|---|---|
| Document ID | Stable and unique per entity in the destination index |
| Source version | Increases monotonically on every change to the same entity |
| Event ID | Unique per CDC/outbox event for duplicate detection and auditing |
| Event operation | Distinguishes inserts, updates, and deletes |
| Source timestamp | Time of source change; useful for observability, not always sufficient for ordering |
| CDC checkpoint | Processed position in log/partition; used to resume the stream |

Event ordering should rely on a revision/sequence with clear semantics. Timestamps are unreliable ordering keys if multiple events share precision, clocks skew, or events replay. In multi-partition Kafka topics, offsets across two partitions cannot be compared as a global sequence; ensure events for the same entity go to the same partition with per-entity versions, or use another ordering mechanism.

If the source lacks per-row revisions, a comparable log sequence across all changes for the same entity can be used—provided both snapshot and CDC share the same ordering system and backfill versions accurately reflect snapshot state at `T0`.

## 5. Two Ways to Run Backfill Alongside CDC

### Approach A: Buffer CDC and Replay After Backfill

This is straightforward when a durable log with sufficient capacity is available:

1. Start CDC capture at `T0` and write events into a durable queue/log.
2. Run snapshot backfill into index `v2`.
3. During backfill, do not apply CDC to the same index yet; simply buffer and checkpoint capture safely.
4. Once backfill finishes, replay CDC in order starting from `T0`.
5. Once the consumer catches up to the log tail, continue processing new events in real time.

The advantage is that backfill can never overwrite a previously applied CDC event because CDC replays afterward. The disadvantage is that the queue must hold all changes during backfill and replay; monitor retention, disk capacity, and catch-up rate.

### Approach B: Apply Concurrently with a Source Version Guard

When CDC backlogs are large or catch-up time must be minimized, backfill and CDC can write concurrently if every operation carries a source version and Elasticsearch accepts only versions newer than the current document.

Example bulk index action using external versioning:

```http
POST _bulk
{"index":{"_index":"products-v2","_id":"p-100","version":42,"version_type":"external_gte"}}
{"product_id":"p-100","name":"Keyboard","price":129.90,"source_version":42}
```

If CDC update version 43 arrives first, backfill version 42 arriving later is rejected as stale. If backfill arrives first, CDC version 43 overwrites it with the newer state. `external_gte` permits equal versions, helpful when replaying the same revision; if duplicate versions must also be rejected, consider `external` with an appropriate retry strategy.

Use this approach only when source versions are monotonically ordered and exact per document. Never use millisecond timestamps if two changes can occur within the same millisecond. Never treat Kafka offsets across partitions as a global version. Without reliable versions, use buffer/replay or serialize processing per entity key.

## 6. Batched Backfill and Checkpointing

Never load an entire table into memory or send a single gigantic bulk request. Split the data into batches with controlled size and concurrency.

### Using Keyset Pagination

For large tables, keyset pagination is usually much steadier than deep `OFFSET`:

```sql
SELECT product_id, name, price, status, row_version, updated_at
FROM products
WHERE product_id > :last_seen_id
ORDER BY product_id
LIMIT :batch_size;
```

Once a batch succeeds, save `last_seen_id` to the checkpoint store. The primary key must have a deterministic sort order, and the query must execute against the chosen snapshot. For composite keys, checkpoints must store every sort-key column.

Large `OFFSET` values force the database to scan and discard many rows before returning the next page; on changing data, offset pagination can also skip or duplicate rows depending on isolation and sorting. If the source supports snapshot cursors or streaming cursors, use them following database documentation.

### Checkpoint Structure

A backfill checkpoint can store:

```json
{
  "job": "products-backfill-v2",
  "snapshot_id": "snapshot-at-T0",
  "snapshot_watermark": "source-position-1000",
  "last_key": "p-100000",
  "processed_count": 100000,
  "failed_count": 0,
  "updated_at": "2026-11-29T10:30:00Z"
}
```

This structure is an example; real checkpoints should be persisted in a durable database/metadata store, not merely in memory or logs. Advance the checkpoint only after every item in the batch is confirmed or errors are persisted to a durable retry/DLQ store per policy. Advancing the checkpoint before Elasticsearch writes finish risks losing documents on restart.

### Batch Size and Concurrency

Batch size depends on document size, mappings, cluster capacity, network, and bulk latency. Start with a moderate batch size, measure latency, heap, CPU, disk, and rejections, and scale up gradually. Concurrent batches boost throughput but also increase pressure on both the database and Elasticsearch.

A throttling strategy:

- Cap the number of concurrent in-flight batches.
- Enforce a byte-size limit per bulk request rather than counting documents alone.
- Reduce concurrency when receiving `429` responses or rising queue/rejections.
- Increase gradually when the cluster is healthy and CDC lag remains under control.
- Isolate backfill load from user query traffic if possible using dedicated node pools or scheduling windows.

## 7. Handling Bulk Responses and Per-Item Retries

The Bulk API can return HTTP 200 even when individual items fail. Therefore, the writer must check `errors` and every entry in `items`.

Abbreviated sample response:

```json
{
  "errors": true,
  "items": [
    { "index": { "_id": "p-100", "status": 201 } },
    { "index": { "_id": "p-101", "status": 429, "error": { "type": "es_rejected_execution_exception" } } },
    { "index": { "_id": "p-102", "status": 400, "error": { "type": "mapper_parsing_exception" } } }
  ]
}
```

Error handling classification:

| Error Type | Action |
|---|---|
| `429` or transient errors | Retry failed items with exponential backoff, jitter, and retry cap |
| `502`, `503`, `504`, or network timeout | Controlled retries; verify idempotency/version before resending |
| `400` mapping/parse error | Do not retry as-is; route to DLQ, fix schema or data |
| `401` / `403` | Stop retrying; fix credentials/privileges |
| Version conflict | Check whether the event is older than the current document; do not treat all conflicts as retryable errors |

Checkpoint the batch only after items are handled per policy. If failed items were persisted to a DLQ, the checkpoint can advance, provided the DLQ retains event ID, document ID, source version, and failure reason for replay. Without a durable DLQ, keep the batch incomplete.

## 8. Handling Updates, Deletes, and Tombstones

Inserts and updates can generally be expressed as `index` operations with the same `_id`, overwriting the document with new state. Deletes require extra care because an older delete or backfill can collide with newer updates.

Example delete with external versioning:

```http
POST _bulk
{"delete":{"_index":"products-v2","_id":"p-100","version":44,"version_type":"external"}}
```

External versioning lets Elasticsearch reject deletes older than the current version within supported versioning bounds. However, Elasticsearch keeps delete tombstone metadata for a finite duration (`index.gc_deletes`). If an old backfill arrives very late after the tombstone has been garbage-collected, the document can be recreated. Therefore:

- Never run an old backfill after delete replays have finished without a reliable version guard.
- Use source revisions and enforce per-entity operation ordering.
- For extended replay workflows, represent deletes as soft-delete/tombstone documents with `deleted=true` and a source version, retaining them until older events can no longer arrive.
- Purge tombstones only after checkpoints, retention windows, and replay horizons are confirmed.

Example tombstone:

```json
{
  "product_id": "p-100",
  "source_version": 44,
  "deleted": true,
  "deleted_at": "2026-11-29T10:40:00Z"
}
```

Read applications must filter `deleted=false` or use a matching filtered alias. Tombstones store deletion versions like ordinary documents, preventing accidental resurrection by old events during replays. Establish a cleanup policy once older streams can no longer replay.

## 9. Transactional Outbox and Avoiding Inconsistent Dual Writes

A common way to emit change events is having the application write to both the database and Elasticsearch in the same request. However, the two systems do not share an ordinary ACID transaction. The following can happen:

1. Database commits successfully, but Elasticsearch write fails.
2. Elasticsearch write succeeds, but the database rolls back.
3. A request timeout leaves the application unsure which system completed.

A transactional outbox closes this gap: within the same business transaction, the application updates the main table and inserts an outbox event. A publisher/CDC connector reads the outbox and delivers events to Elasticsearch. Because the outbox record commits in the same transaction, the business change and event persist together.

```mermaid
flowchart LR
    A[Business transaction] --> B[(Source table)]
    A --> C[(Outbox table)]
    C --> D[CDC / Outbox publisher]
    D --> E[Durable event stream]
    E --> F[Elasticsearch consumer]
    F --> G[(Elasticsearch index)]
```

Outbox events should include event ID, aggregate/document ID, operation, source version, and payload or sufficient information to fetch source state. Consumers must be idempotent since brokers/CDC typically offer at-least-once delivery. Full-state events simplify application; delta-only events require preserving order and handling gaps.

## 10. Monitoring CDC Lag and Backfill Progress

Two metrics must be distinguished:

- **Backfill progress:** How many snapshot records have been read/written, where the checkpoint stands, and how much remains.
- **CDC lag:** The gap between the newest event position at the source and the position the consumer has successfully applied to Elasticsearch.

Do not measure lag solely by event count; event rates fluctuate. Track time lag (e.g., seconds), log position/offset, queue depth, throughput, and the age of the oldest pending event.

Suggested metrics:

| Metric | Purpose |
|---|---|
| `backfill_documents_total` | Total documents processed |
| `backfill_documents_failed_total` | Failed document count |
| `backfill_last_key` or checkpoint | Key progress; generally better suited for logs/metadata than metric labels |
| `backfill_batch_duration` | Duration per batch |
| `cdc_consumer_lag_seconds` | Latency of the CDC stream |
| `cdc_queue_depth` | Number of queued events |
| `cdc_events_applied_total` | Applied event count |
| `cdc_events_retried_total` | Retried event count |
| `cdc_events_dead_letter_total` | Events routed to DLQ |
| `elasticsearch_bulk_item_failures_total` | Per-item bulk failures |

Set alerts when lag climbs continuously, queues fill up, checkpoints stall, DLQ counts rise, or mapping errors appear. If CDC lag exceeds source log retention, the connector may lose access to old logs and require re-snapshotting/recovery.

## 11. Validation Before Cutover

Do not switch applications to the new index merely because the backfill job reports 100%. Validate both the snapshot and the change stream:

1. **Record counts:** Compare source snapshot counts with destination document counts, adjusting for deletes/tombstones and intentional filters.
2. **Key reconciliation:** Check sample IDs or partition/hashes to detect missing or duplicate documents.
3. **Content reconciliation:** Compare key fields, source versions, statuses, and timestamps.
4. **Delete checks:** Verify deleted records did not reappear after backfill/replay.
5. **Error checks:** Confirm zero unhandled bulk item failures; DLQ items are triaged with clear dispositions.
6. **CDC lag checks:** Consumer has caught up or lies within acceptable thresholds.
7. **Mapping/query checks:** Run business queries, sorts, aggregations, and verify analyzers.
8. **Load checks:** Measure latency and error rates under combined backfill/CDC workloads.

The Count API can give a preliminary check:

```http
GET products-v2/_count
{
  "query": {
    "term": { "deleted": false }
  }
}
```

Counts alone do not prove every document's content is correct. Combine with partitioned checksums/hashes or representative key sampling. If the source applies filters, soft-deletes, or joins/enrichment, comparisons must apply identical transformation rules on both sides.

## 12. Alias Cutover and Rollback Plan

Once the new index is validated:

1. Keep CDC running so `v2` remains up to date.
2. Wait for consumer lag to drop below the cutover threshold and confirm no unhandled failed events remain.
3. If strict consistency is required, briefly pause writes, wait for the final event to apply, and then swap the alias.
4. Switch the read alias in a single atomic request.
5. Switch the write alias if the architecture permits direct writes to Elasticsearch; if the database remains the source of truth, keep writing to the database and let CDC update the index.
6. Monitor errors, latency, query results, and data drift after cutover.

Example switching the read alias:

```http
POST _aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } }
  ]
}
```

Alias updates apply atomically in cluster state. However, alias cutover alone does not guarantee consistency between the database and Elasticsearch; ensure CDC has caught up and writes keep flowing properly.

Retain the old index during the rollback window. If rolling back is necessary, define how post-cutover changes will sync back to avoid serving stale data. Never delete `v1` immediately upon a successful alias swap.

## 13. Common Incidents and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Missing changes that occurred during backfill | CDC started after snapshot or `T0` was inconsistent | Check snapshot protocol and log position; if a gap exists, run reconciliation/catch-up or re-backfill |
| Newer data overwritten by older rows | Two writers ran concurrently without a version guard | Use source versions, buffer/replay after backfill, or serialize by key |
| Duplicate documents | Unstable target ID or new ID generated per retry | Use source primary key as `_id` |
| Deleted documents reappear | Delete events missed or old backfill ran after delete | Replay deletes, use version/tombstones, and check replay horizon |
| Slow backfill, rising CDC lag | Low batch/concurrency or overloaded Elasticsearch | Tune batch size, concurrency, bulk byte size, and throttling |
| Bulk API returns 200 yet data missing | Individual bulk items failed | Inspect `errors` and each item; retry or DLQ |
| Checkpoint advances despite missing documents | Checkpoint saved before confirming write success | Commit checkpoints only after durable processing; replay safely from checkpoint |
| Mapping exceptions spike | Mapping mismatch or wrong dynamic inference | Normalize schema, fix mappings, and process DLQ |
| CDC queue nearly full | Prolonged backfill or consumer falling behind | Scale consumers carefully, throttle backfill load, or extend retention |
| Search results diverge after cutover | Insufficient validation or misconfigured alias/read path | Compare data, queries, and aliases; roll back per runbook if needed |

## 14. Implementation Checklist

- [ ] Identify the source of truth and versioned destination index.
- [ ] Capture a consistent snapshot with a recorded watermark `T0`.
- [ ] Start CDC capture at `T0` with sufficient log/queue retention for backfill duration.
- [ ] Give every document a stable `_id` and comparable source version.
- [ ] Explicitly choose buffer/replay or concurrent apply with a version guard.
- [ ] Run backfill with keyset/cursor pagination and durable checkpoints.
- [ ] Advance checkpoints only after batches are processed or errors saved to DLQ.
- [ ] Inspect every Bulk writer item and apply bounded retries.
- [ ] Enforce ordering, idempotency, and tombstones for inserts/updates/deletes.
- [ ] Apply throttling/backpressure so neither database nor Elasticsearch overloads.
- [ ] Monitor backfill progress, CDC lag, queue depth, retries, and DLQ.
- [ ] Validate counts, keys/hashes, content, deletes, mappings, and queries.
- [ ] Cut over only when CDC has caught up and zero unhandled errors remain.
- [ ] Retain the old index with a rollback/catch-up plan.

Backfill and live update streams can run concurrently and safely when both anchor on a consistent snapshot point, stable document keys, ordered source versions, and durable checkpoints. Whenever version ordering cannot be guaranteed, buffer CDC and replay it after backfill finishes. Combining per-item bulk handling, delete tombstones, lag monitoring, and pre-cutover validation ensures the Elasticsearch index accurately reflects source state throughout the transition.
