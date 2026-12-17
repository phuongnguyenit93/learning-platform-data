# Rename and Its Meaning When Using the Same Relation Multiple Times

Suppose an `Employees` table stores a list of employees along with the ID of each employee's direct manager. A query needs to display **the employee's name alongside their manager's name**. Both people reside in the **same table**, so if you write a condition "manager ID equals employee ID" without distinguishing *which copy plays the role of employee and which plays the role of manager*, the expression becomes confusing or wrong.

In **relational algebra**, the **rename** operator (denoted **`ρ`**, pronounced "rho") solves this problem. We assign distinct names to **multiple occurrences of the same relation**, optionally renaming attributes as well, to reference each role unambiguously when combining selection, projection, Cartesian product, and join. In SQL, the corresponding notation is typically **table aliases** with `AS` and **column aliases** in `SELECT`.

This lesson belongs to the **Relational Algebra** chapter of the **DATABASE_FUNDAMENTALS** module. Knowledge of renaming helps learners translate business requirements into accurate SQL queries—especially self-referencing relations, multi-role relations, finding record pairs, and chained link queries—and relate them to keys, integrity constraints, indexes, and execution plans.

## 1. The Problem: Relation Name Alone Cannot Distinguish Roles

Consider the relation:

```text
Employees(employee_id, employee_name, manager_id, department_code)
```

`employee_id` identifies each employee. `manager_id` contains the ID of that person's direct manager; it can point to **another row within `Employees` itself**. Multiple employees can share the same manager.

To answer "Who manages employee An?", we must define **two roles**:

- **E** (*employee*): the person being examined, who has `E.manager_id`.
- **M** (*manager*): another employee, whose `M.employee_id` is checked.

The join condition is:

```text
E.manager_id = M.employee_id
```

**Not** `E.employee_id = M.employee_id`. The latter pairs a person with the exact record sharing their own ID rather than expressing a management relationship.

A relation can appear twice in an expression **without physically duplicating the data table**. Rename simply provides **two role names in the logical expression**, enabling each attribute to reference the proper source.

## 2. Definition of the Rename Operator ρ

Rename takes a relation or the result of a relational expression and produces **a result with the same set of tuples in terms of content**, but bearing a **new relation name and/or attribute names**.

Common notations:

```text
ρ_E(Employees)
```

This means using the relation name `E` for the result of `Employees`.

A form that also renames attributes:

```text
ρ_E(eid, ename, supervisor_id, dept)(Employees)
```

This means the result is named `E`, with attributes in corresponding order:

| Source Attribute | Attribute After Renaming |
| --- | --- |
| `employee_id` | `eid` |
| `employee_name` | `ename` |
| `manager_id` | `supervisor_id` |
| `department_code` | `dept` |

**Note on notation:** textbooks may use `ρ_{E}(R)`, `ρ_{E(a,b,...)}(R)`, or other conventions to represent renaming a single attribute. This lesson uses `ρ_E(...)` and `ρ_E(a,b,...)(...)`, stating the meaning clearly in each case. Do not equate every notation with directly executable SQL syntax.

### 2.1. Rename Does Not Change Data

If `Employees` has seven tuples, `ρ_E(Employees)` also has seven tuples, with the same attribute values, without automatically filtering, sorting, or adding rows.

| Operation | Effect |
| --- | --- |
| `ρ` — rename | Changes how **names are referenced**, keeping data tuples intact. |
| `σ` — selection | Filters tuples satisfying a condition. |
| `π` — projection | Keeps only selected attributes; under set-based relational algebra, may remove duplicate tuples. |
| `×` — Cartesian product | Combines every pair of tuples from two inputs. |
| `⋈` — join | Combines tuples satisfying a matching condition. |

Rename is a **logical operator**, not an `ALTER TABLE ... RENAME` command that permanently alters actual names in the database schema.

### 2.2. When Must Attributes Also Be Renamed?

