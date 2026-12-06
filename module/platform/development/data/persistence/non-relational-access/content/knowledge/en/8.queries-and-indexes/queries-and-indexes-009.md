# Reading Execution Plans or Query Metrics to Verify Assumptions

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — accessing NoSQL data from Java via MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), while evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Queries and Indexes. This lesson covers how to **formulate a query assumption, gather evidence from the database engine, and verify whether that assumption holds under real data, load, and topology**.

A query returning the expected 20 records does not mean it only read 20 records. It might scan millions of documents, pull data from many partitions, run a huge in-memory sort, or traverse hundreds of thousands of graph edges before emitting results. Conversely, an index existing does not mean the optimizer will use it; in some cases, using an index can even cost more than a sequential scan.

There is no single universal `EXPLAIN` command across all NoSQL stores. MongoDB and Neo4j expose plan inspection mechanisms, core Redis primarily offers command statistics and data-structure metrics, while Cassandra pairs partition-key modeling with query tracing and metrics. The critical skill is **reading the right kind of evidence for each engine** and testing it against your initial hypothesis.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Turn vague claims like “this query is fast because it has an index” into **falsifiable hypotheses backed by metrics**.
2. Distinguish **estimated plans**, **observed execution plans/metrics**, and **end-to-end Java application latency**.
3. Recognize signs of broad scans, costly sorts, cross-node/partition scatter, hot partitions, multi-round-trip queries, and unstable reads.
4. Use MongoDB `explain`, Redis `SLOWLOG`/`INFO`/latency metrics, Cassandra query tracing, and Neo4j `EXPLAIN`/`PROFILE` within each tool's proper scope.
5. Propose and verify changes to indexes, query shapes, partition keys, data models, or paging without silently breaking correctness.
6. Design fair benchmarks with representative datasets, p95/p99 latency, concurrent load, and write/index costs.

## 2. From Assumption to a Verifiable Test

Example API:

```http
GET /v1/orders?status=PAID&from=2026-11-01T00:00:00Z&pageSize=20
```

The real requirement is “fetch the 20 newest PAID orders for the current tenant”. A weak assumption is “we created an index on `status`, so the query is fast”. A stronger hypothesis:

> When filtering by `tenantId` and `status` and sorting `createdAt DESC, id DESC`, the query reads roughly as many records as returned via a fitting index; no full-set sort is needed; under representative load, p95 stays within the API latency budget.

To verify, specify:

| Component | Example |
| --- | --- |
| **Query contract** | Required `tenantId`; equality `status`; inclusive start date; sort with unique tie-breaker |
| **Dataset** | 20 million orders, 500 tenants; a few giant tenants skew data; spans multiple months |
| **Hypothesis** | Engine bounds read scope and emits results in order without scanning the whole collection |
| **Evidence** | Plan/index used, records/index entries read, sort operators, actual rows returned, per-node metrics |
| **SLO** | p95/p99 under concurrency, driver timeout budget, error rate |
| **Falsification criteria** | Broader scans than expected, large sort/spill, multi-partition/node fan-out, deep-page latency spikes |

You can write a checklist before testing:

```text
queryName: list_recent_paid_orders
input: tenantId, status, from, pageSize=20, cursor
filter: tenantId = ? AND status = ? AND createdAt >= ?
sort: createdAt DESC, id DESC
expected_rows: 20
expected_access: index/partition by tenant + status + time
expected_distribution: does not scan data belonging to other tenants
observations: scanned/returned, sort, fan-out, latency_p95/p99
decision: keep / adjust index / adjust query / remodel data
```

A measurement missing cardinality, key distribution, or pagination depth details is hard to reproduce and prone to false conclusions.

## 3. Properly Understanding Three Types of Evidence

### 3.1. Estimated Plans Differ from Executed Plans

- **Estimated plan:** Optimizer reports access paths, operators, estimated rows, and execution order. It is a prediction from metadata/statistics.
- **Runtime-instrumented plan:** System executes the query (or runs an execution-stats mode), reporting actual records/operators processed, index accesses, memory, I/O, or time. Better for judging real cost, though it can add load.
- **Application metrics:** Java wait time for results, retries, timeouts, byte counts, pool wait, and error rates. Captures network, serialization, pagination, and contention missed by server-only plans.

