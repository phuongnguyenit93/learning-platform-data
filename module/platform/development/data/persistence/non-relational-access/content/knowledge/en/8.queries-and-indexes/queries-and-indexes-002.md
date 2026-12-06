# Server-Side Filtering, Application-Side Filtering, and Data Transfer Cost

## 1. Why Filter Placement Decides Both Performance and Correctness

Suppose a Java application has a screen for **“the customer's 20 most recent paid orders”**. One way to write it is to fetch the 1,000 most recent orders from MongoDB and filter <code>status = PAID</code> using a Java Stream. Another way is to send the <code>customerId</code> and <code>status</code> predicates along with sorting down to MongoDB and receive at most 20 records.

Both approaches might produce the same list of paid orders on a small dataset, but they are not equivalent in cost or result at scale. If you fetch exactly 20 orders first and filter afterward, the application can even return too few results while the database still has plenty of matching orders.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses NoSQL across four models: document with MongoDB, key-value with Redis, wide-column with Cassandra, and graph with Neo4j. This topic in the **Queries and Indexes** chapter focuses on the question:

> Should filter conditions be applied at the datastore or after data reaches the application, and what is the total cost of each choice?

This lesson helps learners:

1. Distinguish **server-side filtering**, **application-side filtering**, **projection**, **pagination**, and **index lookup**.
2. Approximate record counts, transferred bytes, decoding time, and memory cost.
3. Understand that **server-side filtering does not necessarily mean an index is used**, and **transferring less data does not necessarily mean reading less data from disk**.
4. Design queries tailored to MongoDB, Redis, Cassandra, and Neo4j instead of forcing a single <code>findAll()</code> API across every datastore.
5. Use Java drivers to load only needed data and safely handle predicates that cannot be pushed down to the database.
6. Measure, test correctness, bound load, and recognize optimizations that alter query semantics.

## 2. What Stages Does Data Pass Through?

A read request consists of several logical steps:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Java service]
    B --> C[Driver / query]
    C --> D[(NoSQL datastore)]
    D --> E[Choose access path / index]
    E --> F[Server-side filter]
    F --> G[Projection and limit]
    G --> H[Network and driver decode]
    H --> I[Further Java filtering if needed]
    I --> J[Response]
~~~

The ordering in the diagram is a **conceptual model**. MongoDB or Neo4j optimizers may reorder some operations while preserving semantics; Redis and Cassandra have distinct access mechanics. Many datastores combine filtering, indexing, and projection; do not assume every database executes each box literally as shown.

| Concept | Work Performed | Example |
|---|---|---|
| **Server-side filter / predicate pushdown** | Exclude non-matching records before returning to the client | MongoDB <code>find(eq("status", "PAID"))</code>; Cypher <code>WHERE</code> |
| **Application-side filter** | Read records from the datastore, then use Java code to keep/drop | <code>stream().filter(...)</code> |
| **Projection** | Return only the required fields/attributes | <code>orderId</code>, <code>totalCents</code>, <code>createdAt</code> instead of the whole document |
| **Index lookup** | Narrow the data that must be accessed based on an index structure | Compound index on customer, status, time |
| **Sort + limit** | Select a set of records in a defined order | 20 newest PAID orders |
| **Pagination** | Read in bounded pages, reducing memory and per-turn latency | Cursor or paging state |
| **Client-side aggregation** | Compute after loading data | Sum amounts from an order list in Java |
| **Server-side aggregation** | Compute at the datastore when supported and efficient | MongoDB <code>$group</code>, Cypher <code>count()</code> |

Placing filters on the server usually reduces network bytes and Java object allocations. However, if the database still has to scan the entire dataset, the load has been shifted to the server rather than eliminated. Proper evaluation requires examining the **access path**, **records examined**, **records returned**, and **data transferred**.

## 3. Putting Numbers on Data Transfer Cost

### 3.1. A Simple Cost Model

Let:

- <code>N</code>: number of candidate records the application might have to read if unfiltered.
- <code>s</code>: fraction of records matching the condition, called **selectivity** in the sense of retention ratio, from 0 to 1.
- <code>S_full</code>: average encoded wire size of a full record.
- <code>S_selected</code>: average size of a projected record.
- <code>L</code>: result limit to return, if any.

Rough estimate when loading everything then filtering:

\[
B_{\text{app}} \approx N \times S_{\text{full}}
\]

If the server applies filter and projection without a limit:

\[
B_{\text{server}} \approx N \times s \times S_{\text{selected}}
\]

If the server can apply a semantically valid limit, result count drops further to at most <code>L</code>. These expressions **do not** include protocol headers, compression, metadata, multiple batches, cursors, retries, or intermediate graph data. They are initial estimation tools.

### 3.2. Quantitative Example

Suppose there are 400,000 candidate orders, each full document averaging 800 bytes. Only 2% are paid. If we need three fields averaging 160 bytes per matching order:

| Approach | Records Sent Back | Estimated Payload Bytes |
|---|---:|---:|
| Load all then filter in Java | 400,000 | 320,000,000 B, approx. 305 MiB |
| Filter on server, return all matching | 8,000 | 1,280,000 B, approx. 1.22 MiB |
| Filter + sort + limit to 20 results | At most 20 | Approx. 3,200 B, excluding overhead |

Compared to the first option, the second reduces payload by roughly **250x** under these assumptions. The third reduces it much further if 20 rows satisfy the use case.

**However:** the server may still have to examine 400,000 documents if an index is missing. With an appropriate index and query plan, the number of records read can drop dramatically. Thus you must analyze **two independent cost axes**: server scan and network transfer.

### 3.3. Latency Is Not Just Network Bytes

A pragmatic breakdown:

~~~text
Total time ≈ connection / queue wait
           + server data lookup and processing time
           + payload transfer time
           + driver deserialization / object allocation time
           + Java filter / map / aggregate time
           + HTTP response serialization time
~~~

Over a high-speed local network, reducing payload does not always yield a proportional drop in latency. Yet transferring large volumes still pressures heap, garbage collection, connection pools, bandwidth, and other resources as concurrency increases.

## 4. Filtering, Sorting, and Limiting Must Preserve Meaning

### 4.1. Classic Bug: Limit First, Filter Later

Requirement: fetch the 20 newest PAID orders.

~~~text
Wrong:
  database: fetch 20 newest orders regardless of status
  Java:     discard non-PAID orders
  Result:   may end up with only 3 orders even though thousands of older PAID orders exist

Correct:
  database: select only PAID orders
  database: sort by createdAt DESC, orderId DESC
  database: take at most 20
  Java:     map to DTO
~~~

“Filter then limit” and “limit then filter” **do not commute**. When filtering must occur in the application, you cannot simply bump the limit arbitrarily and claim it always returns 20 results: the number of records needed depends on data distribution and conditions.

### 4.2. Sort Before Limit, and Order Must Be Stable

If two orders share the same <code>createdAt</code>, sorting only by timestamp can return varying order across reads. Add a unique tie-breaker key:

~~~text
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
~~~

If the datastore does not support querying that exact filter-and-sort combination, design an appropriate index or read model. When data changes continuously, offset pagination can duplicate or skip items; keyset pagination or paging state should be evaluated. Do not assume a cursor acts as a consistent snapshot across pages.

### 4.3. Project After Knowing Which Fields Are Needed

If the screen only shows ID, creation date, status, and total amount, pulling line items, shipping address, internal notes, or large binaries is usually unnecessary. Projection reduces payload and mapping cost. However, if the application then calls the database per order to fetch an omitted field, it causes **N+1 queries** and increases total cost. Design projections around the full use case requirements.

## 5. MongoDB: Filter + Projection + Index

### 5.1. Data and Query Example

Suppose collection <code>orders</code> contains:

~~~javascript
{
  _id: "ord-901",
  customerId: "cust-01",
  status: "PAID",
  createdAt: ISODate("2026-11-29T03:15:30Z"),
  totalCents: NumberLong(259000),
  items: [ /* many line items */ ],
  shippingAddress: { /* address details */ }
}
~~~

Requirement: fetch the 20 newest PAID orders starting from a timestamp. The MongoDB Java Sync Driver can send the full filter, sort, limit, and projection to the server:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

final class MongoPaidOrderReader {
    private final MongoCollection<Document> orders;

    MongoPaidOrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> recentPaid(
            String customerId, Instant fromInclusive) {

        return orders.find(Filters.and(
                    Filters.eq("customerId", customerId),
                    Filters.eq("status", "PAID"),
                    Filters.gte("createdAt", Date.from(fromInclusive))))
                .projection(Projections.include(
                    "_id", "totalCents", "createdAt"))
                .sort(Sorts.orderBy(
                    Sorts.descending("createdAt"),
                    Sorts.descending("_id")))
                .limit(20)
                .into(new ArrayList<>());
    }
}
~~~

The snippet returns <code>Document</code> at the adapter boundary for illustration. In a real system, map to a business DTO/record right at the adapter so services do not depend on driver types.

Equivalent intent in the MongoDB shell:

~~~javascript
db.orders.find(
  {
    customerId: "cust-01",
    status: "PAID",
    createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
  },
  { _id: 1, totalCents: 1, createdAt: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Avoid doing this without a compelling reason:

~~~java
// ANTI-PATTERN ILLUSTRATION: loaded many documents into the JVM.
List<Document> loaded = orders.find().into(new ArrayList<>());

List<Document> recent = loaded.stream()
        .filter(o -> customerId.equals(o.getString("customerId")))
        .filter(o -> "PAID".equals(o.getString("status")))
        .limit(20)
        .toList();
~~~

Beyond cost, this anti-pattern **also fails to guarantee newest-first ordering**. Adjusting batch size or streaming documents reduces heap retention of the entire list, but does not eliminate the cost of transferring non-matching documents.

### 5.2. Indexes Must Match Filter and Ordering

For the query above, a compound index can be considered:

~~~javascript
db.orders.createIndex(
  { customerId: 1, status: 1, createdAt: -1, _id: -1 }
);
~~~

Putting the two equality fields ahead of sort/range fields is usually a sensible design direction, though the actual decision must verify workload and execution plans. When combining range filters and sorts, index utilization depends on the query, index structure, and optimizer.

The query returns <code>totalCents</code>, which is not in the index above, so it is not automatically a **covered query**. Check the execution plan to verify whether document FETCH is needed. Do not blindly add every field into an index, as indexes consume memory/disk and increase write overhead.

### 5.3. Filter Pushdown Does Not Mean Index Lookup

Even when <code>find({status: "PAID"})</code> runs on the server, without a suitable access path MongoDB may perform a collection scan. Network traffic drops because excluded documents are not returned, yet server time and I/O can remain high.

Inspect <code>explain("executionStats")</code> for:

- <code>winningPlan</code>, and steps such as <code>IXSCAN</code>, <code>COLLSCAN</code>, <code>FETCH</code>, <code>SORT</code> if present.
- <code>totalKeysExamined</code>: index entries examined.
- <code>totalDocsExamined</code>: documents examined.
- <code>nReturned</code>: results returned by the query.

Do not use <code>nReturned / totalDocsExamined</code> as the sole efficiency metric; consider sorting, execution time, bytes, and execution conditions as well.

### 5.4. Server-Side Aggregation

If an API only needs the total amount of PAID orders, returning every order and calling <code>sum()</code> in Java wastes network bandwidth. Aggregation can be used:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      customerId: "cust-01",
      status: "PAID"
    }
  },
  {
    $group: {
      _id: null,
      totalPaidCents: { $sum: "$totalCents" },
      orderCount: { $sum: 1 }
    }
  }
]);
~~~

A pipeline with an early <code>$match</code> stage usually shrinks data to process and can leverage indexes, depending on the optimizer. If computation requires data from external systems or complex rules unavailable in MongoDB, some application processing remains necessary.

**Measure:** the server might return a single aggregated record while having to read many orders to compute the sum. Small network transfer does not mean the query is cheap or suitable for every high-frequency request. A pre-updated summary/read model may be required.

## 6. Redis: Keyed Access, Sets, and Application-Maintained Indexes

### 6.1. Redis Is Not an Arbitrary Document Query Engine by Default

Core Redis organizes access by keys and structures such as string, hash, set, and sorted set. There is no general SQL filter that automatically finds keys whose values have <code>status = PAID</code> across the keyspace.

An anti-pattern is:

~~~text
SCAN keys order:*
  -> GET/HGETALL each key
  -> Java parses JSON
  -> Java filters customerId and status
  -> Java sorts, takes 20
~~~

<code>SCAN</code> suits controlled keyspace iteration/maintenance tasks; it does not guarantee a stable snapshot while the keyspace mutates and can return duplicates. On a hot endpoint, command count and bytes scale with total keyspace size. Strictly avoid using <code>KEYS *</code> or fetching every key to build a live paginated query on large systems.

### 6.2. Designing the Access Path Upfront

To serve “the customer's 20 newest PAID orders”, you can maintain a sorted set:

~~~text
order:ord-901                  -> Order JSON/Hash
order:ord-902                  -> Order JSON/Hash

paid-orders-by-customer:cust-01
  score: epochMillis(createdAt)
  member: ord-901
  ...
~~~

The query fetches the ID list via **one ordered access** and then retrieves the corresponding values. Lettuce example:

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

final class RedisPaidOrderIndex {
    private final RedisCommands<String, String> redis;

    RedisPaidOrderIndex(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    List<String> latestPaidIds(String customerId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit out of range");
        }

        String indexKey =
                "paid-orders-by-customer:" + customerId;

        return redis.zrevrange(indexKey, 0, limit - 1);
    }
}
~~~

The example assumes the index contains only PAID orders. When an order transitions from CREATED to PAID, the write path must update sorted set membership and score; when an order no longer qualifies, it must remove or update it. Setting independent TTLs on records and indexes can leave **orphaned IDs**, requiring cleanup strategies or falling back to the primary source when a value is missing.

Reading multiple values in one shot can consider <code>MGET</code> if storage representation permits, or controlled pipelining. Do not turn an N-item lookup into N sequential round trips unnecessarily.

### 6.3. Shifting Cost from Reads to Writes

Sorted-set-based filtering makes reads fast and keeps returned bytes small, but increases:

- Index update cost during order writes.
- Memory used by indexes and TTL synchronization.
- Concurrency handling requirements during order status transitions.
- Reconciliation processes if the source of truth lives in MongoDB/Cassandra.

Redis scripts or transactions can provide atomicity within supported command/instance boundaries, but do not automatically create atomic transactions across Redis and another datastore. If Redis acts purely as a cache/read projection, explicitly state acceptable staleness and rebuild capability.

If Redis Stack with search capabilities is deployed and configured, specialized indexing/querying can be evaluated. Do not assume every Redis server has those features enabled.

### 6.4. When Is Filtering in Java Reasonable?

If you only need to read a few known keys and decide whether to display a field based on user permissions, the application can filter after GET. The prerequisites are that accessed data is small in scope, permitted to enter the application, and results are not distorted by limiting before filtering.

When a filter determines a huge candidate set, design appropriate keys/indexes or use a datastore capable of querying by the required attributes.

## 7. Cassandra: Design Tables Around Query Predicates, Avoid Filtering After Loading Wide Partitions

### 7.1. Cassandra Requires Knowing the Access Path

In Cassandra, the partition key determines data placement; clustering columns organize order within a partition. You cannot assume arbitrary column predicates like in a relational database with many secondary indexes.

For example, fetching PAID orders of a customer in a given month:

~~~sql
CREATE TABLE shop.paid_orders_by_customer_month (
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total_cents bigint,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

The table is named after **the query** and assumes it stores only orders in the PAID state. A query:

~~~sql
SELECT order_id, created_at, total_cents
FROM shop.paid_orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at < ?
LIMIT 20;
~~~

Can be served using the designed partition and clustering. The time condition supports basic keyset pagination, though by itself it does not handle multiple records sharing <code>created_at</code>; the application must handle the tie-breaker key <code>order_id</code> or paging state to avoid skips/duplicates during pagination.

**Critical guarantee:** if the table holds only PAID orders, state transitions must accurately update this read model according to the consistency policy. In asynchronous event-driven systems, read models can lag behind the source of truth and need reconciliation mechanisms.

### 7.2. Java Driver Executing a Bounded Query

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

record PaidOrderRow(
        UUID orderId, Instant createdAt, long totalCents) {}

final class CassandraPaidOrderReader {
    private final CqlSession session;
    private final PreparedStatement select;

    CassandraPaidOrderReader(CqlSession session) {
        this.session = session;
        select = session.prepare(
            "SELECT order_id, created_at, total_cents " +
            "FROM paid_orders_by_customer_month " +
            "WHERE customer_id = ? AND month_bucket = ? " +
            "AND created_at < ? LIMIT 20");
    }

    List<PaidOrderRow> recent(
            String customerId, String monthBucket, Instant before) {

        List<PaidOrderRow> result = new ArrayList<>();
        for (Row row : session.execute(
                select.bind(customerId, monthBucket, before))) {
            result.add(new PaidOrderRow(
                    row.getUuid("order_id"),
                    row.getInstant("created_at"),
                    row.getLong("total_cents")));
        }
        return result;
    }
}
~~~

The example assumes <code>CqlSession</code> already targets the <code>shop</code> keyspace. CQL includes <code>LIMIT 20</code> to bound returned rows. The driver session is created and reused in the infrastructure layer; never open a new session per request.

### 7.3. Why Not Use ALLOW FILTERING as a Quick Fix?

If a table is partitioned solely by customer ID and the application wants to filter a non-key column, the condition may be rejected or require indexing/allow filtering depending on the schema. <code>ALLOW FILTERING</code> is not a promise that the database will execute efficiently; it can force the coordinator/cluster to inspect massive amounts of data.

Some Cassandra versions support suitable indexing mechanisms like Storage-Attached Index (SAI), but only use them when query characteristics, version, and access plans demonstrate efficiency. For workloads with clear patterns and high traffic, a dedicated query table is usually worth considering.

### 7.4. Cost of Filtering Outside the Partition

A customer might have millions of events per month. Reading the whole partition and filtering status in Java can generate many paginated requests, transfer large payloads, and hold resources long. Under high customer concurrency, tail latency, network load, and tombstones/compaction can become issues.

Conversely, creating a table for every query increases write amplification and read-model synchronization. Design decisions must trade off **read cost** against **write and consistency cost**.

## 8. Neo4j: WHERE, Traversal, RETURN, and Limiting Relationships

### 8.1. Filtering on the Server Before Returning the Object Graph

Suppose <code>Customer</code> connects to <code>Order</code> nodes via <code>PLACED</code> relationships. To get the 20 newest PAID orders:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
WHERE o.status = "PAID"
  AND o.createdAt >= $fromInclusive
RETURN o.id AS orderId,
       o.totalCents AS totalCents,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
~~~

Cypher returns **three properties** instead of full nodes and all relationships. Predicates stay in the query, so the driver does not pull non-matching orders back for Java filtering.

### 8.2. Java Neo4j Driver Example

~~~java
import org.neo4j.driver.Session;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.Map;

final class Neo4jPaidOrderReader {
    private final Session session;

    Neo4jPaidOrderReader(Session session) {
        this.session = session;
    }

    List<String> recentIds(
            String customerId, ZonedDateTime fromInclusive) {

        return session.executeRead(tx -> tx.run(
                "MATCH (c:Customer {id: $customerId})" +
                "-[:PLACED]->(o:Order) " +
                "WHERE o.status = $status " +
                "AND o.createdAt >= $fromInclusive " +
                "RETURN o.id AS orderId, " +
                "o.createdAt AS createdAt " +
                "ORDER BY createdAt DESC, orderId DESC " +
                "LIMIT $limit",
                Map.of(
                    "customerId", customerId,
                    "status", "PAID",
                    "fromInclusive", fromInclusive,
                    "limit", 20
                )).list(record ->
                    record.get("orderId").asString()));
    }
}
~~~

In the example, <code>createdAt</code> must be stored as a temporal type compatible with <code>ZonedDateTime</code>. Parameterization prevents concatenating user input into Cypher strings. <code>executeRead</code> may retry the callback on transient errors per driver policy; the callback performs reads only.

### 8.3. Queries with WHERE Can Still Expand Many Relationships

If a customer has millions of <code>PLACED</code> edges, Neo4j may have to expand numerous relationships and then inspect <code>o.status</code> and <code>o.createdAt</code>. Returning only 20 results does not prove the query visited only 20 nodes.

The query starting point needs an appropriate index or constraint, for example:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.id IS UNIQUE;
~~~

For high-degree relationships, you may need to remodel so properties can be queried directly on <code>Order</code> nodes, add corresponding indexes, or create a read projection. Run <code>EXPLAIN</code> and <code>PROFILE</code> to inspect operators, db hits, intermediate rows, memory, and sorting. Do not infer that every <code>WHERE</code> clause is pushed ahead of traversal optimally.

### 8.4. Characteristics of Multi-Hop Paths

A query like “friends of friends of friends” or “multi-hop related products” can cause path counts to explode quickly. Pulling an entire subgraph into Java to filter can make network, heap, and intermediate counts vastly exceed the final result size.

Prefer constraining entry points with indexes, bounding traversal depth to requirements, specifying relationship types, applying early predicates when semantically valid, and limiting results. When business rules require complex graph computations, evaluate doing them in Cypher or another compute mechanism instead of always returning the whole graph to Java.

## 9. Comparing Four Datastores by Filtering Capability

| Question | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Direct property querying? | Yes, filters and aggregation | Core Redis primarily accesses keys/structures; requires app indexes or installed search features | Primarily via partition/clustering and appropriate indexes | Yes, property predicates in Cypher |
| How to shrink candidate set | Indexes matching filter/sort | Key naming, sets/zsets, read models | Partition keys, clustering keys, specialized tables | Entry-point indexes, bounded traversal |
| How to reduce payload | Projection, aggregation, limit | GET needed keys; do not scan keyspace | SELECT needed columns, bound rows and pages | RETURN properties/aggregates instead of large nodes or paths |
| Risk of server-side filtering alone | CPU-heavy scan/sort if index is wrong | No arbitrary property filtering by default | Scan/fan-out/ALLOW FILTERING | Expanding many relationships before filtering |
| Cost of optimal access paths | Indexes/storage/write amplification | Maintaining keys/indexes and TTLs | Duplicating read tables, consistency coordination | Indexes, modeling edges and data |
| Queries needing data from other services | May require extra Java filtering | Requires extra Java filtering | Requires extra Java filtering | Requires extra Java filtering |

Despite differing technologies, one general rule works well: **push safely executable predicates and projections down to where data resides**, while never ignoring costs of indexing, sorting, traversal, read-model maintenance, and consistency guarantees.

## 10. When Is Filtering in Java Still the Right Choice?

Not every predicate can or should be translated into a database query.

### 10.1. Conditions Depending on External Services

Example: “Customer's PAID orders whose items belong to a group approved by a third-party access control system”. The orders database may not hold the latest permission state. A two-stage strategy:

1. **Server-side prefilter:** fetch orders matching customer, status, and time range; read only the minimal fields needed for the next step.
2. **Application-side verification:** call the permissions component or business rule, retaining only approved results.

The key point is that the prefilter **must not exclude any record that might match** the final condition. If you must return 20 valid results, you may have to read multiple candidate pages within **resource budgets and deadlines**, and report clearly if scanning cannot complete; you cannot simply fetch 20 first and filter accurately.

If only a few records are known upfront by ID, extra filtering in Java can be simple and fast enough. If the candidate set is huge or exact full-set retrieval is required, consider building a read model/index or changing the query architecture.

### 10.2. Conditions Not Easily Expressed in a Query

Some business rules use datastore-independent algorithms, ML models, dynamic configurations, or complex policies. Pushing all logic down to the database can complicate testing, operations, and technology migration. Application processing after reasonable candidate narrowing can be appropriate.

If data is highly sensitive, evaluate access permissions before loading or passing data to application components. “We will filter later in Java” does not automatically satisfy data minimization principles.

### 10.3. Explicitly Bound Two-Stage Designs

A two-stage design must document:

- Prefilter criteria and proof that valid candidates are not wrongly dropped.
- Maximum records/bytes readable per request.
- Whether partial results are allowed, and how clients know.
- Whether final sorting occurs after business filtering.
- How to paginate across mutating data, tokens, and time limits.
- How to re-measure when business rules or data distributions shift.

For example, a screen showing “top 20 recommendations from an ML model” can preselect a bounded candidate set and rank in Java, **if the contract is best effort within that candidate set**. It must not be labeled a global top 20 if the algorithm did not evaluate all necessary candidates.

## 11. Subtle Cases Where Filtering Changes Semantics

### 11.1. Null, Missing, and Default Values

A MongoDB document may lack the <code>status</code> field, or the field may hold null. Java checking <code>o.getString("status") == null</code> does not distinguish the two. Similarly, Cassandra tables, Redis hashes, and Neo4j nodes have different semantics for “no value”.

Before moving a filter from Java down to a datastore, determine:

- Should an absent field be treated as a default value?
- Is null equivalent to missing?
- Are wrong-typed fields (e.g., number instead of string) excluded, errored, or converted?
- Do <code>AND</code>/<code>OR</code>/<code>NOT</code> comparisons involving null preserve identical logic?

This is a **correctness** issue, not just performance.

### 11.2. Strings, Case Sensitivity, and Collation

Java's <code>String.equalsIgnoreCase</code> is not inherently identical to database string comparisons under collation and Unicode rules. If filtering status enums, normalize on write. If searching customer names accent/case-insensitively, define appropriate collations or search indexes and test multilingual data.

### 11.3. Floating Point, Currency, and Time

Do not write currency predicates using <code>double</code> and expect results identical to a server decimal or integer-cents field. For timestamps, Java predicates at nanosecond precision can differ from MongoDB/Cassandra queries storing milliseconds.

When optimizing filters, check both precision and rounding rules. A syntactically equivalent predicate can **mean something different** if both sides use different numeric types.

### 11.4. Consistency Across Multiple Pages

Using keyset or paging state usually reduces cost and preserves ordering better than large offsets, but does not guarantee all pages come from the same snapshot. Data can be inserted, deleted, or updated between pages. If business logic requires a consistent snapshot, choose an appropriate datastore mechanism and bound its cost, or specify an eventual pagination contract.

### 11.5. Server-Side Filtering Is Not Access-Control Filtering

Row-level or field-level permissions may require dedicated security models. If the application loads whole profiles and strips sensitive fields right before the HTTP response, the data has already entered the heap, logs/traces, or unintended components. Consider **minimizing data right at the access boundary** and enforcing authorization in trusted components; projection does not replace authentication/authorization.

## 12. Java: Choosing Memory-Safe Result Consumption

### 12.1. Materialize All or Read Incrementally?

~~~java
// On a very large collection, this code can consume huge heap:
List<Document> all = orders.find().into(new ArrayList<>());

// A cursor delivers results incrementally; must be closed when done:
try (var cursor = orders.find(filter)
        .projection(projection)
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document document = cursor.next();
        // Process each record, bounding total records/time.
    }
}
~~~

