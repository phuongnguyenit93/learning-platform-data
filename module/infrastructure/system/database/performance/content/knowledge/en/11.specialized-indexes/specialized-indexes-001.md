# Partial or Filtered Indexes and Scope of Application

A partial index or filtered index stores only the rows that satisfy a defined predicate. Instead of indexing the entire table, the database engine maintains the index structure over a subset of data that a specific group of queries frequently needs to access. When a query's predicate matches the index condition, the optimizer can use a smaller index, reducing the number of pages read, reducing cache footprint, and lowering maintenance cost compared to an equivalent full-table index.

In specialized index design for DATABASE_PERFORMANCE, you need to clearly identify which subset has stable business value, which queries can prove they only need that subset, and which mechanisms the target database engine supports. PostgreSQL and SQLite have partial indexes; SQL Server has filtered indexes; Oracle can create a conditional B-tree index using a CASE expression in a function-based index; MySQL has no native predicate-based partial index and requires considering emulation approaches such as generated columns or composite indexes. These approaches are not completely equivalent in storage or optimizer behavior.

## 1. The Idea Behind a Partial Index

Suppose the `orders` table has 50 million rows, of which only 2% of orders are still in the `OPEN` state. The application has a screen that frequently searches for `OPEN` orders by customer and creation time:

~~~sql
SELECT id, customer_id, created_at, total_amount
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125
ORDER BY created_at DESC;
~~~

A full-table index might be:

~~~sql
CREATE INDEX ix_orders_status_customer_created
ON orders (status, customer_id, created_at);
~~~

This index contains an entry for every row. If queries almost exclusively care about `OPEN` rows and the `OPEN` set is very small, you can consider an index containing only those rows:

~~~sql
CREATE INDEX ix_orders_open_customer_created
ON orders (customer_id, created_at)
WHERE status = 'OPEN';
~~~

This is PostgreSQL/SQLite syntax. The predicate `status = 'OPEN'` determines which rows are included in the index. The `status` column does not need to be in the index key to define the scope; the engine maintains the index according to the predicate.

If a partial index contains 2% of the rows, the structure can be significantly smaller than a full-table index. However, actual savings also depend on key size, row width, page fill, overhead, and the number of other indexes.

### 1.1. How Does a Partial Index Differ from a Full-Table Index?

| Attribute | Full-Table Index | Partial / Filtered Index |
|---|---|---|
| Row scope | All rows eligible for indexing | Only rows satisfying the predicate |
| Size | Usually larger when the table has many rows outside the target set | Can be much smaller when the predicate selects a small subset |
| Usability | Can serve many query patterns over the key columns | Useful only when queries match both the predicate and the key |
| Write cost | Maintains entries for relevant rows | Maintains only rows in the predicate set; updates entering/leaving the set still incur cost |
| Statistics | Describes a broader dataset | Some engines maintain statistics tied to the filtered set |
| Risk | Easy to create redundant indexes and waste cache | Easy for the optimizer not to choose it if the predicate cannot be proven |

A partial index is not a way to skip key column design. After defining the subset, you still need to choose a key column order aligned with the workload's equality, range, join, and ORDER BY clauses.

## 2. When Should You Use One?

A partial index is usually appropriate when a small, stably meaningful subset is accessed frequently.

### 2.1. Rare Statuses or Unprocessed Rows

For example, a system has a `jobs` table containing millions of tasks, but only a small fraction are pending execution:

~~~sql
SELECT id, priority, scheduled_at
FROM jobs
WHERE state = 'READY'
  AND scheduled_at <= CURRENT_TIMESTAMP
ORDER BY priority DESC, scheduled_at;
~~~

If `READY` accounts for only a small percentage, a filtered/partial index on `READY` can help workers find tasks to run without traversing the majority of completed rows.

### 2.2. Active Records and Soft Deletes

A `users` or `subscriptions` table may retain logically deleted history. Application queries often read only non-deleted records:

~~~sql
SELECT id, email
FROM users
WHERE deleted_at IS NULL
  AND email = 'user@example.test';
~~~

A conditional index on `deleted_at IS NULL` rows can be smaller than an index covering the entire history, if most data has been soft-deleted and the engine supports this predicate.

### 2.3. Non-NULL Values or Conditional Data

If queries frequently look for rows where an important column is non-NULL, the predicate can be `column IS NOT NULL`. This is a suitable case for database engines that support filtered/partial indexes.

