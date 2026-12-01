# Correlated Subqueries and Repeated Executions

A correlated subquery references one or more columns from the outer query. This dependency ties the subquery's result to each row or parameter value from the outer query. In some plans, the DBMS executes the subquery branch multiple times; even a small operation per invocation can become a bottleneck when the outer row count is large. In other cases, the optimizer can transform the subquery into a join, semi-join, anti-join, aggregate, or use caching to avoid repeated computation.

In the **DATABASE_PERFORMANCE** module, performance tuning must be based on load measurements, execution plans, statistics, and data access mechanisms. The **Query Patterns** chapter helps learners identify correlated subqueries, understand repeated execution counts, and evaluate the cost incurred relative to the outer query's row count. This lesson focuses on reading execution plans, distinguishing subqueries that actually execute repeatedly from those optimized into other forms, choosing EXISTS, NOT EXISTS, JOIN, LATERAL, or window functions based on semantics, and verifying changes without altering results.

After this lesson, learners can:

- Distinguish correlated subqueries from uncorrelated subqueries.
- Explain scalar subqueries, EXISTS, NOT EXISTS, IN, and differences regarding NULL.
- Read loops, actual rows, actual executions, and SubPlan/Dependent Subquery indicators in an execution plan.
- Estimate total work when a subquery branch is invoked multiple times.
- Identify when the optimizer decorrelates, uses semi-join/anti-join, materializes, or caches results.
- Rewrite subqueries into JOIN, aggregate, LATERAL/APPLY, or window functions while preserving semantics.
- Choose indexes to support subqueries and evaluate impacts on memory, I/O, and concurrency.
- Measure before/after using a representative workload and verify result correctness.

## 1. What Is a Correlated Subquery?

### 1.1. Uncorrelated Subqueries

An uncorrelated subquery does not reference columns from the outer query. Logically, its result is independent of each outer row.

Example:

~~~sql
SELECT customer_id, customer_name
FROM customers
WHERE region_id = (
    SELECT region_id
    FROM regions
    WHERE region_code = 'NORTH'
);
~~~

The subquery finds the region_id of the NORTH region. This value does not depend on individual customers rows. The DBMS can execute the subquery part once, treating it as a single value or an intermediate result, and use it in the outer query. Actual execution depends on the optimizer and the plan.

An uncorrelated subquery can still be expensive if it scans a large table or returns a large amount of data. The difference is that it does not need to receive a new value from each outer query row.

### 1.2. Correlated Subqueries

A correlated subquery references a column from the outer query. Example:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PENDING'
);
~~~

The condition inside the subquery uses c.customer_id. This value comes from the current row of the outer query. Semantically, the query checks for each customer whether there is at least one PENDING order.

Conceptual model:

~~~text
Read a customers row
        |
        v
Get customer_id of that row
        |
        v
Check if orders has a PENDING order?
        |
        +---- Yes ---> Keep customer
        |
        +---- No ----> Discard customer
        |
        v
Read the next customers row
~~~

This is a logical explanation, not an assertion that the DBMS must execute strictly step by step sequentially. The optimizer can transform EXISTS into a semi-join or an equivalent set-processing plan.

### 1.3. Correlation Does Not Necessarily Mean Full Re-execution

A common misinterpretation is assuming that whenever there is a correlated subquery, the DBMS definitely runs the subquery once per outer row. That is not true in all cases.

The optimizer can:

- Transform the subquery into a JOIN or semi-join.
- Transform it into an aggregate and then join.
- Use a hash table or materialization to reuse results.
- Use Memoize or a parameter-based caching mechanism.
- Execute the subquery repeatedly when the plan keeps a parameterized scan form.
- Leverage an index so that each lookup only needs to read a small amount of data.

Therefore, you must read the actual execution plan. SQL syntax expresses semantics; the plan tells you which execution strategy the DBMS chose.

## 2. Common Forms of Correlated Subqueries

### 2.1. Scalar Subqueries

A scalar subquery returns a single value to be used in an expression. For example, fetching the most recent order creation date for each customer:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT MAX(o.created_at)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS latest_order_at
FROM customers AS c;
~~~

The subquery depends on the customer_id of the outer row. The MAX function produces one value per customer. With a large orders table, if customers has many rows, the DBMS may have to compute MAX many times or transform it into an aggregate by customer_id and then join.

Scalar subqueries have important rules:

- If the subquery returns one row and one column, that value is used.
- If there are no rows, the scalar result is usually NULL.
- If it returns more than one row in a context requiring a scalar, the DBMS usually raises an error.

Therefore, when replacing a scalar subquery with a JOIN, you must preserve the property of one value per outer row. If you JOIN directly with multiple orders, customer rows can be duplicated.

### 2.2. EXISTS

EXISTS only checks whether at least one matching row exists. The DBMS does not need to return all rows of the subquery to the application.

Example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PENDING'
);
~~~

The semantics are a semi-join: keep an outer row if at least one matching row exists. Once a matching row is found, the engine can stop searching for that outer row, depending on the plan and conditions.

EXISTS is suitable when the business question is "does it exist or not", rather than "how many rows" or "return all matching rows".

### 2.3. NOT EXISTS

NOT EXISTS checks that no rows satisfy the condition:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

The semantics are an anti-join: keep customers who have no orders. The optimizer can execute this via an anti-join or an equivalent plan.

NOT EXISTS is often the clearest way to express a non-existence check. Ensure the correlation condition is correct and an index supports it if the outer set is large.

### 2.4. IN and NOT IN

IN can be used with a subquery:

~~~sql
SELECT customer_id
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM orders
    WHERE status = 'PENDING'
);
~~~

With an appropriate set of values, IN has semantics close to a membership check, and the optimizer can transform it into a semi-join.

NOT IN requires attention to NULL. If the subset contains NULL, the comparison expression can evaluate to UNKNOWN instead of TRUE or FALSE. For example, if the subquery returns a NULL value and no value equals customer_id, the NOT IN condition does not necessarily return TRUE. In a WHERE clause, UNKNOWN is also filtered out.

Example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
~~~

If orders.customer_id can be NULL, the result may differ from expectations. An approach that is often easier to control is NOT EXISTS:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

The two forms are only equivalent under appropriate NULL conditions. Do not replace NOT IN with NOT EXISTS or vice versa without checking nullability and the intended semantics.

### 2.5. Subqueries in SELECT, WHERE, and FROM

Correlated subqueries can appear in multiple places:

- In SELECT to compute a value for each outer row.
- In WHERE to check an existence condition or comparison.
- In FROM via LATERAL or APPLY to use columns from preceding relations.
- In a CASE expression or other calculations.

Syntactic placement does not by itself determine performance. You must determine the outer row count, how many times the subquery is invoked, the reusability of results, and the volume of data returned.

## 3. Repeated Execution Counts and Total Cost

### 3.1. A Cheap Single Run Can Be Expensive When Repeated Often

Suppose a subquery performs an index lookup taking an average of 0.2 ms. If the outer query returns 10 rows, this cost may be negligible. If the outer query returns 500,000 rows, the same lookup may be invoked 500,000 times.

Simple estimation model:

\[
\text{Total work} \approx
\text{Number of executions} \times
\text{Average cost per execution}
\]

This is only a conceptual model. Actual time may not equal simple multiplication due to caching, parallelism, batching, I/O waits, concurrency, early termination, or parameter-based result caching.

However, the execution count is an important signal. An inner scan that reads only a few rows but has a very large loops count can still generate significant buffer access, CPU, and I/O.

### 3.2. Correlated Scalar Subquery Example

~~~sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c
WHERE c.region_id = 5;
~~~

Suppose the region_id filter returns 80,000 customers. If the subquery is executed separately for each customer, the orders branch may run 80,000 times. If each execution scans the orders table, the cost can be enormous.

If there is an index on orders(customer_id), each lookup can be faster. Still, 80,000 index lookups have a cost; the number of pages accessed, cache locality, and average orders per customer determine total work.

Another option is to compute the order count by customer_id once over the relevant dataset and then join:

~~~sql
SELECT
    c.customer_id,
    COALESCE(o.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
) AS o
    ON o.customer_id = c.customer_id
WHERE c.region_id = 5;
~~~

This approach can reduce loop counts, but it might have to aggregate a large portion of the orders table even though only one customer region is needed. Another way to write it is to filter qualifying customers first and then aggregate orders only for that set. The optimizer can transform queries in many ways; you must measure the actual plan.

### 3.3. Impact of Outer Row Count

The outer row count typically determines how many times a parameterized subquery is invoked if the plan retains a looping form. Look at the post-filter row count, not just the whole-table row count.

