# External Versioning When Synchronizing from a Source-of-Truth System

## 1. The Out-of-Order Synchronization Problem

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used to index documents, perform full-text search, build Query DSL queries, compute relevance scores, run aggregations and vector search, and integrate with Java or Spring Data Elasticsearch. In many systems, Elasticsearch serves search traffic while the authoritative data lives in PostgreSQL, MySQL, SQL Server, or a business service. Data is typically synced to Elasticsearch via CDC (Change Data Capture), a transactional outbox, a message broker, or scheduled sync jobs.

Suppose an order transitions as follows:

1. Revision 10: status `created`.
2. Revision 11: status `paid`.
3. Revision 12: status `shipped`.

A consumer may receive revision 12 before revision 11 due to retries, network latency, or parallel workers. If Elasticsearch simply overwrites in request arrival order, revision 11 can overwrite revision 12 and revert search results to an older state.

**External versioning** allows the source system to attach the document's revision. Elasticsearch accepts the operation only if the incoming version satisfies the comparison against the stored version. As a result, late-arriving older updates cannot overwrite newer ones.

After this lesson, learners will be able to:

1. Distinguish internal versioning, external versioning, and optimistic concurrency control.
2. Design monotonically increasing revisions from the source-of-truth system.
3. Use `version` and `version_type` with the Index API, Delete API, and Bulk API.
4. Handle late-arriving events, duplicates, retries, and HTTP 409.
5. Understand the limitations of `external_gte` and tombstone retention windows upon deletion.
6. Design a controlled CDC/outbox sync flow, verify results, and prevent stale data resurrection.

## 2. Event Model from the Source System

Suppose the source database is the system of record for orders. Each order has a primary key `order_id` and a `revision` field that increments whenever business state changes. Sync events should include:

| Field | Meaning |
| --- | --- |
| `order_id` | Stable entity ID, used as Elasticsearch `_id`. |
| `revision` | Source-issued numeric version, monotonically increasing per order. |
| `operation` | Type of change: upsert or delete. |
| `snapshot` | Complete state at that revision, when using a snapshot strategy. |
| `event_id` | Unique ID for tracking retries and reconciliation. |
| `occurred_at` | Creation timestamp for observability; do not blindly use as version. |

```mermaid
flowchart LR
    A["Source database<br/>order + revision"] --> B["Transaction / Outbox / CDC"]
    B --> C["Message broker<br/>at-least-once delivery"]
    C --> D["Sync consumer"]
    D --> E["Index API<br/>version + external"]
    E --> F["Elasticsearch primary shard"]
    F --> G["Latest document"]
    E -. "stale or duplicate revision" .-> H["409 version conflict<br/>classify and reconcile"]
```

This flow assumes events carry a **full snapshot** of the record at that revision. If events carry only independent deltas—such as `increment quantity by 1`—skipping an older event can lose part of the state changes. For deltas, either enforce strict ordering or rebuild the current snapshot from the source before sending to Elasticsearch.

### 2.1. Requirements for the Source Version

The version must be a non-negative integer within Elasticsearch's supported `long` range and must **increase monotonically for the same document**. You can use a `revision BIGINT` column incremented on every update, a sequence number from CDC/database logs if safely mappable, or a centralized revision generator.

Avoid defaulting to `updated_at` as a version. Timestamps can collide due to resolution, clock skew across nodes, or updates across multiple systems. If two changes to the same ID share the same version, `external` rejects one of them; `external_gte` would allow the later-arriving payload to overwrite the earlier one.

Rules to uphold:

- The same source entity must map to the same Elasticsearch `_id`.
- Revisions must never reset to a smaller number after deleting and recreating an ID.
- If multiple systems edit the same document, there must be a single version authority or explicit merge rules.
- If custom routing is used, every index/get/delete for the same entity must use the same routing key.
- When rebuilding an index or switching aliases, coordinate the base snapshot and CDC checkpoint so old events do not arrive ahead of newer data.

## 3. Internal Versioning vs. External Versioning

Elasticsearch uses **internal versioning** by default. `_version` starts at 1 and increments on each write/delete operation. This fits cases where Elasticsearch manages the write lifecycle itself or the application lacks a canonical source version.

With external versioning, the request supplies the source-issued version:

```http
PUT /orders/_doc/order-42?version=12&version_type=external
{
  "order_id": "order-42",
  "status": "shipped"
}
```

