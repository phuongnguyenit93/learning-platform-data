# Using Cache to Mask an Unmeasured Slow Query

> **Chapter:** Design Pitfalls  
> **Module:** DATA_CACHING

A development team receives feedback that the orders screen often takes more than a second to load. Without checking the SQL, the number of queries executed, the connection pool, or serialization time, they immediately add `@Cacheable` with a 30-minute TTL. In the demo, the second request takes only 12 ms, the dashboard shows a 96% hit rate, and the team declares the performance issue fixed. On promotion day, a deployment makes the Caffeine L1 caches on the pods cold, and Redis suffers evictions due to memory pressure. Thousands of concurrent requests re-run the **never-measured query**, the database runs out of connections, p99 spikes, and some customers even see stale order statuses because the TTL is too long.

The problem is not that caching is always bad. The problem is **using a cache to mask a slow query that has never been observed or understood**, leading to engineering decisions based on HIT percentage instead of the true cost of the read path, data freshness, and cache MISS behavior. Caching reduces how often a result must be recomputed or fetched from the source; it is not magic that optimizes the SQL itself. If the source query has a bad execution plan, the ORM executes N+1 queries, the query waits on locks, or there is a bottleneck at the network or connection pool, caching can reduce symptoms at certain times while making the risk of an outage harder to spot.

The lesson **"Using Cache to Mask an Unmeasured Slow Query"** belongs to the **Design Pitfalls** chapter of the **DATA_CACHING** module. The module focuses on designing caches to reduce latency and source load while controlling **correctness, freshness, and capacity**; practicing cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, Caffeine, Redis, Spring Cache, and measuring effectiveness. The foundational question of this lesson is **"Have we measured the true bottleneck before deciding to cache?"**

The Java examples, SQL snippets, numbers, and SLOs are **pedagogical assumptions**, not real system benchmarks. Exact measurement commands depend on the database, JDBC driver, Spring Boot, Caffeine/Redis, and environment. Do not run load-measuring queries or `EXPLAIN ANALYZE` in production without evaluating their cost and operational impact.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **cache-first without baseline** anti-pattern and distinguish reducing observed latency from fixing the root cause of a slow query.
2. Measure **response time, SQL latency, query count, CPU/IO, lock wait, pool wait, serialization, and network time** segment by segment.
3. Establish a **cache disabled/cold/hot** baseline with equivalent traffic, dataset, concurrency, and parameters.
4. Read `EXPLAIN`/`EXPLAIN ANALYZE` and query statistics to form hypotheses about indexes, joins, sorts, cardinality, and N+1 issues.
5. Distinguish between SQL plan, ORM, connection pool, network, contention, and data skew issues.
6. Calculate L1 Caffeine/L2 Redis/source QPS, MISS latency, and the impact when HIT rate drops.
7. Decide when to **optimize SQL**, when to **cache**, and when to do both or neither.
8. Design A/B/canary tests measuring **data correctness, conditional hit rate, p95/p99, DB load, memory, and cost**.
9. Test stampede, TTL, eviction, Redis failures, replica lag, and warm-up when the source query is expensive.
10. Build a checklist and runbook to avoid masking an unmeasured slow source.

## 2. How Attractive Is This Anti-Pattern?

A common implementation:

~~~java
@Cacheable(cacheNames = "orderList", key = "#customerId")
public List<OrderView> getOrders(long customerId) {
    return orderRepository.findOrdersWithItems(customerId);
}
~~~

Manual testing:

~~~text
GET /customers/42/orders first call:  1,240 ms (MISS)
GET /customers/42/orders second call:    12 ms (HIT)
GET /customers/42/orders third call:     10 ms (HIT)
~~~

The team looks at the second request and concludes "more than 100x faster," without knowing:

- **How many SQL statements** does a single MISS execute?
- Does the query scan a large table, join incorrectly, or trigger ORM N+1?
- When an order status changes, is the cache key invalidated properly?
- Will entry size/cardinality cause Redis eviction or heap pressure?
- If Redis is down, L1 is cold, a TTL wave hits, or a release changes the namespace, how much load hits the DB?
- Where are permission/tenant checks and source versions verified on HITs?

This is **success on the cache HIT path**, not proof that the source query has been optimized.

## 3. Define the Performance Problem Before Adding a Cache

Saying "the endpoint is slow" is not enough to choose a tool. Verifiable targets are needed:

~~~text
Workload: GET /orders?customerId=...&state=...
Traffic: 2,500 requests/s at peak.
Dataset: 15 million orders, uneven tenant distribution.
API SLO: p95 <= 200ms, p99 <= 500ms.
Source DB safe budget: 1,200 query executions/s for endpoint.
Consistency: after PUT, must read the new v per contract.
Correctness: no cross-tenant leakage, view not stale beyond 10s.
~~~

The numbers above are **assumptions**; do not apply a single default TTL/p99 to every system.

| Question | Example Answer | Why It Matters |
| --- | --- | --- |
| At which percentile is it slow? | p99 2.1s, p50 50ms | The tail may be caused by contention |
| What is the traffic mix? | 80% hot customers | Hit rate easily looks artificially good |
| Which requests are slow? | Orders with many items | N+1 / row explosion |
| How large is the dataset? | 15M rows; skewed tenants | Query plan skew |
| What freshness is required? | After PUT, must see new status | Invalidation has a cost |
| What absorbs MISSes? | Shared Postgres replica | Cold-start overload |
| Is the query actually slow? | DB 18ms, JSON 600ms | Caching SQL does not fix serialization |

If you do not know the answers yet, start with **instrumentation and baselines**, not TTL.

## 4. Request Timeline Diagram

~~~mermaid
flowchart LR
    HTTP[HTTP request] --> AUTH[Auth/tenant gate]
    AUTH --> L1{Caffeine L1}
    L1 -->|HIT| RESP[Serialization + response]
    L1 -->|MISS| L2{Redis L2}
    L2 -->|HIT| RESP
    L2 -->|MISS| POOL[DB pool wait]
    POOL --> SQL[SQL execute + fetch]
    SQL --> MAP[ORM mapping and DTO]
    MAP --> PUT[Cache put]
    PUT --> RESP
~~~

The approximate time the client observes:

\[
T_{\mathrm{request}}
=T_{\mathrm{auth}}+T_{\mathrm{cache}}
+T_{\mathrm{pool\ wait}}+T_{\mathrm{source}}
+T_{\mathrm{mapping}}+T_{\mathrm{serialization}}+T_{\mathrm{network}}
\]

Parts only add up if they belong to the **execution path**, and async/nested spans may overlap. Do not add nested span durations twice.

~~~text
API response p99               = 920ms
Redis GET                      =   3ms
Waiting DB connection          = 680ms
Actual SQL execution           =  40ms
ORM/DTO + JSON serialization   = 110ms
Other                          =  87ms
~~~

In this example, most of the tail sits in **pool wait**, not SQL execution itself. Optimizing an index might help, but you must not say "SQL takes 920ms" just by looking at endpoint duration.

## 5. Minimum Measurements Before Making a Decision

| Layer | Metric | Question |
| --- | --- | --- |
| API | Requests/s, p50/p95/p99, errors, payload | When is it slow for customers? |
| Cache | L1/L2 hit/miss/error, load, entry age | How much source work is avoided? |
| Pool | Active/idle/pending, acquisition time | Does connection waiting dominate the tail? |
| SQL | Query count/request, duration, rows scanned/returned | Which statement is expensive? |
| DB | CPU, buffer/IO, temp spill, locks | Which resource is bottlenecked? |
| ORM | N+1, lazy-load, mapping time | How many queries does each request run? |
| Serialization | JSON encode bytes/duration | Is the payload too large? |
| Network | RTT, bytes, timeouts | Does a remote hop dominate time? |
| Consistency | Stale reads, sourceVersion, lag | Does a HIT return correct data? |
| Cost | Memory, CPU/GC, Redis egress, DB capacity | Where does the cache shift the cost? |

A 2ms SQL query executed 200 times in a single request still makes the request slow and drives up DB load. Adding a cache hides hot requests but does not fix N+1 on MISS.

## 6. A Minimal Baseline Has Three States

~~~text
A. Uncached baseline: real source path runs, no L1/L2.
B. Cold-cache workload: L1/L2 not warmed yet.
C. Warm-cache workload: production-like hot-key mix.

If multi-tier:
D. L1 cold, L2 warm -> measure Redis/network cost.
E. L1 warm, L2 cold -> check local HIT and freshness.
F. Redis unavailable -> bounded fallback/source budget.
G. Rolling deploy, key schema change -> cold-start wave.
~~~

### Fair Comparison Conditions

- Same dataset, indexes, pool, and database configuration.
- Same hot/cold distribution, concurrency, request rates, and payload sizes.
- Same SQL parameters for large/small tenants and wide/narrow time ranges.
- Know whether the DB buffer cache is warm or cold, separate from the application cache.
- Keep auth/version checks; do not strip correctness controls to get better numbers.
- Report p50/p95/p99 and sample/window, not just the average of a few requests.
- Record background load, test environment, and measurement overhead.