Cursors/batching lower peak JVM memory, but if you still iterate every record, **total bytes transferred** and total server load remain large. Streaming is not a substitute for predicate pushdown.

For Cassandra, the driver auto-paginates; avoid calling <code>all()</code> carelessly or collecting unbounded results when a query can return huge datasets. For Neo4j, handle <code>Result</code> and transaction/session lifecycles properly; turning an entire graph into a huge Java collection can cause memory pressure. For Redis, avoid N sequential <code>GET</code> loops when appropriate structures or batching can be used.

### 12.2. Batching Does Not Change Query Semantics

A batch size of 100 is a hint for how results are exchanged, not a guarantee the query only holds 100 records or server CPU only processes 100. <code>limit</code>, cursor, page size, and actual record count are distinct concepts across drivers.

Do not blindly raise batch size to huge numbers to “optimize” when individual records are large; assess memory footprint, network packets, backpressure, and inter-response timing.

### 12.3. Setting Maximum Budgets

An endpoint should specify:

~~~text
maxReturnedRows      = 100
maxCandidateRows     = 1000  (if Java filtering is needed)
maxTransferBytes     = per SLA and actual record size
requestDeadline      = per user need
maxConcurrentQueries = cap to protect the database
~~~

Numbers are illustrative only. If a budget is exceeded, return a meaningful error or let the user continue via cursor per contract; never silently claim **all** results were returned when only a portion was scanned.

