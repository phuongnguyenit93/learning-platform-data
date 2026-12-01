# Primary Access Paths and the Role of Storage Keys

A NoSQL query is not determined solely by its **filter conditions**. Its efficiency depends heavily on **which key locates the data**, **which records share the same storage scope**, and **how records are ordered** within that scope.

Suppose an application needs to display **a customer's 20 most recent orders**. If the data is organized by customer key and chronological order, the system can go directly to the right group of orders and read a short range. If the data is located only by order ID, the query "for customer X, newest first" may force the system to scan across many orders, use a secondary index, or maintain an additional data copy dedicated to this query.

Therefore, when designing NoSQL systems, you must identify the **primary access path** before thinking about additional indexes. The primary access path is how the application **goes directly to a record, a group of records, or a range of records** through the keys and data organization that the system supports most efficiently.

This lesson focuses on the role of **storage keys**, distinguishing them from **business identifier keys**, **partition keys**, **sort/clustering keys**, **primary indexes**, and **secondary indexes**. Implementation examples use DynamoDB, Cassandra, MongoDB, Redis, and Bigtable for comparison. Each system has its own semantics: you should not assume that every use of "primary key" or "index" refers to the same physical mechanism.

## 1. From Business Questions to Data Read Paths

Consider a sales service with the following queries:

1. **GET /orders/{orderId}**: fetch details of a single order by order ID.
2. **GET /customers/{customerId}/orders?limit=20**: fetch a customer's 20 newest orders.
3. **GET /orders?status=PAID&from=...&to=...**: fetch paid orders within a time range.
4. **GET /orders?sku=BOOK-01**: find orders containing a specific product.
5. **PATCH /orders/{orderId}**: change an order's status if it is in an allowed state.

These requests all read or write on the **order** entity, yet they **do not share the same access path**.

| Query | Known key/condition | Expected output | Candidate access path |
|---|---|---|---|
| Order details | orderId | Single record | Lookup by unique identifier |
| Customer's newest orders | customerId | Time-ordered range | Group by customer and sort by time |
| PAID orders by time | status, time range, tenant | Range across many customers | Index/table by status and time |
| Orders containing SKU | sku, tenant | Multiple orders | Multikey index/read model by SKU |
| Status transition | orderId, expected status | Update exactly one order | Lookup by identifier key and conditional write |

There is no reason to assume a single key will optimally serve all five queries. We need to **choose one or a few critical access paths**, then evaluate the cost of supporting the remaining ones with secondary indexes, derived copies, or an analytics store.

### Visualizing the Data Lookup Work

~~~mermaid
flowchart TD
    A["Request with query conditions"] --> B{"Primary access key known?"}
    B -->|Yes| C["Locate key/partition/range"]
    C --> D["Read matching data slice"]
    B -->|No| E{"Matching secondary index exists?"}
    E -->|Yes| F["Find keys via secondary index"]
    F --> D
    E -->|No| G["Broad scan or use another read model"]
    D --> H["Apply extra filters, sort/paginate if needed"]
    G --> H
    H --> I["Result for application"]
~~~

This diagram is a mental model, not an exact representation of every query planner. For example, MongoDB has multiple index types and an optimizer that chooses a plan; Redis GET works directly by key; DynamoDB Query locates by partition key; Cassandra requires conditions compatible with the primary key to access a partition efficiently.

## 2. "Key" in NoSQL Can Carry Multiple Meanings

Terms that are easily conflated:

| Term | Question it answers | Example |
|---|---|---|
| **Business key / logical ID** | How does the business identify the entity? | orderId = web-1001 |
| **Primary key** | Which combination of attributes does the engine treat as the unique identifier of an item/row? | (tenantId, orderId) |
| **Storage key / row key** | Which key does the engine use to locate and organize the storage unit? | Redis key, Bigtable row key |
| **Partition key** | Which key determines the partitioning/routing scope? | tenantId + deviceId + day |
| **Sort key / clustering key** | Within a partition/group, how are records identified or ordered? | createdAt + orderId |
| **Shard key** | Which key determines how documents are distributed across shards? | MongoDB shard key |
| **Primary index** | Index tied to primary/identifier access under the engine's semantics | MongoDB _id index, Couchbase key-based access |
| **Secondary index** | Additional access via attributes other than the primary key | DynamoDB GSI, MongoDB index |

These concepts should not be used interchangeably:

- MongoDB's **_id** is the document identifier and is indexed, but it is **not automatically the shard key** of every sharded collection.
- DynamoDB's **partition key** is used to compute item distribution; if a table has a **sort key**, it is **partition key + sort key** that forms the complete item identifier.
- In Cassandra, **PRIMARY KEY ((partition_key), clustering_key)** specifies both **partition routing** and **row identification/ordering**.
- In Redis, a **key** identifies a value with its own data type; a GET/HGETALL operation by key is not the same as querying multiple rows by a clustering key.
- In Bigtable, a **row key** is a byte string that strongly affects key-range access and load distribution.

**A field name is not enough to guarantee queryability.** Naming an attribute **customerId** does not mean the database automatically knows where all orders for that customer are stored and can return them in chronological order.

## 3. Three Common Access Patterns

### 3.1. Point lookup: one key → one record/value

~~~text
Input: orderId = "order-1001"

Storage:
  order:order-1001 -> {customerId, items, status, totalMinor}
~~~

The application knows the **full key**, and the engine can locate the record directly via an appropriate lookup structure. This is a very convenient access pattern in key–value databases and APIs such as **GetItem**, **GET**, or **find by primary key**.

### 3.2. Range/query within partition: one group → an ordered range

~~~text
Group key: customer-07
Order:     createdAt DESC, orderId DESC

customer-07:
  2026-11-14 10:00  order-1004
  2026-11-14 09:00  order-1001
  2026-11-12 13:30  order-0930
~~~

If the engine supports a sort/clustering key, the query can fetch the **first 20 rows** in the group in storage or index order, instead of reading the entire history and sorting in the application.

### 3.3. Scan/filter: searching across multiple groups with unknown keys

~~~text
Input: status = "PAID"
But data is grouped by customerId.

Without a status access path:
  read many customers/partitions -> check status -> select results
~~~

A filter condition may shrink the **returned result set** without necessarily shrinking the amount of data that must be **read from storage**. A query returning 20 rows can still incur heavy I/O if it must examine millions of rows before finding 20 matching ones.

