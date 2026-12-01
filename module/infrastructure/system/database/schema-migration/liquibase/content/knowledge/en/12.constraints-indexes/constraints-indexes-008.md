# Composite Indexes, Column Order, and DBMS Differences

## 1. Objective: Design Indexes Around Real Queries, Not Just Column Names

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; while practicing migration verification, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. In the **Constraints and Indexes** chapter, an essential skill is designing **composite indexes** (*multicolumn indexes*): a single index using multiple columns as lookup keys, such as `(tenant_id, processing_state, created_at)`.

Creating a composite index is not merely picking three common columns and putting them in a list. **The column order in an index key determines filtering power, sorting capability, result limiting, and execution cost.** At the same time, PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle have significant differences in index types, how second/third columns are utilized, included columns, filtered/partial indexes, NULL handling, online DDL, and query optimizer behavior.

After this lesson, you should be able to:

1. Explain how composite B-tree indexes sort keys and why column order matters.
2. Choose column order based on equality predicates, range predicates, `ORDER BY`, `LIMIT`, and query patterns rather than single-column *selectivity* alone.
3. Distinguish composite indexes from multiple single-column indexes, *covering* indexes, and multi-column `UNIQUE` constraints.
4. Identify DBMS-specific differences before porting SQL/index definitions across environments.
5. Write Liquibase changesets to create/drop indexes, verify generated SQL, evaluate query plans, and assess rollbacks alongside operational impact.

## 2. The Composite B-Tree Model: Lexicographical Ordering of Keys

Suppose we have a `purchase_order` table:

```sql
CREATE TABLE purchase_order (
    id               BIGINT PRIMARY KEY,
    tenant_id        BIGINT NOT NULL,
    processing_state VARCHAR(24) NOT NULL,
    customer_id      BIGINT NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    total_amount     DECIMAL(18, 2) NOT NULL
);
```

A common query:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 42
  AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;
```

With a composite B-tree index `(tenant_id, processing_state, created_at DESC)`, you can picture keys sorted in order:

1. First by `tenant_id`.
2. Within each tenant group, next by `processing_state`.
3. Within each tenant + state group, next by `created_at`, descending as declared.

Conceptual diagram:

```text
tenant_id  processing_state  created_at
42         COMPLETED         2026-11-18 08:00
42         PENDING           2026-11-19 17:00  <-- start of target range to read
42         PENDING           2026-11-19 15:00
42         PENDING           2026-11-19 14:00
42         PENDING           2026-11-18 10:00
43         PENDING           2026-11-19 16:00
```

This only illustrates logical ordering; actual page layout and DBMS key encoding are more intricate. The optimizer can quickly seek the contiguous key slice matching tenant + state, scan in timestamp order, and stop early once 50 rows are found. Thus, a single index can satisfy both **filtering** and **sorting**. Whether the optimizer actually picks it depends on statistics, row counts, selected columns, and estimated cost.

### 2.1. The Leftmost Prefix Principle

For a typical B-tree index `(a, b, c)`:

| Query Predicate | Prefix Suitability |
|---|---|
| `a = ?` | Usually seeks efficiently on the leading column |
| `a = ? AND b = ?` | Usually seeks efficiently on the first two columns |
| `a = ? AND b = ? AND c = ?` | Can leverage all three key columns |
| `b = ?`, without predicate on `a` | Usually lacks a contiguous prefix range for a simple seek |
| `a = ? AND c = ?`, skipping `b` | Can narrow by `a`; `c` may filter within the scan, but does not automatically narrow the seek range like having `b` |
| `a > ? AND b = ?` | A range predicate on `a` usually limits using subsequent key columns to narrow the seek range |

This is a **mental model**, not an absolute law for every optimizer. For instance, certain PostgreSQL versions/execution paths have *skip scan* capabilities; MySQL can use *index skip scan* when eligible; a DBMS may also choose a full index scan or combine multiple indexes. Missing the leftmost column **does not mean the DBMS can never touch that index**, but it generally diminishes the efficiency of contiguous-range seeking.

### 2.2. Index `(a, b)` Is Not Equivalent to `(b, a)`

These two indexes contain the same pair of columns yet are not interchangeable:

```sql
-- Two DIFFERENT designs in lookup order
CREATE INDEX idx_order_tenant_state
    ON purchase_order (tenant_id, processing_state);

CREATE INDEX idx_order_state_tenant
    ON purchase_order (processing_state, tenant_id);
