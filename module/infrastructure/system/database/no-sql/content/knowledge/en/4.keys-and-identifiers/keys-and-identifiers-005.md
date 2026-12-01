# Distinguishing Access Keys, Partition Keys, and Sort Keys

## 1. Why are these three keys easily confused?

When designing NoSQL data, the word **key** shows up in different contexts: "fetch the order by key," "pick a partition key to distribute load," "use a sort key to list orders chronologically." These three usages are related, yet they answer **three different questions**:

1. **Access key:** What information does the application already know to locate the exact data it needs to read or write?
2. **Partition key:** What information does the system use to identify the data group and route requests to wherever serves that group?
3. **Sort key:** When multiple records belong to the same group, what information determines ordering or enables range queries?

Understanding each key's role helps align the data model with how the application reads and writes, avoids unnecessary scans, and exposes risks of a data group growing too large or too hot.

> **Lesson scope:** This is a general NoSQL mental model. Terms like *partition key*, *sort key*, *clustering column*, *shard key*, and *primary key* have product-specific meanings and guarantees. Never treat them as completely interchangeable synonyms.

### After this lesson, you will be able to:

- Separate **application-level identifiers** from **keys used to distribute data**.
- Recognize that a sort key only establishes ordering within **the scope defined by the model/product**, not an automatic global order.
- Design a key pair serving the query "what are a customer's newest orders?".
- Recognize when you need a composite key, secondary index, extra lookup table, or a changed access pattern.
- Read documentation for DynamoDB, Cassandra, MongoDB, and Redis without projecting one engine's API onto another.

## 2. Defining the three roles through an example

Suppose a sales service has these orders:

| orderId | customerId | createdAt (UTC) | status | total |
|---|---|---|---|---:|
| O-101 | C-42 | 2026-11-14 09:00 | PAID | 180.000 |
| O-102 | C-42 | 2026-11-14 10:15 | PENDING | 220.000 |
| O-103 | C-42 | 2026-11-14 11:30 | PAID | 90.000 |
| O-104 | C-77 | 2026-11-14 10:45 | PAID | 310.000 |

The application needs two features:

- **Q1:** fetch an order by `orderId`.
- **Q2:** fetch the 20 newest orders for customer `customerId`.

For Q1, `orderId = O-103` can be the natural **access key**: the application knows the order code and wants a single result.

For Q2, `customerId = C-42` is the input selecting **that customer's group of orders**. If you design a per-customer storage structure, `customerId` can act as the **logical partition key**; `createdAt` combined with `orderId` can act as the **sort key** to retrieve the newest orders while preventing collisions when two orders are created at the same timestamp.

Illustrative modeling:

~~~text
Partition key: customerId = "C-42"

    Sort key                          Value
    -------------------------------------------------------
    "2026-11-14T09:00:00Z#O-101"      {status: PAID, ...}
    "2026-11-14T10:15:00Z#O-102"      {status: PENDING, ...}
    "2026-11-14T11:30:00Z#O-103"      {status: PAID, ...}

Partition key: customerId = "C-77"

    Sort key                          Value
    -------------------------------------------------------
    "2026-11-14T10:45:00Z#O-104"      {status: PAID, ...}
~~~

This diagram shows **logical key grouping**, not that each group lives on its own disk or machine. In many systems, many partition key values share the same physical partition; conversely, a large group may be organized or split internally by the engine's own mechanisms.

## 3. Access key: what the application uses to find data

**Access key** is an application-design term for the information known at operation time. It can be a single identifier, a composite key, or a set of conditions for which the system provides an efficient lookup path.

Examples:

~~~text
getOrderById(orderId = "O-103")
getCartByUserId(userId = "U-12")
getSessionByToken(sessionId = "s_a9...")
listOrdersByCustomer(customerId = "C-42")
getOrderByCustomerAndTime(customerId = "C-42", createdAt = ...)
~~~

These input parameters are business facts. They do not automatically determine how many partitions, which key columns, or which indexes the database will use.

### 3.1. Unique identifiers and query keys are not always the same

An order may be uniquely identified by `orderId`, yet the purchase history screen queries by `customerId` and `createdAt`. If the storage model is optimized only for `orderId` lookups, the order history feature may lack an efficient read path.

Distinguish between:

