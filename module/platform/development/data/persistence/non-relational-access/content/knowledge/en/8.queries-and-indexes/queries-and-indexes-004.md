# Selectivity, Sort Order, and the Limits of Adding Indexes

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with NoSQL models including **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra), and **graph** (Neo4j). A query can return accurate data yet remain very slow if the database has to scan many records, sort a large set, or fan out requests across too many partitions. Indexes reduce the cost of certain access paths, yet **simply adding more indexes does not make every query faster**.

Three questions to answer before choosing an index are:

1. **Selectivity:** after filtering, how much data actually matches?
2. **Sort order:** can the database return results in the requested order straight from the access structure, or must it read and then sort?
3. **Index trade-offs:** how many resources does the index consume, how does it slow down writes and updates, and does it genuinely support real query shapes or only create an illusion of optimization?

This lesson uses a retail API `GET /customers/{customerId}/orders?status=NEW&limit=20` as a running example. The API reads a customer's orders within a tenant, optionally filters by status, and sorts newest first. We will distinguish well-supported query paths across each system and evaluate execution plans using measurements rather than relying on an index having a promising name.

## 1. How Do Selectivity and Cardinality Differ?

**Filter selectivity** can be measured as a fraction:

~~~text
matching_fraction = records matching condition / total candidate records
~~~

Under this definition, **the smaller the matching fraction, the more selective the condition**. Some literature uses *high selectivity* to mean a condition that filters out most data; because terminology can be ambiguous, record the **expected matching fraction** or expected rows read/returned in designs.

**Cardinality** usually refers to the number of distinct values in a field. For example, order status has 5 values (low cardinality); `orderId` is nearly unique (high cardinality). Yet cardinality and selectivity are **not identical**, because value distributions can be heavily skewed.

Suppose there are **10,000,000 orders**:

| Filter Condition | Illustrative Matching Orders | Match Ratio | Observation |
| --- | ---: | ---: | --- |
| `status = "NEW"` | 4,000,000 | 40% | Low selectivity; reading by status alone still hits huge data volumes |
| `tenantId = "shop-7"` | 100,000 | 1% | Potentially useful depending on tenant distribution |
| `tenantId + customerId` | 160 | 0.0016% | Strongly selective across the entire dataset |
| `orderId = unique ID` | 1 | 0.00001% | Suitable for key lookup path |

These numbers are **illustrative assumptions for calculation**, not benchmark results. In real data, 1% of customers may generate 80% of orders, or one status may account for 95% in a single tenant while being only 10% system-wide. Evaluate the **conditional distribution**: `P(status = NEW | tenantId, customerId)` rather than applying a global average to every customer.

### 1.1. Selectivity Alone Does Not Determine Performance

An index on a low-cardinality field can still be useful if the query requires **ordering**, needs only a handful of leading records, or targets a tiny subset. Conversely, a highly selective index on `orderId` is useless for “the 20 newest orders across all customers” if the query does not supply `orderId`.

Actual cost also depends on:

- Whether predicates are **supported by the index structure** or applied mostly after fetching candidates.
- How many index entries must be scanned, how many documents/rows/nodes must be fetched next, and whether data resides in cache.
- Whether the query needs sorting, grouping, aggregation, or relationship traversal beyond the indexed portion.
- Whether the index is distributed across multiple shards/nodes/partitions, causing network fan-out.
- Record size, returned count, pagination, disk latency, and resource contention.

Hence **“having an index”** is not a measure of success. Compare metrics like **keys/index entries examined**, **documents/rows visited**, sort steps, p95/p99 latency, I/O, and write throughput before and after changes.

## 2. Sort Order: Where Indexes Help Even More Than Filtering

A common API shape looks like:

~~~text
Read 20 orders of tenant T, customer C
ordered by createdAt descending, tie-broken by ID descending.
~~~

An index solely on `customerId` quickly locates the customer yet must still **sort** all that customer's orders by `createdAt`. If a customer has 10 orders, sorting is negligible. If a customer has millions of orders, sorting all candidates before taking 20 rows inflates memory, I/O, and latency.

An ideal access structure yields results **already in the required order**:

~~~text
Equality conditions: tenantId = T, customerId = C
                               |
                               v
      candidates ordered by createdAt DESC, orderId DESC
                               |
                               v
                     take first 20 results