**An effective access path is one that avoids reading irrelevant data in the first place**, not merely one that returns a small response.

## 4. What Operations Should a Good Storage Key Serve?

Before choosing keys, write the access pattern down as a contract:

~~~yaml
# Example query contract, not a database configuration
name: latestOrdersByCustomer
tenantId: shop-a
customerId: customer-07
filters:
  createdAt:
    fromInclusive: "2026-11-01T00:00:00Z"
    toExclusive: "2026-12-01T00:00:00Z"
sort:
  - createdAt: DESC
  - orderId: DESC
limit: 20
cursor: "lastSeenCreatedAt+lastSeenOrderId"
consistency: "per system and business contract"
~~~

Questions to clarify:

1. Does the request **always know** tenantId and customerId, or sometimes only orderId?
2. Is **one item**, **an entire partition**, or **a time range** needed?
3. Is the load a few requests/minute or thousands of requests/second?
4. Do results need to be **sorted** by time or by price/score?
5. Is stable **cursor pagination** required while new data is continuously inserted?
6. What is the maximum number of orders per customer? Can it grow over many years?
7. Which attributes need **independent updates**?
8. Are **reverse reads** required, such as all orders by status or SKU?

Storage keys are chosen from **actual operations**, not merely from a **Customer 1:N Order** entity diagram.

## 5. Redis: The Primary Access Path Is the Specific Key

Redis illustrates point lookup by key most clearly:

~~~redis
SET order:shop-a:order-1001 "{\"status\":\"PENDING\",\"totalMinor\":240000}"
GET order:shop-a:order-1001
EXISTS order:shop-a:order-1001
DEL order:shop-a:order-1001
~~~

In this example:

- **order:shop-a:order-1001** is a key named by application convention.
- **GET** locates the exact value of that key.
- Redis does not inherently understand that **shop-a** is a tenant or **order-1001** is an orderId; the meaning lives in the key naming contract.
- Colons **:** create a readable namespace; they **do not create a directory tree or a prefix index** by default.

When the application only knows customerId and wants the **20 newest orders**, it cannot simply use **GET customer-07** to automatically find every order containing a customerId field. An additional access path must be designed, such as a Sorted Set holding IDs scored by timestamp:

~~~redis
ZADD customer:shop-a:customer-07:orders 1794646800 "order-1001"
ZADD customer:shop-a:customer-07:orders 1794647100 "order-1004"
ZREVRANGE customer:shop-a:customer-07:orders 0 19
~~~

The **score** only illustrates a Unix seconds timestamp; you must ensure the score truly matches **createdAt** in the data. If multiple orders share the same score, their ordering is determined by Sorted Set semantics, **not** automatically by business orderId or nanosecond timestamp. If a deterministic tie-breaker is required, design an appropriate ordering/ID scheme and pagination rules.

Read path:

~~~text
customer:shop-a:customer-07:orders
           |
           v
  [order-1004, order-1001, ...]
           |
           v
  GET/MGET corresponding order keys
~~~

The write path must now update both the **order value** and the **index Sorted Set**. If one step succeeds and the other fails, the read paths can drift out of sync. Redis transactions/scripts, asynchronous synchronization, or reconciliation must be chosen according to requirements; notably, Redis Cluster has restrictions when operating on multiple keys across different hash slots.

**Role of keys in Redis:** they define **direct access points**. To support multiple access paths, the application may have to manage **additional derived keys/indexes**.

## 6. MongoDB: _id Lookup Is Strong, Other Queries Need Suitable Indexes

MongoDB stores documents in a collection and creates a unique index on **_id** by default. For example:

~~~javascript
db.orders.insertOne({
  _id: "order-1001",
  tenantId: "shop-a",
  customerId: "customer-07",
  status: "PENDING",
  totalMinor: NumberLong("240000"),
  createdAt: ISODate("2026-11-14T09:00:00Z")
});
~~~

Lookup by _id:

~~~javascript
db.orders.findOne({ _id: "order-1001" });
~~~

This is the **identifier access path** supported by the _id index. However, to fetch a customer's orders:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Having only the _id index is **not enough** to make this query efficient. A compound index can be created to serve both filtering and sorting:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "by_customer_recent" }
);
~~~

This index is an **additional access path**: filter by tenantId/customerId, then traverse keys ordered by createdAt/_id. It does not change _id as the document identifier.

### Why Does Field Order in a Compound Index Matter?

For the query above, the candidate order is:

~~~text
tenantId = ?
customerId = ?
createdAt DESC
_id DESC
~~~

The first two fields are **equality conditions**, followed by the **sort order** to traverse. If the index were **(createdAt, customerId)**, the engine might have to scan many recent orders belonging to other customers before filtering by customerId. A compound index ordered properly according to **actual filters and sorts** usually reduces unnecessary reads.

However, there is no mechanical rule such as "the highest-cardinality field must always come first" or "every filter must be indexed." You need to consider equality/range conditions, sorting, selectivity, write cost, and the query plan.

### Verifying the Path Actually Used

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

You need to inspect **winningPlan**, **nReturned**, **totalKeysExamined**, **totalDocsExamined**, **IXSCAN/COLLSCAN/SORT** stages, and execution time. If a query returns 20 documents but examines millions of documents, looking only at the returned row count hides the problem.

An index might not be chosen if the optimizer estimates another plan is more suitable; and **an index does not turn every query into an index-only/covered query**, especially when reading fields not included in the index.

## 7. MongoDB: Identifier Key and Shard Key Are Two Different Decisions

In a MongoDB sharded collection, the **shard key** governs document distribution and query routing across shards. It is not automatically synonymous with the **_id** field.

For example:

~~~text
Document _id:
  order-1001

Candidate shard key:
  tenantId + customerId
~~~

If a query includes a matching shard key, the router can target the relevant shards instead of broadcasting requests widely. If a query only specifies **_id** while the shard key is another attribute and there is no corresponding routing mechanism, a lookup by _id might not be targeted to a single shard.

Conversely, choosing a shard key solely on **tenantId** can cause imbalance or concentrated load if one very large tenant dominates, depending on chunk partitioning and workload.

When designing sharding:

- Distinguish between **indexes serving filters/sorts** and the **shard key serving distribution/routing**.
- Measure the distribution of key values, not just the count of distinct values.
- Check whether query paths **carry the shard key**.
- Watch for hot writes, monotonic keys, chunks, and balance across shards.
- Check version-specific MongoDB constraints on unique indexes, shard keys, updates, and routing.

**You should not claim "having an index on customerId means the query already has optimal shard routing."** Indexing and shard routing solve related but distinct problems.

## 8. DynamoDB: Partition Key and Sort Key Create a Natural Query Path

In DynamoDB, a table can use:

~~~text
PK (partition key)
SK (sort key)
~~~

Each item is uniquely identified by **(PK, SK)**. Items sharing the same PK form a **logical item collection** ordered by the sort key; the system manages underlying physical distribution using its own mechanisms.

Suppose we design the read path **"a customer's 20 most recent orders"**:

~~~text
PK = "TENANT#shop-a#CUSTOMER#customer-07"
SK = "ORDER#2026-11-14T09:00:00.000Z#order-1001"
~~~

Items for the same customer might look like:

~~~text
PK                                       SK
TENANT#shop-a#CUSTOMER#customer-07      ORDER#2026-11-14T10:00:00.000Z#order-1004
TENANT#shop-a#CUSTOMER#customer-07      ORDER#2026-11-14T09:00:00.000Z#order-1001
TENANT#shop-a#CUSTOMER#customer-07      ORDER#2026-11-12T13:30:00.000Z#order-0930
~~~

A Query can:

- Select the exact **PK**.
- Constrain SK with **begins_with** or an appropriate range.
- Traverse SK in ascending/descending order using **ScanIndexForward**.
- Use **Limit** and **LastEvaluatedKey** for pagination.

API parameter example, not complete SDK code:

~~~json
{
  "TableName": "OrdersByCustomer",
  "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#shop-a#CUSTOMER#customer-07"},
    ":prefix": {"S": "ORDER#"}
  },
  "ScanIndexForward": false,
  "Limit": 20
}
~~~

If SK is a **UTC ISO 8601 timestamp string with consistent formatting, length, and precision**, lexicographical order of the time portion aligns with chronological order. Mixing timestamps with different offsets, missing zero-padding, or inconsistent precision can cause string sorting to produce unintended ordering. Appending **orderId** at the end distinguishes two orders with the same timestamp.

### Why Is Query Different from FilterExpression?

In DynamoDB:

~~~text
KeyConditionExpression
  -> specifies partition key and sort key conditions

FilterExpression
  -> filters items already read by Query/Scan
~~~

For example, querying by customer PK and adding a filter **status = PAID** can still read many PENDING/CANCELLED items. **FilterExpression does not turn status into a partition/sort key**, and does not reduce the data read before the filter step the way an appropriate key path can.

In particular, **Limit** caps the number of items evaluated in a single Query request before FilterExpression is applied; it does not guarantee returning 20 final items after filtering. A page can return fewer than 20 items or even be empty even when more pages remain. The application must handle **LastEvaluatedKey** when it needs to collect enough results.

### What About Fetching Order Details by orderId?

With PK by customer and SK containing timestamp, if an API **only has orderId**, without knowing customerId and timestamp, it lacks the full key needed for a direct **GetItem** under the design above.

Options:

1. Have the API or token include **customerId + createdAt + orderId**, allowing PK/SK to be constructed.
2. Maintain a **lookup item** keyed by orderId to resolve PK/SK.
3. Use a **GSI** if orderId is suitably indexed.
4. Choose a different table design if **get by orderId** is the highest-priority access path.

Each option adds cost and consistency rules. **Optimizing the access path by customer does not automatically optimize standalone access by order ID.**

## 9. DynamoDB: Sort Key Ordering Governs Range Queries

Suppose SK is:

~~~text
ORDER#2026-11-14T09:00:00.000Z#order-1001
ORDER#2026-11-14T10:00:00.000Z#order-1004
~~~

The question **"orders from day 10 to before day 15"** requires timestamps with identical encoding rules. You can use a range on SK:

~~~text
SK >= "ORDER#2026-11-10T00:00:00.000Z"
SK <  "ORDER#2026-11-15T00:00:00.000Z"
~~~

This is the logical representation of the interval **[start, end)**. DynamoDB **KeyConditionExpression** supports conditions such as range comparisons on the sort key or **BETWEEN**; when implementing, use valid syntax and avoid unsupported conditions. With **BETWEEN**, both endpoints are inclusive, so special care is required at the upper boundary.

If the key uses **ORDER#<ISO timestamp>#<ID>**, querying with **prefix ORDER#** and fetching the newest items is straightforward. But if you need to filter **status = PAID**, status is not in that key segment. You might consider:

~~~text
GSI1PK = TENANT#shop-a#STATUS#PAID
GSI1SK = 2026-11-14T09:00:00.000Z#order-1001
~~~

A GSI creates **another access path** by status. The trade-offs are index storage, write amplification, and index synchronization mechanics. DynamoDB GSIs provide eventually consistent reads per product semantics; an eventually consistent GSI should not be used as the sole source to enforce a strict write invariant.

## 10. Cassandra: Partition Key Routes, Clustering Key Organizes Ranges

In Cassandra, a table's primary key can have the structure:

~~~sql
PRIMARY KEY ((tenant_id, device_id, bucket_day), event_time, event_id)
~~~

The part inside the **double parentheses** is the **composite partition key**. The subsequent columns are **clustering columns**.

Consider a device event-tracking system:

~~~sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

A logical partition is defined by **tenant + device + day**. Within the partition, rows are further identified by **event_time + event_id**, with clustering order oriented toward the newest events first.

~~~text
Partition ("shop-a", "sensor-01", 2026-11-14)
    |
    +-- 10:05:00, event-id-4
    +-- 10:04:30, event-id-3
    +-- 10:03:00, event-id-2
    +-- 10:01:00, event-id-1
~~~

Natural query:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM events_by_device_day
WHERE tenant_id = 'shop-a'
  AND device_id = 'sensor-01'
  AND bucket_day = '2026-11-14'
LIMIT 100;
~~~

Given the full partition key, the query locates the exact partition; because clustering is newest-first, it can read the leading matching rows rather than scanning years of device history.

Range query:

~~~sql
SELECT event_time, event_id, event_type
FROM events_by_device_day
WHERE tenant_id = 'shop-a'
  AND device_id = 'sensor-01'
  AND bucket_day = '2026-11-14'
  AND event_time >= '2026-11-14T09:00:00Z'
  AND event_time < '2026-11-14T10:00:00Z';