- **Business identifier:** e.g., order code `O-103`, which may need to be system-wide unique.
- **Actual lookup key:** e.g., the pair `customerId` and `createdAt#orderId` serving order history.
- **Record identifier within a storage structure:** could be `orderId` or a composite key depending on the model.

Thus, "an order has a unique ID" **does not prove** that querying by ID will be efficient across every storage layout, nor does it prove `orderId` must be the partition key.

### 3.2. An access key can consist of multiple fields

If the application knows `tenantId` and `customerId`, it can design an application-level composite identifier:

~~~text
tenantId = "T-7"
customerId = "C-42"

accessKey = ("T-7", "C-42")
serializedKey = "TENANT#T-7#CUSTOMER#C-42"
~~~

String concatenation is a **key encoding convention**; it does not mean the database automatically understands the two fields as separate partition key components. Some products accept multiple separate key fields; some accept a single string; others use entirely different key structures.

### 3.3. Do not confuse key-based access with post-read filtering

Example: the application needs "the 20 newest paid orders for C-42."

- If the index/key supports filtering by `customerId` and chronological order, the database can read a relatively narrow region and then apply the `status` predicate.
- If there is only an index on `orderId`, the application might have to scan many orders to find matches.
- If `status` is a filter **applied after reading**, it does not necessarily reduce the number of records or bytes the database must read.

"The API supports filtering" is a product feature. **"The filter is used for routing and reducing read cost"** is a separate question that must be verified against documentation and query plans.

## 4. Partition key: used for grouping and routing

In distributed databases, data must be placed at specific serving locations. A partition key is the information the storage model or engine uses to **determine the logical partition and routing target**.

High-level mental model:

~~~mermaid
flowchart TD
    Q["Application sends request with key"] --> R["Identify partition key"]
    R --> P["Routing mechanism: hash/token/range..."]
    P --> A["Serving group or partition A"]
    P --> B["Serving group or partition B"]
    P --> C["Serving group or partition C"]
    A --> X["Read/write and return result"]
    B --> X
    C --> X
~~~

This diagram illustrates the idea only: exact routing, replication, replica counts, failover, and physical placement depend on the product.

### 4.1. A partition key does not mean "one physical partition"

Suppose you pick `customerId` as the partition key. This does not mean each customer gets a dedicated machine or file. The engine may map thousands of partition key values onto the same physical partition. Physical locations can also change when adding/removing nodes or rebalancing load.

Separate three concepts:

| Component | Meaning |
|---|---|
| **Partition key value** | The logical value of the record/group, e.g., `C-42` |
| **Logical partition** | The subset of data defined by the model and query rules |
| **Physical partition / shard / node** | Deployment and resource-allocation unit managed by the system |

Some products use the word *partition* with specific nuances, so read that product's exact definition.

### 4.2. Partition keys affect load distribution

If most requests concentrate on a single key value—such as `customerId = "super-customer"`—that data group can become a **hot partition / hot key**. A multi-node cluster cannot automatically fix this if the access pattern hammers the same spot.

Similarly, a partition key with very few distinct values—such as `status ∈ {PENDING, PAID, CANCELLED}`—can funnel massive data volume into a handful of groups. Still, you cannot judge solely from distinct value count (*cardinality*) while ignoring traffic skew, record sizes, physical splitting mechanics, and engine auto-balancing.

Evaluation questions:

1. How many distinct partition key values exist in production data?
2. How many reads/writes, what data size, and what growth rate does each value experience?
3. Which keys are hot spots? Does load skew heavily over time or by tenant?
4. How does the system handle physical partitioning, replication, splitting, and throughput limits?
5. When changing keys to spread load, how expensive do queries become if they must gather results from multiple groups?

### 4.3. Single vs. composite partition keys

Sometimes you need both `tenantId` and `customerId` as the logical partition key:

~~~text
Partition key = (tenantId, customerId)
~~~

Or the application encodes them into one attribute:

~~~text
Partition key = "TENANT#T-7#CUSTOMER#C-42"
~~~

These two forms are **only equivalent in the idea of data grouping**; syntax, comparison order, hashing behavior, and query predicates can differ. Never assume you can query by `customerId` while omitting `tenantId` just because both sit inside a composite key.

## 5. Sort key: used for ordering within a group

**Sort key** typically describes the key component that distinguishes and orders items **within the same partition key value**. Equivalent terms in some engines are *clustering key/column* or *range key*.

For customer order history:

