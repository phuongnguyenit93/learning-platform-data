# What an Index Is and Why It Reduces Lookup Cost

## Lesson Objectives

After completing this lesson, learners will be able to:

1. Explain what an **index** is and distinguish it from the data stored in a table.
2. Describe why an organized lookup structure helps avoid reading many unrelated rows.
3. Trace how a B-tree index supports equality conditions, range conditions, and sorting.
4. Recognize when the query optimizer may choose a table scan instead of using an index.
5. Create, inspect, and evaluate an index suitable for a common query in a Java application.

This lesson belongs to the **Indexes** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. This module places indexes within the broader problem of durable persistence: data model design, schemas, queries, transactions, isolation, concurrency control, and the Java persistence boundary, while also addressing connection failures, schema evolution, security, backups, and performance. Understanding indexes helps evaluate a query by the amount of work the database must perform, rather than simply looking at the length of the SQL statement.

## 1. The Problem: Finding a Few Rows Among Many

Suppose the `orders` table stores millions of orders. An API needs to retrieve the 30 most recent orders for a customer belonging to a specific tenant:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 9001
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

Without an appropriate access path, the database management system (DBMS) may have to read many data pages of the table, check each row, keep the rows that satisfy the condition, and then sort them to find the 30 most recent rows. This read method is called a **sequential scan** (or *table scan* depending on the DBMS).

A large table typically resides across many **pages/blocks** on the storage device; PostgreSQL commonly uses 8 KiB pages by default. Because I/O, record processing, and data transfer have costs, reading thousands or millions of pages just to retrieve a few dozen rows is something we want to avoid.

**An index creates an alternative lookup path**, allowing the DBMS to quickly locate matching keys and read only the necessary parts. Similar to a term index in a book, a reader looks up a keyword and turns to the pages with relevant content rather than flipping through the entire book. This analogy is useful for visualization, but a database index is a physical structure maintained by the DBMS and used in the query execution plan.

## 2. What Is an Index?

An **index** is an auxiliary data structure built on one or more columns or expressions, helping the DBMS locate, filter, or traverse data in an order useful for queries.

A simple conceptual model:

| Component | Role |
| --- | --- |
| Data table | Stores rows and business attribute values |
| Index key | Value that the DBMS uses to search or compare, such as `tenant_id`, `created_at` |
| Row location/pointer | Information that helps the DBMS find related data in the table, or find the record key depending on the engine design |
| Index pages and structure | Organizes keys for fast lookup without scanning all rows |
| Query planner/optimizer | Chooses between a table scan, index lookup, or another plan based on cost estimates |

In PostgreSQL, B-tree index entries typically associate keys with a **TID** (the location of the row version in the heap). With MySQL's InnoDB, a table is typically organized by the **clustered index** of the primary key; secondary indexes carry the primary key value to look up the row. Therefore, how an index leads to the actual data differs across engines.

An index does not replace the table by default. When a query needs values not available in the index, the database still has to read the record from the table (or corresponding underlying storage structure). Some access paths can read directly from the index when conditions are met; this is an additional optimization, not a mandatory property of every index.

### 2.1. An Index Is Not a Sorted Copy of the Entire Table

For example, when creating:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
~~~

The DBMS maintains a structure to locate `customer_id`. This index does not automatically store every column such as `total_amount`, `status`, or `shipping_address`. If those columns are needed, the query may have to fetch additional data from the base table.

An index also does not imply that rows in the table are physically stored in key order. In PostgreSQL, the B-tree index and the heap are two separate structures; the table can still reside on non-contiguous data pages.

### 2.2. Primary Key, UNIQUE, and Indexes

In PostgreSQL, declaring a `PRIMARY KEY` or `UNIQUE` constraint is normally backed by a unique B-tree index (except for variants/special cases supported by the DBMS). This index serves two roles: supporting access and enforcing data integrity constraints.

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(14, 2) NOT NULL,
    status       TEXT NOT NULL
);
~~~

In PostgreSQL, `id` already has a lookup path thanks to the primary key; there is no need to create an identical duplicate index on `(id)`. By contrast, an index on `(tenant_id, customer_id, created_at)` addresses a different query pattern. **Lookup indexes and business constraints must not be conflated**: do not drop an index enforcing a unique key simply because it appears to be rarely used by `SELECT` queries.

