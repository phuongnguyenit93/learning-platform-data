# Diagnostic Playbook When Connections Succeed but Queries Are Wrong or Too Slow

> **Context:** A Java application connects cleanly to MongoDB, Redis, Cassandra, or Neo4j and health checks report green, yet users receive wrong, missing, stale, or duplicate data, or wait far too long. This lesson walks through evidence-based investigation, narrowing down from the business contract to the driver, query, and specific characteristics of each NoSQL store.

## 1. A Successful Connection Does Not Prove Query Correctness

A successful connection usually proves only that the client can open a socket, authenticate, and exchange basic commands. A real query also depends on input data, tenant authorization, data types, filters, routing, consistency level, indexes, record counts, cluster state, result decoding, and Java-side logic. Hence, a passing `ping` does not rule out data or performance bugs.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we observe Java application NoSQL access paths across document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j) models. The same symptom can stem from very different mechanisms: MongoDB picking a large scan plan, Redis serving a stale cache entry, Cassandra reading from an unconverged replica, or Neo4j expanding too many relationships.

Separate the first two questions clearly:

1. **Right or wrong?** Does the result satisfy the business contract regarding record set, ordering, data types, freshness, access permissions, and page limits?
2. **Fast or slow?** Is latency in the application, connection queue, network, server, query execution, result transfer, or result processing? Is it slow for all requests or only specific keys or tenants?

A fast query returning wrong data is still a critical bug. A slow query may still be functionally correct; optimizing by dropping filters, weakening consistency, or caching carelessly easily turns a performance bug into a correctness bug.

### Running Scenario

A Java API `GET /v1/customers/{customerId}/orders?limit=20` fetches the 20 most recent orders for a customer within a tenant. MongoDB stores orders; Redis caches the first page; Cassandra stores event history; Neo4j stores relationships for analytics. After a new deployment:

- Some users see orders belonging to another tenant or miss recently created orders.
- P95 latency rose from ~150 ms to 2.5 s, affecting only a few customers with very large order counts.
- `/health` and `ping` checks against all four datastores succeed.

If there is any sign of returning **cross-tenant data**, immediately prioritize restricting the faulty access path, following security incident procedures, and considering a release rollback before continuing performance tuning. Investigation evidence must be anonymized and access-controlled.

We will use this scenario to illustrate forming hypotheses, gathering evidence, and verifying fixes.

## 2. Define the Query Contract Before Investigating

You cannot declare data wrong without first defining what right looks like. Write a short, concrete contract to compare application output against authoritative data.

| Component | Question to Lock Down | Example for the Orders API |
|---|---|---|
| Scope | Which tenant, customer, or shard may be accessed? | Strictly `tenantId=T7`, `customerId=C42` |
| Predicates | Should cancelled, soft-deleted, or incomplete orders appear? | `deleted=false`, status within published allowlist |
| Data types | What types store IDs and timestamps? | `customerId` is string, `createdAt` is UTC BSON Date |
| Ordering | Which fields define sort order and tie-breaking? | `createdAt DESC, _id DESC` |
| Pagination | Max items on page 1 and cursor behavior? | Max 20; stable cursor |
| Freshness | How soon must newly written records appear? | Read primary source right after write; explicit cache refresh policy |
| Latency | Measured at which boundary and percentile? | End-to-end P95 under agreed SLO |
| Errors | What to return when data or store is unavailable? | Explicit error; never fake an empty list |

**A verification sample** includes: scrubbed request, encrypted or anonymized tenant and IDs, timestamp, application version, schema version, request/trace ID, expected value, observed value, and allowed consistency window. For intermittent bugs, gather at least one reproducible failing sample and one healthy control sample for comparison.

If business requirements accept eventual consistency, document the **acceptable staleness window**. Neither assume every read must instantly see the latest write, nor misuse eventual consistency to excuse every incorrect result.

## 3. Diagnostic Workflow by Decision Flow

