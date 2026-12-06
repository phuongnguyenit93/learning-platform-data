# Building a Search Index or Read Model from the Primary Datastore

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — examines how Java applications access NoSQL storage models including document, key-value, wide-column, and graph; practices choosing drivers and designing reads/writes with MongoDB, Redis, Cassandra, and Neo4j while evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Change and Data Synchronization. This lesson guides building **search indexes** and **read models/projections** from a **primary datastore (source of truth)**: designing target data, taking initial snapshots, tracking changes via outbox/CDC, handling duplicate or out-of-order events, syncing deletions, verifying freshness, and recovering data when the pipeline fails.

A Java e-commerce application stores product data in MongoDB. Shoppers need full-text search by name, category filtering, and fast product listings; the application picks Elasticsearch/OpenSearch as the search index, Redis to cache details, Cassandra for tables serving another access pattern, and Neo4j to model product–category relationships. When a seller renames or unpublishes a product, how are these read copies updated **without turning MongoDB and every destination store into an operational nightmare of a distributed transaction**?

If Java executes sequentially:

```text
1. Write MongoDB -> succeeds.
2. Write Elasticsearch -> application crashes before calling.
3. Redis still returns old price/name; Neo4j still holds old relationships.
```

then "MongoDB write succeeded" does not mean all read systems are synced. Conversely, writing search first and MongoDB second can cause search to display products the source never committed. You must design **data contracts**, **recoverable change-emission mechanisms**, **idempotent consumers**, and **reconciliation**.

**Core principle:** A search index or read model is a **rebuildable projection** derived from the primary datastore, not the authority deciding business correctness. Distinguish **source commit**, **event recorded**, **projection written**, and **projection query-visible**. Eventual consistency is meaningful only when the system can **guarantee progress, detect drift, and recover**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source of truth**, **search index**, **materialized read model**, **cache**, and **event log** by responsibility and consistency.
2. Design a projection serving a concrete query, including document ID, tenant, access rights, version, schema, keys, and copyable fields.
3. Compare **dual write**, **transactional outbox**, **change data capture (CDC)**, polling, and periodic snapshots; pinpoint conditions preventing lost events.
4. Build a `source → event/CDC → consumer/indexer → search/read model` pipeline with checkpoints and retries.
5. Perform **initial backfill** with event capture/catch-up so no gap forms between snapshot and live updates.
6. Handle **at-least-once delivery**, duplicate events, out-of-order events, timeouts losing ACKs, and event versions/tombstones.
7. Use the Java MongoDB driver inside a **MongoDB transaction** to update source data and insert outbox records within one atomic boundary where supported.
8. Understand how Java sends bulk indexing requests, reads per-item outcomes, bounds batches/concurrency, and protects source versions in Elasticsearch/OpenSearch.
9. Design read models for Redis, Cassandra, Neo4j, or vector indexes from the same source with proper access controls and consistency boundaries.
10. Define sync latency, SLOs, reconciliation, rebuild/cutover, and reliable failure/recovery tests.

## 2. Mental Model: One Write Source, Many Read Paths

A simple CQRS/read-model architecture:

```mermaid
flowchart LR
    U["Java command API"] --> M["MongoDB\nPrimary datastore"]
    M --> O["Outbox or CDC"]
    O --> T["Transport / durable queue"]
    T --> C["Java projection workers"]
    C --> S["Search index\nFull-text/filter"]
    C --> R["Redis cache\nFast detail reads"]
    C --> K["Cassandra read model\nPer access pattern"]
    C --> N["Neo4j graph model\nRelationships"]
    Q["Java query API"] --> S
    Q --> R
    Q --> K
    Q --> N
    Q --> M
```

The **command path** updates authoritative state. The **query path** picks a read model by query objective: full-text, keyed listing, graph traversal, or exact lookup.

Not every app needs all four targets. Every added projection brings **latency, operational cost, access policies, rebuild strategies, and drift detection**. Create a projection only when a specific query or performance problem justifies it.

### 2.1. Role Assignment Table

| Component | Primary Role | Can It Be Stale? | Should It Decide Business Rules? |
| --- | --- | --- | --- |
| MongoDB source | Authoritative Product data with versions/status | Depends on read concern and replica policy | Yes, per transactions/business rules |
| Elasticsearch/OpenSearch | Full-text, ranking, filters, aggregations | Yes: event lag + refresh lag | No for checkout pricing, stock, or critical authorization |
| Redis read cache | Fast key/value or short list reads | Yes: TTL/invalidation lag | No unless cache is explicitly authoritative |
| Cassandra projection | Reads by partition/clustering key | Yes: CDC lag, consistency level | Domain-dependent, but source-of-truth boundary must be explicit |
| Neo4j graph projection | Traversals and multi-hop links | Yes: missing newly deleted edges | No default shared transaction with MongoDB |
| Outbox/CDC | Proof no changes are dropped | Subject to backlogs and retention limits | Evidence/event stream; does not replace source state |
| Worker checkpoint | Progress applied to target | Can lag behind after crashes | Used for recovery and measuring lag |

"Read models can be stale" **never excuses serving unauthorized data**. Sensitive data needs trusted authorization checks per policy even if the search index still holds a revoked document.

## 3. A Search Index Is Not a Verbatim Copy of MongoDB

A source record:

```json
{
  "_id": "tenant-a|SKU-42",
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím cơ A",
  "description": "Bàn phím dùng switch...",
  "priceMinor": 1599000,
  "stock": 27,
  "categoryIds": ["cat-keyboards"],
  "published": true,
  "deleted": false,
  "sourceVersion": 17,
  "updatedAt": "2026-11-29T08:00:00Z",
  "internalSupplierCost": 900000
}
```

The search document may need only:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "name": "Bàn phím cơ A",
  "description": "Bàn phím dùng switch...",
  "categoryIds": ["cat-keyboards"],
  "published": true,
  "deleted": false,
  "sourceVersion": 17,
  "sourceUpdatedAt": "2026-11-29T08:00:00Z"
}
```

The search index **does not need** `internalSupplierCost` or secrets because they are outside the search contract. `priceMinor` and `stock` can be shown in listings if temporary staleness is acceptable, yet **checkout must verify against the authoritative source**. Never turn search's `_source` into the authority for inventory or access rights.

### 3.1. Design Around Queries Rather Than Copying Blindly

Ask:

- Does the query need full-text on `name/description`, filters on `tenantId/published/categoryIds`, or sorting on something else?
- Which fields may the user see? Which tenant owns the document?
- Do we need one search document **per product** or **per variant/chunk**?
- When a category/type name changes, how many products must reindex?
- Is embedding/vector search needed? Vectors carry model versions, dimensions, and their own pipelines.
- What is the SLO for changes becoming visible?
- Can the entire projection be rebuilt by re-reading the source?

**A read model is a versioned query contract**, not a second database table accepting every write unconditionally.

### 3.2. Stable Keys and Tenant Boundaries

Document ID example:

```text
searchDocumentId = tenantId + "|" + productId
                  = tenant-a|SKU-42
```

Stable IDs ensure replaying the same entity does not create duplicates. Yet stable IDs **alone are not enough** to prevent old events from overwriting newer versions; you still need `sourceVersion` and update guards.

## 4. Search Documents and Different Read Models

For instance, one Product spawns multiple projections:

| Projection | Key / Shape | Query It Optimizes |
| --- | --- | --- |
| `ProductSearch` | `tenantId + productId`, name text, tags, category filter | "Search mechanical keyboards, filter by label" |
| `ProductCardCache` | `product-card:{tenantId}:{productId}` → small JSON | "Render recently viewed product card" |
| `ProductsByCategory` | Partition `(tenantId, categoryId)`, clustered by rank/`productId` | "List products in a category" |
| `CategoryGraph` | Product/Category nodes, `IN_CATEGORY` relationship | "Products near related categories" |

A category change may require:

- **Search:** update `categoryIds` on the document.
- **Redis:** invalidate or rewrite the cached card.
- **Cassandra:** delete row in old category partition and insert row in new partition.
- **Neo4j:** delete old relationship and create new relationship.

Those operations **have no automatic ACID transaction across all four stores**. Java must define source state versions, self-sufficient events or latest-state fetch paths, processing sequences, idempotency, and reconciliation per projection.

### 4.1. Avoid Incremental Updates When They Cannot Be Made Safe

For a read model like `categoryCount += 1`, processing a duplicate event double-counts, while out-of-order delete/insert can miscount. Unless low latency strictly requires increments, a simpler option is **recomputing counts from the source/authoritative snapshot**, or maintaining a ledger/transactional dedup so each event applies its delta once within that store's boundary.

"Write the latest state of the Product" is usually much easier to make idempotent than "add 1 to a counter" when consumers can receive events multiple times.

## 5. Four Ways to Write Source and Update Projections

### 5.1. Direct Dual Write

```java
productRepository.save(product);  // MongoDB
searchClient.index(searchDoc);    // Elasticsearch
```

Pros: simple for demos or internal tools tolerating manual fixes. Cons: crash/failure window between the two calls, differing commits, unknown timeout outcomes, and no shared transaction. Swapping the two calls **does not eliminate the failure window**.

### 5.2. Transactional Outbox

Within **the same transaction of the primary datastore**:

```text
BEGIN TRANSACTION
  UPDATE Product V17 -> V18
  INSERT Outbox event ProductChanged(V18)
