# Using Full Scans Instead of Properly Modeled and Indexed Queries

## 1. Nature of the Common Pitfall

An API only needs to return 20 records, yet on every call it reads millions of objects and then filters, sorts, and slices the list in Java. That works fine on test datasets of a few hundred records, but slows down with scale while burning CPU, network, and memory. Under concurrent users, one wasteful read query contends for resources with every other request.

This is a classic pitfall in the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module for accessing NoSQL from Java. Across document, key-value, wide-column, and graph models (MongoDB, Redis, Cassandra, Neo4j), query design depends on **data modeling, access keys, indexes, and engine traversal capabilities**. The same business requirement can demand different read structures per engine.

Suppose an ordering app exposes:

```http
GET /tenants/t17/orders?status=PAID&from=2026-11-01&limit=20
```

The API must fetch the **20 most recent paid orders**, strictly within tenant `t17`, from November 1, 2026 onward. The dataset holds tens of millions of orders and grows daily. A common broken implementation is:

```text
Read all orders
  → transfer data over network to Java
  → filter by tenant and status
  → filter by time
  → sort descending
  → take the first 20 items
```

The bug lies in **how much data must be examined before finding the result**, not whether the query contains `LIMIT 20`.

After this lesson, you will be able to:

1. Distinguish *full scans*, bounded range scans, index scans, and direct key lookups.
2. Spot misplaced filtering/sorting, poor partition key choices, and graph queries lacking selective starting points.
3. Design proper access paths for MongoDB, Redis, Cassandra, and Neo4j with SQL/CQL/Cypher, Redis commands, and Java examples.
4. Measure **read amplification**, API latency, examined item counts, and cluster load to prove improvements.
5. Recognize when full scans are intentional and how to bound resources when scanning cannot be avoided.

## 2. Recognizing Costly Scan Patterns

| Access Pattern | What Is Read? | When Is It Typically Appropriate? |
|---|---|---|
| Direct key lookup | One or a few objects identified by key/partition key | ID lookups, profiles, session state |
| Bounded range scan | Records within one partition or index range matching filter/sort | Paginated lists, timelines, per-tenant history |
| Broad index scan | Many index keys examined before filtering or fetching documents | Low-selectivity predicates or mismatched index field order |
| Full table/collection/keyspace/graph scan | Most or all of the dataset | Controlled offline analytics; usually unsuitable for online APIs |
| Application-side scan | Java loads many records from DB then filters/sorts | Usually a sign to push predicates into DB and fix access path |

**Distinguish “scan” from “pitfall”:** every engine must scan *some* items to return results. A MongoDB `IXSCAN` traversing only the matching key range is normal; Redis `SCAN` is also valid for background maintenance. The mistake is an **unbounded scan on an online latency-sensitive path**, or forcing each request to repeat whole-dataset work.

### Cost and Read Amplification

To see the impact, let:

- `N`: number of records/keys/nodes potentially examined;
- `k`: number of records actually returned;
- `C`: concurrent requests;
- `B`: average payload size transferred over the network.

If all `N` records are fetched to Java to filter and take `k` items, network transfer scales like `N × B` **per request**, whereas the final answer only needs `k × B`. For instance, `N = 5,000,000`, `k = 20`, and `B = 1 KB` transfers gigabytes instead of tens of kilobytes. This is only a qualitative model, not a latency predictor: caching, compression, projections, data distribution, and driver behavior all affect actual numbers.

A useful indicator is:

```text
read_amplification ≈ items/keys examined ÷ max(1, items returned)
```

In MongoDB, `totalKeysExamined` and `totalDocsExamined` from `explain("executionStats")` reveal amplification, though they do not always equal unique records touched. In Cassandra, Redis, and Neo4j, use each system's equivalent statistics. No single ratio is universally “good”; compare against your latency targets and actual query mix.

### Five Frequently Overlooked Causes

