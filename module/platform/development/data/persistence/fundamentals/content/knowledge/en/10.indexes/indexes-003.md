# Full Table Scans vs. Index Access

In a durable persistence system, the same SQL query can be executed in multiple ways: reading the table's data pages sequentially, or probing an index structure to identify which rows to fetch. This difference directly affects latency, I/O volume, buffer cache behavior, and the concurrency capacity of a Java application. Having an index **does not mean** the database will use it, and using an index is **not automatically faster** than a full table scan.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the mechanics of a `full table scan` (`sequential scan`) and access via an index (`index scan`).
- Compare the cost of sequential reading with the cost of probing an index and then fetching data rows.
- Identify when the query optimizer has valid reasons to choose a full table scan even when an index already exists.
- Read key signals in PostgreSQL `EXPLAIN` plans, then verify them with measured metrics.
- Propose suitable indexes for queries from a Java application's persistence layer without excessively trading off write performance.

## 1. Two Paths to Find Data

Suppose a sales system stores orders in an `orders` table. A Java API needs the 20 most recent orders of a customer, while an end-of-day report needs to process almost all paid orders.

Both needs read from the same table but differ in **the fraction of rows needed**, **output ordering**, and **the number of data pages that must be accessed**. The optimizer (`query optimizer`) weighs these factors to pick an *access path*.

### 1.1. Full Table Scan: Read Data, Then Filter

With a full table scan, the DBMS reads the table's data pages, evaluates the `WHERE` condition against the read rows, and returns only rows satisfying the condition.

~~~text
orders table on disk / in buffer cache
[Page 1][Page 2][Page 3] ... [Page N]
    |       |       |           |
    +-------+-------+-----------+
         read and check WHERE
                  |
             matching rows
~~~

For example:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

If nearly all orders have status `'PAID'`, reading the table in one pass can be cheaper than probing an index and repeatedly jumping back to the table to fetch individual rows.

**Key points:**

- The word "full" describes the *access path*: the database must examine most or all pages of the table. It does **not** mean all rows are returned.
- Sequential reading typically makes good use of read-ahead, caching, and batched I/O. Full table scans can also be parallelized across multiple worker processes.
- For very small tables, the startup and traversal overhead of an index can exceed simply reading a few pages directly.
- In PostgreSQL, the corresponding operator is typically named `Seq Scan` or `Parallel Seq Scan`. Naming and physical organization differ across DBMSs.

### 1.2. Index Access: Locate First, Fetch Data Later

A B-tree index typically organizes search keys in a multi-level structure, from the root node down to leaf pages. Leaf pages contain keys and row-locating information, or the needed data itself depending on index type and DBMS.

~~~text
                  B-tree Index
                     [root]
                    /      \
              [branch]    [branch]
               /    \      /    \
            [leaf] [leaf] [leaf] [leaf]
                     |
              locate matching rows
                     |
                 orders table
                [data pages]
~~~

When finding a customer's orders, the DBMS can:

1. Traverse the tree to the key region `customer_id = 4242`.
2. Read the index entries belonging to that customer.
3. Access rows in the table if the returned columns are not all present in the index, or if row visibility must be verified.
4. Stop after finding 20 rows if the filter condition and index order permit.

This path is usually advantageous when the number of rows to fetch is small. However, if matching rows are scattered across many table pages, accessing data at disjoint locations (`random access`) can cost more than a single sequential pass.

**Terminology note:** `index scan` does not guarantee that only a few index entries are read. A plan may scan a very long range, or even nearly the entire index. What matters is the *amount of data actually touched*, not merely the operator name.

### 1.3. Access Path Selection Diagram

~~~mermaid
flowchart TD
    A["SQL query and parameters"] --> B["Optimizer estimates rows, I/O, CPU, ordering"]
    B --> C{"Estimated cheaper access path?"}
    C -->|"Read table"| D["Sequential / full table scan"]
    C -->|"Probe index"| E["Index scan / index-only / bitmap"]
    D --> F["Filter, sort, return results"]
    E --> F
    F --> G["Java persistence layer receives data"]