```

If most queries always specify `tenant_id = ?`, the tenant-first design gains prefix coverage for queries filtering solely by tenant. If queries filter only on `processing_state = ?`, the state-first index has the matching prefix. For queries with **both equality predicates**, the optimizer can typically utilize both keys regardless of order; in that case, differences emerge in secondary queries, statistics, size, sort order, and trailing columns.

**Conclusion:** decide column order based on the **entire query workload to serve**, not a single example SQL statement.

## 3. Choosing Column Order: Equality, Range, and Sorting

### 3.1. Equality-Compared Columns

Predicates such as `tenant_id = 42` or `processing_state = 'PENDING'` generally belong at the front of the index. When multiple columns use equality predicates, treat them as a required prefix group. Ordering **among** equality columns cannot be decided purely by a rule like "the column with the most distinct values always goes first."

Example:

```sql
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42
  AND processing_state = 'PENDING';
```

Both `(tenant_id, processing_state)` and `(processing_state, tenant_id)` can support both equality predicates. Yet if a multi-tenant system requires every API to filter by tenant and has many screens **omitting state**, `tenant_id` should be favored as the leading prefix. If the system frequently aggregates by `processing_state` across all tenants, measure that demand or consider a separate index structure.

### 3.2. Range Predicates and Placement of Trailing Columns

Consider the query:

```sql
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42
  AND created_at >= '2026-11-01'
  AND created_at <  '2026-12-01'
  AND processing_state = 'PENDING';
```

Two candidates:

```text
I1 = (tenant_id, processing_state, created_at)
I2 = (tenant_id, created_at, processing_state)
```

With `I1`, the two equality predicates on `tenant_id` and `processing_state` pinpoint a contiguous key slice; `created_at` then bounds the range within that group. With `I2`, `tenant_id` narrows the group first, `created_at` bounds the range; `processing_state` sitting after the range key may still be evaluated at the index layer or as a filter, but typically does not form as tight a contiguous scan range as `I1` for this exact query.

Conversely, for a query **without state**:

```sql
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42
  AND created_at >= '2026-11-01'
  AND created_at <  '2026-12-01';
```

`I2` typically provides the better prefix. Therefore, in real decisions, weigh the **frequency and criticality of each query**. There is no single optimal column order for every SQL query touching the same three columns.

### 3.3. `ORDER BY` and `LIMIT`: Optimizing Both Filtering and Result Order

An important example in transactional systems:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 42
  AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;
```

An index `(tenant_id, processing_state, created_at DESC)` satisfies equality on the first two columns and lets the engine scan results already in the required order. Compared to using an index on `(tenant_id, processing_state)` alone and sorting every matching row, this can yield a massive performance difference when each tenant has many orders.

However, if the query also requires `ORDER BY created_at DESC, id DESC` for deterministic pagination, appending `id` to the index key can help:

```text
(tenant_id, processing_state, created_at DESC, id DESC)
```

Reason: if multiple rows share the same `created_at`, sorting only by timestamp does not guarantee a deterministic total order. Adding the unique `id` key establishes a clear tie-breaker, useful for *keyset pagination*. Verify whether `id` is already included in secondary index keys by your DBMS and whether the optimizer can exploit the desired sort direction; never assume an implicitly stored PK column automatically supports every `ORDER BY` variant.

### 3.4. Ascending/Descending Directions and Mixed-Direction Sorts

`ASC` and `DESC` affect key ordering in certain index types. Many DBMSs can scan a B-tree in both directions. Thus, an index with `(created_at ASC)` can sometimes still serve `ORDER BY created_at DESC` via a backward scan.

With **multiple columns having mixed directions**, things get trickier:

```sql
ORDER BY created_at DESC, id ASC
```

An index keyed as `(created_at DESC, id ASC)` can outperform one with matching directions for both columns, provided filter predicates and prefixes align. Scanning `(created_at ASC, id ASC)` backward produces `DESC, DESC` order—not `DESC, ASC`. Support for descending keys and mixed-sort optimization varies by DBMS/version; never rely purely on DDL syntax—always inspect execution plans.

### 3.5. `GROUP BY`, `JOIN`, and Dynamic Filter Patterns

Composite indexes can also help aggregation or join queries when key ordering aligns:

```sql
SELECT tenant_id, processing_state, COUNT(*)
FROM purchase_order
WHERE tenant_id = 42
GROUP BY tenant_id, processing_state;
```

When grouping by prefix columns, the DBMS can leverage index order to avoid some sorting cost; this does not guarantee the optimizer will always eliminate `Sort` or `HashAggregate`. In joins, foreign-key lookup columns like `(tenant_id, customer_id)` can also be strong index candidates when the workload searches for a customer's orders within a tenant.

If an API permits arbitrary combinations of optional filters, one wide composite index cannot optimize every combination. Sometimes a few targeted indexes are needed, and sometimes single-column indexes combined via bitmap/index merges suffice. **Never auto-generate an index for every column permutation**: index count explodes quickly, hurting writes, disk space, and maintenance.

