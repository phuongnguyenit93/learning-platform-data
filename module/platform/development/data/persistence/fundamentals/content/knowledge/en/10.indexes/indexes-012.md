# Identifying Redundant Indexes and Maintenance Costs

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **duplicate indexes**, **overlapping indexes**, and **low-usage indexes**, and understand why these three concepts are not synonymous.
- Explain the cost of indexes on `INSERT`, `UPDATE`, `DELETE`, storage space, buffer cache, WAL, and database maintenance operations.
- Inspect index definitions, data constraints, usage statistics, and execution plans to identify **candidates** for review.
- Establish a safe process for verifying and removing indexes, complete with before–after measurements and a rollback plan.
- Connect index design with queries, transactions, and schema evolution in Java applications.

## 1. Why Shouldn't You Create as Many Indexes as Possible?

An index is a data structure that helps the DBMS find rows, filter, join tables, or retrieve data in order without necessarily scanning the whole table. A B-tree index often benefits key-selective queries and some queries with `ORDER BY`. However, an index is **a separate physical structure** that must be stored and maintained alongside the base data.

Suppose a Java service writes orders at high frequency. Whenever a new order is inserted, the database must store the new row and update relevant indexes. If two indexes serve the same group of queries, keeping both can make writes costlier while adding very little read improvement. The problem to solve is **keeping the smallest set of indexes that still satisfies the system's query requirements and data constraints**.

Within `DATA_PERSISTENCE_FUNDAMENTALS`, this is a decision at the persistence boundary: the Java data model and queries define read needs; index structures, transactions, concurrency control, and schema evolution strategy determine correctness and operational cost. This article uses **PostgreSQL with B-trees** as the concrete reference; syntax, statistics, and optimizer strategies may differ in MySQL, SQL Server, Oracle, or other index types.

### Three Easily Confused Concepts

| Concept | Signs | Initial assessment |
| --- | --- | --- |
| **Duplicate** | Two indexes on the same table with identical keys/key order, index type, expressions, filter predicates, and semantically relevant properties | Strong removal candidate after checking constraints and usage |
| **Overlapping** | One index shares a leading key prefix with another, e.g., `(tenant_id)` and `(tenant_id, created_at)` | Compare read benefit, size, sorting, and write cost; cannot immediately conclude redundancy |
| **Low-usage** | Statistics record few index scans over an observation window | Verify observation duration, seasonal queries, write paths, and constraints; low usage does not mean useless |

Two indexes with identical columns may still serve different requirements if they differ in **uniqueness (`UNIQUE`)**, partial index `WHERE` predicates, collations, operator classes, expressions, sort directions, `NULLS FIRST/LAST`, or `INCLUDE` columns. Never classify solely by index name or column-name strings.

## 2. Running Example: Multi-Tenant Order Queries

Suppose an application stores orders by `tenant_id`. A common API shows the 50 most recent orders for a tenant; the system also runs order statistics and status-update jobs.

```sql
-- PostgreSQL example; practice only on a test database.
CREATE TABLE purchase_order (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    order_code   TEXT NOT NULL UNIQUE,
    status       TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_amount NUMERIC(16, 2) NOT NULL
);

CREATE INDEX idx_po_tenant
    ON purchase_order (tenant_id);

CREATE INDEX idx_po_tenant_created
    ON purchase_order (tenant_id, created_at DESC);

CREATE INDEX idx_po_status
    ON purchase_order (status);

-- Suppose another migration added this index:
CREATE INDEX idx_po_tenant_copy
    ON purchase_order (tenant_id);
```

The schema above already has indexes created by PostgreSQL to enforce `PRIMARY KEY (id)` and `UNIQUE (order_code)`. Hence, beyond the four explicitly declared indexes, **constraints also consume storage and index-maintenance overhead**. Never treat uniqueness-enforcing indexes as arbitrary indexes that can be dropped.

Consider two queries:

```sql
-- Q1: newest orders per tenant
SELECT id, order_code, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 50;

-- Q2: total order count for a tenant
SELECT COUNT(*)
FROM purchase_order
WHERE tenant_id = 42;
```