**Do not flush the production cache** arbitrarily to create a baseline. Use isolated traffic replay, budgeted shadow reads, or a small canary with source permits.

## 7. Measure the Actual Queries the Application Sends

An ORM can generate SQL different from what a developer runs by hand. Start from:

1. Tracing the endpoint to identify the repository method that actually runs.
2. Capturing the SQL shape via JDBC instrumentation while protecting sensitive parameters.
3. Recording statement count per request and per transaction.
4. Normalizing the query fingerprint instead of logging raw PII.
5. Recording the DB engine/schema/statistics/bind behavior.
6. Ranking top statements by **total time, frequency, p95, and buffer reads**.
7. Sampling both slow and common cases, not just a single outlier.

Avoid turning on uncontrolled full SQL bind logging in production: order data and customer IDs can be sensitive, and heavy logging creates I/O overhead. Use sampling/redaction per policy.

## 8. Prioritize Queries by Total Cost, Not Only the Slowest Query

Suppose there are three normalized statements:

| Query | Calls/s | Mean DB time | Total DB time per second (estimated) |
| --- | ---: | ---: | ---: |
| Q1: load order summary | 800 | 15ms | 12,000ms |
| Q2: search high-cardinality tenant | 10 | 600ms | 6,000ms |
| Q3: small lookup | 3,000 | 1ms | 3,000ms |

A 600ms Q2 query may be a tail-latency issue that needs fixing, but a 15ms Q1 running 800 times/s creates more **total DB execution time**. This is a load indicator, **not directly equivalent to CPU cores** due to I/O/lock wait times and parallel execution.

Do not only look at the top 10 queries by max duration. Inspect at least:

- **Total execution time** (frequency × cost) to prioritize capacity.
- **p95/p99/query variance** to prioritize tail latency.
- **Rows scanned/returned, buffer hits/reads, temp files** to find root causes.
- **Lock waits and pool waits** to tell whether a query is waiting or burning CPU.
- **Callsite/tenant/parameter distributions** to avoid optimizing the wrong segment.

If a 15ms query is already fast enough but runs unnecessarily due to N+1, fixing the call pattern can be more effective than putting a cache in front of it.

## 9. PostgreSQL: Query Statistics Before Enabling Cache

One approach when using PostgreSQL is `pg_stat_statements` if the extension and configuration are permitted by administration:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Column names and features depend on the PostgreSQL and extension version. Results are **aggregates over the statistics interval**, not per-request p99. `queryid`/normalized text is useful for investigating query shape, though it does not always distinguish different parameter skews. Do not assume the extension is already enabled; if it is unavailable, use other approved database telemetry/tracing.

### Questions to Ask Before Reading the Numbers

1. Since when have the counters accumulated? Was there a reset or restart mid-period?
2. What percentage of traffic actually hits this query rather than being absorbed by cache HITs?
3. Does the query have multiple SQL shapes differing only by bind values or tenant?
4. How many times does one application request invoke a single normalized statement?
5. Which environments or background jobs are included in the counters?

Especially after adding a cache, call counts can drop sharply; **do not conclude the SQL itself got faster just because total time dropped**.

## 10. Read Query Plans Responsibly

Example order list query:

~~~sql
SELECT id, customer_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

In a test environment with comparable data and volume, inspect:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = 101
  AND customer_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

**Note:** `EXPLAIN ANALYZE` **actually executes the query**. For a large `SELECT`, it can read a lot of data and consume significant resources; for data-modifying statements, the risk of side effects is even higher. Only run it in an appropriate environment with timeouts and granted permissions; do not treat it as a harmless "read-only view" command in production.

Read the plan with questions, not intuition:

- Does `Seq Scan` actually read too many rows relative to selectivity, or is a sequential scan the right cheap choice?
- Does `Index Scan` fetch thousands of random tuples and cause random I/O?
- Does `Sort` handle a large row count, stay in memory, or spill to disk?
- Does `Nested Loop` repeat its inner scan too many times?
- How far do estimated rows differ from actual rows? Do statistics need updating or data skew evaluating?
- Did `shared_blks_read` rise because of real I/O or just an unwarmed buffer cache?
- How are planning time, execution time, and network/fetch/ORM mapping time separated?

**Do not assume a `Seq Scan` is automatically a bug.** On small tables or queries returning most rows, a sequential scan can be cheaper than an index. The goal is comparing **latency and resources under realistic workload**, not "forcing every query to use an index."

## 11. Index to Match the Query Before Increasing TTL

For the pattern filtering by tenant and customer and sorting by time/id, a composite index candidate can be evaluated:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_customer_created
ON orders (tenant_id, customer_id, created_at DESC, id DESC);
~~~

This is a **candidate**, not an immediate recommendation to apply blindly. You must examine:

- Do existing indexes already cover it?
- Do filtering, sorting, and `LIMIT` align with the index key order?
- Do large and small tenants have different statistics/plans?
- Does the index increase write amplification, storage, or VACUUM/maintenance cost?
- Does a query selecting many columns still require heavy heap fetches?
- `CONCURRENTLY` has its own transaction/lock constraints and build duration; a migration plan is required.

A good test re-measures `EXPLAIN (ANALYZE, BUFFERS)` across multiple representative parameters **before and after indexing**, plus source p95/p99 and DB resource usage. Do not fix a "slow query" with an index before identifying the real query and real plan, and do not mask an unmeasured query with a cache.

## 12. Offset Pagination and Queries Doing Useless Work

A pattern:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
OFFSET 50000
LIMIT 50;
~~~

Many engines still have to walk through many rows just to discard 50,000 entries. Caching page 1 can yield a high HIT rate, yet users opening deep pages still suffer slow responses. When UX allows a cursor:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:cursor_created_at, :cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Keyset pagination requires **stable ordering**, a matching tuple/order cursor, handling for nulls/timezones, and a policy for snapshots/concurrent inserts. It is not a drop-in replacement for offset in every use case (e.g., jumping to an arbitrary page number). However, if a query is slow due to deep pagination, caching only hot pages **does not fix the cost of the low-hit read path**.

### What Must Be Measured

- p95 for the first page **and** deep pages.
- Rows scanned by the engine, sorts/temporary spills.
- Mapping/response payload time.
- Query plans for a tenant with 100 orders versus a tenant with millions of orders.
- Pagination correctness under concurrent INSERT/DELETE between GETs.

## 13. ORM N+1: Cache Hides the Loop Instead of Fixing It

Example code loading 50 orders and then lazy-loading each order's items:

~~~java
List<Order> orders = orderRepository.findTop50ByTenantId(tenantId);
for (Order order : orders) {
    long itemCount = order.getItems().size();
    // One lazy-load query per order if the collection is not loaded yet.
}
~~~

If the ORM executes 1 query for orders and 50 queries for items, that is **N+1** (exact behavior depends on fetch strategy and persistence context). Caching the entire response list prevents HITs from running the loop, but every MISS still generates 51 statements.

Improvements to measure:

- Projecting only the needed display fields instead of loading the full entity graph.
- Batch fetching or a query loading items by the set of order IDs.
- Controlled join fetch, watching out for row multiplication and pagination issues.
- Aggregate queries if the screen only needs counts/totals.
- Ensuring `open-in-view`/lazy loading does not trigger queries during JSON serialization.

Do not assume join fetch is always fast: a single order with 1,000 items can bloat the result set and memory. **Test SQL count and row/byte counts**, not just HTTP response time.

## 14. When Is a Query Slow Due to Locks, Pool, or Network?

Not every 500ms `repository.findOrders` span is a bad execution plan:

| Bottleneck | Symptoms | How to Check |
| --- | --- | --- |
| JDBC pool wait | Pending connections, high acquisition p99 | Pool instrumentation, thread traces |
| Row/table lock wait | DB wait events / blocked sessions | Lock views, transaction timeline |
| Disk I/O | Read latency, block reads, cache misses | DB storage/buffer metrics |
| Query plan | Rows scanned, CPU/IO-heavy sorts/joins | EXPLAIN + representative binds |
| Network | RTT, throughput, retries/timeouts | Client/DB network traces |
| ORM mapping | Short DB execution, long result conversion | CPU profiler/JFR, allocations |
| JSON serialization | Fast DB query, long response encoding | Request spans + payload bytes |
| Application thread pool | Queueing, executor saturation | Pool queue/active metrics |

If pool wait is the bottleneck because too many concurrent source loads are running, **increasing pool size will not necessarily cure it**; the database may already be overloaded. Check what generates the concurrency, query duration, and throughput capacity before raising limits.

## 15. Quantifying Two-Tier L1 Caffeine and L2 Redis

Let:

- \(Q\): requests/s arriving at the read adapter.
- \(h_1\): L1 hit probability.
- \(h_2\): L2 hit probability **conditioned** on a request having missed L1 and actually looking up Redis.
- \(S\): source loader executions per L2 MISS, before accounting for request coalescing/retries.
- \(t_1,t_2,t_s\): L1, L2, and source time for a single call in the simplified model.

With \(S=1\) and every L1 MISS going through L2:

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)
\]

\[
Q_{\mathrm{Redis\ GET}}\approx Q(1-h_1)
\]

With non-overlapping sequential latency, approximate mean:

\[
\mathbb{E}[T_{\mathrm{lookup}}]\approx
t_1+(1-h_1)t_2+(1-h_1)(1-h_2)t_s
\]

This is the **expected latency of the lookup path**, not a formula for p99 or the full HTTP response. It ignores queue contention, retries, serialization, cache PUT, and mandatory source reads (such as current auth checks). If branches have different fan-out, measure the real model rather than applying the simplified formula.

### Example Source Load Calculation

~~~text
Traffic Q             = 5,000 GET/s
Caffeine L1 hit       = 80%
Redis conditional hit = 90%
Normal source loads   = 5,000 * 0.20 * 0.10 = 100/s
Redis GET             = 5,000 * 0.20 = 1,000/s
~~~

If Redis is empty while L1 still hits 80%, source load can climb to **1,000/s**. If L1 is also cold, source load can approach **5,000/s** before coalescing/source permits. With the same slow SQL, the cache only delays the moment the database must confront it directly.

## 16. A 98% Hit Rate Still Does Not Save p99

Assumed normalized latencies:

~~~text
98% requests HIT: 15ms
2% requests MISS: 800ms
~~~

Average:

\[
\overline T=0.98\times15+0.02\times800=30.7\ \mathrm{ms}
\]

Looking at the 30.7 ms average or 15 ms p95, things look great. Yet **p99 falls inside the 2% MISS branch**, so in this hypothetical two-point distribution, p99 is around 800 ms. In real data, the mixture's p99 depends on each branch's latency distribution and traffic volume; **never compute p99 as a weighted average of per-branch p99s**.

### Reading Dashboards Properly

- Measure **p95/p99 of HIT and MISS separately**, alongside overall metrics.
- Measure p99 by tenant, key cardinality, and query parameter classes.
- If MISS occurs 2% of the time, inspect overall p99, not just p95.
- When hit rate drops from 98% to 90%, the MISS fraction rises from 2% to 10%, **increasing source load fivefold** at the same Q if coalescing does not change.
- Many alerts based on averages or hit rates detect sudden tail degradation too late.

## 17. Caching Turns Source Load Into HIT-Dependency Risk

A resilient operational design must answer:

> If both Caffeine and Redis become unavailable for a period, does the database have enough capacity to handle a reasonable load, or must the application actively shed requests?

Without an answer, raising the hit rate from 95% to 99% only makes the system **more dependent on the cache**. Even a good cache experiences cold starts, evictions, permission/namespace changes, capacity limits, maintenance, and network faults.

### Stress Model

| State | \(h_1\) | \(h_2\) | Q=5,000/s → source |
| --- | ---: | ---: | ---: |
| Normal | 0.80 | 0.90 | 100/s |
| Redis cold | 0.80 | 0 | 1,000/s |
| Half of L1 HITs lost | 0.40 | 0.90 | 300/s |
| Both cold | 0 | 0 | 5,000/s |

If the DB safe budget is **600 source loads/s**, the Redis-cold and both-cold scenarios can exceed the limit by a wide margin. Choose **local/cluster-wide rate limits, concurrency bulkheads, bounded queues, selective warm-up, or load shedding** before assuming cache can protect the source unconditionally.

## 18. Test Both Optimized and Unoptimized Sources

Assume the source query is 700 ms before fixing and 60 ms after fixing. At the same source rate of 600 calls/s:

~~~text
Before: avg 700ms per source call → ~420 in-flight calls
After:  avg  60ms per source call → ~36 in-flight calls
~~~

This is an approximate application of **Little's Law** \(L=\lambda W\) in steady state: average in-flight count equals throughput × corresponding service/response time. Do not use these numbers directly as DB connection pool size; query mix, parallelism, lock waits, variance, and load limits must be benchmarked.

When the source query is faster, cold-cache behavior is typically much more resilient. **Caching and source optimization reinforce each other**: the source remains a viable fallback, Caffeine/Redis reduce steady-state load, and fixing the query reduces the cost of a MISS.

### Do Not Equate "Less DB Time" With "Less DB CPU"

A query blocked on a lock for 700 ms may consume almost no CPU during that wait. A 60 ms query running parallel workers can consume more than 60 ms of single-core CPU. Measure DB CPU/IO/wait categories and total resource consumption rather than equating all latency with CPU.

## 19. Caching Does Not Fix Broken Key Structure or Query Semantics

Adding:

~~~java
@Cacheable(cacheNames = "customerOrders", key = "#customerId")
public List<OrderView> find(long tenantId, long customerId) {
    return repository.findByTenantAndCustomer(tenantId, customerId);
}
~~~

This key **omits the tenant**, risking a cache HIT returning another tenant's value when customer IDs collide. A fast result that leaks data **is not an improvement**.

Another query might accept currency, locale, filter, page, or sort, yet a cache key using only customer ID can return logically wrong data. Before measuring hit rate, verify **result determinism with respect to inputs, authorization scope, and source snapshot/version**.

### Do Not Fix Slow SQL With Unboundedly Wide Cache Keys

A key containing the full request JSON can explode cardinality, hurt hit rate, increase memory usage, and fail to cut source load. Use a canonical key covering fields that affect the result and evaluate the hot-key distribution. Do not put raw PII or tokens into Redis keys or logs for debug convenience.

## 20. Long TTLs Can Make Wrong Results "Fast"

For example, an order status updates from `PENDING` to `PAID` at 10:01, and a 30-minute TTL cache entry is not invalidated. A user reads at 10:02 and gets a cache HIT of `PENDING` in 3 ms.

**Latency SLO passes; correctness SLO fails.**

Questions to ask before choosing a TTL:

- How long may status, payment, or permissions be stale?
- Is there after-commit invalidation? Can event delivery be lost?
- Do L1 Caffeine and L2 Redis coordinate `hardDeadline`/`sourceVersion`?
- Do read-your-writes requests carry a `minVersion` barrier or route appropriately to the source?
- How are derived query pages and aggregate results affected by record updates?

Do not raise TTL just because the query is unoptimized. **TTL does not make a query cheaper**; it only lowers query frequency while increasing the chance of serving stale results.

## 21. Cache Miss Stampedes Multiply Slow Query Cost

A hot key just expired. There are 200 concurrent callers and the source query takes 800 ms. With naïve cache-aside:

~~~java
OrderView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.expensiveLoad(key);
    cache.put(key, value);
}
~~~

Threads can MISS together and trigger many duplicate source calls for the same key. Across multiple JVMs, `Caffeine.get(key, loader)` can coalesce within **a single instance**, not automatically across a cluster. Redis distributed coordination also requires proper deadlines, leases, fencing, and failure handling.

### Tests Must Distinguish Two Types of Storms

| Storm | Cause | Protection Mechanism |
| --- | --- | --- |
| Hot-key stampede | Same key expires / many callers | Local single-flight, distributed coalescing if needed |
| Wide-key miss storm | Thousands of distinct keys cold | Global source QPS/concurrency admission, queue limits |

If you only add single-flight without fixing the query and without a global source budget, a cold Redis across 10,000 keys can still overload the DB.

## 22. Rarely Reused Data and High Cardinality

A cache is added for a 500 ms query, but 1 million combinations of filter/sort/page almost never repeat. A 2% hit rate means:

- Nearly every request still runs the slow query.
- Redis must store many entries, key overhead, and payloads.
- Eviction churn drives up CPU and network usage.
- Invalidation is hard because query results depend on many records.
- Users still suffer p99 near source latency.

**Caching does not fit every slow query.** For high-cardinality or ad hoc queries, first revisit product requirements, pagination/search engines, materialized results, query plans, indexing, and query cost caps. If caching is used, segment hot workloads and enforce an admission policy with measurable benefit.

## 23. Negative Caching Does Not Turn a Failing Query Into Not-Found

Suppose a source lookup by ID takes 700 ms and a fraction of requests ask for nonexistent IDs. The team stores `Optional.empty()` with a 10-minute TTL to avoid re-querying.

This is only valid when **the source has successfully answered that the record does not exist**. Three states:

~~~text
Cache MISS -> source FOUND P18: cache positive.
Cache MISS -> source confirms ABSENT: optional negative cache.
Cache MISS -> DB timeout/connection error: FAIL, never ABSENT.
~~~

An anti-pattern:

~~~java
try {
    return repository.findById(id);
} catch (Exception ex) {
    return Optional.empty(); // DB error gets conflated with nonexistence!
}
~~~

If this result is negative-cached, the app can return a very fast 404 for the entire TTL even though the record exists in the database. A dashboard may report **successful cache HITs**, masking both the slow query and source errors.

Tests must verify: DB timeouts do not produce `ABSENT`, new requests still find the data once the source recovers, a new INSERT invalidates the negative entry, and cache keys always preserve tenant/scope.

## 24. Cache Errors Differ From Source Errors; Measure Both

A Redis `GET` timeout does not mean the Redis key does not exist. A Redis `SET` timeout can occur **after Redis already executed the command** when the response is lost. A service may fall back to the source when Redis fails, but it must classify the error clearly and bound source traffic.

