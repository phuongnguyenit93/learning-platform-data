# SELF JOIN for Intra-Table Relationships

In a relational database, two related entities do not necessarily reside in two different tables. An employee and their direct manager are both **employees**; a category and its parent category are both **categories**; a user and the person who referred them are records in the **same users table**. To query those relationships in SQL, we can **join a table to itself**, known as a **SELF JOIN**.

SELF JOIN is also useful when **comparing rows within the same dataset**, such as finding two employees in the same department, listing pairs of products of the same type, or comparing two records in a "previous record – next record" relationship.

This lesson belongs to the **Table Joins** chapter of the Database SQL module. It uses PostgreSQL as the practice environment and an employee–manager example throughout. Forms like `INNER JOIN`, `LEFT JOIN`, `ON` conditions, and table aliases are standard SQL concepts; some advanced syntax or optimization strategies vary across DBMSs.

## 1. What Is a SELF JOIN Really?

**SELF JOIN is not a new JOIN keyword**. It is the technique of using the same table **two or more times** in a single query, assigning a different **alias** each time to represent a distinct role.

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

In this example:

- `employees AS e` is the `employees` table viewed in the **employee** role.
- `employees AS m` is still the `employees` table, viewed in the **manager** role.
- `e.manager_id = m.employee_id` is the rule determining which manager an employee has.

```text
                  SAME employees TABLE
                         │
           ┌─────────────┴─────────────┐
           ▼                           ▼
       employees e                 employees m
       (employee)                   (manager)
       manager_id ───────────────> employee_id
                        ON
```

The two aliases do not create two physical copies of the data in the database. They create two **logical reference sources** in the query so SQL can compare rows across the two roles. The database chooses an appropriate physical execution strategy.

> Core mindset: **Not "which table joins with which table?" but "which row in role A relates to which row in role B?"**

## 2. Sample Data: Employees and Managers

Suppose we have an `employees` table with the following columns:

| Column | Meaning |
|---|---|
| `employee_id` | Primary key uniquely identifying each employee |
| `full_name` | Employee name |
| `department` | Department |
| `manager_id` | ID of the **direct manager**, referencing `employees.employee_id`; nullable |
| `salary_million` | Monthly salary in **million VND**, used for comparison examples |

Sample data:

| employee_id | full_name | department | manager_id | salary_million |
|---:|---|---|---:|---:|
| 1 | An | Điều hành | `NULL` | 65 |
| 2 | Bình | Kỹ thuật | 1 | 42 |
| 3 | Chi | Kinh doanh | 1 | 43 |
| 4 | Dũng | Kỹ thuật | 2 | 35 |
| 5 | Hoa | Kỹ thuật | 2 | 48 |
| 6 | Giang | Kinh doanh | 3 | 32 |
| 7 | Huy | Kinh doanh | 3 | 46 |
| 8 | Khánh | Kỹ thuật | 4 | 26 |
| 9 | Lan | Kỹ thuật | 2 | 42 |
| 10 | Minh | Vận hành | `NULL` | 50 |
| 11 | Oanh | Vận hành | 10 | 36 |
| 12 | Phúc | Vận hành | 11 | 29 |

Here:

- `manager_id = 1` means the employee reports directly to An.
- `manager_id = NULL` means **no direct manager is assigned**. In the sample data, An and Minh are the two heads of two management branches.
- One person can be both a **managed employee** and a **manager of other employees**. For instance, Dũng reports to Bình while also managing Khánh.
- One manager can have **multiple direct reports**, whereas in this single `manager_id` model each employee has **at most one direct manager**.

Relationship hierarchy:

```text
An (1)                               Minh (10)
├── Bình (2)                         └── Oanh (11)
│   ├── Dũng (4)                         └── Phúc (12)
│   │   └── Khánh (8)
│   ├── Hoa (5)
│   └── Lan (9)
└── Chi (3)
    ├── Giang (6)
    └── Huy (7)
```

The diagram illustrates a **hierarchical structure** with two roots. We will use SELF JOIN to read **one level**, **two levels**, count direct reports, or form pairs of people sharing a relationship.

## 3. Creating the PostgreSQL Practice Dataset

You can run the following in a PostgreSQL session dedicated to these exercises. It uses a **temporary table** `employees` that disappears automatically when the connection closes:

```sql
CREATE TEMP TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    department TEXT NOT NULL,
    manager_id INTEGER REFERENCES employees(employee_id),
    salary_million NUMERIC(8, 2) NOT NULL,
    CONSTRAINT employees_no_direct_self_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

INSERT INTO employees
    (employee_id, full_name, department, manager_id, salary_million)
VALUES
    (1,  'An',    'Điều hành', NULL, 65),
    (2,  'Bình',  'Kỹ thuật',  1,    42),
    (3,  'Chi',   'Kinh doanh',1,    43),
    (4,  'Dũng',  'Kỹ thuật',  2,    35),
    (5,  'Hoa',   'Kỹ thuật',  2,    48),
    (6,  'Giang', 'Kinh doanh',3,    32),
    (7,  'Huy',   'Kinh doanh',3,    46),
    (8,  'Khánh', 'Kỹ thuật',  4,    26),
    (9,  'Lan',   'Kỹ thuật',  2,    42),
    (10, 'Minh',  'Vận hành',  NULL, 50),
    (11, 'Oanh',  'Vận hành',  10,   36),
    (12, 'Phúc',  'Vận hành',  11,   29);

SELECT employee_id, full_name, manager_id
FROM employees
ORDER BY employee_id;
```

The foreign key `manager_id REFERENCES employees(employee_id)` is a **self-referencing foreign key**. It allows storing a "one employee relates to another employee" relationship within the same table. The `CHECK` constraint forbids a person from **directly managing themselves**.

However, these two constraints **are not enough to prevent longer cycles** (such as A → B → C → A). If the model requires an acyclic tree organization, additional validation rules are needed when updating management structure. The end of this lesson touches on recognizing this limitation.