## 4. Selectivity, Data Distribution, and the Optimizer

### 4.1. Selectivity Alone Cannot Decide Column Order

*Selectivity* indicates how strongly a predicate narrows the dataset. For example:

- `tenant_id` may have thousands of values with skewed distribution across tenants.
- `processing_state` has only a few values, yet `PENDING` might account for 1% or 80% of rows depending on operational phase.
- `created_at` has high cardinality, yet a one-month range can still return a huge number of rows.

The rule "highest-selectivity column always goes first" is easily misapplied. With equality predicates on multiple columns, column order must also serve queries **missing some predicates**, `ORDER BY` order, range keys, and physical index layout. Moreover, optimizers rely on statistics and estimation models; severe skew across tenants can make a query plan great for small tenants perform poorly on a giant tenant.

### 4.2. When Does the DBMS Ignore an Index?

Even when a matching index exists, the database may choose a table scan if:

1. The query returns a large fraction of rows, making index reads plus table lookups more expensive.
2. Many non-indexed columns must be fetched, increasing lookup cost.
3. Statistics are stale or fail to capture correlations between columns.
4. Functions or transformations on a column prevent standard B-tree seeks.
5. Predicates are too broad, the table is tiny, or data is stored in another layout.

Non-index-friendly predicate on `created_at`:

```sql
WHERE DATE(created_at) = DATE '2026-11-19'
```

Prefer writing a range predicate on the raw column value:

```sql
WHERE created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00'
```

Such rewrites must respect timezones, data types, and business rules. Some DBMSs also support expression/function-based indexes to accelerate the exact function expression; in that case, rewriting the query is not the only option.

### 4.3. Multi-Column Statistics

Two columns can be strongly correlated: a status appears only in certain tenants, or a customer group exists only within a specific time window. If the optimizer estimates selectivity independently, it can mispredict row counts.

PostgreSQL supports extended statistics in appropriate cases; SQL Server has its own statistics and cardinality models; MySQL/Oracle have differing histogram and estimation mechanisms. Adding another index does not necessarily cure bad statistics. When query plans look wrong, inspect **estimated vs. actual row counts**, statistics freshness, bound parameters, and data skew—not just index count.

## 5. Covering Indexes, Included Columns, and Trade-Offs

### 5.1. Covering Is Not a Single Index Type

An index is *covering* for a query when it holds enough data for the DBMS to return results without visiting the base table for every row (subject to storage engine and visibility rules). Example:

```sql
SELECT created_at, total_amount
FROM purchase_order
WHERE tenant_id = 42 AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;
```

If an index has keys `tenant_id, processing_state, created_at` but **lacks** `total_amount`, the DBMS may have to visit the table to fetch the amount. Some engines let you add `total_amount` as an **included/non-key column**: stored in the appropriate index structure without participating in key ordering comparisons. This can reduce table lookups while keeping index search keys narrower than putting every column in the key.

### 5.2. Key Columns vs. Included Columns Differ

| Column Role | Primary Purpose | Determines Key Order? |
|---|---|---|
| Key column | Seeking, bounding scan ranges, sorting, uniqueness | Yes |
| Included/non-key column | Supplies extra payload so queries can be satisfied from the index | Usually no |

Included columns are not always beneficial: the index still grows larger, increases write cost, and can reduce leaf-page density. Adding wide payload columns like long descriptions or JSON can bloat indexes or hit engine limits. Never attach every `SELECT` column to every index just to chase "index-only scans."

### 5.3. Differences in How Indexes "Cover" Queries

- **PostgreSQL:** B-trees support `INCLUDE` in supported versions. An `Index Only Scan` still depends on the heap visibility map; having all columns in the index does not guarantee zero heap fetches.
- **SQL Server:** nonclustered indexes can declare `INCLUDE`; if a column is missing, the plan may show `Key Lookup` or `RID Lookup`. Clustered index key columns may already reside inside nonclustered structures per SQL Server mechanics.
- **MySQL/InnoDB:** lacks SQL Server–style `INCLUDE` syntax for standard secondary B-tree indexes. An InnoDB secondary index embeds the primary key to locate rows; `EXPLAIN` may show `Using index` for covering queries. This is not equivalent to arbitrary included columns.
- **Oracle:** provides composite B-tree indexes and other index structures/strategies; never copy PostgreSQL/SQL Server `INCLUDE` syntax to Oracle assuming it works. Covering queries can leverage appropriate key columns, though size vs. usability trade-offs still require measurement.

## 6. Composite Indexes for Enforcing Uniqueness

Composite indexes do not serve reads alone. A multi-column unique constraint or unique index can enforce a business rule:

> Within a single tenant, partner-supplied order IDs cannot repeat; across two different tenants, they may match.

```text
UNIQUE(tenant_id, external_order_id)
```

Rows `(42, 'PO-100')` and `(43, 'PO-100')` can coexist, while inserting a second `(42, 'PO-100')` must be rejected once the constraint is active. This is a **data integrity** rule, not just query tuning.

Liquibase example:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-unique-tenant-external-id
      author: database-team
      changes:
        - addUniqueConstraint:
            tableName: purchase_order
            columnNames: tenant_id, external_order_id
            constraintName: uk_order_tenant_external_id
      rollback:
        - dropUniqueConstraint:
            tableName: purchase_order
            constraintName: uk_order_tenant_external_id
```

This snippet assumes `external_order_id` already exists. Before creating the constraint, check for duplicate data:

```sql
SELECT tenant_id, external_order_id, COUNT(*) AS duplicate_count
FROM purchase_order
GROUP BY tenant_id, external_order_id
HAVING COUNT(*) > 1;
```

**NULL note:** how unique constraints handle multiple rows containing `NULL` is not identical across all DBMSs and sometimes has version-specific options. If business rules disallow blank values, evaluate `NOT NULL` separately; never assume `UNIQUE` automatically blocks all `NULL`s.

Regarding uniqueness logic, `(a, b)` and `(b, a)` typically guard the same set of value pairs when columns are non-`NULL`, yet **the underlying index key order** still affects queries. Additionally, the DBMS may create or reuse an index when adding the constraint; avoid accidentally adding a duplicate index on the same keys without inspecting metadata first.

## 7. DBMS Differences: Same Concept, Different Capabilities

The comparisons below focus on standard B-trees and common usage. Verify exact details against your system's **DBMS, version, storage engine, edition, and driver**:

| Aspect | PostgreSQL | MySQL / InnoDB | SQL Server | Oracle Database |
|---|---|---|---|---|
| Composite B-tree index | Yes | Yes | Yes | Yes |
| Ascending/descending key order | Supports `ASC`/`DESC` keys and `NULL` ordering options | True descending indexes in modern MySQL versions; older versions differ | Supports `ASC`/`DESC` | Supports descending indexes / version-dependent variants |
| Non-key covering columns | Supports `INCLUDE` on compatible index types/versions | No `INCLUDE` equivalent on regular secondary indexes; PK is stored in InnoDB secondary indexes | Supports `INCLUDE` on nonclustered indexes | Uses different index designs; do not assume equivalent `INCLUDE` syntax |
| Predicated (filtered) index | Partial indexes using `WHERE` | No direct filtered/partial index `WHERE` equivalent | Filtered indexes using `WHERE` with limitations | Can use function-based indexes / other solutions as needed; PostgreSQL syntax does not apply verbatim |
| Low-disruption index creation | `CREATE INDEX CONCURRENTLY` with specific restrictions | Online DDL / `ALGORITHM` / `LOCK` mechanisms vary by version and operation | `ONLINE` option depends on version/edition/index type | Online index build options depend on version/edition/operation type |
| Plan inspection | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)` | `EXPLAIN`, `EXPLAIN ANALYZE` in supported versions | Estimated/actual execution plans, `STATISTICS IO` | `EXPLAIN PLAN`, `DBMS_XPLAN` |

### 7.1. PostgreSQL: Partial Indexes, INCLUDE, Sort Direction, and CONCURRENTLY

Example optimizing a query listing pending orders per tenant while also fetching `total_amount`:

```sql
CREATE INDEX idx_order_pending_tenant_time
ON purchase_order (tenant_id, created_at DESC, id DESC)
INCLUDE (total_amount)
WHERE processing_state = 'PENDING';
```

This is a **partial index**: only rows matching `processing_state = 'PENDING'` enter the index. It can be much smaller than a full-table index and highly effective for matching queries. However, for queries searching `COMPLETED`, this index cannot help in the same way. The query planner must also prove the query condition implies the partial index predicate; with parameterized SQL—especially generic plans—predicate matching can behave differently when the state value only arrives as a parameter.

**`INCLUDE (total_amount)`** appends payload columns that do not participate in key ordering. `id DESC` provides a deterministic tie-breaker when multiple records share the same timestamp. This is PostgreSQL-specific SQL, **not portable DDL** across all DBMSs.

When building an index on a large table while minimizing write blocking, PostgreSQL provides:

```sql
CREATE INDEX CONCURRENTLY idx_order_tenant_state_time
ON purchase_order (tenant_id, processing_state, created_at DESC);
```

