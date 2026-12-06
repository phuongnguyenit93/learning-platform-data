# Identifying When Optimizing Queries and Indexes Beats Adding a Cache

## Learning Objectives

In the **Query Caching** chapter of the **DATA_CACHING** module, a critical question before adding Caffeine, Redis, or `@Cacheable` is: **is the bottleneck caused by poorly designed queries/indexes, or do we genuinely need to cache results to avoid expensive repeated work?** Caching can lower latency and origin calls, yet it cannot fix a bad execution plan, an N+1 query pattern, deep offset pagination, or corrupted data from broken keys/invalidation.

This lesson focuses on an **evidence-based diagnostic workflow**: profiling workload patterns, measuring origin timing and I/O, reading `EXPLAIN (ANALYZE, BUFFERS)` alongside application metrics, optimizing queries/indexes first, and comparing against caching on the identical request stream. SQL examples lean toward **PostgreSQL**, though evaluation principles span relational databases; exact syntax and planners differ in MySQL, SQL Server, and other engines.

After this lesson, you will be able to:

- Explain the difference between **lowering the cost per query** and **lowering the number of query executions**.
- Spot signs of missing indexes, wrong column order, non-sargable predicates, excessive row scans, large sorts, N+1, repeated queries, and deep `OFFSET` pagination.
- Interpret core fields of PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`: estimated/actual rows, loops, scans/sorts, shared blocks, and execution times.
- Distinguish when a **sequential scan** is optimal versus when it causes high unnecessary cost.
- Design and test **composite indexes, partial indexes, covering indexes, keyset pagination, and batch fetching** tailored to query predicates and ordering.
- Weigh index side effects: storage footprint, write amplification, bloat, vacuum/maintenance, planner statistics, and transaction impact.
- Estimate the break-even between an **optimized uncached query** and a **cache with hits/misses**, without looking only at hit rates while ignoring miss paths, p95/p99, cold starts, and invalidation.
- Identify **high-cardinality, low-reuse, or strict-freshness** workloads where caching is usually uneconomical.
- Recognize the opposite case: already-optimal queries with heavy CPU/aggregation, high read traffic, and high reuse where caching pays off handsomely.
- Design A/B experiments, canaries, tracing, regression tests, and rollout decisions across Spring Cache, Caffeine L1, and Redis L2.

## 1. Two Strategies Acting on Two Different Variables

Suppose an endpoint reads product data from PostgreSQL:

```text
GET /tenants/t1/products?category=keyboard&sort=price_asc
   |
   v
Spring query service
   |
   v
PostgreSQL SQL query
   |
   v
Result -> JSON response
```

Two intervention levers exist:

**Approach A — Optimize queries and indexes:**

- Fix SQL predicates, joins, and projections.
- Add or refine indexes to match the workload.
- Scan fewer rows, cut sorting and I/O.
- Eliminate N+1 via batching.
- Adopt proper pagination.
- **Every origin read becomes cheaper.**

**Approach B — Add result caching:**

- Store response DTOs or query outputs by key.
- **HITs** bypass database calls.
- **MISSes**, cold caches, invalidations, and cache errors still run the query.
- Adds key design, TTL, memory, serialization, monitoring, and correctness overhead.

```mermaid
flowchart TD
    A[Slow read path] --> B{Why is it slow?}
    B -->|Scan/sort/join/N+1 costs high| C[Optimize query, index, batching]
    B -->|Query already efficient yet runs too often| D[Evaluate caching by reuse/freshness]
    B -->|Both| E[Fix miss path first, cache hot workload second]
    C --> F[Re-measure DB time, p99, QPS]
    D --> G[Measure hits, misses, memory, staleness]
    E --> F
    E --> G
    F --> H[Compare by SLO and total cost]
    G --> H
```

**Principle:** index/query optimization reduces **cost per load**; caching reduces **load frequency**. They complement one another, yet caching over a bad query merely hides symptoms on hits while leaving miss paths fragile.

## 2. A Cost Model to Avoid Gut-Feel Decisions

Let:

- `q`: logical query requests per second.
- `h`: useful cache hit ratio over the same workload and window.
- `tH`: HIT-path latency (lookup, deserialization, overhead).
- `tM`: MISS-path latency (**including** cache lookup plus current query).
- `tO`: latency of an **optimized uncached** query.
- `cO`: origin resource cost per optimized query.
- `cM`: origin resource cost per current MISS query.

Simple mean-latency model:

```text
T_cache = h × tH + (1 - h) × tM

T_opt = tO

Origin calls/s with cache    ≈ q × (1 - h)
Origin calls/s without cache ≈ q
```

This assumes one MISS triggers one query with no retries, background refreshes, or single-flight coalescing. Multi-tier L1/L2 setups require modeling each path separately.

### 2.1. Example: a 40% cache hit cannot rescue a 100 ms query

**Illustrative** figures:

```text
Current uncached query:  100 ms
Cache HIT total:           2 ms
Cache MISS total:        100 ms
Cache hit rate:            40%
Post-index query time:    12 ms
```

Adding caching without optimizing first:

```text
T_cache = 0.40 × 2 + 0.60 × 100
        = 0.8 + 60
        = 60.8 ms
```

Optimizing the query alone:

```text
T_opt = 12 ms
```

**12 ms vs. 60.8 ms:** on this workload, query/index optimization beats caching dramatically on mean latency—and also slashes cold/miss costs when the origin is under stress.

### 2.2. Hit-rate break-even point

When `tH < tO < tM`, for caching to beat the optimized query on mean latency:

```text
h × tH + (1-h) × tM < tO

h > (tM - tO) / (tM - tH)
```

Using the numbers above:

```text
h > (100 - 12) / (100 - 2)
h > 88 / 98
h > 89.8%
```

Caching must exceed **~89.8% hits** merely to break even with 12 ms on *mean latency* under this simple model. Even at 90% hits:

```text
T_cache = 0.9 × 2 + 0.1 × 100
        = 11.8 ms
```

That razor-thin margin comes with memory, correctness, backend/network, and cold-start costs.

**Warning:** this is not a full economic break-even. Query duration alone ignores total CPU/I/O; caching might shield connection pools better or cost more in RAM/Redis. Measure everything.

### 2.3. Never extrapolate p95/p99 from averages

When hits are common yet MISSes are very slow, API p99 is dominated by the MISS tail—never compute overall p99 as a weighted average of HIT and MISS p99s.

In production, inspect the **full latency distribution** of HITs, MISSes, and total requests; compare p95/p99 directly. A setup with a lower mean yet worse p99 can breach SLOs.

## 3. Diagnose First: Slow SQL, Too Many Queries, or Waiting?

A 300 ms request does not prove the database spent 300 ms executing SQL.

Latency breakdown:

```text
HTTP request total
  = application waiting
  + connection-pool wait
  + network / JDBC overhead
  + database query execution
  + row transfer
  + ORM/entity hydration
  + application mapping/serialization
  + queueing/retries/locks