~~~

The diagram illustrates the principle of choosing by *estimated cost*. The concrete plan depends on the DBMS, existing indexes, statistics, and data at execution time.

## 2. Cost Comparison: Why "Using an Index" Isn't Necessarily Fast

Suppose a table has `N` rows and a query returns `k` rows. Selectivity (in the sense of match fraction) is:

~~~text
match ratio = k / N
~~~

For instance, in a table of 10 million orders where one customer owns only 50 orders, the match ratio is very low. Conversely, if 9 million orders have status `'PAID'`, the match ratio is very high.

At an intuitive level:

- **Table scan:** cost comes primarily from reading table pages and evaluating predicates on rows.
- **Index access:** cost consists of probing/scanning the index **plus** reading the required table pages; table reads may be reduced if the index already holds sufficient data.
- **Returning few rows is not always cheap:** a condition may match few rows yet still require scanning the entire table if no efficient access path exists.
- **Returning many rows is not always expensive:** rows packed together and read sequentially can save I/O.

One can picture the complexity of a full-table filter pass as roughly `O(N)` in rows, whereas a B-tree lookup has a key-search component of roughly `O(log N)` followed by reading matching entries. **This is only an algorithmic intuition**; actual runtime is heavily influenced by page counts, caching, row placement distribution, CPU, and result-delivery overhead. Never use this complexity expression to deduce a fixed index-selection threshold.

| Criterion | Full table scan | Index access |
|---|---|---|
| Primary read path | Table data pages | Index pages, potentially plus table pages |
| Usually beneficial when | Small table; reading most of the data; low-selectivity filter | Highly selective predicate; queries finding a few rows; `ORDER BY ... LIMIT` matching index order |
| I/O pattern | Typically sequential, leverages read-ahead | Can incur many scattered table accesses |
| Sorting | May require a `Sort` step | May avoid `Sort` if the index provides the right order |
| Write maintenance cost | Adds no index update cost for the scan path | The index itself must be maintained on `INSERT`, `UPDATE`, `DELETE` |
| Misinterpretation risk | Seeing `Seq Scan` and concluding the query is buggy | Seeing `Index Scan` and concluding the query is already optimal |

There is no universal rule like "if a query returns under 10% of the data, it always uses an index." The actual crossover threshold varies with row width, pages to read, data layout, DBMS, buffer cache, and storage hardware.

## 3. Hands-on Example With PostgreSQL

This section uses **PostgreSQL syntax** to observe both access paths. Other DBMSs have their own tools and operator names, though the principles still apply. Run experiments on a test database with sufficiently large data and a representative distribution; never deduce performance from a table with only a few dozen rows.

### 3.1. Schema and Query to Optimize

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    placed_at    TIMESTAMPTZ NOT NULL,
    status       TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

-- Assume a large volume of test orders has been loaded afterward.
ANALYZE orders;
~~~

API fetching the 20 most recent orders for customer 4242:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, placed_at, total_amount
FROM orders
WHERE customer_id = 4242
ORDER BY placed_at DESC, id DESC
LIMIT 20;
~~~

Before creating an index on `customer_id`, the plan may need to read the entire table and then sort, or use a parallel scan plan. The primary key index on `id` **does not automatically help** filter efficiently by `customer_id`.

Create an index matching the predicate and sort order:

~~~sql
CREATE INDEX idx_orders_customer_time_id
    ON orders (customer_id, placed_at DESC, id DESC);

ANALYZE orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, placed_at, total_amount
FROM orders
WHERE customer_id = 4242
ORDER BY placed_at DESC, id DESC
LIMIT 20;
~~~

With an appropriate data distribution, PostgreSQL may choose a plan with the simplified shape:

~~~text
Limit
  -> Index Scan using idx_orders_customer_time_id on orders
       Index Cond: (customer_id = 4242)
~~~

This is an **illustration of plan shape**, not a measured result or guarantee that PostgreSQL will always pick this plan. The index helps locate one customer's order region in descending time order; `LIMIT 20` allows early termination. Because `total_amount` is not in this index, the `Index Scan` plan may have to fetch rows from the table.

