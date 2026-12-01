# Multi-Row Subqueries with IN

## 1. When a Filter Condition Needs a Set of Values from Another Query

Suppose a system has an `employees` table storing employees and a `projects` table storing projects. We need to answer the question:

> Which employees belong to a department that currently has at least one open project?

We do not know the qualifying list of department IDs ahead of time. That list **is determined by another query**, which may return multiple rows. The `IN` operator checks whether a value belongs to the set of values returned by a **subquery**:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    e.department_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_id;
~~~

Structure to remember:

~~~sql
SELECT <columns_to_select>
FROM <outer_table>
WHERE <expression> IN (
    SELECT <single_column>
    FROM <other_source_table>
    WHERE <subquery_condition>
);
~~~

In this example, the **subquery** identifies the set of department IDs with open projects, while the **outer query** uses that result to filter employees. The subquery can return **0, 1, or many rows**; `IN` remains the appropriate syntax.

This is a key difference from an equality comparison `=`: `= (SELECT ...)` in a scalar comparison context requires the subquery to return **at most one row**; if it returns multiple rows, most DBMSs raise an error. `IN` is specifically designed for **membership in a result set**.

This lesson clarifies:

1. How `IN (subquery)` handles multiple rows.
2. Why subqueries of this form normally return **one column**.
3. How duplicate values, empty sets, and `NULL` affect the result.
4. Differences among `IN`, `NOT IN`, `EXISTS`, and `JOIN`.
5. **Uncorrelated** vs. **correlated** subqueries, along with principles for performance, portability, and security.

## 2. Sample Data

The examples use standard relational SQL syntax. The DDL below is conceptually compatible with PostgreSQL and can be adapted with minor adjustments for MySQL, SQL Server, or SQLite.

### 2.1. Creating Three Tables

~~~sql
CREATE TABLE departments (
    department_id   INTEGER PRIMARY KEY,
    department_name VARCHAR(80) NOT NULL,
    city            VARCHAR(50) NOT NULL
);

CREATE TABLE employees (
    employee_id      INTEGER PRIMARY KEY,
    employee_name    VARCHAR(80) NOT NULL,
    department_id    INTEGER,
    employment_status VARCHAR(20) NOT NULL,
    experience_years INTEGER NOT NULL,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);

CREATE TABLE projects (
    project_id            INTEGER PRIMARY KEY,
    project_name          VARCHAR(80) NOT NULL,
    department_id         INTEGER,
    project_status        VARCHAR(20) NOT NULL,
    required_experience   INTEGER NOT NULL,
    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);
~~~

Both `employees.department_id` and `projects.department_id` are **nullable** so we can illustrate the effect of unassigned records. The foreign key ensures that any non-`NULL` department ID references an existing department, but it does not turn `NULL` into a department value.

### 2.2. Inserting Data

~~~sql
INSERT INTO departments (
    department_id, department_name, city
) VALUES
    (10, 'Data',      'Ha Noi'),
    (20, 'Analytics', 'Da Nang'),
    (30, 'Platform',  'Ho Chi Minh'),
    (40, 'Security',  'Hue');

INSERT INTO employees (
    employee_id, employee_name, department_id,
    employment_status, experience_years
) VALUES
    (1, 'An',   10, 'ACTIVE',   5),
    (2, 'Binh', 10, 'INACTIVE', 2),
    (3, 'Chi',  20, 'ACTIVE',   3),
    (4, 'Dung', 30, 'ACTIVE',   8),
    (5, 'Ha',   NULL, 'ACTIVE', 1),
    (6, 'Lan',  20, 'ACTIVE',   1),
    (7, 'Minh', 40, 'ACTIVE',   4);

INSERT INTO projects (
    project_id, project_name, department_id,
    project_status, required_experience
) VALUES
    (101, 'SQL Migration',   10, 'OPEN', 4),
    (102, 'Internal API',    10, 'DONE', 2),
    (103, 'BI Dashboard',    20, 'OPEN', 2),
    (104, 'Platform Core',   30, 'DONE', 4),
    (105, 'Security Audit',  40, 'OPEN', 4),
    (106, 'Independent',     NULL, 'OPEN', 1),
    (107, 'SQL Reporting',   10, 'OPEN', 3);
~~~

Key facts to keep in mind:

| Department | ID | Employees | OPEN Projects |
| --- | ---: | --- | --- |
| Data | 10 | An, Binh | SQL Migration, SQL Reporting |
| Analytics | 20 | Chi, Lan | BI Dashboard |
| Platform | 30 | Dung | None; only a DONE project |
| Security | 40 | Minh | Security Audit |
| Unassigned | NULL | Ha | Independent, unassigned |

The subquery finding departments of open projects yields:

~~~sql
SELECT p.department_id
FROM projects AS p
WHERE p.project_status = 'OPEN'
ORDER BY p.project_id;
~~~

| department_id |
| ---: |
| 10 |
| 20 |
| 40 |
| NULL |
| 10 |

There are **five rows**, but only three non-`NULL` department IDs: `10`, `20`, `40`. ID `10` appears **twice**; the table also has an unassigned OPEN project, so the result contains `NULL`.

These cases clearly distinguish how `IN`, `NOT IN`, and `JOIN` behave.

## 3. IN Checks Membership; It Does Not Multiply Rows

The expression:

~~~sql
e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
~~~

can be read as:

> Does **at least one** `department_id` value returned by the subquery match `e.department_id`?

The condition evaluates to logical `TRUE`, `FALSE`, or `UNKNOWN` depending on `NULL`. In `WHERE`, only rows where the condition evaluates to **`TRUE`** are kept.

Run the full query:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    e.department_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_id;
~~~

Result:

| employee_id | employee_name | department_id |
| ---: | --- | ---: |
| 1 | An | 10 |
| 2 | Binh | 10 |
| 3 | Chi | 20 |
| 6 | Lan | 20 |
| 7 | Minh | 40 |

**Why are there five employees and no more?**

- An and Binh belong to department 10; department 10 appears **twice** in the subquery, yet each employee appears **only once** in the `IN` result.
- Chi and Lan belong to department 20, which has one OPEN project.
- Minh belongs to department 40, which has one OPEN project.
- Dung belongs to department 30, which does not appear in the set of department IDs with OPEN projects.
- Ha has `department_id = NULL`; the subquery also returning `NULL` **does not make `NULL = NULL` become `TRUE`**.

Key takeaway: **`IN` is a row filter on the outer query**. It does not pair each employee row with every project row; therefore, it **never multiplies employee rows** even when the subquery contains duplicates.

### Data Flow Diagram

~~~text
projects (filtered project_status = 'OPEN')
            │
            ▼
    department_id from subquery
       10, 20, 40, NULL, 10
            │
            ▼
     Check each employee
     department_id IN (...)
            │
       TRUE / FALSE / UNKNOWN
            │
            ▼
   WHERE keeps only TRUE rows
            │
            ▼
      An, Binh, Chi, Lan, Minh
~~~

This diagram illustrates **logical semantics**. It does not assert that the DBMS physically builds a list and loops over each employee; the optimizer may use a semi-join, hash, index, or another plan.

## 4. From Constant Lists to Subqueries

`IN` can appear with a literal list of values:

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IN (10, 20, 40)
ORDER BY employee_id;
~~~

This returns `1, 2, 3, 6, 7`. When the list of department IDs must be **computed from current data**, replace the constant list with a subquery:

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM projects
    WHERE project_status = 'OPEN'
)
ORDER BY employee_id;
~~~

Both queries return the same list of employees **for the current sample data**, yet they are not fundamentally equivalent:

- The list `(10, 20, 40)` is **hardcoded** at the time the SQL is written.
- The subquery pulls a **dynamic result** from the `projects` table.
- If department 30 opens a project tomorrow, the subquery automatically includes department 30 without editing any constant list.
- `NULL` values and duplicates in the subquery result must be interpreted under SQL logic, not like an in-memory list in a programming language.

`IN` with a constant list makes sense when the set of conditions is small and fixed by business rules. `IN` with a subquery fits when **the set of values depends on data or another query predicate**.

## 5. An IN Subquery Normally Returns One Column

In the **single-value comparison** form:

~~~sql
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
)
~~~

the left-hand side is **a single value** `e.department_id`, so the subquery must provide **one column** with a compatible, comparable data type.

The following is invalid in a standard single-column `IN` context:

~~~sql
-- Invalid: the left side is a single department ID,
-- while the subquery returns both project_id and department_id.
SELECT e.employee_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.project_id, p.department_id
    FROM projects AS p
);
~~~

Nor should you casually write `SELECT *`:

~~~sql
-- Invalid if projects has multiple columns.
WHERE e.department_id IN (SELECT * FROM projects)
~~~

Select the exact column representing membership:

~~~sql
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
)
~~~

### Data Types Must Be Comparable

Department ID is `INTEGER` in both tables. If one column is numeric and the other holds arbitrary text, DBMSs may raise type errors or perform different implicit casts. Do not rely on a DBMS silently casting string `'10'` to integer `10` if you want portable queries.

If casting is required, design **consistent data types and explicit conversion rules**. Avoid casting an indexed column to text just to make a comparison run, as that can distort semantics and prevent index usage.

### Multi-Column IN: An Extended Case

Some DBMSs support **row-value comparison** syntax:

~~~sql
-- Example on engines supporting row-value IN, such as PostgreSQL:
SELECT e.employee_id
FROM employees AS e
WHERE (e.department_id, e.experience_years) IN (
    SELECT p.department_id, p.required_experience
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
);
~~~

Here the left side has **two components**, and the subquery returns **two corresponding columns**. The predicate checks for **pair equality**, not whether years of experience are "greater than required." On the sample data, the exact matching pair is Minh's `(40,4)`; no other project has an exact tuple match.

Tuple/row-value syntax and optimization vary across DBMSs. Most of this lesson focuses on **single-column** `IN`; when comparing multiple attributes with conditions beyond simple equality, `EXISTS` or `JOIN` is usually more expressive.

## 6. The Subquery Can Return 0, 1, or Many Rows

### 6.1. Returning Multiple Rows: The Core Purpose of IN

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM projects
    WHERE project_status = 'OPEN'
)
ORDER BY employee_id;
~~~

The subquery produces five rows in the sample data without causing `IN` to fail. `IN` evaluates membership against the returned values.

### 6.2. Returning One Row: IN Is Still Valid

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM projects
    WHERE project_id = 103
);
~~~

