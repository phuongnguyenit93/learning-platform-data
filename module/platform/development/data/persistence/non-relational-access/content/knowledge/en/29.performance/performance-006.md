# Aligning Indexes with Queries Instead of Adding Indexes by Intuition

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access diverse NoSQL models: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). When a query is slow, the reflex is often "add another index." However, an index misaligned with **filters, sort order, result count, data distribution, and actual access paths** may be ignored by the query planner, or may slow down writes, increase storage, and raise maintenance costs without meaningful benefit.

The theme of the **Performance** chapter is:

> **Align indexes with queries instead of adding indexes by intuition**: start from workload evidence, explain why a lookup structure can serve the query, measure before-and-after impact, and keep only indexes that meet verified goals.

In particular, **"index" does not mean the same mechanism across all NoSQL stores**. MongoDB uses indexes over document fields with a query planner; Cassandra relies first on **partition keys and clustering order** before considering secondary indexing; Redis typically models keys, Hashes/Sets/Sorted Sets, or a dedicated search engine; Neo4j uses indexes/constraints to **locate starting nodes** and traverses relationships across the graph. You cannot copy an "index best practice" from MongoDB to Cassandra or Neo4j without changing how you think about queries.

After this lesson, learners can:

- Build a **query inventory** capturing filters, sorts, projections, limits, frequency, cardinality, and SLOs rather than starting from an entity's field list.
- Design and evaluate **MongoDB single/compound/partial/multikey/unique/TTL indexes**, understand Equality–Sort–Range (ESR) along with its exceptions, and read `explain("executionStats")`.
- Choose Cassandra **partition keys, clustering keys, and time buckets** per query; know when secondary indexing / Storage-Attached Index (SAI) helps and when an access-pattern-specific table is needed.
- Design Redis **key namespaces, Sets/Sorted Sets, and materialized lookups**, distinguishing cheap key lookups from `SCAN`/`KEYS` sweeps or true search.
- Use Neo4j **range/text/full-text/constraint indexes**, read `EXPLAIN`/`PROFILE`, and recognize why a good index alone cannot cure huge graph expansions.
- Implement bounded Java driver queries and compare **p50/p95/p99, CPU/IO, keys/docs examined, DB hits, memory, and write amplification** before and after.
- Manage the index lifecycle: build safely, avoid duplicates, monitor effectiveness, roll back, and run regression checks.

Examples in this lesson are educational guides for Java and NoSQL, not automated scripts for production. Match database/driver versions, isolate test data, configure authentication/TLS, and prepare rollback plans. **Do not run `DROP INDEX`, heavy `CREATE INDEX`, or expensive `PROFILE` in production without change control and a resource budget.**

## 1. A Slow Query Does Not Prove "Missing Index"

Suppose a commerce API has:

~~~text
GET /tenants/shop-a/orders?
    status=PAID&
    from=2026-10-01&
    to=2026-11-01&
    limit=30
~~~

Business requirements:

1. Return Orders only for the **authenticated tenant**.
2. Filter by `status=PAID` and the requested time window.
3. Sort by `createdAt DESC, _id DESC` for stable pagination.
4. Return at most 30 items without pulling the whole collection into Java memory.
5. Endpoint p95 stays below the team's published target—for example **200 ms** (not a mandatory number for every system).

The MongoDB collection has 20 million documents, with one large tenant holding 3 million. Seeing the endpoint run slowly, the team proposes:

~~~javascript
db.orders.createIndex({ status: 1 });
db.orders.createIndex({ createdAt: -1 });
db.orders.createIndex({ tenantId: 1 });
~~~

Three single-field indexes may help other queries, yet **do not guarantee** efficient filtering across all three predicates while returning sorted output. The query planner might read many index entries, fetch many documents, or perform an in-memory sort; index intersection is not a magic substitute for a workload-aligned compound index.

A candidate worth **measuring**, based on the query shape above:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_tenant_status_created_id" }
);
~~~

Here `tenantId` and `status` are equality predicates, `createdAt` can be a range and is also the primary sort field, and `_id` is the tie-breaker. This field order serves this specific query under suitable conditions; if another workload filters mainly by `customerId` or sorts by `totalMinor`, it needs a **separate candidate** rather than stretching the existing index indefinitely.

### 1.1. Other Causes of Slowness to Rule Out

| Symptom | Possible non-index cause | How to verify |
| --- | --- | --- |
| p99 rises under concurrent requests | Connection pool exhaustion, queues, server saturation | Driver pool metrics, in-flight count, DB CPU/IO |
| p95 looks fine while client is slow | Network/TLS, JSON serialization, N+1 calls | Distributed traces per step |
| Few docs returned yet many read | Non-selective index, mismatched sort, post-fetch filtering | Query plan, docs/keys examined |
| Previously fast query suddenly slows | Data skew, plan change, schema/index change | Query-shape logs and explain on realistic fixtures |
| Scrolling deeper gets slower | Large `skip/offset` or full-set scan | Page-depth distribution, keyset pagination |
| Slow right after deploy | Pool warm-up, cold cache, index build, compaction | Time series, cache misses, I/O |
| Large records / heavy network | Projection returning too many fields, payload size | Response bytes, serialization, `projection` |
| Reads blocked by writes | Lock/transaction contention, hot shard/partition | Lock waits, retries, replication lag |
| Not visible immediately after write | Consistency/replication/refresh lag | Write/read concern, source version, freshness |

If p99 is caused by **800 ms DB pool wait** while server execution is 8 ms, adding an index will not fix the primary bottleneck. If Cassandra is reading a hot partition with millions of rows, adding a secondary index can actually make matters worse.

### 1.2. Evidence Rule

An index proposal is complete only when it answers:

~~~text
Which query shape needs improvement?
   |
   +-- Frequency and SLO impact?
   +-- Which filters / traversals / sorts / limits?
   +-- Selectivity and actual data distribution?
   +-- Expected index access path?
   +-- Before-and-after EXPLAIN/PROFILE?
   +-- Write, RAM/disk, and operational costs?
   +-- Rollback/regression assessment?
~~~

Never cite "this field is accessed often" or "there's already an index so it must be fast" as evidence.

## 2. Query Inventory: The Input Dataset for Index Selection

### 2.1. Catalog by **Query Shape**, Not Merely Endpoint

One endpoint can issue multiple filter combinations:

~~~text
Q1: tenantId=? AND status=?
    createdAt BETWEEN ? AND ?
    SORT createdAt DESC, _id DESC
    LIMIT 30

Q2: tenantId=? AND customerId=?
    SORT createdAt DESC
    LIMIT 20

Q3: tenantId=? AND orderId=?
    EXPECT EXACTLY ONE

Q4: tenantId=? AND status=?
    COUNT items

Q5: tenantId=? AND totalMinor>=?
    SORT totalMinor DESC
    LIMIT 30
~~~

Q1, Q2, and Q5 **do not share the same access pattern** even though all read `orders`. Building one giant index over `tenantId,status,customerId,orderId,totalMinor,createdAt` can be huge while still failing to serve the desired prefixes and sorts.

A **query shape** is a normalized description: field names, operator types, sort, projection, limit/cursor, and tenant/access scope, with concrete values replaced by placeholders. Also distinguish identical shapes with **vastly different selectivity**: `status=PAID` in a small tenant versus a huge tenant can exhibit very different latencies.

### 2.2. Recording a Query Inventory Table

| Shape | Predicates | Sort/limit | Frequency & expectation | Data source |
| --- | --- | --- | --- | --- |
| Q1 Order listing | Tenant + status equality; date range | Newest first, 30 | Very frequent; p95 read SLO | MongoDB source |
| Q2 Customer history | Tenant + customer equality | Newest first, 20 | Moderate; deep pages need cursor | Cassandra/history or MongoDB |
| Q3 Exact Order | Tenant + orderId equality | 1 | Critical lookup | MongoDB authority |
| Q4 Dashboard count | Tenant + status equality | Count | Less frequent; relaxed latency acceptable | Aggregate/materialized view |
| Q5 Product graph | Product label + sku equality, traverse edges | Top K recommendations | Bounded expansion | Neo4j |
| Q6 Session lookup | Fully scoped Redis key | 1 | Very high, TTL | Redis cache |

Gather frequencies from traces, metrics, or query logs within privacy rules rather than inventing a "top query" just from reading code. Record **request rate, p95/p99, scan count, return count, payload size, source version, and write ratio**.

### 2.3. Never Log Sensitive Raw Data to Build an Inventory

A trace carrying raw `customerId`, PII filters, or raw Cassandra partition keys can leak data. Log **shape IDs**, collection/table/command names, and permitted statistics; keep raw IDs out of high-cardinality metric labels. If studying data skew, use distribution statistics processed per privacy policy.

### 2.4. Prioritize by Overall Impact

Every proposed index carries operational cost and write amplification, so prioritize query shapes causing real pain:

~~~text
Priority ≈ frequency × impact × addressability
           (subject to correctness/security and index cost)
~~~

This is a thinking aid, **not a formal quantitative ranking formula**. A rarely called query that times out checkout can outweigh a fast, frequent list query. Queries serving source-of-truth or authorization prioritize correctness over latency.

## 3. Analyzing Predicates, Cardinality, Sort, and Projection

### 3.1. Equality, Range, and Sort Are Not Arbitrarily Interchangeable

- **Equality:** `tenantId = "shop-a"`, `status = "PAID"`, `customerId = "C-15"`.
- **Range:** `createdAt >= t1 AND createdAt < t2`, `totalMinor >= 1000000`.
- **Sort:** `createdAt DESC, _id DESC` or `totalMinor ASC`.
- **Projection:** fetch only `orderId,status,createdAt` instead of large documents with nested items/PII.
- **Limit/cursor:** take top 20/30 vs scanning all data; use keyset pagination after a stable tie-breaker.

An index can narrow the search space for equality, read ranges in order, or avoid a blocking sort. It does not replace **bounding result counts** and designing pagination.

### 3.2. Selectivity and Data Distribution

**Selectivity** describes how strongly a predicate filters out records:

~~~text
20,000,000 orders
  tenantId = shop-a      -> 3,000,000
  status   = PAID        -> 1,500,000 in shop-a
  createdAt in 1 day     -> 4,000 in remaining set
  LIMIT 30               -> need only 30 matching in sort order
~~~

If `status=PAID` matches nearly 90% of rows, a single-field index on `status` may yield far less benefit than expected. A compound index over tenant/status/date/sort may serve Q1 better, though plan and write cost must still be measured.

**These numbers are illustrative only.** Cardinality cannot be extrapolated naively from tenant counts; heavy skew (a "hot tenant") makes averages hide p99. An index that shines on 1,000 test rows may fail in production with 100 million documents.

### 3.3. The `examined/returned` Ratio Is a Clue, Not the Sole Standard

~~~text
Plan A: docsExamined=400000; nReturned=30
Plan B: docsExamined=30;     nReturned=30
~~~

Plan B looks better in **documents read**, yet you must also inspect `keysExamined`, sorted/covered paths, bytes, CPU, memory, and latency. An index-only scan over many keys can be cheaper than fewer full-document fetches in some workloads, and plans can flip as data distributions shift. Do not enforce a blanket `ratio < 10` rule across every query.