1. **Small result count does not mean small read volume:** `LIMIT 20` applies after the DB has already found, filtered, and sorted a huge set.
2. **Having an index does not mean it is used properly:** compound index field order, operators, data types, or selectivity can push the planner onto another path.
3. **Deep offset pagination:** `skip(200000)` or `OFFSET 200000` can still walk through huge numbers of prior items before reaching the target page.
4. **Loading then filtering in Java:** `findAll()` or streaming every node, key, or partition through a Java Stream spikes I/O and heap even in three lines of code.
5. **Data model mismatched to queries:** especially in Cassandra, picking a partition key around a “clean entity” instead of access patterns forces the coordinator to hit many partitions.

## 3. Step One: Specify the Query Before Choosing Indexes

Before adding any index, capture the read need in a **query specification**:

| Question to Answer | Example for Order API |
|---|---|
| Who is authorized to read? | Only the tenant from the authenticated principal |
| Filter fields? | `tenantId`, `status`, `createdAt` |
| Sorting and limit? | Newest first, max 20 orders |
| Access entry point? | One tenant and one status |
| Selectivity / data scale? | 10,000–2,000,000 orders per tenant, skewed status distribution |
| Pagination method? | Keyset cursor on `createdAt` and `orderId` |
| Freshness requirement? | Newly paid orders must appear per service contract |
| Latency and throughput targets? | E.g., p95 under 150 ms at 300 RPS |

In MongoDB, you can build a **compound index** matching filter predicates and sort order. In pure key-value Redis, design **direct access keys or auxiliary Sorted Sets**; if Redis Search is available, use search indexes. In Cassandra, design **partition key + clustering keys** or a dedicated query table. In Neo4j, identify a **selective anchor node** and relationship expansion strategy.

Diagnostic flow:

```mermaid
flowchart TD
    A["API needs a small result set"] --> B{"Exact key or partition key available?"}
    B -- "Yes" --> C["Read by key / partition and bounded range"]
    B -- "No" --> D{"Does engine have index matching filters/sort?"}
    D -- "Yes" --> E["Use index, inspect plan and read volume"]
    D -- "No" --> F["Design index / read model / auxiliary keys"]
    C --> G["Measure real results, latency, and write cost"]
    E --> G
    F --> H["Backfill, maintain sync, and roll out incrementally"]
    H --> G
    G --> I{"Meets correctness and SLOs?"}
    I -- "Yes" --> J["Promote to production and monitor"]
    I -- "No" --> A
```

There is no “universal index”: every index costs disk/memory and adds update overhead on writes. The goal is **the most efficient access path for actual queries**, balancing write cost and data-model changes.

## 4. MongoDB: Avoid COLLSCAN and Broad Reads Filtered in Java

### 4.1. Counterexample

Collection `orders` has `tenantId`, `status`, `createdAt`, `orderId`. A broad scan:

```javascript
// Unsuitable for online requests on large collections.
const all = db.orders.find({}).toArray();
const page = all
  .filter(o => o.tenantId === "t17" && o.status === "PAID")
  .sort((a, b) => b.createdAt - a.createdAt)
  .slice(0, 20);
```

Even pushing filters to the DB without an index can still scan the entire collection:

```javascript
db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
  .explain("executionStats");
```

Inspect `winningPlan` for `COLLSCAN`, `IXSCAN`, `FETCH`, and `SORT` stages; check `nReturned`, `totalDocsExamined`, `totalKeysExamined`, and `executionTimeMillis`. Explain structure can vary across engines/versions. If millions of documents are examined to return 20, fix the access path.

### 4.2. Compound Index Matching Filters and Sort

For equality predicates on tenant/status plus time-ordered sorting, a strong candidate is:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_created_id" }
);

db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
  .explain("executionStats");
