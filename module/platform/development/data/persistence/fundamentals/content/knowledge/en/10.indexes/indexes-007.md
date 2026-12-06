# Selectivity and Value Distribution

In the **Indexes** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, understanding *selectivity* is a critical step in deciding which index actually speeds up queries. Two columns with the same data type, the same number of distinct values, and even the same B-tree index can still produce completely different query plans because **values occur with different frequencies**.

At the Java application persistence layer, the decision to create an index must rest on actual SQL statements, how many rows a filter predicate returns, data distribution across user segments, and read/write costs. This lesson focuses on how to understand those factors, how the *query optimizer* estimates them, and how to verify them with data.

## 1. Easily Confused Concepts

Suppose the `orders` table has \(N\) total rows and a filter predicate \(P\) matches \(M\) rows. In this lesson, **predicate selectivity** is defined as:

\[
S(P) = \frac{M}{N}, \qquad 0 \leq S(P) \leq 1.
\]

Under this definition, **the smaller the ratio, the more selective the predicate**: `WHERE id = 123` may select exactly one row, whereas `WHERE status = 'SHIPPED'` may select most of the table. When someone says "a highly selective predicate," check which convention the author is using; in technical literature, that phrase refers to strong filtering even though the ratio \(M/N\) is small.

| Term | Meaning | Example with 1,000,000 orders |
| --- | --- | --- |
| **Number of distinct values** (*NDV*) | How many different values exist in a column | `status` has 4 values |
| **Cardinality** | Can refer to the row count of a result set or a column's NDV, depending on context | Table has 1,000,000 rows; result has 5,000 rows |
| **Predicate selectivity** \(S(P)\) | Fraction of rows matching the predicate relative to the whole table | `status = 'CANCELLED'` matches 5,000 rows, \(S=0.005\) |
| **Distinctness ratio** | NDV divided by total rows | `status`: \(4/10^6\) |
| **Value distribution** | How many rows each value accounts for and how values depend on one another | `'SHIPPED'` is far more common than `'CANCELLED'` |

Some sources define **"index selectivity"** as `NDV / total rows`; under that convention, **a larger ratio means the column discriminates better**. That is a different quantity from \(S(P)\) used here to analyze a `WHERE` predicate. Do not use the two ratios interchangeably.

## 2. Within the Same Column, Different Values Can Have Different Selectivity

Consider an illustrative dataset of **1,000,000** orders:

| `status` | Row count | Ratio \(S(\text{status}=v)\) |
| --- | ---: | ---: |
| `SHIPPED` | 900,000 | 90% |
| `PENDING` | 50,000 | 5% |
| `FAILED` | 45,000 | 4.5% |
| `CANCELLED` | 5,000 | 0.5% |
| **Total** | **1,000,000** | **100%** |

If you only knew `status` had four values and **assumed a uniform distribution**, you might estimate each value accounts for 25% of the table. Yet real data is heavily skewed: searching for `SHIPPED` requires reading most of the table, while searching for `CANCELLED` requires reading only a tiny fraction. An index on `status` may help the second query while offering no corresponding benefit to the first.

Example:

```sql
-- Low selectivity by M/N ratio: matches roughly 900,000 rows.
SELECT id, tenant_id, created_at
FROM orders
WHERE status = 'SHIPPED';

-- More selective predicate: matches roughly 5,000 rows.
SELECT id, tenant_id, created_at
FROM orders
WHERE status = 'CANCELLED';
```

For the first query, the optimizer may pick a *sequential scan* because using an index to locate huge numbers of rows and then accessing their data pages can cost more. For the second query, index access can be cheaper. This is a **choice**, not a fixed rule: row size, disk page count, cached data, which columns are in `SELECT`, *index-only scan* eligibility, `ORDER BY`, and `LIMIT` all influence cost.

Therefore, concluding "this column has only four values so never index it" is wrong. What matters is **which values queries search for, within what scope, and how many rows need to be retrieved**.

## 3. Common Value Distributions and Their Impact on Indexes

### 3.1. Uniform Distribution

If 100,000 customers have roughly similar order counts, `customer_id = ?` usually matches a fairly consistent number of rows. The simple estimate \(1/\mathrm{NDV}\) can be an acceptable starting point for the optimizer, though it still needs verification on real data.

### 3.2. Skewed Distribution (*Skew*) and Long Tail

