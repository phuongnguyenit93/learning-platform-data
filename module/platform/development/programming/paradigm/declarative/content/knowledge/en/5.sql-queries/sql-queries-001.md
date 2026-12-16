# SQL Describes the Result Set Rather Than a Fixed Traversal Algorithm

When writing SQL, we typically state the data to retrieve, the conditions a row must satisfy, how tables are combined, and how results are grouped or aggregated. We do not need to write loops to read each row, compare each value manually, and decide where the next row will be read from. The database management system (DBMS) receives the query, analyzes its meaning, and chooses an appropriate execution plan.

That is why SQL is often regarded as a declarative query language: the author describes **the result to be obtained according to SQL semantics**, while the DBMS chooses most of how to produce that result. The same query can be executed using a table scan, an index, a different join order, or a different join algorithm while still adhering to the requested semantics.

This does not mean SQL lacks structure, order, or ways to influence execution. SQL has precise rules for operators, NULL, grouping, result ordering, and transactions; many DBMSs also provide syntax or hints that influence the plan. We need to distinguish between the **logical result description** and the **physical plan** the DBMS uses to execute the query.

## 1. What Does a Query Describe?

Suppose we need to calculate the total amount of paid orders per customer. We can write:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The query describes:

- The data source is the `orders` table.
- Only rows with `status = 'PAID'` are included in the set to be processed.
- Rows are divided into groups by `customer_id`.
- Each group produces a sum value of `amount`.
- The result consists of the customer ID and the total amount of that group.

The author does not specify what operation reads the first row, how the sum variable is maintained, when to move to the next customer, or what index structure must be used. Those decisions belong to the DBMS, within the bounds of SQL rules and the system's characteristics.

If written using imperative loops, a program might have to manage accumulator variables for each customer, check order statuses, process each row, and update totals. SQL directly expresses filtering, grouping, and aggregation at the set level.

## 2. SQL and Set-Oriented Thinking

SQL is based on ideas from the relational model: data is represented through relations (typically implemented as tables), and queries combine operations to produce a result relation. Some familiar operations include:

| Concept | Common SQL Construct | Meaning |
|---|---|---|
| Row selection | WHERE | Keeps rows that satisfy a condition. |
| Column/expression selection | SELECT | Determines the values appearing in the result. |
| Combining relations | JOIN | Pairs rows from multiple sources based on a condition or join type. |
| Grouping and aggregation | GROUP BY, HAVING | Forms groups, computes aggregates, and filters groups. |
| Ordering the result | ORDER BY | Requests an observable order for the returned rows. |

For example, to find customers whose total paid purchases exceed a threshold:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 10000000;
~~~

We describe the row-level condition with `WHERE` and the group-level condition with `HAVING`. The DBMS decides how to execute those operations. The result set is what the query defines; the specific traversal algorithm is not the primary thing the author must specify.

### SQL Has Set-Oriented Semantics, but Results Are Not Always Pure Mathematical Sets

Practical SQL typically uses **bag/multiset semantics** for many query operations: duplicate rows can appear multiple times. `SELECT` does not automatically remove duplicates; to remove them, you must request `DISTINCT`:

~~~sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
~~~

Therefore, when saying SQL describes a result set, "set" must be understood in the sense of the collection of rows specified by SQL, accounting for the duplication rules of each operation. You should not assume every result deduplicates automatically like a mathematical set.

## 3. Query Syntax Is Not Physical Execution Order

A query can be read following the structure `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`. This is how the statement is organized and can also help visualize the logical steps. However, the order in which clauses appear in an SQL statement is not an instruction requiring the DBMS to execute each clause sequentially in exact textual order.

For example:

~~~sql
SELECT c.customer_id, c.name, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.name
HAVING SUM(o.amount) > 10000000
ORDER BY total_amount DESC;
~~~

The query states the relationship between customers and orders, filtering condition, grouping, group condition, and result ordering. The DBMS can:

- Use an index on `orders.status` or `orders.customer_id` if deemed beneficial.
- Filter paid orders before joining, if that transformation preserves the result.
- Reorder joins between tables when semantics allow.
- Choose nested-loop join, hash join, or merge join depending on the data and estimated cost.
- Choose an appropriate way to perform grouping and sorting.

These are physical plan choices. They can differ across DBMSs, versions, data statistics, parameters, and cache states, while the logical query remains the same.

### Distinguishing Logical Order and Physical Order

We can visualize query processing in three layers:

~~~text
SQL query declared by the author
              |
              v
   Parsing and logical representation
   (tables, conditions, joins,
    grouping, aggregation, requested order)
              |
              v
        Query optimizer
   (equivalent transformations, cost
    estimation, physical plan selection)
              |
              v
        Query executor
   (scan, index lookup, join,
    sort, aggregate, ...)
              |
              v
         Result rows
~~~

This is a general model. Component names and internal stages vary by DBMS. The key point is that the query describes the semantics to achieve; the optimizer and executor choose how to carry it out within those boundaries.

## 4. What Is the Optimizer Allowed to Change?

A DBMS typically translates a query into an internal representation, then searches for a plan with an appropriate estimated cost. The optimizer can apply equivalent transformations, such as:

- Pushing filter conditions closer to the data source (predicate pushdown), reducing the number of rows processed in later steps.
- Reading only the required columns (projection pruning).
- Reordering joins if conditions and semantics allow.
- Merging or simplifying certain expressions.
- Choosing between a full table scan, index scan, or partition/range access.
- Choosing algorithms for join, sort, and aggregate.

For example, the two ways of writing below can be reduced by the optimizer to a similar plan:

~~~sql
SELECT *
FROM (
    SELECT order_id, customer_id, status, amount
    FROM orders
) AS q
WHERE q.status = 'PAID';
~~~

~~~sql
SELECT order_id, customer_id, status, amount
FROM orders
WHERE status = 'PAID';
~~~

In many DBMSs, the first nested query can be inlined or simplified into the second query. However, do not assume every subquery or CTE is handled identically across all DBMSs; certain constructs, materialization boundaries, or semantic properties can limit transformations.

### Why Can the Same Query Have Different Plans?

The optimizer typically relies on information such as:

- Estimated number of rows in a table or partition.
- Value distribution and selectivity of conditions.
- Index statistics and correlation between columns.
- Data size, data types, and I/O cost.
- Available memory and CPU cost.
- Query parameters and information from previous runs, depending on the DBMS.

If statistics are stale or data has a skewed distribution, the optimizer can misestimate row counts and pick a poor plan. As data grows or query parameters change, a plan that used to be fast can become slow.

The authority to optimize is not authority to arbitrarily alter results. The DBMS must preserve query semantics and guarantees related to data types, NULLs, duplicates, requested ordering, transactions, and other DBMS-specific characteristics.

## 5. SQL Still Allows Constraining the Result

Declarative does not mean the author cannot specify details. SQL allows requesting specific properties of the result.

### Row Order Must Be Explicitly Requested

If you need results in descending order of total amount, use `ORDER BY`:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY total_amount DESC, customer_id ASC;
~~~

Without `ORDER BY`, the order of returned rows is not guaranteed. A query happening to return rows in index order, insertion order, or a current plan's order does not establish a contract. When using `LIMIT` or equivalent row-limiting syntax, without a deterministic order, the selected set of rows can change between runs.

### Conditions and Grouping Are Part of the Semantics

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation. Moving a condition from `HAVING` to `WHERE` is only valid when the transformation preserves meaning. For example, a condition on an aggregate total cannot simply be replaced by a condition on individual rows.

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 5000000;
~~~

This query selects groups whose total amount meets the threshold. It is not equivalent to filtering individual orders with `amount >= 5000000`, because a group may consist of multiple smaller orders that sum past the threshold.