```

Example:

| Component | Illustrative time |
| --- | ---: |
| JDBC connection wait | 140 ms |
| SQL execution | 12 ms |
| Fetch 10,000 rows | 40 ms |
| Hibernate entity mapping | 55 ms |
| JSON serialization | 22 ms |
| Other | 11 ms |
| **Total** | **280 ms** |

Adding an SQL index to cut execution from 12 ms to 6 ms leaves the request at ~274 ms. If pool waits stem from N+1 queries, batching helps far more than one index. If JSON payloads are huge, response caching helps HITs while bloating memory/network and hiding oversized page payloads.

### 3.1. Three questions before making any change

1. **Where is the cost?** PostgreSQL CPU/I/O, locks, connection waits, network, ORM, or serialization?
2. **How repetitive is the work?** One hot query repeating 10,000 times/s, or 10,000 distinct queries once each?
3. **How stale may results be?** 30 seconds, 5 minutes, or must every committed transaction appear immediately?

Without these answers, choosing between indexes and caches is guesswork.

### 3.2. Evidence to gather

- Service traces: request → repository method → SQL calls → serialization.
- SQL statement count per API request.
- SQL fingerprints and calls/s (never log raw PII/query params).
- SQL p50/p95/p99 latency and rows returned.
- DB buffers/pages hit/read, sort spills, and wait events.
- Connection pool waits/active/idle, lock waits, and DB CPU.
- Cache hits/misses per logical query class, not just global hit rate.
- Distinct query keys and repeat-hit ratios in the same window.
- UPDATE/DELETE/INSERT frequency affecting caches.
- Freshness needs and invalidation lag.

## 4. Reading Execution Plans: PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`

Suppose `products` is multi-tenant:

```sql
CREATE TABLE products (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id      bigint NOT NULL,
    category_id    bigint NOT NULL,
    name           text NOT NULL,
    status         text NOT NULL,
    price_minor    bigint NOT NULL,
    created_at     timestamptz NOT NULL,
    updated_at     timestamptz NOT NULL
);
```

Query:

```sql
SELECT id, name, price_minor, created_at
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
  AND price_minor BETWEEN 500000 AND 2000000
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

To inspect the plan in test or controlled production diagnostics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name, price_minor, created_at
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
  AND price_minor BETWEEN 500000 AND 2000000
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

**`ANALYZE` actually executes the `SELECT`** to measure it; on INSERT/UPDATE/DELETE, `EXPLAIN ANALYZE` modifies data too. Never run it casually on heavy production workloads or live writes. Output depends on data distribution, statistics, cache warmth, instance sizing, planner settings, and concurrency.

### 4.1. Key fields to read

| Field / node | Diagnostic clue |
| --- | --- |
| `Seq Scan` | Sequential table scan; valid when table is small or high selectivity matches most rows |
| `Index Scan` | Uses index, potentially followed by heap fetches |
| `Index Only Scan` | Avoids heap fetches when visibility map permits |
| `Bitmap Index/Heap Scan` | Visits row IDs via bitmap; fits intermediate selectivity |
| `Filter` | Post-read predicate applied after touching rows |
| `Index Cond` | Predicate pushed directly into index lookup |
| `Rows Removed by Filter` | Rows read from table/index only to be discarded |
| `Sort` / `Incremental Sort` | Sorting overhead or input not yet ordered |
| `Sort Method: external merge` | Spilling to disk; check query/memory |
| `actual rows` and `loops` | True row volume and node iteration count |
| `Buffers: shared hit/read` | Shared-buffer blocks hit/read, not row count |
| `Planning Time` / `Execution Time` | DB planner/executor time, not full HTTP latency |
| `cost=... rows=...` | Planner estimates from statistics, not milliseconds |

### 4.2. Illustrative plan example to dissect

```text
Limit  (actual time=95.100..95.145 rows=30 loops=1)
  -> Sort  (actual time=95.098..95.112 rows=30 loops=1)
       Sort Key: price_minor, id
       Sort Method: top-N heapsort  Memory: 29kB
       -> Seq Scan on products
            (actual time=0.110..87.000 rows=45000 loops=1)
            Filter: (tenant_id = 42 AND category_id = 9
                     AND status = 'ACTIVE'
                     AND price_minor >= 500000
                     AND price_minor <= 2000000)
            Rows Removed by Filter: 2100000
            Buffers: shared hit=8000 read=12000
Execution Time: 95.270 ms
```

This is a **constructed illustrative plan**, not guaranteed output from PostgreSQL for the DDL above.

Warning signals present:

- Scanning over two million rows to select 45,000 matches.
- Sorting to keep just 30.
- Heavy block I/O.
- An index matching filter and sort could fetch just what is needed quickly.

Still, **never judge from one plan alone**. Check call frequency, data distribution, statistics, tenant size skew, parameter variance, and write-load impact.

## 5. When a Sequential Scan Is Right—Do Not Add an Index

A classic mistake is seeing `Seq Scan` and immediately shouting "missing index."

Sequential scans can be optimal when:

- The table is tiny and fits completely in memory.
- The query returns a large fraction of the table (low selectivity).
- Index access incurs random heap fetches costlier than sequential reads.
- Table/index statistics indicate a full scan is cheaper.
- An existing index fails to help the specific `ORDER BY` or predicate.
- Analytical workloads genuinely read most of the table.

Example:

```sql
SELECT COUNT(*) FROM products WHERE status = 'ACTIVE';
```

If 98% of rows are `ACTIVE`, indexing `status` barely helps. Indexing low-selectivity columns is rarely a good default.

### 5.1. Distinguish selectivity from cardinality

- **Selectivity:** fraction of rows matching a predicate.
- **Cardinality:** number of distinct column values—or distinct query keys in a workload—depending on context.

A `tenant_id` column may have high overall cardinality while one giant tenant dominates rows. An index on tenant helps far less for that mega-tenant.

**Evaluate on real data distributions**, not raw row counts alone.

### 5.2. Bad planner estimates may be the root cause

When a plan estimates 10 rows yet gets 100,000 rows:

- Statistics may be stale.
- Correlated columns evade default single-column statistics.
- Tenant/partition/category skew.
- Prepared statements switching to generic plans differing from custom plans.
- Bad join cardinality estimates.

Investigate `ANALYZE`, PostgreSQL extended statistics, data skew, and query shape rather than forcing planner settings or index hints blindly.

## 6. Composite Indexes: Equality First, Then Range/Order per Query

For the Section 4 query, a candidate index:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_tenant_category_price_id
ON products (tenant_id, category_id, price_minor, id)
WHERE status = 'ACTIVE';
```

**Explanation:**

- `tenant_id`, `category_id`: equality predicates.
- `price_minor`: range predicate and `ORDER BY` order.
- `id`: tie-breaker for deterministic ordering.
- `WHERE status = 'ACTIVE'`: partial index matching the exact active subset queried.

On suitable data, the planner walks the index in price order and stops at `LIMIT 30` without sorting large sets. This is a **hypothesis to verify with `EXPLAIN`**, not an absolute promise.

### 6.1. Composite indexes are not arbitrary column bags

An index `(tenant_id, category_id, price_minor, id)` serves queries filtering equality on tenant and category plus range/ordering on price. Queries filtering only `category_id` without tenant cannot leverage the leading prefix the same way.

Choose column order based on your primary query shapes:

- Equality predicates.
- Range predicates.
- `ORDER BY` + `LIMIT`.
- Join conditions.
- Reuse across related query shapes.
- Workload skew and selectivity.

Never apply "always put the highest-cardinality column first" blindly. With multiple equality columns plus `ORDER BY`, ordering depends on reuse, sort alignment, and planner choices.

### 6.2. Partial indexes come with conditions

