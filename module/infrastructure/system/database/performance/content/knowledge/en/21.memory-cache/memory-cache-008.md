# Plan cache and how it differs from data or result caches

A SQL statement sent multiple times can be processed faster if the DBMS reuses an already parsed and optimized plan. The data the query needs may also already reside in RAM, avoiding reads from storage. In some DBMSs or application architectures, the final query result itself can even be cached for reuse. These three mechanisms address three different kinds of work: the **plan cache** holds execution plans, the **data/page cache** holds data and index pages, and the **query result cache** holds computed results.

This lesson belongs to the **Memory and Caching** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains a methodology for optimizing database performance based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Correctly distinguishing these caches helps identify whether a query is slow due to compilation, data reads, computation, or waiting on results—and from there pick the right change and verify with metrics.

## 1. Three cache types serving three different goals

| Cache type | Stored contents | Work avoided or reduced | Example names/mechanisms |
|---|---|---|---|
| Plan cache | Parsed statement, related metadata, and/or optimized execution plan | Parsing, compilation, optimization, or part of statement preparation | SQL Server plan cache; Oracle library cache/shared SQL area; per-session prepared statement plans in PostgreSQL |
| Data/page cache | Data and index pages/blocks | Reading pages from storage when the page is already in RAM | SQL Server buffer pool; PostgreSQL `shared_buffers`; InnoDB buffer pool; Oracle database buffer cache |
| Query result cache | Computed query results or partial results | Re-reading, joining, aggregating, and recomputing while the result remains valid | Oracle SQL Query Result Cache; application/proxy caching; materialized views are a separate pre-materialization mechanism |

Never lump all of them together as "database cache" and assume a cache hit automatically makes a query fast. A query may reuse a plan yet still read many pages from storage; it may read every page from RAM yet run CPU-heavy joins and aggregates; or it may hit a result cache and skip most SQL execution work.

### 1.1. Processing model for a query

A simplified processing flow can be visualized as follows:

```text
Application sends SQL and parameters
             |
             v
       Parse / bind
             |
             v
 Check result cache (if available)
          /       \
       hit         miss
        |            |
  Return result     Check plan cache
        |             /       \
        |           hit         miss
        |            |            |
        |        use plan    optimize / compile
        |            |            |
        |            +-----<------+
        |                 |
        |                 v
        |        Execute operators
        |                 |
        |                 v
        |       Read pages via data cache
        |            /          \
        |          hit          miss
        |           |             |
        |        RAM page     storage I/O
        |           \            /
        |            +----------+
        |                 |
        |                 v
        |          Compute result
        |                 |
        |                 v
        |       Store result if eligible
        |                 |
        +-----------------+
                 |
                 v
       Return result to application
```

This diagram is conceptual only. The exact order of checking result cache, parse/plan, data cache, and how an engine implements them can vary. A result-cache hit can bypass most of the execution pipeline; many DBMSs do not provide an automatic result cache for arbitrary SQL.

## 2. What does the plan cache store?

When receiving a SQL statement, the DBMS must parse syntax, resolve table/column names, check permissions and data types, enumerate access paths, and pick a plan with a suitable estimated cost. This process is commonly called parse, bind, optimize, and compile/plan, though terminology varies across products.

An execution plan may contain:

- Operators such as table scan, index seek/scan, join, sort, aggregate, and filter.
- Join order and join methods.
- Selected indexes or access paths.
- Row estimates, cost estimates, and statistics metadata used during optimization.
- Parameter passing, data types, and environment attributes required for execution.
- Schema dependencies, object dependencies, and permission metadata.

The plan cache retains a reusable representation of the statement or plan. When a compatible statement is submitted again, the DBMS can skip part of the parsing/optimization work. However, plan reuse does not mean query results are also cached. Operators still have to execute and read data according to the plan.

### 2.1. Why is plan reuse useful?

Plan reuse is especially beneficial when:

- A SQL statement is called very frequently.
- The statement contains many joins, expressions, or complex optimization logic.
- The system handles many short requests where compile cost makes up a large fraction of total time.
- The application uses prepared statements or stable parameterized SQL.