Giving two relation names `E` and `M` allows qualified references `E.employee_id` and `M.employee_id` in notations that support relation-qualified attributes. However, after a Cartesian product, if you want the **resulting schema to have no duplicate attribute names**, you can rename the attributes explicitly:

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)
```

Now the expression `E × M` has eight attributes, **all distinguishable by name**. Distinguishing the two roles directly in attribute names also makes subsequent projections, joins, and unions easier to read.

## 3. Running Dataset

We use the employee data below. `NULL` in the `manager_id` column of the table means **`NULL` in SQL**, i.e., no direct manager is recorded.

| employee_id | employee_name | manager_id | department_code |
| ---: | --- | ---: | --- |
| 10 | Lan | NULL | ENG |
| 11 | Minh | 10 | ENG |
| 12 | Huy | 10 | SALES |
| 13 | An | 11 | ENG |
| 14 | Vy | 12 | SALES |
| 15 | Mai | NULL | ENG |
| 16 | Quân | 10 | ENG |

The recorded direct-reporting relationships are:

```text
Minh  → Lan
Huy   → Lan
An    → Minh
Vy    → Huy
Quân  → Lan
```

Lan and Mai have no recorded direct manager. This **does not automatically imply** what specific job titles they hold; the meaning of `NULL` must be defined by business rules.

### 3.1. Illustrative SQL Schema

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    manager_id BIGINT,
    department_code VARCHAR(20) NOT NULL,
    FOREIGN KEY (manager_id)
        REFERENCES employees(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

INSERT INTO employees
    (employee_id, employee_name, manager_id, department_code)
VALUES
    (10, 'Lan', NULL, 'ENG'),
    (15, 'Mai', NULL, 'ENG'),
    (11, 'Minh', 10, 'ENG'),
    (12, 'Huy', 10, 'SALES'),
    (13, 'An', 11, 'ENG'),
    (14, 'Vy', 12, 'SALES'),
    (16, 'Quân', 10, 'ENG');
```

This is illustrative SQL for a DBMS supporting `PRIMARY KEY`, self-referencing foreign keys, and `CHECK`; IDs are assigned manually for the example. The insertion order puts the two employees without managers first, followed by those with FK references.

These constraints guarantee:

- `employee_id` is unique and not `NULL`.
- Any non-`NULL` `manager_id` must point to an existing employee under FK enforcement.
- An employee cannot declare themselves as their own direct manager due to the `CHECK` constraint above.

**Not yet guaranteed:** the absence of longer cycles such as A manages B, B manages C, and C manages A. Enforcing an **acyclic hierarchy** requires additional rules or solutions if required by business logic.

## 4. From Cartesian Product to the Employee–Manager Relation

Let us build the query **step by step**, true to the spirit of relational algebra.

### Step 1: Create Two Roles from the Same Relation

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)
```

E is the managed employee perspective; M is the candidate manager perspective. Although both originate from `Employees`, the attribute names of the two results do not conflict.

### Step 2: Consider All Pairs via Cartesian Product

```text
T = E × M
```

E has **7** tuples; M also has **7** tuples. Therefore `T` has **49 candidate tuples** in this dataset. For example, E could be An and M could be Lan, Minh, Huy, ...; no condition yet requires the two people to actually have a management relationship.

Do not confuse "49 candidate tuples" with "49 management relationships". **Cartesian product only generates possible pairings**.

### Step 3: Select Pairs with an Actual Management Relationship

```text
Q = σ_{e_manager_id = m_id}(E × M)
```

In this sample, only **5** tuples have a direct manager ID matching the ID of the person in role M.

### Step 4: Project the Attributes to Display

```text
Result = π_{e_id, e_name, m_id, m_name}(Q)
```

Result:

| e_id | e_name | m_id | m_name |
| ---: | --- | ---: | --- |
| 11 | Minh | 10 | Lan |
| 12 | Huy | 10 | Lan |
| 13 | An | 11 | Minh |
| 14 | Vy | 12 | Huy |
| 16 | Quân | 10 | Lan |

**Note:** set-based relational algebra has no fixed tuple order. The table above is presented in ascending `e_id` order for readability; that **is not** the default outcome of projection.

### 4.1. Combined Expression

We can combine the steps:

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)

π_{e_id, e_name, m_id, m_name}
(
  σ_{e_manager_id = m_id}(E × M)
)
```

This is the foundational pattern **rename → product → select → project**. It can be written using a **theta join**:

```text
π_{e_id, e_name, m_id, m_name}
(
  E ⋈_{e_manager_id = m_id} M
)
```

In relational algebra, the theta join here can be understood as shorthand for **Cartesian product followed by conditional filtering**. It is the join condition—not the fact that both roles come from one table—that establishes the employee–manager relationship.

