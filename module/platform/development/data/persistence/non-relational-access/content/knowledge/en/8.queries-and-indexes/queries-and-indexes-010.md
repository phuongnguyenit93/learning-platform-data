# Result Limits, Page Size, and Execution Timeouts

A query returning accurate data in tests with a few hundred records can still exhaust Java API memory, hold connections too long, or overload databases once datasets reach millions of records. For instance, “fetch the 50 most recent orders” involves at least three distinct bounds: **at most 50 orders returned**, **how many records are fetched per database exchange**, and **how long an operation is allowed to run**. Configuring only one of the three still leaves the application exposed to excessive data volumes or long waits.

This lesson belongs to the **Queries and Indexes** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. It targets Java applications working with MongoDB (document), Redis (key-value), Apache Cassandra (wide-column), and Neo4j (graph), connecting to indexes, partitioning, consistency, transactions, scaling, and error handling.

After this lesson, you will be able to:

- Distinguish **total result limits**, **page/fetch/batch sizes**, and **timeouts/deadlines**.
- Apply these concepts accurately in MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver, and Neo4j Java Driver.
- Choose **keyset/cursor pagination** when deep offsets waste resources or data mutates frequently.
- Inspect query plans and measure execution cost instead of inferring query efficiency from returned row counts.
- Build safe API bounds, close resources properly, and handle timeouts without blind retries.

## 1. Three Bounds Solve Three Different Problems

| Bound | Question It Answers | Example | What It Does **Not** Guarantee |
| --- | --- | --- | --- |
| **Result limit** | What is the maximum total items for one result/query? | Fetch 50 customers, LIMIT 50 | That the database only reads/scans 50 records |
| **Page size / fetch size / batch size** | Roughly how many items are processed in one network fetch or batch? | Receive 25 records per fetch | That total final records equal 25 |
| **Timeout / deadline** | How long may an operation wait or execute? | 2s query timeout, 4s request deadline | That the server stopped all work the instant the client timed out |

**Result limit** governs *visible item count*. **Batch/page size** governs *chunking or transport of results*. **Timeout** governs *time budgets*. They must be designed together and do not substitute for one another.

For example, a query returning at most **50** records with **batchSize = 10** can require multiple fetches. Another query with no result limit yet **batchSize = 10** can still read millions of records if code drains the cursor. Even a **LIMIT 1** query can be slow if it must scan huge datasets or perform an expensive sort.

~~~mermaid
flowchart TD
    A["API receives filter, cursor, pageSize"] --> B["Check permissions, enforce max page size and deadline"]
    B --> C["Build query with filter + stable order"]
    C --> D["Engine uses index/partition/traversal"]
    D --> E["Apply result limit"]
    E --> F["Driver receives results in batches/pages"]
    F --> G["App closes cursor/session and builds nextCursor"]
    G --> H["Return bounded page of results"]
    T["Timeout/deadline"] -.->|"Multi-layer time constraint"| C
    T -.->|"Multi-layer time constraint"| F
~~~

This diagram is logical: internal engine execution order depends on the query plan. **LIMIT is not guaranteed to run before filtering, sorting, or traversal.**

## 2. Designing Budgets at the Java API Boundary

Suppose an order-listing endpoint specifies:

- Default **50** items/page, maximum **200**; reject zero or negative values.
- Each page returns data strictly for the authorized tenant in deterministic order.
- Database time budget is smaller than the overall HTTP request deadline.
- Avoid scanning all data to compute total pages when users only advance sequentially.
- When a query exceeds time bounds, return a controlled error/retry state; never silently raise limits or retry forever.

A Java helper enforcing page bounds at request entry:

~~~java
public final class PagePolicy {
    public static final int DEFAULT_SIZE = 50;
    public static final int MAX_SIZE = 200;

    private PagePolicy() {}

    public static int size(Integer requested) {
        if (requested == null) {
            return DEFAULT_SIZE;
        }
        if (requested < 1 || requested > MAX_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be between 1 and 200");
        }
        return requested;
    }
}
~~~

