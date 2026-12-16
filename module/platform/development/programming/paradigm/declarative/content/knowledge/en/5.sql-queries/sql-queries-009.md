# CTEs and Naming the Steps of a Specification

When an SQL query must perform multiple transformations, writing everything inside one nested expression can make it hard for readers to recognize the meaning of each part. A *Common Table Expression* (CTE) lets you name an intermediate result directly inside a statement using the `WITH` clause. As a result, a query can be structured into named steps, each describing part of the specification.

CTEs are especially helpful when expressing a data pipeline in domain terms such as "eligible orders", "revenue per customer", "qualified customers", or "ranked results". A CTE name turns a query expression into a component that reads like a business concept.

However, a CTE is an organizational and naming construct within an SQL statement. It does not automatically create a temporary table, does not guarantee intermediate data is physically stored, and does not force the engine to execute top-to-bottom in textual order. The optimizer can still transform the plan as long as query semantics are preserved.

## 1. What Is a CTE?

A CTE is a named query result declared in a `WITH` clause and scoped to the accompanying statement. General syntax:

```sql
WITH cte_name AS (
    SELECT ...
    FROM ...
    WHERE ...
)
SELECT ...
FROM cte_name;
```

`cte_name` is the name of the common table expression. The main statement can reference that name as a data source, much like referencing a table or view within query scope.

CTEs help split a large query into meaningful parts. The author describes each step using a named subquery, then combines those steps in the final query.

### 1.1. First Example

Suppose we need paid orders worth 1,000,000 or more:

```sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'PAID'
      AND amount >= 1000000
)
SELECT order_id, customer_id, amount
FROM eligible_orders;
```

The name `eligible_orders` indicates that the intermediate result holds qualifying orders. The main query can focus on consuming that dataset.

Without a CTE, it can be written directly:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 1000000;
```

For short examples, the two forms differ little in readability. CTEs become more valuable when an intermediate result carries distinct meaning, is referenced multiple times in the same statement, or a query has multiple stages worth naming.

## 2. CTEs Name the Steps of a Specification

Consider a customer revenue report query. The requirements include:

1. Select paid orders.
2. Compute total amount per customer.
3. Keep only customers meeting a total threshold.
4. Rank customers by total amount descending.
5. Return the top customers.

The steps can be expressed using CTEs:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'PAID'
),
customer_revenue AS (
    SELECT customer_id, SUM(amount) AS total_revenue
    FROM paid_orders
    GROUP BY customer_id
),
qualified_customers AS (
    SELECT customer_id, total_revenue
    FROM customer_revenue
    WHERE total_revenue >= 10000000
),
ranked_customers AS (
    SELECT
        customer_id,
        total_revenue,
        ROW_NUMBER() OVER (
            ORDER BY total_revenue DESC, customer_id
        ) AS revenue_rank
    FROM qualified_customers
)
SELECT customer_id, total_revenue, revenue_rank
FROM ranked_customers
WHERE revenue_rank <= 10
ORDER BY revenue_rank;
```

The CTE names show the meaning of each step: `paid_orders`, `customer_revenue`, `qualified_customers`, and `ranked_customers`. When reading the query, you can trace the transformation from orders to customer revenue, then to qualified customers, and finally to the ranked list.

In the example, `ROW_NUMBER()` assigns a unique rank according to the stated order. `customer_id` serves as a secondary criterion so the result has deterministic ordering when multiple customers share the same revenue. If business rules allow ties when revenues match, consider `RANK()` or `DENSE_RANK()`; the choice of ranking function changes result semantics.

### 2.1. CTE Names Should Describe Data Meaning

Good names usually answer the question: "What does this dataset represent?"

Meaningful names:

- `paid_orders`: orders that have been paid.
- `monthly_revenue`: revenue by month.
- `eligible_customers`: customers meeting criteria.
- `ranked_products`: products that have been ranked.
- `latest_status_per_order`: newest status for each order.

Poorly descriptive names:

- `step1`, `temp2`, `data3`.
- `query_a`, `result_b`.
- `filtered`, `joined` without stating how the data was filtered or joined.

A CTE name does more than mark sequence. It is part of the specification documentation. When names describe business intent, readers can understand a step's purpose without reverse-engineering every SQL condition.