```mermaid
flowchart TD
    R["Employees"] --> E["ρ_E: employee E"]
    R --> M["ρ_M: manager M"]
    E --> X["E × M: 49 candidate pairs"]
    M --> X
    X --> S["σ e_manager_id = m_id: 5 matching pairs"]
    S --> P["π e_id, e_name, m_id, m_name"]
    P --> O["5 employee — manager pairs"]
```

## 5. SQL Equivalent: Self Join and Aliases

In SQL, a query referencing the same table multiple times is commonly called a **self join**—joining a table with itself. The two occurrences use **different aliases**:

```sql
SELECT
    e.employee_id AS employee_id,
    e.employee_name AS employee_name,
    m.employee_id AS manager_id,
    m.employee_name AS manager_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Result:

| employee_id | employee_name | manager_id | manager_name |
| ---: | --- | ---: | --- |
| 11 | Minh | 10 | Lan |
| 12 | Huy | 10 | Lan |
| 13 | An | 11 | Minh |
| 14 | Vy | 12 | Huy |
| 16 | Quân | 10 | Lan |

### 5.1. Two Kinds of Aliases

In the statement above:

- `employees AS e` and `employees AS m` are **aliases for the two table references**, corresponding to **two roles** in the relational algebra expression.
- `m.employee_name AS manager_name` is an **output column alias**, preventing viewers from confusing employee name with manager name.
- `e.manager_id = m.employee_id` uses **original column names qualified by table aliases**. There is no requirement to physically rename columns in the database to `e_manager_id`/`m_id`.

| Relational Algebra | Rough SQL Equivalent | Meaning |
| --- | --- | --- |
| `ρ_E(Employees)` | `FROM employees AS e` | Refers to one occurrence of the table as E/e. |
| `ρ_M(Employees)` | `JOIN employees AS m` | Adds role M/m also from the same table. |
| `σ_{e_manager_id = m_id}` | `ON e.manager_id = m.employee_id` | Keeps only valid manager pairs. |
| `π_{e_name, m_name}` | `SELECT e.employee_name, m.employee_name` | Selects columns to return. |
| New output attribute name | `AS manager_name` | Gives a clear name to the output column. |

**This is a conceptual comparison**, not a claim that SQL and relational algebra always have identical semantics: SQL has `NULL`, multisets, and outer joins outside basic relational algebra.

### 5.2. Why Must `e.` or `m.` Be Specified?

The statement below is not clear enough:

```sql
SELECT employee_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

Because both e and m have an `employee_name` column, an **unqualified** reference may be rejected by the DBMS as **ambiguous**. One must write:

```sql
SELECT e.employee_name, m.employee_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

To give the output columns distinct names, add `AS employee_name` and `AS manager_name` as in the complete query.

### 5.3. Aliases Do Not Physically Duplicate Data

`employees AS e JOIN employees AS m` represents **two logical sources** in the query. The DBMS is free to use different execution strategies: scans, index lookups, hash join, nested-loop join, or others depending on the DBMS, statistics, and cost.

One cannot infer from two aliases that the DBMS necessarily creates two physical temporary tables, nor that it performs exactly two disk scans. Renaming primarily resolves **semantics and reference scoping**, while performance must be examined via the execution plan.

## 6. Without Renaming: Operations That Easily Go Wrong

### 6.1. Self-Joining on All Shared Column Names Does Not Yield Management Relationships

In relational algebra, if one writes ambiguously:

```text
Employees ⋈ Employees
```

then a **natural join** matches on **all attributes with identical names**. Since both relations have the same schema, it essentially matches identical tuples across all columns; under set semantics the result is equivalent to `Employees`, **not** employee–manager pairs.

Therefore, one must **rename and state the condition** `e_manager_id = m_id` when the goal is pairing two people in different roles.

### 6.2. CROSS JOIN While Forgetting to Filter

```sql
SELECT e.employee_id, m.employee_id
FROM employees AS e
CROSS JOIN employees AS m;
```

On the seven-employee sample, this query returns **49 pairs**, including many pairs with no management relationship. If direct management is required, a condition must be added:

```sql
SELECT e.employee_id, m.employee_id
FROM employees AS e
CROSS JOIN employees AS m
WHERE e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

In this example, the result has **5 pairs** and matches the rows returned by `INNER JOIN ... ON` in the previous section.

### 6.3. Choosing the Wrong Column in the Condition

