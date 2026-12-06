# Single-Column and Composite Indexes

When a Java application needs to look up a record by identifier, filter rows by status, or retrieve the 30 most recent transactions for a customer, the database must choose how to access the data. A **single-column index** supports access by one key column; a **composite index** (also called a **multicolumn index**) orders multiple keys within a single structure to support filter conditions and sort orders that commonly occur together.

Within the **DATA_PERSISTENCE_FUNDAMENTALS** module, index design is part of durable storage design: learners need to connect the data model, schema, SQL statements, and Java persistence code with read performance, write cost, resources, and operations. This topic focuses on **how to choose between one single-column index, multiple single-column indexes, and a composite index**. The examples use PostgreSQL and B-trees; the concepts apply broadly, though exact syntax, optimizer algorithms, and limits may differ in MySQL, SQL Server, Oracle, or other DBMSs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish single-column indexes and composite indexes in terms of keys, ordering, filtering, sorting, and cost.
2. Explain why column order in a composite index can determine query effectiveness.
3. Identify the roles of equality conditions, range conditions, and `ORDER BY ... LIMIT`.
4. Compare one composite index with two single-column indexes and understand when the optimizer can combine independent indexes.
5. Design indexes based on real query patterns of a Java repository and verify them with `EXPLAIN (ANALYZE, BUFFERS)`.
6. Recognize trade-offs around `INSERT`, `UPDATE`, `DELETE`, storage size, uniqueness, and schema evolution.

## 1. What Is an Index in the Data Access Path?

A data table stores rows, while an index maintains an auxiliary structure to help locate rows by one or more keys. With a common B-tree, keys are organized in comparison order, enabling lookups for a single value, a range of values, and in some cases returning rows in the requested order.

Example transaction table of a *multi-tenant* system:

~~~sql
CREATE TABLE payments (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    amount       NUMERIC(14, 2) NOT NULL
);
~~~

Suppose the table has millions of records and APIs frequently need to:

- Look up a transaction by `id`.
- Filter transactions belonging to a `tenant_id`.
- Find transactions for a customer within a tenant.
- Retrieve the 30 most recent `PAID` transactions for a tenant.
- Aggregate transactions over a long time range.

You should not create an index solely because "this column appears in `WHERE`." The queries above differ in **filter patterns, ordering, returned row counts, and selectivity**. A good index is one that saves enough cost for real usage patterns.

> **Convention:** This lesson discusses primarily B-tree indexes on table columns. Some DBMSs offer hash, full-text, GIN, GiST, and other index mechanisms with different characteristics. Even the `Index Scan` operator name in an execution plan does not imply every index is a B-tree.

## 2. Single-Column Index: One Search Key

A **single-column index** uses one column as its search key, such as:

~~~sql
CREATE INDEX idx_payments_tenant
    ON payments (tenant_id);
~~~

Index entries are organized by `tenant_id`; the database can locate the `tenant_id = 42` key range and fetch the corresponding rows.

~~~sql
SELECT id, customer_id, amount
FROM payments
WHERE tenant_id = 42;
~~~

Another single-column index:

~~~sql
CREATE INDEX idx_payments_created_at
    ON payments (created_at);
~~~

can support time-based queries:

~~~sql
SELECT id, created_at, amount
FROM payments
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

**Advantages:** easy to understand, well suited when multiple independent queries frequently filter on individual columns separately. For example, the system has a query viewing all transactions of a tenant and also an analytical query by time range across all tenants.

**Limitations:** an index on `(tenant_id)` does not sort transactions of the same tenant by `created_at`. Likewise, an index on `(created_at)` does not group rows by `tenant_id`. When a query filters by tenant and sorts by time simultaneously, the optimizer may have to read many entries, apply extra filtering, or sort the results.

If the predicate matches almost all rows or the table is too small, a full table scan can still be cheaper than an index lookup. Having an index does not force the optimizer to use it.

## 3. Composite Index: A Key With Multiple Components

A composite index defines **a single shared key order** across multiple columns:

~~~sql
CREATE INDEX idx_payments_tenant_customer_time
    ON payments (tenant_id, customer_id, created_at DESC);
~~~

Conceptually, keys are compared in order:

1. `tenant_id` first.
2. Within the same `tenant_id`, compare `customer_id`.
3. Within the same `(tenant_id, customer_id)` pair, compare `created_at` from newest to oldest.

~~~text
Index (tenant_id, customer_id, created_at DESC)

tenant=10, customer=101:   2026-11-22, 2026-11-19, 2026-11-10 ...
tenant=10, customer=102:   2026-11-21, 2026-11-14, 2026-11-02 ...
tenant=20, customer=101:   2026-11-20, 2026-11-16, 2026-11-03 ...
          |       |               |
          |       |               +-- third key
          |       +------------------ second key
          +-------------------------- first key
~~~

This illustrates logical ordering only, not the exact page size or physical row storage in any DBMS.

A very well-suited query:

~~~sql
SELECT id, created_at, amount
FROM payments
WHERE tenant_id = 10
  AND customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

The optimizer can jump straight to the key range for `tenant_id = 10` and `customer_id = 101`, then read in `created_at DESC` order to return the first 20 rows. This index can therefore support **filtering and sorting at the same time**, helping avoid scanning and sorting large intermediate results.

### 3.1. Column Order Is a Design Choice

The following two indexes are not equivalent:

~~~sql
CREATE INDEX idx_a
    ON payments (tenant_id, created_at DESC);

CREATE INDEX idx_b
    ON payments (created_at DESC, tenant_id);
~~~

For the query:

~~~sql
SELECT id, created_at
FROM payments
WHERE tenant_id = 10
ORDER BY created_at DESC
LIMIT 30;
~~~

`idx_a` is usually a strong candidate: the first key narrows data to a single tenant; the second key provides chronological ordering within that tenant.

`idx_b` organizes first by time **across all tenants**. It can read from the newest transaction, filter for tenant 10, and stop once 30 rows are found. If tenant 10 represents only a tiny fraction, it may have to inspect many index entries belonging to other tenants.

Conversely, if the requirement is the **30 newest transactions system-wide** without filtering by tenant, leading with `created_at` in `idx_b` can be more useful.

There is no "best" column order independent of the queries.

### 3.2. Leftmost Prefix Rule and Its Limits

With a B-tree on `(tenant_id, customer_id, created_at DESC)`, the following patterns vary in suitability:

| Predicate pattern | Ability to use the composite index |
|---|---|
| `tenant_id = ?` | Can locate the key range by the first column |
| `tenant_id = ? AND customer_id = ?` | Can narrow by the first two columns |
| `tenant_id = ? AND customer_id = ? AND created_at >= ?` | Can additionally bound the range on the third column |
| `tenant_id = ? ORDER BY customer_id, created_at DESC` | Can leverage index order within a single tenant |
| `customer_id = ?` | Missing a predicate on the leading key; usually less effective than an index leading with `customer_id` |
| `created_at >= ?` | Unconstrained on the first two keys; usually unfavorable for this index |

The leftmost prefix rule is a **design guideline**, not an absolute prohibition. Some DBMS versions have techniques like *skip scan* to leverage an index when the leading column predicate is absent; some plans still use the index to filter entries after scanning a large portion of the structure. To draw conclusions, inspect the actual version and execution plan.

In a PostgreSQL B-tree, typically **equality predicates on leading columns** and an inequality predicate on **the first column without an equality predicate** determine how much of the key range can be bounded. Predicates on trailing columns can still be checked within the index, though they do not necessarily shrink the overall scanned range.

For example:

~~~sql
-- The key range is typically narrowed clearly by tenant and time range.
CREATE INDEX idx_payments_tenant_time
    ON payments (tenant_id, created_at DESC);

SELECT id, created_at
FROM payments
WHERE tenant_id = 10
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00';
~~~

Placing a range condition on the leading key and an equality condition on the trailing key changes the search-region narrowing behavior:

~~~sql
-- With index (created_at, tenant_id), the range predicate on
-- created_at typically bounds the scan region first; tenant_id is filtered next.
SELECT id, created_at
FROM payments
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND tenant_id = 10;
~~~

Putting equality predicates first, followed by range/sort columns, is usually a sensible starting point; verify against real data distributions and query shapes.

### 3.3. Ascending, Descending, and Sort Order Constraints

B-trees can support scanning forward or backward. In PostgreSQL, an index on `(tenant_id ASC, created_at ASC)` can still be useful when filtering by `tenant_id` and requesting `created_at DESC` by scanning that key range backward.

However, with **mixed sort directions across multiple columns**, the `ASC`/`DESC` direction of keys can matter greatly:

~~~sql
SELECT id, created_at
FROM payments
WHERE tenant_id = 10
ORDER BY customer_id ASC, created_at DESC
LIMIT 50;
~~~

An index of the form:

~~~sql
CREATE INDEX idx_payments_tenant_customer_time_mixed
    ON payments (tenant_id, customer_id ASC, created_at DESC);
~~~

can supply this exact order within the same tenant. An index `(tenant_id, customer_id ASC, created_at ASC)` is not equivalent for that mixed order merely by scanning the entire index in reverse.

Suitability also depends on `NULLS FIRST/LAST`, data types, collations, and how the DBMS matches sort specifications.

## 4. Can Two Single-Column Indexes Replace One Composite Index?

Consider two independent indexes:

~~~sql
CREATE INDEX idx_payments_tenant_only
    ON payments (tenant_id);

CREATE INDEX idx_payments_customer_only
    ON payments (customer_id);
~~~

and the query:

~~~sql
SELECT id, created_at, amount
FROM payments
WHERE tenant_id = 10
  AND customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

The optimizer has several possible choices:

- Use `idx_payments_tenant_only`, fetch rows for the tenant, and filter `customer_id`.
- Use `idx_payments_customer_only`, fetch rows for the customer, and filter `tenant_id`.
- Combine results from both indexes (if the DBMS supports it and estimates a benefit).
- Scan the table if the estimated cost is lower.

In PostgreSQL, combining indexes can appear with `Bitmap Index Scan`, `BitmapAnd`, and `Bitmap Heap Scan` operators. Bitmaps collect row locations to read the table by page; however, **key order from individual indexes is not preserved to satisfy `ORDER BY`**, so a `Sort` step may still be needed.

A composite index:

~~~sql
CREATE INDEX idx_payments_tenant_customer_created
    ON payments (tenant_id, customer_id, created_at DESC);
~~~

can use both equality predicates to narrow the key region, read onward in chronological order, and stop once 20 rows are retrieved. That is an advantage creating two single-column indexes **does not automatically provide**.

However, if the system has many queries filtering solely by `tenant_id` and solely by `customer_id`, a composite index leading with `tenant_id` will not automatically serve all `customer_id`-only queries efficiently. In that case, two single-column indexes—or a set of composite indexes chosen based on real load—may be more suitable.

### Comparison Table

| Criterion | Two single-column indexes `(A)`, `(B)` | One composite index `(A, B)` |
|---|---|---|
| Query filtering only `A` | Has direct candidate `(A)` | Usually uses leading prefix `A` well |
| Query filtering only `B` | Has direct candidate `(B)` | Usually less favorable due to missing `A` |
| Query `A = ? AND B = ?` | Can use one or combine both indexes | Usually locates a narrow key region |
| `ORDER BY A, B` | Does not automatically preserve order when combined | Can leverage key order |
| Storage size | Two auxiliary structures | One auxiliary structure, though key entries may be wider |
| Write cost | Must update two indexes | Must update one index, though keys are wider |
| Optimal choice | Depends on independent queries as well | Depends on predicates frequently occurring together and sort order |

This table describes trends; it **does not claim** a composite index is always smaller or always cheaper to write than two single-column indexes. Size and cost depend on data types, distribution, key sizes, and DBMS storage mechanics.

