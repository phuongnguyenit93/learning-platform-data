# Scalar Subqueries and the At-Most-One-Row Requirement in SQL

In SQL, a *subquery* is a `SELECT` statement nested inside another SQL statement. When a subquery is used in a position **where a single value is required**, it is called a **scalar subquery**. For example, you can compare an employee's salary against the company-wide average salary, look up a department name from an ID, or include a customer's latest order ID in a result column.

The most important point of this lesson is the cardinality contract: **a scalar subquery must produce exactly one column and at most one row**. One row yields one value; zero rows are typically represented as SQL `NULL`; more than one row typically raises an error in DBMSs such as PostgreSQL, MySQL, SQL Server, and Oracle. SQLite behaves differently and requires special attention.

This lesson belongs to the **Subqueries** topic in Database SQL, focusing on how to recognize scalar positions, distinguish them from multi-row subqueries, handle 0/1/many-row cases, and choose appropriately among `UNIQUE`, aggregate functions, `LIMIT 1`/`TOP 1`, `JOIN`, `IN`, and `EXISTS` according to the business requirement.

> The complete examples use **PostgreSQL**. The dialect comparison section introduces several notable differences in MySQL/MariaDB, SQL Server, Oracle, and SQLite; you should adjust data type names, row-limiting syntax, and error handling mechanisms for your specific DBMS version.

## 1. A Single Value Differs from a Row and a Set of Rows

Consider three result shapes:

```text
A single value:
    1500

A single row with multiple columns:
    (employee_id = 3, salary = 1800)

A set with multiple rows:
    1000
    1200
    1200
```

In a scalar position such as `salary > (...)`, SQL expects the parenthesized expression to evaluate to **a single value**, not a set of salaries. The syntax:

```sql
SELECT (
    SELECT some_column
    FROM some_table
    WHERE ...
) AS one_value;
```

shows a subquery used as an expression in the `SELECT` list. To satisfy the scalar requirement, the subquery must have **one result column** and **at most one row**.

Distinguish the cases below:

| What the subquery produces | Result in a scalar position in PostgreSQL and many DBMSs | Meaning |
|---|---|---|
| **1 column × 1 row** | Value of the single cell, which may be `NULL` | Valid |
| **1 column × 0 rows** | SQL `NULL` | Valid; no row found |
| **1 column × more than 1 row** | Cardinality violation error | Invalid; no single value exists |
| **More than 1 column** | Subquery shape error in a normal scalar context | Must select a single column or use a different construct |

**SQLite exception:** SQLite allows a multi-row scalar subquery and takes the **first column of the first row** in the query's execution order. It does not raise a cardinality error like PostgreSQL; without an appropriate `ORDER BY`, picking the "first row" has no stable meaning. Therefore, do not generalize SQLite's behavior to assume that scalar subqueries in SQL automatically pick the first row.

### 1.1. A Subquery Is Not a "Take the First Element" Operation

Look at the query:

```sql
SELECT (
    SELECT salary
    FROM employees
) AS one_salary;
```

If the table has multiple employees, this query **is not allowed to arbitrarily pick a salary** in PostgreSQL. The SQL author must answer the business question: do we want **a specific person's salary**, the **highest salary**, the **average**, or **the top person under a sorting rule**? Each intent leads to a different SQL query.

You should not fix a multi-row error by blindly slapping on `LIMIT 1`. That only hides the absence of a rule for choosing a single row.

## 2. Reproducible Demo Data

Create two temporary tables for the PostgreSQL examples:

```sql
CREATE TEMP TABLE demo_departments (
    department_id INTEGER PRIMARY KEY,
    department_name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TEMP TABLE demo_employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(80) NOT NULL,
    department_id INTEGER
        REFERENCES demo_departments(department_id),
    salary NUMERIC(12, 2) NOT NULL
        CHECK (salary >= 0)
);

INSERT INTO demo_departments (department_id, department_name)
VALUES
    (10, 'Sales'),
    (20, 'Engineering'),
    (30, 'Support'),
    (40, 'Research');

INSERT INTO demo_employees
    (employee_id, employee_name, department_id, salary)
VALUES
    (1, 'An',    10, 1000),
    (2, 'Bình',  10, 1200),
    (3, 'Chi',   20, 1800),
    (4, 'Dũng',  20, 1500),
    (5, 'Hà',    20, 2100),
    (6, 'Lan',   30, 1300),
    (7, 'Minh', NULL,  900),
    (8, 'Nam',   10, 1200);
```

Departments table:

| department_id | department_name |
|---:|---|
| 10 | Sales |
| 20 | Engineering |
| 30 | Support |
| 40 | Research |

Employees table:

| employee_id | employee_name | department_id | salary |
|---:|---|---:|---:|
| 1 | An | 10 | 1000 |
| 2 | Bình | 10 | 1200 |
| 3 | Chi | 20 | 1800 |
| 4 | Dũng | 20 | 1500 |
| 5 | Hà | 20 | 2100 |
| 6 | Lan | 30 | 1300 |
| 7 | Minh | `NULL` | 900 |
| 8 | Nam | 10 | 1200 |

The `Research` department has no employees yet. `Sales` has three employees; `Engineering` has three; `Support` has one. The data is chosen to clearly demonstrate **0, 1, and multiple rows** returned by a subquery.

## 3. The Valid Case: The Subquery Returns Only One Row

### 3.1. Looking Up an Attribute by Primary Key

Example of fetching the name of the department with ID 20:

```sql
SELECT (
    SELECT department_name
    FROM demo_departments
    WHERE department_id = 20
) AS requested_department;
-- Engineering
```

`department_id` is a `PRIMARY KEY`, so in any valid table state there cannot be two departments with ID 20. An equality condition on the primary key guarantees **at most one row**, not just because the current sample dataset happens to have no duplicates.

An equality condition on a `UNIQUE NOT NULL` column can also guarantee at most one row, provided the comparison semantics and uniqueness scope match the business rule.

### 3.2. Subquery in WHERE

Requirement: "Find employees belonging to the department named Engineering."

```sql
SELECT employee_id, employee_name, department_id
FROM demo_employees
WHERE department_id = (
    SELECT department_id
    FROM demo_departments
    WHERE department_name = 'Engineering'
)
ORDER BY employee_id;
-- 3, 4, 5
```