~~~text
PK = CUSTOMER#C-42

SK = ORDER#2026-11-14T09:00:00Z#O-101
SK = ORDER#2026-11-14T10:15:00Z#O-102
SK = ORDER#2026-11-14T11:30:00Z#O-103
~~~

If the engine supports ordering and range queries on the sort key, the application can:

- fetch an item knowing both partition key and sort key;
- fetch items belonging to `C-42` within a time range;
- read in ascending or descending sort-key order;
- fetch the first N items in order and paginate.

**A sort key does not automatically sort the entire database.** Groups for customers `C-42` and `C-77` route by separate partition keys. If you want "the 20 newest orders across all customers," you cannot assume a sort key and a single command give you an efficient global order.

### 5.1. Data order depends on type and encoding

A string and a number do not always sort the same way:

~~~text
Character-based string order (illustrative):
"1", "10", "2"

Numeric order:
1, 2, 10
~~~

If embedding numbers inside a string sort key while expecting numeric ordering, you may need fixed-width zero-padding:

~~~text
SEQ#000001
SEQ#000002
SEQ#000010
~~~

For timestamps, you can use UTC ISO 8601 **standardized to identical precision and timezone** if the engine sorts strings compatibly:

~~~text
2026-11-14T09:00:00.000Z
2026-11-14T10:15:00.000Z
2026-11-14T11:30:00.000Z
~~~

If timestamps vary in precision or format, string comparison may diverge from real chronological order. On some engines, the sort key uses a native timestamp or integer type instead of strings, changing sort semantics.

### 5.2. Sort keys should be distinct enough to avoid overwrites

If you use only `createdAt` as the sort key in `(customerId, createdAt)`, two orders created at the exact same instant collide on the full key. One fix is appending the order ID as a tie-breaker:

~~~text
PK = CUSTOMER#C-42
SK = 2026-11-14T10:15:00.000Z#ORDER#O-102
~~~

However, concatenation requires rules for escaping, length, formatting, and uniqueness. In engines supporting multiple clustering columns, timestamp and order ID can stay in separate columns. The key takeaway is that **uniqueness of the full key** must be ensured for the actual storage structure.

### 5.3. Sort keys can encode entity types

Some designs use prefixes to group different record types within the same partition:

~~~text
PK = USER#42

SK = PROFILE#MAIN
SK = ADDRESS#HOME
SK = ORDER#2026-11-14T10:15:00Z#O-102
SK = ORDER#2026-11-14T11:30:00Z#O-103
~~~

If the engine supports prefix queries on the sort key, you can fetch only the `ORDER#...` subset. This is **a modeling pattern for engines with string sort keys and matching query APIs**; not all key–value stores support `begins_with`, prefix scans, or identical sort semantics.

## 6. Relationship between the three key types

### 6.1. Core comparison table

| Perspective | Access key | Partition key | Sort key |
|---|---|---|---|
| Question answered | "What does the application know to retrieve data?" | "Which group must requests route to?" | "Which record, and in what order within the group?" |
| Design layer | Application APIs and access patterns | Storage and data distribution model | Item/row model, ordering, and range queries |
| Common form | One ID, multiple IDs, or predicate tuple | One or more attributes, sometimes encoded together | Timestamp, sequence number, secondary ID, or composite key |
| Scope | Per business operation | Per group/partition defined by the product | Typically within a single partition key value |
| Primary impact | Can data be accessed directly? | Load balancing, data co-location, and fan-out cost | Ranges, ordering, and intra-group uniqueness |
| Mandatory? | Every app needs a way to locate data, though not always named a key column | Product/model dependent; distributed stores have a routing mechanism | Optional; some stores use a single key only |

### 6.2. One field can play multiple roles

Consider a table with only `orderId` as its partition key and no sort key. Here, `orderId` is simultaneously the business identifier, the access key for Q1, and the partition key under that model.

In another structure:

~~~text
PK = CUSTOMER#C-42
SK = ORDER#2026-11-14T11:30:00Z#O-103
~~~

The pair `(PK, SK)` serves as the item's primary key, while `customerId` is the partitioning component, `createdAt#orderId` is the sorting component, and `orderId` remains the order's business ID.

Even the term "primary key" can mean **a single field** or **a partition key + sort/clustering key pair** depending on the database. Always inspect the schema and engine docs instead of guessing from terminology.

### 6.3. How do their relationships flow?