## 5. Choosing Column Order by Query Pattern

A practical approach is to write down the most frequently executed queries, their predicates, ordering, limits, and frequency. For example:

| Query pattern | Predicates | Order / limit | Candidate to measure |
|---|---|---|---|
| Tenant's newest transactions | `tenant_id = ?` | `created_at DESC, id DESC LIMIT 30` | `(tenant_id, created_at DESC, id DESC)` |
| Tenant's paid transactions | `tenant_id = ? AND status = 'PAID'` | `created_at DESC, id DESC LIMIT 30` | `(tenant_id, status, created_at DESC, id DESC)` |
| A customer's transaction history within a tenant | `tenant_id = ? AND customer_id = ?` | `created_at DESC LIMIT 50` | `(tenant_id, customer_id, created_at DESC)` |
| System-wide daily transaction report | `created_at` within a range | Order not required | `(created_at)` or table scan depending on data fraction |
| Transaction lookup by `id` | `id = ?` | Single row | Unique index from `PRIMARY KEY` |

It is not necessary to create all candidates. Indexes with overlapping leading prefixes can compete in utility. Examine total read/write load and eliminate structures that add little measurable benefit.

### 5.1. Why `(tenant_id, status, created_at)` Does Not Fully Replace `(tenant_id, created_at)`

With the index:

~~~sql
CREATE INDEX idx_payments_tenant_status_time
    ON payments (tenant_id, status, created_at DESC);
~~~

the query `WHERE tenant_id = 10 AND status = 'PAID' ORDER BY created_at DESC` can be served well.

Yet when omitting the `status` predicate:

~~~sql
SELECT id, status, created_at
FROM payments
WHERE tenant_id = 10
ORDER BY created_at DESC
LIMIT 30;
~~~

records in the index are grouped by **status first**, and only then sorted by time **within each status**. That order is not equivalent to `created_at DESC` across all statuses combined. Hence the planner may need a `Sort` or choose another access path.

This is why the full `WHERE + ORDER BY + LIMIT` shape must be examined when choosing column order.

### 5.2. Range Conditions and Distinct Values

Distribution statistics determine real-world effectiveness. `status` has only a few values such as `NEW`, `PAID`, and `FAILED`, so it is generally less distinct than `customer_id`, yet **column order cannot be deduced solely from the count of distinct values**.

For a fixed query `tenant_id = ? AND status = ? ORDER BY created_at DESC`, placing both equality conditions before `created_at` is generally helpful. If many queries omit `status`, consider adding another index starting with `(tenant_id, created_at)`. The goal is optimizing total cost across important queries, not following a rule that "the column with more distinct values always comes first."

## 6. Advanced Cases: Unique, Covering, and Partial Indexes

The following techniques clarify what indexes can do beyond accelerating searches, though they should only be used when backed by business rules or concrete measurements.

### 6.1. Single-Column and Composite `UNIQUE` Indexes

The sample table already has `PRIMARY KEY (id)`; PostgreSQL automatically creates a unique index on `id` to enforce this constraint. That is an example of a single-column unique index: each `id` identifies at most one row, and no duplicate index is needed.

A unique index on `external_reference` can ensure reference values do not repeat **across the entire table**. However, in a multi-tenant system, an external code may only need to be unique *within each tenant*. These two requirements differ; pick the uniqueness scope the business requires.

~~~sql
-- Example schema with an added reference column:
ALTER TABLE payments
    ADD COLUMN external_reference TEXT;

-- If the reference code must be unique table-wide, you could use:
-- CREATE UNIQUE INDEX ux_payments_external_ref
--     ON payments (external_reference);

-- This example chooses uniqueness scoped per tenant:
-- After reviewing existing data and NULL rules:
ALTER TABLE payments
    ADD CONSTRAINT uq_payments_tenant_external_ref
    UNIQUE (tenant_id, external_reference);
~~~