| Condition | Logic Branch | Test Oracle |
| --- | --- | --- |
| L1 MISS, Redis NIL | Cache miss | Loader may run |
| Redis timeout/reset | Cache error | Budgeted fallback or 503, never assume ABSENT |
| Redis deserialize error | Cache data/error | Reject incompatible value, reload/error policy |
| Source DB timeout | Source error | Do not cache false 404/empty |
| Source success, Redis PUT fail | Cache write error | May return source value per contract |
| Source write commit, Redis EVICT fail | Invalidation error | Do not silently serve stale data |

If the source query is still expensive, falling back on Redis errors **can become the primary outage vector**. Therefore, deciding to "catch Redis exceptions and call the DB" must be paired with global source rate/concurrency budgets, bounded queues, and retry/deadline policies.

## 25. Do Not Ignore the Cost of Keeping Data Correct

When caching order responses, a payment update or added item makes many cached entries invalid:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Spring service
    participant DB as Database
    participant O as Outbox/events
    participant R as Redis L2
    participant A as Caffeine L1 A
    participant B as Caffeine L1 B
    U->>S: Update order status to PAID
    S->>DB: UPDATE + COMMIT version 19
    S->>O: Durable invalidation metadata
    O->>R: Invalidate affected cached keys
    O-->>A: Apply version/invalidation
    O-->>B: Apply version/invalidation
~~~

Cache cost is not just `GET`:

- Cache key derivation and serialization/deserialization.
- `PUT`, `EVICT`, event publishing, and subscribers.
- Reverse/dependency indexes for query aggregates and search results.
- Reconciliation when events are lost or services restart.
- Miss/cold regeneration, Redis memory, JVM heap/GC, and network.
- Source version/authorization checks that cannot be skipped just because of a HIT.

If data changes frequently, invalidation cost can approach or exceed HIT savings. An optimized 15 ms source query is sometimes **cheaper and easier to keep correct** than a multi-tier cache with complex TTLs, outboxes, and invalidation.

## 26. Cache Value Must Be Evaluated Against Regeneration Cost

A simple decision model:

\[
B_{\mathrm{net}}
=C_{\mathrm{avoided\ source}}
-C_{\mathrm{cache\ lookup}}
-C_{\mathrm{cache\ maintenance}}
-C_{\mathrm{consistency\ risk}}
\]

Here, `consistency risk` is a risk/SLO assessment term rather than something always directly convertible to exact dollars. A concrete economic evaluation must include RAM, CPU, network, database costs, incident impact, and engineering/testing effort.

Examples:

| Query Type | Source Execution | Read Frequency | Reuse | Worth Caching? |
| --- | --- | --- | --- | --- |
| Public product detail | 50ms | High | Repeated by ID | Potentially worth it, with right version/TTL |
| Transaction status | 15ms | High | Changes frequently | Weigh consistency/invalidation cost |
| Ad hoc analytics filter | 900ms | Low | Rarely repeats | Prioritize optimizing/limiting compute |
| Static config | 3ms | Very high | Rarely changes | Local cache can be useful |
| Permission decision | 5ms | High | Sensitive to revoke | Do not cache stale ALLOW under strict policy |

Durations are illustrative only. **A slow query is a signal to measure, not an automatic license to cache**; correctness and workload reuse decide.

## 27. Memory, Eviction, and JVM Costs Also Need a Baseline

Caffeine stores a Java object graph, not just the JSON payload size. For instance, a 1 KiB JSON DTO can consume well over 1 KiB of heap due to object headers, references, Strings/arrays/collections, and allocator overhead. Redis also incurs key/value metadata, allocator fragmentation, and replication/persistence overhead.

### Capacity Testing

1. Measure unique key counts per namespace/tenant.
2. Capture a histogram of entry payload sizes, not just the average.
3. For Caffeine, profile retained heap size/JFR and GC allocation rate.
4. For Redis, measure `used_memory`, `used_memory_dataset`/memory stats, and `evicted_keys` per node according to capabilities/version.
5. Measure TTL churn, `PUT`/EVICT rates, and serialization CPU.
6. Test high-cardinality traffic to verify cache admission/eviction does not add source load.
7. With multiple release namespaces, account for **double memory footprint** during rolling deploys.

A cache whose hit rate rises from 90% to 92% while doubling Redis memory, increasing GC pauses, and complicating invalidation may not be worth it. Do not track hit rate while ignoring **the cost of sustaining that hit rate**.

## 28. Decision Matrix: Source Query vs. Reuse Pattern

| Source | High Cache Reuse | Low Reuse / High Cardinality |
| --- | --- | --- |
| **Optimized, still expensive** | Caching is well-founded; measure TTL and cold behavior | Optimize product/workload, selective precomputation |
| **Unoptimized, expensive** | **Measure and fix source first or in parallel**; cache only supports | Prioritize SQL/index/ORM/query limits, avoid full-keyspace caching |
| **Cheap and stable** | Cache only if total savings are substantial | Usually avoid adding a cache layer |

A selection workflow:

~~~mermaid
flowchart TD
    A[Endpoint slow] --> B[Measure source and request spans]
    B --> C{Dominant cost known?}
    C -->|No| D[Improve instrumentation / baseline]
    D --> B
    C -->|Yes| E{SQL/ORM/pool bottleneck?}
    E -->|Yes| F[Optimize source path / capacity]
    E -->|No| G[Fix other bottleneck first]
    F --> H{Source still costly + reusable?}
    G --> H
    H -->|Yes| I[Design cache with freshness + fallback budget]
    H -->|No| J[Keep source path simple]
    I --> K[Canary / cold + warm verification]
    J --> K
~~~

The order is not rigid: a heavily overloaded system might need **temporary caching to relieve pressure while fixing the query**, provided it is recorded as a mitigative measure with a deadline and tracked source debt, **not declared as a root-cause fix**.

## 29. Spring Boot: Create Spans Measuring the MISS Path Instead of Only the Controller

An endpoint with `@Cacheable` needs observability on both the **request span** and the **source-loader span**. On a HIT, the cached method body may not run; on a MISS, the loader runs and the trace must show the corresponding SQL/query mapping.

~~~java
@Service
class ObservedOrderSource {
    private final OrderRepository repository;
    private final MeterRegistry registry;

    ObservedOrderSource(
            OrderRepository repository, MeterRegistry registry) {
        this.repository = repository;
        this.registry = registry;
    }

    List<OrderDto> load(OrderQuery query) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "ok";
        try {
            return repository.fetchPage(query);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            sample.stop(registry.timer(
                "orders.source.load",
                "outcome", outcome,
                "queryShape", "orders_page"));
        }
    }
}
~~~

This illustrative snippet needs imports and DTO/repository types; `Timer`/`MeterRegistry` belong to Micrometer. To prevent data leaks and cardinality explosions, tags use **controlled buckets** such as `queryShape=orders_page` and `outcome=ok/error`; never put `customerId`, raw SQL bind values, cache keys, emails, or request IDs into metric labels.

### Measuring Source Executions Properly

The source layer should record:

~~~text
orders.source.load.count
orders.source.load.duration
orders.source.load.error_count
orders.jdbc.statement_count_per_request
orders.jdbc.query_duration
orders.db.pool.acquire_duration
orders.mapping.duration
orders.response.serialize_duration
~~~

These names are **suggested instrumentation**, not a claim that Spring/Micrometer auto-generates all of them. Source method counts do not equal SQL statement counts: one loader can run multiple queries, and loads can be retried. Combine tracing/JDBC observation with DB-side statistics.

## 30. Measuring the Source Path Properly When Spring Cache Uses Proxies

~~~java
@Service
class CachedOrderReader {
    private final ObservedOrderSource source;

    CachedOrderReader(ObservedOrderSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "ordersByCustomer",
        key = "@ordersKeyFactory.keyOf(#p0)"
    )
    public List<OrderDto> read(OrderQuery query) {
        return source.load(query);
    }
}
~~~

`ordersKeyFactory` is a hypothetical bean that canonicalizes tenant, customer, filter, sort, and schema version (without raw PII). If code calls `this.read(query)` from a method in the same bean under AOP proxy mode, cache advice can be bypassed. Integration tests must invoke the **Spring-managed bean through its proxy**, verifying:

1. First call MISS → `source.load` executes, JDBC statements are measured.
2. Second call HIT → expensive source loader does not run; authorization is still checked at the facade if required.
3. Keys for two different tenants/filters do not collide.
4. When the source commits a new version, invalidation/version gates prevent serving stale cache entries.
5. When Redis GET fails, the handler neither turns errors into `ABSENT` nor floods the source.

Measure both paths **separately**. If you only place a Timer inside `source.load`, the HIT path will not record that Timer; that is **expected behavior**, not missing metrics, as long as separate lookup metrics exist to compute miss/hit rates.

## 31. Hikari/DB Pool: Finding Bottlenecks That SQL Indexes Cannot Fix

Spring Boot commonly uses connection pools like HikariCP; actual Actuator/Micrometer metric names depend on version and configuration. Values worth collecting:

- Active/idle/total connections and pending/waiting threads.
- Connection acquisition duration and timeout count.
- DB max connections, active transactions, and long-running transactions.
- Query execution duration **after acquiring a connection**, separated from acquisition.
- Application thread pool queues and HTTP concurrency.

