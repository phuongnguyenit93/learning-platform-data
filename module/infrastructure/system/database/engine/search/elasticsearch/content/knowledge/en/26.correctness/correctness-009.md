# Multi-Document Transaction Limits and Coordinating with Source Data

## Lesson Objectives

In the **Correctness** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch typically serves as a search and analytics system for document data. An application may need to update multiple documents at once: an order and its payment status, products and inventory, customer profiles and activity logs, or thousands of documents generated from a single event.

The critical point is that Elasticsearch guarantees operations at the individual document level via its own mechanisms, but does not provide multi-document ACID transactions like a relational database. A Bulk request can successfully write some documents while failing on others. Likewise, `_update_by_query`, `_delete_by_query`, and `_reindex` are not single all-or-nothing transactions with full rollback.

Therefore, the system must establish which data store is the source of truth, which data serves as a search projection, how changes are reliably propagated to Elasticsearch, and how to recover when a step partially fails.

After completing this lesson, you will be able to:

1. Distinguish document-level atomicity from multi-document transactions.
2. Explain why the Bulk API is not a transaction.
3. Inspect each item in a bulk response and retry selectively.
4. Use optimistic concurrency control with `_seq_no` and `_primary_term`.
5. Distinguish conflicts, retries, and external versioning.
6. Understand refresh visibility and read-after-write in search.
7. Identify the limits of update-by-query, delete-by-query, and reindex.
8. Design Elasticsearch as a read model/projection derived from source data.
9. Use transactional outbox or CDC to propagate changes reliably.
10. Handle duplicates, out-of-order events, retries, and dead-letter queues.
11. Choose denormalization or aggregate documents to reduce multi-document updates.
12. Use sagas, reconciliation, and rebuilds to restore consistency.
13. Integrate these workflows with Java/Spring Data Elasticsearch.

Examples use Elasticsearch REST APIs in Kibana Dev Tools. Operations that vary by cluster version should be verified against the documentation for your deployed version. Lab commands demonstrate operational behavior and do not replace transactions in the source-of-truth database.

## 1. Correctness in Search Systems

### 1.1. One Business Action Can Touch Multiple Documents

Suppose a user places an order. The business flow might need to:
- Create an order document.
- Decrement product inventory counts.
- Update total revenue.
- Record the payment.
- Update shipping status.
- Emit an event for a notification service.

If all this data lived in a relational database, the application could use a single transaction to check preconditions, update multiple tables, and commit or roll back together.

If those records are stored across multiple Elasticsearch documents, a sequence of index/update commands does not automatically form a transaction. The order document might be written while the inventory update fails. The system must recognize that partial state and apply a continuation or compensation strategy.

### 1.2. Document-Level Atomicity

Elasticsearch processes writes per individual document. A document is replaced or updated as a single logical unit. With the Update API, Elasticsearch reads the current version, applies the partial document or script, and indexes the new version.

However, operations on document A and document B are two independent operations. There is no encompassing transaction guaranteeing that:
- Both A and B commit together.
- If B fails, A rolls back automatically.
- Readers never observe a state with new A and old B.

If business logic requires invariants across multiple entities, enforce those invariants in a system with appropriate transactions or design a workflow with explicit state and compensation.

### 1.3. Bulk Is Not a Transaction

The Bulk API groups multiple operations into a single HTTP request to cut overhead and boost throughput. It does not provide all-or-nothing semantics.

Example of a three-item bulk request:
- Item 1 indexes successfully.
- Item 2 hits a mapping error.
- Item 3 update hits a version conflict.

The response can report `errors=true` while item 1 remains written. Elasticsearch does not automatically undo item 1 just because item 2 or item 3 failed.

```mermaid
flowchart TD
    A["Bulk request: 3 actions"] --> B["Action 1: index"]
    A --> C["Action 2: update"]
    A --> D["Action 3: delete"]
    B --> E["Success"]
    C --> F["Mapping error"]
    D --> G["Success"]
    E --> H["Partial success"]
    F --> H
    G --> H
```

Accordingly, callers must inspect responses at both the request level and the item level. Never look solely at HTTP status 200 and conclude the entire batch succeeded.

### 1.4. No Automatic Multi-Document Rollback

When part of a batch succeeds, common options include:
- Retry items that failed due to transient errors.
- Fix payloads or mappings and resend failed items.
- Record partial progress and continue the workflow.
- Run compensating actions if business rules require.
- Rebuild the projection from the authoritative source if state cannot be safely reconciled.

Never blindly resend the entire batch. Some operations may be non-idempotent—such as a script incrementing a counter by 1, where retrying increments it a second time.

## 2. Distinguishing Types of Guarantees

### 2.1. Atomicity, Consistency, Isolation, and Durability

ACID is the familiar set of database transaction properties:
- Atomicity: the entire transaction succeeds or no changes are committed.
- Consistency: the transaction preserves defined invariants.
- Isolation: concurrent transactions do not expose invalid intermediate states.
- Durability: committed changes are protected per the system's durability mechanism.

Elasticsearch does not offer ACID transactions spanning multiple documents or multiple indices. It offers other mechanisms to protect single-document operations, detect conflicts, and replicate data.

### 2.2. Guarantees Elasticsearch Provides

| Mechanism | Scope | Meaning |
|---|---|---|
| Document write | One document | Writes one document version as a unit |
| Optimistic concurrency control | One document | Detects whether a document changed since it was read |
| Bulk API | Multiple independent items | Batches requests; each item has its own result |
| Refresh | Index/search visibility | Makes changes visible to search |
| Replication/translog | Shard and cluster | Protects data per cluster configuration |
| Snapshot | Backup/recovery | Creates restorable backups |

Do not generalize single-row guarantees into multi-document transactions.

### 2.3. Business Invariants Need an Authoritative Owner

Consider the invariant: inventory stock must never go negative. If two concurrent requests read stock = 1 and each sells one unit, a design lacking transactions or concurrency guards can oversell inventory.

