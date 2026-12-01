# Synchronizing Search Indexes, Caches, or Derived Read Tables

In a NoSQL system, primary data is typically designed to **write accurately and enforce business invariants**, while users need many different ways to read it: full-text search, attribute filtering on products, listing a customer's orders, viewing statistics, or reading pre-aggregated results in milliseconds.

We can build **derived read models** from the source data:

- **Search indexes**: Elasticsearch/OpenSearch, MongoDB Search, or a dedicated vector/full-text index.
- **Caches**: Redis, local Java caches, CDN/edge caches.
- **Derived read tables/collections**: `orders_by_customer`, `product_catalog_view`, `sales_daily`, `inventory_public_view`, materialized projections.
- **Replicas serving other systems**: analytics, recommendations, notification preferences, or reporting stores.

The challenge is that source data may have committed while the index, cache, or read table has not caught up. An event might be delivered repeatedly, arrive out of order, get lost due to retention, or process successfully right before a worker crashes. When schemas evolve, new indexes deploy, or sensitive data is deleted, the difficulty grows further.

**Change Data Capture (CDC)** and **domain events** are two avenues for moving committed changes from a source to read models. Making that path reliable requires more than “listen to an event and update Redis”—it requires designing **event contracts, checkpoints, idempotency, version guards, initial snapshots, replays, tombstones, backpressure, monitoring, and reconciliation**.

This lesson belongs to the **Events and CDC** chapter, **NoSQL Database** module. The goal is to design and evaluate a **source of truth → event stream → search/cache/read model** pipeline, while clearly distinguishing **committed at the source** from **visible in the projection**.

> **Core principle:** Derived data is a **potentially lagging, rebuildable projection** of an authoritative source. Never treat successful event publication as proof that a read model has updated, and never rely on a stale read model to enforce transactional invariants.

---

## 1. Why Are Derived Read Models Necessary?

A NoSQL collection for writing orders might be keyed by `orderId`:

```json
{
  "_id": "order-1001",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "status": "PAID",
  "totalMinorUnits": 125000,
  "createdAt": "2026-11-14T08:00:00Z"
}
```

Point updates by `_id` are fast and easy to guard with CAS/transactions. Yet the product also wants to:

1. Search orders by product name or order notes.
2. List the 20 newest orders for a customer.
3. View daily revenue totals.
4. Display order statuses on a multi-user dashboard.
5. Recommend related products.

A single schema/index may not be optimal for every read path; many queries also demand joins, aggregations, or a specialized search engine.

### 1.1. Read Models Are Organized Around Access Patterns

```text
              Orders / Products NoSQL
                   source of truth
                         |
                  committed change
                         |
                  event / CDC stream
                   /       |        \
                  v        v         v
             Search      Redis     Read tables
              index      cache      / views
                  \        |         /
                   \       |        /
                        APIs
```

Each destination optimizes a different access pattern. In exchange, we pay the cost of **data duplication and update synchronization**.

### 1.2. Do Not Call Everything a “Replica” in the Same Sense

A database replica typically participates in a replication protocol with defined semantics. An asynchronously updated search index or Redis cache is an **application-level projection**, not automatically part of the source database's quorum or transactions.

---

## 2. Source of Truth and Projections

A design must clearly identify the **authoritative source** (*source of truth*) for each fact.

| Fact | Typical authoritative source | Possible derived models |
| --- | --- | --- |
| Is the order paid? | Orders/payment ledger/provider per contract | Customer order list, dashboard |
| True inventory | Inventory authority | Product listing cache |
| Product title/description | Product database | Search index, CDN, Redis |
| Document read permission | Authorization/document source | Search filter/index, local cache |
| Daily order count | Events/Orders source or ledger | Daily reporting table |
| Document embedding | Canonical content + model/version | Vector index |

A derived model may serve **a specific read API**, yet that does not grant it authority to decide all business operations.

### 2.1. Freshness Contracts

Product search may tolerate a few seconds of lag, whereas revoking read permission on a document may require immediate enforcement at access time. Never apply **a single eventual consistency policy** to every field.

### 2.2. Source Availability Differs from Projection Availability

The search index may go offline while the source keeps accepting writes; conversely, the source may fail while the cache still holds an older entry. APIs must specify whether to return stale, pending, or unavailable responses, or fall back to the source per business contract.

---

## 3. Four Common Synchronization Approaches

| Approach | Signal source | Advantages | Limitations |
| --- | --- | --- | --- |
| **Direct dual write** | App writes DB then calls search/cache | Easy to start | Window for lost/extra updates |
| **Domain event + transactional outbox** | App commits state and outbox event in one local tx | Captures business meaning, preserves intent on commit | Relay may publish duplicates |
| **CDC from log/change stream** | Connector observes committed mutations | Less coupling to write code, tracks source data | Schema/raw changes, retention, resume, snapshots |
| **Periodic full rebuild/polling** | Re-queries source data | Easy to reconcile and fix drift | High latency and scan load; can miss changes between scans if poorly designed |

These can be combined: **outbox + CDC relay + consumer**, or **direct CDC + periodic rebuild for reconciliation**.

### 3.1. Domain Events Differ from Raw Database Changes

`OrderCancelledByCustomer` carries business meaning; a CDC update such as `status: PENDING → CANCELLED` may not reveal the cause: customer cancellation, admin cancellation, or fraud prevention.

When consumers need **business semantics**, domain events durably recorded in the same transaction are clearer. When only syncing field values, CDC may suffice.

---

## 4. Dual Writes: The Synchronization-Loss Window

Dangerous pattern:

```java
orderRepository.updateStatus(orderId, "PAID");
searchClient.updateOrder(orderId, "PAID");
```

If the application crashes between the two calls:

```text
Orders DB commit: PAID
           |
           X  process crash
           |
Search index still: PENDING
```

Reversing the order still fails:

```text
Search index: PAID
           |
           X  DB write abort
           |
Orders DB still: PENDING
```

Adding try/catch blocks or majority writes on Orders DB **does not create cross-system atomicity**.

### 4.1. Two Calls Do Not Form a Transaction

Even when both search and Orders DB have replicas, they **do not share a commit protocol**. A transaction only protects resources actually enlisted within a supported scope.

### 4.2. You Cannot Infer Visibility from an HTTP ACK

`searchClient.update` returning success may only mean the engine accepted the write; when the index becomes searchable, which replicas see it, and the refresh interval are **the destination's own contract**.

---

## 5. Transactional Outbox: Committing Data and Sync Intent Together

**Transactional outbox** persists the event in the same local transaction as the business change:

```mermaid
sequenceDiagram
    participant API as Product API
    participant DB as Source NoSQL
    participant Relay as Outbox relay
    participant Bus as Broker
    participant Search as Search consumer
    API->>DB: Local transaction: update Product + insert Outbox
    DB-->>API: Commit
    Relay->>DB: Read committed Outbox
    Relay->>Bus: Publish ProductUpdated(E)
    Bus-->>Relay: Ack
    Relay->>DB: Mark E published
    Bus->>Search: Deliver E
    Search->>Search: Apply with version guard
    Search-->>Bus: Ack/checkpoint
```

**Core guarantee:** within the transaction scope supported by the database, every committed source change has its **corresponding event-emission intent** durably stored.

### 5.1. Why Can Events Be Sent Multiple Times?

The relay may publish successfully and die before writing `published=true`. On restart, it sees the event still pending and publishes again.

Thus an outbox normally provides **at-least-once publication**, not automatic exactly-once effects across every destination.

### 5.2. When Local Transactions Do Not Span Multiple Records

Some NoSQL databases atomically update a single document yet lack multi-document transactions under the current topology. Consider **embedding pending events inside the same aggregate update**, using appropriate logs/CDC, or another protocol. You must prove state and intent commit in **one real atomic unit**.

### 5.3. Outbox Events Should Not Carry All PII

Events should carry minimal required data, IDs, and versions. Never copy tokens, payment cards, or full sensitive profiles into the broker just for consumer convenience.

---

## 6. CDC: Reading Committed Changes Instead of Self-Publishing

**Change Data Capture** captures events from changes inside the source database.

Common forms:

- MongoDB change streams on supported deployments.
- DynamoDB Streams emitting item mutation records per configuration.
- Cassandra CDC on supported versions/configs, typically needing a log/commitlog processing pipeline.
- Relational database log-based CDC (for architectural comparison).
- Connectors forwarding changelogs to Kafka or similar brokers.

### 6.1. Information CDC Typically Provides

Depending on engine and configuration:

- Mutation type: insert, update, replace, delete.
- Namespace/table/collection.
- Document/item identifying key.
- Log position, offset, or resume token.
- Some changed fields.
- Before/after images if storage capabilities and APIs support them.
- Transaction metadata, timestamps, or sequences.

**Not every system returns full before/after images, a global order, or infinite replay.**

### 6.2. CDC Is a Data Source, Not a Business Engine by Itself

If an order changes `status` to `PAID`, the connector sees that mutation, yet may not know whether payment was captured or merely authorized. Consumers must understand the schema and domain contract.

### 6.3. CDC Also Needs Resume and Checkpoints

If a connector crashes after applying an event to search yet before committing its offset, the event replays. Sinks need idempotency/version guards just as with a broker.

---

## 7. Pipeline Map: Multiple Layers, Multiple ACK Points