```mermaid
flowchart TD
    A["Have failing request, trace ID, and timestamp"] --> B{"Result wrong/missing/stale/duplicate?"}
    B -- "Yes" --> C["Check tenant, filters, types, mapping, sort, paging"]
    C --> D{"Is direct primary-source read correct?"}
    D -- "Yes" --> E["Compare cache, replicas, consistency, Java transformations"]
    D -- "No" --> F["Check written data, schema, query, and business conditions"]
    B -- "No; slow only" --> G["Split time: pool wait, network, server, decode"]
    G --> H{"Is server query execution slow?"}
    H -- "Yes" --> I["Inspect plan, indexes, cardinality, partitions, locks, load"]
    H -- "No" --> J["Inspect pool, retries, N+1, GC, payload, serialization"]
    E --> K["Apply smallest hypothesis fix; re-measure"]
    F --> K
    I --> K
    J --> K
    K --> L{"Meets contract and SLO?"}
    L -- "No" --> A
    L -- "Yes" --> M["Record evidence, add alerts/regression tests"]
```

Practical execution order:

1. **Preserve evidence:** pick 1–3 failing requests; record timestamp, trace ID, query fingerprint, service version, read config, returned record count, and concurrent pool/cluster state.
2. **Compare paths:** if caching is used, read directly from the authoritative source using an equivalent query and proper permissions. Compare failing samples against healthy control samples.
3. **Separate layers:** measure API-to-repository time, pool wait, server execution, and result receipt/decoding; distinguish retries from repeated N+1 queries.
4. **Isolate a falsifiable hypothesis:** e.g., "missing an index on `tenantId, customerId, createdAt` forces scanned documents to scale with total tenant orders."
5. **Test a controlled change:** compare plans before/after, measure on representative data, prepare rollback. Apply to production only after verifying operational safety.
6. **Verify both sides simultaneously:** output satisfies correctness contract and latency/cost meet targets; record evidence and add regression tests so the bug stays fixed.

### Timing Measurement Boundaries

```text
HTTP request
  ├─ Authentication / input normalization
  ├─ Cache lookup (if present)
  ├─ Wait for connection from pool
  ├─ Driver node selection / retries / command prep
  ├─ Network transmission
  ├─ Server queueing + planning + execution
  ├─ Transfer batches / pages to client
  ├─ Deserialize / map / merge data
  └─ Return HTTP response
```

End-to-end P95 does not equal database execution P95. When the server reports 8 ms while the API takes 1.4 s, examine pools, sequential calls, retries, payload size, network, and GC first. Conversely, when `executionStats` shows scanning hundreds of thousands of documents for 20 results, inspect the query plan and indexes.

## 4. Collecting Operational Signals Without Misleading Conclusions

| Signal | What to Label/Record | Diagnostic Clue |
|---|---|---|
| Request trace | operation name, trace ID, route, app version | Did the issue start after a deploy or traffic shift? |
| Query fingerprint | Store name, collection/table/label, scrubbed query template, limit | Same structure but different cardinality? |
| Latency histogram | P50/P95/P99 by operation and store | Did only the tail jump or all requests slow down? |
| Pool | active, idle, pending acquisition, timeouts | Waiting on pool despite a fast server? |
| Retries/timeouts | retry counts, deadlines, exception types | Was a single request executed multiple times? |
| Result shape | record count, payload size, page/batch count | Returning too much data or paginating excessively? |
| Server/cluster | CPU, memory, disk I/O, cache hit, queues, throttling | Did latency spike alongside resource saturation? |
| Query execution | plan, rows/docs read vs. matched, indexes, rows/db hits | Full scan, fan-out, or heavily skewed reads? |
| Data | schema version, TTL, write timestamp, replica lag | Stale values, type mismatch, or unconverged state? |