COMMIT
```

After commit, a worker relays outbox events to search/read models. If the worker dies, the event remains in the outbox for re-reading. If the worker wrote search and died before ACKing the outbox, the event will re-run: consumers must be idempotent.

**Core condition:** Outbox and business write must sit inside **the same true atomic transaction supported by the source store**. MongoDB multi-document transactions require appropriate deployment/transaction config; putting `@Transactional` on a Java method touching two independent sessions does not make two writes atomic.

### 5.3. CDC / Change Streams

A CDC connector or Java client watches the source's change log and converts inserts/updates/deletes into events. MongoDB offers Change Streams on supported topologies; resume depends on resume tokens/oplog history and lifecycle events. For Cassandra/Redis/Neo4j, capture capabilities depend on specific features and configs/connectors—never assume all databases share one uniform CDC API.

Pros: avoids modifying command paths to write explicit outboxes. Cons: requires storing positions/resume tokens, may lack full **business context** (actor, reason, before-image), and must handle retention/resume errors. On document deletes, full data is usually absent unless pre-images or designed soft deletes/tombstones are enabled.

### 5.4. Polling `updatedAt` or Periodic Rebuilds

A worker can query:

```text
WHERE updatedAt > lastSeen
ORDER BY updatedAt, _id
LIMIT 1000
```

However, watermark polling like this is **not completely safe** if timestamp precision is coarse, clocks skew, late updates arrive, pagination queries shift, or records are **hard-deleted** before being scanned. You need overlap windows, tie-breakers, dedup, tombstones, and reconciliation—and even then must prove zero misses under write semantics.

Periodic snapshots/rebuilds can fit small, slow-changing datasets or sources lacking CDC/outbox. They lower freshness and add source scan cost; they are not a default replacement for change logs when continuous sync is required.

### 5.5. Decision Comparison

| Mechanism | Lossless on Crash? | Complexity | Best Fit |
| --- | --- | --- | --- |
| Non-transactional dual write | **Not guaranteed** | Low initially, high during recovery | Demos/manually rebuildable projections |
| Transactional outbox | Reliable if source+outbox share transaction | Medium–high | Contextual domain events needing durability |
| CDC/change stream | Reliable with checkpoints, retention, and recovery | Medium–high | Automatic sync of source mutations |
| `updatedAt` polling | Must prove zero-miss preconditions | Medium | Small data, soft deletes, moderate freshness |
| Periodic full rebuild | End state matches at point in time if full scan | Scan/cutover cost | Easily rebuilt indexes with maintenance windows |

**No row grants cross-system exactly-once automatically.** Practical designs accept **at-least-once delivery + idempotent sinks + reconciliation**.

## 6. Transactional Outbox: Minimum Event Contract

An event needs clear identity and version:

```json
{
  "eventId": "evt-tenant-a-SKU-42-v18",
  "eventType": "ProductChanged",
  "aggregateType": "Product",
  "tenantId": "tenant-a",
  "aggregateId": "SKU-42",
  "aggregateVersion": 18,
  "operation": "UPSERT",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T08:00:01Z",
  "traceId": "trace-472",
  "payload": {
    "name": "Bàn phím cơ A Pro",
    "published": true,
    "deleted": false,
    "categoryIds": ["cat-keyboards"]
  }
}
```

Distinguish:

- `eventId`: identifier of **one logical event**, stable across retries.
- `aggregateId`: Product key for writing projections.
- `aggregateVersion`: monotonically increasing version **on that same aggregate**, not a global order across all Products.
- `operation`: `UPSERT`/`DELETE`/`UNPUBLISH` or another business event.
- `occurredAt`: observation metadata; **never use clock time as the sole CAS**.
- `schemaVersion`: version of the event format, distinct from Product version or embedding version.
- `payload`: can be a **full snapshot** or **delta**; contract must state which.

### 6.1. Snapshot Events vs. Delta Events

**Snapshot event:**

```text
ProductChanged(version=18, completeSearchState={...})
```

On duplicate V18 delivery, re-writing the same search document can be safe with a version guard and no extra external side effects. If V17 arrives after V18, the sink can reject V17.

**Delta event:**

```text
ProductPriceIncreasedBy(+10000, version=18)
```

You cannot skip V17 merely because V18 arrived if V18 is a delta depending on V17's state. Consumers must **process sequentially**, maintain processed event IDs/ledgers, or rebuild from source. Never share one "keep only highest version" policy for both snapshots and deltas.

### 6.2. Events Carrying Only ID + Version

A minimal option is `ProductInvalidated(productId, version)`. The worker re-reads the current Product from the source and builds a new projection. This works for read models **needing only the latest state**, yet:

- The read state may already be at a **higher** version than the event.
- Re-reading the source adds load and can delay the pipeline.
- If the Product was hard-deleted, the worker needs tombstones/ledgers to know it was deleted.
- If a projection needs an audit trail of every change, "read latest only" **does not** guarantee capturing every intermediate event.

Decide whether a projection needs **latest-state semantics** or **event-by-event semantics** before choosing the event envelope.

## 7. Java MongoDB: Writing Product and Outbox in One Transaction

This example uses the **MongoDB Java Sync Driver**, with `Product` in collection `products` and events in `product_outbox` within **the same MongoDB deployment supporting multi-document transactions**. The Java service uses one session for both writes and considers the change successful only once the transaction commits per contract.

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.TransactionOptions;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

final class ProductCommandService {
    private final MongoClient mongo;
    private final MongoCollection<Document> products;
    private final MongoCollection<Document> outbox;

    ProductCommandService(
        MongoClient mongo,
        MongoCollection<Document> products,
        MongoCollection<Document> outbox
    ) {
        this.mongo = mongo;
        this.products = products;
        this.outbox = outbox;
    }

    void renameProduct(
        String tenantId, String productId,
        long expectedVersion,
        String newName,
        String stableEventId
    ) {
        String id = tenantId + "|" + productId;
        long nextVersion = expectedVersion + 1;

        var txOptions = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .build();

        try (ClientSession session = mongo.startSession()) {
            session.withTransaction(() -> {
                UpdateResult updated = products.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", id),
                        Filters.eq("sourceVersion", expectedVersion)
                    ),
                    Updates.combine(
                        Updates.set("name", newName),
                        Updates.set("sourceVersion", nextVersion),
                        Updates.set("updatedAt", Date.from(Instant.now()))
                    )
                );

                if (updated.getMatchedCount() != 1) {
                    throw new IllegalStateException(
                        "Product version conflict or missing"
                    );
                }

                Document event = new Document()
                    .append("_id", stableEventId)
                    .append("eventType", "ProductChanged")
                    .append("tenantId", tenantId)
                    .append("aggregateId", productId)
                    .append("aggregateVersion", nextVersion)
                    .append("operation", "UPSERT")
                    .append("status", "PENDING")
                    .append("createdAt", Date.from(Instant.now()));

                outbox.insertOne(session, event);
                return null;
            }, txOptions);
        }
    }
}
```

**Important:**

1. `products` and `outbox` share the **exact same `ClientSession`/transaction**, not two independent calls.
2. Product uses a stable `_id` and `sourceVersion` for optimistic concurrency control.
3. Outbox `_id=stableEventId` is unique; the same logical request must never generate a new event ID when an HTTP retry sees an unknown outcome.
4. `withTransaction` can retry the transaction callback on transient error labels; **never call Elasticsearch, send emails, or publish to a broker** inside the callback, since they sit outside the MongoDB transaction and may execute repeatedly.
5. If the callback throws a version conflict, the transaction did not succeed. Callers must classify conflicts and reconcile when commit outcomes are uncertain; never retry blindly with the stale `expectedVersion`.
6. `ReadConcern.SNAPSHOT` and `WriteConcern.MAJORITY` here are deliberate choices under supporting deployments—they do **not** create end-to-end guarantees for the search index; read/write concerns and topology must be verified.
7. When events store only ID/version, the worker must re-read the Product or build projections from a reliable event payload. This snippet prioritizes simplicity and outbox durability, omitting dispatchers, leases, idempotent delivery, and reconciliation.

### 7.1. Why Source Commit + Outbox Forms an Anchor

```mermaid
sequenceDiagram
    participant API as Java command API
    participant M as MongoDB tx
    participant O as Outbox worker
    participant S as Search index
    API->>M: Update Product V18 + Insert Event V18
    M-->>API: Commit acknowledged
    Note over M,O: Event exists durably once transaction commits
    O->>M: Claim/Read pending event
    O->>S: Index projected document V18
    S-->>O: Index ACK
    O->>M: Mark event processed / advance checkpoint
```

If the worker crashes before indexing, the event stays in the outbox. If the worker crashes **after indexing but before marking processed**, the event runs again. That is why projection writers must be idempotent/version-aware. When marking processed, also distinguish **index ACK** from **search refresh visibility**.

## 8. Moving Outbox Events to Workers and Safe Forwarding

A reliable dispatcher must handle:

- **Claim/lease:** prevent multiple instances from claiming ownership of the same event simultaneously; use atomic claims or broker group ownership.
- **Lease timeouts:** reclaim work if a worker dies.
- **Retry attempts + `nextAttemptAt`:** apply backoff and jitter on transient errors.
- **Poison events:** schema/permission failures go to tracked quarantine/DLQ rather than blocking an entire partition forever.
- **Per-aggregate ordering/versioning:** late events must never overwrite newer versions.
- **Checkpoint/ACK:** confirm per contract only after target accepts the write or verified conflict/dedup proves safe.
- **Capacity control:** batch sizes, bytes, queue depth, rates, in-flight limits, and tenant fairness.

### 8.1. Minimal State Diagram

```text
PENDING
  -> LEASED
      -> APPLIED (target ACK or verified already-newer state)
      -> RETRY_LATER (transient, retryable)
      -> UNKNOWN (lost response, must reconcile)
      -> QUARANTINED (terminal/schema conflict)
  -> PENDING after expired lease / recovery
```

