# Representing the Same Business Domain in Two Different Data Models

## 1. Why might the same order require two different data organizations?

A Java order-management application has familiar features:

- Customers create orders containing multiple product line items.
- Customers view order details by order ID.
- Customers view a list of their 20 most recent orders.
- Staff update order status along a valid sequence: created → confirmed → shipped → delivered; occasionally cancelled.
- Customer support views the history of status changes.
- The system guarantees no duplicate orders are created when a client retries a request after a timeout.

That business logic can be stored as a **document** containing the entire order, or across **multiple query-driven tables/partitions**. Both represent the same business domain, yet they differ in how they guarantee fast queries, atomic updates, cross-view synchronization, and scaling under load.

In this lesson, we use **MongoDB (document model)** and **Apache Cassandra (wide-column, query-oriented model)** as two illustrative implementations. We do not assume either system is “better” in every situation. The goal is to produce two comparable designs for the same business requirements, highlighting both the **ergonomics** and the **consistency/guarantee boundaries** of each engine.

This lesson belongs to the **Database No SQL** module, chapter **Integrated Practice**, topic **“Representing the Same Business Domain in Two Different Data Models”**.

> **Key takeaway:** Moving from a document model to a wide-column model is not just swapping `INSERT`/`find` syntax. You typically have to change **aggregate boundaries, access keys, data duplication patterns, multi-view write paths, consistency policies, and data verification mechanisms**.

### Learning Objectives

After this lesson, you will be able to:

1. Summarize a business domain using entities, invariants, queries, and write paths.
2. Design MongoDB documents and Cassandra tables serving the **same user stories**.
3. Distinguish authoritative source-of-truth data from replicated read models and projections.
4. Choose `_id`, partition keys, clustering columns, and indexes based on access patterns.
5. Explain atomic updates, compare-and-set, transactions, LWT, and multi-partition limits.
6. Plan create/update/list/history, idempotency, pagination, and deletion across both models.
7. Design Java 17 domain and repository code independent of the storage engine.
8. Define test criteria comparing behavior and business invariants rather than merely checking JSON similarity.
9. Evaluate write amplification, fan-out, partition growth, indexing, replication, consistency, and cost.
10. Choose a data model with evidence or plan a migration when access patterns evolve.

## 2. Defining the shared business problem

Let us name the service **Order Service**.

### 2.1. Data of an order

An order contains:

| Field | Meaning | Illustrative constraint |
|---|---|---|
| `orderId` | Unique system-assigned identifier | Immutable, non-null |
| `customerId` | Order owner | Immutable once created |
| `createdAt` | Creation timestamp | UTC instant, immutable |
| `updatedAt` | Most recent update timestamp | Non-decreasing |
| `status` | Status | Value belonging to the state machine |
| `currency` | Currency unit | E.g., `VND` |
| `totalMinor` | Total amount in the defined minor unit | Integer, non-negative |
| `items` | List of line items | Non-empty, bounded count |
| `version` | Aggregate version | Increments on committed changes |
| `requestId` | Idempotency key for creation command | Unique per contract |
| `events` | Status history | Complete, logically ordered |

Sample order:

```json
{
  "orderId": "O-1001",
  "customerId": "C-42",
  "createdAt": "2026-11-14T08:30:00Z",
  "updatedAt": "2026-11-14T08:30:00Z",
  "status": "CREATED",
  "currency": "VND",
  "totalMinor": 350000,
  "items": [
    {"sku": "BOOK-01", "quantity": 2, "unitPriceMinor": 100000},
    {"sku": "PEN-03", "quantity": 3, "unitPriceMinor": 50000}
  ],
  "version": 1,
  "requestId": "req-9a1"
}
```

Here `totalMinor` is the monetary unit **defined by the data contract for VND in this example**; never assume every currency has two decimal places. Never use `double` to sum money.

### 2.2. API requirements

| API/use case | Access pattern | Expectations |
|---|---|---|
| Create order | `POST /orders`, requestId | Never duplicate logical order |
| View details | `GET /orders/{orderId}` | Read complete items, status, version |
| List by customer | `GET /customers/{customerId}/orders?limit=20` | Newest first; stable pagination |
| Change status | `PATCH /orders/{orderId}/status` | Valid transitions, prevent stale writes |
| View events | `GET /orders/{orderId}/events` | Ordered by version/sequence |
| Cancel | `POST /orders/{orderId}/cancel` | Cannot cancel shipped/delivered orders |
| Reconcile | Verify by IDs/versions | No missing, duplicate, or conflicting records |
| Restore | Restore/replay | Never resurrect policy-deleted orders |

### 2.3. What is intentionally excluded from the order

Inventory, actual payment capture, and shipping have their own transactional and consistency boundaries. This lesson does **not** promise that creating an order while deducting inventory or charging payment across two systems happens in a single atomic transaction without designing an inter-service protocol.

Assume orders are created in `CREATED` status, while reservation and payment are handled by workflows with idempotency and compensation when needed.

## 3. Invariants that must hold in every model

### 3.1. Monetary invariant

\[
totalMinor=\sum_{i=1}^{n}quantity_i\times unitPriceMinor_i
\]

with `quantity_i > 0`, `unitPriceMinor_i >= 0`, and explicit overflow bounds. In Java, use `Math.multiplyExact`/`Math.addExact` or `BigInteger` if values can exceed `long`.

### 3.2. Identity invariant

One `orderId` identifies one logical order. For a `requestId` within the same idempotency scope:

```text
same customerId + same requestId + same request payload
 -> at most one committed logical order
```

If a `requestId` is reused with a different payload, return a conflict/rejection per contract—never silently return the old order for a different business request.

### 3.3. State invariant

```mermaid
flowchart LR
    C["CREATED"] --> F["CONFIRMED"]
    F --> S["SHIPPED"]
    S --> D["DELIVERED"]
    C --> X["CANCELLED"]
    F --> X
```

Transitions like `SHIPPED→CREATED` or `DELIVERED→CANCELLED` are disallowed in this example unless the domain explicitly adds a separate return/refund workflow.

### 3.4. Version invariant

Every committed state change advances `version` from \(v\) to \(v+1\). An update based on a stale version must never overwrite a newer version.

### 3.5. Access control invariant

Customer C-42 must not view or modify orders belonging to C-99 even if they know `orderId`. Always enforce owner/tenant checks at the authorization layer; partition keys, collection names, and routes are no substitute for access control.

### 3.6. History invariant

If an order at version 3 is `SHIPPED`, the history must contain sufficient evidence explaining changes up to version 3 according to the chosen business guarantee. If events are stored elsewhere via an eventual projection, never claim that history is always instantaneously synchronized with the aggregate.

## 4. Choosing one source of truth and classifying views

A design may include:

- **Authoritative order:** determines status, total, owner, and version.
- **Customer order feed:** a list representation to serve recent orders quickly.
- **Order event history:** history of state transitions.
- **Search/read cache:** derived data serving fast queries.
- **Idempotency ledger:** maps `requestId` to `orderId` and outcome.

If each view updates at different times, explicitly declare:

| Component | Correctness to preserve | Can it be stale? |
|---|---|---|
| Order detail | Must not violate state/version | Depends on read consistency, but it is authoritative |
| Customer feed | Never show another user's order, no duplicates | May lag by a few seconds if the contract allows |
| Event history | Accurate order/version/event IDs | May lag if asynchronous |
| Search index | Must respect tenant/deletion policies | May lag within the freshness SLO |
| Idempotency mapping | One request produces one effect | Needs strong guard on the write path |

### 4.1. Do not lump all read models into “immediately consistent data”

MongoDB can update multiple documents inside a transaction if deployment configuration and limits permit. Cassandra typically uses query-specific tables updated separately; a logged batch is not transaction isolation across multiple partitions. Both paths can meet the **same application-level requirements** through different protocols and visibility lags, but you cannot automatically treat them as having identical consistency semantics.

## 5. Two data modeling mindsets

### 5.1. Document model

Design questions:

- What is usually read and modified as **one aggregate**?
- What should be embedded in the document for single-read retrieval?
- Does the document have size or update-frequency limits?
- What indexes are needed for queries outside the primary key?
- When transactional consistency across collections is needed, is it supported and at what cost?

Typical structure:

```text
orders collection
  -> order document
       -> embedded line items
       -> status/version/timestamps
```

### 5.2. Wide-column/query-first model

Design questions:

- Which partition key does each query access?
- What data must live in the same partition for efficient reads?
- How do we query order details, customer lists, and event history without joins or fan-out?
- Which fields must be duplicated across tables?
- How are replicas updated, and how do we handle lag, duplicates, and reordering?
- Can partitions grow unboundedly per customer or per order?

Typical structure:

```text
orders_by_id        (PK = order_id)
orders_by_customer  (PK = customer_id or customer+bucket)
order_events        (PK = order_id, clustering by version)
idempotency_by_req  (PK = customer_id + request_id)
```

### 5.3. Not a 1-to-1 mapping between “DB category” and every choice

MongoDB can also denormalize across multiple collections; Cassandra can use collections or UDTs appropriately to hold bounded data. The comparison here contrasts two **concrete designs**, not a claim that every document store or every wide-column store must look exactly like these examples.

## 6. Access pattern matrix guiding both models

| Use case | Access key | Assumed frequency | Required consistency |
|---|---|---|---|
| Get detail | `orderId` | High | Correct authorization and version |
| List recent | `customerId + createdAt` | Very high | May be stale up to SLA bound |
| Update status | `orderId + expectedVersion` | Medium | CAS/atomic on aggregate |
| List events | `orderId + version range` | Low–medium | Correct order/version |
| Create idempotently | `customerId + requestId` | High | No double-create |
| Daily reporting | Date + status | Batch | Eventual acceptable |
| Customer deletion | `customerId` | Rare, critical | Purge data per retention/privacy |

A good design does **not** optimize solely for the highest-QPS use case: correct write paths and compliance may require costlier mechanisms to uphold invariants.

## 7. Model A — MongoDB: one document for the order aggregate

### 7.1. Sample document

```javascript
{
  _id: "O-1001",
  customerId: "C-42",
  requestId: "req-9a1",
  createdAt: ISODate("2026-11-14T08:30:00Z"),
  updatedAt: ISODate("2026-11-14T08:30:00Z"),
  status: "CREATED",
  currency: "VND",
  totalMinor: NumberLong("350000"),
  version: NumberLong("1"),
  items: [
    {sku: "BOOK-01", quantity: 2, unitPriceMinor: NumberLong("100000")},
    {sku: "PEN-03", quantity: 3, unitPriceMinor: NumberLong("50000")}
  ],
  schemaVersion: 1
}
```

In MongoDB, `_id` has a default unique index. The bounded `items` list is embedded so a single point lookup returns the whole aggregate at once, simplifying most read paths.

### 7.2. Embedding boundaries

Suppose orders have at most 50 line items, items are small, and they are normally read alongside the order. Embedding makes sense. Do **not** embed unbounded audit events, product images, or every webhook retry into the same document; BSON documents have a maximum size limit, and continuously growing documents cause document rewrites, latency spikes, and contended updates.

### 7.3. Immutable fields

`_id`, `customerId`, `requestId`, `createdAt`, and the item/price snapshot at order creation should generally remain immutable. `status`, `updatedAt`, and `version` evolve per the state machine. If modifying items post-creation is allowed, totals must update atomically under the same aggregate invariant.

### 7.4. Monetary invariant

The Java application computes `totalMinor` from line items and validates before insert. A document validator can check basic types and ranges; do not assume a validator can cleanly express every pricing formula or business state machine. Integration tests must cover domain logic and all write paths.

## 8. MongoDB indexes for the same user stories

