# Subqueries, EXISTS, and Relationships Between Queries

## Objectives

After this lesson, you will be able to:

- Recognize a *subquery* and distinguish among scalar subqueries, multi-row subqueries, and table subqueries.
- Explain the relationship between an outer query and an inner query, especially a *correlated subquery*.
- Use `EXISTS` and `NOT EXISTS` to express the existence or non-existence of related records.
- Distinguish `IN`, `ANY`, `ALL`, `EXISTS`, and `JOIN` operations by semantics.
- Understand the impact of `NULL`, empty result sets, and returned row counts on query results.
- Read how a DBMS can transform subqueries into semi-joins, anti-joins, or other operations; test and evaluate performance appropriately.

## 1. What Is a Subquery?

A **subquery** is a query placed inside another query. The enclosing query is typically called the **outer query**, while the nested query inside is the **inner query**.

For example, finding employees whose salary is higher than the company-wide average salary:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > (
    SELECT AVG(salary)
    FROM employees
);
```

The inner query computes the average salary. The outer query uses that value as a filter condition for employees.

This can be read by data relationship:

1. Produce a single average value from the `employees` table.
2. Compare each employee's salary against that value.
3. Return employees satisfying the condition.

The query describes the relationship between the inner query's result and the outer query. The author does not have to fetch an intermediate result into a variable and write a loop iterating over each employee to check.

Subqueries can appear in multiple positions within an SQL statement. The position of use determines the shape of the result the inner query must return.

## 2. Types of Subqueries

### 2.1. Scalar Subquery

A *scalar subquery* is used where SQL expects a single value, such as inside a `SELECT` expression or a comparison condition.

For example:

```sql
SELECT
    employee_id,
    full_name,
    salary,
    (
        SELECT AVG(salary)
        FROM employees
    ) AS company_avg_salary
FROM employees;
```

The inner query returns a single average value, and that value is displayed alongside each employee.

A scalar subquery must return at most one row and one column:

- If it returns exactly one row and one column, that value is used.
- If it returns zero rows, the scalar value is treated as `NULL`.
- If it returns more than one row, the DBMS normally raises an error because the expression expects a single value.

The following example can fail if a department has multiple employees:

```sql
SELECT employee_id
FROM employees
WHERE salary = (
    SELECT salary
    FROM employees
    WHERE department_id = 10
);
```

If the goal is comparing against all salaries in the department, use `IN` or a quantified operator like `ANY`/`ALL`. If the goal is picking a representative value, specify the rule explicitly using aggregation, `MIN`/`MAX`, or ordering combined with row limiting per DBMS syntax.

Do not use `LIMIT 1` or `FETCH FIRST 1 ROW ONLY` just to suppress a multi-row error unless you have defined which row is the business-valid value. When selecting one row, specify a meaningful order.

### 2.2. Multi-Row Subquery

Multi-row subqueries are typically used with `IN`, `ANY`/`SOME`, `ALL`, or `EXISTS`.

Example: finding employees working in departments located in Hanoi:

```sql
SELECT employee_id, full_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM departments
    WHERE city = 'Ha Noi'
);
```

The inner query produces a list of department IDs. The outer query retains employees whose department ID belongs to that list.

`IN` expresses set membership: whether the outer query's value is present in the inner query's set of values.

### 2.3. Table Subquery

A subquery in the `FROM` clause creates an intermediate relation, commonly called a **derived table**:

```sql
SELECT
    d.department_id,
    d.avg_salary
FROM (
    SELECT
        department_id,
        AVG(salary) AS avg_salary
    FROM employees
    GROUP BY department_id
) AS d
WHERE d.avg_salary > 30000000;
```

The inner query aggregates salaries by department. The outer query filters on the aggregated result.

A derived table is used as a data source in the outer query. Many DBMSs require an alias for a subquery in `FROM`. The alias allows referencing columns and clarifies the boundary of the intermediate relation.

### 2.4. CTE: Named Subquery

A CTE (*Common Table Expression*) uses `WITH` to name a query result, helping divide an SQL statement into meaningful parts:

```sql
WITH department_salary AS (
    SELECT
        department_id,
        AVG(salary) AS avg_salary
    FROM employees
    GROUP BY department_id
)
SELECT department_id, avg_salary
FROM department_salary
WHERE avg_salary > 30000000;
```

CTEs can make queries easier to read, test, and reuse by result name within the same statement. However, a CTE is not automatically a physically stored temporary table. The DBMS may inline, materialize, or transform it depending on the system, version, and query structure.

## 3. Correlated and Uncorrelated Subqueries

### 3.1. Uncorrelated Subquery

An *uncorrelated subquery* does not reference columns from the outer query.

For example:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > (
    SELECT AVG(salary)
    FROM employees
);
```