If each request builds a different SQL string simply by embedding literals, the DBMS may have to parse/optimize repeatedly and store many nearly identical plans. This wastes CPU and plan cache memory.

### 2.2. Cache keys and reuse conditions

A DBMS cannot reuse a plan simply because two SQL statements "look similar." Cache matching can depend on:

- Normalized SQL text and parameter structure.
- Parameter data types, lengths, and binding mechanisms.
- Schema, database, owner, or search path.
- Session options, isolation level, collation, and SET options.
- Schema version, metadata, object dependencies, and permissions.
- Hints, optimizer settings, or execution context.

Exact matching criteria vary by DBMS. For instance, two statements with different parameter types or different session settings may generate separate plans, or an existing plan may not be reusable in a new context.

### 2.3. Literal SQL vs. parameterized SQL

Example of two SQL statements with identical structure but different literals:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 1001;
```

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 1002;
```

If an application constructs a fresh SQL string for each customer, some DBMSs may treat these as distinct statements. Parameterized SQL expresses the same query pattern:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = :customer_id;
```

Placeholder syntax depends on the driver and DBMS. Parameterization increases plan reuse and reduces SQL injection risk when bound properly. However, a single shared plan for all values is not always optimal if the data distribution is heavily skewed.

## 3. Data cache stores pages, not query results

The data cache stores table and index pages or blocks. When a query needs a page already in the buffer pool/shared buffers, the DBMS can read the page in RAM. Still, it must execute the required operators: locating rows, evaluating predicates, joining, sorting, aggregating, and building results.

Example:

```sql
SELECT customer_id, SUM(total_amount)
FROM orders
WHERE created_at >= :start_time
  AND created_at < :end_time
GROUP BY customer_id;
```

Even if every required page sits in the buffer pool, the query can avoid physical reads yet the DBMS still has to scan qualifying rows, sum by group, and produce output. If the range covers tens of millions of rows, CPU and memory for aggregation can still be substantial.

### 3.1. Logical reads and physical reads

A logical read typically describes the DBMS accessing a page through its managed cache. A physical read typically describes the DBMS having to request a page from a lower I/O layer per product definition. Exact terms and counters differ across DBMSs; a buffer pool miss does not necessarily mean the physical storage device read anything, because the OS page cache or storage cache may satisfy it.

If logical reads are high while physical reads are low, the query can still burn significant CPU reading many pages in RAM. If physical reads and storage latency are high, there may be a working set, cache churn, or storage bottleneck issue. Never draw conclusions from one counter in isolation.

### 3.2. Data cache can be shared across many SQL statements

Pages of the `orders` table can be shared across multiple queries. When one query loads pages into the buffer pool, another query can benefit while those pages stay cached. This is a key difference from a result cache: a page cache stores underlying data, not a filtered row set belonging to one specific SQL query.

One query can warm the data cache for another, yet it can also cause cache pollution if it scans a large low-reuse region and evicts hot pages.

## 4. Query result cache stores computed results

A query result cache stores the output of a query or computation unit so subsequent calls can return it without re-executing the full query. On a cache hit where the result remains valid, the system can skip page reads, joins, sorts, and aggregates.

A result cache has stricter requirements than a data cache because results depend on many factors:

- Data of all participating tables and views.
- Input parameters and data types.
- Access permissions, row-level security, and user context.
- Session settings, timezone, locale, and collation.
- Read timestamp and transaction snapshot.
- Non-deterministic functions, sequences, current time, or external state.

When underlying data changes, old results may no longer be accurate. The system needs invalidation rules, dependency tracking, expiration, or an explicitly accepted staleness window.

### 4.1. Result cache differs from materialized views

A materialized view pre-stores the result of a defined query, usually existing as a database object that can be refreshed. A query result cache is typically a runtime caching mechanism managed by the DBMS or application via keys and invalidation/expiration policies.

A materialized view can be refreshed on a schedule or incrementally depending on the product; between refreshes, data can be stale. A result cache can auto-invalidate by dependency if supported by the DBMS, though it may also have limitations or be ineligible for a given query. The two mechanisms should not be treated as identical.

### 4.2. Result caching at the application layer

An application or distributed cache such as Redis can store responses/query results under application-designed keys. This offloads the DB, yet the application takes responsibility for:

- Designing keys covering every parameter affecting the output.
- Separating tenants, users, permissions, and locales.
- Invalidating when data changes or choosing suitable TTLs.
- Avoiding leaking one user's sensitive data to another.
- Handling cache stampedes when many requests expire a key simultaneously.
- Defining how long stale data is acceptable.

Application-level caches do not automatically know about DB transactions or dependencies. If invalidation is incomplete, stale data can be returned even after the DB has committed new updates.

## 5. A query can hit one cache while missing another

Because the three caches serve independent purposes, many combinations arise:

| Plan cache | Data cache | Result cache | General behavior |
|---|---|---|---|
| Hit | Hit | Unused | Uses cached plan, reads pages from RAM, still runs operators |
| Hit | Miss | Unused | Uses cached plan, but must load pages from lower I/O layers |
| Miss | Hit | Unused | Must parse/optimize/compile, though data may already sit in RAM |
| Hit | Hit | Hit | If result cache is checked and valid, can return result without running most of the plan |
| Miss | Miss | Unused | Prepares plan and loads pages; typically a cold path, though not every cache layer is necessarily cold |

For instance, a query running for the first time after an app starts may need to compile its plan while pages are already warm from another query. A repeated query may reuse both plan and data pages yet still burn heavy CPU aggregating. A result-cache hit can return very fast even if data pages were evicted from the buffer pool, provided the result cache stays valid and the DBMS can use it.

## 6. Plan cache does not guarantee the plan stays optimal

The plan cache cuts planning cost, yet a plan is generated from information and assumptions at one point in time. When parameters, data distributions, statistics, or the environment change, the cached plan may no longer be the best choice.

### 6.1. Parameter sniffing and data skew

Suppose the `orders` table has 100 million rows. One large customer has 20 million orders, while most customers have only a few dozen orders. Query:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = @customer_id;
```