~~~mermaid
flowchart TD
    A["Business need / API"] --> B["Known access inputs"]
    B --> C{"Efficient read path exists?"}
    C -->|Yes| D["Choose key and index structure"]
    C -->|No| E["Design additional access pattern / index"]
    E --> D
    D --> F["Partition key: routing and grouping"]
    D --> G["Sort/clustering key if any: intra-group ordering"]
    F --> H["Read/write per product guarantees"]
    G --> H
~~~

You cannot choose a sound partition key and sort key before knowing what the application reads, what it writes, and how data is distributed.

## 7. Complete design example with order history

Suppose a multi-tenant system must support:

| Query | Known inputs | Expected result |
|---|---|---|
| Q1: Order details | `tenantId`, `orderId` | A single order |
| Q2: Purchase history | `tenantId`, `customerId` | 20 newest orders with pagination |
| Q3: Orders in a date range | `tenantId`, `customerId`, start/end dates | Chronological list |
| Q4: Tenant's pending orders | `tenantId`, `status` | Multiple orders needing processing |

### 7.1. Customer-based Q2/Q3 access path

A conceptual model:

~~~text
PK = TENANT#<tenantId>#CUSTOMER#<customerId>
SK = ORDER#<utc-created-at>#<orderId>

Example:
PK = TENANT#T-7#CUSTOMER#C-42
SK = ORDER#2026-11-14T11:30:00.000Z#O-103
~~~

The partition key includes tenant and customer to group history within the right scope. The sort key includes timestamp and ID to order and disambiguate orders.

Pseudo-query:

~~~text
QUERY(
  partitionKey = "TENANT#T-7#CUSTOMER#C-42",
  sortKeyPrefix = "ORDER#",
  sortDescending = true,
  limit = 20,
  cursor = optionalCursor
)
~~~

This is **intent-illustrating pseudo-code**. Not every database supports prefixes, descending scans, cursors, or limits in this exact form. With multi-component encoded sort keys, reverse ordering must match the product's actual sort behavior.

### 7.2. Q1 may not work on Q2's structure

When the API knows only `orderId = O-103` without `customerId`, it **cannot construct Q2's PK**. Thus, it lacks the full key needed for direct lookup.

Common options:

- Maintain a primary structure or lookup table keyed by `(tenantId, orderId)`.
- Add a secondary index for `orderId` lookups if the database supports it and meets required guarantees.
- Adjust the API contract to pass `customerId` if genuinely appropriate for business and security.
- Maintain two data projections for two access patterns, with an explicit synchronization mechanism.

Never "solve" this by scanning every customer to find one order ID. That defeats key-based access.

### 7.3. Q4 is a different access pattern

To fetch all `status = PENDING` orders in a tenant, a customer-based partition key provides no direct access path. You can create a status-keyed index or a dedicated queue/processing stream.

Using `status` alone as a partition key has low cardinality and concentrated writes, risking hot spots. One avenue to explore is splitting by tenant, time, bucket, or an appropriate distribution attribute. Each split affects query fan-out and result merging. There is no universal "pick partition key X and it always works" formula across all workloads.

### 7.4. Fast reads do not eliminate data maintenance costs

If you store two structures:

~~~text
ordersById:
  (tenantId, orderId) -> order

ordersByCustomer:
  (tenantId, customerId, createdAt, orderId) -> order summary
~~~

then changing `status` requires updating data in the appropriate places. You must designate a source of truth, an update mechanism, retry handling, partial-failure recovery, deletion rules, and replication consistency semantics.

Database-managed secondary indexes solve part of this, though transaction boundaries and index update propagation latency still must be verified per product.

## 8. Looking at specific NoSQL products

The concepts above form a mental framework. Exact names and syntax **differ by database**.

### 8.1. Amazon DynamoDB: partition key and sort key in the primary key

A DynamoDB table can use a **simple primary key** (partition key only) or a **composite primary key** (partition key and sort key).

Example `OrdersByCustomer` table:

~~~text
Partition key (PK): TENANT#T-7#CUSTOMER#C-42
Sort key (SK):      ORDER#2026-11-14T11:30:00.000Z#O-103
Attributes:         orderId, status, total, ...
~~~