```sql
-- WRONG for the question "Who manages whom?"
SELECT e.employee_name, m.employee_name
FROM employees AS e
JOIN employees AS m
    ON e.employee_id = m.employee_id;
```

This condition matches each person with **themselves** by primary key. It does not look up the manager.

### 6.4. Avoid Giving the Same Alias to Two Sources

```sql
-- Cannot distinguish two references using the same alias e.
SELECT e.employee_name
FROM employees AS e
JOIN employees AS e
    ON e.manager_id = e.employee_id;
```

Source aliases must be **distinct within the same query scope**. Choose role-based names like `employee`/`manager` or `e`/`m` and use them consistently.

## 7. The NULL Case: INNER JOIN Does Not Show Employees Without a Manager

In the sample data, Lan and Mai have `manager_id IS NULL`. The condition:

```sql
e.manager_id = m.employee_id
```

does not evaluate to **TRUE** when `e.manager_id` is `NULL`. In SQL, equality comparison with `NULL` yields **UNKNOWN**, and `INNER JOIN` keeps only pairs satisfying the condition.

Thus the `INNER JOIN` query in Section 5 has **5 rows**, not 7.

If the requirement is **"display all employees, including those without a manager"**, use a left join:

```sql
SELECT
    e.employee_id,
    e.employee_name,
    m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Result:

| employee_id | employee_name | manager_name |
| ---: | --- | --- |
| 10 | Lan | NULL |
| 11 | Minh | Lan |
| 12 | Huy | Lan |
| 13 | An | Minh |
| 14 | Vy | Huy |
| 15 | Mai | NULL |
| 16 | Quân | Lan |

**Distinguishing theory and SQL:** outer joins and `NULL` values belong to SQL / extended relational algebra; classical relational algebra presented in Section 4 mainly uses well-defined value sets and inner joins. Aliases still serve the same purpose of **distinguishing two roles**.

### 7.1. A Condition in WHERE Can Drop Unmatched Rows

```sql
SELECT e.employee_name, m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE m.department_code = 'ENG';
```

The condition `WHERE m.department_code = 'ENG'` drops rows without a manager because columns on m's side are `NULL`. It also drops employees whose manager belongs to a department other than ENG. **Switching to LEFT JOIN does not guarantee keeping all rows if WHERE filters rows out after the join**.

To **keep every employee** and only match a manager when that manager belongs to ENG, place the additional condition inside `ON`:

```sql
SELECT e.employee_name, m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
   AND m.department_code = 'ENG'
ORDER BY e.employee_id;
```

Then the employee still appears, while `manager_name` is `NULL` if no manager satisfies the join condition. This **differs** from asserting the employee truly has no manager; it may simply be that their manager does not satisfy the ENG condition.

## 8. Using the Same Relation Three Times: Employee – Manager – Skip-Level Manager

Renaming is not limited to two copies. If "employee, direct manager, manager's manager" is needed, `Employees` itself must appear **three times**:

- **E**: employee.
- **M**: direct manager of E.
- **G**: manager of M (*grand-manager*).

### 8.1. Relational Algebra

```text
E = ρ_E(e_id, e_name, e_manager, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager, m_dept)(Employees)
G = ρ_G(g_id, g_name, g_manager, g_dept)(Employees)

Q = σ_{e_manager = m_id ∧ m_manager = g_id}(E × M × G)

Result = π_{e_name, m_name, g_name}(Q)
```

Each join condition plays a **different role**: one steps from E up to M, the other steps from M up to G. You cannot replace the chain with `e_manager = g_id` if you want strictly **two levels**.

### 8.2. SQL

```sql
SELECT
    e.employee_name AS employee_name,
    m.employee_name AS manager_name,
    g.employee_name AS manager_of_manager
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
JOIN employees AS g
    ON m.manager_id = g.employee_id