```text
Source commit
    |
    v
CDC connector receives change
    |
    v
Broker writes message
    |
    v
Consumer receives message
    |
    v
Search/Redis/read-model receives update
    |
    v
Index searchable / cache visible
    |
    v
API actually reads the new version
```

Each milestone is a distinct fact:

1. **Committed source**: canonical data is in effect.
2. **Captured**: connector observed the change.
3. **Published**: broker accepted the event.
4. **Consumed**: worker received the event.
5. **Applied**: sink confirmed durable mutation per contract.
6. **Visible**: search/read queries observe the mutation, potentially lagging behind applied.
7. **Business-ready**: results comply with API permissions and freshness.

### 7.1. Name Metrics Accurately

`time-to-publish` is not `time-to-search-visible`; `consumer lag=0` does not guarantee the index has refreshed to be searchable.

### 7.2. Do Not Return “Index Updated” When Only an Event Was Written

If a customer expects “edit product then search immediately,” the API must use canonical reads, minimum revisions, or wait for index visibility per contract—or explicitly return **indexing pending**.

---

## 8. An Event Envelope Sufficient for Replay and Reconciliation

Example **state-carrying post-update event**:

```json
{
  "eventId": "evt-product-001-v82",
  "eventType": "ProductUpserted",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "aggregateType": "Product",
  "aggregateId": "sku-001",
  "aggregateRevision": 82,
  "occurredAt": "2026-11-14T08:00:00Z",
  "correlationId": "req-339",
  "payload": {
    "name": "Wireless Headphones",
    "categoryId": "audio",
    "publicPriceMinorUnits": 125000,
    "isPublic": true
  }
}
```

### 8.1. Role of Each Field

| Field | Role |
| --- | --- |
| `eventId` | Deduplicates a single logical event |
| `eventType` | Tells consumer upsert/delete and semantics |
| `schemaVersion` | Distinguishes event schema versions |
| `tenantId` | Data scope and routing; must be authenticated at source |
| `aggregateId` | Key of the logical object being projected |
| `aggregateRevision` | Prevents stale events from regressing the same aggregate |
| `occurredAt` | Descriptive/event timestamp, not always reliable order |
| `correlationId` | Traces requests/workflows |
| `payload` | Explicitly defined snapshot or delta |

### 8.2. `eventId` Does Not Replace `aggregateRevision`

The same event can be redelivered multiple times → `eventId` deduplicates it.

Two distinct events for the same product can arrive out of order → `aggregateRevision` determines which event is newer when monotonically issued by an authority.

### 8.3. Never Fabricate Revisions from Client Clocks

When nodes have clock skew, `updatedAt` cannot guarantee ordering. For state needing source-authoritative last-write-wins, use authority-issued revisions/log sequences and conditional writes.

### 8.4. Keys Must Be Namespaced

In multi-tenant systems, `sku-001` can exist in two tenants. Sink keys and version guards must explicitly scope by `(tenantId, aggregateId)` or protected global IDs.

---

## 9. Snapshot Events vs. Delta Events

Two styles of derived updates exist:

### 9.1. Full-State / Snapshot Events

```json
{
  "type": "ProductUpserted",
  "revision": 82,
  "payload": {
    "name": "Headphones A",
    "category": "audio",
    "isPublic": true
  }
}
```

The consumer can **replace the projection** if the incoming revision is newer.

Advantages: easy to make idempotent by version, easy to handle out-of-order events when projections only need the latest state.

Cost: larger payloads; older events might carry PII; requires schema compatibility.

### 9.2. Delta Events

```json
{
  "type": "ProductPriceChanged",
  "revision": 82,
  "payload": {
    "oldPriceMinorUnits": 130000,
    "newPriceMinorUnits": 125000
  }
}
```

Advantages: small, explicit operations, useful for audits and aggregations.

Drawback: if revision 81 is missing, applying revision 82 alone may be insufficient to reconstruct accurate state. Consumers need **gap detection, replay, or fetching the canonical snapshot**.

### 9.3. Do Not Arbitrarily Mix Both Styles

An `OrderIncremented` event requires addition; an `OrderSnapshot` event requires replacement. If a consumer treats both as replace/upsert, derived data becomes corrupt without throwing any exception.

---

## 10. Delivery Semantics: At-Most-Once, At-Least-Once, Exactly-Once

| Model | Meaning | Impact on projections |
| --- | --- | --- |
| At-most-once | Does not reliably retry when ACKs are lost | Updates can be missed |
| At-least-once | Resends until processing is confirmed | Same event can arrive multiple times |
| Exactly-once within a supported scope | Producer/stream/state has a protocol avoiding duplicate processing within that scope | Does not automatically cover Redis/search/HTTP side effects |

### 10.1. The Classic Failure Loop

```text
Consumer receives E82
      |
      v
Search upserts rev82 successfully
      |
      X  Worker crashes before broker ACK
      |
      v
Broker redelivers E82
```

The consumer must be able to re-run E82 without corrupting data.

### 10.2. Practical Approach: At-Least-Once + Idempotent Sink

Use:

- Event ID deduplication.
- Revision guards when replacing snapshots.
- Sink transactions/conditional updates where supported.
- Replay and reconciliation.

No need to pretend the network will ever deliver strictly once.

---

## 11. Event Ordering: Per-Key, Not Cluster-Wide by Default

A product mutates:

```text
v80 -> v81 -> v82 -> v83
```

With multi-partition brokers, parallel workers, or independent retries, the sink might receive:

```text
v80, v82, v81, v83
```

### 11.1. Choosing a Partition Key

For a product projection, the broker key should usually be based on:

```text
tenantId + ":" + productId
```

so events for the same aggregate have a path to stay ordered within **partition and producer protocol scope**. However, reconnects, retries, cross-topic flows, and multiple producers still require dedicated ordering checks.

### 11.2. Do Not Confuse Receive Order with Commit Order

Consumer `receivedAt` tells when a worker received a message, not which mutation committed first in a distributed database.

### 11.3. Is Global Ordering Necessary?

Most read projections only require ordering **within one aggregate**. A global total order across all products creates bottlenecks and is unnecessary.

---

## 12. Blocking Stale Updates from Overwriting Newer State

Suppose the index already holds:

```json
{
  "productId": "sku-001",
  "sourceRevision": 83,
  "name": "Newer Headphones"
}
```

An older event E82 arrives late:

```json
{
  "productId": "sku-001",
  "sourceRevision": 82,
  "name": "Older Headphones"
}
```

If the worker writes `name` unconditionally, search gets **downgraded**.

### 12.1. Rule for Snapshot Projections

```text
IF incomingRevision > storedSourceRevision:
    replace projected state
ELSE IF incomingRevision == storedSourceRevision:
    accept as duplicate only if same logical content/event
ELSE:
    ignore stale event
```

### 12.2. Guards Must Execute at the Sink

A worker reads `storedVersion=81`, sees E82 is newer, and prepares to write—meanwhile another worker writes E83. If the guard is only a **client-side check before an HTTP call**, E82 still overwrites E83 backward.

You need **atomic compare-and-set, external versioning, scripted updates, or true serialization** at the destination.

### 12.3. Revisions Are Not Created Automatically by Reading CDC

If source documents lack a revision or the stream provides no suitable ordering, design **source-backed commit sequences/operation ordering** rather than synthesizing versions from process-local counters.

---

## 13. Java 17: Revision-Idempotent Projection

The following pure Java example models an **in-memory projection** to illustrate version guards. Production requires a database/search sink enforcing guards **atomically in storage**, not just in one worker's map.

```java
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public final class VersionedProjectionDemo {
    record Key(String tenantId, String productId) {}
    record Event(
        String eventId,
        Key key,
        long revision,
        boolean deleted,
        String title
    ) {}
    record State(
        long sourceRevision,
        boolean deleted,
        String title,
        String lastEventId
    ) {}

    private final ConcurrentHashMap<Key, State> view =
        new ConcurrentHashMap<>();

    public State apply(Event event) {
        Objects.requireNonNull(event);
        if (event.revision() <= 0) {
            throw new IllegalArgumentException(
                "Revision must be positive"
            );
        }

        return view.compute(event.key(), (key, current) -> {
            if (current != null
                    && current.sourceRevision() > event.revision()) {
                return current; // Stale event.
            }
            if (current != null
                    && current.sourceRevision() == event.revision()) {
                if (!current.lastEventId().equals(event.eventId())) {
                    throw new IllegalStateException(
                        "Same revision, different event"
                    );
                }
                return current; // Redelivery of same event.
            }

            return new State(
                event.revision(),
                event.deleted(),
                event.deleted() ? null : event.title(),
                event.eventId()
            );
        });
    }

    public static void main(String[] args) {
        var store = new VersionedProjectionDemo();
        var key = new Key("tenant-a", "sku-001");

        store.apply(new Event("e83", key, 83, false, "New"));
        store.apply(new Event("e82", key, 82, false, "Old"));
        store.apply(new Event("e83", key, 83, false, "New"));

        System.out.println(store.view.get(key));
        // sourceRevision=83, title=New.
    }
}
```

### 13.1. Intended Semantics

- Events for the same logical object are compared by revision.
- Stale events are ignored.
- Repeated deliveries with the same ID leave state unchanged.
- Events with the same revision but different IDs are treated as an **invariant violation in this example**, requiring investigation.

### 13.2. Limitations

