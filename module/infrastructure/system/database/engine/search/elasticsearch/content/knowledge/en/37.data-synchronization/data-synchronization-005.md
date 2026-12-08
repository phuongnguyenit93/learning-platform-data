# Event Ordering, External Versioning, and Late Updates

In data synchronization systems, the order in which events reach Elasticsearch does not necessarily match the order in which they were created or committed in the source system. Consumers may process concurrently, networks may retry, or an older batch may be replayed after a newer batch has already completed. With ordinary document writes, a late-arriving old event can overwrite a newer state.

Elasticsearch supports external versioning to use versions managed by the source system as a write condition. When each document carries a monotonically increasing version per entity, Elasticsearch accepts operations only if the incoming version is newer. This mechanism suits synchronizing full-state snapshots even when events arrive late or out of order.

However, external versioning cannot automatically reorder every kind of event. If a message carries only a delta such as "decrement stock by 2," skipping an older event can drop part of a business change. This lesson explains how to choose versions, distinguish event time from source version, handle duplicate/late events, manage delete tombstones, and pick the right concurrency control mechanism.

## 1. Why Do Events Arrive Out of Order?

A synchronization stream typically passes through several components:

~~~mermaid
flowchart LR
    DB["Source database"] --> CDC["CDC / Outbox"]
    CDC --> Q["Message broker"]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
    C1 --> ES["Elasticsearch"]
    C2 --> ES
    C2 -. "retry / old batch" .-> ES
~~~

For example, a product goes through three consecutive states:

| Source Version | Price | Event Time |
|---:|---:|---|
| 41 | 100 | 10:00:00 |
| 42 | 120 | 10:00:02 |
| 43 | 135 | 10:00:03 |

The consumer might receive versions 41, 42, and 43 in order. Yet under retries or parallel processing, Elasticsearch could receive:

~~~text
version 41  ---------------------> arrives last
version 42       -----------> arrives earlier
version 43            -----> arrives first
~~~

If written without a version condition, the version 41 operation arriving last overwrites price 135 back to 100. This is a stale write bug: an older state overwrites a newer one.

Common causes:

- Consumers running multiple threads or instances.
- Message brokers redelivering messages after timeouts or consumer restarts.
- Retries of an old batch executing concurrently with a new batch.
- Initial snapshots and CDC running simultaneously.
- Backfill or replay jobs re-emitting historical data.
- Network delays or slow Elasticsearch nodes causing responses to arrive out of send order.

**Message arrival order is not the source of truth for business order.** The system must carry a reliable source version or maintain per-entity sequential processing.

## 2. Distinguishing Event Time, Source Version, and Ingestion Time

Three notions of time/order commonly appear in events:

| Attribute | Meaning | Use to Determine Latest State? |
|---|---|---|
| `event_time` / `occurred_at` | Time when the business event occurred | Only if the domain guarantees ordered timestamps with adequate resolution |
| `source_version` / `revision` | Version incremented on each entity change at the source | **Recommended** for preventing stale writes |
| `ingested_at` | Time when the consumer received or wrote the event to Elasticsearch | No; older events can be ingested after current ones |

Do not use consumer receipt time as a version. An old event retried at 10:10 will have a newer `ingested_at` than the current event despite carrying older data.

Likewise, do not default to business timestamps as versions. Two updates can happen in the same millisecond, clocks across services can skew, and timestamps can be re-entered or edited. If using timestamps, you must guarantee strict monotonic uniqueness per entity—which is typically harder than using a database-managed revision.

### Choosing a Monotonically Increasing Source Version

Suitable version sources:

- A `row_version` or `revision` column incremented in the same transaction whenever the entity changes.
- A CDC sequence/commit position, if mapped to an unambiguous per-entity ordered number.
- An aggregate version managed by an event store.
- A dedicated per-entity-key sequence within the sync pipeline.

Example source table:

~~~sql
CREATE TABLE products (
    id           BIGINT PRIMARY KEY,
    name         VARCHAR(200) NOT NULL,
    price        DECIMAL(12, 2) NOT NULL,
    row_version  BIGINT NOT NULL DEFAULT 1,
    updated_at   TIMESTAMP NOT NULL
);
~~~

When updating a product, the transaction increments `row_version` alongside the data:

~~~sql
UPDATE products
SET price = 135.00,
    row_version = row_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = 42;
~~~

The event produced by that transaction must carry that exact `row_version`. Consumers must never increment versions upon receiving messages; versions must be assigned at the authority owning source state.