### 3.4. Projection Reduces Wire Data and Sometimes Enables Covered Queries

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  { _id: 0, tenantId: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(30);
~~~

In MongoDB, if an index contains all fields used by the filter, sort, and projection and other conditions permit, the query **can** be served directly from the index without fetching full documents (**covered query**). `_id: 0` avoids needing `_id` when it is absent from the index, yet "all fields exist in the index" **does not guarantee** the planner uses a covered path in all multikey, sharded, or operator scenarios. Always inspect `explain`, specifically `FETCH` stages and `totalDocsExamined`.

### 3.5. Indexes Do Not Replace Data Modeling

A query always asking for "a customer's newest Orders by month" may fit a Cassandra table keyed by customer+month better than one keyed by Order ID. A Redis cache keyed by Order ID cannot return "top 20 newest Orders" unless a Sorted Set per customer is maintained. A Neo4j index on `Order.status` does not replace constraining traversal paths. **Queries shape data organization**, not merely index lists.

## 4. A 6-Step Workflow Before Creating Any Index

1. **Specify the query using real code/shape.** Record full filters, sort, projection, pagination, tenant context, and consistency requirements.
2. **Capture a baseline.** Use production-like data across skewed distributions/tenants; measure driver queue wait, DB execution, p95/p99, and resource usage.
3. **Read the access plan.** MongoDB `explain`, Neo4j `PROFILE`, Cassandra partition/clustering analysis plus tracing when appropriate, Redis commands/access patterns.
4. **Propose candidate indexes/data structures.** State exactly why they reduce scans or sorts, along with write/memory costs and other affected queries.
5. **Run controlled before/after A/B tests.** Keep workload, inputs, topology, and data constant, including warm-up; test writes, contention, and correctness too.
6. **Deploy, monitor, and remove if obsolete.** Build indexes via controlled rollouts; monitor plan regressions, latency, size, and write amplification; drop indexes only with evidence they serve no workload or constraint.

### 4.1. Index Proposal Record

~~~yaml
proposal: order-list-query-q1
owner: orders-platform
engine: mongodb
resource: commerce.orders
queryShape: "tenant=? AND status=? AND dateRange; sort createdAt DESC,id DESC"
candidateIndex:
  fields:
    tenantId: 1
    status: 1
    createdAt: -1
    _id: -1
expectedBenefit: "Lower examined docs; avoid in-memory sort; bound top-30"
baselineRequired:
  - p95_and_p99
  - totalDocsExamined
  - totalKeysExamined
  - write_latency
  - index_bytes
rollbackPlan: "Validate plan/regression before dropping proposed index"
~~~

This is a **technical review template**, not a format MongoDB executes. Production proposals should also capture query frequency, dataset shape, change ticket, migration owner, maintenance window, test evidence, shard/replica impact, and uniqueness/constraint dependencies.

## 5. MongoDB: Choosing Indexes by Predicates and Sort Order

MongoDB supports multiple index types and uses a query planner to pick access plans. Fundamentally, **a compound index has a specific field order**, not an unordered set of columns. Index `{a:1,b:1,c:-1}` does not serve the same queries identically to `{c:-1,a:1,b:1}`.

### 5.1. Equality – Sort – Range (ESR) as a Starting Point

A helpful mental guideline for compound indexes:

- **E — Equality**: fields matched by equality, such as `tenantId`, `status`.
- **S — Sort**: fields ordering returned results, such as `createdAt DESC, _id DESC`.
- **R — Range**: range predicates or predicates requiring index bounds.

ESR **is not a rigid law applied regardless of data**. When a range is highly selective and sorting yields little benefit, **ERS** order can perform better. When sorting uses the range field itself, one index can scan in order while bounding the range. Certain `$in`/`$regex`/sort/array cases carry operator- and version-specific nuances; test with `explain` on representative data to decide.

### 5.2. Example Q1: Tenant + Status + Date + Sort

~~~javascript
const filter = {
  tenantId: "shop-a",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-10-01T00:00:00Z"),
    $lt: ISODate("2026-11-01T00:00:00Z")
  }
};

db.orders.find(filter, {
  _id: 1,
  status: 1,
  createdAt: 1,
  totalMinor: 1
})
.sort({ createdAt: -1, _id: -1 })
.limit(30);
~~~

Candidate index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_list_by_status_time" }
);
~~~

**Rationale:** Equality on `tenantId`/`status` forms the prefix; `createdAt` provides a bounded scan and descending time sort; `_id` breaks ties when Orders share timestamps. `totalMinor` is absent from the index, so the query may require a `FETCH` stage. Before adding `totalMinor` just for a covered query, weigh index bytes and write amplification; do not assume "covering every field" is always better.

If the API allows **any status** by omitting the `status` predicate, an index starting with `tenantId,status` cannot support sorting the whole tenant by `createdAt` in the same way because ordering is grouped by `status`. Treat Q1 "with status" and a query "without status" as distinct query shapes.

### 5.3. Example Q2: Customer History

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "C-77"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

A better index for this query:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_by_customer_recent" }
);
~~~

Q1's index places `status` before `createdAt` and omits `customerId`, so it is **not a good default** for Q2. Two similar-looking indexes serve two different access patterns. Keep both only when workload evidence justifies it and write cost is acceptable.

### 5.4. Example Q3: Exact Order Lookup by Business ID

~~~javascript
db.orders.findOne({
  tenantId: "shop-a",
  orderId: "O-101"
});
~~~

If Orders must be unique within a tenant:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "uq_orders_tenant_order_id" }
);
~~~

This serves as both an **exact lookup path** and a **correctness constraint**. Never propose dropping it just because `$indexStats` shows low reads if writers or uniqueness guarantees depend on it. Creating a unique index over existing data with duplicates will fail; audit and clean data beforehand.

### 5.5. Distinguishing `_id` Indexes from Business Identifiers

MongoDB automatically creates an `_id` index on regular collections. If `_id` is itself the globally unique order key by design, an `_id` lookup is already indexed. However, if `_id` is an `ObjectId` while `orderId` and `tenantId` are separate business keys, the `_id` index **does not optimize** `(tenantId, orderId)` queries. Also avoid creating duplicate indexes on the same key out of forgetting `_id` already exists.

## 6. MongoDB: Read `explain` Instead of Trusting Index Names

An index helps only if the **query planner actually selects an efficient execution path**. Run `explain("executionStats")` on production-like data in an authorized environment:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-10-01T00:00:00Z"),
    $lt: ISODate("2026-11-01T00:00:00Z")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(30)
.explain("executionStats");
~~~

### 6.1. Key Fields and Stages

| Component | Practical meaning | How to use in review |
| --- | --- | --- |
| `COLLSCAN` | Collection scan | Can be valid on tiny datasets or queries returning most data; risky with high selectivity on large collections |
| `IXSCAN` | B-tree index scan within bounds | Check index name, bounds, and examined keys |
| `FETCH` | Loads full documents after index lookup | Often required by projection/predicates; not automatically a bug |
| `SORT` | In-memory/external sort outside index order | Worth optimizing for top-K latency; check memory/spill |
| `LIMIT`/`SKIP` | Caps/paginates results | Large `SKIP` still scans/discards many entries |
| `totalKeysExamined` | Index keys inspected during execution | Compare against `nReturned` and workload |
| `totalDocsExamined` | Full documents inspected | Lower is usually better, though insufficient alone |
| `nReturned` | Documents returned | Verify matches limit/filter |
| `executionTimeMillis` | Server-measured execution time inside explain | Not equal to end-to-end HTTP p99 |

Explain JSON structures vary across MongoDB versions, sharding, and SBE/classic engines: stage trees can differ. Never build monitoring assertions tied to a rigid JSON path and declare "no IXSCAN" when the engine merely formats stages differently.

### 6.2. An *Illustrative* Before/After Result

| Metric | Before index | After index |
| --- | ---: | ---: |
| `nReturned` | 30 | 30 |
| `totalDocsExamined` | 1,500,000 | 30 |
| `totalKeysExamined` | 0 or many (plan-dependent) | 30–a few hundred |
| Dominant plan | `COLLSCAN` + `SORT` | Bounded `IXSCAN` + `FETCH` |
| Server execution time | 1,200 ms | 12 ms |
| HTTP p95 | 1,650 ms | 95 ms |

**These are hypothetical numbers for practicing table interpretation**, not a real benchmark. Actual migrations must submit verified explain/metric outputs while tracking server/driver pool load under identical traffic. Part of a p95 improvement can come from warm caches or lower background load; control for those factors.

### 6.3. Why the Query Planner Might Ignore Your New Index

Reasons include:

- The index does not match the query shape's prefix, equality predicates, or sort.
- The filter is non-selective (too many documents match).
- Another index is cheaper given current data distribution.
- Query operators limit usable index bounds.
- Sort direction/order is incompatible with the compound index path.
- A partial index predicate is not implied by the query, so it cannot guarantee completeness.
- Query collation differs from index collation, or field types are inconsistent.
- Planner/plan cache decisions reflect statistics/candidate plans; changing data shifts plans.

**Do not force `hint()` in production the moment a new index goes unpicked.** Explain why first. `hint` can serve as a staging diagnostic to compare candidate plans; hardcoding the wrong index locks workloads into poor paths when data or schemas evolve.

### 6.4. Inspecting Execution Stats via the MongoDB Java Sync Driver

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.time.Instant;
import java.util.Date;

Date from = Date.from(Instant.parse("2026-10-01T00:00:00Z"));
Date until = Date.from(Instant.parse("2026-11-01T00:00:00Z"));

Bson filter = Filters.and(
    Filters.eq("tenantId", authorizedTenantId),
    Filters.eq("status", "PAID"),
    Filters.gte("createdAt", from),
    Filters.lt("createdAt", until)
);

Document plan = orders.find(filter)
    .sort(Sorts.orderBy(
        Sorts.descending("createdAt"),
        Sorts.descending("_id")))
    .limit(30)
    .explain(ExplainVerbosity.EXECUTION_STATS);

// Use plan in internal tests/tools; never return raw
// explain output with query parameters/metadata to HTTP clients.
~~~

`orders` is a lifecycle-managed `MongoCollection<Document>` via DI; `authorizedTenantId` comes from the verified principal. `explain(ExplainVerbosity.EXECUTION_STATS)` requires a compatible MongoDB Java driver version, and returned plan structure must match your server engine. Avoid running heavy explains on every HTTP request; restrict to controlled environments, tests/profiling, or policy-governed sampling.

### 6.5. Evidence Must Cover Unfiltered Query Variants Too

If a controller makes `status` optional:

~~~text
Q1: tenant=shop-a AND status=PAID, sort newest
Q1b: tenant=shop-a, sort newest
~~~

Index `{tenantId,status,createdAt,_id}` serves Q1, yet does not support Q1b's sort equivalently because a prefix field (`status`) is omitted. Evaluate Q1b's frequency to decide whether to add `{tenantId,createdAt,_id}` or adjust the product/API contract. Never create an "all-purpose" index without testing every query shape.

## 7. MongoDB: Limitations of Compound Indexes

### 7.1. Prefix Matters

Index:

~~~javascript
{ tenantId: 1, customerId: 1, createdAt: -1 }
~~~

Typically leverages prefixes `tenantId` or `tenantId,customerId`. A query filtering only `customerId` without `tenantId` **cannot perform an efficient bounded prefix scan** in the intended way. Sorting by `createdAt` across the entire collection is likewise not solved simply by this index.

**Equality field order** in the prefix can be rearranged for queries that match **all** equality fields, yet reuse for single-field queries and skew behavior differ. Never apply a blanket "most selective field always goes first" rule to every compound index; examine actual prefixes.

### 7.2. Sort Direction and Tie-Breakers

Index `{ tenantId:1, createdAt:-1, _id:-1 }` delivers newest-first ordering within a tenant. A compound index can be scanned completely in reverse, yet reversing **only one field** incompatibly with the index pattern can force an in-memory sort stage. Test the exact sort shape and include a tie-breaker like `_id` or a unique business key so pagination stays deterministic across identical timestamps.

### 7.3. Multiple Range Predicates Involve Trade-Offs

Query:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  totalMinor: { $gte: 1000000 },
  createdAt: { $gte: ISODate("2026-10-01") }
}).sort({ createdAt: -1 }).limit(20);
~~~

Candidate A: `{tenantId:1,createdAt:-1,totalMinor:1}` prioritizes `createdAt` order and may inspect many records to filter `totalMinor`. Candidate B: `{tenantId:1,totalMinor:1,createdAt:-1}` narrows by amount first yet struggles to return all matches sorted newest-first without a sort stage. Query frequency, selectivity, and `LIMIT` determine the trade-off. There is no "always faster" field order when two ranges compete.

### 7.4. Missing Data or Mixed Field Types

If `createdAt` is stored as a BSON `Date` in 90% of documents and a string in 10%, date-range filters and index order can yield unexpected results. Indexes do not "fix" schema inconsistencies. Validation, migrations, and type-consistent query tests are prerequisites. For `null`/missing fields, test `$exists`, sparse/partial index semantics, and operator choices carefully.

### 7.5. Collation and Text Normalization

Case-insensitive name queries using a non-default collation cannot benefit from an index with a mismatched collation. Case-insensitive exact lookups often store a normalized field (`skuLower`/`emailNormalized`) with a domain-appropriate unique index; adding normalization is a **data migration**, not just an index change. MongoDB text indexes and `$text` carry different semantics from B-tree indexes and do not replace dedicated search/vector engines in all cases.

### 7.6. Do Not Mask Unanchored Regexes with Indexes

~~~javascript
db.products.find({ name: /.*headphones.*/i });
~~~

An unanchored, case-insensitive regex cannot leverage B-tree prefix bounds effectively. Consider normalized prefix searches, text search, or a dedicated search store per use case. Creating `{name:1}` without checking `explain` or analyzer choices is pure guesswork.

