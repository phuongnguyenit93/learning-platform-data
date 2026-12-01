# Evaluating Indexes for Foreign Keys and Common Joins

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the roles of indexes on the referencing and referenced sides of a foreign-key relationship.
- Recognize when a DBMS automatically creates an index on a foreign-key column and when you must create one manually.
- Choose column order for single-column and composite indexes based on `JOIN`, `WHERE`, `ORDER BY`, and data distribution.
- Evaluate indexes for one-to-one, one-to-many, and many-to-many relationships as well as common join algorithms.
- Use execution plans and load metrics to verify whether an index delivers real benefits or merely increases write overhead.

## 1. Foreign Keys, Joins, and the Role of Indexes

A foreign key (FK) is a constraint ensuring that values in one or more columns of a referencing table match a referenced key in another table, or are `NULL` if permitted. For example, `orders.customer_id` references `customers.customer_id`: every order must belong to a valid customer.

A join (`JOIN`) uses relationships between tables to combine data. A common query might retrieve orders along with customer names:

```sql
SELECT o.order_id, o.created_at, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.created_at >= DATE '2026-01-01';
```

A foreign key enforces data integrity; it does not automatically make joins fast. An index provides an access path to locate matching rows without scanning the entire table when appropriate.

In the relationship above, the primary key or `UNIQUE` constraint on `customers.customer_id` usually already provides an index on the referenced side. The `orders.customer_id` column on the referencing side may need a dedicated index to locate orders by customer, accelerate joins, and support certain delete/update checks on the parent table.

The DATABASE_PERFORMANCE scope requires evaluating indexes based on workload, execution plans, and data access mechanics. Consequently, deciding whether to index an FK must account for join frequency, matching row counts, data distribution, write operations, and actual DBMS behavior.

## 2. Distinguishing the Referenced Side and Referencing Side

Consider two tables:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

- `customers.customer_id` is the referenced (parent) side. The primary key enforces uniqueness and typically has an index to locate a single customer by ID.
- `orders.customer_id` is the referencing (child) side. This column can contain the same value across many rows because one customer can place many orders.

The index on the parent side helps locate a specific parent row. The index on the child side helps locate child rows belonging to a parent. These two access directions serve different operations.

### Why Consider an Index on the Child Side?

An index on `orders.customer_id` can support:

- Finding all orders for a given customer.
- Joining `customers` to `orders` via nested loops when each customer has a moderate number of orders.
- Checking referencing rows when deleting a customer or modifying the referenced key, depending on DBMS and constraint behavior.
- Executing `ON DELETE CASCADE` or `ON UPDATE CASCADE` more efficiently when child rows must be located.

Without a suitable index, the DBMS may have to scan the `orders` table to find rows with matching `customer_id`. On small tables, a scan may still be cheap. On large tables with frequent operations, scan overhead can be substantial.

### Does the DBMS Automatically Create Indexes for Foreign Keys?

Behavior differs across database products:

| DBMS | Typical Behavior for Referencing FK Columns |
| --- | --- |
| PostgreSQL | Creates indexes for referenced keys when needed for `PRIMARY KEY`/`UNIQUE` constraints, but does not automatically index FK columns on referencing tables |
| MySQL InnoDB | Requires a suitable index on the FK side; if none exists, InnoDB may automatically create an index to support the constraint |
| SQL Server | Creates indexes for `PRIMARY KEY`/`UNIQUE` on the referenced side, but does not automatically create indexes on FK columns |
| Oracle | Foreign-key constraints do not automatically create indexes on child-side columns; indexes must be designed per workload |

Always verify against the documentation for your specific version. If InnoDB created an index automatically, check its name, column order, and ability to serve queries before creating another duplicate index.

## 3. Not Every Foreign-Key Column Needs a Single-Column Index

An FK index helps when queries frequently filter, join, or look up child rows by that column. However, blindly adding a single-column index for every FK can increase:

- Storage usage and index pages competing for cache memory.
- CPU and I/O on `INSERT`, `DELETE`, or `UPDATE` affecting FK columns.
- Transaction logging and data synchronization overhead.
- Maintenance time, statistics updates, index rebuilds, or reorganizations.
- Contention on index pages under concurrent writes.

Before creating an index, answer:

1. Is the child table large enough that full table scans become expensive?
2. Which queries use the FK, and how frequently do they execute?
3. How selective are FK values? Does one value typically match a few rows or millions of rows?
4. Does an existing index already start with the FK column or cover the query?
5. Is the write load high enough that adding an index significantly hurts throughput?
6. Does the DBMS need to locate child rows when validating parent `DELETE`/`UPDATE` operations?

An index is not a default obligation merely because a column is declared as an FK. Base the decision on table size, workload, and total cost.

## 4. Choosing Indexes for One-to-Many Joins

A one-to-many relationship typically links one parent row to many child rows—for instance, one customer with many orders.

A query finding orders for one customer:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?;
```

A single-column index on `orders(customer_id)` helps locate the required group of rows. If queries frequently sort by timestamp and fetch only recent orders, a composite index can be more useful:

```sql
CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

For the query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC
LIMIT 20;
```

an index starting with `customer_id` can locate the customer's region, read in chronological order, and stop once 20 rows are retrieved. If `total_amount` is needed and absent from the index, the DBMS may still perform table lookups for matching rows.

In DBMSs supporting included columns, you can consider covering small frequently returned columns. For example, PostgreSQL and SQL Server provide `INCLUDE` syntax; MySQL typically requires adding columns to the index key for covering access. Added columns widen the index and raise write costs, so avoid adding them indiscriminately.

### Joining from Parent to Child

When a query starts with a small set of customers and looks up orders for each customer, the child index on `orders.customer_id` is often the critical access path for a nested loop join.

### Joining from Child to Parent

When a query reads a set of orders and looks up the corresponding customers, the primary key `customers.customer_id` provides fast parent lookups. If the child table is already heavily filtered by date or status, the optimizer may read orders first and then look up customers.

In either direction, indexes must support whichever side serves as the lookup inner input. Two new indexes are unnecessary if the parent's primary key and an existing child index already cover both sides.

## 5. Composite Indexes for Multi-Column Joins

Some relationships use composite foreign keys, or queries join on multiple columns such as tenant and customer ID:

```sql
SELECT o.order_id, o.created_at
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = ?
  AND o.customer_id = ?;
```

If the workload regularly filters and joins on both columns, a composite index `(tenant_id, customer_id)` on the child side can fit well:

```sql
CREATE INDEX ix_orders_tenant_customer
    ON orders (tenant_id, customer_id);
```

Column order in a composite index matters. B-trees typically support predicates on the leftmost prefix effectively. An index `(tenant_id, customer_id)` works for predicates on both columns and usually supports predicates on `tenant_id` alone; it is generally far less effective for queries filtering solely on `customer_id` without `tenant_id`.

Choose column order based on the workload:

- A column used independently across many queries may need to lead.
- Equality predicates are generally placed before range or sort columns, depending on the query.
- If every query always supplies `tenant_id`, putting `tenant_id` first supports logical partitioning and range scoping.
- If a primary query must search by `customer_id` across all tenants, another index starting with `customer_id` or a query redesign may be needed.

Never pick column order solely by highest cardinality. Query frequency, actual filter predicates, data distribution, and `ORDER BY` requirements also determine net benefit.

## 6. Indexes for Many-to-Many Relationships and Junction Tables

Many-to-many relationships are typically modeled with a junction/bridge table—for instance, students enrolling in multiple courses and each course having multiple students:

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
```

The composite primary key `(student_id, course_id)` creates an index supporting lookups of a student's courses and prevents duplicate enrollment pairs. However, this index does not necessarily serve queries traversing in the reverse direction:

```sql
SELECT student_id
FROM enrollments
WHERE course_id = ?;
```

