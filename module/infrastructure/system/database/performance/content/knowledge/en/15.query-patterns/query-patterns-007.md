# Temporary Tables and Intermediate Results: When They Reduce Repeated Work

A reporting query or business workflow may need the same dataset multiple times: filtering qualifying orders, computing totals by customer, finding customers needing review, and then reusing that group across multiple joins or calculation steps. If every step re-runs the same expensive query, the DBMS may re-read many pages, recompute expressions, re-join large tables, and repeat identical work.

Temporary tables and other forms of intermediate results allow storing part of a result for reuse. When designed properly, they can reduce repeated work, narrow data before joining, create clear measurement checkpoints, and allow adding tailored indexes or statistics. However, storing results also introduces costs for writing, reading, memory allocation, temporary I/O, and lifecycle management. A temporary table does not automatically make a query faster.

Within the **Query Patterns** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains when to reuse intermediate results, how to choose among CTEs, subqueries, materialization, and temporary tables, and how to measure real benefits. The module teaches database performance optimization based on load measurements, execution plans, statistics, and data access mechanisms. Therefore, deciding to store results must stem from workload characteristics, reuse count, data size, execution plans, and resource costs while preserving data consistency.

## 1. Where Does Repeated Work Appear?

A data pipeline often has multiple steps:

1. Filter orders by tenant, status, and time.
2. Compute total order amounts.
3. Classify customers by total spend.
4. Find customers with orders requiring review.
5. Generate detailed reports and summary reports from the same customer set.

If every step rewrites the initial filter predicates, the database may scan and filter the same table multiple times. If the subquery contains multiple joins or expensive calculations, the cost of repeating it can exceed the cost of storing a computed result.

Common forms of repeated work include:

- The same filter used across multiple queries or multiple branches of one query.
- The same large join executed repeatedly to derive different metrics.
- A complex aggregation computed multiple times over the same data range.
- A set of qualifying keys used for updates, reconciliation, and reporting.
- A CPU-expensive normalization or scoring expression evaluated in multiple steps.
- An intermediate dataset that must be inspected, paginated, or processed in stages.

Before creating a temporary table, identify which work is genuinely repeated. If the optimizer already folds or reuses the computation, adding a temporary table may only add I/O. If two queries use the same syntax yet different parameters or snapshots, a stored result may no longer be valid for subsequent uses.

## 2. Forms of Intermediate Results

Not every intermediate result is an application-created temporary table. A DBMS has several ways to represent and manage intermediate data.

| Form | Lifecycle and general behavior | When appropriate |
|---|---|---|
| Derived table (subquery in FROM) | Result lives inside a larger query; optimizer may inline or materialize | Single use within one SQL statement |
| CTE | Names a query expression; may be inlined or materialized depending on DBMS and syntax | Clarifying multi-step queries, reusing logic within one statement |
| Internal spool or worktable | Created by the optimizer in a plan to store or reuse data | When the plan needs to cache internal intermediate results |
| Temporary table | Temporary object queryable multiple times within a session or transaction per DBMS | When multiple statements need to reuse the same result set |
| Materialized view | Query result stored more durably and refreshed via its own mechanism | Aggregated results reused repeatedly across many sessions or requests |
| Staging table | Table storing intermediate data by batch or workflow | ETL pipelines, data ingestion, and multi-stage processing |

These forms have different semantics. Do not treat a CTE as a temporary table or assume every CTE is evaluated strictly once. Some DBMSs inline CTEs into the outer query; some support explicit materialization directives; some create spools when beneficial. Check the execution plan and documentation of your DBMS.

## 3. When Is an Intermediate Result Worth Storing?

Storing results is likely useful when recomputation cost exceeds the cost of creating, writing, reading, and maintaining the stored result.

Situations worth considering include:

- An expensive dataset is used across multiple statements.
- Multiple processing branches require the same filtering or joins.
- The intermediate result is substantially smaller than the source data.
- Calculations involve CPU-intensive expressions, functions, or aggregations.
- Stage boundaries are needed to observe row counts and timings independently.
- Indexes are needed on the intermediate result set to support multiple subsequent joins.
- A fixed set of keys must be locked down across multiple steps in one workflow.