The `id` column is placed at the end of the index key to establish deterministic ordering when multiple orders share the same `placed_at`. For cursor-based pagination (`keyset pagination`), the same key order can be used:

~~~sql
SELECT id, placed_at, total_amount
FROM orders
WHERE customer_id = 4242
  AND (placed_at, id) < (
      TIMESTAMPTZ '2026-11-20 10:00:00+07',
      900001
  )
ORDER BY placed_at DESC, id DESC
LIMIT 20;
~~~

The example assumes the time–ID pair in the predicate is the last key from the previous page. The cursor condition must match the API's sort rules and filter scope exactly.

### 3.2. When an Index Exists, a Full Table Scan Can Still Be Better

Consider a report reading all orders with status `'PAID'`. Suppose `'PAID'` accounts for roughly 90% of the table:

~~~sql
CREATE INDEX idx_orders_status ON orders (status);
ANALYZE orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

A reasonable plan in this scenario may be:

~~~text
Seq Scan on orders
  Filter: (status = 'PAID'::text)
~~~

Because the query needs nearly every row and every column, using the `status` index could lead to very many table row fetches. Scanning table pages in a single pass can be less expensive. Creating `idx_orders_status` does not force the optimizer to pick the index.

The index on `status` here is for **experimentation**. In a real design, keep it only if enough queries benefit to outweigh storage and update costs—such as searching for a rare status, depending on data distribution.

### 3.3. Reading Execution Plans Properly

In PostgreSQL, pay attention to these fields:

| `EXPLAIN` indicator | Interpretation and questions to ask |
|---|---|
| `Seq Scan` / `Parallel Seq Scan` | The table is scanned; does the result need many rows or is a suitable index missing? |
| `Index Scan` | Probes the index and may fetch rows from the table; how many table pages are actually accessed? |
| `Index Only Scan` | Required columns can be read from the index; are there `Heap Fetches` due to row visibility checks? |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collects row locations via index then reads table pages in batches; often an intermediate strategy when moderately many rows match |
| `Index Cond` | Condition used to bound the portion of the index that must be scanned |
| `Filter` / `Rows Removed by Filter` | Condition/rows still evaluated after the access path; is too much data being read? |
| `Sort` | Is there a separate sort step? How much time/memory does it consume? |
| `cost=... rows=...` | Planner estimates, **not** milliseconds; do estimated rows diverge sharply from actual rows? |
| `actual time=... rows=... loops=...` | Measured during execution with `ANALYZE`; metrics are usually reported per iteration, so watch `loops` |
| `Buffers: shared hit/read` | Buffer pages touched/loaded into shared memory; `shared read` does not automatically equal a physical disk read |

`EXPLAIN` without `ANALYZE` produces only an **estimated** plan. `EXPLAIN (ANALYZE, BUFFERS)` **actually runs the query** to measure timing and buffers; for data-modifying statements, it can also alter data. Use only in an appropriate environment and at an appropriate time. Measured queries can also appear slow due to cold cache, resource contention, or non-production data distributions.

When evaluating, compare at least: total execution time, pages touched, actual row count, estimation error, and whether a `Sort` occurs. Do not look at an `Index Scan` line in isolation.

## 4. Factors That Cause the Optimizer to Choose Differently From Expectations

### 4.1. Selectivity and Physical Placement of Rows

Two queries both returning 10,000 rows have different costs if:

- The 10,000 rows lie close together on a few data pages.
- The 10,000 rows are scattered across thousands of different pages.

An index containing sorted keys **does not necessarily** mean table data is stored contiguously in that key order. The correlation between key order and physical row location can change after many rounds of inserts, updates, and deletes.

### 4.2. Can the Predicate Use the Index Structure?

With a standard B-tree index on `placed_at`, the optimizer typically leverages a clearly bounded time range well:

~~~sql
-- Usually favorable for a B-tree on placed_at:
WHERE placed_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND placed_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
~~~