The inner query reads only the `employees` table to compute the average. It does not depend on individual rows of the outer query.

Logically, the inner query's result can be determined independently. The DBMS may precompute, materialize, inline, or choose another execution method as long as the result is preserved. Do not assume it always runs exactly once; inspect the plan and the DBMS's contract.

### 3.2. Correlated Subquery

A *correlated subquery* references one or more columns from the outer query.

For example, finding employees whose salary is higher than the average salary of their own department:

```sql
SELECT
    e.employee_id,
    e.full_name,
    e.department_id,
    e.salary
FROM employees AS e
WHERE e.salary > (
    SELECT AVG(e2.salary)
    FROM employees AS e2
    WHERE e2.department_id = e.department_id
);
```

The condition `e2.department_id = e.department_id` uses the outer query's alias `e`. The inner query's result depends on the department of the employee currently being evaluated.

Simple logical reading:

1. Consider an employee in the outer query.
2. Find the average salary of the corresponding department.
3. Compare the employee's salary with that average.
4. Keep the employee if the condition holds.

This is a semantic interpretation to help readers understand the query. It does not claim the DBMS must execute the subquery independently once per row. The optimizer can transform a correlated query into a `JOIN`, combined aggregation, or another plan.

### 3.3. Name Scope and Aliases

In nested queries, aliases clarify which scope a column belongs to:

```sql
SELECT e.employee_id
FROM employees AS e
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.employee_id = e.employee_id
);
```

- `e.employee_id` belongs to the outer query.
- `o.employee_id` belongs to the inner query.
- The linking condition establishes the relationship between the two query levels.

Use short, clear aliases and always qualify column names with table prefixes when columns share names. This prevents confusion when adding tables or nesting deeper levels.

## 4. EXISTS: Checking Whether Matching Rows Exist

`EXISTS` is a condition that is true when the subquery returns at least one row. It expresses the existential quantifier in logic:

```text
EXISTS(subquery) = TRUE
if the subquery has at least one row
```

Example: finding customers who have ever placed an order:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

The inner query searches for orders belonging to the customer under consideration. If at least one matching order exists, `EXISTS` is `TRUE` and the customer is retained.

### 4.1. Why Is SELECT 1 Commonly Written?

In `EXISTS`, what matters is whether the subquery returns any row. Values in the `SELECT` list are not used to produce result data for the outer query.

The following forms usually carry the same meaning for `EXISTS`:

```sql
EXISTS (SELECT 1 FROM orders o WHERE ...)
EXISTS (SELECT * FROM orders o WHERE ...)
EXISTS (SELECT NULL FROM orders o WHERE ...)
```

Even `SELECT NULL` can make `EXISTS` true if the query returns a row. Writing `SELECT 1` is a readable convention emphasizing that we are only testing existence.

### 4.2. EXISTS Does Not Multiply Outer Rows

Suppose a customer has 20 orders. The `EXISTS` query above still returns one row for that customer, provided the outer query has one row for that customer.

If replaced with `JOIN`:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

a customer with 20 orders can appear 20 times. `JOIN` pairs matching rows; `EXISTS` merely checks whether at least one matching row exists.

When the goal is filtering customers by the existence of orders, `EXISTS` usually expresses intent better and avoids needing `DISTINCT` to remove duplicates introduced by `JOIN`.

### 4.3. EXISTS and Multi-Level Conditions

Existence conditions can be nested:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND EXISTS (
          SELECT 1
          FROM order_items AS i
          WHERE i.order_id = o.order_id
            AND i.quantity > 10
      )
);
```

The query selects customers who have an order containing at least one item with a quantity greater than 10.

When nesting multiple levels, keep aliases and linking conditions clear. If the query becomes hard to read, a CTE or another query structure can clarify each intermediate relation.

## 5. NOT EXISTS: Checking That No Matching Rows Exist

`NOT EXISTS` is true when the subquery returns zero rows.

Example: finding customers who have never placed an order:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

This expresses an anti-join: retain an outer row if there is no corresponding inner row.

### 5.1. The Linking Condition Determines Meaning

If the linking condition is omitted:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders
);
```

the subquery checks the entire `orders` table. If `orders` contains at least one row, `NOT EXISTS` is `FALSE` for every customer. If `orders` is empty, every customer is retained.

This is not the "customers who have not placed orders" query. To check per customer, link by key:

```sql
WHERE o.customer_id = c.customer_id
```

### 5.2. NOT EXISTS vs. NOT IN When NULL Is Present