Conversely, storing results may be unsuitable when:

- The result set is huge and used only once.
- The source query is already cheap and well-cached.
- Results must be recomputed with different parameters on each use.
- A temporary table prevents the optimizer from pushing predicates down or combining operators.
- Writing/reading temporary data costs more than recomputing.
- Many concurrent sessions creating large temporary tables strain temporary storage.

A practical rule of thumb is reuse count. If the same result is used by three or four statements in a batch, computing it once may be worth testing. Yet usage count alone is not decisive; result size and cost per recomputation matter equally.

## 4. Estimating Cost: Recompute or Materialize?

You can model it simply:

~~~text
Recomputation cost:
  use_count × single_computation_cost

Store and reuse cost:
  result_creation_cost
  + result_write_cost
  + reread_count × read_cost
  + index_or_stats_cost (if any)
  + lifecycle_management_cost
~~~

This is a mental model, not an exact DBMS cost formula. Costs can overlap with caching, parallelism, or asynchronous I/O. Still, it frames the right questions: is the result expensive enough to avoid recomputing, small enough to store, and reused often enough?

For example, a query filtering 50 million rows and aggregating down to 20,000 customers produces a result much smaller than the source. If that result is used in four reports, storing the aggregated result can dramatically reduce work. Conversely, if a query returns only 100 rows from an efficient index and is used once, creating a temporary table may be more expensive.

Measure creation and re-read phases separately. Never measure only the final SELECT while ignoring temporary table creation, indexing, statistics gathering, and cleanup costs.

## 5. CTEs and Subqueries: When Is a Temporary Table Unnecessary?

CTEs (Common Table Expressions) and derived tables divide a query into named or clearly scoped parts. They are usually the first choice when results are needed only within one SQL statement.

Example:

~~~sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, total
    FROM orders
    WHERE status = 'COMPLETED'
      AND created_at >= :start_time
      AND created_at < :end_time
),
customer_totals AS (
    SELECT customer_id, SUM(total) AS amount_total
    FROM eligible_orders
    GROUP BY customer_id
)
SELECT customer_id, amount_total
FROM customer_totals
WHERE amount_total >= :minimum_amount;
~~~

The CTE clarifies two steps: selecting qualifying orders and aggregating by customer. The DBMS can transform them into a continuous pipeline, pushing predicates down and combining operators to avoid writing intermediate data to disk.

A CTE referenced multiple times does not necessarily behave identically across all DBMSs. Depending on version and syntax, the optimizer may inline, recompute, materialize, or build an internal structure for reuse. Therefore, never infer that naming a CTE guarantees single evaluation.

### 5.1. When Should a Query Stay Unified?

A unified query is usually advantageous when:

- Intermediate results are used only once.
- The optimizer can push filters down to source tables.
- Unneeded columns can be pruned before reading.
- Joins and aggregations can be reordered profitably.
- Results do not need to be shared across multiple statements.

A unified query lets the optimizer see the full expression and choose a global plan. Splitting a query into temporary tables can forfeit cross-stage optimization opportunities.

### 5.2. Materialization Can Help Even Within a Single SQL Statement

Some DBMSs support specifying or controlling CTE materialization. Materialization can avoid recomputing an expression referenced multiple times, yet introduces write/read overhead and may block predicate pushdown.

For instance, **MATERIALIZED** or **NOT MATERIALIZED** syntax exists in certain DBMSs and versions, though it is not universal SQL syntax. Check version-specific documentation and compare plans before using.

## 6. Temporary Tables: Reusing Results Across Multiple Statements

Temporary tables fit when a result set is used across multiple SQL statements or processing steps within the same session. The application can create the table, populate data, create indexes, gather statistics, and query that table repeatedly.

Conceptual example:

~~~sql
CREATE TEMPORARY TABLE selected_orders AS
SELECT order_id, customer_id, total, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'COMPLETED'
  AND created_at >= :start_time
  AND created_at < :end_time;