If multiple databases or systems write to the same entity, a single arbitration rule is required. Two independent revision numbers from separate sources cannot be compared directly. Designate one authoritative writer, issue centralized versions, or define epochs and explicit merge rules. Do not arbitrarily concatenate timestamps and source IDs assuming global order.

## 3. Internal Versioning vs. External Versioning

Elasticsearch uses internal versioning by default. A document starts at version 1 and its internal version increments on each successful write or delete. This is Elasticsearch's internal document versioning, not a business version from your database.

With external versioning, the client supplies a version number managed by the source system:

~~~http
PUT /products/_doc/42?version=43&version_type=external
{
  "id": 42,
  "name": "City Bicycle",
  "price": 135.00,
  "source_version": 43,
  "updated_at": "2026-11-29T03:00:03Z"
}
~~~

Elasticsearch accepts the operation only if the supplied version is **strictly greater than** the document's currently stored version. If the incoming version is less than or equal to the stored version, the operation is rejected with an HTTP `409` version conflict.

Suppose the document currently holds version 43:

| Incoming Event | Stored Version | Result with `external` |
|---:|---:|---|
| 44 | 43 | Accepted |
| 43 | 43 | Rejected, duplicate version |
| 42 | 43 | Rejected, stale event |
| 50 | 43 | Accepted |

As a result, if event 44 is written first and event 42 arrives late, event 42 cannot overwrite the document.

### Always Send the Version in Every Relevant Operation

When using external versioning, every index/delete request in the sync pipeline must pass the right `version` and `version_type`. If one code branch omits these parameters and writes using internal versioning, an old event can still overwrite newer state.

`version` must be a non-negative signed 64-bit integer within Elasticsearch's supported range. A monotonically increasing `BIGINT` column from the source normally fits cleanly.

### Internal Versioning Does Not Protect Source Order

Suppose a document currently has internal version 7. Source revision 43 arrives first and gets written as internal version 8. Later, source revision 42 arrives late and is still accepted by Elasticsearch, becoming internal version 9 if no other guard exists. Internal versioning knows only which operation Elasticsearch received most recently; it has no awareness that revision 42 predates revision 43.

Therefore, internal versioning suits document lifecycles managed inside Elasticsearch, while external versioning suits cases where an external data source determines the latest state.

## 4. How Do `external` and `external_gte` Differ?

Elasticsearch supports two commonly referenced external modes:

| Mode | Acceptance Condition | Behavior on Equal Version |
|---|---|---|
| `external` | Incoming version must be strictly greater than current version | Rejected with 409 |
| `external_gte` | Incoming version greater than or equal to current version | Accepted and rewrites document |

Prefer `external` by default because it makes clear that each revision should apply once. Messages with duplicate versions are treated as duplicates or stale and cannot rewrite different contents.

`external_gte` is useful in replay pipelines where re-writing the same revision must be permitted. However, if two different payloads share the same version, the later payload overwrites the earlier one. This causes data loss or makes results depend on delivery order.

Use `external_gte` only when the system guarantees all payloads sharing a version are identical or deterministically generated. Never use it simply to "silence" 409 errors without understanding why versions collided.

Example:

~~~http
PUT /products/_doc/42?version=43&version_type=external_gte
{
  "id": 42,
  "name": "City Bicycle",
  "price": 135.00,
  "source_version": 43
}
~~~

If another event also carries version 43 with price 120, `external_gte` lets the second payload overwrite the document. With `external`, the second write is rejected because the version is not greater.

## 5. Late Updates via Full-State Snapshots

External versioning works best when every event contains the full state of the entity at its respective revision.

Example version 43 event containing full product state:

~~~json
{
  "event_id": "evt-43",
  "entity_id": "42",
  "source_version": 43,
  "event_time": "2026-11-29T03:00:03Z",
  "operation": "UPSERT",
  "data": {
    "name": "City Bicycle",
    "price": 135.00,
    "status": "ACTIVE"
  }
}
~~~

The consumer sends `data` to the Index API with `version=43&version_type=external`. If event version 42 arrives afterward, Elasticsearch rejects it because 42 is lower than 43.

