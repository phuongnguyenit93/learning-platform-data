# Natural Join: Theoretical Meaning and Attribute Name Dependency

## 1. A Concise Join Whose Meaning Can Easily Shift

Suppose a learning management system has two tables:

- `students(student_id, full_name, status)`: `status` denotes **student account status**, such as `ACTIVE` or `INACTIVE`.
- `enrollments(enrollment_id, student_id, course_id, status)`: `status` denotes **enrollment status**, such as `ENROLLED`, `COMPLETED`, or `CANCELLED`.

We want to retrieve enrollments along with student names. A very convenient-looking statement:

```sql
SELECT *
FROM students NATURAL JOIN enrollments;
```

Beginners may assume the join will use `student_id`. In fact, **`NATURAL JOIN` automatically selects all columns with matching names between both sides**. In this example, it requires **both `student_id` and `status` to be equal**. Yet the two `status` columns describe two different kinds of state; the result may quietly come back empty or drop rows in a way that is hard to notice.

That is why the **Relational Algebra** chapter of **DATABASE_FUNDAMENTALS** needs a dedicated lesson on **natural join**: an operation with a clean mathematical definition, yet when brought into SQL, inferring join conditions from **attribute names** introduces a dependency on schema structure.

Within the course scope of relational and non-relational database foundations, keys, constraints, SQL, transactions, and data warehouse design, learners need to distinguish **theoretical join definitions** from **appropriate syntax choices in real-world applications**.

After this lesson, you can:

1. Define natural join via equality on **all identically named attributes**.
2. Compute natural join results by hand, including cases with multiple shared attributes.
3. Explain why the result retains **only one copy** of each attribute used for joining.
4. Distinguish `NATURAL JOIN`, `JOIN ... USING (...)`, and `JOIN ... ON ...`.
5. Predict consequences when renaming, adding columns, or accidentally reusing column names.
6. Distinguish set semantics of relational algebra from multiset semantics and `NULL` in SQL.
7. Choose query-writing styles that are easy to control, test, and maintain.

SQL examples use **PostgreSQL**; core principles apply broadly across relational DBMSs, while syntax and some implementation details should be verified against your DBMS.

---

## 2. Review of Essential Relational Algebra Components

In **relational algebra**, a relation is a set of *tuples* over defined attributes. Each operator takes one or more relations and returns a relation, enabling transformations to be composed into complex expressions.

| Notation | Name | General Effect |
| --- | --- | --- |
| `σ` (*sigma*) | Selection | Keeps rows satisfying a condition |
| `π` (*pi*) | Projection | Keeps needed attributes |
| `×` | Cartesian product | Pairs every row of two relations |
| `ρ` (*rho*) | Rename | Renames relation/attributes as needed |
| `⋈` | Join (without a condition, usually means natural join in lesson notation) | Combines compatible tuples on shared attributes |
| `∪`, `−` | Union, difference | Combines/excludes tuples according to set rules |

For example, given relation `Students(student_id, full_name)`, the expression:

\[
\pi_{\text{student\_id}}(\text{Students})
\]

extracts attribute `student_id`. In **set-based** relational algebra, duplicate tuples are not retained multiple times; ordinary SQL has different rules, discussed in Section 9.

Natural join can be explained by combining **Cartesian product, filtering on shared attributes, and projecting away duplicate copies of join attributes**.

## 3. Exact Definition of Natural Join

Suppose we have two relations:

\[
R(A,B,C),\qquad S(B,C,D).
\]

The two relations share the **set of identically named attributes** `{B,C}`.

Natural join:

\[
R\bowtie S
\]

keeps only pairs of tuples `r` in R and `s` in S satisfying:

\[
r.B=s.B \quad\text{and}\quad r.C=s.C.
\]

The result has the attribute schema:

\[
(A,B,C,D).
\]

In the result, `B` and `C` **each appear only once**, rather than having `R.B` and `S.B` as two separate columns.

### 3.1. Set-Based Formulation

Let `attrs(R)` and `attrs(S)` be the attribute sets; define:

\[
J=\operatorname{attrs}(R)\cap\operatorname{attrs}(S).
\]

Natural join takes tuples in R and S whose values are **equal on all attributes in J**, and then merges the shared attributes into single attributes in the result.

Conceptually, we can write:

\[
R\bowtie S
=
\{\,r\cup s
\mid r\in R,\ s\in S,\
r[J]=s[J]\,\}.
\]

Here `r∪s` is the union of two compatible attribute–value mappings, **not** SQL's `UNION` of two tables. Comparing `r[J]=s[J]` denotes equality on **every** attribute in J.

One can picture the join as computing `R × S`, filtering with equality conditions on each shared attribute, and removing duplicate columns by name. When using Cartesian product to construct a formal expression, copies of attributes must be renamed/qualified clearly enough not to confuse `R.B` with `S.B`.

### 3.2. Natural Join Does Not "Know" Foreign Keys

The DBMS does not determine natural join conditions by reading:

- Which table has a `PRIMARY KEY`;
- Which table a `FOREIGN KEY` references;
- 1–1 or 1–N relationships in an ER diagram;
- Which column "looks like an ID";
- Which column the application treats as a business key.

**The condition is inferred purely from columns sharing the same name** present on both sides. If identically named columns are semantically unrelated, natural join still forces them into the condition; if semantically linked columns have **different names**, natural join fails to discover the link.

This is the most important theoretical characteristic and also the biggest source of risk in practical SQL.

### 3.3. Every Shared Attribute Participates in the Condition

In the example `R(A,B,C)` and `S(B,C,D)`, natural join is not permitted to check only `B` and ignore `C`.

To join only on `B`, one must use a **conditional join** (*theta join/equijoin*) or rename the attribute excluded from joining beforehand; in SQL, use `JOIN ... USING (B)` or `JOIN ... ON R.B = S.B`.