~~~

What matters is **field ordering inside the index** or clustering key, not merely whether a field name appears in the index. If the API adds `status = NEW`, decide whether `status` precedes the sort fields based on real access patterns.

### 2.1. Tie-Breaker Keys for Deterministic Ordering

Two orders can share the exact same `createdAt`, especially at millisecond precision. Using only:

~~~text
ORDER BY createdAt DESC
~~~

leaves the order among same-timestamp orders undefined. During pagination, users can see duplicates or skipped items when a page boundary lands inside a timestamp tie.

Pick a stable unique ID as a tie-breaker:

~~~text
ORDER BY createdAt DESC, orderId DESC
~~~

Once a tie-breaker is chosen, **the index structure, pagination predicates, and cursor encoding** must all use the same key pair and data types. A random ID works as a tie-breaker if you only need a stable *total order*; it does not establish true business creation order between two orders created in the same millisecond.

### 2.2. OFFSET/SKIP vs. Keyset Pagination

Offset pagination:

~~~text
ORDER BY createdAt DESC, orderId DESC
SKIP 100000
LIMIT 20
~~~

can force the database to walk through many entries before reaching the requested page, even with a fitting index. On continuously updating datasets, inserts/deletes near the top shift page positions.

**Keyset pagination** (also called seek/cursor pagination) remembers the final key pair of the prior page:

~~~text
First page:    sort DESC, limit 20
Cursor:        (lastCreatedAt, lastOrderId)
Next page:     createdAt < lastCreatedAt
           OR (createdAt = lastCreatedAt AND orderId < lastOrderId)
               sort DESC, limit 20
~~~

This is a **general logical description**; syntax and optimization vary by engine. Cursors should bind tenant, customer, filters, sort direction, and schema version if needed so they cannot be reused across different queries. Keyset caps the work to locate a page, yet **does not automatically provide a consistent snapshot** if records are inserted, deleted, or have `createdAt` modified between requests.

## 3. MongoDB: Compound Indexes for Filtering and Sorting

MongoDB supports indexes on document fields, including multi-field compound indexes. Example order document:

~~~javascript
{
  _id: "order-91",
  tenantId: "shop-7",
  customerId: "customer-42",
  status: "NEW",
  createdAt: ISODate("2026-11-29T09:30:00.000Z"),
  total: NumberDecimal("120000.00")
}
~~~

Required query:

~~~javascript
db.orders.find(
  { tenantId: "shop-7", customerId: "customer-42" },
  { _id: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

A candidate index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "orders_customer_recent" }
);
~~~

The first two fields serve **equality** filters; the latter two provide **ordering**. Along a fitting query path, the database scans index entries in order and stops early once enough results are gathered instead of sorting a massive set.

This index is **not automatically a covering index** for the projection above: `status` is absent from the index, so document fetches may still be needed. Adding `status` to the index can avoid document fetches for some queries, yet enlarges the index and raises write overhead. Avoid stuffing every field into an index solely for a “covered query” when gains are modest.

### 3.1. Choosing Field Order in a Compound Index

Practical guides often cite **equality – sort – range** (*ESR*) as a starting point for MongoDB index design; it is not an absolute rule for every workload. For instance:

~~~javascript
// For queries not filtering status, wanting newest:
{ tenantId: 1, customerId: 1, createdAt: -1, _id: -1 }

// For queries filtering status = NEW, wanting newest:
{ tenantId: 1, customerId: 1, status: 1, createdAt: -1, _id: -1 }
~~~

In the second index, when supplying all three equality predicates (`tenantId`, `customerId`, `status`), `createdAt` and `_id` provide ordering for that group. However, if a query **does not filter status**, chronological ordering is no longer one contiguous range along that index prefix. Hence the second index **does not automatically replace** the first.

If a range predicate is highly selective or queries have different shapes, field ordering may shift after measuring with `explain`. Counting distinct values of a single field is insufficient to decide index placement.

### 3.2. Paginating by Timestamp and ID Pair

MongoDB example for fetching the next page with a validated cursor carrying `lastCreatedAt` and `lastId`:

~~~javascript
db.orders.find({
  tenantId: "shop-7",
  customerId: "customer-42",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T09:30:00Z") } },
    {
      createdAt: ISODate("2026-11-29T09:30:00Z"),
      _id: { $lt: "order-91" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Comparing `_id < "order-91"` uses **String** order because the sample stores `_id` as strings. If data uses `ObjectId`, BSON Binary UUID, or a separate `orderId` field, the cursor must preserve exact key types. The efficiency of `$or` should be checked with an actual execution plan.

### 3.3. Reading Execution Plans Instead of Just Outputs

~~~javascript
db.orders.find({
  tenantId: "shop-7",
  customerId: "customer-42"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

When inspecting `explain` results (output structure varies by version), focus on:

| Signal | Interpretation |
| --- | --- |
| Index scan / `IXSCAN` or equivalent index plan | Query planner used an index access path |
| Collection scan / `COLLSCAN` | Full collection scan occurred; assess if expected or problematic |
| `totalKeysExamined` | Index entries scanned; far higher than 20 results warrants investigation |
| `totalDocsExamined` | Documents read for filtering/projection; may exceed returned count |
| `SORT` stage or sort info | Whether an explicit in-memory/blocking sort ran instead of reading in index order |
| `nReturned` and `executionTimeMillis` | Returned count and observed duration on that run; does not replace p95/p99 benchmarks |

Never declare an “efficient index” purely because the planner picked an index. Scanning 500,000 index entries to return 20 results can still be terrible. Conversely, on a collection of a few dozen documents, `COLLSCAN` can outperform an index. Measure under production-like size, skew, and cache warmth.

### 3.4. Commonly Overlooked Limitations

**Low-cardinality field indexes:** an index solely on `status` can help little when `NEW` dominates the collection. Yet it can still hold value if combined with other predicates or specific sorting needs. Measure rather than dismissing by prejudice.

**Multikey indexes:** if a field is an array, MongoDB creates multiple index entries per document. Compound multikey constraints and ordering over arrays need separate evaluation.

**Partial indexes:** reduce footprint by indexing only documents matching a fixed filter, e.g., open orders. Queries must supply enough predicates for the planner to prove the index covers all needed results; never expect every query to automatically use a partial index.

**Collation:** string comparison can depend on collation (case sensitivity, locale). Indexes and queries with mismatched collations may fail to use the index as expected. **TTL indexes** govern expiration policies, not general sort optimization.

**Sharding:** on a sharded cluster, the shard key determines routing scope; a suitable secondary index on each shard does not turn a query lacking the shard key into a single-shard query. Scatter-gather and network merges may still occur.

## 4. Redis: Indexes Are Usually Application-Managed Auxiliary Structures

Redis provides very fast lookup when **the exact key is known**, yet data in a Hash or String does not automatically get secondary indexes on arbitrary attributes. For example:

~~~text
HSET order:shop-7:order-91 customerId customer-42 status NEW createdAt 1795944600000
HGETALL order:shop-7:order-91
~~~

To fetch “the 20 newest orders of customer-42”, storing only `order:<tenant>:<id>` gives the application **no efficient search path from customer ID alone**. Do not run `KEYS order:*` or scan every Hash and filter/sort in Java; doing so risks heavy server load and unpredictable latency.

### 4.1. Building an Access Index with a Sorted Set

A per-customer sorted set design:

~~~text
ZADD orders:recent:shop-7:customer-42 1795944600000 order-91
ZADD orders:recent:shop-7:customer-42 1795944605000 order-92

ZRANGE orders:recent:shop-7:customer-42 0 19 REV
~~~

Here, the score is **epoch milliseconds** and the member is the order ID. `ZRANGE ... REV` returns members in descending score order. Java then reads each order's data by key, potentially using pipelining/batching to cut round trips.

**Important limitation:** the Sorted Set knows only scores and members, not full documents; a member remaining in the index after its Hash expires via TTL or gets deleted creates an **orphaned index entry**. Conversely, a created Hash whose `ZADD` fails causes a **missing index entry**. If operations must stay consistent, select an appropriate atomic boundary (Lua/Functions/transactions within Redis deployment limits) or a compensation/repair mechanism.

In Redis Cluster, multi-key operations are subject to **hash slot** constraints. Never assume a script touching two arbitrary keys in different slots executes atomically. Forcing all keys into one slot via hash tags can create hotspots. Balance atomicity, slot distribution, and read/write patterns.

### 4.2. Double Scores and Tie-Breaking

Redis sorted-set scores are **double-precision floats**. Modern epoch milliseconds fit within double's exact integer range, though not every large integer or high-precision decimal suits a score. When two orders share a score, Redis breaks ties lexicographically by member; that order **does not necessarily align with business ordering**.

If the API requires stable keyset pagination on `(createdAt, orderId)`, design scores/members and cursors reproducibly, or choose a different structure. Running:

~~~text
ZRANGE orders:recent:shop-7:customer-42 100000 100019 REV
~~~

at deep offsets does not share the same cost model as a direct key lookup. Benchmark Sorted Set size, offset depth, and update frequency; `LIMIT 20` at the end does not replace a retention/pagination strategy.

### 4.3. Filtering Further by Status

If you need “the 20 newest NEW orders”, several options exist:

- Maintain separate Sorted Sets per tenant/customer/status combination when the access pattern is critical.
- Keep the customer's recent Sorted Set and filter `status` on the fetched Hashes; fine if few orders are excluded, expensive if `NEW` is rare.
- Use secondary index sets and set operations, accounting for intersection cost, memory, and same-slot requirements in Redis Cluster.
- Use **Redis Search/RediSearch** if supported by your deployment and workload; check index schemas, sorting, feature limits, and index consistency.

No single strategy fits every condition. Creating an index per filter combination can cause key counts to explode and raise update cost whenever `status` changes. Evaluate how many combinations the API actually calls.

### 4.4. Redis Index Lifecycle

If primary data uses TTL, decide the lifetime of Sorted Sets/indexes, how to trim history with `ZREMRANGEBYSCORE` or another policy, how to handle orphaned entries, and how to rebuild indexes. Redis often holds indexes in RAM, so every added entry consumes memory and adds eviction/persistence pressure.

Redis can serve as a cache or an authoritative store. As a **cache**, a Redis miss does not prove a record does not exist; as a **primary store**, you need persistence, replication/failover, and consistency guarantees between data and indexes.

## 5. Cassandra: Partition Keys and Clustering Order Are the Primary Path

In Cassandra, a table's **PRIMARY KEY** determines two things: the partition key routes data groups, and clustering columns organize order within a group. Table design typically starts from queries rather than building one general table and adding secondary indexes for every filter.

Example for “newest orders by customer and month”:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id     text,
    customer_id   uuid,
    bucket_month  text,
    created_at    timestamp,
    order_id      uuid,
    status        text,
    total         decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Breakdown:

- **Partition key** is `(tenant_id, customer_id, bucket_month)`; all parts must be known to read a single partition along the primary path.
- **Clustering columns** are `created_at` and `order_id`; rows inside a partition are stored in descending order.
- **`status` and `total`** are regular columns. They do not become efficient direct filter predicates just by existing in the table.

CQL query:

~~~sql
SELECT created_at, order_id, status, total
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_month = ?
LIMIT 20;
~~~

The read path fetches the first 20 rows of the partition in declared clustering order—no global sort needed. However, **there is no automatic ordering across different monthly buckets**; fetching the 20 newest orders spanning month boundaries requires Java to read multiple buckets and merge them with explicit rules.

### 5.1. Partition Key Selectivity and Hot Partitions

Partitioning solely by `tenant_id` can produce giant partitions for large customers; adding `customer_id` splits by customer, yet can still grow unbounded. Adding `bucket_month` caps history per partition at the cost of querying more buckets.

If a customer generates hundreds of thousands of orders per day, even a monthly partition can become **oversized or hot**. Adding a secondary index on `status` **does not redistribute** an existing hot partition. Consider daily bucketing, striping, or changing access patterns based on measured sizes and load.

### 5.2. Why Not Add Secondary Indexes to Every Field?

Cassandra provides secondary indexing capabilities depending on **version/distribution**, such as legacy secondary indexes or Storage-Attached Indexing (SAI) where supported. They can assist queries not strictly aligned with the primary key, yet:

1. Indexes do not change the partition key or how data is distributed across replicas.
2. A query on a low-selectivity attribute over huge data can still read many partitions and many nodes.
3. Secondary indexes consume storage, maintenance effort, and impact the write/compaction path.
4. Never assume an index on `status` turns `ORDER BY createdAt DESC LIMIT 20` **cluster-wide** into a globally ordered query.
5. Exact index support, combined filters, limits, and `CREATE INDEX` syntax must be verified against your Cassandra version.

`ALLOW FILTERING` is not an optimization substitute for partition design. It permits post-read filtering over large datasets with unpredictable cost. For critical business queries, **designing a separate query-specific table** is usually more effective:

~~~sql
CREATE TABLE orders_by_customer_status_month (
    tenant_id     text,
    customer_id   uuid,
    status        text,
    bucket_month  text,
    created_at    timestamp,
    order_id      uuid,
    total         decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, status, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

This second table serves status queries directly, yet must be **updated when status transitions**. If an order moves `NEW → PAID`, writing the `PAID` row without removing the `NEW` row corrupts results; failures between operations need compensation or event-driven synchronization. `BATCH` does not turn multi-table/multi-partition writes into relational ACID isolated transactions.

### 5.3. LIMIT and ORDER BY in Cassandra

`LIMIT 20` caps returned rows, not a flawed access path. In query-driven tables, clustering order supports prefix reads inside **one partition**. Trying to get “the 20 newest orders system-wide” across millions of partitions requires a **dedicated centralized/aggregated read model** or explicit fan-out logic—you cannot simply index `created_at` and expect free global ranking.

When using the Cassandra Java Driver's paging state, that state tracks pagination for **one specific query**. If the application spans multiple buckets or stripes, service-layer cursors must track the current bucket and clustering keys to resume properly.

## 6. Neo4j: Indexes Locate Starting Nodes, Graph Traversal Has Its Own Cost

Neo4j stores entities as nodes and relationships. Indexes quickly locate **starting nodes** for a pattern, yet queries can still grow expensive when traversing many relationships, filtering, and sorting result nodes.

Example:

~~~cypher
CREATE RANGE INDEX order_tenant_customer_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.customerId, o.createdAt);
~~~

With current Neo4j versions supporting this syntax, the app can look up orders by tenant, customer, and time range:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
  AND o.createdAt < $before
RETURN o.id AS id, o.createdAt AS createdAt, o.status AS status
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
~~~

**A RANGE index does not guarantee every query skips a Sort step.** Leveraging index order depends on index type, predicates, sort direction, query planner choices, Neo4j version, and requested order. This example also includes tie-breaker `o.id`, which is absent from the index. Verify using `PROFILE` and consider composite indexes or key designs if sorting becomes costly.

### 6.1. Cardinality of Labels, Properties, and Relationships

An `Order` label may span tens of millions of nodes, while `status` has only a few values. Indexing status alone can return far too many candidates before tenant/customer filtering. A composite index starting with query-matched properties can be far more selective, provided each index part is used properly.

With graph traversal:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

The `Customer.id` index finds `c`; cost then depends on **the number of `PLACED` relationships leaving that customer** and subsequent filtering/sorting. For a customer with a handful of orders, traversal is cheap. For a supernode with millions of relationships, the starting-node index **does not bound the traversed edges**.

Depending on access patterns, consider starting directly from `Order` with an appropriate index or remodeling the graph. Avoid copying wide-column tables into a graph just to optimize one screen if core high-value queries are multi-hop relationship searches.

### 6.2. Checking Plans with PROFILE

~~~cypher
PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
RETURN o.id, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Observe operators like node index seek/range scan, label scan, expand, filter, sort, row counts per step, **DB hits**, and memory in the plan. `EXPLAIN` shows the estimated plan; `PROFILE` executes the query to measure, so be careful with side-effecting statements. Compare on production-like datasets and inspect **total nodes/relationships touched**, not just `LIMIT 20`.

Neo4j also offers specialized indexes like range, text, full-text, point, or vector depending on version/edition. They are **not interchangeable**: full-text search does not inherently preserve chronological order, and vector indexes optimize similarity search rather than `createdAt` sorting. Avoid adding specialized indexes when APIs lack matching query patterns.

## 7. Java Examples: Making Access Patterns Explicit in Code

In Java, Repositories/DAOs should pass **the exact required predicates** instead of loading many records and filtering/sorting in memory.

### 7.1. MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

List<Document> recentOrders(
        MongoCollection<Document> collection,
        String tenantId,
        String customerId) {
    return collection.find(Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("customerId", customerId)))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .limit(20)
        .into(new ArrayList<>());
}
~~~

With index `(tenantId ASC, customerId ASC, createdAt DESC, _id DESC)`, this code structurally aligns with the index. Still inspect `explain`: adding projections, collations, sharding, or changing predicates can shift the plan. Never call `find({})` and run Java `stream().sorted()` across the whole collection.

### 7.2. Cassandra Java Driver

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

final class CassandraRecentOrderReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraRecentOrderReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT order_id, created_at, status, total " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id = ? AND customer_id = ? " +
            "AND bucket_month = ? LIMIT 20"
        );
    }

    List<Row> get(String tenantId, UUID customerId, String bucketMonth) {
        var rows = session.execute(
            query.bind(tenantId, customerId, bucketMonth)
        );
        List<Row> result = new ArrayList<>();
        for (Row row : rows) result.add(row);
        return result;
    }
}
~~~

The example returns `Row` to keep the access clear; in real apps map to DTOs and keep CQL driver types out of domain layers. `PreparedStatement` is prepared once. Each query hits one **bucket**; to return 20 orders across months, the service must coordinate buckets and cursors rather than assuming `get()` already covers all history.

### 7.3. Redis with Lettuce

~~~java
// redis: already connected StatefulRedisConnection<String, String>.
String zsetKey = "orders:recent:" + tenantId + ":" + customerId;
List<String> recentIds = redis.sync().zrevrange(zsetKey, 0, 19);
// Next step: read Hashes/Strings by ID, check cache misses/stale index entries,
// map to DTOs, and enforce TTL/tenant checks.
~~~

`ZREVRANGE` is the traditional Redis command/API for descending order; check client/server versions, as `ZRANGE ... REV` may be used where supported. This snippet **only fetches IDs from the index**; it does not prove every Hash still exists or that the index is in sync with the source of truth.

### 7.4. Neo4j Java Driver

~~~java
import org.neo4j.driver.Values;
import java.util.List;

try (var session = driver.session()) {
    List<String> ids = session.executeRead(tx ->
        tx.run(
            "MATCH (o:Order {tenantId: $tenantId, customerId: $customerId}) " +
            "RETURN o.id AS id, o.createdAt AS createdAt " +
            "ORDER BY o.createdAt DESC, o.id DESC LIMIT 20",
            Values.parameters("tenantId", tenantId, "customerId", customerId)
        ).list(record -> record.get("id").asString())
    );
}
~~~

`driver` represents an initialized, reused `org.neo4j.driver.Driver`. For production, configure indexes/constraints, run `PROFILE` on the exact Cypher, check relationship counts if traversing, and handle retries/timeouts. Specifying `ORDER BY` in code does not guarantee the planner can return results without an explicit sort.

## 8. The Limits of Adding Indexes: The Price of Every Read Path

A new index can accelerate one query pattern, yet it must be **built, updated, stored, and recovered**. Whenever data changes, index entries must reflect those mutations, even though implementation mechanics vary across MongoDB, Redis, Cassandra, and Neo4j.

| Cost / Risk | Why It Happens | How to Evaluate |
| --- | --- | --- |
| **Write amplification** | Inserts/updates/deletes must touch multiple index structures | Measure write throughput and p95/p99 with vs. without index |
| **Storage/RAM footprint** | Indexes store keys, pointers, metadata, and auxiliary data | Track index size, memory pressure, page cache, eviction |
| **Index build/backfill** | Building indexes over large data scans/constructs structures using I/O and CPU | Measure build time, cluster load, index readiness state |
| **Maintenance resources** | Updates, deletes, TTLs, compaction, or auxiliary sync generate work | Monitor Cassandra compaction/tombstones, Redis cache/stale entries, DB metrics |
| **Planner skips the index** | Another scan is cheaper; filter/sort/collation mismatch | Inspect `explain`/`PROFILE` and real statistics |
| **Cross-shard/partition fan-out** | Local indexes cannot determine which nodes to query | Measure shards/partitions/nodes contacted and network time |
| **Index combination explosion** | Every filter + sort combination wants its own access path | Consolidate workload, prune unused/redundant indexes, consider read models |
| **Migration risk** | Old/new code versions concurrently read/write during index/schema changes | Plan rollout, backfill/rollback, validate real data |

Suppose an endpoint has 4 optional filters (`status`, `channel`, `region`, `paymentMethod`) and 3 sort options. Trying to index **every combination** explodes index counts rapidly; every insert and status update then maintains many structures. Instead, measure the most frequent combinations, latency SLAs, match counts, and practical page limits.

### 8.1. An Index Looking “Clean” in Staging Can Struggle in Production

Staging often has uniform data, few customers, and ample free memory. Production might have one tenant holding most orders or one status making up 95% of records during peak hours. Production query plans and statistics differ from staging, shifting actual cost.

Load tests should simulate **skew**: typical customers with 100 orders, giant customers with a million orders; `NEW` counts fluctuating hourly; first pages vs. deep pages; high concurrency. Measuring average latency of a few fast queries misses p99 issues.

### 8.2. Secondary Indexes Do Not Fix Flawed Data Models

- In sharded MongoDB, an index on `createdAt` does not replace a proper shard key.
- In Redis, auxiliary Sorted Sets still need sync with source Hashes/Strings and TTL/eviction handling.
- In Cassandra, an index on `status` does not split a hot partition or provide cluster-wide ordering.
- In Neo4j, an index on `Customer.id` does not shrink a node with millions of relationships.

If a query scans excessive data due to an incompatible access pattern, the solution may be **changing the storage model, maintaining query-specific projections, precomputing aggregations, or adjusting the API contract**, rather than adding yet another index.

## 9. Measuring and Deciding Whether to Add an Index

A design process should follow **business question → real query → plan → measurements → trade-offs**.

### Step 1: Describe Exact Query Shape

For each API, record:

~~~text
API: GET /customers/{customerId}/orders
Required predicates: tenantId = ?, customerId = ?
Optional predicate: status = ?
Sort: createdAt DESC, orderId DESC
Page size: 20 (max 100)
Page model: keyset cursor
Expected data: 100..1,000,000 orders/customer; highly skewed
Consistency: per product read-after-write contract
Latency target: p95 and p99 set by system requirements, not guessed from DB
~~~

Do not write just “filter by customer”. Omitting sort, limit, pagination style, and skew leads to indexes that miss the most expensive part.

### Step 2: Pick the Primary Access Path per Store

| Store | Access Path to Evaluate First | When Another Solution Is Needed |
| --- | --- | --- |
| MongoDB | Compound index with equality prefix and matching sort fields | Missing shard key, many dynamic filters, wide projection, or unsupported sort |
| Redis | Key lookup + Sorted Set/auxiliary structure fitting read pattern | Many filter combinations, flexible search, high RAM/sync cost for secondary indexes |
| Cassandra | Partition key + clustering order matching access pattern | Query lacks full partition key, large fan-out, hot/wide partitions |
| Neo4j | Range/appropriate index to anchor node, measure traversal and sort | Supernodes, multi-hop patterns, broad scans, or time-series aggregations |

### Step 3: Measure Before and After

Use `explain("executionStats")` in MongoDB, `PROFILE` in Neo4j, tracing/metrics/query shapes and partition/replica monitoring by version in Cassandra, and command timing, key size, memory, and round trips with available observability in Redis. Do not expect one uniform plan format across all four stores.

Keep dataset, load pattern, and environment identical when comparing. Measure:

1. **Read latency** at p50/p95/p99 and timeout rates.
2. **Write/update/delete latency**, throughput, index maintenance, compaction/replication.
3. **Memory/storage**, keys/partitions/index entries, and build time.
4. **Correctness**: ordering, tied timestamps, pagination, and consistency right after writes.

If an index cuts endpoint p95 from 200 ms to 30 ms while multiplying write p99 and straining the cluster during rebuilds, reconsider system priorities. Effectiveness must be judged **across the full workload**, not a single isolated query.

### Step 4: Document Decisions and Observability Thresholds

Record why the index was chosen, representative queries, before/after metrics, maintenance cost, size bounds, and rollback steps. For indexes serving multiple APIs, avoid deleting one solely because one query path stopped using it; audit service-wide dependencies.

While an index is building, **do not route critical traffic onto it until readiness is verified** via each system's mechanism. Index creation/modification on large datasets can elevate load or disrupt queries during backfill.

## 10. Common Misconceptions

**“High-cardinality fields should always be indexed.”** High cardinality helps lookups on that field, yet the index is useless if queries omit that field or primarily sort by other criteria. Avoiding sorts and bounding scan range matter equally.

**“One compound index containing all fields serves every filter order.”** Column order, equality prefixes, ranges, sort directions, collations, multikey rules, and the query planner govern index eligibility. Moving `status` can help status-filtered queries while hurting unfiltered queries.

**“LIMIT 20 means only 20 rows are read.”** The database may have to inspect huge numbers of rows/index entries and filter or sort before picking 20. With Cassandra fan-out queries or broad Neo4j traversals, pre-LIMIT cost can remain massive.

**“Adding an index fixes hot partitions.”** Indexes generally do not alter base data partition keys or topology. Hot partitions require considering bucketing, striping, aggregate splitting, or changing access patterns.

**“Secondary indexes always update atomically with source data.”** This is a dangerous assumption when the application **manually maintains** Sorted Sets/Hashes in Redis or multiple query tables in Cassandra. Define transactional boundaries, retries, duplicate events, and drift repair.

**“Timestamp ordering alone suffices for pagination.”** Timestamps can collide; add a stable tie-breaker and include it in both sorts and cursors. Even with a tie-breaker, continuously edited lists can still shift between pages.

**“Using an index is always faster than scanning.”** On small datasets or low-selectivity filters, sequential/collection scans can beat random index lookups. Let measurements and the actual planner decide.

## 11. Design and Testing Exercise

A Java retail application stores **10 million orders**. Endpoints:

1. `GET /orders/{orderId}`: look up one order by ID.
2. `GET /customers/{customerId}/orders?status=NEW`: fetch a customer's 20 newest orders, paginated.
3. `GET /tenants/{tenantId}/orders?from=...&to=...`: time-range statistics for a tenant.
4. `GET /orders/trending`: top 20 highest-value orders in the last 24 hours.

Perform the following:

- **Build an access-pattern matrix** with input keys, filters, sort, page size, estimated record count, latency target, and consistency level.
- **For MongoDB**, propose at most a couple of compound indexes serving critical endpoints; identify which support sorting and which fields force document fetches. Write `explain("executionStats")` for at least two queries and name decisive metrics.
- **For Redis**, design keys/Hashes/Sorted Sets for one or two fitting read paths, compute the cost of maintaining per-customer/status structures, and define stale index, TTL, and same-hash-slot handling.
- **For Cassandra**, design a table keyed by `orderId` and a table keyed by `(tenantId, customerId, bucket)`; test the status requirement and tenant-wide report to see table multiplication, fan-out, and sync duties.
- **For Neo4j**, pick constraints/indexes for business IDs and an Order lookup path, run `PROFILE`; measure the cost of a Customer-starting query when a customer has millions of relationships.
- **Compare before/after measurements** on skewed data, with 20 concurrent requests and new-order insertion during pagination. Evaluate read latency, write latency, correctness, and storage cost.

There is no single right index set without knowing endpoint call ratios, data sizes, and load. If `trending` accounts for 1% of requests yet must read millions of records to compute, a dedicated projection/precomputation may pay off. If a rare endpoint already meets its SLA, adding a large index is likely unwarranted.

## 12. Technical Conclusion

Selectivity estimates **how much data survives filtering**, while sort order decides **whether a large set must be read and sorted before returning a small page**. A good index matches real access paths and delivers a net gain after accounting for writes, updates, storage, data distribution, and recovery.

In MongoDB, focus on **compound indexes, the query planner, and sharding**; in Redis, examine **keys, Sorted Sets, and secondary index consistency**; in Cassandra, start from **partition keys and clustering order**; in Neo4j, evaluate **starting-point indexes, traversed relationship counts, and Sort costs**. In Java applications, express filters, sorts, and cursors explicitly in APIs and repositories, verify via execution plans and production-like metrics, and only then add, adjust, or drop indexes.
