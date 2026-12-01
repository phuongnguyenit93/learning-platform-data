# Adding New Access Paths When Business Requirements Change

In *query-driven design* for NoSQL, storage structures are chosen from **how the application needs to read and write data**. A primary-key table may be super fast at fetching one order by `orderId`, yet completely unsuited when the product adds a screen for "a shop's orders ready to ship, newest first".

This is a very common stage in a product's lifecycle: **the old access path still works fine, yet a new requirement demands a different lookup, filter, or sort order**. Simply tacking on filters, scanning data, or pulling thousands of records into the application to sort in memory will blow latency and cost budgets as data grows.

This lesson explains how to add a new access path in NoSQL without breaking running features: from analyzing requirements, picking indexes/read tables, managing duplicated data, *backfilling* historical records, syncing live changes (*change streams / CDC*), zero-downtime cutovers, to measuring cost and correctness.

The running example is a multi-shop order management system, illustrated in detail with **wide-column / Cassandra CQL** tables. Along the way, we also show when to pick **secondary indexes**, **global secondary indexes**, **read models**, **caches**, or **search engines** in other NoSQL databases.

## 1. What is an access path?

An **access path** is how the system locates relevant data and retrieves it for a specific query pattern instead of scanning the entire dataset.

It can be realized via:

| Access path type | Example | Suitable queries |
| --- | --- | --- |
| **Primary key lookup** | `orders_by_id[(tenantId, orderId)]` | Fetch one order by ID |
| **Secondary/compound index** | Index on `tenantId, shopId, status, createdAt` | Filter and sort on indexed fields |
| **Partition + clustering order** | `orders_by_customer_month` | Fetch a customer's newest orders |
| **Dedicated read table** | `ready_orders_by_shop_day` | Fetch orders ready to ship by shop and day |
| **Self-maintained index in key–value** | `shop:12:ready-orders` | Fetch pre-grouped or pre-sorted ID sets |
| **Search index** | Text/attribute search index | Flexible filters, keywords, relevance |
| **Materialized aggregate** | `daily_orders_by_shop` | Summary analytics dashboards |
| **Graph relationship path** | `(Shop)-[:HAS_ORDER]->(Order)` | Suitable relationship traversal and analysis |

An access path does not have to be a brand-new table. An extra index on an existing dataset can sometimes solve the need. Conversely, a very different query shape should sometimes be served by **a separate read model** tailored to the exact inputs and return order.

### 1.1. Why can't you just "add a WHERE clause"?

In many NoSQL databases:

- A **key–value store** does not inspect attributes inside values without auxiliary indexes.
- A **wide-column store** is tuned for its designed partition and clustering keys; filtering arbitrary columns can trigger broad scans.
- A **document store** expresses queries flexibly, yet new queries still need fitting indexes at scale.
- A **graph store** excels at relationship traversals, yet is not automatically efficient at globally sorting massive node sets by an attribute.

**Query-driven design** does not mean creating a new database per requirement. It means evaluating specifically **which structure makes the query run efficiently**, then weighing the cost of adding that structure.

## 2. Initial system and emerging requirement

Suppose a multi-tenant commerce platform manages multiple shops per tenant. Each order has:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "shopId": "shop-12",
  "customerId": "U42",
  "createdAt": "2026-11-14T09:30:00Z",
  "status": "PAID",
  "totalVnd": 1000000,
  "version": 3
}
~~~

An order transitions through:

~~~text
CREATED -> PAID -> READY_TO_SHIP -> SHIPPED -> DELIVERED
                 |
                 -> CANCELLED (if business rules permit)
~~~

This diagram is an illustrative flow; real systems also have refunds, payment failures, failed deliveries, or other transitions. All state transitions must obey defined business rules.

### 2.1. Initial queries

| ID | Requirement | Inputs | Output |
| --- | --- | --- | --- |
| **Q1** | View single order details | `tenantId + orderId` | One order |
| **Q2** | View customer's 10 latest orders | `tenantId + customerId` | List of newest orders |

An initial architecture might have two tables: `orders_by_id` holding authoritative state and `orders_by_customer_month` serving Q2.

~~~mermaid
flowchart LR
    A["Create / update order API"] --> B["orders_by_id<br/>Source of truth"]
    B --> C["orders_by_customer_month<br/>Q2 read path"]
    D["GET /orders/O900"] --> B
    E["GET /customers/U42/orders"] --> C
~~~

CQL example:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    shop_id text,
    customer_id text,
    created_at timestamp,
    status text,
    total_vnd bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Q1 reads by primary key:

~~~sql
SELECT *
FROM orders_by_id
WHERE tenant_id = 'merchant-a'
  AND order_id = 'O900';
~~~

Q2 reads by customer and monthly bucket:

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE tenant_id = 'merchant-a'
  AND customer_id = 'U42'
  AND month_bucket = '2026-11'
LIMIT 10;
~~~

If the current month has few orders, the API reads the prior month and merges results. This access path works well for Q2 because the app knows the full partition key and rows are ordered by `created_at`.

### 2.2. New requirement: shipping dispatch screen

As the product grows, shop managers need a new screen:

> **Q3:** "View up to 20 orders currently in `READY_TO_SHIP` status for shop `shop-12`, created within the last 7 days, sorted from newest to oldest."

Requirement contract:

| Attribute | Illustrative specification |
| --- | --- |
| Tenant | Derived from auth context; never trust client-supplied tenant |
| Shop | `shopId`, must belong to tenant and caller's permissions |
| Status | Exactly `READY_TO_SHIP` |
| Time window | `createdAt >= now - 7 days` (explicitly creation time) |
| Sort | `createdAt DESC`, tie-broken by `orderId ASC` |
| Pagination | 20 orders/page; cursor instead of large scans/offsets |
| Target latency | E.g., p95 ≤ 150 ms at expected load |
| Data freshness | E.g., dashboard accepts up to a few seconds lag |
| Authorization | Never return orders of another tenant/shop |