Project 103 belongs to department 20, so the result contains `Chi` and `Lan`. Even though the subquery returns only one row, `IN` remains completely valid.

If you are certain the subquery returns at most one value and only want a scalar comparison, you can sometimes use `= (SELECT ...)`; however, if future data causes the subquery to return multiple rows, scalar `=` will fail, whereas `IN` continues to mean "belongs to the set."

### 6.3. Returning 0 Rows: Nothing to Match

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IN (
    SELECT department_id
    FROM projects
    WHERE project_status = 'CANCELLED'
);
~~~

The sample data has no `CANCELLED` projects, so the subquery returns an empty set and the outer query also returns **0 rows**.

Under SQL logic, `x IN (empty_subquery)` evaluates to **`FALSE`** because no value exists to match. Even when `x` is `NULL`, an empty set contains no elements, so no comparison pair produces `UNKNOWN`.

This differs from a subquery returning **one row containing `NULL`**: the set `{NULL}` is not empty.

### 6.4. Duplicate Values Do Not Change Membership Semantics

~~~sql
SELECT department_id
FROM projects
WHERE project_status = 'OPEN';
-- Produces: 10, 20, 40, NULL, 10
~~~

Writing:

~~~sql
SELECT DISTINCT department_id
FROM projects
WHERE project_status = 'OPEN';
-- Distinct values: 10, 20, 40, NULL
~~~

With single-column `IN`, duplicate values like `10` do not increase the number of employee rows returned. Therefore, **you do not need `DISTINCT` inside the subquery just to prevent row multiplication**.

The optimizer sometimes handles deduplication automatically, or `DISTINCT` may matter if the same result is reused elsewhere, but adding it mechanically can introduce unnecessary deduplication work. Let the optimizer pick the membership strategy and inspect `EXPLAIN` when needed.

## 7. NULL in IN: Results Are Not Just TRUE and FALSE

SQL uses **three-valued logic**: `TRUE`, `FALSE`, and `UNKNOWN`. When a list or subquery contains `NULL`, `IN` can evaluate to `UNKNOWN`.

Look at the truth table:

| Value tested | Subquery set | `IN` | Reason |
| --- | --- | --- | --- |
| `10` | `{10, 20}` | TRUE | Matches 10 |
| `30` | `{10, 20}` | FALSE | No match and no NULL |
| `10` | `{10, NULL}` | TRUE | At least one comparison is TRUE |
| `30` | `{10, NULL}` | UNKNOWN | No match; comparison with NULL yields UNKNOWN |
| `NULL` | `{10, 20}` | UNKNOWN | Left-hand value is NULL |
| `NULL` | `{NULL}` | UNKNOWN | `NULL = NULL` is not TRUE |
| `30` | Empty set | FALSE | No elements exist to match |
| `NULL` | Empty set | FALSE | No elements exist to match |

In `WHERE`, only **`TRUE`** is kept; both `FALSE` and `UNKNOWN` are filtered out. So in the original `IN` query:

- An and Binh have ID `10` → `TRUE`.
- Chi and Lan have ID `20` → `TRUE`.
- Minh has ID `40` → `TRUE`.
- Dung has ID `30`, which is absent from the non-`NULL` IDs, while the subquery contains `NULL` → `UNKNOWN`.
- Ha has ID `NULL` → `UNKNOWN`.

The query still returns the expected five employees. However, **you cannot conclude that "not returned" means the `IN` expression evaluated to FALSE**: for Dung and Ha, it evaluated to `UNKNOWN`.

### If You Want to Filter Unassigned Employees

Do not use:

~~~sql
-- Does not match rows where employee.department_id = NULL:
WHERE department_id IN (
    SELECT department_id
    FROM projects
    WHERE project_status = 'OPEN'
)
~~~

merely because the subquery contains an unassigned project with `NULL`. Check for missing data explicitly:

~~~sql
SELECT employee_id, employee_name
FROM employees
WHERE department_id IS NULL;
-- Ha
~~~

If the business rule is "employees sharing the same department value or both unassigned," that is a separate **null-safe equality** rule. Express it explicitly, such as with `IS NOT DISTINCT FROM` where supported, or `(a = b OR (a IS NULL AND b IS NULL))` in a join or existence check. Never assume `IN` gives that behavior.

## 8. The NOT IN Trap When a Subquery Contains NULL

`NOT IN` looks like the natural way to ask:

> Which departments have no OPEN projects?

A tempting query to write:

~~~sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE d.department_id NOT IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY d.department_id;
~~~

**Result on the sample data: zero rows.** This is a classic trap.

The subquery returns `10, 20, 40, NULL, 10`. For department 30, there is no OPEN project in department 30; yet the condition expands logically to:

~~~sql
30 <> 10
AND 30 <> 20
AND 30 <> 40
AND 30 <> NULL
AND 30 <> 10
~~~

The comparisons with `10`, `20`, and `40` are `TRUE`, but `30 <> NULL` is `UNKNOWN`, making the entire conjunction **`UNKNOWN`** rather than `TRUE`. `WHERE` drops department 30. Meanwhile, departments `10`, `20`, and `40` each match an element, making `NOT IN` evaluate to `FALSE`.

**Note:** SQL's `NOT IN` operator does not mean "ignore `NULL` rows in the subquery." Whenever the subquery contains `NULL`, non-matching values turn into `UNKNOWN`.