ORDER BY e.employee_id;
```

Result:

| employee_name | manager_name | manager_of_manager |
| --- | --- | --- |
| An | Minh | Lan |
| Vy | Huy | Lan |

In the sample data, only An and Vy have a path of **exactly two edges** up to a recorded skip-level manager. Employees with only one level of management do not appear because the second `INNER JOIN` finds no match.

### 8.3. Why Not Join Only Once and Guess the Higher Manager?

Record M holds M's own `manager_id`; to obtain the **name** of M's manager, one must join further to a row with the matching `employee_id`. G's name is not stored inside record E or M in normalized data, so a **third reference** is necessary.

For hierarchies of **unknown depth in advance**, recursive queries such as `WITH RECURSIVE` can be considered in supporting DBMSs. However, recursive syntax and cycle handling are separate topics; renaming in this lesson allows clearly expressing a **fixed number of roles**.

## 9. Using Twice to Compare Rows: Pairs of Colleagues Sharing a Manager

Not every self join describes a parent–child relationship. Another query: **"Find two distinct employees who share the same direct manager."**

The two roles this time are:

- A: first employee.
- B: second employee.

We want:

```text
A.manager_id = B.manager_id
A.employee_id < B.employee_id
A.manager_id is not NULL
```

The condition `A.employee_id < B.employee_id` is important: it eliminates pairing a person with themselves and eliminates bidirectional duplicates **(Minh, Huy)** / **(Huy, Minh)**, keeping only **one direction** for each unordered pair.

### 9.1. Relational Algebra

```text
A = ρ_A(a_id, a_name, a_manager, a_dept)(Employees)
B = ρ_B(b_id, b_name, b_manager, b_dept)(Employees)

π_{a_name, b_name, a_manager}
(
  σ_{a_manager = b_manager
     ∧ a_id < b_id
     ∧ a_manager IS NOT NULL}(A × B)
)
```

`IS NOT NULL` in the expression above is an SQL-style way of expressing a missing-data condition. In **classical relational algebra**, join values are assumed to be defined, or missing information is modeled separately; `NULL` is not treated as an ordinary relational algebra value.

### 9.2. SQL

```sql
SELECT
    a.employee_name AS employee_a,
    b.employee_name AS employee_b,
    a.manager_id
FROM employees AS a
JOIN employees AS b
    ON a.manager_id = b.manager_id
   AND a.employee_id < b.employee_id
WHERE a.manager_id IS NOT NULL
ORDER BY a.employee_id, b.employee_id;
```

Result:

| employee_a | employee_b | manager_id |
| --- | --- | ---: |
| Minh | Huy | 10 |
| Minh | Quân | 10 |
| Huy | Quân | 10 |

Both Lan and Mai have `manager_id IS NULL`, yet they are **not** considered to share the same known manager. Because `NULL = NULL` in SQL yields UNKNOWN, the join condition above does not pair them.

**If the problem is "same department"**, the condition must change to `a.department_code = b.department_code`; do not equate "same manager" with "same department".

### 9.3. What If Pairs Are Ordered?

In a friend-suggestion system or a one-way relationship, `(A,B)` and `(B,A)` may be two **distinct** items. In that case, `a.employee_id < b.employee_id` is inappropriate. Symmetry breaking is only valid when the business requirement asks for **unordered pairs**.

## 10. Rename and Other Relational Algebra Operations

Rename is particularly useful for self joins, yet it is also helpful in expressions requiring **compatible schemas**.

### 10.1. Avoiding Duplicate Attribute Names When Combining Expressions

Given:

```text
R(A, B)
S(A, C)
```

To take a Cartesian product and preserve **two independent A values**, rename them:

```text
R1 = ρ_R1(A_left, B)(R)
S1 = ρ_S1(A_right, C)(S)
T  = R1 × S1
```

`T` has schema:

```text
(A_left, B, A_right, C)
```

As a result, the expression `σ_{A_left = A_right}(T)` has a clear meaning. Without renaming, the name `A` from both sides could cause ambiguity in notation or be interpreted as an unintended natural join.

### 10.2. Aligning Results to the Same Schema Before Union

In **set-based relational algebra**, to compute the union `R ∪ S`, two relations must be **union-compatible**: the same number of attributes and compatible corresponding value domains; in name-based notations, attribute names must be unified.

Example of two results:

```text
Reports(employee_id, employee_name)
Managers(manager_id, manager_name)
```

To get the set of **employees who have a manager or manage at least one person**, we can rename to the same schema:

```text
R = ρ_R(person_id, person_name)(Reports)
M = ρ_M(person_id, person_name)(Managers)

People = R ∪ M
```

Union under set semantics **does not repeat** a person if they are both a managed employee and a manager of someone else.

SQL example (independent of the intermediate relation names above):

```sql
SELECT e.employee_id AS person_id,
       e.employee_name AS person_name