**Example:** Server executes a command in 4 ms while Java measures 80 ms. Network RTT, connection pool contention, TLS, deserialization, extra page fetches, or GC may be responsible. Changing an index will not fix that gap.

### 3.2. Reading Metrics in Context

| Metric / Concept | What Question Does It Ask? | What Must Not Be Inferred? |
| --- | --- | --- |
| **Returned rows/documents** | How many results came back? | Does not tell how many records the engine read to produce them |
| **Examined/scanned records** | How many candidates were checked? | Does not mean all inspected records crossed the network |
| **Index entries examined** | Did the index narrow the search space? | Many index entries are not always bad under certain selectivities |
| **Sort/top-k/temporary work** | Does sorting use index order or materialize large sets? | Not every `SORT` is wrong; tiny sorts can be fine |
| **DB hits, SSTables, tombstones, partition fan-out** | Storage-model-specific internal cost | Metrics differ across MongoDB, Cassandra, and Neo4j |
| **Cache hit/miss, disk I/O** | Did speed depend on warm cache or disk reads? | Warm-cache test speed does not guarantee production performance |
| **p50/p95/p99 latency** | Does tail latency under load meet SLOs? | One fast isolated run does not prove p95 |
| **Write amplification/index size** | Did the new index slow writes or bloat storage? | Checking read latency alone is incomplete |

A simple diagnostic ratio in MongoDB:

```text
scan_amplification = totalDocsExamined / max(1, nReturned)
```

Reading 100,000 documents to return 20 gives a ratio of 5,000. That signals something to investigate, **not a universal pass/fail threshold for all queries**. If `nReturned = 0` after heavy scanning, report it separately so the ratio does not mask wasteful empty-result scans.

### 3.3. Conditions That Make Benchmarks Misleading

- Datasets of a few thousand records make full scans appear fast even though production holds tens of millions.
- Common vs. rare tenants have different selectivities; testing one tenant misses worst cases.
- Warm caches, fast SSDs, engine versions, or replica topologies differing from production skew numbers.
- Queries at offset 0 run faster than deep offsets or cursors far down a feed.
- Concurrent writes or index rebuilds spike tail latency even when median barely moves.
- Varying consistency/read-preference settings pick different nodes and alter results/latency.

## 4. MongoDB: Using `explain` to Inspect the Access Path

MongoDB exposes plan information via `explain`. A document-store query looks like:

```javascript
db.orders.find({
  tenantId: "t-42",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

A candidate index matching equality filters followed by sort/range:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Never assume this index is always optimal: queries omitting `status`, sorting differently, having different filter selectivity, or hitting different shards may require another path. Base final decisions on plans and metrics.

### 4.1. `explain` Modes

| Mode | Primary Information | When to Use |
| --- | --- | --- |
| `queryPlanner` | Query planner, winning plan, rejected candidate plans | Identify intended indexes and operators with minimal runtime cost |
| `executionStats` | Winning execution plan and runtime stats like returned/examined counts | Measure read amplification and cost for specific parameters |
| `allPlansExecution` | Extra execution stats across candidate plans during plan selection | Investigate why planner chose a plan; watch overhead closely |

`executionStats` executes work to gather statistics; depending on the query, it consumes I/O and CPU. Avoid running heavy `explain` queries in production without assessing scope, duration, and load. Also, `explain` does not capture full plan-cache dynamics, networking, or client retries.

### 4.2. Reading Common Signals

| Plan / Metric Signal | Correct Interpretation | Investigation Direction |
| --- | --- | --- |
| `COLLSCAN` | Collection scan, typically inspecting many documents | Missing index, unsuitable index, low-selectivity filter, or tiny collection |
| `IXSCAN` | Scanning key bounds in an index | Inspect index bounds, keys examined, and subsequent document fetches |
| `FETCH` | Retrieving full documents from collection after index scan | Do we need non-indexed fields? |
| `SORT` or explicit sort stage | Ordering not directly satisfied by index read order | Check equality prefix, sort direction, tie-breakers, compound index |
| `totalDocsExamined` far larger than `nReturned` | Many documents inspected to return few results | Selectivity, index field order, filter predicates |
| Large `totalKeysExamined` | Index scan remains broad | Range bounds, filters, and partition/shard targeting |
| Multiple shards/nodes involved | Query merges distributed results | Check shard key, routing, and scatter-gather |
| High sort memory / temp spill | Large intermediate set stressing RAM/disk | Shrink candidate set, index bounds/order, reshape query |

Stage names and nested plan structures vary across MongoDB versions and execution engines (e.g., classic vs. slot-based). Read **operator semantics** and actual metrics rather than hardcoding brittle JSON-path parsers without verification.

**Illustrative** pre-optimization stats:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 0,
    "totalDocsExamined": 850000
  }
}
```