Keep metric labels low-cardinality: `store=mongodb`, `operation=orders_page`, `outcome=success|error`. **Never** put `customerId`, `tenantId`, full query strings, tokens, real cache keys, or document contents in metric labels. Traces and logs should hold correlation IDs and anonymized parameters under proper retention and read permissions.

Measurements must share boundaries and units. If the API logs milliseconds while the driver logs microseconds and the server logs microseconds or nanoseconds, convert before comparing. Sample within the same time window; compare P95s only when sample sizes and query distributions are comparable. Always record traffic volume, index/schema version, and cache hit ratio during diagnosis so you do not mistake a load drop for a fix.

### Measuring in Java with Micrometer

Wrap the full repository call for a reliable signal, including when queries throw exceptions:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;

public final class OrderQueryService {
    private final MeterRegistry registry;
    private final OrderRepository repository;

    public OrderQueryService(MeterRegistry registry, OrderRepository repository) {
        this.registry = registry;
        this.repository = repository;
    }

    public List<OrderView> latestOrders(String tenantId, String customerId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            // Repository must enforce tenant filter and page limit.
            return repository.findLatest(tenantId, customerId, 20);
        } catch (RuntimeException e) {
            outcome = "error";
            throw e;
        } finally {
            sample.stop(registry.timer(
                "nosql.operation.duration",
                "store", "mongodb",
                "operation", "orders_page",
                "outcome", outcome
            ));
        }
    }
}
```

`OrderRepository` and `OrderView` here are application abstractions, not Micrometer APIs. This timer measures duration from the caller's perspective, **including** pool wait, network, mapping time, or retries if the repository performs them. To isolate server execution time, correlate with driver metrics and database tools. For cached APIs, add separate spans for `cache_lookup`, `database_read`, and `response_mapping`.

## 5. When Data Is Wrong: Inspecting From Contract Down to Consistency

### 5.1. Filters and Data Types

Small mismatches can produce completely different outputs:

- Dropping the `tenantId` predicate during refactoring leaks records across tenants.
- `customerId` stored as string `"42"` queried with numeric `42`; MongoDB distinguishes BSON types and Redis matches exact key strings.
- A `deleted` field is missing in legacy documents, yet new code conflates `null`, `false`, and "missing".
- Date filters using local time instead of UTC, or `<` instead of `<=` bounds.
- String comparisons affected by collation/case sensitivity; Java-side normalization differing from stored data.
- Queries built via string concatenation, altered predicate order, or a filter applied to only one branch of an `OR`.

**How to verify:** retrieve the raw record of a known ID via a read-only tool; compare actual field types, missing fields, parameter values passed from Java to the driver, and record counts before/after each predicate. Never print raw PII to logs.

### 5.2. Mapping and Post-Query Processing

The datastore may return accurate records while Java produces wrong output when:

- Converters cast `Decimal128` to `double`, losing monetary precision.
- Timestamps are decoded in a different time zone than when written.
- Projections strip fields needed for authorization checks or downstream sorting.
- New document structures mismatch older DTOs; fallbacks silently substitute default values.
- Java-side join/merge logic duplicates or drops rows, or an auxiliary service call times out and yields partial results.

Compare **raw record → DTO → domain model → JSON response** for the same request. If the raw record is right and the API output is wrong, tuning indexes is pointless.

### 5.3. Unstable Sorting and Pagination

`sort(createdAt DESC)` leaves ordering undefined among records sharing the same `createdAt`. Under `skip/limit` or multi-page reads, newly inserted records shift positions, causing duplicates or skipped items. Use a total ordering with a unique tie-breaker such as `createdAt DESC, _id DESC`, then keyset pagination anchored on the last record's sort tuple. Cursors must carry all sort keys, tenant, and filters, and be validated upon return.

Keyset pagination fixes offset instability, yet it **does not automatically create a snapshot**: records modified or deleted between pages still alter subsequent results depending on read semantics. If the contract requires multi-page snapshot consistency, design an appropriate snapshot/version mechanism for the datastore.

### 5.4. Cache and Stale State

Redis may serve stale entries even after MongoDB/Cassandra has been updated. Diagnose using paired reads sharing the same tenant, query, and timestamp:

1. Read via the normal API path; record `cache_hit`, entry version, TTL, and result.
2. Bypass the cache via a controlled debug route or read-only primary query.
3. Compare write timestamp, entry creation time, expiration, and invalidation/update sequence.
4. Verify whether the cache key includes **tenant, filter parameters, sort, page, and schema version**.
5. Check negative caching (`not found`), race conditions between `GET`/refresh/invalidate, and unintended TTL extensions.

TTL only bounds cache lifetime per policy; it **does not guarantee** read-after-write. When users must immediately see newly created orders, use post-commit invalidation, versioned cache updates, direct source reads for freshness-sensitive flows, or revised consistency designs—evaluating races and failure modes for each.

### 5.5. Replicas, Consistency, and Distribution

| System | Common Sources of Divergence | What to Record |
|---|---|---|
| MongoDB | Read preference targeting lagging secondaries; mismatched read concern/session semantics; multi-step reads at different points in time | Serving node, read preference, read concern, session/transaction, replication lag |
| Redis | Reading from replicas; missed cache invalidation; wrong key/TTL; cluster slot migration | Endpoint/role, read source, key version, replication lag |
| Cassandra | Read/write consistency levels vs. replication factor; temporarily unconverged replicas; differing timestamps or TTLs | RF, read/write CL, write timestamps, tombstones, target node, tracing |
| Neo4j cluster | Routing reads to replicas that have not caught up to transactions; missing bookmarks when causal ordering is needed | Database, access mode, bookmark, query parameters, route |
| DynamoDB (when used) | Eventual reads from GSIs; confusing `Query` with `Scan`; partitions/throttling | Target index, whether `ConsistentRead` applies, consumed capacity |

Consistency choices must reflect business guarantees alongside real availability/latency. For instance, in Cassandra, the common rule `R + W > RF` is **not sufficient** by itself to prove linearizable reads in all situations because topology, per-node failures, timestamp conflicts, and CL configuration all matter; test under actual configuration. In DynamoDB, strongly consistent reads apply only to base tables and LSIs under supported conditions, **never to GSIs**.

## 6. When Queries Are Too Slow: Finding the Real Bottleneck

A slow request may consist of several moderately slow operations. Use a **trace waterfall** to inspect each access and wait phase instead of hunting only for "the single slowest query".

| Cause Category | Characteristic Sign | Verification Check |
|---|---|---|
| Missing/wrong index or non-selective filter | Large server scan, many records examined vs. few returned | Explain/plan, rows/docs examined, actual result count |
| Expensive sort/aggregation | Sort spill, high CPU/I/O; `limit` does not reduce work as expected | Plan, sort keys, memory/disk usage, supporting index |
| Hot key/partition, data skew | Only certain customers/tenants are slow | Per-partition cardinality, node metrics, request distribution |
| Payload and pagination | Fast server execution but many batches fetched, heavy JVM object allocation | Bytes returned, page size, batch count, heap/GC |
| N+1 or sequential queries | One HTTP request triggers hundreds of individual DB commands | Span count, call graph, per-request counters |
| Exhausted pool or blocked threads | Acquisition wait climbs, active hits cap, timeouts | Pool metrics, thread dumps, reactive blocking |
| Cascading retries/timeouts | One operation retried multiple times, P99 spikes | Retry counts, timeout budgets, error classes |
| Throttling/resource limits | Saturated CPU/I/O, quota throttles, growing queues | Server metrics, throttling, rate limits, concurrent queries |
| Sync/lock/transaction waits | Latency rises under read/write contention | Transaction traces, lock/contention metrics |
| Recent index/schema change | Slowness starts right after deploy, migration, or index build | Deploy timestamps, schema/index state, plan diffs |

**Key takeaway:** optimizing "the query" helps only when the bottleneck is actually server execution. Changing indexes when pool waiting accounts for 90% of latency will not fix what users experience. Increasing timeouts may reduce timeout errors while lengthening queues and hiding the real cause.

## 7. Diagnostic Tools Per NoSQL Store

The examples below use hypothetical schemas; adjust field names, indexes, and commands for your real system. Prefer **read-only** privileges, anonymized data, limited row counts, and staging environments with representative datasets. `EXPLAIN`/`PROFILE`, tracing, and `SLOWLOG` also consume resources; verify scope before running in production.

### 7.1. MongoDB: Inspecting Filters, Plans, and Scan Volume

Suppose the `orders` collection has `tenantId`, `customerId`, `createdAt`, `deleted`. The business query requests the 20 latest non-deleted orders:

```javascript
// mongosh - read-only query on authorized/test data
const filter = {
  tenantId: "T7",
  customerId: "C42",
  deleted: false
};