## 13. Measurement: Inspecting Server Scans, Payloads, and the Application

### 13.1. A Minimal Metric Table

| Location | Metric / Evidence | Used to Distinguish |
|---|---|---|
| HTTP/service | p50/p95/p99, request count, timeouts, records returned | End-user latency |
| Driver | Command/request duration, call count, retries, batch count, pool wait | Slow query vs. resource wait |
| Network | Bytes sent/received, packets, transfer time | Large payload vs. slow network |
| JVM | Heap, allocation rate, GC pauses, CPU during decode/filter | Application cost from loading data |
| MongoDB | <code>explain</code>: keys/docs examined, returned, sort, plan | Whether index and filtering are effective |
| Redis | Commands/keys traversed, bytes and latency, hot keys | Keyspace scanning or N round trips |
| Cassandra | Partitions touched, read latency, paging, tombstones, coordinator/node load | Whether query sticks to partitions and load concentrates |
| Neo4j | <code>PROFILE</code>: db hits, rows, expansion, memory/sort | Whether traversal/filter creates large intermediates |

Specific metrics depend on drivers/servers and monitoring configuration; not every value is available in one counter. You can add adapter instrumentation such as candidates loaded vs. results remaining after Java filtering.

Avoid using <code>customerId</code> or <code>orderId</code> as metric labels due to high cardinality. Use fixed operation names like <code>orders.recentPaid</code>, stage <code>server_query</code>/<code>app_filter</code>, query category, and datastore.

### 13.2. A Meaningful A/B Test

Use the exact same dataset, indexes, predicates, concurrency, and matching data ratio. Compare:

- **A:** load all candidates to Java, filter + project.
- **B:** server-side filter + projection, with/without suitable index.
- **C:** server-side filter + projection + sort + limit.

Measure total bytes, rows examined (where available), nReturned, p95/p99, heap allocation, and server/client CPU. Timing a single request on a tiny local dataset may hide production costs.

Test further at 0.1%, 10%, and 90% match ratios; with larger payloads; as page offset grows; and at 100 concurrent requests. An index suited for low selectivity is not automatically optimal across all match ratios.

## 14. Indexes and Write Cost: Read Optimization Has a Price

### 14.1. Indexes Speed Searches but Consume Resources

A MongoDB index, Cassandra read table, Redis sorted set, or Neo4j property index must all be built and updated. Associated costs:

- Extra storage and cache memory.
- More write operations or updates per event.
- Potentially slower data updates and backup/restore.
- Lifecycle management: adding, backfilling, schema changes, dropping old indexes.
- Possible consistency shifts when indexes/read projections sync asynchronously.

Do not add an index just for a rare dev query. Prioritize frequent access patterns, clear SLAs, and measurements on representative data.

### 14.2. Materialized Read Models Instead of Large-Scale App Filtering

If a complex query routinely loads hundreds of thousands of records just to use a few dozen results, a dedicated read model may be needed:

~~~mermaid
flowchart LR
    W[Order write model] --> E[Events / outbox]
    E --> P[Projection worker]
    P --> R[(Query-organized read model)]
    Q[Java API] --> R
~~~

A read model can be a partitioned Cassandra table, updated Redis sorted set, MongoDB collection/index, or Neo4j nodes/relationships. Document sync lag, duplicate event handling, lost event detection, rebuild procedures, and reconciliation against the source of truth. A fast read path trades off additional operational cost and responsibility.

## 15. Common Pitfalls and How to Spot Them

| Pitfall | Consequence | Fix |
|---|---|---|
| Loading all documents then <code>stream().filter()</code> | High bytes, heap, and GC | Push predicate/projection to MongoDB; use index |
| Filtering in Java after <code>LIMIT 20</code> | Returns fewer valid results than available | Filter before sort/limit or design proper pagination |
| Only pushing <code>WHERE</code> to server and assuming optimal | Server may still scan huge ranges | Read execution plan, measure examined/returned |
| MongoDB index on status ignoring customer and sort | Query may fail to leverage index well | Design index around actual workload |
| Redis <code>SCAN</code> every key per HTTP request | Load scales with keyspace, unstable iteration | Use keys/indexes aligned with access pattern |
| Redis sorted set out of sync with order source | Stale results or orphaned IDs | Design updates/TTL/reconciliation |
| Cassandra using <code>ALLOW FILTERING</code> to skip table design | Scans too many partitions/rows | Design partition/clustering, indexes/read models as needed |
| Neo4j filtering after expanding huge subgraph | Expensive traversal and intermediates | Index entry point, bound graph, use PROFILE |
| Overly narrow projection causing N+1 queries | Total latency can rise | Design projection for the whole use case |
| Bringing sensitive data into JVM before stripping | Data exposure and log risk | Minimize fields, enforce permissions at boundary |
| String/NULL/precision mismatch across sides | Optimization alters results | Contract tests for edge cases |
| Using cursors yet still scanning whole DB | Still pays full network/CPU cost | Add filter conditions and budgets, not just streaming |
| Optimizing on 100 test records | Hides hot partitions/scans | Benchmark with representative data and concurrency |