If queries by course are common, consider a reverse-order index:

```sql
CREATE INDEX ix_enrollments_course_student
    ON enrollments (course_id, student_id);
```

This second index can also support joins from `courses` to `enrollments`. If queries also need `enrolled_at`, you can evaluate `(course_id, student_id, enrolled_at)` or another covering option. Keep in mind that every enrollment or unenrollment must maintain both indexes.

For large junction tables, check:

- Common traversal directions: parent A to child, parent B to child, or both.
- Whether key pairs must be unique or whether multiple historical records are allowed over time.
- Fan-out of rows read per parent and hot-key skew.
- Whether existing indexes support required sort orders or pagination.
- Write and delete overhead when updating links.

## 7. Indexes and Join Algorithms

The optimizer can choose among different join algorithms. Indexes heavily influence some algorithms, though not every join needs an index.

### Nested Loop Join

A nested loop typically reads rows one by one from an outer input and looks up matching rows in an inner input. If the outer input is small and the inner input has an index on the join key, the DBMS can perform fast index seeks/lookups.

For example, finding orders for 10 selected customers: an index on `orders(customer_id)` can quickly retrieve each customer's order subset.

If the outer input has millions of rows, repeating index lookups millions of times can be very expensive. In that case, a hash join or scan-based strategy can be cheaper.

### Hash Join

A hash join typically builds a hash table from one input and probes it with the other input on the join key. It is often well suited to large datasets and equality join predicates. An index on the join column is not necessarily used for row-by-row lookups as in a nested loop; the optimizer may scan both inputs.

Indexes can still help if they filter one input before hashing, reducing row counts or columns fed into the hash table. Watch memory usage and disk spills when the hash table exceeds its memory budget.

### Merge Join

A merge join combines two inputs already sorted by the join key. An appropriately ordered index can supply pre-sorted data and eliminate a sort step. If data is unsorted, the DBMS may need to sort before merging.

An index supporting a merge join can pay off when queries frequently join large sets on the same key and order. Still, sorting on demand can be cheaper than maintaining a large index if the workload rarely uses that access path.

| Algorithm | When Typically Suitable | Role of Indexes |
| --- | --- | --- |
| Nested loop | One small input, probing the other row by row | Index seek on the inner input reduces cost per probe |
| Hash join | Two large datasets joined with equality predicates | Can help pre-filter inputs; does not necessarily perform row-by-row index lookups |
| Merge join | Both inputs can be read in join-key order | An appropriately ordered index can avoid or reduce sorting |

Do not force a join algorithm simply because an index exists. Inspect actual row counts, optimizer estimates, sort/hash costs, lookup counts, and I/O.

## 8. Joins Combined with Filtering, Sorting, and Pagination

In real queries, join predicates frequently combine with `WHERE`, `ORDER BY`, and `LIMIT`. Indexes should serve the complete query pattern.

Example fetching paid orders for a customer, newest first:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

A candidate composite index to test:

```sql
CREATE INDEX ix_orders_customer_status_created
    ON orders (customer_id, status, created_at DESC);
```

This column order places the two equality predicates before the timestamp column. If the workload primarily queries by tenant, status, and date, a different layout may fit better. If `status` has very few distinct values and queries frequently filter solely by `status` across the whole table, an index starting with `status` creates a different access path but may suffer from low selectivity.

For paginated queries, indexes should support both filter predicates and deterministic ordering. Keyset pagination on `(created_at, order_id)` often avoids skipping large row counts like deep `OFFSET`, provided the index has a matching sort order and predicates match the sort direction.

## 9. Data Types, Expressions, and Join-Key Compatibility

An index may fail to work efficiently if both sides of a join have incompatible data types or if the DBMS must convert a column during comparison.

For example, if `orders.customer_id` is `BIGINT` while `customers.customer_id` is `VARCHAR`, the join can trigger implicit conversions or fail to use the desired access path. Foreign-key relationships should keep types, lengths, and comparison rules consistent.

