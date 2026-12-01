# Composite Keys, Component Ordering, and Prefix Queryability

## 1. The problem: same set of fields, different key order changes queryability

In a NoSQL system, a key is not merely a label for a record. In many databases, the key also dictates **where data is placed**, **how records are ordered**, and **which queries can use an index instead of scanning data**.

Suppose a multi-tenant application stores orders with these attributes:

| Field | Meaning | Illustrative value |
| --- | --- | --- |
| tenantId | Data ownership unit | T01 |
| customerId | Customer | C088 |
| createdAt | Order creation time | 2026-11-14T08:30:00Z |
| orderId | Unique order code | O947 |
| status | Status | PAID |

Typical query needs include:

1. Fetch all orders for customer C088 in tenant T01.
2. Fetch that customer's orders within a time range, newest first.
3. Fetch a single order when order ID O947 is already known.
4. Fetch all PAID orders in tenant T01, regardless of customer.

If a composite key is ordered **(tenantId, customerId, createdAt, orderId)**, the first two queries fit nicely with an ordered index supporting prefix lookups. However, querying by **status** is not naturally served by this key. Changing the order to **(tenantId, status, customerId, createdAt)** helps status-based queries, while querying a single customer's history across all statuses becomes harder.

Therefore, when designing composite keys, you must start from **data access patterns** and the concrete capabilities of your database engine. Though grouped under "NoSQL," DynamoDB, Cassandra, MongoDB, Redis, and ordered key–value stores treat the concept of keys differently.

## 2. Three concepts to distinguish

### 2.1. Record identifier key

An **identifier key** establishes which record is unique. For example:

~~~text
orderId = O947

or a composite identifier:
(tenantId, orderId) = (T01, O947)
~~~

If order codes are only unique within a tenant, the pair **(tenantId, orderId)** is the complete identifier; using **orderId** alone can collide across tenants. Having a pair of fields form an identifier **does not automatically** guarantee the database can look up records fast by **tenantId** alone: that depends on index structures and physical storage.

### 2.2. Partition key and sort key

Some distributed NoSQL engines organize data by:

- **Partition key:** determines the logical storage group/region or hash value used to distribute data.
- **Sort key / clustering column:** determines the order of records inside a partition, following engine-specific rules.
- **Secondary index:** provides additional access paths when a query does not match the primary storage key.

Illustrative logical layout:

~~~text
Partition = TENANT#T01#CUSTOMER#C088

    ORDER#2026-11-15T09:10:00Z#O948
    ORDER#2026-11-14T08:30:00Z#O947
    ORDER#2026-11-12T11:00:00Z#O946
~~~

In systems with an ordered sort key, a customer's orders sit under the same partition key scope and can be queried by time range. Whether physical order is ascending or descending, whether reverse scans are supported, and per-partition limits all depend on the engine.

### 2.3. Composite keys and compound indexes are not the same thing

A **composite key** is a key formed from multiple components. Depending on the product, this could be:

- A multi-field **partition key**, such as **(tenantId, customerId)** in Cassandra.
- A **primary key** comprising a partition key and sort key, such as **(PK, SK)** in a DynamoDB table.
- A **compound index** over multiple document fields, such as **{tenantId: 1, customerId: 1, createdAt: -1}** in MongoDB.
- An application-concatenated key string, such as **TENANT#T01#CUSTOMER#C088#ORDER#O947** in a key–value store.

These four cases **do not provide the same query operators**. In particular, when an application concatenates multiple fields into **a single string** and hashes it to select a partition, the database does not understand the inner components or support prefix queries over them.

## 3. What is a leftmost prefix?

Suppose an ordered index structure is defined by a tuple of fields:

~~~text
K = (A, B, C, D)
~~~

The **leftmost prefixes** of K are:

~~~text
(A)
(A, B)
(A, B, C)
(A, B, C, D)
~~~

Tuples like **(B)**, **(A, C)**, or **(B, C)** are not leftmost prefixes because they skip a preceding component.

With a **lexicographically ordered compound index** and a supporting query engine, data sharing the same A sits in one contiguous region of the index; within region A, data sharing the same B sits adjacent; and then C and D follow. Thus, equality predicates on leading fields can efficiently narrow the read range.

Example using the order **(tenantId, customerId, createdAt)**:

| Query predicate | Relationship to prefix | Initial assessment |
| --- | --- | --- |
| tenantId = T01 | Matches A | Can seek using the leading prefix |
| tenantId = T01, customerId = C088 | Matches (A, B) | Can narrow by the first two fields |
| tenantId = T01, customerId = C088, createdAt in range | Equality on (A, B), range on C | Generally well suited for a range scan |
| customerId = C088 | Missing A | Cannot leverage the leftmost prefix in the standard way |
| tenantId = T01, createdAt in range | Skips B | Does not yield a single guaranteed narrow range for the time filter |
| status = PAID | Field absent from key | Requires another access path or filtering |

**This is a mental model for ordered multi-field indexes, not a universal guarantee across all NoSQL systems.** Engines may apply optimizer tricks, index intersections, or specialized scans; always inspect execution plans and product limits.

### 3.1. Why do equality predicates usually precede range predicates?

An index on **(tenantId, customerId, createdAt)** sorts first by tenant, then by customer, then by time. When exact **tenantId** and **customerId** values are known, the engine can jump to one contiguous index slice and scan **createdAt** values within the interval.

If only **tenantId** and **createdAt** are known, events from the same time window across many customers are scattered across different customer groups. The engine may have to read multiple slices, scan broadly, or pick another index.

A useful rule of thumb is **equality first, range second**, though fields serving **ORDER BY**, selectivity, index coverage, and optimizer behavior can shift the optimal choice. Never treat this heuristic as an absolute formula.

### 3.2. Key ordering also affects result sorting

With an index **(tenantId, customerId, createdAt DESC)**, "fetch the 20 newest orders for one customer in a tenant" can be served directly in stored order. However, "the 20 newest orders across the whole tenant, regardless of customer" no longer aligns directly, because each customer forms a separate group.

Filter predicates **and** sort order must be designed together. A query that locates records via an index may still incur an extra sort or merge step.

## 4. Concrete case: DynamoDB with partition key and sort key

In DynamoDB, a table's primary key can be a partition key alone or **partition key + sort key**. With the latter, an item is uniquely identified by **the full pair**: multiple items may share a partition key provided their sort keys differ within that partition.

Example order-table design organized by customer history:

~~~text
PK = TENANT#T01#CUSTOMER#C088
SK = ORDER#2026-11-14T08:30:00Z#O947

Attributes:
orderId = O947
status  = PAID
amount  = 125000
~~~

Well-matched direct queries:

- **Exact PK** to fetch items for a single customer.
- **Exact PK + SK condition** to fetch a time interval or an entity-type prefix.
- **Full PK + SK** to read the exact item directly.

Illustrative DynamoDB Query request (field names, timestamps, and values are examples):

~~~json
{
  "TableName": "Orders",
  "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
  "ExpressionAttributeValues": {
    ":pk": { "S": "TENANT#T01#CUSTOMER#C088" },
    ":prefix": { "S": "ORDER#2026-11" }
  }
}
~~~

This condition returns November 2026 orders if every SK consistently follows **ORDER#YYYY-MM-DD...**. Prefix filtering on SK here is a capability of **Query on the sort key**, not an arbitrary prefix query over PK.

To query a range on SK, you can use a condition like:

~~~text
PK = TENANT#T01#CUSTOMER#C088
AND
SK BETWEEN ORDER#2026-11-01 AND ORDER#2026-11-30T23:59:59Z
~~~

In production systems, prefer clean half-open boundaries such as **[start of month, start of next month)** in the application layer, expressing the SK condition with DynamoDB-supported comparison operators. Ensure the timestamp encoding preserves chronological order and covers full timestamp precision.

**Limits to remember:**

1. Table Queries require an equality condition on **the entire PK value**. You cannot pass only the prefix **TENANT#T01** and expect DynamoDB Query to fetch all partition keys starting with that prefix.
2. **begins_with** applies to an appropriate sort key; it does not work on arbitrary attributes or partition keys.
3. **FilterExpression** runs after items matching the key condition are read; it does not turn **status** into an efficient primary access path.
4. If you need tenant-wide queries by status, consider a **GSI** with an appropriate key or a separate projection. GSIs carry their own storage/write costs and read consistency semantics; GSI reads do not support strongly consistent reads.
5. High-traffic partition keys can still create hot spots. Adding month suffixes, buckets, or key distribution only helps once you have planned how to query and aggregate across buckets.

A common pattern is adding a dedicated lookup item:

~~~text
PK = TENANT#T01#ORDER#O947
SK = META
~~~

If you choose this model, the application must define which item is the source of truth, how items stay consistent, and whether transactional writes are needed. This is a **separate query projection**, not a free lookup over the original key.

## 5. Concrete case: Cassandra with composite partition key and clustering columns