### 2.2. Name by Role, Not by Execution Details

Names like `orders_after_index_scan` or `rows_from_partition_4` couple the query to a specific physical plan or storage layout. The optimizer can change the plan without changing semantics. Name by data meaning, such as `recent_paid_orders` or `orders_in_reporting_period`.

### 2.3. A CTE Should Have One Easily Summarized Meaning

If a single CTE filters data, computes multiple metrics, applies multiple classification rules, and ranks results, its name will struggle to capture every role. Split into smaller CTEs if doing so clarifies the stages of the specification.

Conversely, do not create a CTE for every tiny operation. If splitting divides a query into too many intermediate names without improving comprehension, keep simple expressions near where they are used.

## 3. Multiple CTEs and Dependency Relationships

A single `WITH` clause can declare multiple CTEs separated by commas. Later CTEs can reference earlier CTEs according to dialect rules.

```sql
WITH
base_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
paid_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM base_orders
    WHERE amount > 0
),
customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM paid_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
ORDER BY total_amount DESC;
```

The example above only illustrates dependencies between steps. If the goal is filtering paid orders, the `status = 'PAID'` condition must be included in `paid_orders`; CTE names must accurately reflect actual conditions. In this query, the name `paid_orders` does not match content that filters only by positive amount, so it should be renamed `positive_amount_orders` or have the status condition added.

Version with names matching content:

```sql
WITH
base_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
positive_amount_orders AS (
    SELECT order_id, customer_id, amount, created_at
    FROM base_orders
    WHERE amount > 0
),
customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM positive_amount_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
ORDER BY total_amount DESC;
```

An important rule: names must match the query's actual semantics. A misleading name can be more dangerous than a neutral name because it leads readers to assume a condition exists when it does not.

### 3.1. Ordering Dependencies

In ordinary non-recursive CTEs, declare steps in dependency order from base data to derived data:

```text
base_data
    |
    v
filtered_data
    |
    v
aggregated_data
    |
    v
final_result
```

Names and declaration order help readers follow the specification flow. However, this is not a guarantee that the engine will materialize and run each CTE sequentially in textual order.

### 3.2. Reusing a CTE

A CTE can be referenced multiple times within the same statement:

```sql
WITH regional_orders AS (
    SELECT order_id, customer_id, region, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT ...
FROM regional_orders AS a
JOIN regional_orders AS b
  ON a.region = b.region;
```

This example only illustrates referencing the same name multiple times; if self-joining a set, add appropriate conditions to avoid pairing a row with itself or generating unintended row counts. Whether a multiply-referenced CTE is recomputed, shared, or materialized depends on the engine and optimization plan.

## 4. CTEs vs. Subqueries: Choosing the Right Organization

A *subquery* places one query inside another. A CTE names a query expression at the top of a statement and allows the main query to reference it.

Both can express the same transformation:

```sql
SELECT customer_id, total_amount
FROM (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
) AS customer_totals
WHERE total_amount >= 10000000;
```

Written with a CTE:

```sql
WITH customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount >= 10000000;
```

CTEs are usually easier to read when there are multiple stages or when an intermediate result is referenced multiple times. Subqueries can be more concise when there is only one simple nesting and no separate name is needed.

There is no rule saying CTEs are always faster than subqueries. Many DBMSs transform both forms into equivalent plans; performance should be verified via execution plans and real data.

## 5. CTEs Are Not Automatically Temporary Tables

This is the most common misconception. A CTE creates a logical name for a query expression within a statement's scope. It does not necessarily write intermediate results to disk or store them in a physical table.

Depending on the DBMS and version, the optimizer may:

- Inline the CTE into the consuming query.
- Merge or push conditions across CTE boundaries.
- Compute or materialize intermediate results when beneficial.
- Share or recompute expressions when a CTE is referenced multiple times.

These choices depend on the engine, query structure, reference count, functions used, and optimization rules. Do not infer physical behavior merely from the presence of `WITH`.

### 5.1. Materialization and Inlining

*Materialization* means creating and storing intermediate results for other steps to use. *Inlining* folds the CTE expression into the referencing query so the optimizer can optimize them together.