## 4. Computing Natural Join by Hand with a Small Example

Consider relation `Departments(department_id, department_name)`:

| department_id | department_name |
| ---: | --- |
| 10 | Kỹ thuật |
| 20 | Dữ liệu |
| 30 | Vận hành |

And `Employees(employee_id, department_id, full_name)`:

| employee_id | department_id | full_name |
| ---: | ---: | --- |
| 101 | 10 | An |
| 102 | 10 | Bình |
| 103 | 20 | Chi |

The two relations share **exactly one** attribute name: `department_id`.

### 4.1. Selecting Compatible Pairs

- Department 10 pairs with employees 101 and 102.
- Department 20 pairs with employee 103.
- Department 30 **pairs with no employee**.

Natural join:

\[
\text{Departments}\bowtie\text{Employees}
\]

produces:

| department_id | department_name | employee_id | full_name |
| ---: | --- | ---: | --- |
| 10 | Kỹ thuật | 101 | An |
| 10 | Kỹ thuật | 102 | Bình |
| 20 | Dữ liệu | 103 | Chi |

Notice two points:

1. `department_id` in the result has only **one column**, even though it appeared in both input relations.
2. The resulting relation has **three** tuples; department 30 does not appear because this is an **inner natural join**, keeping only matching pairs.

### 4.2. Visual Diagram

```mermaid
flowchart LR
    D["Departments<br/>department_id, department_name"]
    E["Employees<br/>employee_id, department_id, full_name"]
    J["Natural join<br/>matches on department_id"]
    O["Result<br/>department_id, department_name,<br/>employee_id, full_name"]
    D --> J
    E --> J
    J --> O
```

Natural join **does not limit results to one per department**. If a department has ten employees, the result will have ten matching tuples when paired with that department. Multiplicity must be read from actual data and keys, not from the operator's name.

## 5. Corresponding SQL: NATURAL JOIN in PostgreSQL

To practice, create the following tables in a fresh test database.

### 5.1. Create Tables and Data

```sql
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL
                  REFERENCES departments(department_id),
    full_name TEXT NOT NULL
);

INSERT INTO departments(department_id, department_name)
VALUES
    (10, 'Kỹ thuật'),
    (20, 'Dữ liệu'),
    (30, 'Vận hành');

INSERT INTO employees(employee_id, department_id, full_name)
VALUES
    (101, 10, 'An'),
    (102, 10, 'Bình'),
    (103, 20, 'Chi');
```

### 5.2. Performing Natural Join

```sql
SELECT *
FROM departments NATURAL JOIN employees
ORDER BY department_id, employee_id;
```

The result consists of the three rows computed in Section 4. PostgreSQL treats `NATURAL JOIN` as an inner join automatically inferring **all** pairs of identically named columns. Here there is only `department_id`.

The full-keyword form can also be written:

```sql
SELECT *
FROM departments NATURAL INNER JOIN employees;
```

**Do not add `ON` or `USING` to a `NATURAL JOIN`** in standard PostgreSQL syntax: `NATURAL` already determines the join column set automatically. If you want to specify a condition, remove `NATURAL` and use `USING` or `ON`.

### 5.3. Comparison with USING

With the current schema, the query below has the exact same matching condition:

```sql
SELECT *
FROM departments
JOIN employees USING (department_id)
ORDER BY department_id, employee_id;
```

The crucial difference is that `USING (department_id)` **explicitly states** which column is used for joining. If tomorrow both tables get a new column named `status`, this query still joins solely on `department_id`.

`USING` can take multiple columns:

```sql
-- Syntax example if these columns exist on both sides:
-- JOIN some_table USING (tenant_id, employee_id)
```

Just like `NATURAL JOIN`, `USING` usually produces **one copy** of each column listed in `USING` in a `SELECT *` result.

### 5.4. Comparison with ON

```sql
SELECT
    e.employee_id,
    e.full_name,
    d.department_id,
    d.department_name
FROM employees AS e
JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY d.department_id, e.employee_id;
```

Here:

- The condition `e.department_id = d.department_id` appears explicitly.
- Column names can **differ** on the two sides: identical names are not required.
- The author decides which columns appear via `SELECT`.
- When extra conditions are needed, they can be added in `ON` without depending on coincidental matching column names.

**In maintainable application SQL**, `JOIN ... ON ...` or `JOIN ... USING (...)` is generally much easier to control semantically than `NATURAL JOIN`.

## 6. The Biggest Trap: Shared Column Name with Different Meaning

Now switch to a new learning dataset, independent of the department example.

### 6.1. Two `status` Columns Do Not Talk About the Same Thing

`students.status` indicates **student account status**:

- `ACTIVE`: can use account.
- `INACTIVE`: account temporarily inactive.

`enrollments.status` indicates **course enrollment status**:

- `ENROLLED`: currently enrolled.
- `COMPLETED`: completed.
- `CANCELLED`: cancelled.

Same name `status`, yet **different semantic domains**.

### 6.2. Create Tables, Data, and FK

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    status TEXT NOT NULL
           CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL
               REFERENCES students(student_id),
    course_id INTEGER NOT NULL
              REFERENCES courses(course_id),
    status TEXT NOT NULL
           CHECK (status IN ('ENROLLED', 'COMPLETED', 'CANCELLED'))
);

INSERT INTO students(student_id, full_name, status)
VALUES
    (1, 'An', 'ACTIVE'),
    (2, 'Bình', 'ACTIVE'),
    (3, 'Chi', 'INACTIVE');

INSERT INTO courses(course_id, course_name)
VALUES
    (10, 'SQL cơ bản'),
    (20, 'Thiết kế dữ liệu');

INSERT INTO enrollments(
    enrollment_id, student_id, course_id, status
) VALUES
    (101, 1, 10, 'ENROLLED'),
    (102, 1, 20, 'COMPLETED'),
    (103, 2, 10, 'ENROLLED'),
    (104, 3, 10, 'CANCELLED');