This constraint prevents two rows from having the same `(tenant_id, external_reference)` pair when the reference value is non-null. It does **not** force `external_reference` to be unique table-wide, nor does it force each `tenant_id` to appear only once.

In PostgreSQL, a `UNIQUE` constraint by default permits multiple `NULL` values under the rule that `NULL` values are treated as distinct for uniqueness checks. If `external_reference` is always required, use `NOT NULL` after cleaning data; if different `NULL` semantics are required, design the constraint appropriately. Adding a constraint to an existing table can fail if current data violates it.

### 6.2. Covering Index With `INCLUDE`

The composite index `(tenant_id, created_at DESC, id DESC)` allows filtering and sorting, yet if the query also returns `amount`, the DBMS may have to access the table to retrieve that column.

PostgreSQL supports attaching non-key payload columns via `INCLUDE`:

~~~sql
CREATE INDEX idx_payments_tenant_time_cover
    ON payments (tenant_id, created_at DESC, id DESC)
    INCLUDE (amount);
~~~

In some cases, an index containing all required columns reduces table fetches. However, `Index Only Scan` in PostgreSQL also depends on verifying row visibility under MVCC; `Heap Fetches` may still appear. Adding `INCLUDE` also makes the index larger and can increase write costs. Treat this as **an alternative** to the initial candidate after measuring, rather than keeping both by default.

### 6.3. Partial Index

If an API usually processes only pending transactions and this status is rare:

~~~sql
CREATE INDEX idx_payments_pending_tenant_time
    ON payments (tenant_id, created_at DESC, id DESC)
    WHERE status = 'PENDING';
~~~

Queries whose predicates can be proved to satisfy `status = 'PENDING'` can benefit from a smaller index than a full-status index. With parameterized prepared statements, the planner's ability to prove the query matches the index predicate depends on the SQL, parameter values, and plan type (generic vs. custom); never assume a partial index will always be used with `status = ?`.

Rows frequently changing status also incur the cost of entering and leaving the partial index. Measure the write side as well.

## 7. Measuring and Verifying With PostgreSQL

Indexes are proposed based on **query patterns**, while the final decision should rely on measurements. Below is an experiment that can be run on a test database with sufficiently large data and a representative distribution.

### 7.1. Measuring Before and After Index Creation

Example API fetching a tenant's 30 newest transactions regardless of status:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, amount
FROM payments
WHERE tenant_id = 10
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

Then consider:

~~~sql
CREATE INDEX idx_payments_tenant_created_id
    ON payments (tenant_id, created_at DESC, id DESC);

ANALYZE payments;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, amount
FROM payments
WHERE tenant_id = 10
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

If the index is helpful, the plan may have a shape similar to:

~~~text
Limit
  -> Index Scan using idx_payments_tenant_created_id on payments
       Index Cond: (tenant_id = 10)
~~~

This is an **illustration**, not an actual test run result. Under different data and conditions, PostgreSQL may still choose `Seq Scan`, `Bitmap Heap Scan`, or another plan structure. Because `amount` is not in this index, the `Index Scan` may have to fetch rows from the table.

When reading `EXPLAIN`, pay special attention to:

| Field / operator | Questions to answer |
|---|---|
| `Seq Scan` | Does the query need too many rows or is a matching index missing? |
| `Index Scan` | Has the index bounded the key range properly, and must many table pages be fetched? |
| `Bitmap Index Scan`, `BitmapAnd`, `Bitmap Heap Scan` | Are single-column indexes being combined? Is sorting still incurred after fetching rows? |
| `Index Cond` vs. `Filter` | Which predicate bounds the index path, and which is only checked afterward? |
| `Sort` | Does the index order match `ORDER BY` and filter predicates? |
| `cost=... rows=...` | Do planner estimates diverge noticeably from reality? `cost` is not in milliseconds |
| `actual time=... rows=... loops=...` | Actual time, actual row count, and execution count of each operator |
| `Buffers: shared hit/read` | How many pages were hit in shared buffers and how many had to be read into them? |