Enforce this limit at the **controller or application service** and validate internal jobs too if they bypass controllers. Illustrative constants are not universal recommendations: 1 KB records and 5 MB documents need different caps. Alongside item counts, consider **response byte budgets**, filter complexity caps, and concurrent query limits.

### Fetching One Extra Item to Detect Next Pages

For APIs with result limits and stable ordering, a common technique is querying **pageSize + 1** items:

1. User requests 50 items; server caps per policy.
2. Query fetches up to 51 items.
3. If 51 arrive, return the first 50 and generate **nextCursor** from the last actually returned item.
4. If at most 50 arrive, no next item exists *in the dataset observed at query time*. Subsequent writes may change that later.

Do not confuse **batchSize = 51** with **limit = 51**. Batch size only hints per-round fetch sizing; bounding total items requires query/logic limits plus API caps.

## 3. Pagination Must Have Stable Ordering

When paginating, a query with LIMIT yet **no explicit ORDER BY/sort** lacks a stable ordering contract. Even when sorted by **createdAt**, multiple records can share timestamps and cause skipped or duplicated items on subsequent pages. Always add a unique tie-breaker key.

Example ascending order on **(createdAt, id)**:

~~~text
Page 1: (10:00, A), (10:00, B), (10:01, C)
Page 2: (10:02, D), (10:02, E), (10:05, F)
Cursor after Page 1: (10:01, C)
Next page predicate:
  createdAt > 10:01
  OR (createdAt = 10:01 AND id > C)
~~~

Comparisons must use **the exact types and sort rules** of the datastore. Flip comparison signs for descending order. If fields can be null or mutate mid-pagination, explicitly specify null ordering and mutation semantics.

### How Do Offset and Keyset Differ?

| Approach | Example | Pros | Cons |
| --- | --- | --- | --- |
| **Offset pagination** | SKIP/OFFSET 10,000, LIMIT 50 | Easy to express “page 201” | Can skip past huge datasets; pages shift on inserts/deletes |
| **Keyset pagination** | After key (createdAt, id), take 50 | Often leverages indexes cleanly for deep sequential reads | Requires stable sort keys, cursors, and mutation handling |
| **Database paging state** | Cassandra returns query continuation state | No manual OFFSET emulation needed | State is usually opaque, query/driver-bound, and not a snapshot |
| **Streaming/scan cursor** | Redis SCAN or MongoDB cursor | Iterates sequentially with bounded memory | Does not imply fixed result set or bounded total count |

**Keyset does not create a consistent snapshot.** Mutations between calls can cause items to appear or vanish. If an app needs a “consistent point-in-time export”, design snapshots, timestamp cutoffs, or transactions/consistency per engine capabilities; pagination alone cannot ensure that.

Continuation tokens should be **opaque**, time-limited, and tamper-protected (e.g., HMAC signed). Bind them to filters, sort order, tenant, and format version. Never let user-edited cursors inject arbitrary query predicates or let one tenant's cursor read another tenant's data.

## 4. MongoDB: `limit`, `batchSize`, and `maxTime` Are Three Distinct Settings

MongoDB Java Driver exposes **limit()**, **batchSize()**, and **maxTime()** on **FindIterable**. Suppose collection **orders** has **tenantId**, **createdAt**, and String **_id**, and the app wants the first 50 orders for a tenant in stable order:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

// orders is a shared MongoCollection<Document> in the adapter.
List<Document> page = new ArrayList<>();

try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-01"))
        .sort(ascending("createdAt", "_id"))
        .limit(51)                // pageSize 50 + 1 to check hasNext.
        .batchSize(20)            // Suggest driver receives 20 documents/batch.
        .maxTime(2, TimeUnit.SECONDS)
        .iterator()) {

    while (cursor.hasNext() && page.size() < 51) {
        page.add(cursor.next());
    }
}

boolean hasNext = page.size() > 50;
if (hasNext) {
    page.remove(page.size() - 1);
}
// Build nextCursor from (createdAt, _id) of the last returned item.
~~~