~~~

In CQL, conditions on clustering keys are constrained in ordering and allowed relational operators. The example above performs a range only on the **first clustering column**, after specifying the full partition key; this does not mean arbitrary filter combinations on any column are accepted efficiently.

### Queries Not Naturally Served by This Primary Key

~~~text
Fetch every event_type = "ERROR" across all devices in a tenant.

Existing table key:
  partition = tenant + device + day

Input only knows:
  tenant + event_type + time range
~~~

Without **deviceId**, the system cannot target a single partition. A candidate solution is a **dedicated access table**:

~~~text
events_by_tenant_type_day:
  partition = tenant + event_type + day (+ secondary bucket if needed)
  clustering = event_time + eventId
~~~

However, this is a duplicate data copy serving another query. You must define the source of truth, how both tables are written, idempotency, freshness, and reconciliation if updates do not occur within a sufficiently strong transaction.

**Role of Cassandra's primary key:** it does not merely prevent duplicates; it defines **which partition holds a row** and **which rows sit next to each other in clustering order**.

## 11. Choosing Buckets to Avoid Oversized Partitions

Suppose a device writes **10 events/second**:

\[
10 \times 60 \times 60 \times 24 = 864\,000
\]

If a partition stores device data by **day**, it can receive **864,000 events/day** before accounting for write retries/duplicates and retention policies.

If partitioned by **hour**:

\[
10 \times 60 \times 60 = 36\,000
\]

each partition holds about **36,000 events/hour**.

| Bucketing strategy | Advantage | Trade-off |
|---|---|---|
| By device, no bucket | Simple single-key history query | Partition grows without bound |
| By device + day | Caps partition size; often fits daily data | Reading 30 days hits many partitions |
| By device + hour | Smaller partitions and reduces single-partition heat over time | Multi-day reads hit more buckets |
| By device + hour + shard | Spreads load of a very hot device | Query must search/merge across multiple shards |

Buckets that are too large risk **wide partitions**, compaction pressure, read amplification, and hotspots. Buckets that are too small increase **fan-out** for long-range queries. Do not pick "day" or "hour" out of habit; estimate **rows/partition**, **bytes/partition**, **writes/second/partition**, **partitions per query**, and the practical limits/recommendations of the engine version you run.

For time-series data, TTL and tombstones also affect read and compaction behavior. A partition with few live rows is not necessarily cheap if it contains large amounts of deleted data and tombstones that must be traversed.

## 12. Bigtable and HBase: Row Keys Govern Ordering and Distribution

In wide-column stores that sort rows by **row key** such as Bigtable/HBase, applications typically pick a lexicographically ordered byte key:

~~~text
tenant#device#timestamp#eventId
~~~

For example:

~~~text
shop-a#sensor-01#20261114T090000Z#e1
shop-a#sensor-01#20261114T090500Z#e2
shop-a#sensor-01#20261114T091000Z#e3
~~~

If row keys share the prefix **shop-a#sensor-01#**, they sit contiguously in key order, making it convenient to scan a continuous range.

However, if the entire system puts a **monotonically increasing timestamp** at the start of the key:

~~~text
20261114T090000Z#shop-a#sensor-01
20261114T090001Z#shop-a#sensor-02
20261114T090002Z#shop-b#sensor-03
~~~

then new data can concentrate at the tail end of the keyspace, creating a **hotspot** on the write-receiving region, depending on tablet/region splits and workload. A row key optimized for **system-wide time scans** may not be optimal for **one device over time**.

Techniques such as **hash prefixing/salting, reverse timestamps, time bucketing, or pre-splitting** can mitigate hotspots, but make queries more complex:

- With a salt prefix, querying a range may require scanning multiple prefixes.
- With a reverse timestamp, reading newest-first is convenient, but requires proper encoding and range boundaries.
- With bucketing, multi-day reads must stitch multiple ranges together.

No single key formula fits every workload. **The byte order of the row key is part of query behavior**, so it must be designed and tested against representative data.

## 13. Composite Keys: Designing from Meaningful Components

A composite key often encodes multiple dimensions:

~~~text
TENANT#shop-a#CUSTOMER#customer-07
ORDER#2026-11-14T09:00:00.000Z#order-1001
~~~

The benefit is embedding frequently used conditions directly into the primary access path. However, clear rules must be established:

1. **Fixed components and ordering**.
2. **Consistent timestamp format**, with timezone.
3. **Delimiters and escaping/encoding** so two distinct tuples cannot produce the same string.
4. **Immutable fields** if part of the primary key; if a value changes, you may have to delete the old item/row and insert a new one.
5. **Key size growth**, impacting storage/index overhead and network transfer.
6. **Tenant scope** must be included if uniqueness/authorization is defined per tenant.
7. **Key format versioning** should be considered if the structure must evolve long-term.

### Collisions from Unescaped String Concatenation

Suppose we concatenate with **:**:

~~~text
tenantId = "a:b", customerId = "c"  -> "a:b:c"
tenantId = "a",   customerId = "b:c" -> "a:b:c"
~~~

Two distinct tuples yield the same string. Encode each segment, use length-value framing, or leverage native composite keys instead of ad-hoc concatenation when the engine supports them.

### Should Status Be Included in the Key?

The read path **"newest PAID orders"** might suggest:

~~~text
PK = TENANT#shop-a#STATUS#PAID
SK = 2026-11-14T09:00Z#order-1001
~~~

However, status transitions **PENDING → PAID → REFUNDED** over an order's lifecycle. If status is part of the primary key of a source-of-truth record, changing status may require deleting and rewriting the item under a different key. Therefore, many systems keep orders keyed by **orderId** in the source of truth and use a **secondary index/read model** by status to serve queries.

**Frequently changing fields are not always good choices for primary storage keys in the source of truth**, even when they are very common filter predicates.

## 14. Cardinality, Load Skew, and Hot Keys

**Cardinality** is the number of distinct key/group values. Yet a large number of values is not enough: **the distribution of reads/writes per value** matters enormously.

For example:

~~~text
10,000 customers:
  9,999 customers: 2 orders/day each
  1 enterprise customer: 200,000 orders/day
~~~