```

Equality fields come first, followed by time/sort fields. This applies the **Equality – Sort – Range (ESR)** heuristic to *propose* an index, which must then be verified via `explain` on realistic data. When `createdAt` acts as both range and sort, the optimizer can leverage the index for both depending on query shape. Adding `_id` provides deterministic tie-breaking for identical timestamps.

Never assume a single-field index on `status` suffices: `PAID` may match the majority of orders, forcing a huge index scan. Equally, indexing every single field independently without considering predicate/sort combinations bloats writes and storage without helping queries.

### 4.3. Pushing Filters, Sort, and Limit to MongoDB From Java

Example using the MongoDB synchronous Java driver, where `orders` comes from the repository layer:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

public final class OrderReader {
    public List<Document> latestPaid(
            MongoCollection<Document> orders,
            String tenantId,
            Instant fromInclusive) {
        Bson predicate = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("status", "PAID"),
            Filters.gte("createdAt", Date.from(fromInclusive))
        );

        return orders.find(predicate)
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(20)
            .into(new ArrayList<>());
    }
}
```

The application receives at most 20 documents; that **alone does not guarantee** the database examined only a few documents, so still verify with `explain`. In multi-tenant systems, `tenantId` must come from trusted authorization context, never blindly from a client query string.

### 4.4. Deep Pagination: Prefer Keyset/Cursor When Suitable

`skip(200000).limit(20)` can still walk past hundreds of thousands of index entries. For sequential paging, pass the last seen pagination key:

```javascript
// Cursor taken from the last item of the previous page: createdAt and _id.
db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") },
  $or: [
    { createdAt: { $lt: lastCreatedAt } },
    { createdAt: lastCreatedAt, _id: { $lt: lastId } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

This illustrates descending keyset pagination handling duplicate timestamps. Cursors should be validated/signed safely, carry query constraints, and handle inserts/deletes between pages. Because `$or` plans can vary by optimizer, always measure the execution plan rather than assuming keyset removes all cost automatically.

### 4.5. Cases Indexes Do Not Solve Immediately

- Unanchored `$regex` queries without prefixes rarely leverage B-tree indexes well; consider dedicated full-text indexes/engines.
- Negation operators or low-selectivity predicates can degrade an index scan into a near-full scan.
- `$lookup`, aggregations, and computed-field sorts may require pipeline tuning or precomputed read models.
- When only a few fields are displayed, use projections rather than fetching full documents unnecessarily.
- On tiny collections or queries matching most documents, the planner choosing `COLLSCAN` can actually be optimal.

## 5. Redis: SCAN Is a Key-Iteration Tool, Not a Per-Request List Query

### 5.1. Distinguishing KEYS, SCAN, and Key-Driven Access

Redis is primarily accessed by direct key: `GET`, `MGET`, `HGET`, `HGETALL`, etc. Key design is an integral part of your data model.

Counterexample: an API finding 20 tenant orders via:

```text
KEYS order:*
# Or looping SCAN 0 MATCH order:* until cursor = 0,
# then HGETALL per key, filtering status and sorting in Java.
```

`KEYS` traverses the entire keyspace in one blocking command and can stall Redis on large keyspaces. `SCAN` iterates incrementally with lighter individual calls, yet **a complete traversal still has O(N) overall complexity** over the keyspace. `MATCH` only filters returned results rather than turning `SCAN` into a secondary index; `COUNT` is a work hint, not a guaranteed item count per call. Under concurrent mutations, a `SCAN` pass can yield duplicates or miss snapshot consistency.

Therefore, never use `KEYS` or full-keyspace `SCAN` loops inside online APIs needing filtered, reliably paginated lists. `SCAN` remains useful for background maintenance, audits, migrations, and backfills with checkpoints, rate limits, and idempotent handling.

### 5.2. Auxiliary Indexes With Sorted Sets

For retrieving latest orders by tenant/status, maintain:

```text
HSET order:{t17}:1001 tenantId t17 status PAID createdAt 1793577600
ZADD orders:{t17}:PAID:by_created 1793577600 order:{t17}:1001