`WHERE status='ACTIVE'` shrinks the index when active rows are a small slice. However, PostgreSQL's planner must prove the query predicate implies the partial index predicate.

A literal `status='ACTIVE'` matches easily, whereas parameterized `$1` in a generic prepared-statement plan **cannot prove** `$1 = 'ACTIVE'` at plan time, skipping the partial index in some cases.

**Test query plans exactly as the application executes them**, not merely literal SQL pasted into a console.

### 6.3. Never create an index for every filter permutation

If an endpoint has 12 filters and 3 sort modes, creating an index per combination causes:

- Huge index storage bloat.
- Slower INSERT/UPDATE/DELETE operations.
- Elevated write-ahead log (WAL) volume.
- Heavy vacuum/maintenance load.
- Increased planning overhead.
- Fragile migrations and rollbacks.

Cluster your **hot query shapes**, build a small set of high-leverage indexes, and verify with measurements.

## 7. Covering Indexes and Index-Only Scans: When Do They Help?

The query returns `id, name, price_minor, created_at`. The index above covers `tenant_id, category_id, price_minor, id`, omitting `name` and `created_at`.

PostgreSQL supports `INCLUDE` for non-key payload columns:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_cover
ON products (tenant_id, category_id, price_minor, id)
INCLUDE (name, created_at)
WHERE status = 'ACTIVE';
```

When all needed columns sit in the index and the visibility map is clean, PostgreSQL can run an **Index Only Scan**, skipping heap fetches.

### 7.1. Why not `INCLUDE` every column?

- Index size balloons.
- Updating any `INCLUDE` column adds index write maintenance.
- Wider index pages hurt cache locality.
- Index tuples have size limits; large varlena columns fail or degrade efficiency.
- When writes keep heap pages not yet all-visible before `VACUUM`, index-only scans still incur heap fetches.

**Covering indexes pay off only when read savings beat storage/write costs on stable workloads.**

### 7.2. Never keep redundant near-duplicate indexes

If you add a covering index while leaving an overlapping non-covering index behind, monitor usage of both. Aim to **optimize the table's overall index portfolio**, pruning redundant indexes safely.

Dropping an old index can affect other queries; inspect `pg_stat_user_indexes`, plans, unique constraints, migrations, and canaries first.

## 8. Rewrite Predicates So Indexes Can Actually Be Used

Applying functions directly to columns in `WHERE` often prevents ordinary B-tree index usage.

### 8.1. Timestamp example

Forces scanning many rows:

```sql
SELECT id
FROM orders
WHERE tenant_id = 42
  AND DATE(created_at) = DATE '2026-12-05';
```

Rewritten as a half-open range converted in the proper timezone:

```sql
SELECT id
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-05 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-06 00:00:00+07';
```

With a matching index:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created_id
ON orders (tenant_id, created_at, id);
```

If business rules define "a day in Ho Chi Minh City," convert the calendar day to the **exact timezone-aware interval** in the app. Never hardcode `+ 24 hours` for local days in DST timezones; the example illustrates one UTC+07 day.

### 8.2. Searching by `LOWER(name)`

```sql
SELECT id FROM products
WHERE lower(name) = 'keyboard';
```

A standard B-tree on `name` does not automatically accelerate `lower(name)`. Options:

- Create an expression index `ON products (lower(name))` if that equality lookup is genuinely hot.
- Use appropriate case-insensitive collations/normalization.
- For substring matching `LIKE '%keyboard%'`, evaluate trigram/GIN indexes rather than expecting B-trees to handle arbitrary substrings.

Specialized indexes also carry storage/write costs and locale/collation requirements. Benchmark and verify text-matching semantics.

### 8.3. Avoid ambiguous casts

Data-type mismatches, casts, or implicit conversions can prevent index selection depending on the DB. Use properly typed prepared parameters; never concatenate raw request strings to chase performance, as that opens SQL injection vulnerabilities.

## 9. JOINs: Right Indexes Yet Loop Counts Become the Bottleneck

Example orders API reading `orders` + `order_items`:

```sql
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM orders o
JOIN order_items i ON i.order_id = o.id
WHERE o.tenant_id = 42
  AND o.created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 100;
```

If each order has 100 items, `LIMIT 100` caps **joined rows**, not 100 orders—breaking pagination semantics while creating excess intermediate rows. Fix query semantics before ever reaching for caches.

### 9.1. Paginate root records first, batch-fetch children second

Design:

1. Fetch **100 order IDs** in order sort.
2. Batch-query order items for those 100 IDs.
3. Assemble immutable DTOs in the application.
4. Wrap in appropriate transaction isolation if snapshot consistency is required.

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at DESC, id DESC
LIMIT 100;

SELECT order_id, product_id, quantity
FROM order_items
WHERE order_id IN (/* IDs from step 1, bound safely */);
```

Candidate indexes:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created_id
ON orders (tenant_id, created_at DESC, id DESC);

CREATE INDEX CONCURRENTLY idx_order_items_order_id
ON order_items (order_id);
```

Verify plans and result cardinality. A clean single join can still beat two round trips when network/transaction overhead is high; **do not blindly split every JOIN**.

### 9.2. `loops` in `EXPLAIN` reveals repeated work

If a nested-loop inner scan executes 50,000 times, inspect row estimates, join predicates, indexes, and cardinality. Conversely, nested loops excel for tiny outer sets with indexed inner lookups—the node name isn't the problem; **elapsed time and processed tuples/blocks** are.

## 10. N+1 in Spring Data JPA: Fix at the Data-Access Boundary

An API loading 100 products then invoking `product.getCategory()` per item triggers:

```text
1 SQL to load 100 products
100 SQL to load each product's category
------------------------------------------
101 SQL statements for one request
```

Wrapping the service in `@Cacheable`:

- Cache HITs hide those 101 SQL calls.
- Cache MISSes, cold pods, and evictions still fire 101 calls.
- High key cardinality keeps many requests missing.
- Caching mutable entities introduces separate lifecycle bugs.

### 10.1. Remediation paths

- Use DTO projections returning exact needed fields.
- Use `JOIN FETCH` / entity graphs when cardinality is safe.
- Configure Hibernate batch fetching appropriately.
- Issue one or a few ID-batched queries.
- Avoid fetching multiple large collections into Cartesian explosions.
- Measure total SQL statements executed per request.

Projection query example:

```java
public record ProductRow(
        Long id,
        String name,
        String categoryName,
        long priceMinor
) {}
```

```java
@Query("""
    select new com.example.catalog.ProductRow(
        p.id, p.name, c.name, p.priceMinor)
    from Product p
    join p.category c
    where p.tenantId = :tenantId
      and p.status = 'ACTIVE'
    order by p.priceMinor asc, p.id asc
    """)
List<ProductRow> findVisibleRows(
        @Param("tenantId") Long tenantId,
        Pageable pageable);
```

Illustrative JPQL projection; adjust class paths, entity fields, and Spring Data bindings to your codebase. When pairing with `Pageable`/sorts, verify final `LIMIT`/`ORDER BY` SQL generated by the framework to avoid conflicting `ORDER BY` clauses.

### 10.2. When projections beat caching

If an API needs 4 columns while the repository loads a 150-field entity graph, a DTO projection cuts:

- DB network bytes.
- ORM hydration and dirty-tracking overhead.
- Heap allocations and GC pressure.
- Cache payload size if caching is still added later.
- Cold-path latency.

