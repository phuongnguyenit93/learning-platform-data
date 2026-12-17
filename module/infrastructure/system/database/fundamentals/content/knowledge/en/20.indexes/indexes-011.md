# Introductory Execution Plan Reading Before Optimizing

An admin page takes several seconds to display an orders list. The SQL query is short: filter orders by customer, sort by creation date, and fetch the 20 newest rows. The engineering team added an index, yet the screen remains slow. Someone else suggests adding several more indexes.

Before modifying data structures, answer these questions: How many rows is the DBMS reading to return 20 rows? Is it using an index? Is there an expensive sort or join step? Are row estimates close to reality? Does the slowdown lie in the query, lock waits, disk reads, network transfer, or application processing?

An **execution plan** describes how a DBMS intends to execute—or actually executed—a query. It shows steps such as scans, seeks, joins, sorts, and aggregates, along with cost estimates or runtime metrics depending on the tool.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module. The goal is building an introductory foundation for reading execution plans before optimizing: understanding plan trees, recognizing common operators, comparing estimated vs. actual rows, knowing when indexes help, and knowing when sequential scans are appropriate. Examples compare PostgreSQL, MySQL, SQL Server, SQLite, and Oracle.

## 1. Learning Objectives

After this lesson, you can:

- Explain what execution plans are for and why the same SQL query can yield different plans.
- Distinguish estimated plans from actual plans.
- Read plan tree structure from scan, filter, join, and sort through aggregation.
- Understand introductory meanings of cost, rows, width, actual time, loops, and buffer statistics.
- Recognize sequential/table scan, index scan, index seek, bitmap scan, and index-only access.
- Distinguish Nested Loop, Hash Join, and Merge Join.
- Spot row misestimation, sort/hash spills, excessive row reads, and unsuitable indexes.
- Use `EXPLAIN` or equivalent tools safely, knowing some modes execute the query.
- Follow a workflow: baseline measurement, reading plans, changing one variable, and re-measuring.

## 2. What Is an Execution Plan?

### 2.1. DBMSs do not run SQL in written clause order

SQL is a declarative language. The author describes the desired result, while the DBMS decides how to fetch data and combine steps.

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Logically, the query selects rows from `orders`, filters customer and status, sorts by date/ID descending, and returns up to 20 rows. Yet the DBMS might scan the whole table, use an index on `customer_id`, use a composite index on `customer_id/status/date`, or read an index and probe the table for missing columns.

Candidate strategies yield the same logical output at different costs and latencies. The optimizer selects a strategy suited to the data, statistics, indexes, parameters, and configuration.

### 2.2. The optimizer picks the plan

The **query optimizer** analyzes the SQL statement, schema, indexes, data statistics, constraints, and parameters to choose a plan.

```mermaid
flowchart TD
    A["SQL query and parameters"] --> B["Parse and validate"]
    B --> C["Rewrite / normalize"]
    C --> D["Optimizer"]
    E["Schema, indexes, constraints"] --> D
    F["Data statistics"] --> D
    D --> G["Execution plan"]
    G --> H["Executor reads/writes data"]
    H --> I["Query results"]
```

Optimizers usually compare alternatives via a cost model. They do not necessarily execute every possible plan to test them; search algorithms and candidate space depend on the DBMS.

### 2.3. Plans can change

The same SQL statement can receive a different plan when row counts or data distributions shift, statistics update, indexes are added/dropped, parameters have differing selectivity, the DBMS upgrades, or memory/parallelism settings change. Development-environment plans do not necessarily represent production.

## 3. Estimated Plans vs. Actual Plans

### 3.1. Estimated plan

An estimated plan shows how the optimizer **predicts** a query will run: chosen nodes, estimated row counts, costs, and metadata about indexes, joins, sorts, and parallelism. Estimated plan tools typically do not execute the query just to generate the plan, though you should verify specific DBMS behavior.

### 3.2. Actual plan

An actual plan is gathered while the query genuinely executes. Depending on the DBMS, it reports actual rows, actual time, loops, buffers/logical reads, memory usage, and spill information. It lets you compare predictions against runtime reality.

### 3.3. Actual plans may execute the SQL statement