```javascript
db.orders.createIndex(
  { customerId: 1, createdAt: -1, _id: -1 },
  { name: "by_customer_recent" }
)

db.orders.createIndex(
  { customerId: 1, requestId: 1 },
  { unique: true, name: "uniq_request_per_customer" }
)
```

### 8.1. Why is the list index compound?

Query:

```javascript
db.orders.find({ customerId: "C-42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

A compound index supports filtering by `customerId` and newest-first ordering with `_id` as a tie-breaker. Do not assume it is always covered (index-only): returning `items` requires fetching documents; verify with `explain()`.

### 8.2. Idempotency index and `_id`

A unique index on `(customerId,requestId)` prevents two inserts with the same request ID for the same customer. You **must** check the request payload hash or business identity on collision and return the exact prior outcome. A unique index alone does not implement the full idempotency protocol.

### 8.3. Business-specific indexes

If staff filter `status` by date, a dedicated index may be needed. However, each index increases storage footprint and write amplification. Never index every field and expect write throughput to stay unchanged.

### 8.4. Horizontal partitioning

When sharding MongoDB, shard key selection affects query routing and uniqueness constraints. Do not assume a unique compound index on arbitrary fields behaves cluster-wide identically to an unsharded replica set; design shard keys, indexes, and idempotency scope according to your deployed MongoDB version's rules.

## 9. MongoDB: reading details and lists

### 9.1. Fetching one order

```javascript
db.orders.findOne({ _id: "O-1001" })
```

This read path returns the entire bounded item list. The application verifies `customerId` belongs to the authenticated user before returning data; never treat knowledge of `_id` as authorization.

### 9.2. Most recent list and stable pagination

First page:

```javascript
db.orders.find({ customerId: "C-42" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

Next page using cursor `(lastCreatedAt,lastId)`:

```javascript
db.orders.find({
  customerId: "C-42",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-14T08:00:00Z") } },
    {
      createdAt: ISODate("2026-11-14T08:00:00Z"),
      _id: { $lt: "O-0999" }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
```

This is **keyset pagination** over an immutable sort key. Under concurrent inserts, “subsequent pages” do not equal a consistent snapshot across the entire collection unless a snapshot/time-bound contract is used. Include a version or cutoff in the cursor when a frozen view is required.

### 9.3. Query the customer feed directly or build a view?

MongoDB can serve the customer feed directly from the indexed `orders` collection. When traffic grows too high or a distinct shape is needed, you can build a separate projection—trading off eventual consistency and maintenance cost just like other systems. Never assume a document model automatically avoids data duplication.

## 10. MongoDB: conditional status updates

Suppose an order is at version 1 with status `CREATED`, and a worker wants to transition it to `CONFIRMED`.

```javascript
db.orders.findOneAndUpdate(
  {
    _id: "O-1001",
    status: "CREATED",
    version: NumberLong("1")
  },
  {
    $set: {
      status: "CONFIRMED",
      updatedAt: ISODate("2026-11-14T08:35:00Z")
    },
    $inc: { version: NumberLong("1") }
  },
  { returnDocument: "after" }
)
```

### 10.1. Advantage of single-document atomic updates

Within a single document, checking `_id/status/version` and updating status/version happen in one atomic write operation. If two workers both try version 1, only one matches the condition and succeeds; the other receives “no document matched” and must re-read or return a conflict rather than retrying without the version guard.

### 10.2. The state machine still requires domain validation

An invalid command like `CREATED→DELIVERED` could still execute in `findOneAndUpdate` if the status guard is missing. The repository or service must validate allowed transitions and keep `expectedStatus` in the filter or apply equivalent logic.

### 10.3. Unknown outcome

A client timeout does not prove an update failed to commit. Retry using a stable command/operation ID, reading current state/version or checking a corresponding transactional ledger. Never blindly re-run `$inc` without the precondition.

### 10.4. Timestamps and monotonic versions

`updatedAt` is for display and auditing—**never** replace `version` with timestamps as a CAS token when clocks can skew. MongoDB BSON Date has millisecond precision; when strict event ordering is needed, rely on `version` and event IDs.

## 11. MongoDB: event history and outbox

Embedding all events inside the order document causes unbounded growth. An alternative design:

```javascript
db.orderEvents.insertOne({
  _id: "evt-O-1001-v2",
  orderId: "O-1001",
  version: NumberLong("2"),
  type: "STATUS_CHANGED",
  from: "CREATED",
  to: "CONFIRMED",
  occurredAt: ISODate("2026-11-14T08:35:00Z")
})
```

Index:

```javascript
db.orderEvents.createIndex(
  { orderId: 1, version: 1 },
  { unique: true, name: "events_by_order_version" }
)
```

### 11.1. The dual-write problem

If updating `orders` succeeds but inserting into `orderEvents` fails, history misses an event. If inserting the event happens first and the status update fails, history records an event that has no matching business state.

### 11.2. Options

- In a MongoDB deployment supporting multi-document transactions: update the order and insert the event/outbox **within the same transaction**, with suitable write concern/read semantics and handling for unknown commits and retries.
- Or make the event/operation ledger authoritative and derive state projections via a defined protocol.
- Or accept eventual audit/history with a reconciliation process if business rules allow (typically unsuitable for strict audits).

### 11.3. An outbox does not automatically deliver exactly-once

An outbox record commits alongside the order, yet a publisher may emit duplicates on retry. Consumers must be idempotent by `eventId`/`version`, and the source can track publish status or checkpoints per a supported process. Never treat “Kafka message sent” as proof that the source transaction committed without explicit linkage.

## 12. MongoDB: strengths and limits of the document model

**Well suited when:**

- Bounded items are read together with the order.
- Order status/version updates atomically within one document.
- Flexible queries across multiple fields are served via indexes.
- Data shape/schema evolves across versions.
- One source collection can serve multiple query patterns.

**Considerations when:**

- Items or events grow beyond document size limits or mutate very frequently.
- A single order document experiences heavy write contention.
- Duplicating many read views and indexes increases write amplification.
- Cross-document transactions add cost and complexity.
- Poorly chosen shard keys create hot shards, scatter-gather queries, or unique index restrictions.
- Reporting scans across full history impact OLTP latency.
- Documents with missing vs. explicit null optional fields lack schema versioning.

## 13. Model B — Cassandra: query-driven data layout

With Cassandra, the main goal is to design tables tailored to each query pattern. Do not assume arbitrary relational joins or that any secondary index can replace partition-key-based access.

### 13.1. Primary tables

```text
orders_by_id
  PK: order_id
  -> authoritative order status/version/items snapshot

orders_by_customer_day
  PK: (customer_id, day_bucket)
  clustering: created_at DESC, order_id ASC/DESC
  -> 20 most recent orders and per-day pagination

order_events_by_order
  PK: order_id
  clustering: event_version
  -> status history

idempotency_by_customer_request
  PK: (customer_id, request_id)
  -> one request mapped to one order
```

There is **deliberate data duplication** between `orders_by_id` and `orders_by_customer_day`, such as `status`, `total_minor`, and `created_at`. This intentional denormalization avoids joins at read time.

### 13.2. Authority choices

In this lesson, `orders_by_id` holds **order detail authority**. Feed and history tables are updated in a controlled way from an event/ledger or reconcilable workflow; do not promise instantaneous consistency across all of them when writes span multiple partitions.

### 13.3. Tradeoff table

| Dimension | MongoDB document | Cassandra query-first |
|---|---|---|
| Order detail | Single document with items | Single optimized partition/row |
| Customer recent | Index on collection | Table keyed by customer/day bucket |
| State CAS | Filter + atomic document update | Conditional update/LWT when needed |
| Event history | Separate collection or outbox | Table partitioned by order |
| Data duplication | Generally lower for these queries | Deliberately duplicated across tables |
| Flexible ad-hoc filters | Advantage via indexes/aggregation | Typically requires query-specific tables |
| Cross-view atomicity | Transactional when deployment supports | No default atomic isolation across partitions |
| Growth control | Document limit, indexes, shard design | Partition key/bucket/TTL/compaction design |
## 14. Cassandra CQL: order storage schema

The examples below assume **a keyspace provisioned in a test environment**. Replication factor, datacenter names, authentication, and CQL version must match the actual cluster; never copy illustrative CQL snippets straight to production without a runbook.

### 14.1. Bounded line-item type

```sql
CREATE TYPE order_line (
    sku text,
    quantity int,
    unit_price_minor bigint
);
```

### 14.2. Authoritative detail table

```sql
CREATE TABLE orders_by_id (
    order_id text PRIMARY KEY,
    customer_id text,
    request_id text,
    payload_sha256 text,
    created_at timestamp,
    updated_at timestamp,
    status text,
    currency text,
    total_minor bigint,
    items frozen<list<frozen<order_line>>>,
    version bigint,
    schema_version int
);
```

An order has **bounded items**, so storing them as a frozen collection in one row/partition works well. If the business permits tens of thousands of items per order, design separate bounded subpartitions/tables with an invariant protocol—do not turn a frozen list into an unbounded structure.

### 14.3. List table by customer and day

```sql
CREATE TABLE orders_by_customer_day (
    customer_id text,
    day_bucket date,
    created_at timestamp,
    order_id text,
    status text,
    currency text,
    total_minor bigint,
    version bigint,
    PRIMARY KEY (
        (customer_id, day_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Here `day_bucket` is the **UTC date of `created_at`** per contract—do not use the default timezone of a node or Java app. If the product requires business-region dates, document `ZoneId` and a consistent bucketing rule.

### 14.4. History table by order

```sql
CREATE TABLE order_events_by_order (
    order_id text,
    version bigint,
    event_id text,
    occurred_at timestamp,
    event_type text,
    from_status text,
    to_status text,
    PRIMARY KEY ((order_id), version)
) WITH CLUSTERING ORDER BY (version ASC);
```

One partition holds events for one order, clustered by `version`. If an order's history can grow indefinitely, apply retention, bucketing, or separate archiving, and test cross-bucket queries.

### 14.5. Request mapping table

```sql
CREATE TABLE idempotency_by_customer_request (
    customer_id text,
    request_id text,
    order_id text,
    payload_sha256 text,
    outcome text,
    PRIMARY KEY ((customer_id, request_id))
);
```

Here the composite partition key `(customer_id,request_id)` maps each request to a single logical key while avoiding funneling every request from a whale tenant into one partition keyed solely by `customer_id`. However, **this table does not automatically form an atomic transaction with `orders_by_id`**; authority selection and partial-failure recovery are covered below.

### 14.6. Why multiple tables?

Cassandra is not optimized for an arbitrary query like:

```sql
SELECT * FROM orders_by_id
WHERE customer_id = 'C-42'
ORDER BY created_at DESC
LIMIT 20;
```

`customer_id` is not the partition key of `orders_by_id`. Do not turn on `ALLOW FILTERING` as a general solution for customer feeds at scale. Create `orders_by_customer_day` specifically for that access pattern.

## 15. Cassandra: querying details, feed, and history

### 15.1. Detail by order ID

```sql
SELECT order_id, customer_id, created_at, status,
       currency, total_minor, items, version
FROM orders_by_id
WHERE order_id = 'O-1001';
```

This is a single-partition point lookup. The application checks `customer_id` before returning the result.

### 15.2. List within a bucket

```sql
SELECT order_id, created_at, status, total_minor, version
FROM orders_by_customer_day
WHERE customer_id = 'C-42'
  AND day_bucket = '2026-11-14'
LIMIT 20;
```

Data is ordered inside the partition according to the declared clustering order; still verify driver paging/paging state and query semantics for your specific CQL and driver version.

### 15.3. Reading across multiple days

To return the “20 most recent orders” when a single day has only 3 orders:

1. Determine the current day per the bucket contract.
2. Query the latest bucket with a bounded page size.
3. If fewer than 20 items are returned, query the previous day.
4. Merge in `(createdAt DESC, orderId DESC)` order.
5. Construct an opaque cursor holding bucket position/last composite key, scope, schema/routing version, and expiry.
6. Respect deadlines and max-bucket bounds; if the product needs to query years of cold data, design an appropriate index/table or separate search/projection.

Do not run `SELECT ... WHERE customer_id = ?` omitting `day_bucket` and expect Cassandra to scan all partitions like a relational SQL database.

### 15.4. History by version

```sql
SELECT version, event_id, event_type, from_status,
       to_status, occurred_at
FROM order_events_by_order
WHERE order_id = 'O-1001';
```

You can also bound a version range:

```sql
SELECT version, event_type, occurred_at
FROM order_events_by_order
WHERE order_id = 'O-1001'
  AND version >= 2
  AND version < 50;
```

This query aligns cleanly with clustering by `version`, avoiding full-table scans.

## 16. Cassandra: conditional single-key order creation

An authoritative detail write:

```sql
INSERT INTO orders_by_id (
    order_id, customer_id, request_id, payload_sha256,
    created_at, updated_at, status, currency, total_minor,
    items, version, schema_version
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

Use prepared statements and proper Java driver bindings. `IF NOT EXISTS` is a conditional write powered by Cassandra's LWT mechanism, whose latency and consistency semantics must be benchmarked.

### 16.1. Why is that not enough for idempotency?

If each retry generates a **different `orderId`**, both `INSERT ... IF NOT EXISTS` statements can succeed. Idempotency must rely on a stable identity for the same command:

- Server-validated scoped request/operation ID.
- Deterministic/stable order ID mapping.
- Payload hash to detect `requestId` reuse with a different body.
- Conditional creation producing at most one effect.
- Retry/unknown-outcome lookup under the same identity.

### 16.2. Two valid strategies depending on the contract

**Strategy A — ID derived deterministically from idempotency scope:**

```text
orderId = stableDeterministicId(customerId, requestId)
```

Every retry targets the same `orders_by_id` partition, allowing `IF NOT EXISTS` to prevent double-creation. ID generation must be collision-free within the accepted domain, stable across deployments, and never replace authorization; store the payload hash to reject mismatched reuse.

**Strategy B — separate authoritative request ledger:**

`idempotency_by_customer_request` is guarded by a conditional insert, and order creation follows a workflow. Because these are **two separate partitions/tables**, you must still define recovery when the ledger has reserved an ID before the order row is created, or vice versa. A state machine with `PENDING/COMMITTED/FAILED`, leases, and reconciliation can resolve this.

### 16.3. Do not treat a logged batch as a multi-partition transaction

Cassandra `BATCH`—even a logged batch—provides different atomicity and availability guarantees than a serializable multi-row RDBMS transaction. It does **not** provide isolation equivalent to a multi-document MongoDB transaction across independent partitions. Never use `BATCH` to claim that creating the order, feed entry, and event row together forms a serializable snapshot commit.

### 16.4. Updating derived views

Once the authoritative order exists, update the customer feed and history via a versioned, idempotent event/projection pipeline or a workflow with guaranteed recovery and reconciliation. State clearly that the feed can lag within SLA; never quietly promise “instant” updates without a mechanism to back it up.

## 17. Cassandra: updating status with LWT

Example:

```sql
UPDATE orders_by_id
SET status = 'CONFIRMED',
    updated_at = ?,
    version = 2
WHERE order_id = 'O-1001'
IF version = 1 AND status = 'CREATED';
```

### 17.1. Checking `[applied]`

An LWT can return `[applied]=false` because another writer already updated the row or the condition did not match. This is a **business concurrency conflict** that must be handled—never retry blindly with an unconditional update.

### 17.2. When to use LWT?

Use LWT when the application needs serialized decisions on a single partition, such as state transitions. LWT is typically costlier than normal writes; benchmarks should measure hot-key contention, p99 latency, timeouts, and conditional failure rates. Do not apply LWT unnecessarily to metrics counters or append-only event inserts.

### 17.3. CQL timestamps are not versions

`updated_at` serves auditing and display; never rely on client machine clocks to resolve update conflicts in place of `version` CAS.

### 17.4. Partial updates and UNSET values

In the Cassandra Java driver, binding optional fields may use `UNSET` semantics distinct from setting `null` (which creates tombstones). For status transitions, ensure nullable DTO fields do not accidentally wipe `customer_id` or `total_minor`. Build statements that mutate only the permitted columns.

### 17.5. State transitions and events

After an LWT update succeeds, a process may crash before writing to `order_events_by_order`. Thus, **two separate tables do not automatically provide atomic transition + event append**. For complete history, design a durable event authority/outbox/protocol, or at least a mechanism to emit and reconcile events from authoritative versions and metadata.

You cannot accurately reconstruct every historical transition solely from current `status/version` without durable event metadata. One constrained option is storing status alongside a `pendingEvent` within **the same authoritative row** and blocking subsequent transitions until event persistence is confirmed; this carries throughput and availability tradeoffs and requires retry handling. Systems needing strict audit guarantees may prefer an event-sourced aggregate/log with matching transaction semantics.

## 18. Cassandra: read-model tables and out-of-order events

For instance, the `orders_by_customer_day` projection stores `version` to prevent event v2 from overwriting v3.

### 18.1. Sample event

```json
{
  "eventId": "evt-O-1001-v2",
  "orderId": "O-1001",
  "customerId": "C-42",
  "sourceVersion": 2,
  "type": "STATUS_CHANGED",
  "status": "CONFIRMED",
  "createdAt": "2026-11-14T08:30:00Z",
  "occurredAt": "2026-11-14T08:35:00Z"
}
```

### 18.2. Applying per-row versioning

Illustrative logic:

```text
lookup (customerId, dayBucket, createdAt, orderId)
if missing:
    create initial projection with expected version
else if event.sourceVersion > stored.version:
    apply compare-and-set with expected stored.version
else:
    skip duplicate/stale event
```

Plain read-then-write is **insufficient** when multiple consumers compete; if monotonicity is required, use conditional updates/LWT or a proven per-aggregate serialization protocol.

### 18.3. A warning when event v3 arrives before v2

If event v3 carries a **full snapshot of status/total/owner**, you can apply v3 first and skip v2 for the “current order” projection. However, audit history must still retain event v2 if required by contract. If events carry only deltas like `increment by 5`, skipping v2 corrupts state. Design event payloads and consumer algorithms accordingly.

### 18.4. Feed rows may exist while being stale

The Cassandra customer feed might return `CREATED` while the authoritative detail is already `CONFIRMED`. The contract can:

- Display an eventual feed within a freshness SLO.
- Re-read authoritative detail when the user opens an order.
- Or omit status from the feed, returning only order IDs and hydrating status from the source (trading off read amplification).
- Or select an engine/view with stronger consistency if requirements demand it.

### 18.5. Preventing duplicate rows

Primary key `(customerId,dayBucket,createdAt,orderId)` turns replays of the same order into upserts on the same row. However, if routing logic changes `dayBucket` or mutates `createdAt`, the same order lands in a different row. Keep `createdAt` and bucketing rules immutable and track `routingVersion` across migrations.

## 19. Cassandra: partition growth, clustering, and retention

### 19.1. Customer feed by day

Partition key `(customerId,dayBucket)` bounds daily order volume per partition. Still, a whale customer placing millions of orders in one day will create an oversized partition; add an hourly bucket or stripe if needed.

### 19.2. Event history by order

A normal order has only a few transitions, keeping event partitions small. If an audit log absorbs unbounded retries, webhooks, or diverse event types, bound or bucket event history instead of letting one partition grow forever.

### 19.3. TTL and data deletion

TTL expires logical data after a period, but generates tombstones and impacts repair and compaction. If financial compliance requires long retention, do not enable TTL indiscriminately. When deleting for privacy compliance, ensure read models, backups/restores, and event logs honor the policy.

### 19.4. Quorum does not eliminate schema duplication

RF=3 with `LOCAL_QUORUM` provides consistency guarantees for **a single partition/key** under that consistency level. It does not make `orders_by_id` and `orders_by_customer_day` update together or create automatic cross-table transactions.

### 19.5. Measure compaction and repair under skew

`orders_by_customer_day` for hot customers and event tables grow very differently. Benchmark partition sizes, tombstones, compaction, streaming, node failures, and read p99 per query path.

## 20. Representing the same record in both models

### 20.1. MongoDB

```json
{
  "_id": "O-1001",
  "customerId": "C-42",
  "status": "CONFIRMED",
  "version": 2,
  "totalMinor": 350000,
  "items": [
    {"sku": "BOOK-01", "quantity": 2, "unitPriceMinor": 100000},
    {"sku": "PEN-03", "quantity": 3, "unitPriceMinor": 50000}
  ]
}
```

### 20.2. Cassandra: detail authority (conceptual row)

| order_id | customer_id | status | version | total_minor | items |
|---|---|---|---:|---:|---|
| O-1001 | C-42 | CONFIRMED | 2 | 350000 | Frozen list of two order_line values |

### 20.3. Cassandra: customer feed (conceptual row)

| customer_id | day_bucket | created_at | order_id | status | version |
|---|---|---|---|---|---:|
| C-42 | 2026-11-14 | 2026-11-14T08:30:00Z | O-1001 | CONFIRMED | 2 |

### 20.4. Cassandra: event history (conceptual rows)

| order_id | version | event_type | from_status | to_status |
|---|---:|---|---|---|
| O-1001 | 1 | ORDER_CREATED | — | CREATED |
| O-1001 | 2 | STATUS_CHANGED | CREATED | CONFIRMED |

**Same business fact**, yet Cassandra maintains multiple distinct storage artifacts. When designing benchmarks and tests, measure **synchronization** across them—not just the latency of a single CQL statement.

## 21. Operation comparison: create order

### 21.1. Document path

```mermaid
flowchart LR
  A["Validate command + idempotency"] --> M["MongoDB unique index + insert"]
  M --> B["Order document committed"]
  B --> C["Event/outbox in transaction if required"]
  C --> D["Respond orderId + version"]
```

- A single order document is the aggregate source.
- Unique index plus payload matching protects the idempotency scope.
- If event/outbox is part of the invariant, use supported multi-document transactions or an alternative authority protocol.
- Unknown commits require lookup by `requestId`/`orderId`.

### 21.2. Wide-column path

```mermaid
flowchart LR
  A["Validate command + stable orderId"] --> C["Cassandra IF NOT EXISTS in orders_by_id"]
  C --> D["Detail authority committed"]
  D --> E["Durable event/recovery protocol"]
  E --> F["Async projections for feed/history"]
  F --> G["Respond according to API contract"]
```

- Conditional create protects one partition given a stable order ID.
- Feed and history may update asynchronously afterward.
- If the API must succeed only when **history is durably recorded**, verify the event protocol before responding.
- Never assume `[applied]=true` on the source table means all tables committed together.

### 21.3. Checking after a timeout

Both models need an API such as `GET outcome by requestId` or lookup by deterministic `orderId`/ledger so client retries never create a second order. Distinguish:

```text
NOT_FOUND_AND_SAFE_TO_RETRY
COMMITTED_ORDER_EXISTS
IN_PROGRESS_OR_UNKNOWN
CONFLICTING_REQUEST_PAYLOAD
```

Never automatically classify every timeout as `NOT_FOUND` if read consistency or asynchronous propagation cannot prove absence.

## 22. Operation comparison: change status

### 22.1. MongoDB

Update a single document with a `status/version` guard, and if audit events/outbox must commit together, use a multi-document transaction per supported deployment and driver. Document `version` increments once per logical status transition.

### 22.2. Cassandra

Update `orders_by_id` using LWT `IF version=? AND status=?`, check `[applied]`, and update projections using event IDs/`sourceVersion` with reconciliation. When auditing is strict, ensure a durable event-capture mechanism alongside the decision rather than merely “writing to the events table later.”

### 22.3. Shared acceptance criteria

- Only one worker transitions from CREATED v1 to CONFIRMED v2.
- Any competing worker expecting v1 receives a conflict or re-reads.
- Never allow `SHIPPED→CREATED`.
- Retrying the same operation ID does not increment `version` a second time.
- All views eventually reach version v2 within the freshness SLO.
- History reflects accurate versions without duplicate event effects.
- Customer authorization remains enforced.

## 23. Operation comparison: list customer orders

### 23.1. MongoDB

Query one indexed collection by `customerId + createdAt + _id`; feeds typically read from the same authoritative documents depending on read concern and read preference. A separate projection can be added when scale or shape demands it.

### 23.2. Cassandra

Query one or more `orders_by_customer_day` partitions, merge newest first, and either accept projection lag per contract or hydrate details per order for freshness. Query latency depends on bucket fan-out count, partition size, and clustering ranges.

### 23.3. How does pagination differ between the models?

- MongoDB: keyset cursor based on `(createdAt,_id)`, assisted by the compound index.
- Cassandra: cursor needs bucket position in addition to clustering keys; driver paging state should not be exposed as a long-lived cursor across schema or routing changes.
- Both: concurrent inserts/deletes can shift lists; if snapshot stability is required, enforce a cutoff/snapshot/reconciliation contract.

## 24. Operation comparison: history and audit

### 24.1. MongoDB

`orderEvents` collection indexed by `(orderId,version)`. Can commit transactionally with the order when requirements are strict and the deployment supports it. With async outbox consumers, event delivery may duplicate, requiring deduplication.

### 24.2. Cassandra

`order_events_by_order` clustered by `version` serves history reads efficiently. However, **writing to that table and changing status in another table** is not automatically atomic; choose an authority/event-source protocol and plan for projector crash recovery.

### 24.3. Audit requirements are stricter than read models

If compliance mandates “every confirmed transition has durable proof,” an eventual feed lagging by a few seconds may be acceptable, whereas a missing history event is not. Pipeline design must reflect that distinction.

### 24.4. Do not rely on wall-clock timestamps alone for ordering

`occurredAt` across multiple machines can skew and has coarser precision than update rates; use authoritative `version` or event sequences for ordering within an order.

## 25. System architecture diagram

```mermaid
flowchart TB
  subgraph Document["Implementation A — MongoDB"]
    W1["Order command"] --> D["orders document"]
    D --> E1["orderEvents / outbox"]
    D --> I1["Index by customer and createdAt"]
    I1 --> R1["Customer feed"]
  end
  subgraph Wide["Implementation B — Cassandra"]
    W2["Order command"] --> S["orders_by_id authority"]
    S --> O["Durable event / reconciliation mechanism"]
    O --> V["View projector"]
    V --> F["orders_by_customer_day"]
    V --> H["order_events_by_order"]
    F --> R2["Customer feed"]
  end
```

**Note:** The diagram does not imply Cassandra provides built-in “durable events” across tables; that component must be designed or selected by the application to satisfy invariants.

## 26. What stays invariant in Java code

Keep DTOs decoupled from document or row representations. The domain model should express business meaning:

```java
import java.time.Instant;
import java.util.List;

public record Order(
    String orderId,
    String customerId,
    String requestId,
    Instant createdAt,
    Instant updatedAt,
    OrderStatus status,
    String currency,
    long totalMinor,
    List<OrderLine> items,
    long version
) {}

public record OrderLine(
    String sku,
    int quantity,
    long unitPriceMinor
) {}

public enum OrderStatus {
    CREATED, CONFIRMED, SHIPPED, DELIVERED, CANCELLED
}
```

### 26.1. Validation in the domain, not delegated entirely to the DB

- `orderId/customerId/requestId` nonblank.
- `items` non-empty and within count limits.
- `quantity > 0`.
- `unitPriceMinor >= 0`.
- `totalMinor` equals exact sum without overflow.
- `currency` valid.
- `version >= 1`.
- Status transitions belong to the state machine.
- `createdAt`/`updatedAt` have UTC instant semantics.
- Never serialize raw secrets or PII in events.

### 26.2. Snapshot items rather than looking up current product prices

If a product's price changes after ordering, existing orders must retain the line-item price at creation time. Both MongoDB embedded items and Cassandra frozen item snapshots must enforce this.

## 27. Java 17: database-independent total calculation

```java
import java.util.List;
import java.util.Objects;

public final class OrderTotals {
    private OrderTotals() {}

    public static long calculate(List<OrderLine> items) {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty() || items.size() > 50) {
            throw new IllegalArgumentException(
                "items must contain 1..50 lines");
        }

        long total = 0;
        for (OrderLine line : items) {
            Objects.requireNonNull(line);
            if (line.sku() == null || line.sku().isBlank()) {
                throw new IllegalArgumentException("sku required");
            }
            if (line.quantity() <= 0 || line.unitPriceMinor() < 0) {
                throw new IllegalArgumentException("invalid line");
            }

            long subtotal = Math.multiplyExact(
                line.quantity(), line.unitPriceMinor());
            total = Math.addExact(total, subtotal);
        }
        return total;
    }
}
```

### 27.1. Why not `double`?

Money requires exact arithmetic; integer minor units work well when the currency contract defines the smallest unit and amounts fit in `long`. If products involve fractional discounts or multi-decimal rates, use `BigDecimal` with explicit rounding and convert to minor units at an approved step.

### 27.2. Domain-layer tests

```java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class OrderTotalsTest {
    @Test
    void sumsLinesExactly() {
        long result = OrderTotals.calculate(List.of(
            new OrderLine("BOOK-01", 2, 100000L),
            new OrderLine("PEN-03", 3, 50000L)
        ));
        assertEquals(350000L, result);
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> OrderTotals.calculate(List.of(
                new OrderLine("HUGE", 2, Long.MAX_VALUE)
            ))
        );
    }
}
```

These are unit tests for a business invariant; they do not yet verify persistence or cross-view correctness.
## 28. Shared repository layer to avoid storage-model coupling

The application can define contracts in business terms rather than driver method names:

```java
import java.time.Instant;
import java.util.Optional;

public interface OrderStore {
    Optional<Order> findById(String orderId);

    CreateOutcome createIfAbsent(Order order);

    TransitionOutcome changeStatus(
        String orderId,
        OrderStatus expectedStatus,
        long expectedVersion,
        OrderStatus nextStatus,
        Instant changedAt,
        String commandId
    );
}

public enum CreateOutcome {
    CREATED,
    ALREADY_EXISTS_SAME_COMMAND,
    CONFLICTING_COMMAND
}

public enum TransitionOutcome {
    APPLIED,
    VERSION_CONFLICT,
    NOT_FOUND,
    UNKNOWN_COMMIT
}
```

These declarations belong in separate Java files (`OrderStore.java`, `CreateOutcome.java`, `TransitionOutcome.java`). Do not put multiple public top-level types into a single file and expect the compiler to accept it.

### 28.1. Why should outcome not just be a boolean?

An update can:

- Succeed.
- Fail to find the order.
- Hit a version conflict.
- Request an invalid state transition.
- Time out with an **unknown commit outcome**.

Returning only `false` across all failure cases can mislead callers into retrying non-idempotent commands or returning the wrong HTTP status.

### 28.2. An interface does not erase consistency differences

Two implementations can share domain types, yet their semantics must reflect **what is actually provable**. For example, one implementation may guarantee only an eventual feed while the other reads the source directly. API contracts must surface freshness expectations or reconciliation requirements.

### 28.3. Do not turn a repository into a hidden relational join

If Cassandra's `findById` had to read four partitions because of a fragmented aggregate design, a clean abstraction would not save tail latency. Repository contracts must always be reviewed alongside the query and partition plan.

## 29. Java: state machine independent of MongoDB/Cassandra

```java
public final class OrderTransitions {
    private OrderTransitions() {}

    public static boolean allowed(
        OrderStatus from,
        OrderStatus to
    ) {
        return switch (from) {
            case CREATED ->
                to == OrderStatus.CONFIRMED
                || to == OrderStatus.CANCELLED;
            case CONFIRMED ->
                to == OrderStatus.SHIPPED
                || to == OrderStatus.CANCELLED;
            case SHIPPED -> to == OrderStatus.DELIVERED;
            case DELIVERED, CANCELLED -> false;
        };
    }

    public static void requireAllowed(
        OrderStatus from,
        OrderStatus to
    ) {
        if (!allowed(from, to)) {
            throw new IllegalArgumentException(
                "Invalid order transition: " + from + " -> " + to);
        }
    }
}
```

### 29.1. Same test suite for both models

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTransitionsTest {
    @Test
    void followsBusinessStateMachine() {
        assertTrue(OrderTransitions.allowed(
            OrderStatus.CREATED, OrderStatus.CONFIRMED));
        assertTrue(OrderTransitions.allowed(
            OrderStatus.CONFIRMED, OrderStatus.SHIPPED));
        assertFalse(OrderTransitions.allowed(
            OrderStatus.SHIPPED, OrderStatus.CREATED));
        assertFalse(OrderTransitions.allowed(
            OrderStatus.DELIVERED, OrderStatus.CANCELLED));
    }
}
```

### 29.2. Validate on the server, never trust the client

Clients must never send a target status and have the repository write it regardless of the state machine. Domain validation and CAS guards must live in a trusted service. A stale client holding an old version must never overwrite a newer status.

## 30. MongoDB Java driver: single-document status transition

An illustrative adapter using the MongoDB Sync Driver. Assumes the `orders` collection stores `_id` as string, `status` as string, and `version` as BSON Int64.

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoStatusAdapter {
    private final MongoCollection<Document> orders;

    public MongoStatusAdapter(
        MongoCollection<Document> orders
    ) {
        this.orders = orders;
    }

    public boolean tryTransition(
        String orderId,
        OrderStatus prior,
        long expectedVersion,
        OrderStatus next,
        Instant changedAt
    ) {
        OrderTransitions.requireAllowed(prior, next);

        var filter = and(
            eq("_id", orderId),
            eq("status", prior.name()),
            eq("version", expectedVersion)
        );

        var update = combine(
            set("status", next.name()),
            set("updatedAt", Date.from(changedAt)),
            inc("version", 1L)
        );

        Document result = orders.findOneAndUpdate(
            filter,
            update,
            new FindOneAndUpdateOptions()
                .returnDocument(ReturnDocument.AFTER)
        );

        return result != null;
    }
}
```

### 30.1. Limitations

- This snippet illustrates **single-document CAS**; it does not yet implement an auditing/outbox transaction or idempotent command ledger.
- `result == null` may indicate not-found, version conflict, or owner mismatch; if classification is required, read authoritative state under an appropriate read policy.
- Exceptions or timeouts may represent `UNKNOWN_COMMIT`—do not automatically treat them as `false`.
- `updatedAt` should come from a server/workflow timestamp contract; never treat client clocks as authoritative.
- If the collection is sharded, verify query targeting and index/shard-key rules.
- When events/outbox records must commit together, use a MongoDB transaction on a supported deployment and avoid placing external non-DB calls inside the transaction.

### 30.2. Why does this adapter not replace full MongoDB code?

A production API must also handle idempotency, transaction retries, read/write concerns, validation/authorization, and JSON mapping. This snippet demonstrates **single-document CAS** rather than providing a complete production system.

## 31. Cassandra Java driver: conditional update

With an Apache Cassandra Java Driver 4.x compatible with your deployment, prepare a statement:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

public final class CassandraStatusAdapter {
    private final CqlSession session;
    private final PreparedStatement transition;

    public CassandraStatusAdapter(CqlSession session) {
        this.session = session;
        this.transition = session.prepare(
            "UPDATE orders_by_id " +
            "SET status=?, updated_at=?, version=? " +
            "WHERE order_id=? " +
            "IF version=? AND status=?"
        );
    }

    public boolean tryTransition(
        String orderId,
        OrderStatus prior,
        long expectedVersion,
        OrderStatus next,
        Instant changedAt
    ) {
        OrderTransitions.requireAllowed(prior, next);

        long newVersion = Math.addExact(expectedVersion, 1);

        ResultSet rs = session.execute(transition.bind(
            next.name(),
            changedAt,
            newVersion,
            orderId,
            expectedVersion,
            prior.name()
        ));

        Row row = rs.one();
        if (row == null) {
            throw new IllegalStateException(
                "Missing conditional result");
        }
        return row.getBoolean("[applied]");
    }
}
```

### 31.1. Practical meaning

- `[applied]=true`: the conditional update on **one partition** succeeded.
- `[applied]=false`: the condition was not met; the caller must re-read and decide appropriately.
- Timeout/driver exception: the outcome may be unknown—never blindly retry a non-idempotent command by relaxing the condition.
- Choose serial consistency and regular consistency according to cluster topology and system guarantees; this can significantly affect latency.
- Feed and event tables are **not** updated by this CQL statement; a separate event/projection protocol is required.

### 31.2. LWT is not optimal for every write

LWT executes conditional consensus with higher overhead than normal writes in many workloads. Measure hot `orderId` contention, request p99 latency, and scale-out behavior rather than applying LWT to append-only logs that need no condition.

### 31.3. Testing driver mapping

Cassandra CQL `timestamp` typically maps to `Instant` in modern drivers; CQL `bigint` maps to Java `long`; frozen UDTs/lists require proper codecs and bindings. In real implementations, test round-tripping items, version, UTC precision, and null/`UNSET` semantics on your exact driver version.

## 32. Do not mistake similar code for identical guarantees

| Concern | Mongo status adapter | Cassandra status adapter |
|---|---|---|
| Where CAS executes | Filter/update on a document | LWT on a single partition |
| Unmatched result | `null` document | `[applied]=false` |
| Detecting not-found | Auxiliary read/contract | Auxiliary read/contract |
| Event/outbox in same commit | Multi-document transaction if supported | Not automatically atomic with other tables |
| Read-after-write guarantee | Read concern/read preference/session | CL and read protocol |
| Performance bottleneck | Contention on document/shard | LWT contention on partition |
| Timeout unknown commit | Must reconcile | Must reconcile |
| Projection updates | Often unnecessary for simple lists | Usually requires separate tables |

**Identical domain layers** do not prove identical consistency guarantees. Verify semantic behavior, not merely whether a method returns `true`.

## 33. Designing command IDs and safe retries

A status-change request:

```json
{
  "commandId": "cmd-O-1001-2",
  "expectedVersion": 1,
  "newStatus": "CONFIRMED"
}
```

### 33.1. Dangerous scenario

1. The server transitions v1→v2 successfully.
2. The response is lost over the network.
3. The client retries the command; CAS for v1 fails.
4. The caller sees a conflict and reports “not updated” even though the initial command succeeded.

### 33.2. Solution

Maintain a **durable command outcome ledger** or event record carrying `commandId` committed alongside the authoritative decision. On retry:

- If `commandId` already committed with matching payload, return the prior outcome.
- If `commandId` matches but payload differs, reject.
- If new, check state/version and attempt transition.
- If outcome is unknown, reconcile against the ledger or source state.

MongoDB can leverage multi-document transactions to record the command outcome alongside the state mutation. Cassandra requires a command authority/protocol with recovery semantics, such as deterministic command/event identity paired with conditional state transitions and durable pending decisions.

### 33.3. Is storing only `lastCommandId` enough?

If command B runs after command A, `lastCommandId` gets overwritten and a late retry of A loses its trace. Long-lived retry contracts require an independent ledger/retention store or an immutable event sequence rather than just a single trailing field.

### 33.4. Distinguish duplicate from stale

A duplicate of an already-committed command may return the same outcome; **a different stale command** must return a conflict. Never treat an already-`CONFIRMED` state as success for any `CREATED→CONFIRMED` request if command IDs or payloads do not match.

## 34. When data is duplicated across tables

Cassandra's `orders_by_customer_day` duplicates status and total from `orders_by_id`. There are three strategies:

### 34.1. Synchronous in-request writes

After writing the source, the application writes the feed immediately. Client latency includes both writes; if the second write fails, partial state still occurs. Issuing them sequentially does not create cross-partition atomicity.

### 34.2. Asynchronous projection

The source produces a durable event per protocol, and a projector updates the feed guarded by `sourceVersion`. Requests return once the source (or durable event per SLA) commits; the feed has eventual lag. Monitor backlog/lag, retries, idempotency, and repair.

### 34.3. On-demand hydration

The feed stores only IDs and timestamps while reading status from the source at display time. This eliminates stale status at the cost of N+1 reads, network fan-out, and added latency; use bounded batching/caching and measure p99.

### 34.4. Keeping projection versions monotonic

A projected row must never regress from v3 back to v2 when events arrive out of order. Using CAS `IF version=?` requires handling contention and initial inserts; unlocked read-then-write is insufficient.

### 34.5. Never “fix the source” from a projection

If feed status disagrees with the source, `orders_by_id` remains authoritative by design. Reconciliation flows from source→view; never use a stale projection's `lastUpdated` timestamp to overwrite authoritative status.

## 35. Cassandra historical deletes, TTL, and source migrations

### 35.1. Different tables have different lifecycles

Order details may need long retention; feeds might retain only two years; audit events may follow separate compliance schedules. Design retention around business data rather than applying identical TTLs everywhere.

### 35.2. Deleting an order is not a single-table command when views exist

Deleting the source order while forgetting `orders_by_customer_day` and `order_events_by_order` leaves orphaned or stale data. Emit deletion events/tombstones/versions, have projectors clean up per policy, reconcile, and maintain a suppression list during backup restores.

### 35.3. Preventing data “resurrection”

If an old replica or CDC replay delivers status v1 after version v5 was deleted, targets must refuse serving the stale version. Use a deletion ledger with generation/version numbers and engine-appropriate anti-entropy/repair policies.

### 35.4. Time-bucket migration

Changing buckets from days to hours or adding stripes alters routing keys. Preserve `orderId`, `createdAt`, and `routingVersion`; perform backfill plus CDC catch-up, dual-read validation, and cutover.

### 35.5. A Cassandra tombstone is not a logical business event

A CQL cell tombstone drives storage-level reconciliation; it does not carry audit context such as “who cancelled the order and why.” Business event and audit records remain necessary.

## 36. MongoDB history, schema versions, and deletion

### 36.1. Schema evolution in documents

Document v1 has `totalMinor`, while v2 adds `promotionCode` or `taxDetails`. Java readers must distinguish missing fields from explicit nulls; version-aware defaults must never distort money or identity.

### 36.2. Unbounded arrays

A common mistake is endlessly `$push`-ing status events into `orders.events`. Over time, documents outgrow limits and every status update hits a hot aggregate. Extract event history into its own collection queried by `orderId`/`version`.

### 36.3. Soft deletes and customer privacy

If `deleted=true` in the source but the customer feed query omits that filter, deleted orders still leak. When restoring old backups, replay the deletion/suppression ledger before serving application traffic.

### 36.4. Sharding differs from document modeling

A document schema optimized for point reads is not automatically a good shard key for the workload; choosing `customerId` as a shard key can create hot shards for whale customers. Choosing hashed `orderId` may cause scatter-gather for customer lists or require separate projections/indexes/routing. Verify query targeting and unique index rules for your engine version.

## 37. Mapping table between the two schemas

| Business concept | MongoDB | Cassandra |
|---|---|---|
| Logical order ID | `orders._id` | `orders_by_id.order_id` |
| Owner | `customerId` | `customer_id` |
| Items snapshot | Embedded array | Bounded frozen list of UDT |
| Status/version | Fields in document | Fields in `orders_by_id` |
| Recent customer orders | Compound index query | `orders_by_customer_day` |
| Status history | `orderEvents` collection | `order_events_by_order` |
| Idempotent create | Unique index + payload check | Stable order ID + conditional insert/ledger |
| Status CAS | `findOneAndUpdate` filter | LWT conditional update |
| Multi-view sync | Transaction/outbox or projection | Durable event/reconciliation protocol |
| Query flexibility | More flexible via indexes/aggregation | Query-oriented tables require known keys |
| Large history | Separate collection | Partition by order, bucket when necessary |
| Latency/cost risks | Index writes, document contention, shard hotspots | LWT, write amplification, fan-out, repair |
| Rebuild feed | Index/source document or projection | Reproject from authority/event source |

## 38. Same data, not necessarily the same bytes

MongoDB uses BSON documents with nested arrays and BSON Int64 numbers. Cassandra uses rows, partitions, clustering columns, UDTs/collections, and CQL timestamps.

Comparing raw bytes or JSON strings across models will show differences even when the business facts are identical. **Verification must normalize to a canonical logical representation**:

```text
(orderId, customerId, createdAtMillis, status, version,
 currency, totalMinor, orderedItems[(sku,qty,unitPriceMinor)])
```

### 38.1. Proper normalization

- Sort items by position if order matters—never sort arbitrarily by `sku`.
- Keep integers exact; never convert through `double`.
- Normalize timestamps to the precision actually supported by both storage contracts (e.g., milliseconds if agreed).
- Distinguish missing vs. `NULL` where semantically meaningful.
- Align `schemaVersion`, `currency`, and status enums.
- Never compare a v2 projection against a v3 source and report corruption; align on a cutoff or `sourceVersion`.

### 38.2. Hashes/checksums

Compute SHA-256 over a canonical, length-prefixed, field-type-aware encoding with stably sorted IDs to compare datasets; add counts, min/max IDs, and per-bucket manifests to pinpoint discrepancies. Matching hashes **do not** by themselves prove business invariants or authority correctness if both sources share the same bug.

## 39. Verifying behavioral equivalence, not just data

Run a shared suite of business commands against each implementation and capture **business outcomes**:

```text
Given: order O-1001 CREATED v1
When: confirm with expectedVersion 1
Then: status CONFIRMED v2
And: repeat same commandId returns same logical outcome
And: second distinct command with expectedVersion 1 conflicts
And: history eventually shows event v2 within SLA
And: customer feed version eventually >= 2
And: totalMinor/items/customerId unchanged
```

### 39.1. The two implementations may differ in latency and freshness

Do not require Cassandra's feed to be instantaneously consistent if its published contract specifies eventual consistency; instead, test the real freshness bound. If the product strictly demands read-your-writes, the Cassandra design must add mechanisms or fallbacks—never relax acceptance criteria just to make tests pass.

### 39.2. Testing source vs. projections

Verify the authoritative source via direct reads under its consistency contract. Verify views using `sourceVersion`/watermarks and stale-event rejection. An API returning the right status from a cache does not prove the Cassandra detail row persisted properly.

## 40. Performance comparisons must hold business conditions constant

Separate measurements cleanly:

| Workload | MongoDB path | Cassandra path | Metric |
|---|---|---|---|
| Get detail | Document point lookup | Table point lookup | p50/p99, bytes |
| List 20 recent | Indexed find | Bucket query + merge | p99, #partitions touched |
| Create order | Insert + unique check | Conditional insert + projection protocol | committed orders/s, retries |
| Transition status | Document CAS (+ event txn) | LWT (+ event protocol) | p99, conflict rate |
| Read history | Indexed event collection | Clustering range | p99, rows scanned |
| Bulk customer export | Indexed/aggregated scan | Multi-bucket fan-out | Time, I/O |
| Node failure | Replica/shard topology | RF/CL/repair | Availability, recovery time |
| Projection rebuild | Index or event replay | Full feed reproject | Completion + correctness |

### 40.1. Do not compare “1 write” against “3 writes” as if they had identical semantics

A Cassandra create might write source + idempotency + feed/history, while a MongoDB benchmark only inserts the source without auditing. Those are not equivalent workloads. For a fair comparison, measure either **minimal source commits** separately or **full business workflows** at matching guarantee levels.

### 40.2. Quorum/consistency are part of the configuration

Record MongoDB write concern/read preference, Cassandra RF/CL/serial consistency, node count, availability zones, replication lag, dataset size, index definitions, and driver pooling. Never declare one engine “faster” based on differing default settings.

### 40.3. Key metrics

- Offered load and committed throughput.
- p50/p95/p99 latency, timeouts/errors.
- Conditional/LWT conflict rate.
- Request retries and unknown outcomes.
- Read amplification and network bytes.
- Write amplification and index maintenance.
- Memory/CPU/disk/compaction.
- Hot partition/shard size and QPS.
- Customer feed freshness lag.
- Backup/repair/recovery duration.
- Cost per logical order.
## 41. Designing an executable practice lab

A good lab provides **two independent implementations** of the same command/query contract rather than running “two databases simultaneously” and silently using one as a cache for the other.

### 41.1. Environment diagram

```mermaid
flowchart TB
  T["JUnit / REST test harness"] --> API["Order Service domain"]
  API --> SW{"Select adapter"}
  SW --> M["MongoDB sandbox"]
  SW --> C["Cassandra sandbox"]
  API --> LOG["Operation IDs & expected outcomes"]
  M --> V["Independent verifier"]
  C --> V
  LOG --> V
  V --> R["Comparison report"]
```

### 41.2. Environment requirements

- Java 17 or the agreed target version.
- MongoDB replica set test setup if multi-document transactions or failover are tested.
- Multi-node Cassandra test cluster when testing RF/CL/quorum; single-node suffices for basic functional checks but does not prove resilience.
- MongoDB Sync Driver and Cassandra Java Driver compatible with the server versions.
- JUnit 5 and Testcontainers or a dedicated staging environment as available.
- Synthetic dataset; never use real customer order data.
- Post-run resource cleanup policy with CPU/disk/network bounds.
- Keep production credentials completely out of the test harness.
- Store test results outside the databases being wiped or restored so evidence is preserved.

### 41.3. Adapter configuration

Example:

```yaml
orderLab:
  activeModel: mongo  # or cassandra
  datasetSeed: 5802026
  readPolicy: "documented-per-adapter"
  writePolicy: "documented-per-adapter"
  customerFeedFreshnessMaxSeconds: 10
  maxOrderItems: 50
  currency: "VND"
  syntheticTenantPrefix: "LAB-C"
  output:
    saveOperationLedger: true
    saveDataManifest: true
    saveLatencyHistograms: true
```

This is an **illustrative configuration** for the lab, not a pre-built framework config file.

### 41.4. Do not hide engine specifics

The domain and API stay identical; adapters, schemas, query plans, consistency settings, indexes, driver configuration, and migrations remain separate. Highlighting those differences is the purpose of this practice, not a design flaw.

## 42. Shared test dataset

Generate synthetic orders:

| Order | Customer | Items | Total minor | Created at | Status |
|---|---|---|---:|---|---|
| O-1001 | C-42 | BOOK-01×2, PEN-03×3 | 350000 | 2026-11-14 08:30Z | CREATED |
| O-1002 | C-42 | BOOK-01×1 | 100000 | 2026-11-14 08:35Z | CONFIRMED |
| O-1003 | C-42 | PEN-03×2 | 100000 | 2026-11-13 18:00Z | SHIPPED |
| O-1004 | C-99 | BOOK-01×2 | 200000 | 2026-11-14 09:00Z | CREATED |
| O-1005 | C-42 | BOOK-01×1 | 100000 | 2026-10-01 07:00Z | DELIVERED |

### 42.1. Additional edge cases

- Two orders sharing the same `createdAt` with different `orderId`s.
- One order with 50 items.
- One customer with 50,000 orders spanning multiple years.
- One “whale” customer receiving 50% of all requests.
- One order updated across 3 status transitions.
- One order cancelled after `CONFIRMED`.
- Two clients racing on version 1.
- A `requestId` retried with identical and with differing payloads.
- Event v3 arriving before event v2.
- A customer sharing the same ID string as another customer in a different tenant (scope test).
- Data subject to a deletion/retention request.

### 42.2. Data must share identical meaning

Never store O-1001 as 350000 in MongoDB and 350.00 under a different unit in Cassandra. Seed files should hold common domain facts, with each adapter converting to its own BSON or CQL representation.

### 42.3. Stable manifest

After seeding, record:

```text
orderId
customerId
createdAt
status
version
totalMinor
sorted-or-positioned-items
expectedEventVersions
```

Tests compare logical state against this manifest. When concurrent mutations occur, use snapshots or watermarks rather than comparing live state mid-flight.

## 43. Test matrix: same behavior, two implementations

| ID | Scenario | Expected business result | MongoDB test | Cassandra test |
|---|---|---|---|---|
| T01 | Valid create | Order v1 CREATED | Insert document | Conditional insert |
| T02 | Duplicate requestId + same body | Single order, prior outcome | Unique index + lookup | Stable ID/ledger |
| T03 | Duplicate requestId + different body | Conflict, no new write | Payload hash check | Payload hash check |
| T04 | Get detail | Exact items/amount/status | `findOne` | `orders_by_id` |
| T05 | Wrong customer | Forbidden/not-found per policy | Auth check | Auth check |
| T06 | List newest 20 | Stable sort, owner scope | Compound index | Bucket query+merge |
| T07 | Same timestamp | Tie-breaker by orderId | Keyset cursor | Clustering/cursor |
| T08 | Pagination after insert | Contract avoids unexplained drops/dups | Cursor/cutoff | Bucket/cursor/cutoff |
| T09 | CREATED→CONFIRMED | v1→v2 | Document CAS | LWT |
| T10 | SHIPPED→CREATED | Reject | State guard | State guard |
| T11 | Two concurrent v1 updates | One valid transition | Atomic filter | LWT |
| T12 | Timeout after commit | Reconcile, no double-effect | Ledger/current state | Ledger/current state |
| T13 | Event delivery duplicate | No duplicate logical event | Unique eventId/index | Event key/version guard |
| T14 | Event v3 before v2 | Current projection does not regress | Projector version check | Projector version check |
| T15 | Customer feed lag | Within freshness budget | If using projection | Async view |
| T16 | Missing event | Integrity alert/rebuild | Outbox/transaction checks | Reconciler/event source |
| T17 | Delete/cancel | Valid state machine | Atomic source | LWT source |
| T18 | Privacy deletion | Deleted records never served | Source, index, cache | All duplicated tables |
| T19 | Large customer | Within p99/partition budget | Index/shard metrics | Bucket skew metrics |
| T20 | Restore/replay | Identical semantic data state | Snapshot/oplog | Snapshot/SSTables/log solution |

### 43.1. Storing semantic results

Example:

```json
{
  "testId": "T11",
  "model": "cassandra",
  "expected": "one_accepted_transition",
  "observed": {
    "appliedCount": 1,
    "version": 2,
    "status": "CONFIRMED"
  },
  "dataInvariantPass": true,
  "eventIntegrity": "VERIFIED_TO_WATERMARK",
  "durationMs": 34,
  "result": "PASS"
}
```

Numbers here illustrate only the output format, not an actual benchmark.

### 43.2. Never mark PASSED without running

If only a single-node Cassandra test is available, mark RF/CL and node-failure scenarios as `NOT_RUN` or `PARTIAL_SCOPE`—never fake a `PASS`.

## 44. Concurrency test: two workers confirm the same order

### 44.1. Scenario setup

```text
Order O-1001: CREATED, version=1

Worker A: CONFIRMED, expected=1, command=A
Worker B: CANCELLED, expected=1, command=B
```

### 44.2. Expectations

Only one command is accepted from v1. The other command must re-evaluate against the new state; never produce two conflicting committed v2 states.

### 44.3. Verify against the authoritative source

Use authoritative reads with matching consistency after commands execute; verify status, version, command outcome IDs, and history. Never count only HTTP 2xx codes, because retries and timeouts can prevent status codes from reflecting actual commit outcomes.

### 44.4. Non-equivalences

MongoDB update filters and Cassandra LWT both protect a **single aggregate row/document** in this example, yet:

- Execution latency and contention differ.
- Multi-document/multi-table event atomicity differs.
- Read-after-write policies differ.
- Retry and unknown-commit semantics differ.
- Cassandra LWT serial consistency/replication settings depend on datacenter topology.

### 44.5. Adding inventory

If two orders simultaneously reserve inventory in another system, order status CAS alone does **not** protect store-wide stock levels. A separate reservation/escrow/transaction boundary workflow is required.

## 45. Failure scenarios to rehearse

### 45.1. Lost MongoDB transaction commit response

The client does not know whether the order+outbox transaction committed. Test how the driver/app resolves unknown commits, checks the idempotency ledger, and avoids emitting duplicate logical events. Never invoke payment gateways inside a transaction retry callback, as the callback can re-execute.

### 45.2. Cassandra LWT applied, then projector stops

The order authority is `CONFIRMED` v2 while the customer feed still shows `CREATED` v1. Upon restart, the projector must catch up from the durable event source/version without inserting duplicate rows. Without a durable event/reconciliation design, this is a **design flaw**, not something solved by raising retry counts.

### 45.3. Cassandra source node lost mid-update

Depending on RF/CL/serial consistency, writes or reads may become unavailable or return unknown outcomes. Test per contract—never lower consistency levels just to force requests through at the cost of safety.

### 45.4. Missing MongoDB index after restore

Order detail reads succeed, but customer listings crawl because the compound index is absent. Restore drills must verify index definitions and query performance, not just row counts.

### 45.5. Oversized Cassandra customer partition

A “whale” customer places massive order volume in a single day. Latest-20 reads may still look fast in some patterns while repair, compaction, and streaming suffer; test day→hour/stripe migration if needed and measure read fan-out.

### 45.6. Out-of-order events

A projection receives status v3 followed by v2. Version guards must block backward overwrites while audit history still accounts for both v2 and v3 per semantics. If event payloads carry deltas rather than full state, skipping v2 corrupts state; ordered replay is then required.

### 45.7. CDC retention gap

A projector goes offline too long and its checkpoint expires beyond CDC retention. Never silently resume from “now” and assume the feed is complete. Execute a consistent snapshot/backfill plus CDC catch-up with reconciliation.

### 45.8. Restoring a backup predating privacy deletions

A backup contains orders already deleted or suppressed under current policy. Apply the deletion/suppression ledger before serving traffic. Never allow either MongoDB or Cassandra to resurrect purged data.

## 46. Migrating from document model to query-first model

Requirements sometimes shift: customer feed traffic surges or partitioned history queries become dominant. A migration may **replace or supplement** with Cassandra read models, provided source authority is explicitly defined.

### 46.1. Illustrative migration sequence

```mermaid
flowchart LR
  A["MongoDB source"] --> B["Consistent snapshot at W"]
  B --> C["Backfill Cassandra views"]
  A --> D["CDC/outbox after W"]
  D --> E["Replay idempotently"]
  C --> F["Verify at W2"]
  E --> F
  F --> G["Canary readers"]
  G --> H["Read cutover"]
```

### 46.2. Distinguishing read-model addition from authoritative migration

**Read-model addition:** MongoDB remains authoritative; Cassandra serves as the customer feed/history projection. One-way reconciliation is straightforward to define.

**Authoritative migration:** Cassandra becomes the source of truth for order state. You must migrate **write paths, command idempotency, audit authority, CAS semantics, and rollback strategy**—not just backfill documents.

### 46.3. Snapshot and CDC must hand off without gaps

A snapshot taken at W and CDC starting after W must share a synchronized protocol. Relying on wall-clock timestamps instead of log positions when commit order is ambiguous risks dropping updates between the two phases.

### 46.4. Backfilling under the same schema contract

- Convert BSON Date / CQL timestamp per the UTC millisecond contract.
- Convert `NumberLong` / `long` with exact precision.
- Convert embedded items into frozen lists or designed child tables.
- Preserve `orderId`s and `customerId`s.
- Preserve `status` and `sourceVersion`.
- Preserve tombstones and deletion events.
- Record `schemaVersion` and `routingVersion` where applicable.
- Rate-limit backfill to avoid overloading production.

### 46.5. Canary and cutover

Read both the MongoDB source and Cassandra target concurrently for synthetic/canary queries and compare results at the same watermark. Shift production reads only after completeness and freshness targets pass. Never allow new code paths to write projection timestamps back into the source.

### 46.6. Rollback after Cassandra accepts authoritative writes

Once Cassandra becomes authoritative and accepts versions 101–105, rolling back to a MongoDB v100 snapshot loses committed writes. You need bidirectional CDC, controlled reverse migration, or proven log-based forward recovery—never overwrite newer history with a stale snapshot.

## 47. Migrating from wide-column to document model

The reverse direction has valid motivations too: needing more flexible queries or fetching small order aggregates in a single read.

### 47.1. Assembling documents from multiple rows

Cassandra sources include `orders_by_id` (authority), `orders_by_customer_day` (projection), and `order_events_by_order` (history).

When building MongoDB order documents:

- Read the authoritative row.
- Convert bounded items.
- Preserve `id`/`version`/`createdAt`/`currency`/`totalMinor`.
- Never take “latest” status from the feed if the feed can lag.
- Route unbounded event history to a separate collection.
- Rebuild indexes and unique constraints.
- Reconcile `sourceVersion` and command ledgers.

### 47.2. Challenges when duplicated data drifted pre-migration

If Cassandra source and feed disagree, rely strictly on the defined authority; never merge fields arbitrarily by latest timestamp. Include data cleanup and repair in the migration plan.

### 47.3. Document size and hotspots

A bounded item list in Cassandra does not guarantee every business entity stays below MongoDB's document size limit forever. Plan growth bounds, event archiving, and hot-aggregate behavior.

### 47.4. Testing restore and index readiness

A MongoDB target with all records loaded but missing a finished compound index will miss API p99 targets. Measure index build time, application cutover, retries, and query correctness together.

## 48. Which model should you choose?

There is no workload-independent answer.

| Criterion | This document-oriented design tends to fit when | This wide-column design tends to fit when |
|---|---|---|
| Primary queries | Reading a single aggregate with nested data | Query keys and access patterns are known upfront |
| Ad-hoc filter needs | Often more flexible via indexes | Dedicated tables/views needed; avoid broad filtering |
| Atomic boundary | Order lives within one document | Order row/partition and keyed LWT |
| Customer feed | Compound index on source | Table clustered by customer/bucket |
| Very large history | Separate event collection/indexes | Events table by partition + clustering |
| Multi-view update lag | Transaction/outbox depending on deployment | Projection/ledger/reconciliation is central |
| Partition growth | Document size/sharding/index pressure | Partition size/bucket/compaction/repair |
| Write skew | Hot document/shard | Hot partition/LWT |
| Operations | Replica sets/shards/index management | RF/CL/token ring/repair/compaction |
| Schema evolution | Flexible document shape + validation | Tables/UDTs/versioned projections |

### 48.1. Prioritized decision order

1. Which business invariants **must never** break?
2. Which read patterns dominate latency and cost?
3. What read freshness guarantees are mandatory?
4. What are partition/key cardinality and data growth projections?
5. What are write contention and concurrency rates?
6. Can the team operate the chosen engine, DR, and quorum model?
7. When query patterns change, what is the cost of migration, reindexing, or reprojection?
8. Do real tests at target scale, load, and failure profiles pass SLOs?

### 48.2. Combining both models

A real architecture can pair MongoDB authoritative orders with a Cassandra query-first feed, or Cassandra authority with search/read projections. Hybrid setups are not free: they require CDC, idempotency, versioning, source-of-truth policies, retention, data verification, and operating an extra system.

### 48.3. Never choose by slogans

“MongoDB is schemaless” is false whenever apps need business contracts, validators, and migrations. “Cassandra writes are always fast” is false under LWT hot partitions, heavy repair/compaction, or skewed keys. Choose on evidence, not brand names.

## 49. Anti-patterns to avoid

| Anti-pattern | Consequence | Suitable approach |
|---|---|---|
| Copying a document into one row and calling it wide-column | Customer queries perform poorly | Design around access patterns |
| Changing Cassandra PK after data grows without migration | Existing records become unreachable | Routing/schema version + backfill |
| Using `ALLOW FILTERING` for a general customer feed | Large scans, high tail latency | Table by customer/day |
| Embedding unbounded status events in Mongo orders | Document bloat and contention | Separate event collection |
| Assuming Cassandra BATCH = cross-partition serializable txn | Inconsistent dual views | Durable protocol/reconciliation |
| Writing source then feed without partial-failure handling | Missing or stale feed entries | Outbox/repair |
| Using timestamps to resolve conflicts | Clock skew and stale overwrites | Version/CAS |
| Retrying creates with a new ID | Duplicate orders | Stable requestId/orderId |
| Retrying updates with unconditional writes | State version regression | CAS + unknown-commit reconciliation |
| Indexing/GSI on every field | Write amplification | Index only for actual queries |
| Embedding unbounded items | Oversized documents/collections | Aggregate size contract |
| Using bare `customerId` as an unbounded partition | Whale partitions | Bucketing/striping |
| Changing stripe counts without `routingVersion` | Queries miss rows | Versioned migration |
| Comparing raw BSON vs. CQL serialized bytes | False mismatches | Canonical domain values |
| Comparing row counts instead of stable IDs | Missing/duplicate records go unseen | ID/version manifests |
| Treating an eventual projection as authoritative | Stale overwrites | Single source of truth |
| Omitting privacy deletions from views | Leaking deleted data | Deletion ledger/suppression |
| Skipping client authorization because `orderId` is known | Cross-customer data exposure | Ownership check |
| Comparing latencies under mismatched RF/consistency | Unfair conclusions | Equal guarantees and load |
| Unit-testing only domain logic without driver tests | Codec and index bugs | Real DB integration tests |
| Running full production migration without a canary | High data-loss risk | Sandbox, canary, cutover plan |
## 50. Practice exercises

### Exercise 1 — Defining the aggregate

An order involves customer, items, shipment, payment, and status events.

**Task:** Choose which fields belong in the Order aggregate and which capabilities belong in separate services/protocols. Explain why unbounded payment and shipping events should not be embedded in one document.

### Exercise 2 — Building the MongoDB document

Based on O-1001, write a document containing `_id`, owner, lines, status, version, timestamps, and `totalMinor`. Verify the monetary invariant.

### Exercise 3 — Cassandra key selection

Design an `orders_by_id` table to look up orders by `orderId`, and explain why `status` is an unsuitable partition key.

### Exercise 4 — Customer recent feed

A customer has 100,000 orders over 5 years.

**Task:** Write the MongoDB compound index + query and the Cassandra customer/day table, then compare pagination complexity.

### Exercise 5 — Idempotent creation

A client sends `requestId=req-A` three times due to timeouts.

**Task:** Design the create path in MongoDB and Cassandra so only one order is created, even if the first response is lost.

### Exercise 6 — Reusing `requestId` with a mismatched payload

Same `customerId`/`requestId`, but different line items and total.

**Task:** Why must payload hash and scope be compared? What is the expected API response?

### Exercise 7 — Monetary validation

Two line items with quantities 2×100000 and 3×50000.

**Task:** Use Java `OrderTotals.calculate`, test overflow, and explain why `double` is avoided.

### Exercise 8 — Status CAS in MongoDB

Order is `CREATED` v1; two clients concurrently try to transition it to `CONFIRMED`.

**Task:** Write the atomically guarded filter/update and predict matched vs. unmatched results.

### Exercise 9 — Status LWT in Cassandra

Write `UPDATE ... IF version=? AND status=?` for `CREATED` v1→`CONFIRMED` v2.

**Task:** Distinguish `[applied]=false`, timeout, and not-found; never retry unconditionally.

### Exercise 10 — Invalid state transitions

Attempt `DELIVERED→CANCELLED` and `SHIPPED→CREATED`.

**Task:** Test the shared `OrderTransitions` guard across both adapters.

### Exercise 11 — Status history

An order has event versions 1, 2, 3.

**Task:** Design the MongoDB `orderEvents` index and Cassandra clustering key, and test version-range queries.

### Exercise 12 — Dual-write failure

The MongoDB source order became `CONFIRMED`, but the `orderEvents` insert failed.

**Task:** Propose a transaction, outbox, or reconciliation strategy; list required deployment and driver conditions.

### Exercise 13 — Cassandra projection failure

Cassandra `orders_by_id` is at v2, while `orders_by_customer_day` remains at v1 due to a consumer crash.

**Task:** Write a recovery plan using durable events, `sourceVersion`, and a freshness SLO.

### Exercise 14 — Why is `BATCH` insufficient?

A developer combines updates to `orders_by_id` and `orders_by_customer_day` inside a Cassandra logged batch and claims full ACID serializable transactions.

**Task:** Analyze the real guarantees and identify partial visibility windows and coordination gaps that must be handled.

### Exercise 15 — Out-of-order events

A projection receives event v3 before event v2.

**Task:** Choose a version-guard strategy; contrast full-state events against delta events.

### Exercise 16 — Retry after unknown commit

The server processes `CONFIRMED`, loses the response, and the client retries the old `commandId`.

**Task:** Design a durable command outcome store and prevent duplicate history events.

### Exercise 17 — Customer feed and cutoffs

While a user paginates, three new orders are inserted.

**Task:** Compare MongoDB keyset cursors with Cassandra bucket-aware cursors, and define snapshots/cutoffs when stability is needed.

### Exercise 18 — Two orders with identical timestamps

O-101 and O-102 share the exact same `createdAt`.

**Task:** Why is `orderId` needed as a tie-breaker in MongoDB's sort index and Cassandra's clustering order?

### Exercise 19 — Whale tenant

One customer generates 1 million orders in a single day.

**Task:** Identify risks of `(customerId,dayBucket)` partitioning, propose hour buckets or striping, and analyze multi-bucket read costs.

### Exercise 20 — Hot order

A single order receives 10,000 updates/sec continuously.

**Task:** Why do Cassandra LWT and MongoDB single-document CAS become bottlenecks? Propose batching or queuing while preserving the state machine.

### Exercise 21 — Migrating from MongoDB documents to Cassandra

A dataset of 10 million orders.

**Task:** Write a snapshot + CDC backfill plan separating order detail, feed, and history, specifying authority, watermarks, and rollback.

### Exercise 22 — Migrating from Cassandra to MongoDB

In Cassandra, customer feed and detail disagree on status.

**Task:** Select the authoritative source to assemble MongoDB documents; never merge arbitrarily by `updatedAt`.

### Exercise 23 — Read model with missing index

After a MongoDB restore, `orders` has all documents, but the customer-recent index is missing.

**Task:** Design functional and performance checks to verify service readiness.

### Exercise 24 — Cassandra TTL and history

A system sets a 30-day TTL on `order_events_by_order` despite a 7-year audit requirement.

**Task:** Identify the contradiction and design a retention/archival policy.

### Exercise 25 — Customer data deletion

Customer C-42 requests deletion under an approved privacy policy.

**Task:** List every MongoDB document/event/index and Cassandra source/feed/history/backup artifact that must be handled, preventing resurrection on restore.

### Exercise 26 — Data type mapping

MongoDB stores `NumberLong("350000")` and BSON Date; Cassandra stores `bigint` and `timestamp`.

**Task:** Build a Java codec mapping both into one canonical logical representation for cross-engine comparison, handling millisecond precision.

### Exercise 27 — `COUNT` is not enough

Both stores have 1 million orders, yet one is missing O-10 and duplicates O-11 in a projection.

**Task:** Design stable ID/version manifests and canonical bucket digests.

### Exercise 28 — Authorization

User C-99 learns `orderId` O-1001 belonging to C-42.

**Task:** Design read/update authorization for MongoDB and Cassandra; explain why knowing a key does not grant access.

### Exercise 29 — Analyzing query plans

MongoDB has the customer-recent index; Cassandra has `orders_by_customer_day`.

**Task:** Document query plans/access patterns, scanned rows, partitions touched, network bytes, and p99 latency.

### Exercise 30 — Fair benchmarking

One benchmark only inserts a MongoDB order document, whereas Cassandra writes order + customer feed + event + ledger.

**Task:** Separate minimal-source-write benchmarks from full-business-workflow benchmarks; document consistency, RF, indexes, and error budgets.

### Exercise 31 — Pass/fail test matrix

**Task:** Write Given/When/Then specs for at least 12 tests from Section 43, execute them against both adapter implementations, and document freshness differences.

### Exercise 32 — Recovery after node loss

A Cassandra node holding many hot customer-day partitions fails.

**Task:** Test RF/CL/quorum/read availability, streaming/repair, and backlog; compare against an equivalent MongoDB sharded replica set scenario.

### Exercise 33 — Search projection

The product team wants to search orders by SKU, status, and date across all customers.

**Task:** Compare MongoDB indexes/aggregation against a Cassandra query-first table or search engine; analyze write amplification and eventual consistency.

### Exercise 34 — Storage-independent API

**Task:** Define `OrderStore`, status transition service, `CustomerOrderFeed`, and `OrderEventHistory` interfaces; keep domain types identical while declaring freshness separately.

### Exercise 35 — Capstone assignment

Design both solutions completely for an Order Service at 100 million orders, 200,000 customers, including whale tenants and defined RTO/RPO. Deliverables:

1. User stories and business invariants.
2. MongoDB document, index, transaction, and outbox design.
3. Cassandra tables, keys, clustering, LWT, and projection protocol.
4. Java domain and repository mapping.
5. Idempotency and unknown-commit resolution.
6. Data retention, deletion, and restore strategy.
7. Functional, concurrency, failure, and scale tests.
8. Metrics and cost per committed order.
9. Decision matrix with remaining risks.

## 51. Checklist for the integrated practice

### Domain understanding

- [ ] Same set of user stories for both models?
- [ ] Order aggregate, owner, items, status, and version specified?
- [ ] Total money units, currency, and overflow bounds finalized?
- [ ] State machine and disallowed transitions defined?
- [ ] `requestId`/`commandId` scope and idempotency contract specified?
- [ ] Authorization and tenant boundaries defined?
- [ ] Authoritative source distinguished from projections?
- [ ] Separate freshness requirements for detail, feed, and history?
- [ ] Line-item limits and history retention defined?
- [ ] DR and privacy deletion requirements specified?

### MongoDB document model

- [ ] Embedded items bounded and usually read with the aggregate?
- [ ] Immutable fields protected?
- [ ] Unique keys/indexes for `orderId` and `requestId` scope?
- [ ] Compound index for customer recent list?
- [ ] Keyset cursor with tie-breaker?
- [ ] CAS uses `id + expectedStatus + expectedVersion`?
- [ ] No unconditional status/version updates?
- [ ] Event history/outbox not embedded unboundedly?
- [ ] Multi-document transaction path verified where atomicity is required?
- [ ] Shard key and unique index constraints evaluated?
- [ ] Read/write concern and read preference match the contract?
- [ ] Backup/restore preserves schemas, indexes, and deletions?

### Cassandra wide-column model

- [ ] Partition key of `orders_by_id` supports point lookups?
- [ ] Customer feed has a dedicated query-oriented table?
- [ ] Clustering order and bucketing rules are consistent?
- [ ] Partition growth bounded for whale customers?
- [ ] Frozen items bounded and driver codecs tested?
- [ ] LWT applied properly for state CAS?
- [ ] `BATCH` not assumed to provide cross-partition serializable txns?
- [ ] Idempotency authority and partial-failure recovery defined?
- [ ] Events/history backed by durable source or reconciliation?
- [ ] View projector guards against duplicate/out-of-order events?
- [ ] RF/CL/serial consistency/failure domains specified?
- [ ] Tombstones/TTL/repair/compaction/streaming verified?
- [ ] `ALLOW FILTERING` not used as a join substitute?

### Java and testing

- [ ] Java domain types independent of databases?
- [ ] Validation plus `Math.addExact`/`multiplyExact` included?
- [ ] `OrderStore` contract exposes explicit outcomes?
- [ ] MongoDB/Cassandra adapters cleanly separate mapping?
- [ ] Same Given/When/Then tests run against both?
- [ ] Real-driver integration tests included, not just mocks?
- [ ] Cross-customer unauthorized access tested?
- [ ] Concurrency and unknown-commit cases tested?
- [ ] Projection lag, recovery, and out-of-order events tested?
- [ ] Data manifest tracks stable IDs, versions, and amounts?
- [ ] Delete, restore, and privacy suppression tested?
- [ ] Timestamp, unit, and decimal conversions tested?
- [ ] Large-customer and large-order limits tested?

### Benchmarking and operations

- [ ] Same offered load, payloads, and read/write mix compared?
- [ ] Node counts, RF/CL, write concern, and indexes recorded?
- [ ] Minimal source writes separated from full business workflows?
- [ ] p95/p99, conflicts, retries, and errors captured?
- [ ] Per-customer/per-partition hot-key metrics captured?
- [ ] Freshness lag and CDC completeness metrics captured?
- [ ] Write amplification, index maintenance, and fan-out costs evaluated?
- [ ] Backup, repair, rebalance, and failover tested in sandbox?
- [ ] Decision rubric aligned with business priorities?
- [ ] Model choices backed by evidence rather than slogans?
- [ ] Test limitations, blockers, and evidence documented?

## 52. References

Use the links below to verify against your **exact server and driver versions**, because sharding, LWT, indexing, consistency, and syntax details vary across releases:

- [MongoDB Data Modeling](https://www.mongodb.com/docs/manual/data-modeling/) — embedded documents, references, and access-pattern-driven design.
- [MongoDB Schema Design Patterns](https://www.mongodb.com/docs/manual/data-modeling/design-patterns/) — document model tradeoffs.
- [MongoDB Create Indexes](https://www.mongodb.com/docs/manual/indexes/) — compound, unique, partial indexes, and query optimization.
- [MongoDB Query with Null or Missing Fields](https://www.mongodb.com/docs/manual/tutorial/query-for-null-fields/) — field presence semantics.
- [MongoDB Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — single-document atomicity and transaction boundaries.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — multi-document transactions, limitations, and retries.
- [MongoDB Sharding](https://www.mongodb.com/docs/manual/sharding/) — shard keys, routing, and uniqueness.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — Java API, codecs, and sessions.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL, partitioning, replication, and consistency.
- [Apache Cassandra Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/) — query-driven tables and partition design.
- [Apache Cassandra CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/) — table definitions, collections, and conditional writes.
- [Apache Cassandra Operations](https://cassandra.apache.org/doc/latest/cassandra/managing/) — repair, compaction, backups, and node maintenance.
- [Apache Cassandra Java Driver](https://docs.datastax.com/en/developer/java-driver/latest/) — `CqlSession`, prepared statements, type conversions, conditional results.
- [Java 17 Records](https://docs.oracle.com/en/java/javase/17/language/records.html) — immutable domain carriers.
- [Java 17 Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html) — `addExact`, `multiplyExact`.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — parameterized tests, assertions, and concurrency tests.
- [Testcontainers for Java](https://java.testcontainers.org/) — integration testing with real databases in containers.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — events, ordering, and consumer offsets.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — distributed tracing and metrics for API/DB/CDC.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — partitioning, replication, consistency, event-based systems, and data models.
- [Google SRE Books](https://sre.google/books/) — SLOs, capacity, reliability, and failure testing.

The CQL, Mongo shell, and Java snippets in this lesson illustrate **one** design. Do not deploy them to production without verifying server/driver versions, RF/CL, sharding, IAM/auth, data retention, and recovery procedures.

## 53. Conclusion

**Representing the same business domain in two different data models** forces clarity on the domain's fundamentals: what the aggregate is, which fields are immutable, which commands can retry, which queries matter most, what data is authoritative, and how fresh each read model must be.

For the Order Service in this lesson:

1. **MongoDB document-oriented:** A single document holding bounded items, status, and version keeps point reads and atomic aggregate updates straightforward; compound indexes serve customer feeds. When event history or outbox records live in another collection, transactions and delivery semantics must be addressed.
2. **Cassandra wide-column/query-oriented:** Tables `orders_by_id`, `orders_by_customer_day`, `order_events_by_order`, and the idempotency mapping match individual access patterns; in return, you must manage data duplication, projection lag, LWT, partition growth, and reconciliation across separately updated tables.
3. **Shared Java domain:** `Order`, `OrderLine`, status transitions, monetary invariants, and `OrderStore` can be shared across models; however, adapters and consistency/failure contracts **cannot pretend to be identical**.
4. **Fair comparison:** Execute the same user stories, business invariants, workloads, and failure scenarios; reconcile IDs, versions, timestamps, and amounts using canonical domain values rather than row counts or raw JSON bytes.
5. **Scaling brings tradeoffs:** MongoDB indexes/shard keys and Cassandra partition keys/buckets both face hot tenants, write amplification, and migration costs. Measure reads, writes, repairs, and recovery under realistic data distributions.
6. **Migration is a protocol:** Changing data models does not end with a bulk copy. It requires source authority, snapshot+CDC watermarks, idempotency, deletion history, dual-read canaries, and safe rollback or forward recovery.

Closing question for the lesson:

> **If two applications use vastly different schemas yet receive the same order-creation command, a retried confirmation command, and a recent-orders query while writes are in flight, do both return the exact same business outcome—or explicitly declare any freshness difference—and prove zero lost, duplicated, or leaked data?**

When you can answer that with **schemas, code, query plans, concurrency tests, reconciliation manifests, and benchmark data**, you truly understand how to express **the same business domain** across **two different NoSQL models**, rather than merely knowing two query syntaxes.
