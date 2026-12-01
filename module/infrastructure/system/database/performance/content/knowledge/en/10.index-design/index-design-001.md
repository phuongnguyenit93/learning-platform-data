# Selecting Indexes Based on Critical Queries and Actual Predicate Sets

An index is an auxiliary data structure that helps a database management system locate, sort, or verify data without scanning the entire table in every case. However, adding an index does not automatically make a system faster. Every index consumes storage, must be updated when data changes, consumes cache, and can increase the cost of INSERT, UPDATE, and DELETE operations. A good index must serve critical queries in the actual workload at an acceptable overall cost.

In the **Index Design** chapter, this lesson guides you through selecting indexes based on critical queries and actual predicate sets. The content aligns with the goal of the **DATABASE_PERFORMANCE** module: optimizing performance based on workload measurement, execution plans, statistics, and data access mechanisms. We start from the queries and filter predicates that the application actually executes, and only then decide on the index type, column order, covering columns, and verification method.

The overarching principle is to design indexes around the workload, not based on intuition or a single isolated SQL statement. An index is worth keeping only when its measurable benefit to critical queries outweighs its storage, maintenance, and side-effect costs on other operations.

## Learning Objectives

After completing this lesson, you will be able to:

- Collect and rank critical queries before proposing indexes.
- Inspect filter predicates, join predicates, sort orders, and projected columns to determine access requirements.
- Choose among B-tree, composite indexes, covering indexes, partial indexes, expression indexes, and specialized index types suited to the data type.
- Determine column order in a composite index based on equality, range, ORDER BY, prefix, and reusability.
- Evaluate selectivity, cardinality, data distribution, and skew instead of looking solely at the number of distinct values.
- Identify duplicate, redundant, or rarely used indexes.
- Balance read benefits against write, storage, cache, and maintenance costs.
- Verify designs using execution plans and before/after load benchmarks on representative data.

## 1. Start from the Workload, Not from a List of Columns

An index is useful only when it supports one or more real query patterns. Before creating an index, you need to understand how the application reads and writes data.

For each query group, collect at minimum:

- The normalized SQL statement or query fingerprint.
- Execution frequency and total time consumed.
- Average latency along with p95/p99 if available.
- WHERE predicates and JOIN predicates.
- Columns used in ORDER BY, GROUP BY, and DISTINCT.
- Columns actually returned in SELECT.
- Estimated rows and actual rows.
- Pages read, buffer hits, I/O, and temporary data.
- Common, rare, and skewed parameter values.
- The query's impact on transactions, locks, and other workloads.

The slowest query is not always the top priority. A query taking 10 seconds once a day may have less impact than a query taking 5 ms that repeats hundreds of thousands of times per minute. Conversely, a rare query serving a critical business operation may still warrant priority. You need to combine resource consumption, user-facing latency, and business criticality.

### 1.1. Cataloging Queries

You can group the workload by access pattern:

| Query Group | Common Predicates | Access Goal |
|---|---|---|
| Key lookup | id = ? | Find a single row quickly |
| Tenant and status lookup | tenant_id = ? AND status = ? | Find a small group of rows |
| Time-based history | tenant_id = ? AND created_at BETWEEN ... | Scan a bounded range |
| Sorted listing | status = ? ORDER BY created_at DESC | Filter and return results in order |
| Foreign-key join | child.parent_id = parent.id | Find related rows |
| Existence check | EXISTS (... WHERE key = ?) | Confirm at least one row exists |
| Aggregate report | WHERE date range GROUP BY category | Read many rows and aggregate |
| Text search | text search on content | Search by words or phrases |

This catalog serves as the input for index selection. Not every group requires a dedicated index. A single composite index may support multiple queries, or the optimizer may choose a sequential scan as more efficient than index access for a report that reads most of the table.

### 1.2. Selecting Target Queries

Suppose an e-commerce system has three queries:

~~~sql
-- Q1: look up a single order for a tenant.
SELECT order_id, status, total
FROM orders
WHERE tenant_id = 42
  AND order_id = 830154;

-- Q2: fetch recent paid orders for a tenant.
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;

-- Q3: aggregate revenue by status within a time range.
SELECT status, SUM(total)
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-01 00:00:00'
GROUP BY status;
~~~