Cassandra explicitly separates **partition key** and **clustering columns** in the primary key. Example orders table:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id text,
    status text,
    total decimal,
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

How to read this definition:

- **(tenant_id, customer_id)** is the **composite partition key**: both together identify one logical partition.
- **created_at**, followed by **order_id**, are **clustering columns**: they determine row ordering and uniqueness within the partition.
- **status** and **total** are non-primary-key attributes.

A query aligned with this model:

~~~sql
SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE tenant_id = 'T01'
  AND customer_id = 'C088'
  AND created_at >= '2026-11-01T00:00:00Z'
  AND created_at <  '2026-12-01T00:00:00Z'
LIMIT 20;
~~~

Here, equality on **the entire partition key** routes the query to the target partition; the range on the first clustering column narrows the rows scanned. **DESC** ordering is already defined for **created_at**.

Do not misinterpret a Cassandra composite primary key as "any prefix can be queried like a B-tree":

- Having **tenant_id** alone does not let you efficiently query all rows without knowing **customer_id**; both are parts of the same composite partition key.
- Restrictions on clustering columns are sequential: filtering deeply on **order_id** typically requires constraining preceding clustering columns, depending on query form.
- CQL does not provide relational-style business JOINs; you typically build **query-driven tables**, such as **orders_by_status** or **orders_by_id**, for other access patterns.
- **ALLOW FILTERING** is not a sustainable substitute for a proper key model; it can trigger wide reads and unpredictable performance.

If a customer's order count grows unboundedly within a single partition, consider bucketing by month/quarter or another queryable rule. Once a bucket is added to the partition key, every query must know the bucket or fan out across buckets and merge results.

## 6. Concrete case: MongoDB with compound indexes

MongoDB supports compound indexes across multiple document fields. For example:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  orderId: 1
});
~~~

Field order in the index matters. A matching query:

~~~javascript
db.orders.find({
  tenantId: "T01",
  customerId: "C088",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1 }).limit(20);
~~~

Because the first two fields are filtered by equality and the timestamp immediately follows, the index can satisfy both the filter and the sort order. MongoDB can optimize more complex queries too, but real-world effectiveness should be verified with **explain()** on representative data and distributions.

Comparing queries:

| Query | Ability to use the compound index above |
| --- | --- |
| tenantId | Uses the leading prefix |
| tenantId + customerId | Uses the first two prefix fields |
| tenantId + customerId + createdAt range | Uses equality prefix followed by range field |
| customerId without tenantId | Missing the leading field; typically not an efficient path on this index |
| tenantId + createdAt range, without customerId | Skips the middle field; index can narrow by tenant but cannot guarantee a tight time scan |
| tenantId + status | `status` is not in the index; consider a dedicated index if common |

**Difference from DynamoDB:** a MongoDB compound index indexes independent fields, whereas DynamoDB's **PK = TENANT#T01#CUSTOMER#C088** is **a single attribute value**. Field-prefix rules of a compound index do not directly translate to string prefixes of a DynamoDB partition key.

**Difference from Cassandra:** a compound index is a secondary access structure; it does not inherently define logical partitioning for the entire collection the way Cassandra's partition key does. A sharded MongoDB collection also has its own shard key; shard-routing rules must be factored in for distributed clusters.

## 7. Key–value stores: string-concatenated keys do not create prefix indexes automatically

In Redis or similar key–value stores, an application might name keys like:

~~~text
tenant:T01:customer:C088:order:O947
tenant:T01:customer:C088:order:O948
tenant:T01:customer:C099:order:O949
~~~

This naming convention improves readability and avoids key collisions. However, standard key reads still require **the full key name**.

For example, in Redis, **SCAN with MATCH** can iterate keys matching a pattern:

~~~text
SCAN 0 MATCH tenant:T01:customer:C088:order:* COUNT 100
~~~

This is not equivalent to an optimized prefix index lookup by tenant/customer. Redis SCAN is an iterative cursor operation requiring potentially many round-trips whose traversal cost scales with the keyspace; COUNT is only a hint, and under concurrent mutations iteration can yield duplicates or miss keys in certain cases. It is unsuitable as a replacement for large-scale online business queries.

If you need "the 20 newest orders for a customer," maintain a **per-customer sorted set** scored by timestamp or a dedicated index structure; the application must update and clean up that index according to clear rules.

Some ordered key–value stores natively support key-range scans. In those engines, encoding keys into order-preserving byte sequences creates efficient prefix ranges. Always check the product contract: **prefix scanning comes from the storage/index structure**, not merely from keys sharing leading characters.