**Never** call `APPLIED` simply because Java *sent* an HTTP request. If a source event produces 3 projections and requires "all 3 synced", track **per-target outcomes** rather than one shared boolean.

### 8.2. Multi-Target Progress Schema

```json
{
  "eventId": "evt-tenant-a-SKU-42-v18",
  "productVersion": 18,
  "targets": {
    "search": {"status": "APPLIED", "attempts": 1},
    "redisCard": {"status": "PENDING", "attempts": 0},
    "cassandraCategory": {"status": "RETRY_LATER", "attempts": 2},
    "neo4jEdges": {"status": "APPLIED", "attempts": 1}
  }
}
```

You don't necessarily store this exact JSON in one DB. It is a **progress contract** allowing per-target retries, lag measurement, and catching `sourceVersion` regressions. Never treat "3/4 targets done" as workflow completion if business rules require all four.

## 9. CDC: Never Drop Positions and Never Confuse Latest State with Historical Events

When using MongoDB Change Streams, remember:

- Change streams observe committed changes on supported topologies; start/resume via **resume tokens** or start positions matching driver/server support.
- Save resume tokens/checkpoints to a **durable** store tied to target progress.
- A worker crashing after indexing yet before checkpointing will re-receive the event: the sink must be idempotent.
- Checkpointing before indexing succeeds causes crashes to **lose changes**.
- Resume tokens do not last forever; oplog history/retention can run out, requiring **rebuild/reconciliation** when unresumable rather than retrying forever.
- With `fullDocument: updateLookup`, the full document is looked up **at lookup time**, which may reflect a newer state than the event being processed; never treat it as an immutable point-in-change snapshot.
- Delete events usually carry keys without current bodies; handle deletes cleanly using identities/tombstones or supported pre-images with proper retention.
- Change streams can invalidate on collection drops/renames depending on scenario; design recovery paths per API/provider.

### 9.1. CDC Consumer Algorithm Pattern

```text
resumeToken = loadDurableCheckpoint()
stream = openChangeStream(resumeToken or validStartPosition)

for change in stream:
    eventId = stableIdentity(change._id/resumeToken)
    projectedMutation = normalizeChange(change)

    applyToTargetIdempotently(projectedMutation)
    persistDurableCheckpoint(change.resumeToken)

on exception:
    classify transient vs permanent vs resume-history-lost
    if transient: retry with backoff from last durable checkpoint
    if history lost: re-snapshot/reconcile, never silently skip gap
```

This is **pseudocode**, not sufficient on its own for every MongoDB transaction/sharding/topology setup. Across multiple source partitions/shards or multiple target consumers, checkpoints must reflect exact ordering/ownership. When checkpoint+sink cannot share one transaction across two stores, rely on **idempotent application** to survive replays.

### 9.2. Source Events Must Distinguish "Latest State" from "Every Change"

A search index usually needs the **latest** Product version. Receiving V18 and reading V21 from the source to index V21 directly can be valid for a latest-state projection. However, if a read model counts state transitions or records full history, skipping V19/V20 is wrong. Never use one event-skipping pipeline for every destination.

## 10. Defining Sync States and SLOs Before Deployment

A rename operation may pass through:

```text
t0  MongoDB source commits Product V18
t1  Outbox/CDC event ready for consumer
t2  Consumer receives/claims event
t3  Search index ACKs writing document V18
t4  Search refresh makes V18 visible to queries
t5  Redis cache invalidated/refreshed
t6  UI/browser stops serving stale results
```

For search:

\[
L_{\text{source-to-index}} = t_3-t_0
\]

\[
L_{\text{index-to-search-visible}} = t_4-t_3
\]

\[
L_{\text{source-to-search-visible}} = t_4-t_0
\]

Milestone `t4` needs real search measurements by document ID/version/query scope or compatible telemetry—never assume `t4 == t3` just because the index ACKed. Timestamps collected across machines must handle **clock skew** when computing lag. An SLO might state "99% of product updates searchable within 10 seconds of source commit", though numbers are illustrative and must match real workloads.

### 10.1. API Contracts Friendly to Eventual Consistency

```json
{
  "productId": "SKU-42",
  "sourceVersion": 18,
  "writeStatus": "COMMITTED",
  "searchProjectionStatus": "PENDING"
}
```

This is an **illustrative API contract**, not a standard MongoDB/Elasticsearch response. If clients need immediate read-your-writes after save, you can:

- Return the updated Product DTO directly in the command response.
- Read details from the source of truth under fitting consistency policies.
- Display a "search updating" status.
- Use operation/version status to verify the projection caught up.
- Only where synchronous search visibility is truly mandatory, consider a per-target/request barrier with acceptable deadlines and costs.

Never turn every update into **"wait for all projections across every store"** unless the UI demands it; that widens the failure domain and couples command API latency to search/cache health.

## 11. Building Initial Backfill Without Dropping Live Changes

The hardest challenge is not copying 100,000 documents—it is **ensuring documents modified during copying are never overwritten or missed**.

### 11.1. Wrong Way: Scan First, Turn On CDC Afterward

```text
10:00:00 start MongoDB full scan
10:00:05 Product A scanned, version=8
10:00:06 Product A updated to version=9
10:05:00 full scan finishes
10:05:01 START CDC from here
=> Product A V9 may never be indexed.
```

The gap between snapshot/scan and CDC start creates a **lost-event gap**.

### 11.2. Conceptually Safe Way: Capture Position First, Then Snapshot and Catch Up

Procedure:

1. **Establish a valid CDC position before starting backfill**, or confirm event capture is already running and persisting its position durably. Never just hold a timestamp in RAM.
2. Create a **new** target index/read model without cutting over production reads yet.
3. Scan the source via checkpointed pagination/partitions; write projection snapshots carrying `sourceVersion` and stable IDs.
4. Throughout the scan, retain enough change-log events **from the locked position** without retention purging the replay window.
5. Replay/catch up all events from that mark, handling duplicates/out-of-order via version guards or consistent ordering.
6. Once backlog drops below threshold and the index/read model meets completeness/freshness targets, validate.
7. Perform a controlled **cutover** of query routing/aliases; keep real-time consumers running and monitor lag.
8. Keep rollback/rebuild options ready if discrepancies emerge.

```mermaid
flowchart TD
    A["Start durable change capture\nsave position P0"] --> B["Create new target index"]
    B --> C["Backfill source snapshots\nIDs + sourceVersion"]
    A --> D["Collect events from P0\nprevent retention expiry"]
    C --> E["Replay / catch-up events\nidempotent & version-aware"]
    D --> E
    E --> F["Verify completeness,\nversion, tenant/ACL"]
    F --> G{"Lag and drift meet SLO?"}
    G -->|Yes| H["Cutover read alias / routing"]
    G -->|No| I["Fix/replay/reconcile"]
    I --> E
    H --> J["Continue live CDC\n+ alerts + reconciliation"]
```

**Subtle point:** Not every source natively provides a **transactionally consistent snapshot + log position**. While a scan runs, documents can be read at different points in time. Thus the workflow must prove log catch-up starting prior to the snapshot, version protection on writes, and cutover gates. In MongoDB, pick snapshot/read concern strategies, stream positions, topologies, and oplog retention per real APIs; never label a single `find()` an "exact snapshot".

### 11.3. When Event V9 Arrives Before Snapshot V8

```text
CDC worker indexes Product A V9.
Backfill worker scans slowly and indexes Product A V8.

If index writes are unconditional:
  final source V9, final search V8 -> WRONG.
```

Two options:

- Use an **atomic version guard** at the target so V8 cannot overwrite V9.
- Or design a **phase barrier**: complete backfill before replaying V9, preventing snapshot writers from racing live indexers until handoff is safe. Duplicates/late events post-cutover still need protection.

### 11.4. Hard Deletes During Backfill

```text
Source has Product X at time P0.
X is hard-deleted while backfill scans.
Scanner may have already written X to the index.
Without replaying DELETE from log P0:
  index holds phantom X forever.
```

A source relying purely on `updatedAt` polling without tombstones/change logs **cannot detect hard deletes**. You need soft deletes, deletion journals, or full-key diff reconciliation per policy.

## 12. Versions and Ordering: Protecting Read Models Against Stale Events

Suppose events arrive at the target in order:

```text
Product A V20 UPSERT
Product A V22 UPSERT
Product A V21 UPSERT (arrives late)
```

If the sink blindly upserts, V21 overwrites V22. **At-least-once delivery** can also replay V20/V22.

### 12.1. A Proper Version Guard Is an Atomic Update

A policy for **snapshot events**:

```text
if incomingVersion > storedVersion:
    apply replacement + store incomingVersion atomically
else if incomingVersion == storedVersion:
    verify same logical payload/event or classify duplicate
else:
    ignore stale event / record observation
```

Unsafe if Java runs:

```text
GET currentVersion
if incomingVersion > currentVersion:
    unconditional PUT(newState)
```

Two workers can both read the older version, and the lower-version worker `PUT`s after the higher-version worker. You need **server-side conditions**, **guaranteed single-writer per key**, or **transactions/locks** of fitting scope.

### 12.2. Per-Aggregate Versions, Not a System-Wide Clock

`aggregateVersion=21` on Product A cannot be compared against version 21 on Product B as a total order. If a read model joins Product–Category, track versions of **both aggregates** with eventual merge/reconciliation policies. Never rely on `occurredAt` from two JVMs to order concurrent writes.

### 12.3. DynamoDB/Cassandra/Redis/Neo4j Have Different Mechanisms