**Environment note:** If your database already has a permanent table named `employees`, practice in an isolated connection or rename the temp table and queries to `self_join_lab_employees`. In PostgreSQL, a temp table with the same name takes precedence in schema-unqualified queries, which can cause confusion with a real table in the current session.

## 4. INNER SELF JOIN: Only Employees with a Matching Manager

Requirement: "Display **each employee and their direct manager's name**."

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.employee_id AS manager_id,
    m.full_name AS manager_name
FROM employees AS e
INNER JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

In the result:

| employee_id | employee_name | manager_id | manager_name |
|---:|---|---:|---|
| 2 | Bình | 1 | An |
| 3 | Chi | 1 | An |
| 4 | Dũng | 2 | Bình |
| 5 | Hoa | 2 | Bình |
| 6 | Giang | 3 | Chi |
| 7 | Huy | 3 | Chi |
| 8 | Khánh | 4 | Dũng |
| 9 | Lan | 2 | Bình |
| 11 | Oanh | 10 | Minh |
| 12 | Phúc | 11 | Oanh |

There are only **10 rows**, because An (`1`) and Minh (`10`) have `manager_id = NULL` and therefore match no `m.employee_id`.

### 4.1. Reading the `ON` Condition by Role

```sql
ON e.manager_id = m.employee_id
```

We look for a row in role **m** whose **ID equals the manager ID stored on row e**.

Example for employee Khánh:

```text
e.employee_id = 8, e.full_name = 'Khánh', e.manager_id = 4
                                      │
                                      ▼
m.employee_id = 4, m.full_name = 'Dũng'
```

SQL does not guess which column is the linking key unless we state it explicitly. Aliases `e` and `m` prevent confusion between the employee's `employee_id` and the manager's `employee_id`.

### 4.2. Why Must Aliases Be Used?

In a SELF JOIN, the same table name appears twice. If you write:

```sql
-- Do not use: employee_id and full_name are ambiguous when both sides
-- are employees.
-- SELECT employee_id, full_name
-- FROM employees
-- JOIN employees ON manager_id = employee_id;
```

the database cannot tell which `employee_id` belongs to which role, and many systems require source references to be distinct. Assign two aliases and use **qualified names `e.column`, `m.column`**:

```sql
SELECT e.employee_id, e.full_name, m.full_name AS manager_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

Naming aliases by business role makes queries much easier to read than `a` and `b` when relationships get complex. For symmetric pairs without distinct roles, `a` and `b` can make sense.

### 4.3. SELF JOIN Does Not Mean "Every Row Matches Itself"

"Self-joining" means **the table participates multiple times**, not automatically matching each row against **itself**. In a management relationship, we normally join **different rows**:

```sql
e.manager_id = m.employee_id
```

In our sample dataset, nobody directly manages themselves thanks to the `CHECK` constraint. In another problem, such as comparing two products, two aliases could both refer to the exact same product if the `ON` condition permits it. To exclude "matching with itself", write an explicit condition.

## 5. LEFT SELF JOIN: Preserving Employees Without a Manager

If the requirement is "List **all employees**, with manager name if any", INNER JOIN is unsuitable because it drops employees with `manager_id = NULL`.

Use `LEFT JOIN`:

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

The query returns **12 rows**. For An and Minh, `manager_name` is `NULL`:

| employee_id | employee_name | manager_name |
|---:|---|---|
| 1 | An | `NULL` |
| 2 | Bình | An |
| 3 | Chi | An |
| ... | ... | ... |
| 10 | Minh | `NULL` |
| 11 | Oanh | Minh |
| 12 | Phúc | Oanh |

**The left side is the set that must be preserved**: `employees AS e`. For each row `e`, PostgreSQL looks up manager `m`. If none is found, it still returns row `e` with `NULL` in `m`'s columns.

### 5.1. Displaying a Label Instead of `NULL`

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    COALESCE(m.full_name, 'No manager yet') AS manager_label
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

`COALESCE` substitutes a display label for `NULL`. This is purely for **presentation**; it does not turn `NULL` into a real employee.

If the data lacks a foreign key constraint, `manager_name IS NULL` can also occur because `manager_id` points to a **non-existent** ID. Therefore, do not always interpret "manager not found" and "no manager assigned" as the same case.

### 5.2. Distinguishing Two Causes of Non-Matching

In our sample model with a foreign key, any non-`NULL` `manager_id` must point to an existing employee. When auditing legacy or unconstrained ingested data, however, you can write:

```sql
SELECT
    e.employee_id,
    e.full_name,
    e.manager_id,
    CASE
        WHEN e.manager_id IS NULL THEN 'NO_MANAGER_ASSIGNED'
        WHEN m.employee_id IS NULL THEN 'BROKEN_REFERENCE'
        ELSE 'MANAGER_FOUND'
    END AS manager_link_status
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

In the sample data there is no `BROKEN_REFERENCE`; An and Minh are classified as `NO_MANAGER_ASSIGNED`.

Note: this query helps detect broken references, but **does not replace** foreign key constraints and write-time data quality checks.

## 6. Reversing Roles: Finding Direct Reports from a Manager

The `e.manager_id = m.employee_id` relationship can be read in either direction.

### 6.1. One Manager → Many Employees

```sql
SELECT
    m.employee_id AS manager_id,
    m.full_name AS manager_name,
    e.employee_id AS report_id,
    e.full_name AS report_name
FROM employees AS m
JOIN employees AS e
    ON e.manager_id = m.employee_id
ORDER BY m.employee_id, e.employee_id;
```

Here `m` is the manager side and `e` is the direct-report side. Managers with multiple reports appear in **multiple rows**:

```text
An    → Bình
An    → Chi
Bình  → Dũng
Bình  → Hoa
Bình  → Lan
Chi   → Giang
Chi   → Huy
Dũng  → Khánh
Minh  → Oanh
Oanh  → Phúc
```

