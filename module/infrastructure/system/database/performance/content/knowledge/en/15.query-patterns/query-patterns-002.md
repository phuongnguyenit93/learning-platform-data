# CTEs, Derived Tables, and Materialization Across DBMSs

When a query requires multiple processing steps, developers often split it into named parts using `WITH` or place a subquery in the `FROM` clause. This style makes SQL easier to read, easier to inspect, and clearly expresses each data transformation step. However, a named query block does not necessarily become a temporary table stored separately in memory or on disk.

A **CTE** (*Common Table Expression*) and a **derived table** are primarily ways to organize query expressions. The optimizer may expand them into the outer query (*inline/merge/fold*), push filter conditions inside, or materialize the intermediate result (*materialization*) depending on the DBMS, version, query structure, and estimated cost. That choice affects computation counts, index usability, intermediate data volume, memory, and I/O.

In the **DATABASE_PERFORMANCE** module, SQL structure must be distinguished from physical plans. This lesson covers how to use CTEs and derived tables, the meaning of inlining and materialization, performance trade-offs, verification via execution plans, and common differences across PostgreSQL, SQL Server, MySQL, and Oracle Database.

## 1. What Are CTEs and Derived Tables?

### CTE: Naming a Query Expression

A CTE is declared using `WITH` at the start of a statement. The main query can reference the CTE name as a data source:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE payment_status = 'PAID'
)
SELECT customer_id, SUM(total_amount) AS paid_total
FROM paid_orders
GROUP BY customer_id;
```

`paid_orders` is the name of a query expression scoped to the statement. The CTE helps separate filtering paid orders from aggregating by customer. Declaring a CTE does not itself guarantee that the DBMS must create a physical table containing the entire `paid_orders` result.

A statement can declare multiple CTEs, where a later CTE references an earlier one:

```sql
WITH recent_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE created_at >= ?
), customer_totals AS (
    SELECT customer_id, COUNT(*) AS order_count,
           SUM(total_amount) AS total_amount
    FROM recent_orders
    GROUP BY customer_id
)
SELECT c.customer_id, c.full_name, t.order_count, t.total_amount
FROM customer AS c
JOIN customer_totals AS t
  ON t.customer_id = c.customer_id;
```

The second CTE uses the logical result of the first CTE. The optimizer may merge these parts into one large plan, or create an intermediate step depending on DBMS rules.

### Derived Table: A Subquery in FROM

A derived table is an aliased subquery in the `FROM` clause:

```sql
SELECT x.customer_id, x.total_amount
FROM (
    SELECT customer_id, SUM(total_amount) AS total_amount
    FROM orders
    WHERE payment_status = 'PAID'
    GROUP BY customer_id
) AS x
WHERE x.total_amount >= ?;
```

Subquery `x` produces a logical data source for the outer query. Just like a CTE, a derived table is not implicitly required to be written to a temporary table. The DBMS can fold it into the outer query or materialize it if the chosen plan needs to store the intermediate result.

### Organizational Comparison

| Characteristic | CTE | Derived table |
|---|---|---|
| Syntax | Named declaration in `WITH` | Subquery in `FROM` |
| Scope | Usually within a single statement | At the declaration site within the statement |
| Readability | Useful when there are multiple steps or repeated name references | Compact for a single local step |
| Recursion | Many DBMSs support recursive CTEs | No direct recursive equivalent in the same structure |
| Materialization | Depends on DBMS, reference count, and query structure | Depends on DBMS and merge/flatten capability |

Do not choose a CTE merely assuming it is always faster than a derived table, or choose a derived table assuming it is always embedded into the query. Both forms can be optimized into similar plans when semantics are equivalent.

## 2. Inlining and Materialization

### Inlining: Merging the Expression into the Main Query

When inlining, the optimizer treats the named query block as part of the larger query. It can push conditions from the outer query inside, eliminate unused columns, reorder joins, and leverage indexes on base tables.

Example:

```sql
WITH customer_orders AS (
    SELECT customer_id, order_id, created_at, total_amount
    FROM orders
)
SELECT order_id, total_amount
FROM customer_orders
WHERE customer_id = ?
  AND created_at >= ?;