### Avoid the "Bigger Pool = Faster" Formula

Assume the DB can sustain 100 concurrent short queries. If the application opens 800 connections, lock contention and CPU scheduling can make **every query slower**. Adding a cache temporarily lowers pending requests, only for the source to get slammed when cold.

Load-test across concurrency levels:

~~~text
RPS:        100, 300, 600, 900, 1200
Measure:    DB CPU/IO, source QPS, pool waiting,
            query p95, API p99 and errors.
Stop when:  preset safety threshold exceeded.
~~~

The results identify the throughput breaking point and safe recovery budget. Do not benchmark by sending unbounded traffic into production.

## 32. Query Measurements Must Account for Tenant, Data Skew, and Bind Parameters

A query can return in 10 ms for a tenant with 500 orders yet take 1.2 s for a tenant with 5 million orders. Testing only customer 42 and pre-warming it in cache fails to evaluate source cost for large tenants.

### Representative Parameter Matrix

| Group | Assumed Data | Purpose |
| --- | --- | --- |
| Small tenant | 1,000 orders | Light baseline |
| Large tenant | 5,000,000 orders | Test skew/selectivity |
| Recent 24h | Few rows, selective | Check index/filter |
| All history | Many rows | Scan/sort/temp spill |
| Hot customer | 20% of traffic | Cache reuse |
| Cold customer | Unique IDs | Uncached/query cost |
| Empty result | 0 rows | Query overhead/negative caching |
| Wide payload | Many order items | Mapping/serialization |

When query parameter distributions shift, the database may switch between generic/custom plans or alter planner estimates depending on engine and driver. Measure **actual execution plans across multiple parameter classes** and maintain representative data statistics.

### Data Snapshots Affect Benchmarks

A test database with 1,000 rows will not reproduce the plan, sort, or I/O behavior of a multi-million-row dataset. Use a synthetic dataset with size and distribution close to real workloads while **excluding production PII**. Record the data generation seed and when `ANALYZE`/statistics ran.

## 33. SQL Plans Change After Deployment Without Touching SQL

The same query shape can change plans after:

- Rapid row growth or skewed data distribution.
- Stale or refreshed statistics.
- Adding/dropping indexes, schema changes, or partitioning.
- Database version upgrades or optimizer setting changes.
- Bind parameter protocol, ORM-generated SQL, or collation changes.
- Transaction isolation, memory config, or concurrency changes.

Therefore, do not save just one `EXPLAIN` screenshot from a developer laptop. During review, record the **query fingerprint, representative bind classes, plan nodes/counters, observed latency, and DB version** at baseline. If automating, add performance regression tests on **latency/query count** and plan sanity checks, without brittlely locking the entire plan text since valid plans can evolve.

### When Is a Plan Regression the Real Cause?

Choosing a different index does not automatically mean the query slowed down. Compare actual rows, execution time, resource consumption, and query mix. Avoid "fixing" plans with forced index hints or database-wide planner overrides without evidence and a rollback path.

## 34. A/B Testing: Source Optimization First, Cache Second

Instead of simply comparing "no cache" and "warm cache," design four configurations:

| Group | Source Query | Cache | Question |
| --- | --- | --- | --- |
| A | Baseline | Off | True cost without cache? |
| B | Optimized | Off | How much does SQL/ORM tuning give? |
| C | Baseline | On | Cache lowers calls, but how expensive is the source still? |
| D | Optimized | On | Incremental cache benefit on top of a healthy source? |

### Measure Under the Same Workload

- API p50/p95/p99 and error rate.
- Source query executions/s and SQL statements/request.
- DB CPU/IO/pool/lock waits and cost per source call.
- L1/L2 hit/miss/error, Redis memory/PUT/eviction.
- Correctness: stale reads, read-your-writes, tenant key isolation.
- Cold-cache/release/Redis outage impact and recovery time.
- Operational cost and project complexity.

If B (optimized query, cache off) already meets SLOs and DB capacity, D might still make sense at high scale, but it must prove benefits **exceed consistency and infrastructure costs**. If C looks good warm yet breaks in a cold test, do not deploy it as a complete solution.

## 35. Guardrailed Canary Rollouts, Not "Enable Cache for 100%"

A relatively safe rollout plan:

1. **Observe-only:** add metrics/tracing before changing logic; use controlled sampling.
2. **Optimize source:** index/ORM/query rewrite, verify plans across representative parameters.
3. **Small canary:** one traffic/tenant group with cache enabled, control group without cache; keep request mix equivalent.
4. **Measure:** compare p99, DB load, cache hit, stale/error/evict, heap/Redis memory.
5. **Simulate loss:** in a test environment, simulate Redis unavailable/cold + L1 restart; verify source budget.
6. **Expand gradually:** increase only when correctness and recovery guardrails pass.
7. **Rollback ready:** ability to disable cache safely **without overloading the source**; if DB cannot take full load, use rate-limited fallback instead of abruptly turning off all caching.

Never pit an A/B cohort of all hot users against a cohort of all cold users; use randomization/stratification or matched traffic analysis. Adding cache also alters the source query distribution, so when comparing DB latency check whether **the remaining queries hitting DB** differ from before (selection bias).

## 36. Regression Tests: Verify Source Query Count and Consistency

A simple logical test:

~~~text
Given:
  Cache disabled, representative tenant fixture 50 orders.
When:
  Request order list including item counts.
Then:
  Query statement count <= agreed budget (e.g., 3).
  Result rows, order, pagination correct.

Given:
  Cache enabled, same query.
When:
  First request MISS, second HIT.
Then:
  Loader runs once in sequential case.
  Authoritative permission check still runs per policy.
  Value/sourceVersion identical within freshness contract.
~~~

Count SQL via instrumentation in an integration environment; do not rely on Mockito counts on a repository method if that method still emits 51 statements. DataSource proxies, profilers, or test observers can be used, provided they are compatible with JPA, transactions, pooling, and framework versions.

### Avoid Flaky Time-Based Unit Tests

Avoid `Thread.sleep(1000)` and exact 20ms latency assertions in CI. Test Caffeine TTL using a fake `Ticker` and business `hardDeadline` via an injected `Clock`; Redis server-side TTL integration tests can use bounded polling with tolerance. Performance benchmarks belong in isolated traffic runs with statistical windows/thresholds, not unit-test timing assertions.

## 37. Case Study: Cache "Solved" Order Queries in the Demo

**Assumed context:**

~~~text
Application: Spring Boot, 12 pods
Caffeine L1: TTL 30s
Redis L2: TTL 15 minutes
Database: PostgreSQL, 12 million orders, 70 million order_items
Workload: 4,000 requests/s, many hot customers
Normal L1 hit: 70%
Normal L2 conditional hit: 80%
API SLO: p95 <= 200ms, p99 <= 500ms
~~~

Initially, `GET /customers/{id}/orders` had p99 > 1,000ms. Developers added `@Cacheable` on the whole `List<OrderView>`, ran three requests for the same customer, and saw the second request take 12ms. The team considered increasing TTL from 15 minutes to one hour for a higher HIT rate.

### Measurements When the Team Began Investigating

| *Assumed* Metric | Initial State |
| --- | ---: |
| Warm API p50 | 16ms |
| Warm API p95 | 640ms |
| Warm API p99 | 1,200ms |
| Source loader mean | 620ms |
| SQL statements per MISS | 51 |
| DB pool acquisition p99 | 300ms during peak |
| Returned data | Up to 50 orders with items |
| Normal source load | About 240/s |

With \(Q=4000\), \(h_1=.70\), \(h_2=.80\):

\[
Q_{\mathrm{source,normal}}
=4000(1-.70)(1-.80)=240\ \mathrm{loads/s}
\]

The most important finding was not the hit rate, but that **each MISS generated 51 SQL statements**: 1 query for orders + 50 queries loading items via a lazy association. Even if each statement was small, total latency and DB calls were excessive and held pool connections too long. At steady state, that is roughly 240 × 51 = **12,240 statements/s** in a model with no retries where every MISS fetches 50 orders. This figure must be verified with JDBC/DB metrics rather than inferred solely from method calls.

## 38. Investigate the Source Step by Step Instead of Sizing a Bigger Cache

### Step 1 — Profile the Request and Database

Traces showed:

~~~text
HTTP handler
  ├─ Auth/tenant check         8ms
  ├─ Caffeine lookup          <1ms
  ├─ Redis lookup             4ms
  ├─ Source/pool/ORM        ~600ms
  │    ├─ Get DB connection
  │    ├─ Load order page      1 query
  │    ├─ Lazy load items     50 queries
  │    └─ DTO mapping
  └─ JSON + response          15ms
~~~

Span durations and details above are illustrative only; do not assume components always sum linearly, especially under async execution.

### Step 2 — Measure SQL Count

In a Spring integration test with 50 orders, the original version emitted exactly 51 statements. Inspect the ORM fetch strategy, add projections/batch fetching, or query counts/items in a bounded number of queries. **Do not just grow the connection pool** to run 51 statements faster.

### Step 3 — Check the Database Plan