There are still 10 direct management links in total, yet **the result grain is one row per manager–report relationship**, not one row per manager.

### 6.2. Counting Each Person's Direct Reports

```sql
SELECT
    m.employee_id,
    m.full_name AS manager_or_employee_name,
    COUNT(e.employee_id) AS direct_report_count
FROM employees AS m
LEFT JOIN employees AS e
    ON e.manager_id = m.employee_id
GROUP BY m.employee_id, m.full_name
ORDER BY direct_report_count DESC, m.employee_id;
```

Example:

| employee_id | full_name | direct_report_count |
|---:|---|---:|
| 2 | Bình | 3 |
| 1 | An | 2 |
| 3 | Chi | 2 |
| 4 | Dũng | 1 |
| 10 | Minh | 1 |
| 11 | Oanh | 1 |
| 5 | Hoa | 0 |
| ... | ... | ... |

Because `LEFT JOIN` keeps employees who have no direct reports, you must use **`COUNT(e.employee_id)`**, not `COUNT(*)` by default:

- `COUNT(e.employee_id)` counts only actual matched direct reports.
- For an employee with no reports, `LEFT JOIN` still outputs **one left-side row** with `e.employee_id = NULL`. `COUNT(*)` would count that row and return **1** instead of 0.

With `manager_id` as a single column referencing a primary key, each employee matches at most one direct manager; thus the count is not duplicated by the management link. Once you join another one-to-many table, recheck **granularity** before counting.

### 6.3. Selecting Only People with at Least Two Direct Reports

```sql
SELECT
    m.employee_id,
    m.full_name,
    COUNT(e.employee_id) AS direct_report_count
FROM employees AS m
LEFT JOIN employees AS e
    ON e.manager_id = m.employee_id
GROUP BY m.employee_id, m.full_name
HAVING COUNT(e.employee_id) >= 2
ORDER BY direct_report_count DESC, m.employee_id;
```

Result: **Bình (3)**, **An (2)**, **Chi (2)**. `HAVING` filters **manager groups** after counting reports, whereas `WHERE` filters **rows before grouping**.

## 7. SELF JOIN to Compare Employees with Their Managers

When a link points to another row in the same table, you can compare **attributes across the two roles**, not just display names.

### 7.1. Employees Earning More Than Their Manager

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    e.salary_million AS employee_salary,
    m.full_name AS manager_name,
    m.salary_million AS manager_salary
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE e.salary_million > m.salary_million
ORDER BY e.employee_id;
```

In our sample data, there are two cases:

| employee_name | employee_salary | manager_name | manager_salary |
|---|---:|---|---:|
| Hoa | 48 | Bình | 42 |
| Huy | 46 | Chi | 43 |

This is merely a numeric comparison example; it **does not imply** employees must always earn less than their managers in real life.

To find cases where salary **equals** the manager's salary:

```sql
SELECT e.full_name AS employee_name, m.full_name AS manager_name
FROM employees AS e
JOIN employees AS m ON e.manager_id = m.employee_id
WHERE e.salary_million = m.salary_million;
-- Lan and Bình in the sample dataset.
```

### 7.2. Comparing Department with Manager's Department

Requirement: "Employees working in a different department from their direct manager."

```sql
SELECT
    e.full_name AS employee_name,
    e.department AS employee_department,
    m.full_name AS manager_name,
    m.department AS manager_department
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE e.department <> m.department
ORDER BY e.employee_id;
```

In the sample data, Bình and Chi report to An in `Điều hành`, so they belong to the different-department cases. All remaining relationships share the same department in this model.

`<>` is the **not-equal** operator. If either attribute allows `NULL`, the comparison can evaluate to `UNKNOWN`; to treat `NULL` as a distinct state, PostgreSQL offers `IS DISTINCT FROM`, or you must write an explicit condition per DBMS.

### 7.3. Do Not Confuse Roles with Table Types

Both roles `e` and `m` in the same SQL query read from `employees`, yet they can inspect **different columns** as needed. For instance, `m.department` is the manager's department, while `e.department` is the employee's department. Naming outputs clearly like `employee_department` and `manager_department` avoids confusion when reading results.

## 8. SELF JOIN to Find Two Rows Sharing an Attribute

SELF JOIN is not restricted to parent–child hierarchies. Whenever you need to **form pairs of rows within the same table**, use two aliases to compare them.

### 8.1. Pairs of Employees in the Same Department

Requirement: "List **every pair of distinct employees** in the same department, without repeating reversed pairs."

```sql
SELECT
    a.department,
    a.employee_id AS first_employee_id,
    a.full_name AS first_employee,
    b.employee_id AS second_employee_id,
    b.full_name AS second_employee
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department
   AND a.employee_id < b.employee_id