If the plan is first optimized for a customer with 10 orders, the optimizer may pick an index seek and lookup. That plan may perform poorly for a customer with 20 million orders. Conversely, a plan optimized for the huge customer may pick a scan, which is expensive for small customers.

A plan depending on the initial or sniffed compile-time parameter is commonly called parameter sniffing in SQL Server; other DBMSs have bind peeking or generic/custom plans with their own behaviors.

### 6.2. Generic plans and custom plans

A generic plan reuses one shared plan across parameter values. A custom plan is optimized using the specific values of an execution. Generic plans save compile CPU, yet fit poorly under skewed parameter distributions. Custom plans pick better access paths per parameter, yet increase planning overhead.

The choice must balance:

- Query frequency and compilation cost.
- Degree of parameter distribution skew.
- Difference in actual row counts across values.
- Execution plan stability.
- Overall CPU under high concurrency.

### 6.3. Old plans and new statistics

Updated statistics can alter cardinality estimates. DDL, index creation/drops, schema changes, object dependencies, or optimizer settings can also invalidate plans or trigger recompilation. Invalidation rules and recompile timing depend on the DBMS.

Never wipe the entire plan cache as soon as one query looks slow. Doing so forces batches of statements to recompile together, creating CPU spikes and system-wide latency jumps. First identify the specific plan, why it is suboptimal, and the narrowest necessary invalidation scope.

## 7. Plan cache bloat and ad hoc SQL

If an application generates many distinct SQL strings by concatenating literals, varying comments, or unnormalized syntax, the plan cache can fill with rarely reused plans. This is a form of plan cache bloat.

Example generated by an application:

```sql
SELECT * FROM products WHERE category_id = 10;
SELECT * FROM products WHERE category_id = 11;
SELECT * FROM products WHERE category_id = 12;
```

Parameterized SQL:

```sql
SELECT *
FROM products
WHERE category_id = @category_id;
```

can increase plan reuse. However, parameterization must preserve accurate data types. If an application binds `NVARCHAR` against a `VARCHAR` column, implicit conversion can hinder index usage or cardinality estimation depending on the DBMS.