Q1 is a point lookup; Q2 combines equality predicates, ordering, and row limiting; Q3 is a range scan plus aggregation. They may require different access paths. Before creating an index, check whether the table already has a primary key or existing indexes supporting Q1, Q2, and Q3, and how much data the current plan reads.

## 2. Reading a Query's Predicate Set

Each query can use multiple types of predicates. Classifying them helps determine which columns should lead the index, which define the scan range, and which are only needed to return results.

### 2.1. Equality Predicates

Example:

~~~sql
WHERE tenant_id = 42
  AND status = 'PAID'
~~~

Equality predicates typically pinpoint a single value or a group of keys in a B-tree. When multiple columns use equality comparisons, a composite index can place these columns first, followed by range or sort columns.

There is no universal rule that the column with the highest cardinality must always come first. The order also depends on:

- Whether other queries use a prefix of the index.
- Which column is always present in predicates.
- Value distribution and skew.
- Whether columns are filtered independently or in combination.
- Whether ORDER BY or GROUP BY needs to be supported.
- Whether the DBMS optimizer supports skip scan or a similar technique.

### 2.2. Range Predicates

Example:

~~~sql
WHERE created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-01 00:00:00'
~~~

In a composite B-tree, once the equality prefix is fixed, the range column typically defines a contiguous region to scan. Columns placed after a range column generally have limited ability to further narrow the search bounds in a simple way, although they can still help with index-level filtering or ordering in some situations.

Therefore, a common pattern is equality columns first, followed by the range column. Still, you should examine ORDER BY, other queries, and DBMS capabilities before deciding.

### 2.3. JOIN Predicates

Example:

~~~sql
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;
~~~

An index on `order_items(order_id)` can help locate the line items for each order. If the query also filters by `product_id` or sorts by another column, you can consider a composite index tailored to the access pattern.

The primary key on the referenced table usually already has an index. However, many DBMSs do not automatically create an index on the foreign-key column of the child table. If the workload frequently joins or deletes/updates parent records, check the child-table index and the specific DBMS requirements.

### 2.4. Sort Clauses

Example:

~~~sql
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 50
~~~

An index with prefix `tenant_id` followed by `created_at` can both locate the right tenant and return rows in chronological order, reducing or eliminating a sort step. ASC/DESC direction, NULL ordering, and backward scan capability depend on the DBMS and index type. B-trees can typically be scanned in both directions, though multi-column combinations with mixed sort directions may require explicit direction declarations.

### 2.5. Grouping and Aggregation Clauses

GROUP BY or DISTINCT can benefit from data already sorted by the grouping keys, but an index does not automatically eliminate all aggregation costs. If the query needs to read most of the table, a sequential scan paired with a hash aggregate can be cheaper than going through an index.

Inspect input row counts, number of groups, sort/hash operations, and temporary data in the execution plan before creating an index solely to support GROUP BY.

## 3. Understanding B-Tree and the Prefix Principle

### 3.1. B-Tree as the Common Choice for Relational Queries

B-tree is the default or most common index type in many relational DBMSs. It maintains keys in sorted order, supporting:

- Equality comparisons on keys.
- Range scans from one value to another.
- Returning data in key order.
- String prefix matching under appropriate conditions.
- Combining multiple columns in a composite index.

With a B-tree, the DBMS traverses branch pages down to the leaf pages containing the target keys. When reading a range, it locates the starting point and scans subsequent entries.

### 3.2. Composite Indexes and Leftmost Prefix

A composite index stores multiple columns in the defined order. Example:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

With this order, the following queries can typically use a prefix of the index:

~~~sql
-- Uses tenant_id.
WHERE tenant_id = 42

-- Uses tenant_id and status.
WHERE tenant_id = 42 AND status = 'PAID'

-- Uses equality prefix and range/order on created_at.
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at DESC
~~~

A query that filters only on `status` without `tenant_id` generally cannot locate a contiguous key range efficiently using this index's prefix. Some DBMSs support skip scan or similar techniques under suitable conditions, but you should not rely on that capability without verifying it.

Leftmost prefix does not mean the index is useful only when a query uses every column. Leading prefixes can still serve queries with fewer columns. However, a query that uses only middle or trailing columns typically cannot exploit the B-tree structure as efficiently as an index starting with those columns.

### 3.3. Ordering Equality Columns

Suppose a common query has:

~~~sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
ORDER BY created_at DESC
~~~

You can design:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