### 2.4. Event-Type Subsets

An `events` table has many event types, but one group of queries only analyzes a rare type, such as `event_type = 'PAYMENT_FAILED'`. A conditional index on this type can support incident investigation queries.

### 2.5. Unique Constraints on a Subset

Some engines allow creating a unique partial/filtered index. For example, requiring unique emails only for accounts that have not been deleted:

~~~sql
CREATE UNIQUE INDEX ux_users_active_email
ON users (email)
WHERE deleted_at IS NULL;
~~~

The example above uses PostgreSQL syntax. It enforces uniqueness for rows satisfying the predicate, rather than forcing email uniqueness across the entire history. You must verify the database engine's NULL semantics and business requirements; do not treat a partial unique index as a replacement for every `UNIQUE` constraint.

## 3. Crucial Requirement: The Query Must Imply the Index Predicate

To use a partial/filtered index, the optimizer needs to determine that every row the query can return belongs to the index's row set. In other words, the query's predicate must imply the index's predicate.

Suppose the index has the predicate:

~~~sql
WHERE status = 'OPEN'
~~~

The following query clearly satisfies the condition:

~~~sql
SELECT id, customer_id
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125;
~~~

The following query cannot use the `OPEN` index alone to return a complete answer because it may also need `CLOSED` rows:

~~~sql
SELECT id, customer_id
FROM orders
WHERE status IN ('OPEN', 'CLOSED')
  AND customer_id = 125;
~~~

A query with a broader predicate or a different expression can also prevent the optimizer from proving the implication relationship, even if the developer knows the two conditions are equivalent in a specific context.

### 3.1. Writing Compatible Predicates

Keep conditions in SQL clear and close to the index predicate:

- Use the same status values or defined range conditions.
- Avoid wrapping columns in functions or unnecessary type casts if doing so changes how the optimizer recognizes the predicate.
- Check NULL logic explicitly; equality comparison with NULL is not equivalent to `IS NULL`.
- Ensure consistent data types, collations, timezones, and comparison semantics.
- Verify whether expressions are deterministic/immutable as required by the engine.

For example, if a partial index is based on `deleted_at IS NULL`, a query using that exact condition is more easily recognized than another complex expression intended to represent the same state.

### 3.2. Parameterization and Prepared Statements

An easily overlooked case is a parameterized query:

~~~sql
SELECT id, customer_id
FROM orders
WHERE status = :status
  AND customer_id = :customer_id;
~~~

If the partial index only contains `status = 'OPEN'`, a generic plan that does not know the value of `status` at plan time may fail to prove that every result row belongs to the index. Some engines or planning modes can generate a custom plan when parameter values are known; behavior depends on the engine, driver, plan cache, and version.

When testing, try both literal queries and prepared statements with representative parameter values. Read the actual execution plan to confirm whether the index is chosen. Do not assume parameter binding always allows or always prevents partial index usage.

### 3.3. Time-Unstable Predicates

A predicate such as `created_at` greater than the current time minus an interval changes over time. Some database engines do not allow volatile or non-immutable functions in a partial index condition because the index's row set will not automatically update simply as time passes.

Instead of indexing "rows in the last 7 days" with a clock-dependent predicate, consider a status column updated by business workflows, time-based partitioning, or a regular index on `created_at`. Only use expressions permitted by the engine that have a mechanism to maintain correctness.

## 4. PostgreSQL: Partial Indexes

PostgreSQL directly supports partial indexes with a `WHERE` clause in `CREATE INDEX`.

Example index for `OPEN` orders:

~~~sql
CREATE INDEX ix_orders_open_customer_created
ON orders (customer_id, created_at DESC)
INCLUDE (total_amount)
WHERE status = 'OPEN';
~~~

Corresponding query:

~~~sql
SELECT customer_id, created_at, total_amount
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125
ORDER BY created_at DESC;
~~~

The predicate limits the set of stored rows; the key columns still determine search and sort order; `INCLUDE` stores additional payload if supported by the version and access method.

### 4.1. Predicate Limitations

- The predicate may only reference columns of the indexed table itself.
- Subqueries or aggregates cannot be used in the predicate.
- Functions and operators in the predicate must satisfy PostgreSQL's immutability requirements.
- The planner must prove that the query predicate implies the index predicate.
- A partial index can be `UNIQUE` to enforce uniqueness on the selected row set.