db.orders.find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Read key fields in `executionStats` and `winningPlan`:

- `nReturned`: actual returned documents; `totalDocsExamined`/`totalKeysExamined`: volume of documents/index keys scanned. A large examined/returned ratio is a **signal** to investigate, not a universal fixed threshold across all queries.
- `COLLSCAN` or an unsuitable index scan can be the culprit, especially as datasets grow. `IXSCAN` alone does not guarantee speed if it still scans vast numbers of keys/documents.
- A `SORT` stage or large aggregation may require extra memory or I/O; check whether the index can satisfy the sort order.
- In sharded clusters, verify whether the query routes to a specific shard key or fans out across shards.
- Plans can shift with data distribution, parameter sets, and server versions. Compare the same query shape against equivalently sized inputs.

A **candidate index** for this query pattern (created only after evaluating write workload, index size, and other queries) is:

```javascript
// Illustrative DDL: proposal only, do not run blindly in production
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  deleted: 1,
  createdAt: -1,
  _id: -1
});
```

Placing equality fields ahead of sort fields is a sensible starting point; verify actual ordering and index usage with `explain`. If `deleted` is absent on historical documents, `deleted: false` excludes them—that is a data contract issue, not an index issue. If `createdAt` is stored as strings in some documents, fix schema and types before concluding about sorting.

