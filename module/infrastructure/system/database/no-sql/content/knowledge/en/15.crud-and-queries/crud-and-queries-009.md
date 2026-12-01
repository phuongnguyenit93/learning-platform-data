# Aggregation, Grouping, and Expressiveness Limits Across Engines

In a NoSQL-backed application, reading a single record by key is often just the starting point. Products also ask questions like:

- How many orders per store today are currently in status `PAID`?
- What is the total value of those orders and the average order value?
- How many devices sent error events each day?
- How many active products exist in each category?
- Which ten authors have the most posts followed by users?

These are **aggregation queries**: instead of returning individual records, the system computes one or more summary values over **a dataset**. When splitting data into buckets, the query also needs **grouping**. In relational SQL, learners routinely see `GROUP BY`, `COUNT`, `SUM`, and `AVG`. In NoSQL, however, **the expressiveness and execution cost of those operations vary dramatically across engines**.

MongoDB supports flexible aggregation pipelines over documents. Cassandra/CQL provides aggregate functions and a form of `GROUP BY` tightly constrained by key layout. DynamoDB offers no general `GROUP BY` query across a table; applications usually read items by key and compute totals or maintain summary tables. Redis offers fast counting/math on chosen data structures, yet is not a SQL engine for grouping arbitrary fields. Search engines support rich aggregations over distributed indexes, while graph databases like Neo4j aggregate over **relationship patterns**.