A common bug is using `NOT IN` when the subquery can return `NULL`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
```

If the inner value set contains `NULL`, the `NOT IN` expression can evaluate to `UNKNOWN` for non-matching IDs. `WHERE` keeps only rows evaluating to `TRUE`, so the result can unexpectedly be empty or miss rows.

`NOT EXISTS` is usually easier to reason about:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

However, explicitly determine how to handle cases where `c.customer_id` itself is `NULL`. With ordinary equality, `NULL` does not equal `NULL`. If business logic considers two `NULL`s equivalent, use a null-safe comparison supported by the DBMS.

## 6. IN, ANY, SOME, and ALL

### 6.1. IN: Whether a Value Belongs to a Result Set

```sql
SELECT employee_id, full_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM departments
    WHERE city = 'Da Nang'
);
```

`IN` checks whether the outer query's value equals one of the values in the inner query. A subquery used with `IN` usually returns a single column and possibly multiple rows.

`IN` fits when the business condition is membership in a set of values.

### 6.2. ANY and SOME

`ANY` is true if the comparison holds for at least one value in the inner set. `SOME` is a synonym supported by SQL in many DBMSs.

Example: finding employees earning more than at least one employee in department 20:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > ANY (
    SELECT salary
    FROM employees
    WHERE department_id = 20
);
```

The condition is conceptually equivalent to having at least one value in the subset smaller than the outer employee's salary.

### 6.3. ALL

`ALL` is true if the comparison holds for every value in the inner set.

Example: finding employees earning more than all employees in department 20:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE salary > ALL (
    SELECT salary
    FROM employees
    WHERE department_id = 20
);
```

We can read them as:

- `> ANY`: greater than at least one value.
- `> ALL`: greater than every value.

Do not confuse `> ALL` with `> ANY`. The two conditions can yield very different results.

### 6.4. Empty Sets and NULL Values

With an empty subset:

- `x = ANY (empty set)` is `FALSE`.
- `x = ALL (empty set)` is `TRUE`.

This follows from existential and universal quantifiers: no element makes the condition true for `ANY`; no element violates the condition for `ALL`.

If the subset contains `NULL`, the result can be `UNKNOWN` when no comparison decides the outcome. This affects `WHERE` because `UNKNOWN` is not retained like `TRUE`.

Therefore, when using `IN`, `NOT IN`, `ANY`, or `ALL`, check:

- Can the subset be empty?
- Can the returned column contain `NULL`?
- Can the outer query value be `NULL`?
- Does an `UNKNOWN` outcome match business requirements?

## 7. Subqueries in Different Positions of an SQL Statement

### 7.1. In WHERE

`WHERE` often uses subqueries to filter by value sets, aggregate values, or existence:

```sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE p.price > (
    SELECT AVG(price)
    FROM products
);
```

This is a scalar subquery used inside a comparison expression.

### 7.2. In SELECT

A scalar subquery can produce a computed column:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c;
```

The correlated subquery counts orders per customer. This notation is intuitive, though if the number of customers is large, inspect the execution plan and consider aggregating first and then joining if appropriate.

### 7.3. In FROM

A table subquery creates an intermediate data source:

```sql
SELECT d.department_id, d.employee_count
FROM (
    SELECT department_id, COUNT(*) AS employee_count
    FROM employees
    GROUP BY department_id
) AS d
WHERE d.employee_count >= 10;
```

The inner query creates a relation aggregated by department; the outer query filters that relation.

### 7.4. In HAVING

A subquery can compare group results against another value or result set:

```sql
SELECT department_id, AVG(salary) AS avg_salary
FROM employees
GROUP BY department_id
HAVING AVG(salary) > (
    SELECT AVG(salary)
    FROM employees
);
```

The query retains departments whose average salary exceeds the company-wide average.

### 7.5. In DML Expressions

Subqueries can also supply values or conditions for `UPDATE` and `DELETE`:

```sql
UPDATE products
SET price = price * 1.05
WHERE category_id IN (
    SELECT category_id
    FROM categories
    WHERE category_name = 'Accessories'
);
```

The statement updates prices for products in the `Accessories` category. With DML, confirm the scope of affected rows and verify results within a transaction following the system's safety workflow.

## 8. Derived Tables, CTEs, and LATERAL

Different ways of organizing subqueries have different dependency capabilities.

### 8.1. Derived Table

A derived table sits in `FROM` and creates an intermediate relation:

```sql
SELECT x.customer_id, x.total_amount
FROM (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    GROUP BY customer_id
) AS x
WHERE x.total_amount > 100000000;
```

It is useful when computing a result set and then querying further over that set.