**SLA numbers are purely educational assumptions.** What matters is turning "display fast" into measurable conditions.

### 2.3. What do existing read paths lack?

`orders_by_id` requires `tenantId + orderId`, yet Q3 **does not know `orderId` upfront**.

`orders_by_customer_month` requires `customerId`, whereas Q3 needs **all customers of one shop**.

Hence neither existing table **can directly locate the orders ready to ship**. Having `shopId` and `status` stored as columns does not make querying by them cheap automatically.

## 3. Three quick fixes that easily backfire

### 3.1. Full table scan then filter

One idea:

~~~text
Read all orders of tenant
-> filter shopId = shop-12
-> filter status = READY_TO_SHIP
-> filter createdAt within 7 days
-> sort createdAt DESC
-> take 20 orders
~~~

If a tenant has tens of millions of orders, huge numbers of rows are processed just to return 20 results. In Cassandra, adding `ALLOW FILTERING` to a non-key-aligned query **does not create an index**; the cluster may filter massive datasets, spiking latency and node load.

### 3.2. Fetch approximate rows then filter in app

Suppose the app reads `LIMIT 20` from another list and then filters by status. If only 5% of orders are `READY_TO_SHIP`, the first 20 rows may not yield 20 valid orders even though thousands more sit further back.

**Limiting before filtering** on an unsuitable access path produces **incomplete or misordered results**. Bumping the fetch to 1,000 rows merely postpones failure as status ratios and volumes shift.

### 3.3. Using an unmaintained list cache

A `shop-12:ready-orders` cache returns fast, yet without rules to add new orders, evict shipped orders, handle retries, and prune stale entries, the list is fast yet **business-incorrect**.

A cache is an optimization layer; you must define **source of truth, refresh triggers, TTL, and self-healing repair** before treating it as a primary solution.

## 4. Choosing a strategy to add the access path

No single option fits every NoSQL engine. Evaluate DBMS type, selectivity, sort requirements, query frequency, update rate, and consistency needs.

| Option | Implementation | Strengths | Costs or limits |
| --- | --- | --- | --- |
| **Secondary/compound index** | Index on order fields | Minimal app model change; data stays in same collection/table | Index maintenance cost, selectivity, sort performance, engine limits |
| **Global secondary index (GSI)** | Alternate access key maintained by DBMS | Supports queries on alternate key; less manual sync code | Extra storage/writes, propagation lag, query and projection limits |
| **Dedicated read table (read model)** | Create `ready_orders_by_shop_day` holding ready orders | Tailored precisely for Q3, full control of partitions and sort | Duplicate data, requires backfill, sync, and drift repair |
| **DB-managed materialized view** | Engine maintains corresponding projection/index | Reduces custom sync code | Capabilities and limits vary by product; not a universal fix |
| **Search/analytics index** | Stream order events to search engine | Fits dynamic multi-filters, search, and aggregations | Extra system, pipeline, sync lag, and operational cost |
| **Precomputed cache** | Pre-built lists/pages | Ultra-fast reads when fresh | Hard invalidation/refresh; unsuitable as source of truth |
| **Batch scan** | Periodic scan generating reports | Acceptable for rare reports | Unsuitable for frequent interactive queries |

### 4.1. When is just adding an index enough?

In a document database like MongoDB, a **partial compound index** can be worth considering if the query filters a fixed status.

Illustrative example:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, shopId: 1, createdAt: -1, _id: -1 },
  {
    name: "ready_orders_by_shop_time",
    partialFilterExpression: { status: "READY_TO_SHIP" }
  }
);
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "merchant-a",
  shopId: "shop-12",
  status: "READY_TO_SHIP",
  createdAt: { $gte: cutoffDate }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Here `cutoffDate` is a **Date** computed by the app from request time. The partial index indexes only documents matching `status`; when status changes, the index updates accordingly.

**Checks required:** does the query planner actually pick this index, does `sort` use index order without an in-memory sort, does the query match the partial filter predicates, and what are write amplification and build time on large collections? Verify with `explain` and real workload metrics rather than judging index syntax alone.

### 4.2. When to consider a GSI?

In DynamoDB, you can design a GSI with:

~~~text
GSI partition key = TENANT#merchant-a#SHOP#shop-12#READY#2026-11-14
GSI sort key      = 2026-11-14T09:30:00Z#O900
~~~

To put only ready-to-ship orders into the GSI, the application sets the GSI key attributes **only while status is `READY_TO_SHIP`**, and removes them when the order leaves that status. This acts as a *sparse index* driven by attribute presence.

A GSI does not query across all dates at once if date sits inside the partition key; the API still reads per bucket. Inspect how GSI projection affects base-table reads, throughput limits, and note that **GSI reads are eventually consistent**. You cannot request strong consistency on a GSI the way you can on the base table.

### 4.3. When to choose a dedicated read table?

In Cassandra-like wide-column stores, access paths are explicitly encoded via partition and clustering keys. If Q3 is a critical, high-frequency API requiring stable ordering, a **dedicated query table** can be simpler than scanning or relying on filtering.

The next sections build out this approach to demonstrate the full data-model evolution workflow.

## 5. Designing the new table around Q3 instead of entities

Q3 requires:

~~~text
Tenant = merchant-a
Shop   = shop-12
Status = READY_TO_SHIP
Date   = within last 7 days
Sort   = createdAt DESC, orderId ASC
Limit  = 20
~~~

Design a table **containing only orders currently ready to ship**. Status is "encoded" by **presence in the table**, so `status` does not even need to sit in the specialized table's partition key.

### 5.1. Choosing the partition key

Initial choice:

~~~text
(tenantId, shopId, dayBucket)
~~~

Where `dayBucket` is derived from **`createdAt` in UTC**, e.g., `2026-11-14`. Bucketing prevents a shop's entire history from piling into an unbounded partition.