Some tools must run the query to collect actual statistics. Therefore, `SELECT` can read large volumes of data; `UPDATE`/`DELETE` can actually modify data; stored procedures can trigger side effects. Rolling back will not undo external emails or API calls already dispatched.

Check the execution mode before gathering actual plans in production. For write statements, prefer estimated plans or isolated test environments if the goal is solely seeing what the optimizer intends.

## 4. Reading a Plan Tree

### 4.1. Each node is a processing step

Plans are usually represented as trees. Child nodes feed rows up to parent nodes.

```text
Limit
  -> Sort
       -> Filter
            -> Table Scan orders
```

Reading top-down shows the final shaping steps; reading bottom-up reveals how data is fetched, filtered, joined, sorted, and limited. When analyzing runtime execution, reading from leaf nodes upward is often helpful.

### 4.2. Example plan with an index

```text
Limit: 20 rows
  -> Index Scan using idx_orders_customer_status_date
       Index Cond:
         customer_id = 101
         AND status = 'PAID'
```

An index can support both filter predicates and date ordering. If key order matches, the DBMS can skip a separate sort step. Always verify on real plans rather than guessing from index names.

### 4.3. Do not arbitrarily sum costs across all nodes

In many plan trees, a parent node's cost already includes the estimated costs of its child nodes. Summing every node's cost double-counts work. Check your DBMS's exact definition and compare whole plans within the same context.

## 5. Common Plan Fields

| Field | Introductory meaning | How to use |
|---|---|---|
| Node / Operation | Processing step: scan, join, sort. | Identify what the DBMS is doing. |
| Estimated Rows | Row count predicted by optimizer. | Compare against actual rows. |
| Actual Rows | Real row count at runtime. | Spot estimation errors. |
| Cost | Cost estimate per DBMS model. | Compare candidate plans in the same context. |
| Width | Estimated row width; PostgreSQL typically reports bytes. | Understand intermediate data size. |
| Actual Time | Node timing per tool reporting convention. | Locate slow steps; read alongside loops. |
| Loops | Number of times a node ran. | Small per-loop nodes repeated many times can dominate cost. |
| Buffers / Reads | Pages/blocks hit or read. | Evaluate I/O and caching. |
| Filter | Predicate evaluated after node reads rows. | Spot rows filtered out late. |
| Index Cond / Seek Predicate | Predicate used to locate keys inside an index. | Distinguish index lookup from post-scan filtering. |
| Sort Method / Spill | Sorting strategy and memory/temp-disk usage. | Detect large sorts or disk spills. |

Field names vary across DBMSs. Understand the concepts rather than memorizing one product's formatting verbatim.

## 6. Cost Is Not Milliseconds

PostgreSQL might display:

```text
(cost=0.42..18.50 rows=25 width=64)
```

- **0.42**: startup cost, estimated cost before emitting the first row.
- **18.50**: total cost, estimated cost to complete the node.
- **rows=25**: estimated emitted row count.
- **width=64**: estimated average width of each row.

**Cost is not runtime in milliseconds.** Units and cost formulas are internal to each DBMS; never compare PostgreSQL cost numbers directly against SQL Server or Oracle cost numbers as equivalent units.

Startup cost matters for `LIMIT` queries because a plan can return the first row quickly even if its total cost is higher. Total cost matters when retrieving full results. The optimizer weighs these accordingly per query.

## 7. Estimated Rows vs. Actual Rows

### 7.1. Misestimation can cause poor choices

If the optimizer predicts a filter yields 10 rows yet reality returns 100,000 rows, it might pick a Nested Loop expecting a tiny outer input; at runtime, the inner node loops excessively. Conversely, predicting hundreds of thousands of rows when only 2 exist can pick an unsuitable scan.

### 7.2. Finding where misestimation starts

- Initial scan misestimates due to stale statistics or skewed data.
- Filter discards far more rows than expected.
- Two columns are correlated, yet the optimizer assumes independence.
- A join produces more rows than predicted.
- Current parameters differ from parameters used when the plan was compiled/cached.

Do not inspect only the top node. Early-node errors propagate up through joins and distort upper-level decisions.

### 7.3. Comparison example

