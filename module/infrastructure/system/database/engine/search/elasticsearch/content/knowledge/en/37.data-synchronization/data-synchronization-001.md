# Elasticsearch as a Read Model and the Role of the Source of Truth

In many systems, Elasticsearch is used for fast search, data filtering, result ranking, and information aggregation. However, data in Elasticsearch is usually synchronized from another system such as PostgreSQL, MySQL, an order system, or a business domain platform. In that setup, it is necessary to clearly identify which system is the **source of truth** and that Elasticsearch holds a **read model (projection)** serving queries.

If these two roles are not distinguished, applications easily run into bugs such as writing data to Elasticsearch and forgetting to update the database, search data being overwritten by an old event, deleted documents reappearing after a replay, or a rebuild losing recent updates. A good synchronization design must define where data ownership resides, how events are emitted, how changes are applied in order, how drift is detected, and how to rebuild the read model when needed.

## 1. What Are the Source of Truth and the Read Model?

The **source of truth** is the authoritative system for business state. It is responsible for validating and persisting official changes—for example, payment status, account balance, order ownership, or customer profiles. For an e-commerce application, the transactional database is typically the source of truth for orders and payments.

A **read model** is a data structure created to serve a specific read pattern. It may aggregate multiple tables, duplicate a subset of data, flatten relationships, or add fields to support search. Elasticsearch commonly plays this role: documents are optimized for querying and can be rebuilt from the source of truth together with the required events.

For example, a transactional database has `orders`, `order_items`, `customers`, and `payments` tables. An order search application may need a document containing the customer's name, payment status, total amount, list of products, and order timestamp. A projection in Elasticsearch combines that information into a single document to be queried in one request.

| Aspect | Source of Truth | Elasticsearch Read Model |
| --- | --- | --- |
| Role | Owns official business state | Serves search, filtering, ranking, and aggregation |
| Write decision | Validates commands and business rules | Receives projections from the sync stream |
| Data model | Normalized around transactions and relationships | Typically denormalized around queries |
| Consistency | Transactional according to source capabilities | Typically eventual consistency and near-real-time search |
| On drift | Serves as the basis to determine the true state | Can be rebuilt or replayed to fix |
| Lifecycle | Protected as primary business data | Can be recreated if sufficient source data and required history are retained |

Not every system uses a relational database as its source of truth. The source may be a service that owns the data, an event store, object storage, or another business platform. What matters is explicitly specifying the owner of each type of data and which process has authority to change official state.

## 2. Why Is Elasticsearch Typically a Read Model?

Elasticsearch is designed to index and search documents across multiple shards. It supports full-text search, filtering, scoring, aggregations, vector search, and analytical query patterns. These characteristics fit read-heavy workloads, but do not by themselves make Elasticsearch suitable for managing every business transaction.

A read model in Elasticsearch offers the following benefits:

- **Query-optimized:** Documents can contain data joined from multiple sources, reducing the number of read steps required to serve a screen or API.
- **Offloads reads from the write system:** Search traffic does not need to query the transactional database directly.
- **Full-text search:** Analyzers, inverted indexes, relevance scoring, and synonyms support text search.
- **Fast aggregations:** Bucket and metric aggregations support dashboards and analytics.
- **Multiple projections:** The same source can produce separate read models for catalogs, orders, customers, or reporting.
- **Rebuildable:** When mappings or document structures change, a new index can be built from the source data and the alias switched after verification.

In return, the read model can lag behind the source, receive duplicate events, receive out-of-order events, or miss a portion of data while the pipeline experiences an outage. The application must define an acceptable lag and never rely solely on stale search results for decisions that require immediate correctness.

## 3. High-Level Synchronization Architecture

A common synchronization flow consists of the write system, a change emission mechanism, a projection processor, and Elasticsearch:

```mermaid
flowchart LR
    A[Command / Domain Service] --> B[(Source Database)]
    A --> C[(Outbox Table)]
    B --> C
    C --> D[CDC Connector]
    D --> E[Event Broker]
    E --> F[Projection Consumer]
    F --> G[Bulk / Index API]
    G --> H[(Elasticsearch Read Model)]
    H --> I[Search API / Read Service]
    B --> J[Reconciliation / Backfill]
    J --> F
```

This flow can be implemented using Debezium, Kafka Connect, Kafka, or another message broker. For smaller systems, a transactional outbox combined with a worker polling the outbox table can be used. For systems using log-based CDC, a connector reads the database transaction log and emits change events.

The crucial point is that the business change and the message to be synchronized must be recorded atomically at the source. If the application commits to the database and then calls Elasticsearch directly, the two operations are not in the same transaction; one succeeding while the other fails will create drift.

## 4. Data Ownership Rules and Command/Query Paths

The two paths should be separated:

- **Command/write path:** The application sends a command to the service that owns the data. The service authorizes permissions, validates business rules, writes the transaction to the source of truth, and emits a change event.
- **Query/read path:** The application searches or reads data that has been projected into Elasticsearch. The read service can tolerate synchronization lag according to its freshness SLO.

For example, when a user updates their shipping address:

1. The API calls the Order Service or Customer Service that owns the address.
2. The service validates the business rules within its ownership scope and permission to modify.
3. The database updates the address along with an outbox record in the same transaction.
4. CDC emits the `CustomerAddressChanged` event.
5. The projection consumer updates the order/catalog documents that need to display the new address.
6. The Search API returns the new data after Elasticsearch refreshes.

If the user immediately needs confirmation of the newly saved address, the write API should return the result from the source of truth or the command status. It should not read back from Elasticsearch and assume the projection has updated instantaneously.

Only update the current address in projections intended to display the current address. A shipping address finalized in a historical order is typically a business snapshot at the time of ordering; it should not be overwritten just because the customer profile changed its address.

For sensitive decisions such as deducting funds, enforcing inventory limits, granting permissions, or confirming payment, the service owning the data must check the source of truth. Elasticsearch can assist with finding candidates or displaying data, but a lagging projection is insufficient to guarantee business invariants.

## 5. Document Modeling for the Read Model

A read model is designed around the questions it needs to answer. A single document can combine multiple pieces of information to avoid joins at search time.

Example order document:

```json
{
  "order_id": "ORD-2026-00125",
  "tenant_id": "shop-42",
  "customer": {
    "customer_id": "CUS-1008",
    "name": "Nguyen An"
  },
  "status": "PAID",
  "payment_status": "CAPTURED",
  "items": [
    {
      "product_id": "PRD-88",
      "name": "Wireless Keyboard",
      "quantity": 1,
      "unit_price": 850000
    }
  ],
  "total_amount": 850000,
  "currency": "VND",
  "created_at": "2026-11-29T08:30:00Z",
  "updated_at": "2026-11-29T09:02:15Z",
  "source_version": 17,
  "projection_version": 3
}
```

Design principles:

- Use a stable `_id`, typically derived from the source primary key or normalized business key.
- Store `tenant_id` or the necessary scope to filter and isolate multi-tenant data.
- Keep business timestamps and synchronization timestamps separate if latency analysis is needed.
- Store a monotonic `source_version`, sequence, or revision to guard against overwrites by old events.
- Include a `projection_version` or schema version to distinguish document structure versions.
- Denormalize fields that are frequently read together, while clearly identifying the owning source for each field.
- Include only the data needed for the use case in the document; avoid copying secrets or unnecessary personal data.

A read model may contain information from multiple services. In that case, define how to handle situations where one source updates before the others. You may accept a combined state for a brief period, track versions per aggregate, or build a projection that only publishes once all required dependencies have arrived.

## 6. Choosing a Synchronization Mechanism

No single mechanism fits every workload. Choose based on latency requirements, volume, replayability, operational complexity, and audit requirements.

| Mechanism | How It Works | Pros | Risks / Limitations |
| --- | --- | --- | --- |
| Direct dual write | Application writes to DB then writes to Elasticsearch in the same request | Easy to start, few components | Not atomic across both systems; timeouts/retries can cause data drift |
| Polling | Worker periodically reads changed rows by `updated_at` or watermark | Easy to implement, suitable for low volume | Can miss rows if watermark is unstable; polling adds load and requires overlap handling |
| Transactional outbox | Writes domain state and event in the same transaction; worker/CDC emits event | Avoids losing events between commit and publish | Requires outbox management, cleanup, retries, and event schemas |
| Log-based CDC | Reads database transaction log / binlog / WAL | Low latency, captures changes at the database layer | Requires connectors, replication privileges, offset management, and schema evolution |
| Batch snapshot | Reads all or part of the source on a schedule and reloads | Useful for bootstrap, reconciliation, and rebuilds | Not suitable as the sole pipeline if low freshness lag is needed |
| Event sourcing | Event log is the official source of state; projections consume events | Convenient for replay and creating multiple read models | Requires designing an event store and domain events from the start |

### 6.1. Why Does Dual Write Easily Cause Drift?

Suppose an application executes:

1. Commit an order update in the database.
2. Call Elasticsearch to update the document.

If step 1 succeeds but step 2 times out, the database has changed while Elasticsearch has not. If the application retries the entire request, the business operation might be repeated or create another write. If it writes to Elasticsearch first and the database rolls back, the read model displays an unconfirmed state.

A distributed transaction can coordinate multiple systems in certain architectures, but it is usually complex and is not the default choice for read model synchronization. Transactional outbox is a common pattern to ensure the event is stored in the same source transaction and then published asynchronously.