In a composite-key table, the `(PK, SK)` pair uniquely identifies an item. A typical `Query` requires an equality predicate on the partition key; you may add a sort key condition to narrow the range and control scan direction per API capabilities. When both PK and SK are known, you can fetch directly by full key. When only `orderId` (a non-key attribute) is known, you cannot directly use `GetItem`.

A **global secondary index (GSI)** can define its own partition/sort key to serve another access pattern, though index update behavior, consistency, and cost must be checked in current documentation. `FilterExpression` is not a key condition; in DynamoDB, filters run after `Query` or `Scan` reads items, so filters do not avoid initial read capacity consumption.

Illustrative request format:

~~~json
{
  "TableName": "OrdersByCustomer",
  "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#T-7#CUSTOMER#C-42"},
    ":prefix": {"S": "ORDER#"}
  },
  "ScanIndexForward": false,
  "Limit": 20
}
~~~

This shows low-level DynamoDB API payload style for illustration; production code must follow SDK conventions, schemas, and pagination handling. When a filter is active, `Limit` caps items evaluated rather than guaranteed items returned; follow the service's pagination token mechanism.

### 8.2. Apache Cassandra: partition key and clustering columns

In Cassandra/CQL, a table has a **primary key** consisting of a partition key and optional clustering columns. Clustering columns define row ordering **within a partition** according to table configuration.

Example:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id uuid,
    status text,
    total bigint,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Schema interpretation:

- `(tenant_id, customer_id)` wrapped in parentheses inside the primary key is the **composite partition key** in CQL syntax; both components together determine the partition.
- `created_at` and `order_id` are **clustering columns**, distinguishing and ordering rows within the partition as declared.
- The full primary key value uniquely identifies a row in the table.

Example customer query:

~~~sql
SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE tenant_id = 'T-7'
  AND customer_id = 'C-42'
LIMIT 20;
~~~

The table is configured with `created_at DESC` ordering inside the partition. If the application needs different sorting or filtering, check Cassandra's query restrictions; you cannot arbitrarily `ORDER BY` any column, sort across multiple partitions, or apply arbitrary filter predicates without heavy overhead.

A table designed for Q2 may not optimize Q1. Cassandra is typically modeled around specific queries; creating extra tables/access paths carries synchronization costs and consistency trade-offs.

### 8.3. MongoDB: `_id`, shard key, and sort indexes are distinct concepts

In MongoDB, a document's `_id` serves as its unique identifier within a collection. However, in a sharded cluster, the **shard key** is a separate configuration used to distribute and route data. The shard key can differ from `_id`; uniqueness guarantees in sharded collections must be checked against index/shard-key rules for the specific MongoDB version.

Query sorting is typically requested via `sort` and supported by an appropriate index, for example:

~~~javascript
db.orders.createIndex({ tenantId: 1, customerId: 1, createdAt: -1 });

db.orders
  .find({ tenantId: "T-7", customerId: "C-42" })
  .sort({ createdAt: -1 })
  .limit(20);
~~~

In this example:

- `tenantId` + `customerId` are the application's query predicates.
- The index supports filtering and ordering when chosen by the query planner.
- It **does not automatically mean** these fields are the shard key.
- `createdAt` in an index is not a "sort key" with the exact same API/semantics as a DynamoDB composite primary key's sort key.

Evaluating performance requires checking execution plans, actual data, and cluster topology. When a query cannot target a specific shard, it may need to scatter-gather across multiple shards depending on query shape and routing.

### 8.4. Redis: keys in the keyspace and slot distribution

With Redis, applications often access data directly by key:

~~~redis
SET order:O-103 "{\"status\":\"PAID\"}"
GET order:O-103
~~~

In a Redis Cluster, hash slots determine where keys route; **there is no mandatory internal sort key per item like DynamoDB's composite primary key**. The prefix `order:` is purely an application naming convention and creates neither ordering nor time-range queries on its own.

Redis offers specialized data structures and commands for other goals—such as **sorted sets** using scores to maintain order; using one as a chronological order list requires designing and maintaining that structure explicitly. Behaviors like hash tags, multi-key commands, TTL, persistence, and cluster constraints must be verified against Redis documentation for your deployment.

### 8.5. Cross-engine comparison table to prevent false equivalence