Partitioning by customerId has high cardinality, yet the enterprise customer can create a **hot partition** because it receives the vast majority of writes. A key on **tenantId** alone gets hot even faster if one giant tenant funnels all its traffic into a single group.

| Signal | Risk | Mitigation hint |
|---|---|---|
| Partition key has few distinct values | Data and load imbalance | Add identifier/bucket dimension |
| One key value receives heavy writes | Hot key/partition | Controlled sharding/bucketing, load spreading |
| Increasing timestamp at start of key range | Hot tail of range in some engines | Reverse/salt/bucket per engine mechanics |
| One partition accumulates too many rows | Wide partition | Split by day/hour or add buckets |
| One query hits too many partitions | High fan-out | Change read path, rollup, or read model |
| Randomly distributed keys | Writes may spread evenly | Loses locality for range scans |

**Hashing** helps distribute writes but does not preserve **time-range contiguity**. If you split one customer across 16 shards by hashing orderId, querying the 20 newest orders may require reading candidates from all 16 shards and merging/sorting. Quantify the load-balancing benefit against query fan-out cost.

When evaluating hotspots, measure **requests/second per partition key**, the p95/p99 distribution of records/partition, and skew (for example, what percentage of traffic the top 1% of keys carry), rather than just the total key count.

## 15. Why a Key Can Be Good for Writes but Poor for Reads

For an event table, consider these options:

**Keyed by random eventId:**

~~~text
eventId -> payload
~~~

Benefit: looking up an event by ID is direct, and writes can be spread depending on the engine. Drawback: reading **the 100 newest events for sensor-01** without knowing their eventIds is not directly supported.

**Keyed by sensorId + timestamp:**

~~~text
sensorId + time bucket -> events sorted by timestamp
~~~

Benefit: reading by device and time is very convenient. Drawback: a very hot sensor can concentrate load; looking up by eventId without knowing sensorId/time is unsupported.

**Combining two storage paths:**

~~~text
events_by_id
  eventId -> complete event

events_by_sensor_day
  sensorId + day + timestamp -> eventId/summary
~~~

Combining paths increases storage and synchronization work, but serves both critical queries. You can keep the full payload in one source and store only **eventId + summary** in the read model, instead of duplicating all data everywhere.

Key takeaway: **a storage key optimizes a defined set of queries, not every query that might appear in the future**.

## 16. Primary Indexes and Secondary Indexes Solve Different Problems

In general terms:

**Primary path:** locates data via the base key designed by the engine/table.

**Secondary index:** maintains a structure to find data via another attribute/key.

| Mechanism | Example | Trade-off |
|---|---|---|
| MongoDB _id index | Find one document by _id | Only efficiently supports conditions matching _id |
| MongoDB compound secondary index | Find orders by customer + createdAt | Adds index storage/write cost; planner must pick it |
| DynamoDB table PK/SK | Query a customer's orders | Efficient only when PK is known |
| DynamoDB GSI | Query orders by status/time | Extra index copy, separate throughput/latency and consistency |
| Cassandra primary key | Locate partition and range by clustering | Queries on other dimensions may need another table/suitable index |
| Application-maintained Redis secondary structure | Customer orders Sorted Set | Must stay synchronized with value keys |
| Bigtable row-key range | Scan rows by prefix/time range | Row-key design dictates clustering/hotspots |

**Creating secondary indexes is not free.** A write modifying an indexed field can cause the engine to update multiple structures; many indexes increase storage and update costs. In denormalized models, a source change may also need to update multiple **read models**.

Conversely, lacking an appropriate secondary index can force even a rare query into a huge scan. Therefore, categorize queries:

- **Online, tight-latency** queries → prioritize direct access paths.
- **Periodic reporting** queries → can move to analytics or batch processing.
- **Rare, simple** queries → sometimes an existing index suffices without creating a new read model.
- **Newly emerging** queries → measure cost before changing the source model.

## 17. A Secondary Index Does Not Replace a Primary Access Path

In MongoDB, adding:

~~~javascript
db.orders.createIndex({ status: 1, createdAt: -1 });
~~~

gives the engine an option when querying by status/time. Yet when an API only provides customerId, this index does not become the best index merely because it contains createdAt.

In DynamoDB, a GSI with PK on status enables Query by status. However, **GetItem** on the base table still requires the **table's primary key**; the GSI is queried via Query API and has its own consistency/throughput behavior.

In Cassandra, a secondary index or Storage-Attached Index (SAI) in supporting versions/systems can assist certain query conditions, but you must not assume it turns every cross-partition query into a read path with performance equal to a primary-key lookup. Benchmark with realistic cardinality, selectivity, partition counts, and data.

**Choose the primary path first and add secondary paths for evidence-backed queries**, rather than indexing every field and hoping the engine magically optimizes everything.

## 18. Designing Reverse Read Paths and Query-Specific Copies

Consider an N:M relationship between students and courses:

~~~text
student-01 -> course-nosql
student-01 -> course-java
student-02 -> course-nosql
~~~

Two queries:

- **List active courses for student-01**.
- **List ACTIVE students in course-nosql**.

If data is stored keyed by **studentId**, the first path is convenient while the second is not.

In Cassandra, you can model:

~~~sql
CREATE TABLE enrollments_by_student (
  tenant_id text,
  student_id text,
  course_id text,
  status text,
  enrolled_at timestamp,
  PRIMARY KEY ((tenant_id, student_id), course_id)
);

CREATE TABLE enrollments_by_course (
  tenant_id text,
  course_id text,
  student_id text,
  status text,
  enrolled_at timestamp,
  PRIMARY KEY ((tenant_id, course_id), student_id)
);
~~~

These two tables serve lookups **by student** and **by course**. However, because the clustering key is **course_id/student_id**, they **do not natively serve pagination ordered by enrolled_at DESC**. If the business requires newest enrollments first, the clustering design must change or a read model with a suitable sort key must be added.

The two tables are also **two related copies of data**. When an enrollment changes status, both must be synchronized according to contract; a mid-flight failure can cause two screens to return different data.

### When Is Duplication Unnecessary?

With MongoDB, a single **enrollments** collection with one index by student and another index by course can serve both directions without storing two relationship documents for the same pair. Choosing **query-driven tables** versus **secondary indexes** depends on the product and workload, not a universal rule for all NoSQL databases.

## 19. A Query Limited to 20 Rows Does Not Mean Only 20 Rows Are Read