Example:

| Outer query rows | Average subquery rows | Approximate total inner rows |
|---:|---:|---:|
| 100 | 2 | 200 |
| 10,000 | 2 | 20,000 |
| 100,000 | 2 | 200,000 |
| 100,000 | 50 | 5,000,000 |

This illustrative table shows how the same subquery can change cost levels depending on outer set scale and fanout. When both invocation count and rows per invocation grow, total work increases rapidly.

### 3.4. Early Termination

Some subquery forms only need to find a single first row:

- EXISTS can stop as soon as a matching row is found.
- NOT EXISTS can stop as soon as evidence of existence is found, because at that point the "does not exist" condition is already false.
- A scalar subquery may need to read sufficient data if using MAX, COUNT, or another aggregate, unless an index and plan support fetching the result efficiently.
- A subquery with ORDER BY and LIMIT can stop after finding enough rows if the access path provides the appropriate order.

Therefore, not every subquery has to read its entire inner dataset on every invocation. Determine whether the operation can terminate early or must process all rows.

## 4. Reading Execution Plans to Find Repeatedly Executed Subqueries

### 4.1. Signals to Look For

When analyzing a plan, look for:

- SubPlan, InitPlan, or equivalent nodes.
- Dependent subquery in MySQL.
- Nested Loops, Apply, or parameterized scan.
- Actual rows and loops.
- Actual Number of Executions in SQL Server.
- Buffer/logical reads in the inner branch.
- Rows Removed by Filter and time per execution.
- Materialize, Memoize, or Hash nodes indicating reusability.

Node names vary by DBMS and version. What matters is determining whether a branch depends on parameters from the outer row and how many times it is executed.

### 4.2. PostgreSQL: SubPlan and InitPlan

PostgreSQL EXPLAIN may display a SubPlan for certain correlated subqueries. If the subplan is executed per outer row, EXPLAIN ANALYZE may show a high loops count.

Illustrative example:

~~~text
Seq Scan on customers c
  (actual time=0.020..850.000 rows=80000 loops=1)
  Filter: (SubPlan 1)
  SubPlan 1
    -> Index Scan using idx_orders_customer on orders o
         (actual time=0.003..0.006 rows=1 loops=80000)
         Index Cond: (customer_id = c.customer_id)
~~~

The SubPlan is invoked 80,000 times, returning one row on average. Each index scan is fast, but the total number of lookups is high. Check buffer statistics, total time, and the possibility of transforming into a semi-join or aggregate.

InitPlan is typically used for subqueries that do not depend on outer rows and can be executed once to produce a reusable value. However, do not rely solely on node names; inspect placement and loops information across the entire plan.

PostgreSQL can use Memoize for some nested-loop parameterized scans. Memoize caches results by parameter value so repeated calls with the same parameter can retrieve them from the cache. When a Memoize node is present, inspect cache hits, misses, evictions, and call counts to understand the actual benefit. Feature availability and output details depend on the version.

### 4.3. SQL Server: Actual Number of Executions and Apply

In a SQL Server actual execution plan, a correlated subquery may be represented via Nested Loops, Apply, a scalar operator, or a transformed plan form. The Actual Number of Executions property helps determine how many times a branch was run.

Also check:

- Actual Number of Rows and rows per call.
- Estimated Number of Rows.
- Logical Reads from SET STATISTICS IO.
- Actual plan warnings and memory grant.
- Repeated Key Lookups or Index Seeks.
- Whether there is a spool/materialization to reuse results.

A Table Spool or Index Spool can store intermediate results to reduce repeated work, though spools also consume memory or tempdb. Check rebind/rewind counts and the amount of data stored if provided by the plan.

### 4.4. MySQL: Dependent Subquery and Loops

MySQL EXPLAIN may mark some subqueries as DEPENDENT SUBQUERY or display iterators in EXPLAIN ANALYZE with actual rows and loops. This helps identify subqueries dependent on values from the outer query.

If the outer query returns many rows, the subquery may execute repeatedly. However, MySQL can also convert some IN/EXISTS subqueries into semijoins or apply materialization depending on query structure and version.

Check EXPLAIN FORMAT=TREE or EXPLAIN ANALYZE on supported versions, along with Performance Schema if overall statistics are needed. Do not conclude from the dependent label alone; examine loops and actual rows.

### 4.5. Do Not Sum the Times of All Nodes