## 8. MongoDB: Partial, Sparse, Multikey, Covering, TTL, and Unique Indexes

### 8.1. Partial Indexes Serve Only Queries Matching the Predicate

If most documents are `ARCHIVED` and the application mainly queries open Orders:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  {
    name: "idx_active_orders_by_tenant_time",
    partialFilterExpression: { status: "ACTIVE" }
  }
);
~~~

Queries must imply `status=ACTIVE`, or the planner **cannot default** to an index holding only ACTIVE documents because valid data would be missed:

~~~javascript
// Matches partial condition:
db.orders.find({ tenantId: "shop-a", status: "ACTIVE" })
  .sort({ createdAt: -1, _id: -1 }).limit(20);

// Cannot assume partial index covers all statuses:
db.orders.find({ tenantId: "shop-a" })
  .sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Partial indexes save disk and write overhead on small subsets, though transitioning status from `ACTIVE` to `ARCHIVED` updates the index. Weigh gains against query frequency and distribution; avoid building separate partial indexes for every status if you are effectively rebuilding a full index in a more complex way.

### 8.2. Sparse Indexes Differ from Partial Indexes

Sparse indexes omit documents lacking the indexed field per MongoDB's index-type/options semantics; partial indexes express richer filter predicates. For `null`/missing fields or uniqueness constraints, the two have **critical behavioral differences**. Never use a sparse index as a "smaller index" if queries need documents missing that field. Test migrations against legacy documents and verify exact uniqueness semantics.

### 8.3. Multikey Indexes for Arrays

~~~json
{
  "tenantId": "shop-a",
  "orderId": "O-101",
  "items": [
    {"sku": "SKU-1", "qty": 2},
    {"sku": "SKU-2", "qty": 1}
  ]
}
~~~

An index including `items.sku` becomes a multikey index when the field is an array:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, "items.sku": 1 },
  { name: "idx_order_items_by_sku" }
);
~~~

It can speed up "Orders for tenant containing SKU," yet **each array element can generate index entries**; documents with huge arrays bloat indexes and slow writes. Compound multikey indexes also face restrictions when multiple indexed fields are arrays; queries combining conditions on the same array element should consider `$elemMatch` for correct semantics. Never blindly index every nested field in large documents.

### 8.4. Covered Queries Are Helpful, Not an Absolute Goal

A query needing only `tenantId,status,createdAt` can be served from an index holding those exact fields without fetching full documents. However, stuffing 5 extra fields into an index just to cover 1% of requests inflates index size, write I/O, and RAM pressure, hurting cache efficiency for the broader workload. Weigh actual `FETCH` cost against end-to-end app performance; do not treat every `FETCH` stage as a defect.

### 8.5. Unique Indexes Are Correctness Constraints

~~~javascript
db.products.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "uq_product_sku_per_tenant" }
);
~~~

This index protects business uniqueness under concurrent inserts/updates. "Rarely queried" does not mean a unique index can be dropped without breaking invariants. On sharded collections, unique index rules interact with shard keys/topology; check server docs before deploying composite unique indexes on sharded clusters.

### 8.6. TTL Indexes Are Not Exact Expiration Timers

MongoDB TTL indexes remove expired documents via a background TTL monitor; they **do not guarantee deletion at an exact millisecond**. Retention via TTL has lag and requires considering backups and legal holds. Never treat TTL as an authorization check ("if the document is still in the collection, the token is still valid"); authorization must explicitly verify `expiresAt > now` per policy.

### 8.7. Index Intersection and Duplicate Indexes

If both `{tenantId:1,status:1}` and `{tenantId:1,status:1,createdAt:-1}` exist, the first may be redundant for prefix queries, yet **never drop automatically**: inspect index properties (unique/partial/collation/sparse), sizes, writes, planner behavior, TTL, and other workloads. The query planner can intersect indexes in some scenarios, though creating 5 single-field indexes hoping intersection performs well is usually less predictable than query-aligned compound indexes.

## 9. MongoDB: Stable Pagination Must Pair with Indexes

An inefficient deep-page pattern:

~~~javascript
db.orders.find({ tenantId: "shop-a", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(300000)
  .limit(30);
~~~

`skip(300000)` does not let MongoDB jump directly to the 30 target documents; skipping many entries still takes time even with an index. For lists with deterministic ordering, consider **keyset pagination**:

~~~javascript
const afterCreatedAt = ISODate("2026-10-14T09:15:00Z");
const afterId = ObjectId("670cfdfb7e5c58942dd38211");

db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: afterCreatedAt } },
    { createdAt: afterCreatedAt, _id: { $lt: afterId } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(30);
~~~

**Conditions:** `_id` is genuinely a BSON `ObjectId` matching the cursor type, `_id` order is stable, tenant/status filters stay constant, and a supporting index exists. The cursor uses an illustrative `ObjectId`, not a real production ID. If `orderId` is a string, match its exact type/collation instead of `ObjectId`.

Keyset pagination avoids large offsets, yet `$or`/range queries and sorts must still be checked with `explain`: the planner can merge/scan multiple bounds with varying cost. Keyset pagination **does not automatically provide a cross-page snapshot** during concurrent writes; define snapshot/consistency tokens if required by business rules.

### 9.1. Cursors Are Part of the API Contract

A cursor should bind to:

- Tenant and authorized query scope.
- Filters, sort order, and index/collation semantics.
- Full tie-breaker fields (`createdAt`, `_id`).
- Expiry, signature, or validation if clients can alter cursors.
- Behavior when rows are inserted or deleted between pages.

Never expose raw MongoDB credentials, access tokens, or private query fields inside client cursors. Never allow clients to supply arbitrary index names for `hint` in production APIs.

### 9.2. An Index That Speeds Up `sort` May Not Speed Up `count`

Listing the top 30 and counting all matches under the same filter involve **different amounts of work**. A top-K index scan stops early once 30 items are found, whereas an exact `countDocuments` must tally the entire matching set per semantics. If dashboards need frequent counts, consider materialized counters/views with a freshness contract instead of assuming `count` is as cheap as `limit(30)`.

## 10. MongoDB: Maintenance Costs and Index Change Risks

Indexes are never free. For a new Order document:

~~~text
INSERT Order
  +-- update _id index
  +-- update tenant-status-time index
  +-- update tenant-customer-time index
  +-- update unique tenant-orderId index
  +-- possibly update partial/multikey entries
~~~

Field updates must also update affected index entries. More indexes slow down writes, consume storage, add cache pressure, raise replication traffic/lag, and lengthen builds/backups. Aim for the **smallest set sufficient** for the workload and invariants.

### 10.1. Measure Before Keeping or Dropping

Review table:

| Index | Query shape supported | Read improvement | Write/index cost | Decision |
| --- | --- | --- | --- | --- |
| `uq_orders_tenant_order_id` | Q3 + uniqueness | Exact lookup | Moderate | Keep for invariant |
| `idx_orders_list_by_status_time` | Q1 | p95 listing drops per benchmark | Higher insert/update/status churn | Keep if benefit meets goal |
| `idx_orders_by_customer_recent` | Q2 | Customer history cuts scan | Storage/maintenance | Decide by frequency |
| `idx_status_only` | No verified shape | Rarely picked by planner | Unnecessary write overhead | Deprecation candidate; investigate |

These assessments are illustrative; production decisions require **query/index usage metrics and business contracts**. A "low-read" index may still serve monthly reports or emergency jobs. Index usage stats are node-scoped and reset on restart, so verify your observation window.

### 10.2. Hidden Indexes for Testing Plans Where Supported

Where supported by MongoDB version, **hidden indexes** let you test planner impact before permanently dropping an index. You can hide a candidate index, monitor plans and read SLOs, and unhide quickly if regressions appear; however, **hidden indexes are still maintained on writes**, so hiding does not demonstrate the write-cost savings of dropping. Hidden indexes also cannot be applied to required indexes like `_id`. Always verify version/cluster behavior and rollback plans.

### 10.3. Index Builds and Replication

Building an index on tens of millions of documents consumes CPU, disk, and memory, competing with live traffic and affecting replication/backups. You should:

- Forecast space growth and resource bounds before building.
- Schedule maintenance/rollout windows matching SLOs and traffic.
- Monitor progress, slow queries, locks/concurrency, and replication lag.
- Ensure indexes build properly across replica sets/shards.
- Never have every Java app instance build the same index on boot.
- Assign an owner and rollback plan in case the build fails or p99 spikes.

### 10.4. Sharding and Indexing Are Different

A shard-targeted query hits only relevant shards, while a query lacking the shard key can scatter-gather across all shards despite local indexes. **Shard key design** governs data distribution and scale, which cannot be fixed by adding compound indexes later. Query inventories should record whether queries supply enough shard key predicates for targeted routing, shard hot spots, and cluster-wide sorts/aggregations.

### 10.5. Indexing Is Part of Schema Migration

Changing from filtering `tenantId` alone to filtering `tenantId,status,createdAt` may require:

~~~text
Application query contract change
   -> create new index in advance
   -> verify index ready/usable
   -> canary code route
   -> measure plan / p95 / write cost
   -> remove obsolete index only after evidence
~~~

Do not deploy new queries while indexes are still building without latency headroom, and do not drop old indexes the moment a candidate is built without canarying and rollback readiness.

## 11. Cassandra: Partition Keys and Clustering Keys Are the Primary "Indexes"

Cassandra **does not optimize primarily by adding secondary indexes for every query** as some RDBMS setups do. Table design normally starts from **queries and partition distribution**. A primary key consists of:

- **Partition key**: determines which nodes/replicas store the data; queries providing the full partition key usually avoid cluster-wide scans.
- **Clustering columns**: sort rows within a partition and support range/ordering predicates within order constraints.

### 11.1. Example Query: "20 Newest Orders for a Customer in a Month"

~~~sql
CREATE TABLE commerce.orders_by_customer_month (
    tenant_id text,
    customer_id text,
    order_month text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

Matching query:

~~~sql
SELECT order_id, created_at, status, total_minor
FROM commerce.orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND order_month = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 20;
~~~

**Rationale:** `tenant_id,customer_id,order_month` identify the partition; `created_at` is the leading clustering column ordered descending; `order_id` breaks ties on identical timestamps. Reading the top 20 within one partition can be far more efficient than filtering across all Orders globally. Range predicates must respect Cassandra CQL rules for clustering columns and the exact schema.

### 11.2. Why Include `order_month`?

A huge customer can accumulate tens of millions of events/Orders over years. Partitioning by `(tenant,customer)` without a time bucket can grow into a **wide partition** that strains repairs, compactions, and reads. Adding `order_month` bounds partition growth by period, shifting responsibilities onto the application:

- Multi-month queries must query multiple partitions without automatic global sorting.
- A Java aggregator must merge and limit results with deadlines and concurrency caps.
- Pick month/week/day buckets based on skew, rows/bytes per partition, and query frequency.
- Do not make buckets too narrow if queries routinely span many months, causing excessive read fan-out.

This is a **data model** trade-off, not something solved by "adding an index to fix a hot partition."

### 11.3. A Query Without a Partition Key Signals a Mismatched Access Pattern

~~~sql
-- Want all Orders with status='PAID' across all tenants:
SELECT * FROM commerce.orders_by_customer_month
WHERE status = 'PAID';
~~~

On the schema above, this query omits the partition key. CQL may reject it or force indexing/`ALLOW FILTERING` unsuitable for high volume; never treat `ALLOW FILTERING` as a performance optimization. If the business truly needs "Orders by status system-wide," consider a **dedicated query table** keyed by tenant/status/time or an analytics/search system with an explicit freshness contract. Do not shoehorn `status` into the primary key of the history table if doing so breaks existing queries.

### 11.4. Denormalization Is a Controlled Choice

~~~text
Authoritative Order event
       |
       +-- orders_by_id
       +-- orders_by_customer_month
       +-- orders_by_status_month
       |
       v
  each table supports a specific query pattern
~~~

This is a common Cassandra pattern: **multiple tables serving distinct queries**. However, each table increases write amplification and **consistency/reconciliation complexity**, especially when a projector fails mid-write. Require stable operation IDs, source versions, idempotent writes, outbox/CDC, and freshness definitions; never assume multi-table writes form an atomic distributed transaction by default.

### 11.5. Overly Simple Partition Keys Also Carry Risk

If every Order uses `tenant_id` alone as the partition key, one big tenant concentrates all traffic and storage into one hot partition/key. Using random hashes to scatter writes forces customer/month queries to fan out everywhere and loses natural sort order. Design partition keys from **query patterns + load distribution + partition size**, not merely the highest-cardinality field.

## 12. Cassandra Secondary Indexes and SAI Do Not Replace Query-Driven Modeling

Cassandra variants and managed offerings support different secondary indexing mechanisms. **Storage-Attached Index (SAI)** in Apache Cassandra 5.x and compatible distributions supports filtering on non-primary-key columns, yet capabilities, query restrictions, predicate combinations, costs, and consistency vary by version/implementation. Never assume every Cassandra 4.x/5.x or cloud deployment behaves identically.

### 12.1. Example Using SAI After Confirming Environment Support

~~~sql
-- Example for Cassandra deployments supporting SAI:
CREATE CUSTOM INDEX IF NOT EXISTS orders_by_status_sai
ON commerce.orders_by_customer_month (status)
USING 'StorageAttachedIndex';
~~~

This index can help certain selective queries, yet **does not automatically provide global newest-first ordering across tenants**, does not act as an atomic global secondary key, and carries build/write/compaction/repair costs specific to the engine. Inspect query plans/tracing and evaluate cardinality; a common predicate like `status` may match huge row sets and fail top-20 requirements.

### 12.2. `ALLOW FILTERING` Is Not a Performance Feature

~~~sql
SELECT * FROM commerce.orders_by_customer_month
WHERE total_minor >= 1000000 ALLOW FILTERING;
~~~

`ALLOW FILTERING` lets Cassandra run queries requiring post-filtering that can be very expensive; it does not convert a non-partition query into an indexed lookup. It can look fast on tiny test data while causing unbounded scans in production across many partitions/rows. Audit query contracts/schemas; for critical queries, build dedicated query tables/materialized projections or verified indexes.

### 12.3. Index Cardinality and Read Patterns

An SAI on a boolean `archived` flag or low-cardinality `status` typically matches many rows; never assume "indexed ⇒ few bytes." On a high-cardinality field queried infrequently, an index can cut filtering work while still costing writes. Reading the **right partition** with clustering bounds is often cheaper than relying on secondary indexes over an unaligned table. Measure node CPU, read latency, SSTable scans, tombstones/compactions, and hot partitions together.

### 12.4. Be Careful with Lightweight Transactions and Batches

Indexed key lookups do not replace **LWT `IF NOT EXISTS`/`IF version=?`** when business invariants require uniqueness or conditional mutations. An index does not prove an event was written once; code must inspect `[applied]`, attach operation IDs, and handle ambiguous timeouts. Cassandra `BATCH` neither provides cluster-wide indexing nor substitutes for good data modeling.

### 12.5. Test Skew and Tombstones

A Cassandra table with partitions containing hundreds of tombstones performs differently from a clean table even with identical keys and queries. TTLs, deletes, compaction, repairs, and GC grace policies affect p99. When benchmarking schemas, include **active, expired, and deleted** data, multi-month partitions, and hot customers—not just 100 newly inserted rows. Never lower `gc_grace_seconds` blindly to "speed things up" without assessing resurrection/repair risks.

## 13. Cassandra Java: Preparing Queries with Full Partition Keys

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

PreparedStatement recentByCustomer = session.prepare("""
    SELECT order_id, created_at, status, total_minor
    FROM commerce.orders_by_customer_month
    WHERE tenant_id = ?
      AND customer_id = ?
      AND order_month = ?
      AND created_at >= ?
      AND created_at < ?
    LIMIT 20
    """);

BoundStatement query = recentByCustomer.bind(
    authorizedTenantId,
    customerId,
    orderMonth,
    Instant.parse("2026-10-01T00:00:00Z"),
    Instant.parse("2026-11-01T00:00:00Z"));

ResultSet rows = session.execute(query);
List<String> ids = new ArrayList<>();
for (Row row : rows) {
    ids.add(row.getString("order_id"));
}
~~~

This example assumes `session` is a DI-managed `CqlSession`, `orderMonth` is a validated partition bucket, `authorizedTenantId` comes from the verified principal, and data within one partition/range satisfies the query. Production needs input validation, deadlines, SLA-aligned consistency levels, and full row mapping. `LIMIT 20` caps rows **returned**, not server work if partitions, tombstones, or index paths are unfavorable.

### 13.1. Multi-Partition Reads Require Bounded Merging

An API returning "20 newest events across 3 months" typically queries three partitions. Java can issue these requests asynchronously **with tight concurrency bounds and deadlines**, then merge by `createdAt,orderId`. Never pull entire partitions and sort 1 million rows in the JVM. If the pattern is very hot, consider a wider bucket or dedicated read model.

### 13.2. Prepared Statements Do Not Fix Partition Design

Prepared CQL enables safe parameter binding and avoids repeated parsing overhead, yet it does not turn `ALLOW FILTERING` into an indexed seek. Fix the schema or query shape whenever queries lack full partition keys or scan broadly.

### 13.3. Bounded Tracing for Execution Inspection

Cassandra tracing and metrics reveal coordinator/replica calls, latency, tombstones, and read/compaction behavior. Tracing carries overhead and can expose sensitive metadata; enable only via policy/sampling in approved tests or canaries. Never trace every production request and treat it as a neutral benchmark, as tracing itself adds load.

### 13.4. Do Not Use Cassandra as a Search Engine Just Because Secondary Indexes Exist

"Fuzzy title contains," global relevance ranking, multi-language full-text, and vector similarity have different contracts from `SELECT ... WHERE partition_key = ?`. When business requirements call for search, feed a search/graph/vector subsystem from the source. **That index/projection provides candidate suggestions**, not the source of truth for Orders, payments, or ACLs.

## 14. Redis: Key Design Instead of the "Add a Secondary Index" Habit

Redis is normally accessed by known keys. `GET/SET/HGET` on a key is fast, yet cannot answer "top 20 Orders for a customer by time" without a **lookup-supporting structure**. Redis does not automatically build B-trees over fields inside JSON or Hash values; multi-attribute queries require materialized Sets/Sorted Sets or Redis Query Engine/RediSearch where supported.

### 14.1. Q6: Exact Lookup of a Session or Order Cache

~~~text
GET commerce:orders:shop-a:O-101:summary
GET commerce:sessions:shop-a:session-123
~~~

The application knows the **full key**, so no extra index on `orderId` is needed. Actual cost comes from network RTT, serialization, TLS, connection/pool/server latency, eviction, and cluster routing. Adding a ZSET just to locate an already-known key adds no value while creating write amplification.

### 14.2. Q7: Top 20 Newest Orders per Customer

Given requirements:

~~~text
tenant=shop-a
customer=C-77
sort createdAt descending
limit=20
~~~

A Sorted Set structure fits:

~~~text
ZSET key:
  commerce:orders:shop-a:customer:C-77:by-created

member = orderId
score  = createdAt epoch milliseconds
~~~

Commands to maintain and read:

~~~text
ZADD commerce:orders:shop-a:customer:C-77:by-created 1791000000000 O-101
ZADD commerce:orders:shop-a:customer:C-77:by-created 1791000000500 O-102

ZRANGE commerce:orders:shop-a:customer:C-77:by-created 0 19 REV
~~~

`ZRANGE ... REV` is modern Redis syntax; older clients/versions may use equivalent `ZREVRANGE` for rank ranges. Redis scores are IEEE 754 doubles, so current epoch millisecond timestamps fit safely within exact integer precision; nanosecond timestamps or large composite scores require checking precision limits. **Members sharing the same score are ordered lexicographically**, not automatically by arbitrary business keys unless tie-breakers/cursors are designed intentionally.

### 14.3. A Sorted Set Is an Index Maintained by Writes

~~~text
OrderCreated(authoritative source)
     |
     +-- write Order document at source
     |
     +-- update Redis hash cache
     |
     +-- ZADD orderId into customer's sorted set
     |
     +-- on delete/reassignment -> ZREM old member
~~~

Sorted Sets make top-K reads convenient, yet add per-insert/delete work, memory, and synchronization overhead. If an Order is reassigned to another customer or canceled, the ZSET can retain stale members; enforce source-version checks, idempotent consumers, and repair. **Never add a ZSET and forget maintenance**—it is a read model with a full lifecycle.

### 14.4. Never Use `KEYS` for Hot-Path Searches

~~~text
KEYS commerce:orders:shop-a:*
~~~

`KEYS` scans the entire keyspace and can block/spike latency dramatically on large Redis instances; it is unsuitable for production search APIs. `SCAN` iterates incrementally with a cursor rather than acting as a selective search index; keys can mutate mid-scan, results can repeat without forming a snapshot, and clients still bear heavy iteration cost.

If an endpoint needs "all PAID Orders this week" while only having a key-value cache:

- Build a **materialized Set/ZSET** tailored to the query if lag is acceptable.
- Query the authoritative MongoDB/Cassandra store using proper indexes/schemas.
- Or use a suitable search/analytics backend.

Never invent ever-broader key patterns and call `SCAN MATCH ...` per HTTP request.

### 14.5. Choosing Redis Data Structures per Operation

| Query/operation | Candidate structure | Limits to weigh |
| --- | --- | --- |
| Exact Order summary | String/Hash by key | Cannot query by other fields automatically |
| Membership "has tag X?" | Set per tag / record | Memory and updates when tags change |
| Newest/top K IDs | Sorted Set | Score precision/tie-breakers, memory, maintenance |
| Rate limiting/TTL | Counter or Lua/per-key state | Atomicity and expiration; not a business ledger by default |
| Multi-field/relevance search | Redis Query Engine if available | Index memory, eventual updates, authorization |
| Event stream by ID/group | Redis Streams | Delivery/ACK/replay; not a secondary index query |

### 14.6. Redis Query Engine Is Not Present in Every Deployment

Where Redis Search/Query Engine is supported by edition and version, fields in JSON/Hashes can be indexed for full-text, numeric, tag, or vector queries. However, it is a **dedicated index subsystem** with its own mappings, memory/write costs, and query semantics; never assume plain Redis OSS `GET` supports `FT.SEARCH`. A high-relevance search hit is not proof of inventory, tenant permission, or current Order status; hydrate/verify against the source when business rules demand it.

### 14.7. Redis Cluster and Hash Tag Notes

In Redis Cluster, keys distribute across hash slots. If a Lua script or transaction must update both an Order hash and a ZSET together, multi-key operations must target the same slot, for example:

~~~text
commerce:{shop-a:C-77}:orders
commerce:{shop-a:C-77}:orders-by-created
~~~

Hash tags must balance atomic multi-key access against load distribution; putting all orders under one `{shop-a}` tag risks a hot slot. Sharing a hash slot never creates a transaction spanning MongoDB and Redis. When a ZSET acts as a projection, update it via idempotent event consumers and verify freshness rather than assuming synchronous parity with the source.

## 15. Redis Java: Exact Keys and Sorted Sets for Specific Queries

Lettuce sync example (for an imperative application):

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

// redisClient is DI-managed across the application lifecycle.
try (StatefulRedisConnection<String, String> conn =
         redisClient.connect()) {

    RedisCommands<String, String> redis = conn.sync();

    String zsetKey =
        "commerce:orders:" + authorizedTenantId
        + ":customer:" + customerId + ":by-created";

    List<String> ids = redis.zrevrange(zsetKey, 0, 19);
    // 1. Reconcile current state at Order authority if needed.
    // 2. Batch-fetch DTOs by IDs (no N+1).
    // 3. Enforce tenant, status, and permissions.
    // 4. Preserve ZSET order, dropping stale/denied items.
}
~~~

`redisClient` should be a long-lived singleton, never created per request; opening a connection inside `try` here merely illustrates scoped usage, whereas production pooling/sharing depends on workload and Lettuce connection semantics. `authorizedTenantId` and `customerId` must be validated and safely encoded as key segments; never let clients inject full keys or raw Redis commands.

`zrevrange` returns IDs; it does not prove Orders still exist, are authorized, or retain the status implied by the score. If the Redis ZSET is a cache/projection and the Order source deleted a record, **filter out the stale item**, emit metrics, and enqueue repair. Never treat ZSET membership as proof that an Order or payment committed.

### 15.1. Idempotent ZSET Updates per Member

~~~java
long createdAtMillis = createdAt.toEpochMilli();
redis.zadd(zsetKey, createdAtMillis, orderId);
~~~

Repeating `ZADD` with the same member/score is idempotent on the final member value, unlike `INCR`. However, if an older event arrives after a newer one and changes the member's score, state can regress. Use `sourceVersion`/expected-version guards or ordered consumer/repair logic; a blind `ZADD` does not guarantee monotonicity. When a customer changes, `ZREM` from the old index and `ZADD` to the new one with recoverable synchronization.

### 15.2. Counting and Score-Based Pagination

`ZCARD` returns member count in the ZSET, not valid Orders at the source if the ZSET is stale. `ZCOUNT` counts within a score range in the ZSET, not SQL counts over arbitrary business predicates. For keyset cursors, combine score and member tie-breakers in a stable order; never store only the last score when members can tie, or items can be duplicated or skipped.

### 15.3. Cost of Materialized Indexes

If each Order belongs to 5 ZSETs (by customer, status, category, time), one mutation updates 5 structures. Numerous Sets/ZSETs plus TTL/repair add memory, churn, and operational work. Build a **query benefit vs maintenance cost** table just as with MongoDB. For a query run once a day, a batch export from the source may be far cheaper than maintaining a real-time Redis index.

## 16. Neo4j: Indexes Locate Starting Nodes; Traversals Follow Edges

Neo4j queries normally consist of two stages:

1. **Locate** an initial node or node set via label+property predicates.
2. **Expand** across relationships to find neighbors/paths, filter, and aggregate.

An index on `Order.orderId` speeds up step 1, yet if step 2 traverses millions of relationships from a hub node, the bottleneck remains. Always inspect both **query plans and graph degree distributions**.

### 16.1. Exact Lookups via Unique Constraints

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

A composite uniqueness constraint (where supported by version/edition) creates an underlying index for exact lookups; **do not add a redundant range index on the same fields without cause**. Query:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status AS status, o.createdAt AS createdAt;
~~~

With matching predicates and parameter types, the planner can use an index seek instead of a label scan. **Constraints protect uniqueness** beyond speeding reads, so never drop them for low read counts. Neo4j editions and versions vary in constraint and composite-index support; verify before migrating.

### 16.2. Range Indexes for Range and Equality Predicates

~~~cypher
CREATE RANGE INDEX order_status_created IF NOT EXISTS
FOR (o:Order)
ON (o.status, o.createdAt);
~~~

Candidate query:

~~~cypher
MATCH (o:Order)
WHERE o.status = $status
  AND o.createdAt >= $from
  AND o.createdAt < $until
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

The index helps locate matching nodes, yet the planner will not always avoid a `Sort`: index order guarantees, data types, projections, and Neo4j versions determine plan behavior. In multi-tenant systems, never drop `tenantId` from predicates just to hit a seemingly faster index; correctness and ACLs take precedence. If this is a hot query, evaluate an index starting with `tenantId` or an aligned query model and measure.

### 16.3. Graph Indexes Do Not Replace Good Traversal Paths

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
-[:PLACED]->(o:Order)
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

An index on `Customer(tenantId,customerId)` locates the customer; from there the query traverses `PLACED` edges. If a customer is a supernode with a million Orders, evaluate data/relationship modeling, time buckets, precomputed latest edges/read models, or bounded query paths. Adding an index on `Order.createdAt` **does not automatically fix hub traversals**, because the planner may choose a different start node; check `PROFILE`.

### 16.4. Text, Full-Text, and Range Indexes Have Different Semantics

Neo4j offers several index types depending on version and edition:

| Type | Example use case | What not to assume |
| --- | --- | --- |
| Range index | Equality/range on indexed properties | Fuzzy natural-language ranking |
| Text index | Certain string predicates like contains/ends-with per version | Full-text analyzers/relevance |
| Full-text index | Token search, analyzers, relevance ranking | Authoritative business existence/ACL truth |
| Point index | Geospatial point predicates | Arbitrary scalar string queries |
| Vector index | Nearest-neighbor embeddings per index/version | Business correctness or deterministic exact match |
| Uniqueness constraint | Unique business keys, index-backed lookups | Cardinality limits on graph relationships |

For Vietnamese text search, select appropriate analyzers, tokenization, and normalization and inspect query plans/relevance; a plain text index is not a full-text index. In many releases, full-text and vector indexes are queried via dedicated procedures/syntax; never write `MATCH WHERE property = ?` assuming a vector index will be used.

## 17. Neo4j: Reading `EXPLAIN`, `PROFILE`, and DB Hits

`EXPLAIN` shows the estimated execution plan **without running the query**. `PROFILE` executes the query and collects runtime stats, which can create load; use only in controlled environments, especially for writes or large traversals.

~~~cypher
EXPLAIN
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status;
~~~

~~~cypher
PROFILE
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status;
~~~

### 17.1. Plan Operators to Watch

| Operator/metric | Meaning | Action |
| --- | --- | --- |
| `NodeIndexSeek` | Locates nodes via index bounds | Check indexed property and estimated vs actual rows |
| `NodeUniqueIndexSeek` | Seek via unique constraint/index | Fits exact business key lookups when available |
| `NodeByLabelScan` | Scans all nodes with a label | Not necessarily wrong if the label has few rows |
| `AllNodesScan` | Scans entire graph | Investigate immediately for selective queries |
| `Expand(All)` / `Expand(Into)` | Traverses relationships | Check fan-out/hub nodes and filters |
| `Filter` | Post-access filtering | Consider pushing predicates into node lookups if valid |
| `Sort` / `Top` | Sorts / picks top results | Check pre-sort row count and memory |
| `DB Hits` | Storage accesses per operator | Identify dominant cost stages |
| `Rows` | Rows flowing out of operator | Spot traversal/cardinality explosions |

Operator names can vary across Neo4j versions, runtimes, and planners. **DB Hits are not milliseconds**; a plan with fewer hits can still be slower due to computation, network, or locks. Measure both JVM/DB latency and memory.

### 17.2. An Index Seek Cannot Rescue Unbounded Expansion

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH p = (c)-[*1..5]-(other)
RETURN p;
~~~

Even when finding `c` via an index is instant, variable-length traversals can explode paths exponentially. Bound relationship types/directions, depth, constraints, label predicates, and output size, or rethink the query model—**do not just index every node property**.

### 17.3. Avoid Functions on Properties When Possible

~~~cypher
// Can hinder the planner from using string index bounds as desired:
MATCH (p:Product)
WHERE toLower(p.sku) = toLower($sku)
RETURN p;
~~~

One approach is storing a normalized `skuNormalized` on write, indexing it, and querying equality with matching types/collation. This is a **data migration/validation** that must protect uniqueness and tenant rules; never alter identifier semantics merely to achieve an index seek.

### 17.4. Graph Queries Must Enforce Tenant Scope

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId
LIMIT 20;
~~~

Never omit tenant filters just because `PROFILE` shows fewer DB hits; dropping scope risks returning another tenant's data. If corrupt data introduces cross-tenant edges, enforce scope on both source and target nodes before returning results. A query with `LIMIT` and no deterministic `ORDER BY` does not guarantee "the 20 newest Orders."

## 18. Neo4j Java Driver: Measuring Plans and Bounding Reads

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;
import java.util.Map;

String cypher = """
    PROFILE
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })
    RETURN o.status AS status
    """;

try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    ResultSummary summary = session.executeRead(tx -> {
        var result = tx.run(cypher, Map.of(
            "tenantId", authorizedTenantId,
            "orderId", orderId));
        return result.consume();
    });
    if (summary.hasProfile()) {
        var profile = summary.profile();
        long dbHits = profile.dbHits();
        // Record internal telemetry; never expose raw PROFILE
        // to end users; inspect plans per driver/server version.
    }
}
~~~

`driver` is a long-lived singleton managed across the application lifecycle. `ResultSummary.profile()`/`dbHits()` illustrate performance inspection in modern Neo4j Java Drivers; exact support depends on driver/runtime versions. `PROFILE` **executes the query**, so never leave `PROFILE` inside ordinary production handlers; enable only for approved tests or diagnostics. While a read-only `PROFILE MATCH` does not mutate, `PROFILE CREATE/SET/DELETE` **writes data**—never run it just to "inspect a plan."

### 18.1. Regular Reads Do Not Need `PROFILE`

~~~java
String readCypher = """
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })
    RETURN o.status AS status
    """;

String status = driver.executableQuery(readCypher)
    .withParameters(Map.of(
        "tenantId", authorizedTenantId,
        "orderId", orderId))
    .withDatabase("neo4j")
    .execute()
    .records()
    .stream()
    .findFirst()
    .map(record -> record.get("status").asString())
    .orElse(null);
~~~

This uses `Driver.executableQuery` on supported Neo4j Java Driver versions. Real systems must distinguish **missing Order**, **DB error**, and **Order belonging to another tenant**, enforce cardinality limits, verify uniqueness constraints, and handle nullable statuses. Never use `findFirst()` to mask duplicate Order business keys: if 1 row is expected, enforce and test the uniqueness constraint.

### 18.2. Do Not Blindly Index Every Relationship Type

Graph traversals are tuned primarily by choosing selective start nodes, direction, and types. Traversing `PLACED` from selected Order IDs can perform well without separate indexes on every relationship; relationship indexes help when queries **filter on relationship properties** or locate start nodes/edges via supported predicates. Inspect DB hits before creating any relationship index.

## 19. Full-Text, Vector, and Hybrid Indexes: Candidate Retrieval, Not Business Truth

Applications often expand into capabilities like:

~~~text
Search products by Vietnamese description.
Find similar products using embeddings.
Combine lexical score and vector similarity.
Suggest top K items related to this customer.
~~~

These are no longer exact key lookups. MongoDB Search/Atlas Search, Neo4j full-text/vector indexes, Redis Query Engine, or dedicated search stores like Elasticsearch/OpenSearch have different indexing, analyzer, ANN, and ranking semantics from B-trees or Cassandra partitions.

### 19.1. Vector Indexes Must Measure Recall@K and Latency

Approximate nearest-neighbor (ANN) search can miss true nearest neighbors. Tuning index parameters for lower latency can degrade **Recall@K**, while adding indexes or higher-dimensional embeddings raises RAM and build costs. A minimal benchmark needs:

- Query set and ground truth for exact nearest neighbors.
- Recall@K, p95/p99, memory footprint, and index build time.
- Results across data sizes and query distributions.
- Ranking quality if using rerankers/hybrid fusion (such as NDCG@K).
- Freshness lag for embedding/model versions and index updates.

Never use `topK cosine=0.92` as proof that a product is in stock or authorized for the user. Search indexes perform **candidate retrieval**; permissions and inventory truth live in the authoritative store.

### 19.2. Full-Text Indexes Depend on Analyzers

A full-text index configured with an English tokenizer does not automatically handle Vietnamese diacritics, compound words, synonyms, stopwords, case folding, code identifiers, or SKUs. A query can run fast yet still deliver **poor search quality**. Test real query suites, precision/recall, and separate exact identifier lookups from fuzzy retrieval. Never boost relevance metrics by dropping tenant/ACL filters.

### 19.3. Hybrid Search Adds Overhead

Combining BM25 and vector search via rank fusion typically fetches multiple candidate sets, merges/reranks, checks authorization, and hydrates source records. Raising `topK` to "improve recall" increases CPU, network, payload, and tail latency. Enforce candidate budgets, per-backend deadlines, and measure explicitly:

~~~text
Total search p99
  = lexical retrieval
  + vector retrieval
  + fusion/rerank
  + authoritative verification
  + serialization/network/queue
~~~

Branches can run concurrently, so this lists **components to measure**, not an arithmetic sum when parallelized. The goal is separating where index tuning helps from where business validation or I/O dominates.

### 19.4. Index Lag Must Not Masquerade as NotFound

If the MongoDB Order source committed while a search projection has not yet refreshed/reindexed, a search miss does not prove the Order does not exist. Conversely, if the index returns a revoked record, never authorize an action solely from a high score. This **correctness vs performance** boundary must never be compromised when adding or altering indexes.

## 20. Meaningful Benchmarks: Workloads, Baselines, and A/B Testing

Performance must be verified with **reproducible metrics**. A far more meaningful claim than "it felt faster after adding an index" is:

> *On the same 20-million-Order dataset, skewed tenant distribution, and 80% read–20% write mix, query shape Q1 reduced server p95, HTTP p99, and examined docs at load X; write throughput did not degrade past budget, and storage/index footprint remained within limits.*

### 20.1. Build a Representative Workload

Never benchmark a single query input:

~~~text
Tenant distribution:
  1% tenants account for 65% Orders.
  Others are small.

Order status distribution:
  PAID: 65%, NEW: 20%, CANCELLED: 10%, OTHER: 5%.

Query mix:
  50% Q1 list by status/date
  20% Q2 customer history
  20% Q3 exact lookup
  10% dashboard/report query

Write mix:
  Inserts plus status transitions and backfills.
~~~

This is an **illustrative fixture**; substitute approved distributions reflecting your real system. Include multiple time spans, hot/cold partitions, small/large records, missing fields, tombstones, and cross-tenant cases. An index that excels on uniform random data can fail under heavily skewed production traffic.

### 20.2. Hold Other Factors Constant

| Factor | Risk if changed simultaneously |
| --- | --- |
| Server/driver versions | Planner/runtime changes obscure index impact |
| Hardware/CPU/memory/storage | Cache/I/O differences create artificial gaps |
| Connection pools/concurrency | Differing queue waits mask execution time |
| Data size/distribution | Index selectivity shifts |
| Replication/sharding | Routing/quorum/replica latency differs |
| Query shape/limit/projection | No longer measuring the same operation |
| Warm cache/plan cache | First-run vs steady-state are incomparable |
| Background compaction/index builds | Distort p99 and write latency |
| Read/write concern | Trading durability/consistency for speed alters the contract |
| JVM/GC/JIT | Warm-up/runtime state skews latency |

Never compare a `limit 20` query against an old `limit 200` query. Never compare reading a fresh primary against reading a stale secondary and credit the index for the speedup. **Identical business results** are prerequisite before comparing timing.

### 20.3. What a Baseline Record Should Capture

Sample record:

~~~yaml
experimentId: order-index-q1-2026-11
queryShape: Q1
dataset:
  orders: 20000000
  hotTenantShare: 0.65
  activeOrderRatio: 0.20
runtime:
  jdk: 21
  applicationInstances: 4
  requestConcurrency: 100
controls:
  tenantAuthorization: enabled
  queryLimit: 30
  readConcern: "unchanged across variants"
  warmup: "recorded separately"
measures:
  - http_p50_p95_p99_ms
  - db_execution_p95_ms
  - docs_and_keys_examined
  - pool_wait_p99_ms
  - cpu_and_disk_io
  - index_storage_bytes
  - write_p95_p99_ms
  - error_timeout_rate
~~~

This describes a **planned experiment**, not observed data. Store raw counts/histograms, time windows, system configs, and comparable labels; avoid polished dashboards that cannot be reproduced.

### 20.4. Measure p95/p99, Not Just Averages

If 99 out of 100 requests take under 20 ms while the 100th takes 3 seconds, averages hide critical tail latency. A new index can improve p50 while hurting p99 via write contention, index builds, or cold caches. Measure:

- Request rate/concurrency and errors/timeouts.
- End-to-end p50/p95/p99.
- DB execution time and plan-dependent stats.
- Queue waits in the Java driver and server.
- Time to first result vs full stream completion.
- Memory/GC/index size/disk I/O.
- Per-tenant/per-query-shape distributions per privacy policy.

Never define an SLO by an average alone. If an endpoint serves multiple query shapes, a blended p95 can also hide a regression on a lower-traffic yet critical Q2 shape.

### 20.5. Time Breakdown: Network and Driver Pools Are Absent from Server Explains

~~~text
HTTP request
   |
   +-- authentication/authorization
   +-- queue for DB connection
   +-- network request to DB
   +-- DB query execution (EXPLAIN-like scope)
   +-- network response / cursor batches
   +-- DTO mapping / serialization
   +-- HTTP response
~~~

If server execution drops from 50 ms to 10 ms while pool wait stays at 400 ms, API p99 barely moves. Inspect **latency-breakdown traces** to see whether indexes are not the primary bottleneck or a secondary bottleneck exists.

### 20.6. Weigh Total Cost by Workload Volume

An index speeding reads while slowing writes:

~~~text
Before:
  Q1 read p95 = 400ms
  Write p95   = 12ms
  Extra index storage = 0

After candidate:
  Q1 read p95 = 35ms
  Write p95   = 17ms
  Extra index storage = 9GB
~~~

These are **hypothetical numbers**. At 20,000 Q1 reads/s and 200 writes/s, the trade-off may be worthwhile; at 2 reads/day and 50,000 writes/s, it likely is not. Also evaluate correctness, cluster capacity, cost, replication lag, backup/recovery, and growth forecasts instead of optimizing a single request in isolation.

### 20.7. Benchmark Reads Without Forgetting Writes

A new index adds work to:

- Inserts (extra index entries).
- Updates to indexed fields (relocating entries).
- Deletes and TTL cleanups.
- Compaction/repairs (engine-dependent).
- Replication/log shipping and recovery.
- Backup/restore.
- Hot key/partition churn.

Shaving 5 ms off reads is not worth pushing checkout write p99 up by 2 seconds via write amplification. **Monitor competing workloads** rather than testing one query in an empty system.

## 21. Data-Driven Decisions: Candidate Index Scorecard

A scorecard should capture evidence across four dimensions:

| Dimension | Question | Example evidence |
| --- | --- | --- |
| **Query benefit** | Do scans/sorts/DB hits drop? | Explain/PROFILE/traces + p95/p99 |
| **Write/storage cost** | Added IO/disk/memory/compaction? | Write load tests + size metrics |
| **Correctness/security** | Results, tenant scope, uniqueness intact? | Row-set diffs, ACL tests, CAS/idempotency |
| **Operations** | Safe to build, rebuild, recover, roll back? | Runbooks, canaries, capacity, alerts |

Never average four dimensions into a single "index score" when one dimension is a **hard requirement**. Dropping a unique index to speed up writes breaks business invariants even if combined read/write scores look prettier.

### 21.1. Sample Decision Matrix for Candidates

| Candidate | Primary query | Required evidence | Disqualifying findings |
| --- | --- | --- | --- |
| Mongo compound tenant/status/time | Top 30 newest Orders | Bounded IXSCAN, no heavy SORT, p95 drops | Write/index cost excessive, Q2 regression |
| Cassandra table keyed customer/month | Recent Order history | Targeted partition reads, bounded rows | Hot partitions or multi-month fan-out |
| Redis ZSET per customer | Top 20 Order IDs | Fast latency and controlled freshness | RAM/maintenance over budget, stale members |
| Neo4j unique identity | Exact Order node | Index seek, no broad scans, uniqueness | Never drop if invariant still needed |
| Neo4j range status/time | Status/date listing | PROFILE rows/DB hits drop | Traversal still dominates, planner skips index |

For each candidate, write a **falsifiable hypothesis**: "Creating index X will reduce examined docs and p95 for Q1 while keeping write cost within budget." After benchmarking, if data refutes the hypothesis, **do not keep the index merely because you already built it**.

### 21.2. From Query Shape to Index Proposal

~~~text
Q1: exact tenant+status, date sort
   -> Mongo compound equality+sort/range

Q2: recent customer events
   -> Cassandra partition(customer, month) + clustering(time)

Q3: exact Order ID
   -> Mongo unique index / Cassandra full PK / Neo4j unique key

Q4: Redis session by key
   -> key naming + TTL, NO extra secondary index

Q5: product graph traversal
   -> index start node ID + bound relationship expansion

Q6: fuzzy text/semantic retrieval
   -> text/vector search index, measure relevance and freshness
~~~

This **maps the illustrative examples**, not a universal classification for every schema. Real systems may choose different authoritative stores or read models. The key rule is that **every index has a specific query predicate/path behind it**, verified by plans and metrics.

## 22. Correctness, Multi-Tenancy, and Index Design Are Inseparable

Index optimization is a technical choice, yet altering queries just to hit an index can break security or results.

### 22.1. Tenant Filters Are Mandatory, Not an Optimization Toggle

Wrong:

~~~javascript
// May be faster, yet drops tenant scope:
db.orders.find({ orderId: "O-101" });
~~~

Correct for multi-tenant use cases:

~~~javascript
db.orders.find({
  tenantId: authorizedTenantId,
  orderId: "O-101"
});
~~~

Indexes should **serve mandatory predicates**, never tempt developers to delete them. Database `find` permissions on a collection do not isolate tenants automatically; `authorizedTenantId` must come from a trusted principal, and source authorization may also require object-level ownership/ACL checks.

### 22.2. Right Filters/Sorts Are Not Enough if Data Is Stale

A Redis ZSET or search index can return an Order ID already deleted in the MongoDB source. A 1 ms lookup does not make stale data right. When business logic requires current state, batch hydrate/verify from the authority with tenant and version checks before returning DTOs or acting. **Index freshness** is an explicit contract requiring lag metrics and repair.

### 22.3. Uniqueness Indexes Guard Against Concurrency Races

An application might run `findBySku` before `insert`, yet two concurrent writers both see "not found." A unique constraint on `(tenantId,sku)` is the guard against duplicates in MongoDB/Neo4j where appropriate. Cassandra may need LWT/partition-key identity; Redis needs atomic commands/scripts or a ledger. Never remove a unique constraint while changing read indexes unless an equivalent guard exists.

### 22.4. Indexes Do Not Enforce Business Transitions

A MongoDB compound index speeds up `find({status:"NEW"})`, yet does not stop an invalid `NEW -> PAID` transition without payment confirmation. Writers need conditional updates (expected status/version), idempotency, and transactions at the authoritative store. A Neo4j index does not guarantee only one `ASSIGNED_TO` relationship exists under concurrent writes; enforce domain invariants and locking protocols.

### 22.5. Query Normalization Must Preserve Semantics

Replacing `email` with `emailLower` for case-insensitive indexing alters comparison and uniqueness rules. Switching `createdAt` from string to Date changes sorting and filtering on legacy documents. Switching unit prices from decimals to integer minor units requires verified migration. Never treat these as mere performance tweaks; they are **schema/business migrations** requiring compatibility tests.

### 22.6. Never Expose EXPLAIN or Profilers on Public Endpoints

Raw plans can leak schema/field names, hints, cardinalities, predicate fragments, and sensitive metadata. Restrict diagnostic APIs to authenticated operators with redaction/retention; never add an unguarded `?explain=true` parameter for public users. Optimization must obey least privilege.

## 23. Controlled Index and Data Model Rollouts

Index creation must never be a random startup command run by every app instance. Creating, hiding, dropping, or rebuilding indexes contends for CPU/IO and alters query plans and write latency. A safe workflow:

~~~text
1. Query inventory + baseline
       |
2. Approve index proposal (owner, risk, cost)
       |
3. Create on staging / production-like data
       |
4. EXPLAIN/PROFILE + functional/tenant regression tests
       |
5. Benchmark mixed read/write workload
       |
6. Schedule production migration / capacity checks
       |
7. Build index with monitoring
       |
8. Canary application query changes
       |
9. Watch p95/p99, plan, write latency, lag, storage
       |
10. Decide keep / modify / rollback
       |
11. Review old indexes, remove only with evidence
~~~

### 23.1. Each Engine Needs Its Own Migration Strategy

| Engine | Common changes | Risks to monitor |
| --- | --- | --- |
| MongoDB | Create compound/partial index; collation; drop duplicate | Index build resource cost, planner regressions, write amplification, replication/sharding |
| Cassandra | New table keyed by query; SAI/index if supported | Backfill/CDC lag, wide partitions, tombstones, compaction, read-repair/replication |
| Redis | New ZSET/Set/search index | Memory, atomic updates, stale members, eviction, Redis Cluster slots, repair |
| Neo4j | Constraint/range/full-text/vector index | Build time, graph plan changes, traversal cost, constraints failing on duplicate data |

Creating a new Cassandra read-model table can require far more dual-write/backfill and reconciliation time than adding a MongoDB compound index. A Redis ZSET starts empty on deploy; bootstrap from the authoritative source, track versions, and apply concurrent changes during backfill. Creating a Neo4j unique constraint fails if the graph already contains duplicate nodes.

### 23.2. Expand → Backfill → Verify → Cutover → Contract

A rollout pattern for new queries/models:

1. **Expand:** create new indexes/tables/sets/constraints while old apps still run.
2. **Backfill:** copy historical data by source version in bounded chunks using idempotent writes.
3. **Catch up:** CDC/outbox consumers apply recent events to the target; block older events from overwriting newer versions.
4. **Verify:** compare unique IDs/counts/checksums, invariants, and tenant isolation; inspect query plans.
5. **Cutover:** canary traffic onto the new query/index/model, using feature flags if helpful.
6. **Observe:** latency, errors, p99, lag, write costs.
7. **Contract:** remove old paths only once all app versions/consumers have migrated and rollback safety is confirmed.

Never assume "100% backfill finished means ready" if the source keeps mutating during backfill. Use watermarks/cursors/CDC alignment and reconciliation for out-of-order events.

### 23.3. Guards Against Overwriting with Stale Projections

~~~text
Source Product version=102 -> projector updates Redis search list.
Late event Product version=101 arrives.

Unsafe:
  ZADD / SET blindly -> projection rolls back to v101

Safe:
  compare current sourceVersion and apply only newer
  (atomically within target where required)
~~~

With MongoDB conditional updates, Redis Lua, Neo4j transactions, or Cassandra LWT where appropriate, you can preserve monotonic versions at the target. Do not turn every cache update into a distributed transaction; define the consistency contract and repair from the source.

### 23.4. Rollback Does Not Always Mean Dropping the New Index Immediately

If a new query causes a regression, rolling back the application query path first is often safer than dropping an index while a cluster is busy. MongoDB hidden indexes (where supported) help test plan rollbacks, though hidden indexes still incur write/storage costs; a Redis ZSET can stay temporarily for reconciliation; a new Cassandra table may have retention rules before removal; a Neo4j constraint may protect uniqueness. Clean up only after the system stabilizes, with an owner and evidence.

### 23.5. Separate Migration Privileges from Runtime

Index/DDL operations should be run by a narrowly scoped, audited migration identity. Regular Java API readers/writers do not need `createIndex`, `DROP TABLE`, or Neo4j constraint privileges. Never "fix permission errors" at app startup by granting cluster-wide admin just to speed up queries.

## 24. Regression Testing Function, Execution Plans, and Load

Never write a single assertion like "after index p95 < 20ms." Absolute timing tests flake on CI machines and caches. Design three layers:

1. **Correctness tests:** results and authorization remain unchanged.
2. **Plan/access-path tests:** queries actually use the intended path in a controlled environment, adapted for version differences.
3. **Performance tests:** latency/throughput/resource distributions on sizable workloads, run outside the fast unit-test path.

### 24.1. JUnit 5: MongoDB Results Stay Identical with Index-Friendly Queries

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.junit.jupiter.api.Test;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;

class OrderQueryContractTest {
    private MongoCollection<Document> orders; // Testcontainer fixture.

    @Test
    void listingIsTenantScopedSortedAndBounded() {
        String tenant = "shop-test";
        Bson query = Filters.and(
            Filters.eq("tenantId", tenant),
            Filters.eq("status", "PAID"),
            Filters.gte("createdAt", Date.from(
                Instant.parse("2026-10-01T00:00:00Z"))),
            Filters.lt("createdAt", Date.from(
                Instant.parse("2026-11-01T00:00:00Z")))
        );

        List<Document> result = orders.find(query)
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")))
            .limit(30)
            .into(new ArrayList<>());

        assertTrue(result.size() <= 30);
        for (Document doc : result) {
            assertEquals(tenant, doc.getString("tenantId"));
            assertEquals("PAID", doc.getString("status"));
        }

        for (int i = 1; i < result.size(); i++) {
            Date before = result.get(i - 1).getDate("createdAt");
            Date after = result.get(i).getDate("createdAt");
            assertFalse(before.before(after));
        }
    }
}
~~~

**This is an illustrative contract test**; it does not yet prove tie-breaking when `createdAt` collides, zero-result cases, other statuses, or pagination. Fixtures should include other tenants, duplicate timestamps, and exact boundaries; application code must reuse the same query builder. This test does not guarantee index usage; it proves business outputs remain unchanged by optimization.

### 24.2. JUnit 5: Inspecting Execution Stats

~~~java
import com.mongodb.ExplainVerbosity;
import org.bson.Document;
import static org.junit.jupiter.api.Assertions.*;

Document explain = orders.find(query)
    .sort(Sorts.orderBy(
        Sorts.descending("createdAt"),
        Sorts.descending("_id")))
    .limit(30)
    .explain(ExplainVerbosity.EXECUTION_STATS);

Document stats = explain.get("executionStats", Document.class);
assertNotNull(stats);
assertTrue(((Number)stats.get("nReturned")).longValue() <= 30L);
~~~

This snippet lives **inside an integration test/harness** that already initializes `orders`, `query`, and test data—not a complete Java file. On sharded or SBE MongoDB versions, metric keys and stage trees can vary; checking `IXSCAN/indexName` needs a parser or version-pinned snapshot adapter. Never assert "always under 10ms" on a shared CI runner. Instead, performance gates report histograms and regressions in dedicated benchmark environments.

### 24.3. Test Plans Without Hardcoding One Operator Across All Versions

A MongoDB query may show `IXSCAN` on one engine and another plan wrapper on a newer version; Neo4j may report `NodeUniqueIndexSeek` or a newer operator. Verify the **intended property**: a bounded index access path on selective queries, reasonable rows/hits, and no massive sorts or scans. Assertions tied to exact JSON paths break easily on upgrades even when performance improves.

### 24.4. Negative Tests: The Index Does Not Help Other Queries

Create test cases:

~~~text
Q1: tenant + status + createdAt sort
Q1b: tenant only + createdAt sort
Q2: tenant + customer + createdAt sort
Q3: orderId exact, no tenant (must be rejected by API policy)
Q4: text regex unanchored on name
Q5: Mongo filter with type mismatch (Date vs String)
~~~

Report explains and results. A Q1 index can accelerate Q1, yet **must not be claimed to solve Q1b/Q2/Q4** if plans show otherwise. Q3 lacking a tenant is a **security negative test**: never optimize by dropping tenant validation.

### 24.5. Cassandra Tests: Proper Partitions and Month Boundaries

Verify:

- Full partition keys are always bound and validated.
- `order_month` matches the defined UTC/business timezone.
- Events near month-end are neither dropped, lost, nor duplicated.
- `LIMIT 20` enforces the defined order; multi-month merges are deterministic.
- Hot customers keep partition sizes and latencies within budget.
- For SAI: verify indexed filtering genuinely helps the targeted query; never cite `ALLOW FILTERING` as "index evidence."
- When source versions change, read models resist stale overwrites.

A 100-row test does not prove a schema survives 100 million rows. Run integration + load tests with skew and tombstones.

### 24.6. Redis Tests: Query Structures and Stale Members

- Exact `GET key` needs no scan.
- `ZREVRANGE` returns top K by score; test colliding timestamps for deterministic tie-breakers.
- When an Order is deleted or reassigned, projections `ZREM` properly and/or filter against the authority.
- Redis `SCAN MATCH` is not used as a guaranteed paginated search endpoint.
- Redis Cluster multi-key updates share hash slots or use eventual projection protocols.
- ZSET members are never used as payment/permission proof.

### 24.7. Neo4j Tests: Locating Nodes and Traversal Explosions

Using fixtures with many small customers and one supernode:

1. Exact Order ID queries use appropriate indexes/constraints.
2. 1-hop traversal measures rows and DB hits.
3. Unbounded multi-hop queries demonstrate expansion risk.
4. Restrict tenants, edge types, and depth; compare `PROFILE` before and after.
5. Create constraints on duplicate lab data to observe failures; never rely on index creation to silently "pick one duplicate" and bypass integrity.

### 24.8. Fault Tests During Builds and Migrations

~~~text
T0 old application, old index available.
T1 start building candidate index/read model.
T2 inject write load + one backend slowdown.
T3 verify old query path still correct.
T4 candidate ready; canary new query path.
T5 compare p99, write latency, errors, source/version lag.
T6 roll back query path on regression.
T7 reconcile/rebuild projection as needed.
~~~

Never run destructive fault injection or drop production indexes without approval. Run fault tests in topology-matched staging with clear permissions, backups, and rollbacks.

## 25. Anti-Patterns to Catch in Code Review

### 25.1. "Create an Index on Every Field"

~~~javascript
db.orders.createIndex({ status: 1 });
db.orders.createIndex({ customerId: 1 });
db.orders.createIndex({ tenantId: 1 });
db.orders.createIndex({ createdAt: 1 });
db.orders.createIndex({ totalMinor: 1 });
~~~

Five single-field indexes inflate write cost without optimally supporting Q1's filter and sort. **Ask which query shape uses each index** and check plans before keeping any.

### 25.2. "A Compound Index Means All Fields Are Indexed Equally"

`{a:1,b:1,c:1}` is not equivalent to every permutation; a query filtering only `c` cannot leverage the leading prefix efficiently. Understand field order and index bounds.

### 25.3. "Always Put the Most Selective Field First"

This ignores equality/sort/range rules, index reuse, and data skew. Never order fields using a single heuristic; compare ESR/ERS, prefix queries, selectivity, and execution plans.

### 25.4. "If EXPLAIN Shows COLLSCAN, It's Definitely a Bug"

On tiny tables/collections or queries returning most documents, a full scan can beat an index scan followed by many `FETCH`es. The goal is **total cost**, not banning a stage name.

### 25.5. "If There Is an IXSCAN, It's Already Optimal"

An `IXSCAN` scanning 8 million keys to return 30 rows can still be a terrible plan. Inspect bounds, keys/docs examined, sorts, and latency.

### 25.6. "Add ALLOW FILTERING in Cassandra to Make Any Query Indexed"

`ALLOW FILTERING` does not fix partition/clustering models. It may pass on small test sets and hit a performance cliff under skew or wide partitions.

### 25.7. "Redis SCAN Is a Paginated Secondary Index"

`SCAN` iterates the keyspace without guaranteeing snapshots, filter order, or top-K business predicates. Model Sorted Sets/Sets, Query Engine if available, or query an appropriate store.

### 25.8. "Adding Indexes to Every Neo4j Property Fixes Variable-Length Queries"

When traversing a hub with millions of edges, the bottleneck is expansion and cardinality, not locating the start node. Constrain path patterns, degree, and result sizes.

### 25.9. "Drop Low-Usage Indexes Immediately to Save Disk"

An index might enforce uniqueness, serve periodic jobs, or serve reads on other shards/nodes. Check correctness, usage windows, rollbacks, and distribution rather than one day's counter.

### 25.10. "Speed Up by Dropping Tenant Filters or Weakening Consistency"

Removing `tenantId` filters, reading stale replicas, or weakening write concern for lower p95 **alters security and durability contracts**, rather than being an equivalent index optimization. If the business accepts stale data, state it explicitly—never hide it in benchmarks.

### 25.11. "Benchmarking One Request After Warm-Up Is Enough"

One request does not measure throughput, p99, queuing, write amplification, or hot-tenant regressions. Use mixed workloads, sufficient durations, and repeated runs.

### 25.12. "Index Extra Fields Just to Eliminate Every FETCH"

Covering queries help, yet bloated indexes raise write, disk, and memory costs. Measure actual `FETCH` cost rather than minimizing stage counts as an end goal.

### 25.13. "Force `hint` So the Planner Picks the New Index"

`hint` does not make an unsuitable index effective; it can cripple queries as data distributions shift. Use hints carefully in diagnostics, not by default in production.

### 25.14. "Faster Index Means More Accurate Answer"

Search/vector/Redis projections can be stale, ANN can miss neighbors, and graph relationships can be stale or unauthorized. For business decisions, verify at the authoritative source with proper transactions/conditional updates.

## 26. Hands-On Exercise: Proving Indexes Match Queries

You are given a Java platform with this data layout:

~~~text
MongoDB: commerce.orders
  - Order source-of-truth
  - 20 million documents (scale lab per resources)
  - tenantId, orderId, customerId, status,
    totalMinor, createdAt, version

Cassandra: commerce.orders_by_customer_month
  - Order history read model
  - partition/customer/time bucket

Redis:
  - commerce:orders:<tenant>:<orderId>:summary
  - optional customer Sorted Set index

Neo4j:
  (:Customer)-[:PLACED]->(:Order)
  (:Order)-[:ASSIGNED_TO]->(:Courier)
~~~

System requirements:

~~~text
API-A: GET /orders/{id}                   exact Order
API-B: GET /orders?status=PAID&date=...    top 30 newest
API-C: GET /customers/{id}/orders          top 20/month
API-D: GET /customers/{id}/couriers        graph traversal
API-E: GET /search?q=...                   full-text/optional
~~~

The numbers 20 million, 30, and 20 are **illustrative exercise parameters**, not a mandate to build a 20M-doc dataset if lab hardware is constrained. Scale down and clearly document extrapolation limits; proving production p99 requires an environment with matching load and distribution.

### 26.1. Task A — Build a Query Inventory

1. List at least 10 query shapes, not just endpoint names.
2. Record predicates, sorts, limits, projections, current sources, request frequencies, and SLOs.
3. Add variants: with/without status, hot/cold tenants, high/low-order customers.
4. Pick three priority shapes and justify their business impact.
5. Classify which queries require authoritative state and which tolerate eventual projections.
6. Verify every user-facing shape enforces tenant/ACL policies.

**Deliverable:** inventory table plus at least one query where **no new index is needed** because exact key access already exists or the bottleneck sits in the connection pool.

### 26.2. Task B — MongoDB Query/Index Alignment

1. Implement Q1: `tenantId + status + createdAt range + sort(createdAt DESC,_id DESC) + limit 30`.
2. Run `explain("executionStats")` on a skewed dataset; save `winningPlan, nReturned, totalDocsExamined, totalKeysExamined`.
3. Propose `{tenantId:1,status:1,createdAt:-1,_id:-1}`; explain why each field sits in that position.
4. Create the index in the lab; measure both cold and warm caches.
5. Test the variant **without status**; explain why Q1's index may not solve Q1b.
6. Test Q2 by customer; decide whether another index is needed.
7. Test an unanchored `$regex` and a type mismatch; avoid forcing a useless index.
8. Check whether the projection triggers `FETCH`; decide whether a covered index is worthwhile.
9. Test deep pages with `skip` vs keyset, recording explain/latency and correctness on duplicate timestamps.
10. Measure insert/update p95 before/after, index size, and CPU/replication impact.
11. Create/verify the unique business Order key index and explain why it must not be dropped for low read usage.
12. Propose how to safely hide/drop a duplicate index where supported by version.

**Deliverable:** before/after table with real measurements, redacted `explain` output/screenshots, and a decision on whether to keep the candidate index.

### 26.3. Task C — Cassandra Query-First Data Model

1. Design `orders_by_customer_month` keyed by tenant/customer/month.
2. Run `WHERE full partition key AND createdAt range LIMIT 20`.
3. Create a high-event customer and evaluate partition size, TTL/tombstones, and latency.
4. Test `status=PAID` missing the partition key; explain why `ALLOW FILTERING` is not a default performance fix.
5. If your Cassandra version supports SAI, test a secondary index on `status` and compare against a dedicated `orders_by_status_month` table.
6. Mutate status at the source during new-table backfill; design `sourceVersion`/idempotent replay so the read model never regresses state.
7. Query three months and merge top K in Java with bounded concurrency; verify no unbounded scans occur.

**Deliverable:** primary key diagrams, partition-to-query mapping, read/write/compaction cost table, hot-partition mitigation plan, and an example query that cannot be made fast merely by adding a secondary index.

### 26.4. Task D — Redis Keys and Sorted Indexes

1. Prove `GET commerce:orders:tenant:id:summary` needs no separate secondary index.
2. Try `SCAN MATCH` for customer listings on large data and document why it fails the top-K contract.
3. Build a per-customer ZSET scored by `createdAtMillis`, reading top 20 via `ZREVRANGE`/`ZRANGE REV`.
4. Test two Orders with identical timestamps; design a gapless tie-breaker/cursor.
5. Delete or reassign an Order; verify the ZSET/Hash updates or gets filtered by the authority.
6. Measure memory, `ZADD`/`ZREM` latency, and write amplification when an Order lives in multiple materialized sets.
7. Redis Cluster: propose a key hash-tag/slot strategy if atomic multi-key updates are needed without creating hot slots.
8. Simulate Redis outage/failover; specify how caches/projections rebuild from the source.

**Deliverable:** decision guide choosing among `GET`, `ZSET`, Query Engine, or another store per query, with costs.

### 26.5. Task E — Neo4j Indexes and Traversals

1. Create a uniqueness constraint on `Order(tenantId,orderId)` in the lab DB.
2. Run `EXPLAIN` and `PROFILE` for exact Order lookups; record index seeks/scans and DB hits.
3. Create a Customer hub with 100,000 simulated Orders; measure `[:PLACED]` traversal, rows, and memory.
4. Add an `Order(status,createdAt)` index and check whether graph traversal actually improves.
5. Refactor the query to use an appropriate start node, filters, direction, and depth; compare against adding indexes alone.
6. For name search, compare text/full-text options per version and measure relevance without mixing with exact SKU lookups.
7. Verify reader roles cannot create/drop indexes and queries enforce tenant scope.

**Deliverable:** before/after `PROFILE` showing dominant cost operators and a verified finding where "adding an index did not help because the bottleneck was graph expansion."

### 26.6. Task F — Fair Benchmarking

Run two variants on the same workload/dataset:

~~~text
Variant A: baseline indexes/data models
Variant B: proposed query-aligned indexes/data models

Keep constant:
  - concurrency
  - workload query mix
  - Java/driver/server versions
  - read/write concern
  - response payload size
  - tenant ACL
  - cluster hardware and replica topology
~~~

Collect:

| Metric | Baseline | Candidate | Notes |
| --- | --- | --- | --- |
| Q1 p95/p99 HTTP | Measure | Measure | Not server execution alone |
| Q1 docs/keys examined | Measure | Measure | MongoDB |
| Q2 partition reads/p99 | Measure | Measure | Cassandra |
| Redis top-20 p99 | Measure | Measure | ZSET vs scan |
| Neo4j DB hits/traversal rows | Measure | Measure | PROFILE |
| Write p95/p99 | Measure | Measure | Across mixed load |
| Index/storage bytes | Measure | Measure | Footprint |
| Error/timeout rate | Measure | Measure | Regressions |
| Freshness/replication lag | Measure | Measure | Correctness |

Never fill in flattering numbers if unmeasured. If a metric is unavailable in your driver version, state the limitation and use an alternative observation rather than claiming unverified measurements.

### 26.7. Task G — Identify a Useless Index

This is mandatory: propose a plausible-looking index that **fails to improve** a real query shape:

~~~text
Example:
  MongoDB Index: { status: 1 }
  Query: tenant + customer + createdAt sort

Hypothesis:
  Index status won't improve this query.
~~~

Run benchmarks/explains, record outputs, and explain via predicates, sorts, and bounds. If the index still helps a different query, do not label it "globally useless"—conclude specifically that it **does not serve the shape under evaluation**. Passing means knowing how to **reject a proposal using data**, not creating the most indexes.

### 26.8. Task H — Rollout and Rollback

1. Write an index review record with owner, query shape, baseline, candidate, costs, and rollback.
2. Use a narrowly scoped DDL migration identity; forbid HTTP APIs from creating/dropping indexes.
3. Build in staging and run integrity/ACL/query regression tests.
4. Draft a canary plan monitoring p99, write latency, and replication lag.
5. Simulate a hot-tenant performance regression; roll back the query path before dropping the index.
6. Verify whether old indexes serve uniqueness or periodic jobs before deleting them.

### 26.9. Grading Rubric

| Criterion | Passing standard |
| --- | --- |
| Query-first | Every candidate specifies query shape/filter/sort/projection/limit |
| Evidence | Includes baseline and before/after plans/metrics, not "felt faster" |
| MongoDB | Analyzes compound prefixes, ESR/ERS, explain, multikey/partial/unique |
| Cassandra | Query-aligned partition/clustering keys, understands SAI/`ALLOW FILTERING` limits |
| Redis | Exact keys vs ZSET/materialized indexes, understands maintenance/`SCAN` |
| Neo4j | Index seek + traversal profile, understands graph expansion |
| Correctness | Tenant ACLs, row sets, pagination, uniqueness, and freshness stay intact |
| Cost | Covers write amplification, index size, and operational concerns |
| Benchmark | Identical workload/environment, measures p95/p99 and DB pools/resources |
| Negative example | Disproves at least one unhelpful index with evidence |
| Rollout | Migration/canary/rollback, no DDL at HTTP runtime |
| Communication | States clear conclusions, evidence, and unverified limitations |

## 27. Code Review Checklist: Verifiable Index Optimization

- [ ] Index proposal begins from one or more **real query shapes**.
- [ ] Queries enforce **tenant/user authorization**; predicates are never stripped for speed.
- [ ] Filters, sorts, projections, limits, cursors, and parameter types are fully specified.
- [ ] Data distribution/hot tenants and selectivity are considered beyond averages.
- [ ] MongoDB compound indexes match prefixes and sorts; backed by `explain("executionStats")`.
- [ ] `COLLSCAN/IXSCAN/FETCH/SORT` and keys/docs examined are inspected, not just index names.
- [ ] Partial/sparse/multikey/TTL/unique indexes are chosen with accurate semantics.
- [ ] Indexes enforcing uniqueness/business correctness are not dropped for low read counts.
- [ ] Cassandra partition/clustering keys derive from access patterns; `ALLOW FILTERING` is not used as a catch-all.
- [ ] Cassandra SAI/index capabilities are verified for the exact version/managed deployment.
- [ ] Redis exact lookups are not replaced with `SCAN` on HTTP paths.
- [ ] Redis Sets/ZSETs define ownership, TTL/freshness, updates, repair, and memory budgets.
- [ ] Neo4j queries use sound start nodes; `PROFILE` measures rows, DB hits, and expansion.
- [ ] Text/full-text/vector indexes are evaluated with proper semantics and relevance metrics.
- [ ] Search relevance/ANN hits are never equated with truth, authorization, or inventory.
- [ ] Before/after benchmarks keep query outputs, read/write concerns, and workloads identical.
- [ ] p50/p95/p99, timeouts, throughput, DB pool wait, and index write costs are recorded.
- [ ] Tests cover skew, cold/warm caches, missing fields, hot partitions, and deep pagination.
- [ ] Query regression tests cover shapes **not served by the candidate**.
- [ ] Migration owner/DDL permissions, canaries, metrics, rollback, and cleanup plans exist.
- [ ] App instances do not build/drop indexes independently at startup.
- [ ] Projections enforce source versions, idempotent replay, and reconciliation policies.
- [ ] Decisions to keep/reject candidates cite data and document measurement limits.

## 28. Summary and Reference Documentation

**Indexes are not the goal; accurate queries meeting SLOs at acceptable cost are the goal.** When an API runs slowly, start with a query inventory and bottleneck measurements instead of adding an index from field names:

1. **Put query shapes first.** Filters, sorts, projections, limits, tenant scope, and data distribution dictate the needed access path.
2. **Read real plans and stats.** MongoDB `explain`, Neo4j `EXPLAIN/PROFILE`, Cassandra partition/clustering analysis, Redis command/data-structure evaluation.
3. **Choose the right mechanism per engine.** MongoDB compound/partial/unique indexes; Cassandra query-specific tables/conditional SAI; Redis keys/ZSETs/Query Engine; Neo4j start-node indexes + bounded traversals.
4. **Measure benefits and costs.** p95/p99, rows/keys/docs examined, DB hits, pool wait, CPU, I/O, index size, write latency, and lag.
5. **Preserve business semantics.** Never drop tenant checks, quietly weaken consistency, treat search/projections as authoritative truth, or drop unique constraints.
6. **Roll out with control.** Migrate, backfill, verify, canary, roll back if needed, and drop old indexes only with evidence.
7. **Know when to say no.** If the bottleneck is the connection pool, hot partitions, graph expansion, or stale projections, adding the wrong index only increases operational burden.

### Official Technical Documentation for Version Reference

- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/): index types, compound, multikey, partial, TTL, and unique.
- [MongoDB Manual — ESR Guideline](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/): equality/sort/range ordering and trade-offs.
- [MongoDB Manual — Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/): `executionStats` and query plans.
- [MongoDB Manual — Query Optimization](https://www.mongodb.com/docs/manual/core/query-optimization/): covered queries and plan considerations.
- [MongoDB Manual — Hidden Indexes](https://www.mongodb.com/docs/manual/core/index-hidden/): testing index visibility before dropping.
- [Apache Cassandra Documentation — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html): partition/clustering keys and query-first modeling.
- [Apache Cassandra Documentation — Storage-Attached Indexing](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-overview.html): SAI semantics and version-specific capabilities.
- [Redis — Data Types](https://redis.io/docs/latest/develop/data-types/): Strings, Sets, Sorted Sets, and Streams.
- [Redis — Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/): ordered access and scores/commands.
- [Redis — SCAN](https://redis.io/docs/latest/commands/scan/): cursor iteration, not a search index.
- [Neo4j Cypher Manual — Search-Performance Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/): index types and predicates.
- [Neo4j Cypher Manual — Execution Plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/): `EXPLAIN`, `PROFILE`, DB hits, and plan operators.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): executing read queries, sessions, transactions, and result summaries.

**Final takeaway:** *A good index has a specific query in front of it and measured results behind it. Until you have shown which scan, sort, or graph expansion it reduces without breaking correctness or write costs, it is only a hypothesis—not a proven optimization.*
