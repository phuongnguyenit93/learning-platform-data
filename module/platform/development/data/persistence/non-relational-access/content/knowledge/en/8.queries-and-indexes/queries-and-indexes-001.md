# Key-Based Queries vs. Full Scans

In NoSQL databases, two calls that return the exact same record can have vastly different costs. If the application knows **the key to reach the exact data**, the database management system can usually limit the read scope. If the application only provides a condition not supported by a key or index, the system may have to **scan a large amount of data**, sometimes across multiple nodes. Result correctness alone does not indicate query efficiency.

This lesson belongs to the **Queries and Indexes** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The goal is to help Java developers distinguish between key-based queries, index lookups, range reads, and full scans; and apply these concepts with **MongoDB** (document), **Redis** (key–value), **Cassandra** (wide-column), and **Neo4j** (graph). Understanding this access path is the foundation for choosing drivers, designing reads/writes, selecting indexes, consistency levels, and scaling strategies, while also properly handling timeouts or query errors.

## 1. One Result, Many Access Paths

Suppose there are **10 million events** and an API needs to return the 20 most recent events for user `u42` in month `2026-11`. There are at least three approaches:

1. **Know the key or partition**: use `(tenantId, userId, month)` to reach the required group of events, read in chronological order, and stop after 20 results.
2. **Use an index supporting filtering/sorting**: look up the appropriate index, fetch the corresponding records, and limit the results.
3. **Scan the data**: inspect each record or a very large set of records, filter by user, and then sort to find the 20 most recent results.

All three approaches can return the same 20 events assuming the data does not change, yet they consume different amounts of CPU, I/O, bandwidth, and inter-node communication.

| Access Path | Input Signal | System Scope to Inspect | Primary Cost/Risk |
| --- | --- | --- | --- |
| **Key lookup** | Exact identifier key such as `_id`, Redis key, or indexed business node ID | Usually narrows down quickly to a single object/key | Network latency, topology, replicas; hot keys or high load can still cause slowdowns |
| **Partition lookup + range** | Known partition key, with conditions on clustering/range | A single logical partition or a bounded set of partitions | Overly large/hot partitions; wide read ranges |
| **Index lookup** | Index supporting filter conditions, sort, projection | Index entries and possibly additional source documents/rows | Poor selectivity, many index entries, reverse lookups, write overhead of indexes |
| **Collection/table/label scan** | Condition lacks an efficient lookup path or intentionally reads every object | Many records/partitions/nodes, potentially across many machines | Latency and resource usage grow with data volume; impacts other queries |

**Do not conclude:** "having an index means O(1)", "`LIMIT 20` will only read 20 records", or "not using the primary key means a full scan". Execution mechanics depend on each database, index type, conditions, result count, and the plan chosen by the optimizer.

### 1.1. A Full Scan Does Not Mean a Wrong Query

Scanning can be **reasonable** for small datasets, background exports, offline computations, inventories, or tasks that must visit every record. The problem occurs when a low-latency API inadvertently scans an ever-growing dataset on the main request path, especially under high concurrency.

You need to ask: **Do we need to inspect all the data to return the result?** If not, find a way to use keys or indexes to narrow the scope from the start.

## 2. Keys, Indexes, Partitions, and Query Predicates

Four concepts often appear together but are not interchangeable:

- **Identifier key** uniquely identifies a record or object: e.g., `orders._id = "o1001"` in MongoDB, `profile:u42` in Redis, `User.id = "u42"` in Neo4j.
- **Partition key / shard key** helps the system determine where data is stored or which node to contact. Knowing an identifier ID is **not always enough** to route to a single shard if the ID is not the shard key or does not contain the necessary routing condition.
- **Index** is an auxiliary structure that helps locate records matching certain filter/sort expressions. An index can be built on an ID field or another business field.
- **Query predicate** is an expression specifying which data to retain, e.g., `customerId = "u42"`, `createdAt >= ...`, or `city = "Huế"`.

A query must answer two independent questions:

1. **Routing:** Which node, shard, or partition should the query be sent to?
2. **Searching within that scope:** Use an index/key to locate matching rows or scan many rows?

For example, MongoDB having an index on `customerId` on a collection sharded by another field may still have to contact multiple shards if the condition does not include the appropriate shard key. Similarly, Cassandra can route to the exact right partition yet still read too many rows within that partition if the clustering range is too broad.