### Illustrating Arbitrary Order with Correct Final State

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant Q as Event Queue
    participant C as Consumer
    participant ES as Elasticsearch
    DB->>Q: Snapshot v41
    DB->>Q: Snapshot v42
    DB->>Q: Snapshot v43
    Q->>C: Deliver v43 first
    C->>ES: Index v43 external
    ES-->>C: Accepted
    Q->>C: Deliver v41 late
    C->>ES: Index v41 external
    ES-->>C: 409 stale version
    Q->>C: Deliver v42 late
    C->>ES: Index v42 external
    ES-->>C: 409 stale version
~~~

The final outcome remains version 43. Consumers do not need to buffer all messages in memory to reorder them if events carry full-state snapshots and reliable ordered versions.

### Bulk API Example

Bulk requests allow specifying versions directly in action metadata:

~~~http
POST /_bulk
{ "index": { "_index": "products", "_id": "42", "version": 43, "version_type": "external" } }
{ "id": 42, "name": "City Bicycle", "price": 135.00, "source_version": 43 }
{ "index": { "_index": "products", "_id": "77", "version": 12, "version_type": "external" } }
{ "id": 77, "name": "Road Helmet", "price": 65.00, "source_version": 12 }
~~~

The Bulk API can return HTTP 200 even when individual items fail. Consumers must inspect `errors` and each item's outcome—especially status 409. Never mark an entire batch successful purely because the HTTP status is 200.

## 6. Delta Events Are Not Full-State Snapshots

Not every event carries complete state. Some events only describe changes:

~~~json
{
  "event_id": "evt-stock-102",
  "entity_id": "42",
  "source_version": 102,
  "operation": "DECREMENT_STOCK",
  "quantity": 2
}
~~~

Suppose version 102 arrives before version 101:

- Version 102 decrements stock by 2 units.
- Version 101 decrements stock by 5 units.
- If external versioning accepts 102 and rejects 101, version 101's effect is lost.

External versioning only knows 102 is newer than 101; it cannot merge two deltas automatically. Choose one of these strategies:

1. **Materialize full state at the source:** The consumer reads current state from the database and writes a snapshot carrying the latest row version.
2. **Preserve per-entity ordering:** Partition messages by entity ID and process sequentially within each partition/key.
3. **Detect sequence gaps:** Apply deltas only when the exact next sequence arrives; buffer out-of-order messages or request replay of missing ones.
4. **Use commutative/idempotent transformations:** Design updates so ordering and duplicates do not alter results unexpectedly.
5. **Use an event-sourced projector:** Apply events in order to a state store, then write the resulting snapshot to Elasticsearch.

Never drop an older event purely because its version is lower if that event carries a partial change not yet reflected in a newer snapshot.

### Decision Table

| Event Type | Safe to Drop Older Versions? | Suitable Strategy |
|---|---|---|
| Full-state snapshot | Yes, if versions accurately reflect state order | External versioning |
| Increment/decrement delta | No, unless delta is already applied | Ordered processing or state materialization |
| Append-only history event | Generally no; each event is a distinct record | Unique event ID and append-only writes |
| Non-idempotent business command | Cannot safely drop or arbitrarily retry | Idempotency keys and state machines |
| Entity delete event | Must maintain order relative to prior/subsequent upserts | External versioning and tombstones |

## 7. Distinguishing External Versioning from Optimistic Concurrency Control

Elasticsearch also provides optimistic concurrency control (OCC) via `_seq_no` and `_primary_term`. This protects concurrent updates based on the document's current state inside Elasticsearch.

When reading a document, the response returns `_seq_no` and `_primary_term`:

~~~http
GET /products/_doc/42
~~~

Sample response:

~~~json
{
  "_index": "products",
  "_id": "42",
  "_seq_no": 362,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "id": 42,
    "name": "City Bicycle",
    "price": 135.00
  }
}
~~~

A client can write back only if the document remains at the exact sequence number and primary term it read:

~~~http
PUT /products/_doc/42?if_seq_no=362&if_primary_term=2
{
  "id": 42,
  "name": "City Bicycle",
  "price": 140.00
}
~~~

If another writer modified the document in the meantime, the operation returns a 409 conflict. The application must re-read state, reapply its change on the new version, and retry per business logic.

| Criterion | External Versioning | OCC (`if_seq_no`, `if_primary_term`) |
|---|---|---|
| Order authority | Source system or event store | Elasticsearch primary shard |
| Goal | Prevent old events from overwriting newer events | Prevent writers from overwriting based on stale reads |
| Parameters sent | `version`, `version_type` | `_seq_no`, `_primary_term` |
| Best suited for | CDC, database sync, event replay | Read-modify-write, concurrent client edits |
| Conflict meaning | Incoming source version is not new enough | Document changed since it was read |
| Mutually replaceable? | No | No |

