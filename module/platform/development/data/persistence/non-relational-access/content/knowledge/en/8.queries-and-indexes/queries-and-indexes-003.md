# Secondary Indexes, Compound Indexes, and Query Pattern Support

## Learning Objectives

After this lesson, you will be able to:

- Distinguish primary access keys, **secondary indexes**, **compound/composite indexes**, and purpose-built read models.
- Translate a business requirement into a **concrete query pattern**: which fields are filtered, how results are sorted, what result limits apply, and what freshness is required.
- Design and verify appropriate indexes on **MongoDB, Redis, Cassandra, and Neo4j**, recognizing the distinct limitations of document, key-value, wide-column, and graph models.
- Explain field ordering in compound indexes, range filter costs, selectivity, partitioning, and relationship traversal queries.
- Use execution plan explain tools, empirical measurements, and Java query contracts to decide when to add, remove, or modify indexes.

## 1. Start from the Question to Answer

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications read and write with MongoDB, Redis, Cassandra, and Neo4j. Each system has a different storage architecture, yet the question to solve is the same: **for a specific query pattern, does the system have a path to reach the exact data without inspecting too many unrelated records?**

Consider a multi-tenant order management application:

~~~json
{
  "id": "o-101",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0101",
  "customerId": "c-21",
  "status": "PAID",
  "createdAt": "2026-11-29T08:30:00Z",
  "totalAmount": 780000,
  "tags": ["fragile", "priority"]
}
~~~

Business requirements typically ask different questions:

| Query Code | Query Pattern | Required Result | Access Path Hint |
| --- | --- | --- | --- |
| Q1 | Fetch an order by `tenantId + id` | One order or none | ID/primary key |
| Q2 | Find an order by `tenantId + orderNo` | One order or data conflict | Unique index on business key |
| Q3 | List `PAID` orders of a tenant, newest first, take 20 | Ordered, paginated list | Compound index for filter + sort |
| Q4 | Orders of a customer within 30 days | Time-bounded list | Compound index or dedicated read table |
| Q5 | Find orders tagged `priority` filtered by tenant | List | Multivalue index or search structure |
| Q6 | Search error codes/keywords in order notes | Ranked documents | Full-text search index |
| Q7 | Find orders related to a shipping route | Set of nodes/relationships | Graph traversal from indexed node |

An index tailored for Q1 does not necessarily help Q3 or Q6. **“Having an index” does not equal “the query will be fast”**. Queries also depend on data size, value distribution, predicate selectivity, sort order, number of returned records, and network overhead.

### 1.1. A Query Pattern Must Record Full Conditions

Before creating an index, document each read path with this profile:

~~~text
Operation: orders.list_paid_by_tenant
Input: tenantId, status=PAID, cursor, limit<=20
Filter: tenantId = ?, status = ?
Order: createdAt DESC, id ASC
Projection: id, orderNo, createdAt, totalAmount
Expected volume: orders per tenant, PAID record count
SLA: target p95 under production load
Consistency: must newly written orders appear immediately or is lag acceptable?
Authorization: tenant sourced from security context
~~~

This information drives how indexes and data models are organized. Without **ordering** criteria, a design may filter records yet still sort many records in memory. Without **partitioning**, a huge tenant can overload the read path. Without **freshness**, the application might rely on a stale projection for critical business state checks.

## 2. Four Concepts Not to Confuse

### 2.1. Primary Access Key

The primary key or default access structure lets the system locate data in the way the engine is optimized for:

- MongoDB has a unique index on `_id` in every collection.
- Redis looks up directly by a **key**; this is the foundational access path of the key-value model.
- Cassandra distributes data by **partition key** and orders rows within a partition by **clustering columns**.
- Neo4j uses labels, properties, and relationships; applications should use a stable identifier property with an appropriate constraint/index to locate starting nodes.

A **business key** (`orderNo`) is not automatically the physical key (`_id`, partition key, or Redis key). They may require a mapping step.

### 2.2. Secondary Index

A **secondary index** provides an additional access path on an attribute other than the primary access path. For example, MongoDB has an index on `customerId`; Neo4j has a range index on `Customer.email`; Redis can maintain a set mapping categories to IDs or use a Search index when search capabilities are enabled.

Secondary indexes usually speed up matching queries, at a cost: extra storage, index memory/cache, write-time update work, and sometimes resynchronization cost. In Cassandra, a “secondary index” carries unique limitations due to partition-based data distribution; do not reason about it like MongoDB solely because of the shared name.

### 2.3. Compound Index

A **compound index** spans multiple fields, for example:

~~~text
(tenantId, status, createdAt DESC, id ASC)
~~~

An effective compound design typically places **equality-comparison** fields used together at the front, followed by **sort/range** fields matching the query pattern. However, this rule must be verified per engine; key ordering in a MongoDB B-tree, Cassandra partition/clustering, and Neo4j composite range indexes have different semantics.