```

The dataset has **four valid enrollments**, as every `student_id` and `course_id` references an existing row.

### 6.3. Which Condition Did NATURAL JOIN Add?

The following query looks reasonable:

```sql
SELECT COUNT(*) AS row_count
FROM students NATURAL JOIN enrollments;
```

Yet the two tables share **two** attribute names:

```text
students:    student_id, full_name, status
enrollments: enrollment_id, student_id, course_id, status

Shared attribute set = {student_id, status}
```

Therefore, natural join is equivalent in **row-pair filtering condition** to:

```sql
SELECT COUNT(*) AS row_count
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id
 AND s.status = e.status;
```

In this dataset, `ACTIVE/INACTIVE` statuses do not overlap with `ENROLLED/COMPLETED/CANCELLED`, so **the result is 0 rows**.

All FKs are valid; the enrollments still exist. The query returns 0 because it **additionally joined on two status columns with different meanings**, not because of missing table data or broken FKs.

### 6.4. Query Matching Business Intent

To join students with enrollments, use only `student_id`:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.course_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id
ORDER BY e.enrollment_id;
```

| student_id | full_name | student_status | enrollment_id | course_id | enrollment_status |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | An | ACTIVE | 101 | 10 | ENROLLED |
| 1 | An | ACTIVE | 102 | 20 | COMPLETED |
| 2 | Bình | ACTIVE | 103 | 10 | ENROLLED |
| 3 | Chi | INACTIVE | 104 | 10 | CANCELLED |

Or, since the two linking columns share the same name:

```sql
SELECT
    student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e USING (student_id)
ORDER BY e.enrollment_id;
```

Both approaches **name columns clearly** and return **four enrollments**.

**Core lesson:** Identical column names are merely a **notational** coincidence, never proof that two columns express the same business fact.

## 7. A Schema Change Can Alter the Result of an Old Query

The most notable risk of `NATURAL JOIN` is **hidden dependency on the set of column names**. A developer does not need to touch a single line of SQL for the join condition to change after a schema change.

### 7.1. Simulating Before and After Adding the `status` Column

Without altering real tables, let us create two views with different column sets:

```sql
CREATE VIEW enrollments_before_status AS
SELECT enrollment_id, student_id, course_id
FROM enrollments;

CREATE VIEW enrollments_with_status AS
SELECT enrollment_id, student_id, course_id, status
FROM enrollments;
```

Now run:

```sql
SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments_before_status;
-- 4: only student_id has a matching name.

SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments_with_status;
-- 0: both student_id and status match names, yet status values differ in meaning.
```

In both statements, the `NATURAL JOIN` structure is identical; only the **attributes present on the right source** differ.

If an application originally had an enrollments table without `status`, and later added a `status` column for a completely different purpose, the old `NATURAL JOIN` query could **silently lose data**.

### 7.2. Adding Commonly Named Columns

Names such as `id`, `name`, `code`, `status`, `created_at`, `updated_at`, or `tenant_id` frequently appear across many tables.

- `id` in customers may be customer ID, while `id` in orders is order ID: two matching names that are not a join key.
- `created_at` on two tables is usually the timestamp when **two separate records** were created. Requiring two timestamps to match is an unintended condition.
- A learner's `status` and an enrollment's `status` do not share a value domain.
- `tenant_id` may genuinely need to participate in a multi-tenant linking key, yet that should be **explicitly specified**, not left to accidental name coincidence.

Avoid thinking "adding an unrelated column will not affect join queries". That is **true with explicitly specified `ON`/`USING` conditions**, yet can be **false with `NATURAL JOIN`**.

### 7.3. Renaming Columns Can Also Drop a Join Condition

The reverse direction is also dangerous: when a shared-name column is renamed on one side, the equality condition on that column **disappears** from `NATURAL JOIN`.

Worse, if after renaming **no shared column names remain**, natural join becomes a **Cartesian product** under both theoretical and SQL semantics, potentially multiplying row counts enormously.

A rename intended solely to clean up code can directly impact **row counts and query content** if the system relies on `NATURAL JOIN`.

## 8. Cases with Multiple Shared Attributes

Natural join can be theoretically convenient when two relations intentionally share a **composite key**.

Suppose:

```text
OrderLines(
    order_id, line_no, product_id, quantity
)

ShippedLines(
    order_id, line_no, shipped_quantity
)
```

Here `order_id` and `line_no` form the key of **a specific order line**. If the design wants to pair shipped lines with their corresponding order line, both columns must match.

### 8.1. Sample Data

`OrderLines`:

| order_id | line_no | product_id | quantity |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 |
| 1001 | 2 | 20 | 1 |
| 1002 | 1 | 10 | 3 |

`ShippedLines`:

| order_id | line_no | shipped_quantity |
| ---: | ---: | ---: |
| 1001 | 1 | 2 |
| 1002 | 1 | 1 |

Natural join:

\[
\text{OrderLines}\bowtie\text{ShippedLines}
\]

gives:

| order_id | line_no | product_id | quantity | shipped_quantity |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 2 |
| 1002 | 1 | 10 | 3 | 1 |

Line `(1001,2)` does not appear because there is no matching shipment line yet.

### 8.2. SQL Simulation Using VALUES

To avoid adding tables outside the main example, two `VALUES` expressions can be used:

```sql
WITH order_lines(order_id, line_no, product_id, quantity) AS (
    VALUES
        (1001, 1, 10, 2),
        (1001, 2, 20, 1),
        (1002, 1, 10, 3)
),
shipped_lines(order_id, line_no, shipped_quantity) AS (
    VALUES
        (1001, 1, 2),
        (1002, 1, 1)
)
SELECT *
FROM order_lines NATURAL JOIN shipped_lines
ORDER BY order_id, line_no;
```