**Never build a giant cache for columns the service doesn't even read.**

## 11. Pagination: Deep `OFFSET` Hurts Even with Caching

Common query:

```sql
SELECT id, price_minor
FROM products
WHERE tenant_id = 42 AND status = 'ACTIVE'
ORDER BY price_minor ASC, id ASC
LIMIT 30 OFFSET 30000;
```

Even with an index matching `ORDER BY`, the DB must still walk and skip every row preceding the offset. Deep pages scale linearly with skipped rows.

### 11.1. Keyset pagination

When clients track the last item's sort tuple from the previous page:

```sql
SELECT id, price_minor
FROM products
WHERE tenant_id = 42 AND status = 'ACTIVE'
  AND (price_minor, id) > (1090000, 123456)
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

Matching index:

```sql
CREATE INDEX CONCURRENTLY idx_products_tenant_active_price_id
ON products (tenant_id, price_minor ASC, id ASC)
WHERE status = 'ACTIVE';
```

**Requirements:** deterministic sort order; cursor carries full sort/tie-breaker tuple; authorization/tenant predicates stay in `WHERE` and validation. For `DESC`, nullable columns, or mixed-direction multi-column sorts, write the keyset predicate accordingly. Never use stale-version cursors when business requires cross-page snapshot consistency.

### 11.2. Offset vs. keyset: when to use which?

| Workload | Consideration |
| --- | --- |
| UI must jump directly to page 42 | `OFFSET` offers direct page jumps, though deep pages are costly |
| Infinite scroll / feeds | Keyset usually fits better |
| Sort with unique tie-breaker | Ideal for keyset |
| Continuously shifting search rankings | Needs index snapshot / cursor semantics |
| Small tables / shallow pages | `OFFSET` can suffice without added complexity |
| Arbitrary single-visit filters | Optimize indexes/keyset; query cache sees low reuse |

**Caching a million deep pages does not fix a bad pagination algorithm**—it merely stores stale slices in RAM/Redis.

## 12. Query-Result Caches Have Very Different Cardinality from Entity Caches

Entity cache:

```text
productById[t1:SKU-123]
productById[t1:SKU-456]
```

Query cache:

```text
search[t1;category=A;brand=B;minPrice=...;sort=...;page=...]
search[t1;category=A;brand=B;minPrice=...;sort=...;page=...]
...
```

Combinations of filters, sorts, pages, locales, currencies, and visibility produce **vast key counts**, most queried once.

### 12.1. Measure reuse, not just aggregate hit rate

Inspect:

- Distinct query keys per 5/15/60-minute window.
- Request distribution per key.
- Percentage of keys queried only once.
- Top hot query classes and their traffic share.
- Result size percentiles.
- Origin query time for hot vs. long-tail queries.
- Churn from schema, index revision, and tenant-scope bumps.

Hypothetical numbers:

```text
100,000 query requests / 10 minutes
90,000 distinct canonical keys
85,000 keys appear exactly once
Query-result cache TTL = 2 minutes
```

When keys barely repeat within TTL, the cache **serializes, writes, and retains heaps of entries** while avoiding almost zero origin calls. Plan/index optimization helps **every single query**.

### 12.2. Canonicalization is still needed for accurate measurement

Two URLs differing only in parameter order represent one logical query. Measuring distinct raw URLs **inflates apparent cardinality** and skews conclusions.

Canonical query keys must include:

- Tenant and visibility scope if affecting results.
- Filter types and normalized values.
- Sort fields and priority order.
- Page/size/cursor.
- Locale/currency if changing payloads.
- Query schema/index revision.
- Normalized default values.

Never store user-personalized queries in shared Redis using keys missing permission scope.

## 13. Caching Does Not Solve Freshness for Free

A search query returns:

```text
category=keyboard, priceMinor<=1000000, sort=price_asc
```

At T0, SKU-123 costs 900,000 and appears in results. At T1, the database commits a new price of 1,200,000.

While the query-result cache retains old IDs:

- Even if SKU-123's identity cache updated, **membership remains wrong**.
- Total counts, facets, rankings, and pagination go wrong.
- An ID-list query cache cannot repair its filter automatically.
- A full-snapshot query cache keeps serving the old price too.

### 13.1. Query cache invalidation is harder than by-ID

One UPDATE can touch:

- Every price band the product enters or leaves.
- Old and new categories.
- Price/availability sorts.
- Facet counts and page boundaries.
- Search index revisions.
- Personalized visibility scopes.

If every UPDATE scans millions of query keys, invalidation costs outweigh cache savings. That is a **strong signal to optimize SQL/indexes directly and dial back query-result caching**, or apply conservative generation/TTL bounds.

### 13.2. TTL alone is not always enough

If business accepts 30 seconds of staleness, short TTLs work. If price/permission edits must appear on the very next request, query caching demands:

- Post-commit events / version tracking.
- Accurate cache scopes and revisions.
- Conditional publishing to block stale refills.
- Invalidation propagation across Caffeine L1 and Redis L2.
- Read barriers/revalidation for strict contracts.

**Never adopt caching just because p50 drops while violating freshness or authorization SLAs.**

### 13.3. If caching queries, separate `sourceVersion` from `indexRevision`

Illustrative cached query metadata:

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:00:30Z",
  "ids": ["SKU-123", "SKU-456"],
  "total": 87
}
```

`indexRevision` or `queryGeneration` identifies **the membership/order/count generation** on which the query ran; a product's `sourceVersion` identifies **only that single product's version**. Knowing Product reached v42 never proves an index-revision-18 filtered/ranked list is current. Across multiple sources, one entity version cannot replace the aggregate revision.

When domain events bump generation r18 → r19, loaders started under r18 **must publish only to key r18**, never promoting stale results into r19 just because they notice the bumped counter. Prevent generation control state from regressing on Redis eviction/restart; when state is uncertain, bypass/rebuild from an authoritative source. These requirements impose a real **correctness cost** on query caching—another strong reason to favor query/index optimization when hit rates are modest.

## 14. When Index/Query Optimization Beats Adding a Cache

Practical indicators:

1. **Plans scan huge row counts** for small outputs over stable predicates/sorts.
2. **Missing indexes**, wrong column order in existing indexes, or stale statistics.
3. **N+1 queries** or over-fetching wide columns on every MISS.
4. **Deep offsets** where users paginate across many pages.
5. **Highly variable filters** with low key reuse.
6. **Strict freshness**: data mutates often and must reflect immediately.
7. **Sensitive/personalized data** hard to key safely in shared caches.
8. **Significant cold traffic** on deploys/autoscales requiring fast miss paths.
9. **Oversized cache values**, or serialization/network RTT rivaling optimized queries.
10. **Origin query time drops dramatically** from a tested index, projection, or batching fix.

These are **hypotheses to measure**, not dogma that indexes always win. Adding an index on a write-heavy table can badly regress writes; caching an ultra-hot aggregate query can still be the right call.

### 14.1. Trace signature of "the query is the problem"

```text
API p95: 420ms
DB query p95: 350ms
Plan: Seq Scan millions rows + Sort
Result: LIMIT 20
Estimated cache hit rate: 12%
```

**Fix first:** index, filter, plan, and projection. Caching 12% of requests rarely justifies the operational overhead.