## 7. Transactional Outbox and CDC

A transactional outbox uses an event table located in the same database as the business data. Within a single transaction, the service updates the aggregate and inserts an event into the outbox. If the transaction rolls back, both changes roll back. If it commits, the event persists so a worker or CDC can emit it afterward.

The simple outbox schema example below uses PostgreSQL data types (`UUID`, `JSONB`):

```sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMP NULL
);
```

Example transaction updating an order and writing an event:

```sql
BEGIN;

WITH changed AS (
    UPDATE orders
    SET status = 'PAID',
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE order_id = 'ORD-2026-00125'
    RETURNING order_id, version, total_amount
)
INSERT INTO outbox_event (
    event_id,
    aggregate_type,
    aggregate_id,
    aggregate_version,
    event_type,
    occurred_at,
    schema_version,
    payload
)
SELECT
    gen_random_uuid(),
    'Order',
    order_id,
    version,
    'OrderPaid',
    CURRENT_TIMESTAMP,
    1,
    jsonb_build_object(
        'order_id', order_id,
        'status', 'PAID',
        'total_amount', total_amount
    )
FROM changed;

COMMIT;
```

The `changed` CTE returns the newly incremented version from the database and uses that exact version in the outbox event. If the `UPDATE` statement finds no matching order, `changed` produces no rows and no spurious event is created. In a production system, only emit `OrderPaid` after the transaction has verified all payment conditions according to business rules.

A worker or CDC connector reads the outbox and publishes the event to the broker. With Debezium, the Outbox Event Router can use `event_id` as a message header to support deduplication and `aggregate_id` as the message key so events for the same aggregate land in the same Kafka partition, thereby preserving per-partition ordering. You must verify connector configuration, topic partitioning, and consumer concurrency so ordering is not broken after receiving messages.

### 7.1. What Should an Event Contract Contain?

An event should contain enough metadata for a consumer to process it independently:

```json
{
  "event_id": "7d3c5e1c-4d27-4df7-9a0a-3f72d75b8a11",
  "event_type": "OrderPaid",
  "aggregate_type": "Order",
  "aggregate_id": "ORD-2026-00125",
  "aggregate_version": 17,
  "schema_version": 1,
  "occurred_at": "2026-11-29T09:02:15Z",
  "tenant_id": "shop-42",
  "payload": {
    "order_id": "ORD-2026-00125",
    "status": "PAID",
    "payment_status": "CAPTURED",
    "total_amount": 850000,
    "currency": "VND"
  }
}
```

Field meanings:

- `event_id`: Unique identifier to recognize the event and support deduplication.
- `aggregate_id`: Key of the business entity; typically used as the message key to preserve per-aggregate ordering.
- `aggregate_version`: Monotonic version of the aggregate or projection state; used to reject stale events.
- `schema_version`: Contract version so consumers can handle schema changes.
- `occurred_at`: Time when the business event occurred, not necessarily when the consumer received the event.
- `tenant_id`: Data ownership scope if the system is multi-tenant.
- `payload`: Data or information sufficient to build the projection.

Do not rely solely on a timestamp as a version if clocks can drift or multiple events can share the same time resolution. A sequence/version generated by the data source is more reliable.

### 7.2. Full-State Events or ID-Only Events?

Two common event styles:

- **State-carrying event:** Contains the fields needed to update the projection. The consumer can process it without querying the source database again.
- **Notification event:** Only notifies that an entity changed and carries its ID/version. The consumer must query the source to fetch the latest state.

State-carrying events reduce calls to the source but require managing payloads, schemas, and privacy. Notification events keep payloads small and reduce data duplication, but add read load and can introduce races if the consumer reads a state newer than the event being processed. Both styles can be combined depending on the use case.

## 8. Bootstrap: Initial Data Load Before Running CDC

When creating a new read model, existing data must be loaded while continuing to receive new changes without creating gaps. A safe bootstrap process needs a checkpoint/offset defining the boundary between the initial snapshot and the event stream.

A general implementation approach:

1. Take a consistent snapshot of the source database and record the corresponding log position/CDC offset.
2. Load records from the snapshot into Elasticsearch via bulk indexing.
3. Have the consumer start processing events after the established checkpoint.
4. If the snapshot and CDC overlap, use aggregate versions so old events do not overwrite newer projections.
5. Reconcile record counts, watermarks, and a representative set of IDs.
6. Only open read traffic after lag and data quality meet criteria.

With connectors that support initial snapshots alongside log-based CDC, use the snapshot/offset mechanism managed by the connector rather than stitching together two streams without a checkpoint. If building a custom solution, you must prove that no changes are lost between snapshot read time and stream start time.

## 9. Idempotency: Handling Duplicate Events Safely

