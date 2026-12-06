# Avoiding Using Plugins or Caches to Mask Unmeasured Queries

Caching can make a read fast, and plugins can automatically inject pagination, predicates, or observability. However, if you do not know where a query is slow, those layers easily hide symptoms while the underlying cost remains every time a cache misses or load rises.

In MyBatis, a single Mapper call can include connection waits, dynamic SQL generation, JDBC execution, reading many rows, assembling an object graph, and firing nested selects. Looking only at average duration after enabling cache does not tell you which parts improved and which parts were merely bypassed on cache hits.

This lesson presents how to gather evidence before adding optimization layers, evaluate the true role of plugins/caches, and keep the system viable under cache-miss conditions.

## 1. Define a Testable Performance Goal

Saying “this Mapper is slow” is not enough to choose a solution. Clarify:

```text
Which business flow?
Which statement?
Which inputs and data?
Slow in database, network, mapping, or resource waits?
What latency and load are required?
Which data invariants must always hold?
```

Example goal:

> The order list API must return a page of at most 50 orders, preserving tenant isolation and order, with percentile latency meeting targets at representative load. The response needs item count and total amount, not all individual items.

This goal immediately reveals an actionable cause: the query is loading the entire item graph even though the response only uses aggregates. Caching that graph might cut reload frequency, yet it still preserves the cost of building and storing an unnecessary structure.

Plugins that enforce semantic correctness—such as tenant filters or authorization predicates—must remain active in the measured query. A baseline that drops business predicates is not an equivalent alternative for comparison.

## 2. What Caching Can Hide

### 2.1. Cache-Miss Cost Remains Real Cost

Suppose the following numbers are purely illustrative:

```text
One query and mapping on cache miss: 800 ms
One cache hit:                           5 ms
Hit rate:                               90%
```

Estimated average duration:

```text
0.9 × 5 + 0.1 × 800 = 84.5 ms
```

The average drops sharply, yet 10% of requests still take the 800 ms path. Percentiles such as p95 can stay near the miss duration. Users hitting unrepeated inputs or freshly expired entries still suffer that latency.

Therefore, track separately:

- Cache-hit latency.
- Cache-miss latency.
- Hit rate per meaningful query group.
- Database load when multiple misses happen together.
- Full request latency, not just the cache lookup operation.

### 2.2. N+1 Can Temporarily Disappear in Small-Data Environments

Nested selects can fire one query per parent object. If a development environment reuses a few keys repeatedly, caching can keep several child queries from hitting the database.

When production has many distinct keys or different session lifecycles, that effect fades and N+1 shows up in full. Count executed statements across an entire data page, including queries triggered by lazy loading and serialization.

### 2.3. A Cache Hit Does Not Make Remaining Costs Zero

Cached results can still require:

```text
Cache lookup and network transfer
+ deserialization or copying
+ Java graph allocation
+ business processing
+ response serialization
```

A large result can consume memory and CPU even without new SQL. Moving a huge graph from the database to a remote cache does not automatically reduce overall API cost.

### 2.4. Simultaneous Expiration Creates Load Spikes

If many requests miss the same key together, they can all rerun the expensive query concurrently. This is a stampede: high average hit ratio accompanied by sudden database overload in a short window.

Mechanisms such as single-flight request coalescing per key, staggered expirations, or controlled refresh can help. They complement cache operations; the underlying query must still be measured and reasonably priced.

## 3. Distinguish Cache Layers in a MyBatis Application

| Layer | Typical Scope | What to Check |
| --- | --- | --- |
| MyBatis local cache | Within session lifecycle per configuration | How long the session lives, whether queries share the same key |
| MyBatis second-level cache | Configured namespace/cache | Keys, invalidation, commits, and entry sizes |
| Application cache | Method or business data | Tenant, permissions, parameters, TTL, and refresh requirements |
| Database/driver cache | Execution plans or relevant data/buffers | State during measurement, differences between runs |

