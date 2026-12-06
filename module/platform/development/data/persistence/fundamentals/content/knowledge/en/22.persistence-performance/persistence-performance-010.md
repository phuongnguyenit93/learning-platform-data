# Evaluating Query Plans Before Adding Caches or Scaling Resources

> **Chapter:** Performance  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data storage, data models, schemas, queries, indexes, transactions, isolation, and concurrency control; designing Java persistence boundaries, handling connection failures, schema evolution, security, backups, and performance optimization.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **slow queries** caused by execution plans, missing/mis-chosen indexes, stale statistics, over-reading data, lock waits, and system resources.
2. Read PostgreSQL plans with `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`, separating **planner estimates** from **measured runtime execution**.
3. Spot warning signs worth investigating: estimated-vs-actual row mismatches, inappropriate `Seq Scan`, `Nested Loop` with high `loops`, disk-spilling `Sort`, large `Rows Removed by Filter`, and N+1 queries.
4. Propose and verify query, index, pagination, statistics, or data-model improvements **before** adding caches or scaling CPU/RAM.
5. Measure performance from Java applications and the database on representative workloads, verifying output correctness and weighing each option's trade-offs.

## 1. Why Inspect the Query Plan First?

When an order-listing endpoint's p95 latency jumps from 80 ms to 1.8 seconds, two common instincts are **adding a Redis cache** or **scaling up database hardware**. Both help in the right situations, yet if the root cause is a query scanning millions of rows just to return 50 orders, caches and bigger machines only mask part of the problem:

- Caches require expiration, invalidation, update consistency, and cache-miss handling; every miss still pays the slow query cost.
- Extra CPU/RAM cannot fix a query selecting wrong rows, scanning excess data, or stalling on long-transaction contention.
- Both caching and hardware scaling increase operational cost, whereas fixing a query or index lowers cost for **every request**, even with zero cache.

A **query execution plan** shows how the database intends to fetch, filter, join, sort, and aggregate data. PostgreSQL's *query planner* picks a plan from table statistics, index structures, query predicates, and its cost model.

The key is not "`Index Scan` is good" or "`Seq Scan` is bad," but rather: **does this plan fit the row counts, data skew, and latency/throughput requirements of the workload?**

```mermaid
flowchart TD
    A["Slow endpoint / job"] --> B["Gather SQL, parameters, load, latency"]
    B --> C["EXPLAIN and EXPLAIN ANALYZE on safe workload"]
    C --> D{"Where is the bottleneck?"}
    D -->|"Filtering, joins, sorts, many rows"| E["Fix SQL / index / pagination / stats"]
    D -->|"Lock waits, pool, I/O"| F["Investigate transactions / pool / resources"]
    E --> G["Re-measure results and cost"]
    F --> G
    G --> H{"SLO met and data correct?"}
    H -->|"No"| I["Evaluate cache / scale / architecture"]
    H -->|"Yes"| J["Deploy and monitor regressions"]
```

## 2. Measure the Right Problem Before Opening `EXPLAIN`

An endpoint can be slow for reasons outside a single SQL execution. Before optimizing, collect:

| What to record | Why it matters |
| --- | --- |
| API and database p50, p95, p99 latencies | A fast average does not rule out tail spikes from locks or queues. |
| Requests/second, concurrency, active connections | A query fast in isolation can stall under concurrent load. |
| Actual SQL sent and **representative parameter values** | Large vs. small tenants, statuses, and time ranges yield different plans. |
| Returned rows, payload size, and round trips | N+1 bugs or wide column selections can dominate latency. |
| Pool wait, network, DB execution, mapping/JSON times | Avoid tuning the planner when the bottleneck sits in pooling or serialization. |
| Lock wait, I/O, CPU, memory, cache hits, temp files | Distinguish costly scan plans from contended resources. |
| PostgreSQL version, schema, indexes, stats, skew | Plans shift after migrations, data growth, or `ANALYZE`. |

Extract queries from live logs/traces/metrics, redacting sensitive values before sharing. Never inspect only the single slowest SQL query: a 30 ms query running 10,000 times/minute consumes far more total capacity than a 2-second query running a few times a day.