- `ConcurrentHashMap` is non-durable; never use it as a production projection.
- No broker checkpoints.
- No gap handling for delta events.
- No TTL, ACLs, or index refreshes.
- Databases may use composite versions/epochs, not always a single `long`.
- If a source allows multiple concurrent branches, never assume a scalar revision yields a valid total order before conflict resolution.

---

## 14. Deletes and Tombstones: The Easiest Part to Get Wrong

Deleting a product at the source must ensure the product **disappears** from search/caches/read models per policy. However, a delete event can arrive before an older upsert.

```text
T0: Product v15 exists.
T1: ProductDeleted v16 applied, index deletes document.
T2: ProductUpserted v15 arrives from DLQ replay.
```

If the worker sees the target has **no document** and upserts v15 unconditionally, the deleted record **resurrects**.

### 14.1. Tombstones

Instead of erasing revision metadata completely, store:

```json
{
  "tenantId": "tenant-a",
  "productId": "sku-001",
  "sourceRevision": 16,
  "deleted": true
}
```

An older event v15 is blocked by the `sourceRevision=16` guard.

### 14.2. Physical Deletion and Blocking Resurrection

A search index may require physical deletion for privacy/cost. In that case, maintain a **high-watermark/version ledger** in another durable/authoritative store or ensure the replay horizon never exceeds tombstone retention.

### 14.3. Tombstone Retention

If an event from six months ago can still replay while tombstones are kept for only 24 hours, resurrection risk remains. Set tombstone and deduplication retention **to cover replays, backup/restores, DLQs, and CDC retention**.

### 14.4. Delete Events Should Carry IDs and Versions

A delete containing only `{"productId":"sku-001"}` is hard to compare against subsequent upserts. Include `aggregateRevision`, tenant scope, and delete reason/category when needed.

### 14.5. Permissions and Legal Compliance

Deletions can stem from privacy mandates; delayed deletion in search/caches may be unacceptable. Enforce **read-path suppression/denylists or authoritative permission checks** while index cleanup is still in flight.

---

## 15. When Only Delta Events Exist: Handling Gaps

Suppose a consumer applied revision 20 of a counter, then receives revision 22 without revision 21.

If event 22 is:

```json
{
  "type": "CounterIncremented",
  "delta": 1,
  "revision": 22
}
```

applying 22 before 21 corrupts results when later transitions depend on earlier state or when event 21 was lost altogether.

### 15.1. Gap Detection

```text
expectedRevision = storedRevision + 1

incomingRevision == expectedRevision -> apply
incomingRevision > expectedRevision  -> gap; buffer/replay/refetch
incomingRevision <= storedRevision  -> duplicate/stale
```

### 15.2. Snapshot Replacement Differs from Delta Accumulation

If event 22 carries the **entire post-commit state**, you can apply v22 directly via the version guard and skip v21 (for projections needing only latest state). If event 22 is a **delta**, you must not skip v21 if its effect matters.

### 15.3. Deduplication When Aggregating Across Multiple Keys

A `sales_daily` table summing revenue across many orders cannot merely store `lastRevision` of **one order** and add totals freely. It needs deduplication on **event ID / order transition ID** plus atomic total updates, or recomputation from the source.

---

## 16. Bootstrapping a New Projection: Snapshot + Live Stream

A new search index starts empty while the source holds millions of documents. Listening to CDC from “now” leaves the index **missing historical data**. Simply scanning the whole source **misses updates occurring after the scan passes**.

You need **snapshot + streaming catch-up**.

### 16.1. Dangerous Race Window

```text
T0: Snapshot scanner reads product P = revision 7
T1: Source commits P = revision 8
T2: CDC consumer starts from "now"
T3: Scanner writes P v7 into search
```

Event v8 occurred before CDC started and is **never re-read**. The index stays stuck at v7 indefinitely.

### 16.2. A Conceptually Safe Strategy

1. Establish a **stream position/checkpoint** early enough not to miss writes during the snapshot.
2. Scan source snapshot data consistently or with verifiable versions/watermarks.
3. Write snapshot rows/docs with revisions and guards.
4. Replay all changes from the saved checkpoint.
5. Only after the consumer catches up to the milestone/lag SLO, mark the projection ready to serve.
6. Transition to continuous streaming.

### 16.3. The Source Must Support Proper Handoff

There is no single method across all NoSQL engines. Capturing a consistent snapshot paired with a log offset may require:

- A connector supporting initial snapshot + catch-up.
- Engine-guaranteed snapshot timestamps/log positions.
- Starting the stream before scanning and retaining enough events to replay.
- A coordination protocol between snapshot and CDC using version guards.

**Merely calling `Date.now()` as an offset is insufficient** unless engine log positions/visibility tie strictly to that timestamp.

### 16.4. Retention Must Be Long Enough

If a snapshot takes 8 hours while CDC logs retain only 3 hours, the connector can lose the replayable range. Increase retention, speed up snapshots, use partitioned snapshots, or restart from a safe point.

---

## 17. Gap-Free, Duplicate-Safe Bootstrapping: Three Strategies

| Strategy | Idea | What must be proven |
| --- | --- | --- |
| **Connector native snapshot** | Connector coordinates snapshot + log | Version support, consistency, offsets, restarts |
| **Stream-before-scan** | Capture/log changes first, then scan source | Can replay/merge by revision with zero time gaps |
| **Rebuild from immutable log** | Replay entire event history to reconstruct | Log holds sufficient data, retention, schema evolution |

### 17.1. Duplicate Events Are Less Dangerous Than Missing Events with an Idempotent Sink

During snapshot + replay, the same product may be applied twice. With a version guard, duplicates are relatively easy to handle. A **missed** update leaves no self-healing signal without reconciliation.

### 17.2. Source Snapshots May Not Be Atomic Across Partitions

Scanning across multiple shards over several minutes can observe different points in time. You must identify per-row revisions and apply changes cleanly, or use engine-supported consistent snapshots.

### 17.3. Do Not Route Service Traffic Too Early

Switching all search traffic onto a new index holding only 20% of products makes most results vanish. Enforce **coverage/watermark/lag gates** before cutover.

---

## 18. Do CDC Change Events Carry Enough Payload?

A CDC update might only report changed fields, for example:

```json
{
  "operationType": "update",
  "documentKey": {"_id": "sku-001"},
  "updateDescription": {
    "updatedFields": {"price": 125000}
  }
}
```

If the search projection also needs `title`, `category`, and `isPublic`, a patch alone is insufficient when the consumer lacks prior state.

### 18.1. Three Options

1. **Full-document events** from an outbox/source.
2. **Ordered patches** when a baseline and gap handling exist.
3. **Fetch the canonical document** by ID during event processing, with version/visibility checks.

### 18.2. Fetching Latest Differs from the Event-Time After-Image

If a consumer receives event revision 7 and queries the source at revision 9, the fetch returns **revision 9 state**. That may be fine for latest-state projections, yet unsuitable when reconstructing step-by-step transitions or audit records.

### 18.3. Deletes Cannot Fetch an After-Document

Once a record is deleted, consumers need event metadata/tombstones or log lookups. You cannot always query the source for a vanished document.

---

## 19. MongoDB Change Streams: A Practical Example

Example using `mongosh` on a **replica set or sharded cluster supporting change streams**, inside an isolated lab environment.

```javascript
const lab = db.getSiblingDB("cdc_projection_lab");
const collection = lab.products;

const stream = collection.watch(
  [],
  {
    fullDocument: "updateLookup"
  }
);

while (stream.hasNext()) {
  const change = stream.next();

  printjson({
    resumeToken: change._id,
    operationType: change.operationType,
    documentKey: change.documentKey,
    fullDocument: change.fullDocument,
    updateDescription: change.updateDescription
  });

  // Illustrative consumer only; does not write to a sink yet.
  // Real apps must persist checkpoints via appropriate APIs.
}
```

### 19.1. Triggering Changes from Another Session

```javascript
const lab = db.getSiblingDB("cdc_projection_lab");

lab.products.insertOne({
  _id: "sku-001",
  tenantId: "tenant-a",
  revision: 1,
  title: "Headphones A"
});

lab.products.updateOne(
  { _id: "sku-001", revision: 1 },
  {
    $set: { title: "Headphones B" },
    $inc: { revision: 1 }
  }
);

lab.products.deleteOne({ _id: "sku-001" });
```

### 19.2. Limitations of This Example

- `watch()` is a long-lived stream; do not run it in a production terminal without lifecycle/cancellation management.
- `updateLookup` may observe the **current version at lookup time**, not necessarily the exact after-image of that specific mutation event.
- Resume tokens have semantics and lifetimes tied to oplog/change-stream history; manage restarts and retention.
- Delete events typically have no current `fullDocument` usable as an upsert.
- On worker crash, resume from the token **durably persisted after sink application**.
- `operationType` and payloads vary by change type and engine version.
- Never assume a raw collection scan plus change stream automatically forms a safe snapshot/stream handoff without a protocol.

### 19.3. Separating Observability from Business Effects

`printjson()` only proves the stream client **observed the change**, not that search/caches/read tables updated.

---

## 20. MongoDB Outbox: Source Mutation and Event in One Transaction

The next example assumes the product already exists with `revision: 7`. The MongoDB deployment must support multi-document transactions.