Here **limit(51)** caps total query documents, while **batchSize(20)** only suggests batch size; actual batch counts may be smaller due to byte limits or server behavior. **maxTime(...)** asks the MongoDB server to cap execution time per MongoDB semantics—it is not identical to end-to-end HTTP request deadlines, pool wait, DNS, or Java processing.

**MongoCursor** must always be closed when not exhausted, even on exceptions. Shared clients outlive closed cursors; never instantiate a `MongoClient` per page.

### 4.1. Keyset Queries Instead of Deep `skip`

Suppose the prior page ended at **lastCreatedAt** (BSON Date matching the field) and String **lastId**. Ascending continuation condition:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Filters.or;

// Illustrative values; real apps extract from verified cursors.
Date lastCreatedAt = Date.from(
    java.time.Instant.parse("2026-11-28T10:01:00Z"));
String lastId = "order-42";

Bson after = or(
    gt("createdAt", lastCreatedAt),
    and(eq("createdAt", lastCreatedAt), gt("_id", lastId))
);

Bson filter = and(
    eq("tenantId", "tenant-01"),
    after
);

var query = orders.find(filter)
    .sort(ascending("createdAt", "_id"))
    .limit(51)
    .batchSize(20)
    .maxTime(2, TimeUnit.SECONDS);
~~~

These literals illustrate cursor inputs; real code must parse and validate tenant, sort/filter bindings, and token integrity first. A compound index worth evaluating for this path:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: 1,
  _id: 1
});
~~~

This index is a reference starting point; verify with **explain()** and real-load metrics that it serves filter + sort as intended. Different sorts, collations, or multi-condition queries may require redesigning the index.

### 4.2. What LIMIT Does Not Solve

- **skip(100000).limit(50)** still walks past many entries before returning 50 records; for deep pages, use keyset if requirements allow.
- **sort** without a matching index can do heavy work before emitting the first item.
- **Aggregation** stages before `$limit` drive cost; verify **`$match`**, **`$sort`**, **`$limit`** placement and pipeline plans via `explain`.
- **countDocuments()** is a separate count query with its own cost; skip full counts when only detecting whether a next page exists.
- Returning 50 multi-MB documents still strains network and heap. Use projections to fetch only needed fields, and bound total bytes at the application layer.

When the server times out or driver throws a timeout exception, do not assume every node stopped executing right when Java caught the exception. Set appropriate client timeouts/deadlines and measure actual latency.

## 5. Redis: Bounding Command Ranges and Understanding `SCAN COUNT`

Redis has no universal `SELECT` like MongoDB/CQL. Known keys use **GET/HGET**, while ordered structures read slices by index or score. For example, **ZRANGE** uses **inclusive index endpoints**:

~~~text
ZRANGE leaderboard:week 0 49
~~~

This returns up to the first 50 elements of the sorted set at execution time (if enough exist). Similarly, **LRANGE listKey 0 49** reads up to 50 list items. Never request massive ranges or dump whole structures merely because commands allow it.

Java example with Spring Data Redis:

~~~java
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

// redis is a Spring-managed StringRedisTemplate.
Set<String> leaders =
    redis.opsForZSet().range("leaderboard:week", 0, 49);

if (leaders != null) {
    leaders.forEach(System.out::println);
}
~~~

This returns a slice of the sorted set, yet does not solve pagination over **continuously mutating ranks**. If scores shift between page calls, rank-based ranges skip or duplicate items; define consistency and design score/member cursors if required.

### 5.1. `SCAN COUNT` Is a Hint, Not a Hard Cap

To iterate keys matching a pattern, Redis provides **SCAN**. Example:

~~~text
SCAN 0 MATCH customer:* COUNT 100
~~~

**COUNT 100** is a *work hint*, not “each page returns exactly or at most 100 keys”. A single `SCAN` step can return **0 keys** with a non-zero cursor, or return more/fewer than hinted. Redis can emit duplicates while the keyspace mutates; full scans carry specific guarantees and caveats rather than forming an immutable snapshot.

Applications loop on the returned cursor until **cursor = 0** (after starting) or an application-defined work cap triggers. Never infer completion from an “empty batch”.