The result has two rows. In **theoretical exercises**, this is a good example for understanding `⋈` over an intentional set of shared column names.

However, in **application code**, an explicit formulation is usually safer:

```sql
WITH order_lines(order_id, line_no, product_id, quantity) AS (
    VALUES
        (1001, 1, 10, 2),
        (1001, 2, 20, 1),
        (1002, 1, 10, 3)
),
shipped_lines(order_id, line_no, shipped_quantity) AS (
    VALUES
        (1001, 1, 2),
        (1002, 1, 1)
)
SELECT *
FROM order_lines
JOIN shipped_lines USING (order_id, line_no)
ORDER BY order_id, line_no;
```

Now even if the shipment table adds a `quantity` or `product_id` column for its own business needs, the matching condition **still uses only `order_id` and `line_no`**.

### 8.3. Joining on Part of a Composite Key Causes Mismatches

If joining only on `line_no`, line 1 of order 1001 could mistakenly match line 1 of order 1002; if joining only on `order_id`, lines 1 and 2 of the same order could cross-match.

**One identically named column is not enough to prove it is the entire linking key.** Understand **composite keys** and business multiplicity before writing join conditions.

## 9. Differences Between Relational Algebra and Practical SQL

Classical relational algebra and SQL's `NATURAL JOIN` are directly related, yet not identical in every detail.

### 9.1. Relations Are Sets; SQL Results Are Usually Multisets (Bags)

In set-based relational algebra, each tuple appears **once**. SQL defaults to **bag semantics**: rows with duplicate values can appear multiple times together, unless deduplication is requested, such as with `DISTINCT`.

Independent example:

```sql
SELECT COUNT(*) AS joined_rows
FROM (VALUES (1), (1)) AS a(k)
NATURAL JOIN (VALUES (1), (1), (1)) AS b(k);
-- 6
```

Table A has two rows `k=1`, table B has three rows `k=1`. SQL pairs **each copy in A with each copy in B**, creating `2 × 3 = 6` rows.

If A and B are treated as pure **sets**, both contain only one tuple `(1)`, and the set-based join result has only one such tuple.

To remove duplicate rows after `JOIN`:

```sql
SELECT DISTINCT k
FROM (VALUES (1), (1)) AS a(k)
NATURAL JOIN (VALUES (1), (1), (1)) AS b(k);
-- One row: k = 1.
```

**Do not assume `NATURAL JOIN` in SQL automatically implies `DISTINCT`.** Choosing `DISTINCT` also requires understanding why duplicate rows appear; in applications, wrong counts may stem from a real 1–N relationship rather than "extra data" to discard.

### 9.2. NULL Does Not Behave Like a Normal Value

In relational theory, equality on shared attributes is usually described over well-defined values. SQL has `NULL` and three-valued logic.

With ordinary `NATURAL JOIN`, the equality condition **does not evaluate to TRUE** when both values of a join attribute are `NULL`.

Example:

```sql
SELECT *
FROM (
    VALUES
        (1, NULL::INTEGER),
        (2, 10)
) AS a(id, code)
NATURAL JOIN (
    VALUES
        (1, NULL::INTEGER),
        (2, 10)
) AS b(id, code)
ORDER BY id;
```

The result has only:

| id | code |
| ---: | ---: |
| 2 | 10 |

The pair `id=1, code=NULL` does not match, because `NULL = NULL` yields `UNKNOWN`, not `TRUE`. `NATURAL JOIN` does not automatically apply "both NULL means matched" comparison.

If business logic genuinely requires comparing NULL as an equivalent state, PostgreSQL supports the explicit expression `IS NOT DISTINCT FROM`:

```sql
SELECT a.id, a.code
FROM (
    VALUES (1, NULL::INTEGER), (2, 10)
) AS a(id, code)
JOIN (
    VALUES (1, NULL::INTEGER), (2, 10)
) AS b(id, code)
  ON a.id = b.id
 AND a.code IS NOT DISTINCT FROM b.code
ORDER BY a.id;
```

The latter query can keep both `id=1` and `id=2`. This is **not** the default semantics of `NATURAL JOIN`; use it only when business rules truly treat two missing values as equivalent for matching.

### 9.3. NATURAL JOIN Does Not Define Row Order

Without `ORDER BY`, SQL guarantees no order of returned rows. Many examples in this lesson use `ORDER BY` to make results easy to compare. Never rely on row position to infer registration order or event order.

### 9.4. Type Compatibility and Column Naming

Two identically named columns must have compatible types and comparison operators so the DBMS can execute the join condition. If types cannot be compared, the statement may **raise an error** rather than "smartly" converting them.

Column names in SQL are also subject to identifier normalization and quoting rules of each DBMS. PostgreSQL normally folds unquoted identifiers to lowercase; quoted identifiers can preserve case sensitivity. Never rely on case differences or double quotes as a trick to "dodge" a `NATURAL JOIN` condition.

## 10. What Happens If There Are No Shared Columns?

In relational algebra, if:

\[
\operatorname{attrs}(R)\cap\operatorname{attrs}(S)=\varnothing,
\]

no equality condition remains to check. Every pair of tuples is compatible, so:

\[
R\bowtie S=R\times S.
\]

**Natural join becomes a Cartesian product** if two schemas have no shared attribute names.

PostgreSQL example:

```sql
SELECT COUNT(*) AS row_count
FROM (VALUES (1), (2)) AS a(student_id)
NATURAL JOIN
     (VALUES ('A'), ('B'), ('C')) AS b(course_code);
-- 2 × 3 = 6.
```

This is a valid outcome of the natural join rule, yet it can be a serious bug if the author **assumed the two tables shared a linking key column**.

If two columns share meaning yet have different names, e.g., `a.student_id` and `b.learner_id`, `NATURAL JOIN` does not know they must be equal. Write:

```sql
-- Example principle for two tables with differently named columns:
SELECT a.student_id, b.enrollment_id
FROM table_a AS a
JOIN table_b AS b
  ON a.student_id = b.learner_id;
```

The snippet above is a **syntax illustration**, not a query run against the tables created in this lesson because `table_a` and `table_b` have not been created.

**Safety rule:** If linking two tables is essential to answer a business question, **state the condition explicitly**. Never let a join degrade into a Cartesian product simply because a column was renamed.

## 11. NATURAL INNER JOIN and NATURAL OUTER JOIN

The `NATURAL` keyword can be combined with outer join forms when supported by the DBMS. PostgreSQL has `NATURAL LEFT JOIN`, `NATURAL RIGHT JOIN`, and `NATURAL FULL JOIN`.

### 11.1. NATURAL LEFT JOIN Still Depends on All Shared Column Names

With the departments and employees tables:

```sql
SELECT
    department_id,
    department_name,
    employee_id,
    full_name
FROM departments NATURAL LEFT JOIN employees
ORDER BY department_id, employee_id;
```

The result includes department 30:

| department_id | department_name | employee_id | full_name |
| ---: | --- | ---: | --- |
| 10 | Kỹ thuật | 101 | An |
| 10 | Kỹ thuật | 102 | Bình |
| 20 | Dữ liệu | 103 | Chi |
| 30 | Vận hành | NULL | NULL |

In `NATURAL LEFT JOIN`, left rows with no partner are still preserved, while unmatched right-side columns become `NULL`.

Yet remember: `NATURAL` **still requires matching on all identically named columns**, not just the expected FK column.

### 11.2. Duplicate `status` Column Makes LEFT JOIN Look Like "No Enrollments"

With `students` and `enrollments` from Section 6:

```sql
SELECT
    student_id,
    full_name,
    enrollment_id
FROM students NATURAL LEFT JOIN enrollments
ORDER BY student_id;
```

Despite four enrollments existing, because both `student_id` **and `status`** are compared, no row pairs match. The result keeps **three students**, each with `enrollment_id = NULL`. This can easily make a report display **"no enrollments at all"** even when data exists.

The query matching the requirement is:

```sql
SELECT
    s.student_id,
    s.full_name,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
LEFT JOIN enrollments AS e
  ON s.student_id = e.student_id
ORDER BY s.student_id, e.enrollment_id;
```

This query returns four rows corresponding to the four enrollments, preserving the proper meanings of both statuses.

### 11.3. Counting Rows After LEFT JOIN

With departments:

```sql
SELECT
    COUNT(*) AS rows_after_join,
    COUNT(employee_id) AS actual_employees
FROM departments NATURAL LEFT JOIN employees;
-- rows_after_join = 4
-- actual_employees = 3
```

`COUNT(*)` counts department 30's preserved row as well due to `LEFT JOIN`, whereas `COUNT(employee_id)` excludes rows with `employee_id NULL`.

In outer join queries, count a **non-NULL key of the child table** if you want the actual number of existing child records.

### 11.4. Join Columns Are Coalesced in the Output

With `NATURAL JOIN` and `USING`, each join column name usually appears **once** in `SELECT *` output. In outer joins, the combined value of the join key column follows the side with data: for `LEFT JOIN`, the join column value comes from the left side on unmatched rows; for `FULL JOIN`, PostgreSQL can produce a unified output column taking the non-NULL value from either side under outer join semantics.

For readability and maintainability, in `FULL OUTER JOIN` requiring key coalescing or complex matching, write explicit `JOIN ... ON ...` and explicit value selection with `COALESCE` when needed, instead of relying on `SELECT *` and guessing about merged columns.

## 12. Comparing the Three Join Styles in Practice

| Criterion | `NATURAL JOIN` | `JOIN ... USING (col)` | `JOIN ... ON condition` |
| --- | --- | --- | --- |
| Choosing join columns | **Automatic:** all shared names | **Explicit:** listed column names | **Explicit:** condition expression |
| Must both join columns share a name? | Yes | Yes | No |
| Joining on multiple columns? | Yes, auto-selects all shared names | Yes, explicitly listed | Yes, combined conditions |
| If an identically named column is added | **Can change the join condition** | Listed condition unchanged | Written condition unchanged |
| If no shared columns exist | Becomes Cartesian product | Cannot use `USING` with non-existent name | Can specify differently named columns or other conditions |
| Does `SELECT *` merge key columns? | Yes | Yes for listed columns | Usually keeps columns from both sides |
| Business intent readability? | Low in evolving schemas | Fairly clear | Clearst when conditions are complex |
| When to use | Theoretical illustration, tightly schema-controlled queries | Both sides share the same key name and concise syntax is desired | Most applications needing clarity and stability |

A simple rule of choice:

- Use **`USING (student_id)`** when both tables share the key name `student_id`, and readers need to see the exact join column.
- Use **`ON s.student_id = e.student_id`** when names differ, extra conditions are needed, or full semantics should be visible.
- Use **`NATURAL JOIN`** mainly in academic exercises, exploratory queries over controlled schemas, or situations where **all shared column names are guaranteed to carry the same semantics** and schema changes are strictly tested.

`NATURAL JOIN` is not mathematically "wrong". It is **less explicit** in systems where column names and schemas evolve.

## 13. Attribute Names Are Part of the Query Contract

### 13.1. In Essence, NATURAL JOIN Is an Implicit Contract

When writing:

```sql
SELECT *
FROM A NATURAL JOIN B;
```

you are implicitly promising that:

> **Every matching column name in A and B carries the same meaning, belongs to the same comparison domain, and must be equal for two rows to pair.**

This contract **does not appear as a column list** inside the query itself. To verify it, one must inspect the schema at execution time.

In long-lived applications, someone modifying a table may not know another query uses a natural join. A new reporting column can silently alter the join condition of legacy application code.