### 7.1. Signs of plan cache bloat

- Rapidly growing count of plan or statement cache entries.
- Many plans sharing identical structure but differing only in literals.
- High compile/recompile rate relative to execution count.
- Growing plan cache memory putting pressure on other memory pools.
- Many plans used only once or a handful of times.

Do not diagnose solely from a large plan count. A system may genuinely have many valid queries and diverse workloads. Group by query shape, execution count, memory footprint, and compile CPU.

### 7.2. Limits of parameterization

Parameterization is not always better than literals. Some queries need distinct plans per parameter group or use dynamic SQL with genuinely different structures. Some DBMSs support adaptive plans, parameter-sensitive plans, or multiple plan variants to handle skew. Understand your running version's capabilities and verify actual plans.

## 8. Invalidation, eviction, and recompilation

The plan cache is not permanent storage. An entry can be removed when:

- Memory pressure forces the cache to reclaim space.
- A plan is rarely used or expires under engine retention policies.
- Schemas, indexes, objects, or dependencies change.
- Statistics updates trigger plan invalidation under engine rules.
- Session settings, permissions, or execution context become incompatible.
- An administrator or application requests scoped recompilation or flushing.

Eviction and invalidation are related but distinct concepts. Eviction removes an entry from cache to free resources; invalidation marks a plan as no longer safe or suitable for reuse. Recompilation regenerates the plan when needed.

### 8.1. Recompilation is not always bad

Recompiling costs CPU, yet it may be necessary after schema, index, or statistics changes. A new plan can improve performance dramatically if the old plan was stale. The goal is not eliminating every compilation, but avoiding unnecessary compilations while ensuring plans regenerate when needed.

### 8.2. Avoid broad cache flushes to fix one query

Flushing the entire plan cache can strip plans from many hot queries simultaneously. Concurrent requests must then recompile at once, causing CPU spikes and higher latency. If you need to test cold-cache impact, do so in a test environment or use the narrowest scoped clearing mechanism the DBMS supports.

Never clear the data cache to "refresh a plan": the two caches have separate lifecycles. Clearing the data cache does not fix a bad plan; it only forces pages to be reloaded from lower layers.

## 9. Differences across DBMSs

Products use different names and cache scopes. Conclusions from one engine should not be transferred blindly to another.

### 9.1. SQL Server

SQL Server has an in-memory plan cache to store compiled plans and enable plan reuse. The buffer pool holds data/index pages. The two are independent: plan reuse reduces compile work, while buffer pool hits reduce storage page reads.

Commonly used tools:

```sql
-- Overview of execution counts and worker time for cached statements
SELECT TOP (20)
    qs.execution_count,
    qs.total_worker_time,
    qs.total_elapsed_time,
    qs.total_logical_reads,
    SUBSTRING(
        st.text,
        (qs.statement_start_offset / 2) + 1,
        ((CASE qs.statement_end_offset
            WHEN -1 THEN DATALENGTH(st.text)
            ELSE qs.statement_end_offset
          END - qs.statement_start_offset) / 2) + 1
    ) AS statement_text
FROM sys.dm_exec_query_stats AS qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) AS st
ORDER BY qs.total_worker_time DESC;
```

The DMV above reflects only plans/statements currently remaining in cache when queried; entries can be evicted and stats reset with cache or instance lifecycles. DMV visibility depends on version and server permissions.

Query Store retains query, plan, and runtime statistics history over time to analyze changes; it is neither the plan cache nor a result cache. Query Store helps catch plan regressions even after old plans are evicted from cache.

SQL Server does not have a general automatic query result cache for all SELECT statements as some assume. Indexed views, memory-optimized objects, or application-tier caches are separate mechanisms from the plan cache.

### 9.2. Oracle Database

Oracle uses the shared pool in the SGA; the library cache holds SQL areas/cursors and reusable execution metadata. The database buffer cache holds database blocks. Oracle also provides a separate SQL Query Result Cache to cache results of eligible queries when appropriately configured and used.

Useful views:

```sql
SELECT sql_id, executions, parse_calls, loads, invalidations,
       buffer_gets, disk_reads
FROM v$sql
ORDER BY buffer_gets DESC;
```