### 8.2. CTE

A CTE names a subquery:

```sql
WITH customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount > 100000000;
```

CTEs clarify logical structure and can be referenced multiple times in the statement. However, CTEs are not guaranteed to materialize; optimization behavior depends on the DBMS.

### 8.3. LATERAL and APPLY

An ordinary derived table in `FROM` is not always allowed to reference tables appearing before it. Some DBMSs support `LATERAL` or equivalent syntax to let a subquery in `FROM` reference rows from preceding sources.

Example with `LATERAL` syntax:

```sql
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
    FETCH FIRST 1 ROW ONLY
) AS recent ON TRUE;
```

The subquery finds the newest order for each customer. `LATERAL` syntax is supported in several DBMSs; SQL Server provides `CROSS APPLY` and `OUTER APPLY` for similar needs. Row-limiting syntax and join style depend on the DBMS.

`LATERAL` is helpful when a data source in `FROM` must be computed per row of a preceding source. Verify target DBMS support and execution plans.

## 9. Relationships Between Outer and Inner Queries

A nested query can have one of the following relationships:

| Relationship | Characteristic | Example |
|---|---|---|
| Uncorrelated | Inner query uses no outer query columns | Comparing against company-wide `AVG` |
| Correlated | Inner query references an outer query alias | Computing `AVG` for each employee's department |
| Existence | Outer query only checks whether matching rows exist | `EXISTS` orders for customer |
| Negated existence | Outer query requires no matching rows exist | `NOT EXISTS` orders |
| Intermediate relation | Inner query returns a table for the outer query | Derived table or CTE |
| Row-dependent in `FROM` | Later source references earlier source | `LATERAL` or `APPLY` |

Correlation is part of the semantics. It lets the inner query use data from the outer scope. However, how the engine executes it can differ from how we interpret the SQL statement.

For example, a correlated `EXISTS` can be transformed into a semi-join. A correlated `NOT EXISTS` can be transformed into an anti-semi-join. A scalar subquery can be decorrelated into a `JOIN` with aggregation. These transformations can allow the engine to process many rows more efficiently.

## 10. How the Engine Processes and Optimizes Subqueries

### 10.1. Logical Interpretation Does Not Mean Level-by-Level Sequential Execution

When reading SQL, we often imagine the outer query running and invoking the inner query for each row. This is a useful logical mental model for correlated subqueries, not necessarily the physical plan.

The DBMS can:

- Precompute an uncorrelated subquery.
- Convert `IN` or `EXISTS` into a semi-join.
- Convert `NOT EXISTS` into an anti-join.
- Convert a scalar subquery into a `JOIN` with aggregation.
- Push filter conditions down closer to the data source.
- Materialize intermediate results or inline the subquery.
- Use indexes to test existence faster.

The optimizer is permitted to transform only when observable semantics are preserved, including `NULL`s, row counts, aggregations, and other conditions.

### 10.2. Semi-Join and Anti-Semi-Join

A semi-join retains a row from the outer side if at least one matching row exists on the inner side. It does not multiply outer rows by the count of matching rows.

That is the meaning of `EXISTS`:

```text
Outer row
   |
   +-- At least one matching inner row? -- Yes --> Keep outer row
                                      |
                                      No --> Exclude outer row
```

An anti-semi-join retains an outer row when no matching row exists. That is the meaning of `NOT EXISTS`.

Operator names in execution plans vary by DBMS, yet this concept helps read plans and understand why `EXISTS` differs from a regular `JOIN`.

### 10.3. Indexes and Correlation Conditions

With the query:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

an index on `orders(customer_id)` can help locate matching orders. However, an index does not guarantee the query is fast in every case. Effectiveness also depends on customer count, order count, selectivity, data distribution, statistics, and the execution plan.

If a correlated subquery has to probe repeatedly without an efficient access path, cost can be high. The optimizer may pick a hash semi-join or another strategy instead of per-row lookup.

### 10.4. Scalar Subqueries and Multi-Row Errors

A scalar subquery enforces a constraint of at most one row. If the inner query can return multiple rows, the DBMS typically throws a runtime error.

Resolve this according to the true intent:

- Use an aggregate if one summarized value is needed.
- Use `IN`/`ANY`/`ALL` if comparing against multiple values.
- Use `EXISTS` if only checking whether a matching record exists.
- Pick one row by deterministic order if business logic asks for the latest or highest-priority record.

Do not use aggregates or `LIMIT` to mask data bugs when business rules truly require uniqueness. If a key is supposed to be unique, inspect data constraints.

## 11. Testing Subqueries

Testing subqueries requires verifying both the inner query result and how it affects the outer query.