```mermaid
flowchart TD
    A[Java API receives query parameters] --> B{Knows appropriate routing key?}
    B -->|Yes| C[Narrow down to partition or shard]
    B -->|No| D[May have to query multiple partitions or shards]
    C --> E{Index/ordering supports filter and sort?}
    D --> E
    E -->|Yes| F[Read smaller candidate set]
    E -->|No| G[Scan large data range]
    F --> H[Return results and query metrics]
    G --> H
```

Not every system has the same sharding, indexing, or optimizer. This diagram represents a design questioning workflow, not a fixed algorithm description across all four technologies.

## 3. MongoDB: `_id` Lookup, Collection Scans, and Indexed Queries

MongoDB stores BSON documents in collections. MongoDB creates a **unique index on `_id`** by default; looking up a single document by `_id` therefore has an optimized access path. For other fields, you must consider existing indexes, selectivity, and sorting.

### 3.1. Looking Up by Identifier Key

```javascript
db.orders.findOne({ _id: "o1001" });
```

This query can use the `_id` index to reach the specific document instead of scanning the entire collection. However, in a **sharded** collection, a query specifying only `_id` may still have to be routed to multiple shards if `_id` is not the shard key and does not provide sufficient routing criteria. **Local index lookup** and **cross-shard routing** are two separate optimization layers.

### 3.2. A Filter Condition Does Not Guarantee a Suitable Index

```javascript
db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({ placedAt: -1 }).limit(20);
```

If the collection is large and lacks a supporting index, the server may have to examine many documents, filter, and sort. Adding `limit(20)` **does not automatically guarantee** only 20 documents are examined: to select the 20 most recent documents, the system may still need to traverse a large amount of data and compute the ordering.

A compound index designed for the read pattern above:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  placedAt: -1,
  _id: -1
});

db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20);
```

The first two fields serve equality filters; `placedAt` together with `_id` support stable ordering. This is **one index candidate** that needs to be measured against real data and query frequency. Do not automatically add indexes to every field: indexes consume memory/disk and increase the cost of `insert`, `update`, and `delete`.

If a multi-tenant API always filters by `tenantId`, `tenantId` must also be considered in the filter/index; this field may also relate to partitioning policy and routing.

### 3.3. Reading the Execution Plan with `explain`

```javascript
db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
```

Signals worth reading:

| Signal in `explain` | Meaning during analysis |
| --- | --- |
| `winningPlan` | The steps chosen by the planner, e.g., index access, document fetch, filter, or sort |
| `COLLSCAN` | An execution branch is scanning the collection |
| `IXSCAN` or corresponding index access variant in the engine/version | There is an index scan step; further inspect the number of entries and document fetch step |
| `totalKeysExamined` | Number of index entries examined in execution stats |
| `totalDocsExamined` | Number of documents read/examined |
| `nReturned` | Number of documents returned |

`IXSCAN` is not always optimal; if the filter has very low selectivity, reading a huge number of index entries and then a huge number of documents is still expensive. Sometimes the planner choosing `COLLSCAN` for a small collection is reasonable. Additionally, an index may be used for filtering while an expensive sort step or base document lookup is still required.

A **useful metric** is the ratio of documents examined to results returned, alongside latency and I/O volume. For instance, a query returning 20 orders while examining 800,000 documents needs investigation, even if functionally it returns the correct result. Do not run `explain("executionStats")` indiscriminately on heavy queries in an overloaded environment; measurement has a cost.

### 3.4. Access Example from MongoDB Java Sync Driver

Assuming `mongoDatabase` is already configured and reused, and `_id` is a `String`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.List;

MongoCollection<Document> orders = mongoDatabase.getCollection("orders");

// Query by _id:
Document order = orders.find(Filters.eq("_id", "o1001")).first();

// Query by filter and sort requiring an appropriate compound index:
List<Document> recentPaid = orders.find(
        Filters.and(
            Filters.eq("customerId", "u42"),
            Filters.eq("status", "PAID")
        )
    ).sort(
        Sorts.orderBy(
            Sorts.descending("placedAt"),
            Sorts.descending("_id")
        )
    ).limit(20).into(new java.util.ArrayList<>());
```

`find(...)` in the driver does not automatically decide the index structure or shard key for the application. If the result set could be very large, apply `limit`, projection, and pagination. For sensitive reads, choose `readPreference`/`readConcern` according to desired consistency, since replicas can serve stale data depending on configuration.

## 4. Redis: Direct Key Lookup vs. Finding Keys with `SCAN`