Elasticsearch can use OCC to protect a single inventory document from overwriting itself. Yet if the same business action must also update order, payment, and ledger documents, OCC on the inventory document does not form a transaction across all those documents.

Identify which system owns enforcing the invariant. For monetary transactions, inventory, or legal state, the source of truth is typically a transactional operational database; Elasticsearch receives projections afterward.

### 2.4. Eventual Consistency

Eventual consistency means that after the source of truth changes, dependent projections and readers converge on the new state once events are processed without unresolved errors.

During the sync window:
- The source database may have committed.
- Events may still sit in a queue.
- Elasticsearch may still return the older projection.
- Dashboards or search APIs may reflect update lag.

Applications must tolerate, surface, or mitigate this lag according to business requirements.

## 3. Bulk API and Handling Partial Failures

### 3.1. Bulk API Structure

The Bulk API uses NDJSON: each action metadata line is followed by a data line for actions that have a body (such as `index`, `create`, or `update`).

Example:

```http
POST /_bulk
{"index":{"_index":"orders-search","_id":"order-100"}}
{"order_id":"order-100","status":"created","total":1250000}
{"index":{"_index":"orders-search","_id":"order-101"}}
{"order_id":"order-101","status":"paid","total":890000}
```

Each action is independent. One item can succeed while another fails.

### 3.2. Reading the Response Properly

A bulk response includes:
- `errors`: indicates whether any item errored.
- `items`: results for each action in the exact order sent.
- Per-item `status` and `error` details.

Callers should:
1. Check for HTTP-level errors.
2. Read `errors`.
3. Iterate through `items[]`.
4. Correlate each result with the input item by index or correlation metadata.
5. Separate transient errors from permanent errors.
6. Retry only eligible items.
7. Log or store unprocessable items for investigation.

### 3.3. Transient vs. Permanent Errors

| Error category | Examples | Action |
|---|---|---|
| Transient | 429, shard unavailable, 502/503, or timeout | Backoff, jitter, bounded retry |
| Conflict | 409 version conflict | Re-read, compare versions, decide on retry |
| Data | Wrong field type, missing required field | Fix payload or mapping |
| Configuration | Missing index/pipeline/model | Fix configuration; do not retry endlessly |
| Authorization | 401/403 | Fix credentials/roles; do not retry blindly |
| Size | Document/request exceeds limit | Split batches or trim payloads |

A timeout never proves an operation was not written. When a client receives no response, the request may have been partially or completely processed. Retries must therefore be safe via stable IDs and idempotent semantics.

### 3.4. Do Not Retry the Whole Batch Unnecessarily

Suppose a batch has 500 items and only 7 hit 429 errors. Retrying all 500 items:
- Increases cluster load.
- May rewrite documents or re-run scripts multiple times.
- Increases latency for other batches.
- Makes final state harder to track if responses drop again.

Track state per item and retry selectively. For ambiguous timeouts, design idempotency so resending causes no corruption.

### 3.5. Bulk Does Not Provide Global Business Ordering

Actions inside a bulk request execute as independent operations. Do not rely on NDJSON line order as a substitute for transactions or business locking.

If multiple actions target the same document, understand concurrency/versioning semantics and avoid assuming one action is guaranteed to run before another.

### 3.6. Idempotent Indexing

Using a deterministic `_id` derived from a business key ensures repeated processing targets the same document:

```http
PUT /orders-search/_doc/order-100
{
  "order_id": "order-100",
  "status": "paid",
  "source_version": 12
}
```

Resending the same payload and ID replaces that document with identical logical content. This is usually the simplest way to make projection retries safe.

By contrast, an incrementing script:

```http
POST /metrics-search/_update/metric-1
{
  "script": {
    "source": "ctx._source.count += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

is not idempotent if re-executed for the same event. `count` increments twice. For counter projections, write absolute values from the source or store applied event/version markers to filter duplicates.

## 4. Optimistic Concurrency Control

### 4.1. The Lost Update Problem

Two workers read a document with `available = 10`. Worker A subtracts 3, worker B subtracts 4. If both overwrite the full document based on the stale read, one result overwrites the other.

This is a lost update.

### 4.2. `_seq_no` and `_primary_term`

Elasticsearch attaches a sequence number and primary term to shard write operations. On read, the response can return:
- `_seq_no`: sequence number of the read version.
- `_primary_term`: primary term of the shard at that time.

The client sends both values back on update so the write succeeds only if the document is still at that read version.

### 4.3. Reading a Document and Capturing Concurrency Tokens

```http
GET /orders-search/_doc/order-100
```

The response may contain metadata such as:

```json
{
  "_index": "orders-search",
  "_id": "order-100",
  "_version": 4,
  "_seq_no": 17,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "order_id": "order-100",
    "status": "created",
    "source_version": 10
  }
}
```

Numbers in this example are illustrative. Use the exact `_seq_no` and `_primary_term` from the actual response.

### 4.4. Conditional Update

Pass the captured tokens:

```http
POST /orders-search/_update/order-100?if_seq_no=17&if_primary_term=2
{
  "doc": {
    "status": "paid"
  }
}
```

If the document did not change since the read, the update can succeed. If another worker wrote first, the operation returns a version conflict (HTTP 409).

A conflict does not mean the cluster is broken. It indicates the client's assumption about the document version no longer holds.

### 4.5. Handling Conflicts

When receiving 409:
1. Re-read the latest document.
2. Check state and business version.
3. Verify whether the operation is still valid.
4. Recompute changes against the new data.
5. Send a new update with the new concurrency tokens.

Do not retry endlessly with the old token; that token is permanently stale.

### 4.6. `retry_on_conflict`

The Update API supports `retry_on_conflict` for certain concurrent updates. Elasticsearch can retry the update internally after re-reading the new version.

Example:

```http
POST /inventory-search/_update/product-42?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.available -= params.quantity",
    "params": {
      "quantity": 1
    }
  }
}
```

Be careful: the script re-executes on the newer version. This helps when transformations can be safely re-applied, but does not replace invariant validation. If `available` must not become negative, the script must check availability before deducting and handle insufficient stock.

### 4.7. OCC Is Not a Multi-Document Transaction

OCC prevents a single document from being overwritten based on a stale version. It does not lock or commit related documents together.

For instance, OCC can protect `inventory/product-42`, yet it does not ensure `orders/order-100` and `payments/payment-100` update in the same transaction.

## 5. External Versioning and Event Ordering

### 5.1. Why Can Events Arrive Out of Order?

Events can be emitted by multiple producers or travel through queues with retries. A version 12 event can reach Elasticsearch before version 11.

If a worker indexes blindly in arrival order, the older event can overwrite the newer projection.

### 5.2. Using Versions from the Source System

If the source database maintains a monotonically increasing revision per aggregate, pass that revision as the Elasticsearch document's external version.

Example writing version 10:

```http
PUT /orders-search/_doc/order-200?version=10&version_type=external
{
  "order_id": "order-200",
  "status": "created",
  "source_version": 10
}
```

Then writing version 12:

```http
PUT /orders-search/_doc/order-200?version=12&version_type=external
{
  "order_id": "order-200",
  "status": "paid",
  "source_version": 12
}
```

If version 11 arrives late:

```http
PUT /orders-search/_doc/order-200?version=11&version_type=external
{
  "order_id": "order-200",
  "status": "processing",
  "source_version": 11
}
```

Elasticsearch rejects the older version because 11 is not greater than the current version 12. Stale events cannot overwrite newer projections.

### 5.3. `external` vs. `external_gte`

- `external`: incoming version must be strictly greater than the stored version.
- `external_gte`: incoming version must be greater than or equal to the stored version.

`external_gte` can help when retrying the same revision, but differing payloads under the same version make the outcome order-dependent. Use it only when the source guarantees one version always represents identical content.

### 5.4. Business Version vs. `_version`

`source_version` inside `_source` is a business field managed by the application. `_version` is Elasticsearch's version metadata.

Keep them distinct:
- Source version orders events and syncs projections.
- Elasticsearch version enforces Elasticsearch write/concurrency mechanics.
- `_seq_no` and `_primary_term` are shard-level OCC tokens.

Choose a clear convention and document it in your event contract.

### 5.5. Versions Must Increase Per Aggregate

When using external versioning, revisions should increment per updated document/aggregate. A global system sequence can work as long as it remains strictly monotonic for every update to a given document.

Do not use millisecond timestamps as versions if multiple updates can occur within the same millisecond or if producer clocks drift.

## 6. Refresh and Read-After-Write Behavior

### 6.1. Write Acknowledgement Does Not Mean Immediate Search Visibility

An index request acknowledged by Elasticsearch does not mean the Search API immediately sees the new document. Search reads data that has been refreshed into searchable segments.

Thus there are two separate concepts:
- Write acknowledgement: the write is confirmed per cluster replication/durability rules.
- Search visibility: changes appear in search results after a refresh.

A request can write successfully while an immediate `_search` query does not yet find the document.

### 6.2. GET by ID vs. Search

GET by `_id` is real-time by default and can observe new changes before refresh. Search queries depend on refresh to see documents.

Example:

```http
GET /orders-search/_doc/order-100