`_seq_no` increments per shard operation and `_primary_term` identifies the primary's term. These are not global business versions and must not serve as CDC source versions. Sequence numbers from different shards cannot be compared as a shared order.

If an index is created with `index.disable_sequence_numbers`, OCC with `if_seq_no` and `if_primary_term` is unavailable. Verify this setting before designing workflows around OCC.

## 8. Handling Duplicates and HTTP 409

In at-least-once delivery systems, an event may be delivered multiple times. With `external`, the first delivery of version 43 succeeds; a redelivery of version 43 receives 409 because the version is not greater than the stored version.

This may be a benign duplicate, yet not all 409 errors should be ignored blindly. Inspect the error type/reason and distinguish:

- External version conflict: stale event or duplicate.
- OCC conflict: document changed after read.
- Create conflict: document ID already exists.
- Script or business-logic conflict.

Consumer handling rules:

| Outcome | Handling |
|---|---|
| `2xx` | Mark event as applied |
| `409` due to lower/equal external version | Mark stale/duplicate per policy; record metric |
| `409` due to OCC | Re-read and reprocess per business logic |
| `400` mapping/parse | Send to dead-letter queue or fix schema; do not retry endlessly |
| `401/403` | Fix permissions or credentials |
| `429/5xx/timeout` | Bounded retries with backoff |
| Ambiguous timeout | Check state/version before retrying if operation is non-idempotent |

Log `event_id` in logs or audit metadata for traceability. External versioning prevents state overwrites, but does not replace all deduplication mechanisms at the message broker or business layer.

## 9. Handling Deletes and Tombstones

Deletes are a special case. After a document is deleted, the system still needs to remember the deletion version briefly to reject late-arriving old updates.

Deletes can use external versioning:

~~~http
DELETE /products/_doc/42?version=44&version_type=external
~~~

If an upsert at version 43 arrives while Elasticsearch still retains the delete version, the old write is rejected. However, deleted-document version metadata is kept only for the duration of `index.gc_deletes`, which defaults to 60 seconds.

This means hard deletes are not permanent tombstones. If an older event is replayed past that window, Elasticsearch may no longer hold version metadata for the deleted document and an old index operation can recreate it.

### Using Tombstone Documents for Long-Term Protection

A common pattern is retaining a tombstone document carrying the source version and a deletion flag:

~~~http
PUT /products/_doc/42?version=44&version_type=external
{
  "id": 42,
  "source_version": 44,
  "is_deleted": true,
  "deleted_at": "2026-11-29T03:00:04Z"
}
~~~

Queries for active products must filter `is_deleted = false` or exclude flagged documents. When a valid version 45 upsert arrives, it writes the new state and sets `is_deleted = false`.

Because the tombstone carries external version 44, event version 43 is rejected even during replays hours or days later. Physically purge tombstones only once the maximum replay horizon, CDC retention, queue recovery windows, and related backfill processes have passed.

### Choosing Hard Delete vs. Tombstone

| Condition | Approach |
|---|---|
| No old events arrive past a short controlled window | Hard delete with external versioning may suffice |
| Retries/replays span longer than `index.gc_deletes` | Retain durable tombstones |
| Deletion audit history needed | Retain tombstones or a separate deletion ledger |
| CDC can be restored from old backups | Retain versions/tombstones past the replay horizon |
| Entities can validly be recreated | Allow upserts with versions newer than the tombstone |

Never increase `index.gc_deletes` indefinitely as a substitute for tombstone design. That setting governs internal delete-version retention, not a durable deletion history store.

## 10. Combining Initial Snapshots with CDC

Synchronizing a database to Elasticsearch typically requires loading an initial snapshot and then continuing with CDC. Without recording a snapshot watermark, changes occurring during export can be missed or misapplied.

A verifiable workflow:

1. Open a consistent snapshot in the database and record its corresponding CDC position/LSN.
2. Export snapshot rows, each carrying its `row_version` at snapshot time.
3. Bulk-index those rows into Elasticsearch with external versioning.
4. Start consuming CDC immediately after the recorded watermark.
5. Apply each change using the entity's source version.
6. If older CDC arrives after the snapshot or a newer event was already written, external versioning drops the stale operation.
7. Monitor lag, conflicts, and synced row counts, and run reconciliation.