| Product / model | Common access key | Distribution / grouping component | Ordering-related component | Key limitations to remember |
|---|---|---|---|---|
| DynamoDB | Item key, `Query` by key or index | Table/index partition key | Sort key if defined | Sort key is optional; `Query` requires PK equality plus SK conditions |
| Cassandra | Primary key or `WHERE` pattern matching table design | Single- or multi-column partition key | Clustering columns | Ordered within partition; arbitrary queries are restricted |
| MongoDB | `_id` and indexed predicates | Shard key when sharded | Sort + matching index | `_id`, shard key, and indexes are distinct concepts |
| Redis | Key name in the keyspace | Cluster slot derived from key per Redis Cluster rules | Application-chosen structure, e.g., sorted set | No mandatory sort key for every key |

There is no universal equivalence `"DynamoDB sort key = MongoDB indexed field = Cassandra clustering key = Redis key suffix"`. They all help **reason about access and ordering**, yet each carries a distinct contract.

## 9. Common key design mistakes

### 9.1. Using a convenient access key as a partition key without measuring distribution

A team picks `status` as the partition key because APIs often filter by status. Because `status` has only a few values and `PENDING` absorbs most writes, it becomes a hot spot. You must inspect real request distributions, items per group, and product capacity limits.

An alternative like `tenantId#day#bucket` may distribute load better, at the cost of fanning out across buckets for "all PENDING orders." A good key serves **both access and load distribution**, not just one.

### 9.2. Using a timestamp as a sort key while forgetting uniqueness

Two orders can arrive in the same millisecond. If `(PK, SK)` must be unique and `SK = createdAt`, the second write can conflict with or overwrite the first depending on engine semantics. Append a distinguishing ID or use an appropriate unique sequence tie-breaker.

### 9.3. Assuming colon-delimited key names create queryable ordering

Key names like:

~~~text
order:C-42:2026-11-14T09:00:00Z
order:C-42:2026-11-14T10:15:00Z
~~~

look sorted visually, but do not prove the database can query by prefix, scan ranges, and return ordered results. Distinguish **naming conventions** from **actual index/sort mechanics**.

### 9.4. Ordering within a partition when needing a global list

If keys partition by customer, fetching the newest orders for **one customer** is convenient. However, fetching "the 100 newest orders system-wide" usually requires another access pattern, an aggregate index/table, or an analytics pipeline. Per-group sort keys do not give a free global sort.

### 9.5. Fetching many items and post-filtering while thinking it is optimized

Suppose PK is `customerId` and SK is timestamp. The app wants the 20 newest `PAID` orders and filters after reading. If a customer has very few `PAID` orders, it may read far more items than expected to gather 20 matches. For engines with server-side filters, check whether filtering happens before or after reading/index lookup and how read costs are billed.

### 9.6. Using a composite key while querying without a required component

If the model groups by `(tenantId, customerId)` and the API only receives `customerId`, you cannot directly query that group. Options include requiring the tenant from authenticated context, maintaining another lookup path, or redesigning the partition key. Never drop tenant isolation from keys if it weakens organizational data separation.

### 9.7. Confusing the partition key with the uniqueness mechanism

A partition key groups and routes data, yet **not every model requires the partition key alone to be unique**. In composite-key models, many items share PK and differ by SK; the full key pair identifies a unique item. Secondary indexes follow their own uniqueness rules.

### 9.8. Forgetting that changing a key is a data migration

Changing `customerId` to `customerId#month` can mean rewriting data, building new indexes, updating APIs, and reading both old and new schemas during transition. Because key structure sits on the fundamental access path, changing keys is usually much harder than changing a value field. Plan historical data handling, backfills, dual-read/dual-write if necessary, completeness checks, and retiring the old path.

## 10. Choosing a partition key requires balancing load and query scope

A partition key can satisfy functional requirements yet perform poorly as traffic scales. Compare these options for orders:

| Partition key choice | Well-supported queries | Risks / trade-offs |
|---|---|---|
| `orderId` | Read order by ID | Customer history needs another lookup path |
| `customerId` | Single customer's history | Huge or hyper-active customers can create hot groups |
| `tenantId#customerId` | Tenant isolation, customer history | API must know tenant; huge customers can still run hot |
| `tenantId#customerId#yyyyMM` | Bounds group size per month | Multi-month history requires merging results/pagination across groups |
| `status` | Grouping by status | Low cardinality, prone to load skew and oversized groups |
| `tenantId#bucketId` | Can spread load across buckets | Customer or status queries may require fan-out |

These assessments are **initial design hypotheses**. Real outcomes depend on database engine, indexing, consistency model, tenant distribution, data retention, throughput, and cost.