~~~

Next, the same selected_orders set can be used to compute customer totals:

~~~sql
SELECT customer_id, SUM(total) AS completed_total
FROM selected_orders
GROUP BY customer_id;
~~~

And reused to retrieve the detailed list:

~~~sql
SELECT order_id, customer_id, total
FROM selected_orders
ORDER BY created_at DESC;
~~~

If the source query is expensive and both steps need the exact same set of orders, a temporary table can avoid filtering orders repeatedly. However, if selected_orders holds millions of records and is used once per simple step, temporary table write and read costs can be substantial.

CREATE TEMPORARY TABLE syntax, lifetime scope, index support, and logging mechanisms differ across PostgreSQL, MySQL, SQL Server, and other DBMSs. The example above is conceptual; adapt syntax to your platform.

## 7. Shrinking Size Before Storing

A common mistake is saving all rows and columns from source tables and filtering or aggregating only in a later step. That bloats the temporary table, increasing I/O and memory pressure.

Before materializing:

- Apply valid filter predicates as early as possible.
- Select only columns needed by subsequent steps.
- Aggregate to the target grain if row-level details are unnecessary.
- Drop unneeded large payloads, JSON blobs, or long text columns.
- Normalize data types to avoid repeated conversions.
- Determine whether unique keys must be preserved for subsequent joins.

For example, if later steps need only customer_id and total spend, do not store every order column:

~~~sql
CREATE TEMPORARY TABLE customer_totals AS
SELECT customer_id, SUM(total) AS amount_total
FROM orders
WHERE status = 'COMPLETED'
  AND created_at >= :start_time
  AND created_at < :end_time
GROUP BY customer_id;
~~~

This result has one row per customer_id when grouped by that key. It is much smaller than storing individual orders and can be reused across multiple checks or summary reports.

Do not pre-aggregate if later steps require individual order details or filters that alter the grain. Clarify what each row represents before storing.

## 8. Indexes on Temporary Tables

A temporary table may need an index if multiple downstream steps search or join on a key. For example, selected_orders used to join with order_items on order_id:

~~~sql
CREATE INDEX idx_selected_orders_order_id
ON selected_orders (order_id);
~~~

An index can be worthwhile when:

- The temporary table is sufficiently large.
- Multiple statements search by the same key.
- Joins execute repeatedly.
- Filter predicates are selective.
- Index creation cost is smaller than cumulative savings across subsequent reads.

An index may not be worth building when the temporary table is tiny, read sequentially only once, or index creation costs nearly as much as a full table scan. If a table is loaded once and scanned once, a sequential scan can be better.

Do not index every column. Choose based on downstream query patterns, key order, and actual row counts. If the temporary table is modified after index creation, index maintenance cost must also be counted in total cost.

## 9. Statistics on Intermediate Results

The optimizer needs row counts and data distribution for a temporary table to pick join and access plans. In some DBMSs, statistics are collected or updated automatically; on other platforms, an explicit statistics command may be required.

If a temporary table is populated from skewed data, the optimizer may misestimate row counts when joining with a large table. This can lead to excessive nested loops, oversized hash tables, or poor join ordering.

PostgreSQL example:

~~~sql
ANALYZE selected_orders;
~~~

This gathers statistics for the temporary table in the current session. On other DBMSs, use the corresponding mechanism per documentation. Never assume ANALYZE syntax or auto-update behavior is identical across platforms.

Inspect plans after populating data. If estimated rows diverge sharply from actual rows, consider updating statistics or adjusting how the intermediate set is built. Do not run statistics collection after every tiny temporary table if its overhead exceeds the benefit.

## 10. Temporary Tables and Optimization Boundaries

A temporary table establishes a boundary between statements. This can help when locking down a result set, inspecting row counts, or supplying dedicated statistics to later stages. Yet it can also prevent the optimizer from optimizing globally across the whole query.