In many execution plans, the time at a parent node includes the time of its child nodes. If you add up all node times, the result will be double-counted. PostgreSQL actual time when loops is large also follows a rule of displaying per-execution averages on applicable nodes.

Similarly, buffer statistics at a parent node can include child node activity. Use metrics at the root node to understand total query cost and walk down the tree to identify which branches contribute to the cost. Do not sum values mechanically.

## 5. When Can the Optimizer Decorrelate?

### 5.1. What Is Decorrelation?

Decorrelation is the process where the optimizer transforms a subquery that references outer rows into another processing form, typically a JOIN, semi-join, anti-join, or aggregate. The goal is to allow set-based processing instead of executing a separate subquery for each outer row.

EXISTS example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PENDING'
);
~~~

The optimizer can transform this into a semi-join. The plan can then use a hash semi-join, nested-loop semi-join, or an equivalent strategy. The SQL still preserves the semantics "at least one matching order exists".

### 5.2. Factors Affecting Transformation Capability

The ability to decorrelate depends on:

- Subquery type: scalar, EXISTS, IN, NOT EXISTS, or aggregate.
- Whether the correlation condition can be expressed as equality or a supported predicate.
- Whether there are LIMIT, OFFSET, window functions, or order-dependent operations.
- Whether there are aggregates, DISTINCT, or GROUP BY that alter cardinality.
- Whether there are volatile functions or side effects.
- Whether there is an OUTER JOIN requiring preservation of non-matching rows.
- Optimizer capabilities and DBMS version.

There is no simple syntactic rule guaranteeing every correlated subquery will be decorrelated. You must inspect the actual plan and results.

### 5.3. When the Optimizer Does Not Decorrelate

If the plan keeps a dependent subplan, there may be reasons:

- The subquery has semantics that are difficult to convert into a simple join.
- Scalar results must be computed per outer row.
- The subquery has LIMIT/ORDER BY or special operations.
- The optimizer estimates that repeated lookups are cheaper than materializing the entire set.
- Statistics or metadata are insufficient to choose a better transformation.
- The DBMS version does not support the desired transformation.

In such cases, evaluate indexes, outer row count, caching, memoization, materialization, or rewriting the query if results can be preserved.

## 6. Choosing JOIN, EXISTS, or Aggregate Based on Semantics

### 6.1. EXISTS Instead of JOIN When Only Checking Existence

Suppose you want to list customers with at least one PENDING order.

EXISTS form:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PENDING'
);
~~~

JOIN form:

~~~sql
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PENDING';
~~~

If a customer has multiple PENDING orders, JOIN produces multiple customer rows and DISTINCT must deduplicate them. EXISTS expresses the existence requirement directly and can avoid generating intermediate duplicate rows.

Both forms can produce the same set of customer_ids under appropriate conditions, but cost and plan may differ. If you need to count or return individual orders, JOIN may be the right choice. Do not add DISTINCT to mask a join with unclear semantics.

### 6.2. Aggregate First Then JOIN When One Aggregated Value Is Needed

If you need the order count per customer, a scalar COUNT can be written as an aggregate:

~~~sql
SELECT
    c.customer_id,
    COALESCE(o.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
) AS o
    ON o.customer_id = c.customer_id;
~~~

This form creates at most one aggregate row per customer_id and then joins with customers. It can be suitable when results are needed for many customers.

If only a small group of customers is needed, aggregating the entire orders table may process unnecessary data. You can filter the qualifying customers first and join with orders to scope the aggregation. Compare actual plans.

### 6.3. Scalar Subqueries with MAX/MIN

Getting the latest order date:

~~~sql
SELECT
    c.customer_id,
    (
        SELECT MAX(o.created_at)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS latest_order_at
FROM customers AS c;
~~~

An index on (customer_id, created_at) can help access each customer's orders. Some DBMSs can leverage index ordering to fetch the matching value efficiently; check the plan for exact execution.

Aggregate form:

~~~sql
SELECT
    c.customer_id,
    o.latest_order_at
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, MAX(created_at) AS latest_order_at
    FROM orders
    GROUP BY customer_id
) AS o
    ON o.customer_id = c.customer_id;
~~~

The aggregate form can scan and group the orders set once. The scalar form can be efficient when the outer set is small and well-indexed. Choose based on outer row count, inner table size, caching, and selectivity.