If one shop sees huge order spikes, a single daily partition can still run hot. Add a `shardNo` component:

~~~text
(tenantId, shopId, dayBucket, shardNo)
~~~

For example:

~~~text
shardNo = stableHash(orderId) mod 8
~~~

The application must use the **exact same hash algorithm, ID encoding, and shard count** across writes, deletes, reads, and backfills. Changing from 8 to 16 shards arbitrarily leaves old records in old locations without a versioning/migration plan.

### 5.2. Choosing clustering columns

To return newest results first:

~~~text
createdAt DESC
orderId ASC
~~~

`orderId` breaks ties deterministically when two orders share `createdAt`. Using `createdAt` alone as clustering key would cause concurrent orders at the same timestamp to collide on the same logical row.

### 5.3. CQL for the new table

~~~sql
CREATE TABLE ready_orders_by_shop_day (
    tenant_id text,
    shop_id text,
    day_bucket date,
    shard_no smallint,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_vnd bigint,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, day_bucket, shard_no),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Rows here carry **only the fields needed to display the list**. Full details still come from `orders_by_id` when opening an individual order.

Example Q3 rows:

~~~text
partition: (merchant-a, shop-12, 2026-11-14, shard=3)

created_at           order_id   customer_id   total_vnd  source_version
09:30:00Z            O900       U42           1000000    4
08:59:12Z            O871       U33            250000    2
08:10:41Z            O850       U71            600000    5
~~~

`O900`'s presence here means the read model currently sees this order as `READY_TO_SHIP`. The `source_version` column helps detect stale projections, though **storing version in the live row alone does not replace workflows preventing out-of-order event processing**.

### 5.4. Key order and single-partition reads

~~~sql
SELECT created_at, order_id, customer_id, total_vnd
FROM ready_orders_by_shop_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND day_bucket = '2026-11-14'
  AND shard_no = 3
LIMIT 20;
~~~

The query supplies the full partition key and reads rows in clustering order—no tenant-wide scan or post-read status filtering.

**However:** since `shard_no` is part of the partition key, this returns **only the top 20 of shard 3**, not the top 20 of the entire shop.

## 6. One new access path may span multiple partitions

To serve Q3 with 8 shards/day, we must read shards across the days inside the query window.

~~~mermaid
flowchart TD
    A["Q3: shop-12, READY, 7 days, top-20"] --> B["Compute UTC dayBuckets"]
    B --> C["For each day, read shards 0..7"]
    C --> D["Each shard returns rows by createdAt DESC"]
    D --> E["K-way merge by createdAt DESC, orderId ASC"]
    E --> F["Filter exact cutoff and take 20 orders"]
    F --> G["Return page and cursor"]
~~~

### 6.1. Why merge?

Suppose two shards return:

~~~text
Shard 0: O901@10:05, O899@09:40, O894@09:00
Shard 1: O902@10:10, O900@09:50, O890@08:55
~~~

Simply concatenating shard 0 then shard 1:

~~~text
O901, O899, O894, O902, O900, O890
~~~

is **not** in shop-wide chronological order.

Proper merge:

~~~text
O902@10:10
O901@10:05
O900@09:50
O899@09:40
O894@09:00
O890@08:55
~~~

A **k-way merge** uses a min/max-heap (priority queue). Given `p` sorted streams and `k` returned items, merge compute is roughly `O(k log p)` once stream heads are fetched; **database read latency and total rows fetched** are usually the dominant costs to measure.

### 6.2. Finding top-20 day by day

Because newer days always hold newer `createdAt` values than older days, the API can process **newest day first**:

1. Compute exact cutoff: `now - 7 days`.
2. Compute UTC `day_bucket`s intersecting that window.
3. For the newest day, read its shards and merge into daily order.
4. If fewer than 20 orders are collected, proceed to the previous day.
5. Stop once 20 results are found or the window ends.
6. Drop records outside the exact cutoff on the boundary day.

**A 7 × 24-hour window can touch 8 UTC calendar days** when start/end do not align with midnight UTC. Never hardcode "always read exactly 7 day partitions".

### 6.3. Cost of fan-out

With 8 day buckets and 8 shards each, worst-case partitions touched across the full window is:

\[
8 \times 8 = 64\ \text{partitions}
\]

Prefetching the top 20 rows from every partition naively could pull up to:

\[
64 \times 20 = 1280\ \text{candidate rows}
\]

for a single page before trimming to 20. That is an **illustrative bound for naive 20-row/partition prefetching**; walking day by day and fetching incrementally cuts queries and bytes transferred at the price of added logic.

Designers must balance:

- **Fewer shards:** fewer partitions to read, yet risk of large/hot partitions.
- **More shards:** distributes writes, yet increases fan-out and merge overhead.
- **Smaller buckets:** smaller partitions, yet more buckets/day and trickier pagination.
- **Larger buckets:** less fan-out, yet more data per partition.

### 6.4. Cursors instead of large offsets

A pagination cursor may carry:

~~~json
{
  "tenantId": "merchant-a",
  "shopId": "shop-12",
  "status": "READY_TO_SHIP",
  "cutoff": "2026-11-07T10:00:00Z",
  "upperBound": "2026-11-14T10:00:00Z",
  "currentDay": "2026-11-14",
  "lastCreatedAt": "2026-11-14T09:30:00Z",
  "lastOrderId": "O900",
  "shardPositions": {
    "0": "...",
    "1": "...",
    "2": "..."
  }
}
~~~

This is an **illustrative structure**, not a generic Cassandra format. For multi-shard queries, the cursor must retain enough state to resume unreturned buffered rows without skipping any shard that still holds candidates.

Client-facing cursors should be **signed/encrypted or integrity-protected**, checked against caller tenant/permissions, bounded in lifetime, and avoid leaking sensitive internal paging state arbitrarily.