Analyzing the orders query by tenant/customer/order-by revealed an index candidate unsuitable for the sort/pagination. Create an index carefully and re-measure execution plans, rows, and buffers across large and small tenants. For items, use a batch query by order IDs rather than querying per order when contract and SQL semantics allow.

### Step 4 — Re-Measure With Cache OFF

Assumed post-optimization results:

| *Assumed* Metric | Before | After SQL/ORM Fix |
| --- | ---: | ---: |
| SQL statements/MISS | 51 | 2 |
| Source loader mean | 620ms | 55ms |
| DB query executions/s at 240 loads/s | 12,240 | 480 |
| Product output/version | Matches baseline | Matches baseline (verified) |
| DB pool waiting under test | High | Reduced |

Approximate in-flight source requests via Little's Law for intuition:

\[
L_{\mathrm{before}}\approx240\times0.620=148.8
\]
\[
L_{\mathrm{after}}\approx240\times0.055=13.2
\]

This models **in-flight loaders**, not exact pool size, since a loader can include CPU/serialization, connections are not held for the entire duration, and requests vary in concurrency. Even so, it quantifies the drop in pressure.

### Step 5 — Decide Whether to Keep the Cache

After query optimization, source loads take only ~55ms. Caching can still be useful if throughput is high and hot-key reuse is strong, but **TTL no longer has to be stretched regardless of consistency just to hide 620ms**. You can consider lowering TTL, adding version-aware invalidation, and setting a realistic source budget.

## 39. Same Case Study: Test Redis Cold Before Declaring Done

If only Redis L2 is cold while Caffeine L1 still hits 70%:

\[
Q_{\mathrm{source,cold\ L2}}
=4000(1-.70)=1200\ \mathrm{loads/s}
\]

With the old 51-statement/MISS query, SQL load could reach roughly **61,200 statements/s** in the assumed model. After cutting to 2 statements/MISS, the corresponding load is **2,400 statements/s**. This is not proof by itself that the DB survives 1,200 loads/s, yet it shows why optimizing the source makes cold recovery far more resilient.

### Test Matrix

~~~text
Scenario A: Redis L2 warm, L1 warm
Scenario B: Redis L2 cold, L1 warm
Scenario C: Redis L2 cold, L1 A restart/cold
Scenario D: Redis outage, no Redis GET allowed
Scenario E: All cache tiers cold, 5,000 distinct keys burst
~~~

For each case, measure:

- Actual source loader calls and SQL statements/s across all JVMs.
- DB CPU, IO, pool wait, active transactions, and API errors.
- Response p95/p99, request deadline, retry attempts.
- Distinct Cache HIT/MISS/ERROR, Caffeine/Redis memory/evictions.
- SourceVersion, tenant, authorized access, and read-your-writes.

### Data-Driven Acceptance Criteria

If the optimized DB has a safely tested budget of 1,500 source loads/s, Redis cold + L1 warm at 1,200/s **can fit within the assumed load budget**, whereas all-cold at 4,000/s still exceeds it. Rate/concurrency admission, bounded queues, interactive traffic priority, and selective warm-up are required. **Never trade away correctness just to return HTTP 200.**

The case study conclusion is not "remove caching," but:

> We reduced source cost first, then measured how much extra caching saves and what residual risk remains when HITs vanish.

## 40. Concurrency Testing: Cache MISS Must Not Multiply N+1 Cluster-Wide

To catch regressions when SQL is optimized or when caches are cold, tests must include **concurrency**, not just sequential requests:

~~~text
Given:
  Two independent Spring Boot JVMs A and B.
  PostgreSQL has representative synthetic dataset.
  L1 Caffeine A/B and Redis L2 for key K are empty.
  Order source loader returns version 18 after controlled delay.
When:
  Start 100 requests at the same instant, mixed A/B.
Then:
  All responses correct tenant/version and deadline.
  Source executions within the documented coalescing budget.
  Actual SQL statements per execution within optimized bound.
  DB pool pending/source inflight within configured budget.
~~~

**Caffeine `Cache.get(key, mappingFunction)` supports atomic per-key computation within one local cache instance**, yet does not guarantee an exactly-once source call across two JVMs. Spring `@Cacheable(sync=true)` also depends on the cache provider and is not automatically a distributed lock. Tests must measure source loads **across the whole cluster**, not only on A.

### Two Types of Concurrency

1. **Same hot key:** 100 requests for K, verifying single-flight or duplicate-load bounds.
2. **Many distinct keys:** 100 requests for 100 keys, verifying global rate/concurrency limits because per-key single-flight cannot coalesce distinct keys.

To stay deterministic, use `CountDownLatch`/barriers before loader completion, futures with timeouts, and executor cleanup in `finally`. Do not rely on `Thread.sleep(50)` to "hope 100 threads are all running."

## 41. Test Source Failures and Cache Errors — Do Not Mask Slow Queries With 404

A test scenario matrix with multiple branches:

| Given | When | Then |
| --- | --- | --- |
| Valid cache HIT P18 | Read K | Do not run expensive loader |
| L1/L2 MISS, source FOUND P18 | Read twice sequentially | Loader runs once, then HIT |
| L1/L2 MISS, source timeout | Read K | Do not cache false `ABSENT`; 503/fallback per policy |
| Redis GET timeout, source healthy | Read K | Bounded source fallback, ERROR metrics |
| Redis GET timeout, source overloaded | Read K | Bounded 503/load shedding, do not flood DB |
| Redis PUT timeout after source FOUND | Read K | May return source data, record PUT error |
| Redis EVICT fails after write commit | Read current K | Invalidation retry/version barrier, no stale success |
| Caffeine P18, request minVersion19 | Read K | Do not return P18 even if TTL remains |
| Cached query empty, after INSERT | Read query | Invalidate membership or generation |
| Tenant B with same ID as tenant A | Read B | Never HIT A's value |

### An Easily Missed Bug: Partial Source Results

A join query returns partial rows before the loader throws an exception, and a mapper catches it and returns a shorter list. If the app caches that list as a full result, subsequent HITs return a **fast yet incomplete** payload. Tests must assert completeness markers, row counts, pagination semantics, and never PUT when the source fails mid-stream.

## 42. Avoid "Pretty" Yet Misleading Measurements

### 42.1. Measuring Only Hot Keys

A load test sends 1,000 requests to the same 10 customers and achieves a 99.9% hit rate. Production has 100,000 distinct customers. Results are unrepresentative; preserve realistic traffic distributions and key cardinality.

### 42.2. Counting Cache Hits Inside "Query Latency"

A dashboard measures a repository method `getOrders` wrapped with `@Cacheable` and reports a 10ms average, while actual SQL on MISS still takes 700ms. Measure source SQL separately so paths are not conflated.

### 42.3. Measuring Only p50/Average

At a 98% hit rate, p95 can look clean while p99 falls into the slow MISS branch. Measure the tail of the mixture directly instead of averaging per-tier p99s.

### 42.4. Benchmarking on a Small DB

A test DB with 10,000 orders behaves very differently from production with tens of millions: indexes, cardinality, joins, and planner choices diverge. Generate datasets close to real scale and distribution; avoid copying PII.

### 42.5. Changing Multiple Things at Once

Rewriting the query, enlarging the pool, adding an index, enabling Redis, and changing HTTP compression in a single deployment makes it impossible to attribute gains to caching. Run staged A/B experiments and record configs/versions.

### 42.6. Forgetting DB Buffer Pool Warm State

The first SQL run is slow because data is not yet in the DB buffer cache, while the second run is fast even **without an application cache**. Separate application/Redis caching from database page/buffer caching in benchmarks.

### 42.7. Measuring Source Frequency Without Cost per Source Call

After caching, SQL calls drop by 90%, yet the remaining calls belong to large tenants and complex cold queries whose p99 is higher. Account for selection bias in the remaining source loads.

### 42.8. Forgetting Data Correctness

An "optimization" returning missing items, the wrong tenant, or 30-minute-stale data does not pass even if latency drops. Correctness assertions must remain independent of performance.

## 43. Runbook When a Slow Endpoint Has Been Masked by Caching

### Phase A — Triage

1. Identify violated SLOs and affected endpoints, tenants, and parameter classes.
2. Collect request traces and L1/L2 hit/miss/error metrics; check deployment and cache eviction timestamps.
3. Measure actual source loads and SQL query fingerprints.
4. Check DB CPU/IO/pool wait, lock contention, slow query stats, and JVM serialization/GC.
5. Distinguish cold caches, network faults, SQL plan regressions, or traffic-mix shifts.

### Phase B — Protect the System Under Overload

1. Keep **valid** cache entries rather than clearing everything to "reset."
2. Limit source requests/s and in-flight loads **cluster-wide**.
3. Use bounded queues/deadlines and fail-fast/503 when capacity is exhausted.
4. Prioritize live critical traffic; pause wide warm jobs and unnecessary retries.
5. Only use stale grace when data and permissions permit; never extend TTLs for payments or permissions.

### Phase C — Find and Fix the Root Cause

