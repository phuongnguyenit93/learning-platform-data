# Local and Global Secondary Indexes by System Architecture

In NoSQL databases, data is typically distributed by a **partition key**, **shard**, or similar routing rule. That organization lets the system locate data quickly when the exact key is known, but it does not mean every other attribute has an efficient access path.

Suppose an e-commerce system stores orders by customer:

~~~text
Partition: CUSTOMER#C42
  ├── ORDER#O1001 → status=PAID,    createdAt=2026-11-01
  ├── ORDER#O1002 → status=SHIPPED, createdAt=2026-11-04
  └── ORDER#O1003 → status=PAID,    createdAt=2026-11-08

Partition: CUSTOMER#C93
  ├── ORDER#O1004 → status=PAID,    createdAt=2026-11-02
  └── ORDER#O1005 → status=FAILED,  createdAt=2026-11-10
~~~

Two different requests:

1. "Fetch the 20 newest orders for customer C42." The application already knows the customer key, so it can usually route to a small data slice.
2. "Fetch all `PAID` orders for store S7 today." The application **does not know which customers** placed them. If the only access path is by customer, the query may have to touch a huge number of partitions.

A **secondary index** is a way to add a lookup path on attributes other than the primary access key, such as `status`, `shopId`, or `email`. However, **local** and **global** secondary indexes differ in organization, query scope, cost, and guarantees.

This lesson explains both concepts in terms of **actual partition boundaries**, compares representative systems such as **Amazon DynamoDB**, **Apache Cassandra**, **sharded MongoDB**, and **ScyllaDB**, and guides decisions on when to use an index versus a dedicated read model.

> **Terminology note:** "Local secondary index" and "Global secondary index" are official feature names in some systems such as DynamoDB; in other systems, "local/global" may describe **physical implementation** or **logical lookup scope**, rather than two index types with identical APIs. Always clarify "local to what": a partition, a shard, a node, or a deployment region.

## 1. Starting from the Primary Key and Access Path

Suppose an order dataset has these attributes:

~~~json
{
  "orderId": "O1003",
  "tenantId": "T17",
  "customerId": "C42",
  "shopId": "S7",
  "status": "PAID",
  "createdAt": "2026-11-08T10:20:00Z",
  "totalMinor": 125000,
  "currency": "VND"
}
~~~

A customer-keyed storage model might choose:

~~~text
Primary partition key = (tenantId, customerId)
Sort/clustering key    = (createdAt DESC, orderId)
~~~

Primary read path:

~~~text
tenantId + customerId
          │
          ▼
Locate partition
          │
          ▼
Read orders by createdAt
~~~

This is an **access pattern with an explicit locating key**.

However, if you need to read orders by `shopId + status + createdAt`, the current key does not match. A DBMS or architecture can:

- Use an appropriately designed **secondary index**.
- Query a derived structure `orders_by_shop_status`.
- Scan and filter across many partitions, if the workload is small or batch-oriented.
- Route the query to an appropriate search/analytics engine if filters are highly flexible.

### Preliminary Concepts

| Component | Role |
| --- | --- |
| **Primary key / partition key** | Identifies the record or data partition in the primary structure |
| **Sort key / clustering key** | Governs ordering and ordered access within a key scope |
| **Secondary index** | Enables lookups along a path different from the primary path |
| **Index entry** | Entry mapping a lookup value to a record or its key |
| **Partition/shard** | Data distribution unit; exact scope depends on the DBMS |
| **Coordinator/query router** | Component deciding which partitions/shards to query and merging results |

An index helps **find the right dataset**; it does not automatically answer every question about ordering, consistency, authorization, or pagination.

## 2. What Is a Local Secondary Index?

A **local index** generally keeps index entries tied to the **source data scope** of a partition, shard, or node. Searching by a secondary attribute can therefore be efficient **when the query already knows the local scope to search**.

Conceptual example:

~~~text
Primary data, partitioned by customerId

Partition A: CUSTOMER#C42
  O1001 status=PAID
  O1002 status=SHIPPED
  O1003 status=PAID

Local index of A:
  PAID    → O1001, O1003
  SHIPPED → O1002

Partition B: CUSTOMER#C93
  O1004 status=PAID
  O1005 status=FAILED

Local index of B:
  PAID   → O1004
  FAILED → O1005
~~~

If asked:

> "Which PAID orders belong to customer C42?"

the application can locate partition A and use its corresponding local index.

If asked:

> "All PAID orders across all customers?"

the application does not know whether to inspect A, B, or millions of other partitions. Depending on DBMS capabilities, the coordinator may **fan-out** across many locations, or the query may not be supported directly without a partition key.

### Typical Advantages

- Keeps index structures close to the related data.
- A query that already knows the source partition can avoid scanning across the cluster.
- Easier to maintain alignment between source data and index entries within the same scope, depending on the DBMS mechanism.
- Fits well when **the secondary access path still includes the primary grouping key**.

### Typical Limitations

- Queries **without the partition key** can be very expensive.
- Locally placed indexes do not automatically form a single system-wide list iterable by `status` or `email`.
- Efficiency depends on the number of partitions queried, selectivity, and data distribution.
- A large or hot partition can still create its own bottleneck.

Do not assume "a local index always lives in a single file" or "a local index can never serve cluster-wide queries." This is a **logical organization description**; a DBMS may use multiple on-disk structures and more complex distributed query execution mechanisms.

## 3. What Is a Global Secondary Index?

A **global index** organizes a lookup path by **secondary attribute values across a scope broader than the source partition**. It can be partitioned **by a new index key**, independent of how the base table/collection is partitioned.

Example:

~~~text
Primary data:
  CUSTOMER#C42 → O1001, O1002, O1003
  CUSTOMER#C93 → O1004, O1005

Global access path:
  STATUS#PAID    → O1001, O1003, O1004
  STATUS#SHIPPED → O1002
  STATUS#FAILED  → O1005
~~~

When querying "PAID orders", the system can start from the structure keyed by `STATUS#PAID`, without knowing each `customerId`.

### "Global" Does Not Mean One Node Holds the Entire Index

A global secondary index can **itself be distributed** across many partitions or shards. "Global" refers to **establishing an access path independent of the source data's partitioning**, not cramming every index entry onto a single machine.

~~~text
Base partitions                    Global index partitions
  Customer A ─┐                    STATUS#PAID ──> base record keys
  Customer B ─┼─ index updates ──> STATUS#NEW  ──> base record keys
  Customer C ─┘                    STATUS#FAIL ──> base record keys
~~~

### Common Trade-offs

**Benefits:**

- Queries on secondary attributes can have their own routing path without scanning every base partition.
- Suitable when multiple critical patterns have different input keys.
- Can organize ordering and grouping independently of the base table.

**Costs:**

- Writing a source record can trigger index entry writes, updates, or deletes.
- Requires storage capacity and index recovery mechanisms.
- Synchronization lag may exist between primary data and the index.
- Skewed index key distribution can create a **hot index partition**.
- If the index only stores reference keys, queries must also read source records to retrieve other fields.
- Deletions, mutations to indexed fields, and rebuilds require accurate mechanisms.

**Do not equate a global index with strongly consistent queries.** Consistency level depends on the specific implementation, not the word "global."

## 4. Comparing Both Index Types Against the Same Access Pattern

Suppose orders have:

~~~text
Base partition key: customerId
Target search field: status
~~~