Message brokers and CDC pipelines are commonly designed to redeliver events on consumer restarts, lost acknowledgements, or retries. Therefore, assume an event can be delivered multiple times. Do not rely on an "exactly-once delivery" assumption for projection correctness.

Ways to build idempotency:

- Use a stable document `_id` derived from the source primary key or aggregate ID.
- Record processed `event_id` values if deduplication is needed at the consumer or for other side effects.
- Use `aggregate_version`/source version to discard old events.
- Build projections using replace-state semantics when events carry full state, rather than blindly adding/subtracting.
- For cumulative additions, record applied event IDs or sequences so the same event is not added twice.

For example, receiving the same `OrderPaid` event with aggregate version 17 twice must not create two documents or double-count total revenue. If the projection only indexes the current order state under `_id = order_id`, re-writing the same state/version can be handled via version checks.

## 10. Event Ordering and Preventing Stale Overwrites

Events can arrive out of order due to retries, consumer concurrency, rebalances, multiple partitions, or parallel processing paths. Without a version guard, an `OrderUpdated` event with version 16 could be written after version 17 and regress the read model to an old state.

Elasticsearch supports external versioning. When sending `version_type=external`, the request is accepted only if the incoming version is strictly greater than the stored version. This mechanism fits well when the source database maintains a monotonic version/sequence per entity.

Example indexing a projection with source version:

```http
PUT orders-read-v1/_doc/ORD-2026-00125?version=17&version_type=external
{
  "order_id": "ORD-2026-00125",
  "status": "PAID",
  "total_amount": 850000,
  "source_version": 17
}
```

If version 16 arrives afterward, Elasticsearch returns a version conflict instead of overwriting version 17. The consumer must distinguish conflicts caused by stale events (which can be ignored after verification) from conflicts caused by two events sharing the same version with different payloads (which require alerting or contract investigation).

`external_gte` allows incoming versions greater than or equal to the stored version. Use it only when payloads for the same version are guaranteed to be identical or when pipeline semantics explicitly require rewriting the same version. Misusing it can cause data loss if an older payload with the same version overwrites a newer one.

### 10.1. What Must the Version Represent?

The version must increase monotonically for the same document/projection. If an order emits multiple events that all share the same `aggregate_version`, external versioning will treat them as the same revision. You can use:

- An aggregate state version incremented after each transaction that changes the projection.
- A source sequence or commit sequence if it aligns with the document scope.
- A dedicated projection sequence generated by the service that owns the read model.

Do not use topic-wide Kafka offsets as per-document versions if events from multiple aggregates are interleaved and do not share a single business order. Message keys and partitions provide relative per-aggregate ordering; a version guard provides additional protection during replays or multiple write paths.

## 11. Deletes, Tombstones, and Document Resurrection Risks

Data deletions must be explicitly represented in the event contract. If a consumer only handles creates/updates and ignores deletes, documents deleted at the source remain in Elasticsearch.

Example delete event:

```json
{
  "event_id": "e4c55c43-5c3b-42a9-bba1-11d2d3d6e789",
  "event_type": "OrderDeleted",
  "aggregate_id": "ORD-2026-00125",
  "aggregate_version": 18,
  "occurred_at": "2026-11-29T10:00:00Z",
  "payload": {
    "order_id": "ORD-2026-00125",
    "deleted": true
  }
}
```

Two common strategies exist:

1. **Hard delete:** Send the Delete API with an appropriate version/condition to remove the document from the index.
2. **Soft delete/tombstone projection:** Index a deleted-state document with the new version, then filter it out of normal queries or clean it up per policy.

If the document currently has source version 17 and the delete event carries version 18, external versioning can be used on the Delete API:

```http
DELETE orders-read-v1/_doc/ORD-2026-00125?version=18&version_type=external
```

The operation is accepted only when the source version is newer than the stored version. If custom routing was used when indexing the document, the exact same routing value must be passed when deleting.

Hard delete keeps search simple, but Elasticsearch retains version information for deleted documents only for the duration of `index.gc_deletes`. If an old upsert event is replayed after the delete tombstone retention expires, the document can be recreated if no other version guard exists. For long-term protection against resurrection, consider soft-delete/tombstones or a deletion ledger storing deleted versions at the source/consumer.

Do not permanently remove tombstones immediately after processing if the pipeline can still replay old events. Tombstone retention must exceed the possible replay/retention window, or the consumer must verify the latest deletion state from the source of truth.

### 11.1. Are Data Streams Suitable for Mutable Entities?

Data streams are designed primarily for append-only time-series data such as logs, metrics, and events. You cannot send updates/deletes directly to a data stream name as with a regular index; operations modifying documents must target the backing index. If you frequently update the same `_id` with last-write-wins semantics, Elastic recommends considering an index alias with a write index.