### 11.1. Testing Scalar Subquery Row Counts

Create cases where:

- The inner query returns exactly one row.
- The inner query returns zero rows.
- The inner query returns multiple rows.
- Aggregation runs on an empty set.
- Duplicates appear in a column assumed to be unique.

Verify that `NULL` values or multi-row errors behave as expected.

### 11.2. Testing Correlated Subqueries

Use outer rows that have:

- Multiple related rows.
- Zero related rows.
- One related row.
- A `NULL` key.
- Duplicate keys or broken referential data.

Ensure the subquery references the right alias and linking key.

### 11.3. Testing EXISTS and NOT EXISTS

Create data with and without matching records. Test:

- One outer row matching one inner row.
- One outer row matching multiple inner rows.
- Zero inner rows.
- Inner rows with `NULL` in columns not used by the condition.
- Nullable linking keys.

Confirm `EXISTS` does not multiply outer rows and `NOT EXISTS` keeps the right rows lacking matches.

### 11.4. Testing IN, NOT IN, ANY, and ALL

Test subsets that:

- Have a single value.
- Have multiple values.
- Are empty.
- Contain `NULL`.
- Contain duplicates.
- Have incompatible types.

Compare results against SQL's three-valued truth table: `TRUE`, `FALSE`, and `UNKNOWN`.

### 11.5. Comparing Equivalent Forms

When replacing `EXISTS` with `JOIN` or `IN`, compare results on datasets with duplicates and `NULL`s. Use a two-way `EXCEPT` or key-count queries to spot differences; if multiplicity must be preserved, compare occurrence counts as well.

## 12. Common Misconceptions

**"A correlated subquery definitely runs once per outer row."** False. That is the logical interpretation; the DBMS can decorrelate and rewrite it as a `JOIN` or another strategy.

**"EXISTS requires SELECTing a non-NULL column."** False. `EXISTS` only checks whether rows exist. `SELECT 1` is a readability convention.

**"EXISTS and JOIN are always equivalent."** False. `JOIN` can multiply outer rows; `EXISTS` only retains or excludes outer rows based on existence.

**"NOT IN and NOT EXISTS always yield the same result."** False when `NULL`s are present or when different multiplicities must be preserved.

**"A scalar subquery always returns a value."** False. It can return `NULL` on empty sets and fail if multiple rows are returned.

**"IN deduplicates the outer result."** False. `IN` is a filter predicate. If the outer query has multiple identical rows, those rows can still be retained.

**"CTEs are always stored as temporary tables."** False. A CTE is a named query expression; the DBMS may inline or materialize it depending on the system.

**"Deeper subquery nesting is more declarative."** False. Declarativity comes from describing relationships and outcomes. Excessive nesting can make queries hard to read and hard to optimize.

## 13. Process for Choosing How to Express Relationships Between Queries

When writing a query with subqueries, determine:

1. **Need a single value or a set of values?** Use a scalar subquery for one value; `IN`, `ANY`, or `ALL` for multiple values.
2. **Only need to know whether rows exist?** Use `EXISTS`.
3. **Need to know no matching rows exist?** Use `NOT EXISTS` and clarify `NULL` handling.
4. **Does the inner query depend on outer rows?** If so, define aliases and correlation conditions clearly.
5. **Does the inner result need to act like a table?** Use a derived table or CTE.
6. **Need to reference preceding rows in `FROM`?** Check support for `LATERAL` or `APPLY`.
7. **Risk of multiple rows in a scalar subquery?** Check uniqueness or choose the right operator.
8. **Are there `NULL`s and duplicate rows?** Test under SQL three-valued logic and bag semantics.
9. **How does the engine execute it?** Read `EXPLAIN`, check semi-joins, anti-joins, scans, index access, and estimated row counts.
10. **Can it be simplified while preserving semantics?** Replace with `JOIN`, CTE, or another form only after testing results.

## Conclusion

Subqueries allow one SQL statement to use another query's result as a single value, a set of values, or an intermediate relation. The relationship between outer and inner queries can be independent or correlated; the inner query can supply data or simply answer an existence question.

`EXISTS` and `NOT EXISTS` are especially useful for testing the presence or absence of related records. `IN`, `ANY`, and `ALL` express set membership or quantified checks over value sets. Scalar subqueries suit expressions needing a single value, while derived tables and CTEs organize intermediate relations.

When designing queries, determine the right result shape, correlation conditions, possible row counts, and how `NULL` affects the logic. Then test edge-case data and inspect execution plans. A DBMS can transform subqueries into `JOIN`s or other strategies, yet every optimization must preserve the semantics described by the SQL statement.