### 2.4. Dedicated Read Models or Specialized Indexes

Not every question is well served by a secondary index. For example:

- Redis can use a **sorted set** to maintain a time-ordered feed, because core Redis does not automatically index every field inside a JSON string.
- Cassandra may need an **`orders_by_customer_day` table** alongside `orders_by_id` to look up by customer/day without scanning whole partitions.
- MongoDB or a dedicated search engine may need a **text index** or search index when the query is free-text search.
- Neo4j typically excels when **starting at a quickly located node** and traversing relationships, rather than adding a property index for every traversal step.

~~~mermaid
flowchart TD
    Business[Business query] --> Shape[Filter, sort, limit, consistency]
    Shape --> Choose{Viable access path?}
    Choose -->|Primary key| Primary[Primary key / partition lookup]
    Choose -->|Indexed attribute| Secondary[Secondary / compound index]
    Choose -->|Different query pattern| Projection[Read model / search index]
    Primary --> Measure[Measure plan and latency]
    Secondary --> Measure
    Projection --> Measure
~~~

## 3. Selectivity and Field Order in Compound Indexes

### 3.1. Equality, Range, and Sort

For a B-tree compound index, three common condition types are:

1. **Equality:** `tenantId = 'shop-a'`, `status = 'PAID'`.
2. **Range:** `createdAt >= from`, `amount BETWEEN min AND max`.
3. **Sort:** `ORDER BY createdAt DESC, id ASC`.

Suppose MongoDB has the index:

~~~text
(tenantId ASC, status ASC, createdAt DESC, _id ASC)
~~~

Query **Q3** filters `tenantId` and `status` by exact values and sorts by `createdAt DESC, _id ASC`. This is a strong candidate because the engine can seek directly to that key range and read in the desired order, avoiding a large sort.

Conversely, a query with only `status = 'PAID'` that omits the leading `tenantId` field usually struggles to leverage that index efficiently. MongoDB may pick another plan depending on version and statistics, so **never design a system assuming one compound index serves every subset of fields**.

A query on `tenantId` alone can use the **leftmost prefix** of the index, though if a tenant has millions of orders, scanning many keys remains expensive.

### 3.2. Selectivity Is Relative to Data

Suppose 99% of orders have `status = 'PAID'`: an index solely on `status` may barely narrow results. When partitioned by tenant and sorted newest-first, a compound index `(tenantId, status, createdAt)` can fit better.

Conversely, a condition with a very rare value like `riskFlag = 'CRITICAL'` can benefit from a single index or partial index if queried frequently. Decisions rely on more than **distinct value count**; you must also inspect data skew, query ratio, returned record count, sorting, and index maintenance cost.

An index containing only the needed records can make queries fast yet still consume substantial memory under very high write rates. Thus you must balance **read speed** and **write cost**.

### 3.3. Indexes Do Not Replace Pagination Limits

Even with an indexed query, returning 500,000 records over the network takes time. Always enforce `LIMIT` and paginate when needed. When data mutates continuously, **keyset/cursor pagination** over a stable ordering is usually preferable to deep offsets.

With ordering `createdAt DESC, id ASC`, the cursor must store **both values** to avoid skipping or duplicating records created at the exact same timestamp.

## 4. MongoDB: Compound Indexes Tailored to Query Patterns

### 4.1. A Design for the Order List

Assume collection `orders` uses `_id` as a unique ID, stores `createdAt` as BSON Date, and includes tenant in every document:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: 1 },
  { name: "tenant_status_created_id" }
);
~~~

Query Q3:

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  { _id: 1, orderNo: 1, createdAt: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

This index structurally aligns with both equality filters and the sort order. However, the projection includes `orderNo` and `totalAmount`, which are **not in the index**, so a document fetch is normally still required. That does not mean the query is poor; a **covered query** only pays off when skipping document fetches saves enough to outweigh the larger index size.

Looking up by business code requires the invariant “order number unique per tenant”, so design a separate index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { name: "uniq_tenant_order_no", unique: true }
);
~~~

When creating a unique index, existing data must not contain records violating the key scope. For fields that may be missing/null or soft-deleted, carefully specify uniqueness rules, `partialFilterExpression`, and collation if applicable; do not add `unique: true` without deciding how absent data behaves.

### 4.2. Keyset Pagination in Exact Order

Suppose the previous page ended at `2026-11-29T08:00:00Z` and `_id = "o-101"`. To fetch the next page under `createdAt DESC, _id ASC`:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T08:00:00Z") } },
    {
      createdAt: ISODate("2026-11-29T08:00:00Z"),
      _id: { $gt: "o-101" }
    }
  ]
}).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

The pagination predicate expresses lexicographical comparison on `(createdAt DESC, _id ASC)`. The cursor must be built from the last record of the prior page while keeping the same filters and sort order. In production, verify the execution plan to ensure `$or` incurs no unexpected cost, and define expected stability when new records appear between pages.