Expressions on join columns can also prevent using standard indexes:

```sql
-- Can prevent using a standard index
ON CAST(o.customer_id AS VARCHAR(30)) = c.customer_code
```

If you must join on a normalized expression, consider a persisted normalized column or an expression index if supported by your DBMS. Ensure conversion rules, collations, and uniqueness match data semantics.

## 10. Foreign Keys and DELETE/UPDATE on the Parent Table

Child-side indexes do more than accelerate `SELECT` joins. When deleting a parent row or changing a referenced key, the DBMS must check whether any child rows still reference it.

Example:

```sql
DELETE FROM customers
WHERE customer_id = 42;
```

If an FK constraint forbids deleting a referenced parent, the DBMS must check `orders` rows with `customer_id = 42`. With `ON DELETE CASCADE`, it must locate and delete matching child rows. A child-side index helps locate those rows quickly.

Without an index, validation may require scanning the child table. This can slow parent deletes and hold locks longer. On very large child tables, the impact can block concurrent transactions.

However, an index does not make cascading deletes of millions of rows cheap. It speeds up locating the rows; the system must still delete the rows, update every affected index, and write transaction logs. Measure affected row counts, transaction duration, lock waits, and log volume.

## 11. Reading Execution Plans to Verify Indexes

Never conclude an index helps just because a query ran fast once. Inspect the execution plan and actual metrics.

Items to verify:

- Which table is the outer input and which is the inner input in a nested loop.
- Whether the join uses nested loop, hash join, or merge join.
- Whether Index Seek/Scan, Index Lookup, Key Lookup, or Heap Fetch occurs.
- Whether estimated rows match actual rows closely.
- Whether an operator's execution count (`loops`) is unusually high.
- Whether sorts, hash spills, or excessive page reads appear.
- Whether the index filters rows before joining or merely probes after reading many rows.
- How CPU time, elapsed time, logical reads, and physical reads change.

### PostgreSQL Example

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.order_id, c.customer_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 42;
```

Inspect `Nested Loop`, `Hash Join`, or `Merge Join`, scan nodes, `actual rows`, `loops`, and buffer counts. `EXPLAIN ANALYZE` executes the statement to measure it; for write statements, understand side effects and run in a safe environment or test transaction.

### SQL Server Example

```sql
SET STATISTICS IO, TIME ON;

SELECT o.OrderId, c.CustomerName
FROM dbo.Customers AS c
JOIN dbo.Orders AS o
  ON o.CustomerId = c.CustomerId
WHERE c.CustomerId = 42;

SET STATISTICS IO, TIME OFF;
```

Inspect the actual execution plan and `STATISTICS IO/TIME` output. Pay attention to logical reads per table, actual row counts, lookup counts, and spilling operators. An index seek alone does not prove an optimal plan if it triggers massive numbers of lookups.

## 12. Process for Evaluating FK and Join Indexes

1. **Catalog query patterns.** Identify frequent joins, parent deletes/updates, and FK-filtered queries.
2. **Map relationships and access directions.** Document parent/child tables, single vs. composite keys, and one-to-one, one-to-many, or many-to-many relationships.
3. **Inspect existing indexes.** Confirm parent PK/UNIQUE indexes, child indexes, and column order. Avoid duplicates with identical prefixes and roles.
4. **Measure data distribution.** Examine child rows per parent, cardinality, hot values, NULL rates, and selected row counts.
5. **Read current plans.** Record join algorithms, scans/seeks, lookups, estimated/actual rows, loops, sorts/hashes, and pages read.
6. **Propose indexes from query patterns.** Place join columns first or align with equality predicates, then evaluate range, sort, and covering columns.
7. **Test on representative data.** Keep workload, arrival rate, concurrency, cache state, and parameter distribution consistent.
8. **Measure benefits and costs.** Compare p50/p95/p99, throughput, logical/physical reads, CPU, index storage, and write duration.
9. **Check side effects.** Evaluate `INSERT`/`UPDATE`/`DELETE`, cascades, lock waits, deadlocks, logging, and index maintenance.
10. **Monitor post-deployment.** Watch index usage, plan regressions, and shifting data distributions under live traffic.

## 13. Consolidated Example: Indexes for Orders and Customers

Suppose a workload has three common queries:

1. Fetch customer details for a given order.
2. List the 20 most recent orders for a customer.
3. Delete a customer confirmed to have no remaining orders.

The primary key `customers(customer_id)` already has an index. The second and third queries must locate rows in `orders` by `customer_id`; the second also filters/sorts by timestamp.

One composite index can address both:

```sql
CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