### 13.2. SELECT * Spreads Risk to Output Structure

When the schema changes, not only the row count but also the **column list and column order in `SELECT *`** can change. In particular, `NATURAL JOIN` merges shared names; a column that previously appeared separately on one side can become a merged join column when the other side adds a column of the same name.

Code relying on **column positions**, CSV exports, API schemas, BI reports, or intermediate views can break.

To reduce risk:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON s.student_id = e.student_id;
```

Listing returned columns makes the **output contract** explicit rather than letting it expand unpredictably with `SELECT *`.

### 13.3. Table Aliases Do Not Change NATURAL JOIN's Column Selection Rule

`AS s` and `AS e` provide reference names for the two sources, yet **do not** stop `NATURAL JOIN` from inspecting shared column names. To change which attributes participate in joining, you must **rename input attributes** or choose `ON/USING`.

Example:

```sql
-- Still joins on student_id AND status:
SELECT COUNT(*)
FROM students AS s NATURAL JOIN enrollments AS e;
```

Do not confuse **table renaming** with **column renaming**.

### 13.4. Role of the Rename Operator ρ in Relational Algebra

In theory, `ρ` allows renaming attributes. If two relations use different names for the **same meaning**, attributes can be renamed to natural-join under the new name. Conversely, if two attributes accidentally share a name yet have different meanings, one attribute can be renamed to **prevent** it from participating in natural join.

SQL example using projection to create a new name:

```sql
SELECT COUNT(*) AS row_count
FROM students
NATURAL JOIN (
    SELECT
        enrollment_id,
        student_id,
        course_id,
        status AS enrollment_status
    FROM enrollments
) AS e;
-- 4 because the only remaining shared name is student_id.
```

This illustrates **attribute-name dependency** very clearly. However, in ordinary application code, if you only intend to join on `student_id`, use `USING (student_id)` or `ON` from the start instead of renaming columns just to make `NATURAL JOIN` behave.

## 14. Keys, FKs, and Multiplicity: NATURAL JOIN Cannot Fix a Data Model

### 14.1. Valid FKs Do Not Prevent a Wrong Join

In the student example, `enrollments.student_id` properly references `students.student_id`. All FKs are valid, yet `NATURAL JOIN` returns 0 rows because of the added status condition.

Therefore:

- **Referential integrity constraints** ensure every non-NULL FK points to a row with a matching key.
- **Join conditions** decide which row pairs enter the result.
- **Shared attribute names** do not substitute for understanding PK/FKs and business meaning.

One cannot claim "because there is an FK, NATURAL JOIN will automatically use the right FK". Those are two completely different mechanisms.

### 14.2. Many-to-One and One-to-Many Joins

`departments.department_id` is a PK; each employee has a `department_id` pointing to a department. Joining employees with departments via the proper FK–PK pairs each employee with at most one department, yet a department can appear multiple times in the result according to its employee count.

With the `employees` and `departments` tables:

\[
\text{inner join row count} = 3
\]

in the sample data—not because there happen to be 3 departments, but because **all three employees have valid departments**. If one department has 50 employees, it appears in 50 result rows.

Do not assume natural join "automatically removes duplicate rows" or "returns one row per shared key".

### 14.3. Avoid Unintended Row Multiplication When Joining Multiple Tables

Suppose `enrollments` has multiple rows per student and `student_messages` also has multiple rows per student. Joining both child tables simultaneously on `student_id` can multiply rows into enrollments × messages for the same student.

That is a **JOIN multiplicity** issue, occurring with `NATURAL JOIN`, `USING`, or `ON` when key conditions are valid yet both sides have multiple rows.

When counting, determine:

- What does one row represent before JOIN?
- What does one row represent after JOIN?
- Is the goal to count students, enrollments, messages, or enrollment–message pairs?
- Should each child table be aggregated **before JOIN**?

Do not just slap on `DISTINCT` to hide choosing the wrong grain.

## 15. Testing and Evaluating Queries When Schemas Change

### 15.1. Testing with Intentionally Overlapping Column Names

When reviewing a join statement, test:

1. Both tables share only the **expected key** name.
2. Both tables share an **additional column with the same name yet different meaning**.
3. The key column is **renamed** on one side.
4. No column names remain in common.
5. Data contains `NULL` in join columns.
6. One key on the "one" side has multiple rows on the "many" side.
7. One side has no matching rows, especially with `LEFT JOIN`.

These test cases show that `NATURAL JOIN` can alter conditions and row counts even when the query text itself never changed.

### 15.2. Use EXPLAIN, Yet Never Confuse Fast with Correct

PostgreSQL lets you inspect plans:

```sql
EXPLAIN
SELECT
    s.student_id, s.full_name, e.enrollment_id
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id;
```

The plan may use nested loop, hash join, merge join, or another method depending on data and indexes. However, **a fast query that joins on the wrong status column is still a wrong query**.

Prioritize in order:

1. **Correct semantics and row counts**.
2. **Correct key conditions and filters**.
3. **Correct output structure**.
4. **Measure and optimize performance** using indexes, statistics, and execution plans.

### 15.3. Indexes on Join Keys

In PostgreSQL, `PRIMARY KEY` usually has a supporting index, whereas a child-side FK **does not automatically create an index solely from declaring `REFERENCES`**. For queries frequently filtering and joining on `student_id`, consider:

```sql
CREATE INDEX idx_enrollments_student_id
    ON enrollments(student_id);