### 4.3. Secondary and Multikey Indexes

An index for query Q4:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1 }
);
~~~

Corresponding query:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "c-21",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1 }).limit(50);
~~~

For the `tags` array, MongoDB uses a **multikey index** when indexing an array field:

~~~javascript
db.orders.createIndex({ tenantId: 1, tags: 1 });

db.orders.find({
  tenantId: "shop-a",
  tags: "priority"
}).limit(50);
~~~

Multikey indexes open up filtering by array elements, yet not every combination of multiple array fields is permitted or yields plans identical to scalar indexes. Large arrays multiply index entries; combining them with sorting, `$elemMatch`, or multiple array fields requires checking constraints and execution plans.

### 4.4. Partial Indexes, TTL, and Text Search Are Special Cases

If the system frequently queries only `OPEN` orders, a partial index reduces the number of indexed documents:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  {
    name: "tenant_open_created",
    partialFilterExpression: { status: "OPEN" }
  }
);
~~~

The query must include the matching predicate—or enough for the optimizer to prove the result set lies inside the indexed subset; otherwise, the partial index cannot be used because it would omit valid data.

A **TTL index** serves time-based expiration policies, not as a substitute for a compound index serving all sort/range queries. TTL deletion runs asynchronously; do not rely on TTL timestamps as exact second-level expiration cutoffs.

A **text index** serves `$text` keyword queries; MongoDB Search/Atlas Search provides specialized search capabilities with distinct index models and query syntax. Do not expect a compound B-tree index on `description` to handle tokenization, relevance scoring, or fuzzy matching.

### 4.5. Verifying with `explain`

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
}).sort({ createdAt: -1, _id: 1 })
  .limit(20)
  .explain("executionStats");
~~~

When reading the output, focus on:

- **winningPlan**: Which index and scan type did the optimizer pick? Is there a sort stage?
- **totalKeysExamined** and **totalDocsExamined**: How many index keys/documents were inspected to return how many results?
- **nReturned**: Does it match expectations?
- **executionTimeMillis**: Measured in the test environment; supplement with end-to-end latency under load.

Specific displayed stages vary by engine and version. `IXSCAN` is not automatically good, nor is `COLLSCAN` always wrong on tiny collections. What matters is **the ratio of work to results, resource bounds, and actual latency**.

### 4.6. When Using Sharding

On a sharded MongoDB cluster, the shard key governs how queries are routed. A compound secondary index helps local processing on a shard, but **does not automatically turn a query missing the shard key into a single-shard query**. Distinguish:

1. **Routing:** Is the query sent to the right subset of shards?
2. **Local indexing:** On each shard, does the query use a good index?
3. **Merge:** Must results from multiple shards be merged/sorted?

An index design that works well on a standalone replica set must be re-evaluated once data is sharded.

## 5. Redis: From Key Lookup to Intentional Indexes

### 5.1. Core Redis Does Not Auto-Index Arbitrary Attributes

Suppose Redis stores a JSON string:

~~~redis
SET order:shop-a:o-101 "{\"status\":\"PAID\",\"customerId\":\"c-21\"}"
~~~

`GET order:shop-a:o-101` is direct, but to ask for “all PAID orders in shop-a”, core Redis **does not understand or index the `status` field** inside a JSON string. Iterating all keys with `KEYS` or `SCAN` and issuing `GET` per key is not a viable access path for high-traffic APIs with large datasets.

Two common design directions:

- **Maintain auxiliary access structures manually**, such as Sets of orderIds by `(tenant, status)` or Sorted Sets by timestamp.
- **Use search/indexing capabilities** deployed in a suitable Redis setup (e.g., Redis Query Engine/RediSearch), with dedicated schemas and query languages.

### 5.2. Sets and Sorted Sets as Intentional Indexes

Example for a tenant and status:

~~~redis
SET order:shop-a:o-101 "{\"status\":\"PAID\"}"
SADD orders:shop-a:status:PAID o-101
SADD orders:shop-a:status:PAID o-102
SMEMBERS orders:shop-a:status:PAID
~~~

Sets serve status membership, though `SMEMBERS` lacks chronological order and can return too many elements. For Q3 “newest PAID orders”, a Sorted Set fits better:

~~~redis
ZADD orders:shop-a:status:PAID:by-created 1795941000 o-101
ZADD orders:shop-a:status:PAID:by-created 1795941060 o-102
ZREVRANGE orders:shop-a:status:PAID:by-created 0 19 WITHSCORES
~~~

Numeric timestamps in the example illustrate using scores for sorting; in production, ensure consistent time units and tie-break semantics. Two orders with identical scores are ordered lexicographically by member in a Sorted Set; that ordering does not necessarily match the API's published `(createdAt DESC, id ASC)` rule. Design explicitly when deterministic ordering and cursors are required.

