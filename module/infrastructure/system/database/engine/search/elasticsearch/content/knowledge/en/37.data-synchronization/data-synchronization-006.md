# Synchronizing Deletes, Tombstones, and Event Retention

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for document indexing, full-text search, and data analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Data Synchronization** chapter and focuses on propagating deletes from the source system to Elasticsearch, representing tombstones in CDC streams, and designing event retention so the system neither retains stale data nor accidentally resurrects deleted documents.

Synchronizing creates and updates is commonly described as writing new documents into an index. Deletes are trickier: if the source deletes a row while the pipeline only forwards surviving records, the old document stays in Elasticsearch. If the pipeline sends a delete command that expires, gets skipped, or arrives out of order, an older update can rewrite the deleted document.

In this lesson, distinguish four concepts carefully:

1. **Delete event:** A business/CDC event indicating a source record was deleted, typically carrying keys and source metadata.
2. **Kafka tombstone:** A record with a key and a `null` value, used by Kafka to mark a key as deleted in a compacted topic.
3. **Elasticsearch soft delete:** An internal mechanism retaining recent deletion history so replicas and cross-cluster replication can replay missed operations.
4. **Projection tombstone:** An application-stored marker recording that an entity was deleted along with its source version, blocking older events from making the document reappear.

These mechanisms serve different purposes and have different lifetimes. You cannot rely on one mechanism's retention window as a guarantee for the others.

## 1. Why Must Deletes Be Synchronized Explicitly?

Suppose a source `orders` table contains order `O-1001`. CDC sent create and update events to Kafka, and the consumer indexed the document into Elasticsearch. Later, a user deletes the order in the database.

If the connector fails to emit a delete event or the sink ignores it, Elasticsearch continues returning `O-1001` even though the source record no longer exists. This leaves orphaned data in the projection.

~~~mermaid
flowchart LR
    DB["Source database"] -->|"INSERT / UPDATE / DELETE"| CDC["CDC connector"]
    CDC --> K["Kafka topic"]
    K --> S["Sink consumer"]
    S --> ES["Elasticsearch index"]
    ES --> Q["Search API"]
~~~

Common failure modes:

- The source deletes a row, but the connector does not capture deletes.
- The delete event lacks a primary key, leaving the sink unable to determine the document ID.
- The sink drops records with `null` values because serializers or connectors do not support tombstones.
- The consumer writes a document without committing the Kafka offset; after restart, the event re-executes.
- A delete event arrives ahead of an older update due to parallel pipeline execution.
- A compacted Kafka topic purges tombstones before a stateful consumer finishes reading them.
- The CDC connector stays down longer than WAL/binlog or topic retention.
- A reindex/snapshot running after a delete event contains the old record and makes the document reappear.

Your design must ensure deletes carry stable keys, carry source ordering, apply idempotently, and have retention windows long enough for every consumer that must process them.

## 2. Delete Events in CDC

CDC reads the database transaction log to detect committed changes. When a row is deleted, the connector emits a change event with a delete operation type.

A CDC event typically requires these fields:

| Field | Role |
|---|---|
| `op` | Operation type, e.g., `c`, `u`, `d`, `r` in Debezium |
| `before` | Row values prior to change; for deletes, usually contains at least the primary key if configured |
| `after` | Values after change; `null` for deletes |
| `key` | Kafka record key, typically built from the primary key |
| `source` | Source metadata such as connector, database, table, transaction, and log position |
| `source.lsn`, binlog position, GTID, or SCN | Log position/sequence in the transaction log, depending on connector and database |
| `ts_ms` or equivalent timestamp | Event timestamp, useful for latency tracking but not a substitute for log order |

Exact field names and formats depend on the connector. Do not assume every database has an `lsn`; MySQL uses binlog file/position or GTID, Oracle uses SCN, and PostgreSQL uses LSN.

### 2.1. Debezium Delete Event Example

For PostgreSQL, a simplified delete event looks like this:

~~~json
{
  "before": {
    "id": 1001
  },
  "after": null,
  "source": {
    "connector": "postgresql",
    "db": "commerce",
    "schema": "public",
    "table": "orders",
    "lsn": 46523128,
    "txId": 556,
    "ts_ms": 1559033904863
  },
  "op": "d",
  "ts_ms": 1559033904961
}
~~~

`op` set to `d` indicates a delete. `after` being `null` shows no row remains afterward. `before.id` supplies the key so the sink can identify which document to delete. `source.lsn` provides WAL position metadata; `source.ts_ms` marks when the database change happened, while `payload.ts_ms` marks when the connector processed the event.

If a table lacks a primary key, PostgreSQL's `REPLICA IDENTITY` determines what `before` data is available. With `REPLICA IDENTITY DEFAULT`, delete events may carry only the primary key; with `NOTHING`, events may lack `before` data entirely. If the sink needs to determine document IDs, configure suitable keys before enabling CDC.

### 2.2. Event Keys Must Be Stable

Kafka partitioning typically relies on keys. In CDC, the key should represent the stable identity of the source row:

~~~json
{
  "id": 1001
}
~~~

The sink uses the same key to derive the Elasticsearch document ID:

~~~text
source primary key  -> Kafka record key -> Elasticsearch document ID
orders.id=1001      -> {"id":1001}      -> "1001"
~~~

If creates/updates use one ID rule while deletes use another, the sink will delete the wrong document or fail to delete anything. If custom routing was used during indexing, deletes must pass the exact same routing to reach the shard holding the document.

### 2.3. Primary Key Changes

When a row's primary key changes, from a projection standpoint this represents two operations:

1. Delete the document under the old key.
2. Create the document under the new key.

