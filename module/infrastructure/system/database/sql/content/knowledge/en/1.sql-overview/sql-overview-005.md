# Declarative SQL and How It Differs from Row-by-Row Sequential Processing

## 1. One Problem, Two Ways to Express It

Suppose an HR application needs to retrieve **currently active employees earning 25 million VND or more**, sorted by salary descending. There are two ways of thinking:

- **Declarative thinking:** describe the desired result set and the conditions it must satisfy.
- **Row-by-row sequential thinking (typically imperative/procedural):** explicitly specify how to iterate over each record, check conditions, append to a list, and sort.

SQL primarily uses the first approach. With the query:

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE active = TRUE
  AND salary >= 25000000
ORDER BY salary DESC, employee_id ASC;
```

The SQL author states **what data is needed**: take three columns, keep only active employees meeting the salary threshold, then sort the result. The author **does not specify** which row the database must read first, whether to scan the table or use an index, or which sorting algorithm to use. The database management system (DBMS) plans how to execute those requirements.

By contrast, application-layer processing might look like this pseudocode:

```python
# Pseudocode to illustrate sequential thinking; not complete DB connection code.
employees = db.query("SELECT employee_id, full_name, salary, active FROM employees")
result = []

for employee in employees:
    if employee.active and employee.salary >= 25_000_000:
        result.append({
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "salary": employee.salary,
        })

result.sort(key=lambda e: (-e["salary"], e["employee_id"]))
```

The pseudocode clearly describes **how to do it**: fetch the data, loop through each element, check conditions, append to an array, and sort in the application. It can produce an equivalent result, yet it must transfer more data from the DB to the application and gives up opportunities for the DB to leverage indexes or filter early. Having a `for` loop is not automatically wrong; the core difference lies in where processing logic lives and how tightly we dictate a specific execution plan to the DB.

### Sample Data Used Throughout the Lesson

The examples below use common SQL syntax, with the `BOOLEAN` type and `TRUE` literal as in PostgreSQL. Some other management systems have slightly different boolean syntax or functions.

```sql
CREATE TABLE departments (
    department_id   INTEGER PRIMARY KEY,
    department_name VARCHAR(80) NOT NULL
);

CREATE TABLE employees (
    employee_id   INTEGER PRIMARY KEY,
    full_name     VARCHAR(80) NOT NULL,
    department_id INTEGER NOT NULL REFERENCES departments(department_id),
    salary        DECIMAL(12, 2) NOT NULL,
    active        BOOLEAN NOT NULL
);

INSERT INTO departments (department_id, department_name) VALUES
    (10, 'Ky thuat'),
    (20, 'Kinh doanh'),
    (30, 'Ho tro');

INSERT INTO employees
    (employee_id, full_name, department_id, salary, active)
VALUES
    (101, 'An',   10, 20000000, TRUE),
    (102, 'Binh', 10, 30000000, TRUE),
    (103, 'Chi',  20, 18000000, TRUE),
    (104, 'Dung', 20, 35000000, FALSE),
    (105, 'Ha',   10, 25000000, TRUE),
    (106, 'Lan',  30, 40000000, TRUE);
```

After creating the data, the query at the beginning of the lesson returns:

| employee_id | full_name | salary |
| ---: | --- | ---: |
| 106 | Lan | 40000000.00 |
| 102 | Binh | 30000000.00 |
| 105 | Ha | 25000000.00 |

Employee Dung, despite having a high salary, has `active = FALSE` and is excluded. An and Chi are active but have not met the salary threshold.

## 2. What Does "Declarative" Mean in SQL?

### Expressing the Result, Not Commanding Physical Steps

A `SELECT` statement typically describes data transformations at a logical level:

| Clause | Question Answered | Example |
| --- | --- | --- |
| `FROM` / `JOIN` | Which relations/tables to read from, and how to link them? | `FROM employees e JOIN departments d ON ...` |
| `WHERE` | Which rows to keep before grouping? | `WHERE e.active = TRUE` |
| `GROUP BY` | Which rows to group together? | `GROUP BY e.department_id` |
| `HAVING` | Which groups to keep? | `HAVING COUNT(*) >= 2` |
| `SELECT` | Which columns/expressions to return? | `SELECT department_id, AVG(salary)` |
| `ORDER BY` | How should the final result be sorted? | `ORDER BY salary DESC` |

For example, to compute the number of active employees and average salary by department, keeping only departments with at least two active employees:

```sql
SELECT
    department_id,
    COUNT(*) AS employee_count,
    AVG(salary) AS average_salary