The `CONCURRENTLY` option **cannot run inside a transaction block**, takes longer and uses more resources, and can fail leaving an `INVALID` index behind. When using it via Liquibase, verify changeset marking, `runInTransaction: false`, connection privileges, and invalid-index cleanup before retrying. Avoid bundling multiple high-risk SQL statements into a single non-transactional changeset.

### 7.2. MySQL / InnoDB: Secondary Indexes and Leading-Column Rules

Example:

```sql
CREATE INDEX idx_order_tenant_state_time
ON purchase_order (tenant_id, processing_state, created_at DESC);
```

In MySQL 8.x, descending key order is supported on applicable index types, though older MySQL or MariaDB behavior may differ. When reading plans, inspect `EXPLAIN`/`EXPLAIN ANALYZE` fields including `key`, `key_len`, `rows`, `filtered`, and `Extra` (e.g., `Using filesort`, `Using index`, `Using index condition`). `Using index` typically signals a covering index scan; `Using index condition` (index condition pushdown) is a separate optimization.

InnoDB secondary indexes carry the primary key value to locate rows in the clustered index. This helps queries fetching only the PK and index key columns, but is not equivalent to adding arbitrary `INCLUDE` columns like PostgreSQL or SQL Server.

MySQL also supports **prefix indexes** on leading characters of a string, such as `email(20)`. A *character-length prefix index* is a different concept from the *leftmost prefix of a composite index*. Using prefix indexes requires weighing selectivity and comparison limits; never assume indexing the first 20 characters serves every query identically to indexing the full column.

Operationally, `ALTER TABLE`/online DDL in MySQL has multiple modes and limitations (metadata locks can still occur). Never assume `CREATE INDEX` is lock-free or zero-impact on writes in all scenarios; verify your engine, version, and applicable `ALGORITHM`/`LOCK` options.

### 7.3. SQL Server: Nonclustered Indexes, INCLUDE, and Filtered Indexes

SQL Server example (using schema `dbo`):

```sql
CREATE NONCLUSTERED INDEX ix_order_tenant_state_time
ON dbo.purchase_order (tenant_id, processing_state, created_at DESC)
INCLUDE (total_amount);
```

SQL Server distinguishes clustered from nonclustered indexes; nonclustered indexes can embed the clustered key to locate rows. Columns added via `INCLUDE` do not affect key order yet can avoid `Key Lookup` when the query is covered. Still, included columns increase write overhead and index size.

A **filtered index** is declared with a predicate:

```sql
CREATE NONCLUSTERED INDEX ix_order_pending_by_tenant
ON dbo.purchase_order (tenant_id, created_at DESC)
INCLUDE (total_amount)
WHERE processing_state = 'PENDING';
```

Filtered indexes also have expression restrictions and optimizer predicate-matching limits. Parameterized queries can encounter plan reuse / parameter sniffing issues; inspect actual execution plans. The `ONLINE = ON` option is not automatically available across all editions, versions, index structures, and operations; consult your target SQL Server documentation.

### 7.4. Oracle: Composite Indexes, Function-Based Indexes, and NULL

Oracle supports composite B-tree indexes, yet its optimizer, key storage, statistics, key-length limits, and physical index options differ from PostgreSQL, MySQL, and SQL Server. In standard Oracle B-tree indexes, **rows where all index key columns are NULL are not stored in the index**, a notable difference from many other DBMSs. In multi-column indexes, a row with at least one non-NULL key column can be indexed; evaluate carefully when querying with `IS NULL` predicates.

For queries on expressions like `UPPER(customer_code)`, Oracle offers function-based indexes when definitions and query predicates allow optimizer usage. Do not attempt to copy PostgreSQL `WHERE ...` partial index syntax verbatim into Oracle; other techniques exist, such as function-based expressions for certain row-selection needs.

Online index creation, index compression, and specialized index types can improve operations depending on version, edition, structure, and workload. Therefore, review per actual database engine rather than pushing one generic raw SQL changeset across all four DBMSs.

## 8. Defining Composite Indexes with Liquibase

### 8.1. Declarative `createIndex` Changesets

For a standard B-tree index, use `createIndex` so Liquibase generates appropriate SQL for supported DBMSs:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-index-001-tenant-state-created
      author: database-team
      changes:
        - createIndex:
            indexName: idx_order_tenant_state_time
            tableName: purchase_order
            columns:
              - column:
                  name: tenant_id
              - column:
                  name: processing_state
              - column:
                  name: created_at
                  descending: true
      rollback:
        - dropIndex:
            indexName: idx_order_tenant_state_time
            tableName: purchase_order