**Updating secondary indexes:** when an order changes from `PAID` to `REFUNDED`, the application must remove the ID from the old set/index and add it to the new one while updating the source record. If these operations are separate and one fails, secondary indexes can drift. Use transactions/scripts when all data lives in Redis within deployment constraints; when the source is MongoDB/Cassandra, use retryable sync events and reconciliation.

### 5.3. Search Indexes on Hashes/JSON When Supported

On a Redis deployment with **FT.CREATE/FT.SEARCH** capabilities, you can index a set of Hash keys:

~~~redis
HSET catalog:101 tenant shopa category audio title "Wireless headphones" price 1200000
HSET catalog:102 tenant shopa category video title "Webcam" price 650000

FT.CREATE idx:catalog ON HASH PREFIX 1 catalog: SCHEMA tenant TAG category TAG title TEXT price NUMERIC
~~~

Illustrative query:

~~~redis
FT.SEARCH idx:catalog "(@tenant:{shopa} @category:{audio} @price:[0 2000000] @title:(headphones))" LIMIT 0 10
~~~

This example targets systems with the corresponding search module/capability, **not core Redis commands available in every installation**. `TAG`, `TEXT`, `NUMERIC` types, character escaping, and JSON indexing syntax depend on schema and version. For Vietnamese text, test tokenizers and full-text accuracy; do not equate simple text matching with complete linguistic analysis.

Compared to manually maintained Sets/Sorted Sets, Search indexes offer more flexible multi-attribute filtering at the cost of extra indexing overhead and configuration. Choose based on query flexibility, write speed, memory cost, SLA, and operational maturity.

### 5.4. TTL, Cache Misses, and Correctness

When source keys in Redis expire via TTL, manually maintained Set/Sorted Set indexes **are not guaranteed to clean up automatically** in lockstep. An ID in a secondary index may point to an evicted or expired key.

Consequently, when reading results from secondary indexes, the application needs policies for **dangling IDs**, bounded fetch counts, index repair, and distinguishing cache misses from non-existent source records. Redis excels as a cache or workload-specific read model; if secondary indexes must be strictly exact, clarify which datastore guards business invariants.

## 6. Cassandra: Partition Keys, Clustering Keys, and Secondary Indexing

### 6.1. First, Design Tables Around Questions

Cassandra distributes data by partition key. Read paths generally must start with a **specific partition key**, then exploit clustering column ordering.

Example Q1:

~~~sql
CREATE TABLE orders_by_id (
  tenant_id text,
  order_id text,
  order_no text,
  status text,
  created_at timestamp,
  PRIMARY KEY ((tenant_id, order_id))
);
~~~

~~~sql
SELECT order_no, status, created_at
FROM orders_by_id
WHERE tenant_id = 'shop-a' AND order_id = 'o-101';
~~~

`(tenant_id, order_id)` is a **composite partition key**. Each partition holds one order for that combination; queries supplying both parts route cleanly. Do not assume a query supplying only `tenant_id` can read all orders of a tenant efficiently from this table.

### 6.2. Dedicated Read Tables for Time-Ordered Lists

For Q3 (newest PAID orders), a separate table helps:

~~~sql
CREATE TABLE orders_by_tenant_status_day (
  tenant_id text,
  status text,
  day_bucket date,
  created_at timestamp,
  order_id text,
  order_no text,
  total_amount decimal,
  PRIMARY KEY (
    (tenant_id, status, day_bucket),
    created_at, order_id
  )
) WITH CLUSTERING ORDER BY (
  created_at DESC, order_id ASC
);
~~~

Querying one bucket:

~~~sql
SELECT order_id, order_no, created_at, total_amount
FROM orders_by_tenant_status_day
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
  AND day_bucket = '2026-11-29'
LIMIT 20;
~~~

If data across multiple days is required, the application must query buckets sequentially and merge results up to the limit; you cannot omit `day_bucket` and expect the same query to read across partitions along an optimal path. Daily bucketing is only an example: low-traffic workloads may use larger buckets, while massive tenants may need finer-grained buckets.

**Core difference:** in MongoDB, adding a compound secondary index often serves Q3; in Cassandra, Q3 is usually modeled directly as a **query-driven read table** with partition and clustering columns. Storing duplicated data across multiple tables is a deliberate trade-off for efficient distributed reads.

### 6.3. Limitations of Traditional Secondary Indexes

Cassandra offers secondary indexing mechanisms; behavior and capabilities differ across versions, distributions, and index types. Key points:

- Secondary indexes do not automatically make arbitrary queries low-complexity.
- Queries on high-frequency values or spanning many partitions may still hit many nodes/partitions.
- `ALLOW FILTERING` is not a general solution for missing access paths; it can lead to broad data scans and unpredictable latency.
- Indexes do not replace partition design to prevent **wide partitions** and **hot partitions**.
- **Storage-Attached Index (SAI)** in supporting deployments enables more effective secondary-index queries for certain workloads; still check limits, query predicates, and execution plans/metrics on your actual version.