ORDER BY a.department, a.employee_id, b.employee_id;
```

**The two conditions serve two distinct roles:**

1. `a.department = b.department`: pairs only people in the same department.
2. `a.employee_id < b.employee_id`: keeps only one direction of each pair and **excludes pairing someone with themselves**.

Because `employee_id` is a non-`NULL` primary key, `<` guarantees:

```text
(2, 4) is kept because 2 < 4.
(4, 2) is dropped because 4 < 2 is FALSE.
(2, 2) is dropped because 2 < 2 is FALSE.
```

Thus, the pair `(Bình, Dũng)` appears only once; there will be no reversed pair `(Dũng, Bình)`.

### 8.2. Counting Pairs and Row Growth

For a department with `n` distinct employees, the number of **unordered** pairs is:

\[
\binom{n}{2}=\frac{n(n-1)}{2}
\]

In the sample data:

| Department | Employees | Distinct pairs |
|---|---:|---:|
| Điều hành | 1 | 0 |
| Kỹ thuật | 5 | 10 |
| Kinh doanh | 3 | 3 |
| Vận hành | 3 | 3 |
| **Total** | **12** | **16** |

The same-department SELF JOIN above produces **16 pairs**. A 5-person department generates 10 rows; if a department has 10,000 people, the pair count approaches 50 million. Therefore, use pair-generating joins when the problem **genuinely needs each pair**, not when you merely need headcounts per department.

If you only need employee counts per department:

```sql
SELECT department, COUNT(*) AS employee_count
FROM employees
GROUP BY department
ORDER BY department;
```

No SELF JOIN is needed; `GROUP BY` directly is simpler.

### 8.3. Without a Deduplicating Pair Condition

```sql
-- Warning: pairs (a,b), (b,a), and (a,a).
SELECT a.employee_id, b.employee_id
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department;
```

For a department of `n` people, checking only the same department produces **n × n** pairs, including each person with themselves.

Replacing `a.employee_id < b.employee_id` with `a.employee_id <> b.employee_id` removes `(a,a)` pairs, yet **both `(a,b)` and `(b,a)` still remain**. Thus:

| Extra condition | `(a,a)` pairs | Reversed pairs `(a,b)` and `(b,a)` |
|---|---|---|
| None | Yes | Both |
| `a.employee_id <> b.employee_id` | No | Both |
| `a.employee_id < b.employee_id` | No | Only one direction |

**Choose `<` when the pair relationship is symmetric**, meaning `(a,b)` and `(b,a)` have the same meaning. If both directions are meaningful by role—such as "A sent a message to B" vs. "B sent to A"—do not arbitrarily drop one direction.

## 9. Finding Peers with the Same Direct Manager

Two employees are **direct-report peers** if their `manager_id` values are equal and non-`NULL`.

```sql
SELECT
    a.manager_id,
    a.employee_id AS first_id,
    a.full_name AS first_employee,
    b.employee_id AS second_id,
    b.full_name AS second_employee
FROM employees AS a
JOIN employees AS b
    ON a.manager_id = b.manager_id
   AND a.employee_id < b.employee_id
ORDER BY a.manager_id, a.employee_id, b.employee_id;
```

The result has:

- Under An: `(Bình, Chi)`.
- Under Bình: `(Dũng, Hoa)`, `(Dũng, Lan)`, `(Hoa, Lan)`.
- Under Chi: `(Giang, Huy)`.

Total **5 pairs**. Managers with only one direct report produce no pairs under `<`.

### 9.1. Why Do Two Root Employees with `manager_id = NULL` Not Pair Up?

Both An and Minh have `manager_id = NULL`, yet SQL **does not evaluate `NULL = NULL` as `TRUE`**. Thus, the condition:

```sql
a.manager_id = b.manager_id
```

does not pair them. This makes business sense: two people having no recorded manager **does not mean they report to the same person**.

PostgreSQL provides `NULL`-safe comparisons like `IS NOT DISTINCT FROM`, yet you **should not use it** here just to pair two roots, as it alters the meaning of "same manager".

To display the **shared manager's name**, join the same table a third time:

```sql
SELECT
    m.full_name AS shared_manager,
    a.full_name AS first_employee,
    b.full_name AS second_employee
FROM employees AS a
JOIN employees AS b
    ON a.manager_id = b.manager_id
   AND a.employee_id < b.employee_id
JOIN employees AS m
    ON m.employee_id = a.manager_id
ORDER BY m.employee_id, a.employee_id, b.employee_id;
```

Here there are **three roles** from the same table:

```text
employees a  ─┐
              ├── same manager_id ──> employees m
employees b  ─┘
```

A table can appear multiple times with different aliases; SELF JOIN is not limited to two occurrences.

### 9.2. Two People in the Same Department May Not Share a Manager

In the sample table, Bình, Dũng, Hoa, Khánh, and Lan are all in `Kỹ thuật`. Yet:

- Dũng, Hoa, and Lan report directly to Bình.
- Khánh reports to Dũng.
- Bình reports to An.

`a.department = b.department` forms **same-department** pairs, while `a.manager_id = b.manager_id` forms **same-direct-manager** pairs. They reflect two different relationships; use the column that matches the question.

## 10. LEFT SELF JOIN and Placement of `ON` vs. `WHERE`

A common mistake is putting a condition on the **right-side** table in `WHERE` after a `LEFT JOIN`, which drops unmatched rows.

Requirement: "For **every employee**, count their direct reports in the `Kỹ thuật` department."

### 10.1. Condition in `ON` Preserves All Employees

```sql
SELECT
    m.employee_id,
    m.full_name,
    COUNT(r.employee_id) AS engineering_report_count
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
   AND r.department = 'Kỹ thuật'
GROUP BY m.employee_id, m.full_name
ORDER BY m.employee_id;
```

The condition `r.department = 'Kỹ thuật'` only limits **which right-side rows match**, without dropping left-side employees. The result still has **12 rows**, where:

- Bình has **3** direct reports in `Kỹ thuật`: Dũng, Hoa, Lan.
- Dũng has **1** direct report in `Kỹ thuật`: Khánh.
- Everyone else has **0** direct reports in `Kỹ thuật`.

### 10.2. Same Condition in `WHERE` Drops Unmatched Rows

```sql
SELECT
    m.employee_id,
    m.full_name,
    COUNT(r.employee_id) AS engineering_report_count
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
WHERE r.department = 'Kỹ thuật'
GROUP BY m.employee_id, m.full_name
ORDER BY m.employee_id;
```

For employees without qualifying reports, `r.department` is `NULL`; comparing `NULL = 'Kỹ thuật'` returns `UNKNOWN`, so `WHERE` eliminates those rows. The second query keeps only people **who have engineering reports**, not "every employee".

**Rule:** with `LEFT JOIN`, put conditions controlling **which right-side rows can match** in `ON` if you still want to keep the entire left side. Put conditions in `WHERE` when you genuinely want to **filter the joined result rows**.

## 11. Two-Level SELF JOIN: Employee, Manager, and Manager's Manager

One SELF JOIN traverses one relationship hop. If you need two hops from employee to manager and **upper-level manager** (*grandmanager*), you can use the same table three times:

```sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS direct_manager,
    gm.full_name AS manager_of_manager
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
LEFT JOIN employees AS gm
    ON m.manager_id = gm.employee_id