| Destination | Version Guard Mechanism to Consider | Limitation |
| --- | --- | --- |
| MongoDB read model | `updateOne` with version filter/atomic CAS per document | When upserting missing items, design uniqueness/race handling |
| DynamoDB | `ConditionExpression` on `PutItem/UpdateItem` | `BatchWriteItem` lacks per-item conditions |
| Redis | Lua/Functions or atomic ops checking version within key/shard scope | No cross-store atomic transactions |
| Cassandra | LWT conditional updates if CAS needed | Evaluate cost/consistency/partition scope |
| Neo4j | Transactions+constraints and node/relationship versions | Understand lock/transaction conflicts/retries |
| Elasticsearch/OpenSearch | External versioning or `if_seq_no/if_primary_term` per API/version | External versions and hard-delete retention have nuances |

Never build a single `upsertIfNewer` abstraction pretending every store shares identical semantics. Each target adapter must document its applied condition and conflict/replay handling.

## 13. Elasticsearch/OpenSearch: Query-Oriented Projections

A new index can be created with an appropriate mapping:

```http
PUT /products-v2
Content-Type: application/json

{
  "settings": {
    "index": {
      "refresh_interval": "1s"
    }
  },
  "mappings": {
    "properties": {
      "tenantId": {"type": "keyword"},
      "sku": {"type": "keyword"},
      "name": {"type": "text"},
      "description": {"type": "text"},
      "categoryIds": {"type": "keyword"},
      "published": {"type": "boolean"},
      "deleted": {"type": "boolean"},
      "sourceVersion": {"type": "long"},
      "sourceUpdatedAt": {"type": "date"}
    }
  }
}
```

- `tenantId`, `sku`, and `categoryIds` serve exact filters, so `keyword` usually fits; `name` and `description` use text analyzers.
- `sourceVersion` is **per-Product** info aiding lag/order investigations. It does not enforce CAS if the sink ignores it.
- `deleted` or `published` excludes Products from search results, yet the index can lag; for strict access control, check the authoritative source before returning content.
- Index name `products-v2` is an example **versioned physical index**; queries should route through a carefully managed **read alias**.
- `refresh_interval=1s` is purely illustrative; it does not guarantee every update becomes visible in exactly 1 second.

### 13.1. Tenant-Filtered Queries

```http
POST /products-read/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        {"match": {"name": "bàn phím cơ"}}
      ],
      "filter": [
        {"term": {"tenantId": "tenant-a"}},
        {"term": {"published": true}},
        {"term": {"deleted": false}}
      ]
    }
  },
  "size": 20
}
```

This illustrative query runs against read alias `products-read` once configured to point to the right physical index. Java must never accept `tenantId` from the request body on trust; derive it from the authenticated principal/trusted policy. Sensitive authorization needs extra checks against the source/policy in case the projection has not caught up to a revocation.

### 13.2. Index ACK, Refresh, and Search-Visible Are Three Distinct Milestones

```text
t0 MongoDB source commits V18
t1 Search engine ACKs indexing document V18
t2 Refresh makes V18 visible to _search
```

In Elasticsearch/OpenSearch, a successful index response **does not mean by default** that every immediate `_search` sees the change before refresh runs. `GET _doc/id` uses a real-time path per API, distinct from search; it does not measure search visibility. Some requests support `refresh=wait_for` or `refresh=true`; use sparingly due to latency/throughput impact, especially during bulk loads/rebuilds.

### 13.3. Mapping/Version Changes Require Rebuilding

Changing analyzers, field types, or embedding dimensions generally requires creating a new index and reindexing. Never arbitrarily mutate live index mappings hoping a `sourceVersion` update will paper over differences. Version the projection `schemaVersion`, run dual-read validation, and switch aliases once the target meets criteria.

## 14. Java: Writing Search Projections with Source-Supplied Versions

Example **snapshot projection** using an Elasticsearch Java API Client 8.x/9.x-compatible style. Pin exact package/enum names and request options to your client/server versions. The code illustrates **passing source version into the write operation**, rather than reading version first and indexing unconditionally.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

record ProductSearchDoc(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion,
    java.time.Instant sourceUpdatedAt
) {
    String documentId() {
        return tenantId + "|" + sku;
    }
}

final class ProductProjectionWriter {
    private final ElasticsearchClient search;

    ProductProjectionWriter(ElasticsearchClient search) {
        this.search = search;
    }

    IndexResponse writeSnapshot(ProductSearchDoc doc)
            throws Exception {
        if (doc.sourceVersion() < 1L) {
            throw new IllegalArgumentException(
                "Expected positive sourceVersion"
            );
        }

        return search.index(i -> i
            .index("products-write")
            .id(doc.documentId())
            .version(doc.sourceVersion())
            .versionType(VersionType.External)
            .document(doc)
        );
    }
}
```

**Explanation:** Under external versioning (`external`), a document write is normally accepted only if the incoming version is **strictly greater** than the engine's stored version for that ID. If V18 already applied and the consumer replays V18, the write returns a **version conflict** instead of silent success. If V17 arrives after V18, it conflicts too. **Never treat every HTTP 409 as "applied successfully"**: reconcile ID/version/payload or apply policies confirming equal/higher versions where invariants allow.

Limitations:

- `sourceVersion` must increase monotonically for the **same document ID**, within the engine's supported version integer range.
- External versioning and `if_seq_no/if_primary_term` are **two different mechanisms**; never mix them or feed MongoDB versions into Elasticsearch `seq_no`.
- To prevent late upserts after deletes, keep a **logical tombstone document** with `deleted=true` and a higher version, at least across the replay/rebuild window. Hard deletes have separate version retention/GC behavior that does not guard old replays forever.
- An HTTP/network timeout can occur **after indexing succeeded**; retrying the same version may conflict. Distinguish duplicate-caused conflicts from real conflicts needing investigation.
- An index write ACK does not mean immediate search visibility; if query verification is needed, check search-visibility by document ID/version within a deadline.
- OpenSearch clients use separate package/API versions; this example is **not** a promise you can swap Elasticsearch Client for OpenSearch Client without code changes.

**For sinks lacking version guards:** Serialize writes per ID using key-partitioned consumers, use sink transactions/conditional writes, or keep an authoritative projection ledger. "Worker A read the newer version and PUT it" is unsafe if another writer can write the same ID.

## 15. Java Bulk Indexing: Check Every Item, Not Just the HTTP Response

When backfilling hundreds of thousands of Products, sending one HTTP request per document wastes round-trips. The Bulk API batches actions and fits worker ingestion, yet holds a trap: **HTTP 200 on bulk does not mean every item succeeded**.

Abbreviated Elasticsearch/OpenSearch bulk payload:

```http
POST /_bulk?refresh=false
Content-Type: application/x-ndjson

{"index":{"_index":"products-v2","_id":"tenant-a|SKU-42"}}
{"tenantId":"tenant-a","sku":"SKU-42","name":"Bàn phím A Pro","sourceVersion":18,"deleted":false}
{"index":{"_index":"products-v2","_id":"tenant-a|SKU-43"}}
{"tenantId":"tenant-a","sku":"SKU-43","name":"Chuột B","sourceVersion":7,"deleted":false}
```

The Bulk API body is **NDJSON** (one JSON object per line, properly newline-terminated), not a JSON array. One item can succeed while another hits 429 due to throttling or 400 due to mapping/schema; Java must inspect each item outcome.

### 15.1. Elasticsearch Java API Client: Checking Every Item

This snippet uses the **Elasticsearch Java API Client**, *not* the AWS DynamoDB SDK or MongoDB driver for Bulk calls. It illustrates mapping **input operations → response items**; verify exact type/option names against your client version.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;

import java.util.List;

record IndexAction(ProductSearchDoc document) {}

static void sendBulk(
    ElasticsearchClient client,
    List<IndexAction> actions
) throws Exception {
    BulkRequest.Builder builder = new BulkRequest.Builder();

    for (IndexAction action : actions) {
        ProductSearchDoc doc = action.document();
        builder.operations(op -> op.index(i -> i
            .index("products-write")
            .id(doc.documentId())
            .document(doc)
            .version(doc.sourceVersion())
            .versionType(VersionType.External)
        ));
    }

    BulkResponse response = client.bulk(builder.build());

    if (response.items().size() != actions.size()) {
        throw new IllegalStateException(
            "Unexpected bulk result cardinality"
        );
    }

    for (int i = 0; i < response.items().size(); i++) {
        var item = response.items().get(i);
        IndexAction original = actions.get(i);

        if (item.error() == null) {
            recordApplied(original);
        } else if (item.status() == 429 ||
                   item.status() == 503) {
            scheduleRetry(original);  // Backoff, budget, idempotency.
        } else if (item.status() == 409) {
            verifyCurrentVersionAndClassify(original);
        } else {
            quarantine(original, item.error());
        }
    }
}
```

In the example, `recordApplied`, `scheduleRetry`, `verifyCurrentVersionAndClassify`, and `quarantine` are **worker methods you must implement**, backed by durable per-operation state. They are not Elasticsearch SDK methods.

**Additional production requirements:**

- Cap action counts, byte sizes, in-flight bulk requests, and deadlines.
- If **the entire bulk call loses its response**, you have no reliable per-item outcome list: mark `UNKNOWN` and reconcile or replay per version-safe contract.
- Never retry mapping errors, unauthorized errors, or oversized documents as if they were transient throttling.
- On 409 version conflicts, verify whether the target holds an equal/higher version or a true conflict exists. Never treat all conflicts as success.
- Persist checkpoints only after items are confirmed applied, verified safely superseded, or parked in durable recovery state.
- Consider `refresh=false` for ingestion throughput; index ACK and search visibility remain separate steps.
- Code is written for API reference; do not assume it was compiled/tested against real dependencies since no build runs during content authoring.