Elasticsearch compares version 12 with the document's current version. If the incoming version is higher, the operation is accepted and `_version` is set to the external version. If the incoming version is less than or equal to the current version, the operation is rejected with HTTP 409.

| Mechanism | Acceptance Condition | Purpose |
| --- | --- | --- |
| `internal` | Elasticsearch auto-increments internal version | Normal writes without a source-supplied version. |
| `external` | Incoming version **strictly greater than** stored version | Syncing snapshots from a source, rejecting stale/duplicate updates. |
| `external_gte` | Incoming version **greater than or equal to** stored version | Special cases needing to accept the same revision; must guarantee payloads with the same version are always identical. |

Example:

| Incoming Operation | Stored Version | Result with `external` |
| --- | ---: | --- |
| Send version 10 initially | Document absent | Accepted, `_version = 10`. |
| Send version 12 | 10 | Accepted, `_version = 12`. |
| Late version 11 arrives | 12 | Rejected, HTTP 409. |
| Resend version 12 | 12 | Rejected because version must be strictly greater. |
| Send version 13 | 12 | Accepted, `_version = 13`. |

You can also store a `source_version` field inside `_source` for observability and reconciliation. Both values are usually equal in this flow yet mean different things: `source_version` is application data, whereas `_version` is Elasticsearch write-control metadata.

**Caution when migrating an index from internal versioning to external:** if a document currently has `_version = 8` while the source sends revision 5, the external request will be rejected. Bootstrap/reindex or ensure source versions exceed existing stored versions; never assume both systems share the same version scale.

## 4. Index API with Source-Provided Version

The Index API writes the complete document by ID. If the ID already exists, `_source` is replaced with the new snapshot. This fits when source events contain complete state.

### 4.1. Writing the First Record

In Kibana Dev Tools Console:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=10&version_type=external&refresh=wait_for
{
  "order_id": "order-42",
  "source_version": 10,
  "status": "created",
  "amount": 150000
}
```

A successful response typically contains `_version: 10` and `result: "created"`. `refresh=wait_for` here only lets the lab search the data immediately; external version checks do not depend on refresh because versioning enforces write control in real time.

### 4.2. Writing a Newer Version

```http
PUT /lab_external_versioning_007/_doc/order-42?version=12&version_type=external&refresh=wait_for
{
  "order_id": "order-42",
  "source_version": 12,
  "status": "shipped",
  "amount": 150000
}

GET /lab_external_versioning_007/_doc/order-42
```

Version 12 is greater than 10, so it is accepted. On GET, verify both `_version` and `_source.source_version` equal 12.

### 4.3. Sending a Late-Arriving Stale Event

Try sending revision 11 after revision 12 has been written:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=11&version_type=external
{
  "order_id": "order-42",
  "source_version": 11,
  "status": "paid",
  "amount": 150000
}
```

Expect HTTP **409 Version Conflict**. The current state remains `shipped`, version 12. This is the desired behavior when consumers process events asynchronously and older events arrive after newer ones.

### 4.4. Classifying Version Conflicts

A 409 can signal that an event is stale or already applied, yet consumers must not treat **every** HTTP 409 as success. Verify:

- Whether `error.type` is `version_conflict_engine_exception`.
- Whether ID, index, and routing match the source entity.
- Whether the stored version is equal to or greater than the event revision.
- Whether the event is a full snapshot or a delta requiring ordered execution.

If the stored version exceeds the incoming revision, you can log that a stale event was skipped. If the stored version is unexpectedly lower or the document is unexpectedly missing, investigate wrong index, routing, bootstrap issues, or expired tombstones.

## 5. `external_gte`: Accepting the Same Version and Its Risks

`external_gte` accepts revisions equal to the current version. This helps in certain retry flows where the same revision always represents **an immutable snapshot**.

```http
PUT /lab_external_versioning_007/_doc/order-99?version=5&version_type=external_gte
{
  "order_id": "order-99",
  "source_version": 5,
  "status": "paid"
}

PUT /lab_external_versioning_007/_doc/order-99?version=5&version_type=external_gte
{
  "order_id": "order-99",
  "source_version": 5,
  "status": "paid"
}
```

Both requests with the same version and payload are accepted. However, if the second payload has `status: "cancelled"` while still carrying version 5, `external_gte` also allows it to overwrite the earlier payload. Two different contents then exist for the same revision, making the final result dependent on arrival order.