`EXPLAIN (ANALYZE, BUFFERS)` actually executes the statement; run measurements in an appropriate environment and watch concurrent load, buffer cache state, and test data. `shared read` does not translate directly to physical disk reads because of OS and storage caches.

### 7.2. Reading Plans by Asking Questions, Not by Operator Name

An `Index Scan` can still take substantial time if many matching rows are scattered. A `Seq Scan` can be the right choice when most of the table is needed. What to compare:

1. Total duration and latency stability across multiple runs under comparable conditions.
2. Actual table and index pages touched.
3. Rows read, filtered out, and returned.
4. Whether `Sort` is required and whether `LIMIT` stops early.
5. Impact of the new index on other queries and write operations.

When results differ from expectations, check statistics (`ANALYZE`), distributions of `tenant_id` or `status`, parameter values, sort directions, data types, and actual row counts. Avoid forcing the optimizer into a plan just because "the index exists."

## 8. From SQL to a Java Repository

A Java persistence layer should clearly express filter scope, ordering, and limits so the DBMS has the opportunity to use an appropriate index. Example API fetching up to 30 of a tenant's newest transactions:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class PaymentRepository {
    private final DataSource dataSource;

    public record PaymentPreview(long id, Instant createdAt, BigDecimal amount) {}

    public PaymentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<PaymentPreview> findRecent(long tenantId) throws SQLException {
        String sql = """
            SELECT id, created_at, amount
            FROM payments
            WHERE tenant_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 30
            """;

        List<PaymentPreview> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new PaymentPreview(
                        rows.getLong("id"),
                        rows.getTimestamp("created_at").toInstant(),
                        rows.getBigDecimal("amount")
                    ));
                }
            }
        }

        return result;
    }
}
~~~

This SQL statement is suitable for considering the `(tenant_id, created_at DESC, id DESC)` index.

- `PreparedStatement` passes parameters safely, yet it **does not create indexes** and does not guarantee a fixed plan.
- `ORDER BY created_at DESC, id DESC` creates a deterministic order even when two transactions share a timestamp; the index should consider both sort keys.
- `LIMIT 30` bounds results in the database, avoiding loading thousands of Java objects just to slice the list in memory.
- `try-with-resources` closes JDBC resources properly throughout their lifecycle; resource management does not replace optimizing how many data pages are read.
- If using JPA/Hibernate, measure the **actual SQL generated**, including joins, filter conditions, pagination, and additional queries.

A multi-tenant system must also **enforce tenant filtering per authorization rules**. A `tenant_id` index improves performance, but does not enforce data access control on its own. Authentication and tenant checks remain the responsibility of application design and/or database policies.

## 9. Write Cost, Storage, and Schema Evolution

An index is maintained alongside the data. Adding more indexes can help certain read queries while incurring:

- **Writes:** `INSERT` must create corresponding entries; `DELETE` and some `UPDATE` statements incur additional maintenance work. Updating indexed key columns specifically involves the cost of updating index structures.
- **Storage:** adding keys or `INCLUDE` columns grows index data, affecting buffer cache and backups.
- **Maintenance:** indexes may require monitoring usage, bloat, fragmentation, and DBMS-appropriate maintenance strategies.
- **Schema changes:** creating an index on a large table can consume significant I/O/CPU and disrupt operations. In PostgreSQL, `CREATE INDEX CONCURRENTLY` allows creating indexes with reduced write locking compared to normal creation, but has specific usage constraints (such as not running inside a transaction block) and costs/failure modes that must be managed. Do not apply this syntax verbatim to other DBMSs.
- **Observability:** an index suitable today can become less useful as data volume, status ratios, and query shapes change.

Nearly identical overlapping indexes easily waste resources. For example, once `(tenant_id, created_at DESC, id DESC)` serves tenant-only filters well, the single-column index `(tenant_id)` may no longer contribute meaningfully. Still, dropping it must be based on query monitoring, measurements, and existing constraints—never drop it merely because another index shares the same leading column.

**Practical design workflow:**