Saying “caching is turned off” must specify which layer. `useCache=false` on a select does not turn off local cache, application caches, or database caches. `cacheEnabled=false` in MyBatis configuration also does not remove all retention mechanisms across the system.

Session local cache can let the same query be reused within a long session. With MyBatis Spring, session lifecycle depends on transaction boundaries and how Mappers are called; measurements must match the application's real lifecycle.

Do not extend sessions or transactions solely to increase local cache hits without evaluating memory retention, snapshots, and connection hold times.

## 4. Correct Caching Requires Both Right Keys and Right Invalidation

### 4.1. Keys Must Represent Every Factor That Changes Results

Relevant factors can include:

```text
Statement and actual SQL
Filter parameters
Pagination and ordering
Tenant
Permissions or data scope
Locale/timezone if affecting output
Data representation version if needed
```

MyBatis's built-in cache key has its own derivation based on query metadata such as statement, SQL, and parameters. Never assume hidden values in thread-locals or a custom plugin are automatically represented properly in the key.

In particular, plugins that add tenant predicates or rewrite SQL after cache-key creation must be designed so keys still distinguish the corresponding results. Sending correct SQL to the database does not prove the cache key is correct.

A cache hit returning another tenant's data is a correctness and data-isolation bug regardless of how low latency looks. Tenant/permission isolation tests must accompany cache tests.

### 4.2. Invalidation Must Follow Data Relationships

MyBatis second-level caches are typically managed by namespace or linked cache. An update in one namespace does not automatically infer every query in other namespaces that also depends on the modified table.

Update sources outside the application's normal write path must also be accounted for: background jobs, admin tools, another service, or data imports. If they do not participate in invalidation, cached results stay stale until expiration or eviction.

Write the contract explicitly:

| Question | Example Answer to Specify |
| --- | --- |
| How stale may data be at most? | Per screen/business requirement |
| Which caches does a successful write invalidate? | Queries depending on the modified data |
| Can rollback expose uncommitted data? | Results are published only at proper transaction boundaries |
| How are multiple instances handled? | Chosen cache scope and coordination mechanism |
| How is cache size bounded? | Entries, bytes, or actual capacity controls |

Do not treat a small entry count as a small-memory guarantee: one entry can hold an entire large result graph.

### 4.3. Which Data Makes a Good Candidate?

Read-heavy data with repeated inputs, predictable change patterns, and a clear refresh policy is usually a good candidate. Conversely, queries with vast combinations of rarely repeated filters yield low hit rates while consuming large space.

For business states needing immediate visibility, correctness on update matters more than boosting hit rate. Design caching around each data contract rather than applying one global TTL to all Mappers.

## 5. Plugins Can Alter Both Cost and Semantics