```javascript
const session = db.getMongo().startSession();
const sdb = session.getDatabase("cdc_projection_lab");

try {
  session.startTransaction({
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });

  const updated = sdb.products.updateOne(
    {
      _id: "sku-001",
      revision: 7
    },
    {
      $set: {
        title: "Headphones A New Version"
      },
      $inc: { revision: 1 }
    }
  );

  if (updated.matchedCount !== 1) {
    throw new Error("Version conflict");
  }

  sdb.outbox.insertOne({
    _id: "product-sku-001-rev8",
    eventType: "ProductUpdated",
    aggregateId: "sku-001",
    aggregateRevision: 8,
    status: "READY",
    createdAt: new Date(),
    payload: {
      title: "Headphones A New Version"
    }
  });

  session.commitTransaction();
  print("Committed product + outbox");
} catch (error) {
  // Abbreviated demo: production handles transaction/commit errors
  // with TransientTransactionError and
  // UnknownTransactionCommitResult per driver guidelines.
  print(error.message);
  try { session.abortTransaction(); } catch (_) {}
} finally {
  session.endSession();
}
```

### 20.1. Additional Guarantees Needed

- Source document has `revision: 7` and the event ID does not already exist.
- API-level idempotency so retrying after an unknown commit does not apply a duplicate logical update.
- Publisher/CDC relay reads only committed outbox records.
- Event schema/version matches the mutation.
- Destination guards against stale events and handles deletions.
- Never assume a transaction commit timeout is a definite failure.

### 20.2. When Source Versions Are Assigned Across Multiple Writers

Ensure `revision` increments via an **atomic conditional update** or writer-authority protocol. If two writers compute `newRevision = oldRevision + 1` from stale reads and write unconditionally, event versions are no longer trustworthy.

---

## 21. Syncing Search Indexes: What Projection Does Search Need?

Source product document:

```json
{
  "_id": "sku-001",
  "tenantId": "tenant-a",
  "name": "Wireless Headphones",
  "description": "Noise cancelling, long battery",
  "categoryId": "audio",
  "status": "ACTIVE",
  "priceMinorUnits": 125000,
  "revision": 82
}
```

Derived search document:

```json
{
  "id": "tenant-a|sku-001",
  "tenantId": "tenant-a",
  "displayName": "Wireless Headphones",
  "searchText": "Wireless Headphones Noise cancelling long battery",
  "categoryId": "audio",
  "isVisible": true,
  "sourceRevision": 82
}
```

Search documents can be **denormalized**, carrying only fields needed for filtering, ranking, and display. They do not need to duplicate the entire source record.

### 21.1. Projection Code Must Be Deterministic

Events with the same payload/schema/version should yield the exact same search representation. Avoid mappings relying on unversioned external lookups, arbitrary current timestamps, or randomness during replays.

### 21.2. Search Schemas Can Change

Changing analyzers, field mappings, tokenizers, or embedding models often requires a **reindex** rather than merely applying new events.

### 21.3. Search Records Are Not Authority for Price and Inventory

Search displays reference data; checkout must verify **price, inventory, and permissions** at the proper authoritative sources. A search hit never proves stock is still available.

---

## 22. Search Indexes: Upserts, Deletes, and Visibility

Typical sink operations:

```text
ProductUpserted -> Index/Upsert document by stable ID
ProductDeleted  -> Delete/Suppress document by stable ID
```

### 22.1. Indexes Have Their Own Visibility Delay

A search engine may accept a write before opening a new snapshot/index segment to queries immediately. Distinguish:

- Write ACK.
- Durable index state per API.
- Search refresh/visibility.
- Replication/snapshot consistency.

### 22.2. Use Sink-Side Versioning Where Supported

Some search engines provide external versioning or conditional updates. When using them, versions must originate from the source and updates/deletes must follow compatible semantics. **Never put `if sourceRevision > storedRevision` in app code and then issue an unconditional index write** when multiple consumers exist.

### 22.3. Beware of Deletes Followed by Old Events

If the destination deletes the record and loses its version ledger, an old upsert can recreate the document. Plan tombstones and retention to prevent resurrection.

### 22.4. Search Can Combine Pre-Filtering with Post-Check Authorization

When search indexes lag behind access-permission updates, enforce **authoritative authorization** before returning sensitive data instead of trusting a potentially stale ACL field in the index.

---

## 23. Asynchronous Vector Indexes and Embeddings

When products/notes have embeddings, the pipeline gains an extra stage:

```text
Canonical content update
       |
       v
Event (contentRevision = 82)
       |
       v
Embedding worker
       |
       v
Model M creates vector
       |
       v
Index vector with sourceRevision=82 and modelVersion=M
```

### 23.1. Older Jobs Can Finish After Newer Jobs

```text
W82 is embedding revision 82.
W83 finishes embedding revision 83 first.
W82 finishes late and tries to overwrite W83.
```

Guards must compare both `contentRevision` and `embeddingModelVersion` within the proper **index generation**. Never let a vector from older content replace newer content.

### 23.2. Model Version Is Orthogonal to Content Revision

Upgrading from model M1 to M2 does not mean content changed. Two vector indexes may run in parallel during migration.

### 23.3. Similarity Scores Are Not Versions

Cosine/dot-product/L2 scores are for ranking, never for determining which event is newer. Synchronizing embeddings requires source revisions/operation IDs, never comparing vector similarity to pick versions.

### 23.4. Deletes and Privacy

Deleting a document must also delete/suppress vector embeddings and cached search results. Embeddings are not automatically harmless or non-sensitive data.

---

## 24. Cache Synchronization: Invalidate or Update-in-Place?

Two common approaches:

**Invalidate-on-change:**

```text
ProductUpdated v82
       |
       v
DEL cache product:sku-001
       |
       v
Next read -> fetch source -> repopulate
```

**Update-on-change:**

```text
ProductUpdated v82
       |
       v
SET cache product:sku-001 = projected v82
```

### 24.1. Invalidation Is Simple, yet Has Races

```text
T0: Reader misses cache, starts fetching source rev81.
T1: Source commits rev82.
T2: Invalidation v82 deletes cache.
T3: Reader T0 writes rev81 into cache.
```

The cache gets **refilled with stale data after invalidation**.

### 24.2. Update-on-Change Also Has Races

If update v83 arrives before v82, the older update can regress the cache. A revision guard is needed.

### 24.3. TTL Is a Secondary Line of Defense

Even if an invalidation event is lost, TTL/hard expiry bounds how long stale cache data survives per policy. However, TTL does not prove end-to-end freshness if readers load from a stale replica or refreshes stall.

### 24.4. Choosing by Data Category

| Data category | Sync strategy typically considered |
| --- | --- |
| Public product catalog | Update/invalidate + TTL/SWR |
| Recommendation feed | Periodic rebuild + event deltas |
| Session/user profile | Scoped by user/tenant, TTL and version |
| Authorization/ACL | Authoritative gate or tight invalidation; fail closed when needed |
| Inventory availability | Display cache, authoritative conditional write at confirmation |
| Payment status | Never rely on stale caches to trigger another charge |

---

## 25. Redis: Cache Updates with Atomic Version Guards

Suppose each logical key is stored as a Redis hash holding `sourceRevision` and `payload`. Lua can compare and set **on one key on a single Redis server**, within Redis version capabilities.

```lua
-- KEYS[1] = cache hash key
-- ARGV[1] = source-assigned revision
-- ARGV[2] = serialized projected payload
-- ARGV[3] = TTL seconds
local rev = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if rev == nil or rev < 1 or ttl == nil or ttl < 1 then
    return redis.error_reply("invalid revision or ttl")
end

local current = redis.call("HGET", KEYS[1], "sourceRevision")

if current ~= false and tonumber(current) >= rev then
    return 0  -- duplicate/stale; do not regress
end

redis.call(
    "HSET", KEYS[1],
    "sourceRevision", ARGV[1],
    "payload", ARGV[2]
)
redis.call("EXPIRE", KEYS[1], ttl)
return 1
```

### 25.1. Benefits and Limits

- Revision check and update on the same key run atomically per Lua script semantics.
- Does not atomically update across multiple Redis Cluster shards.
- Drops late-arriving events with lower revisions.
- `>=` treats equal revisions as duplicates; applications should check conflicts if **two different payloads sharing a revision** is possible.
- Once the key expires via TTL, the revision guard vanishes; a replayed old event can still write stale data. To prevent that completely, keep a durable high-watermark/tombstone or an aligned source/retention contract.
- Lua `tonumber` has integer precision limits at very large bounds; production should define revision types/overflow limits.

### 25.2. Cache Deletes Also Need Logic

`DEL key` leaves no delete revision behind. If an old upsert replays, data reappears. Store `deleted=1` and revision as a tombstone with an appropriate TTL, or use an external ledger outside cache.

### 25.3. Tenant Keys

Keys should include tenant/role scope if payloads differ by permission:

```text
catalog:tenant-a:product:sku-001
```

The tenant value must come from an authenticated context; encoding IDs alone does not enforce authorization.

---

## 26. Derived Read Tables: Why Search and Cache Alone Are Not Enough

A *read table* or *materialized projection* stores data organized specifically for an access pattern.

For example, source `orders` is keyed by `orderId`. The API needs:

```text
GET /customers/{customerId}/orders?sort=newest
```

You can build:

```text
orders_by_customer
partition key: (tenantId, customerId)
sort key: createdAt DESC, orderId
value: status, amount, display fields, sourceRevision
```