- `idx_po_tenant_created` fits Q1 because the leading key filters `tenant_id` and the trailing key supports `created_at DESC` ordering. Results may still require reading the table to fetch columns absent from the index.
- `idx_po_tenant` and `idx_po_tenant_copy` are identical in purpose and definition in this example. One of the two is a **duplicate candidate**, though metadata and impact must still be checked before dropping it.
- `idx_po_tenant` is a prefix of `idx_po_tenant_created`. PostgreSQL can use the composite index to filter solely by `tenant_id`, yet the smaller single-column index can be more efficient for Q2 or queries scanning many `tenant_id` keys.
- `idx_po_status` does not overlap the other indexes. If `status` has only a few values and most rows share the same status, queries filtering solely by `status` may gain little benefit. That is a question of **utility and selectivity**, not duplication.

### Leftmost Prefix Rule of Multi-Column B-trees

With `(tenant_id, created_at DESC)`, an equality predicate on `tenant_id` generally enables leveraging both filtering and `created_at` order. A query filtering solely on `created_at` does not automatically receive the same benefit because `created_at` is not the leading column. Some versions or optimizer strategies may use special scans or full index scans, which must be verified in the concrete execution plan.

Do not deduce index substitutability solely from the prefix rule. Also examine `ORDER BY`, comparison operators, returned columns, data distribution, index-only scans, index size, and actual queries. In particular, PostgreSQL's index-only scan also depends on the **visibility map**; an index containing all required columns does not guarantee avoiding heap reads on every run.

## 3. Where Do Index Maintenance Costs Arise?

An index can shorten read times while introducing these costs:

| Activity | Additional cost that may occur | Illustrative scenario |
| --- | --- | --- |
| `INSERT` | Add entry to each relevant index; modify index pages, generate WAL, I/O, and buffer cache pressure | Continuous order-creation stream must maintain duplicate indexes too |
| `UPDATE` | If indexed keys/columns change, index entries may need updating; increases write volume and page-split risk | Changing `status` from `PENDING` to `PAID` when an index exists on `status` |
| `DELETE` | Creates dead tuples under MVCC, increasing subsequent vacuum/cleanup work; cost depends on DBMS mechanics | Job deleting expired data increases `VACUUM` workload |
| Storage and cache | Index occupies dedicated space and competes for buffer cache with table data and other indexes | A rarely used yet huge index can evict hot data from cache |
| Operations | Consumes build, rebuild, backup/restore, and statistics-analysis time; can impact replication and migration duration | Adding a large index right before an application release |

In PostgreSQL, the **WAL (write-ahead log)** records changes needed for recovery and replication. Operations generating extra index writes can raise WAL volume, disk usage, and replica lag. B-tree indexes can also experience page splits or size bloat depending on data characteristics and write load.

A subtle point: PostgreSQL supports **HOT updates (heap-only tuples)** in certain cases when an update changes no values referenced by any index and sufficient free space exists on the data page. HOT avoids updating indexes for that modification. Adding an index on a frequently updated column such as `status` can disqualify updates that previously qualified for HOT. Therefore, the impact of a new index depends on **which columns actually change**, not merely the total count of indexes.

There is no fixed formula like "every index slows `INSERT` by 10%." Cost varies with table size, key distribution, memory, concurrency, index type, write volume, and storage characteristics. Accurate estimation requires measuring under a representative workload.

## 4. Identifying Candidates From Definitions and Constraints