```

If the CTE is inlined, the optimizer can apply both predicates directly to `orders`, then use a suitable composite index such as `(customer_id, created_at)`. It does not need to build a `customer_orders` set containing all orders beforehand.

### Materialization: Creating an Intermediate Result

When materializing, the DBMS computes part of the query and stores the temporary result for subsequent steps to read again. The result may reside in memory or be written to temporary storage if limits are exceeded or depending on DBMS implementation.

Materialization can be useful when an expensive computation is used multiple times. Instead of recomputing the same dataset for every reference, the DBMS can compute it once and reuse it. Some DBMSs can even build a temporary index on the materialized result to speed up subsequent lookups.

In return, the DBMS must create, write, and read the intermediate set. If the result set is large, memory, temp I/O, sorting, or spill overhead can be high. Materialization can also prevent outer predicates from being pushed deep into the source query, causing more rows to be computed than necessary.

### Trade-off Comparison Table

| Aspect | Inline/merge | Materialization |
|---|---|---|
| Filter conditions | Often has opportunities to push down to source | May have to filter after building intermediate result |
| Result reuse | May recompute across multiple reference branches | Can compute once and re-read |
| Global optimization | Optimizer has more freedom to coordinate joins and indexes | Intermediate boundary may limit certain transformations |
| Memory and temp I/O | Usually less need to store the entire result separately | Has cost to store/read result, may spill |
| CPU cost | May repeat computation if multiple branches | Can save repeated computation but must build intermediate set |
| Suitability | Selective queries needing pushdown or small data sources | Expensive expressions that are reused with reasonable result size |

Neither option is best in all situations. You must evaluate input scale, reference count, filter selectivity, computation cost, and reusability.

## 3. Predicate Pushdown and Optimization Boundaries

Predicate pushdown is moving filter conditions as close to the data source as possible. If the outer query only needs data for one customer, pushing `customer_id = ?` down into the query reading `orders` can reduce the rows that must be read, joined, and aggregated.

Consider this example:

```sql
WITH order_data AS MATERIALIZED (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
)
SELECT order_id, total_amount
FROM order_data
WHERE customer_id = ?;
```

In a DBMS supporting this syntax, `MATERIALIZED` requests building the intermediate result per system semantics. If the `orders` table has hundreds of millions of rows while only one customer needs to be looked up, building all of `order_data` first and filtering afterward can be very expensive.

When inlining is permitted, the optimizer can transform the query into:

```sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = ?;
```

Then an index on `customer_id` or `(customer_id, created_at)` can be used directly. The first example uses the `MATERIALIZED` keyword in PostgreSQL syntax; not all DBMSs support this syntax.

### Not Every Condition Can Be Pushed Down

Some operations change semantics if conditions are pushed across boundaries, such as `LIMIT`, `OFFSET`, `DISTINCT`, `GROUP BY`, window functions, or aggregates. The DBMS only pushes conditions down when the transformation is proven equivalent.

For instance, limiting to 10 rows before filtering differs from filtering first and then taking 10 rows. Similarly, pushing a predicate across an aggregate may require transforming it into `HAVING` or altering the result. Therefore, having a CTE or derived table does not guarantee every predicate will be pushed down.

## 4. When Can Materialization Be Beneficial?

Materialization is worth considering when the cost of creating the intermediate result is offset by reuse or simplifying subsequent steps.

### An Expensive Computation Used Multiple Times

Suppose you need to aggregate revenue by customer once, then use that aggregated set to generate two report groups:

```sql
WITH customer_totals AS (
    SELECT customer_id, SUM(total_amount) AS total_spend
    FROM orders
    WHERE payment_status = 'PAID'
    GROUP BY customer_id
)
SELECT c.customer_id, c.full_name, t.total_spend
FROM customer AS c
JOIN customer_totals AS t
  ON t.customer_id = c.customer_id