ORDER BY e.employee_id;
```

For Khánh:

```text
Khánh (8) ──manager_id=4──> Dũng (4)
                                    │
                              manager_id=2
                                    ▼
                                 Bình (2)
```

So the result includes:

| employee_name | direct_manager | manager_of_manager |
|---|---|---|
| Khánh | Dũng | Bình |
| Dũng | Bình | An |
| Hoa | Bình | An |
| Phúc | Oanh | Minh |
| An | `NULL` | `NULL` |

Using `LEFT JOIN` at both levels keeps people near the root and people without managers. If you used `INNER JOIN` at the second hop, anyone lacking a **manager's manager** would be dropped.

### 11.1. Three Uses of the Same Table Create Three Roles

- `e`: the employee being reported on.
- `m`: `e`'s direct manager.
- `gm`: `m`'s direct manager.

There is no separate `grandmanagers` table. We simply traverse the employees table along the `manager_id` chain.

### 11.2. How Many Levels Can Fixed SELF JOINs Handle?

A query adding aliases handles a **fixed, known** number of levels. To display 3 levels, you can add a fourth alias; for 4 levels, add a fifth alias. Yet if depth could be 2, 10, or 50 and is unknown beforehand, manually adding SELF JOINs does not scale. That scenario calls for **recursive queries** or another hierarchical data representation.

## 12. SELF JOIN vs. Recursive Queries: Choosing the Right Tool

Standard SELF JOIN handles well:

- **Single-level** relationships: employee → manager.
- **Fixed two-level** relationships: employee → manager → manager's manager.
- Comparing **two rows** on a shared condition.
- Counting **direct reports**.

However, the question "list **all direct and indirect reports** under Bình, regardless of depth" requires following the link repeatedly until no new nodes remain.

PostgreSQL supports `WITH RECURSIVE`:

```sql
WITH RECURSIVE org_tree AS (
    -- Root of the branch to inspect.
    SELECT
        employee_id,
        full_name,
        manager_id,
        0 AS depth,
        ARRAY[employee_id] AS visited_ids
    FROM employees
    WHERE employee_id = 2

    UNION ALL

    -- Traverse from current employee to direct reports.
    SELECT
        e.employee_id,
        e.full_name,
        e.manager_id,
        t.depth + 1,
        t.visited_ids || e.employee_id
    FROM employees AS e
    JOIN org_tree AS t
        ON e.manager_id = t.employee_id
    WHERE NOT (e.employee_id = ANY(t.visited_ids))
)
SELECT employee_id, full_name, manager_id, depth
FROM org_tree
ORDER BY depth, employee_id;
```

Result for the branch starting at Bình (`employee_id=2`):

| employee_id | full_name | depth |
|---:|---|---:|
| 2 | Bình | 0 |
| 4 | Dũng | 1 |
| 5 | Hoa | 1 |
| 9 | Lan | 1 |
| 8 | Khánh | 2 |

`depth = 0` is Bình himself, `depth = 1` are direct reports, and `depth = 2` are indirect reports. The `visited_ids` array column uses a PostgreSQL feature to avoid revisiting an ID already on the **same traversal path**, preventing infinite loops if cycles exist in the data. This is an advanced technique, not a prerequisite for basic SELF JOIN.

### 12.1. When Is Recursion Unnecessary?

If you only need the **direct manager's name**, a single-level SELF JOIN is easier to read and usually preferable. Do not reach for a recursive query for a fixed-depth relationship merely because the table represents a hierarchy.

### 12.2. Limitations to Know

- Self-referencing `manager_id` models **at most one direct manager per employee**. A "one employee reports to multiple managers" model requires a junction table such as `employee_managers(employee_id, manager_id)` rather than a single `manager_id` column.
- A foreign key guarantees **the referenced ID exists**, but **does not prevent multi-hop cycles**.
- Recursive queries carry their own cost and data-validation requirements, especially on large or malformed hierarchies.
- Do not equate direct report count with **direct plus indirect** report count. The two metrics are computed with different logic.

## 13. Detecting People Who Manage Nobody: `LEFT JOIN` and `NOT EXISTS`

Requirement: "Which employees **have no direct reports**?"

Approach 1 — `LEFT SELF JOIN`:

```sql
SELECT
    m.employee_id,
    m.full_name
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
WHERE r.employee_id IS NULL
ORDER BY m.employee_id;
```

Here, the left side `m` is the potential manager; the right side `r` is the direct report. After `LEFT JOIN`, if `r.employee_id IS NULL`, we know **no matching direct report exists**.

Result: Hoa, Giang, Huy, Khánh, Lan, and Phúc — **6 employees**.

Approach 2 — `NOT EXISTS`:

```sql
SELECT
    m.employee_id,
    m.full_name
FROM employees AS m
WHERE NOT EXISTS (
    SELECT 1
    FROM employees AS r
    WHERE r.manager_id = m.employee_id
)
ORDER BY m.employee_id;
```

`NOT EXISTS` asks "does at least one direct report exist?". It also returns the 6 employees in the sample dataset.

### 13.1. Do Not Confuse "Has No Manager" with "Manages Nobody"

These two conditions:

```sql
-- Has no assigned manager:
WHERE e.manager_id IS NULL