### Step 1: List All Indexes on the Table

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'purchase_order'
ORDER BY indexname;
```

`indexdef` reveals the index method, columns or expressions, `UNIQUE`, partial index predicates, and included columns. From the output, list pairs with identical keys or pairs where one index is a prefix of another. In multi-schema systems, always filter by the exact schema to avoid comparing tables of the same name.

### Step 2: Check Constraints Before Evaluating Removal

```sql
SELECT conname, contype, pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'public.purchase_order'::regclass
ORDER BY conname;
```

In PostgreSQL, `contype = 'p'` is a primary key, `u` is a unique constraint, and `f` is a foreign key. Primary keys and unique constraints are backed by corresponding indexes and carry **data integrity** semantics; a non-unique index on the same columns cannot replace a unique constraint. Likewise, `UNIQUE (a, b)` does not replace `UNIQUE (a)` because the two constraints forbid different sets of data.

For foreign keys, PostgreSQL already has an index on the referenced key via `PRIMARY KEY`/`UNIQUE`, yet **does not automatically create an index on the referencing columns**. An index rarely used by application `SELECT` queries may still accelerate parent-table `DELETE`/`UPDATE` operations and foreign-key checks. Check this impact before judging an index useless.

### Step 3: Categorize Candidates

1. **Nearly exact duplicates:** same keys, same essential properties, and not enforcing different constraints. E.g., `idx_po_tenant` vs. `idx_po_tenant_copy`.
2. **Prefixes/overlaps:** `(tenant_id)` and `(tenant_id, created_at DESC)`; consider consolidating only if the composite index still serves all related queries acceptably.
3. **Low-value in workload:** indexes on low-selectivity columns or rarely queried patterns; must be backed by statistics and an adequate observation window.

Differences commonly overlooked when comparing indexes: an index on `lower(email)` differs from `email`; a partial index `WHERE status = 'PENDING'` differs from a full-table index; `(tenant_id, created_at)` differs from `(created_at, tenant_id)`; `INCLUDE` columns can enable reading sufficient data from the index while enlarging the index and raising maintenance overhead.

## 5. Measuring Usage Instead of Guessing

### Index Access Statistics

```sql
SELECT
    s.relname AS table_name,
    s.indexrelname AS index_name,
    s.idx_scan,
    s.idx_tup_read,
    s.idx_tup_fetch,
    pg_size_pretty(pg_relation_size(s.indexrelid)) AS index_size
FROM pg_stat_user_indexes AS s
WHERE s.schemaname = 'public'
  AND s.relname = 'purchase_order'
ORDER BY pg_relation_size(s.indexrelid) DESC;
```

`idx_scan` reflects recorded index scans, `idx_tup_read` is the number of index entries returned, and `idx_tup_fetch` relates to heap tuples fetched via index scans; these metrics **are not** business query counts, nor do they directly measure index update counts. An index with `idx_scan = 0` is only an **investigation candidate**, not sufficient proof to drop it.

You must know since when statistics were collected, whether they were reset, whether the application has run across full day–week–month cycles, whether month-end batch jobs exist, and whether queries run on read replicas. Statistics on one instance do not automatically represent all read-serving nodes. Database-level statistics reset timing can be checked via:

```sql
SELECT datname, stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

Never reset counters in production merely as an exercise; record two timestamps and compare within a known observation window.

### Inspecting Execution Plans of Important Queries

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_code, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 50;
```

When reading the output, watch for `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, `Seq Scan`, `Sort` operations, actual row counts, execution time, and buffer hits/reads. Cross-check high-traffic queries against real data distributions; the same SQL can yield different plans for a small tenant versus a high-volume tenant.

`EXPLAIN ANALYZE` **actually runs the statement**. Test `SELECT` queries on representative data while accounting for load impact; do not run it carelessly on `UPDATE`, `DELETE`, or data-modifying statements. Per-query statistics from `pg_stat_statements` (if enabled), logs, and Java tracing are also useful for spotting genuinely hot SQL.

### Metrics to Place Side by Side

| Group | Example metrics | Purpose |
| --- | --- | --- |
| Reads | p50/p95/p99 latency per endpoint, rows read, buffers, sort counts | Ensure dropping an index does not break critical query paths |
| Writes | `INSERT`/`UPDATE`/`DELETE` throughput, commit time, lock waits | Quantify benefits and transaction impact |
| Resources | Table/index size, WAL volume, I/O, cache hit ratio, CPU, replica lag | Spot operational costs and cascading effects |
| Maintenance | Vacuum duration, dead tuples, migration time, bloat trends | Verify long-term system health |