```

**The order of `column` items above defines the intended key order.** Verify the `descending` attribute on your exact Liquibase version and DBMS; if a DBMS does not support or interprets it differently, never treat YAML parsing success as proof that generated SQL preserves the exact optimal order.

`createIndex` neither creates tables nor generates data. `purchase_order` and its columns must already exist before building the index. An index built after a column-addition migration should sit in its own changeset with explicit load ordering and suitable preconditions.

### 8.2. Multiple Goals May Need Multiple Indexes, Not One Giant Index

Suppose we have two workloads:

```sql
-- Q1: Pending orders sorted by time for a tenant
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42 AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;

-- Q2: Finding a customer's orders within a tenant
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42 AND customer_id = 1002
ORDER BY created_at DESC;
```

Candidate for Q1: `(tenant_id, processing_state, created_at DESC)`. Candidate for Q2: `(tenant_id, customer_id, created_at DESC)`. Combining everything into `(tenant_id, processing_state, customer_id, created_at)` prevents Q2 from utilizing the prefix past `tenant_id` because Q2 does not filter on `processing_state`.

This illustrates two indexes **justified by workload**; it does not automatically mean both must be created. Measure query frequency, scan/lookup cost, size, read/write ratio, statistics, and existing index coverage before deciding.

### 8.3. Controlling DBMS-Specific SQL

For features such as `INCLUDE`, partial/filtered indexes, or `CREATE INDEX CONCURRENTLY`, do not expect plain `createIndex` to translate identical semantics across every DBMS automatically. When PostgreSQL-specific SQL is needed:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-index-002-pg-concurrently
      author: database-team
      dbms: postgresql
      runInTransaction: false
      changes:
        - sql:
            sql: >
              CREATE INDEX CONCURRENTLY idx_order_tenant_time_pg
              ON purchase_order (tenant_id, created_at DESC)
      rollback:
        - sql:
            sql: >
              DROP INDEX CONCURRENTLY IF EXISTS
              idx_order_tenant_time_pg
```

This example is **PostgreSQL-only** and uses syntax requiring execution outside a transaction block. Keep a `runInTransaction: false` changeset minimal, verify the SQL, and test auto-commit behavior in your actual CLI/Spring Boot environment. If an index build fails, inspect catalog metadata to check whether an invalid index remains rather than retrying blindly. `DROP INDEX CONCURRENTLY` also carries PostgreSQL-specific restrictions and must be tested in actual rollbacks.

Similarly, SQL Server `INCLUDE` indexes or filtered indexes should be declared via dedicated SQL with `dbms` filters and appropriate rollback plans if your Liquibase version cannot fully express them through standard change types. Avoid stuffing engine-specific variants into one "shared" SQL block where pipelines only discover incompatibilities in production.

### 8.4. `unique: true` and `addUniqueConstraint` Are Not Fully Interchangeable

`createIndex` can create a unique index via its attribute on supported DBMSs, whereas `addUniqueConstraint` models a schema-level uniqueness constraint. Many DBMSs use an index to enforce unique constraints, yet naming, metadata, foreign key eligibility, and rollback/online DDL options can differ.

When the primary goal is a **business invariant**, `addUniqueConstraint` generally makes intent clearer. When the goal is **a specific query access design**, `createIndex` fits. Always check whether the constraint already created an equivalent index so you do not duplicate indexes and pay extra write and storage costs.

## 9. Safe Migrations: Creating an Index Is Not Free

### 9.1. Operational Impact

On tables with tens of millions of rows, building a composite index can:

- Scan data, sort keys, and consume CPU, I/O, and temp storage.
- Increase WAL/redo logs and replication lag.
- Hold or wait on locks per DBMS mechanics; even online/concurrent DDL has limits.
- Slow down `INSERT`, `UPDATE`, and `DELETE` because the new index must be maintained.
- Extend backups, increase cache pressure, or impact statistics maintenance.

An index that speeds up reads on Q1 can yield negative net value if the workload is write-heavy and Q1 runs rarely. Therefore, lock down **measurable targets** prior to creating an index: such as p95 query latency, pages read, sort operations, or daily CPU time.

### 9.2. Recommended Deployment Sequence

1. Collect real queries, frequencies, and row counts across representative tenants.
2. Record **pre-change** query plans/latency/I/O for both common and extreme parameter values.
3. Propose index keys and column order; audit existing indexes and constraints.
4. Author the Liquibase changeset with an explicit index name, stable `id`/`author`, `dbms` filter, and rollback.
5. Run `validate` and `update-sql` against the target DBMS; review DDL syntax and locking/online options.
6. Run the migration on a representative data clone or production-like staging environment; measure build duration, lock waits, and resource usage.
7. Verify **post-change** query plans and metrics—not just an "index created" log line.
8. Schedule production carefully; monitor build progress, replica lag, application health, and rollback boundaries.
9. Reconcile actual index metadata and `DATABASECHANGELOG`; keep deployed changesets immutable.