### 10.1. Bucketing solves only part of the problem

Splitting a customer's data by month:

~~~text
PK = CUSTOMER#C-42#MONTH#2026-11
PK = CUSTOMER#C-42#MONTH#2026-10
~~~

prevents a single group from growing forever, yet querying "full history" must read and merge multiple buckets. If one customer generates extreme write volume within a single month, the monthly bucket can still get hot. Splitting further by day or random buckets complicates fan-out queries.

Therefore, use **real metrics and queries** to pick bucket granularity, cursor design, and merge ordering; never copy a bucketing formula blindly from sample code.

### 10.2. A sort key cannot rescue an unsuitable partition key

If one PK group holds every `PENDING` order system-wide, a `createdAt` sort key orders items inside the group but does not eliminate write concentration. Conversely, an overly scattered partition key forces time-range queries to touch many groups. The two components solve different goals and must be evaluated together.

## 11. Correctness: a fast key is not enough on its own

Keys optimized for reads do not automatically guarantee business invariants.

### 11.1. Concurrent writes

Two requests updating `order.status` simultaneously can race. Sharing the same partition key does not prove a "read status → validate → write new status" sequence is atomic. Inspect conditional writes, transactions, versioning/compare-and-set, and isolation semantics per product.

Example business rule:

~~~text
Only transition PENDING -> PAID if the order is still PENDING.
If the request is retried, do not charge a second time.
~~~

This requires conditional updates and idempotency—it cannot be solved merely by picking a timestamp SK.

### 11.2. Synchronizing multiple access paths

If Q1 reads by `orderId` and Q2 by `customerId`, the same order may appear in multiple structures. When status changes, define which structure is the source of truth, which indexes update automatically, whether replicas update synchronously or asynchronously, and how partial failures recover.

Some engines offer GSIs with different consistency than the base table; some encourage query-specific tables; some impose limits on secondary indexes. Never assume every read structure reflects writes instantaneously.

### 11.3. Deletes and identifier changes

When an order's `customerId` changes or an account is deleted, records/mappings under the old key may need moving or removing. In models with immutable keys, changing a "key" typically equates to creating a new record and cleaning up the old one. Ensure no data is lost and lookups never point to stale invalid records.

## 12. Workflow for choosing keys for an access pattern

You can follow this decision chain:

~~~mermaid
flowchart TD
    A["Describe query and write operation"] --> B["List fields known at input"]
    B --> C["Identify item / group to return"]
    C --> D{"Single item or list read?"}
    D -->|Single item| E["Evaluate unique access key"]
    D -->|List| F["Evaluate partition key and sort/range conditions"]
    E --> G["Check key distribution and other queries"]
    F --> G
    G --> H["Cross-check product capabilities"]
    H --> I["Evaluate hot keys, consistency, uniqueness"]
    I --> J["Design additional indexes / structures if needed"]
    J --> K["Measure on representative load and data"]
~~~

Step-by-step explanation:

1. **State the business question in product-agnostic terms.** For example, "each customer views their 20 newest orders, with pagination," while listing inputs known at API invocation time.
2. **Describe the result shape.** Single item or list? Are filtering, ordering, time ranges, limits, or pagination needed?
3. **Pick a query-meaningful data group.** For order history, a customer is a natural group; for order details, order ID is a natural identifier.
4. **Pick a sort field if supported.** Match time/order/rank to data types, ensuring record disambiguation and accurate formatting.
5. **Evaluate distribution.** Check cardinality, traffic skew, group sizes, hot keys, and data growth rate.
6. **Verify against the product.** Does the partition key require equality? Does the sort key support range/prefix? Are scans unavoidable? What are index scope and consistency guarantees?
7. **Identify missing access patterns.** If one structure cannot serve every query, design extra indexes, auxiliary tables, or read models along with maintenance workflows.
8. **Validate under realistic conditions.** Use representative data to measure items read, p95/p99 latency, write throughput, cost, retries, failovers, and critical invariants.

### 12.1. Design decision template

~~~yaml
useCase: "List a customer's 20 most recent orders"
knownAtRequest:
  - tenantId
  - customerId
result:
  sort: "createdAt DESC"
  pageSize: 20
candidateDesign:
  accessKey: "(tenantId, customerId)"
  partitionKey: "TENANT#<tenantId>#CUSTOMER#<customerId>"
  sortKey: "ORDER#<createdAt-UTC>#<orderId>"