### 15.2. Partial Outcomes and Retrying a Subset

```text
Bulk input:
  [A V8, B V7, C V2, D V6]

Bulk response:
  A -> success
  B -> 429 (retryable)
  C -> 400 mapping error (terminal until schema fixed)
  D -> 409 external version conflict

Next:
  do not resend A
  retry B with backoff
  C -> quarantine + alert
  D -> verify target version / mark superseded if valid
```

Never write a `retryAll(actions)` loop merely because `response.errors()==true`. Besides wasted cost, replaying unconditional writes can regress newer versions.

### 15.3. An Index ACK Does Not Guarantee Immediate Search Results

Search engines are typically near-real-time: the index request was received and processed, yet `_search` sees the change only after a **refresh**. For "save and immediately find" flows, consider `refresh=wait_for` on critical write paths, never setting `refresh=true` on **every backfill bulk** where it crushes throughput and inflates segment overhead.

## 16. Source → Projection Translation Must Be Deterministic and Verifiable

A **projector** takes a Product/source event and builds a target document. Reprocessing the same `Product V18` should produce the exact same logical projection.

Java mapping example:

```java
record SourceProduct(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion
) {}

record SearchProduct(
    String tenantId,
    String sku,
    String name,
    String description,
    java.util.List<String> categoryIds,
    boolean published,
    boolean deleted,
    long sourceVersion
) {}

static SearchProduct toSearchProduct(SourceProduct source) {
    return new SearchProduct(
        source.tenantId(),
        source.sku(),
        source.name(),
        source.description(),
        java.util.List.copyOf(source.categoryIds()),
        source.published(),
        source.deleted(),
        source.sourceVersion()
    );
}
```

**Key properties:**

- **Deterministic:** identical source snapshot/version produces identical projection output per `schemaVersion`.
- **Pure mapping:** never send emails, publish to brokers, or write to DBs inside the mapper.
- **Field allowlist:** copy only fields needed for search; never accidentally leak secrets.
- **Stable ID:** tenant + product ID; retries create zero duplicates.
- **Version-aware:** never read event V17 and stamp `sourceVersion=18` onto a half-old, half-new document.
- **Schema migration:** version the projector and support rebuilding when mappings change.
- **Locale/normalization:** name/tag/language normalization rules must align with analyzers and queries.

### 16.1. Depending on Category Data: Joins Make Projections Non-Deterministic

Suppose Product V18 has `categoryId=C`, while Category names also have versions. The projector reads `Category.name` from another store to embed into the search document:

```text
Product V18  -> Category C version 7, name="Keyboard"
Product V18  -> Category C version 8, name="Mechanical keyboard"
```

Replaying Product V18 twice yields **two different projections** if the mapper fetches live category state. To make this deterministic, you can:

1. Index only `categoryId` and read display names from a separate source/read model.
2. Include `categoryVersion` in the event or snapshot auxiliary data at source time.
3. When Category changes, emit events to **reproject affected products** with backfill/reconciliation.
4. Accept eventual consistency intentionally, while defining freshness detection and bounds.

Never call a worker-side join from MongoDB to Neo4j/Redis a "consistent cross-store read"; it is a set of independent reads under separate consistency models.

### 16.2. One Change Event Can Affect Many Documents

If a Category renames and 20,000 Product search documents embed `categoryName`, reindexing only the Category itself **will not** update those Products. Events must trigger bounded fan-outs or avoid denormalizing that field into the index. Fan-outs need queues/checkpoints, bounded concurrency, and hot-partition protection.

## 17. Redis Read Model: Cache Updates Do Not Replace Data Protection

Redis can hold `product-card:{tenant}:{sku}` for product details. Two basic strategies exist:

- **Invalidate:** When Product changes, delete the cache key. The next read loads from authoritative MongoDB and refills the cache.
- **Update projection:** Worker writes `ProductCard V18` into cache, cutting cache-miss traffic yet requiring version/ordering guards.

### 17.1. Invalidate Can Be Simpler Than Writing New Values

```text
MongoDB Product V18 commits
Outbox event V18
Consumer DELETEs product-card key
Next read -> MongoDB V18 -> populates cache
```

Yet a race still exists:

```text
Reader starts reading MongoDB V17
Consumer invalidates cache
Reader finishes and SETs cache V17
=> cache turns stale right after invalidation
```

To eliminate that risk when strict freshness is required, use **versioned cache writes** or a cache-aside protocol checking `sourceVersion`; TTL alone caps stale duration without preventing the race.

### 17.2. Atomic Version Check on a Single Key

With a Redis hash, Lua/Functions can compare `sourceVersion` and write fields in **one atomic operation** on that key:

```lua
-- KEYS[1]: product-card key
-- ARGV[1]: incomingVersion; ARGV[2]: name
-- Training example: version within integer range
-- compared accurately by Lua numbers; do not use for
-- versions exceeding safe integer representation limits.
local existing = redis.call("HGET", KEYS[1], "sourceVersion")
if existing and tonumber(existing) >= tonumber(ARGV[1]) then
  return 0
end
redis.call(
  "HSET", KEYS[1],
  "sourceVersion", ARGV[1],
  "name", ARGV[2]
)
return 1
```

**Do not** copy this script as a complete solution for every model: you must still handle TTLs, remaining fields, schemas, type checks, errors, and Redis Cluster slot constraints. When the key hits TTL, the version guard vanishes too; an older event sitting in a queue can **recreate stale cache** unless consumers check another version ledger. Set retention/ordering policies and consider invalidate + authoritative refetch when simpler.

### 17.3. Cache Stampede After Mass Invalidation

If 100,000 Products invalidate together, thousands of requests can hit MongoDB concurrently to refill. Use request coalescing/single-flight, TTL jitter, bounded refresh concurrency, and rate limiting; never shift overload from Redis onto MongoDB.

## 18. Cassandra Read Model: A Change May Require Deleting the Old Row and Inserting a New Row

For a "list Products by Category" query, an illustrative denormalized table:

```sql
CREATE TABLE products_by_category (
    tenant_id text,
    category_id text,
    product_id text,
    product_name text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, category_id), product_id)
);
```

A Product moving `categoryId=A → B`:

```text
Old:
  partition (tenant-a, A) holds product X

New:
  partition (tenant-a, B) holds product X

Projection needs:
  DELETE X in partition A
  INSERT/UPDATE X in partition B
```

If the event holds only the new category without the old category or a safe way to inspect old state, the worker can **miss deleting the row in A**. With duplicate/misordered events, the product can linger in both A and B.

### 18.1. Handling Projection Key Changes

- Carry **before/after category IDs** or a complete snapshot in events so workers know which rows to delete.
- Maintain a **projection ledger** per Product tracking previously written partition rows.
- Use transactions/LWTs within Cassandra's supported scope when protecting specific conditions; never assume RDBMS-style multi-partition ACID transactions.
- When deleting via tombstones, evaluate compaction and resurrection under out-of-order writes.
- Run periodic reconciliation to purge **orphan rows** and insert missing ones.

**Note:** CQL `BATCH` does not automatically boost cross-partition batch throughput or create distributed transactions across MongoDB and Cassandra. Understand write timestamps, consistency levels, TTLs, and idempotent statement behavior on retries.

### 18.2. Syncing Does Not Turn Cassandra Tables into Full-Text Search

Cassandra projections excel at **queries with explicit partition keys and clustering patterns**. If users search natural phrases across all categories, use a search engine or proper index. Never add another denormalized Cassandra table expecting it to replace Elasticsearch.

## 19. Neo4j Graph Projection: Node Identity and Edge Accuracy

In Neo4j, Products and Categories can be modeled as:

```cypher
MERGE (p:Product {tenantId: $tenantId, productId: $productId})
SET p.name = $name,
    p.sourceVersion = $sourceVersion

MERGE (c:Category {tenantId: $tenantId, categoryId: $categoryId})
MERGE (p)-[:IN_CATEGORY]->(c)
```

This is only a **structural upsert** example; if a Product left its old category, merely `MERGE`ing the new edge leaves **stale edges** behind. Moreover, if an older event arrives late, unconditional `SET p.sourceVersion` regresses `sourceVersion` and re-adds old relationships.

A correct graph projection needs:

- Constraints/indexes on node keys and proper uniqueness (e.g., `tenantId + productId`).
- A **write transaction** updating the node and its related edges within supported scope.
- Version guards or per-product sequencers—never `MERGE` alone.
- Knowledge of the **desired set of category IDs** to remove obsolete edges deliberately, avoiding accidental `DETACH DELETE` of unrelated links.
- Rules for deleting Products, Categories, or changing access rights.
- Integration tests with duplicates and out-of-order events, plus constraints blocking duplicated nodes/edges.

**Never infer** that because MongoDB committed, the Neo4j projection transaction committed too. Each target has its own ACK and lag.

### 19.1. Multi-Party Relationships Complicate `sourceVersion`

An edge between Product and Category can change because `Product.categoryIds` changed, or because the Category was deleted/hidden. Workers must define **the authoritative owner of the edge** and versions of relevant aggregates. If both sources mutate concurrently, a single `Product.sourceVersion` cannot represent the whole graph state without explicit merge rules.

## 20. Deletes, Unpublishes, TTL, and Access Rights

**Deletes are usually harder than inserts/updates** in sync pipelines.

### 20.1. Soft Deletes and Logical Tombstones

One option:

```json
{
  "tenantId": "tenant-a",
  "sku": "SKU-42",
  "deleted": true,
  "published": false,
  "sourceVersion": 23
}
```

The worker writes tombstone V23 into the search index so:

- Queries filtering `deleted=false` omit the Product.
- Keeping V23 prevents a late `UPSERT V22` from recreating the Product.
- Source vs. projection reconciliation stays straightforward.

Yet tombstones also need retention/cleanup, index-size management, and privacy policies. When sensitive data must be purged **immediately** from the search index, run a dedicated erasure path alongside source access blocks; never store sensitive fields inside tombstones merely for versioning convenience.

### 20.2. Hard Deletes and the Replay Window

```text
V22 UPSERT Product X
V23 DELETE Product X
V22 re-arrives after hard delete
```

If the target wiped everything and **kept no version/tombstone**, V22 looks like a valid fresh insert. When pairing external versioning with hard deletes, understand how long the engine retains version metadata for deleted documents—it is **not** an infinite version ledger.

Options: non-sensitive logical tombstones, long-lived operation ledgers, authoritative source checks, or rebuild processes that clear orphans.

### 20.3. Access Revocation: Projection Lag Is a Security Issue

If a Product/document loses access permissions at source V23 while search still holds V22 for a few seconds, search queries can still expose old IDs/titles/snippets. Depending on sensitivity:

- Query APIs must filter tenants from verified identity, never trusting client-supplied values as authority.
- For sensitive content, **verify ACL/visibility at authoritative state** before returning full content/snippets or passing to LLMs/rerankers.
- If product rules require near-instant revocation, build a denylist/permission gate independent of search lag, or alter content serving.
- Separate "unpublish from catalog listings" from "delete/hide sensitive content" if their SLOs differ.
- Never log raw PII/ACL payloads during worker retries or into DLQs lacking strict access control.

"Eventual consistency" is never a valid excuse to bypass access control.

## 21. Idempotency, At-Least-Once, and Unknown Write Outcomes

A real scenario:

```text
1. Consumer reads event E18 from queue.
2. Search index receives document V18 and ACKs.
3. Consumer crashes before ACKing queue/checkpoint.
4. Event E18 is redelivered.
```

If the sink uses stable IDs and version gates, E18 can safely be classified **already applied/superseded**. Yet never assume a second write returning 409 means it applied; verify target version, payload, or contract permits skipping older events.

### 21.1. Statuses That Must Differ

| Status | Meaning | Recovery Condition |
| --- | --- | --- |
| **PENDING** | Not yet sent or accepted for processing | Eligible to send under retry policy |
| **PARTIAL** | A batch has clear per-item results; subset unfinished | Retry only the needed subset |
| **UNKNOWN** | Sent and lost response; server outcome uncertain | Reconcile or replay by idempotency/version |
| **APPLIED** | Target confirmed applying appropriate version | Advance target checkpoint |
| **SUPERSEDED** | Newer version exists and projection needs only latest state | Can drop stale event if policy permits |
| **QUARANTINED** | Unresolvable schema/logic conflict | Alert and investigate; never retry forever |

### 21.2. Not Every Delta Event Can Be Skipped If Superseded

For a **latest-state snapshot projection**, if Product V23 is indexed then V22 can be skipped. For a **read model summing totals or counting events**, skipping a delta corrupts results; you need a processed-event ledger/atomic idempotency or rebuild from authoritative state.

### 21.3. Broker Exactly-Once Does Not Turn Multi-Store Writes into One Transaction

A broker may offer exactly-once features within **the broker's own log/transaction scope**, yet MongoDB, Elasticsearch, Redis, Cassandra, and Neo4j do not join one ACID transaction. "Effectively once" outputs typically come from **operation IDs + local transactional/conditional version writes + at-least-once delivery + reconciliation**, with invariants verified per target.

## 22. Retries, Throttling, and Dead Letters When Building Projections

When multiple projection consumers burst together, they can overload MongoDB source or Elasticsearch sink. Control **offered load**, not just worker count.

Example policy:

```text
Batch size                 = 250 documents (example; also cap bytes)
Max in-flight bulk calls   = 4 per worker
Overall attempt budget     = 5 attempts
Base backoff               = 100 ms
Max backoff                = 2 s
Jitter                     = full jitter
Per-job deadline           = configurable
DLQ                        = schema/permission/terminal errors
Durable progress           = per event / per target
```

Numbers are for **discussion and benchmarking**, not blanket recommendations for every cluster.

### 22.1. Retryable vs. Terminal Errors

| Error | Example | Action |
| --- | --- | --- |
| Transient throttle | 429, temporary queue/rejection/capacity | Backoff+jitter, reduce concurrency/rate |
| Transient network | Connection dropped before/after request | Determine outcome, idempotent retry |
| Mapping/type error | `sourceVersion` is string instead of long | Quarantine, fix schema/rebuild |
| Invalid document | Violates dimensions/required key | Quarantine/fix source data |
| Version conflict | Incoming V22, target V23 | Classify stale/superseded per contract |
| Auth/permission | Worker lacks index permissions | Fix credentials/policy; never retry blindly |
| CDC history loss | Resume token no longer valid | Re-snapshot/catch-up; never skip gap |
| Source read overload | Worker reads MongoDB too fast | Throttle backfill, partition scan sensibly |

### 22.2. Total Retry Budget

SDKs retry HTTP errors automatically, apps retry bulk items, brokers redeliver events, and outbox dispatchers retry. If every layer retries multiple times, **network request volume** explodes. Cap total attempts and deadlines, measure retry amplification, and spread jitter across workers.

### 22.3. Backfill Must Yield Resources to Primary Traffic

When running a full MongoDB scan and indexing into search, rate-limit both **source reads** and **sink writes**. Never let backfill exhaust pools, hot partitions, or shard capacity and slow down user command APIs. Use pause/resume/checkpoints and prioritize interactive traffic appropriately.

## 23. Reconciliation: Proof That Projections Have Not Drifted

Monitoring "queue lag = 0" is insufficient. Consumers can mis-map fields, drop items on errors, or write into the wrong alias. **Reconciliation** between source and target is required.

### 23.1. Verification Levels

1. **Count by scope:** Number of published Products in a tenant/category at source vs. documents in the read model. Differing counts flag issues; equal counts do **not** prove accuracy.
2. **ID set diff:** Find missing/orphan document IDs across source and target. Paginate/bucket so not everything loads into RAM.
3. **Version comparison:** Compare `sourceVersion` per Product; lower target means lag/drift, unusually higher target can mean querying the wrong target or corrupt data.
4. **Canonical checksum:** Hash a deterministically normalized allowlist of schema fields (never raw JSON with arbitrary field order).
5. **Semantic checks:** Are search mappings/analyzers right? Do Cassandra rows sit in the right categories? Are Neo4j edges missing or extra?
6. **Permission tests:** Zero leaks across tenants; revocation status respected.

### 23.2. Reconciliation Needs Meaningful Snapshots/Watermarks

If the source mutates continuously, counting source at time A against index at time B can diverge **due to normal lag**. Reconciliation should:

- Record the snapshot/CDC watermark or `sourceVersion` being evaluated.
- Allow an SLO catch-up grace window before concluding drift.
- Count/compare by stable identity and tenant.
- Re-verify repeated mismatches before triggering costly reindexes.
- Avoid endless full scans that overload the source.

### 23.3. Conditional Repair

```text
Source Product X V25
Target Product X V23

Repair:
  read source V25
  upsert target X V25 with version guard
  re-measure search-visible status

Target holds orphan Product Y:
  verify source deleted/absent
  apply tombstone/delete per deletion policy
```

Repair workers can race live CDC workers too; hence they **must share the exact same version/ordering contract**. Never issue unconditional repair `PUT`s that overwrite newer source edits.

## 24. Zero-Downtime Rebuilds and Alias Cutovers

When search mappings change, rebuild the index without blocking users:

```text
products-v1  <- read alias products-read (currently serving)
products-v2  <- new backfill target
```

Recommended procedure:

1. Define the new target schema/mapping and query contract.
2. Create physical index `products-v2`, not yet in the read alias.
3. Lock a valid CDC/outbox position `P0` before backfill.
4. Run backfill into v2 with stable IDs and `sourceVersion`; handle partial bulk errors.
5. Catch up events from `P0` close to the live watermark; prevent old events from regressing.
6. Verify counts, ID sets, version samples, tenant filters, query relevance, and search visibility.
7. Check cutover criteria: backlog/freshness, error rate, p95/p99, completeness, and authorization.
8. Switch the **read alias** from v1 to v2 using engine-supported alias management; ensure write aliases/indexer routing point to the right target too.
9. Monitor post-cutover; keep syncing v2 and hold rollback/replay plans ready.
10. Delete v1 only after the accepted retention/rollback window passes.

### 24.1. Atomic Aliases Do Not Create Distributed Transactions

Some search engines update multiple alias actions atomically within the cluster per API, yet that is **not** a distributed commit between MongoDB and search. Right after the alias switch, new source commits may still sit in queues; keep version/freshness contracts rather than promising "v2 matches MongoDB to the millisecond".

### 24.2. If Workers Still Write to v1 After Cutover

```text
Search API reads products-v2
Indexer still writes products-v1
=> v2 gradually turns stale while source keeps changing
```

Coordinate worker routing/versions: switch the **write alias** along with the plan, or dual-index temporarily with separate event offsets and checkpoints. Never treat "v2 backfill done" as finished until **live updates keep landing on v2**.

### 24.3. Rollback Is More Than Flipping the Alias Back

If v1 stopped updating after cutover, rolling back to v1 serves stale data. For safe rollbacks, keep v1 catching up to events during the rollback window or keep a source replay path; monitor offsets and block stale reads if SLOs are breached.

## 25. Measuring Freshness, Progress, and Operational Cost