FROM employees
WHERE active = TRUE
GROUP BY department_id
HAVING COUNT(*) >= 2
ORDER BY department_id;
```

With the sample data, the result is:

| department_id | employee_count | average_salary |
| ---: | ---: | ---: |
| 10 | 3 | 25000000.00 |

There is no need to manually create counters, grouping arrays, or accumulation loops in the application. The statement describes filtering, grouping, counting, and averaging for the DBMS to carry out on the matching rows.

### Written Order Differs from Logical Processing Order

To *understand the meaning* of an ordinary query, you can picture the logical order as follows:

```text
FROM / JOIN / ON
       ↓
     WHERE
       ↓
    GROUP BY
       ↓
     HAVING
       ↓
 SELECT (output expressions)
       ↓
    DISTINCT (if present)
       ↓
    ORDER BY
       ↓
 LIMIT / FETCH (if present)
```

This is a **reasoning model for the result**, not a physical schedule the DBMS is forced to follow. In addition, features such as window functions (`OVER`), query set operations (`UNION`), and individual SQL dialects have their own processing details. In particular, `WHERE` filters rows **before** `GROUP BY` is computed; `HAVING` filters **groups after** aggregation. That is why you cannot use `AVG(salary)` directly in `WHERE` at the same query level to filter groups.

## 3. Who Decides How SQL Is Executed?

Upon receiving an SQL statement, the DBMS parses its syntax and semantics, finds valid execution strategies, estimates costs based on data/statistics, and chooses an **execution plan**. A high-level view:

```text
Declarative SQL
    ↓
Parse syntax and validate table/column names
    ↓
Query optimizer
    ↓
Physical plan: table/index scan, join, filter, group, sort...
    ↓
Read and process data → return results
```

For instance, with the condition `salary >= 25000000`, the management system may:

- Scan the table and evaluate the condition across rows.
- Use a suitable index to locate part of the data, then fetch any remaining columns from the table.
- Reorder certain operations while keeping query semantics identical.
- Choose different join or aggregation algorithms depending on data size, indexes, and statistics.

**Declarative SQL does not mean the DBMS never iterates row by row.** At the physical level, a table scan, index scan, or nested-loop join may still process many records sequentially. The difference is that the application specifies the *destination*, while the optimizer retains the right to pick an appropriate *route*. The best plan is not fixed forever: after adding more data or indexes, the exact same SQL query may run with a different plan.

You can inspect the chosen plan using `EXPLAIN`. For example, in PostgreSQL:

```sql
EXPLAIN
SELECT employee_id, full_name, salary
FROM employees
WHERE active = TRUE
  AND salary >= 25000000
ORDER BY salary DESC, employee_id ASC;
```

`EXPLAIN` shows the estimated plan, such as a table scan and sort. Specific output depends on the DBMS, statistics, row count, and indexes; do not assume the DB must use an index. PostgreSQL also offers `EXPLAIN (ANALYZE, BUFFERS)` to observe actual execution, though the `ANALYZE` option **executes the statement**, so be cautious when using it with `UPDATE`, `DELETE`, or live production data.

## 4. The Sharpest Contrast: Updating a Whole Set vs. Looping Over Records

Suppose we need to give a 5% raise to **all active employees in department 10**.

### Row-by-Row Approach in the Application

```python
# Pseudocode: fetch list of IDs, then send one UPDATE per ID.
ids = db.query("SELECT employee_id FROM employees WHERE department_id = 10 AND active = TRUE")

for row in ids:
    db.execute(
        "UPDATE employees SET salary = salary * 1.05 WHERE employee_id = ?",
        [row.employee_id],
    )
```

With three matching employees, this example issues one ID-lookup query and three `UPDATE` statements; with thousands of employees, the number of round-trips grows proportionally. In a real application, you must also manage transactions, partial failures, and the fact that the ID set may change under concurrent transactions.

### Set-Based Declarative Approach

```sql
UPDATE employees
SET salary = salary * 1.05
WHERE department_id = 10
  AND active = TRUE;