**Selection rule:** prefer `external` when you want to detect duplicate-version events as well. Use `external_gte` only with clear justification, strictly immutable per-version payloads, and tested retry/out-of-order scenarios. Misusing `external_gte` can cause data loss.

## 6. Synchronizing Delete Operations

Suppose an order reaches revision 20. The source emits a delete event at revision 21, while the index event for revision 20 is still sitting in a queue. If the delete applies first, the late-arriving index event must not resurrect the document.

### 6.1. Deleting with an External Version

```http
DELETE /lab_external_versioning_007/_doc/order-42?version=21&version_type=external
```

As long as Elasticsearch retains the deletion metadata, an older index request is rejected:

```http
PUT /lab_external_versioning_007/_doc/order-42?version=20&version_type=external
{
  "order_id": "order-42",
  "source_version": 20,
  "status": "shipped",
  "amount": 150000
}
```

Expect 409 because revision 20 is older than delete revision 21. Reading by ID confirms the document no longer exists.

### 6.2. Tombstones Are Not Retained Forever

Elasticsearch retains the version of a deleted document for a limited time to guard concurrent operations. This window is controlled by `index.gc_deletes`, which defaults to **60 seconds**. Once the deletion metadata is garbage-collected, Elasticsearch no longer retains that tombstone version like a live document.

If an old index event lingers in a queue or is replayed after the tombstone expires, Elasticsearch may treat the ID as absent and accept the stale revision. The deleted document can **resurrect**.

Do not treat `version_type=external` on DELETE as a permanent deletion history ledger. For systems with long sync delays, adopt one of these strategies:

1. **Soft delete:** index a tombstone document with `is_deleted: true` and the latest `source_version`. Business queries always filter `is_deleted: false`; the tombstone's version persists as a regular document version until intentionally cleaned up.
2. **Deletion ledger:** retain deletion revisions in the source system or a separate version store to check stale events before writing.
3. **Control replay window:** ensure consumers, retries, and CDC never replay events older than the tombstone retention period; when unsure, reconcile against source snapshots before replaying.

Increasing `index.gc_deletes` can help when longer tombstone retention is needed, yet does not replace durable deletion tracking. Avoid blindly setting an infinite retention without evaluating memory and operational costs.

### 6.3. Soft Delete Example

Instead of an immediate physical DELETE, you can index a tombstone snapshot at the new revision:

```http
PUT /lab_external_versioning_007/_doc/order-77?version=31&version_type=external
{
  "order_id": "order-77",
  "source_version": 31,
  "is_deleted": true,
  "deleted_at": "2026-11-29T10:00:00Z"
}

GET /lab_external_versioning_007/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
```

For this query to behave reliably, map `is_deleted` as `boolean` and ensure active documents explicitly set `false`. Use an ingest pipeline or the application to populate the default. Only physically delete tombstones after ensuring no stale events can still be replayed.

## 7. External Versioning in the Bulk API

The Bulk API fits consumers syncing batches of events. Each `index` or `delete` action can carry `version` and `version_type` in its metadata line.

NDJSON example:

Send the NDJSON body to the endpoint:

```http
POST /_bulk
```

```ndjson
{"index":{"_index":"lab_external_versioning_007","_id":"order-51","version":8,"version_type":"external"}}
{"order_id":"order-51","source_version":8,"status":"paid","amount":200000}
{"index":{"_index":"lab_external_versioning_007","_id":"order-52","version":15,"version_type":"external"}}
{"order_id":"order-52","source_version":15,"status":"shipped","amount":320000}
{"delete":{"_index":"lab_external_versioning_007","_id":"order-53","version":6,"version_type":"external"}}
```

Notes:

- Each `index` action is followed by a source JSON line.
- A `delete` action has no source line.
- The NDJSON payload must end with a newline.
- Use consistent `_id` and routing across prior writes/deletes.
- The consumer must inspect every item in `items`, not just the HTTP status of the whole request.

A Bulk request can return HTTP 200 even while some items fail. The response has an `errors` flag and per-item status/error fields; 409 can be an expected version conflict, whereas 400, 403, 429, or mapping errors require root-cause handling.

**Important limitation:** the Bulk `update` action does not support `version` and `version_type`. The standalone Update API uses optimistic concurrency controls like `if_seq_no`/`if_primary_term`, rather than the Index API's `version_type` parameters. With external versioning, the cleanest strategy is sending **full snapshots** via the `index` action; if the source emits only deltas, design the consumer to process deltas in order or assemble the full snapshot before indexing.