PostgreSQL does not have a general-purpose theorem prover for all equivalent expressions. Keeping the predicate simple, explicit, and compatible with queries helps the planner recognize it reliably.

### 4.2. Checking the Plan

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, created_at, total_amount
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125
ORDER BY created_at DESC;
~~~

Check for an `Index Scan` or `Index Only Scan` on the partial index, actual row counts, buffers, and timing. If the index is not used, check whether the predicate matches, whether `OPEN` rows are selective enough, whether statistics are up to date, and whether another index is cheaper.

## 5. SQL Server: Filtered Indexes

SQL Server supports filtered indexes over a set of rows satisfying a `WHERE` condition. This is a type of nonclustered index with a filter predicate.

Example:

~~~sql
CREATE NONCLUSTERED INDEX IX_Orders_Open_Customer_Created
ON dbo.Orders (customer_id, created_at)
INCLUDE (total_amount)
WHERE status = 'OPEN';
~~~

Query:

~~~sql
SELECT customer_id, created_at, total_amount
FROM dbo.Orders
WHERE status = 'OPEN'
  AND customer_id = @customer_id
ORDER BY created_at;
~~~

A filtered index can be smaller than an unfiltered index, reducing storage and maintenance cost when only a small portion of the table satisfies the condition. SQL Server also maintains filtered statistics, helping the optimizer produce more accurate estimates on the filtered subset in some workloads.

### 5.1. Limitations and Notes

- Filter predicates have syntactic restrictions; not every SQL expression is accepted.
- Queries must have compatible conditions for the optimizer to use the filtered index.
- Parameterization and cached plans can affect the optimizer's ability to prove predicate implication.
- If a query returns columns not present in the index, the engine may still need a lookup.
- Verify NULL handling and data types in the filter.

Filtered indexes are well suited for datasets with clear states such as unprocessed rows, non-deleted records, or columns with business-meaningful NULL/NOT NULL values. Check the documentation for your deployed SQL Server version when the predicate involves special expressions or data types.

### 5.2. Verifying with the Actual Execution Plan

Open the Actual Execution Plan and confirm the operator uses the intended filtered index. Compare actual row counts, logical reads, Key Lookups, and duration. If the query has a `status` parameter, test different values and verify whether the cached plan is appropriate for each case.

## 6. SQLite: Partial Indexes

SQLite supports partial indexes with `WHERE` in `CREATE INDEX`:

~~~sql
CREATE INDEX ix_orders_open_customer_created
ON orders (customer_id, created_at)
WHERE status = 'OPEN';
~~~

Query:

~~~sql
SELECT id, customer_id, created_at
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125;
~~~

SQLite only includes rows satisfying the predicate in the index. The query planner uses limited rules to recognize when a query condition implies the index predicate; not every logically equivalent expression is proven. Write query predicates consistently with the index predicate and use `EXPLAIN QUERY PLAN` to verify.

Example:

~~~sql
EXPLAIN QUERY PLAN
SELECT id, customer_id, created_at
FROM orders
WHERE status = 'OPEN'
  AND customer_id = 125;
~~~

A SQLite partial index can also be `UNIQUE` to restrict uniqueness to rows belonging to the predicate. Note that the predicate cannot use subqueries, references to other tables, or non-deterministic functions per SQLite's rules.

## 7. MySQL: No Native Partial Indexes

MySQL/InnoDB does not support syntax for creating a B-tree index containing only rows that satisfy a `WHERE` predicate like PostgreSQL, SQL Server, or SQLite. A composite index still holds entries for table rows according to key values, even when a key column is NULL.

You can use a generated column or functional index to represent a business condition as an indexable value. Example:

~~~sql
ALTER TABLE orders
ADD COLUMN open_customer_id BIGINT
    GENERATED ALWAYS AS (
        CASE WHEN status = 'OPEN' THEN customer_id ELSE NULL END
    ) STORED;

CREATE INDEX ix_orders_open_customer
ON orders (open_customer_id, created_at);
~~~

Queries can reference the generated column:

~~~sql
SELECT id, customer_id, created_at
FROM orders
WHERE open_customer_id = 125
  AND created_at >= '2026-01-01'
  AND created_at < '2026-02-01';
~~~