For large indexes, consider a dedicated migration job rather than letting multiple Spring Boot replicas race to build an index at startup. Liquibase's `DATABASECHANGELOGLOCK` coordinates runners sharing metadata, **but does not eliminate DBMS locks against the application** and does not make the index build faster.

### 9.3. Rollback: `dropIndex` May Be Schema-Valid Yet Operationally Unsafe

In a `createIndex` example, rollback may use `dropIndex`. While this does not directly delete table rows, it can cause sudden performance degradation if queries already depend on the new index, or alter data integrity if a unique index was guarding uniqueness. If an index backs a `UNIQUE` constraint, removing it can also open the door to duplicate writes.

Before rolling back in production, verify:

- Does the index back a constraint or other dependent object?
- How will critical query plans change once the index is dropped?
- Will `DROP INDEX` block/wait on locks or require online/concurrent syntax?
- Does your DBMS require different syntax for constraint-backed indexes?

Never edit an already-run changeset to reorder an index's columns. If a different design is needed, create a **new changeset** building the replacement index, verify the workload, and then add a changeset dropping the old index when safe. This keeps checksums and history transparent and controllable in CI/CD.

## 10. Measure with Execution Plans, Never Guess from Theory

### 10.1. PostgreSQL

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 42
  AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;
```

Inspect `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, `Sort`, and `Limit` nodes; compare estimated vs. actual row counts, buffer hits/reads, read time, and sort time. Remember `EXPLAIN ANALYZE` **actually executes the query**; for `SELECT` it reads data, whereas on write statements it modifies data. Only run DML through measurement tools in controlled environments with transaction safeguards.

### 10.2. MySQL

```sql
EXPLAIN
SELECT id, created_at
FROM purchase_order
WHERE tenant_id = 42 AND processing_state = 'PENDING'
ORDER BY created_at DESC
LIMIT 50;
```

Inspect selected `key`, `key_len`, `rows`, `filtered`, and `Extra` (e.g., `Using filesort`, `Using index`, `Using index condition`). When supported, `EXPLAIN ANALYZE` executes the query and reports MySQL execution metrics. Never rely on a single `Extra` flag alone to declare a query optimal; evaluate total rows examined and overall cost.

### 10.3. SQL Server and Oracle

In SQL Server, use estimated/actual execution plans and measure `STATISTICS IO`/`STATISTICS TIME` in a test environment. Compare `Index Seek` vs. `Index Scan`, `Key Lookup`, `Sort`, logical reads, and estimated vs. actual rows. `Index Seek` is not guaranteed to beat `Index Scan` if repeated lookups become excessive.

In Oracle, combine `EXPLAIN PLAN`, `DBMS_XPLAN`, and execution statistics where permitted; examine `INDEX RANGE SCAN`, `INDEX FULL SCAN`, `TABLE ACCESS BY INDEX ROWID`, sort cost, and cardinality. Node names do not translate word-for-word to PostgreSQL or SQL Server; interpret meanings and metrics per DBMS.

### 10.4. A Proper Test Requires Two Kinds of Data

**Typical data** representing everyday workloads and **extreme-skew data** (very large tenants, very common statuses, very wide date ranges). An index that works well for 99% of small tenants can yield a terrible plan on a tenant holding 40% of all rows.

If workloads use parameterized queries, prepared statements and plan caching can influence index selection. When comparing performance, keep DBMS version, data, statistics, query text, parameter values, plan cache state, and system load as consistent as possible. Draw conclusions only after measuring metrics tied to your original objectives.

## 11. End-to-End Scenario: Multi-Tenant Order Dashboard

Suppose a dashboard has three endpoints:

| Endpoint | Main Predicates | Desired Sort Order |
|---|---|---|
| A. Pending queue | `tenant_id = ? AND processing_state = 'PENDING'` | `created_at DESC, id DESC` |
| B. Tenant history | `tenant_id = ? AND created_at >= ? AND created_at < ?` | `created_at DESC, id DESC` |
| C. Customer orders | `tenant_id = ? AND customer_id = ?` | `created_at DESC, id DESC` |

Three candidate indexes:

```text
IA = (tenant_id, processing_state, created_at DESC, id DESC)
IB = (tenant_id, created_at DESC, id DESC)
IC = (tenant_id, customer_id, created_at DESC, id DESC)
```

**Analysis:**

- `IA` has a strong prefix for A. It is not ideal for B when B omits `processing_state`, because rows within a tenant are grouped by state before being ordered by timestamp.
- `IB` fits B and can serve tenant + time-range queries. For A, `IB` may have to scan and discard many non-`PENDING` rows; cost depends on status skew.
- `IC` has the right prefix for C, whereas for A it lacks `customer_id`, so it is not a direct substitute.