## 8. External Versioning vs. Optimistic Concurrency Control

Both mechanisms prevent stale data from overwriting newer data, but they serve two different sources of ordering:

| Mechanism | Who Issues the Version? | Best Suited For |
| --- | --- | --- |
| `version_type=external` | Authoritative source system | CDC/outbox, syncing snapshots from a database or source system. |
| `if_seq_no` + `if_primary_term` | Elasticsearch | Reading a document from Elasticsearch, editing based on what was read, and writing only if unchanged since the read. |
| `internal` | Elasticsearch | Standard writes without an external source version. |

Optimistic concurrency example:

```http
GET /lab_external_versioning_007/_doc/order-51
```

Suppose the response returns `_seq_no: 40` and `_primary_term: 2`. When updating against the state just read:

```http
PUT /lab_external_versioning_007/_doc/order-51?if_seq_no=40&if_primary_term=2
{
  "order_id": "order-51",
  "source_version": 8,
  "status": "delivered",
  "amount": 200000
}
```

If another writer modified the document after the GET, the sequence number or primary term no longer matches and Elasticsearch returns 409. This mechanism does not replace database versions if consumers need to reject stale out-of-order source events; conversely, external versioning does not replace optimistic concurrency when an application performs read-modify-write against Elasticsearch's state.

## 9. Building a Retry-Safe Sync Consumer

A safe consumer must manage both data and event processing state:

1. Read the event containing `entity_id`, `source_version`, operation, and snapshot.
2. Validate that the version is a valid number and ID/routing are correct.
3. Call Index/Delete API with `version_type=external`.
4. Classify the outcome: success; version conflict due to stale/duplicate event; retryable error; data/permission error requiring escalation.
5. Commit the event/offset only after the operation is accepted or confirmed safely obsolete.
6. Record metrics and logs with event ID, entity ID, source version, index, outcome, error type, and duration; avoid logging full sensitive payloads.

### 9.1. Retry Rules

| Outcome | Recommended Action |
| --- | --- |
| 2xx success | Record event as applied. |
| 409 `version_conflict_engine_exception` and current version is >= event version | Treat as stale or already applied; record metric and stop retrying infinitely. |
| 409 yet state cannot be confirmed | Re-read document/version or check tombstones, index, and routing before deciding. |
| 429 or 5xx/transient | Retry with backoff and jitter, keeping the same version and event ID. |
| Timeout after sending request | The write may have committed; retry with the same version and verify. Never bump the version just to "make it succeed". |
| 400 mapping/parse/script | Route data error to dead-letter/quarantine; fix mapping or payload, then replay under control. |
| 401/403 | Verify credentials and permissions; do not continuously retry like a network glitch. |

With `external`, if the initial write succeeded yet the client timed out before receiving the response, retrying the same version typically receives 409 because that version is already stored. The consumer must verify the current version before marking it duplicate/stale. Do not blindly ignore all 409s, as that could mask a wrong index or routing bug.

### 9.2. Bulk Responses Must Be Processed Item by Item

A bulk request can contain 100 operations: 96 successes, 3 conflicts, and 1 mapping error. The consumer should:

- Correlate each item back to its original action in request order.
- Mark conflicts as stale/duplicate only after verifying preconditions.
- Retry or quarantine mapping-error items.
- Never resend the whole batch without knowing which items succeeded; while external versioning stops stale snapshots from overwriting newer ones if resent, you must still track every item's result.

### 9.3. Snapshots and Deltas Cannot Be Handled the Same Way

Suppose the source emits two deltas:

- Revision 41: increase `quantity` by 2.
- Revision 42: decrease `quantity` by 1.

If revision 42 arrives first and the consumer drops revision 41 because its version is lower, the final value will be wrong. External versioning only decides **which version is allowed to write**; it does not merge deltas. Use full snapshot events, serialize delta processing per entity, or read the latest state from the source and index a snapshot at the current revision.

## 10. REST API Practice with an Out-of-Order Scenario

The lab uses a dedicated index `lab_external_versioning_007`. Check that the name does not exist before creating it. If it is already in use, pick a different lab name and substitute it consistently across all requests.

### Step 1 — Create the Index