`V$SQL` shows executions, parse calls, loads, and invalidations of currently retained cursors. Views such as `V$LIBRARYCACHE`, `V$SQL_SHARED_CURSOR`, `V$RESULT_CACHE_OBJECTS`, and `V$RESULT_CACHE_STATISTICS` aid deeper investigation depending on version and privileges.

SQL Query Result Cache can cache results of eligible queries; changes to dependent data can invalidate cached results. Not every SQL statement is cacheable, and using result cache requires weighing data volatility, session context, permissions, and maintenance overhead.

### 9.3. PostgreSQL

PostgreSQL uses `shared_buffers` to cache data pages. For prepared statements, the server can retain parse/plan state at the session scope and choose custom or generic plans according to its rules. PostgreSQL does not have a global instance-wide shared plan cache for all SQL statements the way SQL Server keeps compiled plans in its plan cache.

You can inspect session prepared statements:

```sql
SELECT name, statement, prepare_time,
       parameter_types, from_sql, generic_plans, custom_plans
FROM pg_prepared_statements;
```

This view shows only prepared statements in the current session, and exact statistics columns depend on version. Generic/custom plan selection can be controlled or observed via options such as `plan_cache_mode` in supported versions.

PostgreSQL does not provide a core query result cache that automatically caches every SELECT result. Applications, proxies, extensions, or materialized views can address result caching, each with its own semantics and invalidation rules. `EXPLAIN` and `pg_stat_statements` help inspect plans and workloads, but are not result caches.

### 9.4. MySQL

The InnoDB buffer pool caches data/index pages. Server-side prepared statements can reduce parse overhead and manage statement state; metadata changes can require statements to reprepare. Do not assume MySQL has a general instance-wide shared execution plan cache across all sessions similar to SQL Server's plan cache. Exact prepare/optimize and reuse details depend on version, statement type, and engine.

The legacy MySQL Query Cache was removed in MySQL 8.0. Therefore, on modern MySQL you should not rely on the old built-in query cache to cache SELECT results. If result caching is needed, consider application/proxy caching or appropriate materialization and manage consistency explicitly.

Observability tools include Performance Schema, the `sys` schema, statement digests, prepared statement status, and InnoDB metrics. They help analyze parse/execute, buffer pool, and query workloads, though they must be interpreted per exact version.

### 9.5. Quick comparison table

| DBMS | Plan/statement reuse | Data cache | General result cache |
|---|---|---|---|
| SQL Server | Instance-wide shared plan cache; Query Store stores separate history | Buffer pool | No general automatic result cache for all SELECTs; indexed views are a separate mechanism |
| Oracle | Library cache/shared SQL area in the shared pool | Database buffer cache | Has SQL Query Result Cache with dedicated eligibility and settings |
| PostgreSQL | Per-session prepared statement plans; custom/generic plans | `shared_buffers` and potentially OS page cache | No core general result cache; use app cache, extensions, or materialized views |
| MySQL | Prepared statement reuse; do not assume a general shared plan cache | InnoDB buffer pool | Query Cache removed since 8.0; typically use app/proxy layer or materialization |

This is an overview of common versions. Always verify exact version, engine, edition, and configuration documentation before relying on a specific feature.

## 10. What are Query Store, plan history, and plan cache?

The plan cache primarily serves reuse of active plans in memory. A plan history tool has a different goal: recording plans used over time, runtimes, execution counts, and trends.

For example, SQL Server Query Store can persist query text, plans, and runtime stats over time. It aids plan regression comparison and can support plan forcing under appropriate conditions. However, Query Store is not a memory pool holding data pages, does not return query results by itself, and is not synonymous with the plan cache.

Likewise, execution plan history in a monitoring tool does not guarantee the DBMS will reuse that plan. Distinguish between:

- Plans currently in cache and eligible for reuse.
- Plans stored in a repository/history for analysis.
- Plans forced or governed by plan stability features.
- The actual plan of the current execution.

## 11. Result cache and data consistency

A result cache can deliver very high speed for repeated queries over slowly changing data, yet the biggest risk is returning stale or wrong-context results.