If A is the hot-path endpoint while B/C are lower priority, you can prioritize `IA` and measure whether `IB`/`IC` are genuinely needed. If `PENDING` is very rare and your DBMS supports partial/filtered indexes, an index containing only `PENDING` rows may be worth considering, trading off portability. If write traffic is heavy, keeping all three can amplify write overhead beyond read gains. Every decision requires data and query plans.

**Liquibase deployment scenario:** create `IA` using `createIndex`; run `validate` and `update-sql` for target PostgreSQL/MySQL/SQL Server/Oracle environments; then execute on staging with representative row counts and measure A/B/C before and after. If `IB`/`IC` are needed, add new changesets with clear workload justification. Do not edit the deployed `IA` changeset to "squeeze in" more columns, as that breaks checksums and history. For DBMS-specific index SQL, use `dbms` filters to avoid sending incompatible syntax to other engines.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "As long as the index has all three columns, order doesn't matter" | Order governs search prefixes, key ranges, and `ORDER BY` usability |
| "Always put the highest-selectivity column first" | Must weigh equality groups, ranges, sorting, and partial-predicate queries; selectivity is only one factor |
| "Missing the first column means the DBMS can never use the index" | Some optimizers have skip scan, full index scan, or alternatives, though they usually underperform prefix seeks |
| "Two single-column indexes always equal one composite index" | Index merge/bitmap scans add cost and do not inherently preserve combined key sort order |
| "Having an index eliminates sorting" | Requires matching key order, sort direction, predicates, and optimizer choice |
| "`INCLUDE` makes columns part of the key order" | Included columns generally do not participate in key sort ordering |
| "Index-only/covering never touches the table" | PostgreSQL depends on visibility maps; other engines have differing lookup and storage mechanics |
| "More indexes always make SELECT faster with zero cost" | Indexes increase storage, write overhead, locking, and maintenance time |
| "`UNIQUE` has identical NULL behavior across all DBMSs" | Unique/NULL rules differ by database engine and version |
| "`createIndex` in Liquibase generates identical online DDL across all DBMSs" | Online/concurrent DDL and partial/include indexes are engine-specific capabilities requiring verification |
| "Creating the index succeeded so the query is optimized" | Must inspect actual execution plans, pages read, row counts, latency, and workload impact |
| "You can reorder columns inside an already-executed changeset" | Create a new replacement changeset, preserving deployed history and checksums |

## 13. Composite Index Design and Verification Checklist

- [ ] Real SQL statements and query frequencies are documented, not just table column lists.
- [ ] Equality groups, range predicates, `ORDER BY`, `LIMIT`, `GROUP BY`/`JOIN`, and optional parameters are identified.
- [ ] Queries missing part of the prefix are evaluated; `(a,b)` is not confused with `(b,a)`.
- [ ] Goals are clear: read optimization, uniqueness, covering, subset filtering, or pagination order support.
- [ ] Key column `ASC`/`DESC` directions and deterministic tie-breaking for duplicate timestamps are evaluated.
- [ ] Real selectivity, tenant skew, multi-column statistics, and cardinality estimation are checked.
- [ ] Existing indexes and unique constraints are audited to avoid redundant or overlapping-prefix indexes.
- [ ] `INCLUDE` and partial/filtered indexes are used only on supporting DBMS/versions; portability is not assumed.
- [ ] `NULL` handling, collation, data types, and key-length limits on the target DBMS are checked.
- [ ] For large tables, transaction/DDL locks, online/concurrent builds, disk capacity, replication lag, and failure recovery are assessed.
- [ ] Liquibase changeset has stable `id`/`author`, clear index name, exact `column` order, and reviewed rollback.
- [ ] Ran `validate`, `status --verbose`, `update-sql`, and tested migration on staging with representative data.
- [ ] Measured before/after plans and I/O/latency with both typical and extreme parameters—not merely checking for "Index Scan"/"Index Seek."
- [ ] Verified actual index metadata, related constraints, and `DATABASECHANGELOG` history; never edited executed changesets.
- [ ] Spring Boot and CI/CD use the same changelog artifact, target DBMS, and migration process, avoiding concurrent index builds across multiple starting replicas.

**Summary:** a composite index is a tool combining **filtering, sorting, and sometimes uniqueness**. Column order must be derived from real workloads and verified with execution plans, not solely from single-column selectivity. PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle differ on key ordering, included columns, partial/filtered indexes, NULL handling, and online DDL; therefore, Liquibase changesets must separate portable declarations from DBMS-specific SQL. By combining sound design, SQL verification, performance measurement, intentional rollbacks, and consistent deployment history, `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` manages indexes safely alongside other schema changes across multiple environments.