The two equality columns precede the range/sort column. The order between `tenant_id` and `status` should account for other queries. If many queries filter only by `tenant_id`, putting `tenant_id` first enables prefix reuse. If most queries filter by `status` independently without `tenant_id`, an index starting with `status` may need separate evaluation. However, a new index also increases write costs and should not be created just for a rare query.

High cardinality can give a column strong filtering power, yet a low-cardinality column can still be useful when combined with other columns. For example, `status` may have only a few values, but `(tenant_id, status, created_at)` can still serve queries effectively.

### 3.4. Range Columns and ORDER BY Columns

In a B-tree, once the equality prefix is fixed, the next column can be used both to scan a range and to return rows in order. If there are multiple range columns or complex sort orders, inspect the specific plan.

Example query:

~~~sql
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50
~~~

A candidate index is:

~~~sql
CREATE INDEX idx_orders_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC);
~~~

The `order_id` column acts as a tie-breaker to establish a deterministic order when multiple orders share the same `created_at`. Including this column in the index may be necessary to support the full ordering and keyset pagination.

### 3.5. Wider Multi-Column Indexes Are Not Always Better

The wider an index is:

- The more storage it consumes.
- The fewer entries fit on a single page.
- The more cache it consumes.
- The higher the update cost when indexed columns change.
- The longer the time required for builds, vacuum/reorganization, and backups.

Keep indexes only as wide as needed for the workload. A large index may cover many queries while incurring heavy write costs and degrading cache efficiency.

## 4. Using Selectivity and Data Distribution Properly

### 4.1. Selectivity

Selectivity describes the fraction of rows matching a predicate. When a predicate selects only a very small fraction of the table, index access is usually advantageous. When a predicate selects most of the table, a sequential scan can be cheaper.

Example table with 10 million rows:

| Predicate | Matching Rows | Selectivity |
|---|---:|---:|
| order_id = a unique key | 1 | 0.00001% |
| tenant_id = small tenant | 2,000 | 0.02% |
| status = 'PAID' | 7,000,000 | 70% |
| created_at on a peak day | 900,000 | 9% |

This table is illustrative only. Selectivity does not establish a fixed threshold for choosing between an index and a scan. Cost also depends on the number of columns read, cache, clustering, storage, and how the optimizer estimates costs.

### 4.2. Cardinality and Number of Distinct Values

The cardinality of a column is commonly used to describe the number of distinct values or the row count of a dataset depending on context. A column with many distinct values can have good selectivity, though not always. If a column has 1 million values but most queries filter on a single group accounting for 80% of rows, an index may not help much.

Conversely, a `status` column with only three values can still be useful when combined with `tenant_id` or `created_at`. Do not select indexes based solely on distinct value counts.

### 4.3. Skew and Representative Parameters

Data is rarely uniformly distributed. One tenant may account for 50% of orders; many other tenants may have only a few hundred rows. One status may dominate nearly the entire table. The same query fingerprint can run fast for a small tenant yet slowly for a large tenant.

When designing indexes, measure across multiple parameter groups:

- Small, medium, and very large tenants or customers.
- Common and rare statuses.
- Narrow and wide time ranges.
- Hot keys and infrequently accessed keys.

Statistics must be sufficiently fresh and descriptive of the distribution. If the optimizer misestimates cardinality, it may pick an inappropriate scan or index access. Compare estimated rows with actual rows.

### 4.4. Clustering and Locality

If the index key order closely matches the physical order of the data, a range scan can read fewer pages. If matching rows are scattered across many pages, index lookups can trigger heavy random I/O. A query reading a large portion of the table may run faster via a sequential scan.

Some DBMSs track correlation or clustering factor statistics to estimate the relationship between index order and physical location. Use the metrics provided by your DBMS rather than relying solely on selectivity.

## 5. Covering Indexes and INCLUDE Columns

### 5.1. When Is Covering Needed?

If a query filters on some columns and returns others, the DBMS may need to read the index and then access the table to fetch the remaining columns. A covering index stores additional projected columns to reduce table lookups under conditions supported by the DBMS.

Example:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

A design in PostgreSQL could be:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

Columns in INCLUDE are stored at the leaf level to support returning results without participating in key ordering like key columns. This can enable an index-only scan when visibility and data-state conditions permit. It does not guarantee the DBMS will always avoid table access.

### 5.2. Do Not Include Every Column in an Index