### 6.4. Notes on COUNT and Unmatched Rows

A scalar COUNT(*) on an empty set returns 0 because the COUNT aggregate produces a result. However, if rewritten as a LEFT JOIN with an aggregate table, a missing aggregate row produces NULL in order_count; COALESCE to 0 is required to preserve the exact result.

Other aggregates like SUM, AVG, MIN, and MAX typically return NULL when there are no input rows (unless otherwise handled in an expression). When rewriting, preserve NULL handling and data types accurately.

## 7. LATERAL and APPLY for Row-by-Row Subqueries

### 7.1. LATERAL

In PostgreSQL and compatible systems, LATERAL allows a subquery in FROM to reference columns from preceding relations.

For example, fetching the three most recent orders for each customer:

~~~sql
SELECT
    c.customer_id,
    recent.order_id,
    recent.created_at
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.created_at
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.created_at DESC
    LIMIT 3
) AS recent ON TRUE;
~~~

This is a correlated subquery that can be executed per customer. With an appropriate index on (customer_id, created_at DESC), the DBMS can seek to the customer's order range and take the first three rows in order, rather than scanning all orders for each customer.

If the outer set has millions of customers and each inner lookup is expensive, the plan can still be slow. LATERAL clearly expresses the dependency but does not automatically make a query fast.

### 7.2. SQL Server CROSS APPLY and OUTER APPLY

SQL Server uses CROSS APPLY or OUTER APPLY for certain correlated subqueries in FROM.

Example:

~~~sql
SELECT
    c.CustomerId,
    recent.OrderId,
    recent.CreatedAt
FROM dbo.Customers AS c
OUTER APPLY (
    SELECT TOP (3)
        o.OrderId,
        o.CreatedAt
    FROM dbo.Orders AS o
    WHERE o.CustomerId = c.CustomerId
    ORDER BY o.CreatedAt DESC
) AS recent;
~~~

CROSS APPLY keeps left-side rows only when the applied side returns matching rows; OUTER APPLY keeps left-side rows and fills with NULL when the right side has no results. This is close to the INNER/LEFT distinction in some situations, though exact semantics should be verified.

### 7.3. Indexes Supporting Top-N per Group

For top-N queries per customer, an index may need:

- The correlation column to scope the group, e.g., customer_id.
- The sort column next, e.g., created_at DESC.
- Returned columns if they can be covered without making the index overly wide.

PostgreSQL example:

~~~sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC)
INCLUDE (order_id);
~~~

INCLUDE syntax and support vary across DBMSs. If a covering index offers negligible benefit or the returned columns are wide, maintenance cost may outweigh the gain.

### 7.4. When Window Functions May Be Better Suited

Another approach is numbering orders within each group and then filtering top 3:

~~~sql
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.created_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.order_id DESC
        ) AS rn
    FROM orders AS o
)
SELECT
    c.customer_id,
    r.order_id,
    r.created_at
FROM customers AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn <= 3;
~~~

A window function can process the orders set by group in one pass, though it may require sorting or processing all participating data. LATERAL/APPLY with an index can be more efficient when only a small group or small N is needed. A window function can be better when top-N is needed for almost all groups. Measure on real data and workloads.

## 8. Indexes and Data Supporting Subqueries

### 8.1. Indexes on Correlation Columns

A correlated subquery typically has a predicate referencing an outer value:

~~~sql
WHERE o.customer_id = c.customer_id
~~~

An index on orders(customer_id) can help the inner lookup quickly locate related rows. If there is an additional status condition, a composite index can be considered:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

Column order should be based on predicates and actual access order. For top-N queries, a timestamp column may be needed after customer_id. Do not create multi-column indexes merely because a query has many conditions; consider selectivity, the plan, and write overhead.

### 8.2. Partial/Filtered Indexes

If the subquery only looks for PENDING orders and this is a small subset, a partial index in PostgreSQL or a filtered index in SQL Server can reduce size:

~~~sql
CREATE INDEX idx_orders_pending_customer
ON orders (customer_id)
WHERE status = 'PENDING';
~~~

When status transitions into or out of PENDING, the index must be updated. Thus, the index is smaller, but still incurs write overhead on rows that change status.

The optimizer only uses a partial/filtered index when it can prove the query predicate matches. Check the plan with actual statements and parameters.

### 8.3. Covering Indexes and Lookup Cost