The `upperBound` timestamp keeps orders **newly created after page 1** from shifting an ongoing pagination session. Even so, if older orders leave `READY_TO_SHIP` or late backfills arrive, multi-page reads do not automatically yield an immutable snapshot. If the API strictly requires a snapshot, stronger mechanisms beyond cursors are needed.

## 7. Clarify which timestamp drives the access path

Q3 specifies:

> "Orders **created** in the last 7 days that are **currently** `READY_TO_SHIP`."

Thus bucketing by `dayBucket(createdAt)` and ordering by `createdAt DESC` fits.

Yet a different requirement:

> "Orders that **transitioned to** `READY_TO_SHIP` in the last 7 days, most recently transitioned first."

must use **`readyAt`** or transition timestamp as the sort key. The two queries can return **completely different orders**.

Example:

| Order | createdAt | readyAt |
| --- | --- | --- |
| O900 | Nov 12 08:00 | Nov 14 10:00 |
| O901 | Nov 14 09:00 | Nov 14 09:05 |

By `createdAt DESC`, `O901` precedes `O900`. By `readyAt DESC`, `O900` precedes `O901`.

This is why you must write down the exact **definition of "newest"** before choosing clustering keys. Adding an index on the wrong timestamp runs fast yet returns the wrong answer.

## 8. How do status transitions update the read table?

`orders_by_id` is the **source of truth for current order status**. `ready_orders_by_shop_day` is merely a **screen-serving projection**.

Suppose order `O900` goes through:

~~~text
version 1: CREATED
version 2: PAID
version 3: READY_TO_SHIP
version 4: SHIPPED
~~~

Required operations:

| Transition | In `orders_by_id` | In `ready_orders_by_shop_day` |
| --- | --- | --- |
| Create CREATED | Insert order | Do not insert row |
| CREATED → PAID | Update source | Do not insert row |
| PAID → READY_TO_SHIP | Update source | **Insert row** into matching bucket/shard |
| READY_TO_SHIP → SHIPPED | Update source | **Delete row** from READY table |
| READY_TO_SHIP → CANCELLED | Update source if valid | **Delete row** |
| Edit displayed metadata | Update source | Update projected fields |

When `O900` (with known `createdAt` and `shardNo`) enters READY:

~~~sql
INSERT INTO ready_orders_by_shop_day (
    tenant_id, shop_id, day_bucket, shard_no,
    created_at, order_id, customer_id,
    total_vnd, source_version
) VALUES (
    'merchant-a', 'shop-12', '2026-11-14', 3,
    '2026-11-14T09:30:00Z', 'O900', 'U42',
    1000000, 3
);
~~~

When the order ships:

~~~sql
DELETE FROM ready_orders_by_shop_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND day_bucket = '2026-11-14'
  AND shard_no = 3
  AND created_at = '2026-11-14T09:30:00Z'
  AND order_id = 'O900';
~~~

Deleting requires the **full primary key** of the target row. Hence the state-change event or projector must know the old projection key, not merely the new status. If `shopId` or the bucketing timestamp changes, delete the old representation and write the new one.

### 8.1. Cost of frequent deletions

In Cassandra, `DELETE` writes a **tombstone** that is not reclaimed immediately. If orders stay `READY` for only a few minutes, the read table sees heavy insert/delete churn. Even a `LIMIT 20` query may scan past many tombstones to find live rows.

Options to evaluate:

- A `READY`-only table, accepting churn while monitoring tombstones/compaction.
- A table keyed by `(shop, status, bucket)` moving rows between statuses—still generating deletes in old status partitions.
- An index handling status updates well for the workload.
- A search engine / read-model service suited to mutating documents.
- Querying candidates over a time window and checking authoritative status if counts are small and SLAs permit.

**Never pick a sparse "`READY`-only" table while ignoring how fast orders leave `READY`.** Transition churn and dwell time dictate write amplification and query efficiency.

## 9. One source of truth, multiple query-serving copies

Query-driven design often leads to **denormalization**: the same `orderId`, `createdAt`, and `totalVnd` appear across multiple tables intentionally to cut read costs.

You must specify:

1. **Source of truth:** `orders_by_id` decides which status is authoritative.
2. **Secondary read tables:** Q2/Q3 hold fast-read projections rebuildable from the source.
3. **Sync rules:** which events insert, update, or delete projections.
4. **Consistency target:** can Q3 tolerate a few seconds of lag?
5. **Drift repair:** event replay, reconciliation scans, or rebuilding the read table.

Diagram:

~~~mermaid
flowchart LR
    A["Business command"] --> B["Orders service"]
    B --> C["orders_by_id<br/>Source of truth"]
    C --> D["Change stream / Outbox / CDC"]
    D --> E["Projection worker"]
    E --> F["orders_by_customer_month"]
    E --> G["ready_orders_by_shop_day"]
    H["Q1: details"] --> C
    I["Q2: customer history"] --> F
    J["Q3: ready to ship"] --> G
~~~

**This is a conceptual architecture diagram**, not claiming every Cassandra deployment includes identical built-in change streams or transactional outboxes. Change capture must match the actual product and infrastructure used.

### 9.1. Why writing two tables independently is not enough

Suppose an API runs:

~~~text
1. UPDATE orders_by_id -> status = READY_TO_SHIP
2. INSERT ready_orders_by_shop_day
~~~

If the process crashes between step 1 and 2, the order is `READY` at the source yet invisible on the dashboard.

If reversed:

~~~text
1. INSERT ready_orders_by_shop_day
2. UPDATE orders_by_id -> status = READY_TO_SHIP
~~~

a `READY` row can appear in the secondary table even though the source never transitioned.

A **write batch** is not automatically equivalent to a general ACID transaction across arbitrary tables/partitions. Verify atomicity scope, conditional writes, and consistency per DBMS. For critical business data, build a **replayable and self-healing** sync pipeline.

## 10. Using change events and projectors