~~~mermaid
flowchart TD
    A["Open consistent DB snapshot"] --> B["Record CDC watermark"]
    B --> C["Export snapshot rows + row_version"]
    C --> D["Bulk index with external version"]
    B --> E["Consume CDC after watermark"]
    E --> F["Index/Delete with source version"]
    D --> G["Elasticsearch index"]
    F --> G
    G --> H["Reconciliation and lag checks"]
~~~

The watermark must align with a consistent snapshot. Exporting a snapshot at time T while starting CDC from an unrelated position risks losing updates in between. External versioning enforces write order, but cannot heal a missed CDC gap.

Where possible, use a transactional outbox: write business changes and outbox events in the same database transaction. A publisher reads the outbox and forwards to a broker; consumers index into Elasticsearch. This avoids direct dual writes between the database and message broker where one commits while the other fails.

## 11. Are Data Streams Suitable for Updates with the Same ID?

Data streams are designed primarily for append-only data such as logs, metrics, and events. Direct writes to a data stream only support creating new documents (`create`); you cannot use `PUT /<data-stream>/_doc/<id>` to overwrite existing documents or send deletes directly to the stream.

If you frequently send multiple snapshots for the same `_id` expecting last-write-wins via external versioning, consider a regular index or an index alias with a write index. Data streams remain appropriate when every event is an independent record with its own event ID and old records need no modification.

Documents in a data stream can be updated or deleted via its backing index or update-by-query/delete-by-query, but those are administrative operations distinct from normal append-only event ingestion. Note that rollover changes backing indexes; never infer a backing index name from event names or dates.

## 12. Refresh and Document Visibility

Elasticsearch's version checks are real-time and independent of near-real-time search visibility. A write operation is version-checked immediately, whereas the new document may not yet appear in Search API results until a refresh executes.

This leads to two distinct concepts:

- **Write/version state:** The primary accepted the operation and updated the version.
- **Search visibility:** The document has been refreshed and is discoverable via search.

Never treat a document not appearing immediately in search as a reason to resend an old event. Doing so triggers unnecessary retries. If the business requires read-after-write, use GET by ID or an appropriate refresh policy; never enable `refresh=true` on every event, as it degrades indexing performance.

## 13. Designing Fault-Tolerant Consumers

A solid consumer controls ordering, retries, and processing states:

~~~mermaid
flowchart TD
    A["Receive event"] --> B{"Validate entity ID and source version"}
    B -->|"Invalid"| DLQ["Dead-letter / alert"]
    B -->|"Valid"| C{"Is full-state snapshot?"}
    C -->|"Yes"| D["Index with external version"]
    C -->|"No, delta"| E["Ordered projector / materialize state"]
    E --> D
    D --> F{"Result"}
    F -->|"2xx"| ACK["Commit offset / ACK"]
    F -->|"409 stale"| STALE["Record duplicate or stale"]
    STALE --> ACK
    F -->|"429 / 5xx / timeout"| RETRY["Bounded backoff"]
    RETRY --> A
    F -->|"400 / permanent error"| DLQ
~~~

Implementation guidelines:

- Validate versions before calling Elasticsearch; reject negative, missing, or malformed versions.
- Use stable document keys per entity ID.
- Partition messages by entity ID if delta ordering is needed in the broker.
- Limit concurrent requests and Bulk request sizes.
- Retry transient errors with exponential backoff and jitter.
- Never infinitely retry mapping, authorization, or invalid-payload errors.
- Classify 409 responses to distinguish stale events, duplicates, and OCC conflicts.
- ACK/commit offsets only after operations are confirmed or handled under stale/duplicate policies.
- If a consumer times out when Elasticsearch may have applied the request, use external versioning to retry safely.
- Include event ID, source version, entity ID, and correlation ID in logs/traces.

If a consumer commits its offset before writing to Elasticsearch and crashes, the event can be lost from processing. If it writes to Elasticsearch first and crashes before committing the offset, the event may be redelivered. External versioning makes redelivery safe for full-state snapshots because duplicate versions are rejected.

## 14. Monitoring and Reconciliation

Do not measure only consumed message counts. You must verify whether Elasticsearch state matches the source.

Useful metrics:

| Metric | Purpose |
|---|---|
| CDC/broker lag | Time or offset count remaining unprocessed |
| Applied events | Number of events written successfully |
| External version conflicts | Number of stale/duplicate events rejected |
| Conflict ratio | Detects lagging consumers or abnormal duplicate spikes |
| Dead-letter count | Number of events requiring intervention |
| Retry count and retry age | Tracks backlogs and prolonged errors |
| Source-vs-ES version gap | Measures per-entity state lag |
| Tombstone count/age | Ensures deletion state is retained long enough |
| Reconciliation mismatch | Number of entities or fields differing between source and Elasticsearch |

You can inspect a document and its stored version:

~~~http
GET /products/_doc/42
~~~

If `source_version` is also stored in `_source`, reconciliation jobs can compare it against the database row version. Elasticsearch's internal `_version` in the response and the `source_version` field in `_source` serve different purposes; use the right field when reconciling against the source system.

Reconciliation should run in batches or key partitions, apply load limits, and record mismatches. If Elasticsearch trails behind the source, replay the latest snapshot using external versioning. If Elasticsearch holds a higher version than the source, check for source version resets, events from another source, or misdirected writes; never automatically overwrite backward to a lower version.

## 15. Edge Cases Requiring Careful Handling

| Scenario | Risk | Mitigation |
|---|---|---|
| Old event arrives after new event | Stale write | External versioning |
| Duplicate with same version | 409 or rewrite if using `external_gte` | Prefer `external`; classify conflicts |
| Different payloads share one version | Nondeterministic results if equal versions allowed | Enforce unique versions per entity |
| Duplicate timestamps or clock skew | Selecting wrong latest state | Use source revisions/sequences |
| Out-of-order delta events | Losing partial changes when dropping older events | Ordered processing or projector |
| Delete followed by late old event replay | Document recreated after delete tombstone expires | Durable tombstones or delete ledger |
| Source version resets | New events rejected forever or treated as stale | Introduce epochs or migration strategy |
| Multiple sources write same entity | No shared order | Designate authority or merge rules |
| Snapshot and CDC overlap | Overwriting or missing updates | Consistent snapshot + CDC watermark |
| Data stream receives repeated IDs | Cannot overwrite directly through stream | Index alias for mutable state or distinct event IDs |

### Version Resets During Source Migration

If migrating databases and the revision column resets to 1, Elasticsearch documents may already sit at version 900. All new events from the new database will be rejected as lower versions.

Plan the transition: create a new index, map a new epoch/generation into a monotonically increasing number, or establish a centralized version authority. Do not wipe versions in Elasticsearch to "start over" without a snapshot/replay plan, as older events could become acceptable again.

### Multiple Writers for One Entity

If two systems can both modify a product, version 10 from system A is not necessarily newer than version 9 from system B. Define field or entity ownership—for example, system A owns price while system B owns description. Split documents/indexes by source or use a projector merging fields per business rules. A single version number is meaningful only when all writers follow a single shared order.

## 16. Implementation Checklist

- [ ] Identify the authoritative source and entity identity keys.
- [ ] Maintain a monotonically increasing `source_version` on every entity change.
- [ ] Never use ingestion timestamps as versions.
- [ ] Ensure versions are integers within signed 64-bit bounds.
- [ ] Use `version_type=external` for full-state index operations.
- [ ] Supply `version` and `version_type` in all index/delete code branches.
- [ ] Use `external_gte` only when payloads for the same version are guaranteed deterministic.
- [ ] Distinguish full-state snapshots from delta events.
- [ ] Preserve per-entity order or materialize state when events are deltas.
- [ ] Use `_seq_no` and `_primary_term` for OCC, not as source revisions.
- [ ] Handle HTTP 409 by root cause rather than retrying blindly.
- [ ] Use the Bulk API and inspect every item's result.
- [ ] Define a tombstone policy covering deletions and the replay horizon.
- [ ] Never rely on the default 60-second `index.gc_deletes` for long-term replay protection.
- [ ] Decide between data streams and index aliases for mutable state.
- [ ] Align initial snapshots with CDC via a consistent watermark.
- [ ] Use transactional outbox or reliable CDC to eliminate dual-write gaps.
- [ ] Monitor CDC lag, stale conflicts, DLQ, retries, and version gaps.
- [ ] Run reconciliation jobs comparing the source and Elasticsearch.
- [ ] Test duplicates, out-of-order delivery, late deletes, long-horizon replays, and version resets.

## References

- [Elastic: Create or update a document — external versioning](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index)
- [Elastic: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic: Delete a document and version retention](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic: Index settings — index.gc_deletes](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elastic: Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elastic: Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elastic: Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream)
- [Elastic: Reindex documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic: Update a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