If the subquery needs to return order_id and created_at, an index can contain these columns to avoid full table access in some engines. However, wider indexes increase storage size, buffer cache footprint, and maintenance overhead.

In PostgreSQL, Index Only Scan also depends on the visibility map; Heap Fetches may still occur. In SQL Server, INCLUDE can store payload columns at the leaf level. In InnoDB, secondary indexes contain the primary key and may require clustered index lookups to fetch columns absent from the index.

Check the actual plan and lookup counts rather than assuming a covering index eliminates all table accesses.

### 8.4. Selectivity and Outer Row Count

An index can make each subquery call cheaper, but it cannot solve every problem if the invocation count is huge. If the outer query has 2 million rows and each lookup reads multiple pages, total cost remains high.

Examine both sides:

- Reduce outer rows if valid filter conditions exist.
- Reduce inner rows with appropriate predicates.
- Use indexes for parameterized lookups.
- Reuse results when multiple outer rows share the same parameter value.
- Switch to set-based processing if it reduces overall work.

## 9. Materialization, Memoize, and Result Reuse

### 9.1. Materialization

Materialization is computing an intermediate result and storing it for repeated use, in memory or temporary storage. This can avoid recomputing the same operation, though it adds costs for building, storing, and re-reading.

If a subquery is uncorrelated, materialization can be useful when the result is used multiple times. For correlated subqueries, if outer rows repeat the same parameter values, parameter-based caching can be more useful than materializing the entire result.

Not every CTE is materialized. Some DBMSs inline CTEs or optimize them according to their own rules. Read the execution plan and version-specific documentation.

### 9.2. Parameter-Based Memoize

Memoize is a mechanism that caches the result of a parameterized branch by parameter value. If the same customer_id appears multiple times in the outer input, the DBMS can reuse the computed result instead of invoking the inner scan again.

For example, an outer input has 100,000 rows but only 1,000 distinct customer_ids. If the plan effectively caches by customer_id, the actual number of inner executions can be closer to the number of distinct keys than the total outer rows.

Effectiveness depends on:

- Number of distinct parameter values.
- Result size per parameter.
- Cache hit/miss ratio.
- Allocated memory and eviction count.
- Data stability during execution.
- Optimizer support and DBMS version.

If every outer row has a different parameter, Memoize may offer little benefit. If the result per key is large, the cache can also consume substantial memory.

### 9.3. Do Not Assume Caching Is Always Beneficial

Caching has management overhead and can increase memory pressure. If the hit ratio is low, the DBMS may store many entries that are rarely reused. If data changes continuously or the query needs the latest transaction semantics, reuse must obey visibility and isolation rules.

Inspect hits, misses, evictions, memory usage, and loops. Evaluate under concurrent load because many queries using caches simultaneously can increase memory pressure.

## 10. Example of Diagnosing a Repeatedly Executed Subquery

### 10.1. Scenario

A dashboard lists customers and their open order count:

~~~sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.status IN ('NEW', 'PROCESSING')
    ) AS open_order_count
FROM customers AS c
WHERE c.region_id = 12;
~~~

Suppose the region has 150,000 customers. The plan shows the SubPlan runs 150,000 times. Each index scan reads an average of 6 rows. Total rows read through the inner branch may be around 900,000, not counting index and heap page accesses.

### 10.2. Questions to Ask

- Does the dashboard need to display all 150,000 customers?
- Can pagination or filtering by customer status be applied first?
- Is there an index suited for customer_id and status?
- What are the average and maximum orders rows per customer?
- Are there many customers with no open orders?
- Can open orders be aggregated once and then joined?
- Does the outer set repeat customer_id such that Memoize is helpful?
- What percentage of total time does the subquery account for?

### 10.3. Set-Based Aggregate Approach

~~~sql
SELECT
    c.customer_id,
    COALESCE(o.open_order_count, 0) AS open_order_count
FROM customers AS c
LEFT JOIN (
    SELECT
        customer_id,
        COUNT(*) AS open_order_count
    FROM orders
    WHERE status IN ('NEW', 'PROCESSING')
    GROUP BY customer_id
) AS o
    ON o.customer_id = c.customer_id
WHERE c.region_id = 12;
~~~

This approach aggregates open orders by customer_id and then joins with customers. If the open orders set is small or filtered effectively, repeated execution can be reduced. If orders is huge and only a small group of customers is in region 12, aggregating all open orders may do unnecessary work.