When the source updates successfully, the system emits/records an event:

~~~json
{
  "eventId": "evt-order-O900-v3",
  "eventType": "ORDER_STATE_CHANGED",
  "tenantId": "merchant-a",
  "orderId": "O900",
  "version": 3,
  "previousStatus": "PAID",
  "status": "READY_TO_SHIP",
  "shopId": "shop-12",
  "customerId": "U42",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalVnd": 1000000
}
~~~

**Critical condition:** the event must reflect a **committed** change at the source of truth. Emitting events before source commit lets read tables display unconfirmed states.

### 10.1. Syncing via outbox or CDC

Two common paths:

**Transactional outbox**, when the source database supports writing business data and outbox **inside the same transaction boundary**:

~~~text
TRANSACTION:
    update Order conditioned on valid version/status
    insert OutboxEvent(eventId, orderId, version, payload)
COMMIT

Publisher:
    read outbox events
    publish to broker
    mark published / save checkpoint
~~~

**CDC / change stream:** consume a reliable stream of committed database/log changes, and let a projector translate changes into read-model operations.

In both approaches:

- Publishers/consumers may emit/receive an event **more than once**.
- Event IDs or source versions are required to handle duplicates.
- Monitor lag and handle a *dead-letter queue* for unapplicable events.
- Support **replay** to rebuild read tables after failures.

If the source NoSQL store lacks the transaction support required for an outbox or lacks suitable CDC, simply saying "outbox" does not magically close failure gaps. Pick a compatible architecture or pair it with stronger reconciliation.

### 10.2. Projector interpreting events

Pseudocode:

~~~text
onOrderChanged(event):
    if event was already safely applied:
        return

    oldProjectionKey = lookupLastProjectedKey(event.orderId)
    newProjectionKey =
        event.status == READY_TO_SHIP
        ? computeKey(event.tenantId, event.shopId,
                     dayBucket(event.createdAt),
                     shard(event.orderId),
                     event.createdAt, event.orderId)
        : none

    if oldProjectionKey exists AND oldProjectionKey != newProjectionKey:
        removeRow(oldProjectionKey)

    if newProjectionKey exists:
        upsertReadyRow(newProjectionKey, event.projectionFields)

    recordProjectionProgress(event.orderId, event.version, newProjectionKey)
~~~

This is an **algorithmic sketch**, not an atomic transaction. If `removeRow`, `upsertReadyRow`, and `recordProjectionProgress` span partitions without a shared transaction, a crash mid-step leaves partial work. Design recoverable progress tracking, safe replay, and reconciliation so operations are never lost.

### 10.3. Out-of-order events

Suppose the projector receives:

~~~text
event version 4: O900 -> SHIPPED
event version 3: O900 -> READY_TO_SHIP (arriving late)
~~~

Processed unconditionally, version 3 **re-inserts the `READY` row** after version 4 deleted it, showing an already-shipped order on the dashboard.

Safeguards to consider:

- Maintain a **monotonically increasing order version** at the source and carry it in events.
- Route events for the **same `orderId`** to the same partition/key when the broker supports ordered partitions.
- Persist applied progress per order in the projector and reject stale events.
- Even after deleting the `READY` row, retain **the highest seen version** in an appropriate place; otherwise stale events resurrect deleted rows.
- Use conditional writes or single-writer per-order serialization so two workers cannot reorder updates.
- When ordering cannot be guaranteed, re-read authoritative source state and reconstruct the current projection.

**Storing `source_version` solely inside the live `READY` row is not enough to prevent resurrection after deletion**, because deleting the row erases the version too. You need a durable version ledger/tombstone, serialized ordering, or proper reconciliation.

### 10.4. Consequences of eventual consistency

An order transitions to `READY` at 10:00:00, yet the projector finishes at 10:00:03. For 3 seconds, `orders_by_id` and `ready_orders_by_shop_day` disagree.

If the dashboard accepts a few seconds of lag, that trade-off is fine. Yet **actual shipping actions** should never trust a stale secondary table row alone: the fulfillment API must verify the source or use an atomic conditional state update.

Declare explicitly in the contract:

- Is the read table near-real-time or immediate?
- What is the target maximum lag?
- If the projector stalls for 5 minutes, how does the UI warn about stale data?
- When a user just changed status and reopens the screen, does the app require **read-your-writes**?

Never say "eventual consistency is fine" without tying it to business consequences.

## 11. Backfilling historical data when adding a new table

A common mistake is **populating the read model only for orders created after deployment**. When Q3 turns on, existing `READY` orders vanish from the dashboard.

Therefore, populate historical data into the new table before cutting over live read traffic.

### 11.1. Conceptual backfill steps

1. **Prepare schema** for `ready_orders_by_shop_day` and define retention.
2. **Start capturing live changes durably** (CDC/outbox/event stream) from a replayable watermark before or aligned with the snapshot step.
3. **Read the source in checkpointable ranges**, scanning only orders relevant to the display window.
4. **Transform each order** into a projection row if its current status is `READY`.
5. **Write in rate-limited batches**, monitoring throughput, error rates, and checkpoints.
6. **Replay changes captured during backfill** respecting versions/ordering.
7. **Reconcile** row counts and sampled records between source and read model.
8. Only once the read model **has caught up** and passes verification criteria, switch Q3 reads over.

~~~mermaid
sequenceDiagram
    participant S as Source Orders
    participant C as Change Log
    participant B as Backfill Worker
    participant P as Read Model
    participant A as Q3 API
    S->>C: Record changes from watermark W
    B->>S: Background batch scan
    B->>P: Write READY orders
    C->>P: Replay changes after W
    Note over P,C: Apply by version, handle duplicates & reordering
    P-->>A: Read model ready
    A->>P: Begin serving Q3
~~~