| Node | Estimated rows | Actual rows | Observation |
|---|---:|---:|---|
| Index Scan orders | 20 | 22 | Close estimate. |
| Filter status | 15 | 18 | Minor variance. |
| Join customers | 15 | 18 | Reasonable on test data. |
| Seq Scan events | 10 | 120,000 | Huge discrepancy; investigate. |

Numbers are illustrative. No single error ratio automatically proves a plan is broken; evaluate impact on time, I/O, and parent nodes.

### 7.4. Loops change how numbers are read

In PostgreSQL, `actual rows` is typically reported per node execution alongside `loops`. If a node returns 5 rows on average across 10,000 loops, total rows processed can be substantial. Always read `actual rows`, `loops`, and `actual time` together; never assume a node is cheap merely because rows per loop looks small.

## 8. Scans: Where Does the DBMS Get Rows?

### 8.1. Sequential Scan / Table Scan

The DBMS reads table pages sequentially and applies predicates.

Pros: efficient when most rows are needed, avoids random jumping between index and table, suits small tables, and can leverage sequential I/O / parallel scans.

Cons: expensive on large tables when only very few rows are needed; may read large volumes discarded by filters.

**Sequential scan is not automatically a bad sign.** If a query returns 70% of a table, sequential scanning can beat index lookups plus repeated table probes.

### 8.2. Index Scan / Index Seek

The DBMS uses an index structure to locate a key or key range.

- **Index Seek** is commonly SQL Server terminology: navigating to matching key ranges in an index.
- **Index Scan** in PostgreSQL/MySQL/Oracle can read part or all of an index structure depending on predicates.
- Index scans may still probe the table to retrieve non-indexed columns.

Seek is not inherently better than scan. A seek can still read huge row counts; scanning a small index can be sensible.

### 8.3. Bitmap Scan

PostgreSQL can use `Bitmap Index Scan` to collect row locations from one or more indexes, followed by `Bitmap Heap Scan` to read data pages in a way that lowers random access. This helps when queries match more rows than suit a single index scan, yet not enough for a full-table scan.

### 8.4. Index Only Scan / Covering Index

If an index holds all queried columns and the DBMS can verify row visibility appropriately, it can return data from the index without table lookups per row.

PostgreSQL `Index Only Scan` may still need heap fetches if the visibility map lacks all-visible confirmation. SQL Server covering indexes commonly use `INCLUDE` for extra columns. MySQL InnoDB secondary indexes contain the primary key, so queries can be covered if all needed columns reside in the index.

Index-only/covering plans reduce read I/O, yet enlarge indexes and raise write/update costs.

## 9. Filter, Index Condition, and Predicate

A plan may display:

- **Index Cond / Seek Predicate:** condition used to locate positions/ranges in the index.
- **Filter / Residual Predicate:** condition evaluated after rows are read into the node.
- **Recheck Cond:** condition re-evaluated after an approximate access step, such as certain bitmaps or specialized indexes.

Example:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
  AND total_amount > 1000000;
```

If an index covers only `customer_id`, the DBMS can use the index to find customer 101's orders, then filter status and amount afterward. A matching composite index can push more predicates into the lookup step. A predicate sitting in `Filter` does not mean it is ignored; inspect rows entering the node, rows discarded, and total cost.

## 10. Joins: How the DBMS Combines Two Row Sets

### 10.1. Nested Loop Join

Idea: read a row from the outer input, find matching rows in the inner input, and repeat for each outer row.

```text
Nested Loop
  -> Scan customers (estimated 10 rows)
  -> Index Scan orders by customer_id
       Index Cond: orders.customer_id = customers.customer_id