Example creating an SAI index on a system supporting this syntax:

~~~sql
-- Conditional example: verify engine/version supports SAI.
CREATE CUSTOM INDEX orders_status_sai
ON orders_by_id (status)
USING 'StorageAttachedIndex';
~~~

Indexing `status` does not guarantee that “all PAID orders cluster-wide ordered newest first” executes with Q3's ordering, limit, and cost. Queries requiring specific sorting/pagination usually still need a dedicated read table or a fitting query engine.

### 6.4. Cassandra Composite Keys Are Not Compound B-Trees

In:

~~~sql
PRIMARY KEY ((tenant_id, status, day_bucket), created_at, order_id)
~~~

- `(tenant_id, status, day_bucket)` defines **one partition**, determining data placement across the cluster.
- `created_at, order_id` are **clustering columns**, organizing record order within the partition.
- The `DESC, ASC` ordering defines physical storage/query order inside the partition.

Omitting any component of the partition key stops the query from being a single-partition lookup as designed. Filtering `order_id` without `created_at` also cannot directly seek to a single row in that partition. Predicates on clustering columns must obey CQL clustering-order restrictions and supported comparison operators.

### 6.5. Cost of Synchronizing Multiple Tables

Suppose an order transitions `status` from `PAID` to `REFUNDED`. Having both `orders_by_id` and `orders_by_tenant_status_day` means updating the canonical record, deleting the row from the old status partition, and inserting into the new status partition. These steps may not complete atomically in a single cross-table/cross-partition transaction.

Therefore you need:

1. A designated authoritative source of order status.
2. Change events carrying `orderId`, version, and old/new status.
3. Consumers updating read tables idempotently upon redelivery or out-of-order arrival.
4. Ability to rebuild/backfill/reconcile read tables.
5. Control over tombstones, touched partitions, and duplicated data volume.

Never sacrifice business correctness solely for a convenient SELECT.

## 7. Neo4j: Indexes Locate Starting Nodes, Relationships Drive Traversal

### 7.1. Property Indexes and Constraints

A graph query typically has two phases:

1. **Locate starting nodes** using labels and indexed properties.
2. **Traverse relationships** matching the pattern to reach connected nodes.

Example finding a customer by `(tenantId, uid)`:

~~~cypher
CREATE CONSTRAINT customer_uid_by_tenant IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.uid) IS UNIQUE;
~~~

Query:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
RETURN c;
~~~

An appropriate uniqueness constraint provides key-based lookup while enforcing uniqueness invariants. When only filter acceleration is needed without uniqueness, create a range index on the relevant properties.

### 7.2. Composite Range Indexes for Multi-Field Predicates

Example querying orders filtered by tenant, status, and date:

~~~cypher
CREATE RANGE INDEX order_lookup IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);
~~~

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = $status
  AND o.createdAt >= $from
RETURN o.uid AS orderId,
       o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT $limit;
~~~

This index is a candidate for property predicates, yet whether it supports sorting, range filtering, covering, and specific plan selection must be verified via `EXPLAIN`/`PROFILE` on your Neo4j version. Do not assume Neo4j composite indexes follow every MongoDB prefix and sort rule.

### 7.3. When Graph Queries Rely on Relationships

Example asking for “orders placed by customer c-21”:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.uid AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT $limit;
~~~

Starting fast from `Customer`, the engine traverses that node's `PLACED` relationships. An index on `Order.customerId` is not necessarily primary here, because the access path is modeled as relationships. However, if a customer has millions of orders, traversing and sorting can still be expensive. Consider time bounds, relationship modeling, pagination, or an alternate projection/read path.

**A node index does not make every graph traversal fast.** Traversal depth, fan-out, relationship types, intermediate nodes, and post-traversal predicates can dominate actual cost.

### 7.4. Specialized Indexes

Neo4j offers index families for different query needs depending on version:

- **Range index:** equality and range comparisons on suitable properties.
- **Text index:** certain string searches and text predicates.
- **Full-text index:** keyword search with text analysis and scoring; queries are not equivalent to exact property equality.
- **Point index:** spatial queries on geographic/geometric data.
- **Vector index:** similarity nearest-neighbor search over embeddings in supported versions.

Do not force text, geospatial, or similarity queries into a composite range index. Specialized indexes carry their own query APIs, update behaviors, and evaluation criteria.

### 7.5. Checking Execution Plans

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
RETURN o.uid
LIMIT $limit;
~~~

When running empirically:

~~~cypher
PROFILE
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
RETURN o.uid
LIMIT $limit;
~~~