### 8.1. First Fix: Exclude NULL in the Subquery

Since the key of `departments` is `NOT NULL`, we can filter out unassigned projects:

~~~sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE d.department_id NOT IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id IS NOT NULL
)
ORDER BY d.department_id;
-- 30, Platform
~~~

The reference set now contains only known department IDs. Department 30 is absent from the set and is selected.

This fix works when **both sides of the comparison are guaranteed non-`NULL`** (or an explicit rule already handles outer `NULL`s).

### 8.2. Second Fix: Use NOT EXISTS

An often clearer way to ask "no related row exists":

~~~sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = d.department_id
)
ORDER BY d.department_id;
-- 30, Platform
~~~

`EXISTS` tests whether the subquery has **at least one row satisfying `WHERE`**. A project with `p.department_id = NULL` does not match department ID `30` (or any concrete department ID), so it does not poison the `NOT EXISTS` condition.

This distinction is especially valuable when the subquery inspects nullable columns. Even so, `NOT EXISTS` must still reflect the **business rule for `NULL`**; if two `NULL` values should count as a match, plain `=` inside the subquery is not enough either.

### 8.3. What If the Outer Side Has NULL?

Consider the unassigned employee Ha:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id NOT IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id IS NOT NULL
);
~~~

Even after filtering `NULL` from the subquery, Ha's `e.department_id` is still `NULL`. Thus `NULL NOT IN {10, 20, 40}` evaluates to `UNKNOWN`, and Ha is omitted.

If the requirement is "employees not in any department with an open project, **including unassigned employees**," you need an explicit rule:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IS NULL
   OR e.department_id NOT IN (
       SELECT p.department_id
       FROM projects AS p
       WHERE p.project_status = 'OPEN'
         AND p.department_id IS NOT NULL
   )
ORDER BY e.employee_id;
-- Dung (4), Ha (5)
~~~

A correlated `NOT EXISTS` expression also returns Dung and Ha:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = e.department_id
)
ORDER BY e.employee_id;
-- Dung (4), Ha (5)
~~~

Selecting Ha in the second query is **correct for the meaning "no OPEN project exists matching a known department"**, rather than claiming Ha has no real-world project involvement. Always align on the semantics of unassigned records.

## 9. IN and EXISTS: Same Goal, Different Expression

To find employees in departments with an OPEN project, you can use `IN`:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_id;
~~~

Or use `EXISTS` with a correlated subquery:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = e.department_id
)
ORDER BY e.employee_id;
~~~

On the sample data, both return **1, 2, 3, 6, 7**. Why?

- `IN` checks whether the employee's department ID is in the set of IDs returned by the subquery.
- `EXISTS` checks whether at least one OPEN project has a department ID matching the employee's.
- In both cases, an employee **is not duplicated** just because two projects match.
- A project with `department_id = NULL` does not match Ha, because `NULL = NULL` is not `TRUE` in the correlation predicate.

### Choosing IN or EXISTS?

| Criterion | `IN (subquery)` | `EXISTS (subquery)` |
| --- | --- | --- |
| Natural question | "Which set of values does this value belong to?" | "Does at least one row satisfy this condition?" |
| Subquery output | Usually **one column** for scalar comparison | Can be `SELECT 1` or any expression; only row existence matters |
| Duplicate values | Does not multiply outer rows | Does not multiply outer rows |
| `NULL` | Requires understanding three-valued logic | `EXISTS` itself is TRUE/FALSE by existence, though inner predicates still follow NULL logic |
| Correlation | Can be correlated or uncorrelated | Commonly correlated, though not mandatory |
| Optimization | DBMS may execute via semi-join/hash/index | DBMS may also execute via semi-join/hash/index |

**There is no universal performance rule** that `EXISTS` is always faster than `IN` or vice versa. Modern optimizers frequently recognize the membership pattern and transform both into similar plans. Real performance depends on data, indexes, predicate structure, statistics, and the DBMS.

In particular, **`NOT IN` and `NOT EXISTS` are not automatically equivalent when `NULL` is present**. This is where far greater care is needed than in the positive forms.

## 10. IN vs. JOIN: Avoiding Unwanted Row Multiplication

If you replace `IN` with a direct `JOIN` on `projects`:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    p.project_id
FROM employees AS e
JOIN projects AS p
    ON p.department_id = e.department_id
WHERE p.project_status = 'OPEN'
ORDER BY e.employee_id, p.project_id;
~~~

Result:

| employee_id | employee_name | project_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 1 | An | 107 |
| 2 | Binh | 101 |
| 2 | Binh | 107 |
| 3 | Chi | 103 |
| 6 | Lan | 103 |
| 7 | Minh | 105 |

There are **seven rows**. An and Binh each appear **twice** because Data has two OPEN projects. That is **correct** if the question is "each employee–OPEN project pair in the same department," but **wrong in result granularity** if you only want a list of employees.

If you only want to know which employees **have at least one OPEN project in their department**, `IN` or `EXISTS` expresses it more cleanly without needing `DISTINCT` to strip duplicates introduced by `JOIN`.

You can write a `JOIN` against a deduplicated set of department IDs:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
JOIN (
    SELECT DISTINCT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id IS NOT NULL
) AS open_departments
    ON open_departments.department_id = e.department_id
ORDER BY e.employee_id;
~~~