```

Fits when the outer input is small and the inner input has an effective index on the join key. If the outer input actually has 500,000 rows, repeated index lookups can be very expensive. Check actual rows and loops.

### 10.2. Hash Join

The DBMS builds a hash table from one side and probes it using the other side's join keys. Commonly fits large datasets and equality joins when sort order offers no clear advantage.

If the hash table exceeds memory budget, the engine may partition or spill to temporary disk. Plan/runtime statistics may report batches, memory, or disk usage.

### 10.3. Merge Join

Both inputs are sorted by the join key, and the DBMS steps through them in order to match rows. Effective when inputs are already ordered by indexes or a sort shared with another step. If two huge datasets must be sorted solely to merge, factor in the sort cost.

### 10.4. Quick comparison

| Algorithm | Typically fits | What to inspect |
|---|---|---|
| Nested Loop | One small side, efficient inner index lookup on the other. | Loop count and outer actual rows. |
| Hash Join | Two relatively large sets, equality join. | Hash size, memory, spills/batches. |
| Merge Join | Both inputs suitably pre-ordered. | Sort cost and index ordering. |

No join algorithm is universally best for every query. The optimizer chooses via estimates; when estimates err, the algorithm may mismatch actual data sizes.

## 11. Sort, Aggregate, and Limit

### 11.1. Sort

The `Sort` node orders rows for `ORDER BY` or to feed joins/aggregates. Sorts may run in memory, spill temporary runs to disk if exceeding memory budgets, disappear if an index supplies compatible order, or use a top-N strategy.

A `Sort` is not always a problem. Sorting 20 rows is cheap; sorting millions of rows warrants investigation.

### 11.2. Aggregate

Common forms include Hash Aggregate, Sort/Group Aggregate, and Stream Aggregate (names vary by DBMS). Inspect estimated/actual group counts, memory, and spills. `GROUP BY` may produce few groups or millions of groups, strongly affecting plan choice.

### 11.3. Limit / Top-N

`LIMIT`, `FETCH FIRST`, or `TOP` caps returned rows. The optimizer may pick a plan returning early rows instead of materializing the full dataset.

Yet without an explicit `ORDER BY`, "first 20 rows" has no guaranteed order. If `ORDER BY` lacks a matching index, the DBMS may still have to read and sort many rows before returning 20.

## 12. Running Example: Customer Orders Query

### 12.1. Illustrative schema

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
```

Query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

### 12.2. Plan A: table scan and sort

```text
Limit / Top-N
  -> Sort (created_at DESC, order_id DESC)
       -> Table Scan orders
            Filter:
              customer_id = 101
              AND status = 'PAID'
```

Can be sensible if the table is tiny or the filter matches most rows. If the table has tens of millions of rows while customer 101 has only a few dozen orders, investigate why the optimizer skipped indexes.

### 12.3. Plan B: using a composite index

A potential index:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders (
    customer_id,
    status,
    created_at DESC,
    order_id DESC
);
```

The plan may shift to:

```text
Limit / Top-N
  -> Index Scan / Seek
       using idx_orders_customer_status_created
       Index condition:
         customer_id = 101
         AND status = 'PAID'
```

Because the first two columns are equality-filtered, rows in that index slice can already follow the desired date and ID order. The DBMS can avoid sorting when index order and plan support it.

This index is not automatically ideal for every query. It consumes storage and adds `INSERT`/`UPDATE`/`DELETE` overhead. If other queries mainly filter by status or date without `customer_id`, column order may not fit them.

### 12.4. Verify whether the index helps

Compare before/after on the same representative dataset:

- Actual rows and loops.
- Buffer hits/reads or logical reads.
- Wall-clock runtime.
- Did the `Sort` vanish?
- Are there excessive table lookups?
- Did write queries slow down noticeably?
- How much did index storage grow?

Do not merely see `Index Scan` and declare success. The plan must improve real workloads, not just change node names.

## 13. EXPLAIN Across Popular DBMSs

Syntax and detail levels vary. Consult documentation for your exact version.

### 13.1. PostgreSQL

Estimated plan:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Actual plan with buffer statistics:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` executes the query. `BUFFERS` adds block hit/read/dirtied/written stats. If the statement is `UPDATE`/`DELETE`, it actually executes modifications; never run in production without understanding impact.

PostgreSQL's standalone `ANALYZE orders` updates optimizer statistics. It is **different** from `EXPLAIN ANALYZE`, which executes the query and measures runtime metrics.

### 13.2. MySQL

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

`TREE` format can be requested in supported versions:

```sql
EXPLAIN FORMAT=TREE
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

MySQL 8.0.18 and newer include `EXPLAIN ANALYZE` for supported queries; it executes the statement and prints actual timing/rows/loops in tree form. Check version and statement type before running.

### 13.3. SQL Server

You can enable Display Estimated Execution Plan in tools like SQL Server Management Studio, or via T-SQL:

```sql
SET SHOWPLAN_XML ON;
GO