Another option is identifying customers in region 12 first, then reading only relevant orders. Depending on the DBMS, the optimizer may push predicates down or materialize the outer set automatically. Compare execution plans rather than choosing by SQL appearance.

### 10.4. Before and After Measurement

| Metric | Correlated subquery | Aggregate + JOIN |
|---|---:|---:|
| Customers rows | 150,000 | 150,000 |
| Orders branch executions | 150,000 | Depends on plan, typically one aggregate branch |
| Rows processed on orders side | 900,000 | 820,000 |
| p95 | 780 ms | 310 ms |
| Buffer reads | 28,000 | 11,000 |
| Temp I/O | 0 | 1,200 blocks |

These figures are illustrative only. The aggregate form may be faster yet generate temp I/O due to hash aggregation or sorting; a well-indexed correlated subquery may be faster when the outer set is small. Inspect p95, buffer reads, temp I/O, CPU, and concurrency together.

### 10.5. Verifying Correctness

Before drawing conclusions, compare the results of both queries on a dataset containing:

- Customers with no orders.
- Customers with one order.
- Customers with multiple open orders.
- Customers with orders in other statuses.
- NULL key values if the schema allows them.
- Multiple orders with identical timestamps or boundary values.

COUNT in a scalar subquery returns 0 for an empty set. When rewritten as a LEFT JOIN with an aggregate, COALESCE must be used to keep 0 instead of NULL. If converted to a regular JOIN, customers without orders may be dropped.

## 11. Workflow for Inspecting and Tuning Correlated Subqueries

A repeatable workflow:

1. **Determine semantics:** does the subquery return a scalar, check existence, check non-existence, or return multiple rows?
2. **Determine the outer set:** post-filter row count and number of distinct parameter values.
3. **Read the execution plan:** look for SubPlan, Dependent Subquery, Apply, Nested Loop, or equivalent nodes.
4. **Measure execution count:** loops, Actual Number of Executions, rebind/rewind, or iterator loops.
5. **Measure per-call cost:** actual rows, buffer/logical reads, time, lookups, and rows filtered out.
6. **Check reusability:** Memoize, spool, materialization, cache hits, and misses.
7. **Evaluate indexes:** correlation columns, filter predicates, sort order, and returned columns.
8. **Compare alternatives:** EXISTS, NOT EXISTS, JOIN, aggregate, LATERAL/APPLY, or window functions.
9. **Preserve semantics:** verify duplicates, NULLs, OUTER JOINs, scalar cardinality, and empty-row cases.
10. **Measure under equivalent load:** identical data, parameters, concurrency levels, and measurement windows.
11. **Check side effects:** memory, temp I/O, index write overhead, and impact on other queries.
12. **Document conclusions:** state metrics, hypotheses, changes, and conditions under which results hold.

### 11.1. Plan Reading Checklist

| Signal | Question to answer |
|---|---|
| SubPlan/Dependent Subquery | Does it depend on outer row values? |
| InitPlan | Can the result be computed once? |
| Loops/Executions | How many times is the branch invoked? |
| Actual rows | How many rows are returned per invocation? |
| Estimated rows | Is the optimizer's estimate close to actuals? |
| Index Scan/Seek | Does an index support the correlation parameter? |
| Memoize/Spool | Are results reused? What are cache hits/misses? |
| Buffers/Logical Reads | How many pages are touched per call and overall? |
| Sort/Hash/Temp | Is intermediate data created or spilled? |
| Result semantics | Are NULLs, duplicates, and unmatched rows preserved? |

## 12. Common Mistakes

**Assuming every correlated subquery runs once per outer row.**  
The optimizer can decorrelate, use semi-joins, materialize, or Memoize. You must read the plan.

**Assuming a fast single index lookup means the subquery is fast.**  
If the lookup runs hundreds of thousands of times, total work can still be huge.

**Rewriting EXISTS as JOIN and forgetting duplicates.**  
A customer with multiple matching orders will have repeated rows in a JOIN. EXISTS expresses an existence check.

**Using NOT IN while ignoring NULLs.**  
A NULL in the subset can make the result UNKNOWN. Check nullability and consider NOT EXISTS.

**Converting a scalar subquery into a direct JOIN with a multi-row child table.**  
Outer rows can be duplicated or the result ceases to be scalar. Aggregate or ensure uniqueness.

