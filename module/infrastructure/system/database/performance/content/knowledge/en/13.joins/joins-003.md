# Indexes for joins and access path selection

In a query combining multiple tables, indexes can help the DBMS quickly locate rows matching a join key, narrow data before joining, or provide the ordering required for a join. However, creating indexes on every column appearing in a JOIN condition does not guarantee a faster query. The benefit depends on the join algorithm, row counts on each side, filter selectivity, column order in the index, and actual data read costs.

Within the scope of **DATABASE_PERFORMANCE**, database performance tuning must be grounded in load measurements, execution plans, statistics, and data access mechanisms. This lesson covers designing indexes to support joins, how the optimizer selects access paths, and how to evaluate whether index lookups, hash joins, or merge joins fit a workload.

## 1. The role of indexes in joins

A join combines rows from two relations based on a condition. For example:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.created_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH';
~~~

The DBMS needs to find orders whose customer_id matches customers in the NORTH region. There are multiple ways to execute this:

- Scan customers to find matching customers, then look up orders by customer_id.
- Scan orders, then look up customers by customer_id.
- Read both datasets, build a hash structure, and probe for matching keys.
- Read both datasets in join-key order and merge rows with matching keys.

Indexes can support these strategies in different ways:

1. Quickly locate rows on the probed/looked-up side in a nested loop join.
2. Reduce input row counts via filter predicates on non-join columns.
3. Provide key order for a merge join or avoid a sort step.
4. Cover required columns to reduce table accesses.
5. Assist foreign-key lookups or existence checks.

An index can be very useful for one join algorithm while going unused in another. For example, hash join usually reads inputs to build and probe a hash table; it does not need an index lookup on the join key to fetch each matching row. Indexes can still help filter either input before the hash join runs.

## 2. Selecting the access side in a nested loop join

Nested loop join processes each row from one input and searches for matching rows in the other input. You can picture it as:

~~~text
Outer input
    |
    | take each row
    v
Inner input lookup
    |
    | find rows with matching join key
    v
Combine results
~~~

- **Outer side:** the side providing rows to iterate over.
- **Inner side:** the side accessed repeatedly for each outer row.

If the outer side has only dozens or hundreds of rows after filtering, an index on the inner side's join key can make each lookup very fast.

For example, a query filtering customers by region and then fetching orders:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    o.created_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH';
~~~

A possible plan is:

1. Use an index on customers.region to find customers in NORTH.
2. For each customer_id found, use an index on orders.customer_id to fetch corresponding orders.
3. Return the joined result.

An index supporting the inner side could be:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
~~~

If the query also filters by order status:

~~~sql
SELECT
    c.customer_id,
    o.order_id,
    o.created_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID';
~~~

A composite index on orders can be considered:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

Once customer_id is fixed for each lookup, the DBMS can continue filtering status within that key range. The actual benefit should be confirmed via execution plans and actual row counts.

### Why does the outer row count matter?

Suppose the outer side has 50 rows and each inner lookup uses a low-cost index seek. Nested loop may only need a few dozen lookups.

If the outer side has 2 million rows, the same index lookup may have to execute 2 million times. Even if each individual lookup is fast, the total cost of random access can be huge.

Therefore, observe:

- Actual rows on the outer side.
- Loop count (loops) of the inner node.
- Rows found per lookup.
- Buffer hits/reads and table accesses.
- Total time of the inner node and the entire join.

Do not judge a nested loop solely by seeing an index used. A plan with index lookups that loops millions of times can still be very slow.

## 3. Indexes on join keys on both sides

In a customers and orders relationship, customers.customer_id is typically the primary key and already has a unique index. orders.customer_id is a foreign key referencing customers.

The two sides play different roles:

- The index on customers.customer_id supports looking up one customer by key.
- The index on orders.customer_id supports finding all orders belonging to a customer.

If a query starts from heavily filtered orders and then looks up customers by primary key, the index on customers.customer_id is the natural access path. If a query starts from a small set of customers and looks up orders, the index on orders.customer_id can be crucial.

You do not always need two new indexes. The primary key index may already exist. Check existing indexes before creating more.

### Indexes on foreign key columns

In many DBMSs, declaring a foreign key does not mean the system automatically creates an index on the referencing column. PostgreSQL does not automatically create an index on the referencing column when a foreign key is declared. Therefore, if the workload frequently joins or looks up child rows by foreign key, consider creating an appropriate index.

For example:

~~~sql
CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
~~~