If `pg_stat_statements` is configured and enabled, aggregate metrics help locate queries burning the most total time:

```sql
-- Run only when pg_stat_statements is available.
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`pg_stat_statements` groups by normalized statement; it **does not replace** per-tenant/parameter traces or directly report API p95. Total times depend on measurement window and stats resets; cross-reference with application monitoring.

## 3. Running Example: Fetching the 50 Most Recent Orders

Suppose a multi-tenant Java system holds hundreds of thousands of orders per tenant. An endpoint needs the 50 newest `PAID` orders preceding a pagination cursor.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE purchase_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('NEW', 'PAID', 'CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0)
);

-- Assume the table already holds many rows; no need to generate dummy rows
-- solely to illustrate the plan structure.
```

The initial query is often written as:

```sql
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 100000;
```

Even with a useful index, `OFFSET 100000` typically forces the database to walk past and discard the first 100,000 rows. Deeper pages grow steadily more expensive as data grows. Optimizing is not just speeding up scans—it is **not asking the database to process unnecessary data**.

Keyset/seek pagination using a stable ordering pair:

```sql
-- Assume previous page's cursor is
-- created_at = '2026-11-22 00:00:00+00', order_id = 900000.
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-11-22 00:00:00+00', 900000)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

With both columns descending, tuple `<` picks rows **after** the cursor. `order_id` breaks ties when orders share identical `created_at` timestamps. The first page omits the cursor predicate; real endpoints must cap `LIMIT` and sign/validate cursors to enforce multi-tenant security.

**Trade-off:** keyset pagination excels at sequential browsing yet cannot jump straight to "page 5,000" by number. Concurrent inserts/deletes mean pages do not form an immutable snapshot; fixed-point exports require explicit snapshots or watermarks.

## 4. How `EXPLAIN` Differs from `EXPLAIN ANALYZE`

### 4.1. Viewing the Estimated Plan with `EXPLAIN`

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Plain `EXPLAIN` **does not execute the query**; it prints PostgreSQL's chosen plan alongside estimated costs and row counts. Read this first to spot `Seq Scan`, `Index Scan`, `Sort`, or `Join` nodes. Remember `cost` is not milliseconds.

### 4.2. Measuring Runtime Execution with `EXPLAIN (ANALYZE, BUFFERS)`

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`ANALYZE` instructs PostgreSQL to **execute the SQL statement** and report `actual time`, `actual rows`, `loops`, planning/execution durations, and buffer usage. `BUFFERS` reports buffer activity, while `SETTINGS` displays non-default parameters affecting planning.

**Warning:** `EXPLAIN ANALYZE` executes write statements too. Never run `EXPLAIN ANALYZE INSERT/UPDATE/DELETE` carelessly in production; wrapping in a rollback transaction reverts DB mutations, yet external side effects and some state changes are not undone. Even `SELECT` queries that are expensive or call side-effecting functions pose risks. Prefer test environments with representative data/skew and appropriate safeguards.

For deep plans with many nodes, `TIMING OFF` cuts per-node timing overhead while still reporting row counts and total runtime:

```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, SUMMARY ON)
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Never compare a cold-cache first run against a warm-cache second run and credit a new index for the speedup. Repeat runs under consistent parameters and observe variance.

## 5. Reading Key Fields in an Execution Plan

| Attribute | Meaning | Questions to ask |
| --- | --- | --- |
| `cost=startup..total` | Planner's relative cost estimate, **not ms** | Why did the planner rate this plan cheaper than alternatives? |
| `rows` (estimated) | Predicted rows output by node | Does the estimate deviate far from reality? |
| `width` | Estimated average row width | Are oversized columns being pulled unnecessarily? |
| `actual time=start..end` | Measured node duration, typically **per loop iteration** | Which node actually burns time? |
| `actual rows` and `loops` | Average rows per iteration and iteration count | Is a node invoked thousands of times? |
| `Rows Removed by Filter` | Rows read then discarded by filter | Is a missing/poor index forcing broad scans? |
| `Index Cond` / `Filter` / `Recheck Cond` | Predicates pushed to index vs. post-filtered | Does `WHERE` narrow the index range effectively? |
| `Buffers: shared hit/read` | Pages found in shared buffers vs. read into them | Is the query touching excessive pages or I/O? |
| `temp read/written`, `Sort Method` | Sorts/hashes spilling temp files to disk | Should we reduce rows, add an ordered index, or inspect memory limits? |
| `Planning Time` and `Execution Time` | Time spent planning vs. executing | Is time spent in the planner or executor? |