```http
HEAD /lab_external_versioning_007

PUT /lab_external_versioning_007
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": { "type": "keyword" },
      "source_version": { "type": "long" },
      "status": { "type": "keyword" },
      "amount": { "type": "long" },
      "is_deleted": { "type": "boolean" }
    }
  }
}
```

If the index does not exist, PUT creates it. A single-node lab uses `number_of_replicas: 0`; production must configure replicas per availability requirements. `source_version` is for observation only; write version control is still passed via query parameter or bulk metadata.

### Step 2 — Send Revision 100, Then 102

```http
PUT /lab_external_versioning_007/_doc/order-100?version=100&version_type=external&refresh=wait_for
{
  "order_id": "order-100",
  "source_version": 100,
  "status": "created",
  "amount": 500000
}

PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external&refresh=wait_for
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

Expected responses have `_version` equal to 100 and 102 respectively.

### Step 3 — Send Late-Arriving Revision 101

```http
PUT /lab_external_versioning_007/_doc/order-100?version=101&version_type=external
{
  "order_id": "order-100",
  "source_version": 101,
  "status": "paid",
  "amount": 500000
}

GET /lab_external_versioning_007/_doc/order-100
```

Expected: the write returns HTTP 409; GET still shows `_version` and `source_version` equal to 102, and `status` as `shipped`.

### Step 4 — Test Duplicate with Same Version

```http
PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

Expected HTTP 409 because `external` requires strictly greater. In a consumer, this can be treated as duplicate/stale after verifying the document currently holds revision 102.

### Step 5 — Test `external_gte` on a Separate ID

```http
PUT /lab_external_versioning_007/_doc/order-200?version=5&version_type=external_gte
{
  "order_id": "order-200",
  "source_version": 5,
  "status": "paid"
}

PUT /lab_external_versioning_007/_doc/order-200?version=5&version_type=external_gte
{
  "order_id": "order-200",
  "source_version": 5,
  "status": "paid"
}
```

Both requests with the same payload succeed. If you change the second payload to another status while keeping version 5, Elasticsearch can overwrite it as well. Keep a separate ID so it does not interfere with the `external` checks.

### Step 6 — Delete with a Newer Revision and Test a Stale Event

```http
DELETE /lab_external_versioning_007/_doc/order-100?version=103&version_type=external

PUT /lab_external_versioning_007/_doc/order-100?version=102&version_type=external
{
  "order_id": "order-100",
  "source_version": 102,
  "status": "shipped",
  "amount": 500000
}
```

While the tombstone is retained, the stale index request is expected to fail with 409. Do not wait longer than `index.gc_deletes` before testing the stale event: once the tombstone expires, version protection for the deleted document is not retained indefinitely.

### Step 7 — Inspect and Clean Up the Lab

```http
GET /lab_external_versioning_007/_count
GET /lab_external_versioning_007/_mapping
GET /lab_external_versioning_007/_doc/order-200

DELETE /lab_external_versioning_007
```

Run DELETE only after verifying the index holds only your practice data and is no longer needed. This command deletes the entire lab index, documents, and mapping. Never use wildcards and never delete an index holding application data.

## 11. Risks During Rollover, Reindex, or Index Recovery

External versions are checked against documents currently stored in the target index. When creating a new empty index and switching an alias to it, Elasticsearch does not yet know the latest versions of documents in the old index. If a stale event arrives ahead of the base snapshot, it could be accepted because that ID does not exist yet in the new index.

During rollover/migration:

1. Create the new index with proper mappings/settings.
2. Reindex or load the base snapshot, preserving source versions where required.
3. Capture and apply changes occurring after the snapshot via CDC/outbox.
4. Reconcile counts, IDs, source versions, and deletion states.
5. Pause writes during cutover or use controlled dual-write/delta sync.
6. Switch the alias after verification and retain a rollback plan.

The Reindex API has a `version_type: external` option to preserve source document versions and write to the destination only if the source version is higher than the destination's. However, reindex does not automatically sync changes arriving after the snapshot; separate CDC or delta catch-up is required.

If the destination index already holds documents written with internal versioning, internal versions may not share the same scale as source revisions. Check this before starting a reindex/sync with external versioning.

## 12. Production Design Checklist