Materialization can help when an expensive result is used multiple times or when a specific computation boundary is needed. However, it can also consume memory/I/O and prevent the optimizer from pushing filters down early.

Inlining lets the optimizer combine conditions, prune unneeded columns, and pick a global plan. However, if an expression is recomputed across multiple references, cost can increase.

Neither option is universally better. Consult DBMS documentation and inspect the execution plan.

### 5.2. Dialect-Dependent Materialization Hints

Some DBMSs provide hints or keywords such as `MATERIALIZED` and `NOT MATERIALIZED`. For instance, PostgreSQL supports these keywords on CTEs in applicable versions. Do not treat them as universal SQL syntax; check the specific dialect and version before using them.

If an intermediate result must persist independently across multiple statements, have an explicit lifecycle, or have its own indexes, a *temporary table* may be more appropriate than a CTE. A CTE is scoped only to its containing statement.

## 6. Recursive CTEs: Describing Recursive Relationships

A *recursive CTE* allows a query to reference itself. It is useful for hierarchical data or relationships requiring multi-step traversal such as org charts, parent-child categories, dependency graphs, or path relationships.

A recursive CTE typically has two parts:

- **Anchor member:** the base query producing initial rows.
- **Recursive member:** a query referencing the CTE to generate additional rows from the previous round's results.

The two parts are normally combined using `UNION ALL` or `UNION`, depending on required semantics and DBMS support.

### 6.1. Org Chart Example

Suppose an `employees` table has `employee_id`, `employee_name`, and `manager_id`. We want to find all subordinates under a manager:

```sql
WITH RECURSIVE subordinates AS (
    -- Anchor: employees reporting directly to manager 42.
    SELECT employee_id, employee_name, manager_id, 1 AS depth
    FROM employees
    WHERE manager_id = 42

    UNION ALL

    -- Recursive member: find subordinates of the newly found employees.
    SELECT e.employee_id, e.employee_name, e.manager_id, s.depth + 1
    FROM employees AS e
    JOIN subordinates AS s
      ON e.manager_id = s.employee_id
)
SELECT employee_id, employee_name, manager_id, depth
FROM subordinates
ORDER BY depth, employee_id;
```

The anchor produces the first layer. The recursive member finds employees whose `manager_id` belongs to the previously discovered layer, then continues expanding deeper levels. The `subordinates` CTE names the set being expanded in each round.

The example uses `WITH RECURSIVE` per PostgreSQL and many other DBMSs. SQL Server uses recursive CTE syntax without the `RECURSIVE` keyword; dialects differ on recursion limits, cycle-detection syntax, and result ordering.

### 6.2. Termination Conditions

Recursion terminates when the recursive member generates no new rows. For finite trees and valid parent-child relationships, expansion naturally stops upon reaching leaf nodes.

If data contains cycles, a recursive CTE can keep generating rows indefinitely, especially with `UNION ALL`. Dialect-appropriate cycle handling is needed, such as tracking visited paths, using `CYCLE` features if supported, or setting a business-meaningful depth limit.

A depth limit can protect the query, yet it alters result scope: nodes deeper than the limit are omitted. Treat this as a specification condition and document the limit rather than treating it merely as a technical optimization.

### 6.3. UNION vs. UNION ALL in Recursion

`UNION` eliminates duplicate rows across all columns of the combined result; `UNION ALL` keeps all occurrences. Deduplication can prevent looping in some finite graph models, yet does not automatically prevent cycles if every round produces a different row.

For example, if a recursive CTE carries a `depth` column, the same node can appear at different depths. The rows `(node, depth)` differ, so `UNION` can still keep them and continue expanding. Choose columns, stopping conditions, and cycle-detection strategies according to the query's actual meaning.

### 6.4. Recursive CTEs Are Not Always the Best Choice

Recursive CTEs fit when recursive relationships express naturally as relational queries and traversal size stays within operational bounds. For large graphs, complex paths, heavy repeated lookups, or specialized algorithms, consider alternative data models, out-of-database processing, or graph databases.

## 7. CTEs and Name Scope

A CTE name is normally valid only inside the statement containing the `WITH` clause. Once the statement finishes, that name can no longer be referenced like a persistent table.

