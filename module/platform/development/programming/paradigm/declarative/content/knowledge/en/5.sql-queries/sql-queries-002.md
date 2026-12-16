# SELECT, FROM, and WHERE in Terms of Logical Query Meaning

In SQL, a basic query typically has the form `SELECT ... FROM ... WHERE ...`. These three clauses perform three distinct roles: `FROM` identifies the source rows to consider, `WHERE` retains rows that satisfy a condition, and `SELECT` specifies the expressions and columns that appear in the result.

To read queries accurately, it is necessary to distinguish **syntactic writing order** from **logical processing order**. SQL text starts with `SELECT`, but when interpreting the meaning of a simple query, we imagine the system taking the source from `FROM`, filtering rows with `WHERE`, and then producing the output columns with `SELECT`. This is a semantic model for reasoning about results; the optimizer may choose a different physical plan as long as semantics are preserved.

## 1. The Three-Step Model: Source, Filter, and Projection

Consider the `orders` table with columns `order_id`, `customer_id`, `status`, and `amount`:

| order_id | customer_id | status | amount |
| ---: | --- | --- | ---: |
| 101 | C01 | PAID | 500000 |
| 102 | C02 | PENDING | 300000 |
| 103 | C01 | PAID | 250000 |
| 104 | C03 | CANCELLED | 150000 |
| 105 | C02 | PAID | 300000 |
| 106 | C04 | PAID | NULL |

Requirement: retrieve the order ID, customer ID, and amount of paid orders with an amount of at least 200000.

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000;
```

The query can be read via three questions:

1. `FROM orders`: which source does the data come from?
2. `WHERE status = 'PAID' AND amount >= 200000`: which rows qualify to be kept?
3. `SELECT order_id, customer_id, amount`: for each remaining row, which values should be included in the result?

The result consists of orders 101, 103, and 105. Orders 102 and 104 are excluded because their status is not `PAID`. Order 106 has status `PAID`, but the comparison `amount >= 200000` evaluates to `UNKNOWN` because `amount` is `NULL`; `WHERE` does not keep this row.

This is the declarative perspective: the query describes the set of rows and the shape of the result to receive. The author does not specify the order in which the database reads each row, which index to use, or where to store intermediate rows.

## 2. FROM: Determining the Source of Rows

`FROM` indicates the table, view, CTE, derived table, or combination of sources that the query evaluates. In the relational model, we can treat this source as an input relation. In practical SQL, intermediate results typically have multiset (*bag*) semantics, meaning a row can appear multiple times.

### 2.1. A Single Table as Source

```sql
SELECT order_id, status
FROM orders;
```

The query takes rows from `orders` and selects two columns to display. Without `WHERE`, there is no row-filtering condition. If the table has 1000 rows, the query logically considers all of those rows, even if the engine uses an index, partition pruning, or another read strategy to execute it.

### 2.2. Table Aliases and Column Qualification

Aliases can be assigned to keep the query concise and clarify column provenance:

```sql
SELECT o.order_id, o.amount
FROM orders AS o
WHERE o.status = 'PAID';
```

`o` is an alias for the `orders` source. When querying multiple tables with identically named columns such as `id`, qualify column names with aliases, such as `o.id` or `c.id`, to avoid ambiguity and clearly show where each column originates.

### 2.3. Multiple Sources and Joins

When a query requires data from multiple tables, `FROM` combines the sources. The common approach is writing an explicit `JOIN`:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

In meaning, `FROM` together with `JOIN ... ON` produces combined rows between orders and customers according to the linking key. `WHERE` then filters the combined rows by order status. `SELECT` projects the result into order ID and customer name.

Listing multiple tables in `FROM` without stating a join condition can produce a Cartesian product: every row of the first source pairs with every row of the second source. Intermediate row counts can grow dramatically. Using `JOIN` and an explicit `ON` condition expresses the join relationship more accurately.

### 2.4. ON and WHERE in Outer Joins

With `INNER JOIN`, a condition in `ON` and a corresponding condition placed in `WHERE` can yield the same result. With `LEFT JOIN`, however, condition placement can change the meaning.

```sql
-- Keep all customers; pair only paid orders if present.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