| Question | With local index per customer | With global index by status |
| --- | --- | --- |
| C42's PAID orders | Can locate partition C42 and filter/use index | Needs C42 added to key or post-filtering per design |
| System-wide PAID orders | May have to query many partitions | Has a direct access path by status |
| 20 newest PAID orders | Needs suitable ordering per group and merging | Needs a global index with a time-based sort key |
| Count of PAID orders per shop | May need to scan/aggregate many groups | May still need an index/rollup by shop and status |
| PAID orders only within tenant T17 | Must enforce tenant authorization and scope | Should include tenant as part of access key to avoid broad filtering |

An index on `status` **does not automatically** optimize a query on `shopId + status + createdAt`. Index keys and ordering must derive from the **complete access pattern**, not just one filter field.

A candidate secondary key worth considering:

~~~text
Index partition key = (tenantId, shopId, status)
Index sort key      = (createdAt DESC, orderId)
~~~

Then the query:

~~~text
FindRecentOrders(
  tenantId=T17,
  shopId=S7,
  status=PAID,
  limit=50
)
~~~

has a clear access path. If indexed solely by `status` when most orders in the system are `PAID`, the index can suffer from very low selectivity and hotspots.

## 5. Caution: Local/Global Is Defined by Each System's Architecture

Ways the term "local" is used differ across systems:

| Usage | Where is "local"? | What can "global" mean? |
| --- | --- | --- |
| **DynamoDB LSI/GSI** | LSI keeps the **same partition key** as the base table, changing only the sort key | GSI has its own partition/sort keys independent of the base table |
| **Cassandra secondary index** | Each node stores index entries for the data it owns | Querying by a secondary attribute cluster-wide may need to contact multiple nodes |
| **MongoDB sharded cluster** | Indexes are maintained per shard for the data on that shard | A collection-wide logical query may fan out; there is no single centralized global index by default |
| **ScyllaDB local/global secondary index** | Local index assists lookups within a known base partition | Global index organizes lookup paths by indexed value more independently of the base partition |
| **Distributed search engine** | Each shard holds an inverted index of documents on that shard | Searching the logical index via a coordinator querying shards and merging results |

Therefore, before comparing performance, ask:

1. **Where is the index stored and by which key is it partitioned?**
2. **Must the query supply the source data's partition key?**
3. **How many partitions/shards/nodes must the coordinator contact?**
4. **How are index updates synchronized and with what consistency guarantees?**
5. **Does the index contain enough fields to return results, or must it fetch the source?**

These questions are far more meaningful than merely asking "does this system have global indexes?"

## 6. DynamoDB: The Distinction Between LSI and GSI Is Explicit

In **Amazon DynamoDB**, local secondary indexes (**LSI**) and global secondary indexes (**GSI**) are **two official secondary index types**, differing in keys, creation timing, consistency, and data access behavior.

Suppose an `Orders` table is designed to read orders by customer.

### 6.1. Base Table Keys

~~~text
Table: Orders

Partition key: PK
Sort key:      SK

Example item:
  PK          = "TENANT#T17#CUSTOMER#C42"
  SK          = "ORDER#O1003"
  orderId     = "O1003"
  createdAt   = "2026-11-08T10:20:00Z"
  shopId      = "S7"
  status      = "PAID"
  totalMinor  = 125000
  currency    = "VND"
~~~

With this design, the base table can look up an item by `PK + SK` and query items within a single `PK`. However, `SK = ORDER#...` does not order orders by `createdAt`.

### 6.2. LSI: Same Partition Key, Different Sort Key

We want:

> "Fetch C42's orders, sorted by creation time."

An LSI can use:

~~~text
LSI: ByCustomerCreatedAt

Partition key: PK       (same as base table)
Sort key:      createdAt
~~~

Diagram:

~~~text
Base table, same PK for C42:
  PK=TENANT#T17#CUSTOMER#C42
    SK=ORDER#O1001
    SK=ORDER#O1002
    SK=ORDER#O1003

LSI ByCustomerCreatedAt, same PK:
  PK=TENANT#T17#CUSTOMER#C42
    createdAt=2026-11-01... → O1001
    createdAt=2026-11-04... → O1002
    createdAt=2026-11-08... → O1003
~~~

Key point: **An LSI does not change the partition key**. If asked for "newest orders across all customers," this LSI **does not provide a new system-wide time-based partition key**.

Conceptual query example with DynamoDB SDK:

~~~javascript
const params = {
  TableName: "Orders",
  IndexName: "ByCustomerCreatedAt",
  KeyConditionExpression: "PK = :pk",
  ExpressionAttributeValues: {
    ":pk": "TENANT#T17#CUSTOMER#C42"
  },
  ScanIndexForward: false,
  Limit: 20
};
~~~

This is **DocumentClient-style pseudocode**, not a complete runnable SDK program. In real DynamoDB usage, you must use the proper client, parameter marshalling, index name, and pagination logic via `LastEvaluatedKey`.

Benefit: a query that already knows the customer can use an alternate sort key while staying scoped to the customer's partition key.

### 6.3. GSI: A Different Routing Path

Now the application needs:

> "Shop S7 views its 50 newest PAID orders in tenant T17."

The shop's orders are scattered across many customer `PK`s. An LSI does not directly solve the missing customer key.

We create a GSI with new key attributes:

~~~text
GSI: ByShopStatusCreatedAt

GSI partition key: GSI1PK
  = "TENANT#T17#SHOP#S7#STATUS#PAID"

GSI sort key: GSI1SK
  = "2026-11-08T10:20:00Z#O1003"
~~~

A source item must contain those GSI key attributes to be indexed under this design:

~~~json
{
  "PK": "TENANT#T17#CUSTOMER#C42",
  "SK": "ORDER#O1003",
  "orderId": "O1003",
  "shopId": "S7",
  "status": "PAID",
  "createdAt": "2026-11-08T10:20:00Z",
  "GSI1PK": "TENANT#T17#SHOP#S7#STATUS#PAID",
  "GSI1SK": "2026-11-08T10:20:00Z#O1003",
  "totalMinor": 125000,
  "currency": "VND"
}
~~~

Querying the GSI:

~~~javascript
const params = {
  TableName: "Orders",
  IndexName: "ByShopStatusCreatedAt",
  KeyConditionExpression: "GSI1PK = :pk",
  ExpressionAttributeValues: {
    ":pk": "TENANT#T17#SHOP#S7#STATUS#PAID"
  },
  ScanIndexForward: false,
  Limit: 50
};
~~~

The GSI is partitioned by **GSI partition key**. It does not need to share `PK` with the base table. That is the concrete meaning of "global" in DynamoDB—not a physical index sitting on a single machine.

### 6.4. DynamoDB LSI vs GSI Comparison

| Criterion | LSI | GSI |
| --- | --- | --- |
| Partition key | **Must match base table** | Can **differ from base table** |
| Sort key | Differs from base sort key to provide alternate ordering/access | Can choose its own sort key or have no sort key |
| Index creation | Must be declared at table creation time | Can be created at table creation or added later per service capabilities |
| Strongly consistent reads | Can request strong consistency as supported by DynamoDB | **Does not support strongly consistent reads; reads are eventually consistent** |
| Query scope | Scoped to a base table partition key | Scoped to a GSI partition key; can gather items from many base partitions |
| Non-projected attributes | Can be fetched from the base table, at additional cost | Cannot directly request attributes absent from the GSI via a GSI query |
| Capacity/limits | Subject to **10 GiB item collection limit** per partition key when the table has LSIs | Has GSI-specific distribution and limits; not bound by the LSI item collection limit in the same way |
| Writes | Maintained in lockstep with base table mechanisms | Has separate index writes/updates and dedicated index resources |