Whereas a condition applying a function to the column can prevent using **a standard index on the base column** to narrow the search region:

~~~sql
-- Tends to make a standard B-tree index on placed_at less useful:
WHERE placed_at::date = DATE '2026-11-01'
~~~

Beyond performance, `TIMESTAMPTZ` causes casting to `date` to depend on the session time zone. Day boundaries must be clearly defined per business rules. Some DBMSs support expression indexes for this; never assume such an index already exists.

Similarly, string searches like `LIKE '%abc'` usually cannot use a standard B-tree effectively to find a starting point, whereas prefix searches like `LIKE 'abc%'` can leverage an index depending on data type, collation, and DBMS configuration. Substring searches may require a specialized index type.

### 4.3. Column Order in a Composite Index

With:

~~~sql
CREATE INDEX idx_orders_customer_time_id
    ON orders (customer_id, placed_at DESC, id DESC);
~~~

The query `WHERE customer_id = ? ORDER BY placed_at DESC, id DESC` is a good fit because it filters by the leading column and then uses the order of subsequent columns.

In contrast, a query filtering only on `placed_at` usually **cannot exploit this index as effectively** because it lacks a condition on `customer_id`. Some DBMS versions/engines have special techniques to use an index in certain cases missing the leading column; therefore, check the plan rather than making absolute assumptions.

### 4.4. Queries Fetching Too Many Columns

`SELECT *` can force the database to go back to the table to fetch columns absent from the index. A query needing only a few columns can become a candidate for an `index-only scan` or a covering index (`covering index`).

For example, PostgreSQL offers the `INCLUDE` syntax:

~~~sql
-- Alternative to the previous index if measurements prove it beneficial:
CREATE INDEX idx_orders_customer_time_cover
    ON orders (customer_id, placed_at DESC, id DESC)
    INCLUDE (total_amount);
~~~

This index additionally stores `total_amount` to serve the sample query. However, PostgreSQL's `Index Only Scan` may still need to check table pages to verify MVCC row visibility. Moreover, a covering index is larger and costlier to maintain. **Do not keep two nearly overlapping indexes just because both help reads**; choose using measurements of both read and write load.

### 4.5. Statistics, Parameters, and Changing Data

The optimizer relies on statistics about row counts, value distributions, and correlations to estimate costs. After large data loads or major shifts in value distributions, stale statistics can cause row count estimates to drift. In PostgreSQL, `ANALYZE` updates planner statistics; automatic mechanisms can also perform this depending on configuration.

The same SQL statement with different parameter values may also require different access paths. For instance, `status = 'FAILED'` matches very few rows while `status = 'PAID'` matches the majority. With prepared statements, whether a generic plan or parameter-specific plans are used depends on the DBMS and settings; when analyzing, test with representative parameter values instead of assuming the plan is always identical.

## 5. From SQL Queries to the Java Persistence Layer

Java applications usually access data via JDBC, JPA, or a persistence library. These tools construct and execute queries; **the final physical access path is still chosen by the DBMS**. Thus, performance evaluation must start from the actual SQL sent to the database and its execution plan.

Example of a simple repository using JDBC:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Long> findRecentOrderIds(long customerId) throws SQLException {
        String sql =
            "SELECT id FROM orders " +
            "WHERE customer_id = ? " +
            "ORDER BY placed_at DESC, id DESC " +
            "LIMIT 20";

        List<Long> ids = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    ids.add(rs.getLong("id"));
                }
            }
        }

        return ids;
    }
}
~~~

Here:

- `PreparedStatement` passes typed parameters and avoids concatenating user input directly into SQL. It does not create indexes on its own.
- `WHERE customer_id = ?`, `ORDER BY placed_at DESC, id DESC`, and `LIMIT 20` clearly express the access pattern that a composite index can support.
- `try-with-resources` closes the `ResultSet`, statement, and returns the `Connection` to the pool (if pooled). Proper connection management keeps the application stable, but cannot fix a query reading too many pages.
- With JPA/Hibernate, inspect the actual generated SQL, including filters, `ORDER BY`, page limits, and additional queries. A repository method name is not proof that the database is using an index.