This approach creates a conditional access path, but it is not a true partial index: non-`OPEN` rows still have entries in the secondary index with `open_customer_id` set to `NULL`, along with the other key components. Therefore, the index may not save storage space the way a native partial index does.

If using functional key parts, syntax and limitations depend on the MySQL version. Explicit generated columns often make SQL easier to read and more convenient to inspect. Measure index size, cardinality, access plan, and generated value update cost.

## 8. Oracle Database: Conditional Function-Based Indexes

Oracle Database does not use PostgreSQL-style `WHERE` partial index syntax. You can create a function-based B-tree index with a `CASE` expression so that rows outside the target set produce `NULL` for the entire key expression. Oracle B-tree indexes do not store entries when all key columns are `NULL`; this allows creating an index that contains only rows satisfying the condition.

Example creating virtual columns:

~~~sql
ALTER TABLE orders ADD (
    open_customer_id GENERATED ALWAYS AS (
        CASE WHEN status = 'OPEN' THEN customer_id END
    ) VIRTUAL,
    open_created_at GENERATED ALWAYS AS (
        CASE WHEN status = 'OPEN' THEN created_at END
    ) VIRTUAL
);

CREATE INDEX ix_orders_open_customer_created
ON orders (open_customer_id, open_created_at);
~~~

Query referencing the virtual columns:

~~~sql
SELECT id, customer_id, created_at
FROM orders
WHERE open_customer_id = :customer_id
  AND open_created_at >= :from_time
  AND open_created_at < :to_time;
~~~

For non-`OPEN` rows, both expressions return `NULL`, so no B-tree entry is created for those rows. `OPEN` rows have values stored in the index and can be searched via the virtual columns.

This is a function-based/conditional indexing technique; you need to confirm that the optimizer recognizes the expression and the plan uses the index. If queries continue filtering directly on `status`/`customer_id`/`created_at` without referencing the corresponding expression or virtual columns, the optimizer may not rewrite the query to use this access path.

Do not add a key expression that is always non-NULL for every row if the goal is to exclude rows outside the predicate; doing so will cause the index to contain entries for the entire table. Also check key size, data type restrictions, and virtual expression update overhead.

## 9. Choosing the Predicate and Key Columns

A partial/filtered index requires two separate decisions:

1. The predicate selects which set of rows is stored.
2. The key columns determine how searching, joining, or sorting works within that row set.

For example, an index for `READY` jobs can use:

~~~sql
-- PostgreSQL
CREATE INDEX ix_jobs_ready_schedule
ON jobs (priority DESC, scheduled_at)
WHERE state = 'READY';
~~~

The predicate `state = 'READY'` selects the subset. `priority` and `scheduled_at` serve the task-fetching order. If queries filter by `queue_id` first, the key columns may need to start with `queue_id`. Design according to actual predicates and query frequency.

### 9.1. A Narrower Predicate Is Not Always Better

A very narrow predicate can produce a small index, but if actual queries need multiple states or multiple row groups, the index may go unused. A predicate that is too broad makes the index nearly the same size as a full-table index and loses most of the benefit.

Measure:

- Percentage of rows satisfying the predicate.
- Percentage of queries that actually use that subset.
- Number of rows read and returned.
- Frequency at which rows move into or out of the predicate.
- Cost of creating, updating, deleting, and maintaining the index.

### 9.2. Predicates on Frequently Changing Status Columns

A row may transition from `READY` to `RUNNING` and then `DONE`. When the status changes, the database engine must insert or remove the entry from the conditional index. If most of the workload consists of continuous status updates, index maintenance overhead can be significant.

For job queues, consider state transition speed, contention when multiple workers pick up jobs, and whether the index supports the fetch order. A partial index can shrink the search space, but it does not by itself solve locking, `SKIP LOCKED`, long transactions, or contention on hot rows.

### 9.3. Predicates on Tenant or User

Do not create a separate partial index for each tenant if the number of tenants is large or tenants change constantly. This causes the index count to grow rapidly, putting pressure on catalog, cache, storage, and maintenance. Usually you should use a composite index starting with `tenant_id`, partitioning, or a strategy suited to the tenant distribution.

## 10. Impact on Writes and Operations

A partial/filtered index can reduce write overhead compared to a full-table index if most rows fall outside the predicate and indexed columns do not change. However, any change that can move a row into or out of the predicate set requires updating the index.