Example:

~~~text
Storage key: customerId
Additional filter: status = PAID
Limit: 20
~~~

Suppose a customer has 100,000 orders, only 100 are PAID, and most lie deep in history. The system may have to read a large number of PENDING orders before finding 20 PAID orders to return.

| Scenario | Likely behavior |
|---|---|
| Partition/key matches both customer + status | Can traverse the PAID set directly |
| Partition only by customer, status filtered after reading | May read many discarded items |
| Index on customer + status + time exists | Can avoid reading most items of other statuses |
| Full table scan by status | Broad read, even though response has only 20 rows |

In DynamoDB, distinguish **Limit**, **Count**, **ScannedCount**, and **LastEvaluatedKey**; FilterExpression can cause a page to read many items yet return very few. In MongoDB, inspect **keysExamined/docsExamined/nReturned**; in Cassandra, monitor partitions touched, rows/tombstones read, timeouts, and page counts.

An indicator describing excess reading:

\[
\text{Read Amplification Ratio}
= \frac{\text{items/rows examined or read}}{\text{items returned}}
\]

This is an analytical ratio, not a standardized metric across every engine. Nor does it replace actual bytes I/O or latency; however, it helps spot a query that returns little while scanning far too much.

## 20. Sorting and Pagination Must Rely on a Stable Order

An order history API often specifies:

~~~text
Sort: createdAt DESC
Limit: 20
~~~

If two orders share the same **createdAt**, their order may be unstable without a secondary key. You should include **orderId** or a unique ID as a tie-breaker:

~~~text
createdAt DESC, orderId DESC
~~~

In MongoDB:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