WHERE t.total_spend >= ?;
```

In this example the CTE is referenced only once. If the same aggregated result is used across multiple branches, materialization can reduce recomputation, though behavior still depends on the DBMS mechanism. For a CTE referenced multiple times, some DBMSs materialize by default; others may expand the definition at each reference site.

### Intermediate Set Significantly Smaller Than Input

If filtering or aggregation yields a small set, storing that set can be cheaper than repeating a large join. For example, aggregating millions of transactions down to a few thousand accounts and reusing the result can be a sound choice.

### Needing an Intentional Computation Boundary

Materialization can help control evaluating an expensive expression or avoid repeating a complex transformation. However, that boundary must be verified in the actual plan; it should not be used as a blanket cure for every slow query.

## 5. When Is Inlining Usually Beneficial?

Inlining is usually preferable when the outer query only needs a small portion of data from the CTE or derived table.

- The outer filter has high selectivity and can leverage indexes on the base table.
- The CTE is referenced once and contains only simple projections/filters.
- The best join order needs to be chosen across the entire query.
- Materialization would create a large set while downstream branches only use a few rows or columns.
- Outer conditions can eliminate most data before expensive aggregations or joins execute.

Inlining can also cause expressions to be evaluated multiple times if multiple branches reference them or if the optimizer does not share results. Therefore, balance pushdown capability against repeated computation cost.

## 6. CTEs Referenced Multiple Times

Reference count is an important factor, though DBMSs handle it differently. Consider a CTE used twice:

```sql
WITH recent_orders AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE created_at >= ?
)
SELECT 'HIGH_VALUE' AS group_name, COUNT(*) AS total
FROM recent_orders
WHERE total_amount >= 1000

UNION ALL

SELECT 'LOW_VALUE' AS group_name, COUNT(*) AS total
FROM recent_orders
WHERE total_amount < 1000;
```

There are two general possibilities:

1. Compute `recent_orders` once, store the result, and apply the two predicates to the two branches.
2. Inline the CTE into each branch, allowing each branch to push its own condition down to the source, but potentially reading and filtering `orders` multiple times.

If the time condition selects a huge set while each branch only needs a small subset, inlining can reduce data read per branch. If building `recent_orders` is expensive and both branches need most of the result, materialization can save computation. Indexes and the specific plan determine which option is better.

If you need guaranteed reuse of a result across multiple separate statements, a CTE is not the right storage mechanism. Consider a temporary table or staging table with an explicitly managed lifecycle and indexes.

## 7. Differences by DBMS

### PostgreSQL

PostgreSQL supports `MATERIALIZED` and `NOT MATERIALIZED` for non-recursive CTEs without side effects that meet the system's inlining conditions. Since PostgreSQL 12, ordinary CTEs referenced once can usually be inlined; CTEs referenced multiple times are typically materialized by default. CTEs with properties preventing inlining, such as containing volatile functions or certain special constructs, may behave differently.

Example requesting inlining:

```sql
WITH customer_orders AS NOT MATERIALIZED (
    SELECT customer_id, order_id, created_at
    FROM orders
)
SELECT order_id
FROM customer_orders
WHERE customer_id = $1;
```

Example requesting materialization:

```sql
WITH recent_orders AS MATERIALIZED (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    WHERE created_at >= $1
    GROUP BY customer_id
)
SELECT customer_id, order_count
FROM recent_orders
WHERE order_count >= 10;
```

`MATERIALIZED` and `NOT MATERIALIZED` are directives controlling CTE handling in PostgreSQL, not universal SQL syntax across all platforms. `NOT MATERIALIZED` can cause the query block to be recomputed at multiple reference sites; only use it when the benefit of pushdown or per-branch optimization outweighs that cost. In PostgreSQL versions prior to 12, ordinary CTEs typically acted as optimization fences and were not inlined by default as in newer versions.

Inspect using `EXPLAIN (ANALYZE, BUFFERS)`. The plan may show `CTE Scan`, `CTE`, `Materialize`, `Index Scan`, or other operators. Distinguish the `Materialize` operator name in the plan from the CTE control keyword; both relate to storing results but are not always the exact same mechanism.

### SQL Server

In SQL Server, a CTE is primarily a named query expression. CTEs are not implicitly stored as temporary tables and have no standard `MATERIALIZED`/`NOT MATERIALIZED` keywords like PostgreSQL.

```sql
WITH recent_orders AS (
    SELECT customer_id, order_id, created_at, total_amount
    FROM dbo.Orders
    WHERE created_at >= @StartDate
)
SELECT customer_id, COUNT(*) AS order_count
FROM recent_orders
GROUP BY customer_id;
```

The optimizer typically expands the CTE into the main query and applies transformations similar to subqueries or views. If a CTE is referenced multiple times, its definition may be re-executed across branches; however, the optimizer can also choose a spool or another physical structure if beneficial. Do not rely on an assumption that a CTE is evaluated strictly once.

In the actual execution plan, look for `Table Spool`, `Index Spool`, `Eager Spool`, `Lazy Spool`, execution counts, and row counts. A spool is a physical plan decision, not a contract created by CTE syntax. If you need to reuse results across multiple statements, you can use a `#temp` table, create indexes, and check temporary table statistics.