SELECT order_id, created_at, total_amount
FROM dbo.orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
GO

SET SHOWPLAN_XML OFF;
GO
```

`SHOWPLAN_XML ON` returns the estimated plan without executing statements in that batch. To capture actual plans, enable Include Actual Execution Plan in your tool or use appropriate stats options; actual plans execute the query.

```sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- Run the SELECT statement to measure.

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

These commands show logical reads and CPU/elapsed times in SQL Server's reporting format. Turn them off after measuring if the session remains in use.

### 13.4. SQLite

```sql
EXPLAIN QUERY PLAN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Output typically describes `SCAN`, `SEARCH`, used indexes, and temporary B-tree steps for sort/group/order. This is a high-level plan explanation, unlike stats-rich actual runtime plans in server DBMSs.

`EXPLAIN` shows lower-level VDBE bytecode, though beginners should start with `EXPLAIN QUERY PLAN`.

### 13.5. Oracle Database

Oracle supports `EXPLAIN PLAN FOR` and plan display via `DBMS_XPLAN`:

```sql
EXPLAIN PLAN FOR
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;

SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY);
```

This stores an estimated plan into the plan table. To inspect an executed cursor's plan and runtime statistics, use `DBMS_XPLAN.DISPLAY_CURSOR` with runtime stats collected appropriately, such as the `GATHER_PLAN_STATISTICS` hint or session statistics settings.

### 13.6. Quick-reference table

| DBMS | Estimated plan | Actual / runtime |
|---|---|---|
| PostgreSQL | `EXPLAIN` | `EXPLAIN ANALYZE`, optionally with `BUFFERS`. |
| MySQL | `EXPLAIN`, `EXPLAIN FORMAT=TREE` | `EXPLAIN ANALYZE` in supported versions; executes statement. |
| SQL Server | Estimated plan, `SET SHOWPLAN_XML ON` | Actual Execution Plan, `STATISTICS IO`/`TIME`. |
| SQLite | `EXPLAIN QUERY PLAN` | Separate profiling/runtime tools; EQP is not a full actual plan. |
| Oracle | `EXPLAIN PLAN FOR` + `DBMS_XPLAN.DISPLAY` | `DISPLAY_CURSOR` with gathered runtime statistics. |

## 14. How Do Data Statistics Affect Plans?

### 14.1. The optimizer needs data distribution knowledge

Optimizers use statistics such as table row/page counts, distinct value counts, value frequencies, histograms, `NULL` ratios, correlations, and index stats. For instance, `status` has three values yet 95% of orders are `PAID`. The optimizer needs to know this distribution to estimate that `PAID` returns many rows.

### 14.2. Stale or missing statistics hurt plans

If a table grows from 10,000 to 50 million rows while statistics remain un-updated, estimated rows will err. Plans selecting Nested Loops or scans may become unsuitable.

Most DBMSs update statistics automatically; DBAs still need to monitor after bulk loads, distribution shifts, or sudden regressions on critical queries.

### 14.3. ANALYZE has two easily confused naming uses

- PostgreSQL `ANALYZE table_name` gathers/updates statistics for the optimizer.
- PostgreSQL `EXPLAIN ANALYZE query` executes the query and collects runtime stats.
- MySQL has `ANALYZE TABLE` to update engine statistics.
- SQL Server manages auto statistics and dedicated update mechanisms.
- Oracle manages optimizer statistics via `DBMS_STATS`.
- SQLite has `ANALYZE` and stats tables such as `sqlite_stat` depending on version.

Never confuse updating statistics with executing a query to obtain an actual plan.

## 15. Why Are Indexes Not Used?

### 15.1. Small tables or predicates returning too many rows

If a table has only a few hundred rows, scanning the table can beat reading an index and probing pages. If a predicate returns 80% of rows, an index may offer no benefit.

### 15.2. Data types or transformations prevent index use

```sql
-- Regular index on created_at may be hard to use depending on DBMS/index type.
SELECT *
FROM orders
WHERE CAST(created_at AS DATE) = DATE '2026-12-15';
```

A date-range rewrite allows an index on the base column to be used:

```sql
SELECT *
FROM orders
WHERE created_at >= TIMESTAMP '2026-12-15 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-16 00:00:00';
```

Watch timezones if the column stores timezone-aware instants; day boundaries must match business timezone rules.

### 15.3. Leading wildcards in strings

```sql
WHERE customer_name LIKE '%An'
```

Standard B-tree indexes struggle with leading wildcards because there is no fixed prefix. Depending on DBMS, collation, and index type, full-text, trigram, reverse indexes, or another solution may be needed.

### 15.4. Composite indexes and column order

```sql
CREATE INDEX idx_orders_customer_status
ON orders(customer_id, status);
```

Composite indexes generally help predicates starting with `customer_id`, or both `customer_id` and `status`. A query filtering only `status` may fail to leverage this index effectively, depending on the DBMS and skip-scan capability.

The leftmost-prefix rule is an essential guide for B-tree composite indexes across many systems, though not an absolute guarantee across all optimizers and index types. Always read the real plan.

### 15.5. Functions, casts, and collations

Conditions comparing `LOWER(email)` against input may fail to use a plain B-tree index on `email`, depending on DBMS. Expression/function-based indexes or write-time normalization may be required. Never create expression indexes before clarifying business Unicode, case-sensitivity, and collation rules.

### 15.6. Parameter sensitivity and cached plans

One parameter value can be highly selective, while another returns millions of rows. If the DBMS reuses a compiled plan across values, that plan may not suit every value.

SQL Server is commonly associated with parameter sniffing; PostgreSQL has generic/custom plans for prepared statements in some cases; Oracle has bind peeking / adaptive cursor sharing. Identical SQL text does not guarantee identical selectivity or optimal plans.

Never rush to add query hints or disable plan caching. Measure across multiple representative parameter values first and verify the root cause.

## 16. Warning Signs Worth Investigating in Plans

| Sign | Questions to ask |
|---|---|
| `Seq`/`Table Scan` on a huge table | Does the query need most rows? Is there a matching index? Are stats accurate? |
| Estimated rows far off from actual rows | Stale stats, missing histograms, correlated columns, or unusual parameter? |
| Nested Loop with huge loops | Is outer input larger than predicted? Does inner lookup have an index? |
| Large Sort or spill | Can an index supply order? Are too many rows/columns fetched? |
| Hash Join with many batches/spills | Misestimation or dataset exceeds memory budget? |
| Many Key Lookups / heap fetches | Is covering/index-only access reasonable? Worth the larger index cost? |
| Filter discards almost all rows after scan | Can the condition move into the index or reduce rows earlier? |
| Very high logical reads | Reading too many pages? Are filters/joins/indexes aligned? |
| Fast in test yet slow in production | Do data, cache, parameters, concurrency, storage, or workload differ? |
| Plan changed after deployment | Did statistics, schema, indexes, version, parameters, or settings change? |

A warning sign is a starting point for investigation, not an automatic instruction to add an index.

## 17. Workflow for Reading and Optimizing Plans

### Step 1: define the query and goal

Record full SQL, representative parameters, expected output, returned row count, current runtime, execution frequency, target latency, and concurrency requirements.

### Step 2: measure baseline

Capture real runtime, execution counts, logical reads/buffers, and load. Never compare a warm-cache run against a cold-cache run without noting conditions.

### Step 3: get an estimated plan

Use a non-executing tool if you only want to inspect the projected plan. Check scans, joins, sorts, estimated rows, cost, and chosen indexes.

### Step 4: safely get an actual plan

For `SELECT`s safe to run on representative data, gather the actual plan. Read actual rows, loops, buffers/reads, timing, and spills. Never run `EXPLAIN ANALYZE` on write queries or side-effect procedures without isolating impact.

### Step 5: locate the high-impact node

Prioritize large estimation errors in early nodes, nodes processing many rows/looping heavily, high I/O, sort/hash spills, mismatched joins, and excessive table lookups.

### Step 6: form a single hypothesis

Example: "The query reads too many orders because the index has only `customer_id` while `status` filters late; a composite index could reduce input rows and provide sort order." Hypotheses must tie to nodes and numbers, not "adding an index makes it fast."

### Step 7: change one factor

Try rewriting predicates to use indexes, updating stale stats, adding a matching filter/join/order index, trimming returned columns, or fixing unnecessary casts. Never change multiple variables simultaneously.

### Step 8: re-measure and verify workload

Compare on identical data, parameters, cache states, and similar load. Verify both read gains and write costs, index size, and other queries touching the table.

### Step 9: document the decision

Record SQL, before/after plans, metrics, DBMS/version, parameters, test data, and rationale for keeping the change. Monitor post-deployment since plans can shift as data grows.

```mermaid
flowchart TD
    A["Identify slow query and goal"] --> B["Measure baseline"]
    B --> C["Get estimated plan"]
    C --> D["Safely get actual plan"]
    D --> E["Locate key nodes and discrepancies"]
    E --> F["Form one hypothesis"]
    F --> G["Change one factor"]
    G --> H["Re-measure under same conditions"]
    H --> I{"Improved without regressions?"}
    I -->|"Yes"| J["Document and deploy carefully"]
    I -->|"No"| K["Revert / test another hypothesis"]
    J --> L["Monitor production"]