An index on a foreign key column can also help the DBMS check child rows when updating or deleting a parent row. Without an index, certain referential integrity checks may have to scan the child table to find related keys.

Some other DBMSs may create or require an index automatically in certain situations. Check the specific DBMS's behavior to avoid creating duplicate indexes that the system already generates.

## 4. Choosing column order in a composite index

A join often comes with filter predicates. In that case, a composite index can serve both join-key lookup and row filtering.

Suppose the query is:

~~~sql
SELECT
    o.order_id,
    o.created_at,
    o.total_amount
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
  AND o.created_at >= TIMESTAMP '2026-01-01';
~~~

If the optimizer uses customers as the outer side and looks up orders as the inner side, the index on orders might be designed as:

~~~sql
CREATE INDEX idx_orders_customer_status_date
ON orders (customer_id, status, created_at);
~~~

In each lookup, customer_id is bound by the outer row; status is an equality match; created_at is a range predicate.

If the query primarily filters orders by status and date range before joining customers, another order might make sense:

~~~sql
CREATE INDEX idx_orders_status_date_customer
ON orders (status, created_at, customer_id);
~~~

The two indexes are not equivalent. A B-tree generally leverages leading prefix columns effectively. When the leading column is unconstrained, trailing columns may not yield an equivalent range scan compared to using a leading prefix.

### Principles for choosing column order

When designing a composite index for a join, examine:

- Which columns are used in equality predicates?
- Which columns are used in range predicates?
- Which side is chosen as outer and which is looked up?
- Is there an ORDER BY or GROUP BY that needs support?
- Do other queries use the leftmost prefix of the index?
- What are the data distribution and selectivity of each column?

There is no simple rule that the most selective column must always come first. The right order depends on predicate patterns, query ranges, index reusability, and how the optimizer builds access paths.

### Avoiding multiple nearly identical indexes

If an index (customer_id, status, created_at) already exists, a separate (customer_id) index may be redundant for some workloads because the composite index can support lookups on the customer_id prefix. However, the composite index is wider and may not fully replace a single-column index in every scenario.

Compare index size, cache footprint, write speed, and actual execution plans before dropping an existing index.

## 5. Indexes supporting hash joins

Hash join typically consists of two phases:

1. Read one input and build a hash table on the join key (build side).
2. Read the other input, hash the join key, and probe the hash table (probe side).

~~~text
Build input                Probe input
    |                           |
    v                           v
Build hash table          Read each row
    |                           |
    +------------+--------------+
                 |
                 v
          Match join keys
                 |
                 v
            Join output
~~~

In a hash join, an index on the join key is not necessarily used to look up individual rows. The DBMS typically needs to read the entire selected dataset to build and probe the hash table.

However, indexes can still be helpful:

- Filter the build input or probe input before joining.
- Supply data via an index-only/covering access if cheaper than reading the table.
- Support filter predicates other than the join key.
- Shrink input data size if index access is selective.

### Choosing build side and probe side

The optimizer usually wants to build the hash table from the suitably sized side, typically the smaller one after filtering, because the hash table requires memory. If estimates are wrong, the build side can be much larger than expected and the hash join may have to split into batches or spill to temporary storage.

When reading a plan, inspect:

- Row count and row width of the build input.
- Row count of the probe input.
- Memory usage and batch count.
- Temp reads/writes or spill indicators.
- Estimated rows vs. actual rows.

Do not add an index on the join key just to try forcing a hash join into index lookups. If both sides are large and most of the data must be read, a hash join with scans can be cheaper than many random index accesses.

## 6. Indexes supporting merge joins

Merge join combines two inputs already sorted by the join key. When both inputs have compatible ordering, the DBMS can sequentially merge matching keys.

A B-tree index can supply this ordering if:

- The index is built on the join column or a suitable prefix.
- Filter predicates do not break the ability to use the ordering.
- Sort direction and collation are compatible.
- The optimizer estimates an index scan is cheaper than sorting.

For example, suppose orders has an index on customer_id and customers.customer_id is the primary key and already has a unique index:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
~~~

A merge join on customer_id can leverage ordering from index scans when the plan and cost favor it.

However, having an index does not guarantee merge join is chosen. If an index scan has to read nearly the whole table and perform many heap accesses, a sequential scan plus sort can be cheaper. If data is already ordered from an earlier operation, merge join may not need a sort.

### Sorting can erase the benefit of an index

If one side needs to sort a huge number of rows before merging, total sort cost can be high. Compare:

- Cost of an index scan to read rows in order.
- Cost of a table scan followed by a sort.
- Sort memory and temp I/O when spilling to disk.
- Actual row counts on both sides.

## 7. Covering indexes and reducing table accesses in joins

An index can include the join column, filter columns, and SELECTed columns. The DBMS can then retrieve most or all data from the index without reading the table for each row, depending on the engine and visibility rules.

For example:

~~~sql
SELECT
    o.customer_id,
    o.order_id,
    o.created_at
FROM orders AS o
WHERE o.status = 'PAID'
  AND o.created_at >= TIMESTAMP '2026-01-01';
~~~

An index could be designed as:

~~~sql
CREATE INDEX idx_orders_status_date
ON orders (status, created_at)
INCLUDE (customer_id, order_id);
~~~

PostgreSQL supports INCLUDE to store non-key columns in B-tree leaf entries. MySQL InnoDB organizes secondary indexes differently; the primary key is typically stored alongside secondary index entries, and there is no directly equivalent INCLUDE syntax in the same sense. Design according to each engine's capabilities.

In a join query, a covering index can reduce table accesses on the inner side. However, the wider the index:

- The larger its storage footprint.
- The fewer index pages fit in cache.
- The more work INSERT/UPDATE/DELETE operations incur.
- Updating columns stored in the index may trigger index writes.
- Maintenance and vacuum/reorganization costs may rise depending on the DBMS.

Add INCLUDE columns or extra columns only when metrics show that reducing table accesses delivers clear value.

## 8. Many-to-many joins and indexes on bridge tables

In a many-to-many relationship, a bridge table (or junction table) typically holds two foreign keys.

For example, students and courses joined through enrollments:

~~~sql
SELECT
    s.student_name,
    c.course_name
FROM students AS s
JOIN enrollments AS e
    ON e.student_id = s.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE s.student_id = 1001;
~~~

A composite index:

~~~sql
CREATE INDEX idx_enrollments_student_course
ON enrollments (student_id, course_id);
~~~

fits when starting from a student and finding enrolled courses.

If the workload frequently starts from a course to find all students:

~~~sql
SELECT
    s.student_name
FROM courses AS c
JOIN enrollments AS e
    ON e.course_id = c.course_id
JOIN students AS s
    ON s.student_id = e.student_id
WHERE c.course_id = 200;
~~~

an index in the reverse direction may be needed:

~~~sql
CREATE INDEX idx_enrollments_course_student
ON enrollments (course_id, student_id);
~~~

The index (student_id, course_id) is not equivalent to (course_id, student_id). Both may be needed if the workload frequently traverses both directions and the benefit outweighs write and storage costs.

If the (student_id, course_id) pair must be unique, a unique constraint/index can both enforce integrity and support prefix lookups.

## 9. Indexes and joins with filter conditions on both tables

A query often has filter predicates on both sides:

~~~sql
SELECT
    c.customer_id,
    o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'CENTRAL'
  AND o.status = 'SHIPPED';
~~~

You might consider indexes on customers(region, customer_id) and orders(customer_id, status), or another design depending on the access direction.

If the optimizer chooses to filter customers first, the region index can shrink the outer input. If each customer then looks up orders, orders(customer_id, status) can support the inner lookup.

If the optimizer filters orders by status first, orders(status, customer_id) can help build a small outer input and then look up customers by primary key.

Access-side choice depends on post-filter row estimates. Check histograms, most common values, and real parameters. One region might contain 2% of customers while status SHIPPED accounts for 80% of orders; starting from customers would likely be cheaper. Yet for a rare status or a selective date range, the reverse direction could be better.

## 10. Cases where an index on a join key is not used

There are several reasons an optimizer skips an index even when the column appears in a JOIN condition:

### Hash join has a lower cost

If most of both tables must be read, scans and a hash join can cost less than repeated index lookups.

### Non-selective join condition

If each outer row matches many inner rows and most of the table must be read, an index may not reduce data read significantly.

### Data type mismatch or type casting

For example, joining an integer column with a text expression that requires casting. If a conversion is applied to the indexed column, the optimizer may not use the index as expected.

Ensure both join columns have compatible data types and avoid unnecessary conversions on accessed columns.

### Functions or expressions on the key

For example:

~~~sql
ON LOWER(a.email) = LOWER(b.email)
~~~

A regular B-tree index on email may not directly serve the LOWER(email) expression. Some DBMSs support expression/function-based indexes; specific options depend on the engine and collation. Verify correctness of string normalization, Unicode handling, and comparison rules.

### Inaccurate statistics