**Interpreting `loops`:** if a node reports `actual rows=2000 loops=50`, total rows emitted across all iterations are roughly **100,000 rows**, since `actual rows` is per-loop average. That explains why a `Nested Loop` with a small outer input becomes very slow when its inner branch scans/probes repeatedly.

`Buffers: shared hit` denotes PostgreSQL buffer hits, not "zero CPU"; `shared read` counts pages loaded into shared buffers, which may still come from the OS page cache rather than physical disk. For detailed I/O timing, evaluate enabling `track_io_timing` and related views while weighing monitoring overhead.

An **illustrative plan structure** (not measured output from the example table):

```text
Limit
  -> Sort
       Sort Key: created_at DESC, order_id DESC
       Sort Method: external merge  (spills to disk, if reported)
       -> Seq Scan on purchase_order
            Filter: (tenant_id = ... AND status = 'PAID')
            Rows Removed by Filter: ...
```

On large tables needing just 50 rows, ask why the DB must filter, sort, and only then limit. Still, **`Seq Scan` is not automatically wrong**: it can be optimal on small tables, broad filters, or when sequential reads beat random index + heap lookups.

## 6. Warning Signs That Commonly Lead to Expensive Plans

### 6.1. Misestimated Row Counts

If the planner predicts 10 rows when 200,000 actually match, it can choose `Nested Loop` or an unsuitable join strategy. Common causes:

- Stale statistics after bulk imports, backfills, or distribution shifts.
- Skewed tenant/status distributions (one tenant owns most rows).
- Correlated predicates whose joint selectivity the planner cannot infer.
- Expressions, casts, or functions on columns hindering estimation and index usage.

In PostgreSQL, `ANALYZE` refreshes table stats—schedule it thoughtfully in production regarding timing and load:

```sql
-- Example to refresh statistics proactively after a large import.
ANALYZE purchase_order;
```

When columns correlate strongly, **extended statistics** can improve multi-column estimates:

```sql
-- Illustrative: create statistics across tenant_id and status.
CREATE STATISTICS st_order_tenant_status
    (mcv, dependencies)
ON tenant_id, status
FROM purchase_order;

ANALYZE purchase_order;
```

`CREATE STATISTICS` is a schema object; evaluate migrations against workload and PostgreSQL version. Extended stats **do not fix every correlation**, never replace checking `EXPLAIN` afterward, and do not magically speed up every join.

### 6.2. Scanning/Filtering Too Many Rows Before Limiting

A query returning 50 rows shows huge `Rows Removed by Filter` or sorts massive sets. Check:

1. Can `WHERE` filter early via an index?
2. Can an index satisfy `ORDER BY` directly?
3. Is deep `OFFSET` used where keyset pagination fits?
4. Do functions/casts on columns prevent index usage?
5. Is `SELECT *` pulling huge JSON/text columns when the API needs only a few fields?

If business rules genuinely require filtering and sorting massive sets, evaluate read models, materialized views, or partitioning—yet prove the cost first rather than slapping a cache over a poorly designed query.

### 6.3. Repeated Joins and Java-Side N+1

A single `EXPLAIN` may look pristine while the endpoint crawls because the ORM executes 1 order-list query plus **50 more queries** loading customers per order—an **N+1 query** bug in data access.

Trace total SQL statements per request rather than inspecting one query plan:

- In JPA, weigh DTO projections, `JOIN FETCH`, `EntityGraph`, and batch fetching alongside pagination behavior.
- In Spring JDBC, avoid calling `findCustomer(order.customerId)` inside loops; gather keys and fetch in one set query.
- Watch row multiplication from 1-to-N joins and transferred payload sizes.

Tuning a query plan while ignoring N+1 leaves endpoint latency largely unfixed.

### 6.4. Disk-Spilling Sorts and Hashes