FROM employees AS e
WHERE e.manager_id IS NOT NULL

UNION

SELECT m.employee_id AS person_id,
       m.employee_name AS person_name
FROM employees AS m
WHERE EXISTS (
    SELECT 1
    FROM employees AS child
    WHERE child.manager_id = m.employee_id
)
ORDER BY person_id;
```

On the sample data, the result has **6 people**: Lan, Minh, Huy, An, Vy, Quân; Mai has no recorded manager and manages no one.

**Difference to remember:** `UNION` in SQL removes duplicate rows in the result, while `UNION ALL` keeps duplicates; SQL matches columns by position, and output column names depend on the select list of the first branch. Renaming columns in relational algebra precisely expresses the logical schema we intend to union.

### 10.3. Same Relation, Different Business Roles

For example, a `Users` table is referenced by two FKs `created_by_user_id` and `approved_by_user_id` from a `Requests` table. To display both the creator's name and the approver's name, `Users` must be referenced **twice**:

```sql
SELECT
    r.request_id,
    creator.display_name AS creator_name,
    approver.display_name AS approver_name
FROM requests AS r
JOIN users AS creator
    ON r.created_by_user_id = creator.user_id
LEFT JOIN users AS approver
    ON r.approved_by_user_id = approver.user_id;
```

This is a **hypothetical example** assuming corresponding `requests` and `users` tables, not DDL created in Section 3. `creator` and `approver` **are two roles of the same user entity type**. Left-joining on approver allows unapproved requests to still appear if `approved_by_user_id` is `NULL`.

## 11. Relationship to Keys, Self-Referencing Relations, and Integrity

Rename solves **how things are named**, without automatically enforcing **data-correctness constraints**.

### 11.1. Primary Key and Self-Referencing Foreign Key

In `employees`:

```sql
employee_id BIGINT PRIMARY KEY
manager_id BIGINT REFERENCES employees(employee_id)
```

Primary key `employee_id` distinguishes each person. Foreign key `manager_id` identifies the manager if present and non-`NULL`. In a self join:

```text
e.manager_id = m.employee_id
```

keys ensure each employee e has **at most one** manager row m in this sample structure. That does not mean "each manager has only one employee"; multiple e rows are allowed to reference the same m.

### 11.2. Cycle Detection Requires Separate Measures

An FK only ensures that a manager value references an existing row; `CHECK(manager_id <> employee_id)` only prevents **direct self-management**. A longer management loop such as 11 → 12 → 13 → 11 can still pass those constraints if each update is valid at the time the DBMS checks it.

If business logic requires an **acyclic tree** structure, cycle detection and prevention must be designed with appropriate logic, taking concurrency into account. Rename allows **expressing fixed paths**, but does not itself prove every management level is valid.

### 11.3. Indexes and Self Join Performance

A DBMS usually has an index structure supporting lookups by the primary key `employee_id`. For the question "which employees are managed by m?", filtering on `manager_id` may benefit from an index:

```sql
CREATE INDEX idx_employees_manager_id
ON employees(manager_id);
```

Whether this index **is needed** does not depend on how many times aliases e/m are used, but on table size, query patterns, write cost, execution plans, and the DBMS. Declaring an FK **does not guarantee that every DBMS automatically creates an index on the child-side FK column**.

### 11.4. Security and Access Control

The two roles e and m may have different access policies. A query returning manager names must be placed within appropriate authorization mechanisms; renaming does not create permission grants. Never use table/alias names as proof that a user is allowed to view a particular row.

## 12. Techniques for Reading and Self-Checking Expressions Using a Relation Multiple Times

When encountering a confusing self-join query, follow these steps:

1. **Read the business question into roles**: who is the employee, who is the manager, who is the skip-level manager?
2. **Assign one name per role**: E, M, G or e, m, g. Do not reuse one name for two roles.
3. **Identify identifiers and linking keys between roles**: `e.manager_id = m.employee_id`.
4. **Write the intermediate relation**: Cartesian product (conceptually) followed by selection condition; or theta join.
5. **Verify attribute positions**: which side has `employee_id`, which side has `manager_id`?
6. **Distinguish join type**: keep only matching pairs (INNER) or retain rows missing a partner (LEFT)?
7. **Examine NULLs and edge cases**: people without managers, colleagues sharing a manager, cycles, invalid relationships.
8. **Project the right columns and name output clearly**: `employee_name` distinct from `manager_name`.
9. **Check duplicates and symmetric pairs**: when finding unordered pairs, include a condition avoiding (A,B)/(B,A); when using set-based `π`, compare against `DISTINCT` in SQL.
10. **Verify expected row counts and execution plan**: avoid an unfiltered CROSS JOIN or unintentionally joining on a non-unique key.

Example for the request "two people sharing a manager":

| Self-Check Question | Answer on Sample Data |
| --- | --- |
| How many roles are needed? | Two: A and B, both from `Employees`. |
| What condition links the roles? | `a.manager_id = b.manager_id`. |
| Should a person be paired with themselves? | No; use `a.employee_id < b.employee_id`. |
| Should people with unknown managers be included? | No; the requirement is "same known manager". |
| Is the manager's name needed? | If yes, add a third role M to retrieve `m.employee_name`. |

## 13. Common Confusions

| Confusion | Correct Understanding |
| --- | --- |
| "`ρ` permanently changes the table name." | Rename affects only the **logical expression/result**; it is not a schema-changing DDL command. |
| "Using a table twice requires copying data." | Two roles are two **logical references**; the DBMS decides how to execute them. |
| "Names E and M are two different tables in the system." | Both can be renamed views of the same `Employees` table. |
| "Just writing `Employees ⋈ Employees` yields employee–manager pairs." | Natural join across all shared column names does not express `manager_id = employee_id`. |
| "`e.employee_id = m.employee_id` finds the manager." | It pairs a person with the row having their own ID; `e.manager_id = m.employee_id` must be used. |
| "Table aliases and column aliases are the same." | Table aliases distinguish **sources/roles**; column aliases name **output attributes**. |
| "`CROSS JOIN` returns only related people." | It produces all pairs; a selection/join condition is required. |
| "`INNER JOIN` always keeps employees without managers." | Rows with `manager_id IS NULL` do not match; use `LEFT JOIN` if they must be kept. |
| "Two `NULL`s mean two people share the same manager." | `NULL = NULL` is UNKNOWN in SQL; it does not represent the same manager. |
| "If a pair query returns both (A,B) and (B,A), the table has duplicate data." | It may simply be **both directions of the same pair** from a self join; filter if business rules expect unordered pairs. |
| "`ρ` guarantees valid ID references." | Rename does not enforce referential integrity; PK/FK and business rules are required. |
| "Multiple aliases always make a query slow." | Cost depends on execution plan, indexes, selectivity, and size; an alias itself is not a table-copy operation. |

## 14. Worked Practice Exercises

### Exercise 1 — Roles in a Self Join

To retrieve employee name and manager name from `Employees(employee_id, employee_name, manager_id, department_code)`, how many references to `Employees` are needed?

**Answer:** **Two**: one role E for the employee and one role M for the manager; condition `E.manager_id = M.employee_id`.

### Exercise 2 — Interpreting ρ

Interpret the expression:

```text
ρ_M(mid, mname, mmgr, mdept)(Employees)
```

**Answer:** Takes relation `Employees` and names it `M`; the four attributes are renamed to `mid`, `mname`, `mmgr`, `mdept` in order. Tuple count and values remain unchanged.

### Exercise 3 — How Many Candidates in a Cartesian Product?

If an employee relation has 7 tuples and we form `E × M` from two renamed copies, how many candidate tuples exist before filtering?

**Answer:** **49** tuples because `7 × 7 = 49`. They are not yet 49 pairs with a management relationship.

### Exercise 4 — Choosing the Right Condition

What do the following two conditions express?

```text
1) e.employee_id = m.employee_id
2) e.manager_id  = m.employee_id
```

**Answer:** (1) Matches a person with their own record sharing the same ID; (2) Matches employee e with their direct manager m via the referencing key.

### Exercise 5 — Writing a Relational Algebra Expression

Write an expression to retrieve `e_name` and `m_name` for employee–manager pairs, using the two renamed relations E and M as in Section 4.

**Answer:**

```text
π_{e_name, m_name}
(
  σ_{e_manager_id = m_id}(E × M)
)
```

Or using theta join: `π_{e_name,m_name}(E ⋈_{e_manager_id=m_id} M)`.

### Exercise 6 — SQL with Two Aliases

Write SQL to retrieve employee ID, employee name, and manager name, including only employees with a valid manager.

**Answer:**

```sql
SELECT e.employee_id,
       e.employee_name,
       m.employee_name AS manager_name