### NULL and Three-Valued Logic

SQL has the `NULL` value to represent missing or unknown data according to the DBMS's semantics. Ordinary comparisons with `NULL` do not yield `TRUE`/`FALSE` like comparisons between two known values; the expression typically yields `UNKNOWN`. Therefore, to find rows with missing values, you must use `IS NULL`:

~~~sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
~~~

In a `WHERE` clause, only rows where the condition evaluates to `TRUE` are kept; both `FALSE` and `UNKNOWN` are excluded. This is part of the query contract and directly affects the result.

Aggregate functions also have specific rules: most functions such as `SUM` ignore `NULL` values in their arguments, whereas `COUNT(*)` counts rows and `COUNT(column)` counts non-NULL values of the column. Read the rules accurately rather than inferring from how NULL is handled in other programming languages.

## 6. SQL Is Declarative, but Not All Code Using SQL Is Purely Declarative

SQL is primarily known for set-based queries, but the SQL ecosystem also includes data-modification statements, transactions, stored procedures, triggers, and DBMS-specific procedural extensions.

For example, a set-based update statement:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE created_at < DATE '2020-01-01'
  AND status = 'PAID';
~~~

The author describes the set of rows to update and the new value. The DBMS decides how to locate the rows and write the changes. This is still a set-oriented expression, even though it has the side effect of mutating data state.

Conversely, a stored procedure can contain loops, variables, conditionals, and sequential statements. In that case, the procedural part has an imperative style. An application might also use SQL to query data while writing an external loop to process each row individually. Therefore, classify the target under consideration accurately: a query, an update statement, a procedure, or the entire program.

### Side Effects and User-Defined Functions

Functions in a query can depend on state, time, external data, or have side effects, depending on the DBMS's capabilities and how the function is declared. This can restrict the optimizer from reordering or changing the number of expression evaluations.

For example, a function that only computes from its arguments and always returns the same result has more opportunities for optimization than a function that writes logs, updates another table, or calls an external service. Do not rely on function call ordering within a query if the DBMS does not guarantee that evaluation order.

Transactions also create observable semantics: isolation levels, snapshots, and locks can affect the data a query sees. An SQL statement describes a result set, but the observed dataset also depends on transaction boundaries and isolation levels.

## 7. CTEs, Subqueries, and Materialization

CTEs help name a query expression so the SQL statement is easier to read and can be reused within the statement's scope:

~~~sql
WITH paid_orders AS (
    SELECT customer_id, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT customer_id, SUM(amount) AS total_amount
FROM paid_orders
GROUP BY customer_id;
~~~

A CTE is a way to organize logical expressions. It does not inherently mean the DBMS must create a physical intermediate table. Depending on the DBMS and version, the optimizer may inline the CTE into the outer query, materialize it, or apply other rules. A CTE referenced multiple times is also not guaranteed to be evaluated only once in every DBMS.

If you need explicit control over storing intermediate results, you can use temporary tables or materialization mechanisms supported by the DBMS. However, that decision should be based on data: is the result used multiple times, what is the recomputation cost, is the data small enough to store, and does introducing a materialization boundary prevent the optimizer from pushing predicates or merging operations?

## 8. Reading Execution Plans to Understand What the DBMS Did

Because SQL does not specify a fixed traversal algorithm, when a query is slow we need to inspect the execution plan rather than looking only at the statement.

Many DBMSs provide an `EXPLAIN` command or interface to display the plan. Syntax and level of detail vary by DBMS. A general example:

~~~sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The plan can show:

- Table scan or index scan: how the DBMS reads data.
- Filter: at which stage conditions are applied.
- Join: the table combination algorithm.
- Sort or aggregate: how ordering and aggregation are performed.
- Estimated rows/cost: estimated row count and cost.

Some DBMSs have a mode that executes the query and displays actual metrics such as actual rows, time, loop counts, and data read. Distinguish between estimated plans and plans with actual metrics; plan display commands may or may not execute the query depending on syntax and DBMS. Read the documentation of your DBMS before running analysis modes on queries with side effects or heavy load.

### Example of Join Algorithm Selection

Suppose we need to combine customers and orders:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH';
~~~

The DBMS might choose:

- **Nested-loop join:** suitable when one side has few rows and the other side has an index supporting lookup.
- **Hash join:** often suitable for equality joins on sufficiently large datasets, when a hash table can be built within resource limits.
- **Merge join:** can be effective when inputs are already sorted by the join key or sorting cost is reasonable.

No single algorithm is always fastest. The decision depends on row count, selectivity, indexes, data distribution, memory, and I/O cost. The same SQL query can receive a different plan when statistics or data change.

## 9. Writing Clear, Optimizer-Friendly Declarative Queries

A good query must first express the requirement accurately. Only then should its plan and performance be evaluated. Some practical principles:

1. **Specify needed columns explicitly.** Avoid `SELECT *` when only certain columns are needed; this reduces data transfer and can help the DBMS avoid reading unnecessary columns.
2. **Write accurate conditions.** Place filters where they express the right meaning; the optimizer can push conditions down when transformations are valid.
3. **Understand cardinality and duplicates.** Determine whether a join can multiply rows, whether `DISTINCT` is needed, and which key grouping uses.
4. **Request order when needed.** Use `ORDER BY` if ordering is part of the desired result.
5. **Handle NULLs intentionally.** Use `IS NULL`, `COALESCE`, or appropriate expressions per business requirements.
6. **Do not assume CTEs/subqueries always materialize.** Check the DBMS plan before relying on assumptions about execution counts.
7. **Limit side effects in query expressions.** Functions with state or external actions can reduce predictability and optimization opportunities.
8. **Use parameterization.** Separating input data from SQL text helps avoid unsafe string concatenation and supports plan reuse in many DBMSs.
9. **Measure on representative data.** A good plan on a small test table may not be good on real data with a different distribution.

For example, instead of fetching all columns and filtering at the application layer:

~~~sql
SELECT *
FROM orders;
~~~

We should describe the exact data needed:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2025-01-01';
~~~

The DBMS can reduce the number of rows and columns transferred over the network, while considering appropriate indexes. Whether an index is used remains a cost-based decision by the optimizer; having a condition in SQL does not guarantee an index scan.

## 10. Testing Query Correctness and Stability

Query testing needs to verify both logical results and assumptions about data.

- **Boundary datasets:** zero rows, one row, many rows with duplicate keys, NULL values, negative or extremely large values.
- **Joins:** one-to-many, many-to-many, no matching rows, duplicate keys, and incorrect join conditions.
- **Grouping and aggregation:** empty groups, groups with NULLs, sums equal to thresholds, and the difference between `COUNT(*)` and `COUNT(column)`.
- **Ordering:** verify ordering only when the query has `ORDER BY`; if multiple rows share the same sort key, add a tie-breaker when deterministic order is needed.
- **Transactions:** test queries under the application's actual isolation level and transaction boundaries.
- **Dialect:** verify syntax, data types, functions, CTEs, row limits, and optimizer behavior on the exact target DBMS/version.

For performance, use execution plans and measured metrics. Compare estimated rows against actual rows, amount of data read, operator loop counts, CPU time, I/O wait time, and temporary memory. Only modify indexes or rewrite queries after identifying the bottleneck.

## Summary

SQL declares **a result set according to query semantics**: data sources, conditions, join relationships, grouping, aggregation, and output constraints. The DBMS analyzes that description and chooses a physical plan such as scan, index lookup, join, sort, and aggregate. `ORDER BY`, `NULL`, duplicates, transactions, side effects, and dialect differences are parts of the contract that must be clearly understood. When you need to know what the DBMS is actually doing, read the execution plan and measure on representative data rather than inferring an algorithm solely from SQL syntax.