The status condition is in `ON`, so customers without paid orders still appear with `NULL` values for order columns.

```sql
-- Keep only result rows that have a paid order.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

In the second query, unmatched rows have `o.status = NULL`; the `WHERE` condition becomes `UNKNOWN` and eliminates them. Consequently, the result no longer retains customers without paid orders. Placing a condition in `ON` versus `WHERE` is a semantic decision, not merely a formatting choice.

## 3. WHERE: Determining Which Rows Are Kept

`WHERE` takes a conditional expression, commonly called a predicate. For each candidate row from the `FROM` source, the DBMS evaluates the condition. In SQL logic:

- `TRUE`: keep the row.
- `FALSE`: discard the row.
- `UNKNOWN`: discard the row.

Therefore, saying "`WHERE` excludes false rows" is incomplete. `WHERE` only keeps rows for which the predicate evaluates to `TRUE`.

### 3.1. Comparisons and Combining Conditions

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000;
```

`AND` requires both conditions to be true. `OR` allows either condition to be true; `NOT` negates the logical result. When combining multiple operators, use parentheses to make intent clear:

```sql
SELECT order_id
FROM orders
WHERE status = 'PAID'
  AND (amount >= 500000 OR customer_id = 'C02');
```

This query retrieves paid orders that also satisfy at least one of the two conditions on amount or customer.

### 3.2. NULL and Three-Valued Logic

`NULL` represents a missing or unknown value in SQL semantics. It is not the same as the number 0, an empty string, or `FALSE`.

```sql
SELECT order_id
FROM orders
WHERE amount = NULL;
```

This is not how to check whether the `amount` column is `NULL`. Ordinary comparison with `NULL` yields `UNKNOWN`. Use:

```sql
SELECT order_id
FROM orders
WHERE amount IS NULL;
```

Similarly, use `IS NOT NULL` to select rows with a known value.

A common pitfall is:

```sql
WHERE status <> 'PAID'
```

which does not retain rows where `status IS NULL`, because `NULL <> 'PAID'` also evaluates to `UNKNOWN`. If the business logic wants both statuses other than `PAID` and unknown statuses, write it explicitly:

```sql
WHERE status <> 'PAID'
   OR status IS NULL
```

Do not automatically substitute `NULL` with an assumed value if doing so changes business meaning. `COALESCE` can be useful when the specification genuinely defines a fallback value, but keep in mind that it turns an unknown value into a concrete value for evaluation.

### 3.3. WHERE Filters Rows Before Result Projection

In the logical model of a simple query, `WHERE` operates on rows from `FROM` before `SELECT` constructs the output column list. Therefore, aliases declared in the `SELECT` list generally cannot be used in the `WHERE` clause of the same query level:

```sql
-- Do not assume adjusted_amount can be used in WHERE.
SELECT amount * 1.1 AS adjusted_amount
FROM orders
WHERE adjusted_amount > 500000;
```

In many DBMSs, this query is invalid because `adjusted_amount` is not yet in the name scope accessible to `WHERE`. You can repeat the expression:

```sql
SELECT amount * 1.1 AS adjusted_amount
FROM orders
WHERE amount * 1.1 > 500000;
```

Or move the calculation into a subquery/CTE and filter in the outer layer:

```sql
WITH adjusted AS (
    SELECT order_id, amount * 1.1 AS adjusted_amount
    FROM orders
)
SELECT order_id, adjusted_amount
FROM adjusted
WHERE adjusted_amount > 500000;
```

Some dialects have specific exceptions or extensions. When writing cross-DBMS SQL, rely on the name-scoping rules of the target dialect.

## 4. SELECT: Determining Output Shape and Values

The `SELECT` list is the *projection* in the relational model: it determines which expressions are computed for each remaining row. Expressions can be column names, arithmetic operations, functions, conditional expressions, or constant values.

```sql
SELECT
    order_id,
    customer_id,
    amount,
    amount * 1.1 AS adjusted_amount
FROM orders
WHERE status = 'PAID';
```