A cursor for the next page can be based on **(lastCreatedAt, lastId)**:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "customer-07",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-14T09:00:00Z") } },
    {
      createdAt: ISODate("2026-11-14T09:00:00Z"),
      _id: { $lt: "order-1001" }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

This example assumes **_id is a String** ordered consistently with the index; do not mix String and ObjectId arbitrarily or compare IDs using mismatched types. If the application allows createdAt to be mutated, the cursor may no longer be snapshot-stable; an immutable timestamp rule or an appropriate snapshot/watermark is needed.

With DynamoDB, pagination typically passes **LastEvaluatedKey** as **ExclusiveStartKey** in the next request. That is the native Query/Scan mechanism, not a numeric page offset, and should not be replaced by "skip N items" at large scale. Across multiple partitions/shards, the application may need to hold per-source cursors and merge results.

**Keyset/cursor pagination** is generally better suited than deep offsets for large, continuously changing datasets, though you must define what happens when records are inserted or deleted between reads.

## 21. Consistency Boundaries Do Not Appear Automatically Just Because Data Shares a Key

Placing items under the same partition key makes group queries convenient, **it does not mean multiple items automatically update atomically like a single document**.

For example:

~~~text
Customer partition:
  ORDER#1001 -> status PAID
  ORDER#1002 -> status PENDING
  SUMMARY    -> totalPaid = 1
~~~

If you want to change order-1002 to PAID **and** increment totalPaid, both items must be updated with aligned business intent. In DynamoDB, this may require transactions/conditional writes within supported limits, or accepting summary as an eventually updated and reconciled read model. A shared PK alone does not protect the total.

In Cassandra, partition-level write guarantees, batches, and lightweight transactions each have specific semantics; **sharing a partition** does not mean the system automatically enforces arbitrary business invariants across rows.

In MongoDB, writes to **a single document** are atomic at document scope, but when related data spans multiple documents, transactions or other workflows must be evaluated. Never confuse a **shared access path** with a **transaction boundary**.

## 22. Identifier Keys Should Be Stable and Reflect Ownership

A finalized order normally has a **stable orderId**, whereas **status** changes multiple times.

~~~text
Order identity:
  tenantId + orderId

Mutable fields:
  status, shippingAddress, paymentStatus, updatedAt
~~~

If status is part of the primary key, every state transition may require moving data to another key or writing a new copy. If status is used in a **read model**, synchronization can be designed separately.

Similarly, **customer email** is rarely a good sole storage key for a customer if emails can change or have complex normalization rules. A **stable customerId** is usually better suited as the identifier, while email can be protected by a tenant-scoped unique index.

Keys must also support authorization:

- TenantId in a logical/partition key helps express access scope and prevent mixing data, but **does not replace authorization**.
- APIs must never trust a client-supplied tenantId blindly; it must come from or be verified against the authenticated context.
- Querying solely by orderId without an owner/tenant condition can expose data if the application skips permission checks.
- Unique indexes and storage keys protect identity uniqueness; **they do not verify that a user is allowed to view or modify that item**.

## 23. Secondary Indexes and Derived Read Models Must Be Updated Correctly on Writes

Suppose the source of truth is:

~~~text
orders_by_id:
  order-1001 -> {customerId, status, createdAt}
~~~

And the read models are:

~~~text
orders_by_customer:
  customer-07 + createdAt -> order-1001

orders_by_status:
  shop-a + PAID + createdAt -> order-1001
~~~

When status changes **PENDING → PAID**, the primary path updates status. The read model by status must:

1. Remove the **PENDING** entry if present.
2. Create or update the **PAID** entry.
3. Avoid reapplying an older event after a newer event.
4. Avoid creating duplicate entries when a consumer retries.
5. Reconcile missed entries if a worker stops mid-flight.

~~~mermaid
flowchart TD
    A["Write source-of-truth order"] --> B["Emit change event/outbox"]
    B --> C["Consumers update indexes/read models"]
    C --> D["Read path by customer"]
    C --> E["Read path by status"]
    C --> F["Read path by SKU"]
    C --> G["Monitor lag, duplicates, and mismatches"]
    G --> H["Replay/backfill/reconcile when needed"]
~~~

If a secondary index is managed internally by the engine, the database is responsible for updating it per product guarantees. If it is an **application-maintained access table**, you must design the write path and recovery mechanisms explicitly.

An asynchronous read model **should not be used as the sole authority for enforcing a hard write invariant**, such as "sell only if stock remains" or "confirm a seat only once." Those decisions require conditional write mechanisms at the authoritative source.

## 24. Storage Space, Write Amplification, and Read Amplification

Suppose an order appears in:

~~~text
1 source record by orderId
1 index entry by customerId
1 entry by status + time
1 entry by product SKU (potentially multiple entries per order)
~~~

A single status change may require updating multiple read entries/indexes. This is **model-level write amplification**. Meanwhile, lacking a suitable access path can force queries into broad scans — **read amplification**.

Both costs should be weighed side by side:

| Question | Favors a new read path | Favors existing index/source |
|---|---|---|
| Does the query run many times per second? | May justify investing in a read model | If rare, likely not worth it |
| Does the query scan very broadly? | A new key path can reduce cost | Existing index may already suffice |
| Does source data mutate frequently? | Extra copies raise sync cost | Reference/lookup may be simpler |
| Is immediate consistency required? | Use a read path with matching guarantees | Avoid eventual read models for hard decisions |
| Are there very many query dimensions? | Cannot create unbounded tables for every dimension | Consider dedicated search/analytics |
| Is the dataset growing rapidly? | Partition bucketing may be necessary | Redesign if a partition grows unbounded |

Do not assume "there is only one fastest query" if that query reads millions of items, or "adding indexes always speeds things up" when the index does not match the query and inflates write cost too much.

## 25. Quick Access Path Sizing Before Implementation

Suppose:

~~~text
1,000,000 customers
Average 50 orders/customer/year
Hot data retention 2 years
Average 1,000 bytes payload/order
~~~

Order count:

\[
1\,000\,000 \times 50 \times 2 = 100\,000\,000
\]

Estimated raw payload:

\[
100\,000\,000 \times 1\,000
= 100\,000\,000\,000\ \text{bytes}
\approx 100\ \text{GB}
\]

This figure **excludes** indexes, metadata, replication, compression, backups, logs, or access-pattern copies.

If each customer averages 100 orders over 2 years, the average customer partition is not large. Yet averages conceal large customers. Measure **p50/p95/p99/max orders per customer**, rather than applying the average of 100 to every customer.

Suppose one enterprise customer writes 100,000 orders/day, 1 KB per order:

\[
100\,000 \times 1\,000
= 100\,000\,000\ \text{bytes/day}
\approx 100\ \text{MB/day}
\]

A long-lived partition accumulating by customer can become too large or hot in some engines; bucketing by day/month or sharding may be needed, though full-history queries will then need to span multiple buckets.

**Key models must be chosen based on actual data distribution and load rates, not just averages on an architecture slide.**

## 26. Observing Access Paths After Launch

A key design that looks good on paper needs validation with metrics.

| Metric/observation | Meaning |
|---|---|
| **p50/p95/p99 latency** by access pattern | Actual query response time |
| **Bytes read vs bytes returned** | Detects excess I/O from scans or fetching large payloads |
| **Rows/items examined vs returned** | Detects post-read filtering after broad reads |
| **Partition fan-out** | How many partitions/shards one request touches |
| **Partition size p95/p99/max** | Detects wide partitions |
| **Hot key/partition rate** | A few keys consuming disproportionate resources |
| **Index hit/query plan** | Whether queries use the intended index |
| **Pagination depth** | Whether users page too deeply and whether cursors stay stable |
| **Write amplification** | How many index/read-model updates one source write triggers |
| **Read model lag** | Replication delay of derived views relative to source |
| **Throttling/conflict/retry** | Hot partitions or contended updates |
| **Storage/index growth** | How much extra access paths cost |

By product:

- **MongoDB:** **explain("executionStats")**, keys/docs examined, winningPlan, sort/fetch/scan stages, number of targeted shards in sharded deployments.
- **DynamoDB:** inspect **ConsumedCapacity**, **Count**, **ScannedCount**, **LastEvaluatedKey**, throttling/hot key signals, and metrics from CloudWatch or equivalent observability tools.
- **Cassandra:** tracing/metrics/query latency, partitions/rows/tombstones read, read/write timeouts, token/partition distribution, and compaction.
- **Redis:** latency, command count, memory, key size, slowlog, hot keys, eviction/cache hits, and hash slot skew in cluster mode.
- **Bigtable/HBase:** load distribution across tablets/regions, row-key range sizes, hotspots, and scan latency.

Not every system exposes the exact same metrics or names. What matters is tying metrics to the **specific access path being measured**, rather than looking only at cluster-wide average CPU.

## 27. Common Anti-Patterns

### Anti-pattern 1: "With LIMIT 20, the query is definitely cheap"

Wrong, because the system may scan millions of items before finding 20 that match the filter. Always check how many items/rows are examined before returning results.

### Anti-pattern 2: "customerId is the primary key, so put the entire history in one partition"

Not necessarily suitable. A customer can accumulate millions of records; estimate size and retention, and consider time buckets or a separate read model.

### Anti-pattern 3: "Putting timestamp at the start of the key makes time queries fast"

In some ordered key stores, an increasing leading timestamp creates a hot write region. Moreover, querying per device may interleave many different devices.

### Anti-pattern 4: "Adding FilterExpression creates an index on status"

False in DynamoDB. FilterExpression is applied after items have already been read by Query/Scan; it does not replace KeyConditionExpression or a GSI.

### Anti-pattern 5: "Items sharing a partition key update atomically together"

No such general rule exists. You must know each engine's transaction/conditional write capabilities and guarantee boundaries.

### Anti-pattern 6: "A hashed shard key makes every query faster"

Hashing helps spread load, but destroys range contiguity; time-range queries may have to fan out and merge across many shards.

### Anti-pattern 7: "With an index on _id, a sharded query by _id always targets one shard"

If the shard key differs from _id and the query lacks routing info, check the exact shard-targeting behavior for your version and configuration.

### Anti-pattern 8: "Indexing every field removes the need for schema design"

Many indexes increase write cost and storage, while mismatched filters/sorts/ranges can still scan broadly. Some engines do not support arbitrary queries even with limited indexes.

### Anti-pattern 9: "A source record only ever needs one key"

For identity, one key may suffice, but applications have multiple access patterns. Decide on secondary indexes/read models based on measured benefit.

### Anti-pattern 10: "Naming a field partitionId automatically determines storage placement"

False. Only actual database schema/index/partitioning configuration controls routing; a field name inside a document does not create partitioning on its own.

## 28. Process for Designing Primary Access Paths

~~~mermaid
flowchart TD
    A["List query & write patterns"] --> B["Select priority queries, SLOs, and scope"]
    B --> C["Which keys are known from the request?"]
    C --> D["Choose identity / partition / sort key"]
    D --> E["Estimate cardinality, size, skew, growth rate"]
    E --> F{"Hot or wide partition risk?"}
    F -->|Yes| G["Controlled bucketing/sharding/key change"]
    F -->|No| H["Design key/range queries"]
    G --> H
    H --> I["Identify queries unsupported by primary key"]
    I --> J["Secondary index / read model / analytics as needed"]
    J --> K["Verify consistency, updates, and deletes"]
    K --> L["Measure plan, scanned/returned, latency, and cost"]
    L --> M{"Meets requirements?"}
    M -->|No| D
    M -->|Yes| N["Monitor as data and queries evolve"]
~~~

These steps apply to most NoSQL problems:

1. **Specify concrete queries:** input keys, filters, sorts, limits, ranges, payloads, and frequency.
2. **Choose prioritized access paths:** point lookup, range per entity, or time-based aggregation.
3. **Define stable identity:** business key, tenant scope, and uniqueness.
4. **Choose partition/shard key by routing capability and load distribution**, not merely entity name.
5. **Choose sort/clustering key** if the engine supports it, based on query order and tie-breakers.
6. **Estimate partition size and hotspots:** p95/p99/max, data growth, and retention period.
7. **Identify queries unserved by the primary key** and choose indexes/read models/analytics deliberately.
8. **Design authorization, concurrency, transactions, and lifecycle**: access keys do not automatically enforce invariants.
9. **Design cursor/pagination and handling of data mutations during reads**.
10. **Benchmark/observe** items read, fan-out, latency, and write amplification.

## 29. Practice Exercises

### Exercise 1 — From Requirements to Keys

An API needs to fetch **a customer's 20 newest orders** and **a single order by orderId**. Propose a primary access path for each query, and explain why a key of **PK=customerId, SK=createdAt#orderId** does not directly allow GetItem by orderId when customerId is unknown.

### Exercise 2 — Composite Key

Design a key from **tenantId + customerId + createdAt + orderId**. State the timestamp formatting rules, delimiter escaping rules, and how to ensure two orders with the same timestamp remain uniquely identifiable.

### Exercise 3 — DynamoDB Query vs Filter

A customer has 10,000 orders, of which only 50 are PAID. The API queries by customer PK using **FilterExpression status=PAID** and **Limit=20**. Why might the first page return fewer than 20 PAID orders? Propose a GSI/read model and how to handle LastEvaluatedKey.

### Exercise 4 — Cassandra Range Query

Design an events table keyed by **tenant + device + day**, clustered by **time DESC + eventId**. Write CQL to fetch the 100 newest events in a day. Explain what happens if you need to read 30 days or find all ERROR events across the entire tenant.

### Exercise 5 — Partition Sizing

A sensor writes **25 events/second** with 90-day raw retention. Compare rows/partition when bucketing by day versus by hour. Explain when each choice risks creating overly wide partitions or large query fan-out.

### Exercise 6 — Redis Secondary Access Path

Orders are stored at key **order:{id}**. You need to read a customer's 20 newest orders. Propose a customer Sorted Set, how to update it when orders are created/deleted, and a policy for handling cases where an order value exists but the Sorted Set is missing the ID.

### Exercise 7 — MongoDB Compound Index

A collection has the **(_id)** index, while a frequent query filters on **tenantId + customerId** and sorts by **createdAt DESC**. Design an appropriate compound index and describe how to use **explain("executionStats")** to compare it against COLLSCAN. Why does an index solely on status help little for this query?

### Exercise 8 — Many-to-Many Reverse Queries

Create **enrollments_by_student** and **enrollments_by_course** in Cassandra. If an admin page needs **the 50 newest enrollments by enrolledAt**, how must the clustering design change? What are the trade-offs if a course has one million students?

### Exercise 9 — Hot Keys

One enterprise customer creates 200,000 orders/day while thousands of other customers have only a few orders each. If partitioned by customerId, what risks emerge? Sketch a bucketing/sharding scheme and how to merge results for the 20 newest orders.

### Exercise 10 — Status Transitions

The development team wants to use **status** as the primary component of the source key because reporting screens frequently filter PAID. Analyze the cost when an order transitions **PENDING → PAID → REFUNDED**, and propose a source keyed by orderId plus a status-based index/read model.

### Exercise 11 — Point Lookup and Authorization

An API receives only **orderId**, and the database can locate the record very quickly via its primary index. Why is tenant/owner verification still required? Describe how to structure logical keys or read conditions so user A cannot view user B's order.

### Exercise 12 — Keyset Pagination

Multiple orders share the same **createdAt**, and clients load history in pages of 20 rows. Design an ordering of **createdAt DESC, orderId DESC**, represent the cursor, and write the next-page condition. Explain the issue when new orders are inserted between page loads.

### Exercise 13 — Synchronizing a Secondary Read Model

A source order updates its status to PAID; the application also maintains an **orders_by_status** table. Describe how to emit events, prevent duplicate and out-of-order processing, clean up old-status entries, manage checkpoints, and run reconciliation jobs. Why might reading this table be unsuitable for enforcing a payment invariant?

### Exercise 14 — Hybrid Systems

An application uses MongoDB as the order source of truth, Redis for caching by orderId, and Elasticsearch or a search engine for text queries. Analyze the primary access path of each system, when to read from the source of truth, and how to handle stale cache/search index entries when an order is deleted or changes ownership.

### Exercise 15 — Metric-Driven Evaluation

A new proposal adds a GSI/read model to optimize a rare query. Build a table of metrics to measure: query volume, p95 latency, scanned/returned, index size, write amplification, consistency, partition skew, synchronization cost, and SLO criticality. Use this to explain when to keep the source model as-is and when to introduce a new access path.

---

**Conclusion:** In NoSQL, **a storage key does more than identify data; it determines how data is located, organized, and read most efficiently**. A well-chosen key enables point lookups or range queries without broad scans. Partition keys govern distribution and read scope limits; sort/clustering keys govern ordering and pagination. Queries along other dimensions may require secondary indexes, read models, or tables tailored to those access patterns. To choose properly, follow the sequence: **query requirements → known keys → key/partition/sort → size and heat → secondary indexes → consistency and update costs → empirical metrics**. Choosing good keys means designing **intentional access paths**, rather than hoping the database optimizes every filter condition equally.