This diagram assumes the source supports reliable change logs and replay watermarks. If the DBMS **lacks consistent snapshots or positioned change logs**, a single scan plus replay does not guarantee exactness on its own. Add version-gating, retries, and periodic reconciliation.

### 11.2. Race condition between backfill and live updates

Suppose:

~~~text
10:00  Backfill reads O900 at version 3, status=READY_TO_SHIP.
10:01  O900 transitions to version 4, status=SHIPPED.
10:02  Projector deletes O900 from READY table.
10:03  Backfill writes stale READY row from version 3 snapshot.
~~~

Wrong result: `O900` reappears.

This is why **backfills must never blindly overwrite newer state**. Prevent this via:

- A consistent snapshot at watermark `W` plus ordered replay of events after `W`.
- Version-stamped projections paired with **guards blocking older versions from overwriting newer ones**, including deleted states.
- Single-writer / per-`orderId` serialized processing across backfill and live updates.
- Re-checking latest source before writing plus post-backfill reconciliation, if consistency rules allow.

A plain `INSERT` on the old key does not know version 4 already deleted the row; explicit handling is mandatory.

### 11.3. Resource-bounded backfill

With 100 million orders:

- Never scan the entire source with an uncheckpointed single process.
- Split by token range, partition, or page compatible with the database.
- Rate-limit read requests and write mutations per second to avoid starving production traffic.
- Retry transient failures with backoff and persist **completed checkpoints**.
- Avoid large `OFFSET` pagination in engines where deep offsets degrade.
- Monitor the legacy system's read latency, not only backfill speed.

If Q3 only needs the last 7 days, check whether you can **backfill only the window Q3 serves**. That drastically cuts work compared to scanning all history; just document how older-than-7-day `READY` orders would be handled if business rules ever expand later.

## 12. Zero-downtime rollout of a new access path

Schema/query changes usually roll out in phases instead of flipping on a new table and hoping all data is ready.

### Phase A — Expand

- Create the new index or table without removing old read paths.
- Enable event/CDC emission for order changes.
- Deploy the projector in shadow write mode without making Q3 depend on it yet.
- Monitor row counts, sync errors, write latency, and storage growth.

### Phase B — Populate & catch up

- Run batched backfill.
- Replay queued events and measure lag.
- Reconcile source vs. projection across sampled buckets.
- Verify query plans and latency of the new read path under exact filters and sorts.

### Phase C — Shadow read

On a permitted traffic slice or query subset:

~~~text
API receives Q3
    -> reads new read model
    -> concurrently or via sampling verifies against source/baseline path
    -> logs discrepancies to internal metrics/logs
    -> does not yet use new results for critical decisions
~~~

Comparisons must account for **allowed sync lag** and matching timestamps; if the source changes mid-flight between two branches, transient differences may not be bugs. Never full-scan the source on every production request to compare—use controlled sampling, reconciliation jobs, or appropriate baselines.

### Phase D — Canary & cutover

- Enable the feature for a small group of tenants/shops via feature flags.
- Monitor p95/p99, row counts, error rates, projection lag, and result diffs.
- Ramp traffic in controlled steps as criteria hold.
- Retain a rollback switch back to the old mode / disable flag on incidents.

### Phase E — Contract

- Remove obsolete sync code or redundant indexes only when zero consumers depend on them.
- Clean up legacy data and update retention and access controls.
- Document operational ownership for the projector and recovery runbooks.

**Logical rollback is not always schema rollback.** During an incident, turn off Q3 or show a "data unavailable" notice while keeping the new table/index intact to investigate and repair. Dropping the new schema immediately destroys forensic reconciliation evidence.

## 13. Adding a read path adds write and storage costs

### 13.1. A sizing example

Suppose a shop generates **200,000 orders/day**. At observation time, roughly **25% of a day's orders** sit in `READY` status on average. If each read-model row holds ~**600 bytes of logical data**:

~~~text
READY orders in a 200,000-order group = 200,000 × 25%
                                       = 50,000 rows

Logical data size = 50,000 × 600 bytes
                  = 30,000,000 bytes
                  ≈ 28.61 MiB
~~~

This is merely a **snapshot estimate for one order group**, not actual Cassandra physical disk usage. It excludes column/key metadata, SSTables, compaction, tombstones, replicas, secondary indexes, event logs, and backups.

Across 8 evenly distributed shards:

~~~text
50,000 / 8 ≈ 6,250 rows/shard
30,000,000 / 8 = 3,750,000 bytes/shard
               ≈ 3.58 MiB/shard
~~~

These figures give size intuition, yet **dwell time in `READY` and transition frequency** also determine total write load. An order entering and leaving `READY` generates **one insert and one delete** in the projection table, on top of source writes and event/metadata logs.

### 13.2. Read amplification vs. write amplification

| Choice | Q3 read cost | Write cost on status change |
| --- | --- | --- |
| Scan source | High, scales with candidate orders | No new read model needed |
| Unsharded READY table | Few partitions, simple reads | Auxiliary insert/delete; potential hot partition |
| 8-shard READY table | Higher fan-out and merge | Spreads writes, still inserts/deletes |
| Compound/partial index | Direct index reads | Engine updates index on status changes |
| Dedicated search engine | Flexible filtering/sorting | Pipeline sync, extra infra to operate |
| Precomputed Q3 cache | Ultra-fast on fresh cache hit | Invalidation/refresh, staleness risk |

If Q3 runs only 10 times/day, a complex multi-shard CDC pipeline is rarely worth it. If Q3 hits thousands of QPS at peak, investing in a read model pays off.

### 13.3. Relative cost evaluation formula

An approximate model:

\[
\text{Total cost}
= \text{Read workload cost}
+ \text{Write amplification cost}
+ \text{Storage \& replication}
+ \text{Build/backfill}
+ \text{Operations \& recovery}
\]

You do not have to convert everything into currency upfront. Simply enumerate all cost drivers, measure on realistic workloads, and recognize that **adding a faster read path almost always shifts cost elsewhere**.