Spring Data Redis exposes matching cursor scan APIs. Illustrative example using **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;

ScanOptions options = ScanOptions.scanOptions()
    .match("customer:*")
    .count(100)
    .build();

int processed = 0;
try (Cursor<String> cursor = redis.scan(options)) {
    while (cursor.hasNext() && processed < 1_000) {
        String key = cursor.next();
        processKey(key);
        processed++;
    }
}
// processKey is domain logic; cursor must be closed after use.
~~~

This limits **keys processed by this loop**, not total work Redis performs in all cases. In Redis Cluster, verify how your client scans primary nodes; scanning one node does not scan the entire cluster.

**Avoid running `KEYS pattern` on large keyspaces during request paths**, as it can scan the entire keyspace and stall other clients. `SCAN` fits incremental sweeps better, though an API routinely listing “customers by time” should maintain a dedicated **application sorted set/index** instead of scanning key names.

### 5.2. Redis Timeouts Are Client-Side and Operational

Redis clients like Lettuce/Jedis configure connection/command timeouts, yet Redis has no universal per-command server mechanism equivalent to MongoDB's **maxTimeMS**. A Java timeout only means the client gave up waiting; the server may still be running or may have already completed the command.

For slow operations, shrink per-command payload sizes, avoid dangerous blocking queries, measure server latency, and limit concurrent clients. **Cancelling a future or catching `TimeoutException` in Java does not prove Redis rolled back the work.** When retrying commands like **INCR**, address idempotency.

## 6. Cassandra: CQL `LIMIT` vs. Java Driver Page Size

Cassandra organizes data by **partition key** and **clustering columns**. A CQL `LIMIT` caps total rows returned by the query, whereas **setPageSize** controls the target row count fetched by the driver per round trip:

~~~sql
SELECT occurred_at, event_id, payload
FROM activity.events_by_device
WHERE device_id = ?
LIMIT 100;
~~~

In a table keyed by device and time, efficient time-range queries require knowing the partition key and clustering order. **LIMIT 100 will not salvage a query requiring broad scans/filtering or misaligned partition design.**

Apache Cassandra Java Driver 4.x example:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

// session is a once-initialized application CqlSession.
UUID deviceId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, payload "
            + "FROM activity.events_by_device "
            + "WHERE device_id = ? LIMIT 100")
    .addPositionalValue(deviceId)
    .setPageSize(25)
    .build();

AsyncResultSet page =
    session.executeAsync(statement).toCompletableFuture().join();

int shown = 0;
while (true) {
    for (Row row : page.currentPage()) {
        consumeEvent(row);
        shown++;
    }
    if (!page.hasMorePages() || shown >= 100) {
        break;
    }
    page = page.fetchNextPage().toCompletableFuture().join();
}
~~~

**consumeEvent(Row)** is an illustrative handler. Using **join()** keeps the paging loop clear in synchronous code; never call **join()** on an event-loop or async thread. In production, chain asynchronous **CompletionStage** callbacks and stop cleanly within request budgets.

Distinctions to keep clear:

- **LIMIT 100** caps total returned rows in CQL per query semantics.
- **setPageSize(25)** sets the driver's requested page size, **not** a guarantee every page holds 25 rows; pages can be smaller due to byte limits or execution boundaries.
- **fetchNextPage()** explicitly fetches the next page; never call it when **hasMorePages()** is false.
- **paging state** is an opaque driver/protocol token; never edit it manually, never reuse across differing queries/parameters/schemas, and protect it securely if sent to clients.

For APIs returning one page and awaiting further user requests, never run a **while** loop draining all pages inside one HTTP request. Return the current page and a protected continuation state. Coordinate **CQL LIMIT**, page size, and maximum pages per HTTP request per API contract.

### 6.1. Timeouts and Consistency

The Cassandra driver exposes a client-side **request timeout**, commonly configured via **datastax-java-driver.basic.request.timeout** per driver version. Conceptual example:

~~~hocon
datastax-java-driver {
  basic.request.timeout = 2 seconds
}
~~~