1. Capture real SQL, query counts, and representative parameters in a safe environment.
2. Inspect `EXPLAIN`/`EXPLAIN ANALYZE BUFFERS` and DB wait events; check statement counts/ORM N+1.
3. Form falsifiable hypotheses: wrong index, row explosion, locks, pool, serialization, etc.
4. Test query rewrites, indexes, or DTO projections on the same workload, comparing source performance and correctness.
5. If the source remains expensive and reuse is high, design caching with proper TTL, invalidation, versioning, keys, and cost.

### Phase D — Verify and Roll Out

1. Run a four-way A/B comparison: old/optimized query × cache off/on.
2. Test Redis cold/outage, rolling pod restarts, and TTL waves in a test environment.
3. Measure API p99, source QPS, DB pool, actual SQL count, hit/miss, memory, and stale reads.
4. Deploy via canary; set rollback guardrails so disabling cache does not collapse the DB.
5. Document the decision and remaining technical debt if caching is used as a temporary pressure-relief measure.

### Actions to Avoid

Do not arbitrarily run `FLUSHALL` on production Redis, do not raise TTLs to hours to hide the issue, do not weaken authorization/consistency checks, do not raise JDBC pool sizes unboundedly, and do not treat a successful Redis `PING` as proof the database is safe.

## 44. Architecture Decision Record (ADR) Template

A team should document **why a cache was added** and the triggers to revisit the decision:

~~~text
Decision: Cache product/order summary after source optimization.
Context:
  Traffic shape: 4,000 GET/s, 70% L1 HIT, 80% conditional L2 HIT.
  Source query optimized: 51 -> 2 statements/MISS.
  Source latency: 620ms -> 55ms on representative test data.
  DB safe tested budget: 1,500 source loads/s.

Cache:
  L1: Caffeine, bounded size, short TTL.
  L2: Redis, namespaced keys and value sourceVersion.
  Invalidation: after-commit/durable pathway for mutable data.
  Source fallback: global load rate/concurrency cap.

Guardrails:
  No stale read below required minVersion.
  No cross-tenant cache key collision.
  API p99 and SQL statements/MISS monitored.
  Redis cold recovery does not exceed source budget.
  Error, negative, empty semantics verified.

Alternatives:
  Source-only optimized, materialized views,
  partial hot-key cache, pagination/query rewrite.

Review trigger:
  Query/source metrics regress, invalidation complexity grows,
  hit rate deteriorates, Redis/heap costs increase,
  or business freshness policy changes.
~~~

An ADR does not replace tests, but it prevents future teams from forgetting why TTL limits, key scopes, or source budgets were chosen. If the record only says "turned on Redis to lower p99" with no baseline, treat it as an unaddressed design risk.

## 45. Scenario Exercises With Suggested Answers

### Exercise A — 100x Faster Demo

The first request takes 1,200ms and the second takes 12ms after adding a cache. Can we say the source query was optimized 100x?

**Hint:** No. Cache HITs bypass the source; you must measure the SQL/MISS path itself before and after, including total query count and database cost.

### Exercise B — One Request With 51 SQL Statements

A repository method returns 50 orders and lazy-loads items per order; the trace shows 51 statements. Does increasing Redis TTL fix the N+1?

**Hint:** No. TTL makes fewer requests run N+1, yet every MISS still costs 51 statements. Use projections, batch fetching, or query redesign.

### Exercise C — 600ms Query That Runs Infrequently

Q1 takes 15ms and runs 800 times/s; Q2 takes 600ms and runs 10 times/s. Which query has greater total execution time?

**Hint:** Q1 = 12,000ms/s, Q2 = 6,000ms/s. Still, Q2 can remain a p99 problem. Prioritize by frequency, tail, and resources.

### Exercise D — Clean p95, Bad p99

98% of requests take 15ms; 2% take 800ms. Why can p95 look good while p99 looks bad?

**Hint:** p99 sits inside the 2% MISS branch of the two-point distribution; do not compute p99 by averaging per-tier p99s.

### Exercise E — Cold Redis

Q=5,000/s, L1 HIT 80%, L2 conditional HIT 90%. Compute source loads/s in normal operation and when Redis is cold with L1 unchanged.

**Hint:** Normal 100/s; cold Redis roughly 1,000/s without coalescing or retries.

### Exercise F — Both Caches Cold

With Q=5,000/s and a source capacity of only 600 loads/s, can we skip source budgeting because "the cache will warm up gradually"?

**Hint:** No. Potential load is 5,000/s; global limits, bounded queues/deadlines, and selective warm-up are required.

### Exercise G — Source Slow Because of Pool

API p99 is 900ms, DB acquisition is 680ms, and actual SQL is 40ms. Will adding an index guarantee lowering the 900ms?

**Hint:** No. Investigate pool contention, concurrency, and long transactions instead of calling the whole source span "SQL execution."

### Exercise H — Is Seq Scan Always a Bug?

`EXPLAIN` shows a sequential scan on a 500-row table. Should we immediately add an index to "eliminate Seq Scan"?

**Hint:** Not by default. Queries returning many rows or hitting small tables can be faster with sequential scans; measure actual cost, latency, and workload.

### Exercise I — Good Query Plan on a Dev Machine

Dev has only 1,000 orders while production has 15 million. Is that enough to prove an index is good?

**Hint:** Not yet. Dataset size, distribution, statistics, and bind parameters alter plans. Test with a representative workload in a safe environment.

### Exercise J — Very Large Customer

A query with the same SQL shape runs fast for a small tenant yet slowly for a large tenant. Why is caching one hot customer insufficient proof?

**Hint:** The test is skewed; other tenants still MISS and pay the high cost. Benchmark across parameter classes and tenant sizes.

### Exercise K — Offset Page 50,000

A deep pagination endpoint is slow, so the team caches page 1. Does that solve deep pagination?

**Hint:** No. Address the cost of offset sorting/scanning; consider keyset/cursor pagination where product semantics allow.

### Exercise L — Cache Key Missing Tenant

`@Cacheable(key="#customerId")` is used on a query that takes `tenantId`. Cache HITs return very fast. What is wrong?

**Hint:** Possible cross-tenant data leak. Keys must include tenant and every field affecting the result; authorization still runs before returning cached results.

### Exercise M — 30-Minute TTL for Payment Status

The API returns `PENDING` in 3ms even though the DB already committed `PAID`. Latency tests pass; what is the verdict?

**Hint:** Correctness failure. Use version-aware invalidation/RYW; do not stretch TTLs just because the source is slow.

### Exercise N — Negative Cache From Timeout

The DB times out, the service catches it and returns `Optional.empty()`, and Redis caches 404 for 10 minutes. What is wrong?

**Hint:** Source errors are conflated with ABSENT; never cache false not-found entries.

### Exercise O — Redis GET Timeout

Redis times out, though the key might still exist. The service treats it as MISS and calls the DB unboundedly. What is the risk?

**Hint:** Source overload during network faults; separate cache ERRORs, enforce source budgets, retries/deadlines, and telemetry.

### Exercise P — Caffeine Single-Flight Across Multiple JVMs

On App A, `cache.get(K, loader)` hits the DB once for 20 threads. Can we assume App B shares this computation?

**Hint:** No. Caffeine is local to one process; use separate distributed coordination if needed and measure duplicate source loads cluster-wide.

### Exercise Q — 10,000 Distinct Keys

Local single-flight works perfectly, yet 10,000 unique cache misses arrive concurrently. Is the DB safe?

**Hint:** Not yet. There are no duplicate keys to coalesce; a global rate/concurrency admission control is required.

### Exercise R — Warm DB Buffer Cache

The first SQL run takes 300ms and the second takes 30ms even with app caching turned off. Why?

**Hint:** DB buffer/page cache or JIT/planner/connection warm-up, not necessarily application caching. Separate cache layers in benchmarks.

### Exercise S — Source Load Metrics After Enabling Cache

Total DB SQL time drops by 90%, yet each MISS query still runs in 700ms. Can we say SQL got faster?

**Hint:** No. Measure per-execution duration and query plans separately; caching merely reduced call counts.

### Exercise T — Reducing DB Query Count

An ORM rewrite reduces statements/MISS from 51 to 2; a test only checks `verify(repository).findOrders()` once. Is that enough evidence?

**Hint:** No. A single repository method can still emit multiple SQL statements; instrument JDBC/DB execution counts.

### Exercise U — Caching Large Responses

Redis stores a 500 KiB List with huge key cardinality and a 4% hit rate. Is it worth keeping?

**Hint:** Weigh memory, network serialization/eviction, source savings, and reuse; likely not, even if the source query is slow.

### Exercise V — Adding an Index Without Measuring Write Cost

A composite index speeds up reads, yet writes consume more CPU/IO and storage. What is missing from the report?

**Hint:** Measure write/update workloads, index build/maintenance, disk usage, and system-wide latency, not just SELECT p95.

### Exercise W — Unfair Warm-Cache A/B Test

Group A is tested with hot users; B with cold users. A achieves a 98% hit rate and B 20%. Can we conclude architecture A is better?

**Hint:** Not necessarily. Traffic/key skew biases the result; stratify and balance distributions.

### Exercise X — Does an Optimized Query Still Need Caching?

After indexing and ORM rewrites, the source query takes 20ms, the DB has headroom, and the business requires immediate freshness. Should we add Redis by default?