assumptionsToVerify:
  - "Query supports predicate on partition key"
  - "Appropriate sort key ordering exists within the partition"
  - "Pagination and key size/length limits are supported"
  - "Load skew across customers does not cause unacceptable hot spots"
  - "Lookup path by orderId is addressed separately"
productContext:
  name: "<product name>"
  version: "<version/service tier>"
  topology: "<cluster/region/config>"
evidence:
  docs: "<exact-version documentation>"
  observedMetrics: "<benchmark results on representative workload>"
~~~

This template distinguishes **design choices** from **verified product guarantees**. Items under `assumptionsToVerify` must never be treated as guaranteed facts just because they were written into YAML.

## 13. Applied exercises

### Exercise A — Identifying the three roles

A hypothetical table has:

~~~text
PK = TENANT#T-7#CUSTOMER#C-42
SK = ORDER#2026-11-14T11:30:00Z#O-103
orderId = O-103
~~~

Answer:

1. An API has `tenantId` and `customerId` and wants order history: what is the access input?
2. Which field determines the data group?
3. Which component handles ordering within the group?
4. If the API only has `orderId`, does it have enough key data to access this structure directly?

**Suggested answer:** (1) the tenant and customer pair; (2) PK encoding tenant/customer; (3) SK containing timestamp and order code; (4) no, because PK is unknown. Another table, mapping, or index may be required.

### Exercise B — Spotting an ordering bug

A team creates string sort keys:

~~~text
ORDER#9
ORDER#10
ORDER#11
~~~

They expect `9, 10, 11` in ascending numeric order. Explain why lexicographical order can differ and propose a fix.

**Suggested answer:** under character comparison, `ORDER#10` sorts before `ORDER#9`. Use a numeric type if supported or fixed-width encoding, such as `ORDER#000009`, `ORDER#000010`, `ORDER#000011`. Check numeric bounds and actual sort rules.

### Exercise C — Choosing between two partition keys

Requirement: list orders per customer within a tenant. Choose one of:

~~~text
A: PK = status
B: PK = tenantId#customerId
~~~

**Hint:** B aligns far better with the per-customer history access pattern. A piles massive data into a few statuses. Even so, B must still be evaluated for large customers, load skew, sort keys, and other queries. Performance cannot be concluded from key names alone.

### Exercise D — Why isn't one sort key enough?

You already have a table keyed by `(customerId, createdAt#orderId)`. Product wants a dashboard for "100 newest orders across the entire system." Can the existing sort key alone guarantee a fast global query?

**Hint:** Not by default. Sorting is typically scoped within each partition. You need another access path: an appropriate index, a dashboard event stream, an analytics engine, or a read projection model—accounting for update mechanics and freshness lag.

### Exercise E — Terminology check

Classify the following statements:

1. "A MongoDB document's `_id` is always its shard key."
2. "A DynamoDB composite primary key has a partition key and a sort key."
3. "Cassandra can use multiple columns as a composite partition key."
4. "A Redis key name containing a timestamp automatically enables timestamp-ordered queries."
5. "Access key is a concept used when analyzing how an application queries data."

**Suggested answer:** (1) false; (2) true for composite structures (sort key is omitted in simple primary keys); (3) true per CQL composite partition key syntax; (4) false; (5) true as a design-analysis role.

## 14. Synthesizing the mindset across NoSQL models

Whenever "key" comes up in a design, clarify which question it answers:

- **Access key:** "To find this data, what identifiers and conditions does the client already have?"
- **Partition key:** "Which grouping/routing unit receives this operation; do data volume and load distribute properly?"
- **Sort key:** "Within the chosen group, how do we distinguish items, scan ranges, and return the desired order?"

Remember that one field can fulfill multiple roles, and a given database might not have a sort key in the DynamoDB/Cassandra sense. All claims regarding query syntax, sort ordering, hashing behavior, uniqueness boundaries, atomicity scope, or consistency guarantees must be verified against **the actual product, version, and deployment configuration**.

Sound design starts with **access patterns and business invariants**, and only then selects partition keys, sort/clustering keys, indexes, and load-distribution strategies. When conflicting queries cannot be served well by a single structure, intentionally design additional access paths and manage their synchronization cost instead of expecting one key to solve every problem.