```sql
WITH active_users AS (
    SELECT user_id, email
    FROM users
    WHERE enabled = TRUE
)
SELECT *
FROM active_users;

-- A separate subsequent SQL statement cannot use active_users,
-- unless it redeclares the CTE or references another object.
```

A CTE is neither a schema-stored view nor a multi-statement temporary table. To share query logic across multiple statements or applications, consider views, temporary tables, staging tables, or a shared query layer.

### 7.1. CTE Column Names

Column names can be specified right after the CTE name:

```sql
WITH customer_totals (customer_id, total_revenue) AS (
    SELECT customer_id, SUM(amount)
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id, total_revenue
FROM customer_totals;
```

Explicit column naming clarifies the intermediate step's output contract, especially when aggregate expressions or calculations lack clear automatic names. Column count and types must match the declared column list per dialect rules.

## 8. Naming CTEs Like Naming Steps of a Specification

A consistent naming convention makes queries easier to read and review.

### 8.1. Nouns or Noun Phrases Describing Datasets

Prefer names describing the kind of data and its state:

- `source_orders`: source order data.
- `recent_orders`: orders within a defined recent period.
- `paid_orders`: paid orders.
- `customer_totals`: totals aggregated by customer.
- `eligible_customers`: customers meeting conditions.
- `ranked_customers`: customers that have been ranked.

Avoid `recent` if it is unclear what baseline defines "recent". Use a more specific name such as `orders_since_month_start` when the time anchor is an important part of the specification.

### 8.2. Names Must Reflect Actual Conditions

If a CTE is named `paid_orders` yet only filters `amount > 0`, that name is semantically wrong. Names do not substitute for SQL conditions. Verify that every noun and adjective in the name is backed by the inner query.

### 8.3. Avoid Names Describing Only Order

`step_1`, `step_2`, and `step_3` do not help readers understand content. When steps are reordered or inserted, numbered names quickly become stale. Semantic names remain accurate when query organization is adjusted.

### 8.4. Avoid Overly Generic or Overly Long Names

`data`, `result`, or `temp` reveal nothing about role. Conversely, cramming every condition into a name like `customers_with_paid_orders_after_january_over_one_million` becomes hard to read. Find the shortest business phrase that still distinguishes the dataset.

### 8.5. Column Names and Aliases Are Also Part of the Specification

Assign meaningful aliases to expressions:

```sql
SUM(amount) AS total_revenue
```

is usually clearer than:

```sql
SUM(amount) AS value
```

Clear column names help subsequent CTEs reference data without repeating or guessing expression meanings.

## 9. How Can CTEs Support Testing and Review?

CTEs do not create independent test boundaries like functions or physical tables, yet step names and structure help identify properties to verify.

For example, with the revenue pipeline:

- `paid_orders`: every row must have status `PAID`.
- `customer_revenue`: each customer has only one row after grouping.
- `qualified_customers`: every total revenue must meet the threshold.
- `ranked_customers`: rankings must follow total revenue and tie-breaking rules.

You can test the final query on a small dataset with known outcomes, or temporarily run verification queries against individual CTEs during development. When checking a single CTE separately, keep definitions and input parameters unchanged to avoid accidentally testing different logic.

### 9.1. Checking Edge Cases

- Zero source rows.
- `NULL` values in filter or aggregate columns.
- Multiple rows sharing grouping keys.
- Values equal to filter thresholds.
- Multiple rows sharing the same rank value.
- Recursive CTEs encountering leaf nodes, cycles, or broken links.
- Intermediate results referenced multiple times.

### 9.2. A Step Name Does Not Prove Step Correctness

A CTE named `eligible_customers` can still filter incorrectly. Inspect the actual conditions, not just the name. Names communicate intent; tests verify the implementation of that intent.

## 10. Performance and Execution Plans

CTEs help organize queries logically, but they are not an automatic performance optimization technique. A query using multiple CTEs can be faster, slower, or equivalent to one without CTEs depending on the engine and data.

When a query is slow, check:

- Does the execution plan inline or materialize the CTE?
- Are filter conditions pushed down early to the source?
- Is a CTE referenced multiple times and recomputed repeatedly?
- Do joins, groups, sorts, and window functions produce large intermediate data?
- Do indexes and statistics support filter, join, and sort conditions?
- Does a recursive CTE expand too many nodes or hit cycles?