**Critical detail on the LSI limit:** for a DynamoDB table with LSIs, an *item collection* (all items sharing one partition key plus their corresponding LSI entries) is subject to a 10 GiB size limit per service rules. Do not choose a huge partition key such as `TENANT#all-orders` and expect an LSI to allow unbounded growth.

### 6.5. Consistency: A GSI Can Lag Behind Writes

Suppose an order transitions from `NEW` to `PAID`:

~~~text
T0: Base table update status=PAID is accepted
T1: GSI is propagating the change
T2: Querying GSI on STATUS#PAID may not see the order yet
T3: GSI catches up with the change
~~~

DynamoDB GSIs are updated **asynchronously / with eventual consistency**. Therefore, never treat an absence in a just-read GSI result as absolute proof that a payment **has not occurred** right after a base table update.

Operations requiring strong read-after-write consistency must use the **authoritative source and an appropriate read path**, rather than relying solely on a GSI.

### 6.6. Index Projection vs Query ProjectionExpression

DynamoDB lets you choose **which attributes are stored in a secondary index**, with options such as:

- `KEYS_ONLY`: primarily the required keys.
- `INCLUDE`: adds selected non-key attributes.
- `ALL`: includes all item attributes per index capabilities.

This is **index projection**, which impacts index size, direct query serving capability, and update cost.

Meanwhile, **`ProjectionExpression`** in a read call specifies which attributes to **return to the caller**. They are two distinct concepts:

~~~text
Index projection:
  Which attributes are copied into the index?

Query ProjectionExpression:
  Among accessible attributes, which fields are returned to the caller?
~~~

With an **LSI**, DynamoDB can automatically read from the base table if a query requests attributes not projected into the LSI, incurring extra read cost. With a **GSI**, a GSI query will not automatically fetch unprojected attributes from the base table; the application needs another read path if fields are missing.

Do not set `ALL` on every GSI out of convenience. Indexes can bloat and inflate write/storage costs; match projections to fields actually used by access patterns.

### 6.7. GSIs and Data Sparsity

A GSI only contains items that possess the required index key attributes. If an item type lacks `GSI1PK`, that item does not appear in the GSI under that key path.

This enables **sparse GSIs**, such as populating GSI key attributes only for orders in a state requiring admin action:

~~~text
Base:
  O1 status=PAID,    GSI1PK="..."
  O2 status=SHIPPED, no GSI1PK
  O3 status=PAID,    GSI1PK="..."

GSI contains only O1 and O3 under GSI1PK.
~~~

However, when an item changes state, the application must **add, update, or remove the GSI key attributes properly** so the index reflects business criteria accurately. Additionally, sparse indexes are still eventually consistent during synchronization.

## 7. Cassandra: Secondary Indexes Are Typically Tied to Per-Node Data

In **Apache Cassandra**, secondary indexes differ from DynamoDB's LSIs/GSIs.

Cassandra data is distributed by partition key tokens; nodes own data ranges according to topology and replication. Cassandra secondary indexing mechanisms—including **traditional secondary indexes (2i)** and **Storage-Attached Indexing (SAI)** in supporting versions/implementations—are tied to how data is stored locally on each node.

### 7.1. Customer-Keyed Source Table

CQL example:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    shop_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Query with known partition key:

~~~sql
SELECT order_id, created_at, status, total_minor
FROM orders_by_customer
WHERE tenant_id = 'T17'
  AND customer_id = 'C42'
LIMIT 20;
~~~

This query follows the partition key and clustering path and needs no secondary index to satisfy the primary access pattern.

### 7.2. A Secondary Index on Status May Look Convenient

Traditional secondary index syntax example:

~~~sql
CREATE INDEX orders_status_idx
ON orders_by_customer (status);
~~~

Then a query like this might appear:

~~~sql
SELECT order_id, customer_id, created_at
FROM orders_by_customer
WHERE status = 'PAID';
~~~

**Architectural issue:** `status` can appear in millions of partitions across many nodes. Having a local index on nodes **does not mean the coordinator immediately knows a single partition holding all PAID orders**.

If the query lacks conditions that locate the base partition, Cassandra may have to **distribute the query across many nodes** and merge results. Cost depends on the index implementation, partition distribution, selectivity, and cluster size.

### Why Is `status` Often a Difficult Index?

`status` may only take values like:

~~~text
NEW, PAID, PACKING, SHIPPED, CANCELLED, FAILED
~~~

If 40% of orders have `status = 'PAID'`, the condition `status='PAID'` has **low selectivity**: huge numbers of items match. An index does not turn returning millions of orders into a cheap operation.

Conversely, a condition on a very rare value is more selective, yet the question of **whether it requires a cluster-wide fan-out** remains critical.

### 7.3. Storage-Attached Indexing (SAI)

SAI is a secondary indexing approach more tightly integrated with the storage engine/SSTables than traditional 2i. It supports building attribute lookup structures and combining certain predicates, depending on the version.

**Do not treat SAI as "a global index like a DynamoDB GSI."** SAI queries must still be evaluated under Cassandra's distributed query mechanics: partition targeting capability, fan-out, result count, selectivity, tombstones, compaction, and write load.

Example SAI syntax in supporting deployments:

~~~sql
CREATE CUSTOM INDEX IF NOT EXISTS orders_status_sai
ON orders_by_customer (status)
USING 'StorageAttachedIndex';
~~~

**Verify syntax and features against the exact Cassandra/DSE version deployed.** Do not assume every Apache Cassandra version supports this exact syntax or the same set of operators. If the system lacks SAI support, this statement is not an automatic drop-in replacement for 2i.

### 7.4. When Queries Need Shop and Status

If a primary access pattern is:

> "Fetch the 50 newest PAID orders for shop S7 on Nov 14."

a query-oriented read table may make more sense:

~~~sql
CREATE TABLE orders_by_shop_status_day (
    tenant_id text,
    shop_id text,
    status text,
    day_bucket date,
    created_at timestamp,
    order_id text,
    customer_id text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, status, day_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Query:

~~~sql
SELECT order_id, customer_id, created_at, total_minor
FROM orders_by_shop_status_day
WHERE tenant_id = 'T17'
  AND shop_id = 'S7'
  AND status = 'PAID'
  AND day_bucket = '2026-11-14'
LIMIT 50;
~~~

This is a **read model** partitioned for finding orders by shop/status/day. It is not an automatic Cassandra secondary index; the application or pipeline must **maintain its rows** whenever orders are created, change status, or are deleted.

**Trade-offs:**

- Pattern reads are faster when the partition key matches.
- Writes cost more because multiple tables are updated.
- When `status` changes, the entry in the old status table must be removed/updated and a new entry added per rules.
- If a shop has very high volume, a daily partition can still run hot; size it carefully and use hourly buckets or extra shards if needed.
- If synchronized asynchronously, read model results can lag behind the source.

**Cassandra lesson:** a secondary index does not automatically turn a customer-keyed table into an optimal table for all shop, status, and time queries. In the wide-column model, **partition-key access paths** remain the foundation of design.

## 8. ScyllaDB: Local/Global Is a Choice of Index Path

ScyllaDB has **local secondary index** and **global secondary index** concepts tied to organizing secondary indexes via structures resembling derived tables / materialized views.

Imagine a base table with:

~~~text
Base primary partition key = customer_id
Indexed attribute          = status
~~~

### Local Index by Base Partition

Idea:

~~~text
Local indexed access:
  (customer_id, status) → matching orders
~~~

A query supplying `customer_id` can locate the local scope to leverage this structure:

~~~text
FindOrders(customerId=C42, status=PAID)
~~~

### Global Index by Indexed Value

Idea:

~~~text
Global indexed access:
  status → base primary keys with matching status
~~~

A query can start from the indexed value without necessarily knowing `customer_id`:

~~~text
FindOrders(status=PAID)
~~~

**Do not assume a global index is always better.** If `PAID` is an extremely common value, distributing index data by status can create large, hot partitions or heavy fan-out fetching base records. With a local index, a query that has the customer key can stay small and easy to route.

### Things to Verify in Your Specific Deployment

- How are materialized view/index keys partitioned and replicated?
- Does the index return needed fields directly or must it read back from the base table?
- How quickly are view/index updates visible?
- What restrictions apply to data types, query predicates, and uniqueness?
- What is the index build/rebuild cost and its impact on the write path?

Mechanisms and syntax may vary across ScyllaDB versions. This comparison clarifies **local vs. global routing concepts**, and does not replace feature documentation for your deployed product version.

## 9. MongoDB Sharding: Each Shard Holds Local Indexes, Queries May Span the Cluster

MongoDB is a document DBMS; when a collection is **sharded**, documents are distributed based on the **shard key** and the cluster's distribution strategy.

Example shard key:

~~~javascript
// Illustrating the modeling decision:
// shard key: { tenantId: 1, customerId: 1 }
~~~

Suppose there is a secondary index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  shopId: 1,
  status: 1,
  createdAt: -1
});
~~~

In a sharded collection, normal indexes are maintained within the **scope of data on each shard**. The query router (`mongos`) relies on the shard key and routing metadata to decide which shards receive a query.

### Query With a Matching Shard Key

~~~javascript
db.orders.find({
  tenantId: "T17",
  customerId: "C42"
});
~~~

With the assumed shard key, predicates on `tenantId + customerId` enable **targeted routing** to the relevant shard/data range.

### Query on Secondary Fields Without the Shard Key

~~~javascript
db.orders.find({
  shopId: "S7",
  status: "PAID"
}).sort({
  createdAt: -1
}).limit(50);
~~~

This query **omits the assumed shard key**. Even though every shard has an index on `shopId + status + createdAt`, the router may have to **scatter/gather**: send the query to multiple shards, let each shard use its local index, and merge the results.

~~~text
                 Query shopId=S7, status=PAID
                              │
                              ▼
                            mongos
                    ┌─────────┼─────────┐
                    ▼         ▼         ▼
                  Shard 1   Shard 2   Shard 3
                  index     index     index
                    │         │         │
                    └─────────┼─────────┘
                              ▼
                        Merge / limit
                              │
                              ▼
                           Response
~~~

Thus, **having a secondary index on every shard does not mean you have a single global lookup capable of routing directly by `shopId`**.

### Distinguishing "Has an Index" vs "Can Be Targeted"

| Question | Shard-local index | Shard routing |
| --- | --- | --- |
| Can shop S7's records on this shard be filtered faster? | Potentially, if the index matches | Does not decide routing |
| Does the router know it only needs to ask one shard? | Not determined by secondary indexes | Depends on shard key and routing metadata |
| Can a query missing the shard key scatter/gather? | Each shard can still use its index | Yes |
| Should `shopId` be added to the shard key? | Must evaluate full workload | May help one pattern while hurting others |

If the system needs high-load queries by both customer and shop, do not arbitrarily change the shard key just to optimize one endpoint. Consider a **read model**, per-shard index tuning, or a new distribution strategy based on the total workload.

### Uniqueness Is Also Tied to Sharding

Unique indexes in a sharded collection have constraints tied to the shard key. Never assume that creating any arbitrary unique secondary index guarantees cluster-wide uniqueness across every attribute. Exact rules must be checked against the shard key design and MongoDB version.

In particular, if you require **tenant-wide unique emails** across distributed data, define the uniqueness boundary and enforcement mechanism explicitly rather than placing a local index and assuming duplicates cannot exist across shards.

## 10. A Crucial Comparison: Global Query vs Global Index

A system can answer "find all documents with status=PAID" by asking all shards. That is a **cluster-wide query**, not necessarily a **global secondary index partitioned by status**.

~~~text
Option A — local indexes + distributed fan-out:

Query(status=PAID)
      │
      ▼
Query shards holding source data
      │
      ▼
Each shard uses its local status index
      │
      ▼
Gather results

Option B — global access path:

Query(status=PAID)
      │
      ▼
Route by status to a dedicated index
      │
      ▼
Read list of base record keys or projected attributes
      │
      ▼
Return results / fetch source if needed
~~~

Both options can return the **same logical results**, yet they differ in:

- Number of shards contacted.
- Load balancing by indexed field value.
- Cost of fetching source records after index lookup.
- Write amplification and storage footprint.
- Consistency between source and index.
- Scalability when queries target a very popular value.

Therefore, never use the phrase "global query" to claim a system has a "global secondary index" structured like Option B.

## 11. Search Engines: Per-Shard Inverted Indexes Are Not DynamoDB GSIs Either

Distributed search engines like Elasticsearch or OpenSearch typically store an **inverted index** per shard, with a coordinator dispatching queries to relevant shards and merging results.

For example, searching products containing the keyword "notebook":

~~~text
Search request
      │
      ▼
Coordinator
  ├── Shard A inverted index: "notebook" → document IDs
  ├── Shard B inverted index: "notebook" → document IDs
  └── Shard C inverted index: "notebook" → document IDs
      │
      ▼
Merge / rank / return
~~~

The application experiences a **global search interface**, while the actual index remains distributed by shard. Do not directly equate a full-text inverted index with a DynamoDB exact-key GSI; they solve **different query shapes**.

Similarly, when full-text search, prefix matching, relevance ranking, or flexible filter combinations are needed, a simple secondary index on `status` will not replace a search engine.

## 12. Choosing Secondary Index Keys: Equality, Ordering, and Distribution

Choosing local versus global is only the first step. **Key design** determines whether an index actually serves the workload.

Suppose the access pattern is:

~~~text
FindOpenOrders(
  tenantId=T17,
  shopId=S7,
  status in {PAID, PACKING},
  start=2026-11-14T00:00Z,
  end=2026-11-15T00:00Z,
  sort=createdAt DESC,
  limit=50
)
~~~

An index design might need:

~~~text
partition key: tenantId + shopId + status + timeBucket
sort key:      createdAt DESC + orderId
~~~

But check:

1. `status IN {PAID, PACKING}` may require **reading two partitions** and merging results.
2. Multi-day queries must read **multiple time buckets**.
3. Shop S7 could be a very hot tenant; a daily bucket may still be too large.
4. When status changes, the index entry must move from the old group to the new group.
5. If the index lacks all response fields, source record fetches are needed.
6. If many users query a common status simultaneously, that partition key can become a hotspot.