For each retained row, SQL returns three source columns and one computed column `adjusted_amount`. The alias after `AS` names the result column, helping applications and readers understand the meaning of the expression.

### 4.1. Selecting Specific Columns Instead of Always Using Asterisk

```sql
SELECT *
FROM orders;
```

`*` requests all columns from the sources in the corresponding scope. This is convenient during data exploration, but in long-lived application code it can cause drawbacks: adding a column to the table changes the result shape; column order can affect position-dependent code; and unnecessary data may be transmitted.

When the required data is known, list the columns explicitly:

```sql
SELECT order_id, customer_id, amount
FROM orders;
```

An explicit list clarifies the output contract and reduces coupling to unrelated schema changes.

### 4.2. SELECT Does Not Automatically Deduplicate Rows

SQL normally preserves row multiplicity (*bag semantics*). For example:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

With the sample data at the beginning of this article, the result can include `C01`, `C01`, `C02`, `C04`. Customer `C01` appears twice because they have two paid orders. To get a list of unique customer IDs, you must write:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
```

`DISTINCT` is an explicit deduplication request. Do not confuse SQL projection with projection over pure sets in classical relational algebra.

### 4.3. Expressions Can Depend on Types and NULL

Operations in `SELECT` follow data type and NULL rules. For example, `amount * 1.1` evaluates to `NULL` if `amount` is `NULL`. Addition, division, type casting, or date/time function calls can also depend on types, precision, and dialect.

If business rules treat missing amounts as 0, express that explicitly:

```sql
SELECT COALESCE(amount, 0) AS amount_for_report
FROM orders;
```

This is a specific business rule, not how SQL implicitly interprets every `NULL` as 0.

## 5. Writing Order and Logical Processing Order

The syntactic order of a basic query is:

```text
SELECT ...
FROM ...
WHERE ...
```

To understand its meaning, we usually interpret it in logical order:

```text
FROM  ->  WHERE  ->  SELECT
source    filter     project
```

In queries with joins, the `FROM` phase also includes constructing combined rows according to `JOIN` and `ON` rules. Queries with `GROUP BY`, `HAVING`, `DISTINCT`, `ORDER BY`, or row limits have corresponding additional logical phases. Do not mechanically apply the three-step model to every complex query while ignoring other clauses.

### 5.1. Logical Order Is Not Physical Execution Schedule

A DBMS typically parses the query, builds an internal representation, and chooses an execution plan. The optimizer can push filter conditions closer to the data source, use indexes, reorder joins, or read only necessary columns. These physical steps may differ from the logical interpretation order.

For example, the condition `status = 'PAID'` can be applied right as the table is read to reduce intermediate rows. That remains equivalent to interpreting `FROM` then `WHERE`, provided the observable result conforms to query semantics.

Therefore:

- Use logical order to understand results and name scoping.
- Use the execution plan to understand how the engine actually executes.
- Do not infer row-reading order or function-call order from clause positions in the SQL statement.

## 6. Example of Reading a Query from a Business Requirement

Suppose the requirement is: "Retrieve the order ID, customer, and amount of paid orders of 200000 or more, sorted by order ID ascending."

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 200000
ORDER BY order_id ASC;
```

We break down the requirement:

| Business Component | SQL Clause | Meaning |
| --- | --- | --- |
| Order data source | `FROM orders` | Consider rows of the orders table. |
| Paid orders | `status = 'PAID'` | Keep only rows whose status equals `PAID`. |
| Minimum amount | `amount >= 200000` | Keep only rows with amount at or above threshold; `NULL` does not satisfy. |
| Order ID, customer, amount | `SELECT ...` | Define output columns. |
| Order ID ascending | `ORDER BY order_id ASC` | Specify output order. |

If the requirement changes to "each customer appears only once", simply adding `DISTINCT` to the `SELECT` list can satisfy the requirement if only a list of customer IDs is needed. However, if each order's amount is still wanted, it must be clarified which order to pick or how the amount should be aggregated. An ambiguous business specification cannot be fixed merely by adding an SQL keyword.