In Redis, most operations start with a **known key**. Direct lookup by key is the strength of the key–value model:

```redis
GET profile:u42
HGET user:u42 city
EXISTS session:u42:s19
ZSCORE leaderboard:2026-11 u42
```

These are operations with specific key names. Many Redis key/field lookup commands have very small average complexity, yet latency still depends on network, value size, server load, and data structure. For example, fetching an entire massive hash or set can transfer a large number of elements; you cannot claim every keyed operation costs O(1).

### 4.1. Why `KEYS` Is Not an API Search Tool

```redis
KEYS user:*
```

The command above scans the keyspace to find every key matching the pattern. With millions of keys, it can keep the Redis server busy processing and negatively impact latency for other requests. **Do not use `KEYS` as the primary query path in a production API** to "filter a user list".

Instead, `SCAN` helps iterate through the keyspace **in batches**:

```redis
SCAN 0 MATCH user:* COUNT 100
# Suppose it returns cursor 8123 and a batch of keys.
SCAN 8123 MATCH user:* COUNT 100
# Repeat until the returned cursor is 0.
```

Understand accurately:

- `SCAN` is **cursor-based iteration**, **not a prefix search index**. `MATCH user:*` filters the keys being iterated over; it does not turn the query into a direct prefix lookup.
- `COUNT 100` is a **work hint**, not a guarantee that each round returns exactly 100 keys.
- A complete `SCAN` pass can return **duplicate keys**, and while the keyspace changes, some keys may appear or disappear depending on timing; jobs must tolerate duplicates and changes.
- In **Redis Cluster**, iterating the entire keyspace requires scanning each node appropriately according to the client/topology; calling a single node does not equate to scanning the whole cluster.
- `SCAN` is better suited for rate-limited maintenance/inventory tasks; it should not be the primary tool for filtering users by email, status, or city.

### 4.2. Searching by Attribute Requires Another Access Path

Suppose an API asks for "users in city Huế". If profiles are stored at `user:{id}`, Redis does not automatically maintain an arbitrary index on the `city` field of each value. One option is an **application-maintained secondary lookup structure**:

```redis
SADD city:hue:users u42
SADD city:hue:users u55
SREM city:hanoi:users u42

# Check if a user belongs to the group:
SISMEMBER city:hue:users u42

# Iterate a large set in batches:
SSCAN city:hue:users 0 COUNT 100
```

For score/ranking queries, a sorted set can be used:

```redis
ZADD scores:course17 920 u42
ZADD scores:course17 840 u55
ZRANGE scores:course17 0 19 REV WITHSCORES
```

Auxiliary structures enable reads for a specific pattern, but create an obligation to **synchronize when data changes**. For example, changing `city` must update the old and new sets accurately; if the profile updates but the manual index fails, query results can drift. You can use transactions/scripts within the scope supported by Redis, or build synchronization/reconciliation mechanisms. If using extended search/index features of a Redis distribution, you must evaluate the specific module, schema, write cost, and deployment capability.

### 4.3. From Java with Lettuce: Fetching by Key

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

// connection is created and managed by the infrastructure layer.
RedisCommands<String, String> redis = connection.sync();

String profileJson = redis.get("profile:u42");
if (profileJson == null) {
    // Cache miss/TTL/eviction: apply fallback from the source of truth.
}
```

`GET` does not natively support "find all profiles with city = Huế". If the product needs that feature on large datasets, design an index or choose an appropriate datastore/query instead of running `SCAN` and fetching each profile on every request.

## 5. Cassandra: Knowing the Partition Key Determines the Primary Read Path

Cassandra is optimized for data distribution and reads/writes by **partition key**. Within a partition, **clustering columns** determine row order. Table design needs to start from the queries to serve, rather than assuming you can write arbitrary `WHERE` clauses as in general SQL.

### 5.1. A Table Serving a Specific Query

API: "Get the 20 most recent activities of `u42` in November, tenant `t1`".

```sql
CREATE TABLE activity_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, user_id, event_month),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY
    (occurred_at DESC, event_id ASC);
```

`(tenant_id, user_id, event_month)` is a **composite partition key** (enclosed in double parentheses in the primary key declaration); `occurred_at` and `event_id` are clustering columns. To read one partition quickly:

```sql
SELECT occurred_at, event_id, event_type
FROM activity_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