Inside, `department_name` is declared `UNIQUE NOT NULL`, so there is at most one `department_id`. The outer query uses that value to filter.

This phrasing works when you expect **a single department with a unique name**. If department names are allowed to repeat across branches, filtering by name alone is no longer enough; you must include the scope (for example `tenant_id`), use a composite unique key, or change the query form.

### 3.3. Zero Rows: The Scalar Result Is NULL

```sql
SELECT (
    SELECT department_name
    FROM demo_departments
    WHERE department_id = 999
) AS missing_department;
-- NULL
```

Here the subquery finds no rows. The scalar expression returns **SQL `NULL`**; it does not default to an empty string, 0, or a "not found" error. If the business requirement needs a not-found warning, the application must check the result or write an appropriate SQL rule.

Compare this inside `WHERE`:

```sql
SELECT employee_id, employee_name
FROM demo_employees
WHERE department_id = (
    SELECT department_id
    FROM demo_departments
    WHERE department_name = 'Unknown'
);
```

Because the subquery returns zero rows, the right-hand side is `NULL`. The comparison `department_id = NULL` evaluates to logical **UNKNOWN**, not `TRUE`; therefore, the outer query selects no rows.

In particular, **0 rows from a scalar subquery** is not the same as "one row with value 0". Using `COALESCE(subquery, 0)` is only valid when 0 is a meaningful fallback value in the business domain.

## 4. The Multi-Row Error: The Most Common Cause

Now try fetching the salary of employees in the Sales department:

```sql
-- PostgreSQL: error because Sales has three employees.
SELECT (
    SELECT salary
    FROM demo_employees
    WHERE department_id = 10
) AS sales_salary;
```

The inner query returns three rows: `1000`, `1200`, and `1200`. PostgreSQL reports an error along the lines of:

```text
more than one row returned by a subquery used as an expression
```

Rows that share the same salary `1200` are still **two rows**. The scalar requirement is not determined by "whether the values look identical," but by the number of rows produced by the subquery.

### 4.1. DISTINCT Does Not Guarantee One Row by Itself

```sql
SELECT (
    SELECT DISTINCT salary
    FROM demo_employees
    WHERE department_id = 10
) AS salary;
```

Sales has two distinct salaries, `1000` and `1200`. `DISTINCT` removes the duplicate `1200`, leaving **two rows**, so the scalar subquery still fails.

Only when data and constraints genuinely guarantee a single value in every valid state will `DISTINCT` avoid exceeding one row. Never rely on coincidental data or test datasets in place of a business constraint.

### 4.2. ORDER BY Does Not Solve the Row-Count Requirement

```sql
-- Still returns multiple rows inside.
SELECT (
    SELECT salary
    FROM demo_employees
    WHERE department_id = 10
    ORDER BY salary DESC
) AS salary;
```

`ORDER BY` only sorts rows; **it does not reduce the row count from three to one**. If you want the top person, you need a rule to pick **one row** using an appropriate row-limiting clause and tie-breaker; if you want the highest salary, use `MAX`.

### 4.3. Two Columns Cannot Become a Normal Scalar Value

```sql
-- PostgreSQL: error because the subquery returns more than one column.
SELECT (
    SELECT employee_id, employee_name
    FROM demo_employees
    WHERE employee_id = 3
) AS employee_value;
```

Even though `employee_id = 3` returns only one **row**, the subquery has **two columns**, not a single value. You can select one column or use a `JOIN` when multiple attributes are needed. Some DBMSs have row constructors or composite types in specialized contexts; do not confuse those specialized syntaxes with a single-column scalar subquery.

## 5. Choosing the Fix Based on the Business Question

There is no single SQL trick to "fix a subquery returning multiple rows" while always preserving the intended meaning. Choose based on the actual goal:

| The real question | Appropriate way to write it |
|---|---|
| "What is the name of department ID 20?" | Subquery by `PRIMARY KEY`/`UNIQUE` |
| "What is the **highest** salary in Sales?" | `MAX(salary)` |
| "What is the **average** salary in Sales?" | `AVG(salary)` |
| "**Is there** any employee in Sales?" | `EXISTS` |
| "Is this employee's ID in a **selected set of IDs**?" | `IN (subquery)` or `EXISTS` |
| "Is the employee's salary higher than **all** salaries in Sales?" | `> ALL (subquery)` if that is truly what the business wants |
| "What is the **latest** record by date, then ID?" | `ORDER BY ... LIMIT 1`/`TOP 1`/`FETCH FIRST` per DBMS |
| "How do I fetch multiple attributes of matching records?" | `JOIN`, `LATERAL`/`APPLY`, or another structured query |
| "There are duplicate records, but the business allows only one?" | Define the key, apply `UNIQUE`/`PRIMARY KEY`, and clean up duplicates |

Each option answers a different question. `MAX` may be the right choice for "the highest amount" but wrong for "the first person's salary"; `LIMIT 1` can pick one row, yet it does not substitute for a unique business identifier.

## 6. Aggregate Functions Guarantee One Row Without GROUP BY

One of the most natural ways to produce a scalar value is to use an **aggregate function** over the entire filtered row set **without `GROUP BY`**.

```sql
SELECT
    (SELECT MAX(salary)
     FROM demo_employees
     WHERE department_id = 10) AS max_sales_salary,

    (SELECT AVG(salary)
     FROM demo_employees
     WHERE department_id = 10) AS avg_sales_salary,

    (SELECT COUNT(*)
     FROM demo_employees
     WHERE department_id = 10) AS sales_employee_count;
```

Result:

| max_sales_salary | avg_sales_salary | sales_employee_count |
|---:|---:|---:|
| 1200 | 1133.333... | 3 |

For `AVG` on `NUMERIC`, the exact number of decimal places displayed depends on the DBMS and query tool. The key point is that each aggregate query **without `GROUP BY`** produces **one row**.

### 6.1. When There Are No Input Rows

```sql
SELECT
    (SELECT COUNT(*)
     FROM demo_employees
     WHERE department_id = 40) AS research_count,

    (SELECT AVG(salary)
     FROM demo_employees
     WHERE department_id = 40) AS research_average,

    (SELECT MAX(salary)
     FROM demo_employees
     WHERE department_id = 40) AS research_max;
```

`Research` has no employees yet. Result:

| research_count | research_average | research_max |
|---:|---|---|
| 0 | `NULL` | `NULL` |

This is a subtle distinction:

- `SELECT salary ... WHERE department_id = 40` **returns zero rows**, which becomes `NULL` in a scalar position.
- `SELECT COUNT(*) ... WHERE department_id = 40` **returns one row containing 0**.
- `SELECT AVG(salary) ...` or `MAX(salary) ...` **returns one row containing `NULL`** when there are no values to compute over.

At the outer level, both "zero rows" and "one row containing `NULL`" appear as scalar `NULL`, but their query semantics and testability differ.

### 6.2. GROUP BY Can Break the One-Row Guarantee

Compare two queries:

```sql
-- One company-wide average.
SELECT (
    SELECT AVG(salary)
    FROM demo_employees
) AS company_avg_salary;
-- 1375

-- Multiple department groups: invalid in a scalar context.
SELECT (
    SELECT AVG(salary)
    FROM demo_employees
    GROUP BY department_id
) AS avg_by_department;
```

The second query has multiple groups (including the `department_id IS NULL` group), so it can return multiple rows and fail. **Simply having `AVG`/`MAX`/`COUNT` does not make a scalar subquery safe**; you must inspect the entire `GROUP BY`, `HAVING`, `DISTINCT`, and filter conditions.

If `GROUP BY` is on a single key already constrained by a correlation predicate, the number of groups can be 0 or 1; however, if the goal is to aggregate for a single key, you usually do not need `GROUP BY` inside the scalar subquery at all.

## 7. Uncorrelated Subqueries: Sharing a Single Value

An **uncorrelated subquery** does not reference any column from the outer SQL statement. It can supply a shared threshold for many outer rows.

Example: "Find employees whose salary is higher than the company-wide average."

```sql
SELECT employee_id, employee_name, salary
FROM demo_employees
WHERE salary > (
    SELECT AVG(salary)
    FROM demo_employees
)
ORDER BY employee_id;
```

Total salary in the sample data is `11000` across 8 employees, so the average is `1375`. Employees earning more than the average are:

| employee_id | employee_name | salary |
|---:|---|---:|
| 3 | Chi | 1800 |
| 4 | Dũng | 1500 |
| 5 | Hà | 2100 |

`AVG(salary)` has no `GROUP BY`, so it returns a single value. Logically, every outer row is compared against the same threshold `1375`.

Do not assume the DBMS physically executes the subquery exactly once: the optimizer may transform or evaluate it according to its own plan. What is guaranteed is the **logical result** of the query, not a specific physical invocation count.

### 7.1. Placing a Scalar Subquery in SELECT

```sql
SELECT
    employee_id,
    employee_name,
    salary,
    (SELECT AVG(salary) FROM demo_employees) AS company_avg_salary
FROM demo_employees
ORDER BY employee_id;
```

Each employee row gets an extra column with the company-wide average. Appearing across multiple output rows does not mean the subquery produces multiple values per evaluation; it remains a scalar expression evaluated for each row's position.

If the output needs multiple shared metrics such as total headcount, highest salary, and average salary, you can compute them once structurally using a CTE and `CROSS JOIN` the aggregated row:

```sql
WITH company_stats AS (
    SELECT
        COUNT(*) AS employee_count,
        AVG(salary) AS average_salary,
        MAX(salary) AS highest_salary
    FROM demo_employees
)
SELECT
    e.employee_id,
    e.employee_name,
    s.employee_count,
    s.average_salary,
    s.highest_salary
FROM demo_employees AS e
CROSS JOIN company_stats AS s
ORDER BY e.employee_id;
```

This CTE returns one row because it aggregates without `GROUP BY`; `CROSS JOIN` with a single row does not multiply the employee rows. This clearly expresses sharing the metrics, though actual performance still depends on DBMS optimization.

## 8. Correlated Subqueries: Values Dependent on the Outer Row

A **correlated subquery** references at least one value from the current row of the outer query.

Example: "For each department, count its employees and compute its average salary."

```sql
SELECT
    d.department_id,
    d.department_name,
    (
        SELECT COUNT(*)
        FROM demo_employees AS e
        WHERE e.department_id = d.department_id
    ) AS employee_count,
    (
        SELECT AVG(e.salary)
        FROM demo_employees AS e
        WHERE e.department_id = d.department_id
    ) AS average_salary
FROM demo_departments AS d
ORDER BY d.department_id;
```

Result:

| department_id | department_name | employee_count | average_salary |
|---:|---|---:|---:|
| 10 | Sales | 3 | 1133.333... |
| 20 | Engineering | 3 | 1800 |
| 30 | Support | 1 | 1300 |
| 40 | Research | 0 | `NULL` |

Here `d.department_id` is a column **from the outer query**, referenced inside the subquery's filter. Each department has a matching set of employees; `COUNT(*)` and `AVG(e.salary)` have no `GROUP BY`, so each evaluation for a department key yields a single scalar value.

### 8.1. Reading Alias Scopes

```sql
SELECT d.department_name,
       (
           SELECT AVG(e.salary)
           FROM demo_employees AS e
           WHERE e.department_id = d.department_id
       ) AS dept_avg
FROM demo_departments AS d;
```

- `d`: alias of the **outer** departments table.
- `e`: alias of the **inner** employees table.
- `e.department_id = d.department_id`: predicate linking the two scopes.
- `AVG(e.salary)`: reduces multiple salaries of **one department** to a single value.

If you forget the correlation predicate—for instance writing `SELECT AVG(e.salary) FROM demo_employees e`—every department receives the **company-wide average**, not its own average. The query still runs and looks syntactically valid while returning wrong business results.

### 8.2. Filtering Each Employee Against Their Department Average

```sql
SELECT
    e.employee_id,
    e.employee_name,
    e.department_id,
    e.salary
FROM demo_employees AS e
WHERE e.salary > (
    SELECT AVG(x.salary)
    FROM demo_employees AS x
    WHERE x.department_id = e.department_id
)
ORDER BY e.employee_id;
```

Result: IDs **2 (Bình)**, **5 (Hà)**, and **8 (Nam)**.

- Sales has an average of about `1133.33`, so the two employees earning 1200 are higher.
- Engineering has an average of 1800, so only 2100 is higher.
- Support has one employee earning the average 1300, so they are not selected.
- Employee ID 7 has `department_id NULL`. The condition `x.department_id = NULL` inside the subquery matches no rows, `AVG` returns `NULL`, and `900 > NULL` evaluates to `UNKNOWN`, so ID 7 is not selected.