For example, a unified query can push predicates from the final step down to source tables. If the full result is written into a temporary table first, later steps cannot push predicates backward across that boundary. When only a small slice of the final result is needed, materializing the whole set creates wasted work.

Temporary tables can help when:

- Source computation is very expensive and reused multiple times.
- Results shrink dramatically in size.
- Dedicated statistics or indexes are needed for subsequent stages.
- A pipeline must be split to inspect or recover step by step.
- Steps must operate on the exact same set of keys within an appropriate transaction scope.

Temporary tables can hurt when:

- A single query could be globally optimized by the optimizer.
- Downstream predicates could filter early yet are blocked by materialization.
- The intermediate result is much larger than the portion actually needed.
- Temp write/read and index creation costs exceed recomputation cost.

Compare the plan of the unified query against the temporary-table workflow. Measure the entire workflow, not just the final statement.

## 11. Lifecycle and Scope of Temporary Tables

Temporary tables may live for the connection session, for a transaction, or per a DBMS-specific mechanism. Some platforms drop them automatically on session end; some allow configuring row deletion or retention on commit; some isolate names and namespaces per session.

Know clearly:

- How long does the table exist?
- Are rows cleared on COMMIT?
- Is the table visible from another session?
- Is the table reused across transactions within the same session?
- When a connection returns to a connection pool, does the temporary table persist?
- Is there a risk of table names or stale data being reused by a subsequent request?
- How does rollback affect the temporary object and its data?

In particular, applications using connection pools must watch session scope. Two repository calls might acquire two different physical connections. If a temporary table exists only in one session, creation and usage must run on the same connection. If the connection returns to the pool between steps, the next call may get a different session and not find the table; or the old session may be reused with leftover temporary data unexpectedly intact.

Manage connections, transactions, and cleanup explicitly. Never assume every statement in a request uses the same physical connection unless the framework guarantees it.

## 12. Transactions, Consistency, and Changing Data

A stored intermediate result reflects data at creation time, per the DBMS's snapshot and isolation level. If source tables change between creating the temporary table and reading it, later statements may observe a different data state than the one used to build the intermediate set.

For example, a job creates selected_orders at 10:00 and then updates orders and payments at 10:05. If a report reads the previously built temporary table, results may omit recent changes. That may be intended if business rules require a fixed snapshot; or it may be a bug if the report must reflect the latest data.

Determine:

- Do all steps require the exact same logical snapshot?
- What is the transaction isolation level?
- Does the temporary table hold keys only or precomputed values as well?
- If source tables change, must the result be rebuilt?
- How much staleness or lag is acceptable?
- Does the workflow require locking or concurrency control?

A temporary table does not automatically guarantee cross-statement consistency. Choose transaction boundaries and isolation levels per business requirements, while measuring the impact of holding long transactions.

## 13. Temporary Tables Can Increase I/O and Temp Storage Pressure

Temporary data may reside in memory or be written to temporary storage when thresholds are exceeded. The DBMS also uses temp storage for sorts, hashes, spools, and internal operations. Many concurrent queries creating large temporary tables can spike I/O and contend for resources.

Signals to monitor:

- Time spent creating and loading temporary tables.
- Row count and size of temporary data.
- Pages read/written to temporary storage.
- Sort or hash spills.
- CPU and memory consumed by intermediate operations.
- Free space exhaustion in temporary storage.
- Concurrent sessions creating or using temporary tables.
- I/O wait times and impact on other queries.

A small temporary table can eliminate repeated scans of source tables. A large temporary table can double total work because the DBMS must read the source, write the temp result, and read it back. If data is reused many times, that cost can pay off; if used once, it likely will not.

Do not monitor only statement CPU time. Track temp I/O, memory grants, spills, and concurrent load as well.

## 14. Alternatives to Temporary Tables

Before creating a temporary table, check whether a simpler alternative fits:

| Option | Advantages | Limitations to weigh |
|---|---|---|
| CTE | Clear query structure, minimal lifecycle management | Not guaranteed to materialize or evaluate only once |
| Derived table | Compact within one SQL statement | Hard to reuse across multiple statements |
| DBMS-specific materialized CTE/subquery | Can cache results within a single plan | Impacts predicate pushdown and temporary overhead |
| Temporary table | Reusable across multiple statements, supports custom indexes | Requires session management, cleanup, I/O, and statistics |
| Materialized view | Long-lived reuse across many sessions | Requires refresh and freshness management |
| Staging table | Fits multi-stage batch/ETL workflows | Requires data management, batch locking, and cleanup |
| Application-level cache | Can avoid repeated queries across requests | Requires invalidation, consistency, and memory bounds |

If results are reused across many requests or sessions, a materialized view or application cache may fit better than a temporary table. If data is refreshed in batches with explicit state tracking, a staging table can be clearer. If used only inside one SQL statement, a CTE or derived table may suffice.

## 15. Example: Reusing an Order Set Across Multiple Reporting Steps

Suppose a batch job needs to produce three outputs from the same set of completed orders within a time window:

- Total spend per customer.
- List of high-value orders.
- Order counts by fulfillment status.

If all three statements filter orders and join customers under the same predicates, the system may repeat part of the work. A properly filtered and trimmed temporary table can enable reuse.

PostgreSQL syntax example:

~~~sql
CREATE TEMP TABLE selected_orders
ON COMMIT DROP
AS
SELECT
    order_id,
    customer_id,
    status,
    total,
    created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :start_time
  AND created_at < :end_time
  AND status IN ('COMPLETED', 'SHIPPED');
~~~

Create an index if downstream steps look up by customer_id or order_id and the result set is large enough:

~~~sql
CREATE INDEX idx_selected_orders_customer
ON selected_orders (customer_id);
~~~

Gather statistics when needed:

~~~sql
ANALYZE selected_orders;
~~~

Customer total spend step:

~~~sql
SELECT customer_id, SUM(total) AS total_amount
FROM selected_orders
GROUP BY customer_id;
~~~

High-value orders step:

~~~sql
SELECT order_id, customer_id, total
FROM selected_orders
WHERE total >= :high_value_threshold
ORDER BY total DESC;
~~~

Count by status step:

~~~sql
SELECT status, COUNT(*) AS order_count
FROM selected_orders
GROUP BY status;
~~~

With **ON COMMIT DROP**, the temporary table is dropped when the transaction commits in PostgreSQL. Ensure all four steps execute within the same transaction and same connection. If the framework auto-commits after creating the table, the table may vanish before later statements use it.

This pattern is worth testing when the source query is expensive enough and all three downstream steps need the same dataset. If selected_orders is huge, measure creation, indexing, analyze, and re-read costs. If only one report uses the dataset, a unified query may perform better.

## 16. Workflow for Evaluating Temporary Tables

An applicable workflow:

1. **Identify repeated work:** find query fingerprints or batch steps repeating identical filters, joins, and aggregations.
2. **Measure baseline:** record duration, reads, CPU, I/O, cardinalities, and percentiles for the full workflow.
3. **Define the reusable result:** specify grain, row count, columns to keep, and data point-in-time.
4. **Calculate size reduction:** compare source data volume against the expected intermediate result.
5. **Choose the mechanism:** CTE, materialization, temporary table, materialized view, or staging table.
6. **Build a lean result:** filter early, drop extra columns, and aggregate to the proper grain.
7. **Evaluate indexes and statistics:** create indexes or update statistics only if downstream plans need them.
8. **Manage lifecycle:** define session, connection, transaction, cleanup, and connection pool behavior.
9. **Check consistency:** define snapshot, isolation level, and data mutations between steps.
10. **Measure total cost:** include creation, writes, indexing, analyze, re-reads, and cleanup.
11. **Compare plans:** check estimated/actual rows, join orders, scans, spills, and I/O.
12. **Test under concurrent load:** verify temp storage, memory, and impact on other workloads.
13. **Verify results:** compare row counts, totals, and business keys against the original implementation.
14. **Document the decision:** record rationale, metrics, scope, and limitations of the approach.