For order/customer/product projections that change frequently, a regular index or index alias is usually more suitable than a data stream. For audit events, clickstreams, or immutable event histories, a data stream is a more natural fit.

## 12. Bulk Indexing and Per-Item Error Handling

Projection consumers typically batch multiple events to reduce overhead. The Bulk API lets you send multiple operations in one request, but results are returned per item. The HTTP request can succeed while some items inside fail.

Example Bulk NDJSON with external versioning:

```http
POST _bulk
Content-Type: application/x-ndjson

{ "index": { "_index": "orders-read-v1", "_id": "ORD-2026-00125", "version": 17, "version_type": "external" } }
{ "order_id": "ORD-2026-00125", "status": "PAID", "source_version": 17 }
{ "index": { "_index": "orders-read-v1", "_id": "ORD-2026-00126", "version": 9, "version_type": "external" } }
{ "order_id": "ORD-2026-00126", "status": "PENDING", "source_version": 9 }
```

The consumer must inspect the `errors` field and each item's result:

- `2xx`: The operation was accepted.
- `409 version_conflict_engine_exception`: May be a stale event or version contention; ignore only after verifying the stored version is newer.
- `429` or transient overload errors: Retry with exponential backoff and jitter.
- `400` mapping/parsing error: Usually a data or schema error; send to a dead-letter queue after recording sufficient context.
- `401/403`: Credential or privilege error; fix configuration rather than retrying continuously.
- `5xx`/network timeout: Outcome may be ambiguous; retries must be idempotent and guarded by versions.

Do not mark an entire batch as successful just because the HTTP status is `200`. Likewise, do not infinitely retry an item with a mapping error, as it can stall the consumer at the same offset.

## 13. Retries, Dead-Letter Queues, and Replay

A pipeline must distinguish between transient and permanent errors:

| Error Category | Examples | Handling Approach |
| --- | --- | --- |
| Transient | 429, node unavailable, network reset, timeout | Bounded retries with exponential backoff and jitter |
| Stale version conflict | Event version 15 arrives after version 17 | Verify current version then mark stale event as handled |
| Schema/data error | Wrong field type, missing required field, parse failure | Send to DLQ, save original event and error, fix projection/contract then replay |
| Authorization/config | 401/403, wrong alias, missing index | Stop or pause consumer, fix configuration, then resume |
| Permanent business error | Entity excluded by policy or invalid event | Route to quarantine/DLQ and have an owner decide resolution |

Dead-letter records should retain the event ID, aggregate ID, version, topic/partition/offset, timestamp, Elasticsearch error, retry count, and original payload in compliance with security policies. Controlled replay tooling is needed to avoid flooding production with large volumes of broken events without rate limits.

Offsets should only be committed after events have been successfully applied or placed into a durable, recoverable error state. If the offset is committed before writing to Elasticsearch and the consumer crashes, events can be lost from processing. If Elasticsearch is written before committing the offset, events may be redelivered; idempotency and versioning handle this case.

## 14. Eventual Consistency and Freshness Contracts

After a source transaction commits, the event must pass through the outbox/CDC, broker, consumer, Bulk API, and refresh cycle before search sees the new document. Therefore, a write API returning success does not mean the search index already reflects the change.

End-to-end latency may include:

`source commit → CDC capture → broker lag → consumer queue → bulk request → shard indexing → refresh → searchable`

Applications should publish a freshness contract. For example: "95% of changes appear in search within 5 seconds; 99.9% within 30 seconds." Numbers must be based on measurements and system SLOs.

### 14.1. When Is Read-After-Write Needed?

If a user flow updates data and immediately opens a search page, explicit handling may be required:

- Return the newly saved state from the source service in the write response.
- Display a "syncing" status based on an event/projection watermark.
- Wait for the consumer to process the specific event before reporting the projection as ready.
- For direct Elasticsearch write requests, an appropriate refresh policy such as `wait_for` can be used when visibility is truly needed, but do not enable immediate refresh for every operation as it impacts throughput.

Do not continuously poll Elasticsearch waiting for a document to appear without timeouts or backoff. If event-based projection confirmation is needed, provide an explicit acknowledgement/watermark mechanism.

### 14.2. Do Not Use Read Models to Enforce Immediate Invariants

An order may have just transitioned to `CANCELLED` in the database while the projection still shows `PAID` for a few seconds. If a business flow authorizes a refund or shipment based on that status, the service owning the order must read the authoritative state and check the version/transaction before acting.

Elasticsearch is suitable for finding candidates or displaying data. When making binding decisions, re-verify against the source of truth.

## 15. Rebuilding the Read Model When Mappings or Logic Change

When mappings, analyzers, document schemas, or business projections change, modifying the old index in place is not always possible. A common strategy is creating a new index version, backfilling data, and switching the alias after verification.

Blue/green projection workflow:

1. Create a new index `orders-read-v2` with the new mapping/settings/template.
2. Select a source snapshot/checkpoint and start backfilling data into v2.
3. Continue capturing events generated after the checkpoint.
4. Apply events to v2 using versioning so stale snapshots do not overwrite newer data.
5. Verify document counts, versions, aggregates, and business queries.
6. Run shadow queries or compare results between v1 and v2.
7. Switch the read alias to v2 using an atomic aliases operation.
8. If there is a write alias, update the write target according to the sync plan.
9. Monitor errors and latency after cutover; keep v1 for the approved rollback window.
10. Delete the old index after the rollback window expires and checks are complete.

Example switching the read alias:

```http
POST _aliases?must_exist=true
{
  "actions": [
    { "remove": { "index": "orders-read-v1", "alias": "orders-read" } },
    { "add": { "index": "orders-read-v2", "alias": "orders-read" } }
  ]
}
```

Aliases allow changing the target index while applications continue using a stable name. The Reindex API can copy documents from an index/alias/data stream to a destination, but does not automatically copy settings or mappings from the source; the destination must be prepared beforehand. If backfilling from a database instead of `_reindex`, record a checkpoint and replay CDC so changes are not lost while loading data.

### 15.1. Avoiding Gaps Between Backfill and CDC

Do not "copy the entire database first and then turn on CDC" if the database still receives writes during that interval. Changes occurring in the gap will neither be in the snapshot nor in the stream if the offset starts too late.

Use a clear snapshot/log position boundary. If no tool guarantees seamless snapshot and CDC continuity, pause writes briefly under an approved procedure, or use watermarks/overlaps with version guards and reconciliation to prove no changes were lost.

## 16. Reconciliation: Detecting and Fixing Drift

An event pipeline may report success yet still have drift due to mapping bugs, skipped events, un-replayed DLQ items, or source records that failed to emit events. Reconciliation is the process of comparing the read model against the source of truth to detect and repair those discrepancies.

Strategies:

- **Count comparison:** Compare record counts by tenant, date, or status; useful for detecting large gaps but does not prove content correctness.
- **Watermark comparison:** Compare the highest applied source version/sequence against the source.
- **Sample verification:** Select randomly or by ID groups, read from both source and Elasticsearch, and compare key fields.
- **Aggregate comparison:** Compare total amounts, order counts, status counts, or per-partition checksums.
- **Full scan/rebuild:** Reconstruct projections from the source when widespread drift is detected.

Do not rely solely on comparing `updated_at`, as clock skew, precision, and late-arriving events can prevent timestamps from reflecting exact order. Use versions/sequences if the source provides them.

Reconciliation must be rate-limited to avoid overloading the source database or Elasticsearch. It can run per tenant/date partition, apply rate limits, and record checked, mismatched, repaired, and unresolved counts.

## 17. Schema Evolution and Event Compatibility

Events and projections outlive a single deployment. Producers and consumers may be upgraded at different times; therefore, event contracts require a compatibility policy.

Common principles:

- Adding optional fields with clear defaults is generally more compatible than changing types or removing fields.
- Do not change the semantics of an existing field while keeping the same schema version.
- Consumers must ignore unknown fields if the contract allows extensibility.
- For major structural changes, increment the schema version and provide transformation mappers.
- Retain old events long enough for replay or archive them per audit policy.
- Elasticsearch mappings must be compatible with both old and new data during rolling deploys.
- If a field changes from `long` to `keyword`, create a new index and rebuild rather than attempting to alter the type directly on a field that already holds data.

With multiple consumers, a schema registry or contract tests help catch incompatible changes before publishing. Producers should not assume all consumers deploy simultaneously.

## 18. Handling Data from Multiple Sources

A projection may combine order, customer, product, and payment data. Each domain has its own source of truth. When a customer changes their name, multiple projections may need updating; when a product changes price, historical orders may still need to preserve the price at the time of purchase.

Before synchronizing, determine:

- Which service owns each field.
- Which fields are historical snapshots and which are current values.
- Which events trigger projection updates.
- Whether to join data in the consumer or query across multiple read models.
- Whether a projection retains stale values or marks itself stale if one source is temporarily unavailable.
- Whether separate versions/checkpoints are needed per source.

Do not overwrite an entire document with a payload from one source if that payload only contains a subset of fields. You can have the projection consumer re-read consolidated state from the source services, or apply controlled patches according to field ownership. Avoid letting an old customer event overwrite a newer order status.

## 19. Monitoring for Data Synchronization

Monitor both the pipeline and read model quality. A consumer with zero errors that lags by 20 minutes can still violate the freshness SLO.