### Indexing a Low-Cardinality Field

If `status` has only 5 values, a global index partitioned **solely by status** concentrates huge numbers of records into a few groups. This usually signals the need to add tenant/shop/time bucket/shard dimensions appropriately.

Conversely, if the indexed field is a nearly unique `paymentReference`, an index by that reference can be highly selective and suitable for lookups.

### Sorting Can Dictate Index Design

An index on:

~~~text
shopId + status
~~~

can find matching orders for a shop/status, but may not return the **50 newest orders** without extra sorting.

An index on:

~~~text
(tenantId, shopId, status) + createdAt DESC + orderId
~~~

aligns much more closely with the query shape. For each DBMS, verify **index sort capabilities**, sort key syntax, pagination limits, and multi-partition handling.

**Key takeaway to record in every access pattern:** a query consists of **predicates, ordering, limits, projection, latency, and consistency** — not just field names in `WHERE`.

## 13. Selectivity and Fan-Out Matter More Than the Index Name

**Selectivity** describes what fraction of data matches a condition.

Suppose:

~~~text
Total orders = 100,000,000
status=PAID  = 60,000,000  (60%)
paymentId=X  = 1           (highly selective)
~~~

An index on `status` can still match tens of millions of results. An index on `paymentId` quickly narrows down to a single record.

However, **high selectivity does not automatically guarantee low fan-out**: a shard-local secondary index may still need to ask many shards to discover where a rare value resides when the query lacks the shard key.

### Two Independent Cost Dimensions

~~~text
Routing cost:
  How many nodes/shards/partitions must be queried?

Work per target:
  How many index entries/documents must each target examine?
~~~

A global index can reduce the number of routing targets yet still return a huge result set. A local index might examine very few entries per shard yet still have to contact many shards.

### Simple Estimation Model

Let:

- `F`: number of shards/partitions queried.
- `S_i`: number of index entries examined on shard `i`.
- `R`: total records actually returned.

A rough mental model is:

\[
\text{read effort} \sim \sum_{i=1}^{F} S_i
\]

plus routing, network, base-record fetch, and result-merge costs.

This is **not a latency formula for a specific DBMS**. It shows why you must measure **fan-out** and **keys/documents examined** separately, rather than looking only at response size.

## 14. Write Cost with Multiple Secondary Indexes

Adding secondary indexes can lower read latency while making writes more expensive. An order update:

~~~text
Order O1003:
  status: NEW → PAID
~~~

does not merely change the `status` field in the source record. If indexes include status in their keys, the DBMS or application must update index entries:

~~~text
Base update:
  O1003.status = PAID

Secondary index maintenance:
  Remove entry from NEW group
  Add entry to PAID group

Other effects (if applicable):
  Update search/read model
  Emit event
  Update audit/projection
~~~

### Write Amplification

**Write amplification** here refers to a single business mutation triggering additional writes to indexes, replicas, or derived data.

If a system has too many indexes:

- Writes can become slower and more resource-intensive.
- Index storage footprint grows.
- Compaction, background maintenance, or replication takes on more work.
- Schema/index changes incur build time and operational overhead.
- Under overload, index updates can bottleneck the entire write path.

There is no universal rule like "each index adds exactly one write" across all systems. Physical operations and costs depend on the DBMS, storage engine, index type, which fields mutate, and configuration.

### Evaluating Across the Whole Workload

Suppose an index serves only a monthly report, while `status` is updated tens of thousands of times per hour. Building a GSI or synchronous read model forces millions of updates to pay a tax to speed up a rare query.

If the report can run in batch with a relaxed deadline, that trade-off is likely not worthwhile. Conversely, if urgent status lookups are needed during payment incidents, an index may carry high operational value despite low frequency.

**Decisions must balance frequency, criticality, latency, and maintenance cost**, not just the speed of a single query.

## 15. Consistency Between Source Data and Indexes

Every secondary index must reflect changes to source data. There are two broad models:

**Updates tightly coupled to source writes**

~~~text
Write source
    │
    └── Index maintenance within DBMS mechanisms
~~~

**Updates via asynchronous pipelines**

~~~text
Write source
    │
    ▼
Commit source
    │
    ▼
Event/replication/update stream
    │
    ▼
Index catches up
~~~

In practice, a DBMS may combine logical synchronous mechanisms, logs, background updates, and replication. Do not classify an index based solely on a simplified diagram.

### Consistency Failure Modes to Consider

1. **Stale/lagging index:** newly created records do not appear yet when querying the index.
2. **Outdated index values:** a record changed status, yet queries temporarily see the old value.
3. **Deleted records:** the index must remove entries or filter invalid references.
4. **Duplicate/retried events:** if the index is application-maintained, replaying writes must not duplicate results.
5. **Out-of-order changes:** an older-version event must not overwrite a newer state.
6. **Rebuilds:** rebuilding an index requires snapshotting base data while catching up with concurrent changes.

### Payment Status Example

Suppose:

~~~text
Order service:
  Order O1003 status=PAID  (committed)

Global secondary index:
  Query STATUS#PAID does not yet show O1003 due to lag
~~~

The application **must not** conclude "the order is unpaid" simply because it is absent from an eventually consistent index if that decision requires immediate correctness.

A sound design can:

- Use a primary lookup by `orderId` to check authoritative status.
- Use the GSI only for list screens where lag is acceptable.
- Display a refresh/lag timestamp if helpful.
- Restrict transactional decisions from relying on asynchronous read models.

### Proving "Record Does Not Exist" Is Harder Than "Found a Result"

In an eventually consistent index, "not found" can mean:

- The source record truly does not exist.
- The record exists but has not been indexed yet.
- The record belongs to another partition due to a wrong lookup key.
- The index is lagging or rebuilding.
- The item lacks the index key attribute per design.

Thus, **negative lookups** in systems with asynchronous global indexes need explicit rules whenever they affect uniqueness, payments, or authorization.

## 16. Secondary Indexes and System-Wide Uniqueness

**A secondary index is not a unique index by default.**

Suppose a requirement states:

> Within each tenant, a normalized login email may belong to at most one account.

If users are partitioned by `userId`, an index on `email` helps **locate an account**, yet **check-then-create** is not automatically atomic:

~~~text
Client A: query email=an@example.invalid → not found
Client B: query email=an@example.invalid → not found

Client A: create user U1
Client B: create user U2
~~~

Both can succeed without a proper uniqueness mechanism. With an eventually consistent global index, this hazard is even easier to miss.

### Enforcement Mechanisms to Investigate

- **Unique constraint/index** if the DBMS enforces it across the entire required scope.
- **Conditional put** on a normalized email claim key, such as `TENANT#T17#EMAIL#...`.
- **Transaction** coordinating claiming the email key and creating the user if supported by the DBMS.
- An authoritative service holding an **identity registry** and resolving conflicts.

Conceptual key–value example:

~~~text
Key:
  EMAIL#T17#an@example.invalid

Value:
  userId = U1

Operation:
  Create only if key does not exist
~~~

However, if a separate user record must also be written under another key, you must maintain the invariant **registry and user record stay consistent**, via a transaction or an appropriate state/compensation workflow.

**Lookup speed is not a uniqueness guarantee.** Treating a GSI on email as a "one email per person" constraint is a common design mistake.