Do not split into CTEs just to "force the engine to run step by step", unless the dialect has a specific mechanism and the execution plan confirms that effect. If you need to store intermediate results, index them separately, or reuse them across multiple statements, evaluate temporary tables or staging tables.

## 11. CTEs, Views, and Temporary Tables

These structures all name data or query logic, yet their scopes and lifecycles differ.

| Structure | Scope | Physical Data | Common Use Case |
| --- | --- | --- | --- |
| CTE | Single statement | Not stored physically by default | Breaking a query into named steps; recursion. |
| Subquery | Single query expression | Not stored physically by default | Simple, single-use nesting. |
| View | Defined in schema and reused across statements | Views usually store definition; materialized views store results via dedicated mechanism | Shared query logic. |
| Temporary table | Session, transaction, or DB-defined scope | Stores intermediate data | Reusing results across multiple statements, needing indexes or lifecycle control. |

A materialized view is a separate object with its own data-refresh rules. Do not confuse it with a CTE merely because both can represent a query result.

## 12. Dialect Notes and Compatibility

CTEs are widely supported in modern DBMSs, though specific syntax and features vary:

- `WITH RECURSIVE` is used in PostgreSQL and many other DBMSs; SQL Server uses recursive CTE syntax without `RECURSIVE`.
- Materialization control syntax varies; `MATERIALIZED`/`NOT MATERIALIZED` are not universal extensions.
- Cycle-detection syntax, recursion limits, and recursion rules differ.
- Support for CTEs inside `INSERT`, `UPDATE`, `DELETE`, or multi-statement usage depends on the DBMS.
- CTE referencing rules differ, especially for recursive CTEs or repeatedly referenced CTEs.

When writing queries meant to run across multiple DBMSs, determine the minimum supported version and test on each dialect. Do not assume an SQL statement with `WITH` behaves identically everywhere.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| A CTE is a temporary table. | A CTE is a named query expression scoped to a single statement; not physically stored by default. |
| The engine runs CTEs sequentially in written order. | Declaration order shows logical dependency; the optimizer can transform the plan. |
| Each CTE is always evaluated once. | Inlining, materialization, sharing, or recomputation depends on the engine and plan. |
| CTEs are always faster than subqueries. | Performance depends on the optimizer, data, and how references are used. |
| A CTE name guarantees its meaning. | SQL conditions determine the dataset; names only aid interpretation. |
| `UNION` always prevents infinite loops in recursive CTEs. | Deduplication checks entire rows; changing columns like depth can still generate new rows each round. |
| Depth limits are purely technical optimizations. | They can exclude deeper results and are therefore part of the specification. |
| A CTE can be used in subsequent statements. | A CTE is scoped only to the statement declaring it. |

## 14. Process for Designing a Multi-Step Query with CTEs

When breaking a query into stages, follow this sequence:

1. **Write business requirements as steps:** filtering, joining, aggregating, checking conditions, ranking, or selecting results.
2. **Identify inputs/outputs per step:** which columns does each step need and produce?
3. **Name by meaning:** names accurately reflect the dataset or state after transformation.
4. **Declare by dependency:** foundational steps first, derived steps after.
5. **Check logic per step:** are filters, `NULL`s, grouping, ties, and ordering right?
6. **Check whether recursion is needed:** if so, specify anchor, expansion step, and stopping/cycle-prevention conditions.
7. **Consider physical limits:** do not assume materialization; check execution plans if performance matters.
8. **Test final results and edge cases:** confirm names, conditions, and outputs all match the specification.

## Conclusion

CTEs allow naming intermediate results within an SQL statement, enabling a multi-step query to read like a specification composed of meaningful stages. Good names help readers understand what a dataset represents, trace dependencies, and review individual conditions more easily.

A CTE remains a logical construct scoped to a single statement. It is not automatically a temporary table, does not guarantee sequential execution in declaration order, and does not inherently make queries faster. For recursive CTEs, define the anchor, expansion rule, and termination or cycle-detection mechanism. Understanding these boundaries allows using CTEs to organize clear SQL specifications while accurately evaluating semantics and execution plans.