When plans show `Sort Method: external merge`, `Disk: ...`, or heavy `temp read/written`, sorts/hashes exceed allocated query memory.

Address in order:

1. Shrink rows entering sort/join via better filters and query rewrites.
2. Check whether an index can supply the required order directly.
3. Tune `work_mem` only from measurements and concurrency budgets; it can allocate **per sort/hash node across many concurrent queries**, risking OOM if raised carelessly globally.

Never buy extra DB RAM just because a query spills to disk when the query shouldn't be fetching all those rows in the first place.

## 7. Designing Indexes Around Predicates and Query Order

For fetching only `PAID` orders, a **partial composite index** can fit:

```sql
-- Writing systems require an explicit DDL rollout plan.
-- CONCURRENTLY cannot run inside a transaction block.
CREATE INDEX CONCURRENTLY ix_po_paid_tenant_created_id
ON purchase_order (tenant_id, created_at DESC, order_id DESC)
INCLUDE (total_amount)
WHERE status = 'PAID';
```

Design rationale:

- `tenant_id` leads because queries pin one tenant.
- `created_at DESC, order_id DESC` matches `ORDER BY`, letting cursor queries seek right to the starting point.
- `WHERE status = 'PAID'` restricts the index to paid orders, ideal when the endpoint focuses solely on that status.
- `INCLUDE (total_amount)` supports `Index Only Scan` if visibility-map conditions are met; PostgreSQL still touches heap pages for visibility checks when pages aren't marked all-visible by vacuum.

**Creating an index does not force PostgreSQL to use it.** On tiny tables, large result fractions, differing stats, or parameterized status predicates, the planner may pick another path. Specifically, **a partial index is eligible only when the planner proves the query predicate implies the index predicate**. A generic prepared plan using `status = ?` cannot prove `status = 'PAID'` for arbitrary parameter values.

If the same API queries multiple statuses dynamically, evaluate a non-partial index instead:

```sql
-- Alternative option to compare; do not blindly keep both.
CREATE INDEX CONCURRENTLY ix_po_tenant_status_created_id
ON purchase_order
    (tenant_id, status, created_at DESC, order_id DESC);
```

Compare plans across exact SQL/parameters and write load. Every index adds storage, `INSERT`/`UPDATE`/`DELETE` cost, WAL, and vacuum work, potentially impacting durability maintenance. Avoid redundant indexes without measuring marginal value.

`CREATE INDEX CONCURRENTLY` avoids blocking concurrent writes in most phases, yet runs longer, waits on older transactions, and leaves invalid indexes behind on failure requiring cleanup. Configure migration tools appropriately (non-transactional execution).

### 7.1. Verifying After Index Creation

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
  AND status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-11-22 00:00:00+00', 900000)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Checks:

1. Did rows/buffers read drop as expected?
2. Was the large sort eliminated, with `Index Cond` matching tenant and cursor?
3. Do plans work well for both massive tenants and tiny tenants?
4. Are `Heap Fetches` low during `Index Only Scan`?
5. Do application p95/p99 improve under concurrent load?
6. Are write overhead, index size, and replication lag acceptable?

Compare **before/after on identical data or equivalent environments**. Comparing a cold first run against a warm second run misleads about index impact.

## 8. Java/JDBC Parameters Can Produce Different Plans Than Static SQL

Java applications normally use `PreparedStatement`, Spring JDBC, or JPA queries with placeholders and typed parameters:

```java
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

record OrderRow(
    long orderId,
    OffsetDateTime createdAt,
    BigDecimal totalAmount
) {}

@Repository
public class OrderReadRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderReadRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // Fetches next page; first page runs without cursor predicate.
    public List<OrderRow> nextPaidPage(
            long tenantId,
            OffsetDateTime cursorTime,
            long cursorOrderId,
            int limit) {

        if (cursorTime == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid cursor or limit");
        }

        return jdbc.query("""
            SELECT order_id, created_at, total_amount
            FROM purchase_order
            WHERE tenant_id = :tenantId
              AND status = 'PAID'
              AND (created_at, order_id)
                  < (:cursorTime, :cursorOrderId)
            ORDER BY created_at DESC, order_id DESC
            LIMIT :limit
            """,
            Map.of(
                "tenantId", tenantId,
                "cursorTime", cursorTime,
                "cursorOrderId", cursorOrderId,
                "limit", limit
            ),
            (rs, i) -> new OrderRow(
                rs.getLong("order_id"),
                rs.getObject("created_at", OffsetDateTime.class),
                rs.getBigDecimal("total_amount")
            )
        );
    }
}
```