In a *multi-tenant* system, a handful of `tenant_id` values may own most orders, while most tenants have only a few hundred orders. Queries for a large tenant and a small tenant share identical SQL structure yet have vastly different costs. A common value may suit a table scan or another strategy, whereas a rare value can be served very effectively by an index.

Common real-world patterns include "bestselling" products driving most transactions, a few users generating many events, one dominant status, or a few foreign keys concentrating huge numbers of rows. **High NDV does not guarantee uniform distribution.**

### 3.3. Time-Varying Distribution

Event data often clusters in recent days. A predicate `created_at >= ...` over 24 hours may return few rows early in a system's life yet return millions of rows once the system scales. A filter with a "short time window" is not automatically selective if most of the data falls inside that window.

### 3.4. `NULL` Values

A column can have high NDV while 80% of rows hold `NULL`. Then `WHERE attribute IS NULL` has low selectivity, whereas `WHERE attribute = 'a_rare_value'` can be very selective. Statistics on `NULL` fraction must be examined separately rather than inferred from NDV.

### 3.5. Correlation Between Columns

Two filter conditions are rarely completely independent. Suppose:

- The whole table has 1,000,000 orders; `CANCELLED` accounts for 0.5% (5,000 orders).
- Tenant `42` has 10,000 orders (1% of the table).
- Within tenant `42`, there are 1,500 `CANCELLED` orders (15% of this tenant).

If **independence is assumed**, the estimated rows matching both predicates would be:

\[
1,000,000 \times 0.01 \times 0.005 = 50 \text{ rows}.
\]

Actual reality is **1,500 rows**, 30 times higher. The accurate formula is:

\[
P(A \cap B) = P(A) \times P(B \mid A).
\]

Here, \(A\) is `tenant_id = 42` and \(B\) is `status = 'CANCELLED'`. When columns are correlated, multiplying individual selectivities can introduce huge estimation errors. Row estimate errors affect join order, scan type, and index choice.

## 4. What Does the Query Optimizer Know About Data Distribution?

The DBMS typically does not count all rows precisely for every predicate before each query execution; instead, it relies on collected **statistics**. Depending on DBMS and version, statistics may include:

| Statistic type | What it is used for | Limitations to remember |
| --- | --- | --- |
| Total rows, page count | Estimating table scan cost | Can become stale when data grows rapidly |
| Column NDV | Estimating equality (`=`) across many values | Does not fully capture skewed data |
| Most common values (*MCV*) and frequencies | Better estimates for frequently occurring values | Does not necessarily record every rare value |
| Histogram / bucket bounds | Estimating comparisons, ranges, and dates | Affected by sampling and resolution |
| `NULL` fraction | Estimating `IS NULL` / `IS NOT NULL` | Does not describe correlation with other columns |
| Multi-column statistics (*extended statistics*, if supported) | Improves certain estimates when columns are dependent | Each DBMS supports different types and cases |

**Statistics only guide estimates; they do not guarantee index usage.** The optimizer also weighs table page fetch cost, physical ordering of data, number of rows returned, sort/join operations, and random versus sequential I/O cost. Nor is there a universal threshold like "under 10% must use an index."

Statistics can become outdated after bulk imports, large deletes, or major shifts in status ratios. A histogram built when `CANCELLED` was only 0.5% will no longer represent reality well if an incident raises that share to 30%.

## 5. Practical Measurement in PostgreSQL

This section uses **PostgreSQL** as a concrete example. Numbers in sections 2 and 3 are **illustrative data**, not measurements from a real table. Syntax for inspecting statistics and plans in MySQL, SQL Server, or Oracle differs from PostgreSQL; the analytical principles remain similar.

### 5.1. Identifying Queries and Current Distribution

Suppose the application has the following table:

```sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    status       VARCHAR(16) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);
```

After loading data representative of real traffic, count rows per status:

```sql
SELECT status,
       COUNT(*) AS row_count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percent_of_table
FROM orders
GROUP BY status
ORDER BY row_count DESC;
```

This query shows **actual table-wide ratios**, not mere NDV. On large tables, counting can be resource-intensive; run full analyses on a test environment or appropriate replica when needed.

To inspect which tenants have many orders and each tenant's cancellation rate:

```sql
SELECT tenant_id,
       COUNT(*) AS total_orders,
       COUNT(*) FILTER (WHERE status = 'CANCELLED') AS cancelled_orders,
       ROUND(
           100.0 * COUNT(*) FILTER (WHERE status = 'CANCELLED')
           / NULLIF(COUNT(*), 0), 2
       ) AS cancelled_percent
FROM orders
GROUP BY tenant_id
ORDER BY total_orders DESC
LIMIT 20;
```