### 11.1. Dependency-based invalidation

If a result depends on the `products` table, when a product changes, the cache needs to know which entries are affected. A DBMS can track dependencies and invalidate; an application cache may need to emit events or delete keys explicitly.

If a result depends on multiple tables, views, functions, or external data, invalidation rules become much more complex. A plain TTL does not guarantee fresh data immediately after commit; it only bounds maximum staleness assuming caching works properly.

### 11.2. Transaction visibility

A query inside a transaction must observe a consistent snapshot per its isolation level. A cached result produced under another snapshot may be invalid for the current transaction. A DBMS with a built-in result cache must enforce its visibility rules; an application implementing its own cache must recognize that a key depends not only on SQL and parameters if results also depend on tenant, permissions, or snapshot.

Never place access-controlled data into a shared cache unless the key distinguishes security context. A result cache that is correct for SQL text yet wrong for permissions is still a severe data bug.

### 11.3. Queries unsuitable for result caching

Queries may be unsuitable or ineligible for caching when they depend on:

- `CURRENT_TIMESTAMP`, random, or non-deterministic functions.
- Sequences or state changing per call.
- Temporary tables or session-specific data.
- Session variables, locale, timezone, or security context omitted from the cache key.
- Continuously mutating data causing invalidation after nearly every cache write.
- Very large or rarely reused results where storage cost exceeds benefit.

DBMS caching eligibility also depends on supported statements, functions, and objects. Verify documentation and actual behavior rather than guessing from a simple SELECT.

### 11.4. Cache stampede and thundering herd

When a result-cache entry expires or is invalidated, many requests may recompute the same result simultaneously. This creates a load spike on the DB. Application-layer mitigations include single-flight/request coalescing, stale-while-revalidate when business rules allow, jittered TTLs, proactive refresh before expiration, and concurrency limits on refresh tasks.

Never use stale-while-revalidate for data requiring immediate consistency such as account balances or inventory levels if business rules forbid stale reads.

## 12. Measuring effectiveness of each cache type

To determine which cache is helping, measure each one separately instead of relying on a single "cache hit ratio."

| Cache type | Metrics to observe | Question |
|---|---|---|
| Plan cache | Parse/compile count, compile CPU/time, execution count, plan reuse, recompiles, single-use plan count, cache memory | Are we compiling repeatedly or retaining too many plans? |
| Data cache | Buffer hits/misses, logical/physical reads, page reads, storage latency, cache churn, dirty pages | Is the query reading too many pages, and do misses trigger slow I/O? |
| Result cache | Hits/misses, entry count/size, evictions, invalidations, stale/refresh events, lookup latency | Are results reused and still valid? |

In addition, measure:

- p50/p95/p99 query and request latency.
- Successful throughput, error rate, and timeouts.
- CPU, RAM, I/O, lock waits, and connection queues.
- Actual query plans, estimated/actual rows, logical reads, and execution counts.
- Impact on other queries when a cache consumes additional memory.

### 12.1. Use deltas rather than cumulative counters

Many counters accumulate since instance startup or stats reset. Take two snapshots separated by a measurement window and compute deltas. Compare windows with matching workload types, concurrency, and duration.

Never compare the hit ratio of a server running for weeks against one that just restarted without normalizing cache state and measurement duration. Never cite cumulative compile counts as proof of poor plan reuse without dividing by execution counts over the time window.

## 13. Investigation workflow for slow queries

When a query is slow, step through to isolate the right kind of work:

1. **Identify query shape:** SQL text, parameters, bind data types, frequency, and user/tenant group.
2. **Check plan reuse:** are parse/compile/recompile counts frequent? Are there many near-duplicate plans from literals or session settings?
3. **Read the execution plan:** does the current plan have suitable access paths, join order, and cardinality? Is there parameter sensitivity?
4. **Check data cache:** logical reads, physical reads, buffer hits, storage latency, and working set.
5. **Check result cache:** are there result-cache hits? Does the key cover all parameters and context? Are entries constantly invalidated?
6. **Analyze CPU and waits:** is time spent in compile, CPU execution, locks, I/O, memory spills, or network?
7. **Form a concrete hypothesis:** e.g., ad hoc plan bloat, a plan mismatched for common values, overly wide scans, or unusable result caching.
8. **Change one factor:** parameterize, update statistics, fix indexes/SQL, or adjust cache policy based on evidence.
9. **Re-measure:** same data, parameters, load level, cache state, and duration.
10. **Check side effects:** compile CPU, plan stability, RAM, I/O, invalidations, freshness, and other workloads.