With a small dataset fitting entirely in cache, a few-second benchmark easily misleads. Use near-realistic data and read/write ratios, include warm-up, run repeated trials, and document measurement conditions.

## 6. When Should a "Seemingly Redundant" Index Be Kept?

**Case A — Small index for counting queries.** `idx_po_tenant_created` already starts with `tenant_id`, yet `idx_po_tenant` may span fewer pages and help Q2 run faster. If Q2 is called very frequently, keeping the small index may be justified.

**Case B — Data integrity constraints.** The index created by `UNIQUE (order_code)` must remain to prevent two orders from sharing the same code. Rare lookups by order code do not make this constraint redundant.

**Case C — Rare but critical queries.** Month-end closing reports, operational recovery, or reconciliation checks may run once a month yet face strict time budgets. Low `idx_scan` over one week is insufficient reason to drop it.

**Case D — Foreign keys and lock contention.** A child-table index can speed up referential checks during parent-table deletes/updates, shortening lock hold times and reducing impact on concurrent transactions.

**Case E — Distinct query mechanisms.** A full-table index, partial index, expression index, index with `INCLUDE` columns, or index with a different sort order may serve distinct read paths despite sharing some columns.

If most queries target pending orders, a partial index may be worth testing:

```sql
CREATE INDEX idx_po_pending_by_tenant_created
    ON purchase_order (tenant_id, created_at DESC)
    WHERE status = 'PENDING';
```

This index is smaller than a full-table index **if** `PENDING` makes up a small fraction, yet still requires maintenance whenever a row enters or leaves the `PENDING` set. PostgreSQL uses a partial index only when the optimizer can deduce the index's `WHERE` predicate from the query predicate; with a parameterized prepared statement `status = ?`, a generic plan cannot necessarily prove that. Always confirm with `EXPLAIN` using the exact query form emitted by the Java application.

## 7. Safe Decision and Rollout Process

```mermaid
flowchart TD
    A[Inventory indexes and constraints] --> B[Group duplicates, overlaps, low-usage]
    B --> C[Collect workload and full-cycle statistics]
    C --> D[Measure queries and transactions on representative environment]
    D --> E{Evidence that index is unnecessary?}
    E -- No --> F[Keep and continue monitoring]
    E -- Yes --> G[Test removal and re-benchmark]
    G --> H{Reads, writes, and constraints all pass?}
    H -- No --> I[Restore index and analyze cause]
    H -- Yes --> J[Deploy monitored migration]
    J --> K[Compare post-deployment metrics]
```

1. **Inventory:** determine index definitions, links to `PRIMARY KEY`/`UNIQUE`/`FOREIGN KEY`, expressions, partial predicates, and dependent queries.
2. **Capture baseline:** record execution plans, latencies, read/write throughput, index sizes, and resource usage. Collect across full business cycles.
3. **Pick one small change:** prioritize genuine duplicate pairs such as `idx_po_tenant`/`idx_po_tenant_copy`; for prefixes or low-usage indexes, require stricter evidence.
4. **Test on staging:** use representative data, cross-checking API queries, batch jobs, admin tasks, and update flows; verify no constraint loss or unacceptable latency spikes.
5. **Prepare migration and rollback:** write the drop migration, document the exact recreate statement, space requirements, and execution window.
6. **Roll out incrementally:** avoid dropping multiple indexes at once; monitor query plans, p95/p99, WAL, lock waits, and replica lag after the change. If quality degrades, restore the index using the verified procedure.

Example PostgreSQL syntax for **a non-constraint regular index** confirmed to be redundant:

```sql
-- Run outside a transaction block; test impact on staging first.
DROP INDEX CONCURRENTLY IF EXISTS public.idx_po_tenant_copy;

-- Recreation plan if needed:
CREATE INDEX CONCURRENTLY idx_po_tenant_copy
    ON public.purchase_order (tenant_id);
```