An overly wide covering index can grow nearly as large as the table itself, consuming cache and increasing write overhead. Add only columns used by critical queries where the benefit is measurable.

If a query returns large JSON payloads or long text, putting the entire payload into an index is rarely sensible. Consider fetching only the necessary metadata or separating the detail-read path.

### 5.3. Syntax Differences Across DBMSs

PostgreSQL supports INCLUDE in B-tree indexes. SQL Server also provides INCLUDE syntax for nonclustered indexes. MySQL/InnoDB typically implements covering indexes by placing projected columns in the index key; storage layout and cost differ. Do not copy syntax across DBMSs without checking the documentation.

## 6. Partial Indexes and Filtered Indexes

A partial index indexes only the rows that satisfy a predicate. Several DBMSs provide partial or filtered indexes, though syntax and usage requirements vary.

PostgreSQL example:

~~~sql
CREATE INDEX idx_orders_unpaid_created
ON orders (tenant_id, created_at DESC)
WHERE status IN ('PENDING', 'PROCESSING');
~~~

If the application frequently searches for incomplete orders:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status IN ('PENDING', 'PROCESSING')
ORDER BY created_at DESC;
~~~

Because the index contains only a subset of the data, it can be smaller than a full-table index and reduce maintenance overhead for rows that do not satisfy the predicate. However:

- The query must include a predicate that the optimizer can prove is compatible with the index predicate.
- Parameterized queries or complex expressions can make it harder for the optimizer to prove implication.
- Rows changing status may be inserted into or removed from the index, incurring write cost.
- Do not use a partial index if the workload regularly queries across all statuses.

SQL Server's filtered index has a similar concept but its own syntax and restrictions. MySQL does not support general partial indexes like PostgreSQL; you may need generated columns, partitioning, or a different design depending on the problem.

## 7. Expression Indexes and Generated Columns

When a workload frequently filters on an expression, consider an index on the expression or on a precomputed column.

PostgreSQL example:

~~~sql
CREATE INDEX idx_users_lower_email
ON users (lower(email));
~~~

The query must use a matching expression:

~~~sql
SELECT user_id
FROM users
WHERE lower(email) = lower('User@example.test');
~~~

An expression index can support case-insensitive searches according to the defined expression. Verify collation and function semantics. If a query uses a different expression, the index may not be used.

A generated column is a column computed by the DBMS from an expression according to system rules. An index on a generated column can clarify how the expression is used and can be helpful when multiple queries apply the same transformation. However, it incurs extra storage or computation overhead on writes depending on the generated column type and DBMS.

Do not create an expression index just to avoid rewriting a query if the query runs infrequently or if the expression can be rewritten into a simpler range predicate.

## 8. Choosing Index Types by Query and Data Type

B-tree is a common default, but it is not suited for every kind of search.

| Index Type | Best Suited For | Notes |
|---|---|---|
| B-tree | Equality, range, ORDER BY, matching prefixes | Most common type for relational columns |
| Hash | Equality lookups in supporting DBMSs | Does not serve ranges or ordering |
| GIN | Array membership, JSONB, full-text in PostgreSQL | Index can be large; updates have overhead |
| GiST | Spatial data, ranges, and supported operators | Effectiveness depends on operator class |
| BRIN | Very large tables with physical key correlation | Small, but may return false positives requiring recheck |
| Full-text | Word/semantic text search per engine | Different from ordinary LIKE prefix matching |
| Spatial/R-tree family | Geometric, region, and distance queries | Uses specialized index/operator types |

Index type names and supported features depend on the DBMS. For example, GIN, GiST, and BRIN are PostgreSQL types; other systems offer comparable mechanisms, though not necessarily with the same names or semantics.

### 8.1. B-Tree for Equality and Range

Use B-tree when the workload searches by key, scans ranges, or needs ordered data. It is usually the first option to evaluate for primary keys, foreign keys, timestamps, and common filter columns.

### 8.2. Hash for Equality

Hash indexes support only equality comparisons per DBMS capabilities, not range scans or ORDER BY. In many systems, B-trees already handle equality lookups well, so hash indexes are not inherently better. Choose one only with evidence and a clear understanding of its implementation characteristics.

### 8.3. GIN for Multi-Valued Structures

In PostgreSQL, GIN can support array element lookups, JSONB operators, or full-text search. Example:

~~~sql
CREATE INDEX idx_documents_tags
ON documents USING GIN (tags);
~~~