## 14. Designing benchmarks to separate plan cache and data cache

A useful test separates compilation cost from I/O cost. Build a matrix:

| Scenario | Plan cache | Data cache | Goal |
|---|---|---|---|
| A | Warm | Warm | Baseline for normal repeated queries |
| B | Warm | Cold/partially warm | Observe page read cost when plan already exists |
| C | Cold/recompile | Warm | Estimate parse/optimize cost while data pages stay warm |
| D | Cold/recompile | Cold/partially warm | Startup/cold case, requires careful control |

Not every DBMS lets you control each cache independently. A truly cold data cache is hard to create accurately because the OS page cache and storage cache may remain warm. Broadly clearing the plan cache can also disrupt other sessions. Run tests in a staging environment or with proper isolation, document limitations, and never wipe production caches just to benchmark.

### 14.1. Suggested measurement sequence

- Run the query with identical parameters and capture the actual plan.
- Record compile/parse time separately if supported by tooling.
- Record execution time, logical reads, physical reads, CPU, and waits.
- Repeat the same statement to observe plan reuse and data cache warming.
- Test across multiple parameter sets to expose skew.
- Compare with query result cache off/on only when DBMS-supported and semantics remain identical.
- Repeat multiple runs and report median and percentiles rather than a single run.

### 14.2. Do not confuse plan reuse benchmarks with result cache benchmarks

If a result cache is active, the second run may skip the entire execution plan or most work. That outcome does not prove the plan cache is effective. When measuring plan reuse, ensure a result cache does not mask execution; when measuring a result cache, measure hits/misses and invalidation overhead separately.

## 15. Practical example: distinguishing three causes of fast/slow queries

Suppose an API calls this statement:

```sql
SELECT customer_id, SUM(total_amount) AS total_spent
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time
GROUP BY customer_id;
```

Three scenarios can occur:

**Scenario A — Plan cache miss:** each request builds distinct SQL by concatenating literals. Compile CPU is high, while logical/physical reads and execution time per call are modest. Remedy: parameterize with accurate data types and confirm plan reuse; also check parameter skew.

**Scenario B — Data cache miss or excessive page reads:** the plan is reused, yet the query reads many pages and storage latency is high. Remedy: inspect indexes, partition pruning, predicates, working set, and storage; enlarging the plan cache will not help.

**Scenario C — Result cache miss/invalidation:** the DBMS or app has a result cache, yet entries are constantly invalidated because `orders` mutates continuously. Remedy: evaluate whether result caching fits, narrow cacheable scope, tune TTL/freshness, and check refresh cost. If underlying data changes too frequently, result caching may bring no net gain.

In all three scenarios, measure p95/p99, throughput, CPU, I/O, compile counts, logical reads, and per-layer cache hits/misses before choosing a fix.

## 16. Common mistakes

- **Calling everything "query cache":** failing to distinguish plan, data, and result caches.
- **Plan cache hit means fast query:** the plan still must execute and may read many pages or wait on locks.
- **Data cache hit means results are cached:** the DBMS still must run predicates, joins, aggregates, and produce output.
- **Result cache hit is just like buffer pool hit:** a result cache can skip most query work, whereas a buffer pool only supplies pages.
- **Parameterization always creates the optimal plan:** one shared plan can fit poorly on skewed data.
- **All DBMSs have identical shared plan caches:** PostgreSQL, MySQL, SQL Server, and Oracle work differently.
- **Query Store is the plan cache:** Query Store/history is for retention and analysis, not direct runtime plan reuse.
- **Flushing all caches to fix one query:** can trigger a compile storm and system-wide I/O spike.
- **Caching results without permissions and tenant context:** can return out-of-context data or leak data across users.
- **Using TTL without defining freshness:** stale data may violate business constraints.
- **Looking only at aggregate hit ratios:** hides hot queries, cache bloat, or parameter groups with bad plans.
- **Benchmarking result cache when intending to measure plan reuse:** cached results obscure actual execution cost.