## 3. How Does a B-tree Help Searching?

A B-tree is a common index structure in relational database systems, well-suited for equality comparisons, range comparisons, and many sorting operations. Keys are kept in sorted order. Each internal page contains routing information to decide which branch to follow next; leaf pages contain entries associated with the keys.

The diagram below illustrates the principle and does not represent the exact format of a PostgreSQL page:

~~~text
                  [40 | 80]              <- root page
                  /   |   \
                 /    |    \
            [10,25] [50,65] [90,110]     <- key ranges in leaf pages
               |       |       |
              row     row     row
            location location location
~~~

To find key `65`, the DBMS uses the information in the root page to select the branch containing the appropriate value range, and then locates the corresponding entry in the leaf range; it does not have to sequentially scan keys `10`, `25`, and `50` before it.

Because an index page can hold many keys and link to many child pages, the tree typically has a high **fan-out** and few levels even when the table has many rows.

Conceptually, the cost of finding a key position in a balanced B-tree grows roughly as `O(log_B N)`, where `B` is the effective branching factor per page and `N` is the number of entries. If `K` results need to be returned, there is also the cost of traversing the matching entries and potentially reading the data pages containing the rows. This formula describes **structural steps**, not a latency guarantee in milliseconds: caching, random access, number of matching rows, MVCC, partitioning, and server load all affect real-world execution time.

### 3.1. Three Query Patterns B-trees Commonly Support Well

**Equality comparisons**, especially when few rows match:

~~~sql
SELECT id, tenant_id, customer_id
FROM orders
WHERE id = 13579;
~~~

If `id` is the primary key, the DBMS has a direct lookup path rather than scanning the entire table. Searching for a nonexistent key can also finish after checking the appropriate index region.

**Range comparisons**, because keys in the same range lie close together in index order:

~~~sql
SELECT id, created_at
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

An index with a matching prefix on `created_at` can help find the start of the range and then scan the relevant portion. This query can still perform a table scan if the range covers most of the data.

**Sorting combined with limiting results**, especially when the index key order matches the desired output order:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = 42
  AND customer_id = 9001
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

With an index in the right key order, the DBMS can locate the customer's range and take the first entries in chronological order, avoiding sorting a huge number of rows only to discard most of the results.

## 4. Practical Example: Designing an Access Path for a Java API

Here is a composite B-tree index for the query fetching recent orders:

~~~sql
CREATE INDEX idx_orders_tenant_customer_created_id
ON orders (tenant_id, customer_id, created_at DESC, id DESC);
~~~

Rationale for this ordering:

1. `tenant_id` is the data boundary: all API queries are scoped by tenant.
2. `customer_id` further narrows within the tenant using an equality comparison.
3. `created_at DESC` matches the requirement to fetch the newest orders first.
4. `id DESC` provides a deterministic order when multiple orders share the same `created_at`, which is suitable for stable pagination.

Note: the order `tenant_id, customer_id` in two equality conditions may yield similarly good results for **this specific query**, but behaves differently for queries filtering on only one of the two columns. There is no single column order optimal for every workload.

### 4.1. Query Execution Path

With the index above, a likely plan is:

~~~text
API / repository
      |
      v
WHERE tenant_id = ? AND customer_id = ?
      |
      v
Locate matching key range in the B-tree
      |
      v
Traverse in (created_at DESC, id DESC) order
      |
      v
Fetch needed row data from the table
      |
      v
Stop at 30 results / return to Java
~~~

The main saving: the DBMS can potentially **avoid scanning all orders of the tenant and avoid sorting all orders of the customer**. However, it still has to read index pages, check row visibility, and possibly read data from the heap.

If the table only has a few hundred rows, or the query retrieves most of the table, a table scan may be faster. **The database decides whether to use an index** via the execution plan; the `CREATE INDEX` command itself does not force every `SELECT` to use it.

### 4.2. Data Volume and Selectivity

**Selectivity** reflects how narrowly a filter condition reduces the dataset. Intuitively:

`Match ratio = rows satisfying WHERE / total rows`

Assume **illustrative data** where a table has 5 million orders:

- `WHERE id = 13579` matches at most one row, very well suited for an exact primary key lookup.
- `WHERE customer_id = 9001 AND tenant_id = 42` matches only a few hundred rows: an index on the right columns can provide substantial benefit.
- `WHERE status = 'PAID'` matches 4 million rows: the DBMS usually has to process most of the table, so a single-column index on `status` may not be worth using for this query.

Selectivity is not merely the number of distinct values in a column. Real-world distributions can be skewed: a large tenant may have millions of orders while a small tenant has only a few. Both **statistical estimates** and actual returned row counts must be checked.

### 4.3. Example of How Column Order Makes a Difference

With the index:

~~~sql
ON orders (tenant_id, customer_id, created_at DESC, id DESC)
~~~

the query patterns to consider are:

| Query pattern | Ability to leverage the index |
| --- | --- |
| `tenant_id = ? AND customer_id = ?` | Can perform a very suitable key-range lookup |
| Adding `ORDER BY created_at DESC, id DESC LIMIT 30` | Can avoid a sort and stop after few results |
| Only `tenant_id = ?` | Can use the leading prefix, but needs to read across many customer ranges |
| Only `customer_id = ?` | Missing the leading prefix key `tenant_id`; search benefit is usually limited |
| Only filtering `total_amount > ?` | Not a key of this index |

The table describes **tendencies**, not rigid rules for every DBMS, table size, or plan. Some optimizers can combine multiple indexes or choose different scan types.

## 5. What Costs Does the DBMS Consider When Choosing an Index?

To return results, the DBMS must estimate the total work of multiple alternatives:

- **Sequential Scan:** reads the table pages and filters row by row. Beneficial when the table is small, when a large portion of rows match, or when sequential reading is efficient.
- **Index Scan:** looks up keys in the index and follows entries pointing to rows in the table. Beneficial when the number of rows to access is sufficiently small or the index provides the desired order.
- **Bitmap Index/Heap Scan** (PostgreSQL): collects row locations from the index and then accesses heap pages in a way that reduces some random access.
- **Index Only Scan** (PostgreSQL): can return results mainly from the index when all required columns are provided by the index; still subject to MVCC row version visibility rules.

Actual cost includes reading pages from memory or disk, CPU filtering and comparisons, accessing the table to retrieve missing columns, sorting, transferring results to the application, and the number of rows to return.

For example, when a query returns 80% of the rows, going through an index and then reading many table pages can cost more than scanning the table sequentially. Conversely, when a query returns 30 out of millions of rows, an indexed lookup path can save a great deal of work.

**An index reduces lookup cost when it reduces the total number of pages or total operations the execution plan must perform.** Observing reduced time in a single run is not sufficient evidence: the second run may be faster simply because the data is already cached.

## 6. Using EXPLAIN to Observe Instead of Guessing

The following example is for **PostgreSQL**. Before adding a dedicated index, record the query's plan:

~~~sql
ANALYZE orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 9001
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

Then create the index proposed in section 4 and re-run the query on equivalent data:

~~~sql
CREATE INDEX idx_orders_tenant_customer_created_id
ON orders (tenant_id, customer_id, created_at DESC, id DESC);

ANALYZE orders;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 9001
ORDER BY created_at DESC, id DESC
LIMIT 30;
~~~

The `EXPLAIN (ANALYZE, BUFFERS)` command actually **executes the query**, reporting the plan and measured metrics. In the output, focus on:

| Information | How to read |
| --- | --- |
| `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, `Index Only Scan` | Which read path the database chose |
| `Index Cond` | Which condition is actually used to look up index keys |
| `Filter` | Which condition is additionally checked after fetching candidates |
| Estimated `rows` and `actual rows` | Check discrepancies between statistics and reality |
| `Buffers: shared hit/read` | Pages already in cache or needing to be read into buffers |
| `Sort` | Whether a sort step is still required |
| `Execution Time` | Execution time of this specific run; not yet representative of real load |

A hypothetical result might change from a table scan plus sort to an `Index Scan using idx_orders_tenant_customer_created_id` without a sort. This only happens if the planner estimates the index is cheaper. Never fabricate a fake `EXPLAIN` output and treat it as measured evidence.

In particular, `total_amount` is not in the sample index, so PostgreSQL usually needs to look up the row version in the heap to retrieve this column. To consider `Index Only Scan`, one must examine the returned columns and MVCC visibility mechanics; simply selecting fewer columns does not guarantee eliminating heap reads.

### 6.1. Reading Metrics and Measurement Context

Do not evaluate on a nearly empty table. A reliable test should have:

1. Data with scale, tenant distribution, orders per customer, and update patterns close to production.
2. The same query and same parameters, measured multiple times under cold/warm cache; avoid comparing non-equivalent scenarios.
3. Metrics: SQL/API p50/p95/p99 latency, pages read, CPU, read throughput, and write metrics.
4. Additional evaluation of `INSERT`, `UPDATE`, `DELETE` impact and storage size because every new index must be stored and maintained.

For production, `EXPLAIN ANALYZE` on data-modifying statements can have real side effects. Control side effects when measuring write statements; the `SELECT` example in this lesson is read-only.

## 7. Connecting to the Persistence Boundary in Java

An efficient read path requires the SQL emitted by the repository/DAO to **align with the index structure**. A query with a good index can still be expensive if the application reads too many records, uses `SELECT *` unnecessarily, or generates hundreds of small N+1 queries.

JDBC example using `DataSource` and parameterization:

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

public final class OrderRepository {
    public record RecentOrder(long id, Instant createdAt,
                              BigDecimal totalAmount) {}

    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<RecentOrder> findRecent(
            long tenantId, long customerId, int requestedLimit)
            throws SQLException {

        int limit = Math.max(1, Math.min(requestedLimit, 100));
        String sql = """
            SELECT id, created_at, total_amount
            FROM orders
            WHERE tenant_id = ?
              AND customer_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<RecentOrder> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setLong(2, customerId);
            statement.setInt(3, limit);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(new RecentOrder(
                        rs.getLong("id"),
                        rs.getTimestamp("created_at").toInstant(),
                        rs.getBigDecimal("total_amount")));
                }
            }
        }
        return result;
    }
}
~~~

The example uses Java 17 syntax. `PreparedStatement` passes values as parameters and avoids concatenating untrusted data into the SQL statement. Limiting results keeps the application from reading too many rows; the `created_at DESC, id DESC` ordering matches the index order.

However, **the `tenant_id` condition in SQL does not by itself verify access permissions**. The application layer must still verify that the caller is authorized to view the respective tenant and customer, or use an appropriate authorization/row-level security mechanism. An index only optimizes how data is accessed.

For applications using an ORM such as JPA/Hibernate, the SQL **actually emitted** determines which index is useful. Inspect the SQL and parameters in controlled logs/traces, then analyze the plan at the database. Do not infer behavior solely from method names like `findRecentOrders()` or Java property names.

## 8. Cases Where Creating an Index May Not Make a Query Faster

### 8.1. Queries Fetching Too Many Rows

If a report retrieves the majority of rows in a table, the cost of accessing individual rows through an index can exceed a sequential scan. When a filter condition still matches millions of rows, **low selectivity** diminishes the benefit of an index.

### 8.2. Columns Transformed in Filter Conditions

For example:

~~~sql
SELECT id
FROM orders
WHERE DATE(created_at) = DATE '2026-11-22';
~~~

With an ordinary B-tree index on `created_at`, applying a function to the column can make it difficult for the DBMS to use a direct range condition on the key. In PostgreSQL, the condition can be written as a time range instead of casting every row:

~~~sql
SELECT id
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-11-22 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-23 00:00:00+00';
~~~

The two queries are equivalent only once the business time zone and the conversion from `TIMESTAMPTZ` to date are properly established. The second example filters a **UTC day**. If the business uses Vietnam's day, time boundaries must be constructed in `Asia/Ho_Chi_Minh` and converted accurately. Avoid changing SQL syntax in ways that alter semantics.

If frequent lookups by an expression's result are needed, an **expression index** may be appropriate in PostgreSQL; its separate costs must be measured and weighed.

### 8.3. Index Lacking the Right Prefix or Sort Order

Having an index on `(tenant_id, customer_id, created_at)` does not mean a query filtering only on `created_at` will be fast. Only a key order matching the equality conditions, range conditions, and sorting of the specific workload yields the benefit.

### 8.4. Small Tables, Stale Statistics, or Skewed Distributions

The DBMS can scan a small table in very few pages, faster than an index lookup. Or it may misestimate row counts due to stale statistics, leading to a suboptimal plan. Run `ANALYZE`, check `estimated rows` against `actual rows`, and test tenant values of different sizes.

### 8.5. Search Patterns Unsuitable for B-tree

Substring conditions like `LIKE '%abc%'` are usually not served efficiently by a standard B-tree over the full string. Full-text search, JSONB, spatial search, or approximate matching may require specialized index types depending on the engine, such as GIN or GiST in PostgreSQL. Choose the structure based on **query operators**, not only data types.

## 9. Indexes Also Carry Maintenance Costs

An index reduces read work for certain queries, at the expense of:

- **INSERT** may add an entry to the index.
- **UPDATE** may require updating the corresponding entry if the involved key/index changes.
- **DELETE** leads to handling index entries according to the engine's versioning and cleanup mechanisms.
- **Storage** grows due to index pages, WAL/redo records, and backup/restore overhead.
- **Buffer cache** must be shared between table pages and index pages.

The exact cost depends on the engine, number/type of indexes, data, and transaction structure. Therefore, do not index every column. Prioritize queries with high frequency or critical SLOs, and **measure both the read path and the write path**. This topic is explored further in the lesson on trade-offs among read speed, write speed, and storage.

During schema upgrades, adding an index on a large table can take time, consume resources, and affect transactions; PostgreSQL supports `CREATE INDEX CONCURRENTLY` for many cases where write blocking must be minimized, though it has its own usage conditions. A new index is a migration change that must be tested and monitored like any other persistence change.

## 10. Process for Choosing and Verifying an Index

Apply these steps in order:

1. **Select important queries** from APIs or query logs, including actual SQL, parameter values, frequency, returned row counts, and SLOs.
2. **Inspect the current plan**, especially table scans, filters, sorts, estimated/actual row counts, and buffer I/O.
3. **Propose index keys**, starting from discriminating equality conditions / appropriate prefixes, then considering ranges, `ORDER BY`, `LIMIT`, and related queries.
4. **Test on representative data**, comparing plans and measuring p95/p99, buffers, CPU/I/O resources, write costs, and storage size.
5. **Deploy via controlled migration**, monitor post-deployment latency, and confirm no regression on other queries or constraints.
6. **Re-evaluate periodically** as data, business rules, or query shapes evolve; do not decide to drop an index based solely on short-term usage statistics.

Distinguish two questions: "Does the index **exist**?" and "Does the query plan **use the index beneficially**?" The second question requires an execution plan and measurements.

## 11. Self-Check

**Question 1.** Why can a query fetching a single order by primary key be fast on a table with millions of rows?

*Answer hint:* The lookup path on the primary key can quickly locate the key range and identify the row to read. The number of pages/keys traversed is far smaller than a full table scan, though actual time still depends on caching and storage layout.

**Question 2.** Can an index `(tenant_id, customer_id, created_at DESC)` help the query `WHERE customer_id = ? ORDER BY created_at DESC LIMIT 20` as well as a query that also includes `tenant_id = ?`?

*Answer hint:* Usually no, because it lacks the leading prefix condition on `tenant_id`. Measure and consider another index if customer-only queries are frequent; at the same time, never remove the tenant condition if it is required for correctness and access control.

**Question 3.** Why is a query using `Seq Scan` not necessarily a bug?

*Answer hint:* If the table is small or the query needs most of the rows, a sequential scan may be the cheapest plan. An index is an access option, not an end in itself.

**Hands-on exercise.** Given the `orders` table in section 2, propose an index for the query `WHERE tenant_id = ? AND customer_id = ? ORDER BY created_at DESC, id DESC LIMIT 30`. Then use `EXPLAIN (ANALYZE, BUFFERS)` to compare on sufficiently large data. Record row counts, plan, buffers, execution time, and the index's impact on storage size. Repeat with a small tenant and a tenant with a very large number of orders to see whether the results differ.

## Key Takeaways

**An index is a structured access path that helps the DBMS find needed rows without scanning all data.** B-trees are useful for many equality, range, and sort queries, but their benefit depends on filter predicates, column order, matching row counts, storage structure, and execution plan. When designing persistence for Java, treat indexes as part of query and schema design: understand the mechanism, test on a real workload, and measure results before deploying.