1. Collect critical queries across API/job paths, execution times, frequencies, and parameter distributions.
2. List equality conditions, range conditions, sort order, `LIMIT`, and returned columns.
3. Propose key order based on query patterns. Consider independent needs on the second column before merging indexes.
4. Measure plans and before/after timings on representative data; include write load.
5. Choose the minimal set of indexes needed to meet requirements and revisit as business needs evolve.

## 10. Exercises and Decision Scenarios

### Exercise 1: Choosing an Index for a Tenant Query

The `payments` table has 20 million rows. One tenant owns 40,000 rows, of which an API needs the 25 newest:

~~~sql
SELECT id, created_at
FROM payments
WHERE tenant_id = 77
ORDER BY created_at DESC, id DESC
LIMIT 25;
~~~

Choose the better candidate among:

- A: `(tenant_id)`.
- B: `(created_at DESC)`.
- C: `(tenant_id, created_at DESC, id DESC)`.

**Hint:** C is typically the best candidate because it narrows to the tenant's range and provides ordering with early stopping. Base the final decision on plans and measurements.

### Exercise 2: Does a Composite Index "Cover" All Single-Column Needs?

The system has two separate APIs:

~~~sql
-- API 1
SELECT id FROM payments WHERE tenant_id = 77;

-- API 2
SELECT id FROM payments WHERE customer_id = 9001;
~~~

An index `(tenant_id, customer_id)` already exists. Should it be treated as a complete replacement for `(customer_id)`?

**Hint:** No. The second query lacks a condition on `tenant_id`, so it usually cannot narrow the search effectively using this composite index. If API 2 is important and selective, test adding an index leading with `customer_id` and measure.

### Exercise 3: Why Is There Still a `Sort` Step?

An index `(tenant_id, status, created_at DESC)` exists. Query:

~~~sql
SELECT id, status, created_at
FROM payments
WHERE tenant_id = 77
ORDER BY created_at DESC
LIMIT 20;
~~~

The plan includes a `Sort`. Why?

**Hint:** Within a tenant, the index orders by `status` first; records across all statuses do not lie in a single descending `created_at` sequence. Consider an index `(tenant_id, created_at DESC)` if this query is valuable and frequent enough.

### Exercise 4: Two Single-Column Indexes and `BitmapAnd`

`(tenant_id)` and `(status)` already exist. A query filters on both columns simultaneously and returns only a few hundred rows. A plan uses `BitmapAnd`, followed by `Bitmap Heap Scan`.

**Hint:** Both indexes can be combined to find intersecting rows. This can be a good choice if data volume and cost fit. If the query also needs `ORDER BY created_at DESC LIMIT 20` and runs very frequently, benchmark against a composite index `(tenant_id, status, created_at DESC)`.

### Exercise 5: Understanding Multi-Column Unique Constraints

A table has `UNIQUE (tenant_id, external_reference)`. Tenant 10 and tenant 20 both have reference `"INV-001"`. Does this violate uniqueness?

**Hint:** No, because the two key pairs differ. Two transactions in the same tenant 10 with the same non-NULL reference `"INV-001"` would violate the constraint.

## 11. Key Takeaways

- **Single-column indexes** suit single-key access paths; **composite indexes** are especially helpful when multiple predicates and result ordering frequently appear together.
- **Key order determines data ordering inside the index.** `(A, B)` generally supports queries starting with `A` well, but cannot be assumed to serve every query filtering only on `B`.
- **Equality conditions, range conditions, and `ORDER BY ... LIMIT` must be considered together.** Multiple single-column indexes do not automatically replicate the ordering benefit of one composite index.
- **Indexes are not free.** Balance read improvements against write cost, storage, maintenance, business constraints, and schema changes.
- **Measure with real SQL and execution plans** from the Java persistence layer, on representative data, before deciding to create, modify, or drop an index.

Good index design starts with the question: *how does the application typically search, filter, and sort data?* The answer must be expressed through concrete queries and verified by measurements, so the persistence system remains business-accurate, efficient, and sustainable as data grows.