| Metric / Signal | What Does It Tell You? | What Does It NOT Prove Alone? |
| --- | --- | --- |
| `outbox_pending_count` | Pending event count | That projections updated accurately |
| `outbox_oldest_age_s` | Oldest unfinished event age | Search-visible latency |
| `cdc_checkpoint_age_s` | How far worker trails in time | That every item was processed |
| `cdc_resume_failures_total` | Resume error count | Actual data drift |
| `projector_apply_latency_ms` | Per-event processing time | Source commit to search-visible time |
| `projection_bulk_partial_errors` | Failed item count in bulks | Number of logical events lost |
| `projection_conflicts_total` | Version conflicts | That all conflicts are benign |
| `projection_unknown_outcomes` | Unreconciled lost ACKs/timeouts | That writes definitely failed |
| `projection_source_to_ack_ms` | Source commit → target ACK | Whether queries see the document |
| `projection_source_to_visible_ms` | Source commit → query sees version | That source permissions were respected |
| `projection_version_lag` | Source vs. target version for same ID | That field mappings are accurate |
| `projection_reconciliation_mismatches` | Drift caught by reconciliation | Root cause of drift |
| `projection_repair_success_total` | Confirmed repairs | That repairs avoided stale overwrites |
| `projection_queue_depth` | Messages waiting in transport | End-to-end goodput |
| `projection_target_throttle_ratio` | Sink signaling overload | Whether source reads still have headroom |
| `projection_job_completion_p99` | Workflow completion time per contract | Cross-store atomicity |

These are **suggested application-tier metrics**, not claims that all exist natively in MongoDB/Elasticsearch/Prometheus. Alongside p50/p95/p99, observe **oldest event age**, errors/DLQ, and coverage, avoiding dropping failed events from samples to make SLOs look prettier.

### 25.1. Informative Logs Without Exposing Sensitive Data

```text
eventId=evt-tenant-a-SKU-42-v18
aggregateIdHash=...
sourceVersion=18
schemaVersion=1
projection=products-search
targetIndex=products-v2
sourceCommitAt=...
consumerStartedAt=...
indexAckAt=...
visibleVersion=18
attempt=2
outcome=APPLIED
```

Never place raw product descriptions, customer PII, access tokens, or secret-bearing documents into metric labels or uncontrolled logs. Even event IDs may be sensitive depending on the organization; use hashes/tracing IDs and proper retention.

## 26. Workflow for Investigating a Missing or Stale Document

Suppose a user reports Product `SKU-42` was edited yet search still shows the old name:

1. **Verify source:** did MongoDB commit the new version? Query with exact tenant/key/read concern.
2. **Verify event:** does Outbox/CDC contain the new-version event? Is its schema valid?
3. **Verify transport:** is the event in a queue, DLQ, lease timeout, or stuck at a checkpoint?
4. **Verify worker:** was it claimed/ACKed, how many retries, any mapping/authorization errors?
5. **Verify target write:** per-item bulk status, external version conflicts, concrete target index, and document ID.
6. **Verify ordering:** did a stale event overwrite it? Duplicate/replay? Hard delete/tombstone?
7. **Verify search visibility:** real-time `GET` differs from `_search`; are refresh and index aliases right?
8. **Verify query:** tenant filter, published/deleted flags, analyzer, keyword/text matching, and pagination.
9. **Verify caches/UI:** are Redis/CDN/browsers holding stale responses?
10. **Remediate:** replay the missing event/snapshot under version guards; fix mappings/aliases; reconcile on gaps; tune refresh only when it is actually the cause.

If an event was **lost due to retention/oplog gaps**, never pretend retrying the old event ID can still read it. Initiate a **rebuild/catch-up from a valid position** and document affected scope.

## 27. End-to-End Scenario: Changing Categories During a Search Rebuild

**Context:** MongoDB Product `SKU-42` moves from category `A` to `B`, version V18; the system is simultaneously backfilling `products-v2` and updating Cassandra `products_by_category`.

```text
10:00:00 CDC capture checkpoint P0 is persisted.
10:00:01 Backfill reads Product V17, category=A.
10:00:02 MongoDB transaction commits Product V18, category=B
         and outbox event V18.
10:00:03 Live indexer sends V18 into search-v2.
10:00:04 Backfill writes V17 into search-v2.
10:00:05 Cassandra worker inserts row in category=B.
10:00:06 Cassandra worker must delete old row in category=A.
```

### 27.1. Bugs Without Version Protection

If indexer/backfill writes are unconditional, V17 at 10:00:04 overwrites V18. If the Cassandra worker only `INSERT`s into B without `DELETE`ing in A, one Product appears in both categories. If outbox event V18 is read twice, a read model counting category totals via `count += 1` miscounts.

### 27.2. Proper Processing Contract

- **Search:** stable ID + external `sourceVersion` or suitable serialization/barrier; V17 never overwrites V18.
- **Cassandra:** event/snapshot supplies old/new categories or a ledger tracks prior rows; remove/upsert uses idempotency/version policies.
- **Outbox:** V18 commits with source state, surviving worker crashes; event ID never changes across replays.
- **Backfill:** capture started at `P0` before scanning; catches up V18 and other events before cutover.
- **Validation:** source V18/category B; search V18/category B; Cassandra holds B and lacks A; read alias switches to v2 post-cutover.
- **API:** users may see the new category in details before search listings catch up, per published SLOs.

## 28. Integration Testing and Fault Injection

Unit testing mappers is insufficient; test transactions, event delivery, sink version conflicts, refresh visibility, and recovery in suitable environments.

| Scenario | How to Induce | Expected Outcome |
|---|---|---|
| Source write + outbox commit | Update Product V18 in transaction | Both Product V18 and outbox V18 commit together |
| Transaction abort | Throw error between update and outbox insert | Neither half-commits |
| Version conflict | Two writers share `expectedVersion=17` | One wins; conflict classified |
| Dispatcher crash before index | Claim event then kill worker | Lease expires; event reclaimed |
| Dispatcher crash after index ACK | Kill before checkpoint | Safe event replay; zero duplicate docs |
| Bulk partial response | One 429 action, one mapping error | Retry only 429; quarantine mapping error |
| Bulk timeout | Drop response after server processed | `UNKNOWN` outcome; version-safe reconcile/replay |
| Duplicate event | Replay V18 multiple times | Zero duplicate IDs/side effects |
| Out-of-order event | Index V19 then V18 | V18 does not overwrite V19 |
| Snapshot vs. live event | Backfill V17 completes after event V18 | Final target stays V18 |
| Snapshot/CDC gap | Start CDC after scan | Test exposes missed events; not treated as safe |
| Expired resume token | Exhaust log retention | Rebuild/reconcile; never skip lost gap |
| Hard delete during backfill | Delete X after `P0`, before scan ends | Final target lacks X |
| Logical delete | `UPSERT V22`, tombstone `V23`, replay `V22` | Deleted data not resurrected |
| Category changed | Product moves A→B | Cassandra row A removed; row B present |
| Graph relationship changed | Old category→new category | Neo4j has zero orphan edges |
| Redis invalidate race | Reader loads V17, invalidates, then `SET V17` | Version guard/refetch stops stale cache per policy |
| ACL revocation | Source revokes access, search lags | API refuses unauthorized content |
| Wrong alias | Worker writes `products-v2`, query hits `products-v1` | Target mismatch detected |
| Refresh lag | Index ACK precedes search visibility | SLO measures source→visible accurately, not `GET` |
| Rebuild cutover | v2 catches up `P0+`, validates, switches alias | Queries hit right index; live updates continue |
| Reconcile drift | Deliberately delete a target document | Version-guarded repair with audit trail |
| High CDC rate | Concurrent backfill and updates | Zero lost events; queue age within SLO |
| Per-tenant scoping | Same Product ID across two tenants | Zero cross-tenant overwrites/leaks |
| Event schema change | Old consumer receives new schema | Explicit quarantine/compatibility; never silently drop |
| Full replay | Reprocess outbox from old checkpoint | Projection stays accurate at latest state |
| Multi-target partial | Search ACKs, Neo4j fails | Per-target progress; never report whole event done |

### 28.1. Mandatory Test: Zero Gaps During Backfill

```text
Given:
  CDC capture open from P0
  Product X V5 exists

When:
  Backfill scans X V5
  Source commits X V6 mid-scan
  Consumer receives event V6
  Backfill V5 and event V6 arrive at sink deliberately reversed

Then:
  Final search projection is X V6
  Checkpoint advances past V6 only after safe sink processing
  Cutover blocked while gaps/mismatches remain
```

### 28.2. Mandatory Test: Duplicates and Deltas

```text
Given:
  CategoryCount read model = 10
  Event "ProductAddedToCategory" E1 arrives

When:
  E1 redelivered twice due to worker crash after commit

Then:
  CategoryCount increments once via idempotency ledger,
  or read model rebuilds from authoritative source
  => does not become 12 merely from redelivery.
```

Never use snapshot-style `sourceVersion >= currentVersion` to claim all **delta events** were handled if individual deltas affect totals.

### 28.3. Mandatory Test: Source Authorization During Lag Window

```text
Given:
  Product/document currently public V10 in search
  MongoDB revokes access at V11
  Outbox V11 not yet indexed

When:
  User is no longer permitted to download content

Then:
  Stale search hit never leaks content through detail API/LLM
  Trusted-source authorization blocks access
  After catch-up, search queries no longer return the item either
```

## 29. Practical Exercises

**Context:** Build a Java catalog application. MongoDB holds authoritative Products, Elasticsearch serves search, Redis caches `ProductCard`s, Cassandra optimizes per-Category listings, and Neo4j serves Product–Category traversals. New products must become searchable within seconds, with zero cross-tenant leaks, automatic worker recovery on disconnects, and an index rebuild plan.