FROM employees AS e
JOIN employees AS m
  ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

On the sample data, there are **5 rows**.

### Exercise 7 — Keeping Employees Without a Manager

How do we display Lan and Mai as well in the list alongside their manager name if present?

**Answer:** Change `JOIN` to `LEFT JOIN`, keeping `employees AS e` on the left and joining `employees AS m` on `e.manager_id = m.employee_id`. Lan and Mai have `manager_name IS NULL`.

### Exercise 8 — Second-Level Manager

Find employee name, direct manager, and skip-level manager. How many aliases are needed and which employees are returned on the sample data?

**Answer:** **Three** aliases e, m, g are needed; join `e.manager_id = m.employee_id` and then `m.manager_id = g.employee_id`. The `INNER JOIN` query returns **An → Minh → Lan** and **Vy → Huy → Lan**.

### Exercise 9 — Pairs Sharing a Manager

Why does the query listing pairs of colleagues with the same manager add `a.employee_id < b.employee_id`?

**Answer:** Because we want each **unordered pair** to appear once, without pairing a person with themselves and without returning both (A,B) and (B,A). The sample result is **(Minh,Huy)**, **(Minh,Quân)**, **(Huy,Quân)**.

### Exercise 10 — Missing Source Alias

What is wrong with the following SQL snippet?