## 8. Encoding components into keys: how to stay accurate and ordered

When building string or byte keys manually, the encoding must preserve both **uniqueness** and **ordering**. A "human-readable" key is not automatically query-safe.

### 8.1. Avoid collisions from ambiguous concatenation

If concatenated directly:

~~~text
(tenant="AB", customer="C")  -> "ABC"
(tenant="A",  customer="BC") -> "ABC"
~~~

Two distinct value tuples produce the exact same key.

Adding a delimiter without escaping can also collide:

~~~text
("A|B", "C") -> "A|B|C"
("A", "B|C") -> "A|B|C"
~~~

Mitigation techniques include:

- Length-prefixing each component: **3:ABC2:DE**.
- Escaping delimiters with a reversible decoding rule.
- Using the database's official tuple encoder, if provided.
- Using separate key columns/attributes where supported by the engine.

The goal is for **every valid value tuple to map to a unique key byte sequence** that can be decoded unambiguously. Pick one encoding scheme, version it explicitly, and apply it identically on writes and reads.

### 8.2. Lexicographical string order differs from numeric order

If integers are stored as variable-length strings:

~~~text
"1"
"10"
"100"
"2"
"20"
~~~

This is standard lexicographical order, not numeric order. For non-negative integers within a known bound, use fixed-width zero-padded strings:

~~~text
000001
000002
000010
000020
000100
~~~

This only works if the fixed width covers every possible value. For negative numbers, floating-point numbers, arbitrary-precision numbers, or binary keys, use an order-preserving encoding compatible with the storage engine's comparator rather than ad-hoc zero-padding.

### 8.3. Timestamps must be normalized to sort properly

If using ISO 8601 strings, standardize on UTC, fixed precision, and fixed field width:

~~~text
2026-11-03T09:05:07.000Z
2026-11-14T08:30:00.000Z
2026-12-01T00:00:00.000Z
~~~

Under this uniform format, lexicographical order matches chronological order. Never mix timestamps with differing timezone offsets, variable fractional-second widths, or unnormalized date formats and expect string sorting to remain chronologically accurate.

When multiple orders share the same timestamp, append a stable identifier after the timestamp:

~~~text
SK = ORDER#2026-11-14T08:30:00.000Z#O947
~~~

This prevents key collisions when two orders share a timestamp and guarantees deterministic ordering. If you need **newest first**, use clustering/index sort direction or reverse scans; do not blindly invert timestamp characters without verifying that inverted encoding preserves exact order.

### 8.4. Standardize normalization and versioning

Rules to lock down upfront:

| Issue | Rule to specify |
| --- | --- |
| Letter casing | Are tenantId and customerId case-sensitive? |
| Unicode | Is Unicode normalized prior to encoding? |
| Null values | Are nulls forbidden or encoded with a dedicated token? |
| Delimiters | How are delimiters escaped? |
| Timestamps | UTC, fixed precision, tie-breaking on equal timestamps |
| Numeric types | Value domain and order-preserving encoding |
| Versioning | e.g., a **v1#** prefix to support convention changes |
| Key length | Engine key byte limits and index storage overhead |

Changing component order once data already exists usually means **changing access paths** and planning backfills, dual-read/dual-write transitions, or building new indexes.

## 9. How do prefix queries on ordered keys actually work?

Suppose an ordered KV store stores keys in byte order and supports range scans:

~~~text
T01|C088|2026-11-13|O946
T01|C088|2026-11-14|O947
T01|C088|2026-11-15|O948
T01|C099|2026-11-14|O949
T02|C088|2026-11-14|O950
~~~

With an order-preserving encoder and clear component boundaries, a query starting from prefix **T01|C088|** reads a **contiguous range**:

~~~text
start: "T01|C088|"
stop:  first key strictly beyond prefix "T01|C088|"
~~~

In simple ASCII examples, a prefix range can be expressed using start **T01|C088|** and an exclusive upper bound computed as the **prefix successor**. Exact upper-bound calculation depends on byte order, encoding, and the store's API; never blindly append an arbitrary character to form the upper bound.

To filter November, you can use a cleanly bounded time range:

~~~text
lower = "T01|C088|2026-11-01"
upper = "T01|C088|2026-12-01"
range = [lower, upper)
~~~

Visualizing the key hierarchy:

~~~mermaid
flowchart TD
    A["Tenant"] --> B["Customer within tenant"]
    B --> C["Timestamp within customer"]
    C --> D["Order ID at the same timestamp"]
    A -. "filter tenant" .-> E["Broad range"]
    B -. "filter tenant + customer" .-> F["Narrower range"]
    C -. "add time interval" .-> G["Time range"]
~~~

This diagram shows **logical sort order**. It only translates into an efficient range scan if the underlying store maintains ordered keys and supports that query shape. In a hash-partitioned store, keys sharing the same prefix can reside on completely different nodes.

## 10. Design keys from query sets rather than object structure

Returning to multi-tenant orders, build a query table before finalizing keys:

| Query | Predicates and ordering | Recommended access path |
| --- | --- | --- |
| Q1. View a customer's order history | tenant + customer, newest first | Keyed by tenant/customer; timestamp as sort/clustering key |
| Q2. View an order by ID | tenant + orderId | Direct lookup key or secondary index |
| Q3. View PAID orders for a tenant | tenant + status, newest first | Secondary index or projection by tenant/status/time |
| Q4. Monthly revenue report | tenant + time range, SUM across orders | Time-indexed read model, pre-aggregated table, or analytics system |

Do not force a single key to serve all four queries optimally when their access patterns conflict. A practical design might select:

~~~text
Base access:
  tenantId, customerId -> createdAt DESC, orderId

Lookup by order:
  tenantId, orderId -> order record

Read by status:
  tenantId, status -> createdAt DESC, orderId
~~~

Depending on the database, these can be a primary key plus secondary indexes, query-specific physical tables, or event-driven projections. Whenever data is duplicated, define the source of truth and reconciliation strategy.

### 10.1. Costs of extra access paths

Each additional secondary index or projection brings read speed at the cost of:

- Storage footprint and write amplification whenever an order is created or updated.
- Multi-place updates whenever **status** changes.
- Stale reads if the projection updates asynchronously.
- Backfill work when adding an index to existing data.
- Monitoring replication lag, replay tooling, and drift detection.

Weigh query frequency, latency SLAs, storage cost, read/write ratio, and operational overhead before adding another index.

### 10.2. Avoiding oversized or hot partitions

A **tenantId**-only partition key can create massive partitions if a tenant has millions of orders or intense write bursts. **(tenantId, customerId)** splits data finer, though an extraordinarily active customer can still become a hot spot.

One approach is adding a **time bucket** or **load-distribution bucket**:

~~~text
PK = TENANT#T01#CUSTOMER#C088#MONTH#2026-11
SK = ORDER#2026-11-14T08:30:00Z#O947
~~~

The upside is bounding partition size per interval. The trade-off is that viewing 12 months of history requires querying multiple partitions, merging results, handling pagination, and preserving global ordering. Adding random buckets forces per-customer queries to fan out across multiple buckets.

**More granular partition keys do not automatically mean faster queries:** you must balance load distribution against how many partitions a single read operation has to touch.

## 11. Common mistakes

### Mistake 1: Creating a prefixed key name and assuming you can query the whole group

For example, **tenant:T01:customer:C088:order:O947** is a single opaque key in Redis. Structured naming is helpful, yet `GET tenant:T01` cannot return all orders sharing that prefix. You need a separate index or data model.

### Mistake 2: Putting every component into a hashed partition key

Using **hash(tenantId, customerId, createdAt, orderId)** scatters a customer's orders without preserving chronological proximity. That helps write spread, but loses the contiguity needed for history queries unless backed by a sort key or secondary index.

### Mistake 3: Placing a high-cardinality field first just because it is "selective"

**orderId** is highly selective, yet putting it first in an index intended for customer order history blocks **tenant + customer** prefix lookups. Selectivity matters, but so do predicate shapes, sort order, and prefix usability.

### Mistake 4: Placing a range field before fields filtered by equality

With an index ordered **(tenantId, createdAt, customerId)**, querying "all orders for C088 in November" may have to scan across many customers in that date range and filter for `customerId`. If per-customer queries dominate, **(tenantId, customerId, createdAt)** is typically much better suited.

### Mistake 5: Confusing key uniqueness with business consistency

A **(tenantId, orderId)** key prevents duplicate identifiers within its enforced scope, but does not automatically enforce "no overselling inventory," "no double charging," or "order status and stock always update atomically." Those invariants require transactions, conditional writes, idempotency, or dedicated consistency workflows.

### Mistake 6: Forgetting byte-level ordering and formatting

Date keys formatted as **DD/MM/YYYY**, timestamps mixing timezones, or unpadded sequence integers cause lexicographical sorting to diverge from intended order. Every key producer must adhere to the exact same encoding.