This index starts with `customer_id`, supporting order lookups by customer and FK child checks. The `created_at` portion supports reading the latest orders in order within a customer group.

If the first query starts from a known order, `orders(order_id)` primary key locates the order row, and then `customers` PK index locates the customer. No new index is needed for that direction.

Before deploying, check whether any existing index already starts with `customer_id`. If `(customer_id, status, created_at)` already exists, it may already serve some queries and FK checks; adding `(customer_id, created_at)` could be redundant or still worthwhile depending on usage. Keep both only with workload evidence demonstrating a net benefit.

## 14. Common Mistakes

- **Assuming declaring an FK automatically creates an index in every DBMS.** Behavior varies; inspect actual indexes.
- **Indexing every FK column without measuring.** Indexes add write cost and storage, whereas small tables scan quickly.
- **Looking only at the parent side.** Parent PK/UNIQUE keys are usually indexed; many join and cascade bottlenecks sit on the child side.
- **Ignoring column order in composite indexes.** Indexes without a matching prefix may fail to serve key queries.
- **Creating duplicate indexes.** An existing index may already lead with the FK column and cover the same access path.
- **Assuming every join needs an index seek.** Hash joins or sequential scans can outperform seeks when processing many rows.
- **Testing with a single key value.** Skewed distributions and hot keys can produce drastically different performance.
- **Overlooking DELETE/UPDATE and cascades.** Child validation queries can scan huge tables if unindexed.
- **Measuring only SELECT queries.** A new index can slow down `INSERT`, `UPDATE`, and `DELETE`.
- **Neglecting data types on both sides of a join.** Implicit conversions or expressions can degrade index effectiveness.

## 15. Pre-Creation Checklist

- [ ] Identified parent table, child table, and referenced FK columns.
- [ ] Checked whether the DBMS automatically creates FK indexes.
- [ ] Verified parent key has an appropriate `PRIMARY KEY` or `UNIQUE` constraint.
- [ ] Audited existing indexes and avoided duplicate prefixes.
- [ ] Collected actual `JOIN`, `DELETE`/`UPDATE`, and cascade queries.
- [ ] Aligned composite index column order with `JOIN`, `WHERE`, and `ORDER BY` predicates.
- [ ] Verified compatible data types, lengths, and collations on both join sides.
- [ ] Inspected child-per-parent row distributions and selectivity.
- [ ] Captured before/after execution plans and logical/physical reads.
- [ ] Measured throughput, latency, and `INSERT`/`UPDATE`/`DELETE` overhead.
- [ ] Evaluated storage, cache footprint, lock waits, and maintenance costs.
- [ ] Set up post-deployment monitoring under live workload.

## Conclusion

Indexes for foreign keys and joins must be designed around both sides of the relationship and actual access directions. Parent `PRIMARY KEY` or `UNIQUE` constraints are usually indexed already, while the child side may require an index to locate referencing rows, accelerate joins, and reduce `DELETE`/`UPDATE` or cascade validation costs. For multi-predicate workloads, composite indexes must order columns properly; for many-to-many junction tables, both traversal directions may need support. Read execution plans, measure actual rows and pages touched, and balance read gains against write, storage, and maintenance costs before keeping an index.