For example:

- `INSERT` of a row with `status = 'OPEN'` must create an index entry.
- `UPDATE` of `status` from `CLOSED` to `OPEN` must add an entry.
- `UPDATE` of `status` from `OPEN` to `CLOSED` must delete an entry.
- `UPDATE` of `customer_id` or `created_at` on an `OPEN` row must update the key.
- `DELETE` of an `OPEN` row must remove the entry.

Conditional indexes also require proper statistics. After bulk data loads or major shifts in status ratios, check statistics and actual plans. PostgreSQL and SQL Server have statistics associated with the filtered set; how they are updated and used differs.

Before creating an index in production, evaluate build time, lock behavior, disk space, replication lag, and I/O impact. Use online/concurrent index creation options when supported by the database engine and operational workflow; do not assume every engine or every index type has the same level of online capability.

## 11. Partial Index Testing Workflow

1. **Select a query from the workload:** identify a slow or frequent query operating on a data subset.
2. **Measure the predicate ratio:** collect counts of rows matching and not matching the condition, along with trends over time.
3. **Capture a baseline:** SQL, parameters, execution plan, row counts, logical/physical reads, CPU, elapsed time, and cache state.
4. **Verify the predicate:** ensure the query predicate implies the index predicate and is recognized by the engine's optimizer.
5. **Design the key:** select equality, range, join, and order columns appropriate within the subset.
6. **Check engine capabilities:** use partial, filtered, function-based, or emulation solutions appropriate for the DBMS.
7. **Create the index in a test environment:** record creation time and index size.
8. **Re-measure with multiple parameters:** test common/rare values, different statuses, and prepared statements if the application uses them.
9. **Evaluate writes:** measure `INSERT`/`UPDATE`/`DELETE`, especially operations that move rows into or out of the predicate.
10. **Check overall workload:** observe cache, storage, index count, maintenance windows, and other affected queries.
11. **Verify correctness:** compare results against the query without the index or the baseline plan.
12. **Monitor post-deployment:** confirm the optimizer continues selecting the index as data and distribution evolve.

## 12. Common Mistakes

- **Creating an index for a subset when queries lack a compatible predicate:** the optimizer cannot use the index to return a complete result.
- **Assuming every logically equivalent expression is recognized:** the engine's predicate prover has limits.
- **Using clock-dependent conditions:** the row set does not automatically change over time if the engine cannot maintain that predicate.
- **Mistaking MySQL's generated-column index for a partial index:** rows outside the set can still have entries containing `NULL`.
- **Ignoring key column order:** a row-filtering predicate does not replace key design for equality, range, and `ORDER BY`.
- **Predicate too broad:** the index is nearly full-table size while still carrying its own maintenance overhead.
- **Predicate too narrow:** many real-world queries cannot use the index.
- **Creating one index per tenant:** index count grows rapidly and becomes hard to operate.
- **Ignoring state transitions:** `UPDATE` statements can add/remove entries and increase write amplification.
- **Measuring only SELECT:** overlooking `INSERT`, `UPDATE`, `DELETE`, index builds, and maintenance.
- **Not testing prepared statements:** plan cache or parameters may prevent the optimizer from proving the predicate.

## 13. Scope of Application Evaluation Checklist

- [ ] Selected a query backed by real metrics and frequency.
- [ ] Measured the percentage of rows satisfying the predicate and the stability of the subset.
- [ ] Confirmed the query predicate implies the index predicate.
- [ ] Checked predicate limitations and syntax of the database engine.
- [ ] Separated the row-filtering predicate from key columns for search/sort.
- [ ] Tested parameterization, prepared statements, and plan caching.
- [ ] Confirmed the actual execution plan uses the expected index.
- [ ] Measured logical reads, physical reads, duration, and index size.
- [ ] Evaluated `INSERT`/`UPDATE`/`DELETE` and state transitions.
- [ ] Considered unique constraints, NULL semantics, and business correctness.
- [ ] Compared benefits against a composite index or partitioning where appropriate.
- [ ] Checked impact on the overall workload and maintenance procedures.

A partial or filtered index works best when a subset is small, stable, and frequently queried. The predicate decides which rows are stored; the key columns decide how data is searched and ordered. Verify that the optimizer can prove query condition compatibility, understand the exact mechanics of your database engine, and measure both read benefits and write costs before putting the index into production.