`EXPLAIN` shows the estimated plan without running the query; `PROFILE` executes it to collect metrics, so be careful with write statements. For read queries, examine row counts per operator, store hits, index seek/scan, expands, and sort/aggregation cost. Do not judge index correctness solely from total runtime.

## 8. Java: Keeping Query Contracts Stable Across Adapters

### 8.1. Query Port Expressing the Query Pattern

A Java 17 contract for Q3:

~~~java
import java.time.Instant;
import java.util.List;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenant required");
        }
    }
}

record OrderRow(
        String orderId, String orderNo,
        Instant createdAt, long totalAmount) {}

record OrderCursor(Instant createdAt, String orderId) {}

record ListOrdersQuery(
        TenantId tenant,
        String status,
        int limit,
        OrderCursor cursor) {
    ListOrdersQuery {
        if (tenant == null || status == null || status.isBlank()) {
            throw new IllegalArgumentException("Query scope required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }
}

record OrderPage(List<OrderRow> items, OrderCursor nextCursor) {}

interface OrderQueries {
    OrderPage listByTenantAndStatus(ListOrdersQuery query);
}
~~~

In the example, `nextCursor == null` represents “no further page”, though production APIs may use `Optional<OrderCursor>` or another result type. Exposed cursors must bind to filters/sort order and be protected from tampering, especially across tenants.

The name `listByTenantAndStatus` reflects the **supported access path**. A method like `findAll(String arbitraryFilter)` easily leads adapters to generate unindexed queries or drop tenant scoping.

### 8.2. MongoDB Adapter Building Exact Filter and Sort

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderQueries {
    private final MongoCollection<Document> collection;

    MongoOrderQueries(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    List<Document> list(ListOrdersQuery query) {
        List<Bson> predicates = new ArrayList<>();
        predicates.add(Filters.eq("tenantId", query.tenant().value()));
        predicates.add(Filters.eq("status", query.status()));

        if (query.cursor() != null) {
            OrderCursor c = query.cursor();
            java.util.Date t = java.util.Date.from(c.createdAt());
            predicates.add(Filters.or(
                    Filters.lt("createdAt", t),
                    Filters.and(
                            Filters.eq("createdAt", t),
                            Filters.gt("_id", c.orderId()))));
        }

        return collection.find(Filters.and(predicates))
                .sort(Sorts.orderBy(
                        Sorts.descending("createdAt"),
                        Sorts.ascending("_id")))
                .limit(query.limit())
                .into(new ArrayList<>());
    }
}
~~~

The example assumes `_id` is stored as a string ID and `createdAt` is a BSON Date. A mapper must convert `Document` to `OrderRow` before returning to the application layer; do not leak BSON `Document` across business interfaces. In production APIs, to detect whether a next page exists, typically read up to `limit + 1` and trim to build the cursor.

The recommended index for this read path is `{tenantId:1,status:1,createdAt:-1,_id:1}`, yet you must still verify `explain` against real data. Cursors must preserve the same timestamp precision when encoding/decoding; rounding mismatches can skip or duplicate records.

### 8.3. Cassandra and Neo4j Need Distinct Adapters, Not Forced Syntax

For Cassandra, the adapter must determine which buckets/partitions to read. A multi-day `status` query may have to query each `day_bucket` via prepared statements, cap the number of buckets, and merge results. Keep that logic inside the adapter or read service; never allow clients to submit arbitrary CQL.

For Neo4j, adapters use parameterized Cypher starting from cost-appropriate labels/keys or relationships. Values like `$tenantId`, `$status`, and `$limit` must bind through the driver; any dynamic label/property names must come from an allowlist. Never concatenate user input into query strings.

For Redis, when using a secondary Sorted Set index, the adapter must handle scores, tie-breaking, and fetching records by their respective keys. Never return partial results without checking for dangling IDs and access permissions.

### 8.4. Pagination Differs Across Stores

- **MongoDB:** keyset on sort fields plus unique ID works well; `skip/limit` works, though deep offsets need caution.
- **Redis:** Sorted Sets provide range by rank/score; must handle deleted members and tied scores.
- **Cassandra:** paging state and partition/clustering keys; paging state does not replace multi-bucket pagination contracts, and session/driver policies apply.
- **Neo4j:** supports limit and keyset on suitable properties, though traversals and post-traversal sorts can remain expensive.

Do not build an abstraction claiming every backend offers `offset + pageSize` with identical cost and consistency.

## 9. Reading Execution Plans and Measuring Performance

### 9.1. A Repeatable Process

1. **Define the query pattern:** filters, sort, projection, limit, tenant, and freshness.
2. **Estimate data shape:** total records, tenant count, status distribution, records per bucket, attribute cardinality.
3. **Create candidate indexes/read models:** optimize only required read paths.
4. **Inspect plans:** MongoDB `explain`, Neo4j `EXPLAIN/PROFILE`, Cassandra traces/metrics/partition design, or corresponding Redis Search/command stats.
5. **Measure workload:** p50/p95/p99 latency, throughput, CPU, I/O, memory, storage, write amplification, and update impact.
6. **Test edge cases:** missing/null fields, high-volume tenants, tied timestamps in cursors, updates/deletes, unsynced indexes.
7. **Review:** Is the index actually used? Does maintenance cost outweigh benefit? Can the query or read model change?

### 9.2. Key Metrics by Model

| Model | Signals to Inspect | Easy-to-Miss Trade-offs |
| --- | --- | --- |
| MongoDB | keys/docs examined, index scan, sort, latency | Index RAM/disk footprint, write overhead, sharded routing |
| Redis | hit rate, auxiliary key count, hot key/slot, memory, RTT | Manual index drifting from source, TTL not cleaning secondary indexes synchronously |
| Cassandra | partition size, SSTable/read amplification, node fan-out, tombstones, latency | Poor bucketing or secondary index on common values |
| Neo4j | index seek/scan, expand, rows, DB hits, sort | Fan-out and traversal depth multiplying row counts |

**Indexes are only part of the query path**, not a standalone cure. A well-indexed query returning massive payloads or making excessive network round trips will still be slow.

### 9.3. Testing on Skewed Data

A staging dataset of a few thousand evenly distributed records across tenants can make every index look effective. In reality:

- One tenant holds most of the data.
- `status` has a dominant value.
- One customer has millions of orders.
- One tag appears on almost every document.
- One Neo4j node has massive fan-out.
- One Cassandra partition grows larger than anticipated.

Build workloads representing those skews and evaluate p95/p99, not just isolated queries. Adding an index just to shave a few average milliseconds may not be worth slowing down all writes.

## 10. Consistency, Access Control, and Index Lifecycle

### 10.1. Indexes and Read Models Are Not Always as Fresh as the Source

A secondary index inside a database has different update semantics from a **projection maintained by another service**. Specifically, a Redis Set or Cassandra read table may update asynchronously via events after a MongoDB source write succeeds:

~~~mermaid
flowchart LR
    Java[Java command] --> Source[(Authoritative source)]
    Source --> Event[Outbox / CDC]
    Event --> Worker[Projection updater]
    Worker --> Redis[(Redis index/cache)]
    Worker --> Cassandra[(Cassandra read table)]
    Query[Query API] --> Redis
    Query --> Cassandra
~~~

If a projection lags, an order that just transitioned might still appear under its old status. Functions requiring **financial, inventory, or authorization decisions** must read from the authoritative source or an equivalent freshness guarantee, never relying on a self-maintained secondary index as an absolute source of truth.

Projection workers need idempotency, event versioning, delete handling, bounded retries, dead-letter handling, and rebuild capability. Emitting events directly after a source write without loss protection risks long-term index drift upon crashes.

### 10.2. Tenant Filtering Must Enter Every Query

In multi-tenant systems, compound indexes usually include `tenantId` aligned with the read path, yet **having tenant in the index is not enough for security**. Queries and adapters must extract the tenant from the authenticated security context and bind the predicate explicitly. This applies to MongoDB filters, Redis key namespaces, Cassandra partition keys, and Neo4j `MATCH` clauses.

If a search engine shares an index across tenants, enforce permission filtering **before returning results**, avoiding returning another tenant's documents or leaking metadata via ranking/suggestions. Never treat hard-to-guess Redis keys or prefixes as standalone access-control boundaries.

### 10.3. Adding/Dropping Indexes Is an Operational Change

Creating a new index on a large collection/table consumes build time, memory, CPU, I/O, and background resources. Unused indexes also penalize writes. When changing schemas or queries:

1. Map which old and new indexes serve which queries.
2. Roll out changes in a backwards-compatible order with application versions.
3. Check for duplicates before creating unique indexes.
4. Monitor build progress, query timings, and resource pressure.
5. Only consider dropping old indexes after verifying no query relies on them.

Dropping an index can impact rare queries, nightly jobs, or operational tasks. Use access metrics and consumer knowledge rather than checking only a peak-hour dashboard.

## 11. Common Design Mistakes

| Problem | Why It Fails | Remediation |
| --- | --- | --- |
| “An index on status is enough” | Status is common; queries also filter tenant and sort by date | Design for filter + sort and measure selectivity |
| Reordering compound index fields arbitrarily | Leftmost prefix and range/sort rules alter scan path | Build indexes from actual queries, inspect explain |
| Creating many unused indexes in MongoDB | Increases write cost and disk/RAM footprint | Monitor index usage and workload before adding |
| Using Redis `KEYS` to filter by field | Scans keyspace, not an attribute secondary index | Use bounded Sets/Sorted Sets/Search |
| Maintaining Redis indexes without handling TTL/deletes | Dangling IDs and stale data | Invalidation, reconciliation, bounded fetches |
| Using Cassandra `ALLOW FILTERING` everywhere | Broad scans, fan-out, unpredictable latency | Query-driven partition/clustering, verified SAI |
| Partitioning Cassandra solely by tenant | Large tenant creates wide/hot partitions | Time/group bucketing and partition size checks |
| Adding Neo4j property indexes while ignoring graph fan-out | Expands huge relationships, heavy sort/aggregate | Start from selective nodes, bound traversal |
| Paginating solely by timestamp | Tied timestamps cause skips/duplicates | Add ID tie-breaker and ordered cursor |
| Trusting small staging datasets | Fails to reflect production skew | Test skewed workloads, measure p95/p99 |
| Omitting tenant filter assuming IDs are unique | Breaks security contract and risks data leaks | Auth context + tenant scoping on every query |
| Treating secondary indexes as immediate source of truth | Projections can lag or drop events | Source of truth, versioning, rebuild/reconciliation |

## 12. Design Exercise and Suggested Solution

A Java system manages devices across multiple factories. Each device has:

~~~json
{
  "deviceId": "pump-07",
  "tenantId": "factory-a",
  "siteId": "line-2",
  "status": "ACTIVE",
  "installedAt": "2026-09-15T09:00:00Z",
  "tags": ["critical", "water"]
}
~~~

Access requirements:

1. Look up a device by `tenantId + deviceId`.
2. List `ACTIVE` devices of a factory sorted by `installedAt DESC`, paginated at 20 devices.
3. Fetch the 100 latest temperature readings of a device within a time range.
4. Find devices tagged `critical`.
5. Find employees responsible for each device via Neo4j relationships.
6. Cache the ACTIVE device list in Redis while allowing updates to appear with a few seconds' delay.

### 12.1. Task

Propose access paths for each requirement, specifying:

- Keys/indexes/read tables needed across MongoDB, Redis, Cassandra, and Neo4j.
- Whether queries scope by tenant, and how sorting and limits are supported.
- Which mutations update each index/projection.
- Three measurements to gather before deploying at large scale.
- Where stale data is acceptable vs. where authoritative reads are required.

### 12.2. Solution Guide

**Requirement 1:** if MongoDB is the record store, `_id` can be a technical ID and queries always include tenant. A unique compound index `(tenantId, deviceId)` works when that pair is the primary business lookup key. Even if `_id` is globally unique, still verify tenant for access control.

**Requirement 2:** MongoDB can use `(tenantId, status, installedAt DESC, _id ASC)` for filtering/sorting. Timestamps can tie, so cursors need ID as well. In Cassandra, if this is a critical read path, a table keyed by `(tenantId, status, timeBucket)` with time clustering is usually preferable to a bare secondary index; coordinate multi-bucket reads and monitor partition size.

**Requirement 3:** Cassandra suits a table like `measurements_by_device_day` with partition key `(tenantId, deviceId, dayBucket)` and descending timestamp clustering (plus eventId to distinguish same-timestamp readings), queried within a bucket with `LIMIT`. Multi-day queries must read/merge buckets within a defined budget; never allow unbounded single partitions.

**Requirement 4:** MongoDB can use multikey index `(tenantId, tags)` to filter array elements; measure entry growth when tag arrays grow large. Redis can maintain Sets by `(tenant, tag)` or Search indexes where supported, but must sync tag edits and device deletions. Neo4j can use property indexes if tags are simple properties, or `Tag` nodes and `HAS_TAG` relationships when tag networks matter.

**Requirement 5:** in Neo4j, an index/constraint on `Device(tenantId, uid)` locates the starting node fast; then traverse `(:Device)-[:ASSIGNED_TO]->(:Employee)`. Enforce tenant scoping and relationship cardinality per contract (one or multiple employees).

**Requirement 6:** when Redis serves as a cache/projection, keep a time-ordered Sorted Set of ACTIVE devices or a Search index. Sync source changes via events/outbox/CDC, handling status transitions, timestamps, deletions, and TTLs. For permission checks or immediate post-write status verification, read from the authoritative source rather than accepting cache lag.

**Metrics to measure:** p95/p99 of Q2/Q3, index keys/docs or partitions read per result, write and index storage costs, large-tenant skew behavior, cache hit rate, and projection sync lag.

## Conclusion

**Secondary indexes** open attribute-based access paths, **compound indexes** organize multi-field filtering/sorting in one structure, and **query pattern support** depends directly on how an engine stores and distributes data. In Java applications, MongoDB usually optimizes via filter/sort indexes, Redis relies on explicit keys and secondary structures, Cassandra favors query-driven partition/clustering tables, and Neo4j pairs indexed node lookup with relationship traversal. Sound decisions begin with a concrete query contract, verified through execution plans, representative data, and latency measurements while always accounting for index maintenance cost, tenant isolation, and data freshness.