| Metric | Meaning | Alert When |
| --- | --- | --- |
| CDC capture lag | Delay from source commit to when the connector emits the event | Continuously rising or exceeding freshness threshold |
| Broker consumer lag | Gap between latest offset and processed offset | Fails to decrease after load returns to normal |
| Event age | Age of the event when the consumer begins processing | p95/p99 exceeds freshness SLO |
| Bulk latency | Time to write batches to Elasticsearch | Sustained increase or timeouts |
| Item failure rate | Percentage of bulk items failing | Spikes due to mapping, permissions, or overload |
| Version conflict rate | Percentage of events rejected due to version | Unusual spikes or same-version conflicts |
| DLQ size/age | Un-replayed failed events | Growing or oldest event exceeds handling SLA |
| Projection freshness | Latest applied timestamp/version | Lags behind source past limit |
| Reconciliation mismatch | Number of mismatched records or aggregates | Increases per partition/tenant |
| Document count drift | Difference in document count between source and read model | Continuously growing or exceeding tolerance |

Include `event_id`, `aggregate_id`, `aggregate_version`, topic/partition/offset, projection index, and consumer instance in logs/traces. Do not log full payloads containing sensitive data unless necessary.

## 20. Security and Privacy When Building Read Models

Read models often contain copies of data from multiple systems. Read access to Elasticsearch can therefore expose more data than a specific screen or API requires.

- Index only the fields needed for queries.
- Use role/index privileges, document-level security, or application-level tenant filters according to the designed security model.
- Do not treat client-supplied filters as a security boundary; tenant scope must be enforced server-side.
- Protect event brokers, outbox tables, CDC connectors, and DLQs because they may contain sensitive payloads.
- Use TLS, a secret manager, and dedicated service accounts per consumer.
- Establish a process to delete/anonymize personal data across all relevant projections when the source issues a valid deletion command.
- Set retention policies for outbox tables, event brokers, DLQs, and indexes that comply with legal obligations.
- Record audit logs for administrative operations and sensitive data access.

If source data is deleted for legal requirements or retention policies, propagate the deletion to all related read models and replicas. An old Elasticsearch snapshot or event archive still storing payloads may contain deleted data; retention and deletion policies must cover all those layers as well.

## 21. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Writing to DB and Elasticsearch directly without an outbox | One side commits while the other fails | Transactional outbox or checkpointed CDC |
| Using Elasticsearch to validate business transactions | Decisions based on lagging or incomplete projections | Route commands through the service owning the source of truth |
| No stable document ID | Retries create duplicate documents | Use source primary key / aggregate ID |
| No version guard | Old events overwrite newer state | External versioning or appropriate OCC |
| Using timestamps as the sole version | Clock skew and precision cause ordering errors | Source sequence / aggregate version |
| Ignoring delete events | Deleted documents remain forever | Tombstone/delete propagation and reconciliation |
| Committing broker offsets before writing to ES | Crashes can lose events from the consumer | Commit after applying or durably persisting errors |
| Infinite retries on mapping errors | One poison event stalls the partition | DLQ, contract fix, and controlled replay |
| Rebuilding without a CDC checkpoint | Changes lost during backfill | Snapshot/log position and versioned replay |
| Using data streams for continuously updated entities | Complex updates/deletes via backing indices | Regular index or write alias for mutable entities |
| Comparing document counts only | Misses field or content errors | Version, sample, aggregate, and checksum reconciliation |
| Editing documents directly in ES | Projection drifts from source and gets overwritten on next sync | Fix at source of truth and emit events |

## 22. Lab: Building an Order Read Model

This lab illustrates an order synchronization flow from a database to Elasticsearch. You can use PostgreSQL, a simple worker, or Kafka/Debezium depending on your environment.

### Step 1: Define the Source of Truth

Create an `orders` table with `order_id`, `status`, `total_amount`, `updated_at`, and `version`. Only the Order Service is authorized to modify business fields on an order.

### Step 2: Create the Outbox

Create an `outbox_event` table following the schema above. Every transaction modifying an order increments `version` and inserts an event in the same transaction.

### Step 3: Create the Read Model Index