Never decide based solely on the final statement. If a workflow runs three statements after building a temporary table, measure total time from table creation through completion of the final statement and cleanup.

## 17. Measuring and Reading Plans Before/After

When comparing, keep data, parameters, concurrency, and cache state as similar as possible. Track at least:

| Metric | Recomputing query | Temporary-table workflow |
|---|---|---|
| Total elapsed time | Includes every recomputation | Includes creation, population, reads, and cleanup |
| Logical/physical reads | Repeated reads of source tables | Source reads plus temporary data reads |
| CPU | Recomputing expressions and joins | Computed once, plus write/read overhead |
| Temp I/O | Internal spills if any | Temporary table writes/reads and spills |
| Memory | Hash/sort per plan | Buffers, indexes, and downstream operators |
| Intermediate row counts | Per statement | Temporary table size and consuming steps |
| Tail latency | p95/p99 per request or batch | p95/p99 across entire workflow |

Read EXPLAIN or equivalent for every statement. Verify whether the optimizer scans the temporary table sequentially or uses an index, whether estimated rows match actual rows, and whether sort/hash spills occur.

A temporary table can improve downstream plans because the optimizer has direct statistics on the filtered set. Yet if the result set varies widely across runs, statistics can become unrepresentative or re-gathering cost can be excessive. Evaluate across real usage cycles.

## 18. Common Mistakes

- **Creating a temporary table for every CTE.** CTEs can be inlined and optimized well within a single plan.
- **Assuming CTEs always execute strictly once.** Behavior depends on DBMS, version, and reference patterns.
- **Materializing entire source tables.** Saving too many rows and columns drives needless I/O.
- **Omitting creation and cleanup costs.** Measuring only the final statement makes results look artificially fast.
- **Indexing every temporary column.** Indexes carry creation and maintenance costs and only help if downstream steps use them.
- **Skipping statistics updates when needed.** The optimizer may misestimate intermediate set cardinalities.
- **Sharing temporary tables across connections.** A table may exist only in the session that created it.
- **Failing to control transactions and connection pools.** COMMIT or returning a connection can drop the table or leave stale state behind.
- **Ignoring data snapshots.** Temporary tables may reflect stale data while source tables have moved on.
- **Creating too many concurrent temporary tables.** Temp storage and I/O can become a new bottleneck.
- **Splitting queries prematurely.** Materialization boundaries can block the optimizer from pushing predicates down to sources.
- **Measuring once or with one parameter.** Caching, data skew, and concurrency alter outcomes.

## 19. Checklist for Deciding Whether to Store Intermediate Results

- [ ] Identified the exact computation or dataset being executed repeatedly.
- [ ] Measured recomputation cost and result reuse count.
- [ ] Defined grain, row count, and required columns.
- [ ] Evaluated size reduction relative to source data.
- [ ] Compared CTEs, derived tables, and materialization before creating a temporary table.
- [ ] Accounted for creation, write, read, index, statistics, and cleanup costs.
- [ ] Checked predicate pushdown and global optimization opportunities.
- [ ] Defined session, connection, transaction, and connection pool scopes.
- [ ] Checked snapshots and isolation levels across steps.
- [ ] Created indexes and updated statistics only when downstream plans need them.
- [ ] Measured temp I/O, spills, CPU, memory, and concurrent load.
- [ ] Compared the entire workflow before and after.
- [ ] Verified results and aggregations remain unchanged.
- [ ] Implemented cleanup and mid-flight error handling.

## 20. Key Principles to Remember

Temporary tables and intermediate results are valuable when they eliminate enough repeated work to outweigh creation, writing, reading, indexing, and lifecycle management costs. Identify the exact dataset being reused, shrink it before storing, and preserve the right grain so later steps never alter semantics.

Start by checking whether a CTE or unified query suffices. Materialize only when justified by measurable reasons—such as reuse across multiple statements, needing dedicated statistics, or locking down a set of keys. Manage sessions, connections, transactions, and snapshots carefully; measure the entire workflow under representative load and compare CPU, I/O, temp storage, latency, and correctness.