If an API needs 20 rows but Java code loads the entire list and slices the top 20 elements in memory, an index cannot compensate for all the network transfer and object allocation cost. Limit row counts in SQL whenever business rules allow.

## 6. Decision-Making Process for Query Optimization

Do not start with the request "add an index on this column." Start from the concrete query and the work the application is performing:

1. **Identify the requirement:** which API path calls the query, what is the latency target, how many rows are returned, and are sorting or pagination required?
2. **Obtain actual SQL and representative parameters:** note both common and rare values, current data size, and expected growth.
3. **Measure the baseline plan:** inspect `EXPLAIN`, timing, page counts, row counts, `Sort`, and discrepancies between estimated and actual rows.
4. **Analyze candidates:** consider rewriting filter conditions, reducing fetched columns, adding `LIMIT`, adjusting column order in a composite index, or adding a new index.
5. **Re-measure under comparable conditions:** test on representative data and load; compare both warm and cold cache when relevant.
6. **Evaluate total operational cost:** indexes consume storage, build time, update resources, maintenance, and backup time. Check impact on `INSERT`/`UPDATE`/`DELETE` before deploying to production.
7. **Monitor after changes:** track p95/p99 query latency, throughput, page reads, and any degraded queries; revisit as data or schema changes.

| Scenario | Initial analysis direction |
|---|---|
| A customer has a few dozen orders in a multi-million-row table, needing the 20 most recent | Examine an index starting with `customer_id`, followed by sort columns |
| A report needs 90% of rows with many columns | Full table scan may be reasonable; compare actual plans before adding an index |
| A configuration table has a few hundred rows, mostly read in full | Scan cost is tiny; avoid optimizing based solely on seeing `Seq Scan` |
| Date filtering using a function on a timestamp column | Revisit the condition as a time range and verify time zone semantics |
| An index exists, yet the plan estimates very few rows | Check statistics, parameter distribution, and actual data |
| Paginated queries get slower deeper into pages | Consider cursor-based pagination with deterministic ordering and a matching index |

## 7. Applied Exercises

**Exercise 1.** The `orders` table has 5 million rows. An API fetches the 10 newest orders for a customer; a typical customer has only 30 orders. There is no index on `customer_id` yet. Which access path is worth trying first and why?

**Exercise 2.** After creating an index on `status`, PostgreSQL still chooses `Seq Scan` for `SELECT * FROM orders WHERE status = 'PAID'`. `'PAID'` makes up 95% of the table. Is this necessarily an optimizer bug?

**Exercise 3.** A query shows `Index Scan` yet is very slow with high `shared hit/read` page counts. What must you check before concluding the index is effective?

**Exercise 4.** Two queries filter orders placed on 2026-11-01: one uses `placed_at::date`, and the other uses a `TIMESTAMPTZ` range. Why is the second usually better suited to a standard B-tree, and what must be watched regarding time zones?

### Answer Hints

1. Try a composite index on `(customer_id, placed_at DESC, id DESC)` to locate few rows, preserve order, and stop at `LIMIT 10`; verify with `EXPLAIN` and measurements.
2. No. Reading 95% of rows and all columns usually makes sequential scanning cheaper than scattered row lookups through an index. Base the conclusion on measurements and data characteristics.
3. Compare estimated vs. actual rows, table pages touched, rows removed by filter after scanning, selectivity, `Sort`, loop counts, cache conditions, and actual parameters.
4. A time range keeps the column intact as the comparison key, allowing better B-tree range bounding in many cases. Day boundaries must be computed in the business time zone using a half-open interval `[start, next_day)`.

## 8. Key Takeaways

**Full table scans and index access are two data-reading strategies, not fixed quality tiers.** An index pays off when it avoids enough data reads, supports result ordering, or narrows the search effectively. A sequential scan pays off when most of the table must be read or when the table is small. In Java persistence design, clarify query shapes, verify execution plans, measure under representative load, and factor in write and index-maintenance costs. That is how to balance durability, correctness, and long-term performance.