If the application wants unassigned employees compared against a general benchmark, you must write an explicit **business rule** instead of implicitly treating `NULL` as a normal department.

### 8.3. Do Not Equate "Correlated" with "Guaranteed to Run N Times"

Logically, a correlated subquery is evaluated in the context of each outer row. However, the optimizer may *decorrelate* it (rewriting it into a JOIN/aggregation), memoize results for repeated keys, or use another execution strategy. Do not guess complexity purely from seeing correlated syntax; check `EXPLAIN` on your actual DBMS and data.

## 9. When to Use IN, EXISTS, or ANY/ALL Instead of a Scalar Subquery

A common mistake is writing `= (SELECT ...)` when the real question involves **a set of values**.

### 9.1. `IN`: Does a Value Belong to the Result Set?

Requirement: "Find employees in **departments named Sales or Support**."

```sql
-- Invalid: the subquery returns two departments.
SELECT employee_id
FROM demo_employees
WHERE department_id = (
    SELECT department_id
    FROM demo_departments
    WHERE department_name IN ('Sales', 'Support')
);
```

You must use a set operator:

```sql
SELECT employee_id, employee_name, department_id
FROM demo_employees
WHERE department_id IN (
    SELECT department_id
    FROM demo_departments
    WHERE department_name IN ('Sales', 'Support')
)
ORDER BY employee_id;
-- 1, 2, 6, 8
```

`IN` accepts a multi-row set of values; there is no "at most one row" scalar restriction on the right-hand side. The right-hand side must match the column count of the comparison (here, one column `department_id`).

### 9.2. `EXISTS`: Is There at Least One Matching Row?

Requirement: "List departments that have employees."

```sql
SELECT d.department_id, d.department_name
FROM demo_departments AS d
WHERE EXISTS (
    SELECT 1
    FROM demo_employees AS e
    WHERE e.department_id = d.department_id
)
ORDER BY d.department_id;
-- 10, 20, 30
```

`EXISTS` checks whether the subquery returns **at least one row**. It does not need a single value and does not care what arithmetic meaning `SELECT 1` has. `EXISTS` also works cleanly when matched rows contain `NULL` in selected columns, because row existence is all that decides the predicate.

If the question is "has no employees," use `NOT EXISTS`:

```sql
SELECT d.department_id, d.department_name
FROM demo_departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_employees AS e
    WHERE e.department_id = d.department_id
);
-- 40, Research
```

### 9.3. `ANY` and `ALL`: Comparing Against Multiple Values

Requirement: "Employees whose salary is greater than **every salary in Sales**."

```sql
SELECT employee_id, employee_name, salary
FROM demo_employees
WHERE salary > ALL (
    SELECT salary
    FROM demo_employees
    WHERE department_id = 10
)
ORDER BY employee_id;
-- 3, 4, 5, 6
```

The highest salary in Sales is 1200; employees earning above 1200 (IDs 3, 4, 5, 6) satisfy the condition. Because `salary` is `NOT NULL` in the sample data and Sales is non-empty, `> ALL` produces the same result here as comparing greater than Sales's `MAX(salary)`.

However, `ALL` has specific **empty-set and `NULL` semantics**: comparing against an empty set evaluates to `TRUE` under universal quantification, whereas `> (SELECT MAX(...) ... on an empty set)` compares against `NULL` and yields `UNKNOWN`. Do not swap these two forms without checking empty sets and missing values.

`> ANY (subquery)` means greater than **at least one** value in the set, not greater than all of them. These operators are not scalar subqueries: they are designed to work on multi-row sets.

### 9.4. Row Count Is Not the Only Existence Check

You could write:

```sql
WHERE (
    SELECT COUNT(*)
    FROM demo_employees AS e
    WHERE e.department_id = d.department_id
) > 0
```

to check whether a department has employees, but `EXISTS` expresses the intent more directly and lets the optimizer stop as soon as it finds one row. Avoid turning every "yes/no existence" problem into a scalar `COUNT` unless you actually need the count.

## 10. When You Want the Latest Row: You Must Define an Ordering

A frequent case is "get the **latest order for each customer**." This is an ordered single-row selection problem, not picking an arbitrary value.

Create standalone data:

```sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES demo_customers(customer_id),
    created_at TIMESTAMP NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
);

INSERT INTO demo_customers (customer_id, customer_name)
VALUES (101, 'An'), (102, 'Bình'), (103, 'Chi');

INSERT INTO demo_orders
    (order_id, customer_id, created_at, total_amount)
VALUES
    (5001, 101, TIMESTAMP '2026-11-10 09:00:00', 400),
    (5002, 101, TIMESTAMP '2026-11-12 11:00:00', 600),
    (5003, 102, TIMESTAMP '2026-11-11 12:00:00', 300),
    (5004, 102, TIMESTAMP '2026-11-11 12:00:00', 700);
```

Customer 101 has latest order 5002. Customer 102 has **two orders with the same timestamp**, so a secondary tie-breaker is required. Customer 103 has no orders yet.

### 10.1. PostgreSQL/MySQL/SQLite: `ORDER BY ... LIMIT 1`

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT o.order_id
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.created_at DESC, o.order_id DESC
        LIMIT 1
    ) AS latest_order_id
FROM demo_customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | latest_order_id |
|---:|---|---:|
| 101 | An | 5002 |
| 102 | Bình | 5004 |
| 103 | Chi | `NULL` |

Here `LIMIT 1` ensures the subquery returns at most one row; `ORDER BY created_at DESC, order_id DESC` specifies **the order with the latest timestamp**, breaking ties by choosing the larger ID. Writing `LIMIT 1` without `ORDER BY` does not guarantee "latest."

**Ordering matters:** if `created_at` can be `NULL`, you must specify where `NULL` ranks according to your DBMS and business rules—for example in PostgreSQL `ORDER BY created_at DESC NULLS LAST, order_id DESC`. In the sample data, `created_at` is `NOT NULL` to keep the focus on row cardinality.

### 10.2. Can `MAX(created_at)` Replace Selecting the Latest Row?

```sql
SELECT
    c.customer_id,
    (
        SELECT MAX(o.created_at)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS latest_time
FROM demo_customers AS c;
```