Therefore, this lesson asks not only **"how do you write an aggregation query?"** but also **"how must data be organized so that question runs accurately, quickly, and at scale?"**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **filtering**, **grouping**, **aggregating**, **sorting**, and **limiting results**.
2. Define exact meanings for `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `DISTINCT`, and time-bucketed metrics.
3. Write idiomatic aggregation examples for **MongoDB**, **Cassandra/CQL**, **DynamoDB**, **Redis**, **Neo4j/Cypher**, and search engines.
4. Understand why a short query may still **scan large volumes of data or merge results across many shards**.
5. Decide when to aggregate **at read time** vs when to maintain **pre-aggregated tables** (*pre-aggregation/materialized summary*).
6. Handle mutating records, duplicate events, late-arriving data, concurrent updates, group pagination, and report freshness.
7. Design benchmarks and reconciliation checks so you do not confuse **valid syntax** with **accurate business numbers**.

## 2. Running problem: order statistics by store and day

Suppose a multi-tenant commerce platform. An order record looks like:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O101",
  "shopId": "shop-12",
  "createdAt": "2026-11-14T08:10:00.000Z",
  "status": "PAID",
  "totalVnd": 120000,
  "version": 3
}
~~~

Here are six sample orders:

| orderId | shopId | createdAt (UTC) | current status | totalVnd |
| --- | --- | --- | --- | ---: |
| O101 | shop-12 | 14/11 08:10 | PAID | 120,000 |
| O102 | shop-12 | 14/11 09:10 | PAID | 230,000 |
| O103 | shop-12 | 14/11 11:00 | CREATED | 50,000 |
| O201 | shop-21 | 14/11 08:30 | PAID | 310,000 |
| O202 | shop-21 | 14/11 12:45 | REFUNDED | 90,000 |
| O104 | shop-12 | 15/11 01:00 | PAID | 150,000 |

All six orders belong to `tenantId = merchant-a`. Dates in the table are **UTC** to avoid boundary ambiguity. The sample data is fixed at **one logical snapshot** of current state.

Requirement **Q1**:

> For tenant `merchant-a`, count orders whose **current status is `PAID`**, compute **total order value** and **average order value**, grouped by **store and UTC creation day**, over November 14–15, 2026.

Expected output:

| dayUtc | shopId | paidOrderCount | paidOrderTotalVnd | avgPaidOrderVnd |
| --- | --- | ---: | ---: | ---: |
| 2026-11-14 | shop-12 | 2 | 350,000 | 175,000 |
| 2026-11-14 | shop-21 | 1 | 310,000 | 310,000 |
| 2026-11-15 | shop-12 | 1 | 150,000 | 150,000 |

**Note on KPI definition:** Q1 counts orders **currently in status PAID at read time**. It is **not recognized daily cash revenue**. When an order moves `PAID -> SHIPPED` or `REFUNDED`, Q1's result changes. For accounting revenue reports, define **payment/capture events, refunds, recognition timestamps, and authoritative sources**, rather than inferring revenue from a mutable current order status.

That contrast between "orders currently PAID" and "money collected" shows why defining **metric semantics** matters as much as aggregation syntax.

### 2.1. Logical steps of query Q1

~~~mermaid
flowchart LR
    A["Order dataset"] --> B["Filter tenant and date range"]
    B --> C["Filter status = PAID"]
    C --> D["Derive dayUtc from createdAt"]
    D --> E["Group by dayUtc + shopId"]
    E --> F["COUNT / SUM / AVG"]
    F --> G["Sort and return results"]
~~~

Written in database-agnostic pseudocode:

~~~text
eligible = orders WHERE
    tenantId = "merchant-a"
    AND createdAt >= 2026-11-14T00:00:00Z
    AND createdAt <  2026-11-16T00:00:00Z
    AND status = "PAID"

GROUP eligible BY (UTC_DATE(createdAt), shopId)
CALCULATE:
    paidOrderCount = COUNT(*)
    paidOrderTotalVnd = SUM(totalVnd)
    avgPaidOrderVnd = SUM(totalVnd) / COUNT(*)
ORDER BY dayUtc, shopId
~~~

This is a **result specification**, not yet a claim about which storage engine can execute it in a single statement.

## 3. Distinguishing operations in an aggregation query

| Operation | Meaning | Example |
| --- | --- | --- |
| **Filter** | Select qualifying records | `status = PAID` |
| **Projection** | Select or compute fields | Extract `shopId`, `dayUtc` |
| **Group** | Partition records into buckets by key | `(shopId, dayUtc)` |
| **Aggregate** | Compute a summary value per group | `SUM(totalVnd)` |
| **Sort** | Order groups or records | Total value descending |
| **Limit** | Take only top N results | Top 10 stores |
| **Having / post-group filter** | Filter groups by computed metrics | Only groups with at least 10 orders |
| **Distinct** | Identify unique values | Count unique customers |

### 3.1. COUNT does not always count the same entity

Distinguish:

- `COUNT(*)`: number of records/rows matching filters under specific query semantics.
- `COUNT(field)`: often depends on the engine and how missing/null values are handled.
- `COUNT(DISTINCT customerId)`: unique customers, **not order count**.
- `COUNT(*)` after a join/traversal may count **matched rows or paths**, no longer original entities.

If an order has three line items, joining orders with line items and calling `COUNT(*)` can return **3**, even though there is only **1 order**. Query authors must match the counting unit to the question.

### 3.2. SUM and AVG require a null/missing value policy

Given a group with values `120000`, `230000`, and one row missing `totalVnd`, specify:

- Is the missing-field row excluded or treated as 0?
- Is the order count still 3 or only 2?
- Is `AVG` divided by all orders or only valid numeric entries?

Behavior for `null`, missing fields, and non-numeric values **can differ across engines or operators**. Reporting pipelines should normalize schemas and missing fields before aggregating rather than relying implicitly on engine quirks.

### 3.3. Choose proper numeric types for monetary totals

For **whole-unit VND**, `totalVnd` can be stored as a 64-bit integer and summed in a sufficiently wide type. For fractional currencies, use **decimal/fixed-point or integer minor units**, avoiding Float32/Float64 when exact financial sums are required.

With high order counts and large amounts, sums can overflow narrow numeric types. Check accumulator types, serialization formats, and engine overflow behavior. **Row field types and SUM accumulator types are not always identical**.

### 3.4. Calendar days and time intervals

Q1's window is defined as:

~~~text
[2026-11-14T00:00:00Z, 2026-11-16T00:00:00Z)
~~~

Meaning **inclusive start, exclusive end**. When grouping by a store's local day, compute boundaries in the store's **IANA time zone** first; never use UTC midnight as a stand-in for local days, especially in DST regions.

## 4. Aggregation queries can be expensive even with tiny output

A query returning just three result rows **does not mean** it only read three rows. Reading 30 million orders to fold them into three buckets is still heavy work.

An aggregation typically passes through:

~~~text
1. Locate candidate dataset (index/partition/scan).
2. Read and filter records.
3. Compute grouping keys.
4. Maintain per-group accumulator state.
5. In distributed execution: merge partial aggregates across nodes/shards.
6. Sort, limit, and serialize output.
~~~

### 4.1. Conceptual complexity

Given `N` candidate records and `G` groups:

- Reading/filtering may examine up to `N` records without narrowing access paths.
- Hash aggregation holds state proportional to `G` groups, impacting RAM.
- Sorting all `G` groups takes roughly `O(G log G)` in typical algorithmic models.
- Distributed execution adds **network transfer and merging of partial aggregates** across nodes.

This models cost conceptually—**not an algorithmic guarantee across every database**. Engines can use streaming aggregation when inputs are pre-sorted by group key, or rely on specialized indexes/partial aggregates.

### 4.2. Two execution strategies

~~~mermaid
flowchart TD
    Q["Need metrics by shop/day"] --> D{"Computation timing"}
    D -->|Compute on read| A["Query source data"]
    A --> B["Filter + group + aggregate"]
    B --> R["Result"]
    D -->|Precompute| E["Order write / change event"]
    E --> F["Update summary table"]
    F --> G["Read by shop/day key"]
    G --> R
~~~

**On-demand (read-time):** avoids maintaining separate summary tables and stays flexible for changing questions; read cost scales with scanned records.

**Pre-aggregation (precomputed):** dashboards read fast, yet costs extra writes, storage, synchronization, duplicate/out-of-order event handling, and drift repair.

The right choice depends on **QPS, source volume, grouping dimensions, freshness SLAs, and system budget**, not just the NoSQL brand name.

## 5. MongoDB: aggregation pipelines directly on documents

MongoDB provides the **aggregation pipeline**: documents flow through stages such as `$match`, `$project`, `$group`, `$sort`, `$limit`, `$lookup`, and `$facet`.

Suppose the `orders` collection has fields:

~~~javascript
{
  tenantId: "merchant-a",
  orderId: "O101",
  shopId: "shop-12",
  createdAt: ISODate("2026-11-14T08:10:00Z"),
  status: "PAID",
  totalVnd: NumberLong("120000")
}
~~~

### 5.1. Q1 as a pipeline

~~~javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "merchant-a",
      status: "PAID",
      createdAt: {
        $gte: ISODate("2026-11-14T00:00:00Z"),
        $lt: ISODate("2026-11-16T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: {
        shopId: "$shopId",
        dayUtc: {
          $dateTrunc: {
            date: "$createdAt",
            unit: "day",
            timezone: "UTC"
          }
        }
      },
      paidOrderCount: { $sum: 1 },
      paidOrderTotalVnd: { $sum: "$totalVnd" },
      avgPaidOrderVnd: { $avg: "$totalVnd" }
    }
  },
  {
    $project: {
      _id: 0,
      dayUtc: "$_id.dayUtc",
      shopId: "$_id.shopId",
      paidOrderCount: 1,
      paidOrderTotalVnd: 1,
      avgPaidOrderVnd: 1
    }
  },
  { $sort: { dayUtc: 1, shopId: 1 } }
]);
~~~

Stages:

| Stage | Role |
| --- | --- |
| `$match` | Select tenant, status, and creation time window |
| `$dateTrunc` | Truncate to UTC day start for group key |
| `$group` | Combine orders sharing `shopId + dayUtc` |
| `$sum: 1` | Count each document in the group |
| `$sum: "$totalVnd"` | Sum order totals |
| `$avg` | Average valid numeric values |
| `$project` | Shape output and remove technical `_id` wrapper |
| `$sort` | Return results ordered by day and store |

The output matches Section 2's expected table when source fields use **proper Date and Number types**.

### 5.2. Why filter before grouping?

Grouping the entire collection before filtering date and tenant forces the engine to track many unneeded groups and intermediate accumulators. Standard practice is to **narrow the dataset as early as possible**.

However, `$match` only optimizes reads when indexes and query plans support it. `$group` still must examine **every document passing `$match`** to sum accurately; it cannot stop after 20 documents merely because a dashboard wants 20 groups.

### 5.3. Index for the filter

A candidate to evaluate:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: 1,
  shopId: 1
});
~~~

In Q1, `tenantId` and `status` are equality predicates and `createdAt` is a range. Such a compound index helps locate candidate documents quickly; optimal field placement still depends on **value distribution, selectivity, query mix, and engine version**.

**Having an index for `$match` does not mean `$group` avoids reading data.** Use `explain` and real metrics to see how many documents/index keys are examined.

### 5.4. Filtering groups after aggregating

To show only groups with at least two `PAID` orders, place `$match` **after** `$group`:

~~~javascript
{
  $match: {
    paidOrderCount: { $gte: 2 }
  }
}
~~~

This corresponds to SQL's **HAVING** clause. It filters **computed groups**, not source documents.

### 5.5. Counting unique customers

Suppose you want to count unique `customerId` values per group. MongoDB can write:

~~~javascript
{
  $group: {
    _id: {
      shopId: "$shopId",
      dayUtc: {
        $dateTrunc: {
          date: "$createdAt",
          unit: "day",
          timezone: "UTC"
        }
      }
    },
    customerIds: { $addToSet: "$customerId" }
  }
}
~~~

Then apply `$size` to `customerIds`, yet **holding every customer ID in memory per group can consume huge RAM**, especially for busy stores. For high cardinality or approximate metrics, evaluate alternatives such as distributed batch jobs or distinct-estimation algorithms when permitted.

### 5.6. `$lookup` joins carry cost limits

`$lookup` joins data from another collection per MongoDB rules. It is powerful, but never assume joining a large collection costs the same as a key lookup.

For example, if one order joins multiple order lines, intermediate results **multiply row counts** before `$group`. When counting orders, verify whether to use unique `orderId` or regroup by order before summing.

### 5.7. Memory limits and sharding

`$group` and `$sort` can be **blocking stages**: they consume large inputs before emitting output. At scale, pipelines can hit memory limits or spill to disk depending on version and settings.

On a **sharded** collection, the engine may run partial aggregations on shards and merge results. Costs include **network, merging, memory, and potential data redistribution**.

Metrics to measure:

- Documents read after `$match`.
- Groups produced and group-key cardinality.
- Memory footprint of `$group` and `$sort`.
- Disk-spill frequency, if any.
- Aggregation latency across small vs large tenants.
- Resource usage and latency under concurrent queries.

**MongoDB takeaway:** Q1 is concise and expressive as a pipeline, yet expressiveness **does not guarantee low execution cost**.

## 6. MongoDB: grouping by local day vs UTC day

A store in `Asia/Ho_Chi_Minh` wants "store business days." Grouping by UTC can misclassify orders.

Example document:

~~~text
createdAt = 2026-11-13T18:00:00Z
Vietnam time = 2026-11-14T01:00:00+07:00
~~~

In UTC, the event falls on **Nov 13**. In the store's local day, it falls on **Nov 14**.

MongoDB can truncate days in a timezone:

~~~javascript
{
  $dateTrunc: {
    date: "$createdAt",
    unit: "day",
    timezone: "Asia/Ho_Chi_Minh"
  }
}
~~~

Yet to pre-filter with an index, also convert **local day boundaries** into exact UTC instants. Never switch `$dateTrunc`'s timezone while leaving the `$match` filter at `00:00Z` boundaries if the requirement is local days.

In multi-store systems spanning time zones, also decide:

- Use the store's current timezone or snapshot its timezone at order creation?
- If a store changes timezone, are historical metrics regrouped or kept under the old rule?
- Is there a custom "operating day," e.g., starting at 06:00?
- When DST creates 23- or 25-hour days, use calendar boundaries rather than adding fixed 24-hour offsets.

**Time-grouping definitions belong to the API/report contract, not just query decoration.**

## 7. Cassandra/CQL: aggregates exist, GROUP BY is key-constrained

Cassandra is built for fast reads/writes along **partition keys** and **clustering order**. It supports aggregate functions like `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`, yet **is not an analytical SQL engine for arbitrary grouping across arbitrary attributes**.

### 7.1. Query-driven table design

If Q1 is routinely viewed per store and day, create a table:

~~~sql
CREATE TABLE orders_by_shop_day (
    tenant_id text,
    shop_id text,
    day_utc date,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, day_utc),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Each partition holds **one store's orders for one UTC day**. Key-targeted query:

~~~sql
SELECT order_id, status, total_vnd
FROM orders_by_shop_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND day_utc = '2026-11-14';
~~~

Returned rows belong to **one store/day group** pinned by the partition key. If the application filters `status = PAID` client-side, it must read the partition first; on large partitions, that gets expensive.

### 7.2. COUNT is not free

~~~sql
SELECT COUNT(*)
FROM orders_by_shop_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND day_utc = '2026-11-14';
~~~

This counts **matching rows in the partition**, not an O(1) maintained counter. To answer accurately, the engine still reads/scans relevant rows. If a partition holds millions of orders or many tombstones, counting consumes substantial resources.

On this table, `COUNT(*)` **is not Q1**, because it counts `CREATED`, `REFUNDED`, and other statuses too. Never label that raw count `paidOrderCount`.

### 7.3. Table layout filtered by status

Another read table:

~~~sql
CREATE TABLE orders_by_shop_status_day (
    tenant_id text,
    shop_id text,
    status text,
    day_utc date,
    created_at timestamp,
    order_id text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, status, day_utc),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Querying by full partition key:

~~~sql
SELECT COUNT(*), SUM(total_vnd), AVG(total_vnd)
FROM orders_by_shop_status_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND status = 'PAID'
  AND day_utc = '2026-11-14';
~~~

You can compute aggregates for **one group located by partition key**, using CQL functions supported by your Cassandra version. Still, the query may examine **all rows in that partition**. Adding a status-keyed table narrows the read path by status; **it does not turn SUM/AVG into an O(1) lookup**.

**Warning on status changes:** if an order moves `PAID -> SHIPPED`, the system must **delete the row from the PAID partition and insert into the SHIPPED partition**, or use an equivalent state design. Merely inserting into the new status leaves stale PAID counts behind. Cross-partition deletes/moves also create tombstones, sync work, and consistency trade-offs.

### 7.4. CQL GROUP BY is not general SQL GROUP BY

CQL supports `GROUP BY` in specific contexts, yet **can only group by primary-key columns under CQL's ordering and structural constraints**, rather than arbitrary expressions.

Example that must not be assumed valid Cassandra merely because it looks like SQL:

~~~sql
-- CONCEPTUAL ILLUSTRATION, NOT VALID GENERAL CQL
SELECT date_trunc('day', created_at),
       status,
       COUNT(*),
       SUM(total_vnd)
FROM orders_by_id
GROUP BY date_trunc('day', created_at), status;
~~~

Key limitations to remember:

- No general joins or arbitrary grouped expressions like analytical SQL engines.
- `GROUP BY` is bound by **primary-key layout**, not arbitrary columns.
- Scanning many partitions to group cluster-wide requires another processing layer; Cassandra does not make tenant-wide aggregations cheap automatically.
- Aggregates and `LIMIT` can still scan many rows depending on access path and syntax.
- Exact CQL grouping, filtering, and aggregate capabilities vary by version; **verify syntax and limits on your target engine**.

For many dashboards, the right solution is **a query-keyed summary table** updated as the source changes.

### 7.5. Cassandra counters: useful within limits

Cassandra offers **counter columns** for certain distributed counting tasks. However:

- Counter updates have distinct semantics and constraints compared to normal columns.
- Counter increments are **not idempotent** when requests time out and retry.
- Counters do not automatically decrement when orders leave `PAID`.
- Counters do not atomically coordinate with mutations across source partitions.
- Never adopt counters simply because `COUNT(*)` is slow without retry, deduplication, and reconciliation safeguards.

For high-accuracy totals, design **write paths with `eventId`/version tracking and reconciliation**, or choose a transactional/storage model suited for updates.

**Cassandra takeaway:** efficient grouped queries start from **pre-designed keys**. For global grouping, ad-hoc grouping, or frequent cross-partition aggregates, consider read models or OLAP.

## 8. DynamoDB: fast key Queries, no arbitrary GROUP BY

DynamoDB provides operations like **GetItem**, **Query**, and **Scan**, alongside key/filter conditions and projections. It does not support running an analytical SQL-style `GROUP BY shopId, date` with `SUM(totalVnd)` across a table.

### 8.1. Querying items by partition key

Suppose items in a table:

~~~text
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14
SK = ORDER#2026-11-14T08:10:00.000Z#O101

status   = PAID
totalVnd = 120000
~~~

Items sharing a partition can be fetched via `Query`. With a proper sort key, they also return in key order.

**Yet `Query` returns items, not a `SUM` over those items.** The application or a processing pipeline must compute the sum, or maintain summary items ahead of time.

### 8.2. `Count` does not mean table-wide aggregation is read-free

In `Query` or `Scan`, `Select = COUNT` returns the count of matching items within **that single request/page's scope** per API semantics. Still:

- DynamoDB still reads/evaluates items and consumes read capacity.
- Requests have payload evaluation limits; you must resume from **`LastEvaluatedKey`** across remaining pages.
- `FilterExpression` runs after reading items matched by key/scan, so it does not reduce consumed read capacity accordingly.
- You cannot conclude "there are exactly 20 items" from a single `COUNT` call with `Limit = 20`.

Thus, computing Q1 by scanning items requires querying all relevant store/day partitions, exhausting pagination, and summing/counting client-side.

### 8.3. GSIs provide alternate keys, not automatic sums

A **Global Secondary Index (GSI)** supports querying by `tenantId + status + shopId + day` or another path absent from the base table. Still, a GSI remains an **item access path**:

- It does not automatically hold precomputed `SUM(totalVnd)`.
- It incurs storage and index-write costs.
- GSI queries have different read consistency and projection characteristics from base tables.
- Across partitioned/bucketed data, fan-out and merging happen at an upper layer.

When Q1 runs frequently, maintaining per-day/store summary items is usually preferable.

### 8.4. Summary items keyed by query

Example:

~~~json
{
  "PK": "TENANT#merchant-a#SHOP#shop-12",
  "SK": "PAID_SUMMARY#2026-11-14",
  "paidOrderCount": 2,
  "paidOrderTotalVnd": 350000,
  "summaryVersion": 18
}
~~~

Dashboards read one item per group instead of reading thousands of orders to sum on the fly. Average is computed as:

\[
\operatorname{AVG} =
\frac{\text{paidOrderTotalVnd}}{\text{paidOrderCount}}
\]

only when `paidOrderCount > 0`. Storing **sum and count** is more flexible than storing only AVG: multiple days/stores can be merged by summing totals and counts before dividing, avoiding unweighted **averages of averages**.

### 8.5. Counter updates are not automatically retry-safe

DynamoDB supports **atomic single-item updates**, such as incrementing two attributes via `ADD` or an update expression. However, if a service runs:

~~~text
1. Write Order O101
2. Increment paidOrderCount by 1
3. Increment paidOrderTotalVnd by 120000
~~~

then times out and retries, totals can double-count unless writes/event markers include deduplication.

A **conditional transaction** within DynamoDB limits can coordinate mutations and idempotency markers; stream-based pipelines can still deliver events more than once and require idempotent consumers.

Especially when an order transitions out of `PAID`, compute **negative deltas to subtract**, rather than only adding on new orders.

### 8.6. Hot summary keys

If every order for a high-volume store updates the same item:

~~~text
TENANT#merchant-a#SHOP#shop-12
SK=PAID_SUMMARY#2026-11-14
~~~

that item can become a **write hotspot**. One pattern shards summaries by hashing `orderId`:

~~~text
PAID_SUMMARY#2026-11-14#SHARD#0
PAID_SUMMARY#2026-11-14#SHARD#1
...
PAID_SUMMARY#2026-11-14#SHARD#7
~~~

Each event updates one deterministic shard; on read, the app sums all 8 shards. This trades **read fan-out** to relieve **single-item write contention**. Shard count, idempotency keys, and shard-count changes must be cleanly versioned.

**DynamoDB takeaway:** keys/GSIs narrow which items are read; multi-item aggregation normally happens in the application, streams, or **summary tables**, not via an arbitrary `GROUP BY`.

## 9. Redis: aggregating over chosen data structures

Redis offers **Strings**, **Hashes**, **Sets**, **Sorted Sets**, and **Streams**. Counting/incrementing is extremely fast once modeled into the right structure, yet core Redis is not a SQL engine grouping arbitrary JSON fields.

### 9.1. Counters by store/day

Example summary hash:

~~~text
HINCRBY summary:merchant-a:shop-12:2026-11-14 paid_count 1
HINCRBY summary:merchant-a:shop-12:2026-11-14 paid_total_vnd 120000

HGETALL summary:merchant-a:shop-12:2026-11-14
~~~

`HINCRBY` atomically modifies one integer field per command. **Two separate `HINCRBY` commands do not form an atomic multi-field update** if a failure hits between them.

To update multiple fields together, use a **Lua script or Redis transaction** within desired boundaries. Even then, a Redis script **does not share a transaction** with source records in another database.

### 9.2. Pre-grouped by key

When keys already encode:

~~~text
tenantId + shopId + dayUtc
~~~

"group by shop/day" happens largely **at write time**. On read, the app simply fetches the needed summary keys.

If a dashboard suddenly asks for breakdowns by **product category, region, hour, or customer segment**, Redis cannot derive arbitrary groups across millions of cached values automatically. You must build corresponding summary keys or use an analytical engine.

### 9.3. Sorted sets for score-range counting

Suppose storing `eventId` in a sorted set scored by **epoch milliseconds**:

~~~text
ZADD events:merchant-a:shop-12 1794623400123 evt-9001
ZADD events:merchant-a:shop-12 1794623460000 evt-9002
ZCOUNT events:merchant-a:shop-12 1794623400000 1794623500000
~~~

`ZCOUNT` counts elements within the score interval. It **does not compute `SUM(totalVnd)`** nor know `status=PAID` unless modeled into separate keys/structures.

When using timestamps as scores:

- Standardize **epoch units** (seconds vs ms).
- Mind **[from, to)** bounds; Redis score-range syntax has specific inclusive/exclusive rules.
- Remember Redis scores are **IEEE 754 doubles**; modern nanosecond epochs lose unit precision.
- Use unique member IDs since two events can share identical timestamps.

### 9.4. Streams and aggregation workers

Redis Streams can serve as an event/processing log in suitable architectures:

~~~text
XADD orders:events * orderId O101 status PAID totalVnd 120000
~~~

Consumers read events and update summaries. Because events can be reprocessed after failures or ownership handoffs, counter updates need **idempotency and reconciliation**. Never assume a stream automatically guarantees every event affects downstream stores exactly once.

### 9.5. Redis Search or additional modules

A Redis deployment with **search/aggregation modules** installed provides query capabilities beyond core Redis. When comparing features, specify the exact product, module, and version; never equate module APIs with core Redis commands.

**Redis takeaway:** excels at **predefined, low-latency counters/summaries**; ad-hoc grouping across arbitrary attributes belongs in another data model or tool.

## 10. Neo4j/Cypher: grouping by nodes and relationship patterns

In graph databases, aggregations usually attach to a **graph pattern** match.

Suppose:

~~~text
(Customer)-[:PLACED]->(Order)
(Order)-[:BELONGS_TO]->(Shop)
~~~

Sample graph setup:

~~~cypher
MERGE (shop12:Shop {id: 'shop-12'})
MERGE (shop21:Shop {id: 'shop-21'})

MERGE (o101:Order {id: 'O101'})
SET o101.status = 'PAID', o101.totalVnd = 120000
MERGE (o101)-[:BELONGS_TO]->(shop12)

MERGE (o102:Order {id: 'O102'})
SET o102.status = 'PAID', o102.totalVnd = 230000
MERGE (o102)-[:BELONGS_TO]->(shop12)

MERGE (o201:Order {id: 'O201'})
SET o201.status = 'PAID', o201.totalVnd = 310000
MERGE (o201)-[:BELONGS_TO]->(shop21);
~~~

To count and sum currently PAID orders per shop:

~~~cypher
MATCH (o:Order)-[:BELONGS_TO]->(shop:Shop)
WHERE o.status = 'PAID'
RETURN shop.id AS shopId,
       count(o) AS paidOrderCount,
       sum(o.totalVnd) AS paidOrderTotalVnd,
       avg(o.totalVnd) AS avgPaidOrderVnd
ORDER BY shopId;
~~~

In Cypher, **non-aggregated expressions** in `RETURN` or `WITH` act as grouping keys by language rules, rather than a separate SQL-style `GROUP BY` clause.

### 10.1. Why `COUNT(*)` on a graph can overcount entities

Suppose an Order connects to 3 Product nodes via 3 relationships:

~~~cypher
MATCH (o:Order)-[:HAS_ITEM]->(item:OrderItem)
RETURN o.id, count(*) AS rows;
~~~

If O101 has three line items, `count(*)` returns **3 matched rows**, not one order.

If the question asks for unique orders:

~~~cypher
MATCH (o:Order)-[:HAS_ITEM]->(item:OrderItem)
RETURN count(DISTINCT o) AS distinctOrders;
~~~

**Multi-hop traversals, parallel edges, and variable-length paths** can multiply intermediate rows dramatically. For every metric, clarify whether you are counting nodes, relationships, paths, or matched tuples.

### 10.2. Traversal cost drives aggregation cost

A query `MATCH (user)-[:FOLLOWS*1..5]->(p)` followed by `count(p)` may expand huge numbers of paths even though the final output is a single integer. Remember to:

- Anchor starting nodes with indexed IDs.
- Bound **traversal depth and relationship types/directions**.
- Distinguish `count(p)` from `count(DISTINCT p)`.
- Inspect `EXPLAIN`/`PROFILE`.
- Consider precomputing heavily queried graph metrics.

**Graph takeaway:** aggregates express naturally over **relationship patterns**, yet cost scales with matched subgraph size and expansion fan-out.

## 11. Elasticsearch/OpenSearch: bucket aggregations on search indexes

Search engines offer **bucket aggregations** like `terms` and `date_histogram`, plus **metric aggregations** like `sum`, `avg`, `min`, `max`, and `cardinality`.

Suppose index `orders-search` contains properly mapped fields:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O101",
  "shopId": "shop-12",
  "createdAt": "2026-11-14T08:10:00Z",
  "status": "PAID",
  "totalVnd": 120000
}
~~~

### 11.1. Q1 using `date_histogram` and `terms`

Illustrative DSL:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "merchant-a" } },
        { "term": { "status": "PAID" } },
        {
          "range": {
            "createdAt": {
              "gte": "2026-11-14T00:00:00Z",
              "lt": "2026-11-16T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_day": {
      "date_histogram": {
        "field": "createdAt",
        "calendar_interval": "day",
        "time_zone": "UTC"
      },
      "aggs": {
        "by_shop": {
          "terms": {
            "field": "shopId",
            "size": 100
          },
          "aggs": {
            "paid_total_vnd": { "sum": { "field": "totalVnd" } },
            "paid_avg_vnd": { "avg": { "field": "totalVnd" } }
          }
        }
      }
    }
  }
}
~~~

`tenantId`, `status`, and `shopId` must be mapped for **exact term/bucket matching** (typically `keyword` or equivalent). If mapped as analyzed `text`, term queries and aggregations behave unexpectedly.

Each bucket's `doc_count` counts **matching documents**, which equals order count only if the index guarantees **one current document per order**. If the index keeps duplicates or multiple historical versions of an order, adjust the counting logic.

### 11.2. Distributed aggregations carry cost and approximation error

In distributed clusters, `terms` aggregations gather candidate buckets from each shard and merge them. With **high cardinality**, `size`, `shard_size`, and ordering affect accuracy and completeness of returned buckets.

To **paginate through all shops** instead of just top buckets, use **composite aggregations** keyed by group keys rather than cranking `terms.size` arbitrarily high.

**Cardinality** metrics for unique counts often use approximation algorithms depending on engine and precision settings. Floating-point `sum` metrics can also introduce rounding error. Know explicitly which numbers are **exact** and which are **approximate** in your setup.

### 11.3. Calendar days and time zones

`date_histogram` with `calendar_interval: day` and `time_zone` buckets by calendar days in that zone. For multi-country data, specify whether reports show:

- Platform-wide UTC days.
- Tenant/store local days.
- A user-selected fixed display timezone.

A UTC aggregation cannot simply be labeled "store daily sales" if stores operate in other time zones.

### 11.4. Search indexes are projections, not automatic sources of truth

If an order changes status while the indexing pipeline lags, search aggregations reflect stale state. For financial/auditable reports:

- Identify the authoritative source data.
- Measure **indexing lag**.
- Use reconciliation or an analytical store with snapshot guarantees.
- Check whether the search index has missing, duplicate, or undeleted documents.

**Search takeaway:** rich aggregation tools for buckets, time histograms, and multi-filters, provided you account for **distributed merging, approximations, and index lag**.

## 12. Comparing expressiveness across engines

| Engine / model | Direct aggregation/grouping | Strengths | Limits and caveats to remember |
| --- | --- | --- | --- |
| **MongoDB document** | `$match/$group/$sum/$avg` pipeline and more stages | Flexible field queries, multi-dimensional grouping | Memory, scans, disk spill, joins, shard merges |
| **Cassandra wide-column** | CQL aggregates; primary-key-bound `GROUP BY` | Fast reads by partition/clustering keys | Not arbitrary GROUP BY/OLAP; count/sum may scan many rows |
| **DynamoDB key–value/document** | No arbitrary `GROUP BY` in Query/Scan | Key-based Get/Query, GSIs, summary items | Query returns items, COUNT paginates/bills reads; aggregate manually |
| **Redis core** | Counters, Hashes, Sets, Sorted Sets, Streams | Very fast precomputed aggregates | No arbitrary field grouping; handle retries/idempotency |
| **Neo4j graph** | Cypher aggregates over `MATCH` patterns | Relationship-based aggregation | Path expansion multiplies rows; `DISTINCT` and depth caps vital |
| **Elasticsearch/OpenSearch** | Bucket and metric aggregations | Rich search/filter/time grouping | Shard merging, bucket limits, approximate cardinality/terms, index lag |
| **OLAP/columnar engine** | Rich SQL aggregates/grouping/windows per product | Built for high-volume analytical dashboards | Extra pipeline, ingest lag, source sync, cost |

**Do not treat this table as a promise that every version shares identical syntax.** Check exact engine versions, drivers, modules, index types, and deployment configs. What matters is understanding each engine's **capability family** and **real access-path cost**.

## 13. When do you need precomputed summary tables?

Suppose a tenant has **20 million orders**. A dashboard displays the last 30 days across 200 stores and refreshes constantly.

If every request does:

~~~text
Scan millions of orders
-> filter status
-> group into 200 × 30 buckets
-> return a few thousand rows
~~~

the output is tiny yet the input scan is huge. A **store/day read model** slashes read cost by shifting work to source-mutation time.

### 13.1. Summary model

~~~text
shop_paid_daily_summary

Key: (tenantId, shopId, dayUtc)
Fields:
  paidOrderCount
  paidOrderTotalVnd
  lastProjectedVersionOrCheckpoint
  updatedAt
~~~

Example:

~~~json
{
  "tenantId": "merchant-a",
  "shopId": "shop-12",
  "dayUtc": "2026-11-14",
  "paidOrderCount": 2,
  "paidOrderTotalVnd": 350000,
  "lastReconciledAt": "2026-11-14T14:00:00Z"
}
~~~

This is a **stateful snapshot aggregate** matching "orders currently PAID." It is a mutable projection reflecting source changes, not immutable financial ledger evidence.

### 13.2. Change-driven aggregation pipeline

~~~mermaid
flowchart LR
    A["Order service"] --> B["Authoritative Order store"]
    B --> C["CDC / Outbox / Change stream"]
    C --> D["Projector by orderId"]
    D --> E["Compute old and new contribution"]
    E --> F["Update shop/day summary"]
    F --> G["Dashboard reads a few keys"]
    D --> H["Projection progress / dedup ledger"]
~~~

An event can carry:

~~~json
{
  "eventId": "O101-v4",
  "tenantId": "merchant-a",
  "orderId": "O101",
  "sourceVersion": 4,
  "before": {
    "shopId": "shop-12",
    "createdAt": "2026-11-14T08:10:00Z",
    "status": "PAID",
    "totalVnd": 120000
  },
  "after": {
    "shopId": "shop-12",
    "createdAt": "2026-11-14T08:10:00Z",
    "status": "SHIPPED",
    "totalVnd": 120000
  }
}
~~~

For Q1, this event **decrements count by 1 and subtracts 120,000** in group `(merchant-a, shop-12, 2026-11-14)`.

### 13.3. Order contribution function

Define:

\[
c(o) =
\begin{cases}
(1,\ \operatorname{totalVnd}(o)), & \text{if } o.status=\mathrm{PAID}\\
(0,\ 0), & \text{otherwise}
\end{cases}
\]

For a state transition `old -> new`:

\[
\Delta = c(new) - c(old)
\]

Per group key:

- If `old` and `new` share the same store/day, apply the delta directly.
- If `shopId` or day bucket changes, **subtract contribution from the old group and add to the new group**.
- When an Order is deleted per policy, subtract its existing contribution before dropping projection state.

Examples:

| Change | Old group count delta | Old group total delta | New group delta |
| --- | ---: | ---: | --- |
| CREATED → PAID, 120,000 | 0 | 0 | +1, +120,000 |
| PAID → SHIPPED, 120,000 | -1 | -120,000 | No contribution |
| PAID 120,000 → PAID 130,000 | 0 | +10,000 (same group) | Same group |
| PAID moved shop-12 → shop-21 | -1 | -120,000 | +1, +120,000 |

In the first row, "old group" had **no PAID contribution**; its delta is 0 and the new group receives the contribution. In code, compute before and after group keys separately to avoid adding/subtracting against the wrong bucket.

### 13.4. Why not store only AVG?

If day 1 has 1 order of 500,000 and day 2 has 9 orders of 100,000, the true two-day average is:

\[
\frac{1\times500000 + 9\times100000}{1+9} = 140000
\]

Whereas taking the simple average of **two daily averages**:

\[
\frac{500000 + 100000}{2} = 300000
\]

is wrong. Read models must store **SUM and COUNT**, then compute weighted AVG when combining groups.

### 13.5. What is needed for accurate summaries?

An event-updated summary **is not automatically accurate** when:

- Events arrive more than once.
- Events arrive out of order.
- Source write and summary update are not atomic.
- An event is dropped.
- A backfill overwrites newer state with older state.
- Hot summary keys cause update failures or timeouts.
- Statuses or KPI definitions evolve before the projector upgrades.

Therefore, summary designs must include **idempotency, versioning, checkpointing, replay, and reconciliation**.

## 14. Why at-least-once delivery corrupts SUM

Suppose Order O101 transitions `CREATED -> PAID` with `totalVnd = 120000`.

The projector receives the same event twice:

~~~text
Delivery 1:
  count += 1
  total += 120000

Delivery 2:
  count += 1
  total += 120000
~~~

The summary wrongly shows 2 orders and 240,000, while the source holds only 1 order of 120,000.

### 14.1. Deduplication by ID/version

A projector can store:

~~~text
ProjectionProgress[(tenantId, orderId)] = {
    lastAppliedVersion: 3,
    lastAppliedGroupKey: (shop-12, 2026-11-14),
    lastAppliedContribution: (count=1, total=120000)
}
~~~

When v3 arrives again, it is ignored. When v4 arrives, it computes **the delta from the previously projected state** to the new state if v4 is valid.

**However**, storing `lastAppliedVersion` in one place is insufficient if updating the summary and the progress ledger are separate non-transactional writes. A crash after bumping totals but before saving progress causes retries to double-count.

### 14.2. Transactions or recoverable algorithms

Depending on the engine, options include:

1. Use a **conditional transaction** spanning progress ledger and summary updates when supported within transaction bounds.
2. Store versioned **per-order contributions** and recompute group totals over well-bounded partitions/batches.
3. Route events partitioned by `orderId` to apply each entity sequentially with durable progress tracking.
4. Keep summaries eventual-consistent backed by periodic **reconciliation jobs** from the authoritative source.

Never label a system "exactly once" simply because a consumer saw each event once in a happy-path test; correctness depends on **the entire chain of event read, summary write, checkpoint write, and crash recovery**.

### 14.3. Out-of-order events

~~~text
v3: O101 -> PAID
v4: O101 -> SHIPPED

Projector processes v4 first, then receives v3.
~~~

If applying `status` per event without version checks, v3 can re-add PAID contribution after v4 already removed it. Enforce version gating or read current source state, tracking **the highest applied version even when current contribution is 0**.

### 14.4. Backfill and live updates

A brand-new summary table must ingest **existing historical data** without missing updates occurring during the build:

~~~text
1. Start capturing changes from a durable checkpoint W.
2. Backfill source data using a snapshot or clear version rules.
3. Build initial contributions/summaries from base data.
4. Replay post-W changes with version gating.
5. Reconcile against the source at a defined point.
6. Enable the read model once freshness and accuracy targets pass.
~~~

If the engine lacks snapshots tied to CDC positions, design **reconciliation and stale-overwrite guards** so backfill never overwrites newer updates. No single "scan once and call it done" script guarantees accuracy on live-writing systems.

## 15. Another option: aggregating from immutable events

Q1 deliberately counts **Order's current status**. For **cash-flow** reporting, a more reliable model differs.

For instance, a payment ledger emits immutable events:

~~~text
PAYMENT_CAPTURED:
  paymentId, orderId, capturedAt, amountVnd

PAYMENT_REFUNDED:
  refundId, paymentId, refundedAt, amountVnd
~~~

If the KPI is **daily captured amount**, group by `capturedAt` and sum `amountVnd` across valid capture events. For **net cash flow**, define how refunds, recognition timestamps, taxes/fees, and adjustments are modeled.

Key distinctions:

| KPI | Source data | Grouped by which timestamp? |
| --- | --- | --- |
| Orders **currently PAID** | Current Order status | `Order.createdAt` if Q1 defines it so |
| Orders **transitioned to PAID today** | Verified state-transition history | `paidAt` or transition timestamp |
| Total **captured today** | Confirmed payment/ledger | `capturedAt` |
| Total **refunded today** | Refund events/ledger | `refundedAt` |
| Products **currently active** | Current catalog | Read-time "as of" snapshot |

Different questions can all use `SUM` and `COUNT` yet **must never swap each other's data source or timestamp key**.

## 16. Approximate metrics: distinct, percentiles, and top-k

Not every aggregate is simple integer addition.

### 16.1. `COUNT(DISTINCT)` can be expensive

Suppose you need "unique customers visiting a store this month." For exact results, the system must track **the set of customer IDs** or use an equivalent exact algorithm. At scale, storing all unique IDs inside an accumulator consumes heavy RAM.

When estimates are acceptable, **HyperLogLog** or similar cardinality sketches can be used where supported. In exchange, document:

- Expected error bounds.
- How sketches merge across buckets.
- Whether deletions/adjustments are supported when data mutates.
- Whether financial/auditable reports accept approximate figures.

Never label an approximate metric as "exact customer count."

### 16.2. Percentiles and histograms

"p95 delivery time" cannot be computed from total time and order count alone. You need raw distribution observations or **approximate summaries** like histograms or t-digests.

Example:

~~~text
Day A: 100 orders delivered in 1 hour.
Day B: 1 order delivered in 20 hours.
~~~

An average produces one number, while p95, maximum, and tail distribution tell a very different story.

### 16.3. Top-k by group total

To find the 10 stores with the largest `paidOrderTotalVnd`:

~~~text
1. Compute totals for all qualifying store groups.
2. Sort groups by total descending.
3. Take the top 10 groups.
~~~

Putting `LIMIT 10` on **input orders before GROUP** yields wrong totals. `LIMIT 10` after grouping shrinks returned groups **without automatically shrinking the work needed to determine the true top 10**.

In distributed systems, top-k by sum may require merging partial aggregates across shards rather than simply taking each shard's local top 10.

## 17. Paginating grouped results

If a query yields 10,000 groups, an API may return 100 groups per page. Yet paginating aggregates differs from key-based document pagination.

### 17.1. Offset pagination

Some engines run:

~~~text
GROUP data
-> SORT results
-> SKIP 1000
-> LIMIT 100
~~~

They may **compute and sort many or all groups** before skipping the first 1,000 groups. High offsets do not make aggregation cheap.

### 17.2. Cursor by group key

When group keys have a stable order, cursors can carry:

~~~json
{
  "lastDayUtc": "2026-11-14",
  "lastShopId": "shop-21",
  "snapshotId": "aggregation-snapshot-42"
}
~~~

When computed **over a snapshot or fixed summary**, cursor `(dayUtc, shopId)` resumes cleanly. If totals update while paging, group order or numbers can shift; document **cross-page consistency**.

Search engines offer **composite aggregations** to paginate buckets by key. With summary read models keyed by day/store, use native DB paging and merge by key.

### 17.3. Paginating top groups by aggregate value

When sorting by `SUM(totalVnd) DESC`, group totals can change continuously. A cursor holding only `shopId` cannot anchor ranking position reliably. Options:

- Pin a report snapshot/timestamp.
- Materialize precomputed leaderboard results.
- Accept live churn and disclose potential duplicate/skipped groups.

No "perfect" cursor exists for a continuously mutating leaderboard without an explicit consistency contract.

## 18. Using Python to verify grouping semantics

A pure Python reference clarifies **Q1's exact result** before porting to each engine. It is not a performance benchmark or database driver replacement.

~~~python
from collections import defaultdict
from datetime import datetime, timezone

orders = [
    ("O101", "shop-12", "2026-11-14T08:10:00+00:00", "PAID", 120000),
    ("O102", "shop-12", "2026-11-14T09:10:00+00:00", "PAID", 230000),
    ("O103", "shop-12", "2026-11-14T11:00:00+00:00", "CREATED", 50000),
    ("O201", "shop-21", "2026-11-14T08:30:00+00:00", "PAID", 310000),
    ("O202", "shop-21", "2026-11-14T12:45:00+00:00", "REFUNDED", 90000),
    ("O104", "shop-12", "2026-11-15T01:00:00+00:00", "PAID", 150000),
]

from_time = datetime(2026, 11, 14, tzinfo=timezone.utc)
to_time = datetime(2026, 11, 16, tzinfo=timezone.utc)

# Group accumulator: [count, total].
groups = defaultdict(lambda: [0, 0])

for order_id, shop_id, iso_time, status, total_vnd in orders:
    created_at = datetime.fromisoformat(iso_time)
    if status != "PAID":
        continue
    if not (from_time <= created_at < to_time):
        continue

    day_utc = created_at.astimezone(timezone.utc).date().isoformat()
    count_and_sum = groups[(day_utc, shop_id)]
    count_and_sum[0] += 1
    count_and_sum[1] += total_vnd

for (day, shop), (count, total) in sorted(groups.items()):
    avg = total / count if count else None
    print(day, shop, count, total, avg)
~~~

Output:

~~~text
2026-11-14 shop-12 2 350000 175000.0
2026-11-14 shop-21 1 310000 310000.0
2026-11-15 shop-12 1 150000 150000.0
~~~

Division here uses Python `float` solely to illustrate averages. In real fractional-currency reports, use `Decimal` or integer rounding rules to avoid precision drift.

### 18.1. Why is this a valuable verification step?

If MongoDB, a DynamoDB read model, and a search index disagree on the same six orders, check:

1. Are they reading the exact same snapshot point?
2. Is `status=PAID` applied before or after aggregation?
3. Do day boundaries and time zones match?
4. Are duplicate documents or stale events lingering in an index?
5. Are any `totalVnd` values missing or wrongly typed?
6. Does the average divide by the matching count?

Never jump to "engine A sums wrong" before aligning data sources and query semantics.

## 19. Optimizing for workload, not just syntax

When designing a NoSQL aggregation solution, write an explicit **query contract**:

~~~yaml
queryName: paidOrdersByShopAndDay
sourceOfTruth: Orders
tenantScope: authenticatedTenant
filters:
  status: PAID
  createdAt:
    fromInclusive: "2026-11-14T00:00:00Z"
    toExclusive: "2026-11-16T00:00:00Z"
groupBy:
  - UTC_DATE(createdAt)
  - shopId
metrics:
  - paidOrderCount
  - paidOrderTotalVnd
  - avgPaidOrderVnd
consistency: "snapshot or explicitly bounded projection staleness"
requiredSort:
  - dayUtc ASC
  - shopId ASC
~~~

This YAML documents business requirements, not mandatory config for a specific NoSQL store. For multiple metric variants, document explicitly:

- Counting **orders** or **line items**?
- Counting current state or **state transition events**?
- Grouping by **UTC day**, tenant day, or store day?
- Can late-arriving data alter past buckets?
- Are deleted/canceled/refunded records included?
- Does the report need **point-in-time snapshot accuracy** or accept projection lag?
- Are **approximate** figures permitted?

### 19.1. Sizing the input dataset

Example for one tenant:

~~~text
100 stores
5,000 orders/day/store
30 days

Total orders examined if unnarrowed = 15,000,000
Expected max store/day groups = 3,000
~~~

A query returning **3,000 groups** may have to read **15 million orders**. If a dashboard refreshes every minute, evaluate carefully whether query-time aggregation on the primary DB is viable.

### 19.2. Estimating read and write amplification

With summaries:

~~~text
Each Order created/updated:
  + write authoritative source
  + write event or change log
  + update one or more summaries

Each dashboard read:
  + read a few hundred/thousand small summaries
  - avoid scanning millions of orders
~~~

Across many grouping dimensions, summary tables multiply quickly. If every report spawns a new table, **write amplification, sync overhead, and bug recovery** can outweigh read savings.

### 19.3. When should you choose OLAP over many read models?

If the product keeps adding grouping dimensions such as:

~~~text
shop, region, paymentMethod, category,
day, week, hour, customerSegment, channel, campaign...
~~~

and users combine them arbitrarily, a **columnar/OLAP analytics engine** often fits better than maintaining hundreds of summary tables in OLTP NoSQL.

You must accept a data pipeline, bounded ingest latency, and source reconciliation. Never force a primary key-value store to answer arbitrary ad-hoc analytical queries across all data.

## 20. Proper observability and benchmarking

An aggregation benchmark must measure both **metric correctness and execution cost**.

| Dimension | Metrics / questions |
| --- | --- |
| Correctness | Do group counts, counts, sums, and averages match authoritative data? |
| Snapshot | Were metrics computed over a consistent logical state? |
| Latency | p50/p95/p99 for small vs large tenants |
| Input work | Items/documents/rows/index keys examined |
| Resources | CPU, RAM, disk spill, I/O, cross-shard network |
| Cardinality | Group count and distinct-key count |
| Throughput | Queries/sec at expected concurrency |
| Projection freshness | Lag from source event to summary update |
| Write amplification | How many indexes/summaries one Order mutation touches |
| Reconciliation | Missing/extra/double-count discrepancy rate |
| Recovery | Rebuild/backfill duration after failures |
| Cost | Secondary storage, backups, compaction, operations |

### 20.1. Test diverse data distributions

Do not test only a tenant where every store has equal volume. Include at least:

- Very large and very small tenants.
- One store holding 60–90% of orders (*skew*).
- High-cardinality groupings.
- Orders updating statuses continuously.
- Duplicate and late-arriving events.
- Missing or malformed optional fields.
- Single-day, 30-day, and multi-month windows.
- Concurrent queries from multiple dashboards.

Aggregation bugs usually surface in **edge cases** like status changes mid-read, not in a static six-row dataset.

### 20.2. Measure where work actually happens

For example:

~~~text
End-to-end latency =
  API/auth + network + database query
  + merge/aggregation + serialization + cache
~~~

A single DynamoDB `Query` latency or one MongoDB stage does not represent full dashboard response time. If a group KPI requires 12 network round trips across 12 partitions, measure **the entire end-to-end path**.

### 20.3. Verify execution plans

- MongoDB: use `explain`/pipeline stats to confirm index usage and grouping resources.
- Cassandra: inspect tracing, partition counts, rows/tombstones read, and query latency; never treat `COUNT` as O(1).
- DynamoDB: track consumed capacity, pagination loops, items read vs returned, GSIs, and hot keys.
- Redis: verify single-key commands vs multi-key scans, script duration, and contention.
- Neo4j: use `EXPLAIN`/`PROFILE` to check expansion cardinality.
- Search: track query profiles, shard load, bucket counts, merge cost, and indexing lag.

Specific tools vary by version and configuration; the goal is **verifying with metrics**, not eyeballing query syntax.

## 21. Common mistakes

| Mistake | Why it is wrong | Better approach |
| --- | --- | --- |
| Assuming every NoSQL has identical SQL `GROUP BY` | Grouping differs sharply across MongoDB, CQL, DynamoDB, Redis | Pick engine-appropriate mechanisms |
| Thinking Cassandra `COUNT(*)` is a free counter | May scan many rows/tombstones | Measure cost or maintain summaries |
| Using DynamoDB `Query Select=COUNT` and skipping pagination | Counts only one request window while billing reads | Paginate fully or pre-aggregate |
| Putting `LIMIT 20` before `GROUP` for speed | Totals miss data | Filter properly then group; limit grouped output |
| Averaging daily AVGs to get a monthly AVG | Ignores daily order weights | Sum totals and counts, then divide |
| Counting orders after joining 3 line items via `COUNT(*)` | Multiplies rows by lines/paths | Count entities by ID or `DISTINCT` |
| Calling `status=PAID` recognized revenue | Current state differs from payment ledger | Align KPI definition and source |
| Mixing UTC days and local days | Buckets orders into wrong days | Define timezone and boundaries clearly |
| Using uncontrolled floats for money | Rounding/summation drift | Decimal/fixed-point or integer minor units |
| Adding a GSI expecting automatic `SUM` | GSI is an access path, not a summary | Aggregate in app or maintain summary items |
| Incrementing counters on event retries | Double-counting | Idempotency/versioning and atomic progress |
| Projector adds on PAID without subtracting on SHIPPED | Current-status summary inflates | Compute deltas from before/after |
| Ignoring late-arriving events | Past day numbers drift inaccurately | Event-time policies, versioning, reconciliation |
| Using small `terms` size and calling it "all groups" | Returns only top shard buckets | Use composite/bucket pagination when completeness is needed |
| Labeling approximate cardinality as exact | Estimation error exists | Disclose error bounds and choose exact counting when required |
| Treating cache/search as financial truth | Projections lag or miss/duplicate records | Use authoritative sources and reconcile |
| Trusting a 6-document benchmark | Ignores scale, skew, and concurrency | Test realistic workloads and data |

## 22. Practice exercises

### Exercise 1 — Hand-calculating Q1

From the six Orders in Section 2:

1. List which Orders pass the filters.
2. Compute `paidOrderCount`, `paidOrderTotalVnd`, and average for `shop-12` on Nov 14.
3. Explain why `O103` and `O202` are excluded.
4. If `O101` transitions to `SHIPPED`, how does Q1 change?

### Exercise 2 — Writing a MongoDB pipeline

For Q1:

1. Write `$match` for tenant, status, and date window.
2. `$group` by `shopId` and UTC day.
3. Compute `count`, `sum`, and `avg`.
4. Add a post-group filter `paidOrderCount >= 2`.
5. Switch the report to `Asia/Ho_Chi_Minh` local days and explain how filter boundaries must change.

### Exercise 3 — Query-driven CQL design

A Cassandra platform needs Q1 per store per day.

- Propose partition/clustering keys.
- Explain what happens when an order moves `PAID -> SHIPPED`.
- Why is `COUNT(*)` on a partition not O(1)?
- When are summary tables and event pipelines needed?
- Analyze tombstone cost under frequent status transitions.

### Exercise 4 — DynamoDB and pagination

A DynamoDB partition holds 50,000 Orders; an API needs to count PAID items. One `Query` call reads only a partial slice.

1. Explain the role of `LastEvaluatedKey`.
2. Why is `FilterExpression` not equivalent to a status index?
3. Compare paginating through all items vs maintaining summary items.
4. Design how to prevent double-counting when a consumer receives duplicate events.

### Exercise 5 — Redis counters and retries

A service runs:

~~~text
HINCRBY summary:shop-12:2026-11-14 count 1
HINCRBY summary:shop-12:2026-11-14 total 120000
~~~

Suppose the worker crashes between the two commands and retries both.

- Identify at least two kinds of error that can occur.
- Propose updating the hash atomically with a script/transaction.
- Explain why atomic updates inside Redis still do not synchronize automatically with the source DB.
- Describe the progress ledger and reconciliation needed.

### Exercise 6 — Graph DISTINCT

An Order has 4 relationships to OrderItem nodes and connects to a Customer. Write a Cypher query counting **unique orders** per Customer without counting 4 orders. If the same Customer has multiple paths to an Order due to a modeling anomaly, what should be fixed in the query or schema constraints?

### Exercise 7 — Search aggregation

An index has 20,000 stores, yet `terms.size = 100`.

- Does the result represent all stores?
- How do top buckets differ from paginating every bucket?
- When is `composite` aggregation appropriate?
- Why must indexing lag be monitored if numbers appear on a dashboard?

### Exercise 8 — Delta-based summary updates

Order O101 goes through versions:

~~~text
v1: CREATED, totalVnd=120000
v2: PAID, totalVnd=120000
v3: PAID, totalVnd=130000
v4: SHIPPED, totalVnd=130000
~~~

Write the Q1 `(count, total)` delta at each transition, then explain:

1. Final contribution of O101.
2. How to handle v2 arriving again after v4.
3. How to avoid losing or double-applying deltas if a worker crashes between updating the summary and saving the checkpoint.

### Exercise 9 — Revenue KPI vs status KPI

An Order captures 1,000,000 VND on Nov 14, moves to SHIPPED on Nov 15, and refunds 300,000 VND on Nov 16.

Identify which metrics can be computed from:

- `Order.status` snapshot.
- `PAYMENT_CAPTURED` history.
- `PAYMENT_REFUNDED` history.

Propose clear KPI names so nobody confuses `SUM(totalVnd) WHERE status=PAID` with net revenue.

### Exercise 10 — Architecture choice by scale

Scenario:

~~~text
200 stores
10,000 orders/day/store
90 days of data
Dashboard refreshed every 5 seconds by many users
Maximum acceptable summary lag: 10 seconds
~~~

Tasks:

1. Estimate Order volume over 90 days.
2. Compute maximum store/day groups.
3. Compare scanning all Orders per read vs pre-updated summaries.
4. Choose ingest/replay and idempotency mechanisms.
5. Propose metrics to verify freshness and accuracy.

## 23. Decision workflow for new aggregation requirements

~~~mermaid
flowchart TD
    A["New aggregate/group request"] --> B["Define KPI + source + timezone"]
    B --> C["Specify filters, group keys, metrics, freshness"]
    C --> D{"Does engine express it well directly?"}
    D -->|Yes| E["Test query and EXPLAIN/PROFILE"]
    D -->|No| F["Choose materialized summary / OLAP"]
    E --> G{"Meets SLA at real load?"}
    G -->|Yes| H["Use query-time aggregation"]
    G -->|No| F
    F --> I["Design updates, retries, versioning, backfill"]
    I --> J["Reconcile metrics and roll out"]
    H --> K["Monitor correctness + latency"]
    J --> K
~~~

Practical workflow:

1. **Define the exact KPI:** "count currently PAID orders" or "total captured money," "UTC day" or "store local day."
2. **Define the valid dataset:** tenant, access permissions, statuses, time window, snapshot expectations.
3. **Choose group keys and aggregate types:** count, sum, average, distinct, percentile, top-k.
4. **Check engine capabilities:** direct grouping, index alignment, multi-partition/shard needs, API limits.
5. **Measure directly on representative data:** scanned inputs, group counts, p95/p99, CPU, RAM, and I/O.
6. **Precompute when justified:** define authoritative source, versioning, idempotency, state transitions, and rebuilds.
7. **Reconcile and track freshness:** verify accuracy, lag bounds, and replay safety.
8. **Document the definition:** metric name, filters, time semantics, precision, permissions, edge cases, and any approximation.

## Conclusion

**NoSQL aggregation queries share no universal language or execution model.** MongoDB offers flexible `$group` pipelines; Cassandra provides primary-key-constrained aggregates and grouping; DynamoDB focuses on key-based Get/Query and generally needs summary items for grouping; Redis excels at pre-modeled counters/structures; Neo4j aggregates over matched relationship patterns; search engines offer bucket aggregations subject to sharding and approximation trade-offs.

Core principles to keep:

- **Business accuracy first, syntax second:** verify counting units, data sources, states, timestamps, and time zones before writing `COUNT/SUM/GROUP`.
- **Small output does not imply cheap execution:** one group can summarize millions of source records.
- **Indexes narrow scans; they do not materialize sums:** Query/GSI and `COUNT` often still scan and aggregate items.
- **Pre-aggregation trades read cost for write and sync complexity:** handle state-transition deltas, duplicate/out-of-order events, backfills, and reconciliation.
- **Never average averages without weights:** store `sum` and `count` to combine groups accurately.
- **Know which outputs are approximate:** distinct counts, top buckets, and distributed metrics can carry engine-specific error.
- **Measure and verify on realistic data:** query plans, rows examined, QPS, p95/p99, projection lag, and consistency against the authoritative source.

A solid NoSQL aggregation solution **captures the exact business question, picks an access path suited to the engine, and maintains accurate numbers within the freshness and cost bounds the product can commit to**.