This access path specifies all partition key components to locate the responsible replicas, and data is laid out in clustering order suitable for the first 20 rows. If a partition grows too large, monthly bucketing may need to change to daily/hourly or another partitioning rule based on actual traffic.

### 5.2. Why Missing the Partition Key Is Not a Cheap Arbitrary Scan

Suppose you want to find all events with `event_type = 'LOGIN_FAILED'` across all tenants:

```sql
-- Not a query designed for the table above:
SELECT * FROM activity_by_user_month
WHERE event_type = 'LOGIN_FAILED';
```

With the schema above, this condition has no primary read path via the partition key. Cassandra may reject the query or require an appropriate filtering/index approach. Adding `ALLOW FILTERING` does not turn the query into a fast lookup; it permits filtering cases that may have to read a vast amount of data before returning results. The cost is high and unpredictable as the number of partitions grows.

Solutions depending on business needs:

1. Create **another query-driven table** (e.g., `failed_logins_by_tenant_day` keyed by tenant/day and clustered by time), accepting multi-table writes/synchronization per business rules.
2. Evaluate a **secondary index**, including Storage-Attached Index (SAI) in supporting Cassandra versions/deployments, along with the limits and costs for the specific query pattern. Do not treat indexes as a substitute for partition key design.
3. Offload broad filtering tasks to an analytics pipeline or an appropriate search system if the true requirement is multi-dimensional querying over large data.

Avoid partitioning by a very common value such as `status = ACTIVE` and crowding millions of users into a single partition. Consider **data distribution, partition size, and hot access frequency**.

### 5.3. Reading with Apache Cassandra Java Driver 4.x

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

// cqlSession is reused and configured with the local datacenter.
PreparedStatement findRecent = cqlSession.prepare("""
    SELECT occurred_at, event_id, event_type
    FROM activity_by_user_month
    WHERE tenant_id = ?
      AND user_id = ?
      AND event_month = ?
    LIMIT 20
    """);

ResultSet rows = cqlSession.execute(
    findRecent.bind("t1", "u42", "2026-11")
);
for (Row row : rows) {
    String eventType = row.getString("event_type");
    // Process returned data.
}
```

A prepared statement provides typed parameter binding and can supply metadata for token-aware driver routing when applicable. It **does not** fix a query missing a partition key. The `consistency level`, available replicas, and timeouts affect whether data can be read; do not silently lower the consistency level just to mask an inappropriate query failure.

For larger lists, the driver provides paging, but **page size is different from designing a selective query**. Paginating a query that must touch many partitions remains expensive and hard to predict.

## 6. Neo4j: Finding Starting Nodes and Traversing the Graph vs. Scanning All Nodes

Neo4j uses nodes, relationships, and properties. Efficient graph queries usually have two stages:

1. **Find a small set of starting nodes** using appropriate labels/properties and indexes/constraints.
2. **Traverse relationships** from that starting set by direction, edge type, and required hop count.

Suppose there is a `User` node with property `id`, and a `FOLLOWS` relationship:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedId
ORDER BY followedId
LIMIT $limit;
```

A unique constraint on `User.id` keeps business IDs unique and provides a backing index to locate nodes by ID. From node `u`, Neo4j can traverse outgoing `FOLLOWS` relationships. **Reading neighbors** is a different access pattern from "fetching all Users, reading properties, and matching relationships in Java".

### 6.1. Query Patterns That Expand the Scope

```cypher
// No restriction on starting point or bounded depth:
MATCH (u:User)-[:FOLLOWS*1..5]->(candidate:User)
RETURN candidate.id
LIMIT 20;
```