```http
PUT orders-read-v1
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_amount": { "type": "long" },
      "updated_at": { "type": "date" },
      "source_version": { "type": "long" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

### Step 4: Apply a Versioned Event

```http
PUT orders-read-v1/_doc/ORD-1001?version=4&version_type=external
{
  "order_id": "ORD-1001",
  "tenant_id": "shop-42",
  "status": "PAID",
  "total_amount": 850000,
  "updated_at": "2026-11-29T09:02:15Z",
  "source_version": 4,
  "deleted": false
}
```

### Step 5: Resend an Old Event

Try sending the same document with `version=3`. Elasticsearch must reject it because version 3 is lower than version 4. The consumer must record this as a stale event after confirming the current state.

### Step 6: Send a Duplicate Event

Resend event version 4 with `version_type=external`. The request will conflict because the version must be strictly greater than the current version. Verify that the consumer does not treat this stale conflict as an error requiring infinite retries.

### Step 7: Test Deletions

Emit an `OrderDeleted` event at version 5. Test either a versioned hard delete or indexing a version 5 tombstone. Afterward, replay the version 4 upsert event and confirm the document does not revert to its old state.

### Step 8: Check Freshness

Record timestamps for source commit, event publish, consumer start, bulk completion, and when the document becomes searchable. Calculate p50/p95/p99 end-to-end lag and compare against the freshness SLO.

### Step 9: Rebuild v2

Create `orders-read-v2`, backfill source state at a checkpoint, replay CDC newer than the checkpoint, and verify counts/versions and sample queries.

### Step 10: Alias Cutover

Create an `orders-read` alias pointing to v1, run tests against v2, and swap the alias using an atomic `_aliases` action. Confirm applications do not need to change index names and rollback remains possible within the agreed window.

## 23. Troubleshooting

### Elasticsearch Has Stale Documents Even Though the Database Updated

Check CDC lag, consumer lag, DLQ, bulk item errors, and refresh visibility. Look up the event by aggregate ID/version. If the new event was processed but the projection remains stale, inspect mappings, routing, target index, and version conflicts.

### Documents Regress to an Older State

Check whether consumers process the same aggregate in parallel, whether events carry a monotonic aggregate version, and whether Bulk actions include external versions. Verify the version generator; do not use unreliable timestamps.

### Deleted Documents Reappear

Check delete events, tombstone retention, DLQ/replays, and whether other consumers are still sending upserts. If a hard-delete tombstone has exceeded `index.gc_deletes`, check a deletion ledger or source state before accepting old upserts.

### Document Counts Differ Between Source and Elasticsearch

Group by tenant/time/status, compare source versions and watermarks, and check for events routed to the DLQ or dropped by filters. Count differences are not always bugs if the projection intentionally filters records; verify against the exact projection contract.

### Bulk API Returns HTTP 200 but Some Documents Failed

Inspect `errors` and each entry in `items`. Retry only items with transient errors; send mapping or data errors to the DLQ. Do not retry the whole batch if some items already succeeded without idempotency/version guards.

### Rebuild v2 Is Missing Recent Updates

Check the snapshot/log checkpoint, consumer offsets, CDC start time, and overlap window. Use version guards to handle overlapping events, run reconciliation before cutover, and do not delete v1 until v2 is verified.

## 24. Production Checklist

- [ ] Identify the source of truth and owner of each business field.
- [ ] Separate the command/write path from the query/read path.
- [ ] Design documents for queries, using a stable `_id` and intentional mappings.
- [ ] Choose polling, outbox, CDC, or event sourcing based on freshness and operational capabilities.
- [ ] If using an outbox, write domain changes and events in the same transaction.
- [ ] Events include event ID, aggregate ID, version/sequence, schema version, and timestamp.
- [ ] Partitions/keys preserve per-aggregate ordering when needed; consumers still enforce version guards.
- [ ] Handle duplicate events idempotently and do not assume end-to-end exactly-once delivery.
- [ ] Use external versioning/OCC to prevent old events from overwriting newer state.
- [ ] Have a delete/tombstone strategy preventing resurrection during replays.
- [ ] Inspect every bulk item; retry 429/network errors with backoff; route permanent errors to DLQ.
- [ ] Commit offsets only after applying or durably persisting errors.
- [ ] Have a gapless bootstrap snapshot + CDC checkpoint process.
- [ ] Define eventual consistency and freshness SLOs.
- [ ] Have reconciliation by version, sample, aggregate, or checksum.
- [ ] Rebuild new indexes and cut over aliases with a rollback plan.
- [ ] Monitor CDC lag, consumer lag, event age, bulk failures, DLQ, and mismatches.
- [ ] Protect tenant scope, payloads, secrets, and personal data deletion requirements.
- [ ] Never use Elasticsearch to enforce business invariants requiring immediate correctness.

## References

- [Elastic Docs: The Elasticsearch data store](https://www.elastic.co/docs/manage-data/data-store)
- [Elastic Docs: Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elastic Docs: Manage time-series data without data streams](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-without-data-streams)
- [Elastic API: Index a document and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic Docs: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic API: Delete a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic Docs: Aliases and zero-downtime reindexing](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic API: Reindex documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic Docs: Transform checkpoints](https://www.elastic.co/docs/explore-analyze/transforms/transform-checkpoints)
- [Debezium Docs: Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)

An Elasticsearch read model can be heavily optimized for search, yet official business state must still have a clear owner. By designing the pipeline around outbox/CDC, versioning, idempotency, delete propagation, replay, and reconciliation, teams can embrace eventual consistency while retaining control over correctness, recoverability, and data freshness.