Java MongoDB Sync Driver example ensuring filter, sort, and limit are pushed down to the server:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

List<Document> latestOrders(MongoCollection<Document> orders,
                            String tenantId, String customerId) {
    var filter = Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("customerId", customerId),
        Filters.eq("deleted", false)
    );

    return orders.find(filter)
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
        .limit(20)
        .maxTime(2, TimeUnit.SECONDS)
        .into(new ArrayList<>());
}
```

`maxTime` caps server-side processing time for that operation; it **does not replace** driver timeouts for networking, server selection, or pool checkout. When investigating, document all driver timeout and retry settings.

### 7.2. Redis: Distinguishing Stale Cache Values from Access Latency

Inspect a known key from a failing case (within granted permissions):

```text
TYPE tenant:T7:orders:v2:C42
TTL tenant:T7:orders:v2:C42
GET tenant:T7:orders:v2:C42
```

Reading `TTL`: `-2` means the key does not exist, `-1` means the key exists without expiration, and non-negative values indicate remaining seconds (subject to timing jitter). A key with no TTL is not automatically a bug; check the operation's cache policy.

Useful inspection commands:

```text
INFO stats
INFO commandstats
SLOWLOG GET 20
LATENCY DOCTOR
```

`SLOWLOG` records Redis-side command execution times exceeding the configured threshold, **excluding most network transit and client-side processing**. `LATENCY DOCTOR` requires appropriate latency monitor data and may lack signals if unconfigured. Never leave `MONITOR` running in production, as it adds heavy load and exposes command arguments. Avoid `KEYS *` across full keyspaces under heavy load; if iteration is necessary, consider batched `SCAN`, noting it can return duplicates and is not a consistent snapshot.

When cache misses spike, inspect `expired_keys`, `evicted_keys`, memory pressure, key versions, and TTL distribution. For stale-data bugs, inspect post-commit invalidation timing and ordering between writers and cache writers; **increasing TTL** can worsen staleness.

### 7.3. Cassandra: Partitioning, Consistency, Tombstones, and Paging

Example table designed around an explicit partition key:

```sql
-- CQL: one partition holds one customer for one day
CREATE TABLE orders_by_customer_day (
    tenant_id text,
    customer_id text,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

To read by day, queries must supply **the full partition key**, including `day_bucket`:

```sql
SELECT created_at, order_id, status
FROM orders_by_customer_day
WHERE tenant_id = 'T7'
  AND customer_id = 'C42'
  AND day_bucket = '2026-11-29'
LIMIT 20;
```

This illustrative table does **not** automatically satisfy "20 latest orders across multiple days": Java must query needed buckets with limits and merge in order, or use a different query model. Dropping `day_bucket` and adding `ALLOW FILTERING` can turn the query into a massive scan or violate partition design.

In `cqlsh`, tracing can be enabled selectively for a **small, targeted query** in an authorized environment:

```text
CONSISTENCY LOCAL_QUORUM;
TRACING ON;
-- Run one specific SELECT with a known partition key.
TRACING OFF;
```

Compare read/write CL, replication factor, and serving nodes against freshness goals. Observe SSTables read, tombstones, partition size, read latency, timeouts, GC, compaction, and load balance across nodes. Wide partitions or heavy tombstones can force `LIMIT 20` to scan large numbers of cells. `LOCAL_QUORUM` is not a universal default; it trades off latency and availability and must match topology, business requirements, and failure modes.

In the Java driver, check `page size`, request timeout, paging round-trips, idempotency/retry policy, and token-aware routing. Never load an unbounded `ResultSet` into memory just to keep 20 rows; push limits to the query and monitor pages/batches consumed.

### 7.4. Neo4j: Index Lookups and Relationship Fan-Out

Suppose `Customer` has `tenantId`, `id`, and a `PLACED` relationship to `Order`. Inspect the plan with `EXPLAIN`:

```cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

When using `PROFILE` on **read-only** queries in a safe environment, watch rows passing through each operator, `DB Hits`, relationship expansions, sorts, memory, and cardinality-expanding operators. `EXPLAIN` shows the estimated plan; `PROFILE` executes the query and reports actual statistics. Never `PROFILE` write-mutating Cypher unless execution is explicitly intended.

Candidate index for fast customer lookup:

```cypher
CREATE INDEX customer_tenant_id IF NOT EXISTS
FOR (c:Customer) ON (c.tenantId, c.id);
```

An index on `Customer` speeds up the starting lookup; it **does not** fix fan-out if one customer has millions of `PLACED` relationships. In that case consider time-bucketed modeling, relationship direction, pagination strategy, and materialized subsets. Watch out for `OPTIONAL MATCH` or multiple `MATCH` clauses multiplying rows; hiding duplicates with `DISTINCT` adds cost and masks flawed modeling.

For cluster freshness bugs, check session access mode, target database, bookmarks passed between writes and reads, and routing lag. If Java opens a new session without passing the bookmark when causal chaining is required, reads may hit a replica that has not yet applied the transaction. Avoid concatenating input values into Cypher strings; parameterized queries are safer and enable plan reuse.

### 7.5. DynamoDB: Extension Branch When Using Managed Key-Value/Document Storage

When `Query` returns incomplete results or runs slowly, verify the partition key, sort-key condition, `FilterExpression`, and target index. `FilterExpression` runs after reading items by key and does not reduce consumed read capacity for scanned items. Inspect `ScannedCount`, `Count`, `ConsumedCapacity`, `LastEvaluatedKey`, and throttling; when `LastEvaluatedKey` is non-empty, the client must paginate until the contracted result set is gathered. Full-table `Scan` is a red flag whenever the access pattern should be keyed. For GSIs, never request strongly consistent reads because GSIs support eventual consistency only.

## 8. Four Investigation Scenarios with Inputs, Tests, and Conclusions

### Scenario A — After Deploy, API Returns Wrong Customer Lists

**Observation:** only one group of customers gets empty results, even though admin tools see their orders. MongoDB connects normally; the API frequently returns HTTP 200 with `[]`.

**Hypothesis:** the Java client began sending `customerId` as a number while stored documents hold strings; or a new query branch omitted `tenantId`.

**Verification:**

1. Compare anonymized requests and driver-sent filters against the API contract.
2. Pick one failing ID; inspect raw field types from the authoritative record using read-only access.
3. Compare query results across full filters and type variants on test data.
4. Diff mapping code between the two releases; audit multi-tenant authorization tests.

**Remediation:** normalize ID types at API/repository boundaries to match schema, enforce `tenantId` predicates in the data access layer, and separate query errors from "not found". If mixed types already exist in storage, plan a controlled migration with backward-compatible reads during transition.

**Acceptance:** fixtures covering tenants, case sensitivity, and ID type variants all pass; cross-tenant requests never leak data; actual query failures never silently return empty lists.

### Scenario B — Newly Created Orders Do Not Appear Immediately

**Observation:** the write succeeded and querying MongoDB directly shows the order; initial API reads sometimes return stale data before catching up later.

**Hypothesis:** Redis cache still holds an old page, or reads route to a lagging secondary.

**Verification:**

1. Build a timeline of `write_ack → commit → cache_invalidate → next_read`.
2. Compare cache hit, cache miss, and direct primary-source read results.
3. Inspect cache version, TTL, tenant/filter/sort key components, and invalidation logs.
4. If cache is not at fault, collect read preference/concern, serving node, and replication lag.

**Remediation:** design cache invalidation or versioning around transaction boundaries; for flows requiring read-your-writes, use appropriate read modes and sessions/consistency. Cache synchronization must account for concurrent writer races.

**Acceptance:** within the defined freshness window, the API observes new orders; write failures/retries/cache misses still return accurate data; monitor stale-read rates if reliably measurable.

### Scenario C — High P95 for Customers with Many Orders

**Observation:** P95 jumped from 150 ms to 2.5 s after adding sorting; a handful of customers with hundreds of thousands of orders drive most slow requests.

**Hypothesis:** the MongoDB query filters correctly but lacks a compound index covering both filter and sort, or the application fetches all orders and sorts in Java.

**Verification:**

1. Use traces to separate server execution time, pool wait, and mapping time.
2. Compare server-side `limit` against document counts fetched by the driver and round-trips.
3. Run `explain("executionStats")` at two cardinality sizes; compare `nReturned`, docs/keys examined, and sort stages.
4. Benchmark a candidate index and query on representative data, measuring write and storage impact as well.

**Remediation:** push filter/sort/limit down to MongoDB, create a compound index matching the real query, trim projections, and adopt keyset pagination where needed. Never inflate page sizes blindly to mask expensive sorting.

**Acceptance:** still returns the exact 20 latest orders without cross-page duplicates per contract; P95/P99 meet targets for both small and large customers; monitor write cost after index creation.

### Scenario D — Cassandra Slow Only on Certain Days/Partitions

**Observation:** event-history queries are normally very fast; specific partitions time out even though connectivity and most queries remain healthy.

**Hypothesis:** overly wide partitions, tombstone accumulation from TTLs/deletes, or skewed node load; a low `LIMIT` does not mean little data is scanned.

**Verification:**

1. Compare partition keys and events/day across fast and slow partitions.
2. Enable selective tracing; inspect latency, SSTable/tombstone counts, compaction/GC status, and timeouts.
3. Verify queries hit the intended bucket and clustering order; inspect paging/retries.
4. Check CL and cluster topology during the incident; avoid generalizing from one trace.

**Remediation:** tune bucket granularity to real load, review TTL/lifecycle policies, avoid queries scanning wide partitions, and plan safe table migrations when query-driven schemas must change. For hot partitions, shard/salt keys or adjust access patterns, trading off merge complexity on reads.

**Acceptance:** the same request mix including large partitions meets SLOs, timeouts drop, results stay properly ordered and complete across pages; monitor compaction and storage post-change.

## 9. Quick On-Call Checklist

- [ ] Captured anonymized failing request/trace ID, timestamp, version, and output sample.
- [ ] Confirmed contract for tenant scope, filters, sorting, paging, freshness, and empty handling.
- [ ] Compared cache/replica output against the authoritative source under matching predicates.
- [ ] Traced raw record → driver payload → Java object → JSON response.
- [ ] Partitioned elapsed time into pool wait, retries, network, server, paging, and mapping.
- [ ] If server is slow: inspected plans/indexes/partitions/cardinality on representative data.
- [ ] If only certain keys are slow: checked skew, hot partitions, tombstones, and payload sizes.
- [ ] Assessed impact on writes, consistency, and authorization before optimizing.
- [ ] Verified post-fix performance across normal inputs, skewed large inputs, and error paths.
- [ ] Documented root cause, evidence, changes, rollback steps, and regression tests.

Ready-to-use incident note template:

```text
Incident / trace:
Timestamp + app version:
Operation + store + query fingerprint:
Correctness contract (scope/filter/sort/page/freshness):
Observed vs. expected result:
Latency end-to-end / pool wait / server / decode:
Cache hit, TTL, source node, CL/read preference:
Plan / docs examined / partitions / DB Hits:
Hypothesis and falsification test:
Proposed change + rollback:
Post-fix evidence (correctness + P95/P99):
```

## 10. Mistakes That Prolong Diagnosis

1. **Relying on health checks:** a green `ping` confirms only basic connectivity, not data correctness, query plans, or SLOs.
2. **Concluding from one fast sample:** NoSQL workloads exhibit partition and tenant skew; test large keys/tenants, repeated reads, and tail percentiles.
3. **Looking only at the server:** most elapsed time may be in pools, client retries, serialization, N+1 calls, or networking.
4. **Sacrificing correctness while tuning:** loosening consistency or dropping predicates can speed up queries while breaking business rules.
5. **Equating `LIMIT` with minimal work:** the server may still scan, filter, sort, or skip tombstones before collecting the requested rows.
6. **Stopping upon seeing `IXSCAN`:** an index scan can still be poorly selective; check examined counts, plans, cardinality, and resource usage.
7. **Assuming a TTL prevents stale cache:** TTL neither guarantees read-after-write nor fixes broken cache keys.
8. **Running risky diagnostics straight in production:** broad `SCAN`, write-mutating `PROFILE`, prolonged `MONITOR`, massive index builds, or unbounded queries can aggravate incidents.
9. **Raising timeouts before finding the root cause:** longer timeouts hold pool connections longer and worsen P99.
10. **Failing to save before-fix plans and metrics:** without baseline evidence, proving root cause, rolling back safely, and preventing regressions become much harder.

## 11. Expected Learning Outcomes

After this lesson, learners can take a **"connected yet wrong or slow query"** incident in a Java application and construct a data and performance contract; separate filter/mapping/cache/consistency bugs from index/partition/pool/retry bottlenecks; leverage appropriate observability signals for MongoDB, Redis, Cassandra, and Neo4j; choose a verifiable remediation; and prove with data that results are **both functionally correct and performant**.

To practice independently, build two fixtures for the orders API: one small customer and one very large customer; add records with identical `createdAt` timestamps, soft-deleted records, and a stale cache entry. Capture API traces, compare against primary-source queries, run `explain` across both cardinality sizes, and write a root-cause report with before/after measurements and regression tests.