### Exercise A — Choosing Change Propagation Architecture

Compare dual write, transactional outbox, MongoDB Change Streams, and `updatedAt` polling. For each, describe:

1. The exact moment an event can be lost on process crash.
2. How offsets/checkpoints are persisted.
3. How hard deletes are detected.
4. Complexity under multi-document source transactions.
5. Preconditions for rebuilding without dropping live updates.

Justify choosing one approach for Product and a fallback when CDC history exceeds retention.

### Exercise B — Implementing Outbox in Java

Using MongoDB Java driver or Spring Data MongoDB:

- `renameProduct(expectedVersion, newName)` must update Product and insert outbox inside one transaction.
- Stable `eventId`, business key, `aggregateVersion`, `schemaVersion`, tenant.
- Out of two concurrent updates sharing `expectedVersion`, only one succeeds.
- Test that transaction abort leaves no half-written state.
- Dispatcher with leases/retries/cancellation and durable checkpoints.
- Never publish emails/search/indexes inside the transaction callback.

### Exercise C — Building Initial Index and Catch-Up

Corpus of 1,000,000 Products under continuous updates:

```text
P0: CDC capture begins
Scan: 10 minutes
Events during scan: 80,000
Cutover target: products-v2
```

Design snapshot/backfill steps, chunking, checkpoints, replay, version guards, verification, and read-alias switching. Test event V19 arriving before snapshot V18 and hard deletes mid-scan. Identify retention/oplog conditions under which the workflow cannot complete as planned.

### Exercise D — Redis, Cassandra, and Neo4j Projections

Product X moves `category A → B` and sets `published=false`. Each store needs:

- Redis: cache invalidation/update resisting reader-race regression.
- Cassandra: deleting row A and inserting row B by partition key.
- Neo4j: updating nodes/edges without leaving stale edges behind.
- Search: updating category, `published`/`deleted`, stopping late events from overwriting.

Design event payloads or authoritative snapshot fetches sufficient for each target, plus reconciliation criteria.

### Exercise E — Handling Partial Bulks and Timeouts

Bulk of 4 actions:

```text
A -> success
B -> HTTP 429 item error
C -> mapping error
D -> version conflict 409
```

Specify which operations retry, which go to quarantine, and which require reconciliation. Next simulate **losing the entire bulk response**, explain why per-item lists are unavailable then, and propose a replay/version-safe strategy.

### Exercise F — Deletes and Access Revocation

V22 `UPSERT`, V23 `DELETE`/`UNPUBLISH`, then V22 arrives late. Propose logical tombstones, external versions/ledgers, version retention durations, and source authorization models. Write a test proving users cannot access revoked content even while search lags.

### Exercise G — SLOs and Reconciliation

Define three metrics:

```text
source_to_index_ack
source_to_search_visible
reconciliation_mismatch_rate
```

Build a tenant/category dashboard with sensible label cardinality, alerting when oldest outbox events breach SLOs, mapping errors spike, or index versions lag source persistently. Write a job repairing missing/orphan documents with version guards without clobbering newer data.

### Exercise H — Architecture Interview Scenario

Answer: "Why shouldn't the API write to Elasticsearch right after MongoDB and treat both as committed if no exception is thrown?" Describe at least three failure windows, the outbox/CDC alternative, at-least-once semantics, rebuild strategies, and latency/complexity trade-offs.

**Grading criteria:** Solutions must protect against **lost changes**, **version regressions**, **broken deletes/revocations**, **gaps during rebuilds**, **false success after partial/unknown outcomes**, and provide **reconciliation proof** between source and projections.

## 30. Common Mistakes

1. **Dual-writing two DBs and calling it a transaction.** No shared atomic commit exists.
2. **Writing search first, MongoDB second to "be safe".** Merely flips the failure window's direction.
3. **Marking outbox processed right when the HTTP request sends.** Crashes/lost ACKs lose events.
4. **Checkpointing CDC before sink processing.** Crashes can skip events.
5. **Assuming CDC tokens remain valid forever.** History retention is finite.
6. **Using `updateLookup` as an immutable snapshot at event time.** Can read a newer version.
7. **Scanning the whole source before opening CDC.** Creates a gap between scan and live updates.
8. **Rebuilding into a live index without version guards.** Old snapshots overwrite newer events.
9. **Checking only equal document counts.** Missing and extra items can cancel out.
10. **Ignoring hard deletes.** Orphan documents linger in the index.
11. **Hard-deleting search then replaying an old `UPSERT`.** Can resurrect once version history expires.
12. **Using source timestamps as sole business order.** Clock skew and concurrent commits break order.
13. **Storing `sourceVersion` in JSON while writing unconditionally.** No CAS enforcement.
14. **Treating every version conflict as success.** Can hide other bugs or corrupt data.
15. **Dropping delta events because a higher version arrived.** Loses count/ledger effects.
16. **Bulk HTTP 200 equals "all items indexed".** Must inspect per-item status.
17. **Index ACK equals immediately search-visible.** Refresh is a separate boundary.
18. **Omitting tenant filters during reindex/migration.** Can leak data across tenants.
19. **Using search as source of truth for inventory or access rights.** Projections can be stale.
20. **Neglecting `schemaVersion`.** Consumers misparse evolving event formats.
21. **Updating new category only without deleting old category.** Cassandra/Neo4j retain orphan data.
22. **Assuming Redis invalidation guarantees freshness.** Concurrent readers can refill stale data afterward.
23. **Treating MongoDB change streams as infinite event logs.** Oplog retention and invalidation must be handled.
24. **Unthrottled throughput during backfill.** Source and sink overload.
25. **Scaling consumers on backlog when the sink is the bottleneck.** Causes retry storms and rising latency.
26. **Quarantining mapping errors without alerts/repair.** Projections stay permanently incomplete.
27. **Not tracking per-target progress.** One failing projection gets hidden by job-level "success".
28. **Switching read aliases while forgetting write routing.** New index immediately goes stale post-cutover.
29. **Rolling back aliases to old indexes without catching up live events.** Serves stale data.
30. **Skipping reconciliation because of at-least-once.** At-least-once does not guarantee mappers and routing are bug-free.
31. **Dumping secrets/PII into search indexes for query convenience.** Widens data-leak surface.
32. **Omitting crashes/timeouts/out-of-order from integration tests.** Happy paths do not prove correctness.

## 31. Pre-Production Checklist for Search Indexes or Read Models

- [ ] Identified authoritative source for every business field and access control.
- [ ] Verified a real query/access need justifies a projection over querying the source directly.
- [ ] Document/read-model IDs are stable, tenant-scoped, and never duplicate on retries.
- [ ] Mapping contains only required fields, never copying secrets/PII unintentionally.
- [ ] `sourceVersion`, `schemaVersion`, and event/operation IDs defined per contract.
- [ ] Chose replay-capable outbox or CDC rather than relying on dual writes as transactions.
- [ ] Outbox committed **together** with source mutations inside supported transactions.
- [ ] CDC positions/resume tokens stored durably, handling history retention/invalidation.
- [ ] Checkpoints never advance before sink processing or durable recovery handoff.
- [ ] Strategies in place for duplicates, out-of-order events, and unknown-outcome timeouts.
- [ ] Target writes use version guards/conditional updates or proven single-writer per key.
- [ ] Delta read models have dedup ledgers/atomic state or reliable rebuild sources.
- [ ] Every bulk response checked per item; only transient-error subsets retried.
- [ ] Mapping/schema errors never retry endlessly and have quarantine/alerts/owners.
- [ ] Batch bytes, rates, in-flight counts, queue lengths, and deadlines bounded.
- [ ] Initial backfill starts from a valid CDC position without snapshot→stream gaps.
- [ ] Backfill and live CDC prevent stale snapshots from overwriting newer events.
- [ ] Deletes/revocations backed by tombstones/ledgers and source authorization policies.
- [ ] Hard deletes handled across both late replays and rebuilds.
- [ ] Read models updated for both old and new keys when partitions/categories/relationships change.
- [ ] Cache invalidation guarded against stale-refill races causing persistent bad data.
- [ ] Distinguished source commit, target index ACK, and search refresh visibility.
- [ ] Freshness SLOs defined via p95/p99/oldest event age and real query criteria.
- [ ] Reconciliation checks counts/IDs/versions/hashes with explicit scope and watermarks.
- [ ] Repair/replay uses the exact same version guards as live consumers.
- [ ] Rebuilds target a new physical index, validate, and cut over read aliases with rollback plans.
- [ ] Post-cutover, write routing and live consumers continue updating the active index.
- [ ] Outbox/CDC, indexers, and targets have metrics, tracing, DLQs, and alerts.
- [ ] Integration tests cover transaction aborts, duplicates, out-of-order, partial bulks, lost ACKs, deletes, rebuild/cutover.
- [ ] Tested tenant isolation and access revocation during projection lag windows.
- [ ] Do not consider authoring-stage material already academically/production-validated.

**Completion criteria:** When asked to "build a search index or read model from a primary datastore", you should be able to explain **(1)** why separate sources of truth and projections are needed, **(2)** how to capture changes via outbox/CDC without misses during crashes or snapshot→live handoffs, **(3)** how Java handles duplicates/out-of-order/timeouts via IDs/versions/conditional writes, **(4)** how to sync inserts/updates/deletes to Elasticsearch, Redis, Cassandra, or Neo4j per access pattern, and **(5)** how to measure freshness, reconcile, and rebuild/cut over safely. A search index is trustworthy not because every write is instantaneously synchronous, but because the system has **explicit consistency contracts, observable progress, and provable recovery paths**.