Looking only at the top 20 tenants by order count **does not prove** every tenant shares that distribution. If the application has particularly critical tenants, inspect those specific tenants directly.

### 5.2. Reading Statistics Collected by PostgreSQL

```sql
ANALYZE orders;

SELECT attname,
       n_distinct,
       null_frac,
       most_common_vals,
       most_common_freqs,
       histogram_bounds
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status', 'created_at');
```

`n_distinct` reports the estimated number of distinct values; in PostgreSQL, a negative value denotes a fraction of distinct values relative to total rows (encoded per PostgreSQL's own convention), not a literal negative NDV. `most_common_vals` and `most_common_freqs` identify frequent values; `histogram_bounds` supports range estimates for the remainder of the distribution. Fields may be empty when inapplicable or when statistics are insufficient.

PostgreSQL automatically gathers statistics via autovacuum/autoanalyze in many common setups. Manual `ANALYZE` is appropriate right after loading or significantly transforming data when plans need verification; on large tables it still carries operational cost.

If an important correlation exists between `tenant_id` and `status`, PostgreSQL supports creating multi-column statistics:

```sql
CREATE STATISTICS stats_orders_tenant_status (dependencies, mcv)
    ON tenant_id, status
    FROM orders;

ANALYZE orders;
```

Extended statistics can improve estimates for certain combined predicates, yet **they do not replace indexes** and cannot address every kind of correlation or every query pattern. Re-check `EXPLAIN` after collecting statistics.

### 5.3. Comparing Estimated Rows vs. Actual Rows

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, created_at
FROM orders
WHERE status = 'CANCELLED';
```

When reading the plan, look for:

1. **Access type:** `Seq Scan`, `Index Scan`, `Index Only Scan`, or `Bitmap Heap Scan` (possibly paired with `Bitmap Index Scan`).
2. **Estimated `rows`** versus **`actual rows`** on the corresponding node. If they diverge sharply, check distribution, data skew, correlation, and statistics freshness.
3. **`Buffers`** and execution time, to assess pages read/touched rather than looking only at total time of one execution.
4. **Where predicates are actually applied:** `Index Cond` and `Filter` do not always represent equivalent amounts of work.

`EXPLAIN (ANALYZE, BUFFERS)` **actually executes** the SQL statement to measure metrics. For the `SELECT` example above this is safe, but avoid running it indiscriminately on write statements in production. Timings can vary with cache state, concurrency, and system load.

## 6. Choosing Indexes by Combined Conditions and Access Patterns

Selectivity of a single column alone is insufficient for designing an index. Start from **frequently executed query patterns**, especially the combination of `WHERE`, `ORDER BY`, and `LIMIT`.

For example, a tenant order management screen routinely fetches the 50 newest cancelled orders:

```sql
SELECT id, status, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'CANCELLED'
ORDER BY created_at DESC
LIMIT 50;
```

A **candidate index** is:

```sql
CREATE INDEX idx_orders_tenant_status_created
    ON orders (tenant_id, status, created_at DESC);
```

The first two columns support exact-value lookup; `created_at DESC` supports retrieving the most recent records in order within the chosen `tenant_id` and `status`. When only 50 rows are needed, the database has a chance to stop early. Even so, index usage still depends on the data and actual execution plan.

That index is not necessarily optimal for a query that **filters only by tenant and sorts by date**, because `status` sits between `tenant_id` and `created_at`. If the following query is run frequently, `(tenant_id, created_at DESC)` is another candidate to consider:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 50;
```

When there is a particularly frequent need to view only cancelled orders, PostgreSQL also supports a **partial index**:

```sql
CREATE INDEX idx_orders_cancelled_by_tenant_date
    ON orders (tenant_id, created_at DESC)
    WHERE status = 'CANCELLED';
```

This index holds rows matching `status = 'CANCELLED'`, so it can be smaller than a full index if that status is rare. However, it applies only when the optimizer can prove the query condition implies the partial index predicate. With a prepared statement containing `status = ?`, especially when the database picks a **generic plan**, you cannot assume the `CANCELLED`-only index will always be chosen.

**Do not create all three indexes at once merely because they appear in examples.** Every index consumes space, raises `INSERT`, `UPDATE`, and `DELETE` costs, and needs maintenance. Select the smallest set of indexes that covers measured critical queries.

| Query pattern | Data to inspect | Evaluation direction |
| --- | --- | --- |
| `status = 'SHIPPED'` | Whether it makes up most of the table | Sequential scan may be more sensible than probing an index and fetching very many rows |
| `status = 'CANCELLED'` | Cancellation ratio and returned row count | Single-column index or partial index may be worth testing |
| `tenant_id = ? AND status = ?` | Skew across tenants; correlation between both columns | Inspect composite index, multi-column statistics, and `EXPLAIN` across multiple parameter values |
| `tenant_id = ? ORDER BY created_at DESC LIMIT 50` | Orders per tenant; data ordering | Consider `(tenant_id, created_at DESC)` to filter and fetch rows in order |
| `created_at >= ? AND created_at < ?` | Percentage of data in the target range | Inspect range statistics and benefit of a time-based index |

## 7. Connecting to the Persistence Layer in Java

A repository using JDBC may pass the exact same SQL for a large tenant and a small tenant, or for `SHIPPED` and `CANCELLED`:

```java
String sql = """
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = ? AND status = ?
    ORDER BY created_at DESC
    LIMIT ?
    """;

List<Long> orderIds = new ArrayList<>();
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, tenantId);
    statement.setString(2, status);
    statement.setInt(3, pageSize);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            orderIds.add(rs.getLong("id"));
        }
    }
}
```

Parameterization passes values safely and enables statement reuse. However, **the same SQL does not mean every parameter value has the same selectivity**. Depending on the DBMS and plan-caching mechanism, a parameterized query may use a custom plan per value or a generic plan. Therefore, when observing large latency variance across tenants or statuses, analyze the plan using **common values, rare values, and high-volume tenants**, rather than testing only one "typical" parameter set.

ORMs do not change this principle: inspect the actual SQL emitted by the ORM, including joins, filter conditions, sorting, pagination, and conditions injected automatically for tenants or data security.

A related detail is **index usability of filter expressions**. For example:

```sql
-- Can make it hard to use a standard B-tree index on created_at
-- when the column is transformed by a function:
SELECT id FROM orders WHERE DATE(created_at) = DATE '2026-11-22';

-- Usually easier to leverage a range condition on created_at:
SELECT id
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-22 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-23 00:00:00+07';
```

The two forms are equivalent only when the **time zone interpretation of `DATE(created_at)`** matches the intended `+07` range; if the session uses a different time zone, adjust explicitly. This example shows that evaluating selectivity must go hand in hand with how SQL predicates are expressed.

## 8. Evaluation Workflow Before Adding an Index

1. **Capture real queries** and latency targets: SQL, common parameter sets, `ORDER BY`, `LIMIT`, returned row counts, and call frequency.
2. **Measure data distribution** on a representative environment: total rows, NDV, frequency of common/rare values, `NULL` fraction, per-tenant and over-time data.
3. **Read the current plan** with `EXPLAIN`; when safe and appropriate, use `EXPLAIN ANALYZE` to compare estimated vs. actual rows.
4. **Check statistics** before concluding an index is missing. If statistics are stale, refresh them and re-evaluate the plan.
5. **Test candidate indexes** on representative data and load, comparing query duration, pages accessed, write cost, and added storage.
6. **Test across multiple segments**: large/small tenants, common/rare statuses, hot/cold time windows. Re-monitor as data grows or distributions shift.

### Self-Check

**Question 1.** The `status` column has NDV = 4. Is that sufficient grounds to declare an index on this column useless?

**Answer hint:** No. If one status is rare and frequently queried, an index can still be useful; `ORDER BY`, `LIMIT`, selected column count, and table access cost also factor into the decision.

**Question 2.** The optimizer predicts 50 rows for `tenant_id = 42 AND status = 'CANCELLED'`, whereas actual rows are 1,500. What could cause this?

**Answer hint:** The two predicates are correlated: tenant `42` has an above-average cancellation rate. Check per-tenant distribution, statistics freshness, and multi-column statistics options; then re-measure the plan.

**Question 3.** Why should we avoid indexing every column that appears in `WHERE`?

**Answer hint:** Indexes raise write and storage costs; many queries need composite indexes to both filter and sort; and a predicate returning most of the table may still be served better by a sequential scan. Decisions must rest on actual distribution and queries.

**Key takeaway:** Selectivity is a property of **a predicate over the current data distribution**, not a fixed label attached to a column name. Understanding distributions, measuring gaps between estimated and actual rows, and confirming with query plans are how to make sound indexing decisions for the persistence layer.