This caps how long the driver waits per request, without guaranteeing replicas stop work once Java times out. With paging, each page fetch can be its own request; under a 4-second HTTP budget, sequentially fetching multiple 2-second pages still breaks the deadline. Bound **page count and total elapsed time** at the use-case level.

Cassandra's consistency level governs replica read/write acknowledgment rules; it does not replace page size, LIMIT, or request timeouts. Higher consistency levels alter latency and availability characteristics and must be measured on real clusters.

### 6.2. Avoiding Wide Partitions

A partition holding millions of events increases latency and compaction/repair overhead even when queries read only 50 rows. Evaluate time bucketing, clustering keys, and access paths—keeping in mind changing partition keys requires data migration. Never use **ALLOW FILTERING** just to make an ill-fitting query run hoping **LIMIT** protects performance.

## 7. Neo4j: Cypher `LIMIT`, Fetch Size, and Transaction Timeout

Neo4j requires separating **Cypher returned rows** from graph traversal work. A **MATCH** query can visit many nodes/relationships before emitting 50 rows.

Example stably ordered user list:

~~~cypher
MATCH (p:Person {tenantId: $tenant})
RETURN p.id AS id
ORDER BY id
LIMIT $n;
~~~

Ensure indexes/constraints fit **tenantId** and **id** lookup/sorting; verify DB hits and plans with **PROFILE** or **EXPLAIN**.

Neo4j Java Driver 5.x example separating result limit, fetch size, and transaction timeout:

~~~java
import java.time.Duration;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

// driver is a shared Neo4j Driver.
int resultLimit = 50;

SessionConfig sessionConfig =
    SessionConfig.builder().withFetchSize(20).build();

TransactionConfig txConfig = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(2))
    .build();

List<String> ids;
try (Session session = driver.session(sessionConfig)) {
    ids = session.executeRead(
        tx -> tx.run(
            "MATCH (p:Person {tenantId: $tenant}) "
                + "RETURN p.id AS id ORDER BY id LIMIT $n",
            Values.parameters(
                "tenant", "tenant-01",
                "n", resultLimit
            )
        ).list(record -> record.get("id").asString()),
        txConfig
    );
}
~~~

Here:

- **LIMIT $n** caps returned Cypher rows.
- **withFetchSize(20)** hints Bolt batch streaming size; it does not limit the query to 20 rows.
- **TransactionConfig.withTimeout(...)** caps server-side transaction duration where supported, distinct from connect timeouts or total HTTP deadlines.
- **list(...)** materializes all results in memory, safe only with small result limits. For long streams, consume inside session/transaction scope with resource bounds.

Neo4j supports **SKIP** and **LIMIT** for paging, though deep SKIPs can grow costly; keyset queries on **id** or **(createdAt, id)** are worth considering when semantics permit.

### 7.1. `LIMIT` Does Not Bound Traversal Complexity

Multi-hop path query example:

~~~cypher
MATCH p = (root:Service {id: $id})-[:DEPENDS_ON*1..5]->(target)
RETURN p
LIMIT 20;
~~~

Even with **LIMIT 20**, candidate paths explode if the graph has high-degree nodes and heavy branching. Bound **traversal depth**, anchor starting nodes with indexes, specify edge direction and relationship types, apply early filters, and check **PROFILE**. A 20-result cap does not limit traversed relationships to 20.

For writes, transaction timeouts do not replace transaction boundaries or retry policies. Drivers can replay managed transaction callbacks on transient errors; keep non-database side effects out of callbacks unless idempotent.

## 8. Quick Comparison Across Four Systems

| Database | Result Limit | Page / Batch Size | Timeout | Pitfalls to Avoid |
| --- | --- | --- | --- | --- |
| **MongoDB** | **find().limit(n)**, **$limit** in aggregation | Cursor **batchSize(n)** | **maxTime(...)** where supported; separate client timeouts | Small LIMIT still scanning/sorting hugely; unclosed cursors; deep skip |
| **Redis** | **ZRANGE/LRANGE** ranges, specialized commands | **SCAN COUNT** is a hint, not a strict page size | Client timeouts; no universal maxTimeMS across all commands | Stopping on empty SCAN batch; duplicate keys; KEYS on big sets; non-idempotent retries |
| **Cassandra** | **CQL LIMIT n** | **setPageSize(n)** and paging state | Driver request timeout; overall API deadline | Missing partition key; treating page size as total limit; draining all pages blindly |
| **Neo4j** | **Cypher LIMIT n** | **Session fetch size** | Transaction timeout and client deadline | LIMIT not preventing huge traversals; materializing giant paths; deep SKIP |