MyBatis allows plugins to intercept components such as `Executor`, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler` via supported methods. This is useful for observability or shared behaviors, yet the interception point determines what is seen and what is altered.

### 5.1. Pagination Plugins Do Not Make Arbitrary Queries Cheap

A plugin can inject physical pagination or generate a count query. However:

- The data query may still scan or sort huge volumes before returning few rows.
- The count query can be slower than the page query itself.
- Collection JOINs may still need parent pagination before expanding child rows.
- Deep pages using large offsets can cost far more than the first page.

Inspect both the final data SQL and final count SQL. A syntactically valid plugin does not prove parent counts, ordering, and collections in the response remain accurate.

### 5.2. Rewritten SQL Must Be Measured After the Rewrite

A tenant-filtering or soft-delete plugin can inject predicates that alter selectivity and execution plans. SQL in the Mapper XML is no longer enough to explain the query that actually ran.

Capture the final SQL and positional bind parameters, including values added by plugins. Re-check parameter mappings, aliases, schemas, and cache keys per plugin design.

When multiple plugins participate, execution order can affect outcomes. For instance, rewriting before versus after count-query generation or cache-key construction is not a detail to ignore.

### 5.3. Observation Plugins Also Carry Overhead

Stitching literal SQL, serializing entire parameter objects, capturing stack traces, or synchronous logging on every query can slow measurements down. Large parameter or result objects can also create heavy allocations.

Prefer scoped metrics with bounded labels; sample or toggle detail by statement/time window when needed. Putting raw parameters into metric labels creates massive cardinality and can leak sensitive data into observability backends.

## 6. Know Exactly What the Clock Is Measuring

Different observation points cover different scopes:

| Measurement Point | Typical Scope Observed | Caveat to Remember |
| --- | --- | --- |
| Around service/API | Business flow, multiple Mappers, other logic | Cannot isolate database without additional measurements |
| Around `Executor.query` | May include cache, execution, and mapping | Depends on interception point, overload, and plugin chain |
| `StatementHandler.prepare` | Statement preparation | Excludes full execution and result reading |
| `ParameterHandler.setParameters` | Setting parameters | Not SQL execution time |
| `ResultSetHandler` | Result processing, possibly fetching and nested queries | Not pure DTO creation cost |
| JDBC instrumentation | JDBC execution at the instrumented level | May exclude full ResultSet reading and mapping |
| Database plan/metrics | Server-side work | Excludes full application and network costs |

If nested queries are timed separately while falling inside a parent query's timer, summing all durations double-counts. Understand inclusive timing relationships when aggregating per request.

Metric names should reflect their true scope. A measurement around a Mapper should not be labeled pure database time if it includes mapping or cache lookups.

## 7. Establish a Baseline Before Adding Optimization Layers

A baseline must preserve full semantics while revealing real query-path cost.

### 7.1. Capture Representative SQL and Parameter Sets

For each key statement, record:

```text
Statement id
SQL after dynamic SQL and rewrites
Positional parameters, Java/JDBC types, and related TypeHandlers
Returned row count and data required by the response
Active database/schema/profile
```

Representative inputs should cover high-selectivity filters, broad common filters, large key lists, and data-heavy tenants. Do not pick only a non-existent ID that makes every approach look fast.

### 7.2. Measure the Miss Path in a Controlled Environment

Create conditions without relevant cached results or use a test configuration controlling the cache layer under evaluation. Document which layers stay enabled and the state of database data/buffers so later comparisons stay meaningful.

Keep business-mandatory and authorization plugins active. The goal is seeing the legitimate query cost of the system.

### 7.3. Separate Key Metrics

| Metric | Question Answered |
| --- | --- |
| Query count across the entire flow | Are there N+1, count queries, or missed nested queries? |
| Pool wait and connection usage | Is slowness from connection starvation or execution? |
| Database time and plan | Which scan/join/sort/lock dominates cost? |
| Rows, columns, and data bytes | Are we over-fetching or multiplying rows? |
| Mapping/allocations | Is graph assembly or parsing expensive? |
| End-to-end p50/p95/p99 | What is actual user experience and tail latency? |
| Errors/timeouts under concurrency | Does the system hold up as load climbs? |

Use actual vs. estimated row counts in plans to spot cardinality skew when the database exposes them. When using analysis tools that execute statements, pick data and environments suitable for the statement type being measured.

## 8. Fix Proven Cost Drivers

After establishing a baseline, choose changes backed by evidence:

| Evidence | Change Worth Evaluating |
| --- | --- |
| Many small queries per parent | JOIN or batched child load by bounded key set |
| Multi-collection JOIN inflating rows | Split collection loads or slim the result graph |
| Only a few columns used yet SELECTing all | Explicit projection, avoid parsing unused data |
| Heavy database scan/sort on common filters | Review indexes, predicates, and pagination strategy |
| Count query dominates duration | Verify whether count is needed; split or adjust contract |
| Fast SQL yet slow Mapper | Fetching, TypeHandlers, resultMap, nested queries, or allocations |
| High connection waits | Connection hold time, long transactions, concurrency, and pool sizing |
| Repeated inputs with tolerable refresh | Cache with explicit key and invalidation contracts |

Indexes must be chosen based on plans, workload, and write cost; not every column in `WHERE` deserves its own index.

Caching can still be part of the solution even after queries are optimized. The difference is that now you know what load it reduces and which miss conditions the system can still withstand.

## 9. Verify Caching Under Both Favorable and Adverse Conditions

Checks should include:

1. **Cache miss:** latency and database load stay within designed bounds.
2. **Cache hit:** results are accurate; lookup/deserialization/memory costs fit.
3. **Expiration:** concurrent arrivals do not trigger load spikes beyond capacity.
4. **Writes and rollbacks:** invalidation/publication honors transaction boundaries.
5. **Different tenants and permissions:** isolated results never share keys incorrectly.
6. **Diverse parameter combinations:** capacity and hit rate are not judged solely from a few hot keys.
7. **Slow or unavailable cache:** fallback path is designed so errors do not amplify load.

If cache fallback hits the database directly, verify the database can survive that traffic. Unbounded retries can pile onto the database right when it is already slow.

Concurrency limits or single-flight coalescing per key are operational safeguards to weigh by system; they do not replace lowering per-miss cost.

## 10. Verify Plugins Using Both SQL and Returned Data

Any added or reconfigured plugin needs evidence:

| Check | Goal |
| --- | --- |
| Before/after SQL on representative cases | Know exactly what rewrites occurred |
| Positional parameters after rewrite | Catch missing, shifted, or mistyped binds |
| Pagination and ordering | No lost/duplicated parents or truncated collections |
| Count SQL | Counts the right business entity |
| Cache hit/miss with plugin | Keys still isolate results accurately |
| Multi-plugin chain | Stable behavior under configured ordering |
| Plugin latency/allocations | Instrumentation does not become the main cost |
| Supported datasources/dialects | Do not assume correctness across environments from one test |

For observation plugins, confirm clocks span the intended scope and do not accidentally trigger lazy loading via `toString()` or object serialization. Observation code that triggers new queries corrupts measurements from the start.

## 11. Real-World Scenario: Order Page Fast When Warm, Slow After Deploy

**Symptom:** the first page is usually fast after a few calls. Right after deployment or when filters change, the API slows down and the database sees bursts of small queries.

**Before measurement:**

- One query fetches 50 orders.
- The serializer accesses lazy collections on all 50 orders.
- Each collection fires a nested select when uncached.
- The response only needs item count and total quantity.

**Proven root cause:** the flow fetches and builds unnecessary detail data with many round trips. Caching masks repeated calls yet leaves that structural flaw intact.

**Changes to evaluate:** build an aggregate projection tailored to the requirement or fetch aggregates for a bounded set of order IDs. Keep order pagination and tenant filters exact.

**Re-measurement:** compare query count, miss path, returned data, row/byte counts, and total serialization time. Once the query path has a reasonable cost, evaluate caching if data repetition and freshness rules permit.

This example does not imply every nested select must be removed. It shows decisions should rest on what data the response actually uses and what costs were observed.

## 12. Decision Record Before Accepting Changes

A concise yet reviewable record can include:

```text
Problem:
  Which flow and conditions miss the target?

Evidence:
  Representative SQL/params, query count, plan, and timing scope.

Change:
  Which query, mapping, plugin, or cache changed?

Correctness:
  Pagination, tenant/permissions, nulls, ordering, and transactions.

Results:
  Before/after on hit, miss, and representative concurrency.

Limitations:
  Data, load, or cases not covered by the measurements.
```

You do not need a lengthy document for a small fix. What reviewers need is knowing which query was measured, which cost the change reduced, and how the system behaves when caching cannot help.

Caches and plugins deliver value when serving a defined goal backed by measurements. A sound query path must still be understood, bounded in resources, and return accurate results under real-world operating conditions.