This query gets the **latest timestamp**, not a unique `order_id` when two orders share the same timestamp like customer 102. If you need a specific single order, you must define a tie-breaker (such as `order_id DESC`) and select that row properly.

Do not write `SELECT MAX(created_at), order_id ...` and assume both come from the same row without proper grouping or query structure. An aggregate metric and a row attribute must be linked logically.

### 10.3. Using `LEFT JOIN LATERAL` When You Need Multiple Columns from the Same Row

A scalar subquery normally returns **one column**. If you want the ID, timestamp, and total amount of the latest order, repeating three scalar subqueries makes the SQL verbose and hard to maintain. PostgreSQL supports `LATERAL`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id AS latest_order_id,
    recent.created_at AS latest_order_time,
    recent.total_amount AS latest_order_amount
FROM demo_customers AS c
LEFT JOIN LATERAL (
    SELECT
        o.order_id,
        o.created_at,
        o.total_amount
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.created_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY c.customer_id;
```

`LATERAL` allows the subquery in `FROM` to reference columns from `c`; `LEFT JOIN` preserves customers with no orders. This returns multiple columns while still yielding at most one latest-order row per customer thanks to `LIMIT 1`.

In SQL Server, the corresponding pattern typically uses `OUTER APPLY` and `TOP (1)`. If you need **all tied orders** rather than forcing a single pick, do not use a single-row limit; consider `RANK`/`DENSE_RANK` or filtering by the maximum timestamp.

## 11. Single-Row Limiting Syntax Across DBMSs

| DBMS | Common syntax when you need one ordered row | Notes |
|---|---|---|
| PostgreSQL | `ORDER BY ... LIMIT 1`; also supports `FETCH FIRST 1 ROW ONLY` | Choose a tie-breaker when sort values can match |
| MySQL / MariaDB | `ORDER BY ... LIMIT 1` | Never rely on physical table order |
| SQLite | `ORDER BY ... LIMIT 1` | Multi-row scalar subqueries have special behavior: taking the first row instead of erroring |
| SQL Server | `SELECT TOP (1) ... ORDER BY ...` | `TOP (1)` goes right after `SELECT` in T-SQL |
| Oracle Database | `ORDER BY ... FETCH FIRST 1 ROW ONLY` in supported versions | Older versions use `ROWNUM`; sort before limiting rows |

Conceptual example fetching `order_id` of a customer's latest order:

**PostgreSQL / MySQL / MariaDB / SQLite**:

```sql
SELECT (
    SELECT order_id
    FROM orders
    WHERE customer_id = 101
    ORDER BY created_at DESC, order_id DESC
    LIMIT 1
) AS latest_order_id;
```

**SQL Server**:

```sql
SELECT (
    SELECT TOP (1) order_id
    FROM dbo.orders
    WHERE customer_id = 101
    ORDER BY created_at DESC, order_id DESC
) AS latest_order_id;
```

**Oracle Database** (versions supporting `FETCH FIRST`):

```sql
SELECT (
    SELECT order_id
    FROM orders
    WHERE customer_id = 101
    ORDER BY created_at DESC, order_id DESC
    FETCH FIRST 1 ROW ONLY
) AS latest_order_id
FROM dual;
```

These examples assume an `orders` table with matching columns exists. They illustrate the **single-row selection dialect**, rather than requiring identical schemas across every engine.

### 11.1. Why `LIMIT 1` Is Not Always the Right Fix

If a query is supposed to look up **one record by a unique business key**, adding `LIMIT 1` only masks the symptom. Suppose two accounts share the same `employee_code` due to a missing `UNIQUE` constraint; `LIMIT 1` silently picks one account. The system might return the wrong identity, grant wrong permissions, or compute from inconsistent data.

The proper fix is to define the uniqueness rule, clean up duplicate data, and add the appropriate `UNIQUE` constraint—not pin an arbitrary row. `LIMIT 1` is appropriate for **top-ranked or latest-item selection** where multiple rows are valid and the selection rule is explicitly defined.

## 12. Scalar Subqueries and NULL: Three Different Cases

Distinguish these three outcomes:

1. **Zero rows found:** the scalar subquery evaluates to `NULL`.
2. **One row found, but the selected column is `NULL`:** the scalar subquery also evaluates to `NULL`.
3. **Multiple rows found:** many DBMSs raise an error; it does not turn into `NULL`.

From the output value's perspective, the first two both look like `NULL`, even though their business meanings can be very different.

Example:

```sql
-- No department 999: zero rows found.
SELECT (
    SELECT department_name
    FROM demo_departments
    WHERE department_id = 999
);

-- Department Research exists, but has no salaries to aggregate:
SELECT (
    SELECT AVG(salary)
    FROM demo_employees
    WHERE department_id = 40
);
```

Both return scalar `NULL`, but for different reasons. If you need to distinguish them, include an existence or row-count metric:

```sql
SELECT
    d.department_id,
    d.department_name,
    (SELECT COUNT(*)
     FROM demo_employees e
     WHERE e.department_id = d.department_id) AS employee_count,
    (SELECT AVG(e.salary)
     FROM demo_employees e
     WHERE e.department_id = d.department_id) AS average_salary
FROM demo_departments d
WHERE d.department_id = 40;
```

The returned row for `Research` has `employee_count = 0` and `average_salary = NULL`. You do not need to turn a missing average into 0, because "no employees yet" has no defined average salary.

### 12.1. COALESCE for a Fallback Value

```sql
SELECT
    d.department_id,
    COALESCE(
        (
            SELECT AVG(e.salary)
            FROM demo_employees e
            WHERE e.department_id = d.department_id
        ),
        0
    ) AS average_salary_or_zero
FROM demo_departments d;
```

`COALESCE` replaces `NULL` with 0 in the output. This can be handy when rendering a chart that requires a number, as long as you understand that 0 is an **output convention**, not the true average of an empty department.

If you need to distinguish presence from absence of data, return `employee_count` or a status flag as well instead of erasing the missing-data signal.

### 12.2. Use `IS NULL` Instead of `= NULL`

```sql
-- Wrong semantics: NULL = NULL evaluates to UNKNOWN.
WHERE (SELECT AVG(salary)
       FROM demo_employees
       WHERE department_id = 40) = NULL

-- Correct when checking for a missing result value.
WHERE (SELECT AVG(salary)
       FROM demo_employees
       WHERE department_id = 40) IS NULL
```

However, if the real question is **"has no employees,"** `NOT EXISTS` or `COUNT(*) = 0` expresses the intent more directly than `AVG(...) IS NULL`, especially when the salary column itself is nullable.

## 13. Scalar Subqueries in UPDATE and INSERT

Scalar subqueries do not appear only in `SELECT` and `WHERE`. They can also supply values for updates and inserts. The **one column, at most one row** contract still applies.

### 13.1. Updating Values from Aggregates

Suppose there is a table storing aggregated metrics per department:

```sql
CREATE TEMP TABLE demo_department_metrics (
    department_id INTEGER PRIMARY KEY
        REFERENCES demo_departments(department_id),
    average_salary NUMERIC(12, 2)
);

INSERT INTO demo_department_metrics (department_id)
SELECT department_id
FROM demo_departments;

UPDATE demo_department_metrics AS m
SET average_salary = (
    SELECT AVG(e.salary)
    FROM demo_employees AS e
    WHERE e.department_id = m.department_id
);
```

Each row `m` is assigned its corresponding average. Because Research has no employees yet, `average_salary` receives `NULL`. That column must allow `NULL`, as defined here, to store the no-data state.

If you replace the subquery with `SELECT e.salary FROM demo_employees e WHERE ...`, departments with multiple employees will fail in PostgreSQL because multiple rows are returned. Putting a scalar subquery inside `UPDATE` **does not bypass the cardinality rule**.

### 13.2. INSERT with a Subquery Result

```sql
-- Example assuming table department_labels exists with columns name and dept_id.
INSERT INTO department_labels (dept_id, name)
VALUES (
    20,
    (
        SELECT department_name
        FROM demo_departments
        WHERE department_id = 20
    )
);
```

The primary-key subquery returns `Engineering`. Note that this SQL assumes `department_labels` already exists. If the department is not found, the scalar subquery returns `NULL`; a `NOT NULL` target column will reject the insert. If a record without a department cannot be accepted, define how to handle it rather than relying on defaults.

In some cases, `INSERT ... SELECT ...` fits better than `INSERT ... VALUES (subquery)`, especially when you want to insert **only if** a source row exists:

```sql
-- Same assumption that department_labels exists.
INSERT INTO department_labels (dept_id, name)
SELECT department_id, department_name
FROM demo_departments
WHERE department_id = 20;
```

If there is no source row, `INSERT ... SELECT` inserts zero rows, unlike `VALUES (..., scalar_subquery)` which tries to insert a row with `NULL`.

## 14. Scalar Subqueries vs. JOIN: Same Goal, Different Shape

Many scalar subqueries can be rewritten as a `JOIN` when the relationship matches at most one record.

Example of fetching each employee's department name:

**Scalar subquery:**

```sql
SELECT
    e.employee_id,
    e.employee_name,
    (
        SELECT d.department_name
        FROM demo_departments AS d
        WHERE d.department_id = e.department_id
    ) AS department_name
FROM demo_employees AS e
ORDER BY e.employee_id;
```

**LEFT JOIN:**

```sql
SELECT
    e.employee_id,
    e.employee_name,
    d.department_name
FROM demo_employees AS e
LEFT JOIN demo_departments AS d
    ON d.department_id = e.department_id
ORDER BY e.employee_id;
```

Both return the department name for employees with a valid department ID and `NULL` for unassigned employee ID 7. `LEFT JOIN` keeps outer rows; using `INNER JOIN` would drop employees without a department.

### 14.1. JOIN Can Multiply Rows If the Key Is Not Unique

Suppose you join to a secondary table without a unique key. A `LEFT JOIN` can produce **multiple outer rows** for a single original row, whereas the corresponding scalar subquery in PostgreSQL would **raise an error** if multiple rows match. This is an important difference:

- A scalar subquery in a single-value context explicitly states the expectation of **at most one result**.
- A JOIN outputs all matching pairs, so it can **duplicate rows** when one parent row matches many child rows.

Do not mechanically convert a scalar subquery into a JOIN without verifying cardinality and the one-row-per-entity requirement.

### 14.2. Avoid Repeating Multiple Scalar Subqueries for the Same Data

If you need the department name, location, and manager from the same `departments` row, one `JOIN` is usually cleaner and more efficient than three nearly identical scalar subqueries. If the source can have multiple rows and you want one ordered row, consider `LATERAL`/`APPLY` or a window function like `ROW_NUMBER()`.

There is no rule that JOIN is always faster than a scalar subquery; the optimizer can rewrite forms, and single-row vs. multi-row needs differ. What matters first is **correct semantics and avoiding accidental row multiplication**.

## 15. A UNIQUE Constraint Is a Design Guarantee, Not Just a Query Trick

A subquery on a key protected by `UNIQUE`/`PRIMARY KEY` gives a much stronger at-most-one-row guarantee than "testing it once and seeing one row." You must verify the key's scope.

For example, in a multi-tenant system, the same employee code can appear across multiple tenants:

```sql
CREATE TABLE tenant_staff (
    staff_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    employee_code VARCHAR(30) NOT NULL,
    full_name TEXT NOT NULL,
    CONSTRAINT uq_tenant_employee_code
        UNIQUE (tenant_id, employee_code)
);
```

This query:

```sql
SELECT (
    SELECT staff_id
    FROM tenant_staff
    WHERE employee_code = 'E001'
);
```

**is not guaranteed to be scalar**, because different tenants can share `E001`. You must provide the **full composite key**:

```sql
SELECT (
    SELECT staff_id
    FROM tenant_staff
    WHERE tenant_id = 10
      AND employee_code = 'E001'
) AS staff_id;
```

Once both `tenant_id` and `employee_code` are specified, the composite unique constraint guarantees at most one row. If no row matches, the scalar returns `NULL`.

### 15.1. Be Careful with UNIQUE and NULL

In many DBMSs, `UNIQUE` allows multiple `NULL` values. Therefore, a nullable `UNIQUE` column does not by itself guarantee a mandatory unique business identifier. For `col = :value` when `:value` is `NULL`, SQL's three-valued logic also causes standard equality not to match.

If you need a business candidate key that is always defined, consider `NOT NULL` together with `UNIQUE`, while keeping in mind DBMS differences around `NULL`, collations, and trailing spaces.

### 15.2. Do Not Hide Duplicate Data with MIN/MAX or LIMIT When It Is a Bug

Suppose account emails must be unique, yet the data currently contains two accounts with the same email. Adding:

```sql
-- May return one ID while hiding a business duplication bug.
SELECT MIN(account_id)
FROM accounts
WHERE email = 'user@example.test';
```

or:

```sql
SELECT account_id
FROM accounts
WHERE email = 'user@example.test'
ORDER BY account_id
LIMIT 1;
```

does not prove the two accounts represent the same entity. For login or authorization workflows, this can be a severe bug. Detect the duplicates, clean them up, and enforce uniqueness instead of arbitrarily picking one record.

## 16. Performance: Understanding Query Plans and Indexes

### 16.1. Subqueries by Foreign Key or Primary Key

```sql
SELECT
    e.employee_id,
    (
        SELECT d.department_name
        FROM demo_departments AS d
        WHERE d.department_id = e.department_id
    ) AS department_name
FROM demo_employees AS e;
```

If `demo_departments.department_id` is a PK, the DBMS typically has an index suitable for looking up one parent row. For small tables, the optimizer may choose another strategy such as a table scan; there is no guarantee that "every outer row will force an index lookup."

### 16.2. Correlated Multi-Row Subqueries and Large Datasets

A correlated scalar subquery computing `AVG(salary)` per employee can be more expensive than pre-aggregating by department if the DBMS does not decorrelate it well. You can rewrite it as:

```sql
WITH dept_average AS (
    SELECT department_id, AVG(salary) AS avg_salary
    FROM demo_employees
    WHERE department_id IS NOT NULL
    GROUP BY department_id
)
SELECT
    e.employee_id,
    e.employee_name,
    e.salary
FROM demo_employees AS e
JOIN dept_average AS d
  ON d.department_id = e.department_id
WHERE e.salary > d.avg_salary
ORDER BY e.employee_id;
```

This query yields the same IDs **2, 5, 8** as the correlated example in Section 8 on the sample table. Grouping by department is expressed explicitly. On a specific engine, however, the optimizer may already transform the scalar subquery into a similar plan.

### 16.3. Indexing for the "Latest Row"

For the query:

```sql
SELECT o.order_id
FROM demo_orders AS o
WHERE o.customer_id = 101
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 1;
```

in PostgreSQL, you can consider a composite index:

```sql
CREATE INDEX idx_demo_orders_customer_recent
ON demo_orders (customer_id, created_at DESC, order_id DESC);
```

This index can help locate a customer's orders in newest-first order, especially when each customer has many orders. Check existing indexes, table size, write frequency, and the `EXPLAIN` plan before adding one.

### 16.4. Measure Instead of Guessing

In PostgreSQL, you can run:

```sql
EXPLAIN
SELECT e.employee_id, e.employee_name
FROM demo_employees AS e
WHERE e.salary > (
    SELECT AVG(x.salary)
    FROM demo_employees AS x
    WHERE x.department_id = e.department_id
);
```

`EXPLAIN` shows the DBMS's estimated plan. `EXPLAIN ANALYZE` executes the query to measure actual timing, so be cautious in environments with sensitive data, high load, or `UPDATE`/`DELETE` statements. Even though a correlated statement looks repetitive, rely on actual query plans rather than a blanket rule that "subqueries are always slow."

## 17. DBMS Differences When a Subquery Returns Multiple Rows

| DBMS | 0 rows in scalar subquery | > 1 row in scalar subquery | Notes |
|---|---|---|---|
| **PostgreSQL** | `NULL` | Raises error | Common message: *more than one row returned by a subquery used as an expression* |
| **MySQL / MariaDB** | `NULL` | Raises error | Common message: *Subquery returns more than 1 row* |
| **SQL Server** | `NULL` | Raises error | Message like *Subquery returned more than 1 value* |
| **Oracle Database** | `NULL` | Raises error | ORA-01427: *single-row subquery returns more than one row* |
| **SQLite** | `NULL` | No cardinality error; takes the first row | Without deterministic ordering, the selected value can be unpredictable |

Because SQLite allows taking the first row, a query that "seems to work" on SQLite can fail when ported to PostgreSQL or Oracle. The safe approach for cross-DBMS applications is still to **guarantee one column and at most one row via query logic or data constraints**.

Even in SQLite, you must have an explicit `ORDER BY` and single-row limit if the intent is "pick the top-ranked row," and **never use it to hide a unique-identifier rule**.

### 17.1. Errors Happen at Runtime

A syntactically valid scalar subquery that returns multiple rows **is only caught at execution time when data produces multiple rows** on DBMSs that enforce cardinality. Consequently:

- On test data with only one matching row, the query succeeds.
- Once valid records under the current schema are added, the query starts failing.
- Without a unique constraint, the error may surface months into production.

For an "at most one row" requirement, build guarantees from **keys**, **aggregates**, or **ordered selection criteria** rather than relying on current data.

### 17.2. Writing Application Error Handling

A Java/JDBC application should distinguish:

- **Zero rows in a scalar subquery:** SQL can return `NULL` in that result cell; there is no separate "no row" exception for that subquery.
- **Multiple rows where disallowed:** the DBMS may throw a SQL error; the application should log the message and handle it per policy rather than automatically retrying with `LIMIT 1`.
- **Outer query returning zero rows:** this is a separate situation, such as `SELECT ... WHERE condition` matching no rows.

If using an ORM, define how `NULL` maps to reference or optional types; do not force a nullable value into a Java primitive without an explicit policy.

## 18. Common Design Mistakes

| Mistake | Why it causes problems | How to fix it |
|---|---|---|
| Using `= (SELECT ...)` for a set of IDs | Multi-row subquery is not scalar | Use `IN` or `EXISTS` |
| Assuming `SELECT DISTINCT` alone ensures one row | Multiple distinct values may still exist | Prove uniqueness via constraints or change the query |
| Only adding `ORDER BY` to a multi-row scalar subquery | Sorting does not reduce row count | Choose an aggregate or an ordered single-row limit |
| Adding `LIMIT 1` without `ORDER BY` | Selected value is unstable | Define selection criteria and a tie-breaker |
| Using `LIMIT 1` to dodge duplicate business keys | Masks uniqueness violations | Clean up data and enforce `UNIQUE` at the right scope |
| Assuming `COUNT(*)` on an empty set returns `NULL` | Miscounts or misinterprets missing data | `COUNT(*)` without `GROUP BY` returns 0 |
| Assuming `AVG` with `GROUP BY` always yields one row | Multiple groups can exist | Restrict groups or remove `GROUP BY` if appropriate |
| Comparing `= NULL` after a zero-row scalar subquery | Evaluates to `UNKNOWN` | Use `IS NULL` to check for missing values |
| Forgetting the correlation predicate | Uses table-wide metrics for every group | Link outer and inner columns clearly with aliases |
| Omitting part of a composite key | Can match across multiple tenants/branches | Include all columns of the business key |
| Using a scalar subquery to return multiple attributes | Single-value shape does not fit | Use `JOIN`/`LATERAL`/`APPLY` |
| Converting scalar to JOIN while ignoring one-to-many | Multiplies output rows | Check cardinality and pick the right structure |
| Expecting SQLite to fail like PostgreSQL | SQLite may silently take the first row | Enforce proper cardinality regardless of DBMS |
| Guessing runtime from scalar subquery syntax | Optimizer may transform the plan | Inspect `EXPLAIN` and measure on representative data |

## 19. Practice Exercises with Explanations

### Exercise 1. Single Row by Primary Key

**Task:** write a scalar subquery to get the name of the department with `department_id = 30`.

**Answer:**

```sql
SELECT (
    SELECT department_name
    FROM demo_departments
    WHERE department_id = 30
) AS department_name;
-- Support
```

`department_id` is the primary key, so at most one row is returned.

### Exercise 2. Predicting 0 Rows and 3 Rows

**Question:** what do the following two expressions return in PostgreSQL?

```sql
SELECT (
    SELECT salary FROM demo_employees WHERE employee_id = 999
);

SELECT (
    SELECT salary FROM demo_employees WHERE department_id = 10
);
```

**Answer:** the first returns SQL `NULL` because employee 999 does not exist; the second raises an error because Sales has three rows. The two situations are not equivalent.

### Exercise 3. Highest Salary in Sales

**Task:** fix the multi-row query so it returns the **highest salary** in Sales.

**Answer:**

```sql
SELECT (
    SELECT MAX(salary)
    FROM demo_employees
    WHERE department_id = 10
) AS max_sales_salary;
-- 1200
```

`MAX` returns one value over the whole set instead of randomly picking an employee.

### Exercise 4. Employees Earning Above Their Department Average

**Answer:**

```sql
SELECT e.employee_id, e.employee_name
FROM demo_employees e
WHERE e.salary > (
    SELECT AVG(x.salary)
    FROM demo_employees x
    WHERE x.department_id = e.department_id
)
ORDER BY e.employee_id;
-- 2, 5, 8
```

This is a **correlated** scalar subquery because the inner query uses `e.department_id` from the outer query.

### Exercise 5. Set of Multiple Departments

**Task:** select employees in Sales **or** Support without using a JOIN.

**Answer:**

```sql
SELECT employee_id, employee_name
FROM demo_employees
WHERE department_id IN (
    SELECT department_id
    FROM demo_departments
    WHERE department_name IN ('Sales', 'Support')
)
ORDER BY employee_id;
-- 1, 2, 6, 8
```

Do not use `department_id = (SELECT ...)` because the subquery returns two department IDs.

### Exercise 6. Empty Departments

**Task:** return departments that have no employees yet.

**Answer:**

```sql
SELECT d.department_id, d.department_name
FROM demo_departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_employees AS e
    WHERE e.department_id = d.department_id
);
-- 40, Research
```

`NOT EXISTS` answers the existence question directly; there is no need for a scalar subquery returning a salary or ID.

### Exercise 7. Latest Order and Ties

**Task:** get the latest order ID for customer 102, picking the larger ID if timestamps tie.

**PostgreSQL Answer:**

```sql
SELECT (
    SELECT order_id
    FROM demo_orders
    WHERE customer_id = 102
    ORDER BY created_at DESC, order_id DESC
    LIMIT 1
) AS latest_order_id;
-- 5004
```

Without `order_id DESC`, orders 5003 and 5004 share the same `created_at`, leaving no deterministic tie-breaker.

### Exercise 8. Composite Key in a Multi-Tenant System

**Question:** table `tenant_staff` has `UNIQUE(tenant_id, employee_code)`. Does querying only by `employee_code = 'E001'` guarantee a scalar result?

**Answer:** no. The same code can appear across multiple tenants. You must include `tenant_id` or use another globally unique key.

### Exercise 9. Aggregates on an Empty Set

**Question:** why do these two expressions return different results when Research has no employees?

```sql
SELECT
    (SELECT COUNT(*) FROM demo_employees WHERE department_id = 40)
        AS employee_count,
    (SELECT AVG(salary) FROM demo_employees WHERE department_id = 40)
        AS average_salary;