APIs can vary across library versions. Verify driver, server, and cluster configurations during implementation; above all, measure **real workloads** to verify limits enforce as intended.

## 9. Indexes, Filters, and Ordering Matter More Than LIMIT

Compare two queries both returning at most 20 items:

- **Query A** filters by tenant, a bounded time window, and a sort supported by an index. The engine seeks straight into the matching slice and stops after gathering enough items.
- **Query B** uses an unindexed filter, sorts another field, and only then returns 20 items. The engine may read or sort massive data before selecting 20.

Optimization aims not merely at **returned rows = 20**, but at low read cost, CPU, memory, network, and percentile latency under load.

| Store | What to Inspect in Practice |
| --- | --- |
| MongoDB | **explain()**, chosen index, keys/docs examined, sort stages, timing, and projections |
| Redis | Command complexity, key/value sizes, latency, SCAN iterations, and primary load |
| Cassandra | Partition/clustering alignment, partition size, tombstones, page counts, cross-node latency |
| Neo4j | **EXPLAIN/PROFILE**, expanded nodes/relationships, DB hits, index seek/scan, cardinality |

Indexes speed reads at the expense of storage and write overhead. Choose indexes for critical access paths rather than indexing every filtered field. In Cassandra, query-driven table layout generally beats hoping secondary indexes solve everything. In Redis, many read paths must be modeled explicitly using auxiliary structures.

## 10. Multi-Layer Timeouts and End-to-End Budgets

Suppose an endpoint has a **4-second** total deadline. An illustrative breakdown:

| Activity | Max Expected Budget |
| --- | --- |
| Auth/authz, parsing filters and cursor | 300 ms |
| Pool/connection acquisition and command dispatch | 400 ms |
| Database execution and fetching one page | 2,500 ms |
| Mapping, token signing, JSON serialization, sending response | 500 ms |
| Variance buffer | 300 ms |

These numbers sum to 4,000 ms, yet only work if the application **actively tracks remaining deadline**; never give every step an independent 4-second timeout and run them sequentially unchecked. When an earlier step runs long, downstream steps must use remaining budget or fail gracefully.

Distinguish three timeout layers:

1. **Connect / pool acquisition timeout:** waiting to open connections, select servers, or borrow from pools.
2. **Query / transaction / request timeout:** bounding a single command or transaction per engine/driver support.
3. **Business deadline:** bounding total end-to-end request time including extra pages and downstream calls.

**A timeout does not prove an operation did not run.** For reads, you can discard late results. For writes, the server may have committed while only the response was lost. Retries must reflect operation type, idempotency keys, and engine semantics.

### Coordinating with Retries

With a 4-second deadline, if the first query spends 3 seconds and retries twice with 3-second timeouts, the SLA shatters. Retries need **bounded attempts, backoff, explicit retryable-error filters, and remaining-deadline checks**. Avoid stacked retries across driver, Spring, and application service without counting total attempts.

Concurrency caps also matter: a 2-second query repeated thousands of times concurrently overwhelms pools and databases. Apply sizing for pools, bulkheads/concurrency limits, bounded queues, and backpressure fitting your Java architecture.

## 11. Streaming, Pagination, and Resource Management

Cursor-based reads hold client/server resources. Returning a **Stream**, **Publisher**, or **Flux** does not mean execution finished when the method returned the stream object.

Rules:

- **Close cursors/sessions** after consumption or cancellation, even when stopping early.
- **Never return live cursors** outside scopes where MongoClient/Neo4j Session/CqlSession is already closed.
- With async/reactive APIs, never block event loops waiting for next pages; wire cancellation to resource cleanup.
- For very large exports, use bounded batches with backpressure; for long jobs, enforce deadlines and checkpoints instead of unbounded HTTP requests.
- When serving one UI page, stop after that page; never fetch everything and slice in Java.

### Producer Rate vs. Consumer Rate

If the database yields 5,000 records/second while consumers process 200/second, buffering into a **List** bloats heap uncontrollably. Tune batch/prefetch sizes and cap in-flight tasks; in streams/queues, honor backpressure signals. Larger batches cut round trips yet raise memory usage and resource hold times, so benchmark to tune sizes.

## 12. Designing Paginated Responses Returned to Clients

An API contract can look like:

~~~json
{
  "items": [
    {"id": "order-041", "createdAt": "2026-11-28T10:00:00Z"},
    {"id": "order-042", "createdAt": "2026-11-28T10:01:00Z"}
  ],
  "pageSize": 2,
  "nextCursor": "opaque-signed-token"
}
~~~

**nextCursor** here is illustrative; real tokens must encode final position, filters, sort order, signature verification, tenant/user context, and expiration. Never hand raw Redis `SCAN` cursors or Cassandra paging states straight to clients without validation.

Not every API needs **totalPages** and **totalCount**. Across millions of records, full counts eat considerable query budgets. If UI needs totals, consider separate count queries, approximate counts, or cached counts annotated with freshness.

An empty page without a nextCursor means “no more results” in stable keyset queries. In **Redis `SCAN`**, an empty batch can still carry a non-zero cursor; adapters must handle this separately rather than sharing generic heuristics.

## 13. Common Misconfiguration Symptoms

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| API returns only 20 items yet stays slow | Pre-limit sort/scan, missing index, or broad traversal | Inspect explain/profile/partitions; cut engine work |
| Set `batchSize` 50 yet heap keeps growing | Code drains every batch into a `List` | Enforce result limit, total caps, stream/consume incrementally |
| Set 2s timeout yet HTTP takes 20s | Timeout applies per query across many sequential pages/retries | Enforce overall deadline, cap page count and retries |
| Redis `SCAN` returns 0 keys and stops early | Confused empty batch with finished cursor | Terminate only on cursor status; handle duplicates |
| Cassandra first page smaller than `pageSize` | Paging state, byte threshold, or fewer remaining rows | Never use page length to detect end; check `hasMorePages` |
| Neo4j `LIMIT 10` still spikes CPU | Large expansion/traversal before emitting rows | Bound depth, index anchors, inspect `PROFILE` |
| MongoDB skips/dupes items across pages | Non-unique sort, `skip` over mutating data | Add unique tie-breaker ID; use keyset/snapshots |
| Client times out yet DB load stays high | Client cancellation does not kill server execution | Shrink workload, use server guards where available, monitor cancel behavior |
| Pagination leaks another tenant's data | Cursor/params lack tenant binding or auth filter | Verify tokens, enforce tenant filters on every query |

## 14. Testing All Three Bounds

| Scenario | What to Prove |
| --- | --- |
| Request `pageSize` 0, negative, or above MAX | API rejects/clamps per contract; dangerous limits never reach DB |
| 500 records with `pageSize` 50 | Returns at most 50 items with valid `nextCursor` |
| 10,000 records sharing identical timestamp | Sort uses unique secondary ID; zero skips/dupes from ties |
| Insert/delete records between pages | Keyset semantics and consistency behave as documented |
| Tenant A cursor passed to Tenant B | Rejected, zero data leakage |
| MongoDB with vs. without index | Compare `explain`, latency, and scan counts before getting 50 results |
| Redis `SCAN` empty batch with non-zero cursor | Code continues iterating without assuming completion |
| Cassandra `pageSize` 25 and `LIMIT 100` | Does not mistake 25 for total limit; fetches only needed pages |
| Neo4j graph with high-degree nodes | Small LIMIT still protected by access path, depth, timeout, DB hit checks |
| Query exceeds timeout | Client stops waiting per deadline; no unbounded retries |
| Stream cancelled mid-way | Cursors/sessions close cleanly; connection count stays flat |
| 100 concurrent requests | Pools, heap, and in-flight tasks remain bounded |