### 26.1. Benefits

- Queries for one customer route to a single partition.
- No full scan of `orders`.
- Responses can be denormalized to fit the UI.
- Isolates read load from the write source.

### 26.2. Costs

- Upsert/delete events must maintain read rows.
- If `customerId` changes, the old row must be deleted and a new row created.
- If the sort key (`createdAt`) changes, the record must move.
- Deduplication/ordering must handle multiple rows/index keys.
- Read tables have eventual lag and separate schema migrations.

### 26.3. Define the Authority for Every Field

Never combine fields from multiple services into one table without documenting which authority owns each field and how it is updated and reconciled.

---

## 27. An Order Changes Its Read-Model Key

Suppose an order transfers from customer A to customer B due to account merging.

Source:

```text
order-1001:
  oldCustomer = customer-A
  newCustomer = customer-B
  revision = 10
```

If the consumer only **upserts the row for B**, `orders_by_customer` still keeps the old row under A. One record shows up in two lists.

### 27.1. Events Need the Old Key or a Lookup Path

You can emit:

```json
{
  "eventType": "OrderCustomerChanged",
  "orderId": "order-1001",
  "revision": 10,
  "oldCustomerId": "customer-A",
  "newCustomerId": "customer-B"
}
```

The consumer can:

1. Delete/suppress the old row under A.
2. Upsert the new row under B.
3. Persist progress/idempotency.
4. Reconcile to catch orphaned rows.

### 27.2. Two Destinations May Not Commit Together

If A and B reside on different partitions, delete + insert can partially fail. Use local transactions if supported by the engine, or a state machine/repair/replay.

### 27.3. Never Rely Solely on Reading Latest State

If the consumer queries the source at revision 12, `oldCustomer` from revision 10 may already be gone. Change records must carry enough info to remove the old key, or maintain a secondary mapping index.

---

## 28. Summary Tables: Delta Events Need Double-Counting Protection

Example `daily_sales` table:

```text
(tenantId, saleDate) -> totalMinorUnits
```

Upon receiving `OrderPaid(order-1001, amount=125000)`, the consumer adds the amount.

If the event is delivered twice:

```text
total = total + 125000
total = total + 125000
```

the table double-counts.

### 28.1. Deduplicate by Contribution ID

Within an appropriate local transaction:

```text
IF contributionId=order-1001-paid-v1 not yet recorded:
    INSERT contribution ledger
    INCREMENT daily total
COMMIT
```

Never rely on “`eventId` seen in RAM” because worker crashes wipe it.

### 28.2. Payment State Changes Are Not Simple Addition

If an order moves `PENDING` → `PAID` → `REFUNDED`, daily sales policies must define **gross vs. net**, refund date vs. original sale date, and auditing. Never use a generic `+amount` for every event.

### 28.3. Recomputation Can Be Safer Than Deltas

For critical summary tables, build from a durable **contribution table** or event ledger and recompute periodically to reconcile, instead of blindly incrementing a single counter.

---

## 29. When a Projection Combines Multiple Sources

For example, `product_catalog_view` combines:

- Product descriptions from Product Service.
- Tenant pricing from Pricing Service.
- Images from Media Service.
- Display stock from Inventory Service.

Each source has **its own lag and revision**.

### 29.1. There Is No Single Natural Scalar Version Across All Sources

Store per-source watermarks:

```json
{
  "productId": "sku-001",
  "productRevision": 82,
  "priceRevision": 15,
  "inventoryRevision": 301,
  "mediaRevision": 7
}
```

A consumer-incremented `viewRevision=99` never proves every source has caught up.

### 29.2. Causal Dependencies

If a pricing event references a product variant not yet present in the projection, the consumer may need buffering, refetching, or missing-dependency handling. Never assume events from two topics have global ordering.

### 29.3. Invariants Stay at the Authority

The read model may display `available=true` based on the latest received inventory; checkout still requires atomic reservations/conditional writes at the Inventory Service.

### 29.4. Design Per-Field SLOs

A 30-second delay on descriptions may be acceptable, while continuing to display content banned by policy revocation is not. Field-level semantics guide fallbacks and suppression.

---

## 30. Consumer Checkpoints: When Is an ACK Allowed?

A consumer processes event E and saves its read position:

```text
Read E
  |
  v
Apply E to sink
  |
  v
Persist/checkpoint offset for E
```

### 30.1. ACKing Before Durable Sink Commit Is Dangerous

```text
Broker ACK E
   |
   X worker crash
   |
Sink has not applied E
```

The broker may not redeliver E, causing a **lost update**.

### 30.2. Sink First, ACK After Produces Controlled Duplicates

```text
Sink applies E successfully
   |
   X worker crash
   |
Broker redelivers E
```

Sink-side deduplication/version guards make the replay safe.

### 30.3. Offsets Also Have Commit Semantics

Some systems support transactions coupling consumer offsets and internal stream-framework state. Never assume a Kafka offset commit makes an HTTP call to Redis/search atomic.

### 30.4. Partial Batches

When processing a batch of 100 events and event 40 fails, never checkpoint past 100 while events 40–100 are not safely applied. Retry/skip/DLQ policies must preserve update obligations for every key.

---

## 31. A Practical Consumer Flow

```text
Poll events
     |
     v
Validate schema/tenant/version
     |
     v
Check event id, aggregate revision
     |
     v
Build deterministic projection
     |
     v
Apply sink conditionally
     |
     +--> SUCCESS / ALREADY_APPLIED
     |            |
     |            v
     |        checkpoint
     |
     +--> RETRYABLE_FAILURE
     |            |
     |            v
     |        backoff / retry
     |
     +--> PERMANENT_INVALID_EVENT
                  |
                  v
           quarantine / alert
```

### 31.1. Validation Must Protect Schemas

A consumer receiving `schemaVersion=999` must not silently drop unknown fields and checkpoint as succeeded. Support schema transforms or quarantine per policy.

### 31.2. Quarantine Does Not Mean Synced

If an important event lands in a DLQ, alert and establish a replay/repair plan. Never declare a projection healthy merely because the main queue is empty.

### 31.3. Idempotent Side Effects

If a consumer both updates search and sends emails, the two effects have different retry paths. Split consumers or persist follow-up commands durably; never assume one ACK covers every sink.

---

## 32. Event Filtering and Avoiding Unneeded Indexing Work

Not every mutation needs to reach every destination.

Example:

```text
ProductViewed -> Analytics
ProductNameChanged -> Search index, catalog cache
InventoryReserved -> Inventory read model
InternalAuditUpdated -> Audit store
```

### 32.1. Filter at Publisher or Consumer?

- **Publisher/outbox:** may emit only significant domain events.
- **CDC connector:** can filter namespaces/tables/operations where supported.
- **Consumer:** decides which fields each specific projection needs.

### 32.2. Avoid Dropping Dependencies

If `ProductUpdated` sets `isPublic=false`, the search consumer must know in order to suppress it even if it only indexes title/description. A filter saying “index only when name changes” misses visibility revocations.

### 32.3. Never Rely Blindly on Partial Updates

When a single field changes yet a projection depends on many fields, compute the projection's dependency graph. Changing a category label might require updating thousands of product documents in search.

---

## 33. Schema Evolution: Old Producers and New Consumers

Event streams may be replayed months later, after schemas have evolved.

### 33.1. Schema Example

**V1:**

```json
{
  "eventType": "ProductUpdated",
  "schemaVersion": 1,
  "payload": {
    "price": 125000
  }
}
```

**V2:**

```json
{
  "eventType": "ProductUpdated",
  "schemaVersion": 2,
  "payload": {
    "priceMinorUnits": 125000,
    "currency": "VND"
  }
}
```

### 33.2. Consumers Need Version-Aware Decoding

One approach:

```text
decode(event):
  case schemaVersion == 1:
      migrate V1 -> internal canonical event
  case schemaVersion == 2:
      decode V2
  else:
      quarantine with alert
```

### 33.3. Compatibility Is More Than Adding Optional Fields

Changing `price` from whole units to cents, altering status enums, or shifting IDs or timestamp units can corrupt projections even when JSON still parses cleanly.

### 33.4. Rebuilds Must Read History

When rebuilding an index from older logs, new consumers must understand all retained schema versions or run a conversion/recompute job from the canonical source.

### 33.5. Schema Registries Help, Yet Are Not Enough

Registries enforce format/compatibility; **semantic evolution** still requires business contracts and tests.

---

## 34. Reindexing: Swapping Index Generations Without Query Downtime

When changing analyzers, mappings, embedding models, or fields, it is usually best to build a **new-generation** index rather than mutating the live index in place.

```text
Source DB
   |
   +----> Index products_v1 (live serving)
   |
   +----> Index products_v2 (snapshot + catch-up)
                         |
                         v
                 readiness validation
                         |
                         v
                   Switch alias
```

### 34.1. Blue/Green Workflow

1. Create `products_v2` with new schema/index settings.
2. Capture a safe checkpoint/stream position.
3. Backfill source data into v2.
4. Replay changes from the checkpoint into v2.
5. Continue consuming live changes.
6. Verify coverage, counts, field correctness, and search recall/ranking.
7. Wait for lag/visibility to meet readiness SLOs.
8. Switch read alias/routing to v2.
9. Retain v1 for rollback during a defined window.
10. Clean up v1 once v2 is stable and the rollback window closes.