```

Adding an index must be based on size, workload, and plans; it does not mean every query automatically runs faster. Especially, an index **cannot fix** an implicit condition wrongly picked by `NATURAL JOIN`.

### 15.4. Code Review Rules

In a pull request involving table joins, reviewers should ask:

- Do the matched columns genuinely share **the same meaning**?
- Have all parts of a composite key been listed?
- Was any unrelated condition pulled in because of **matching names**?
- If a `status` or `created_at` column is added, does the query remain correct?
- With `LEFT JOIN`, does a `WHERE` condition accidentally eliminate unmatched rows?
- Does `SELECT *` create fragile dependencies on output structure?
- How does the join affect grain or multiply row counts?

A helpful team convention is **avoiding `NATURAL JOIN` in long-lived business code** unless there is a clear reason and thorough schema testing; for relational algebra in coursework, one still needs to understand and compute the operation accurately.

## 16. Common Errors and Remedies

| Misconception | Why It Is Wrong | Remedy |
| --- | --- | --- |
| "NATURAL JOIN finds FKs automatically." | It joins on **all shared column names**, not FK metadata. | Use `ON`/`USING` from business relationships. |
| "Same name means same meaning." | Two tables can share `status`, `id`, `created_at` with different meanings. | Review the semantics of each column. |
| "NATURAL JOIN uses only one key." | If multiple shared columns exist, it requires **all** of them to match. | List keys explicitly. |
| "Adding a column does not affect old JOINs." | A new identically named column can become a **new join condition**. | Use `USING/ON` and test migrations. |
| "Renaming a column is purely cosmetic." | Renaming can remove a natural join condition. | Use explicit conditions. |
| "No shared columns returns 0 rows." | No filter condition exists, so it becomes a Cartesian product. | Check schema and conditions. |
| "Two NULLs in a join column will match." | `NULL = NULL` is not TRUE in SQL. | Use `IS NOT DISTINCT FROM` only when business rules require it. |
| "NATURAL JOIN removes duplicate rows." | SQL defaults to **multisets**. | Understand multiplicity; use `DISTINCT` only when semantically appropriate. |
| "NATURAL LEFT JOIN always gets the exact child count." | A wrong implicit condition can fail to match children; `COUNT(*)` also counts unmatched rows. | Use `LEFT JOIN ON`, `COUNT(child_pk)`. |
| "Matching `line_no` alone is enough to join." | `line_no` may only be unique within one order. | Join on both `order_id` and `line_no`. |
| "Table aliases prevent joining on status." | Table aliases do not change column names. | Rename input columns or use `ON/USING`. |
| "A fast query is a correct query." | The optimizer does not know user intent. | Verify output data before optimizing. |
| "`SELECT *` is safe because it only changes new columns." | NATURAL JOIN can change both the condition and result schema. | List columns explicitly with clear aliases. |

## 17. Practice Exercises

The exercises below use the `departments`/`employees` tables from Section 5 and `students`/`enrollments` from Section 6, or small standalone relations. **Predict the result first**, then run SQL to verify.

### Exercise 1 — Compute Natural Join by Hand

Given:

```text
R(A, B)
(1, 10)
(2, 10)
(3, 20)

S(B, C)
(10, 'x')
(10, 'y')
(30, 'z')
```

**Task:** Write the schema and all tuples of `R ⋈ S`.

**Suggested answer:** Schema `(A,B,C)`, result has four tuples:

```text
(1, 10, 'x')
(1, 10, 'y')
(2, 10, 'x')
(2, 10, 'y')
```

Tuple `R(3,20)` has no partner; neither does `S(30,'z')`.

### Exercise 2 — Multiple Shared Attribute Names

Given:

```text
R(id, status, value)
(1, 'OPEN', 100)
(2, 'OPEN', 200)

S(id, status, note)
(1, 'CLOSED', 'a')
(2, 'OPEN', 'b')
```

**Question:** How many tuples are in `R ⋈ S`? Which condition is used?

**Hint:** Only one tuple `(id=2,status='OPEN',value=200,note='b')`. The join compares both `id` and `status`, so row `id=1` does not match despite matching IDs.

### Exercise 3 — Joining with No Shared Attributes

Given `A(x)` with two tuples and `B(y)` with three tuples, with no shared attributes.

**Question:** How many tuples does natural join produce if input tuples are distinct and all pair up? Why?

**Hint:** Six tuples, because `A ⋈ B = A × B` when the shared attribute name set is empty.

### Exercise 4 — Predicting from Real SQL Queries

Run on the student dataset:

```sql
SELECT COUNT(*) AS n
FROM students NATURAL JOIN enrollments;
```

and:

```sql
SELECT COUNT(*) AS n
FROM students JOIN enrollments USING (student_id);
```

**Question:** What are the two results? Name the overlapping columns.

**Hint:** `NATURAL JOIN` returns **0** due to overlapping `student_id` and `status`; `USING(student_id)` returns **4** because it uses only student ID.

### Exercise 5 — Changing Schema Without Changing the Query

Two views `enrollments_before_status` and `enrollments_with_status` contain the same linking data, but the second view adds a `status` column.

**Task:** Explain why `students NATURAL JOIN enrollments_before_status` returns four rows while the version with `enrollments_with_status` returns zero rows.

**Hint:** The shared attribute set changed from `{student_id}` to `{student_id,status}`. `NATURAL JOIN` depends on **existing column names**, not a fixed key list.

### Exercise 6 — Distinguishing JOIN ON and USING

Write two SQL statements joining `students` and `enrollments` on `student_id`, one using `USING` and one using `ON`. Output only `student_id`, `full_name`, `enrollment_id`, and **the two statuses with different aliases**.

**Hint:**

```sql
SELECT student_id,
       s.full_name,
       s.status AS student_status,
       e.enrollment_id,
       e.status AS enrollment_status
FROM students s
JOIN enrollments e USING (student_id);
```

```sql
SELECT s.student_id,
       s.full_name,
       s.status AS student_status,
       e.enrollment_id,
       e.status AS enrollment_status
FROM students s
JOIN enrollments e
  ON s.student_id = e.student_id;