### Mistake 7: Assuming every prefix-matching query is cheap

Even when a query matches a valid prefix, the **tenantId** prefix alone may span millions of records. Enforce **limit**, **pagination**, tight time bounds, and sufficiently narrow indexes. Measure records scanned and p95/p99 latencies—not just whether the query runs.

## 12. Step-by-step workflow for choosing composite keys in a new model

**Step 1 — List required queries.** Document each query with equality filters, range filters, sort order, result limits, and real frequency.

**Step 2 — Define the identity key.** Which fields guarantee uniqueness? Is it multi-tenant? What is the uniqueness scope?

**Step 3 — Choose the primary access model.** In DynamoDB, define PK and SK; in Cassandra, define partition key and clustering columns; in MongoDB, choose field order in compound indexes; in ordered KV stores, define encoding and ranges.

**Step 4 — Validate prefix alignment against the exact engine.** Mark which predicates match a leftmost prefix, which need the full partition key, which are range predicates on sort/clustering fields, and which require another index.

**Step 5 — Check hot spots and partition sizes.** Test against the busiest tenant/customer, not just averages. Evaluate bucketing if needed and calculate its impact on cross-time queries.

**Step 6 — Lock down encoding and change lifecycle.** Standardize timestamps, numbers, Unicode, delimiters, versioning, and data migration paths when keys change.

**Step 7 — Measure on representative data.** Inspect query plans, records read, write amplification, latency, and index footprint. A model that looks sound on paper can still fail under heavy data skew.

## 13. Practice exercises

### Exercise 1: Multi-field index

A document database has compound index **(tenantId, departmentId, createdAt DESC, employeeId)**. Determine which queries benefit from the prefix:

1. Fetch all profiles in tenant T01.
2. Fetch profiles in department D02 of tenant T01, newest first.
3. Find all profiles for employee E03 without knowing the tenant.
4. Fetch profiles within a date range for tenant T01, without knowing the department.

**Suggested answer:** (1) uses the leading prefix; (2) uses the first two components plus `createdAt` ordering; (3) lacks the leading fields; (4) specifies tenant but skips department, so it lacks a simple narrow date scan. This guidance applies to ordered compound indexes; still verify the execution plan.

### Exercise 2: Choosing key order for time-series queries

A monitoring app has a dominant query: "Fetch the 100 newest events for device X in a tenant." Candidates:

~~~text
A. (eventId, tenantId, deviceId, timestamp)
B. (tenantId, deviceId, timestamp DESC, eventId)
C. (tenantId, timestamp DESC, deviceId, eventId)
~~~

If using a single ordered compound index, **B** best fits the described query: filter by known tenant and device first, then read newest timestamps. **A** suits lookups by `eventId`; **C** suits a tenant-wide event feed but is less favorable for a single device.

### Exercise 3: Moving to a key–value store

You store keys formatted as **order:T01:C088:2026-11-14:O947** in a store that only supports exact-key reads. New requirement: "Fetch all orders for C088 in November."

**Suggested answer:** You cannot assume efficient prefix queries exist just because key names use colons. Design an explicit index list keyed by tenant/customer/month, a time-scored sorted set, a secondary index, or move the workload to a store supporting range scans. Also design index updates when orders are edited or deleted.

### Exercise 4: Reordering components

The system currently has index **(tenantId, customerId, createdAt)**. A new screen requires "the 20 newest orders across the whole tenant, regardless of customer." Explain why the existing index may be insufficient and propose a solution.

**Suggested answer:** Orders are grouped by customer before timestamp; reading the head of each customer group and merging/sorting is not like scanning one contiguous tenant-wide slice. You may need an index or projection **(tenantId, createdAt DESC, orderId)**, depending on engine support, factoring in extra write and sync costs.

## 14. Summary

The essence of working with **composite keys** is separating three questions: **which key identifies the record**, **which components determine partitioning**, and **which ordering enables prefix or range queries**. In an ordered compound index, leading fields define the lookup range; skipping a middle field forfeits the contiguous key range advantage.

However, **prefix rules only apply within the exact data structures and APIs of each engine**. DynamoDB requires the full partition key value on Query and supports prefix conditions on the sort key; Cassandra enforces partition/clustering semantics; MongoDB uses field prefixes on compound indexes; and a manually concatenated Redis key string does not become a prefix index. Design from real queries, encode keys unambiguously, check for hot spots, and measure performance on representative data.