This uses Java 17+ and Spring JDBC, assuming PostgreSQL JDBC maps `TIMESTAMPTZ` to `OffsetDateTime`. `limit` is bounded to prevent huge result dumps. This is an uncached read query; initial optimization belongs in SQL, parameters, and indexes.

Drivers may switch to server-side prepared statements after repeated calls, letting PostgreSQL choose between **custom plans** and **generic plans**. A plan observed using literals in `psql` may differ from the application's actual plan, especially with skewed parameter values.

Inspecting prepared behavior in a test environment via SQL `PREPARE`:

```sql
PREPARE paid_page(bigint, timestamptz, bigint, integer) AS
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = $1
  AND status = 'PAID'
  AND (created_at, order_id) < ($2, $3)
ORDER BY created_at DESC, order_id DESC
LIMIT $4;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE paid_page(
    7, TIMESTAMPTZ '2026-11-22 00:00:00+00', 900000, 50
);

DEALLOCATE paid_page;
```

You can compare plans across varying tenant/cursor inputs and test `plan_cache_mode` **only inside controlled test sessions**, avoiding global overrides to force one plan shape. Verify actual queries, parameter bindings, timezones, and live statistics before concluding.

## 9. Identifying Issues Outside the Query Planner

Not every slow endpoint needs an index.

| Symptom | Distinguishing signal | Investigation direction |
| --- | --- | --- |
| Fast alone, slow at peak | `pg_stat_activity` shows lock/resource waits | Long transactions, deadlocks, row/DDL locks, pool sizing. |
| Low DB SQL time, slow API | Trace shows time in pool/network/serialization | N+1, pool sizing, payload size, JVM GC, network. |
| Fast `EXPLAIN ANALYZE`, high p99 | Some runs wait or hit differing parameters | Segment by tenant/parameter; measure concurrency and wait events. |
| All queries slow down together under load | CPU/I/O saturation, too many connections/transactions | Concurrency caps, pool sizing, query mix, resources. |
| Writes stalled despite fast `SELECT`s | Lock contention, WAL, index write amplification, fsync | Shorten transactions, prune redundant indexes, adjust write design. |
| Read replicas return stale data | Replication lag, failover/consistency rules | Read routing, watermark/LSN checks—not just more caching. |

Observing active sessions in PostgreSQL:

```sql
-- View only sessions the monitoring role is authorized to inspect.
SELECT pid, state, wait_event_type, wait_event,
       now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY transaction_age DESC NULLS LAST;
```

An old transaction is not always the culprit behind every slow query, yet warrants checking: it can hold locks or block vacuum/DDL. If SQL spends most of its time waiting on locks, adding indexes or caches will not fix the root cause.

## 10. When Is Caching the Right Choice?

**Caching is an optimization chosen after understanding access patterns**, never a blanket "fix all slow SQL" button. It fits best when:

- Identical query results are read repeatedly and are costly to recompute.
- Business rules allow **bounded staleness** or support reliable invalidation/versioning.
- Expected hit ratios are high enough, with manageable payload sizes and key cardinality.
- Fallbacks protect the database from sudden surges on cache misses or outages.
- Post-deploy monitoring tracks **hit ratios, staleness, memory, invalidation lag, and DB load**.

A "top 20 featured products" list tolerates short caching if slight staleness is acceptable, whereas **stock checks before order confirmation, account balances, limits, and access permissions** require authoritative verification with matching transactions and constraints.

### 10.1. Risks of Caching Without Fixing the Underlying Query

If a query takes 2 seconds and caching hits 95%, the remaining 5% still wait 2 seconds; when caches clear or fail, all traffic slams that expensive query (*cache stampede*). Caching also adds complexity: stale results, tenant isolation, permissions, TTL tuning, invalidation, and read-your-writes.