### MySQL

MySQL 8.0 supports CTEs and derived tables. The optimizer can **merge** the expression into the outer query or **materialize** the intermediate result. Merge rules apply to both derived tables and many CTEs; constructs such as aggregates, window functions, `DISTINCT`, `GROUP BY`, `HAVING`, `LIMIT`, `UNION`, or subqueries in the select list can prevent merging under version-specific conditions.

Example:

```sql
WITH recent_orders AS (
    SELECT customer_id, order_id, total_amount
    FROM orders
    WHERE created_at >= ?
)
SELECT order_id, total_amount
FROM recent_orders
WHERE customer_id = ?;
```

MySQL can merge the CTE to combine conditions with the source query. When a CTE is materialized and referenced multiple times, MySQL can build the temporary result once and reuse it; depending on the case, the optimizer may create an index on the materialized result to aid access. This mechanism can save recomputation, though the cost of building and storing the result remains.

MySQL supports optimizer hints such as `MERGE()` and `NO_MERGE()` in appropriate versions to influence merge/materialization choices. Hints should only be used after measurement, as they are version-dependent and can foreclose other optimization opportunities. Inspect via `EXPLAIN`, `EXPLAIN FORMAT=TREE`, or `EXPLAIN ANALYZE` depending on version; `SHOW WARNINGS` can provide additional details about ignored hints.

### Oracle Database

Oracle supports subquery factoring via the `WITH` clause. The optimizer can inline a query block, merge views, or use temporary-table transformation to materialize intermediate results. The decision is based on cost and query transformation conditions.

```sql
WITH recent_orders AS (
    SELECT customer_id, order_id, total_amount
    FROM orders
    WHERE created_at >= :start_date
)
SELECT customer_id, COUNT(*) AS order_count
FROM recent_orders
GROUP BY customer_id;
```

The plan may show `TEMP TABLE TRANSFORMATION`, `LOAD AS SELECT`, or access to an internal temporary object when the optimizer chooses materialization. If inlined, the query block may be merged into the outer query block.

In practice, `MATERIALIZE` and `INLINE` hints are used to try influencing subquery factoring behavior. However, you must verify support status and documentation for the exact version; do not treat these hints as a stable contract across all Oracle releases. Prefer letting the optimizer choose by cost, and intervene only when backed by evidence and a monitoring plan. Use `DBMS_XPLAN.DISPLAY_CURSOR` to inspect the actual execution plan, row counts, and buffer gets.

### Summary Table

| DBMS | Typical behavior | How to control/observe |
|---|---|---|
| PostgreSQL | Single-reference CTEs can inline; multi-reference CTEs typically materialize by default in newer versions | `MATERIALIZED`, `NOT MATERIALIZED`; `EXPLAIN (ANALYZE, BUFFERS)` |
| SQL Server | CTEs typically expand as query expressions; spools may appear chosen by optimizer | No standard syntax hint to materialize CTEs; actual plan and `#temp` tables |
| MySQL 8.0 | CTEs/derived tables can merge or materialize; materialized CTEs can be reused | Optimizer hints `MERGE`/`NO_MERGE`; `EXPLAIN` and `EXPLAIN ANALYZE` |
| Oracle Database | Query blocks can inline/merge or use temporary-table transformation | Inspect execution plan; version-specific hints if truly needed |

The descriptions above represent common behavior and do not replace documentation for the exact version, configuration, and query type in operation.

## 8. Recursive CTEs and Intermediate Storage

Recursive CTEs traverse hierarchical structures or variable-depth relationships, such as category trees, org charts, or parent-child relations. The structure typically has an *anchor member* and a *recursive member*:

```sql
WITH RECURSIVE category_tree AS (
    SELECT category_id, parent_id, category_name, 0 AS depth
    FROM category
    WHERE category_id = ?

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name,
           t.depth + 1
    FROM category AS c
    JOIN category_tree AS t
      ON c.parent_id = t.category_id
)
SELECT category_id, parent_id, category_name, depth
FROM category_tree;
```

This is the recursive CTE syntax supported by PostgreSQL and several other DBMSs; SQL Server and Oracle have syntax differences such as `WITH` without the `RECURSIVE` keyword or distinct constructs. Adjust per platform.

Recursion typically needs to store or manage row sets across iterations to produce the next iteration. Therefore, do not mechanically apply non-recursive CTE inlining reasoning to recursive CTEs. Pay attention to termination conditions, cycles, generated row counts, recursion limits, and working-set memory/I/O.

If data contains cycles, the query needs an appropriate cycle detection or prevention mechanism. `UNION` can eliminate duplicate rows but incurs comparison overhead and does not always resolve cycles properly by business key. `UNION ALL` typically avoids deduplication overhead but requires guaranteed termination conditions. Test with deep trees, wide fanout, dirty data, and cyclic cases.

## 9. A CTE Is Not a Temporary Table

A CTE has single-statement scope. It does not create a table object that the application can reference in the next statement. Even when the optimizer materializes a CTE, that temporary result is an execution detail managed by the DBMS and lacks an application-controlled temporary table lifecycle.

If you need to use the same result across multiple statements, create an explicit temporary table or staging table:

```sql
-- SQL Server example
SELECT customer_id, SUM(total_amount) AS total_spend
INTO #customer_totals
FROM dbo.Orders
WHERE payment_status = 'PAID'
GROUP BY customer_id;

CREATE INDEX IX_customer_totals_customer
ON #customer_totals (customer_id);

SELECT customer_id, total_spend
FROM #customer_totals
WHERE total_spend >= @MinimumSpend;
```

Temporary tables let you proactively create indexes, inspect row counts, and reuse across multiple statements within a connection or transaction scope per DBMS rules. In return, the application must manage creation/dropping, permissions, transactions, tempdb or temp tablespace capacity, and data synchronization.

### When to Choose a Temporary Table Over a CTE?

- The intermediate result is used across multiple separate statements.
- Custom indexes need to be created on the intermediate result.
- Statistics or intermediate row counts need to be checked before the next step.
- The query is overly complex and splitting into physical stages helps control resources.
- An intermediate data snapshot needs to be retained within a defined processing scope.

If you only need to name a query block within the same statement, a CTE or derived table is usually simpler. Do not create temporary tables for every CTE; writing/reading temporary data and lifecycle management also carry costs.

## 10. Reading Execution Plans to Identify Materialization

When investigating, look for signs of inlining, merging, spooling, or building temporary results. Operator names vary by DBMS, so focus on these questions:

1. Was the source query merged into the outer query block?
2. Were outer query filter conditions pushed down to the base table?
3. Is there an intermediate result creation step or spool?
4. How many times is the intermediate result read, and is it reused?
5. Is there a large discrepancy between estimated and actual rows at each step?
6. Are there large sorts, hashes, memory grants, or spills to temporary storage?
7. Are indexes on source tables used after query transformation?

### Metrics to Collect

| Group | Metric | Meaning |
|---|---|---|
| Intermediate scale | estimated rows, actual rows | How large the generated result set is and whether estimates are accurate |
| Processing count | loops, executions, rebinds/rewinds if present | Whether an expression is evaluated multiple times |
| Data reads | logical reads, physical reads, buffer hits | Cost of accessing base tables and temporary results |
| CPU | CPU time, reference operator cost | Cost of evaluating expressions, joins, sorts, and aggregates |
| Memory | memory grant, memory usage, hash/sort spill | Whether the intermediate set exceeds in-memory processing capacity |
| Latency | elapsed time, p95/p99 | Real impact on users and workload |
| Overall load | throughput, I/O, temp space, waits | System-wide impact under concurrent execution |

Estimated costs in a plan are the optimizer's model, not real-time measurements. Prefer actual plans and runtime metrics whenever possible, and avoid running heavy measurement queries directly on production without assessing impact.

## 11. Workflow for Optimizing CTEs and Derived Tables