The query above may have to examine many starting nodes and a vast number of paths. `LIMIT 20` is not a guarantee that the planner will only traverse 20 edges. If the business logic only needs second-degree recommendations for `u42`, constrain the starting point and depth:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(m:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS candidateId,
       count(DISTINCT m) AS mutualCount
ORDER BY mutualCount DESC, candidateId ASC
LIMIT $limit;
```

Even when the starting point is located via an index, **fan-out** (the number of edges from intermediate nodes) can still be massive. You need product limits, benchmarks on graphs with realistic connectivity, and if needed, precomputed recommendation storage.

### 6.2. Reading `EXPLAIN` and `PROFILE`

```cypher
EXPLAIN
MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id
LIMIT 20;
```

Common plan operators (names may vary by version):

| Operator / signal | Meaning |
| --- | --- |
| `NodeIndexSeek` / corresponding index access step | Locate starting nodes through an index |
| `NodeByLabelScan` / label scan | Scan nodes carrying a label to find candidates |
| `Expand` / traversal operator | Traverse relationships from existing nodes |
| `DbHits` in `PROFILE` | Indicator of database storage accesses by the plan |
| Row counts between steps | Whether rows multiply rapidly due to fan-out, pattern, or joins |

`EXPLAIN` shows the estimated plan without executing the query to fetch data; `PROFILE` executes and collects metrics, so it must be used carefully on heavy queries. You cannot conclude solely from the presence of an index that every graph query is optimal; property predicates, selectivity, and path counts determine actual cost.

### 6.3. Neo4j Java Driver Example

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

// neo4jDriver is long-lived in the infrastructure layer.
try (Session session = neo4jDriver.session()) {
    List<String> following = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
            RETURN v.id AS id
            ORDER BY id
            LIMIT $limit
            """, Map.of("userId", "u42", "limit", 20))
          .list(record -> record.get("id").asString())
    );
}
```

`executeRead` is a managed read transaction; the callback may be retried per driver policy, so do not put external side effects inside the callback. Sessions are short-lived, whereas `Driver` should be reused. Return DTOs/domain data to the application layer instead of returning raw driver records directly to the API.

## 7. Comparison on the Same Business Problem

Consider a learning platform with requirements: (A) fetch `u42`'s profile, (B) fetch the 20 most recent activities by month, (C) find learners following `u42`, (D) export all data for offline auditing.

| Datastore | A: Point Lookup | B: Top 20 by User/Month | C: Follow Relationships | D: Controlled Full Read |
| --- | --- | --- | --- | --- |
| **MongoDB** | `find({_id: ...})` using `_id` index | Compound index for filter and sort; consider shard key | Use references/aggregation if data model fits | Batched cursor/stream, load throttling |
| **Redis** | `GET profile:u42` or `HGETALL user:u42` | Sorted set/lookup table designed for this pattern; avoid scanning keyspace | Application-managed sets/adjacency keys | Cursor-based `SCAN`/`SSCAN`, rate-limited, duplicate-tolerant |
| **Cassandra** | Table with appropriate primary/partition key | Partition key `(tenant,user,month)`, clustering by time | Query-specific table if truly fitting; no general graph joins | Token range scan or appropriate bulk/export tool; distributed and coordinated |
| **Neo4j** | `MATCH (:User {id: ...})` using index/constraint | Not optimal by default for large time-series event feeds | Traverse `FOLLOWS` from identified node | Controlled export query/batches; avoid unbounded traversals |

You do not necessarily use all four datastores in a real system. The table shows each model's **natural access path** to decide where data lives and which APIs truly need a specialized datastore.

## 8. `LIMIT`, Pagination, and Selectivity: Three Separate Concepts

An API returning few results **does not guarantee** the database only read a small amount of data. Distinguish between:

- **Rows returned:** capped by `LIMIT` or page size.
- **Candidate records/entries examined:** depends on keys, indexes, predicates, and sorting.
- **Partitions/nodes contacted:** depends on shard/partition routing and topology.

Example of paginating MongoDB orders with `skip`:

```javascript
db.orders.find({ customerId: "u42" })
  .sort({ placedAt: -1, _id: -1 })
  .skip(200000)
  .limit(20);
```

With a very large offset, the system typically must skip past a large number of results before reaching the desired page, even with a suitable index. When there is a stable sort key, **keyset/cursor pagination** usually lets you resume from the previous position:

```javascript
// Next page after pair (lastPlacedAt, lastId).
db.orders.find({
  customerId: "u42",
  $or: [
    { placedAt: { $lt: lastPlacedAt } },
    { placedAt: lastPlacedAt, _id: { $lt: lastId } }
  ]
}).sort({ placedAt: -1, _id: -1 }).limit(20);
```

This is an illustrative pattern requiring an appropriate index and passing `lastPlacedAt`, `lastId` from the last record of the previous page. If data is inserted/deleted during pagination, you must define page consistency: keyset stabilizes traversal direction, but does not automatically provide a snapshot of the whole dataset.

Similarly:

- Redis `SCAN` uses a cursor to iterate, not ordered search pagination, and does not guarantee a snapshot.
- Cassandra paging state supports reading results in chunks; it does not turn a broad filter query into a partition-key query.
- Neo4j `SKIP/LIMIT` on a large traversal set does not fix fan-out cost; you must constrain starting points, depth, and possibly paginate on appropriate properties.

## 9. Indexes Help Reads, but Carry Write and Scaling Costs

Indexes pay off when they shrink the candidate set to read; in return, maintaining an index is work whenever data is created, updated, or deleted.

| Decision | Potential Benefit | Cost or Risk |
| --- | --- | --- |
| Index on frequently queried field | Reduces number of records to examine | Storage footprint, write/update overhead |
| Composite index matching filter + sort | Can avoid large sort steps and serve multiple queries sharing a prefix | Must choose proper field order; other queries may not leverage it |
| Separate lookup table/auxiliary structure | Fast read path for critical access patterns | Duplicated data, multi-place updates, handling drift |
| Granular partition key / time buckets | Distributes data, avoids oversized partitions | Multi-bucket queries must merge results |
| Index on graph properties | Finds starting nodes quickly | Does not reduce edge traversal cost past that node |
| Redis secondary set/sorted set | Access by group or required order | Manual synchronization and hot key risk |

### 9.1. Distributed System Pitfalls

**Scatter-gather:** A query without a routing key may have to ask multiple shards/partitions and aggregate. A local index on each shard does not eliminate cross-shard communication overhead.

**Hot key/partition:** A key hit thousands of times per second can overload even with exact lookups and zero full scans. Use caching, sharding/bucketing, or read/write model adjustments where appropriate.

**Reading from replicas:** Even with a great index, a lagging replica can still return stale state depending on configured consistency. Query speed and **data freshness** are two different goals.

**Scans under concurrent load:** Many concurrent requests each scanning a large set can degrade the entire datastore's performance. Limit concurrency, apply timeouts and quotas, and move offline tasks to background pipelines when needed.

**Indexes do not replace business guarantees:** Regular indexes help find data, but do not automatically grant conditional writes, atomic transactions, or uniqueness. For unique identities or CAS, use the appropriate constraints/primitives of each system.

## 10. Measuring Performance to Prove Whether a Query Fits

Do not stop at "this query looks like a key lookup". Verify with **representative datasets and near-realistic load**, recording both performance and correctness.

### 10.1. Verification Workflow

1. **Document query shape:** filter parameters, sort, projected fields, limits, consistency level, frequency, and API deadline.
2. **Measure baseline access path:** plan, read/scan counts, data volume, `p50/p95/p99` latency, CPU/I/O, and contacted nodes.
3. **Propose key/index:** based on real queries, selectivity, partition size, and tenant/user skew.
4. **Re-test with sufficient scale:** test both typical users and heavy users with lots of data, plus cases where predicates match zero results.
5. **Evaluate write cost:** index size, insert/update time, contention, auxiliary data sync, and operational cost.
6. **Test failures and deadlines:** connection loss, timeouts, large pages, lagging replicas, overload, and how the Java application responds.

### 10.2. What to Observe per System

| System | Diagnostic Signals |
| --- | --- |
| **MongoDB** | `explain`: plan, `totalKeysExamined`, `totalDocsExamined`, `nReturned`; sort, shard targeting, I/O volume |
| **Redis** | Latency, ops/sec, keys returned, `SCAN` cycle duration, network load, hash/set/sorted set sizes, hot keys |
| **Cassandra** | Partition key routing capability, partition size, tombstone/row read metrics, timeouts, consistency, coordinator/replica latency |
| **Neo4j** | `EXPLAIN/PROFILE`: index seek vs. label scan, `DbHits`, intermediate row counts, expansion fan-out, duration |

There is no universal threshold such as "`docsExamined` over 100 is wrong". An offline report might intentionally read millions of rows; a single-profile API should strive to avoid scanning that much data. Always compare measurements against **SLOs and workload type**.

## 11. Architecture Decision Example: Java Learning Service

Suppose a learning platform needs the following APIs:

| API | Keys Available from Request | Access Path to Consider | Harmful Query Pattern |
| --- | --- | --- | --- |
| `GET /users/u42` | `userId` | MongoDB `_id`/Redis key or corresponding authoritative store | Redis `SCAN` across all keys to match name/ID |
| `GET /users/u42/events?month=2026-11` | `userId, month` and tenant from auth | Cassandra partition by tenant/user/month + time clustering | Querying `eventType` cluster-wide and filtering in Java |
| `GET /users/u42/following` | `userId` | Neo4j lookup `User.id` node then traverse directed `FOLLOWS` | Fetching all `User` nodes and edges and joining in Java |
| `GET /courses/c17/leaderboard` | `courseId` | Redis sorted set by course if updates and consistency fit | Scanning every user profile and sorting scores per HTTP request |
| Nightly audit report | Full dataset | Checkpointed, paginated, rate-limited batch/stream scan | Single timeout-less request holding entire dataset in RAM |

Suppose the recent-activities API is running slow. Before adding Cassandra nodes, check **whether the query specifies the full partition key**, whether one partition is growing too large, how many replicas satisfy the consistency level, and how pagination/sorting work. If a user-facing API uses MongoDB, inspect **indexes supporting filter/sort** and whether queries target the right shard. Scaling out resources can be necessary, but does not replace read-path design.

### 11.1. Catching Errors in the Java Layer

An empty result, a timed-out scan query, and an unavailable dependency are distinct situations:

- **No data found:** query ran validly with no matching records; return `404` or empty list per API contract.
- **Overly expensive query:** request hits deadline or gets throttled due to resource consumption; optimize access pattern/index, reduce fan-out, and enforce load limits.
- **Datastore unavailable:** connection failures, insufficient available replicas/cluster capacity; apply retries, circuit breakers, readiness/fallbacks as required.
- **Stale results:** likely reading from a lagging replica or read model; choose a consistency policy aligned with business requirements rather than assuming stale data is a "cache miss".

For pure read queries, bounded retries can sometimes suit transient errors; they **do not** fix a query forced to scan huge data volumes. Conversely, replacing a scan with an index improves efficiency, but will not solve a cluster-wide outage or strong-consistency read requirements.

## 12. Hands-On Exercise and Guided Solution

**Problem:** A Java application has 8 million activity logs and 1 million learner profiles. Design three APIs:

1. `GET /users/{id}`: fetch one profile from the source of truth.
2. `GET /users/{id}/events?month=2026-11&limit=20`: fetch the 20 latest events in the month.
3. `GET /users?city=Hue&limit=20`: find 20 learners by city with stable pagination.

Answer the following:

1. Which keys are required in each request? Do the APIs use key lookup, index lookup, partition range, or full scan?
2. In MongoDB, if collection `users` has 1 million documents and only the `_id` index, does `find({city: "Hue"}).limit(20)` guarantee minimal reads? Which metrics should you measure?
3. If each profile is stored as a key in Redis, does `SCAN 0 MATCH user:*` help the `city` search API scale efficiently as data grows? What auxiliary structure could you organize?
4. If using Cassandra for logs, what partition key and clustering columns are needed to return the 20 latest events by month?
5. If using Neo4j to find follow relationships, which node and index should you start from, and why can a query without a constrained starting point be expensive?
6. After optimizing queries, why must you still verify read consistency, timeouts, sharding, and hot-key cases?

**Reference Hints:**

- API 1 should look up by a stable identifier key. In MongoDB, `_id` has a default index; if sharded, also verify routing criteria.
- API 2 fits Cassandra partition key `(tenantId, userId, eventMonth)` and clustering columns `(occurredAt DESC, eventId)`. Monthly bucketing must be adjusted if partitions grow too large.
- API 3 requires a city filter/sort path and a stable tie-breaking key. MongoDB can use an index like `{city: 1, _id: 1}` with a matching sort query; do not assume `LIMIT 20` self-optimizes. Redis needs a synchronized auxiliary index structure or an appropriate search system rather than relying on `SCAN` for online queries.
- In Neo4j, a `User.id` index/constraint finds the starting node, then traverses directed relationships with bounded depth. Performance still must be measured when nodes have thousands of edges.
- During measurement, compare records/index entries examined, partitions/nodes accessed, `p95` latency, and write cost before and after changes.

## 13. Key Takeaways

**Key-based queries** leverage identifier/routing information to narrow scope; **index lookups** use auxiliary structures for matching predicates and ordering; **scans** sequentially examine a large subset or the entire dataset. They can produce identical results, but do not share the same scalability.

Before calling a Java driver, describe **what data the API needs, what keys are known, and how many objects must be read to answer**. For MongoDB, inspect indexes, plans, and shard targeting; for Redis, distinguish keyed `GET` from keyspace `SCAN`; for Cassandra, specify partition keys and clustering keys; for Neo4j, locate entry nodes and perform bounded relationship traversal. Only once access paths, latency, consistency levels, and failure behaviors are verified is a query design ready to serve growing data.