Safe cache-aside requires:

1. **A clear authoritative source** and freshness contract.
2. **Keys embedding authorization/tenant boundaries** and cache schema versions if needed.
3. Post-commit invalidation, e.g., via outbox/CDC where missed evictions are unacceptable.
4. Concurrency safeguards against old readers repopulating stale values post-eviction.
5. Circuit breakers, rate limits, or request coalescing for mass cache misses.

Caches must never write back into the DB as authoritative state; reconcile failures from authoritative records rather than overwriting good data with stale copies.

## 11. When Is Scaling Hardware or Changing Architecture Warranted?

Once queries are reasonably tuned and plans and stats align, if the workload still exceeds CPU/I/O/memory or throughput capacity, adding resources makes technical and economic sense.

| Option | When to consider | Trade-offs to measure |
| --- | --- | --- |
| Scale DB CPU/RAM/I/O | Valid queries genuinely saturate measured hardware | Cost, vertical ceiling, failover and durability plans. |
| Tune connection pool | High pool waits or DB thrashing from excessive sessions | Thread/session counts, context switching, long transactions. |
| Read replicas | Read flows tolerate lag without strict linearizability | Replication lag, RPO, consistency, primary write overhead. |
| Partitioning | Queries align with partition predicates on massive time/tenant sets | Partition management, pruning, indexes, migrations. |
| Read models / materialized views | Expensive analytical summaries with clear freshness SLAs | Sync cost, refresh load, schema evolution, lag tracking. |
| Caching | Repeated identical reads tolerating staleness | Invalidation, stampedes, memory cost, data skew/drift. |

**Never scale before measuring the bottleneck.** If p99 lags on a hot row lock, extra CPU does not stop transactions from queuing on that lock. If N+1 floods the DB with thousands of queries, enlarging the pool can overload the DB further.

## 12. Process for Testing and Rolling Out an Optimization

A verifiable improvement cycle:

1. **Set explicit goals:** e.g., endpoint p95 ≤ 150 ms at 200 req/s, exact output correctness, and defined cost/resource bounds.
2. **Capture baseline:** SQL, traces, tenant skew, row counts, plans, round trips, buffer usage, CPU/I/O, lock waits, and p95/p99.
3. **Formulate a concrete hypothesis:** "`OFFSET 100,000` causes wasted scans" or "missing tenant+time index"—never vague "database is slow."
4. **Change one controlled variable group:** update pagination or add an index in test, then re-measure. Changing SQL, indexes, RAM, and cache together obscures causality.
5. **Verify correctness:** identical datasets/sort ties, zero tenant leaks, zero dropped/duplicated orders, intact transactions and authorization.
6. **Test realistic load:** large and small tenants, warm/cold caches, concurrent requests, peak traffic, write throughput, pools, and lock waits.
7. **Account for side costs:** index size, WAL, write latency, vacuum, code complexity, and plan stability as tables grow.
8. **Roll out with rollback paths:** use safe index migrations, monitor regressions, and drop old indexes only after verifying they are unneeded.
9. **Re-measure post-deploy:** verify live SLOs and dashboards; evaluate caching or scaling only if new measurements still fall short.

A credible optimization reduces latency while **preserving business outcomes** and avoiding excessive write or operational penalties.

## 13. Misconceptions That Lead to Bad Optimizations

| Misconception | Correction |
| --- | --- |
| "`Seq Scan` is always slow." | Sequential scans often win on tiny tables or high-selectivity reads. |
| "`Index Scan` means it's fast." | Index scans can still read huge row sets, heap pages, or nested-loop iterations. |
| "`cost=1000` means 1000 ms." | `cost` is a relative planner unit, not wall-clock time. |
| "`EXPLAIN ANALYZE` only explains without running SQL." | It **executes** SQL; treat DML and side effects carefully. |
| "High cache hit means everything is optimized." | Caches can mask costly misses or serve stale incorrect data. |
| "Adding RAM fixes every slow sort." | Cut rows entering sorts first via SQL/indexes; factor in concurrency. |
| "More indexes always help `SELECT` with zero downside." | Indexes increase write cost, WAL, storage, and maintenance. |
| "Testing SQL in `psql` alone is enough." | Parameters, generic plans, pools, N+1, network, and concurrency differ in Java. |
| "Enlarging the connection pool makes DB handle more load." | Oversized pools worsen contention, lock waits, and overload. |
| "Hardware is cheaper than SQL tuning, so always scale." | Weigh total cost, SLOs, throughput limits, risks, and growth curves. |