Debezium can emit a delete event and tombstone for the old key, followed by a create event for the new key. The sink must handle both keys. Do not simply update the old document ID if the index architecture uses the primary key as the Elasticsearch document ID.

### 2.4. Per-Partition Event Ordering

Kafka preserves record order within a single partition, not globally across partitions. When producers use consistent keys and partitioners, events for an entity route to the same partition; consumers read that partition in offset order.

Never split a single entity across multiple partitions or multiple parallel workers without a sequence fence. Changing a topic's partition count alters key-to-partition mappings for new records. Plan a drain/migration and reconciliation step whenever changing partition counts on topics whose key ordering sinks depend on.

## 3. Distinguishing Delete Events from Kafka Tombstones

A delete event has a value containing a payload describing the deletion. A Kafka tombstone is a separate record sharing the same key with a `null` value.

Example sequence of records for `orders.id=1001`:

| Sequence | Kafka Key | Kafka Value | Meaning |
|---:|---|---|---|
| 1 | `{"id":1001}` | Payload `op=c` | Record created |
| 2 | `{"id":1001}` | Payload `op=u` | Record updated |
| 3 | `{"id":1001}` | Payload `op=d` | Deleted row details |
| 4 | `{"id":1001}` | `null` | Tombstone to compact the key |

Delete events supply semantics and metadata for applications to process. `null` tombstones enable Kafka log compaction to purge older records sharing the same key. A sink may consume the delete event to invoke the Elasticsearch Delete API while Kafka simultaneously uses the tombstone to compact the state topic.

### 3.1. How Does Debezium Emit Tombstones?

In many Debezium connectors, `tombstones.on.delete` defaults to `true`. When the source deletes a row, the connector emits a delete event followed by a tombstone with the same key and a `null` value.

This can be disabled via configuration:

~~~json
{
  "tombstones.on.delete": "false"
}
~~~

Disable it only when all consumers and sinks have explicit contracts for handling delete events and the topic does not rely on tombstones for log compaction to remove old keys. Some sink connectors rely directly on tombstones to delete destination records. Disabling tombstones on a compacted topic prevents old records with that key from being cleaned up as expected.

If a specific sink cannot handle `null` values, consider using a Single Message Transform with a predicate to filter tombstones only for that sink branch. Never disable tombstones connector-wide just because one consumer rejects `null`.

### 3.2. Tombstones Are Not Full Business Events

Tombstones carry neither `before`, `source.lsn`, transaction ID, nor deletion reason. They carry only a key and a `null` value. If you need to audit who deleted a record, when, why, or sync across multiple systems, process the payload-bearing delete event before tombstones are compacted.

Never use `null` tombstones as an audit source or business history. If full history is required, store events in an append-only topic or an audit store with dedicated retention.

## 4. Log Compaction and Tombstone Lifecycle in Kafka

Kafka log compaction retains the latest state for each key within a partition. Older records sharing a key can be removed when the log cleaner runs. A record with a key and `null` value acts as a tombstone, marking that key as deleted from compacted state.

~~~mermaid
flowchart TD
    A["key=1001, value=order v1"] --> B["key=1001, value=order v2"]
    B --> C["key=1001, value=delete event"]
    C --> D["key=1001, value=null"]
    D --> E["Log cleaner compacts"]
    E --> F["Older values for key 1001 removed"]
    F --> G["Tombstone retained temporarily"]
    G --> H["delete.retention.ms expires"]
    H --> I["Tombstone also purged"]
~~~

Compaction runs in the background and does not mean records are purged the instant a producer emits a tombstone. Kafka preserves original record offsets; compaction removes records without renumbering remaining offsets.

### 4.1. Cleanup Policies

`cleanup.policy` determines whether Kafka retains logs by time/size, compacts by key, or combines both:

| Value | Behavior | Best Suited For |
|---|---|---|
| `delete` | Deletes old segments per `retention.ms` or `retention.bytes` | Time-bounded event history |
| `compact` | Retains latest state per key, cleans old versions and expired tombstones | Topics serving materialized state/caches |
| `compact,delete` | Compacts by key and removes segments exceeding time/size bounds | State topics with overall storage caps |

Example creating a compacted topic:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create \
  --topic orders-state \
  --partitions 12 \
  --replication-factor 3 \
  --config cleanup.policy=compact \
  --config delete.retention.ms=172800000
~~~

In this example, tombstones are retained for 2 days. This is an illustrative configuration; real values must account for outage duration, replay speed, and the time a consumer needs to rebuild state.

Inspect topic configuration:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders-state \
  --describe
~~~

### 4.2. `delete.retention.ms`

`delete.retention.ms` is how long tombstones are retained in a compacted topic. Kafka documentation currently notes a default of 86,400,000 ms, equivalent to 24 hours.

This setting carries important operational consequences: a consumer rebuilding state from scratch must read through the log fast enough to observe tombstones before they are purged. If a stateful consumer already holds older documents and stays down longer than tombstone retention, upon restarting it may miss deletion markers and retain stale data.

Do not size `delete.retention.ms` based solely on average consumer lag. Account for:

- Time to detect and resolve consumer outages.
- Restart and rebalance duration.
- Actual read throughput when rebuilding state from offset zero.
- Topic size and partition count.
- Event generation rate during replay.
- Margin for retries or slow snapshots.

Set consumer lag alerts significantly below the tombstone retention threshold. When consumer lag approaches that threshold, treat it as a data synchronization incident.

### 4.3. `retention.ms` and `retention.bytes`

`retention.ms` and `retention.bytes` control segment deletion by age or size under the `delete` policy. They are not equivalent to `delete.retention.ms`.