```

This statement expresses a rule for **every row matching the condition**. The DBMS locates the rows itself, updates the values, and enforces relevant constraints. After the update, An's salary is 21 million, Binh's is 31.5 million, and Ha's is 26.25 million; other employees remain unchanged.

If business rules allow only two decimal places, define an explicit rounding rule and storage data type. With the example's `DECIMAL(12,2)` column, all of the above results are represented accurately to two decimal places.

An important reminder: **do not forget `WHERE` when you only intend to modify a subset**. `UPDATE employees SET salary = salary * 1.05;` applies to the entire table. Before write operations, you can run a `SELECT` with the exact same filter condition to verify the rows expected to be affected, and run inside an appropriate transaction.

### Why Is It Usually More Effective?

| Aspect | Multiple Row-by-Row Commands from Application | Single Set-Based Statement |
| --- | --- | --- |
| App–DB communication | Can incur many command round-trips | Usually a single round-trip |
| Network data transfer | May have to pull per-row IDs/values to the app | Can send just the condition and update expression |
| Optimization | DB only sees individual isolated operations | DB sees the full requirement of a single statement |
| Error handling | Must coordinate multiple separate updates | Clearer unit of work to combine with transactions |
| Readability | Logic scattered across loops and DB commands | Update rule resides in a single SQL expression |

These are **common** advantages, not a guarantee that one SQL statement is always faster than every sequential algorithm. A SQL statement can still be slow due to missing indexes, reading too many rows, lock contention, a poor plan, or overly expensive expressions. Actual measurements and execution plan inspection are needed to pinpoint the cause.

## 5. JOIN: Handling Data Relationships Instead of Repeated N+1 Queries

Suppose each employee has `department_id`, while department names live in the `departments` table. One application-side pattern is: fetch the list of employees, and then **for each employee** send `SELECT department_name ... WHERE department_id = ?`.

If the list has `N` employees, this approach can generate **1 + N queries** (one query for the list and N queries to look up department names): the problem commonly known as **N+1 queries**. Even when many employees share the same department, an uncached implementation still queries repeatedly.

SQL declares the relationship between the two tables directly:

```sql
SELECT
    e.employee_id,
    e.full_name,
    d.department_name
FROM employees AS e
JOIN departments AS d
    ON d.department_id = e.department_id
WHERE e.active = TRUE
ORDER BY e.employee_id;
```

Here `JOIN` specifies the join condition; the DBMS chooses the join algorithm and can leverage indexes. A single `JOIN` statement does not mean only one physical read: the DBMS may still perform multiple internal operations, yet the application does not have to send one query per employee.

`JOIN` defaults to `INNER JOIN`, so it only returns rows with a matching record on both sides. If you want to retain employees who do not yet have a valid department, review the foreign key design and consider `LEFT JOIN` per business requirements.

## 6. Complex Problems Can Still Be Declared Over Sets

Requirement: **find the two highest-paid employees in each department**, including inactive employees (since this prompt does not require filtering on `active`). With a sequential algorithm, the application could build groups, sort each group, and take the first two elements.

With SQL **window functions**:

```sql
WITH ranked_employees AS (
    SELECT
        employee_id,
        full_name,
        department_id,
        salary,
        ROW_NUMBER() OVER (
            PARTITION BY department_id
            ORDER BY salary DESC, employee_id ASC
        ) AS position_in_department
    FROM employees
)
SELECT
    department_id,
    employee_id,
    full_name,
    salary