```sql
SELECT employee_name
FROM employees AS e
JOIN employees AS m
  ON e.manager_id = m.employee_id;
```

**Answer:** `employee_name` exists in both e and m, so the source is ambiguous and the DBMS will typically report an ambiguous column error. Write `e.employee_name` or `m.employee_name`; give output aliases if returning both.

### Exercise 11 — Union Compatibility

Two results have schemas `A(employee_id, employee_name)` and `B(manager_id, manager_name)`. To use `A ∪ B` in name-based relational algebra notation, what should be done?

**Answer:** Rename attributes to **the same schema**, e.g., `person_id, person_name`, verify compatible value domains, and then take the union. Set union removes duplicate tuples; SQL `UNION` and `UNION ALL` differ regarding duplicates.

### Exercise 12 — Aliases Do Not Replace Foreign Keys

Two role tables e and m are properly named. Can we conclude that every `e.manager_id` points to a valid employee?

**Answer:** No. Aliases only make references unambiguous; `FOREIGN KEY (manager_id) REFERENCES employees(employee_id)` or an equivalent integrity mechanism is required. Only when data and constraints are valid does the join reflect stored relationships accurately.

### Exercise 13 — Finding the Difference Between ON and WHERE

Why can `LEFT JOIN` still lose Lan and Mai if `WHERE m.department_code = 'ENG'` is placed?

**Answer:** For employees with no matching manager, m's columns are filled with `NULL`, and the comparison in `WHERE` yields UNKNOWN so the rows are dropped. To keep **all** employees while matching only ENG managers, put this condition inside `ON` alongside the key condition.

### Exercise 14 — Multi-Role Relationship in Another Table

A table `requests(request_id, created_by_user_id, approved_by_user_id)` references `users(user_id, display_name)`. Describe how to retrieve the creator's name and the approver's name.

**Suggested answer:** Reference `users` twice with aliases `creator` and `approver`. Join `created_by_user_id = creator.user_id`; if a request may not yet be approved, use `LEFT JOIN` for `approved_by_user_id = approver.user_id`. Select `creator.display_name AS creator_name` and `approver.display_name AS approver_name`.

## Key Takeaways

**The rename operator `ρ` does not alter data; it renames a relation or attributes so each role in an expression can be referenced unambiguously.** Whenever a relation is used two or more times—such as employee–manager–skip-level manager or two colleagues sharing a manager—roles must be distinguished and **the exact linking conditions** must be written.

In SQL, use **table aliases** (`employees AS e`, `employees AS m`) to distinguish sources and **column aliases** (`AS manager_name`) to clarify output. Also pay attention to `JOIN` type, `NULL`, result multiplicity, referential keys, and the differences between **set-based relational algebra** and **practical SQL**. What matters is not just the symbol `ρ`, but the principle: **the same entity type can participate in multiple distinct roles within the same query, and each role must be named, joined, and projected according to business semantics**.