1. **Define the goal:** does the query need readability, avoiding recomputation, pushing filters to the source, or splitting processing?
2. **Record the baseline:** save the SQL, representative parameters, row counts, duration, logical reads, CPU, and actual plan.
3. **Check reference count:** is the CTE used once or shared across multiple branches?
4. **Determine selectivity:** does the outer query need only a small fraction of the data or nearly the entire intermediate result?
5. **Check merge-blocking operations:** aggregates, `DISTINCT`, window functions, `LIMIT`, `UNION`, and special constructs.
6. **Read the plan:** identify inlining, materialization, spools, temp table transformations, or scans.
7. **Test one change:** rewrite the CTE/derived table, control materialization if supported by the DBMS, or move to a temporary table when justified.
8. **Re-measure under identical conditions:** keep data, parameters, cache state, concurrency, and measurement window constant.
9. **Evaluate related workloads:** ensure other queries, writes, and temp space do not degrade significantly.
10. **Monitor post-deployment:** check when data, statistics, versions, or parameter distributions change.

### Example Comparing Two Directions

Suppose the `orders` table has 100 million rows, and one customer has only a few hundred orders. The query needs recent orders for one customer:

```sql
WITH all_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
)
SELECT order_id, created_at, total_amount
FROM all_orders
WHERE customer_id = ?
  AND created_at >= ?;
```

If the CTE is materialized in full, the system may create a huge intermediate set before filtering. If inlined, the query can use the `(customer_id, created_at)` index to read a small range directly. For this example, inlining is usually the first direction worth testing.

Conversely, if an expensive calculation produces a set of a few thousand rows referenced multiple times, materialization can reduce repeated work. Compare computation counts, intermediate set size, read counts, and temporary storage cost before choosing.

## 12. Common Mistakes

1. **Assuming CTEs are always materialized:** many DBMSs inline or merge CTEs into the outer query.
2. **Assuming a CTE always runs strictly once:** SQL Server can expand definitions at multiple references; the physical plan decides recomputation or spooling.
3. **Forcing materialization on every query:** can create huge intermediate sets and block predicate pushdown.
4. **Always forcing inlining:** expensive expressions referenced multiple times may be recomputed, increasing CPU/I/O.
5. **Equating CTEs with temporary tables:** CTEs have statement scope; internal materialization does not create an application-managed table.
6. **Ignoring merge-blocking operations:** aggregates, windows, `DISTINCT`, `LIMIT`, or `UNION` can limit optimizer transformations.
7. **Looking only at single-run duration:** warm cache, background load, and varying parameters can skew results.
8. **Not checking intermediate row counts:** wrong estimated rows can cause the optimizer to pick poor join strategies, memory grants, or materialization.
9. **Treating hints as long-term guarantees:** hints can change meaning or become unsuitable after upgrades and data shifts.
10. **Not managing temp space:** spools, hashes, sorts, and temp tables can cause I/O or exhaust temporary storage.

## 13. Pre-Change Checklist

- [ ] Identified the query block that needs naming via a CTE or derived table.
- [ ] Verified whether the CTE/derived table is referenced once or multiple times.
- [ ] Checked inline/merge capability and constructs that block transformations.
- [ ] Evaluated predicate pushdown benefits versus recomputation cost.
- [ ] Measured scale, read counts, and cost of building the intermediate set.
- [ ] Read the actual execution plan to identify spools, materialization, or temporary-table transformations.
- [ ] Checked estimated rows, actual rows, loops, logical reads, CPU, and spills.
- [ ] Used syntax and mechanisms appropriate for the running DBMS version.
- [ ] Considered temporary tables if reuse across multiple statements or custom indexes are required.
- [ ] Re-measured under a representative workload and monitored impact on other queries.

CTEs and derived tables help organize SQL into understandable parts, yet they do not by themselves dictate whether intermediate data is stored or recomputed. Inlining can expand opportunities for pushdown and global optimization; materialization can save repeated computation when results are reused, at the expense of building and storing the intermediate set. PostgreSQL, SQL Server, MySQL, and Oracle have different rules, so verify the exact version and actual execution plan. Choose the formulation based on semantics, measure row counts and resources, and control materialization only when test results prove a benefit on your system's workload.