```

**Answer:** `COUNT(*)` returns one row containing 0; `AVG` returns one row containing `NULL` because there are no salaries to average. Both are valid in a scalar position because neither returns more than one row.

### Exercise 10. Distinguishing Two Intents

Someone writes:

```sql
SELECT (
    SELECT employee_id
    FROM demo_employees
    WHERE department_id = 10
    LIMIT 1
);
```

**Question:** does this query mean "the best employee in Sales"?

**Answer:** no. Without `ORDER BY` and a metric defining "best," the query merely limits to an arbitrary row. You must state the metric explicitly—such as highest salary with `ORDER BY salary DESC, employee_id ASC LIMIT 1` if that is the business rule—or use a different query when all tied employees are needed.

## Conclusion

A scalar subquery is **a subquery used as a single-value expression**. In PostgreSQL and many other DBMSs, it must return **exactly one column and at most one row**: one row yields a value, zero rows yield `NULL`, and multiple rows raise an error. SQLite has an exception for multiple rows: it can take the first row instead of raising an error, so portable designs must not rely on this behavior.

To guarantee a valid single value, choose a **unique key** when looking up one entity, an **aggregate function without `GROUP BY`** when summarizing, **`ORDER BY` plus a single-row limit** when the business genuinely wants the top item in a list, and **`IN`/`EXISTS`/`ANY`/`ALL` or `JOIN`** when the question involves multiple rows. For correlated subqueries, write the outer-to-inner linking condition explicitly; for large datasets, check query plans and indexes. Understanding the cardinality contract ensures your SQL not only runs without errors, but accurately reflects what the application is asking.