The result is also **1, 2, 3, 6, 7**, but the SQL is longer and adds an explicit deduplication step. When only testing membership, `IN` is usually more direct.

### Distinguishing Output Granularity Needs

| Requirement | One row represents | Appropriate choice |
| --- | --- | --- |
| Employees in departments with OPEN projects | An employee | `IN` or `EXISTS` |
| List employees paired with each OPEN project in their department | An employee–project pair | `JOIN` |
| Count OPEN projects per department | A department | `GROUP BY` and `COUNT` |
| Select employees belonging to a list of department IDs from another table | An employee | `IN (SELECT department_id ...)` |
| Find departments with no OPEN projects | A department | `NOT EXISTS`, or `NOT IN` once `NULL` is handled |

Before choosing an operator, ask yourself: **"Does the query need an existence check, or does it genuinely need one row per related pair?"**

## 11. IN Combined with Outer Query Predicates

A subquery defines the **relevant set of values**, while the outer query can apply additional filters.

For example, retrieve only **currently active** employees in departments with open projects:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    e.department_id
FROM employees AS e
WHERE e.employment_status = 'ACTIVE'
  AND e.department_id IN (
      SELECT p.department_id
      FROM projects AS p
      WHERE p.project_status = 'OPEN'
  )
ORDER BY e.employee_id;
~~~

Result:

| employee_id | employee_name | department_id |
| ---: | --- | ---: |
| 1 | An | 10 |
| 3 | Chi | 20 |
| 6 | Lan | 20 |
| 7 | Minh | 40 |

Binh is excluded because `employment_status = 'INACTIVE'`, even though Data has OPEN projects.

**Where each condition sits defines its meaning:**

- `p.project_status = 'OPEN'` inside the subquery defines the qualifying **departments**.
- `e.employment_status = 'ACTIVE'` in the outer query defines qualifying **employees**.
- `e.department_id IN (...)` links those two meanings through a membership check.

Whenever you move a condition into or out of a subquery, verify which table it references and whether it alters the qualifying set.

### Multiple Nested Levels of IN

Suppose we only consider departments **in Ha Noi** that have OPEN projects:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id IN (
          SELECT d.department_id
          FROM departments AS d
          WHERE d.city = 'Ha Noi'
      )
)
ORDER BY e.employee_id;
-- 1, An; 2, Binh
~~~

The innermost subquery returns department IDs in Ha Noi (only ID 10 in the sample data). The middle subquery fetches department IDs of OPEN projects within that set. The outer query returns employees whose department ID belongs to that final set.

This SQL is valid for the intent, but if deep nesting hurts readability, a `JOIN` inside the subquery or a `CTE` can give clearer names to intermediate sets. Never nest queries just to prove that you can.

## 12. Uncorrelated vs. Correlated Subqueries

### 12.1. Uncorrelated: Independent of Outer Rows

Original example:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
);
~~~

The subquery only references `projects`; it uses no columns from outer alias `e`. This is an **uncorrelated subquery**.

Logically, the set of department IDs determined from `projects` does not depend on which employee is currently being tested. The optimizer can compute or apply that set using various strategies.

### 12.2. Correlated: The Set Depends on the Outer Row

Another requirement:

> Find employees who have at least one OPEN project in their department whose required years of experience **do not exceed** the employee's current experience.

Here the subquery predicate needs `e.experience_years` from the current employee:

~~~sql
SELECT
    e.employee_id,
    e.employee_name,
    e.department_id,
    e.experience_years
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.required_experience <= e.experience_years
)
ORDER BY e.employee_id;
~~~

The subquery references `e.experience_years`, a column **outside the subquery's scope**. This is a **correlated subquery**.

On the sample data:

| employee_id | employee_name | experience_years | Reason |
| ---: | --- | ---: | --- |
| 1 | An | 5 | Project 101 requires 4 years; project 107 requires 3 |
| 3 | Chi | 3 | Project 103 requires 2 years |
| 7 | Minh | 4 | Project 105 requires 4 years |

Binh has 2 years, while department 10's two OPEN projects require at least 4 and 3 years. Lan has 1 year, while department 20's OPEN project requires 2 years. Dung has 8 years, but department 30 has no OPEN project. Ha has no assigned department.

### Reading Variable Scopes Carefully

In the snippet:

~~~sql
WHERE p.required_experience <= e.experience_years
~~~

- `p.required_experience` comes from `projects` **inside the subquery**.
- `e.experience_years` comes from `employees` **in the outer query**.

Explicit table aliases prevent bugs where SQL resolves an unqualified column name across nested scopes. If a subquery uses an unqualified column name intended for the inner table that actually exists only on the outer table, a DBMS can **bind it to the outer column** and completely change the condition's meaning. This bug is hard to spot without explicit aliases.

### Correlated Queries Do Not Necessarily Execute Row by Row

In the **logical model**, you can think of the subquery's value set as varying per employee examined. However, do not conclude that the DBMS executes a separate physical SQL query per employee. The optimizer may transform it into a join, semi-join, cached subplan, or another execution strategy depending on the case.

### Rewriting with EXISTS

For requiring a matching project in the department that meets minimum experience, `EXISTS` can be clearer:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = e.department_id
      AND p.required_experience <= e.experience_years
)
ORDER BY e.employee_id;
-- 1, 3, 7
~~~