These numbers point to an excessively wide scan for 20 returned items. After adding an index, **illustrative** numbers might become:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 21,
    "totalDocsExamined": 20
  }
}
```

These two JSON snippets only show which fields to watch; they are not real system benchmarks and do not prove p95. You must still check index build/maintenance cost, index size, insert/update rates, and behavior under load.

### 4.3. Java MongoDB Sync Driver: Controlled `explain`

With `database` as a connected `MongoDatabase` and `fromDate` as `java.util.Date`:

```java
import org.bson.Document;

// Use the explain command rather than parsing driver log strings.
Document find = new Document("find", "orders")
    .append("filter", new Document("tenantId", "t-42")
        .append("status", "PAID")
        .append("createdAt", new Document("$gte", fromDate)))
    .append("sort", new Document("createdAt", -1)
        .append("_id", -1))
    .append("limit", 20);

Document command = new Document("explain", find)
    .append("verbosity", "executionStats");

Document result = database.runCommand(command);
Document stats = result.get("executionStats", Document.class);

long returned = stats.get("nReturned", Number.class).longValue();
long docsExamined =
    stats.get("totalDocsExamined", Number.class).longValue();

// Emit metrics by queryName; do not log full parameters/PII.
System.out.printf(
    "recent_paid_orders returned=%d examined=%d%n",
    returned, docsExamined
);
```

This snippet uses `runCommand` in test environments; never place `explain` on every production request path. To evaluate a specific index in a safe environment, you can compare with an index hint, yet **a hint that helps one parameter set does not prove optimality for all tenants**. For aggregation pipelines, use the corresponding explain mechanism and inspect `$match`, `$sort`, `$group`, and `$lookup`.

**Additional checks:** Does the query share the same collation and read concern/preference as the production API? Does a sharded query target specific shards? Does projection force fetching large documents? What percentage of records match `status = PAID`?

## 5. Redis: No Universal Execution Plan for Core Commands

Core Redis stores data in structures like String, Hash, Set, Sorted Set, List, and Stream. Instead of a general SQL optimizer, applications **explicitly choose commands and data structures**. Thus the key question is: “How many elements does this command touch, could it block the server thread, or cause too many round trips?”

Example daily tenant leaderboard using a Sorted Set:

```redis
ZCARD rank:t-42:2026-11-29
ZRANGE rank:t-42:2026-11-29 0 19 REV WITHSCORES
MEMORY USAGE rank:t-42:2026-11-29
```

`ZRANGE ... REV` grabs the top 20 entries. If the UI needs additional filters missing from this structure and filters afterward in Java, you might fetch far too many entries just to yield 20 results. Maintaining a ZSET per filter combination speeds reads at the cost of memory and write synchronization.

### 5.1. Available Metric Sources

| Command / Tool | What Can Be Read? | Limitations |
| --- | --- | --- |
| `SLOWLOG GET 10` | Recent commands exceeding slowlog threshold; server execution duration | Excludes full network I/O; depends on configured threshold; not representative of all traffic |
| `INFO commandstats` | Call counts, cumulative CPU time, and stats per server command type | Aggregated by command type, **not** separated by key or queryName |
| `LATENCY DOCTOR` | Analyzes latency events tracked by Redis | Depends on latency monitor settings and version |
| `LATENCY HISTOGRAM` | Per-command latency distributions in supporting Redis versions | Not guaranteed available on all servers/managed services |
| `MEMORY USAGE key` | Estimates memory consumed by a key | Excludes broader application workload costs |
| `SLOWLOG LEN`, `SLOWLOG GET` | Frequency and samples of slow commands | Not a random sample of all requests |
| Redis Search `FT.PROFILE` (if module/feature enabled) | Profiles Redis Search queries | **Not** a general EXPLAIN for core Redis |

In staging, inspect:

```redis
SLOWLOG GET 10
INFO commandstats
LATENCY DOCTOR
LATENCY HISTOGRAM
```

Sound conclusions compare server stats against client-side latency. If Redis executes `HGET` fast while API p99 stays high, the application may be making 200 sequential calls or hitting pool/network bottlenecks. `MONITOR` adds substantial overhead and exposes command payloads; never run it routinely on busy production systems.

### 5.2. Java with Lettuce: Measuring Full Operation Latency

Assuming a managed `connection`:

```java
import java.util.List;