# Return 20 order keys in descending time order.
ZRANGE orders:{t17}:PAID:by_created +inf -inf BYSCORE REV LIMIT 0 20
```

The sorted set stores `score = epoch seconds/milliseconds` and `member = order key`. The API fetches at most 20 members, then uses a pipeline/batch to load details. Sharing the `{t17}` hash tag places these keys in the same Redis Cluster hash slot, helpful for single-slot multi-key scripts/transactions. Verify key conventions and cluster semantics before using scripts or transactions.

When an order moves from `PENDING` to `PAID` or is cancelled/deleted, the write path must update both the Hash **and** the corresponding Sorted Sets. Without consistent updates, auxiliary indexes drift—retaining deleted keys or missing new orders. Design same-slot updates, event flows, reconciliation, TTLs, and backfills per consistency needs. Never trade a full scan for wrong query results.

For highly dynamic multi-attribute filters (tenant + status + amount + keywords), maintaining a Sorted Set per combination becomes prohibitive. Consider **Redis Search / Query Engine**, another read model, or a more suitable query store.

### 5.3. When Redis Search Is Available

Example on Hash keys prefixed with `order:` when Search indexing is supported in your deployment:

```text
FT.CREATE idx:orders ON HASH PREFIX 1 order: SCHEMA tenantId TAG status TAG createdAt NUMERIC SORTABLE

FT.SEARCH idx:orders "@tenantId:{t17} @status:{PAID} @createdAt:[1793491200 +inf]" SORTBY createdAt DESC LIMIT 0 20
```

Fields must match exact types and time units; `TAG` handles categorical matches, `NUMERIC` handles range filters, and `SORTABLE` enables sorting. Large result sets or complex sorts still consume CPU/memory, so verify with `FT.PROFILE`, `FT.INFO`, and latency metrics.

Redis Search is a capability of Redis deployments/versions with the Query Engine; **plain key-value Redis does not have `FT.SEARCH` built in**. Building indexes over existing data requires monitoring backfill progress, memory overhead, and live key updates during indexing.

## 6. Cassandra: Table Models Must Start From Queries

### 6.1. Why ALLOW FILTERING Is Often a Sign to Rethink the Model

Cassandra distributes data by **partition key**. When a query names the exact partition, the coordinator routes directly to relevant replicas. Trying to filter on non-key columns without an appropriate index or read model can force scanning many partitions.

Naive schema example:

```sql
CREATE TABLE shop.orders (
    order_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    created_at timestamp,
    amount decimal
);