-- Has no direct reports:
WHERE NOT EXISTS (
    SELECT 1 FROM employees AS r
    WHERE r.manager_id = e.employee_id
)
```

are not the same. An and Minh have **`manager_id IS NULL`**, yet both **have direct reports**. Khánh has Dũng as a manager, yet **has no direct reports**.

Employees with no direct reports are sometimes called **leaf nodes** in a tree; employees with no manager are called **root nodes**. Root and leaf are completely different roles.

## 14. Data Integrity Queries Within the Same Table

SELF JOIN helps read data and can also help detect invalid intra-table relationships.

### 14.1. Detecting References to Non-Existent Managers

When a foreign key is missing or temporarily disabled:

```sql
SELECT
    e.employee_id,
    e.full_name,
    e.manager_id
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE e.manager_id IS NOT NULL
  AND m.employee_id IS NULL
ORDER BY e.employee_id;
```

On the sample table, the result is **empty** because the foreign key requires any non-`NULL` `manager_id` to point to an existing ID. This query is helpful when inspecting legacy data or staging tables before adding constraints.

### 14.2. Detecting Direct Self-Management

```sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = employee_id;
```

On the sample table, the `CHECK` constraint forbids this data, so the result is empty.

This illustrates an important point: **not every intra-table rule needs a SELF JOIN**. When comparing two columns **on the exact same row**, `WHERE manager_id = employee_id` suffices. SELF JOIN is needed when matching or comparing **one row against another row**.

### 14.3. Cycles Across Multiple Employees

Suppose data has links A → B, B → C, and C → A. Each `manager_id` still points to an existing ID, and nobody directly points to themselves. Thus, a foreign key plus `manager_id <> employee_id` does not prevent this cycle.

Detecting arbitrary-length cycles may require recursive queries, path tracking, or update-time business/constraint checks. A two-level SELF JOIN can catch exact two-step cycles in some structures, but does not generalize to cycles of arbitrary length.

## 15. SELF JOIN with `NULL`, Keys, and Uniqueness

### 15.1. Why Does a Primary Key on the Referenced Side Matter?

With:

```sql
e.manager_id = m.employee_id
```

`m.employee_id` is a primary key, so **each employee e matches at most one row m**. That ensures `LEFT JOIN` returns at most one row per input employee, and `INNER JOIN` never duplicates rows due to duplicate manager IDs.

If the right side joins on a non-unique column:

```sql
-- Not a management link, just pairing employees in the same department:
SELECT a.employee_id, b.employee_id
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department;
```

one row `a` can match **many rows `b`**. This is a many-to-many join on `department`, causing row counts to jump sharply. **Uniqueness of the join key**, not whether the two sources come from the same table or different tables, determines how many rows can be produced.

### 15.2. `NULL` in `manager_id`

In SQL:

```sql
NULL = 1       -- UNKNOWN
NULL = NULL    -- UNKNOWN
```

This illustrates logical semantics, not standalone executable syntax in every SQL client. Because comparing `NULL` does not return `TRUE`, a row with `manager_id IS NULL` will not match via `e.manager_id = m.employee_id`.

Use `LEFT JOIN` when you want to keep such rows; use `WHERE e.manager_id IS NULL` when you want to **select specifically people with no assigned manager**.

### 15.3. One Person Can Be Both Manager and Direct Report

Do not imagine that aliases `m` and `e` split the table into two mutually exclusive sets. In the sample data, Bình:

- Is a **direct report** of An in `(Bình → An)`.
- Is a **manager** of Dũng, Hoa, and Lan in other links.

Bình can perfectly well appear under alias `e` in one result row and under alias `m` in several other rows. Aliases represent **roles in each join step**, not fixed employee categories.

## 16. SELF JOIN and Granularity After Additional Joins

When joining additional tables, know **what one result row represents**.

For example:

```sql
SELECT
    m.full_name AS manager_name,
    r.full_name AS report_name
FROM employees AS m
JOIN employees AS r
    ON r.manager_id = m.employee_id;
```

Each row is a **manager–direct report** relationship. If you then join `report_tasks` containing multiple tasks per direct report:

```sql
SELECT
    m.full_name AS manager_name,
    r.full_name AS report_name,
    t.task_id
FROM employees AS m
JOIN employees AS r
    ON r.manager_id = m.employee_id
JOIN report_tasks AS t
    ON t.employee_id = r.employee_id;
```

a direct report can appear **multiple times**, once per task. At that point, `COUNT(*)` counts **post-JOIN rows**, no longer unique direct reports.

If the requirement is counting direct reports, query `employees` at the right grain or aggregate tasks before joining; in some cases `COUNT(DISTINCT r.employee_id)` works once you understand why rows repeat.

**Do not use `DISTINCT` as a universal bandage** for flawed joins. It can mask valid one-to-many relationships or collapse distinct records that happen to share displayed values.

## 17. Performance and Indexes with SELF JOIN

A SELF JOIN is still a JOIN: the DBMS must locate pairs of rows satisfying `ON`. Factors affecting performance include:

- Number of rows in the table.
- Selectivity and uniqueness of the join columns.
- Indexes on keys used to locate related rows.
- `WHERE` filtering before or after the JOIN under valid semantics.
- Result pair count, especially in SELF JOINs generating same-attribute pairs.

### 17.1. Primary Keys and Foreign Keys Do Not Automatically Index Both Sides

In PostgreSQL, `PRIMARY KEY (employee_id)` creates an index supporting manager lookups by `employee_id`. However, declaring **foreign key `manager_id REFERENCES employees(employee_id)` does not automatically create an index on `manager_id`**.

If the application frequently asks "who reports to this manager?", an index can help:

```sql
CREATE INDEX idx_employees_manager_id
ON employees(manager_id);
```

Example query benefiting from it:

```sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
```

On a temp table with only 12 rows, the database may still choose a sequential scan because it is simpler; that does not mean the index is useless when the real table grows large.

### 17.2. Same-Attribute Pairs Grow Quadratically

Be cautious with same-department pair SELF JOINs when departments have many members:

```sql
SELECT a.employee_id, b.employee_id
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department
   AND a.employee_id < b.employee_id;