### 14.2. Trace signature of "not SQL execution"

```text
API p95: 420ms
DB query execution: 8ms
Connection pool wait: 260ms
JSON response: 4MB
```

Options to test:

- Cut concurrent queries / N+1.
- Tune connection pools / DB capacity with evidence.
- Shrink response sizes / page sizes.
- Add backpressure or queueing.
- Hot-read caching cuts origin calls yet does not fix underlying pool exhaustion by itself.

**Never add indexes when SQL already executes in 8 ms and most latency is connection waiting.**

## 15. When Caching Beats or Complements Query Optimization

Caching delivers major value when:

- Queries already have strong plans yet still burn CPU/aggregation and **repeat heavily**.
- High read QPS pushes DB CPU/I/O/connections near limits even with fast individual queries.
- Results have **stable logical keys** and high reuse.
- Freshness tolerances/TTLs are acceptable and invalidation is tractable.
- Many users read the same public or tenant-scoped resources.
- The origin is a rate-limited/metered external API whose indexes you cannot touch.
- Caffeine L1 can eliminate Redis RTTs on hot paths with proper version checks.
- Origin shielding against traffic spikes requires single-flight and rate limits.

### 15.1. Example: already-optimized query, yet origin runs hot

```text
Query plan: Index Scan, 3 ms
Read traffic: 40,000 QPS
Same 50 keys take 80% of requests
Updated every 5 minutes
Freshness budget: 30 seconds
```

Adding L1/L2 caching slashes DB load here, provided:

- Cache keys and scopes are airtight.
- Invalidation/TTLs stay within 30 seconds.
- Required authentication/authorization is never bypassed.
- Cold-miss/stampede protection and metrics are in place.

**Often the best architecture uses both:** optimized queries on MISS paths plus caching for hot reuse.

### 15.2. Conditional decision flowchart

```mermaid
flowchart TD
    A[Slow read endpoint or overloaded DB] --> B[Measure request/SQL/plan/index/reuse]
    B --> C{Fixable SQL/ORM bottleneck?}
    C -->|Yes| D[Optimize query/index/projection/N+1]
    C -->|No| E[Inspect workload reuse]
    D --> F[Re-measure cost and p95/p99]
    F --> E
    E --> G{Hot keys? High reuse within freshness window?}
    G -->|No| H[Skip full-query cache; optimize miss path/admission]
    G -->|Yes| I{Freshness/scope/invalidation controllable?}
    I -->|No| J[Version/revalidation or query origin directly]
    I -->|Yes| K[Test bounded cache with SLOs/metrics]
    H --> L[Compare total resources and correctness]
    J --> L
    K --> L
```

## 16. Indexes Have Costs: Faster Reads Do Not Always Mean Cheaper Systems

An index costs more than disk space.

| Cost | Impact |
| --- | --- |
| Storage | Index pages, backups, replication |
| INSERT | Extra index entry writes |
| UPDATE | Modifying indexed columns updates indexes/WAL and can block HOT updates |
| DELETE | Index cleanup, dead tuples/bloat until vacuumed |
| WAL/replication | Higher log volume and replication lag |
| Vacuum/autovacuum | Extra maintenance I/O and CPU |
| Memory/cache | Buffer pool space taken by index pages vs. other data |
| Planner | More candidate paths can increase planning work |
| Migrations | Building indexes on giant tables consumes resources; rollbacks need plans |
| Other queries | Planner may unexpectedly shift plans on unrelated queries |

### 16.1. `CREATE INDEX CONCURRENTLY` is not free

In PostgreSQL, `CREATE INDEX CONCURRENTLY` avoids blocking normal writes during creation, yet:

- Takes longer and burns significant CPU/I/O.
- Can fail and leave an invalid index needing cleanup.
- Cannot run inside standard transaction blocks.
- Still impacts p99 and replication lag.
- Requires scheduling, progress monitoring, and rollback plans.

Migration tools wrapping every script in transactions by default must run concurrent index creations non-transactionally.

### 16.2. Choosing between a new index and a new cache is an operational trade-off

Caffeine/Redis add:

- RAM/GC or Redis memory/network/clusters.
- TTLs and invalidation pipelines.
- Cold-start loads and stampedes.
- Staleness and data-leakage risks.
- Serialization/schema/version migrations.
- Metrics, alerts, and runbooks.

Indexes add write, storage, and maintenance costs. Compare **total cost**, never ask "which one is free?"

## 17. Example A: Query/Index Optimization Beats Result Caching

Suppose `products` holds 4 million rows across 1,000 tenants. Endpoint:

```sql
SELECT id, name, price_minor
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
ORDER BY price_minor ASC, id ASC
LIMIT 20;
```

Pre-change measurements (simulated):

```text
p50 query:    78 ms
p95 query:   142 ms
Heavy shared-buffer reads
Result: 20 rows
QPS: 600
Distinct canonical query keys / minute: 550
Expected cache hit within 30s TTL: ~8%
```

Candidate index:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_tenant_cat_price_id
ON products (tenant_id, category_id, price_minor, id)
WHERE status = 'ACTIVE';
```

Post-change on identical workload (simulated):

```text
p50 query:      7 ms
p95 query:     14 ms
Shared reads dropped sharply
Rows returned: 20
Write p95 regression negligible in tests
```

**Conclusion on simulated data:** index/query optimization deeply accelerates **every read**, including first-time queries. Caching offered ~8% hits while dragging in invalidation for price/category edits. Do not cache all filter combinations here.

If a top-10 subset later proves ultra-hot, cache **only that hot query class**, not arbitrary search.

### 17.1. Never validate solely with one literal tenant

Test across varied tenant sizes, category densities, price distributions, and `LIMIT` sizes. Planners may pick different plans for huge tenants or generic prepared-statement plans. An index tuned for tenant 42 does not automatically fit every tenant.

## 18. Example B: Query Already Optimized, Caching Cuts Origin Load

A public API reads top sellers:

```sql
SELECT product_id, SUM(quantity) AS units
FROM order_items
WHERE purchased_at >= NOW() - INTERVAL '24 hours'
GROUP BY product_id
ORDER BY units DESC, product_id ASC
LIMIT 20;
```

Time indexes help narrow the range, yet aggregating vast `order_items` rows still consumes heavy CPU/I/O. At 2,000 requests/s needing refreshes every 30 seconds, running the aggregation per request is wasteful.

**Two promising paths:**

1. **Pre-aggregation / materialized read model** updated by events or intervals: shifts computation to a batch/incremental pipeline.
2. **Query-result cache** for top sellers by window, proper TTL/revision, and controlled refresh.

Never jump straight to Redis merely because an aggregation exists: pre-aggregating into a small indexed table lets requests read 20 rows fast with cleaner correctness than complex query caches.

### 18.1. Watch out for `NOW()` inside cached queries

Queries containing `NOW()` depend on current time. Keying simply as `topSellers24h` binds to a sliding window—valid **only** if TTL/window policies explicitly accept drift inside that window.

For fixed minute/hour windows, put buckets/periods in the key or version a materialized view. Never attach TTL-less `@Cacheable` to a time-dependent query expecting data to rotate by itself.

## 19. Example C: Caching Makes Things Worse

A search endpoint accepts free text and 7 filters:

```text
GET /search?q=<free text>
  &tenant=...
  &brand=...
  &minPrice=...
  &maxPrice=...
  &sort=...
  &page=...
  &size=...