-- Queries like this are typically disallowed or require wide scans.
SELECT order_id, created_at, amount
FROM shop.orders
WHERE tenant_id = 't17' AND status = 'PAID'
ALLOW FILTERING;
```

`ALLOW FILTERING` lets Cassandra run queries that risk scanning/filtering massive amounts of data; it **does not create a fast access path**. On large tables, latency becomes unpredictable. Never “fix” a modeling error by appending `ALLOW FILTERING` alongside `LIMIT 20`, because capping returned rows does not bound how much data gets scanned.

The real fix is usually **access-pattern-driven table modeling**, not merely tacking on an index.

### 6.2. Query-Specific Read Model by Tenant, Status, and Month

To serve latest paid orders per tenant, create a dedicated read table:

```sql
CREATE TABLE shop.orders_by_tenant_status_month (
    tenant_id text,
    status text,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY ((tenant_id, status, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, created_at, amount
FROM shop.orders_by_tenant_status_month
WHERE tenant_id = 't17'
  AND status = 'PAID'
  AND bucket_month = '2026-11'
  AND created_at >= '2026-11-01T00:00:00Z'
LIMIT 20;
```

The tuple `(tenant_id, status, bucket_month)` forms the partition key; `created_at` and `order_id` are clustering columns enabling time-ordered reads inside the partition. Across multiple months, Java queries relevant buckets sequentially or merges bounded results, accounting for sparse current-month data. Size buckets to write volume/partition size: huge tenants may need daily buckets while small ones use monthly buckets.

This read model does not sync automatically with `orders`. The write path must maintain it across creation, status transitions, deletes/expirations, retries, and timestamp updates. Status changes may require deleting from the old status partition and inserting into the new one; design consistency and reconciliation jobs accordingly. **Never assume cross-partition writes behave like RDBMS atomic transactions.**

### 6.3. When to Consider SAI

Starting with Apache Cassandra 5.0, **Storage-Attached Indexing (SAI)** supports filtering on non-primary-key columns and can reduce table proliferation for dynamic search filters. Still, SAI remains a distributed indexing and filtering mechanism; it does not replace partition/clustering key design for tightly bounded, ordered, low-latency queries.

Distinguish clearly:

| Need | What to Try First |
|---|---|
| Exact lookup by `order_id` | Table partitioned by `order_id` |
| Latest 20 orders by tenant/status | Query table with partition + clustering keys as shown above |
| Flexible multi-attribute filtering without complex sorting | Evaluate SAI on supported versions under realistic load |
| System-wide daily/quarterly aggregations | Event streams, summary tables, or analytics pipelines |

In Cassandra, avoid oversized partitions, a single hot partition shared by all tenants, and unbounded `IN` queries spanning many partitions. Evaluate using tracing, driver latency, tombstone warnings, partitions/SSTables read, coordinator load, and per-tenant data sizes. A fast query on a tiny single partition proves little about production behavior.

## 7. Neo4j: Avoid Whole-Graph Scans and Unbounded Relationship Expansions

### 7.1. Starting Points Matter More Than RETURN Row Counts

Cypher expresses graph patterns concisely, yet a pattern without a selective starting point can degrade into `AllNodesScan`, `NodeByLabelScan`, or expanding across enormous numbers of relationships.

Example:

```cypher
// Risks scanning many Order nodes without a selective index/anchor.
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

For large `Order` populations, consider a range index:

```cypher
CREATE RANGE INDEX order_tenant_status_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);

SHOW INDEXES YIELD name, state
WHERE name = 'order_tenant_status_created'
RETURN name, state;

PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Wait until the index reaches `ONLINE`, then examine the query plan: `NodeIndexSeek`/`NodeIndexScan`, `NodeByLabelScan`, `Rows`, `DB Hits`, sorting, and `Expand` steps. The planner is not forced to pick the new index: on tiny datasets a label scan may be cheaper, or with multiple predicates another index may win.

**Note:** `PROFILE` actually executes the query (including writes if run on a write query). The read query above does not mutate data, yet profiling adds measurement overhead—run it deliberately.

### 7.2. Neo4j Is More Than Property Indexes

Consider finding orders for a customer:

```cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

An index on `Customer(id)` locates the starting node quickly, yet if a customer has millions of `PLACED` edges, the query still expands all relationships before sorting. Evaluate per-node degree, status filtering, edge direction, relationship types, time-bucketed relationships, and traversal order. Sometimes starting at `Order` via a stronger index and traversing inward works better; other times bucketed relationships or read models fit best.

Avoid overly broad patterns like `MATCH (n)` or unbounded variable-length paths in online APIs. Use explicit labels/types, parameterized predicates, and business-bounded path lengths. Not every graph traversal can be rescued by adding a property index.

## 8. Cross-Technology Remediation Summary

| Platform | Signs of Wasteful Scanning | Typically Effective Fix | Verification Tools |
|---|---|---|---|
| MongoDB | `COLLSCAN`, high `DocsExamined`, large sorts, broad fetches | Compound/partial indexes, DB-side filter + projection, keyset paging | `explain("executionStats")`, profiler, API metrics |
| Redis | `KEYS` / full-keyspace `SCAN` per request | Direct keys, auxiliary Sets/Sorted Sets, Redis Search if available | `SLOWLOG`, latency metrics, `FT.PROFILE` |
| Apache Cassandra | `ALLOW FILTERING`, many partitions hit, tombstone/read amplification | Query-driven partition + clustering keys, read models, SAI where fitting | Tracing, driver metrics, `nodetool`/JMX per deployment |
| Neo4j | Large `AllNodesScan`/`NodeByLabelScan`, wide `Expand`, high DB hits | Neo4j indexes, selective anchors, bounded traversals, pattern redesign | `EXPLAIN`, `PROFILE`, metrics |

**Common thread:** measure read paths on representative datasets from the Java API—never trust “the query has an index” or “the response returns few rows” on faith.

## 9. Java Design: Keep Queries From Turning Into In-Memory Processing

### Common Counterexample

```java
// Not recommended: assumes the repository loads everything on every request.
List<Order> all = repository.findAll();
return all.stream()
    .filter(o -> tenantId.equals(o.tenantId()))
    .filter(o -> "PAID".equals(o.status()))
    .filter(o -> !o.createdAt().isBefore(from))
    .sorted(Comparator.comparing(Order::createdAt).reversed())
    .limit(20)
    .toList();
```

Logical output might match on a static snapshot, yet the app paid to fetch, deserialize, allocate on heap, filter, and sort the entire set. Java `Stream` does not push filters to the database. Even if the driver streams/lazy-loads results, a full scan still burns request latency, network bandwidth, and read I/O.

### A Query-Intent Repository Interface

```java
public interface OrderReader {
    // tenantId comes from trusted authorization context, never unchecked client input.
    Page<OrderSummary> findPaidOrders(
        String tenantId,
        Instant from,
        String pageCursor,
        int pageSize
    );
}
```

In each DB adapter:

- **MongoDB:** filter/sort/limit server-side via the driver, backed by a compound index matching the access pattern.
- **Redis:** query `ZRANGE`/`FT.SEARCH` conditionally, then batch-fetch details only for matching IDs.
- **Cassandra:** prepared statements specifying exact partition keys, tuned page sizes, and bounded buckets/partitions per request.
- **Neo4j:** parameterized Cypher with selective anchors/labels/types and verified plans; never return all nodes to pick 20 in Java.

At the API edge, cap `pageSize` (e.g., 1–100), set query timeouts, size pools properly, prevent N+1 sub-queries, and log query categories/tenant tiers instead of sensitive fields. **Timeouts, caches, and extra threads only hide or soften symptoms; they never fix a broken access path.**

## 10. Proving Improvement: Measure Both Correctness and System Load

A fix only passes when identical business conditions yield accurate results, read far less data, and hold SLOs at scale.

| Metric / Check | Before Fix | Desired After Fix |
|---|---|---|
| Results by tenant/status/time | Filtered in Java | Identical IDs and ordering, zero cross-tenant leakage |
| Records/keys/nodes/partitions examined | Scales with whole dataset | Scales with selected slice, bounded by access path |
| API p50/p95/p99 latency | Climbs with data size or concurrency | Within SLO on representative data and load |
| Network, heap, Java GC | Transfers surplus objects | Transfers only needed DTO fields and row count |
| DB read/write impact | High I/O and CPU contention | Reads drop sharply while accounting for index maintenance cost |
| Read-model consistency | None or ad-hoc source filtering | Defined sync maintenance and reconciliation |

A sample benchmark plan:

1. Seed at least three tenant profiles: tiny, medium, and unusually large; keep status/time distributions realistic.
2. Capture a baseline on sufficiently large data, covering warm and cold caches under representative concurrency.
3. Record query plans, read volumes, latencies, errors, CPU/IOPS, network, and GC for each query variant.
4. Build indexes/read models via a separate migration rollout; wait for backfill readiness and verify result parity.
5. Canary roll out, comparing latency percentiles and resource utilization—including **write latency** after adding indexes.
6. Test newly written records, status transitions, deletes, pagination boundaries, time ranges, tied timestamps, and retries.

Watch out for confounding variables: comparing latencies between tenants of vastly different sizes, testing only tiny datasets, or trusting a single `explain` call instead of end-to-end API p95 can all mislead. Caching can make a full scan look temporarily fast without guaranteeing stability as data grows.

### When Is a Full Scan an Intentional Choice?

Not every full scan should be replaced by an index:

- Offline auditing, data migrations, rebuilding read models, or full exports.
- Batch/warehouse analytics genuinely reading most of the dataset.
- Tiny datasets with rare queries where measurements show scanning is cheaper than maintaining an index.
- Scanning a strictly isolated, bounded subset such as a small partition.

Even when justified, keep scans off latency-sensitive API paths; use cursors/pagination, checkpoints, backpressure, rate limits, idempotency, and load monitoring. With Redis `SCAN`, account for duplicate keys and concurrent mutations between pages. In distributed databases, partition/range-scan incrementally instead of pulling everything through one request.

## 11. Practice Scenario

A Java service stores payment history in MongoDB and caches in Redis. Each `GET /tenants/{tenantId}/payments?status=SUCCEEDED&limit=20` runs `SCAN MATCH payment:*`, fetches every Hash, filters in Java, and sorts. As a fallback when Redis fails, the code calls MongoDB `find({}).toArray()`.

The system holds 8 million payments and grows by 100,000 daily. API p95 rose from 80 ms to 2 seconds, Redis CPU spiked, and Java hit frequent full GCs. The team proposed adding Java RAM, increasing `SCAN COUNT`, and adding `LIMIT 20` on the MongoDB fallback results.

**Tasks:**

1. Identify at least three reasons the current approach fails to scale.
2. Propose an access path for MongoDB and one for Redis, specifying required indexes/auxiliary keys.
3. Explain how to keep Redis updated for new payments and status transitions.
4. List metrics and test cases needed to verify correctness and performance.
5. State when a `SCAN`-based job can safely remain without becoming an operational hazard.

**Solution hints:**

- `SCAN COUNT` only hints per-step work; it does not turn a keyspace scan into a status query, and raising heap does not stop scanning millions of keys.
- In MongoDB, push filter/sort/limit to the DB, evaluate a compound index like `{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }`, and verify `explain` on large tenants.
- In Redis, maintain per-tenant/status/time Sorted Sets or use Redis Search if dynamic filtering is required; handle updates/deletes on auxiliary structures consistently with backfills and reconciliation.
- Measure per-tenant results, p95/p99 latency, Redis/MongoDB resources, examined counts, network, heap, GC, write rates, and concurrent mutations.
- Reserve `SCAN` for checkpointed, batched, rate-limited, safely re-runnable background jobs—never inside request paths.

## 12. Pre-Production Query Checklist

- [ ] Business query explicitly specifies filter keys, ordering, limits, freshness, and authorization scope.
- [ ] Actual engine access path/plan inspected and examined item counts measured.
- [ ] Whole-dataset filtering/sorting removed from Java where engine or read models handle it efficiently.
- [ ] Indexes, partition keys, Redis structures, or Neo4j anchors match **actual query patterns**.
- [ ] Cursor/keyset or appropriate pagination implemented; tested for tied sort keys and concurrent changes.
- [ ] Auxiliary read models/indexes have update, backfill, sync-check, and error-handling mechanisms.
- [ ] Both read **and** write load, p95/p99, timeouts, GC, CPU/I/O, memory, and storage overhead measured.
- [ ] Change rolled out incrementally with stop criteria and rollback path kept before dropping old structures.

Remember: **returning few results does not mean reading little data**. Good queries start from an access-pattern-driven model using the right indexes, keys, partitions, or graph anchors, and are proven with metrics on representative data.

## References

1. MongoDB, [Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/) — `COLLSCAN`, `IXSCAN`, `totalDocsExamined`, and `totalKeysExamined`.
2. Redis, [SCAN command](https://redis.io/docs/latest/commands/scan/) — full-iteration complexity, meaning of `COUNT`, and result guarantees.
3. Redis, [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — search query syntax and cost.
4. Apache Cassandra, [Introduction to Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html) — query-driven table design and partition keys.
5. Apache Cassandra, [Data Manipulation — ALLOW FILTERING](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html) and [Indexing Concepts](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/indexing-concepts.html) — partition-scan impact and SAI role.
6. Neo4j, [Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/) — `EXPLAIN`/`PROFILE`, index seeks, and label scans.

Examples illustrate **access patterns**; verify engine/driver versions, data types, authorization design, partition sizes, and synchronization behavior in your real system before deploying to production.