Suitable for queries checking array membership when supported by the operator class. GIN can produce large indexes and increase insert/update overhead; measure ingest speed and vacuum/maintenance behavior.

### 8.4. GiST for Spatial and Range Data

GiST supports multiple operator classes and is commonly used for spatial data, overlap searches, or range types. Do not choose GiST merely because data spans multiple columns; confirm that the query operators are supported.

### 8.5. BRIN for Large Physically Correlated Data

BRIN stores summaries per block range and is typically much smaller than a B-tree. It works well when column values correlate with physical storage order, such as an events table appended roughly in time order. Time-range queries can skip many block ranges, though remaining blocks still require rechecking and may contain non-matching rows.

## 9. Indexes for JOINs, Foreign Keys, and Uniqueness

### 9.1. Join Columns

If queries frequently join a child table to a parent table on a foreign key, an index on the child table's foreign-key column can help locate related rows.

~~~sql
SELECT o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.order_id = 830154;
~~~

An index on `order_items(order_id)` can help locate the line items of an order. However, if the table is very small or the query reads most of the child table, a scan can still be cheaper.

### 9.2. Unique Indexes

A unique index both accelerates access and enforces uniqueness. Example:

~~~sql
CREATE UNIQUE INDEX uq_users_email
ON users (email);
~~~

A unique constraint or primary key is typically enforced by the DBMS using a unique index or equivalent structure. Do not add another index that completely duplicates a primary key or unique index unless there is a genuine difference in column order or covering columns.

Uniqueness also helps the optimizer infer cardinality and join behavior. However, for nullable columns, uniqueness rules and handling of multiple NULLs vary across DBMSs; check the semantics of the product you use.

### 9.3. Indexes on the Foreign-Key Side

An index on the child table can help find referencing rows during joins, deletes, or updates to parent records. Some DBMSs automatically create indexes for primary keys but not for foreign keys. Therefore, inspect the schema and workload rather than assuming a foreign-key constraint implies an index already exists.

## 10. Avoiding Redundant and Duplicate Indexes

Two indexes may be exact duplicates, or one index may have a prefix that covers the queries served by another index. Example:

~~~sql
CREATE INDEX idx_orders_tenant
ON orders (tenant_id);

CREATE INDEX idx_orders_tenant_status
ON orders (tenant_id, status);
~~~

The second index has leftmost prefix `tenant_id`, so it can serve some queries filtering only on `tenant_id`. However, you cannot assume the first index is always redundant: the smaller index may be cheaper to scan, or they may differ in uniqueness, predicate, collation, direction, or INCLUDE columns. Examine actual queries and plans.

Signs an index warrants review:

- Unused over a sufficiently long period and representative workload.
- Shares identical key columns, direction, predicate, and storage options with another index.
- Is a prefix of a wider index with no operational reason to keep it separate.
- Incurs significant write cost while providing low read benefit.
- Was created for a retired query or legacy schema.
- Is overly wide and causes cache pressure.

Before dropping an index, check the statistics retention window, counter resets, periodic jobs, rare but critical queries, dependent constraints, and future usage. Never drop an index based solely on a few hours of dashboard metrics.

## 11. Write Cost of Indexes

Every index is a structure that must stay synchronized with the table data. On INSERT, the DBMS must insert entries into affected indexes. On DELETE, entries must be removed or marked according to the storage engine's mechanism. On UPDATE modifying indexed columns, the DBMS must update both old and new entries.

Costs can include:

- More pages written and larger transaction log/WAL volume.
- Higher I/O and CPU for updating index structures.
- Larger database size, backup size, and replication traffic.
- Higher buffer cache pressure as indexes compete with table data for memory.
- Page splits or fragmentation when inserting keys into the middle of the structure.
- Contention on hot index pages when multiple sessions write to similar key ranges concurrently.
- Time and resources needed for builds, rebuilds, or vacuum/reorganization.

For read-heavy workloads, adding indexes can be worthwhile. For heavy ingest workloads, redundant indexes can noticeably degrade throughput. For mixed workloads, measure both the read queries that benefit and the write operations that are affected.

### 11.1. Hot Pages and Sequential Keys

An index on monotonically increasing keys can cause multiple sessions to insert at the trailing edge of the B-tree. Depending on the DBMS, configuration, and concurrency level, this can create page contention. Conversely, random keys spread insert locations across the tree but increase page splits and random I/O. No single key strategy is optimal for every scenario; monitor wait events, write throughput, and index structure.