### 34.2. Alias Switches Do Not Replace CDC Coordination

An alias switch can happen quickly in a search engine, yet if v2 only starts receiving changes **after** the switch, a gap remains. The v2 consumer must catch up and continue without dropping events.

### 34.3. Reindexing Can Change Query Results

New tokenizers, rankings, or models can change search results even with identical data. Run quality/A-B/canary evaluations alongside data-correctness checks.

### 34.4. Rollbacks Must Consider Write Schema Compatibility

If producers already switched to an event schema that v1 consumers cannot read, flipping back to v1 is non-trivial. Plan dual-write events or compatibility windows when designing migrations.

---

## 35. Backfills Can Overload the Source

Scanning millions of documents while consuming CDC concurrently can cause:

- High NoSQL CPU/IO.
- Increased replication lag.
- Degraded foreground query p99 latency.
- Insufficient CDC retention due to slow replay speed.
- Saturated search index write queues.
- Spikes in S3/object storage or network egress.

### 35.1. Load Limiting

- Batch by partition/key range.
- Read with appropriate snapshot/scan semantics.
- Rate-limit per shard/tenant.
- Isolate backfill worker pools from live updates.
- Prioritize foreground writes and avoid exhausting DB connection pools.
- Monitor checkpoint lag and capacity headroom.

### 35.2. Live Streams and Backfills Must Handle Races

A backfill writing v7 after live CDC already wrote v8 is normal. **Sink-side version guards** must prevent v7 from regressing state.

### 35.3. Never Paginate Batches with Unstable Offsets

When a dataset mutates during pagination, `skip/offset` skips or duplicates records. Use keyset/range scans or appropriate snapshot APIs; duplicates are manageable, whereas missing records are far worse.

---

## 36. Retention, Replay, and Dead-Letter Queues

A pipeline must know:

```text
CDC log retention = ?
Broker retention = ?
Outbox retention = ?
Inbox/dedupe retention = ?
Tombstone retention = ?
Backup/rebuild horizon = ?
Max offline consumer duration = ?
```

### 36.1. Critical Constraint

If a consumer can be offline for 48 hours while the changelog retains only 24 hours, resuming fails. You need **gap detection and full rebuild/resnapshot mechanisms**.

### 36.2. Replaying from Earlier Than Expected

A worker re-reading event v10 when the sink is already at v25 must not regress state. For delete v20, tombstones/ledgers must still exist to stop v10 from resurrecting the record.

### 36.3. DLQs Must Have Owners

A DLQ entry needs:

- Error class and event ID.
- Schema/version.
- Attempt count.
- Correlation/tenant scope.
- Failure timestamp.
- Remediation/replay procedure and ordering guarantees on re-entry.

Never let operators hit “replay all” and violate invariants with stale events or expired idempotency state.

### 36.4. Reconciliation Is the Final Safety Net

Even with solid ACKs and retries, mapping bugs, schema migrations, missed events, or bad source data can still happen. Run **periodic comparison jobs** between source and projections.

---

## 37. Reconciliation: Controlled Drift Detection and Repair

A job can:

1. Scan a set of source records by partition/time window.
2. Read the projection by stable ID.
3. Compare `sourceRevision`, hashes of projected fields, or watermarks.
4. If the target is missing, stale, or wrong-schema, emit a **repair event** or rebuild the row.
5. Check tombstones/obsolete rows no longer at the source.
6. Report mismatches and repair latency.

### 37.1. Never Compare Row Counts Alone

Two indexes can both have 100,000 documents while one is missing 2,000 keys and holds 2,000 extra stale keys.

### 37.2. Never Compare Revisions Alone

If a consumer mapping bug computes wrong `displayPrice` while stamping the right `sourceRevision`, matching revisions do not prove accurate payloads. Use a **projection hash** derived from canonical inputs and transform version.

### 37.3. Permanent Bugs Require Code Fixes Before Replay

If mapper V2 miscalculates currency units, replaying with the same code repeats the error. Reconciliation does not replace fixing transform/schema contracts.

### 37.4. Watch Cost

Reconciling an entire table every minute can overload NoSQL. Use sampling, partitioning, incremental checksums, daily full scans, or controlled backfills based on SLOs and cost.

---

## 38. Search Indexes and Access Control: When Eventual Is Not Enough

A document switches from `PUBLIC` to `PRIVATE` at source revision 10. The search index is still at revision 9 and displays the document to an unauthorized user.

If the API returns full snippets straight from search without checking permissions, data leaks.

### 38.1. Authorization at Result Delivery Time

Options include:

- Authoritative ACL checks per candidate before returning sensitive data.
- Fast-updating deny/suppression lists via a separate channel.
- Indexing only publicly approved content in a dedicated collection.
- Failing closed when permissions cannot be verified.

### 38.2. Search Filters Are Not Always Enough

An `isPublic=true` filter inside the index is only as fresh as **index latency**. For immediate permission revocation, use a guard that does not depend on stale projections.

### 38.3. Multi-Tenancy

`tenantId` must be enforced in query scope, sink keys, and read authorization. An event with a missing or wrong tenant scope can index a document into another tenant's space; validate/authorize at both producer and consumer.

### 38.4. Deletions Span Multiple Stores

The NoSQL source, caches, search indexes, vector indexes, logs, and backups have different retention windows. Deletion procedures must define **scope and completion SLAs**, not merely emit `DocumentDeleted`.

---

## 39. Rapidly Changing Data and Event Coalescing

For a very hot product:

```text
price v100
price v101
price v102
price v103
...
```

If a projection only needs **current state** and events are full snapshots, intermediate superseded states may be skipped under specific conditions.

### 39.1. When Coalescing Is Valid

A latest-state search document can jump straight to v103 if v103 carries complete state and sink guards prevent downgrades.

### 39.2. When Coalescing Is Invalid

- Ledgers/payment audits needing every transaction.
- Counter deltas requiring exact addition/deduplication.
- Email/notification side effects triggered per event.
- Workflow transitions with ordered invariants.

Never coalesce domain events solely because they share an `aggregateId` when their individual meanings cannot be skipped.

### 39.3. Update Storms

For a key updated thousands of times per second, refreshing the index on every update is expensive. Use batching/coalescing/watermarks within latency SLOs while keeping latest state accurate within bounds.

---

## 40. Consumer Backpressure, Retries, and Circuit Breakers

When a search cluster is overloaded, a consumer continuing to poll and blast batches destabilizes the whole pipeline.

### 40.1. Protective Mechanisms

- Bounded in-flight requests.
- Appropriate batch sizes.
- Retries with exponential backoff and jitter.
- Circuit breakers for failing sinks.
- Rate limits per tenant/partition.
- Pausing/throttling consumption as backlogs grow.
- Priority lanes for deletes/security changes if required by architecture.
- DLQs/quarantine for schema errors.

### 40.2. Never ACK Early Just to Lower Displayed Lag

A broker lag dashboard looking clean because unapplied events were checkpointed does not mean the projection is healthy. Measure **sink-applied/visible lag** separately.

### 40.3. Do Not Retry Every Error

- Invalid schema/payload: quarantine.
- Expected version conflict: skip per guard and record metric.
- Sink 429/503: backoff and retry.
- Connector auth failure: alert and pause safely.
- Missing index/mapping: fix config then replay.
- Unknown sink write outcome: lookup/conditional retry, never guess.

### 40.4. Poison Events and Ordering

If one event repeatedly fails while later events proceed, verify whether per-key skipping is allowed. For delta/order-dependent projections, skipping corrupts state. For full snapshots, applying a newer version and quarantining the older one may comply with policy.

---

## 41. Observability: Measuring End-to-End from Commit to Visible

| Metric | What it reveals |
| --- | --- |
| Source write rate | Mutation throughput |
| CDC capture lag | Gap from source commit → connector |
| Outbox pending count/age | Unpublished events |
| Broker backlog/consumer lag | Whether consumers keep pace with source |
| Sink apply latency/error rate | Whether search/cache/read tables accept writes |
| Search visibility lag | When queries actually see new versions |
| Cache stale hit rate | How many reads hit stale data |
| Source-to-visible p50/p95/p99 | End-to-end freshness SLO |
| Version downgrade rejects | Frequency of late stale events |
| Duplicate event rate | Redeliveries/replays |
| Gap detection count | Risk of missing events |
| Tombstone/resurrection rejects | Whether deletes remain protected |
| Reconciliation mismatch count | Projection divergence from source |
| DLQ size/oldest age | Pending remediation debt |
| Snapshot coverage/completion | Whether a new index is complete |
| Index generation adoption | Whether clients still read old generations |
| ACL/deletion propagation lag | Security exposure window |
| Per-tenant throttling | Whether large tenants monopolize the pipeline |

### 41.1. Latency Must Have a Clear Definition

You can measure:

\[
L_{\mathrm{visible}}
=
t_{\mathrm{query\ visible}}
-
t_{\mathrm{source\ commit}}.
\]

However, both timestamps must be measured/transmitted via a reliable clock/watermark mechanism; clock skew across systems introduces error. Another approach tracks **source offsets confirmed by consumer/index** plus verified visibility probes.

### 41.2. Do Not Equate Event Age with Version Lag

An event created 1 minute ago yet processed in 100 ms has different age vs. pipeline lag semantics; pick the right metric.

### 41.3. SLOs Can Differ Across Projections