`CONCURRENTLY` reduces access blocking during index operations, yet can run longer, consume notable resources, and cannot run inside a normal transaction block. `DROP INDEX CONCURRENTLY` cannot drop an index backing a constraint. With Flyway, configure the migration appropriately so it does not wrap this operation in a transaction; also plan retry/status checks if a concurrent operation is interrupted. Never apply the snippet above verbatim to primary-key or `UNIQUE` constraint indexes.

## 8. Connecting to Java Applications and Schema Evolution

Example repository in Spring Data JPA:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findTop50ByTenantIdOrderByCreatedAtDesc(Long tenantId);
}
```

Method names express business intent, yet **actual SQL** generated by the ORM—along with injected predicates, joins, pagination, and bound parameters—is what the optimizer receives. Therefore, before dropping an index, inspect SQL via logs/tracing as well as native/JDBC queries, scheduled reports, and background jobs alongside repository methods.

In Java systems using Flyway or Liquibase, treat schema migrations as the authoritative source for index changes in live environments. Prevent situations where a migration drops an index only for the ORM's auto-DDL mechanism to recreate it on the next startup. Use a schema validation mode aligned with deployment strategy (such as Hibernate `validate`) and apply schema changes through controlled migrations.

A redundant index can slow `INSERT`/`UPDATE` and lengthen transactions; longer transactions hold locks longer, increasing contention waits and surfacing timeout failures at the Java layer. Yet dropping an index can also slow down a `SELECT` inside the same transaction. Evaluation must cover **the entire transaction path**, not merely an isolated `SELECT` runtime. Setting timeouts, managing connection pools, and handling connection failures properly remain responsibilities of the persistence layer even after indexes are tuned.

## 9. Scenario Exercise

A system has the following three indexes with no special constraints attached to them:

```sql
CREATE INDEX idx_a ON purchase_order (tenant_id);
CREATE INDEX idx_b ON purchase_order (tenant_id, created_at DESC);
CREATE INDEX idx_c ON purchase_order (tenant_id);
```

Statistics over 24 hours show `idx_a` scanned 20 times, `idx_b` scanned 12,000 times, and `idx_c` scanned 0 times. APIs primarily run Q1; a report counting total orders per tenant runs at month-end.

**Questions**

1. Which index is the strongest duplicate candidate, and what must be verified before dropping it?
2. Can both `idx_a` and `idx_c` be dropped simply because `idx_b` exists?
3. Why is a 24-hour observation window insufficient to decide on dropping the single-column index?
4. When an index is dropped, which metrics prove the decision was beneficial?

**Answer Hints**

1. `idx_a` and `idx_c` have identical definitions, so one of them is a removal candidate. Verify full metadata, constraints, SQL usage, statistics, and deployment plans first; `idx_c` having fewer scans is not the sole reason.
2. Not yet decidable: `idx_b` can serve `tenant_id` predicates, yet a smaller single-column index can sometimes be better for `COUNT(*)` or workloads scanning many tenant values. Benchmark first.
3. The month-end report did not appear in the 24-hour measurement window, risking missing an important query.
4. Compare read latency for Q1/reports, write throughput and latency, index size, WAL/I/O, lock waits, p95/p99, and execution plans under representative load.

## 10. Checklist Before Concluding an Index Is Redundant

- [ ] Verified **same table, same index method, and all index attributes** rather than comparing only column names.
- [ ] Excluded indexes protecting primary keys, unique constraints, or needed for efficient foreign-key handling.
- [ ] Checked Java/JDBC/ORM queries, background jobs, reports, and periodic workloads.
- [ ] Compared execution plans and latencies on representative data; did not conclude from `idx_scan = 0` alone.
- [ ] Quantified impact on write operations, resources, maintenance, and transactions.
- [ ] Prepared migration, index-recreation plan, observability, and rollback thresholds.

**Key takeaway:** A good index is one whose **read benefit or constraint enforcement outweighs its maintenance cost** in the real workload. Duplicate indexes are strong signals for investigation; overlapping or low-usage indexes demand measurement before deciding.