## 14. Do not overlook data safety and authorization

In multi-tenant systems, new access paths must inherit all existing security rules.

For example:

- `tenantId` must come from authenticated identity or be bound strictly to it.
- `shopId` must be authorized to verify the caller may manage that shop.
- Partition keys/indexes must prevent mixing data across tenants.
- Cursors must be bound to verified tenant, shop, filters, and caller permissions.
- If event logs or projections carry addresses, phone numbers, or sensitive fields, enforce matching access controls and retention.
- Auxiliary tables should contain **only fields truly needed for Q3**, shrinking exposure surface.

An easy bug is letting the new API query `ready_orders_by_shop_day` by `shopId` while forgetting to verify the shop belongs to the caller's tenant. An index filters cleanly by whatever key is passed, yet **a client-supplied key is never proof of authorization**.

If the source deletes or restricts access to an order, propagate deletion/hiding to read models and caches. "Fast dashboard" never overrides data protection rules.

## 15. When requirements change a second time

After Q3, management asks for:

> **Q4:** "`READY_TO_SHIP` orders with total amount over 2,000,000 VND, sorted by value descending."

`ready_orders_by_shop_day` is currently sorted by `createdAt`, **not `totalVnd`**. You cannot assume `ORDER BY total_vnd DESC` is cheap on this wide-column table.

Options:

1. **If a shop's READY set is small:** read a bounded window and filter/sort in the API, verifying completeness and data bounds.
2. **If Q4 is frequent:** create another read model keyed by `shopId`, appropriate bucket/group, and `totalVnd` as clustering column (watching total-amount updates).
3. **If many ad-hoc filters exist:** consider a search engine/index supporting flexible filtering + sorting.
4. **If Q4 serves batch reporting only:** use an analytics store rather than tuning real-time OLTP APIs.

As a product keeps adding arbitrary filters and sorts, creating **one denormalized table per combination** becomes unmanageable. Query-driven design is not advice to spawn infinite tables; it is finding **the right investment level for queries that truly matter**.

### 15.1. Group queries into query families

Instead of one table per tiny variation, group by pattern:

| Query family | Example | Shareable structure |
| --- | --- | --- |
| Detail lookup by ID | Order O900, O901 | `orders_by_id` |
| History by customer & time | 10/20/50 newest orders | `orders_by_customer_month` |
| Operational work queues by shop & day | Newest READY, status tracking | Shop/status/time read model |
| Flexible search | By price, name, area, notes | Search index / document query & index |
| Analytics | Daily revenue, late-delivery rate | Aggregates / OLAP tables |

Decisions should rest on **required filters, ordering, limits, freshness, and QPS** of the entire query family.

## 16. Measuring and operating the new access path

Even when new code returns 20 right orders in a small test, measure operational signals as volume grows and statuses churn continuously.

| Metric | Question to answer |
| --- | --- |
| Q3 p50/p95/p99 latency | Do users see the dashboard within SLA? |
| Partitions/query | How many buckets and shards does one request touch? |
| Rows fetched/returned | Are we reading hundreds/thousands of candidates to return 20 rows? |
| Projection lag | How long until new events appear in the read model? |
| Projection error/retry count | Are workers stuck or continuously retrying? |
| Missing/stale row count | Is the table missing READY orders or keeping SHIPPED ones? |
| Tombstones scanned | Do status-change deletes slow down queries? |
| Hot partitions/tenants | Do huge shops unbalance cluster load? |
| Extra write throughput | How many extra mutations does each order update trigger? |
| Storage + replication | How much physical storage does the read model consume? |
| Backfill progress | Is backfill completing on scope without overloading the source? |
| Authorization violations | Does any query leak data outside authorized boundaries? |

### 16.1. Define result completeness rigorously

At a point in time `T`, the exact truth set for Q3 is:

~~~text
Eligible(T) =
    orders where
      tenantId = merchant-a
      shopId   = shop-12
      status(T) = READY_TO_SHIP
      createdAt in [T - 7 days, T]
~~~

The exact top-20 is the first 20 elements of `Eligible(T)` ordered by `createdAt DESC, orderId ASC`.

This is a **verification definition**, not a SQL/CQL command. If the read model has lag `L`, comparing results at time `T` must tolerate differences within `L` or use appropriate snapshot logic.

### 16.2. Do not check only row counts

Suppose the read model returns 20 rows, yet one is already `SHIPPED` while a newer `READY` order is missing. **Count matches, yet the result is wrong.**

Reconciliation should check:

- Exact set of IDs.
- Any rows outside authorized tenant/shop.
- Source status at matching watermark.
- Ordering and tie-breakers.
- Duplicate rows when merging across shards.
- Cursor skips/duplicates as data mutates across pages.

Before executing impactful operational actions (dispatching shipments, charging money), verify authoritative source status even if the dashboard already displayed that order.

## 17. A repeatable decision workflow

When a new requirement arrives, do not alter schemas immediately. Follow this sequence:

### Step 1 — Write the query contract

Specify:

~~~yaml
queryName: readyOrdersByShop
inputs:
  - authenticatedTenantId
  - authorizedShopId
  - cutoffTime
filters:
  status: READY_TO_SHIP
  createdAt: ">= now - 7 days"
sort:
  - createdAt: DESC
  - orderId: ASC
pageSize: 20
latencyTarget: "p95 <= 150 ms (illustrative target)"
freshnessTarget: "must be explicitly accepted by business"
~~~

This is an illustrative spec. Never leave vague words like "latest", "recent", "fast", or "immediate" undefined.

### Step 2 — Check against existing read paths

For each existing table/index, ask:

- Does the query know enough locating keys?
- Can it filter via index/keys, or must it scan rows?
- Is ordering guaranteed **before** limiting results?
- How many partitions, round-trips, and intermediate rows are touched?
- Can partition or window size grow without bound?