GET /orders-search/_search
{
  "query": {
    "term": {
      "order_id": "order-100"
    }
  }
}
```

These two requests can temporarily return different results right after a write.

### 6.3. `refresh=wait_for`

When search must see changes before the request finishes, use:

```http
PUT /orders-search/_doc/order-103?refresh=wait_for
{
  "order_id": "order-103",
  "status": "created"
}
```

`wait_for` waits for the next refresh to make changes searchable. It does not create a transaction, lock other documents, or guarantee external systems outside Elasticsearch have updated.

### 6.4. `refresh=true`

`refresh=true` forces an immediate refresh after the operation. Overuse adds overhead and hurts indexing throughput.

For large bulk ingestions, rely on the index's scheduled refresh or apply `wait_for` selectively for flows requiring read-after-write.

### 6.5. Refresh Is Not a Transaction Commit

Refresh controls only search visibility. It does NOT:
- Turn multiple documents into a transaction.
- Roll back written operations.
- Wait for a source database commit.
- Guarantee queued events have been processed.
- Replace replication, translog, or snapshots.

Never treat `refresh=wait_for` as a fix for dual-write consistency.

## 7. Multi-Document APIs Without Atomicity

### 7.1. `_update_by_query`

`_update_by_query` finds matching documents and updates them in batches. During execution:
- Some documents may already be updated.
- Other documents may fail.
- Documents may change after the search snapshot was taken.
- Version conflicts may occur.
- The task may be cancelled or time out.

There is no global rollback if part of the update fails.

Example:

```http
POST /orders-search/_update_by_query?conflicts=proceed&wait_for_completion=false
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "expired"
    }
  }
}
```

With `wait_for_completion=false`, the response returns a task ID for monitoring. `conflicts=proceed` continues past version conflicts, but does not treat conflicted documents as succeeded.

### 7.2. Monitoring Tasks

```http
GET /_tasks/<task_id>
```

Inspect:
- `completed`.
- `total`.
- `updated`.
- `version_conflicts`.
- `failures`.
- `batches`.

If the task finishes with `failures` or `version_conflicts`, evaluate un-updated documents and plan follow-up remediation.

### 7.3. `_delete_by_query`

Delete By Query also finds documents and deletes them in batches. If some deletions succeed and others fail, there is no automatic rollback restoring deleted documents.

Before running:
- Verify the query with `_search` using the same filter.
- Estimate affected document counts.
- Double-check index, tenant, and time range.
- Ensure a snapshot or recovery source exists for important data.
- Test on a small subset first.

### 7.4. `_reindex`

Reindex copies documents from a source index to a destination index. It does not create an atomic transaction between the two indices.

If reindex fails midway:
- The destination may already hold partial data.
- The source retains original data.
- Some documents may hit conflicts or mapping errors.
- New updates occurring during reindex must be synced separately.

For safe traffic migrations, create the new index, backfill and verify, replay concurrent changes, then switch the alias. While an alias swap is an atomic metadata operation for the alias, it does not make the preceding reindex a transaction.

### 7.5. Tasks and Cancellation

Long-running operations can run asynchronously and be tracked via the Tasks API. Cancelling a task only halts remaining work; it does not roll back documents already processed.

Always inspect final counts and reconcile after a task completes or is cancelled.

## 8. Choosing Data Models to Reduce Multi-Document Updates

### 8.1. Denormalize for Query Patterns

Elasticsearch is commonly modeled so documents contain all data needed to answer queries. For example, an order search document might include:
- Order ID.
- Customer ID and display name.
- Product list and quantities.
- Total amount.
- Order status.
- Timestamp.
- Source version.

When product details change, multiple order documents may need updating if product names are denormalized into every order. This is the classic trade-off between query speed and synchronization cost.

### 8.2. Single Aggregate Document

When data is tightly coupled and bounded in size, storing an aggregate in a single document reduces the need for multi-document transactions.

Example order document containing order lines:

```json
{
  "order_id": "order-100",
  "status": "paid",
  "items": [
    {
      "product_id": "product-42",
      "name": "Keyboard",
      "quantity": 2,
      "unit_price": 450000
    },
    {
      "product_id": "product-73",
      "name": "Mouse",
      "quantity": 1,
      "unit_price": 250000
    }
  ],
  "total": 1150000,
  "source_version": 12
}
```

Updating an order's status and line items within the same document can be done as a single document operation. That does not mean product inventory or payment ledgers commit alongside it automatically.

### 8.3. Nested Fields

`nested` mappings allow querying child objects within a document while preserving per-element correlation. They do not create separate transactions for individual nested objects.

When updating one nested item, Elasticsearch still reindexes the parent document as a single logical unit. This works well when child collections are bounded and typically read with the aggregate.

### 8.4. Parent-Child Is Not a Transaction

`join` fields and parent-child relationships model parent and child documents in the same index, but provide no multi-document transactions. Child updates and parent updates remain separate operations.

Parent-child also imposes routing requirements and query overhead. Use it only when relationships and workloads truly justify it.

### 8.5. When to Split Documents

Split into independent documents when:
- Child data is very large or grows unboundedly.
- Each item has an independent lifecycle.
- Items must be queried independently.
- One item updates frequently and rewriting a huge aggregate is undesirable.
- Data is owned by a different bounded context.

When splitting, accept that projections may update at different times and require events, versions, and reconciliation.

## 9. Source of Truth and Elasticsearch Projections

### 9.1. Identify the Source of Truth

In most architectures, a relational database or domain service is the source of truth. Elasticsearch acts as a read model built for search, filtering, aggregations, and display.

Example:
- Database manages orders, payments, and inventory.
- Outbox/CDC emits committed changes.
- Workers build order search documents in Elasticsearch.
- Search APIs read from Elasticsearch.
- Critical business commands still validate against the source database.

If Elasticsearch loses an index, the projection can be rebuilt from the authoritative source.

### 9.2. Why Arbitrary Dual-Writes Are Risky

A tempting but fragile pattern:

1. Write the order to the database.
2. Write the order to Elasticsearch.
3. Return success.

If step 1 commits and step 2 fails, the two systems drift out of sync. If reversed, Elasticsearch might commit while the database rolls back. Putting two calls inside the same Java method does not create a distributed transaction across two stores.

### 9.3. Transactional Outbox

The transactional outbox closes the gap between database commit and event publishing:
1. Within a single database transaction, update domain tables.
2. In the same transaction, insert an outbox record.
3. Commit the database transaction.
4. A publisher reads the outbox and sends the event to a message broker.
5. A consumer receives the event and updates Elasticsearch.
6. Mark events published/processed with retry support.

```mermaid
flowchart TD
    A["Business command"] --> B["Database transaction"]
    B --> C["Update domain tables"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Projection consumer"]
    H --> I["Elasticsearch document"]
    H --> J["Retry / dead-letter"]
```

Domain updates and outbox records commit atomically in the database. Elasticsearch updates asynchronously afterward. This provides recoverable eventual consistency, not a distributed transaction.

### 9.4. CDC

Change Data Capture reads the database transaction log to emit changes. CDC removes the need for manual outbox polling, yet consumers still must:
- Handle duplicates.
- Preserve per-key/per-aggregate ordering where required.
- Retry on Elasticsearch failures.
- Persist offsets/checkpoints.
- Reconcile drifted projections.

CDC does not turn Elasticsearch into the source of truth.

### 9.5. Event Contracts

Events should carry enough information for consumers to build projections without guessing:
- `event_id`: unique identifier of the event.
- `aggregate_id`: entity/aggregate identifier.
- `aggregate_version`: monotonically increasing version per aggregate.
- `event_type`: type of change.
- `occurred_at`: business timestamp.
- Payload or fields needed to build the projection.
- Schema/event version.

If events carry only deltas, consumers must enforce strict ordering and avoid applying the same delta twice. If events carry full state snapshots, consumers can index documents by version much more idempotently.

### 9.6. Rebuildable Projections

Projections should be rebuildable from the authoritative source or a complete event log. This enables:
- Updating mappings.
- Adding searchable fields.
- Changing analyzers.
- Adjusting denormalization.
- Recovering deleted or logically corrupted indices.
- Reconciling after a period of consumer errors.

Never keep the sole copy of critical business data exclusively in Elasticsearch when the domain requires multi-entity transactions.

## 10. Idempotency, Duplicates, and Event Ordering

### 10.1. At-Least-Once Delivery

Queues and outbox publishers typically favor at-least-once delivery: events can be redelivered if the publisher misses an acknowledgement or a consumer crashes after processing but before committing its offset/ack.

Consumers must treat duplicates as normal operating conditions.

### 10.2. Idempotent Projections

An idempotent projection handler can process the same event repeatedly without corrupting state.

Common practices:
- Use `aggregate_id` as Elasticsearch `_id`.
- Write full state from snapshot events.
- Store `source_version`.
- Reject events with older versions.
- Keep `event_id` for tracing and deduplication when needed.
- Avoid delta add/subtract scripts without event deduplication.

### 10.3. Snapshot Events vs. Delta Events

Snapshot event:

```json
{
  "event_id": "evt-10012",
  "aggregate_id": "order-100",
  "aggregate_version": 12,
  "event_type": "OrderUpdated",
  "payload": {
    "status": "paid",
    "total": 1150000
  }
}
```

The consumer can reconstruct the current order document directly from the full payload.

Delta event:

```json
{
  "event_id": "evt-10013",
  "aggregate_id": "inventory-product-42",
  "aggregate_version": 8,
  "event_type": "StockReserved",
  "payload": {
    "quantity_delta": -2
  }
}
```

Deltas require strict ordering and exact deduplication. If applied twice, inventory gets deducted twice.

### 10.4. Ordering by Aggregate

You can partition the message broker by `aggregate_id` so events for the same aggregate arrive sequentially within a partition. Even then, consumers should verify `aggregate_version` because replays, retries, or parallel threads can still cause unexpected ordering.

### 10.5. Writing External Versions to Elasticsearch

For snapshot events, use `aggregate_version` as the external version:

```http
PUT /orders-search/_doc/order-100?version=12&version_type=external
{
  "order_id": "order-100",
  "status": "paid",
  "total": 1150000,
  "source_version": 12,
  "last_event_id": "evt-10012"
}
```

If version 11 arrives after version 12, Elasticsearch rejects the stale write. The consumer should classify the version conflict as a stale/duplicate event or investigate if anomalous—never blindly treat every 409 as a fatal system crash.

### 10.6. Delete Events and Tombstones

When the source deletes an entity, the delete event must carry the aggregate ID and version. If you simply delete by ID without retaining version history, a late-arriving old update event can resurrect the deleted document.

You can store a tombstone document in the projection or maintain a deletion/version registry to reject stale events. When using Elasticsearch's Delete API, note that internal version metadata for deleted documents has bounded retention; do not rely on internal delete tombstones as a permanent history store.

## 11. Sagas and Compensating Actions

### 11.1. When Workflows Span Multiple Systems

An order placement workflow might involve:
1. Creating the order.
2. Reserving inventory.
3. Authorizing payment.
4. Confirming the order.
5. Emitting an event to update Elasticsearch.

If payment authorization fails after inventory was reserved, the workflow requires a compensating action such as releasing inventory. This is a saga: a sequence of local transactions paired with compensating actions.

### 11.2. Elasticsearch Is Usually a Downstream Projection

In this flow, Elasticsearch receives events once business state is decided. If the search consumer fails, retrying or rebuilding the projection makes far more sense than rolling back payment or inventory merely because the search index lagged.

Do not rely on an Elasticsearch projection to enforce critical financial invariants when the source database owns the transaction.

### 11.3. Compensating Actions Are Not Physical Rollbacks

A compensation is a corresponding reverse business action, such as:
- Reserve stock → release stock.
- Authorize payment → void authorization.
- Create shipment → cancel shipment if carrier allows.

Compensations themselves can fail or only partially undo prior effects. Sagas need explicit state tracking, retries, timeouts, and manual intervention paths when automatic recovery fails.

### 11.4. Workflow State

Persist saga/workflow state in the orchestrating system:
- `PENDING`.
- `INVENTORY_RESERVED`.
- `PAYMENT_AUTHORIZED`.
- `COMPLETED`.
- `COMPENSATING`.
- `FAILED_REQUIRES_ACTION`.

Elasticsearch can index these states for search and observability, but the authoritative state machine should reside in the system owning the workflow.

## 12. Reconciliation and Projection Rebuilds

### 12.1. Why Reconciliation Is Needed

Even with outbox or CDC, drift can still occur from:
- Consumer bugs.
- Event schema incompatibilities.
- Mapping conflicts.
- Unprocessed dead-letter messages.
- Event ordering errors.
- Accidental manual deletion of projections.
- Missed updates during index migrations.

Reconciliation compares the source of truth against projections to detect discrepancies.

### 12.2. Reconciling by Version and Hash

You can store in Elasticsearch:
- `source_version`.
- `source_updated_at`.
- `projection_hash`.
- `last_event_id`.

A reconciliation job reads source records and compares versions/hashes against projections. On mismatch:
- Rebuild the document from current source state.
- Enqueue the ID into a repair queue.
- Log audit outcomes.
- Track repaired counts and remaining errors.

You do not have to compare entire payloads on every cycle; partitioning, watermarks, or hashes keep overhead manageable.

### 12.3. Full Rebuilds

When projection schemas change significantly:
1. Create a new index generation with the new mapping.
2. Capture a snapshot/watermark of the source or event log.
3. Read source data and build the new projection.
4. Replay events emitted after the watermark.
5. Reconcile counts, versions, and hashes.
6. Switch the read alias to the new index.
7. Retain the old index during a rollback window.
8. Clean up the old index once cutover stabilizes.

```mermaid
flowchart TD
    A["Source of truth + event log"] --> B["Build index-v2"]
    B --> C["Replay events after watermark"]
    C --> D["Reconcile count/version/hash"]
    D --> E["Atomic alias switch"]
    E --> F["Read traffic uses v2"]
    E --> G["Keep v1 for rollback"]
```

An alias switch changes the read target in a single metadata operation. It does not synchronize writes automatically; live events must also feed the new generation being built until cutover finishes.

### 12.4. Backfills and Live Updates

When backfilling alongside live event processing, prevent stale backfill snapshots from overwriting newer live updates. Use source versions or watermarks to decide which version wins.

One approach:
- Backfill writes snapshots with their current version.
- Consumers replay events with higher versions.
- External versioning rejects older events.
- Run reconciliation after replay.

Never rely on request arrival order at Elasticsearch to decide which record is newer.

## 13. Testing Correctness

### 13.1. Testing Across Layers

Verify:
- Domain transactions in the source database.
- Outbox events created atomically in the same transaction.
- Publisher retries do not drop events.
- Consumers tolerate duplicates.
- Stale events do not overwrite newer events.
- Bulk partial failures are classified properly.
- Mapping conflicts are routed for handling.
- Search visibility meets SLA requirements.
- Reconciliation repairs drifted projections.

### 13.2. Fault Injection

Deliberately simulate:
- Elasticsearch unavailable after database commit.
- A bulk response with one failed item.
- Consumer crashing after indexing but before acking.
- Duplicate events.
- Version 11 event arriving after version 12.
- Incompatible new mapping against payload.
- Cancelled reindex task.
- Alias cutover while live events arrive.

Testing recovery paths matters more than testing only the happy path.

### 13.3. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Outbox backlog | Events waiting to be published |
| Consumer lag | Delay in processing events |
| Projection lag | Time difference between source and Elasticsearch |
| Bulk item failure rate | Share of failed items inside bulk requests |
| Version conflict count | Number of updates hitting conflicts |
| Retry count | Number of retries executed |
| Dead-letter count | Events that could not be processed automatically |
| Reconciliation mismatch | Projections with wrong version or hash |
| Reindex task failures | Failed documents or tasks during migration |

### 13.4. Correlation and Auditing

Every operation should carry a correlation ID, event ID, aggregate ID, source version, and Elasticsearch document ID. This lets you trace a single change from command to database transaction, outbox, broker, consumer, and projection.

Avoid logging sensitive payloads unnecessarily; log enough trace metadata for investigation.

## 14. Hands-On Lab: Bulk Partial Failure, OCC, and External Versioning

This lab uses Kibana Dev Tools Console. Create a dedicated index `correctness-orders-009`. If that name exists, choose another and apply it consistently across all requests. Do not delete indices holding other systems' data.

### 14.1. Create Index and Mapping

```http
PUT /correctness-orders-009
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total": { "type": "double" },
      "source_version": { "type": "long" },
      "last_event_id": { "type": "keyword" },
      "updated_at": { "type": "date" },
      "items": {
        "type": "nested",
        "properties": {
          "product_id": { "type": "keyword" },
          "quantity": { "type": "integer" },
          "unit_price": { "type": "double" }
        }
      }
    }
  }
}
```

Explicit mappings prevent numeric and date fields in the examples from depending on dynamic mapping.

### 14.2. T01 — Index a Document

```http
PUT /correctness-orders-009/_doc/order-100
{
  "order_id": "order-100",
  "customer_id": "customer-7",
  "status": "created",
  "total": 1150000,
  "source_version": 10,
  "last_event_id": "evt-10010",
  "updated_at": "2026-11-29T10:00:00Z",
  "items": [
    {
      "product_id": "product-42",
      "quantity": 2,
      "unit_price": 450000
    },
    {
      "product_id": "product-73",
      "quantity": 1,
      "unit_price": 250000
    }
  ]
}
```

Read the document:

```http
GET /correctness-orders-009/_doc/order-100
```

Record `_seq_no` and `_primary_term` from the response for use in T03.

### 14.3. T02 — Bulk with One Failing Item

```http
POST /correctness-orders-009/_bulk
{"index":{"_id":"order-101"}}
{"order_id":"order-101","customer_id":"customer-8","status":"paid","total":890000,"source_version":1}
{"index":{"_id":"order-102"}}
{"order_id":"order-102","customer_id":"customer-9","status":"paid","total":"not-a-number","source_version":1}
{"index":{"_id":"order-103"}}
{"order_id":"order-103","customer_id":"customer-10","status":"pending","total":320000,"source_version":1}
```

Expected:
- `order-101` is indexed.
- `order-102` fails because `total` cannot be parsed as a `double`.
- `order-103` is indexed.
- Bulk response has `errors=true`.

Inspect each entry in `items[]`; do not assume the whole batch rolls back.

### 14.4. T03 — Updating with OCC

Re-read the document to get the concurrency token:

```http
GET /correctness-orders-009/_doc/order-100
```

Suppose the current response shows `_seq_no: 17` and `_primary_term: 2`; send:

```http
POST /correctness-orders-009/_update/order-100?if_seq_no=17&if_primary_term=2
{
  "doc": {
    "status": "paid",
    "source_version": 11,
    "last_event_id": "evt-10011"
  }
}
```

Replace the placeholder numbers with the document's actual tokens. Once the update succeeds, resend the same request with the old tokens; Elasticsearch must return a version conflict because the document changed.

### 14.5. T04 — Reading Back and Observing Refresh

Read by ID:

```http
GET /correctness-orders-009/_doc/order-100
```

Then search:

```http
GET /correctness-orders-009/_search
{
  "query": {
    "term": {
      "order_id": "order-100"
    }
  }
}
```

Depending on refresh timing, search might not immediately see the new change. To wait for search visibility in the next lab operation, use `refresh=wait_for`:

```http
PUT /correctness-orders-009/_doc/order-104?refresh=wait_for
{
  "order_id": "order-104",
  "customer_id": "customer-11",
  "status": "created",
  "total": 500000,
  "source_version": 1
}
```

Searching after this request returns must find the new document. This is a visibility guarantee for that operation, not a multi-document transaction.

### 14.6. T05 — External Versioning and Out-of-Order Events

Write snapshot version 10:

```http
PUT /correctness-orders-009/_doc/order-200?version=10&version_type=external
{
  "order_id": "order-200",
  "status": "created",
  "source_version": 10,
  "last_event_id": "evt-20010"
}
```

Write version 12:

```http
PUT /correctness-orders-009/_doc/order-200?version=12&version_type=external
{
  "order_id": "order-200",
  "status": "paid",
  "source_version": 12,
  "last_event_id": "evt-20012"
}
```

Attempt to write late-arriving version 11:

```http
PUT /correctness-orders-009/_doc/order-200?version=11&version_type=external
{
  "order_id": "order-200",
  "status": "processing",
  "source_version": 11,
  "last_event_id": "evt-20011"
}
```

Expected: version 11 is rejected; the document stays at version 12. Read back with GET to confirm.

### 14.7. T06 — Update by Query Is a Multi-Document Operation

Run an asynchronous update over a small set:

```http
POST /correctness-orders-009/_update_by_query?conflicts=proceed&wait_for_completion=false
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.status = params.next_status",
    "params": {
      "next_status": "expired"
    }
  }
}
```

Capture the task ID from the response, then inspect:

```http
GET /_tasks/<task_id>
```

Observe `updated`, `version_conflicts`, and `failures`. If some documents did not update, handle the remainder separately; already changed documents do not roll back automatically.

### 14.8. T07 — Checking Source Version and Projection

```http
GET /correctness-orders-009/_search
{
  "size": 20,
  "sort": [
    { "order_id": "asc" }
  ],
  "_source": [
    "order_id",
    "status",
    "source_version",
    "last_event_id",
    "total"
  ]
}
```

Compare versions and event IDs against your lab's authoritative data. In real systems, consumers should log correlation/event IDs and run reconciliation jobs to fix drifted documents.

### 14.9. T08 — Checking Mappings

```http
GET /correctness-orders-009/_mapping
```

Confirm:
- `total` is `double`.
- `source_version` is `long`.
- `updated_at` is `date`.
- `items` is `nested`.
- Fields used for filtering/sorting have appropriate types.

### 14.10. Lab Results Table

| Test | Goal | Result to confirm |
|---|---|---|
| T01 | Index document | Has `_seq_no` and `_primary_term` |
| T02 | Bulk partial failure | Valid items succeed; invalid-mapping item fails |
| T03 | OCC | Stale token returns 409 |
| T04 | Refresh visibility | GET and search can differ temporarily; `wait_for` waits for refresh |
| T05 | External versioning | Older version does not overwrite newer version |
| T06 | Update by query | Task monitoring and partial results |
| T07 | Projection version | Reconcile source version/event ID |
| T08 | Mapping | Fields have explicit types |

## 15. Java / Spring Data Elasticsearch Integration

In Java, separate business command handlers from projection consumers. Command services update the source of truth and outbox inside a transaction. Consumers handle writing Elasticsearch projections.

### 15.1. Recommended Flow

- `OrderCommandService`: validates and executes the business transaction.
- `OrderRepository`: updates order/inventory/payment tables in the source database transaction.
- `OutboxRepository`: writes the outbox event in the same transaction.
- `OutboxPublisher`: forwards events to the broker.
- `OrderProjectionConsumer`: receives events and builds search documents.
- `ElasticsearchOrderRepository`: indexes documents with stable IDs and versions.
- `ProjectionReconciliationJob`: detects and repairs drift.

Never put a database write and an Elasticsearch write in one method and treat them as a single ACID transaction.

### 15.2. Event DTO

An event can contain:

```java
public record OrderUpdatedEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    String status,
    BigDecimal total
) {}
```

This is a simplified example. Production systems require schema versions, tenant/security metadata if applicable, and event compatibility rules.

### 15.3. Idempotent Consumer

Pseudo flow:

```java
void handle(OrderUpdatedEvent event) {
    OrderSearchDocument document =
        projectionMapper.fromSnapshot(event);

    elasticsearchClient.index(request -> request
        .index("orders-search")
        .id(event.orderId())
        .version(event.aggregateVersion())
        .versionType(VersionType.External)
        .document(document)
    );
}
```

This example uses full snapshots for the projection. If Elasticsearch reports a version conflict, the consumer must distinguish stale/duplicate events from anomalous version inconsistencies needing investigation.

Enum and builder names vary by Elasticsearch Java API Client version. This is directional pseudocode; verify compilation against your actual dependencies.

### 15.4. Outbox Inside the Source Transaction

Spring pseudo flow:

```java
@Transactional
public void markOrderPaid(String orderId) {
    Order order = orderRepository.findForUpdate(orderId);

    order.markPaid();
    orderRepository.save(order);

    outboxRepository.save(
        OrderUpdatedEvent.from(order)
    );
}
```

The domain update and outbox record commit or roll back together in the database transaction. The publisher sends the event post-commit. If the publisher succeeds in sending yet crashes before marking the outbox row published, the event can be redelivered; the consumer must be idempotent.

### 15.5. Bulk Indexing from Consumers

When processing multiple events, consumers can batch documents into a bulk request. Ensure you:
- Use deterministic IDs.
- Pass source versions.
- Inspect every bulk item.
- Retry transient errors.
- Route data errors to a dead-letter queue.
- ACK messages per broker semantics only after persisting appropriate processing status.

If a bulk request has both succeeded and failed items, do not ACK the whole batch as if everything succeeded unless failed item states have been durably saved for separate retry.

### 15.6. Required Integration Tests

- Rolling back the database transaction also rolls back the outbox record.
- Database commits while Elasticsearch is unavailable: events remain queued for retry.
- Publisher redelivering duplicates does not corrupt projections.
- Older events arriving after newer ones do not overwrite.
- Bulk partial failures are detected per item.
- OCC conflicts are handled per business rules.
- Search visibility meets SLAs after projection indexing.
- Reconciliation repairs missing or wrong-version documents.
- Reindex/rebuild does not lose events emitted while running.
- Saga compensation updates the source of truth and projections eventually converge.

## 16. Common Mistakes and Troubleshooting

| Symptom | Possible cause | Fix |
|---|---|---|
| Some documents missing after bulk | Bulk had partial failures | Inspect `errors` and each `items[]` |
| Retries double counters | Non-idempotent delta script | Use absolute snapshots or deduplicate events |
| Updates overwritten | Lost update due to non-OCC read/write | Use `_seq_no` and `_primary_term` |
| Frequent 409 conflicts | Multiple writers or stale tokens | Re-read, recompute, and cap retries |
| Old event overwrites newer state | Missing aggregate version check | Use external versioning or version guards |
| GET sees update but search does not | Refresh not yet run | Use `refresh=wait_for` only when truly required |
| Bulk returns HTTP 200 yet data is missing | Item-level errors | Inspect every item in the response |
| Update by query edits only a subset | Conflicts or task failures | Inspect task results and run controlled repairs |
| Reindex misses recent updates | Events arrived during migration | Capture/replay changelog before cutover |
| Database and Elasticsearch diverge | Dual-write without outbox/CDC | Use transactional outbox or CDC |
| Consumer processes duplicates | At-least-once delivery | Idempotent projections and event IDs |
| Deleted document resurrected by old event | Missing tombstone/version guard | Track deletion versions and reject stale events |
| Projection cannot be rebuilt | Elasticsearch holds the only copy of data | Establish source of truth and persist events/source durably |
| Stuck saga | Compensation failed or timed out | Monitor workflow state and provide manual recovery |
| Nested document grows too large | Unbounded aggregate | Split child documents and accept eventual consistency |

### Correctness Design Checklist

```text
[ ] Source of truth identified for every data type?
[ ] Business invariants protected in a system with proper transactions?
[ ] Bulk API not treated as an all-or-nothing transaction?
[ ] Callers check HTTP status, errors, and every bulk item?
[ ] Retries apply only to eligible errors and use backoff?
[ ] Retries do not re-trigger side effects?
[ ] Deterministic document IDs and event IDs in place?
[ ] Source/aggregate versions used to block stale events?
[ ] OCC used for updates based on read documents?
[ ] Refresh visibility distinguished from write acknowledgement?
[ ] No assumption that update-by-query/delete-by-query/reindex roll back fully?
[ ] Outbox or CDC used for database-to-Elasticsearch projections?
[ ] Consumers handle duplicates and event ordering?
[ ] Dead-letter queue and replay procedures exist?
[ ] Projections are rebuildable from the authoritative source?
[ ] Version/hash reconciliation in place?
[ ] Migrations use watermarks, replay, and alias cutover?
[ ] Metrics track lag, retries, conflicts, and partial failures?
```

## 17. Self-Check Questions

1. At what scope does Elasticsearch guarantee atomicity?
2. Why is the Bulk API not a multi-document transaction?
3. At which levels must a bulk response be inspected?
4. Why should you not blindly retry an entire batch?
5. When do lost updates happen?
6. What are `_seq_no` and `_primary_term` used for?
7. What does HTTP 409 mean in OCC?
8. How does `retry_on_conflict` differ from client-side re-read and recompute?
9. Does single-document OCC protect two documents simultaneously?
10. How does `external` differ from `external_gte`?
11. Why can a version 11 event arriving after version 12 cause bugs?
12. How does write acknowledgement differ from search visibility?
13. Does `refresh=wait_for` create a transaction?
14. Why can update-by-query leave partial results behind?
15. Does reindex automatically synchronize writes occurring while it runs?
16. When should data be denormalized into a single aggregate document?
17. How does the transactional outbox solve dual-write issues?
18. Why must consumers be idempotent?
19. When are sagas and compensations used?
20. How do reconciliation and full rebuilds restore projections?

**Suggested Answers:**

1. At the individual document operation level, not multi-document transactions.
2. Each item is processed independently and can succeed or fail on its own.
3. HTTP-level response, `errors` flag, and each element in `items[]`.
4. Because succeeded items may be rewritten or side effects applied twice.
5. Two writers read the same stale version and overwrite each other's results.
6. Verifying that a document has not changed since the client read it.
7. The concurrency token no longer matches the document's current version.
8. `retry_on_conflict` retries the update internally; client-side retry can re-read and reapply business rules.
9. No; OCC protects only the target document.
10. `external` requires a strictly greater version; `external_gte` allows greater than or equal.
11. Stale events can overwrite newer state without a version guard.
12. An acknowledged write does not guarantee search has already refreshed to see the change.
13. No; it only waits for a refresh for search visibility.
14. Because it executes in batches without an overarching rollback.
15. No; concurrent changes must be captured and replayed.
16. When the aggregate is bounded in size and typically read/updated together.
17. Domain updates and outbox events commit inside the same database transaction.
18. Because messages can be redelivered.
19. When a workflow spans multiple local transactions/systems requiring compensating actions.
20. They detect drifted projections and reconstruct them from the source of truth or event log.

## 18. Key Takeaways

**Elasticsearch processes writes at the document level; the Bulk API only batches operations and does not create multi-document transactions.** Inspect every bulk item, use deterministic IDs, and design idempotent retries. `_seq_no` and `_primary_term` detect lost updates on a single document; external versioning lets projections reject stale events. Refresh controls when search sees data, not transaction commits.

For business rules involving invariants across multiple entities, keep authoritative data and transactions in an appropriate database or domain service. Use transactional outbox or CDC to propagate changes to Elasticsearch, build consumers resilient to duplicates and out-of-order events, and monitor partial failures, dead-letter queues, and projection lag. Denormalize aggregates when size is bounded; use sagas for multi-system workflows; use reconciliation and rebuilds to restore projections to accurate state. In Java/Spring Data Elasticsearch, decouple command transactions from projection consumers and treat Elasticsearch as a rebuildable read model backed by the source of truth.