## 14. Practice Lab: Optimizing an Order List Endpoint

**Context:** `purchase_order` holds millions of rows, with tenant 7 owning the majority. `GET /orders?status=PAID` returns up to 50 orders/page. The Java app uses deep `OFFSET` pagination and intermittently stalls in production.

**Tasks:**

1. Collect traces with real SQL, parameters, request rates, p50/p95/p99 latencies, SQL/request, and pool/DB waits. Define target SLOs.
2. Run `EXPLAIN` with representative parameters. Then in a safe test environment run `EXPLAIN (ANALYZE, BUFFERS)` and record `rows`, `actual rows`, `loops`, buffer counts, `Sort`, and timings.
3. Inspect plans for both a **hot tenant** and a **small tenant**. Explain why a plan fast for a small tenant can crawl for a hot tenant.
4. Switch `OFFSET` to keyset pagination over `(created_at, order_id)`; demonstrate zero skipped rows on ties sharing `created_at` in stable test data.
5. Test a partial composite index `(tenant_id, created_at DESC, order_id DESC) WHERE status='PAID'` versus a non-partial alternative. Measure benefits/costs rather than keeping both blindly.
6. Execute via `PreparedStatement`/Spring JDBC using bound parameters; test whether plans differ from literal SQL and check for Java-side N+1.
7. Benchmark under concurrent load and measure `INSERT`/`UPDATE` overhead after indexing.
8. Only if SLOs still fail after SQL/index tuning, argue with measurements whether caching or scaling fits—explicitly noting staleness risks and cache-miss paths.

**Verification Matrix**

| Case | Proof required |
| --- | --- |
| `OFFSET 100,000` query | Quantified wasted work; actual rows/buffers/time? |
| Keyset query | Uses index ordering, reads minimal rows, returns exact matches. |
| New index | Improves p95/p99 and buffers; write overhead stays within budget. |
| Small vs. large tenant | Plans/latencies differ; not evaluated on a single cozy parameter set. |
| Concurrent load simulation | No new bottlenecks in pools, lock waits, or CPU. |
| Full cache flush | Database survives cache-miss traffic within degraded service bounds. |
| Tenant security enforcement | Optimization keeps `tenant_id` filtering intact with zero cross-tenant leaks. |

**Self-Assessment Questions**

1. How does `EXPLAIN` differ from `EXPLAIN (ANALYZE, BUFFERS)`, and why be careful on `UPDATE`?
2. Why can't plan `cost` be compared directly as milliseconds against an SLO?
3. What kind of repeated cost does a node with `actual rows=3000`, `loops=100` suggest?
4. When is `Seq Scan` a better choice than `Index Scan`?
5. Why can stale statistics and tenant skew cause poor join choices?
6. When might a partial index `WHERE status='PAID'` go unused by a prepared statement with `status = ?`?
7. Why does `INCLUDE(total_amount)` not guarantee an `Index Only Scan` every time?
8. How do deep `OFFSET` and keyset pagination differ in server work and navigation features?
9. If `EXPLAIN ANALYZE` shows fast SQL yet endpoint p99 is slow, which layers beyond the planner must be checked?
10. Why can't caches completely solve an overly expensive cache-miss query, and when is scaling genuinely justified?

## Key Takeaways

**Optimize from evidence before adding infrastructure layers.** Capture real SQL, parameters, and traffic; read `EXPLAIN` to understand planner intent, and run controlled `EXPLAIN (ANALYZE, BUFFERS)` to compare estimates against reality. From row counts, loops, filters, sorts, buffers, and timings, decide whether to fix queries, indexes, statistics, pagination, or transaction boundaries first.

Caches and larger hardware remain essential tools when workloads demand them, yet they never replace sound persistence design. Deploy them only after evaluating impacts on consistency, connection errors, write costs, durability, operations, and Java application SLOs.