String key = "rank:t-42:2026-11-29";
long started = System.nanoTime();

List<String> memberIds = connection.sync()
    .zrevrange(key, 0, 19);

long elapsedNanos = System.nanoTime() - started;
long elapsedMicros = elapsedNanos / 1_000L;

// Record histogram by queryName; never tag with arbitrary userId/keys.
recordLatency("redis_top20_by_tenant", elapsedNanos);
```

`recordLatency` is an application metrics helper; the example does not mandate a specific metrics library. The timing reflects caller-observed latency, not just Redis CPU. Under load, collect histograms and p95/p99; never compare an initial cold-cache run against a warmed run.

### 5.3. Easy-to-Make Wrong Redis Assumptions

- “`SCAN` returns all keys in desired order”: `SCAN` is an incremental cursor, **not a business-ordered query**, and can emit duplicates when the keyspace mutates.
- “Redis has no slow queries”: high-complexity commands on huge keys, long Lua scripts, massive sets, or multi-MB replies can block the server.
- “One `MGET` equals hundreds of `GET`s”: transferred payload size and key/cluster slot layout still matter; oversized batches cause spikes.
- “Every JSON field gets indexed automatically”: Redis Hashes/Strings offer no arbitrary query planner; build auxiliary indexes or use dedicated search features.
- “Pipelining makes server commands cheaper”: it primarily cuts network round trips; it does not reduce each command's algorithmic complexity or create transactions.

## 6. Cassandra: Reasoning from Partition Keys, Tracing, and Metrics

Cassandra accesses data by **partition key** and clustering columns in declared order. There is no universal CQL `EXPLAIN` equivalent to RDBMS/MongoDB plans. Evidence comes from schema/routing alignment, **query tracing**, read stats, tombstones, SSTables, node metrics, and driver latency.

### 6.1. Query-Driven Table and What to Verify

Suppose we frequently read a tenant's PAID orders in a month, newest first:

```sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id text,
    status text,
    yyyy_mm text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY (
        (tenant_id, status, yyyy_mm),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
```

Valid single-partition query:

```sql
SELECT order_id, created_at, amount
FROM orders_by_tenant_status_month
WHERE tenant_id = 't-42'
  AND status = 'PAID'
  AND yyyy_mm = '2026-11'
LIMIT 20;
```

Hypothesis to verify: this query targets a single partition and reads in clustering order instead of scanning partitions across the cluster. **However**, if a huge tenant accumulates tens of millions of records in a single month, it becomes a hot/wide partition; `LIMIT 20` does not guarantee low latency across dense SSTables or tombstones.

If an API merges results across three months, that spans **three separate partitions**. The application must define merge sorting and pagination; never assume CQL globally orders across three partitions by `created_at`.

### 6.2. Query Tracing in `cqlsh`

In environments where tracing is permitted:

```sql
TRACING ON;

SELECT order_id, created_at, amount
FROM orders_by_tenant_status_month
WHERE tenant_id = 't-42'
  AND status = 'PAID'
  AND yyyy_mm = '2026-11'
LIMIT 20;

TRACING OFF;
```

Tracing reveals the coordinator, replica requests, internal processing steps, and microsecond timings. Exact output varies by version, configuration, and query path. Tracing **incurs overhead**; enable selectively during investigation, never across all production traffic.

Additional metrics to check:

| Evidence | Investigation Question |
| --- | --- |
| Full partition key bound? | Does it hit a single or tiny set of partitions? |
| Coordinator/replicas and network hops | Are calls crossing datacenters or hitting unintended nodes? |
| Local read latency, read timeouts | Is latency inside nodes or network/client? |
| Tombstones scanned/read | Are heavy deletes/TTLs forcing excessive expired-data scans? |
| SSTables per read, compaction backlog | Must a read consult too many storage files? |
| Partition size and row count | Did an unsuitable partition key create wide/hot partitions? |
| Paging requests | How many pages does the driver fetch per HTTP request? |
| Consistency level | Does `LOCAL_ONE`/`LOCAL_QUORUM` fit consistency contracts and topology? |

`nodetool tablestats` and `nodetool tablehistograms` (where allowed and supported) help evaluate table latency and partition/tombstone distributions; these are operational statistics rather than per-SELECT query plans. Monitor both coordinator and replica metrics instead of checking only one node.

### 6.3. Java Driver 4: Controlling Queries and Investigative Tracing

Assuming a reused `CqlSession` `session` and populated partition fields:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement prepared = session.prepare(
    "SELECT order_id, created_at, amount " +
    "FROM orders_by_tenant_status_month " +
    "WHERE tenant_id = ? AND status = ? AND yyyy_mm = ? " +
    "LIMIT 20"
);

BoundStatement statement = prepared.bind(
    tenantId, status, month
).setPageSize(20);
// Enable tracing selectively only during investigation:
// statement = statement.setTracing(true);

long start = System.nanoTime();
ResultSet result = session.execute(statement);
// Consume only allowed rows; ResultSet can auto-fetch more pages
// if the application iterates all rows or alters query bounds.
var rows = result.all();
long elapsedNanos = System.nanoTime() - start;

recordLatency("cassandra_recent_paid_orders", elapsedNanos);
```

`recordLatency` is an application helper. With `LIMIT 20` and page size 20, this bounds the query result. On larger queries, `ResultSet.all()` can pull **many pages**; never use it carelessly in unbounded pagination APIs. To inspect trace IDs or request metadata, use `ExecutionInfo`/tracing APIs for your driver version, ensuring you read the exact page under analysis.

### 6.4. Why You Need Data Remodeling Instead of “Adding an Index”

Cassandra does not permit arbitrary `WHERE` and `ORDER BY` combinations like a document database. If queries repeatedly filter by `amount` on a table partitioned by `tenant_id` and clustered by time, adding `ALLOW FILTERING` bypasses checks with unpredictable cost. Consider query-driven tables, repartitioning, version-supported indexing, or a dedicated search store.

Also evaluate **multi-table write sync cost**, updates/TTLs, and consistency drift across tables under various failure conditions. A table serving reads fast while creating hot partitions or massive write amplification is still an incomplete design.

## 7. Neo4j: `EXPLAIN` and `PROFILE` for Graph Queries

Neo4j offers two useful Cypher diagnostic prefixes:

- `EXPLAIN`: Returns the **estimated plan**, normally without executing the query to fetch data.
- `PROFILE`: **Executes** the query and reports per-operator metrics—rows, DB hits, memory/page cache where supported—exposing actual bottlenecks.

Example customer order list:

```cypher
EXPLAIN
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

Once verified **read-only** and safe to run in a test environment:

```cypher
PROFILE
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

**Never run `PROFILE` carelessly on write statements in production**: PROFILE executes the query and mutates state. The example above is read-only for illustration.

### 7.1. Operators to Inspect

| Signal | What to Investigate |
| --- | --- |
| `NodeByLabelScan` | Scans nodes with a label; fine for tiny labels, costly at scale |
| `NodeIndexSeek` / index scan | Index-backed entry; inspect predicate selectivity and downstream rows |
| `Expand` / relationship traversal | Does node degree multiply intermediate row counts? |
| `Filter` | Are too many candidates produced only to be discarded? |
| `Sort` / `Top` | Must many rows be sorted before taking `LIMIT`? |
| `Aggregation` / `Distinct` | Are huge paths being grouped or deduplicated? |
| `Rows` | How many actual rows pass between operators? |
| `DB Hits` | Storage access work per operator; distinct from network call count |
| `Page Cache Hits/Misses` | How much cache helps; inspect warm vs. cold behavior |
| `Estimated Rows` vs. `Rows` | Large divergence points to stale stats/cardinality skew |

Example: an index on `:User(id)` locates a user immediately, yet that user has one million `PLACED` relationships. The plan starts with a fast index seek, then **expands one million edges**, filters status, and sorts to take 20 orders. The starting index worked, yet the overall query stayed slow. You may need a new access path, direct property querying, read-oriented modeling, or workload isolation for high-fan-out tenants.

### 7.2. Java Neo4j Driver: Inspecting Profiles

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;
import java.util.Map;

String cypher = """
    PROFILE
    MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
    WHERE o.status = $status
    RETURN o.id AS id, o.createdAt AS createdAt
    ORDER BY o.createdAt DESC, o.id DESC
    LIMIT 20
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    ResultSummary summary = neoSession.executeRead(tx ->
        tx.run(cypher, Map.of(
            "userId", userId,
            "status", "PAID"
        )).consume()
    );

    // Use strictly for diagnostics in permitted environments.
    var root = summary.profile();
    String rootOperator = root.operatorType();
    recordPlanOperator("neo4j_recent_orders", rootOperator);
}
```

`neo4jDriver` is reused. `recordPlanOperator` is a custom helper; in real analysis, traverse the operator tree children and inspect `Rows`, `DB Hits`, and sanitized parameters. Never log raw profiles containing business PII without log protection policies.

**Do not conclude “having an index” is enough:** Neo4j's planner may skip an index due to query shape, cardinality, or relationships. `EXPLAIN` and `PROFILE` reveal the actual route. An index on `Order(status, createdAt)` only helps if the plan enters via that lookup; traversing from `User` can still incur heavy edge expansion.

## 8. One Assumption, Four Different Kinds of Evidence

Consider the query “fetch the 20 newest items by tenant and condition”:

| Store | Query / Read Structure | Evidence to Inspect | Common Mistake |
| --- | --- | --- | --- |
| **MongoDB** | `find + filter + sort + limit`, compound index | `explain`: plan, keys/docs examined, sort, shard targeting | Seeing `IXSCAN` and ignoring examined volume |
| **Redis** | ZSET/Hash/secondary index per tenant | Slowlog, commandstats, key cardinality, client latency, round trips | Assuming fast single commands imply a fast API |
| **Cassandra** | Partition key + clustering order + paging | Tracing, node/driver metrics, tombstones/SSTables, partition size | Trusting `LIMIT 20` to mean only 20 cells read |
| **Neo4j** | Relationship `MATCH`, filter, `ORDER BY`, `LIMIT` | `EXPLAIN`/`PROFILE`, Rows, DB Hits, Expand, Top/Sort | Initial index seek hiding massive graph expansion |

### Counterexample Reasoning

Suppose an **illustrative** test reports:

| Observation Point | Observed Result | Likely Cause to Investigate |
| --- | --- | --- |
| MongoDB: returned 20, read 450,000 docs | Overly broad scan | Compound index/filter/order mismatch |
| Redis: server `ZRANGE` under 1 ms, API 110 ms | Network/pipelining or client | N+1 round trips fetching details after ZSET |
| Cassandra: coordinator reads many tombstones | TTL/deletes and compaction | Oversized partition or dense expired rows |
| Neo4j: `NodeIndexSeek` yields 1 user, `Expand` hits 800,000 rows | Cardinality explosion | Query shape and fan-out edges, not the ID index |

These are logical exercises for interpreting metrics, **not executed benchmarks**. Real evaluations must record test conditions, versions, topology, and metric sources.

## 9. Instrumenting Java to Connect Server Evidence with Application Behavior

Query plans do not directly reveal HTTP SLAs. Java applications should time the same `queryName` across drivers while distinguishing each store:

```java
static <T> T observeQuery(
        String store,
        String queryName,
        java.util.function.Supplier<T> operation
) {
    long started = System.nanoTime();
    try {
        return operation.get();
    } finally {
        long elapsedNanos = System.nanoTime() - started;
        recordLatency(store, queryName, elapsedNanos);
    }
}

// Example:
// List<Document> orders = observeQuery(
//     "mongodb", "recent_paid_orders",
//     () -> collection.find(filter).sort(sort).limit(20)
//                     .into(new ArrayList<>())
// );
```

`recordLatency` is a custom helper or replaced with Micrometer/OpenTelemetry. In reactive/asynchronous Java, measure from request start until full response/page completion—**do not stop the clock right after constructing a publisher/future**.

Useful metrics:

- `queryName`, `store`, read/write type, error kind, p50/p95/p99, timeouts, and retry counts.
- Connection acquisition wait, active/idle pool counts, server selection time, round trips, bytes returned, and page fetches.
- Normalized query shape—never user IDs, accounts, phone numbers, or sensitive filter literals.
- Consistency/read preference and routing (primary/replica/datacenter) when relevant to assumptions.
- Cache hit/miss, request concurrency, command executions per HTTP request.

Avoid tagging metrics with `tenantId`, `userId`, Redis keys, or arbitrary parameters due to **cardinality explosion** and data leakage risks. Pair with trace IDs and safe logging when deep diagnostics are needed.

## 10. A Repeatable Slow-Query Investigation Process

Follow this sequence for evidence-backed conclusions:

1. **Lock down correct results:** confirm exact filters, sort, tenant isolation, page bounds, and consistency level. An optimization dropping valid records is a failure.
2. **Record query shape:** query/CQL/Cypher/Redis commands, parameter types, projected fields, page size, indexes/schemas, driver/server versions.
3. **Prepare representative data:** small and giant tenants, hot keys, skewed item counts, common and rare filter values, legacy/deleted records.
4. **Collect baseline evidence:** MongoDB explain, Redis command/latency metrics, Cassandra tracing, Neo4j PROFILE. Bound overhead-heavy diagnostics carefully.
5. **Audit access path:** index vs. scan? Few or many candidates? Where does sorting happen? How many partitions/shards/replicas? Graph expansion, tombstones, or N+1 calls?
6. **Propose one hypothesis-driven change:** e.g., add a compound index, adjust clustering keys/buckets, change ranking structures, start from a more selective node, or tighten projection.
7. **Re-measure under identical data/load:** compare p50/p95/p99, throughput, index size, CPU/RAM, write latency, compaction, and error rate; run multiple samples if variance is high.
8. **Test concurrency and failures:** concurrent reads/writes, failovers, cold caches, timeouts, replica shifts, or network partitions; note test-environment limits.
9. **Run correctness regressions:** sorting, filtering, pagination, duplicates/missing items, permissions, consistency, transaction bounds, and idempotency.
10. **Document verdict and evidence:** which observations confirmed the hypothesis, which assumptions remain untested, and rollback criteria if production p99 degrades.

### Evaluation Report Template

```text
queryName: recent_paid_orders
date / version / driver / topology:
dataset: row_count, tenant_skew, key_distribution
query_shape / selected_fields:
consistency / readPreference:
index_or_data_model_before:
evidence_before: plan, scan, sort, partition, dbHits, timings
hypothesis_of_change:
change_applied:
evidence_after: same workload + concurrency
latency: p50 / p95 / p99 / timeout_rate
write_cost: throughput / CPU / memory / disk / index_size
correctness: filter / sort / pagination / tenant isolation
decision: accept / reject / need_more_evidence
```

Compare “before” and “after” only when all other variables match. A warm-cache post-change run compared against a cold-cache baseline is weak evidence.

## 11. When to Change Indexes, Queries, or Data Models?

| Evidence | Plausible Change | What Else to Verify |
| --- | --- | --- |
| MongoDB broad scan from equality + sort mismatch | Compound index matching query shape | Write overhead, index size, plan selection for other filters |
| MongoDB picks poor index for some tenants | Inspect stats, plan shape, index design, query variants | Avoid global hints under heavy parameter skew |
| Redis many sequential `GET`s after `ZRANGE` | Pipelining/batching or embedding fitting summary | Payload size, cache consistency, cluster slots |
| Redis huge key/ZSET | Bucket keys, maintain query-tailored structures | Merge ordering accuracy, memory/maintenance |
| Cassandra reads many partitions for one list | Query-driven table, partitioning/bucketing | Hot partitions, write amplification, cross-table consistency |
| Cassandra dense tombstones | Review TTL/delete patterns, compaction, schema | Business retention, replica repair, delete bounds |
| Neo4j large `Expand` before filtering | Change starting point, remodel edges/indexes, filter early | Accurate cardinality and graph semantics |
| Neo4j huge sort/aggregate | Shrink candidate set, paginate, redesign index/query | Preserves total order and exact results? |
| Any store: fast server, slow client | Cut round trips, tune pools/network/serialization | Measure connection wait, bytes, retries separately |

Adding indexes is never free: they consume disk/RAM, slow writes, require build/rebuild time, and alter replication/compaction work. Sometimes **adjusting the API contract or storage model** beats chasing every filter combination with new indexes.

## 12. Analytical Pitfalls to Avoid

1. **Concluding from index names alone**: an index existing does not mean a query uses it or scans few entries.
2. **Assuming `LIMIT 20` is enough**: the server can still scan and sort massive datasets before taking 20.
3. **Generalizing one plan across all parameters**: tenant skew, status/time distributions, and rare values change performance.
4. **Equating server plan with SLO**: plans exclude client, network, pool, and retry delays.
5. **Treating Redis `SCAN` as a filter/index**: it provides no business sort/filter guarantees and still scales with keyspace.
6. **Assuming Cassandra provides global `ORDER BY`**: clustering order holds per partition; cross-partition queries require merging.
7. **Using `ALLOW FILTERING` as a performance fix**: it lets queries execute via broad scans.
8. **Optimizing only Cypher's first hop**: a fast index seek does not prevent massive downstream traversals/sorts/aggregations.
9. **Ignoring index update costs**: reads speed up while write p99, index size, and compaction worsen.
10. **Running heavy tracing/profiling unbounded in production**: inflates load and distorts measurements; bound sampling and environments.
11. **Comparing warm caches to cold caches**: uncontrolled variable changes invalidate conclusions.
12. **Optimizing by dropping authorization/consistency predicates**: faster yet breaks contracts—not a valid optimization.

## 13. Hands-On Exercise

**Context:** A Java service has three endpoints:

- `/orders/recent` fetches a tenant's 20 newest PAID orders from MongoDB.
- `/rank/top` returns today's top 20 ranked members from a Redis ZSET.
- `/feed/events` returns the 20 newest events from Cassandra by account/bucket, alongside a Neo4j query finding a user's 20 recent relationships.

Below are **illustrative metrics for the exercise**:

| Workload | Evidence | What You Need to Analyze |
| --- | --- | --- |
| MongoDB | `nReturned=20`, `docsExamined=600000`, includes sort operator | Propose compound index and query predicates to cut scanning |
| Redis | Server `ZRANGE` fast, yet API runs 80 sequential `HGET`s, high p99 | Propose reducing round trips; state impact of storing summaries in ZSET/cache |
| Cassandra | 1-month query fast, 12-month query slow; tombstones rising from TTL | Sketch multi-bucket cursor/merge and tombstone investigation |
| Neo4j | Index seek finds 1 User, `Expand` hits 1.2M rows, finally `LIMIT 20` | Identify fan-out root cause and propose alternate query/data model |

**Deliverables:**

1. Write an initial hypothesis for each query with falsification criteria.
2. Name the diagnostic command/tool and **exact output fields to inspect**, not just the tool name.
3. Separate plan/tracing timings from end-user observed latency.
4. Propose one change per workload plus a test verifying the change **preserves filtering, sorting, pagination, and access control**.
5. Design an experiment covering small/large tenants, at least two concurrency levels, cold/warm caches, and p95/p99 measurements.
6. Document secondary costs for each solution: write-time index overhead, Redis memory/invalidation, Cassandra multi-table sync, Neo4j relationship remodeling.
7. State when conclusions cannot be drawn due to missing parameters such as topology, data distribution, or consistency level.

**Hint:** Do not propose “add indexes everywhere” as a blanket answer. Redis points mainly to application round trips, Cassandra to partitions/TTLs/tombstones, and Neo4j to graph traversals; each engine demands its own evidence.

## 14. Checklist Before Accepting a Query Optimization

- [ ] Hypothesis is phrased with measurable criteria, not just “the query will be fast”.
- [ ] Query shape, filters, sort, projection, page size, and representative parameters are recorded.
- [ ] Store-appropriate tools were read: MongoDB explain, Redis command/latency metrics, Cassandra tracing, Neo4j EXPLAIN/PROFILE.
- [ ] Estimated plans, runtime execution metrics, and Java client latency are tracked separately.
- [ ] Scans, examined/returned counts, sorts, fan-out, DB hits, tombstones, and round trips are checked per engine.
- [ ] Tested small/large tenants, hot keys, varied time windows/partitions, warm/cold caches, and deep pages.
- [ ] Measured p95/p99 and errors/timeouts under realistic concurrency rather than a single run.
- [ ] Index, query, or data model decisions account for write cost, memory/storage, and operations.
- [ ] Overhead-heavy `EXPLAIN`/`PROFILE`/tracing executed safely; never run blindly on write queries.
- [ ] Tenant isolation, consistency, pagination order, and business correctness remain intact.
- [ ] Before/after report records versions, topology, configuration, and verifiable evidence.

**Completion criterion:** Engineers never stop at knowing a query *has an index*; they **prove the actual read path**, **measure how much data the system processed to answer**, **measure Java latency under load**, and **state the costs and limits of the improvement**. Only when results are correct and metrics meet SLOs is an optimization hypothesis considered verified.