If row estimates are wrong, the optimizer may choose an unsuitable access direction. Updating statistics and comparing estimated rows against actual rows are key diagnostic steps.

### Low-selectivity index

If a key value repeats across most of the table, index lookups may still read many rows and heap pages. A sequential scan can be cheaper.

### Join conditions with NULLs or special semantics

Under standard equality, NULL does not match NULL. For null-safe equality or special joins, behavior and index usability depend on the DBMS. Never alter semantics just to make the optimizer use an index.

## 11. Outer joins and filter placement

LEFT JOIN keeps every row on the left side, even when there is no matching row on the right. This affects access order and predicate pushdown.

For example:

~~~sql
SELECT
    c.customer_id,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
WHERE c.region = 'NORTH';
~~~

An index on orders can support lookups by customer_id and status when customers is outer:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

If o.status = 'PAID' is moved from ON to WHERE, rows without a PAID order will have o.status = NULL and get filtered out. The result can change from keeping all customers to keeping only customers with matching orders.

Therefore, do not relocate predicates merely to force the optimizer to use an index. Preserve semantics first, then evaluate suitable access paths.

## 12. Indexes for EXISTS, semi-joins, and anti-joins

When a query only needs to know whether a row has related rows, EXISTS expresses that intent clearly:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

The optimizer can transform this into a semi-join or an equivalent strategy. With a nested-loop semi-join, an index on orders(customer_id, status) can quickly find the first qualifying row.

With NOT EXISTS:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

an index on orders.customer_id can assist the existence check. However, if many customers are checked and most have no orders, the optimal strategy still depends on row counts, statistics, and the anti-join algorithm.

Do not mechanically replace NOT EXISTS with NOT IN, because NULLs can alter logical results.

## 13. Choosing access paths by join algorithm

The following table summarizes typical index roles:

| Join algorithm | Role of index | When beneficial | When potentially not beneficial |
|---|---|---|---|
| Nested loop | Index lookup on inner side; index filter on outer side | Small outer, selective lookups, low loop count | Very large outer, heavily repeated and scattered inner lookups |
| Hash join | Can filter inputs or provide covering access | Index substantially shrinks build/probe input | Both sides need most of table read; sequential scan is cheaper |
| Merge join | Provides order on join key, avoids sorting | Both sides have matching order and index scan is cost-effective | Index scan reads many random pages or still needs a large sort |
| Semi/anti join | Supports existence or non-existence checks | Selective join-key lookups | Large input set or too many matching rows |

These descriptions are analytical guidelines, not mandatory rules. The optimizer may pick another plan depending on the DBMS, version, statistics, and configuration.

## 14. Reading execution plans to verify join indexes

When a query is slow, start from the execution plan rather than reasoning purely from the SQL text.

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.customer_id,
    o.order_id,
    o.created_at
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID';
~~~

Signals to inspect:

- **Nested Loop:** which node is outer and which is inner?
- **Index Scan / Index Only Scan:** which side uses an index and under what conditions?
- **Hash Join:** build side size, batch count, and temp I/O?
- **Merge Join:** are inputs pre-ordered or is a Sort needed?
- **Actual rows:** actual row counts after filtering and after joining?
- **Loops:** how many times does the inner lookup repeat?
- **Buffers:** are many heap blocks or index blocks being read?
- **Rows Removed by Filter:** are many rows read only to discard most of them?

In PostgreSQL, EXPLAIN ANALYZE executes the query. Choose an appropriate query and an environment that can handle the load. For write statements, understand side effects and transactions before running it.

### Comparing estimated rows with actual rows

If the optimizer estimates 100 outer rows but reality is 500,000 rows, a nested loop with index lookups can become very expensive. Find the first node with a large discrepancy, then check statistics, parameter distribution, and column correlations.

If actual rows are much lower than estimated, the optimizer may have picked a hash join or broad scan where an index lookup could be cheaper.

### Measuring both the query and the workload

A new index can improve the target query while slowing writes or causing other queries to pick worse plans. Measure:

- p50, p95, and p99 of the query.
- Invocation rate and throughput.
- CPU, buffers, I/O, and temp I/O.
- INSERT/UPDATE/DELETE duration.
- Index size and cache impact.
- Performance of other queries on the same tables.

## 15. Example of choosing indexes for two access directions

Suppose we have:

- customers: 5 million rows.
- orders: 80 million rows.
- customers.customer_id is the primary key.
- orders.customer_id is a foreign key.
- region is fairly evenly distributed, while status has a very common value PAID and a rare value CANCELLED.