## 17. A Global Index on a Single Popular Value Can Create a Hot Partition

A potential pitfall is **load concentration on very common secondary values**.

Example index:

~~~text
GSI partition key = status
~~~

With statuses:

~~~text
PAID       → 60% orders
SHIPPED    → 25% orders
NEW        → 10% orders
CANCELLED  → 5% orders
~~~

Most writes/updates and queries funnel into a handful of values. Even though the base table is spread across millions of `customerId` values, a secondary index on `status` can collapse load onto very few logical keys.

### Ways to Mitigate Hotspots

- Include **tenant/shop** in the index key when queries always carry those predicates.
- Add **day/hour buckets** when queries are time-bounded.
- Use **write sharding** on the index key when necessary, then fan-out/merge a known set of shards on reads.
- Use **rollups** when queries only need counts/totals rather than every record.
- Offload large scanning reports to an **analytical store** instead of heating up transactional indexes.

Example:

~~~text
Instead of:
  STATUS#PAID

Consider:
  TENANT#T17#SHOP#S7#STATUS#PAID#DAY#2026-11-14
~~~

If shop S7 still has massive volume in a single day, you may need extra sharding by `hash(orderId)` or narrower buckets. In return, querying across shards/buckets requires merging results and managing pagination.

Never add a random shard suffix without defining how to **read all relevant groups**; write-optimized keys can complicate the read path.

## 18. Must an Index Lookup Fetch Base Source Data?

A secondary index can store:

~~~text
Index key → base primary key
~~~

or:

~~~text
Index key → base primary key + selected projected fields
~~~

In the first case, querying the index only yields record locations; the application or DBMS must **fetch the base record** for details.

In the second case, the index may contain enough data to serve a summary view directly.

### Example Order List Response

The list needs:

~~~json
{
  "orderId": "O1003",
  "createdAt": "2026-11-08T10:20:00Z",
  "status": "PAID",
  "totalMinor": 125000,
  "currency": "VND"
}
~~~

If the index holds only `orderId` and `createdAt`, the backend must query the base table for `status`, `totalMinor`, and `currency`.

With 50 results, that can trigger 50 extra base lookups unless batched or supported natively. If the index projects those fields, extra lookups disappear, but the index grows larger and must update whenever projected fields mutate.

### Index Covering Trade-offs

| Design | Advantages | Drawbacks |
| --- | --- | --- |
| Primary/index keys only | Compact index, fewer field writes | May require fetching source data |
| Index with selected fields | Sufficient for main list screens, fewer fetches/network hops | Increases size and update cost |
| Index copying entire item/document | Convenient for arbitrary queries | Large storage, expensive updates, unnecessary duplication |

Global indexing and query projection are **two separate decisions**: one organizes the lookup path, the other selects returned data. In DynamoDB, index projection configured when creating a GSI/LSI also dictates what data is stored inside the index itself.

## 19. Tenant Boundaries and Security When Using Secondary Indexes

A global index on:

~~~text
paymentReference → orderId
~~~

can locate the right record system-wide, yet it does not verify that the caller **is authorized to view that record**.

In multi-tenant applications, consider:

~~~text
(tenantId, paymentReference) → orderId
~~~

or a domain-appropriate authorization check. However, **putting tenantId in an index key does not replace authentication/authorization**.

Dangerous example:

~~~text
GET /orders/search?paymentReference=P-123

Backend:
  Query global index by paymentReference
  Return order without checking tenant ownership
~~~

If the index resolves an order from another tenant, returning it is a security breach. You must:

- Authenticate the caller.
- Derive tenant/access scope from a trusted identity context.
- Enforce record-level and field-level permissions.
- Bound query size and pagination.
- Never allow callers to pass arbitrary index/query expressions under privileged execution.
- Audit administrative or sensitive data access per policy.

A super-fast index only makes an authorization bug happen faster if permissions are not enforced.

## 20. Choosing Secondary Index, Read Model, or Scan?

An access pattern can have several implementation paths.

| Business condition | Direction to explore | Trade-offs to verify |
| --- | --- | --- |
| Base partition key known, need alternate sort within group | Local index or matching clustering/sort key | Item collection limits and partition size |
| Frequent query by secondary key without base partition | Global index or dedicated table/read model | Write cost, consistency, hot keys |
| High-selectivity secondary predicate, few results | Secondary index supported by DBMS | Fan-out and base-record fetches |
| Query on very common field returning large datasets | Bucketed/rollup table or analytics | Group size, aggregation, operations |
| Full-text search, relevance ranking, flexible filters | Search index/engine | Data sync, permissions, lag |
| Monthly report scanning millions of records | Batch/analytical store | Deadlines, checkpoints, isolating online load |
| Rare secondary lookup needed for incidents | Small index/lookup table if justified | Maintenance cost vs operational risk |
| Strong uniqueness required | Unique constraint or conditional key/transaction | Never substitute eventual secondary lookup |

### A Decision Workflow

~~~text
Start from the access pattern
         │
         ▼
Is the primary partition key known?
         │
   ┌─────┴─────┐
  Yes          No
   │            │
   ▼            ▼
Enough sort/    Stable alternate key
filter inside   and frequent
partition?      queries?
   │            │
   ▼            ▼
Base/LSI/       GSI/read model/
local index     secondary index
   │            │
   └─────┬──────┘
         ▼
Evaluate selectivity, fan-out,
hot keys, consistency, write cost
         │
         ▼
Measure with representative data/load
         │
         ▼
Select design fitting the full workload
~~~

This diagram is **directional guidance**, not an automated DBMS selector. A system may run multiple access paths in parallel if different patterns are important enough.

## 21. End-to-End Design Scenario: Two Order Screens

Suppose a system has two features:

**Screen A — Purchase History**

~~~text
Input:
  tenantId, customerId, cursor

Filter:
  All orders for one customer

Sort:
  createdAt DESC

Output:
  20 orders/page
~~~

**Screen B — Orders to Pack**

~~~text
Input:
  tenantId, shopId, status=PACKING, date range

Filter:
  One shop, one status, date

Sort:
  createdAt ASC

Output:
  50 orders/page
~~~

### 21.1. Using DynamoDB

You might choose:

~~~text
Base table Orders:
  PK = tenant#customer
  SK = createdAt#orderId

GSI ByShopStatus:
  GSI PK = tenant#shop#status#day
  GSI SK = createdAt#orderId
~~~

Then:

- Screen A queries the base table.
- Screen B queries the GSI by shop/status/day.
- When status changes, GSI updates may lag.
- Separate pagination per access path and handling across multiple day buckets are required.
- GSI keys must account for hot shops and status update rates.
- Projection needs enough display fields or a suitable base-fetch step.

If Screen A already uses a time-based base sort key, **do not create an LSI merely to duplicate the exact same sort path**.

### 21.2. Using Cassandra

You might create two read tables:

~~~text
orders_by_customer_month:
  partition = tenant + customer + month
  clustering = createdAt DESC + orderId

orders_by_shop_status_day:
  partition = tenant + shop + status + day
  clustering = createdAt ASC + orderId
~~~

Then:

- Screen A reads relevant monthly buckets.
- Screen B reads daily buckets by shop/status.
- The write path must update/synchronize tables per policy.
- When status changes, stale entries in the old status table must not linger erroneously.
- If event-driven, monitor lag and support retries/rebuilds.