- `retention.ms`: Maximum age of a log segment before becoming eligible for deletion.
- `retention.bytes`: Log size limit per partition; oldest segments may be deleted once exceeded.
- `delete.retention.ms`: Duration tombstone markers are preserved in compacted logs.
- `min.compaction.lag.ms`: Minimum time a record must remain in the log before compaction eligibility.
- `max.compaction.lag.ms`: Maximum time a record remains uncompacted, subject to log cleaner activity.

With `compact,delete`, a record can be removed either by compaction or segment retention. Do not treat `retention.ms` as a guarantee that all consumers have processed every tombstone.

### 4.4. Compacted Topics Are Not Event Archives

Compaction preserves only the final state per key, not full history. For example, if a key receives 100 updates, a compacted topic may retain only the final value and the tombstone during the marker window.

If the business requires auditing, replaying full history, or rebuilding projections under new logic versions, maintain a separate history topic or archive store. A common layout:

| Topic | Policy | Contents |
|---|---|---|
| `orders-events` | `delete` with long retention or archive | All create/update/delete events |
| `orders-state` | `compact` | Latest value per order ID; tombstones delete keys |

Never rely on a compacted topic to recover every historical change.

## 5. Retention in Source Databases and CDC Connectors

Kafka is not the only retention layer. CDC connectors typically read database transaction logs:

- PostgreSQL: WAL and logical replication slots.
- MySQL: binary logs and GTID/binlog positions.
- Oracle: redo logs/SCN and corresponding capture mechanisms.

Connectors need access to log segments starting from their saved offsets. If the source purges logs before the connector reads them, the connector cannot reconstruct lost changes via retries alone.

### 5.1. PostgreSQL WAL and Replication Slots

A PostgreSQL logical replication slot retains the WAL segments required by a connector. Debezium persists its processed LSN position and resumes from there after restarts as long as the replication slot and history remain intact.

Key indicators to watch:

- `confirmed_flush_lsn`: Position acknowledged by the connector.
- `restart_lsn`: Oldest WAL position the slot may still need.
- Continuous WAL disk growth when connectors lag or fail to confirm progress.
- Dropped replication slots or lost state preventing connectors from resuming at old offsets.

If a connector stops for too long, WAL can grow sharply and fill source disks. Never delete WAL files or drop replication slots blindly to free disk space; doing so breaks CDC continuity.

### 5.2. Snapshots When Source History Is Gone

If a connector can no longer access its saved log position, recovery normally requires taking a fresh consistent snapshot and resuming streaming. The snapshot must coordinate with the offset/LSN so changes occurring during capture are not missed.

Before re-snapshotting:

1. Confirm the source database is the source of truth.
2. Check current connector offsets and replication slots.
3. Verify the Elasticsearch projection can be rebuilt from a snapshot.
4. Decide how to handle deletes that occurred after the snapshot or during connector downtime.
5. Execute the snapshot per connector procedures, then resume streaming.
6. Reconcile document counts and keys between source and Elasticsearch.

Never simply reset offsets to `earliest`/`latest` hoping data self-heals. Once log retention is lost, a consistent snapshot or rebuild process is required.

## 6. Applying Delete Events to Elasticsearch

The sink consumer receives events with keys and `op=d`. It must determine the target index, document ID, routing, and source version if present.

### 6.1. Deleting a Document by ID

Example deleting order `O-1001`:

~~~http
DELETE /orders/_doc/O-1001
~~~

Elasticsearch executes the delete operation on the primary shard and replicates it to replicas. After refresh, the document no longer appears in search. Becoming non-searchable does not mean every byte on disk is immediately overwritten.

If the document was indexed with custom routing, supply the exact same routing on delete:

~~~http
DELETE /orders/_doc/O-1001?routing=customer-42
~~~

If the mapping marks `_routing` as required and a request omits routing, Elasticsearch rejects the operation. Routing is therefore part of the synchronization contract, just like document IDs.

### 6.2. Deletes with Optimistic Concurrency Control

When an application reads a document and then deletes based on what it read, use `_seq_no` and `_primary_term` to delete only if unmodified:

~~~http
DELETE /orders/_doc/O-1001?if_seq_no=17&if_primary_term=3
~~~

If the document changed since the read, Elasticsearch returns a version conflict (HTTP 409). The consumer must decide whether to re-read, compare source state, or route to error handling. Never ignore conflicts and mark events done if doing so leaves the projection out of sync with the source.

`_seq_no` and `_primary_term` are optimistic concurrency tokens issued by Elasticsearch. They guard writes against the destination document's version; they do not represent source database event order.

### 6.3. Versioning by Source Order

CDC must stop old events from overwriting newer state. If the source maintains a monotonically increasing version per entity, use Elasticsearch external versioning:

~~~http
PUT /orders/_doc/O-1001?version=420&version_type=external
{
  "order_id": "O-1001",
  "status": "PAID",
  "source_version": 420
}
~~~

With `version_type=external`, operations succeed only when the incoming version exceeds the stored version. This turns the source version into a fence against stale events.

The Delete API also supports `version` and `version_type`:

~~~http
DELETE /orders/_doc/O-1001?version=421&version_type=external
~~~

Use source versions only if values provide reliable per-document ordering. Bare system timestamps can skew or collide; prefer source-assigned LSNs/sequences/versions. Across multiple partitions or database shards, ensure per-entity ordering rules are well-defined.

`external_gte` accepts versions greater than or equal to the current version. Reserve it for special cases where equal-version payloads are guaranteed identical; otherwise, late arrivals can overwrite valid data.

### 6.4. Bulk Deletes for High Volume

When processing many delete events, use the Bulk API to cut round-trips:

~~~http
POST /_bulk
{"delete":{"_index":"orders","_id":"O-1001","version":421,"version_type":"external"}}
{"delete":{"_index":"orders","_id":"O-1002","version":308,"version_type":"external"}}
~~~