```

Observed simulated metrics:

```text
100,000 requests/10m
92,000 unique canonical keys
30s hit rate: 3%
Origin SQL p50: 15 ms
Redis GET+decode: 2 ms
Redis SET+encode: 4 ms
P95 response payload: 200 KiB
```

Caching everything causes:

- 97% of requests still run SQL.
- Every MISS pays cache lookup plus write overhead on top.
- Large single-use payloads pressure network and memory.
- Evictions push genuine hot keys out.
- Query results quickly go stale when origins/indexes update.

Better alternatives:

- Optimize search engine/queries/filters and trim response payloads.
- Cache **only popular predefined facets/queries** behind an admission threshold.
- Skip deep pages and oversized results.
- Measure origin query cost before and after.
- Rate-limit abusive arbitrary queries.
- Define clear consistency contracts for index lag.

**Cache miss paths run slower than uncached paths** when lookup/serialization/write overhead is nontrivial—especially when hits are scarce.

## 20. Spring Data JPA and Spring Cache: Clean Architectural Boundaries

A clean layered design:

```text
REST controller
  -> Authorization / QueryUseCase (always executes)
  -> CachedCatalogReader (caches reusable results)
       -> OptimizedCatalogRepository
            -> PostgreSQL with clean indexes/plans
```

### 20.1. Optimized uncached query service

```java
public record ProductCard(
        long id,
        String name,
        long priceMinor
) {}

public record ProductFilter(
        long tenantId,
        long categoryId,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int pageSize
) {}
```

```java
@Service
public class CatalogReader {
    private final CatalogRepository repository;

    public CatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    public List<ProductCard> list(ProductFilter filter) {
        validateFilter(filter);
        return repository.findCards(filter);
    }
}
```

Illustrative snippet: `validateFilter` and `findCards` are app-implemented. Enforce `pageSize` bounds, valid ranges, and allowlisted sorts; never interpolate `ORDER BY` from raw user input.

### 20.2. Add caching only where workload reuse is proven

```java
@Service
public class CachedCatalogReader {
    private final CatalogReader origin;

    public CachedCatalogReader(CatalogReader origin) {
        this.origin = origin;
    }

    @Cacheable(
        cacheNames = "popularCatalogQuery",
        keyGenerator = "catalogQueryKeyGenerator",
        condition = "#p0.pageSize() <= 30",
        unless = "#result == null"
    )
    public List<ProductCard> popularList(ProductFilter filter) {
        return origin.list(filter);
    }
}
```

**Important:** `pageSize <= 30` only illustrates a **size guard**, not proof a query is "popular." Real frequency-based admission needs a dedicated adapter/strategy tracking reuse—never assume small pages are automatically hot.

### 20.3. Authorization must stay outside `@Cacheable`

```text
GET /tenant/t1/search
 -> authorize(caller,t1)                <- always runs every request
 -> parse/validate canonical query
 -> CachedCatalogReader.popularList(...) <- HIT can skip method body
 -> per-request projection/response
```

Never place critical permission checks solely inside `@Cacheable` methods that hits skip. Keys must cover tenant/visibility/locale/currency when affecting output. For per-user results, shared caching is safe only with exact scope/permission keys or isolated per-user paths.

### 20.4. `@Cacheable` does not fix SQL

Even after adding annotations:

- MISSes still run the old DB query plan.
- Cold deploys still hit the DB.
- Slow origin timeouts/locks still stall waiting callers.
- Transactions and consistency do not improve automatically.
- High-cardinality filters still miss constantly.

Optimizing repositories first or in parallel strengthens every cache MISS.

## 21. Caffeine L1, Redis L2, and Multi-Tier Query Caching

```mermaid
flowchart TD
    A[Authenticated + canonicalized request] --> B{Caffeine L1 fresh HIT?}
    B -->|Yes| C[Return query DTO]
    B -->|No| D{Redis L2 fresh HIT?}
    D -->|Yes| E[Populate L1 with remaining freshness]
    E --> C
    D -->|No| F[Single-flight + origin limiter]
    F --> G[Optimized SQL/Index]
    G --> H[Versioned conditional publish]
    H --> C