**Hint:** No. Weigh load/latency gains against staleness, invalidation, and infrastructure complexity; keeping the source path simple may win.

### Exercise Y — When Emergency Caching Is Needed

The DB is overloaded and SQL cannot be fixed immediately. Can we add a cache as temporary mitigation?

**Hint:** Yes, if keys/TTL/freshness are valid, a source budget and rollback path exist, and backlog tracks measuring/fixing the root cause; do not claim the root issue is solved.

### Exercise Z — Final Rollout Assessment

A canary cache shows 8ms p50 and 99% hit rate, yet p99 is 800ms, stale statuses rise, and Redis memory exceeds limits. Is it a PASS?

**Hint:** No. SLOs require correctness, tail latency, cold recovery, and bounded cost, not just p50 and hit rate.

## 46. Decision Scorecard: Keep, Fix, or Drop the Cache

After measuring, a team can use an evaluation scorecard to avoid gut-feel debates:

| Criterion | Required Evidence | Action If Unmet |
| --- | --- | --- |
| Uncached baseline | p95/p99, source cost, query count | Re-measure with representative workload |
| Clear bottleneck | Query plan/lock/pool/ORM/network | Profile further before changing architecture |
| Query optimization evaluated | Rewrite/index/ORM alternatives | Fix source first or log debt |
| Substantial read reuse | Hot-key/cardinality/hits per workload | Consider caching only hot segments |
| Permitted data freshness | TTL/hardDeadline/RYW/authorization | Do not cache sensitive data unless guaranteed |
| Correct cache keys | Tenant, filter, sort, policy/schema | Fix keys before optimizing hits |
| Feasible invalidation | After-commit/events/version/reconcile | Split cache types/consistency levels |
| Stable cold-cache behavior | Source QPS/concurrency/error budget | Add rate limits, fix query, staged warm-up |
| HIT/MISS/Error metrics | Per-tier counters + source loads | Add instrumentation |
| Memory & CPU budget | Caffeine heap/GC, Redis RAM/egress | Weight-based capacity/eviction |
| Safe rollback | Disable cache without collapsing source | Canary and bounded fallback |

Valid scorecard outcomes can be:

~~~text
Decision 1: Optimize SQL/ORM first, keep Redis disabled.
Decision 2: Optimize SQL/ORM and cache a stable hot read model.
Decision 3: Temporarily cache hot keys while fixing source debt.
Decision 4: Do not cache; request shape/ad hoc query reuse too low.
~~~

Not every endpoint must reach Decision 2. **Simplicity and correctness are valuable too** when the source is already fast and economical enough.

## 47. Production Checklist Before Caching a Slow Query

### Measure the Real Problem

- [ ] Identify endpoint, traffic mix, p95/p99, payload size, and error rate before making changes.
- [ ] Trace spans separating cache lookup, DB pool wait, SQL execute, ORM mapping, serialization, and network.
- [ ] Measure **source query latency** separately without mixing cache HITs into query metrics.
- [ ] Capture DB-side query statistics/fingerprints and the sampling window.
- [ ] Count actual SQL statements/request, not just repository method calls.
- [ ] Cover representative tenants, hot/cold keys, query filters, sorts, and pagination depths.
- [ ] Use a dataset large enough and with production-like skew without copying PII against policy.
- [ ] Account for DB buffer/page cache, background load, and pool concurrency in benchmarks.
- [ ] Compare p50/p95/p99, not just averages or a single manual request.
- [ ] Measure DB CPU, IO, temp spill, lock waits, pool waits, and actual rows scanned/returned.
- [ ] Record DB/ORM/driver/schema versions and baseline indexes/statistics.

### Investigate and Fix the Source

- [ ] Read execution plans using representative binds and operational guardrails.
- [ ] Do not assume Seq Scan is automatically an error or force indexes solely for prettier plans.
- [ ] Evaluate indexes matching filters/order, selectivity, and write overhead.
- [ ] Check ORM N+1, lazy loading, row explosion, and DTO projections.
- [ ] Evaluate deep offset pagination vs. keyset pagination where business semantics allow.
- [ ] Check connection pool wait vs. SQL execution, long transactions, locks, and network.
- [ ] Test at least one source-optimization hypothesis with before/after numbers.
- [ ] Add performance regression tests tracking source methods **and** JDBC statements.
- [ ] If source debt remains unfixed, document an ADR with reason, mitigation, owner, and review deadline.

### Match the Cache to the Right Problem

- [ ] Verify reuse/hot-key distribution proving caching can reduce load.
- [ ] Evaluate admission/cost for high-cardinality or ad hoc queries instead of caching everything.
- [ ] Canonicalize cache keys with tenant/filter/sort/permission/schema scope as required.
- [ ] Keep raw PII/tokens out of cache keys, logs, and metric labels.
- [ ] Measure value/entry sizes, key counts, TTL/eviction, and Caffeine weight/heap budgets.
- [ ] Assess Redis memory/headroom, network/serialization CPU, and persistence/replication if used.
- [ ] Understand L1 Caffeine and L2 Redis lookup paths accurately; do not assume `CompositeCacheManager` pipelines them.
- [ ] Compare L1 HIT, L2 conditional HIT, and overall source load with correct denominators.
- [ ] Test empty/ABSENT vs. source ERROR; never cache false 404s.
- [ ] Define TTL, hardDeadline, invalidation, and version/RYW policies per data type.
- [ ] Ensure every protected cache HIT still passes through an appropriate authorization boundary.
- [ ] Handle cache PUT vs. EVICT failures with distinct consistency policies as needed.

### Resilience and Recovery Cost

- [ ] Test uncached, cold-cache, warm-cache, L1 cold/L2 warm, and Redis down scenarios.
- [ ] Test multiple Spring Boot JVMs with independent Caffeine L1s if production is distributed.
- [ ] Enforce a **cluster-wide** rate/concurrency admission limit on the source loader, not just an oversized local limiter.
- [ ] Enforce bounded queues, request deadlines, retry budgets, and load shedding under source overload.
- [ ] Test both hot-key stampedes **and** many-distinct-key miss storms.
- [ ] Do not treat Caffeine single-flight as distributed exactly-once.
- [ ] Prevent stale loaders from repopulating current versions with stale data after updates/commits.
- [ ] Ensure Redis/cache errors never turn into domain ABSENT or default authorization ALLOW.
- [ ] Bound warm-up of hot keys by QPS/bytes/deadlines; avoid creating a second TTL wave.
- [ ] Monitor Redis eviction/OOM and JVM GC/memory pressure.
- [ ] Ensure rolling back/disabling the cache stays within a safe source budget without suddenly releasing all-MISS traffic.
- [ ] Never wipe the production keyspace uncontrollably to "test" recovery.

### Evidence-Based Decisions

- [ ] Run A/B for old/optimized source × cache off/on with the same traffic mix.
- [ ] Canary includes source query cost, hit/miss/error, p99, and freshness assertions.
- [ ] Expand rollout only when correctness/security, load budgets, and SLOs pass.
- [ ] Decision record documents alternatives, infrastructure cost, and invalidation complexity.
- [ ] Monitoring alerts when cache HIT drops **and** source QPS/pool/p99 degrade.
- [ ] Assign owners/triggers to revisit caching when query plans, data distributions, or business freshness change.
- [ ] Never base conclusions solely on "very fast HTTP 200" or "99% hit rate."

## 48. Summary

**Using a cache to mask an unmeasured slow query** is a design pitfall because it makes the system dependent on an optimization layer without a baseline: **HIT** requests may look fast while **MISS** requests still execute N+1 queries, full scans, expensive sorts, lock/pool waits, or heavy CPU/network work. When Redis goes cold, Caffeine restarts, TTL waves hit, or invalidation runs, the data source can be overwhelmed beyond capacity; adding long TTLs can also serve stale data faster while violating the contract.

The right process starts with **measuring and breaking down latency**: request traces, SQL counts, query fingerprints, DB plans/`EXPLAIN ANALYZE BUFFERS` in a safe environment, actual rows, CPU/IO, connection waits, ORM mapping, and serializers. Optimize queries/indexes/ORM, data access shapes, and pools/concurrency before or alongside caching; re-measure **uncached source latency** to verify which root causes were fixed.

Then use a **Caffeine L1, Redis L2, and source QPS model** to calculate real savings, p99 on MISS, memory/eviction/invalidation costs, and whether the DB can survive **cold-cache recovery**. Caching can be highly valuable for hot, reusable, expensive reads when TTL, versioning, and authorization are sound. Yet it is not justified solely because a query is slow: low-reuse/high-cardinality workloads, data requiring strict freshness, or already-fast sources may not warrant adding extra complexity.

Finally, validate through **A/B old/optimized source × cache off/on, canary rollouts, fault injection, multi-JVM tests, and global source budgets**. A solution counts as an improvement only when it reduces latency and resource load while preserving tenant isolation, correct data versions, refusal to cache source errors as not-found, and database safety when the cache is lost.

**Key takeaway:** *Measure the query, understand the bottleneck, fix the MISS path, and only then use caching to reduce how often that path runs.* Caching optimizes a well-understood regeneration cost; it is not a curtain to hide an uninvestigated query.