## 7. Common Mistakes When Reading SELECT, FROM, and WHERE

| Mistake or Assumption | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Thinking `SELECT` runs first because it appears at the start of the query. | Syntactic order differs from logical interpretation order. | Analyze `FROM` source, `WHERE` filter, then `SELECT` projection. |
| Thinking `WHERE column = NULL` checks for missing values. | Comparison with `NULL` yields `UNKNOWN`. | Use `IS NULL` or `IS NOT NULL`. |
| Thinking `WHERE status <> 'PAID'` includes NULLs. | `UNKNOWN` is excluded from the result. | Add `OR status IS NULL` if business logic requires it. |
| Thinking SELECT automatically deduplicates rows. | SQL preserves duplicate rows under bag semantics. | Use `DISTINCT` when actually needed. |
| Using a SELECT alias in a same-level WHERE clause. | WHERE is interpreted before the SELECT list. | Repeat the expression or use a subquery/CTE. |
| Using `SELECT *` in a stable output contract. | Schema changes can alter the result shape. | List required columns explicitly. |
| Putting arbitrary conditions in WHERE after a LEFT JOIN. | WHERE can discard unmatched rows and alter outer join meaning. | Consider placing match conditions in ON. |
| Relying on row order without ORDER BY. | SQL does not guarantee that order. | Write ORDER BY with sufficiently distinguishing criteria. |

## 8. Basic Query Testing and Optimization

To confirm a query is correct, check both the result and edge cases.

### 8.1. Semantic Testing

- Are there rows that satisfy all conditions?
- Are there rows failing one condition that are still retained?
- Are `NULL` values in filter columns handled according to requirements?
- Should duplicate data be kept or removed?
- When using JOIN, are rows without related records kept or excluded as intended?
- Do output column list and aliases match the application contract?

Prepare data with different statuses, boundary values, `NULL` values, repeated customer IDs, and cases with no matching rows.

### 8.2. Plan and Performance Inspection

`EXPLAIN` or the DBMS's execution plan tool helps inspect how the engine reads data, chooses indexes, joins tables, and filters rows. If a query is slow, check:

- Are filter conditions selective enough?
- Do filter or join columns have appropriate indexes?
- Are casts or functions on columns preventing index usage?
- Does a JOIN produce a large intermediate product due to missing conditions?
- Does the query read too many unnecessary columns or rows?

Do not optimize based solely on SQL appearance. Two differently written queries can be optimized into the same plan; conversely, the same SQL query can have different plans when statistics and data change.

### 8.3. Stability Testing

If the application depends on order, verify that `ORDER BY` has sufficiently distinguishing criteria. If the application depends on unique row counts, verify `DISTINCT` or appropriate grouping rules. If the application depends on missing values, test both `NULL` and fallback values.

## 9. Process for Reading a Basic SELECT Query

When encountering a query, answer in order:

1. From which table, view, CTE, or combination of sources does `FROM` take data?
2. Which combined rows do the `JOIN` operations and `ON` conditions produce?
3. Which rows does `WHERE` keep? Could conditions return `UNKNOWN` due to `NULL`?
4. Which expressions does `SELECT` compute and which output columns does it produce?
5. Are duplicate rows kept or is `DISTINCT` needed?
6. Is there a requirement for ordering or row count limiting?
7. Which physical plan might the engine use, and what needs to be checked in the execution plan?

## Conclusion

`FROM`, `WHERE`, and `SELECT` form the foundation of SQL queries: `FROM` determines the row source, `WHERE` filters by predicate, and `SELECT` projects expressions into results. Logical meaning is normally understood in the order `FROM → WHERE → SELECT`, even though the statement is written `SELECT → FROM → WHERE` and the engine can optimize the physical plan.

Reading these three clauses accurately also requires understanding bag semantics, `NULL` and three-valued logic, name scoping, `JOIN` operations, and output ordering. When business specifications are translated into clear conditions, queries become easier to test and less dependent on incidental DBMS behavior.