Bulk requests use NDJSON: each action occupies its own line. Delete actions have no trailing `_source` line. Bulk responses return `items` per operation; HTTP 200 does not guarantee all items succeeded.

Consumers must inspect every item:

- Success: record event as applied.
- Version conflict: distinguish stale events, concurrent events, or ordering bugs.
- Mapping/authorization/index errors: route to bounded retries or a dead-letter queue.
- Transient/429 errors: retry with exponential backoff and jitter.

Never commit offsets for a whole batch if any item failed without persisting the failed event safely. Committing offsets prior to Elasticsearch writes risks losing delete events on error.

## 7. Delete By Query and Its Limitations

To delete multiple documents matching a condition, use Delete By Query:

~~~http
POST /orders/_delete_by_query
{
  "query": {
    "term": {
      "customer_id": "C-42"
    }
  }
}
~~~

Delete By Query snapshots the index/data stream at start, finds matching documents, and deletes them using internal versioning. If a document changes between the snapshot and deletion, the operation may encounter version conflicts.

Key behaviors:

- Delete By Query executes multiple searches and batched bulk deletes.
- Already-deleted batches persist if a later batch fails; the operation does not roll back like a database transaction.
- `conflicts=abort` stops on version conflicts; `conflicts=proceed` continues and counts conflicts.
- `requests_per_second` can throttle execution.
- Can run asynchronously via `wait_for_completion=false`, returning a task ID to monitor/cancel.
- Responses must be checked for `deleted`, `version_conflicts`, `failures`, and `timed_out`.

Do not run Delete By Query per delete event when document IDs are already known; ID-based Delete API calls are simpler and faster. Delete By Query fits conditional cleanups or controlled bulk deletions.

## 8. Deleting Documents in a Data Stream

Elasticsearch data streams are built for append-only workloads. The API forbids sending DELETE-by-ID directly to a data stream name. To delete a document:

1. Search for the document in the data stream.
2. Retrieve the backing index name holding the document and the document ID.
3. Send a Delete API call directly to that backing index, or run Delete By Query against the data stream for a set of documents.

Example searching for a document and retrieving identifying metadata:

~~~http
GET /orders-events/_search
{
  "seq_no_primary_term": true,
  "query": {
    "term": {
      "order_id": "O-1001"
    }
  }
}
~~~

Then delete from the backing index returned in the hit:

~~~http
DELETE /.ds-orders-events-2026.11.29-000001/_doc/O-1001
~~~

The backing index name above is illustrative only. Never construct backing index names from timestamps; retrieve the actual `_index` from search hits or data stream metadata.

If the data is an immutable event log, consider appending a delete event as a new record rather than deleting historical records. Append-only data streams fit event histories; current-state projections fit regular indexes/aliases supporting ID-based updates and deletes.

## 9. Elasticsearch Soft Deletes and Delete Version Metadata

Elasticsearch has two internal mechanisms often confused with CDC tombstones:

1. `index.gc_deletes`: Duration deleted-document version metadata is kept to handle short-window versioned/concurrent operations.
2. Soft deletes and shard history retention leases: Retain operation history required so replicas or CCR can replay missed operations.

### 9.1. `index.gc_deletes`

`index.gc_deletes` sets how long deleted-document versions remain available for versioned operations. Elasticsearch documentation specifies a default of `60s`.

Check the setting:

~~~http
GET /orders/_settings?include_defaults=true&filter_path=*.settings.index.gc_deletes,*.defaults.index.gc_deletes
~~~

This interval is neither Kafka tombstone retention, audit event retention, nor an indefinite shield against stale events. If an old update replays after deletion metadata is garbage-collected, the document can be recreated unless the sink maintains another durable version fence.

Do not arbitrarily inflate `index.gc_deletes` to replace an event ledger. Design sync-layer versions/tombstones around realistic replay durations.

### 9.2. Soft Deletes and Retention Leases

At the Lucene layer, Elasticsearch only indexes or deletes documents; updates execute as deleting the old document and indexing the new one. To let replicas and CCR replay deletes, Elasticsearch retains deletion history as soft deletes.

Shard history retention leases track the lowest sequence number a shard copy still requires. As replicas/followers receive operations, leases advance. Elasticsearch purges soft-deleted history once no active lease requires it.

`index.soft_deletes.retention_lease.period` defaults to `12h`. If a shard copy goes offline longer and its lease expires, recovery may require copying the full shard rather than replaying operation history.

Soft deletes are an internal Elasticsearch implementation detail. They are not queryable application tombstones, nor do they preserve deletion state indefinitely.

## 10. Preventing Document Resurrection from Out-of-Order Events

A serious bug occurs when a stale update arrives after a delete:

| Source Order | Event | Version |
|---|---|---:|
| 1 | Order created | 40 |
| 2 | Status updated | 41 |
| 3 | Order deleted | 42 |

If the consumer applies delete version 42 first and then receives update version 41 via retry or replay, the stale update can recreate the document unless the sink retains the deletion version.

### 10.1. Per-Entity Version Fencing

Every event needs a comparable source version/position for the entity. Consumers apply events only when their versions exceed the recorded state.

~~~text
current_version = 42 (deleted)

incoming event v41 -> reject as stale
incoming event v42 -> duplicate; handle idempotently
incoming event v43 -> apply if source says entity exists again
~~~

If the source recreates an entity with the same ID after deletion, the new version must exceed the tombstone version. If IDs are reused while versions reset to 1, add a generation ID or incarnation key to distinguish old entities from new ones.

### 10.2. Persisting Durable Tombstones in the Projection

When long-term replay protection is needed, keep a dedicated tombstone document or version ledger:

~~~json
{
  "order_id": "O-1001",
  "deleted": true,
  "source_version": 421,
  "source_position": "0000002D/01A4F320",
  "deleted_at": "2026-11-29T10:15:00Z"
}
~~~

This tombstone is not an active order document for queries. It is a minimal marker telling consumers at which version the entity was deleted. It can reside in a separate deletion-state index or in the same index filtered out of every business query.

When an old event arrives, compare its source version against the tombstone version and drop older events. Before purging tombstones, ensure no replay path can emit older events; if unbounded archive replays exist, maintain a long-lived version ledger or snapshot-based rebuild process.

### 10.3. Do Not Confuse `_seq_no` with Source Version

`_seq_no` and `_primary_term` are issued by Elasticsearch for optimistic concurrency control on the target index. They do not reflect transaction ordering in the source database.

For CDC ordering, use LSN/GTID/SCN or source row versions. Use external versioning to pass source versions into Elasticsearch. Never read an old document's `_seq_no` and treat it as a fresh database version.

## 11. Idempotency and At-Least-Once Processing

Many Kafka pipelines operate under at-least-once semantics: an event may be redelivered if a consumer processes it without committing its offset. Therefore, sinks must be idempotent.

A delete event is idempotent when:

- Deleting the same document ID multiple times leaves the projection in the same non-existent state.
- Older versions cannot overwrite newer deletions.
- Duplicate events are identified via event ID/offset or version.
- Consumers commit offsets only after Elasticsearch confirms required outcomes.

Example processing order:

1. Read Kafka record.
2. Extract key, operation, and source version.
3. Check whether the event is older than current state.
4. Send delete or write tombstone/version ledger to Elasticsearch.
5. Inspect per-item results.
6. Commit offsets only when events are applied or durably routed to retry/DLQ mechanisms.

No default distributed transaction spans Kafka offsets and Elasticsearch writes. If Elasticsearch succeeds before the offset commits, the event can re-run. This is why idempotency and version fencing are essential.

### 11.1. Categorized Retries

| Sink Result | Handling |
|---|---|
| Delete succeeded | Record event as applied |
| Document already not found | Can consider target state achieved provided version fencing is not bypassed |
| Version conflict from stale event | Record stale event and skip per policy |
| HTTP 429 or transient network error | Retry with exponential backoff and jitter |
| Mapping/authorization/index misconfiguration | Stop infinite retries; route to DLQ and alert |
| Bulk response contains failed items | Retry only failed items; never mark whole batch successful |

A delete returning `not_found` is not necessarily a business error when the goal is ensuring the document does not exist. However, never use this rule to bypass version conflicts or accept newer out-of-order events.

## 12. Designing Retention Across Every Layer

A CDC pipeline spans multiple storage layers with distinct retention horizons:

| Layer | Data Retained | What Retention Must Cover |
|---|---|---|
| Database WAL/binlog/redo | Source history unconfirmed by connector | Connector outages and catch-up duration |
| Kafka event topic | Event history or per-key state | Replay/audit windows and consumer throughput |
| Kafka tombstones | Key deletion markers in compacted topics | Time needed for consumers to observe markers |
| Consumer offsets | Processed position per partition | Alignment with replay policies |
| Elasticsearch soft-delete history | Operation history for replicas/CCR | Shard copy recovery window |
| Elasticsearch delete version metadata | Version of deleted documents | Short concurrency windows |
| Projection tombstone/version ledger | Deleted state and source version | Maximum replay age or anti-resurrection horizon |
| Elasticsearch documents/indexes | Searchable data | Business ILM/retention |
| Snapshots/backups | Recovery copies | Backup, legal hold, and compliance policies |

Do not apply a blanket 7-day retention across every layer. Each layer mitigates a different risk.

### 12.1. Sizing the Replay Window

One planning approach estimates the maximum elapsed time from when an event is written at the source until the sink might replay the oldest event:

~~~text
max_replay_window =
    max_source_outage
  + max_consumer_outage
  + snapshot_or_rebuild_time
  + operational_recovery_margin
~~~

Retention relationships:

- Source logs must keep enough history for CDC connectors to resume.
- Kafka event topics must retain enough events for consumers needing replays.
- Kafka tombstones must survive long enough for stateful consumers to process deletions.
- Projection tombstones/version ledgers must outlive any replay path capable of emitting older events.

This is a planning model, not an SLA automatically enforced by the system. Validate numbers against actual recovery drills and production data rates.

### 12.2. Event History vs. Current-State Projections

An event-history topic and a current-state topic serve different purposes:

- Event history prioritizes auditing and time-based replays; retention typically relies on time, size, or archiving.
- Current-state topics prioritize reconstructing latest key state; compaction fits well, though tombstones persist only temporarily.
- Elasticsearch search indexes are read projections; they can be rebuilt from event history or source snapshots.

If you have only a compacted state topic, do not assume every historical event can be reconstructed. If you have only short-retention event history, do not assume indexes can rebuild from logs after a prolonged outage.

## 13. Business Soft Deletes vs. Hard Deletes

Not every system needs immediate physical deletion. Two common approaches exist:

### 13.1. Soft Delete

The source updates status:

~~~json
{
  "order_id": "O-1001",
  "status": "CANCELLED",
  "deleted": true,
  "deleted_at": "2026-11-29T10:15:00Z",
  "source_version": 421
}
~~~

Pros:

- Retains deletion metadata and versions.
- Easy to restore within business-permitted windows.
- Prevents old events from overwriting the deleted state.
- Useful for auditing or propagating deletion status across projections.

Cons:

- Queries must always filter `deleted=false`.
- Deleted records consume storage and can leak via queries missing filters.
- Requires purge jobs after business retention expires.
- Does not satisfy personal data erasure requests if sensitive data remains in the document.

### 13.2. Hard Delete

The sink calls the Delete API so documents vanish from the index. This fits when projections store only current state and need no in-index markers.

However, hard deletes alone do not solve stale replays. To prevent resurrection, persist source versions/tombstones elsewhere for long enough.

### 13.3. Choosing a Model by Business Requirement

| Requirement | Approach |
|---|---|
| Documents simply disappear from search results | Hard delete |
| Must retain deletion state for filtering and reconciliation | Soft delete |
| Need long-term stale replay protection | Durable tombstone/version ledger |
| Need full audit of all delete actions | Separate event history with retention |
| Must erase personal data upon request | Propagate deletes to all projections, caches, replicas, and backups per policy |

Soft delete is not equivalent to privacy-compliant data erasure. If PII remains inside tombstones or event histories, that data still exists and must be governed by matching deletion policies.

## 14. Deleting Data Across Multiple Projections

An entity may appear across several systems:

- Elasticsearch search indexes.
- Redis/caches.
- Data warehouses.
- Search suggestion indexes.
- Denormalized indexes owned by other applications.
- Object storage or materialized views.

Delete events must apply across all relevant projections. One sink succeeding does not mean the whole system has finished deleting.

Track status per consumer/projection:

| Projection | Event Status | Evidence |
|---|---|---|
| Elasticsearch orders | Applied | Bulk item success or stale version handled |
| Redis order-cache | Applied | Key invalidated |
| Analytics warehouse | Pending | Partition offset has not passed event |
| Search suggestions | Failed | DLQ record and alert |

If business requirements demand verifying "deleted everywhere," build an explicit deletion workflow/acknowledgement tracker. Never treat one consumer's Kafka offset as proof of progress for all consumer groups.

## 15. Races Between Snapshots, Replays, and Delete Events

A common resurrection scenario:

1. A snapshot begins reading the source while order `O-1001` still exists.
2. The source deletes `O-1001` and CDC emits a delete event.
3. The sink applies the delete event to Elasticsearch.
4. The older snapshot continues and sends document `O-1001`.
5. Elasticsearch once again contains the deleted document.

To prevent this:

- Use snapshots with consistent boundaries and explicit source offsets/LSNs.
- Emit snapshot records carrying valid versions/positions.
- Follow connector ordering contracts across snapshot and streaming phases.
- Use source versions to reject snapshots/updates older than deletes.
- Never allow an unfenced backfill job to overwrite a projection receiving live CDC updates.

Debezium has dedicated snapshot/streaming coordination handling collisions between snapshot READs and UPDATE/DELETE operations. Even so, sinks and custom backfills must still honor the connector's ordering contract.

## 16. Truncates and Full-Table Deletions

`TRUNCATE` differs fundamentally from row-by-row deletes:

- Databases may emit a separate truncate event.
- Truncate events may carry no per-row keys.
- In multi-partition topics, key-based row ordering cannot order table-level truncate events relative to row-level events.
- Connectors may be configured to skip truncate events altogether.

If the source truncates a table, the sink needs an explicit policy:

1. Drop and rebuild the entire corresponding index/projection.
2. Switch aliases to a new empty index.
3. Execute a controlled delete-by-query.
4. Emit a table-scoped control event carrying a new generation/version.

Never treat a truncate like a single-document tombstone. It is a table-wide operation spanning multiple partitions.

## 17. Monitoring Retention and Deletion Lag

A pipeline can silently miss delete events without throwing errors. Monitoring should observe both progress and remaining margin before historical logs expire.

### 17.1. Source Database/CDC

- Connector state: `RUNNING`, `PAUSED`, or `FAILED`.
- Source lag by time.
- Current LSN/binlog position and confirmed position.
- Replication slot lag and WAL disk usage.
- Captured delete event counts.
- Snapshot running vs. completed status.
- Restart counts, slot errors, or lost log history.

### 17.2. Kafka

- Consumer lag per partition.
- Age of the oldest unprocessed event.
- Lag compared against `delete.retention.ms`.
- Tombstones received vs. tombstones skipped.
- Log cleaner/compaction delay and uncleanable partitions.
- Topic `retention.ms`/`retention.bytes`.
- Dead-letter queue and retry counts.

### 17.3. Elasticsearch

- Successful/failed delete operation counts.
- Bulk item failures and version conflicts.
- Rate of documents persisting after source deletion.
- Delete By Query task status.
- Correct target index/alias/backing index alignment.
- Highest versions retained in projection tombstones/version ledgers.
- Refresh latency if the application requires read-after-delete.

### 17.4. Alerts Based on Retention Windows

Illustrative operational thresholds:

| Severity | Illustrative Condition | Action |
|---|---|---|
| Warning | Consumer lag exceeds 25% of `delete.retention.ms` | Inspect throughput and backlog |
| Critical | Lag reaches 50–75% of tombstone window | Scale consumer capacity, drain backlog |
| Incident | Lag exceeds `delete.retention.ms` or source logs expired | Halt blind replay, evaluate snapshot/rebuild and reconciliation |
| Data integrity | Stale update resurrected a deleted document | Fence by source version, scope impact, and rebuild |

These percentages are starting examples only. Choose thresholds based on measured recovery times rather than copying numbers directly into production.

## 18. Runbook When a Consumer Lags Past Tombstone Retention

If a stateful consumer stops longer than `delete.retention.ms`, it may have missed necessary tombstones. Before restarting it:

1. Identify the consumer group, partitions, and last committed offsets.
2. Check `delete.retention.ms` and estimate when tombstones may have been purged.
3. Determine whether the consumer maintains external state (Elasticsearch, cache, database) or rebuilds from scratch.
4. Check whether the compacted topic already compacted the relevant keys.
5. If existing state may hold stale records, do not blindly resume assuming all deletes arrived.
6. Choose one of two paths: rebuild state from a consistent snapshot/compacted topic, or run source reconciliation to replay missing deletes.
7. Reconcile counts and deleted keys.
8. Return the consumer to normal operation only after confirming projection parity.

If source WAL/binlogs have also expired, take a source snapshot. Once event history retention expires, missed intermediate operations cannot be replayed; use a current snapshot and reconciliation.

## 19. Runbook When a Deleted Document Resurrects in Elasticsearch

When a deleted document reappears:

1. Record the document ID, index, routing, timestamp, and source key.
2. Locate the latest create/update/delete events in the CDC topic or archive.
3. Compare source LSN/GTID/SCN/version and Kafka partition/offset.
4. Check whether events shared the same key and landed in the same partition.
5. Verify whether the consumer committed offsets before or after writing to Elasticsearch.
6. Verify whether external versioning or a tombstone ledger was enforced.
7. Check whether a snapshot/backfill/reindex overwrote the delete event.
8. Reset projection state to match the source of truth and latest version.
9. Create durable tombstones/version fences if older events can still replay.
10. Check whether other projections suffer the same bug and reconcile thoroughly.

Never just delete the resurrected document and close the incident. Without fixing the underlying ordering/retention flaw, old events can recreate the document again.

## 20. Lab Exercise: Synchronizing Delete Events from Kafka to Elasticsearch

### Objective

Simulate create/update/delete events, handle Kafka tombstones, and apply deletes to Elasticsearch. Then test consumer restarts, replays, and out-of-order events to verify anti-resurrection protection.

### Setup

- Kafka with an `orders-state` topic configured with `cleanup.policy=compact`.
- Elasticsearch with an `orders` index.
- A consumer capable of reading record keys and values, including `null` values.
- Test data with stable IDs and monotonically increasing source versions.
- Tools to inspect Kafka offsets/consumer lag and Elasticsearch documents.

### Step 1: Create a Document

Index an order:

~~~http
PUT /orders/_doc/O-1001
{
  "order_id": "O-1001",
  "status": "CREATED",
  "source_version": 40
}
~~~

Verify:

~~~http
GET /orders/_doc/O-1001
~~~

### Step 2: Emit a Delete Event

Kafka record key:

~~~json
{
  "order_id": "O-1001"
}
~~~

Kafka record value:

~~~json
{
  "op": "d",
  "before": {
    "order_id": "O-1001"
  },
  "after": null,
  "source": {
    "connector": "postgresql",
    "table": "orders",
    "lsn": 421,
    "ts_ms": 1795947300000
  },
  "source_version": 421
}
~~~

The consumer receives `op=d`, extracts `order_id` from the key or `before`, checks source version, and deletes the document:

~~~http
DELETE /orders/_doc/O-1001?version=421&version_type=external
~~~

### Step 3: Emit a Kafka Tombstone

The producer sends a record with the same key and a `null` value. Do not send the string `"null"` or an empty JSON object `{}`; a Kafka tombstone has an actual `null` payload.

The consumer may receive the tombstone right after the delete event. If the delete event was already handled, the tombstone normally serves only compaction; if the sink contract relies on tombstones to delete projections, handle versioning/offsets accurately without losing required metadata.

### Step 4: Verify Elasticsearch

~~~http
GET /orders/_doc/O-1001
~~~

Expected result: the document no longer exists. After refresh, searches also stop returning it.

### Step 5: Simulate a Late-Arriving Old Event

Resend the version 40 update:

~~~http
PUT /orders/_doc/O-1001?version=40&version_type=external
{
  "order_id": "O-1001",
  "status": "CREATED",
  "source_version": 40
}
~~~

While delete version metadata remains active, Elasticsearch rejects the older version. However, never rely on default `index.gc_deletes` as a long-term fence. Re-test after the metadata window expires in an isolated lab; confirm your design enforces a durable tombstone/version ledger to block stale replays.

### Step 6: Inspect Retention

1. Check the topic's `cleanup.policy` and `delete.retention.ms`.
2. Pause the consumer in the lab.
3. Emit create/update/delete/tombstone records for the same key.
4. Let the log cleaner compact the topic.
5. Restart the consumer and observe which records remain readable.
6. Test a stateful consumer holding older data and simulate lag exceeding tombstone retention.
7. Reconcile against a source snapshot to confirm final state.

Never set retention to 0 in a shared environment. In this lab, lower retention only on an isolated test topic to observe behavior.

### Criteria to Confirm

- Delete events carry keys and source versions.
- Kafka tombstones use the same key with a genuine `null` payload.
- The sink deletes with the correct document ID and routing.
- Bulk/API errors are checked per item.
- Duplicate events do not corrupt state.
- Old updates cannot resurrect deleted documents.
- Consumer lag is measured against `delete.retention.ms`.
- A snapshot/rebuild process is defined for expired history.

## 21. Minimal Event Contract Example for Custom Pipelines

If not using the Debezium envelope directly, define a custom event contract:

~~~json
{
  "event_id": "evt-01JDX9K5Z8",
  "event_type": "order.deleted",
  "entity_type": "order",
  "entity_id": "O-1001",
  "source_version": 421,
  "source_position": "0000002D/01A4F320",
  "occurred_at": "2026-11-29T10:15:00Z",
  "schema_version": 1,
  "deleted": true,
  "metadata": {
    "database": "commerce",
    "table": "orders",
    "transaction_id": "tx-556"
  }
}
~~~

Contract rules:

- Unique `event_id` for tracing and deduplication.
- Stable `entity_id`, used as both Kafka key and Elasticsearch document ID.
- Monotonically increasing `source_version` per entity.
- `source_position` supporting audits and transaction log reconciliation.
- `occurred_at` for observability, not replacing versions.
- `schema_version` enabling event format evolution.
- Delete events do not need PII or the full deleted payload.

If retaining history, delete events can live in an append-only topic. For compacted state topics, emit a `null` tombstone with the same key after the delete event.

## 22. Security and Data Minimization in Tombstones

Tombstones or delete ledgers often outlive searchable documents after deletion. Therefore:

- Store only IDs, versions, and minimal metadata needed to block replays.
- Never copy entire old documents into tombstones without a business reason.
- Never embed emails, phone numbers, addresses, or tokens in keys when internal IDs suffice.
- Restrict read permissions on event histories and delete ledgers.
- Secure Kafka topics, offset topics, and dead-letter topics.
- Ensure application logs do not print full sensitive payloads.
- Define purge timelines for event histories, tombstones, and backups.

When fulfilling personal data deletion requests, inspect every system holding copies: indexes, caches, data lakes, history topics, DLQs, snapshots, and backups. Deleting a document in Elasticsearch does not automatically purge other copies.

## 23. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Source record deleted but remains in Elasticsearch | Connector not emitting deletes or sink skipping `op=d` | Check connector config and consumer mapping |
| Delete event lacks an ID | Table missing primary key or replica identity omits key | Design stable keys; configure suitable replica identity |
| Tombstones do not reach sink | SMT/serializer/connector filters `null` values | Inspect pipeline and sink tombstone configuration |
| Kafka compaction retains old records | Missing matching-key tombstone or cleaner hasn't run | Check keys, `cleanup.policy`, and log cleaner |
| Consumer misses tombstones | Lag exceeded `delete.retention.ms` | Snapshot/rebuild or reconcile and replay deletes |
| Document resurrects after replay | Old event arrived after delete; non-durable version fence | Use source versions and durable tombstone ledgers |
| Delete API returns 409 | `SeqNo`/`PrimaryTerm` or version mismatch | Read latest state and apply conflict policy |
| Wrong shard deleted or not found | Missing or mismatched routing | Pass exact routing used when indexing |
| Bulk returns HTTP 200 with item errors | Bulk API reports per-item failures | Inspect `items`, retry eligible items |
| Delete By Query stops mid-run | Version conflict, timeout, or bulk batch failure | Inspect `failures`, decide on `conflicts=proceed`, rerun remainder |
| Connector cannot resume from old offset | WAL/binlog or replication slot lost history | Re-snapshot and reconcile projection |
| Source WAL grows continuously | Connector lagging, unconfirmed slot, or missing heartbeat | Check LSN/slot and heartbeat; never delete WAL manually |
| Snapshot resurrects documents | Old snapshot record written after delete event | Enforce snapshot boundaries and source versions |
| Truncate fails to clear projection | Truncate event ignored or lacks row keys | Handle table-level control events and rebuild index |

## 24. Operational Checklist

- [ ] Delete events carry primary keys or stable entity identifiers.
- [ ] Kafka keys match the keys used to derive Elasticsearch document IDs.
- [ ] Custom routing, if used, is preserved identically on deletes.
- [ ] CDC connectors emit delete events for all synced tables.
- [ ] Tombstones are enabled when compacted topics or sinks require them.
- [ ] Sinks handle delete events and `null` values under an explicit contract.
- [ ] Events include source version/position for ordering.
- [ ] Consumers apply idempotently and commit offsets after sink confirmation.
- [ ] Bulk responses are inspected item by item.
- [ ] `delete.retention.ms` exceeds measured consumer recovery windows.
- [ ] Source WAL/binlog retention covers connector outages.
- [ ] Projections enforce protections against stale updates after deletes.
- [ ] `index.gc_deletes` is not mistaken for long-term retention.
- [ ] Soft-delete history and retention leases are properly understood.
- [ ] Data stream deletions target backing indexes or use Delete By Query.
- [ ] Snapshots/backfills respect source versions.
- [ ] Event history/archives exist if audits or long-term replays are required.
- [ ] Reconciliation covers source vs. every projection.
- [ ] Runbooks exist for expired tombstones.
- [ ] Deletion workflows cover caches, backups, and downstream systems.

## 25. References

- [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html) — delete events, before/after, source LSN, tombstones, replica identity, WAL, and replication slots.
- [Debezium: Applying transformations selectively](https://debezium.io/documentation/reference/stable/transformations/applying-transformations-selectively.html) — keeping/dropping tombstones and sink retention considerations.
- [Apache Kafka: Log compaction](https://kafka.apache.org/43/design/design/#log_compaction) — keys, null payloads, tombstones, compaction, and consumer guarantees.
- [Apache Kafka: Topic configs](https://kafka.apache.org/43/configuration/topic-configs/) — `cleanup.policy`, `delete.retention.ms`, `retention.ms`, and `retention.bytes`.
- [Elasticsearch Delete API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete) — deleting documents, routing, versioning, and optimistic concurrency.
- [Elasticsearch Delete By Query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) — snapshots, version conflicts, batching, throttling, and tasks.
- [Elasticsearch history retention settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/history-retention) — soft deletes and shard history retention leases.
- [Elasticsearch general index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — `index.gc_deletes` and general index settings.
- [Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream) — direct delete restrictions and deleting via backing indexes or Delete By Query.

Field names, settings, and behaviors may vary across database, Debezium, Kafka, and Elasticsearch versions. Before altering retention or toggling tombstones in production, consult documentation for your exact versions and rehearse consumer outage/replay scenarios.