```

This is a **true multi-tier cache**. Spring's `CompositeCacheManager` mainly picks one `CacheManager`/`Cache` by name; it **does not automatically perform per-key L1 miss → L2 → database read-through**.

### 21.1. Caching increases memory pressure

Caffeine duplicates hot sets per JVM across 10 pods. Redis centralizes storage while adding network/serialization costs.

Caching 5,000 keys of 1 MiB query results consumes:

```text
Payload = 5,000 MiB ≈ 4.88 GiB
```

That excludes keys, metadata, duplicate copies, allocator overhead, and serialization buffers. Never pick `maximumSize=5000` without measuring **mean/p95 value bytes**; use `maximumWeight`, payload caps, and admission policies.

### 21.2. Multi-tier TTLs and origin deadlines

```text
T0    Redis L2 caches query r18, deadline T0 + 30s
T+25  Pod A loads query r18 into Caffeine
```

Granting Caffeine a fresh 30 seconds lets it serve r18 until T+55, breaching the T+30 hard deadline.

Rule:

```text
remainingTtl = max(0, sourceValidUntil - now)
l1Ttl        = min(l1ConfiguredTtl, remainingTtl)
```

Where simple Spring annotations lack per-entry TTLs, use Caffeine `Expiry` / cache adapters and check hard deadlines before returning HITs. **Copying a snapshot across tiers must never extend its origin validity age.**

### 21.3. Multi-scope invalidation

- `@CacheEvict` on Pod A's Caffeine never evicts Pod B's Caffeine.
- Redis `DEL` never clears local L1 caches.
- Query generation `r19` must govern both reads and writes.
- One entity's `sourceVersion` never captures whole-query membership, ordering, or index revision.
- Late/lost domain events need TTL fallbacks or durable outbox/reconciliation when SLAs demand it.

Adding caching can introduce a distributed system far more complex than an optimized SQL query.

## 22. Cache Stampedes: Optimized Queries Reduce Blast Radius

When a hot key invalidates:

```text
500 concurrent requests -> uncached query result
```

If the origin query takes 200 ms and every request hits DB, the database slams into a burst. Optimizing the query down to 10 ms makes **each MISS 20× cheaper**, though 500 simultaneous queries can still strain the DB.

Add:

- `@Cacheable(sync=true)` to coalesce same-key loaders within one JVM where supported; not distributed single-flight.
- Origin concurrency and rate limits.
- Bounded queues, timeouts, and cancellation/backpressure.
- Per-key coalescing across concurrent callers.
- TTL jitter within freshness budgets.
- Controlled refreshes and hot-query prewarming.
- Classify Redis timeouts as ERROR, never MISS.

### 22.1. Single-flight does not help distinct keys

When 10,000 distinct filter queries arrive together, per-key single-flight collapses nothing. **SQL/index optimization and global concurrency limits** are the real protection for high-cardinality workloads.

### 22.2. Speeding up MISS paths boosts resilience

During Redis outages or failovers, caches may be bypassed. Well-indexed DB queries prevent systems from collapsing "from 2 ms HITs to 3-second MISSes" when caches fail.

That is why **you optimize miss paths even when caching is deployed**.

## 23. Fair A/B Benchmarking Between Indexes and Caches

Fair benchmarks compare **identical workloads, identical datasets, and identical correctness contracts**.

### 23.1. Four test configurations

| Setup | Query/Index | Cache |
| --- | --- | --- |
| A — Baseline | Current | None |
| B — Index/Query | Optimized | None |
| C — Cache-only | Current | Enabled |
| D — Combined | Optimized | Enabled |

Keep constant across runs:

- Query key distribution and hot/tail split.
- Origin data volume, cardinality, and tenant skew.
- Realistic read/write ratio.
- Cold starts vs. steady state.
- Version/invalidation behavior.
- Client concurrency, rates, and arrival patterns.
- Failover / Redis timeout faults.
- Resource budgets and deployment topology.

Never compare Setup A on a cold DB against Setup C with warm buffers and caches and declare caching superior. Separate PostgreSQL buffer pool, OS page cache, and application cache effects.

### 23.2. Separate p50/p95/p99 by layer

Measure:

```text
API total latency
App processing latency
DB execution latency
DB connection pool wait
Caffeine lookup
Redis lookup + decode
Cache miss origin load
Cache put/evict
Origin QPS, DB CPU, disk reads, WAL
Memory/GC, Redis used memory
Freshness, stale served, cross-tenant violations
```

For caching, **measure HIT and MISS separately** alongside total request latency. For SQL optimization, inspect plans/costs across representative query shapes rather than average durations alone.

### 23.3. When to load-test in staging

An index scan fast at 1 req/s can behave differently under concurrent WAL/writes. A single-pod cache hit rate differs from 20 pods.

Staging load tests should include:

- Warm-up before steady-state measurement.
- Cold starts, restarts, and cache evictions.
- Concurrent updates/deletes during read load.
- Small and mega-sized tenants.
- High-cardinality query streams.
- p99, lock waits, and pool waits.
- Redis throttling and outages.
- Recovery after invalidation storms.

## 24. Index Creation and Maintenance Costs: Plan Migrations Carefully

A production indexing checklist:

1. Collect SQL fingerprints and `EXPLAIN` across query shapes.
2. Identify minimal candidate indexes.
3. Benchmark on production-like data distributions.
4. Measure both read gains and write regressions.
5. Schedule `CREATE INDEX CONCURRENTLY` where PostgreSQL version/tooling supports it.
6. Monitor build progress, locks, I/O, WAL, and replica lag.
7. Verify the app's actual queries select the new index.
8. Drop redundant indexes once confirmed unused elsewhere.
9. Document schema migrations and rollbacks.
10. Monitor post-deploy as data growth/skew shifts plans.

### 24.1. Indexes do not fix query semantics

Indexes cut latency without fixing wrong filters, row-multiplying joins, or over-scoped responses. **Correctness tests remain mandatory.**

If a query leaks another tenant's rows, indexing just leaks them faster.

### 24.2. Statistics and vacuum need ongoing attention

PostgreSQL plans shift as data distributions and dead tuples evolve. Watch `ANALYZE`/autovacuum stats, bloat, and long-running transactions.

An index effective in week one may degrade when tables grow 10× or accumulate bloat.

## 25. When NOT to Add Query-Result Caching

Strong "do not cache" signals:

| Signal | Why caching rarely pays off |
| --- | --- |
| Most query keys are one-offs | Too few HITs to recoup overhead |
| Optimized query runs in a few ms | Lookup/serialization/write overhead rivals DB cost |
| Very large results | Consumes RAM/network, evicts hot sets |
| Continuously mutating data | Short TTLs or invalidation churn destroy HITs |
| Permission/PII-dependent queries | Shared caches require complex security scoping |
| Rapidly changing membership/order/cursors | Stale pages and wrong counts easily occur |
| Poor indexes, massive scans/sorts | MISS paths stay slow and stampede-prone |
| Unfixed N+1 | Cold paths still trigger query bursts |
| DB blocked on lock contention | Caching masks some reads without fixing lock root cause |
| Query already rare / rate-limited | Not worth operational complexity |
| No durable invalidation meets SLA | Breaches freshness SLAs |
| Redis/Caffeine memory already strained | Adding query results worsens evictions/GC |

**This is not an absolute ban.** Run a small experiment if metrics show a hot subset or extreme origin cost—just avoid blindly caching an entire endpoint because a few requests ran slow.

## 26. When Caching Is Needed, Cache Selectively

A balanced design:

- Cache **top-N / common facet lists** with low key count and high read QPS.
- Cache **entities by ID** for hot objects with distinct TTL/versioning from queries.
- Cache precomputed **materialized summaries**.
- Skip caching arbitrary deep pages or low-reuse free-text searches.
- Cap max entry bytes and memory weights.
- Cache empty results with short TTLs **only when origin confirms empty**, never caching timeouts as empty.
- Pick query generations, TTLs, and invalidation matching membership volatility.
- Keep mandatory authorization and side effects outside `@Cacheable` bodies.
- Retain optimized query paths as healthy fallbacks.
- Never chase 100% cache hit rates; target lower **controlled total cost**.

### 26.1. Option selection table

| Workload characteristic | Try first | When to layer caching |
| --- | --- | --- |
| 150 ms query from Seq Scan, low hits | Index / query rewrite | Cache only if a hot subset emerges |
| N+1 firing 101 statements/request | Projections / batching | Cache stable read DTOs if reuse is high |
| Slow `OFFSET 1000` pagination | Keyset/cursor + index | Cache top pages if accessed repeatedly |
| 2-second aggregation running every minute | Pre-aggregate / materialized view | Cache report keyed by revision |
| 10 hot keys at 50,000 read QPS | Ensure clean origin indexes | L1/L2 caching + invalidation |
| Arbitrary one-off full-text searches | Tune search index / queries | Admission-cached top popular queries |
| Permission-sensitive lists | Security scoping + direct authoritative reads | Private scoped cache only with safe protocol |
| Expensive external origin API beyond our control | Cut calls, bulk fetch, reuse | Cache with explicit TTL/freshness/SLA |

## 27. Regression Test Suite Before Choosing a Solution

### 27.1. Query/index correctness

- Equivalent filters yield identical logical results between old and optimized queries.
- `ORDER BY` uses a deterministic tie-breaker.
- Multi-tenant isolation remains intact.
- Pagination neither duplicates nor skips rows beyond contract.
- `COUNT`/facets match page contents in the same snapshot where required.
- Boundary predicates: min/max prices, nulls, timezones, Unicode/collations.
- Parameterized/generic plans in app execution still leverage partial indexes as verified.
- DDL migrations preserve constraints and semantics.

### 27.2. Performance regressions

- Measure p50/p95/p99 for both hot and long-tail queries.
- Buffer hits/reads and sort spills drop as expected.
- DB CPU, IOPS, WAL, and write p95 stay within budget.
- Plans do not degrade significantly for giant tenants.
- Connection pool waits drop after N+1/batching fixes.
- Index builds cause zero production instability.
- Result bytes and DTO serialization overhead checked.

### 27.3. If caching is used

- Canonical keys cover tenant/scope/filter/sort/page accurately.
- Cache HITs never skip authorization, quotas, or audits.
- Inserts/updates/deletes invalidate query membership, ordering, and counts.
- Stale loader v41 never overwrites v42 when invariants forbid it.
- Origin index revisions/generations never regress.
- Caffeine L1 on Pod B never stays stale past SLA after Pod A updates.
- Redis timeouts never count as MISSes or turn into empty results.
- L2→L1 TTL promotion uses remaining freshness.
- Cold caches and stampedes cap origin QPS.
- Payload/serializer/`schemaVersion` migrations support clean rollbacks.
- Hit/miss tests invoke Spring proxy beans, never `new Service(...)`.

### 27.4. Minimal Spring AOP test

When invoking a Spring `@Cacheable` method through its proxy:

```text
first read   -> repository called once
second read  -> repository not called again on cache HIT
invalidate   -> next read invokes repository
```

Internal `this.read(...)` calls inside the same bean bypass proxies in standard mode; write integration tests pulling beans from `ApplicationContext`.

## 28. Case Study Exercise: Index, Cache, or Both?

A multi-tenant search endpoint runs on PostgreSQL and 6 Spring Boot pods, each with Caffeine plus shared Redis.

Observed over 15 minutes:

```text
Query requests:  120,000
Canonical keys:  108,000
One-off keys:    101,000
Response p95:    350 ms
DB query p95:    290 ms
DB connection wait p95: 18 ms
Avg query result: 20 rows
Queries typically filter tenant, category, price, sort, and page
```

Representative SQL:

```sql
SELECT id, name, price_minor
FROM products
WHERE tenant_id = 42 AND category_id = 9
  AND price_minor >= 500000