## 16. Practice: Optimizing an Order List API

**Problem:** build a Java endpoint <code>GET /customers/{customerId}/paid-orders?from=...&limit=20</code>. The UI needs only <code>orderId</code>, <code>createdAt</code>, and <code>totalCents</code>. The test dataset has 400,000 orders across many customers, varied statuses, and some large documents.

### Part A — Define the Contract

Specify clearly:

1. Return only orders belonging to an authorized customer.
2. Return only status PAID and <code>createdAt >= from</code>.
3. Sort by <code>createdAt DESC, orderId DESC</code>.
4. <code>limit</code> has an upper bound; cursor pagination if needed.
5. What counts as latest data and acceptable staleness if caches/read projections are used.
6. On missing permissions, database errors, or timeouts, return proper errors; do not treat timeout as an empty list.

### Part B — Implement Both Approaches and Compare

**Approach A:** fetch more data than needed and filter in Java (run only in a test environment on a bounded dataset to avoid overload). Record records loaded, bytes, allocations, and latency.

**Approach B:** filter + projection + sort + limit in MongoDB; add an index chosen from the query plan. Record <code>totalDocsExamined</code>, <code>totalKeysExamined</code>, <code>nReturned</code>, payload, and latency.

Write a test proving that fetching the 20 most recent orders and filtering PAID in Java yields different results from server-side PAID filtering followed by taking 20; the test suite must interleave enough non-matching orders between valid ones.

### Part C — Extend Across NoSQL Models

- **Redis:** design a sorted set for PAID orders per customer, outline the update workflow, and explain handling orphaned IDs/TTL.
- **Cassandra:** design table <code>paid_orders_by_customer_month</code>, explain partition key, clustering, and reading across multiple months.
- **Neo4j:** write a Cypher query from Customer via PLACED to Order with WHERE, projected RETURN fields, and LIMIT; use PROFILE to inspect expanded relationships.

### Part D — Comparison Report

| Criterion | Required Deliverable |
|---|---|
| Correctness | Contract tests for filter/sort/limit, null, missing, pagination |
| Transfer cost | Estimated vs. actual measured bytes for both approaches |
| Access path | MongoDB explain or equivalent evidence |
| Java resources | Heap/GC/CPU and deserialized record counts |
| Scalability | Concurrency and p95/p99 measurements across varied match ratios |
| Index maintenance cost | Storage footprint, write impact, update/reconciliation workflow |
| Risks | Stale reads, errors/timeouts, data security, and cases requiring app-side filtering |

**Passing criteria:** API returns the exact 20 valid orders when sufficient data exists; pulls no unneeded fields; documents network savings and server scan counts; adapter uses bounded drivers; results include measured evidence and rules for conditions handled afterward in Java.

## 17. Self-Assessment Questions

1. Why can “filter PAID then LIMIT 20” and “LIMIT 20 then filter PAID” produce different results?
2. When does server-side filtering reduce transferred bytes? When must the database still scan many records?
3. With 400,000 records of 800 bytes each and a 2% match rate, roughly how much payload does projecting down to 160 bytes save?
4. Why does a small cursor/batch size not reduce **total** bytes transferred if you still iterate all data?
5. What problem can arise if a MongoDB index matches the filter but not the sort?
6. Why is Redis SCAN unsuitable as a default strategy for attribute-based value searches in HTTP endpoints?
7. How does Cassandra require thinking about partition keys and clustering before writing filters?
8. Why can a Neo4j query returning 20 nodes still process millions of relationships?
9. When is application-side filtering after a server-side prefilter reasonable? What limits must be declared?
10. Why can enforcing access-control filtering solely in Java pose risks even if the final response strips sensitive fields?
11. When optimizing filters, how can null, missing, collation, and timestamp precision alter results?
12. Why does a read model built for faster queries need both deduplication and reconciliation?

**Expected outcome:** when designing NoSQL queries from Java, learners clearly separate three questions: **(1) How much data must the server examine? (2) How much data must cross the network? (3) How much data must Java retain and process?** Predicate pushdown, projection, and indexing address different parts of the cost; only by considering correctness, access paths, and latency together can you choose the right filter placement for MongoDB, Redis, Cassandra, and Neo4j.