| Area | Questions to Answer |
| --- | --- |
| Version source | Is the database-issued revision monotonically increasing, collision-free per entity, and never reset on ID recreation? |
| Identifiers | Are `_id` and routing consistent across index, delete, retry, and reindex? |
| Payload | Is each event a full snapshot or a delta? If delta, how does the consumer guarantee order and avoid lost updates? |
| Duplicates | Are repeated deliveries handled idempotently? Should you use `external` or `external_gte`, and why? |
| Deletes | How long do tombstones live? Can queues/replays lag beyond `index.gc_deletes`? Do you need soft deletes or a deletion ledger? |
| Retries | How are ambiguous timeouts, 409, 429, 5xx, mapping errors, and permission errors classified? |
| Bulk | Do you inspect every item, `errors`, status, and error type instead of only checking HTTP 200? |
| Offset/checkpoint | Does the consumer commit offsets only after all items succeed or are confirmed safely stale? |
| Observability | Do you track conflict rate, stale events, retries, dead-letter counts, CDC lag, and source/target version drift? |
| Rebuild | When creating a new index, how are the base snapshot and CDC deltas coordinated so stale events cannot beat newer data? |
| Security | Does the sync account have only the necessary permissions on the target index/alias? |

Useful metrics include `version_conflict_engine_exception` rate, skipped stale-revision event count, 429/5xx error counts, CDC lag, drift between source revision and `source_version` in Elasticsearch, and unreconciled tombstones/soft deletes.

Do not assume a high conflict rate is inherently good or bad. Rising conflicts can indicate out-of-order delivery, increased duplicate deliveries, or a source violating the versioning contract.

## 13. Common Misconceptions

**"External versioning makes Elasticsearch fetch versions from the database."** False. The application/consumer must send `version` and `version_type` in each applicable request.

**"A higher version always means newer data."** True only if the source system guarantees monotonic revisions per entity without arbitrary resets.

**"External versioning ensures every out-of-order event is still fully applied."** False. It discards older events; with independent deltas, you must enforce ordering or build full snapshots.

**"409 is always an error that must be retried."** False. With `external`, 409 can mean an older or duplicate event already superseded by a higher revision. Classify and reconcile.

**"`external_gte` is safer because it allows equal versions."** Not automatically. Different payloads sharing the same version can overwrite one another; misuse risks data loss.

**"Delete versions live forever so documents can never resurrect."** False. Deletion metadata is retained for `index.gc_deletes`, not as a permanent tombstone.

**"You can use `version_type=external` on all Update API calls."** False. External versioning applies to Index/Delete operations; the Bulk `update` action does not support `version`/`version_type`. The Update API has its own OCC mechanisms.

**"Switching the alias to a new index means synchronization is complete."** False. You need the base snapshot, deltas, concurrent write handling, and version verification before cutover.

## 14. Reinforcement Exercises

1. **Out-of-order events:** sequentially send versions 30, 32, and 31 for the same `_id`. Predict responses and verify the final `_source`.
2. **Duplicate delivery:** resend version 32 with `external`, then with `external_gte`. Explain the difference and the risk if revision 32's payload is not immutable.
3. **Delete race:** index version 40, delete version 41, then replay index version 40. Describe the outcome while the tombstone still exists and the risk once the tombstone is garbage-collected.
4. **Delta vs. snapshot:** design two events `increment quantity` and `change status` arriving out of order. Why can external versioning alone lose changes if events do not contain full snapshots?
5. **Bulk:** craft a request containing two index actions, one delete action, and one stale-version action. Write logic to classify each item in `items` and commit offsets only after safe handling.
6. **Rollover:** create an empty index v2 while old events remain in the queue. Design the sequence of snapshot, CDC catch-up, and alias cutover so old events are not accepted ahead of the snapshot.
7. **Compare with OCC:** describe one use case suited for `if_seq_no`/`if_primary_term` and one suited for external versioning.

**Completion criteria:** the learner can design monotonic source revisions, use Index/Delete/Bulk APIs properly, explain `external` vs. `external_gte`, classify 409s, handle delete tombstones, and outline a snapshot + CDC + cutover process that prevents stale data from overwriting newer data.

## 15. Official References

- [Elastic — Index API and external versioning](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elastic — Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
- [Elastic — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elastic — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update)
- [Elastic — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic — Index settings: index.gc_deletes](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)

Versioning behavior, tombstones, APIs, and defaults should be verified against your **running Elasticsearch version**. For production synchronization, test late-arriving events, duplicate deliveries, ambiguous timeouts, delete/replay sequences, and index rebuilds before rollout.