- Catalog search: tolerates published lag.
- Product recommendations: can tolerate longer lag.
- Admin read-your-writes: requires min revision or source reads.
- Permission revocation: requires tighter response and authoritative gates.

Set targets by business impact rather than picking a single cluster-wide number.

---

## 42. Fault Testing: Forcing Crash Windows and Out-of-Order Events

| Test scenario | What must be verified |
| --- | --- |
| Crash after source commit before publish | Outbox/CDC still preserves change to emit |
| Publish then crash before marking SENT | Event may repeat; sink is idempotent |
| After sink apply, before offset commit | Replay does not corrupt data |
| v12 arrives before v11 | Does not downgrade snapshot state |
| Delete v13 then replay upsert v12 | Does not resurrect data |
| Delta v15 while v14 missing | Detects gap/replays or refetches |
| Backfill v8 finishes after CDC v9 | Does not regress state |
| CDC connector offline longer than retention | Detects unrecoverable gap, resnapshots |
| Sink returns 429/503 | Backoff, no retry storm |
| New event schema unknown to consumer | Quarantines/alerts, never ACKs as applied |
| Permission revoked during search lag | Does not leak document |
| Wrong tenant ID in event | Validates scope, no cross-tenant routing |
| Reindex v2 at only 50% coverage | Does not switch read alias early |
| Offset commit fails | Safe replay, no lost updates |
| Duplicate `OrderPaid` | Daily total not added twice |
| Customer ID changes | Old read row removed, new row appears |
| Cache invalidation then stale refill | Version/TTL/protocol blocks or corrects |
| Embedding rev8 finishes after rev9 | Search not downgraded |
| Cache/search primary failover | Target still handles replays and consistency |
| DLQ replay after tombstone TTL | Does not resurrect or runs repair protocol |

### 42.1. Verify Where Users Read

Do not assert only that the broker received the event. Query the search API, Redis cache, or read table to verify data is truly visible with accurate permissions and freshness.

### 42.2. Test Multiple Tenants and Revisions

Create two tenants sharing the same `productId`, then run concurrent updates, deletes, snapshots, and replays to expose collisions or missing ACLs.

---

## 43. Runbook When Search/Cache/Read Models Diverge

### Phase A — Scope the Issue

1. Confirm whether the source itself is accurate.
2. Identify which destinations are wrong: search, Redis, read tables, or multiple.
3. Check expected timestamps/aggregate revisions.
4. Inspect CDC/outbox/broker checkpoints via operational tooling.
5. Identify whether it is a gap, duplicate, out-of-order event, transform bug, or index refresh lag.
6. Check whether high-risk permissions/deletes are affected.

### Phase B — Mitigate Impact

7. For sensitive data, enable authoritative gates/suppression immediately without waiting for eventual sync.
8. Stop further regression by halting faulty consumers or enforcing version guards.
9. Throttle retries/traffic to overloaded sinks.
10. Record incident correlation IDs without putting secrets/PII in logs.

### Phase C — Recover Data

11. If logs still cover the range, replay from a safe checkpoint with idempotent consumers.
12. If gaps exceed retention, resnapshot/rebuild per protocol.
13. If caused by a mapping bug, fix the transform before replaying.
14. For deletes, verify tombstones and stale-index resurrection.
15. Reconcile samples/full ranges in a controlled way against source revisions and payload hashes.
16. Wait for index refresh/readiness before shifting traffic.

### Phase D — Prevent Recurrence

17. Add source-to-visible lag metrics.
18. Adjust retention, snapshot windows, and DLQ ownership.
19. Test crash windows and schema migrations.
20. Check for lingering old index generations or stale clients.
21. Document explicit SLOs and business fallbacks per projection.
22. Schedule periodic reconciliation and audit results.

---

## 44. Common Mistakes

### 44.1. “Writing the DB and updating Redis on the next line is enough”

No. There is a crash window between the two lines. Outbox/CDC preserves committed intent/changes.

### 44.2. “Once the event is published, search is updated”

No. Broker ACK, consumer apply, and query visibility are separate milestones.

### 44.3. “Outbox guarantees each event arrives once”

No. Relay crashes after publishing can repeat events.

### 44.4. “Storing offsets in RAM and restarting resumes fine”

No. Checkpoints must be durable and aligned with sink apply semantics.

### 44.5. “Commit offsets before sink writes to prevent duplicates”

That risks losing updates on worker crashes.

### 44.6. “Finding the document in the source means it is already searchable”

No. Search has refresh/indexing lag.

### 44.7. “A client `updatedAt` timestamp orders all writes”

Not reliably. Clock skew and concurrent writers break ordering.

### 44.8. “A version guard in Java before an HTTP call stops races”

No. Two workers can still send out-of-order writes; guards must live at the sink or in proper serialization protocols.

### 44.9. “Delete means `DEL` and keep nothing else”

Stale events can resurrect data. Keep tombstones/high-watermarks with adequate retention.

### 44.10. “Tombstones can be deleted anytime”

Not while replays, DLQs, or old backups can still reintroduce stale upserts.

### 44.11. “Snapshot the whole table, then start CDC from now”

Misses mutations occurring during the scan. Safe snapshot/stream handoff is needed.

### 44.12. “Every snapshot connector is atomic across all shards”

Not by default. Understand your engine/connector's snapshot and offset semantics.

### 44.13. “Short-retention logs can still replay anytime”

No. Gaps past retention require resnapshots or another durable log source.

### 44.14. “Delta events can skip missing versions”

No, if deltas carry additive/subtractive effects or history dependencies.

### 44.15. “When a read table changes customer, just insert the new row”

Delete the old row too, or one order appears under two customers.

### 44.16. “A revenue summary table just adds `+amount` per event”

Redelivery double-counts. Use a contribution ledger with atomic deduplication.

### 44.17. “An `isPublic` search filter suffices for instant revocation”

Not if the index is stale. Enforce read-time permission checks or fast suppression.

### 44.18. “Cache TTL gives linearizability”

No. TTL is only an age limit and cannot measure true source freshness.

### 44.19. “A new index with half the data can switch aliases”

Risks hiding valid results. Require coverage and catch-up gates.

### 44.20. “Backfills can run with unlimited concurrency”

Can saturate both the write source and search cluster, pushing CDC lag past retention.

### 44.21. “Event schemas only need valid JSON parsing”

Changing field semantics or units still corrupts numbers.

### 44.22. “Embedding model version is the same as content revision”

No. They evolve independently; migrations may need separate index generations.

### 44.23. “An empty DLQ proves the pipeline is accurate”

Transformation bugs or skipped-and-checkpointed events can still exist. Run reconciliation and tests.

### 44.24. “Broker lag=0 proves search is fresh”

No. Apply, refresh visibility, permissions, and source watermarks are distinct stages.

### 44.25. “Replica/source quorum puts cache/search inside the same transaction”

No. Derived models sit outside source transactions.

---

## 45. Hands-on Exercises

### Exercise 1 — Identify Source and Projections

A car-rental system has `Bookings DB`, a Redis availability cache, location-based car search, and `bookings_by_customer`.

**Question:** Which fact must be verified at the source when a customer confirms a booking?

**Hint:** Reservation authority and the no-double-booking invariant; never trust a stale availability cache.

### Exercise 2 — Dual Writes

Orders DB commits successfully, then the process crashes before updating search.

**Question:** Which mechanisms can fix this?

**Hint:** Outbox or CDC from committed mutations, paired with idempotent consumers.

### Exercise 3 — Repeated Outbox Publishing

The relay publishes E then crashes before marking it sent.

**Question:** How must the consumer handle this?

**Hint:** Stable `eventId`, version guard, and safe replay.

### Exercise 4 — Visibility

Broker lag is 0, yet search does not show the document.

**Question:** Why?

**Hint:** Search apply/refresh visibility lag, or wrong mapping/index alias.

### Exercise 5 — Event Envelope

List at least six fields needed for a `ProductUpdated` event.

**Hint:** `eventId`, `tenantId`, `productId`, `type`, `schemaVersion`, `aggregateRevision`, `payload`, `correlationId`.

### Exercise 6 — Snapshot vs. Delta

One event carries `delta=+1`, and another carries `total=200`.

**Question:** Which type can apply the latest revision while skipping intermediate versions in a current-state projection?

**Hint:** Full-state `total`, provided version preconditions and business semantics hold.

### Exercise 7 — Out-of-Order

The sink is already at v9 when event v8 arrives late.

**Question:** What guard is needed?

**Hint:** Apply only if incoming revision > stored source revision, atomically at the sink.

### Exercise 8 — Tombstones

Delete v10 was applied, then upsert v9 replays.

**Question:** If the delete erased all metadata, what is the risk?

**Hint:** Resurrection. Retain tombstones/version ledgers across the retention horizon.

### Exercise 9 — Snapshot Race

Full scan starts at T0, a product updates at T1, and CDC subscribes at T2.

**Question:** What can be lost?

**Hint:** Mutations between scan and subscribe; use stream-before-scan or native handoff.

### Exercise 10 — CDC Retention

A snapshot takes 6 hours while stream logs retain only 2 hours.

**Question:** Can you guarantee catching up from the start of the scan?

**Hint:** No; adjust retention, snapshot strategy, or capture architecture.

### Exercise 11 — Update Lookup

A MongoDB v7 change event is processed after the source has reached v9.