This design **does not call the two tables automatic secondary indexes**; they are query-oriented structures maintained by the application.

### 21.3. Using Sharded MongoDB

Assuming sharding by tenant/customer:

- Screen A can achieve targeted routing when carrying the full matching shard key.
- Screen B lacks customerId, so it may require scatter/gather across shards even if every shard has a secondary index.
- If Screen B's load is very high, re-evaluate the shard key, a read model, or a separate pipeline.
- Do not assume DynamoDB-GSI-style global routing merely from creating `createIndex({shopId, status, createdAt})`.

### 21.4. Takeaway from the Scenario

For the exact same two access patterns, each DBMS leads to a different sound design. The question is not "which is better, LSI or GSI?" but rather:

> **Which query keys are known, how is the source data distributed, and how many data scopes must a query touch to return accurate results?**

## 22. Status Transitions and Their Impact on Indexes

An order moves through:

~~~text
NEW → PAID → PACKING → SHIPPED
~~~

If indexed by `status`, each step can entail:

~~~text
1. Update the source order.
2. Remove/hide the index entry under the old status.
3. Create the index entry under the new status.
4. Synchronize derived data and caches (if any).
~~~

### Questions That Must Be Answered

- Can two rapid consecutive changes be processed out of order by the index?
- If an index update fails, does the system retry?
- May an admin screen show stale status for a few seconds?
- Does deleting a source order properly remove its index entry?
- Is there a way to compare counts/records between source and index?
- During a rebuild, can live changes still be ingested?

If the index is maintained internally by the DBMS, guarantees depend on the DBMS itself. If it is a self-maintained read model, the application team must design these rules explicitly.

### Do Not Confuse "Index Order" with "Event Ordering"

An index sorted by `createdAt` does not solve **status update ordering**. The index orders query output by a field, whereas "accept only the latest version" requires versioning/conditional updates and a synchronization policy.

## 23. Designing With Many Indexes: When Is the Cost No Longer Worth It?

Suppose each item has these read paths:

~~~text
orders_by_customer
orders_by_shop_status
orders_by_payment_reference
orders_by_delivery_city
orders_by_campaign
orders_by_support_phone
orders_by_refund_status
~~~

Not every filter justifies creating a GSI or auxiliary table.

### Reasons to Limit Index Count

- Every index adds proportional storage and write work.
- DBMSs impose index count limits and differing feature constraints.
- Some query paths use low-cardinality or unstable fields.
- Rare queries can be served via admin/batch tools.
- Sensitive data should not be duplicated into too many stores.
- Schema changes require updating many indexes/read models.

### A Prioritization Matrix

| Pattern | Frequency | Latency constraint | Selectivity | Evaluation hint |
| --- | --- | --- | --- | --- |
| Order history by customer | High | Low | Per customer | Primary access path |
| Orders to pack by shop | High | Low | Shop + status + day | Dedicated GSI/read model |
| Lookup by payment reference | Low but urgent | A few seconds | Very high | Secondary lookup may be justified |
| Search orders by keywords in support notes | Low | Moderate | Full-text | Search/admin store |
| Revenue by region over 3 years | Monthly | Batch deadline | Broad scan | Analytics/rollup |

This is only an **illustrative evaluation**; final decisions must rely on real data distribution, traffic, latency, security, and consistency guarantees.

## 24. Measuring and Validating an Index in a Real Environment

Never decide from diagrams alone. Measure the index on representative data and load.

### Key Metrics to Watch

| Metric | Meaning |
| --- | --- |
| Shards/partitions/nodes involved | Shows **fan-out** |
| Keys/index entries examined | Breadth of index traversal |
| Base records/documents fetched | Whether source fetches follow index lookup |
| Rows returned | Actual result set size |
| Latency p50/p95/p99 | Query experience across load levels |
| Read/write capacity or I/O | Resource consumption |
| Index storage size | Storage and cache footprint |
| Write latency when updating indexed fields | Impact on write path |
| Index replication/update lag | Freshness of secondary data |
| Hot partitions and throttling | Signs of skewed key distribution |
| Background build/rebuild duration | Operability and recovery capability |

### Breakdown by DBMS

**MongoDB:** inspect `explain` plans, documents/index keys examined, whether scatter/gather occurs on sharded clusters, and the role of the shard key.

**DynamoDB:** measure Queries on base/LSI/GSI, consumed capacity, throttling, latency, hot partitions, and visibility lag after base updates. Remember GSIs lack strongly consistent reads.

**Cassandra/ScyllaDB:** inspect tracing/metrics, partition counts, coordinator latency, nodes involved, index effectiveness, compaction, and read/write load.

Do not run heavy index builds or stress tests directly on production without impact assessment. This material is for **design and validation**, not advice to alter live configuration blindly.

### A Useful Comparison Exercise

For the same workload:

~~~text
Q1: Find 50 latest PAID orders for one shop
Q2: Find PAID orders across all shops in one tenant
Q3: Find one order by payment reference
~~~

Check:

1. Are the routing keys known for each query?
2. How many partitions must each query contact?
3. How many index entries are examined to return 50 results?
4. Must base records also be fetched?
5. Does the index update fast enough for required freshness?
6. How much does write cost grow with the added index?

If you can answer those six questions, you have gone far beyond simply reading the labels "local" or "global."

## 25. Common Design Mistakes

| Mistake | Why it is wrong | Proper approach |
| --- | --- | --- |
| Thinking a local index only works on a single physical machine | Locality can mean per-partition, per-shard, or per-node depending on DBMS | Define the exact local boundary |
| Thinking a global index sits on a single machine | A global access path can itself be partitioned | Examine the index's partition key |
| Treating every secondary index as a DynamoDB-style GSI | Different systems have different indexing mechanics | Analyze the specific implementation |
| Creating an index on `status` and assuming shop/status/time queries are fast | Lacks proper grouping key and sort order | Design from the full query shape |
| Using Cassandra 2i/SAI while ignoring the partition key | Can still fan out or scan broadly | Measure distributed queries; consider query tables |
| Creating a MongoDB secondary index and assuming `mongos` routes to one shard | The router relies on the shard key and routing metadata | Check targeted vs scatter/gather execution |
| Using a DynamoDB GSI to confirm a just-written record exists | GSIs are eventually consistent | Use an authoritative source/read path with suitable guarantees |
| Using a GSI on email as a unique constraint | GSIs do not enforce uniqueness | Conditional keys, transactions, or unique constraints |
| Making a GSI partition key a single very common value | Hot partition, low selectivity | Combine tenant/shop/buckets or another strategy |
| Choosing `ALL` projection for every GSI | Index bloat, higher write/storage cost | Project only fields required by access patterns |
| Assuming projecting fewer fields always lowers read cost | Cost follows DBMS billing/I/O rules, not just response size | Measure consumed capacity, fetches, and I/O |
| Looking only at read latency without measuring the write path | Adding indexes can slow writes | Evaluate the entire workload |
| Forgetting to clean up old index entries when status changes | Incorrect lists, duplicates, or stale statuses | Design accurate source-to-index synchronization |
| Omitting tenant scope checks | Risk of data leakage | Authentication, authorization, and query scoping |
| Calling a cluster-wide scan a global index | A global query may not use an independently partitioned index | Distinguish physical routing paths |

## 26. Practice Exercises

### Exercise 1 — Identifying Local vs Global

A system has two logical structures:

~~~text
Base:
  partitionKey = customerId
  sortKey      = orderId

Index A:
  partitionKey = customerId
  sortKey      = createdAt

Index B:
  partitionKey = shopId#status
  sortKey      = createdAt
~~~

In **DynamoDB terms**, which index matches the LSI concept and which matches the GSI concept? Why?

**Hint:** A keeps the base partition key and changes the sort key; B introduces a new partition key. Note that in DynamoDB an LSI must be created with the table and has different constraints from a GSI.

### Exercise 2 — Cassandra and Missing Partition Keys

A Cassandra table stores orders by `(tenantId, customerId)` clustered by time. An administrator wants to list all `FAILED` orders for the day.

Explain why an index on `status` alone does not guarantee a fast query; propose an appropriate table/read model.

**Hint:** the query lacks `customerId`, risking fan-out. Consider key `tenant + status + dayBucket`, time clustering, and maintenance cost when status changes.

### Exercise 3 — MongoDB Per-Shard Secondary Indexes

A MongoDB collection is sharded by `(tenantId, customerId)`. It has the index:

~~~javascript
db.orders.createIndex({
  shopId: 1,
  status: 1,
  createdAt: -1
});
~~~

Query:

~~~javascript
db.orders.find({
  shopId: "S7",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(50);
~~~

Why may it still have to query multiple shards? At which step does the secondary index help?

**Hint:** it lacks the shard key for `mongos` to do targeted routing. The index can reduce work on each shard but does not create a global routing key.

### Exercise 4 — Read-After-Write on a GSI

An order just transitioned to `PAID` in the DynamoDB base table. An API reads the `ByShopStatus` GSI and does not see it yet. Did the DBMS write fail? Where should the payment confirmation API read from?

**Hint:** GSIs are updated asynchronously with eventual consistency. Do not infer a source write failure; use an authoritative read path with appropriate guarantees.

### Exercise 5 — Hot Key by Status

90% of orders in a system have `status=COMPLETED`. A GSI is partitioned solely by `status`. Predict the load-distribution issues that may arise, and propose a key-splitting scheme that accounts for actual queries.

**Hint:** add tenant/shop/time buckets or shards if needed, while accounting for query paths and merging groups on reads.

### Exercise 6 — GSI Projection

A list screen needs only `orderId`, `createdAt`, `status`, and `totalMinor`. A new GSI currently contains only keys.

Which additional attributes should be projected? When viewing full details, which path should be read? Which costs increase if `ALL` is chosen for every index?

**Hint:** `INCLUDE` the fields needed for the list under an appropriate design, and read full details from the base table; balance index size against write cost.

### Exercise 7 — Tenant-Wide Uniqueness

You create a GSI `emailNormalized → userId`. Two concurrent requests create users with the same email. Why can "Query the index; if absent, Put user" fail to preserve uniqueness?

**Hint:** check-then-act is not atomic; GSIs can be eventually consistent. A conditional claim key or appropriate transaction/constraint is needed.

### Exercise 8 — Choosing Between GSI and Batch

A month-end report finds all `REFUNDED` orders over three years; it does not need instant results, has a one-hour deadline, and may scan millions of records. Would you create a global index solely to run that report?

**Hint:** you cannot decide from frequency alone. Consider dataset size, deadline, selectivity, index maintenance cost, online load, batch/analytics options, and reconciliation.

### Exercise 9 — Evaluation Metrics

Two designs have the same `p95 = 80ms` on test data. Design A queries 12 shards with few index entries per shard; Design B queries 1 index partition, but that key is very hot.

What else should you measure before choosing one design?

**Hint:** p99 under peak, fan-out, throughput, hot partitions/throttling, write cost, index size, lag, and per-key request distribution.

### Exercise 10 — Classify Statements

State whether each statement is true or false and explain why:

1. "A DynamoDB LSI can change the base table's partition key."
2. "A DynamoDB GSI allows strongly consistent reads if enabled."
3. "A global secondary index is always stored on a single central node."
4. "A query on sharded MongoDB can scatter/gather even when every shard has a matching index."
5. "Secondary indexes can increase write cost."
6. "Having an index on email means the system already guarantees unique emails."

**Hint:** respectively false, false, false, true, true, false.

## 27. Checklist When Designing a Secondary Access Path

You can use the following template in design documents:

~~~yaml
accessPattern:
  id: ORD-R-BY-SHOP-STATUS
  actor: "Shop operations dashboard"
  goal: "List newest PAID orders for one shop"
  inputs:
    - tenantId
    - shopId
    - status
    - timeRange
    - pageCursor
  sort: "createdAt DESC, orderId DESC"
  outputFields:
    - orderId
    - status
    - createdAt
    - totalMinor
  pageSize: 50
  consistency: "Define tolerated index lag"
  latencyTarget: "TBD"
  peakRps: "TBD"

dataLayout:
  sourcePartitionKey: "tenantId + customerId"
  proposedIndexScope: "Global alternate access path"
  indexPartitionKey: "tenantId + shopId + status + dayBucket"
  indexSortKey: "createdAt + orderId"
  indexProjection: "Minimal fields used by list"

risks:
  - "Hot shop/status/day keys"
  - "Source/index update lag"
  - "Status changes require index maintenance"
  - "Pagination across time buckets"
  - "Tenant authorization"
  - "Write amplification"

verification:
  - "Inspect query routing and fan-out"
  - "Measure keys examined and base fetches"
  - "Measure p95/p99 under peak load"
  - "Measure index storage and write cost"
  - "Check read-after-write expectations"
  - "Exercise migration/rebuild strategy"
~~~

This is an **illustrative specification template**, not an automatic index configuration for any DBMS. Unknown fields like `TBD` must be investigated; index design should be driven by real workloads, not just field names.

## 28. Summary

To distinguish **local secondary indexes** and **global secondary indexes** in NoSQL, remember:

1. **Secondary indexes add lookup paths on attributes other than the primary key.** They do not automatically make every filter, sort, and pagination query efficient.
2. **Locality must be defined per DBMS.** DynamoDB LSIs keep the base table's partition key; traditional per-node Cassandra indexes and per-shard MongoDB indexes follow different mechanisms.
3. **A global index is an access path broader than or independent of source partitions**, not a structure sitting on a single machine. DynamoDB GSIs are a clear example of indexes with their own partition keys.
4. **A global query is not the same as a global index.** In sharded MongoDB or search engines, a cluster-wide query can execute via local indexes and scatter/gather.
5. **Indexes must match the query shape.** Tenant, shop, status, time range, ordering, and pagination all shape index key choices. Indexing a low-cardinality field alone risks hotspots and huge result sets.
6. **Fast reads carry write and synchronization costs.** Secondary indexes consume storage, cause write amplification, and can introduce lag; DynamoDB GSIs support only eventually consistent reads.
7. **Indexes do not automatically enforce business correctness.** Uniqueness, authorization, payment state, and strongly consistent data must be protected by appropriate mechanisms.
8. **Evaluate via fan-out and execution plans.** Know how many shards/partitions a query touches, how many index entries it scans, how many base records it fetches, and how it impacts the write path.

**Practical rule:** before choosing a local or global secondary index, identify **the query's input keys**, **how source data is partitioned**, **how the index is routed and updated**, and **the required result guarantees**. Under the same label "secondary index," different NoSQL architectures make very different trade-offs.