Query:

~~~sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'CANCELLED';
~~~

There are two directions worth evaluating.

### Direction A: filter customers then look up orders

If region NORTH selects only a small fraction of customers, the optimizer can use an index on customers.region to form a small outer input. Then an index on orders(customer_id, status) supports per-customer order lookups.

### Direction B: filter orders then look up customers

If CANCELLED is very rare, the optimizer can start from orders using an index on status or a suitable composite index, then use the customers.customer_id primary key to locate matching customers.

In this example, both region and status can be selective. The better direction depends on actual frequencies, matching row counts, correlation between status and region, and each index's cost. Do not choose a direction based solely on total table row counts.

After creating a test index, measure execution plans across multiple representative parameter sets, including both common and rare values. A plan that works well for CANCELLED may not work well for PAID.

## 16. Process for designing join-supporting indexes

You can follow this process:

1. **Identify query patterns:** record JOIN predicates, WHERE, ORDER BY, GROUP BY, and call frequency.
2. **Identify data relationships:** primary keys, foreign keys, unique keys, one-to-many, or many-to-many.
3. **Measure post-filter row counts:** determine which side can become the outer or smaller input.
4. **Read the current plan:** inspect join algorithm, access paths, loops, estimated rows, and actual rows.
5. **Define the index goal:** support inner lookups, filter inputs, provide sort order, or cover the query.
6. **Design column order:** weigh equality predicates, ranges, join keys, and ORDER BY according to the workload.
7. **Review existing indexes:** avoid creating duplicate or overlapping indexes without clear benefit.
8. **Apply the change in a suitable environment:** record schema and baseline metrics before testing.
9. **Re-measure:** compare latency, throughput, buffers, I/O, and loop counts under identical load conditions.
10. **Measure side effects:** check write duration, storage size, cache behavior, and related queries.
11. **Monitor over time:** re-evaluate as data distribution or parameter ratios shift.

## 17. Common mistakes

- **Indexing every JOIN column:** increases storage and write overhead without guaranteeing optimizer usage.
- **Assuming both sides always need indexes:** hash join can be more efficient when most data must be read.
- **Looking only at index names in plans:** always check actual rows, loops, buffers, and actual runtime.
- **Ignoring outer row counts:** nested loop can turn expensive when the outer side is large.
- **Ordering composite index columns by SQL text order:** column order should follow access paths and workload, not textual order.
- **Forgetting indexes on foreign key columns:** joins or child-row checks may end up scanning large tables.
- **Adding too many INCLUDE columns:** wide covering indexes inflate size and write overhead.
- **Using an index scan for results spanning most of a table:** a sequential scan can be cheaper.
- **Ignoring data types and join expressions:** type casts or functions can block index access.
- **Changing outer join semantics to exploit an index:** results can be wrong even if the query runs faster.
- **Forcing join algorithms or join order too early:** rigid plans degrade when data and workloads shift.
- **Measuring only read queries:** a new index can slow down writes and other business flows.

## 18. Checklist for reviewing join indexes

Before concluding that an index should be added or changed, answer:

1. Which columns are in the JOIN condition, and do they have compatible data types?
2. Which side can be filtered down to a small set first?
3. If using nested loop, which inner side will perform the index lookup?
4. What are the actual outer row count and loop count?
5. If using hash join, will an index shrink the build/probe input or is a scan cheaper?
6. If using merge join, does an index supply the needed ordering and eliminate sorting?
7. Does the composite index have the right leading prefix for equality predicates, ranges, and join keys?
8. Can a covering index be used without making the index overly wide?
9. Do foreign keys have appropriate indexes?
10. Are there outer joins, NULLs, EXISTS, or NOT EXISTS whose semantics must be preserved?
11. Are estimated rows close to actual rows?
12. After the change, do latency, throughput, I/O, and write cost improve under the same load?

## Conclusion

Indexes support joins by reducing rows read, enabling fast inner lookups in nested loops, supplying order for merge joins, or covering required columns. However, hash join may not need join-key indexes when scanning both inputs and building a hash table is cheaper. Therefore, access path selection must rely on post-filter row counts, selectivity, join algorithms, statistics, and execution plans.

Good index design starts with the workload and data relationships: identify the filtered side, the looked-up side, composite index column order, and potential covering columns. Then inspect execution plans, compare estimated vs. actual rows, measure buffers/I/O, and check write overhead. Keep a change only when measurements confirm a net benefit across the relevant workload.