### Step 3 — Pick the least complex option meeting requirements

If a compound index suffices, do not deploy a brand-new CDC pipeline. Yet if the engine cannot serve the new query efficiently, a dedicated read model is worthwhile.

### Step 4 — Design the write path alongside the read path

Every new projection must answer: when **insert/update/delete/status change** happens at the source, how does derived data update? Without an answer, the new read path only works on static data.

### Step 5 — Plan backfill and cutover

Prepare schema, snapshots/change logs, replays, reconciliation, shadow reads, canaries, feature flags, and rollback. Never deploy a table today and accept losing all legacy data.

### Step 6 — Measure under load and tune

Evaluate read latency, write amplification, partition size, caching, tombstones, lag, and operational cost under realistic tenant/shop skew.

~~~mermaid
flowchart TD
    A["New query requirement"] --> B["Specify filters, sort, limit, SLA, freshness"]
    B --> C{"Do existing access paths suffice?"}
    C -->|Yes| D["Keep structures, measure and tune query"]
    C -->|No| E{"Does an index fit the workload?"}
    E -->|Yes| F["Add index and check build/read/write cost"]
    E -->|No| G["Design new read model / search path"]
    F --> H["Backfill/catch-up if needed"]
    G --> H
    H --> I["Sync insert/update/delete + reconcile"]
    I --> J["Shadow read -> Canary -> Cutover"]
    D --> K["Monitor quality and load"]
    J --> K
~~~

## 18. Common mistakes

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| Choosing partition keys by entity name rather than queries | New queries cannot locate data | Start from real filters, sorts, and limits |
| Adding `ALLOW FILTERING` to Cassandra queries | Scans many rows, unpredictable latency | Design properly keyed indexes/read models |
| Populating new tables only for post-deploy orders | Missing historical records | Backfill and replay change streams |
| Backfill overwriting newer live events | Resurrects stale statuses | Snapshots/replay watermarks and version ordering |
| Writing two tables and treating them as atomic | Missing or orphaned projection rows | Durable sync, retries, and reconciliation |
| Putting `status` in a read model without handling exit transitions | Dashboard displays completed orders | Delete/update projections timely and by version |
| Over-sharding to avoid hotspots | Huge read fan-out, complex merges | Balance partition size vs. query fan-out |
| Relying on TTL alone to "clean up stale data" | Bad data lingers; valid data may expire | Explicit drift repair; TTL is only for retention |
| Watching only p50 latency | Large tenants or peak days stall | Track p95/p99 and per-tenant distributions |
| Building an index/read model for every imagined filter | Exploding write cost, storage, ops burden | Group query families by priority |
| Skipping authorization checks on new APIs | Cross-tenant/shop data leaks | Enforce auth context and permissions before querying |
| Letting Q3 trigger shipping directly from eventual data | Acting on orders no longer `READY` | Verify source of truth via conditional updates |

## 19. Design-thinking practice exercises

### Exercise 1 — Extending order queries

From `orders_by_id` and `orders_by_customer_month`, the product adds:

> "Shop managers need the 50 newest `CANCELLED` orders in the last 30 days, sorted by **cancellation time**."

Determine:

1. Which input keys are available?
2. Should bucketing/ordering use `createdAt` or `cancelledAt`?
3. Index on source or dedicated read-model table? Why?
4. If a cancellation is reversed per business rules, how must the read model update?
5. When paginating 30 days across multiple shards, what must the cursor store?

### Exercise 2 — Calculating fan-out

A tenant has 200 shops. Each shop uses 16 shards/day, and Q3 reads roughly 7 calendar days.

- If one query touches all 7 days and all shards, how many partitions can it hit?
- Fetching 20 rows per partition, what is the max candidate count under naive prefetching?
- Propose ways to cut fan-out or read older days only when truly needed.
- If each shop typically has only 3 `READY` orders/day, does 16 shards make sense?

### Exercise 3 — Handling stale data during backfill

Given timeline:

~~~text
t0: Backfill reads O900 version 3 = READY_TO_SHIP
t1: Event version 4 = SHIPPED
t2: Projector deletes READY row
t3: Backfill writes stale READY row
~~~

Explain why bad data appeared and propose a version/ordering design durable enough to prevent resurrecting `O900`. If transactions across source and read model are impossible, describe detection and repair mechanisms.

### Exercise 4 — Choosing between indexes and search engines

An application wants to search orders by optional combinations of `status`, total-amount range, delivery area, recipient, and full-text notes.

Discuss when a few compound indexes suffice, when query-oriented tables become too expensive, and when a separate search index makes more sense. Include sync costs and sensitive-data controls.

### Exercise 5 — Designing a rollout plan

Suppose a system holds 50 million orders, writes 10,000 new orders/minute, and Q3 must go live before month-end with zero downtime for existing APIs.

Design the plan: schema expansion, enabling change capture, windowed backfill, checkpoints, replay, latency/diff verification, canary, and rollback. Name the metrics used to decide when to ramp traffic.

## Conclusion

In NoSQL, **new business requirements frequently bring new access keys, filters, or sort orders**. Good design neither falls back to full dataset scans nor creates unlimited tables and indexes.

A resilient design process needs to:

- Translate business needs into **explicit query contracts**: inputs, filters, sorts, pagination, latency, and freshness.
- Identify **what existing read paths lack**, then pick suitable indexes, dedicated read tables, search engines, or batch processing.
- When building read models, design **partitions, clustering, buckets, and shards** from real workloads.
- Treat **inserts, updates, deletes, and state transitions** as mandatory parts of design, not just static reads.
- Plan **backfills, change synchronization, out-of-order protection, reconciliation, and safe rollouts**.
- Weigh **read, write, storage, consistency, operational, and authorization costs** together.

A new access path is truly complete only when it **returns accurate results for the new requirement over both historical and live-mutating data**, meets performance targets, and can be operated and recovered reliably.