```

Both queries return the same rows on the given dataset.

### Exercise 7 — NULL in Join Columns

Both relations contain tuple `(id=1,code=NULL)` and tuple `(id=2,code=10)`.

**Question:** Which tuples does `NATURAL JOIN` keep? If business rules require two NULL values of `code` to be treated as the same group for matching, how can that be expressed in PostgreSQL?

**Hint:** Only tuple `(2,10)` is kept in natural join; use `ON a.id=b.id AND a.code IS NOT DISTINCT FROM b.code` if business rules permit matching NULLs.

### Exercise 8 — An Order Line Has a Composite Key

Given `OrderLines(order_id,line_no,quantity)` and `ShipmentLines(order_id,line_no,shipped_quantity)`.

**Question:** Why is `USING(line_no)` alone insufficient? Write the appropriate condition.

**Hint:** Line number is only unique within an order; one must use `USING(order_id,line_no)` or `ON o.order_id=s.order_id AND o.line_no=s.line_no`.

### Exercise 9 — LEFT JOIN and COUNT

The `departments` table has three departments; `employees` has three people belonging to two departments. Run:

```sql
SELECT COUNT(*) AS total_rows,
       COUNT(employee_id) AS employees_found
FROM departments NATURAL LEFT JOIN employees;
```

**Question:** Why are the results `4` and `3`?

**Hint:** Department 10 pairs with two employees, department 20 with one, and department 30 keeps one unmatched row. `COUNT(*)` counts the preserved row; `COUNT(employee_id)` does not count `NULL`.

### Exercise 10 — Reviewing a Query at Risk of Semantic Shift

A system has `orders(order_id,customer_id,status,created_at)` and `payments(payment_id,order_id,status,created_at)`. A developer writes:

```sql
SELECT *
FROM orders NATURAL JOIN payments;
```

**Task:** Point out the actual join condition, evaluate why it is flawed, and rewrite the query to find payments belonging to orders while keeping both status and timestamp clearly distinguished.

**Hint:** Natural join checks `order_id`, `status`, and `created_at` simultaneously, whereas status and creation timestamp of an order and a payment mean different things. Clear formulation:

```sql
SELECT
    o.order_id,
    o.status AS order_status,
    o.created_at AS order_created_at,
    p.payment_id,
    p.status AS payment_status,
    p.created_at AS payment_created_at
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.order_id;
```

This is a standalone exercise; `orders` and `payments` were not created in the lesson's script.

### Exercise 11 — Same ID, Different Names

A system stores `learners(learner_id,name)` and `attempts(attempt_id,student_id,score)`, where `attempts.student_id` references `learners.learner_id`.

**Question:** If the two tables share no attribute names, what does `NATURAL JOIN` do? How should they be joined?

**Hint:** It becomes a Cartesian product; use `ON attempts.student_id=learners.learner_id`. Different names **do not** erase the business relationship, yet prevent `NATURAL JOIN` from inferring it.

### Exercise 12 — Multiset and Counting

`A(k)` has two rows `k=1`, `B(k)` has three rows `k=1`.

**Question:** How many rows does `SELECT COUNT(*) FROM A NATURAL JOIN B` return if A and B are SQL tables with those duplicate copies? How many tuples does the relational algebra result over **sets of distinct tuples** have?

**Hint:** SQL returns **6** rows; joining over distinct sets has only **1** tuple `(1)`.

## 18. Safe Workflow Before Using a JOIN

When two datasets must be combined, follow these steps:

1. **Identify the grain of each side.** Is one row a student, enrollment, order line, or event?
2. **Identify the business linking key.** Check PK, FK, composite keys, tenant, and effective dates.
3. **List all identically named attributes.** If using `NATURAL JOIN`, every one of these names becomes a condition, even if seemingly unrelated.
4. **Check differently named columns with identical meaning.** `NATURAL JOIN` ignores them; `ON` lets you specify them.
5. **Choose syntax expressing intent.** Prefer `USING` or `ON` with an explicit column list.
6. **Check NULLs, multiplicity, and outer joins.** Keep unmatched rows? How many rows does one ID match? Need `COUNT(*)` or `COUNT(child_pk)`?
7. **Select output columns.** Alias differently meant attributes such as `student_status` and `enrollment_status`; avoid blindly relying on `SELECT *`.
8. **Test schema changes.** Would adding an identically named column or renaming a key alter the query?
9. **Test results before optimizing.** Only after semantics are correct should indexes and execution plans be examined.

For the student/enrollment tables in this lesson, an explicit and fairly maintainable query is:

```sql
SELECT
    s.student_id,
    s.full_name,
    s.status AS student_status,
    e.enrollment_id,
    e.course_id,
    e.status AS enrollment_status
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
ORDER BY s.student_id, e.enrollment_id;
```

Here, the linking condition is **an explicitly written business decision**, independent of how many identically named attributes the two tables might share in the future.

## 19. Summary

**Natural join** `R ⋈ S` combines tuples of two relations that are **equal on all identically named attributes**, and the result retains **one copy of each shared attribute**. It has a concise, important definition in relational algebra, yet bringing it into application SQL creates an implicit contract with **runtime schema column names**.

Four principles to remember:

- **Same name triggers auto-joining; having an FK does not make NATURAL JOIN pick the right FK.**
- **Every shared name participates in the condition.** Two `status` columns with different meanings can drop rows; adding or renaming columns can change an old query's meaning.
- **No shared names turns natural join into a Cartesian product.** SQL also has `NULL` and multisets, so actual results may differ from pure-set intuition.
- **In business queries, explicit join conditions are usually safer.** Use `JOIN ... USING (key)` when keys share the same name or `JOIN ... ON ...` when full conditions are needed.

Mastering natural join helps learners read **relational algebra** expressions accurately while writing resilient SQL when designing keys, integrity constraints, concurrency, indexes, and reliable data sources in **DATABASE_FUNDAMENTALS**.