During benchmarks, record **returned counts, examined items/entries (where exposed), byte sizes, p50/p95/p99 timings, pool wait, round trips, DB CPU/memory, and timeout rates**. Never pick production page sizes from a single tiny-dataset run.

## 15. Case-Study Exercises

**Scenario 1 — MongoDB.** A query sets **limit(50)** and **batchSize(10)**. The service returns 50 records across multiple fetches. Do these two settings conflict? If the query is slow due to an unindexed sort, will raising `batchSize` fix the root cause?

**Scenario 2 — Redis.** One **SCAN cursor MATCH user:* COUNT 100** call returns 0 keys with a non-zero cursor. Should iteration stop? Does `COUNT 100` guarantee never returning 101 keys?

**Scenario 3 — Cassandra.** **SELECT ... LIMIT 100** runs with **setPageSize(25)**. After reading page 1, the service sees **hasMorePages() = true**. To return just one HTTP page, what should it do?

**Scenario 4 — Neo4j.** A Cypher `MATCH` across 1–6 hops with `LIMIT 10` takes 5 seconds. Why are few returned results insufficient to call the query efficient? What should you inspect?

**Scenario 5 — Pagination.** A list sorts solely by **createdAt**; many items share timestamps. Users observe duplicate items on subsequent pages. How should sort and cursors change?

**Scenario 6 — Timeouts.** Java sets a 2-second request timeout per command, executing 10 sequential commands. The endpoint has a 4-second SLO. Are current bounds adequate?

**Scenario 7 — Indexes.** MongoDB returns 20 documents while `explain` reports scanning hundreds of thousands of entries. What should you inspect across filters, sort, projection, and indexes?

**Scenario 8 — Security.** An API accepts client-supplied `nextCursor` without verifying tenant binding. What can go wrong?

**Scenario 9 — Write Timeout.** A Redis command incrementing a counter times out; the developer immediately retries three times. Why is this dangerous even with an API deadline?

### Suggested Answers

1. No conflict. `LIMIT` bounds total items, while `batchSize` controls per-fetch chunking. If missing indexes cause large sorts/scans, fix the query/index; increasing `batchSize` does not fix the root cause.
2. Do not stop until cursor returns to 0. `COUNT` is only a work hint, neither guaranteeing exact key counts nor acting as a hard ceiling.
3. Consume only the current page and return a protected continuation state; do not loop `fetchNextPage` until exhausted unless the frontend requested all pages.
4. `LIMIT` may run after expanding many relationships; inspect `PROFILE`, entry points, indexes, DB hits, depth, edge direction, and cardinality.
5. Add a unique ID to the ordering, e.g., `(createdAt, id)`, and store both keys in the keyset cursor using matching comparators.
6. No. Ten sequential commands can vastly exceed 4 seconds; enforce an end-to-end deadline, max command/page counts, and remaining-budget-aware retries.
7. Evaluate the pre-LIMIT access path; consider a compound index matching tenant/filter/sort, tight projections, and re-measure `explain` and latency.
8. Attackers can tamper with or replay cursors to read unauthorized data; tokens must be verified and bound to tenant, filters, and sort.
9. `INCR` is not idempotent: the server may have incremented even though the response was lost, so retries over-increment. Use `operationId`/deduplication and handle ambiguous outcomes.

## Key Takeaways

**Result limits, page sizes, and execution timeouts are three independent constraints.** MongoDB uses `limit`/`batchSize`/`maxTime`; Redis uses bounded range commands and `SCAN` where `COUNT` is only a hint; Cassandra separates CQL `LIMIT` from driver page size; Neo4j separates Cypher `LIMIT`, fetch size, and transaction timeouts. True efficiency depends on indexes, partitions, query plans, and pre-result traversal volume. In Java, bound both item counts and bytes, enforce overall deadlines, paginate along stable orders, close cursors/sessions, discipline retries, and measure under realistic workloads.