```

If a group has `n` rows, the pair count is `n(n-1)/2`. Adding indexes does not change the fact that **the result itself can be huge**. If your goal is merely detecting "at least two people in the same department" or counting groups, consider `GROUP BY`, `HAVING`, or `EXISTS` instead of enumerating every pair.

### 17.3. Inspect Execution Plans When Needed

PostgreSQL supports:

```sql
EXPLAIN
SELECT e.employee_id, m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

The plan may use nested loop, hash join, or other strategies depending on data and statistics. **SELF JOIN does not force** the database to loop row by row the way a learner might picture; SQL describes the desired relationship, and the optimizer chooses the algorithm.

## 18. Differences from Seemingly Similar Techniques

| Technique | Purpose | When to use |
|---|---|---|
| **SELF JOIN** | Connect two or more **rows/roles** within the same table | Employee–manager, category–parent, peer pairs |
| **JOIN two different tables** | Connect entities across two table types | Orders–customers, orders–details |
| **`GROUP BY`** | Collapse multiple rows into groups for aggregation | Headcount per department, salary sum per department |
| **`EXISTS`/`NOT EXISTS`** | Test existence of related rows | Who has or lacks direct reports |
| **Recursive CTE** | Traverse variable-depth relationships | All multi-level subordinates, category paths |
| **Window functions** | Compute across groups while preserving detail rows | Rank employees by salary within department |

A SELF JOIN can sometimes be replaced by a correlated subquery, `EXISTS`, or a window function. However, those formulations can **differ in granularity**, **differ in `NULL` handling**, or **differ in suitability for returning columns from the related row**. There is no single "always best" syntax; choose the technique that fits the requirement.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not giving two aliases to a self-joined table | Ambiguous column names, hard to distinguish roles | Use `employees e` and `employees m`, always qualify `e.column`/`m.column` |
| Joining `e.employee_id = m.employee_id` when looking for managers | Pairs each row with itself instead of its manager | Use `e.manager_id = m.employee_id` |
| Using `INNER JOIN` and assuming all employees are returned | Drops employees with `manager_id = NULL` | Use `LEFT JOIN` when all employees must be kept |
| Using `COUNT(*)` after `LEFT JOIN` to count reports | Employees with zero reports get counted as 1 | Use `COUNT(r.employee_id)` |
| Putting `r.department = ...` in `WHERE` after `LEFT JOIN` | Drops employees without matching reports | Put right-side matching filters in `ON` to keep all left rows |
| Pairing same-department employees without excluding self-pairs | `(a,a)` and reversed pairs inflate row counts | Use `a.employee_id < b.employee_id` for unordered pairs |
| Using only `a.employee_id <> b.employee_id` to deduplicate | Both `(a,b)` and `(b,a)` still appear | Use `<` or a unique ordering rule |
| Treating `manager_id = NULL` as a shared manager | People without managers get paired as peers | Use ordinary `=`; `NULL` is not a manager ID |
| Thinking managers and employees are disjoint sets | Misses people who both report and manage | Aliases denote roles, not fixed person categories |
| Using one SELF JOIN to find all multi-level reports | Finds only direct reports | Use `WITH RECURSIVE` for arbitrary depth |
| Using `SUM` after a one-to-many JOIN without checking grain | Numbers get multiplied | Aggregate at the right grain or pick an appropriate source |
| Assuming a foreign key prevents all cycles | Cycles like A → B → C → A can still exist | Add cycle checks on updates |
| Assuming a foreign key auto-indexes `manager_id` | Subordinates lookup can be slow on large tables | Consider a dedicated index based on query frequency |

## 20. Self-Practice Exercises

All exercises use the `employees` temporary table from Section 3. Before writing SQL, identify **each alias's role** and **what each result row represents**.

### Exercise 1 — Employees and Managers

Write a query retrieving `employee_id`, employee name, and direct manager name, **keeping An and Minh**. Sort by `employee_id` ascending. Why is `LEFT JOIN` needed?

### Exercise 2 — Employees Under a Specific Manager

List all **direct** reports of Bình (`employee_id=2`), along with the manager's name, sorted by report ID. Predict which people will be returned.

### Exercise 3 — Count Direct Reports

Write a query counting direct reports for **every employee**, including those who manage nobody. Why is `COUNT(*)` unsuitable with `LEFT JOIN`?

### Exercise 4 — Salary Higher Than Manager

Find employees whose `salary_million` is greater than their direct manager's. Predict the row count and employee names.

### Exercise 5 — Peers Sharing a Manager

List **each pair** of employees who share the same `manager_id`, without pairing anyone with themselves and without repeating reversed pairs. Why does `a.employee_id < b.employee_id` satisfy both requirements?

### Exercise 6 — Same Department

Count distinct employee pairs in the `Kỹ thuật` department. There are 5 employees in that department; predict the pair count before writing SQL.

### Exercise 7 — Two Levels Up

Write a query displaying employee, direct manager, and manager's manager. Identify the **two-level manager** of Khánh and of Phúc.

### Exercise 8 — Root Nodes and Leaf Nodes

Write two separate queries:

1. Employees **with no assigned manager**.
2. Employees **with no direct reports**.

Why do the two results differ?

### Exercise 9 — `ON` vs. `WHERE` Conditions

Compare two ways of getting each employee's count of `Kỹ thuật` direct reports:

```sql
-- Option A:
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
   AND r.department = 'Kỹ thuật'
```

```sql
-- Option B:
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
WHERE r.department = 'Kỹ thuật'
```

Which option keeps all 12 left-side employees? Which drops people without qualifying reports?

### Exercise 10 — Multi-Level Relationships

To retrieve all direct **and indirect** reports of An, is a single SELF JOIN with two aliases enough? State the appropriate approach and how to prevent infinite loops if data contains cycles.

### Exercise 11 — Detecting Bad Data

Write an SQL query to find employees whose `manager_id` is non-`NULL` yet no corresponding manager exists. On our practice table with a foreign key, what will the query return?

### Exercise 12 — Thinking About Post-JOIN Grain