**Question:** Which version might `fullDocument` lookup return, and what is the impact?

**Hint:** It may return state newer than v7; use the proper source revision instead of assuming the lookup is an exact event after-image.

### Exercise 12 — Cache Race

A reader loads v5, a writer commits v6 and invalidates, and the reader fills cache with v5 after invalidation.

**Question:** What solution is needed?

**Hint:** Versioned writes/CAS, source min version, TTL, ordering protocol.

### Exercise 13 — Redis TTL

A cache key holds version v6, expires via TTL, and event v4 replays.

**Question:** Is a Redis Lua guard checking only the key's stored version enough?

**Hint:** Not once the key vanishes; use durable high-watermarks/tombstones or replay policies.

### Exercise 14 — Customer Read Table

An order moves from customer A to B.

**Question:** What must the consumer do to A's row?

**Hint:** Delete/suppress the old row; events need the old key or a durable mapping.

### Exercise 15 — Daily Sales

The broker redelivers `OrderPaid` with amount 125000.

**Question:** How do you avoid adding twice?

**Hint:** Contribution/event ledger and aggregate update inside the same local atomic boundary.

### Exercise 16 — Schema Evolution

V1 uses `price` in whole units; V2 uses `priceMinorUnits` in minor currency units.

**Question:** Is valid JSON parsing sufficient?

**Hint:** No; transform units accurately by `schemaVersion`.

### Exercise 17 — Reindexing

You want to change a full-text analyzer with zero downtime.

**Question:** Which steps must happen before switching the alias?

**Hint:** Create v2, snapshot, stream catch-up, validate coverage/schema/visibility.

### Exercise 18 — Search ACLs

The source marks a document private while search still shows it public.

**Question:** What should happen at result-delivery time?

**Hint:** Authoritative ACL check/suppression rather than trusting the index alone.

### Exercise 19 — Embedding Jobs

W12 finishes after W13.

**Question:** Which condition stops the older embedding from regressing state?

**Hint:** Content revision/model version and an atomic sink guard.

### Exercise 20 — ACK Ordering

A consumer ACKs an event before updating a DynamoDB read table, then crashes.

**Question:** What is the risk?

**Hint:** Lost event; source and read table diverge permanently without reconciliation.

### Exercise 21 — Replay

A consumer stays offline longer than broker retention.

**Question:** Should it resume at the earliest surviving offset and assume data is complete?

**Hint:** No; detect the gap and resnapshot/rebuild.

### Exercise 22 — Multi-Source Projections

A product view combines product v8, pricing v4, and inventory v51.

**Question:** Can a single `viewRevision=52` prove all sources are up to date?

**Hint:** No; maintain per-source watermarks/revisions or an explicit consistency contract.

### Exercise 23 — Hot Partitions

A `daily_sales` counter receives 100,000 updates/s.

**Question:** Can an event-driven read table create a hot write key?

**Hint:** Yes; partition contributions, aggregate in buckets, or batch updates per invariants.

### Exercise 24 — Metrics

Name four metrics distinguishing source commit, CDC capture, consumer apply, and search visibility.

**Hint:** Capture lag, broker lag, apply lag, source-to-visible latency, and mismatch count.

### Exercise 25 — Reconciliation

Source and search row counts match, yet search results are wrong.

**Question:** What else must be compared?

**Hint:** Key coverage, source revisions, payload/projection hashes, permissions, and deletes.

### Exercise 26 — Fault Injection

Kill the worker right after Redis `HSET` succeeds yet before broker ACK.

**Question:** What must remain true after restart?

**Hint:** The event may replay; the cache keeps the right revision with zero errors or downgrades.

### Exercise 27 — Capstone Design

A Java application uses MongoDB as source, Redis cache, OpenSearch index, and `orders_by_customer` in DynamoDB. Design:

1. Source-of-truth ownership and business invariants.
2. Outbox/CDC strategy.
3. Event envelope with revisions, IDs, `schemaVersion`, and tombstones.
4. Bootstrap snapshot + stream handoff.
5. Sink-specific idempotency/version guards.
6. Search visibility/ACL gates.
7. Cache invalidation vs. update-on-event and TTLs.
8. Customer read table handling key changes.
9. Checkpoints/ACKs/DLQs/replays.
10. Blue/green reindexing.
11. Source-to-visible SLOs and metrics.
12. Reconciliation/repair jobs.
13. Fault-window and security testing.
14. Plan for handling CDC log retention gaps.

**Hint:** “DB change → broker → consumers” is only a data-flow sketch; a real design needs **failure semantics and the ability to rebuild every projection**.

---

## 46. Derived Read-Model Synchronization Checklist

### A. Sources and Data Contracts

1. Identify the **source of truth** for every field.
2. Specify which APIs read the source vs. which may read projections.
3. Document freshness SLOs, read-your-writes/minimum revisions, and ACL policies.
4. Define snapshot vs. delta events, IDs, and ordering domains.
5. Pick source revisions/log sequences issued by an authority.
6. Separate domain events from raw CDC mutations per semantic need.
7. Define event schema versions and compatibility rules.

### B. Change Capture

8. Avoid uncoordinated dual writes.
9. Use transactional outboxes when committing intent alongside business state.
10. For CDC, understand snapshots, log positions, resume tokens, and retention.
11. Design a gap-free snapshot/stream handoff.
12. Provision enough log retention for backfill/recovery durations.
13. Monitor outbox/connector lag and capture errors.

### C. Consumers and Sinks

14. Support at-least-once delivery, duplicates, and out-of-order arrival.
15. Enforce idempotency/version guards **where destination data commits**.
16. For delta events, detect missing revisions and handle gaps.
17. For aggregations, deduplicate contributions atomically.
18. For read-table key changes, delete old keys and create new keys.
19. Handle deletes/tombstones and block replay resurrection.
20. Checkpoint/ACK only after durable sink application.
21. Implement retries/backoff, bounded concurrency, and DLQ ownership.
22. Manage TTLs, invalidation, and versioned cache-fill races.
23. Track index visibility after write ACKs.

### D. Schemas, Migrations, and Security

24. Define clear source-to-sink schema transforms.
25. Rebuild/reindex via new generations and catch-up gates.
26. Track model/index versions when processing embeddings.
27. Scope tenants/ACLs on events, sink keys, and read APIs.
28. Enforce authoritative permission/suppression gates when revocations cannot wait for indexes.
29. Enforce delete propagation/retention policies for sensitive data.
30. Never log raw PII/secrets in outboxes or traces.

### E. Operations and Verification

31. Measure source commit → captured → applied → visible.
32. Track backlog age, tombstone rejects, gap detections, and DLQs.
33. Reconcile keys/revisions/payloads, not just row counts.
34. Test crashes after sink apply before offset commits.
35. Test snapshot races, replays after deletes, stale events, and hot keys.
36. Test multi-tenant leakage and ACL updates.
37. Test connector downtime exceeding retention.
38. Maintain runbooks for resnapshots, repairs, reindexes, and cutover rollbacks.
39. Tune workers/batches/concurrency from SLOs and source load.
40. Never treat event sent, broker lag=0, or source quorum as proof a projection is accurate.

### Quick Selection Table

| Problem | Preferred mechanism | Caveat |
| --- | --- | --- |
| Source commits, search stays stale | Outbox/CDC | May publish duplicates |
| Initializing an index from millions of records | Snapshot + CDC catch-up | Do not start CDC too late |
| Older event arrives after newer event | Source revision + sink CAS/version | Client-side guards are insufficient |
| Delete followed by old upsert replay | Tombstones/high-watermarks | Retention must be sufficient |
| Cache invalidation races | Versioned fills/updates, TTL, event ordering | TTL is not linearizability |
| Search has index refresh lag | Visibility watermarks/refresh policies | Write ACK does not equal searchable |
| Daily revenue double-counted | Contribution ledger dedup + atomic aggregate | Never skip via RAM sets alone |
| Read table changes partition/sort key | Delete old row + upsert new row | Partial failures need repair |
| Event schema changes | Version-aware decoding/migration | JSON parsing alone is insufficient |
| Zero-downtime reindexing | Blue/green generation + snapshot/stream | Validate coverage before cutover |
| Permission revoked | Authoritative gate/suppression | Stale indexes can leak data |
| Connector exceeds log retention | Detect gaps + resnapshot | Never resume silently |
| Multi-source projection | Per-source watermarks/versions | Never invent a global revision |
| Worker crashes after sink write | Replay idempotently, ACK after apply | At-least-once is normal |
| Sink overloaded | Backpressure, retry budgets, DLQs | Never checkpoint as succeeded |
| Unsure whether projection is accurate | Reconciliation + targeted repair | Matching row counts are insufficient |

**Conclusion:** Synchronizing **search indexes, caches, and derived read tables** is a problem of **maintaining controlled state consistency across multiple system boundaries**, not merely sending messages. Outboxes/CDC bring committed changes into the pipeline, yet reliability requires **snapshot + stream handoffs**, event envelopes with identities/versions, **idempotent consumers**, guards against stale writes, **tombstones**, proper checkpoints after sink application, schema/reindex management, ACL enforcement, load limits, and **reconciliation**. Every read model must have an explicit **source-of-truth, freshness, and failure contract**. Only when you can rebuild, replay, and prove freshness and accuracy right where users read does a projection become a durable pillar of a NoSQL architecture.