ORDER BY price_minor ASC, id ASC
LIMIT 20 OFFSET 2000;
```

The team proposes caching full responses keyed by raw URL in Redis with a 10-minute TTL. Product prices update multiple times per hour. The database currently lacks a matching index on tenant/category/price.

### 28.1. Questions

1. Which numbers indicate full query-result caching risks low HIT rates?
2. Why does keying by **raw URL** worsen fragmentation and key correctness?
3. If fixing indexes drops query p95 to 20 ms, how does that affect cold requests?
4. If caching hits 95% on a hot subset while global hits sit at 10%, how should metrics be segmented?
5. Propose a sensible composite index for the query above and explain column order.
6. Why does `OFFSET 2000` remain costly even with an index, and what alternative exists?
7. Why does `price_minor >= 500000` without an upper price bound require evaluating selectivity?
8. Why can a query returning only 20 rows still scan huge numbers of rows?
9. What should you inspect using `EXPLAIN (ANALYZE, BUFFERS)`?
10. When the planner picks `Seq Scan`, is it always wrong?
11. If an index `INCLUDE`s `name`, are index-only scans guaranteed every time?
12. What write/storage costs does adding an index introduce?
13. Why does `CREATE INDEX CONCURRENTLY` require checking transaction/migration tooling?
14. A price update moves SKU-123 out of the filter and alters ranking; does an ID-only query cache fix itself?
15. If cold starts across 6 pods miss Redis simultaneously, what shields PostgreSQL?
16. Does `@Cacheable(sync=true)` coalesce across the whole cluster?
17. If `@Cacheable` wraps permission checks inside the method, what risk occurs on HIT?
18. When should you cache predefined top-N queries even though arbitrary search isn't worth caching?
19. Compute `T_cache` for `h=0.40`, `tH=2 ms`, `tM=100 ms`.
20. If the optimized query takes 12 ms, what minimum hit rate must cache-only reach to win on mean latency under those same parameters?
21. Design a four-configuration A/B test matrix to measure in practice.
22. List six DB metrics and six cache/application metrics to monitor.
23. Propose rollout/rollback plans for the new index and selective caching.
24. Conclude which direction to implement first, and under what conditions to revisit the decision.

### 28.2. Reference Answers

1. 108,000 keys out of 120,000 requests with 101,000 one-offs; most keys never repeat within TTL.
2. Parameter order/defaults/encoding vary despite identical semantics; omitting tenant/visibility/canonical filters causes wrong-data leaks.
3. Cold queries run much faster too, cutting MISS cost and stampede risk.
4. Break out hits/misses by query class and top keys alongside global volume-weighted ratios.
5. Test `(tenant_id, category_id, price_minor, id)` matching equality + range/sort; verify actual plans against data.
6. `OFFSET` still walks/skips prior rows; try keyset `(price_minor,id) > (lastPrice,lastId)` with matching sort/tie-breaker.
7. If the range matches most rows, index access may lose to sequential scans; check real distributions.
8. Without a matching index, the DB filters/sorts massive row sets before applying `LIMIT`.
9. Actual vs. estimated rows, loops, Seq/Index Scans, Index Cond/Filter, buffer hits/reads, sort/memory, and execution time.
10. No. On small tables or low-selectivity queries, sequential scans can be optimal.
11. No. Visibility maps/heap fetches, requested columns, and planner costs still decide.
12. Disk space, WAL, write CPU/I/O, bloat/vacuum, replication lag, and maintenance.
13. PostgreSQL forbids running it inside normal transaction blocks, and index builds also carry I/O impact.
14. No. Fresh entities never repair query membership, ordering, counts, or pages.
15. Optimized queries, local/distributed single-flight where appropriate, global concurrency/rate limiters, and backpressure.
16. No. It mainly coalesces same-key loaders inside one cache instance/JVM when supported.
17. Cache hits skip permission checks; authorize outside the cached method and scope keys fully.
18. When reuse is high, key counts are low, results stay valid within freshness SLAs, and invalidation is manageable.
19. `T_cache = 0.4×2 + 0.6×100 = 60.8 ms`.
20. `h > (100 - 12)/(100 - 2) ≈ 89.8%` (ignoring costs outside the simple model).
21. Baseline; optimized query/index only; cache-only; combined.
22. DB: query p95/p99, CPU, shared reads, IOPS, WAL/write p95, connection waits, locks. Cache/app: hits/misses, distinct keys, origin QPS, API p95/p99, memory/GC, Redis latency/errors, staleness, invalidation lag.
23. Test on representative data, build indexes via controlled migrations, canary/compare, watch write regressions; gate selective caches behind feature flags with independent rollback without touching origin data.
24. Start with index/query rewrites + pagination/projections because reuse is low and origin scans/sorts are expensive; add selective caching only for hot subsets after measuring gains and correctness.

## Key Takeaways

**Query/index optimization and adding caches solve two different problems:** query optimization cuts **the cost of every origin read**, whereas caching cuts **the frequency of origin reads** when keys repeat. Start with tracing and `EXPLAIN (ANALYZE, BUFFERS)` to spot scans, sorts, I/O, N+1s, connection waits, and deep pagination; add indexes only when query shapes and data distributions genuinely benefit, because indexes carry storage, write, and WAL costs too. For **high-cardinality keys, one-off traffic, rapidly changing data, or complex invalidation**, a clean SQL plan usually beats caching entire search results. Conversely, for **hot keys, already-tuned origins under heavy QPS, expensive aggregations, and manageable freshness**, Caffeine L1/Redis L2/Spring Cache deliver huge gains. **Never mask a bad MISS path with a flattering hit rate**: during cold starts, Redis outages, or invalidation fan-outs, the database still bears the load. Compare baseline, optimized-only, cache-only, and combined setups on identical workloads while monitoring **origin QPS, p95/p99, write costs, RAM/GC, staleness, and security**. The right choice is the one lowering **total cost and latency within correctness bounds**—not the one with the most cache layers.