FROM ranked_employees
WHERE position_in_department <= 2
ORDER BY department_id, position_in_department;
```

`PARTITION BY` splits rows into logical groups by department; `ORDER BY` inside `OVER` orders rows **within each group**; `ROW_NUMBER()` numbers each row in that order. `employee_id` acts as a tie-breaker so that when two people have the same salary, ranking remains deterministic. The outer query filters `position_in_department <= 2`, because window function results cannot be used directly in `WHERE` at the same query level in standard SQL.

On the initial sample data, the result is:

| department_id | employee_id | full_name | salary |
| ---: | ---: | --- | ---: |
| 10 | 102 | Binh | 30000000.00 |
| 10 | 105 | Ha | 25000000.00 |
| 20 | 104 | Dung | 35000000.00 |
| 20 | 103 | Chi | 18000000.00 |
| 30 | 106 | Lan | 40000000.00 |

If the problem is *keep everyone tied for second place* rather than at most two people, consider `RANK()` or `DENSE_RANK()` and clearly specify tie-handling rules. SQL does not decide business semantics on the author's behalf.

## 7. Misconceptions to Avoid

### "Declarative SQL" Does Not Mean Orderless Output Is Impossible or Order Is Automatic

A `SELECT ... FROM employees` query **does not guarantee return order**, even when the table has a primary key or data usually appears in the same sequence. Only `ORDER BY` at the outermost returned query level defines display order; if a completely deterministic order is needed, add tie-breaker columns when sort values can match.

### SQL Operates on Sets, Yet Results Can Contain Duplicates

**Set-based** thinking emphasizes processing multiple rows with one expression. However, standard SQL `SELECT` results follow **bag/multiset semantics**: duplicate rows can appear multiple times. `DISTINCT` removes duplicates across the selected columns. Therefore, "set-based" in SQL engineering does not mean every result is by default a mathematical set free of duplicates.

### `NULL` Is Not the Same as `FALSE` or Zero

SQL uses three-valued logic—`TRUE`, `FALSE`, `UNKNOWN`—in conditions involving `NULL`. For example:

```sql
-- For nullable columns: salary = NULL is the wrong way to check for missing values.
SELECT employee_id
FROM employees
WHERE salary IS NULL;
```

In the sample table, `salary` is defined as `NOT NULL`, so the query above returns no rows. If a column allows missing values, `salary >= 25000000` does not match rows with `salary IS NULL`, because the comparison yields `UNKNOWN` and `WHERE` keeps only rows where the condition evaluates to `TRUE`. Use `IS NULL` / `IS NOT NULL` to check for absence, and decide whether business rules call for `COALESCE` to substitute a default.

### A Single SQL Statement Does Not Solve Every Transaction Issue

A set-based `UPDATE` statement is a clear unit of work, yet **transactions** still govern whether multiple statements commit or roll back together. Under concurrency, you must understand isolation levels, locks, and potential conflicts. For example, a pattern of "read salary into application → compute new figure → write back" can cause a **lost update** if two tasks both rely on the old value without proper protection.

The expression `SET salary = salary * 1.05` lets the DB compute from the row's value at update time; this avoids some risks of reading and writing back an absolute value manually, but it **does not** guarantee eliminating all concurrency bugs. Multi-step workflows like money transfers still require transactions, constraints, appropriate isolation levels, and proper locking.

### SQL and Procedural Programming Are Not Mutually Exclusive

A DBMS can execute iterative algorithms internally. Some systems provide procedural languages like PL/pgSQL, T-SQL, cursors, or stored procedures, allowing loops and conditionals. Applications can also combine a declarative `SELECT` with per-element processing of returned rows. The boundary to distinguish is **how requirements are expressed to the DBMS** and **who decides the execution plan**, not "SQL never has loops".

## 8. When to Choose Set-Based SQL vs. Sequential Processing?

Prefer set-based SQL expressions when the workload is primarily **filtering, joining, grouping, aggregating, sorting, ranking, or bulk updating**. This typically reduces network round-trips and lets the DBMS leverage its optimizer.

Sequential processing can fit when each item needs to call an external service, when work depends on the previous item's outcome, or when an algorithm cannot be reasonably expressed with available SQL constructs. In those cases, consider fetching data in batches, avoiding N+1 queries, limiting how many rows come back to the application, and managing errors/transactions carefully. For high-volume processing, `INSERT ... SELECT`, `UPDATE ... FROM` (system-dependent), batch operations, or window functions are often worth considering.

To evaluate performance, look at **app–DB round-trips, data volume transferred, rows read/updated, execution plans, indexes, locks, and actual elapsed time**. A poorly written large SQL query can still perform worse than a sensible alternative; choices should be driven by requirements and measurements, not a slogan like "never use loops".

## 9. Self-Practice

The following exercises use the **initial sample data from Section 1**; if you ran the `UPDATE` in Section 4, restore the initial data before comparing results.

**Exercise 1 — Filtering and Sorting.** Write a SQL query to get `employee_id`, `full_name`, `salary` for active employees in department 10 earning at least 25 million, sorted by salary descending. With the initial data, the result is Binh followed by Ha.

<details>
<summary>Exercise 1 solution hint</summary>

```sql
SELECT employee_id, full_name, salary
FROM employees
WHERE department_id = 10
  AND active = TRUE
  AND salary >= 25000000
ORDER BY salary DESC, employee_id ASC;
```

</details>

**Exercise 2 — Grouping.** Count the number of active employees per department, including departments with only one active employee. Use `COUNT(*)` and `GROUP BY`; the results are department 10: 3, department 20: 1, department 30: 1.

<details>
<summary>Exercise 2 solution hint</summary>

```sql
SELECT department_id, COUNT(*) AS active_count
FROM employees
WHERE active = TRUE
GROUP BY department_id
ORDER BY department_id;
```

</details>

**Exercise 3 — Reasoning.** Why is looping 10,000 times over `SELECT department_name ... WHERE department_id = ?` usually disadvantageous compared to a single `JOIN` when fetching departments for 10,000 employees? Answer along three points: number of query round-trips, DBMS optimization capability, and data crossing the network.

**Exercise 4 — Distinction.** True or false: "Because SQL is declarative, the DBMS never has to scan sequentially row by row." Explain why this is **false**, and name at least two physical operations the DBMS might choose.

## Conclusion

Declarative SQL helps developers focus on **conditions and result shapes**. The DBMS takes responsibility for finding and executing an appropriate plan; it can still iterate row by row at the physical level. Row-by-row sequential processing in the application specifies concrete steps and can trigger extra queries or data transfer when the problem can already be expressed as set operations. When facing a data-processing requirement, try writing **a single transformation over matching rows** first, then use execution plans and actual measurements to decide how to implement it.