**Aggregating an entire table when only a small group is needed.**  
Set-based aggregation can reduce loops but process too much data. Filter the outer set appropriately.

**Increasing memory to cure every repeated execution.**  
If the bottleneck is lookup count or fanout, adding memory does not solve the root cause.

**Believing LATERAL/APPLY is automatically faster.**  
They express dependent relationships; they can still create expensive nested executions. Check loops and indexes.

**Using window functions while ignoring sort costs.**  
Windowing can process the entire dataset and require large sorts. Compare with top-N lookups per group.

**Summing times of every node in the plan.**  
Parent nodes typically include child times; summing mechanically causes double-counting.

**Comparing two queries without verifying results.**  
Rewriting can change NULLs, duplicates, scalar cardinality, or OUTER JOIN behavior. Always verify semantics.

## 13. Review Report Template

A brief report can record:

| Item | Content |
|---|---|
| Query | Fingerprint and business goal |
| Subquery type | Scalar, EXISTS, NOT EXISTS, IN, LATERAL/APPLY |
| Outer set | Post-filter row count, distinct parameters |
| Repeated branch | Node, loops/executions, actual rows per call |
| Cost | Buffers/logical reads, CPU, elapsed time, I/O |
| Reuse | Memoize, spool, materialization, hits/misses |
| Index | Correlation keys, predicates, sort, covering |
| Alternatives | JOIN, aggregate, semi/anti join, window function |
| Semantics | NULLs, duplicates, unmatched rows, scalar result |
| Results | p50/p95/p99, throughput, errors, temp I/O |
| Decision | Keep current query or rewrite; what is the evidence? |

Example of a well-grounded conclusion:

"The outer query returns 150,000 customers. The SubPlan executes 150,000 times, reading an average of 6 orders rows via index per call. The inner branch accounts for most buffer accesses. Testing an aggregate by customer_id followed by LEFT JOIN reduced repeated executions, though it created 1,200 temporary blocks. p95 decreased in the test workload and results preserve customers without orders via COALESCE. Write load and concurrency should be checked further before rollout."

Conclusions must state observed data, tested alternatives, and measurement limitations. Avoid saying "JOIN is always faster than subquery" or "subqueries are always slow" because effectiveness depends on cardinality, indexes, caching, and chosen algorithms.

## 14. Conclusion

Correlated subqueries express a computation or check that depends on values from an outer query. If the DBMS executes the inner branch repeatedly, the outer row count, rows per invocation, and access cost determine total work. A small index lookup can still become a bottleneck when loops is large; conversely, a correlated subquery can be very efficient when the outer set is small, indexing is appropriate, or the optimizer reuses results.

When tuning, accurately identify scalar, EXISTS, NOT EXISTS, or multi-row semantics; read the execution plan to check execution counts and actual rows; and see whether the optimizer decorrelates, materializes, uses a spool, or Memoizes. Only rewrite into JOIN, aggregate, LATERAL/APPLY, or window functions when duplicates, NULLs, unmatched rows, and result counts can be preserved. Re-measure under an equivalent workload to confirm latency, throughput, memory, and I/O.

A sound decision rests on execution plan metrics and load measurements while keeping business results intact.

## Self-Check Questions

1. How does a correlated subquery differ from an uncorrelated subquery?
2. Why can you not conclude that every correlated subquery is executed once per outer row?
3. How does a scalar subquery behave when there are zero rows, one row, or multiple rows?
4. How does EXISTS differ from JOIN when only an existence check is needed?
5. Why can NOT IN produce different results from NOT EXISTS when the subset contains NULL?
6. An inner index scan has actual rows = 3 and loops = 80,000. Approximately how many total rows flow through the branch?
7. What is decorrelation, and into what forms can the optimizer transform a subquery?
8. Under what conditions can Memoize or a spool reduce repeated work?
9. When can a set-based aggregate be faster than a scalar subquery, and when does it do more work?
10. Why can LATERAL/APPLY still produce an expensive nested execution plan?
11. What conditions must be checked before replacing a correlated subquery with a LEFT JOIN?
12. Describe how to use an execution plan to determine whether a correlated subquery accounts for most of a query's execution time.

When evaluating a correlated subquery, ask: what values are passed from the outer row, how many times does the inner branch run, how much data does it read each time, and does the DBMS reuse results? Those questions help pinpoint the true cost and choose a query formulation suited to the workload.