```

## 18. Common Mistakes When Reading Execution Plans

| Flawed reasoning | Why it is wrong | Better understanding |
|---|---|---|
| "Index Scan is always faster than Seq Scan." | Index lookups can perform many random page reads and table probes. | Check row counts, buffers, selectivity, and timing. |
| "Cost means milliseconds." | Cost is an internal optimizer unit. | Use actual timings and I/O. |
| "Small estimated rows means a fast query." | A node can loop many times or incur expensive I/O. | Inspect loops, buffers, and parent nodes. |
| "Having a Sort means a bad plan." | Sorting few rows can be very cheap. | Check row counts, sort method, spills, and timing. |
| "EXPLAIN ANALYZE only views the plan." | It actually runs the query on DBMSs supporting it. | Assess impact before running, especially for DML. |
| "Adding indexes always improves reads for free." | Indexes consume storage and slow writes/maintenance. | Measure total workload. |
| "A plan good in dev will be good in prod." | Data, stats, parameters, cache, and concurrency differ. | Use representative data and workloads. |
| "Optimizer hints should be the first resort." | Hints can lock systems into bad plans as data shifts. | Fix stats/queries/indexes first; hint only with proof. |
| "Plan ignoring index means index is broken." | The optimizer may pick a scan because it is cheaper. | Check selectivity, small tables, and real costs. |

## 19. Checklist Before Adding or Changing an Index

1. Which query will improve? Are frequency and business impact large enough?
2. What are the filter, join, and `ORDER BY` conditions?
3. Does an existing index already cover the same prefix or ordering?
4. Does the actual plan read too many rows/pages?
5. Are estimated rows trustworthy?
6. Can the query be rewritten or statistics updated first?
7. Which columns belong in keys, and which belong only in `INCLUDE`/covering?
8. Does the new index duplicate an existing index?
9. How much will `INSERT`/`UPDATE`/`DELETE` overhead and storage grow?
10. Are there lock, maintenance, replication, or backup impacts?
11. Can the index be built online/concurrently, and which syntax does the DBMS support?
12. Were plans tested with both high- and low-selectivity parameters?

## 20. Scenario Exercises

**Scenario 1 — Small table.** A table has 80 rows. A query filters on an indexed column, yet the plan chooses `Table Scan`. Is this definitely a bug?

**Hint:** No. For tiny tables, scanning the table can be cheaper than traversing an index and probing rows. Check actual timing and buffers before concluding.

**Scenario 2 — Estimation discrepancy.** PostgreSQL predicts a filter returns 10 rows while actual returns 200,000. Why investigate the filter node and statistics before changing the join?

**Hint:** Early misestimation can cause the optimizer to pick a join algorithm based on wrong input sizes. Inspect statistics, skew, and column correlations.

**Scenario 3 — Nested Loop.** A plan has a `Nested Loop` whose inner `Index Scan` executes 500,000 loops. The inner node returns only 1 row per loop. Can it still be slow?

**Hint:** Yes. A tiny operation repeated half a million times adds up to huge total cost. Check outer row counts, loops, buffers, and whether Hash/Merge Join fits better.

**Scenario 4 — Sort.** A query returns 15 rows yet the plan has a `Sort`. Should you immediately add an index?

**Hint:** Not yet. Sorting 15 rows can be negligible. Check input row counts, sort method, and timing; an index might not justify its write overhead.

**Scenario 5 — Composite index.** An index `(customer_id, status, created_at)` exists. A query filters only `status`. Is the index guaranteed to be used effectively?

**Hint:** No. Leading column `customer_id` has no filter; usability depends on DBMS and optimizer. Read the plan rather than memorizing rigid rules.

**Scenario 6 — Function on column.** A query compares `LOWER(email)` against an input value, yet the index on `email` goes unused. What can be done?

**Hint:** Check collation/case-sensitivity rules and consider an expression/function-based index or write-time normalization, preserving Unicode/business rules.

**Scenario 7 — Actual plan on UPDATE.** An engineer runs `EXPLAIN ANALYZE UPDATE` in production just to inspect the plan. What can happen?

**Hint:** The `UPDATE` can actually modify data. Use estimated plans or isolated test environments; rollback does not undo side effects outside the DBMS.

**Scenario 8 — Cost.** Plan A has cost 100 and Plan B has cost 200. Can you conclude Plan A runs twice as fast?

**Hint:** No. Cost is not a time unit; it is an internal estimate for comparing plans within the optimizer's model.

**Scenario 9 — Index-only.** A PostgreSQL plan shows `Index Only Scan` yet reports heap fetches. Is this contradictory?

**Hint:** No. The visibility map may not confirm all-visible status yet, requiring the engine to check the heap for some rows.

**Scenario 10 — MySQL.** A learner sees `EXPLAIN ANALYZE` in docs, yet their MySQL version is older than 8.0.18. What should they do?

**Hint:** Check version support; use compatible `EXPLAIN`/`FORMAT` options and other profiling tools. Do not assume newer syntax exists across all versions.

**Scenario 11 — SQL Server parameter sniffing.** A query is fast for a customer with 10 orders yet slow for a customer with 2 million orders. Why can the exact same SQL suffer?

**Hint:** Differing parameter selectivity and plan caching/parameter sensitivity can make one cached plan unsuitable for all values. Measure across parameters and inspect actual plans.

**Scenario 12 — SQLite temporary B-tree.** `EXPLAIN QUERY PLAN` reports using a temporary B-tree for `ORDER BY`. Must an index be added?

**Hint:** Not necessarily. Check how many rows need sorting, query frequency, and index overhead. For small results, a temporary sort can be a good choice.

**Scenario 13 — Sort spill.** An actual plan shows a sort spilling temp data to disk. What should be inspected?

**Hint:** Row counts/row widths, memory grant or work memory, statistics, unnecessary columns, and whether an index can provide order. Do not blindly raise global memory settings.

**Scenario 14 — Plan after adding an index.** The main query gets faster, yet `INSERT`/`UPDATE` slows down and disk usage surges. Should the index be kept?

**Hint:** Evaluate overall workload, read/write ratio, business benefit, and index consolidation/replacement options. Never optimize one query while ignoring system-wide costs.

**Scenario 15 — Plan shifts post-deploy.** Without SQL changes, as data grows a query slows down sharply. Where should you start?

**Hint:** Capture the new actual plan, compare estimated/actual rows, statistics, parameters, buffers/I/O, and slow nodes. Never assume the DBMS broke simply because node names changed.

## Summary

**An execution plan shows which steps a DBMS intends to take—or actually took—to run a query.** When reading a plan tree, identify scans, filters, joins, sorts, aggregates, and limits; then compare estimated rows against actual rows, inspect loops, buffers/reads, and actual timings when available.

There are no simplistic rules that indexes always beat scans, Nested Loops are always bad, or cost equals runtime. A plan only has meaning in the context of a specific DBMS/version, dataset, parameters, and workload. `EXPLAIN ANALYZE` or actual execution plans can execute the statement, so assess impact before running them.

The safe workflow is **measure baseline, read the plan, locate costly nodes, form one hypothesis, change one factor, and re-measure**. Check both read gains and write overhead, index size, and related queries. That is the foundation for evidence-based optimization instead of guesswork.