Both approaches express the same filtering semantics on the sample data. `EXISTS` fits naturally when the focus is **"is there at least one qualifying project"** rather than building a column value set for membership testing.

## 13. Filtering by a Column from Another Table: Departments by City Example

Not every subquery has to query `projects`. For example:

> Find employees belonging to departments located in Ha Noi or Da Nang.

~~~sql
SELECT e.employee_id, e.employee_name, e.department_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT d.department_id
    FROM departments AS d
    WHERE d.city IN ('Ha Noi', 'Da Nang')
)
ORDER BY e.employee_id;
~~~

Result: **An, Binh, Chi, Lan** (IDs `1, 2, 3, 6`).

Here there are **two uses of `IN`**:

- `d.city IN ('Ha Noi', 'Da Nang')`: checks whether the city belongs to a **constant list**.
- `e.department_id IN (SELECT ...)`: checks whether the employee's department ID belongs to the **set of IDs from the subquery**.

This structure feels natural when qualifying categories reside in another table. Writing a `JOIN` can still return the same set of employees when the department key is unique:

~~~sql
SELECT e.employee_id, e.employee_name, e.department_id
FROM employees AS e
JOIN departments AS d
    ON d.department_id = e.department_id
WHERE d.city IN ('Ha Noi', 'Da Nang')
ORDER BY e.employee_id;
~~~

Because `departments.department_id` is a primary key, each employee matches at most one department, so this join does not multiply rows. That property comes from the **uniqueness constraint on the join column**, not because every `JOIN` preserves row counts.

## 14. IN Does Not Sort the Outer Result

A common misconception is that the order of IDs returned by the subquery dictates the order of returned employees. That is false.

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_id DESC;
~~~

In this example, row order follows **`e.employee_id DESC`** because that is the `ORDER BY` of the **outermost** query. Whatever order values appear inside the subquery has no sorting effect on the `IN` check.

Do not add `ORDER BY` inside a subquery hoping to make the `IN` output "ordered." Some DBMSs even restrict `ORDER BY` inside subqueries without a row-limiting clause; even where allowed, it does not turn set membership into sorting.

If you want employees sorted by name:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_name ASC, e.employee_id ASC;
~~~

Adding `employee_id` as a tie-breaker gives deterministic ordering when two employees share the same name.

## 15. Performance: Optimizers Can Turn IN into a Semi-Join

At scale, the performance of `IN (subquery)` depends on several factors:

- Row count of the outer query and selectivity of filters.
- Number of distinct IDs produced by the subquery.
- Presence of `NULL` and duplicate values.
- Availability of indexes on filter and comparison columns.
- Data statistics, data types, collations, and correlation predicates.
- Optimizer strategies of the specific DBMS and version.

Many query plans execute `IN` as a **semi-join**: merely checking whether a matching row exists without materializing every combination like a full `INNER JOIN`. Engines may also hash the value set, perform index lookups, materialize results, or apply specialized correlated-subplan strategies.

There is no absolute rule that "`IN` is always slow because it runs the subquery per row" or "`EXISTS` is always faster than `IN`." Inspect the actual execution plan.

### 15.1. Sample Indexes

~~~sql
CREATE INDEX idx_projects_status_department
    ON projects (project_status, department_id);

CREATE INDEX idx_employees_department
    ON employees (department_id);
~~~

The index `projects(project_status, department_id)` can help locate `OPEN` projects and read department IDs directly. `employees(department_id)` can assist plans looking up employees by department IDs.

For the experience-filtered query:

~~~sql
CREATE INDEX idx_projects_status_dept_experience
    ON projects (
        project_status,
        department_id,
        required_experience
    );
~~~

This index is a **candidate**, not a mandatory recipe. Its usefulness depends on value distributions, predicate order, row counts, and planner choices. Extra indexes also add write overhead and storage cost.

### 15.2. Inspecting the Execution Plan

PostgreSQL example:

~~~sql
EXPLAIN
SELECT e.employee_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
);
~~~

`EXPLAIN` shows the **estimated plan**; `EXPLAIN (ANALYZE, BUFFERS)` measures real execution, though `ANALYZE` runs the query. On tiny sample datasets, the DBMS often chooses a sequential scan instead of an index; that is normal and tells you nothing about production scale.

A sound workflow when a query is slow:

1. Verify the subquery returns the expected column and value set.
2. Confirm data types and predicates can use indexes.
3. Read the execution plan, estimated vs. actual row counts, and scan/sort steps.
4. Evaluate indexes, statistics, or rewriting to `EXISTS`/`JOIN` if justified by **semantics** and **measurements**.
5. Test with data volume, duplicate ratios, and `NULL` distributions representative of production.

Do not add `DISTINCT` or rewrite to `JOIN` merely hoping it is faster without measuring.

## 16. Portability Across SQL Engines

These principles are widely supported across standard SQL and major DBMSs:

- `x IN (SELECT col FROM ...)` allows the subquery to return multiple rows.
- With a scalar left-hand side, the subquery must return one compatible column for comparison.
- `IN` does not multiply outer rows due to duplicate values in the subquery.
- `NULL` triggers three-valued logic; `NOT IN` can produce surprising results.
- `EXISTS`/`NOT EXISTS` tests presence/absence of matching rows.
- Outer result ordering is guaranteed only by an outermost `ORDER BY`.