### 11.2. Fill Factor and Maintenance

Some DBMSs allow tuning fill factor or a similar parameter to reserve free space on index pages, reducing page splits under certain write patterns. In return, the index becomes larger and may require more I/O on reads. This is an engine- and workload-dependent parameter and should be tuned only with evidence of page splits or contention.

Index maintenance also requires planning: rebuilds can consume heavy I/O, CPU, temporary storage, and may acquire locks or restrict concurrency depending on the DBMS. Check the online/concurrent capabilities of your specific version before running maintenance in production.

## 12. Indexes and Partitioning Solve Different Problems

Partitioning divides data into physical or logical segments by a partition key. Indexes help locate entries within a dataset. The two techniques complement each other rather than fully replacing one another.

For example, an `events` table partitioned by month can use partition pruning to access only the required partitions. Within each partition, a B-tree index on `tenant_id` or `event_type` can locate a smaller subset of rows.

Not every partition needs the same indexes. If queries always filter by time and read most of a partition, a scan may make sense. If queries target a single tenant within a partition, a local index can help. Evaluate the size of each partition, the number of partitions accessed, and index management overhead.

## 13. Workload-Driven Index Design Process

### Step 1: Collect Critical Queries

Use query fingerprints, slow query logs, DBMS statistics, and application traces to compile a list of query patterns. Record frequency, total time, p95/p99, rows read, I/O, and business impact.

### Step 2: Analyze Predicates and Projections

For each query, document:

- Columns in equality predicates.
- Columns in range predicates.
- Columns used for joins.
- Columns in ORDER BY/GROUP BY.
- Columns required in the output.
- Row limits and ordering requirements.
- Common, rare, and skewed parameter values.

### Step 3: Inspect Existing Indexes

Review primary keys, unique indexes, foreign-key indexes, and other existing indexes. Compare key order, direction, predicates, INCLUDE columns, collations, and index types. Check whether an existing index already serves the same query fingerprint.

### Step 4: Propose a Minimal Design

Choose the index type and column order to support the highest-impact queries at reasonable cost. Typically consider the equality prefix first, then range/order columns, and then covering columns if the benefit is large enough. Avoid creating a separate index for every predicate.

### Step 5: Estimate Read and Write Costs

Estimate index size, column count, data width, covered row count, and update frequency. Determine whether the table experiences a heavy write workload. Consider a predicated index to store only the needed subset of rows when the DBMS supports it.

### Step 6: Prototype and Inspect Execution Plans

In an appropriate test environment or change workflow, create the index and capture before/after plans. Examine access paths, estimated/actual rows, buffers, sorts, loops, and execution time. Verify that target queries actually use the index and do not cause regressions in other plans.

### Step 7: Benchmark the Full Workload

Run representative load with varied parameters and concurrency. Measure latency, throughput, CPU, I/O, log bytes, lock waits, and write speed. An index may speed up SELECTs while reducing INSERT/UPDATE throughput.

### Step 8: Monitor Post-Deployment

Track index usage, storage size, cache behavior, query digest latency, and write overhead. Retain before/after evidence and a rollback plan in case results degrade.

## 14. Example Index Design for a Sales Workload

Suppose the `orders` table has tens of millions of rows. Critical queries:

~~~sql
-- Q1: look up by tenant and order_id.
SELECT order_id, status, total
FROM orders
WHERE tenant_id = 42
  AND order_id = 830154;

-- Q2: list the tenant's most recent PAID orders.
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;

-- Q3: time-based report.
SELECT status, COUNT(*), SUM(total)
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at < TIMESTAMP '2026-12-01 00:00:00'
GROUP BY status;
~~~

Assume Q1 is already supported by a primary key or unique index on `(tenant_id, order_id)`. There is no need to create a duplicate index for Q1.

For Q2, you can test an index:

~~~sql
-- PostgreSQL example.
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC)
INCLUDE (order_id, total);
~~~

This index places the equality predicates first, followed by the sort column. INCLUDE can reduce table accesses if the DBMS confirms an index-only scan is feasible. If writes are heavy or the index is too wide, test removing INCLUDE and measure the difference.

Q3 filters `tenant_id` with equality and `created_at` with a range, without filtering `status`. Because Q2's index places `status` between `tenant_id` and `created_at`, it does not necessarily serve Q3 as well as an index ordered as:

~~~sql
CREATE INDEX idx_orders_tenant_created
ON orders (tenant_id, created_at);
~~~

Should you create this second index? Evaluate whether Q3's frequency and total execution time are large enough, how many rows the time range selects, and whether the existing index can serve it via scan or DBMS skip scan. If Q3 reads most orders in the month, a sequential scan on a partition or table may be cheaper. Adding the index will increase the cost of every write on `orders`.

The final design must be decided using the workload profile and benchmarks, not merely from the surface appearance of three SQL statements.

## 15. Reading Execution Plans to Verify Indexes

Once you have a hypothesis about an index, inspect the plan. Key questions include:

- Does the DBMS use the proposed index?
- Which predicates act as index conditions, and which remain filters?
- Are estimated rows close to actual rows?
- How many loops and how many table accesses occur?
- Is there an extra sort despite the index order?
- How do buffer hits/reads change?
- Is there any spill or temporary I/O?
- Do parse/plan time and execution time change?

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

EXPLAIN ANALYZE actually executes the query. Run it in an appropriate environment with representative data; for write statements, it can make real modifications. A plan showing an Index Scan is not automatically better than a Seq Scan. Compare actual rows, buffers, timing, and overall cost.

In MySQL, use EXPLAIN or EXPLAIN ANALYZE (if supported by your version) to inspect the chosen key, access type, estimated rows, actual timing, and iterators. SQL Server provides actual execution plans and IO/time statistics. Naming and interpretation differ across DBMSs; use the tools appropriate for the version you operate.

## 16. Common Index Design Mistakes

**Creating an index for every column in WHERE.** Many single-column indexes can inflate write overhead without serving multi-predicate combinations properly. Examine query patterns and composite indexes.

**Always putting the highest-cardinality column first as a rigid rule.** Column order depends on workload prefixes, equality/range predicates, ORDER BY, and parameter distribution.

**Assuming wider indexes are always better.** Covering columns enlarge the index and increase maintenance overhead. Add them only when the measured benefit justifies the cost.

**Creating an index simply because a full scan appears.** A full scan can be the cheapest option when a query reads most of the table or when the table is small.

**Ignoring write costs.** Every index adds work to INSERT, UPDATE, and DELETE operations and can introduce contention.

**Assuming one index works equally well for every tenant or parameter.** Skew can make a plan fast for a small tenant yet poor for a large tenant.

**Ignoring existing indexes.** A primary key, unique index, or composite index with a matching prefix may already exist.

**Dropping an index because it saw little use over a short window.** Statistics may have been reset, and rare queries or periodic jobs may not have run during the observation window.

**Failing to re-benchmark the full workload.** Improving one query can reduce write throughput or regress other queries.

## 17. Checklist Before Creating or Dropping an Index

- [ ] Have you identified query fingerprints and query criticality?
- [ ] Have you collected frequency, total time, p95/p99, and resource consumption?
- [ ] Have you listed equality, range, join, order, group, and projection columns?
- [ ] Have you examined data distribution, selectivity, cardinality, and skew?
- [ ] Have you checked existing indexes, primary keys, unique indexes, and foreign keys?
- [ ] Have you determined column order and prefixes serving critical queries?
- [ ] Have you considered covering, partial, or expression indexes where justified?
- [ ] Have you estimated index size and write maintenance overhead?
- [ ] Have you checked for potential page contention, page splits, and cache pressure?
- [ ] Have you compared before/after execution plans using representative parameters?
- [ ] Have you benchmarked reads, writes, and concurrency together?
- [ ] Do you have monitoring metrics and a rollback plan ready?

## Conclusion

Index selection must begin with critical queries and actual predicate sets. Understand whether queries filter by equality or range, which columns they join on, what ordering they require, and which columns they return. Composite B-trees generally serve equality prefixes combined with range/order well; covering indexes can reduce table lookups; partial and expression indexes can help with specific predicate patterns; and GIN, GiST, BRIN, or full-text indexes suit specialized data structures.

A good index must balance read benefits against write, storage, cache, and maintenance costs. Selectivity, cardinality, skew, and locality must be measured on representative data. Ultimately, execution plans and full-workload benchmarks confirm whether a design is effective. Create fewer indexes with clear justification, measure before and after, and continue monitoring post-deployment.