One manager has two direct reports, and each report has three tasks in `report_tasks`. If you join manager → report → task, how many rows can appear for that manager? To count **direct reports** instead of **tasks**, which calculation approach would you choose?

<details>
<summary>Answer hints</summary>

**Exercise 1:** Use `LEFT JOIN` to keep the two employees with `manager_id = NULL`:

```sql
SELECT e.employee_id, e.full_name AS employee_name,
       m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

**Exercise 2:** Bình's direct reports are **Dũng, Hoa, Lan**:

```sql
SELECT e.employee_id, e.full_name AS report_name,
       m.full_name AS manager_name
FROM employees AS e
JOIN employees AS m ON e.manager_id = m.employee_id
WHERE m.employee_id = 2
ORDER BY e.employee_id;
```

**Exercise 3:** Each row must be **one employee**, including employees with 0 direct reports:

```sql
SELECT m.employee_id, m.full_name,
       COUNT(r.employee_id) AS direct_report_count
FROM employees AS m
LEFT JOIN employees AS r ON r.manager_id = m.employee_id
GROUP BY m.employee_id, m.full_name
ORDER BY m.employee_id;
```

`COUNT(*)` counts the padded row preserved by `LEFT JOIN`, causing people with zero reports to be counted as 1.

**Exercise 4:** The two employees are **Hoa** and **Huy**:

```sql
SELECT e.full_name AS employee_name, m.full_name AS manager_name
FROM employees AS e
JOIN employees AS m ON e.manager_id = m.employee_id
WHERE e.salary_million > m.salary_million
ORDER BY e.employee_id;
```

**Exercise 5:** Pairs appear only once because the smaller ID is always in position `a`:

```sql
SELECT a.full_name AS first_employee,
       b.full_name AS second_employee
FROM employees AS a
JOIN employees AS b
    ON a.manager_id = b.manager_id
   AND a.employee_id < b.employee_id
ORDER BY a.employee_id, b.employee_id;
```

There are **5 pairs** from the sample data.

**Exercise 6:** `5 * 4 / 2 = 10` pairs:

```sql
SELECT COUNT(*) AS engineering_pair_count
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department
   AND a.employee_id < b.employee_id
WHERE a.department = 'Kỹ thuật';
```

**Exercise 7:** Khánh → Dũng → **Bình**; Phúc → Oanh → **Minh**.

```sql
SELECT e.full_name AS employee_name,
       m.full_name AS direct_manager,
       gm.full_name AS manager_of_manager
FROM employees AS e
LEFT JOIN employees AS m ON e.manager_id = m.employee_id
LEFT JOIN employees AS gm ON m.manager_id = gm.employee_id
ORDER BY e.employee_id;
```

**Exercise 8:** Two roots are **An, Minh**; six leaf nodes are **Hoa, Giang, Huy, Khánh, Lan, Phúc**:

```sql
-- Roots:
SELECT employee_id, full_name
FROM employees
WHERE manager_id IS NULL
ORDER BY employee_id;

-- Leaves:
SELECT e.employee_id, e.full_name
FROM employees AS e
WHERE NOT EXISTS (
    SELECT 1 FROM employees AS r
    WHERE r.manager_id = e.employee_id
)
ORDER BY e.employee_id;
```

**Exercise 9:** Option A keeps **all 12 employees** and counts 0 for those without `Kỹ thuật` direct reports. Option B keeps only people who have at least one `Kỹ thuật` direct report; in the sample data, those are **Bình and Dũng**.

**Exercise 10:** A single two-alias SELF JOIN only steps one hop. Use `WITH RECURSIVE` following `r.manager_id = parent.employee_id` to traverse multiple levels, while tracking visited IDs or using DBMS-appropriate cycle detection. If you only want **subordinates** excluding An, filter out the root row `depth=0` in the result.

**Exercise 11:** Use `LEFT JOIN` and find rows with a reference that lacks a matching row:

```sql
SELECT e.employee_id, e.manager_id
FROM employees AS e
LEFT JOIN employees AS m ON e.manager_id = m.employee_id
WHERE e.manager_id IS NOT NULL
  AND m.employee_id IS NULL;
```

Empty result on the sample table with a valid foreign key.

**Exercise 12:** Two reports × three tasks each = **6 rows** after joining tasks. To count direct reports, it is best to count on the **manager–report** relationship before joining tasks, or where appropriate use `COUNT(DISTINCT report.employee_id)` once you understand why rows repeat.

</details>

## 21. Principles to Remember

**SELF JOIN = one table, multiple roles, one relationship condition.** When writing a query, start with three questions:

1. **What are the two roles?** For example, employee `e` and manager `m`, or two employees `a` and `b`.
2. **Which join condition reflects the true relationship?** For direct management: `e.manager_id = m.employee_id`; for same department: `a.department = b.department`.
3. **Which rows should the result preserve and at what grain?** INNER JOIN keeps only matches; LEFT JOIN keeps the entire left side; pair-generating SELF JOINs can multiply row counts substantially.

Three foundational patterns:

```sql
-- An employee with their manager if any.
SELECT e.full_name, m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id;

-- Count direct reports, including those with 0 reports.
SELECT m.employee_id, COUNT(r.employee_id) AS direct_report_count
FROM employees AS m
LEFT JOIN employees AS r
    ON r.manager_id = m.employee_id
GROUP BY m.employee_id;

-- Each pair of same-department employees exactly once.
SELECT a.employee_id AS first_id, b.employee_id AS second_id
FROM employees AS a
JOIN employees AS b
    ON a.department = b.department
   AND a.employee_id < b.employee_id;
```

Remember to check **`NULL`**, **key uniqueness**, **`ON`/`WHERE` placement**, **post-JOIN grain**, and **the difference between single-hop links and full multi-level hierarchies**. Once you clearly express each alias's role, SELF JOIN becomes a readable technique for modeling and analyzing relationships inside a single SQL table.