DBMS differences to check:

| Aspect | Notes |
| --- | --- |
| Row-value syntax `(a,b) IN (SELECT x,y ...)` | Support and optimization vary across engines and versions |
| Compared data types | Some DBMSs implicitly coerce; others enforce strict matching |
| CTE and subquery materialization | Materializing, inlining, and caching depend on the optimizer |
| `EXPLAIN` / execution plans | Syntax and output fields differ |
| Indexes on foreign keys | Not every DBMS creates an index on FK columns automatically |
| Pagination / `ORDER BY` combinations | `LIMIT`, `TOP`, `FETCH`, and subquery rules differ |
| String comparisons | Collations differ; string `IN` matching may depend on case, accents, and types |

Designing `department_id` consistently as `INTEGER` across all tables makes queries clearer and more portable than storing IDs as strings in one table and relying on implicit casts.

## 17. Safety When the Value Set Comes from Users

`IN (subquery)` differs from passing a value list from application code, but both require care regarding **SQL injection**.

A requirement like "filter employees by user-selected departments" may require parameterization. Never build SQL by concatenating user input directly into a string:

~~~java
// Do not do this: clientIds comes from input that could be tampered with.
String sql = "SELECT * FROM employees WHERE department_id IN ("
        + clientIds + ")";
~~~

With JDBC and a variable-length list, generate the exact number of `?` placeholders and bind each value, or use a DBMS-specific mechanism (PostgreSQL arrays with `ANY`, SQL Server table-valued parameters, temporary tables, criteria tables, etc.).

Example when you have **exactly three IDs**:

~~~java
String sql = """
    SELECT employee_id, employee_name
    FROM employees
    WHERE department_id IN (?, ?, ?)
    ORDER BY employee_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 10);
    ps.setInt(2, 20);
    ps.setInt(3, 40);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("employee_id"));
        }
    }
}
~~~

Note: many DBMSs reject `IN ()` with an empty list; the application should handle the zero-ID case by returning an empty list directly or emitting an always-false predicate safely. A single `?` placeholder cannot hold `"10,20,40"` and automatically act as three SQL values. Binding behavior depends on the driver/ORM and DBMS.

With `IN (subquery)`, user parameters should likewise be bound to **predicates inside the subquery**, for instance:

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = ?
);
~~~

The status value is data bound via the driver. Never build the SQL by directly concatenating a user-supplied string like `'OPEN'`.

## 18. Common Mistakes

| Mistake / Misconception | Consequence | Correct approach |
| --- | --- | --- |
| Using `= (SELECT department_id ...)` when the subquery can return multiple rows | Error: "subquery returns more than one row" or equivalent | Use `IN` when checking set membership |
| Returning two columns from a scalar `IN` subquery | Mismatch with the single value on the left | Select one column or use tuple syntax where supported |
| Using `SELECT *` in a multi-column subquery | Incompatible with scalar left-hand side | List the exact membership column |
| Thinking `IN` multiplies rows because ID 10 appears twice | Wrong row-count prediction | `IN` only filters; duplicates do not multiply rows |
| Using `NOT IN` when the subquery can return `NULL` | May return zero rows even when non-matching values exist | Filter `NULL` or use `NOT EXISTS` per business logic |
| Thinking `NULL IN (SELECT NULL)` is TRUE | Misunderstands three-valued logic | Use `IS NULL` or null-safe comparisons when needed |
| Adding `DISTINCT` inside a subquery solely to avoid duplicate employees | May add unnecessary deduplication work | `DISTINCT` is not required for membership |
| Replacing `IN` with `JOIN` without checking multiplicity | Multiplies employee rows when multiple projects match | Use `IN`/`EXISTS` when only existence is needed |
| Using unqualified column names in a correlated query | May accidentally bind to an outer-scope column | Always qualify columns clearly (`e.col`, `p.col`) |
| Adding `ORDER BY` inside a subquery to order outer results | Does not control outer output order | Put `ORDER BY` on the outer query |
| Arbitrarily casting numbers to strings | Type mismatch, prevents index usage | Design consistent column types |
| Believing `IN` is always slower/faster than `EXISTS` | Unfounded optimization choices | Check execution plans on representative data |
| Concatenating user-supplied IDs into SQL | SQL injection risk | Use placeholders, bound parameters, or table-valued inputs |
| Failing to handle an empty parameter list in app code | Can generate invalid `IN ()` syntax | Handle empty lists explicitly |

## 19. Practice Exercises

Use the sample data from Section 2. If you modified the tables, reset them so your results match the answers. Try predicting each result before reading the answer.

### Exercise 1 — Employees in Departments with OPEN Projects

Write a query using `IN (subquery)` to retrieve `employee_id` and `employee_name` for employees in departments with open projects, ordered by employee ID.

**Answer:**

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
)
ORDER BY e.employee_id;
~~~

Result: **1 An, 2 Binh, 3 Chi, 6 Lan, 7 Minh**.

### Exercise 2 — Adding the ACTIVE Filter

Return only active employees in departments with OPEN projects. Where should the employee status filter be placed?

**Answer:**

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.employment_status = 'ACTIVE'
  AND e.department_id IN (
      SELECT p.department_id
      FROM projects AS p
      WHERE p.project_status = 'OPEN'
  )
ORDER BY e.employee_id;
~~~

Result: **1 An, 3 Chi, 6 Lan, 7 Minh**. The employee condition belongs in the outer query; the project condition belongs inside the subquery.

### Exercise 3 — Do Duplicate Values Produce Extra Employee Rows?

The subquery returns `10, 20, 40, NULL, 10`. Why does An not appear twice even though ID 10 is returned twice?

**Answer:** `IN` checks whether **at least one value matches**, rather than joining each employee row with every project row. An is **one source row** and is retained once. Using `JOIN projects` would return An twice because two employee–project pairs match.

### Exercise 4 — Finding Departments Without OPEN Projects

Predict the output of:

~~~sql
SELECT department_id
FROM departments
WHERE department_id NOT IN (
    SELECT department_id
    FROM projects
    WHERE project_status = 'OPEN'
);
~~~

Then fix the query so it correctly returns the Platform department.

**Answer:** the first query **returns no rows** because the subquery contains `NULL`. Fix:

~~~sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = d.department_id
)
ORDER BY d.department_id;
~~~

Result: **30, Platform**. You can also use `NOT IN` if you filter `p.department_id IS NOT NULL` inside the subquery and the outer department ID is non-`NULL`.

### Exercise 5 — Choosing Between Two Ways to Filter Employees

Pick the better query when you only want **one row per employee**:

~~~sql
-- A
SELECT e.employee_id
FROM employees AS e
JOIN projects AS p
    ON p.department_id = e.department_id
WHERE p.project_status = 'OPEN';

-- B
SELECT e.employee_id
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
);
~~~

**Answer:** **B** expresses membership properly. A returns **seven rows** on the sample data, including An and Binh twice each. B returns **five rows**, with each employee appearing once.

### Exercise 6 — Correlated Subquery

Find employees in a department that has an OPEN project whose required experience does not exceed their own experience. Write it using `IN` and explain which column comes from the outer query.

**Answer:**

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT p.department_id
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.required_experience <= e.experience_years
)
ORDER BY e.employee_id;
~~~

Result: **1 An, 3 Chi, 7 Minh**. `e.experience_years` comes from the **outer query**; because the subquery references it, this is a correlated subquery.

### Exercise 7 — Empty Set vs. Set Containing NULL

How do the following two subqueries affect `IN`?

~~~sql
-- A: subquery returns zero rows.
SELECT department_id
FROM projects
WHERE project_status = 'CANCELLED';

-- B: subquery returns one NULL row.
SELECT department_id
FROM projects
WHERE project_id = 106;
~~~

**Answer:** for A, `x IN (subquery)` is `FALSE` for every `x` because the set is empty. For B, whether `x` is any department ID or `NULL`, no comparison produces `TRUE`; the expression evaluates to `UNKNOWN` because the subquery contains `NULL`. In `WHERE`, neither case keeps any rows, yet their **logical values differ**.

### Exercise 8 — Filtering by Department City

Use `IN (subquery)` to retrieve employees whose department is in `Ha Noi` or `Da Nang`.

**Answer:**

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE e.department_id IN (
    SELECT d.department_id
    FROM departments AS d
    WHERE d.city IN ('Ha Noi', 'Da Nang')
)
ORDER BY e.employee_id;
~~~

Result: **1 An, 2 Binh, 3 Chi, 6 Lan**.

### Exercise 9 — NOT EXISTS with Unassigned Employees

A requirement asks for employees who **have no OPEN project matching their department**, including unassigned employees. Write the query.

**Answer:**

~~~sql
SELECT e.employee_id, e.employee_name
FROM employees AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM projects AS p
    WHERE p.project_status = 'OPEN'
      AND p.department_id = e.department_id
)
ORDER BY e.employee_id;
~~~

Result: **4 Dung, 5 Ha**. Ha is selected because no OPEN project has a department ID that **matches with `TRUE`** against Ha's `NULL`; this reflects the matching-pair existence rule rather than a business guarantee that Ha has no involvement in any project.

### Exercise 10 — Deciding Between IN and JOIN

Consider two questions:

1. "Which employees belong to a department that currently has an open project?"
2. "For each employee working in a department, which open projects in that department can they be paired with?"

**Answer:** question 1 fits `IN` or `EXISTS` because it only asks whether a project exists, with **one row per employee**. Question 2 requires a `JOIN` between employees and projects because each employee–project pair is a meaningful output row; employees in a department with two projects will appear in two rows.

## 20. Conclusion

`IN (subquery)` is an intuitive tool for filtering a value against a **set of values returned by another query**, even when that set has many rows. With a single value on the left-hand side, the subquery normally returns **one column** of a compatible type. Duplicate values in the subquery **do not multiply** outer rows; an empty subquery causes `IN` to match nothing; and `NULL` must be understood under **three-valued logic**.

When using `NOT IN`, be especially careful if either the subquery or the outer side can contain `NULL`: the predicate can evaluate to `UNKNOWN` and drop rows you expected to select. `NOT EXISTS` generally expresses "no related row exists" more clearly.

Choose the right data granularity: **`IN`/`EXISTS` for membership or existence checks**, `JOIN` when you need results for each related pair, and `GROUP BY` when aggregating. Finally, use clear aliases, parameterize inputs, and inspect execution plans on realistic data before drawing performance conclusions.