## 17. Self-check exercises

### Exercise 1: Plan hit yet query remains slow

A SQL statement runs thousands of times and always uses the same execution plan. Plan cache hits are high, yet the query reads millions of logical pages and burns high CPU.

**Question:** which cache and what factors should be investigated?

**Suggested answer:** the plan cache is already reusing plans, so compilation is not the main bottleneck. Inspect data access: indexes, predicates, cardinality, pages read, joins/aggregates, and CPU. A high data cache hit ratio can still coincide with huge logical reads.

### Exercise 2: Literal SQL generates many plans

An application builds a new SQL string for each `customer_id`. Cached plan count rises rapidly and compile CPU is high.

**Question:** what change is worth trying and what risk must be checked?

**Suggested answer:** parameterize the SQL and bind matching data types to increase plan reuse. Check whether `customer_id` distribution is skewed; if one shared plan does not fit all values, evaluate custom/generic plans or parameter-sensitive plan features in the DBMS.

### Exercise 3: Result cache returns stale data

An application caches account balance results for 5 minutes. A balance update transaction just committed, yet the user still receives the old balance.

**Question:** where is the problem and what needs to be defined?

**Suggested answer:** the application cache has not invalidated or the TTL violates business freshness requirements. Define consistency requirements, delete keys after commit or use event/versioning mechanisms; keys must isolate accounts and security context. For balances, stale results may be unacceptable.

### Exercise 4: PostgreSQL prepared statements

A prepared statement shows `custom_plans` rising initially and then `generic_plans` beginning to rise. A team concludes PostgreSQL has an instance-wide shared plan cache.

**Question:** is this conclusion accurate?

**Suggested answer:** no. Prepared statements and their plans are session-scoped; PostgreSQL does not have a global shared plan cache for all SQL statements like SQL Server's model. Check `pg_prepared_statements`, `plan_cache_mode`, and your running version.

### Exercise 5: Flushing the plan cache slows the system

After clearing the instance-wide plan cache, CPU surges and latency rises across many queries for several minutes.

**Question:** why?

**Suggested answer:** many queries lost compiled plans and had to recompile concurrently, triggering a compile storm. Clearing the plan cache does not warm the data cache and is not a standard fix for one slow query. Address the specific plan using the narrowest appropriate scope.

### Checklist for distinguishing and investigating cache types

- [ ] Identified whether the cache in question is a plan, data/page, or result cache.
- [ ] Understood what is stored and what work is avoided at each layer.
- [ ] Distinguished plan reuse from data page hits.
- [ ] Distinguished result caches from materialized views and application caches.
- [ ] Checked query shape, parameterization, bind types, and session settings.
- [ ] Checked compile/recompile rates, execution counts, and plan cache memory.
- [ ] Checked parameter sniffing, data skew, and estimated vs. actual rows.
- [ ] Measured logical/physical reads, buffer hits, and storage latency.
- [ ] If using a result cache, defined keys, dependencies, invalidation, TTL, and freshness.
- [ ] Checked tenant, permission, timezone, locale, and transaction context.
- [ ] Distinguished the plan cache from history tools like Query Store.
- [ ] Measured each cache independently in controlled benchmarks.
- [ ] Avoided broad cache flushes without evaluating blast radius.
- [ ] Compared latency, throughput, CPU, I/O, memory, and correctness before/after.

Plan cache, data/page cache, and query result cache are not interchangeable. The plan cache cuts parse/optimize work; the data cache cuts page reads from storage; a result cache can skip recomputing results while entries stay valid. To optimize properly, identify which stage consumes time, understand how your exact DBMS manages its caches, verify invalidation and parameters, and re-measure each layer on a representative workload. A single hit metric is never enough to prove good performance; combine execution plans, compile time, logical/physical reads, latency, throughput, CPU, I/O, and data consistency.
