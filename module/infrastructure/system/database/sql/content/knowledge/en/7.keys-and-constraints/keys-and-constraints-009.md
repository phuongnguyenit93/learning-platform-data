# Multi-Column Constraints and Column Order in Referenced Keys

In **Database SQL**, a constraint does not necessarily involve only a single column. Many tables use **pairs or tuples of multiple values** to identify a record: an order number unique only within a store, a project code unique only within an organization, or an invoice line number unique only within an invoice. In such cases, `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` can consist of **multiple columns**.

A particularly critical point with **composite foreign keys** is that **column order determines how each column in the child table maps to each column in the parent table**. Reversing the order on one side without reversing the other may cause the SQL statement to be rejected; even more dangerously, when columns have compatible types, an incorrect constraint can still be created and end up checking the **wrong business relationship**.

This lesson covers how to declare multi-column constraints, positional mapping between two tables, `NULL` handling, index ordering effects, and differences across SQL DBMSs.

## 1. When Are Multi-Column Constraints Needed?

Consider an application managing multiple organizations (**tenants**). Each organization has its own projects:

| tenant_id | project_code | project_name |
| ---: | --- | --- |
| 10 | APP | Customer app |
| 10 | OPS | Operations system |
| 20 | APP | Internal app |

`project_code = 'APP'` appears in two different tenants. The business rules are:

- A single tenant cannot have two projects with the **same code**.
- Two different tenants **are allowed** to use the same project code.
- Each task must point to a project belonging to the **matching tenant**.

Therefore, `project_code` alone does not identify a project system-wide. The pair `(tenant_id, project_code)` is what identifies a project under this rule.

The relationship can be illustrated as:

```text
PROJECTS (parent table)
+-----------+--------------+-------------------+
| tenant_id | project_code | project_name      |
+-----------+--------------+-------------------+
|        10 | APP          | Customer app      |
|        10 | OPS          | Operations system |
|        20 | APP          | Internal app      |
+-----------+--------------+-------------------+
      ^            ^
      |            |
      |            |  Each task must match BOTH values
      |            |
TASKS (child table)
+---------+-----------+--------------+-------------+
| task_id | tenant_id | project_code | title       |
+---------+-----------+--------------+-------------+
|       1 |        10 | APP          | UI design   |
|       2 |        20 | APP          | API testing |
+---------+-----------+--------------+-------------+
```

A foreign key referencing only `project_code` would not properly model the relationship between a task and a project in this design. We need a foreign key from the **pair of columns in the child table** to the **corresponding pair of columns in the parent table**.

## 2. Distinguishing Multi-Column PRIMARY KEY, UNIQUE, FOREIGN KEY, and CHECK

| Constraint | Can Span Multiple Columns? | What It Guarantees |
| --- | --- | --- |
| `PRIMARY KEY (a, b)` | Yes | Tuple `(a, b)` distinguishes each row; primary key columns cannot be `NULL` |
| `UNIQUE (a, b)` | Yes | No duplicate **value combinations** per the DBMS's equality/`NULL` rules |
| `FOREIGN KEY (x, y) REFERENCES parent(a, b)` | Yes | Tuple `(x, y)` in the child table must match a valid `(a, b)` in the parent table, except permitted `NULL` cases |
| `CHECK (a <= b)` | Can reference multiple columns | The condition on a **single row** must not evaluate to `FALSE`; `UNKNOWN` from `NULL` is still typically accepted |
| `NOT NULL` | Declared per column | That column must have a value; often multiple `NOT NULL` declarations are combined in one table |

**Distinguish two meanings of "multi-column":**

- `UNIQUE (tenant_id, project_code)` checks **combinations of values across rows**.
- `CHECK (start_date <= end_date)` checks **the relationship between two values within the same row**.

`CHECK` does not replace `UNIQUE` when the requirement is "no two rows may share the same code pair," and `UNIQUE` does not replace `FOREIGN KEY` when the requirement is "the code pair must exist in the parent table."

## 3. Multi-Column Primary Key: Uniqueness Applies to the Whole Tuple

In PostgreSQL, a multi-column primary key can be declared right at table creation:

```sql
CREATE TABLE projects (
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    project_name VARCHAR(100) NOT NULL,

    CONSTRAINT pk_projects
        PRIMARY KEY (tenant_id, project_code)
);
```

The `pk_projects` constraint checks the **pair** `(tenant_id, project_code)`. With sample data:

```sql
INSERT INTO projects (tenant_id, project_code, project_name)
VALUES
    (10, 'APP', 'Customer app'),
    (10, 'OPS', 'Operations system'),
    (20, 'APP', 'Internal app');
```

These rows are valid because no two rows share both `tenant_id` and `project_code`.

Conversely:

```sql
-- Expected to be rejected: (10, 'APP') already exists.
INSERT INTO projects (tenant_id, project_code, project_name)
VALUES (10, 'APP', 'Duplicate code project');
```

**Individual columns do not have to be unique.** `tenant_id = 10` appears on multiple rows, and `project_code = 'APP'` also appears on multiple rows. The key only requires that the **entire pair not repeat**.

### Is a Multi-Column Primary Key the Only Option?

No. Another model uses a single-column primary key `project_id` and places `UNIQUE` on the business-meaningful pair:

```sql
-- PostgreSQL: ALTERNATIVE approach to the projects table above;
-- do not run over an already-created projects table.
CREATE TABLE projects_with_id (
    project_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    project_name VARCHAR(100) NOT NULL,

    CONSTRAINT uq_projects_with_id_tenant_code
        UNIQUE (tenant_id, project_code)
);
```

In this model:

- `project_id` is a **surrogate key**.
- The pair `(tenant_id, project_code)` remains unique and is a **candidate key** that can serve as a foreign key target if the DBMS supports referencing `UNIQUE`.
- A child table can reference `project_id` or reference `(tenant_id, project_code)`, depending on which integrity rule needs protection.

If a multi-tenant application only uses `project_id` without simultaneously constraining a task's tenant to match the project's tenant, tenant consistency must be protected by another design. One option is a composite foreign key `(tenant_id, project_id)` referencing a `UNIQUE (tenant_id, project_id)` on the parent table.

## 4. Multi-Column UNIQUE: Unique Combinations, Watch Out for NULL

Example of a per-tenant customer accounts table:

```sql
CREATE TABLE customer_accounts (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    username   VARCHAR(60) NOT NULL,

    CONSTRAINT uq_customer_accounts_tenant_username
        UNIQUE (tenant_id, username)
);
```

This constraint allows two tenants to both have username `'lan'`, while forbidding two accounts within the **same tenant** from having the same username under the DBMS's string comparison and collation rules.

```sql
INSERT INTO customer_accounts (tenant_id, username)
VALUES (10, 'lan'), (20, 'lan');

-- Expected duplicate (tenant_id, username) error:
INSERT INTO customer_accounts (tenant_id, username)
VALUES (10, 'lan');
```

### Multi-Column UNIQUE with NULL

Do not assume `UNIQUE (a, b)` always blocks rows containing `NULL` in the tuple. DBMSs differ in their **`NULL` rules for unique constraints**. For example, default PostgreSQL permits multiple rows with matching non-null components when another component is `NULL`; PostgreSQL 15+ also offers `UNIQUE NULLS NOT DISTINCT` to change that behavior. SQL Server has its own unique index rules for `NULL`; MySQL, SQLite, and Oracle also depend on engine and constraint type.

When a code tuple is used to **identify records or serve as a referenced key**, the design is usually clearer when every required column is `NOT NULL`, avoiding partially populated key tuples. `PRIMARY KEY` automatically enforces non-`NULL` on its key columns.

## 5. Multi-Column FOREIGN KEY: Positions Map by Declared Order

This is the most important rule of the lesson:

```sql
FOREIGN KEY (child_col_1, child_col_2)
REFERENCES parent (parent_col_1, parent_col_2)
```

It means:

| Position | Child Table Column | Parent Table Column | Meaning |
| ---: | --- | --- | --- |
| 1 | `child_col_1` | `parent_col_1` | Compare values at position 1 |
| 2 | `child_col_2` | `parent_col_2` | Compare values at position 2 |

The DBMS does not match columns because they have **the same name** or by "understanding" business semantics. The column lists on both sides are **two ordered lists**.

Given the `projects` table with primary key `(tenant_id, project_code)`, `tasks` should declare:

```sql
CREATE TABLE tasks (
    task_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    title        VARCHAR(200) NOT NULL,

    CONSTRAINT fk_tasks_projects
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES projects (tenant_id, project_code)
);
```

The concrete mapping is:

```text
tasks.tenant_id     ──────> projects.tenant_id
tasks.project_code  ──────> projects.project_code

                 The same projects row
                 must match both values.
```

Example:

```sql
INSERT INTO tasks (tenant_id, project_code, title)
VALUES
    (10, 'APP', 'Design UI'),
    (20, 'APP', 'Test service');

-- Expected FK error: tenant 20 has no project 'OPS'.
-- Project (10, 'OPS') does NOT make (20, 'OPS') valid.
INSERT INTO tasks (tenant_id, project_code, title)
VALUES (20, 'OPS', 'Deploy operations');
```

A two-column foreign key checks **a tuple of values within a single parent row**. It is not enough for `tenant_id = 20` to exist in some arbitrary row and `project_code = 'OPS'` to exist in another row: both must match the same `projects` record.

### When Omitting the Parent Column List

In DBMSs that support default primary-key referencing syntax, you can write:

```sql
-- PostgreSQL: uses the parent table's PRIMARY KEY.
FOREIGN KEY (tenant_id, project_code)
REFERENCES projects
```

The DBMS then uses the **primary key columns** of `projects` in their primary key definition order. With `PRIMARY KEY (tenant_id, project_code)`, the two-column child list above matches properly.

To make positional mappings easy to verify in code reviews and avoid mistakes when multiple candidate keys exist, **explicitly listing the referenced columns** is usually helpful. When omitted, do not assume the engine picks an arbitrary `UNIQUE` constraint; it normally picks the parent table's **`PRIMARY KEY`**.

## 6. Swapping Order on One Side Can Create a Syntactically Valid Yet Wrong Foreign Key

Suppose two columns share the same numeric type:

```sql
CREATE TABLE departments_demo (
    company_id    BIGINT NOT NULL,
    department_id BIGINT NOT NULL,

    PRIMARY KEY (company_id, department_id)
);
```

The **business-correct** declaration on an employee table is:

```sql
FOREIGN KEY (company_id, department_id)
REFERENCES departments_demo (company_id, department_id)
```

Now look at this **wrong** declaration:

```sql
-- WRONG SEMANTICS: the two child columns are swapped.
FOREIGN KEY (department_id, company_id)
REFERENCES departments_demo (company_id, department_id)
```

Both child columns are `BIGINT`, so the DBMS may accept the data types and parent key, yet the mapping becomes:

```text
child.department_id  ──────> parent.company_id
child.company_id     ──────> parent.department_id
```

If the parent table contains `(company_id = 1, department_id = 7)`, then a child row with `(company_id = 7, department_id = 1)` passes the **swapped constraint**: `department_id = 1` matches `company_id = 1`, and `company_id = 7` matches `department_id = 7`. Yet for the real business relationship we wanted to enforce, company 7 department 1 **has no matching parent record**.

Thus, a foreign key creating without errors **does not guarantee the column lists are semantically aligned**. When reading `FOREIGN KEY (...) REFERENCES ... (...)`, match each positional pair from left to right.

If you want to reorder child columns for presentation reasons, you must reorder **the parent column list to match** and ensure the DBMS accepts the referenced key in that configuration. The easiest approach to review and keep portable across DBMSs is **keeping the order consistent with both semantics and the parent's candidate key**.

## 7. Requirements for Creating a Multi-Column Foreign Key

A multi-column FK must satisfy structural rules simultaneously, not just `REFERENCES` syntax:

1. **Column counts on both sides must match.** A two-column FK cannot reference a one-column or three-column list.
2. **Data types and comparison rules must be compatible** per the DBMS. Some engines also require exact matching of type, length, charset/collation, signedness, or parameters.
3. **Referenced columns must form a valid key** (typically `PRIMARY KEY` or a qualifying `UNIQUE` constraint/unique index). This is a core relational integrity requirement. Some engines/versions have exceptions for non-unique indexes, but do not rely on such exceptions in portable SQL designs.
4. **Ordering and index rules must satisfy the DBMS.** Some engines require the target list to match the order of the referenced key/index. For readability and portability, list target columns in the **exact declared order of the candidate key**.
5. **No violating child data may exist** when adding an FK to a populated table, unless the DBMS supports an unvalidated state under an intentional migration workflow.
6. **Permissions and storage engine must allow FKs.** Some systems require `REFERENCES` privilege; in MySQL, storage engine and index type also matter.

Example of mismatched column count:

```sql
-- INVALID: 2 child columns, but only 1 target column.
FOREIGN KEY (tenant_id, project_code)
REFERENCES projects (tenant_id)
```

Example of insufficient uniqueness:

```sql
-- INSUFFICIENT if the parent table only has PK (tenant_id, project_code):
FOREIGN KEY (project_code)
REFERENCES projects (project_code)
```

In this example model, `project_code` repeats across tenants. It cannot uniquely identify a parent record on its own.

### A Foreign Key Can Reference UNIQUE Instead of PRIMARY KEY

Suppose the parent table has a single-column surrogate `project_id` while still needing to enforce the business code pair:

```sql
CREATE TABLE projects_with_id (
    project_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,

    CONSTRAINT uq_projects_tenant_code
        UNIQUE (tenant_id, project_code)
);

CREATE TABLE tasks_with_code (
    task_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,

    CONSTRAINT fk_tasks_with_code_projects
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES projects_with_id (tenant_id, project_code)
);
```

This is valid PostgreSQL syntax: the foreign key references a **multi-column `UNIQUE` candidate key**. Both `tenant_id` and `project_code` are `NOT NULL` in this example so the tuple is always complete.

## 8. NULL in Multi-Column Foreign Keys: MATCH SIMPLE and MATCH FULL

If one or more columns on the child side allow `NULL`, note that the "foreign key tuple" may be **only partially supplied**.

In SQL, the typical default rule is **`MATCH SIMPLE`**:

- When **all FK components are non-`NULL`**, the DBMS checks for a matching parent tuple.
- When **at least one FK component is `NULL`**, referential checking for that tuple is skipped.

For example, `(tenant_id = 10, project_code = NULL)` is normally **not rejected by a `MATCH SIMPLE` FK** just because no matching project exists. The child row is treated as not having a complete reference key yet.

For applications that forbid a task from existing without a known project, declare:

```sql
tenant_id    BIGINT NOT NULL,
project_code VARCHAR(20) NOT NULL
```

and place the foreign key on that pair. `NOT NULL` adds the rule "the full key pair must be supplied"; the FK adds the rule "that pair must exist in the parent table."

### MATCH FULL in PostgreSQL

PostgreSQL supports `MATCH FULL` to **forbid partially `NULL` foreign keys**:

```sql
-- PostgreSQL:
CREATE TABLE optional_project_links (
    link_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT,
    project_code VARCHAR(20),

    CONSTRAINT fk_optional_project_links
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES projects (tenant_id, project_code)
        MATCH FULL
);
```

With this constraint:

| Child FK Tuple | MATCH SIMPLE | MATCH FULL |
| --- | --- | --- |
| `(10, 'APP')` | Must find a matching parent | Must find a matching parent |
| `(10, NULL)` | Exempt from referential check | **Invalid** |
| `(NULL, 'APP')` | Exempt from referential check | **Invalid** |
| `(NULL, NULL)` | Exempt from referential check | Permitted if columns are nullable |

`MATCH FULL` **does not replace `NOT NULL`**: it still permits the case where the entire reference tuple is `NULL`. Choose based on business rules:

- Task **must** belong to a project: put `NOT NULL` on every FK component.
- Project reference is **either completely present or completely absent**: consider `MATCH FULL` on DBMSs that support it.
- Partial information is entered across stages: use a different model or explicit validation; do not accidentally rely on the `MATCH SIMPLE` default.

**DBMS differences:** not every engine enforces `MATCH FULL` like PostgreSQL. For example, SQLite only enforces `MATCH SIMPLE`-style rules for FKs even though it parses `MATCH` syntax; MySQL/MariaDB, SQL Server, and Oracle must be checked individually for support and semantics rather than copying `MATCH FULL` from PostgreSQL and expecting identical behavior.

## 9. ON DELETE and ON UPDATE with Multi-Column Foreign Keys

Multi-column foreign keys still have referential actions when the parent table is deleted from or a parent key changes. Depending on the DBMS, you can choose actions such as:

| Action | Typical Meaning |
| --- | --- |
| `NO ACTION` | Disallows changes/deletes that leave the FK violated when the constraint is checked |
| `RESTRICT` | Blocks violating operations; check timing may differ from `NO ACTION` on engines supporting deferrable constraints |
| `ON DELETE CASCADE` | When deleting a parent record, deletes referencing child records |
| `ON UPDATE CASCADE` | When the parent key tuple changes, updates the corresponding FK values in child records |
| `ON DELETE SET NULL` | When deleting a parent, sets child FK components to `NULL` per DBMS rules |

PostgreSQL example:

```sql
CREATE TABLE tasks_cascade_demo (
    task_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,

    CONSTRAINT fk_tasks_cascade_demo_projects
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES projects (tenant_id, project_code)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);
```

If `projects` updates `(10, 'APP')` to `(10, 'WEB')`, `ON UPDATE CASCADE` updates the matching FK tuples in `tasks_cascade_demo` pointing to that project. If the project is deleted, `ON DELETE CASCADE` deletes the associated tasks. This is a business choice **that modifies data**; never enable it merely to make DDL run.

**Caution with `SET NULL`:** if all FK columns are declared `NOT NULL`, setting those columns to `NULL` will fail. Do not blindly pair `ON DELETE SET NULL` with a mandatory FK. Some DBMSs support selecting a subset of columns in `SET NULL`, though that is engine-specific syntax and must be verified separately.

### Do Not Equate "Multi-Column Key" with "Frequently Mutated Key"

If `tenant_id` or `project_code` changes often in business workflows, multi-column FKs may trigger updates across many child tables. Consider whether to use an immutable surrogate identifier like `project_id` as the PK while **still preserving tenant consistency constraints** on relationships that require tenant isolation.

## 10. How Column Order in UNIQUE/PRIMARY KEY Affects Indexes

Regarding the **uniqueness rule for non-NULL tuples**, `UNIQUE (a, b)` and `UNIQUE (b, a)` both prevent two rows from having the same `a` and `b` values. Yet order still matters when the DBMS creates or uses a **composite index**.

With a B-tree index ordered as `(tenant_id, project_code)`, entries are organized primarily by `tenant_id`, and then by `project_code` within each tenant. Consequently, queries starting with a condition on `tenant_id` typically benefit:

```sql
-- Can leverage the (tenant_id, project_code) key order:
SELECT *
FROM projects
WHERE tenant_id = 10;

SELECT *
FROM projects
WHERE tenant_id = 10
  AND project_code = 'APP';

SELECT *
FROM projects
WHERE tenant_id = 10
ORDER BY project_code;
```

Conversely:

```sql
-- Filters only on the trailing column of the (tenant_id, project_code) index:
SELECT *
FROM projects
WHERE project_code = 'APP';
```

An index ordered `(project_code, tenant_id)` may serve this query pattern more effectively. Depending on engine, data distribution, and optimizer, `(tenant_id, project_code)` can **still** be used in some cases; do not state rigidly that filtering on the second column means an index "can never be used."

| Aspect | `(tenant_id, project_code)` | `(project_code, tenant_id)` |
| --- | --- | --- |
| Duplicate check on **complete known pairs** | Same basic uniqueness semantics | Same basic uniqueness semantics |
| Filtering by `tenant_id` | Usually matches index prefix better | Usually less suitable |
| Filtering by `project_code` | Usually less suitable | Usually matches index prefix better |
| `ORDER BY tenant_id, project_code` | Usually aligns with index order | Does not share the same sort order |
| Use as FK target | Must satisfy DBMS rules for referenced key/index | Must check ordering and key/index rules |

**Separate two distinct questions:**

1. **Mapping order in an FK:** must pair each child column with its positionally corresponding parent column.
2. **Index order of parent/child keys:** affects search, sorting, constraint checking, and query plans.

Never flip the column order of one side of an FK to "optimize an index" without checking the full mapping and DBMS requirements.

### Child-Side Indexes

Many DBMSs automatically create indexes for `PRIMARY KEY` and `UNIQUE` on the parent table, yet **not every DBMS automatically creates an index for FK columns on the child table**.

PostgreSQL example: an FK on `tasks(tenant_id, project_code)` **does not automatically create an index on the child table**. If the table is large and tasks are frequently looked up by project, you can add:

```sql
CREATE INDEX ix_tasks_tenant_project
ON tasks (tenant_id, project_code);
```

This index helps child-table queries by key pair and reduces the cost of finding referencing child rows when modifying or deleting parent keys. MySQL/InnoDB ensures an appropriate index exists for an FK and may auto-create one if missing; inspect actual indexes to avoid duplicates. In SQL Server, SQLite, and Oracle, also evaluate child-side indexes based on query workload and locking behavior rather than assuming FKs always create indexes.

Do not create every possible column permutation just because a table has multiple columns: indexes consume memory/storage and add write overhead. Choose based on common `WHERE`/`JOIN` predicates, table size, and `EXPLAIN`/execution plans.

## 11. Complete Hands-On Walkthrough in PostgreSQL

This section uses **PostgreSQL** in a practice database. Use `sql98_...` names to stay separate from real business tables. Examples build sequentially; avoid re-running `CREATE TABLE` if the tables already exist.

### 11.1. Creating Parent and Child Tables

```sql
CREATE TABLE sql98_tenants (
    tenant_id   BIGINT PRIMARY KEY,
    tenant_name VARCHAR(100) NOT NULL
);

CREATE TABLE sql98_projects (
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    project_name VARCHAR(100) NOT NULL,

    CONSTRAINT pk_sql98_projects
        PRIMARY KEY (tenant_id, project_code),

    CONSTRAINT fk_sql98_projects_tenants
        FOREIGN KEY (tenant_id)
        REFERENCES sql98_tenants (tenant_id)
);

CREATE TABLE sql98_tasks (
    task_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    task_title   VARCHAR(200) NOT NULL,

    CONSTRAINT fk_sql98_tasks_projects
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES sql98_projects (tenant_id, project_code)
);
```

Notice the three hierarchy levels:

- `sql98_tenants` has single-column PK `tenant_id`.
- `sql98_projects` has composite PK `(tenant_id, project_code)` and single-column FK to `sql98_tenants`.
- `sql98_tasks` has single-column PK `task_id` and composite FK to `sql98_projects`.

### 11.2. Inserting Valid Data

```sql
INSERT INTO sql98_tenants (tenant_id, tenant_name)
VALUES
    (10, 'Team A'),
    (20, 'Team B');

INSERT INTO sql98_projects (tenant_id, project_code, project_name)
VALUES
    (10, 'APP', 'Customer app'),
    (10, 'OPS', 'Operations system'),
    (20, 'APP', 'Internal app');

INSERT INTO sql98_tasks (tenant_id, project_code, task_title)
VALUES
    (10, 'APP', 'UI design'),
    (10, 'OPS', 'Operations monitoring'),
    (20, 'APP', 'API testing');
```

Querying the relationship across both columns:

```sql
SELECT
    t.task_id,
    t.tenant_id,
    t.project_code,
    p.project_name,
    t.task_title
FROM sql98_tasks AS t
JOIN sql98_projects AS p
  ON p.tenant_id = t.tenant_id
 AND p.project_code = t.project_code
ORDER BY t.task_id;
```

The `ON` clause must check **both conditions**. Joining only on `project_code` could match a task from tenant 10 with tenant 20's `APP` project, producing duplicate rows or cross-tenant data leakage.

### 11.3. Testing Violation Scenarios

Run each statement below **independently in a test environment**. They are designed to trigger constraint errors; inside a PostgreSQL transaction, you may need to `ROLLBACK` after an error before running another statement.

```sql
-- Rejected because (20, 'OPS') does not exist in sql98_projects.
INSERT INTO sql98_tasks (tenant_id, project_code, task_title)
VALUES (20, 'OPS', 'Task referencing wrong tenant');

-- Rejected because composite PK (10, 'APP') already exists.
INSERT INTO sql98_projects (tenant_id, project_code, project_name)
VALUES (10, 'APP', 'Duplicate code project');
```

To confirm both FK columns are genuinely mandatory, test separately:

```sql
-- Rejected because tenant_id is NOT NULL.
INSERT INTO sql98_tasks (tenant_id, project_code, task_title)
VALUES (NULL, 'APP', 'Missing tenant');

-- Rejected because project_code is NOT NULL.
INSERT INTO sql98_tasks (tenant_id, project_code, task_title)
VALUES (10, NULL, 'Missing project code');
```

The last cases show why `NOT NULL` is needed when business rules forbid partially missing reference keys.

### 11.4. Inspecting Actual Constraint Definitions

PostgreSQL stores constraint metadata in `pg_constraint`. The query below displays the child table's constraints as actively enforced by PostgreSQL:

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'sql98_tasks'::regclass
ORDER BY conname;
```

Expect to see the corresponding FK:

```text
FOREIGN KEY (tenant_id, project_code)
REFERENCES sql98_projects(tenant_id, project_code)
```

Do not just read the constraint name; **verify both column lists on both sides** plus any `ON DELETE`/`ON UPDATE` clauses.

To list the parent table's PK as well:

```sql
SELECT
    conname,
    contype,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'sql98_projects'::regclass
ORDER BY conname;
```

### 11.5. Checking the Query Plan and Deciding on Indexes

Create an index on the child FK when observing the plan for finding tasks by project:

```sql
CREATE INDEX ix_sql98_tasks_tenant_project
ON sql98_tasks (tenant_id, project_code);

EXPLAIN
SELECT *
FROM sql98_tasks
WHERE tenant_id = 10
  AND project_code = 'APP';
```

Because the sample table is tiny, PostgreSQL **may still choose a sequential scan**. That is normal optimizer behavior, not proof that the index is wrong. On large tables, examine table statistics, data distribution, and actual execution plans.

### 11.6. Cleaning Up Practice Data

Run only if all three tables and the index were created by you for this lesson:

```sql
DROP TABLE sql98_tasks;
DROP TABLE sql98_projects;
DROP TABLE sql98_tenants;
```

Dropping child tables before parent tables avoids dependency errors during cleanup. The index created on `sql98_tasks` is dropped along with the table. Do not use `CASCADE` carelessly in a database with shared objects.

## 12. Notable Differences Across DBMSs

The `FOREIGN KEY (a, b) REFERENCES parent(x, y)` syntax is widespread, yet requirements for indexes, column types, `NULL`, and checking policies differ.

| DBMS | Key Considerations for Multi-Column Keys |
| --- | --- |
| **PostgreSQL** | Multi-column PK/UNIQUE; composite FK; supports `MATCH FULL` and deferrable constraints in eligible cases; child FK has no auto-created index. |
| **MySQL / MariaDB (InnoDB)** | FKs depend on engine/indexes and compatibility of types and charset/collation; child table must have a suitable index; non-unique target support and other restrictions vary by engine/version, so prefer standard PK/UNIQUE. |
| **SQL Server** | Supports multi-column PK/UNIQUE/FK; target column pair must be an accepted candidate key/unique index; positional mappings visible in `sys.foreign_key_columns`; child FK has no automatic separate index. |
| **SQLite** | Enable `PRAGMA foreign_keys = ON` **per connection** to enforce FKs; parent key must be a qualifying PK or UNIQUE, including collation matching; inspect column pairs via `PRAGMA foreign_key_list(...)`. |
| **Oracle Database** | Supports multi-column PK/UNIQUE/FK; query `USER_CONSTRAINTS`/`USER_CONS_COLUMNS`; creating an FK does not imply a child-side index always exists. |

### PostgreSQL: ALTER TABLE to Add an FK to an Existing Table

```sql
ALTER TABLE tasks
ADD CONSTRAINT fk_tasks_projects
FOREIGN KEY (tenant_id, project_code)
REFERENCES projects (tenant_id, project_code);
```

Before adding the constraint, verify that **every existing tuple in the child table** matches the parent table or falls under an allowed `NULL` case. PostgreSQL supports adding an FK `NOT VALID` followed by `VALIDATE CONSTRAINT` for certain large-table migrations, though that is an administrative workflow requiring separate verification—not permission for FKs to ignore legacy data indefinitely.

### MySQL/MariaDB: Remember Engine and Index Requirements

Common InnoDB syntax example:

```sql
CREATE TABLE project_codes (
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    PRIMARY KEY (tenant_id, project_code)
) ENGINE=InnoDB;

CREATE TABLE project_tasks (
    task_id      BIGINT NOT NULL PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    project_code VARCHAR(20) NOT NULL,
    CONSTRAINT fk_project_tasks_codes
        FOREIGN KEY (tenant_id, project_code)
        REFERENCES project_codes (tenant_id, project_code)
) ENGINE=InnoDB;
```

Ensure column pairs have compatible types—especially **signed/unsigned** for integers and charset/collation for strings. MySQL and MariaDB are not identical engines; consult the exact documentation for your engine/version if your design has special requirements.

### SQLite: Enabling FK Checks and Inspecting Column Order

```sql
-- SQLite, outside an active transaction:
PRAGMA foreign_keys = ON;

CREATE TABLE parent_pairs (
    tenant_id INTEGER NOT NULL,
    project_no INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, project_no)
);

CREATE TABLE child_pairs (
    task_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    project_no INTEGER NOT NULL,
    FOREIGN KEY (tenant_id, project_no)
        REFERENCES parent_pairs (tenant_id, project_no)
);

PRAGMA foreign_key_list('child_pairs');
```

The `PRAGMA foreign_key_list` output includes `seq`, `from`, and `to` to inspect **each column's positional mapping**. Enable `PRAGMA foreign_keys = ON` when opening a connection and before starting a transaction if FK enforcement is needed; in many SQLite builds, toggling this pragma inside an open transaction does not take effect as expected.

### SQL Server: Inspecting Column Mappings in Catalog Views

```sql
-- SQL Server: inspect column pairs of FOREIGN KEYs.
SELECT
    fk.name AS fk_name,
    fkc.constraint_column_id AS ordinal_position,
    pc.name AS parent_side_column,
    rc.name AS referenced_side_column
FROM sys.foreign_keys AS fk
JOIN sys.foreign_key_columns AS fkc
  ON fkc.constraint_object_id = fk.object_id
JOIN sys.columns AS pc
  ON pc.object_id = fkc.parent_object_id
 AND pc.column_id = fkc.parent_column_id
JOIN sys.columns AS rc
  ON rc.object_id = fkc.referenced_object_id
 AND rc.column_id = fkc.referenced_column_id
WHERE fk.parent_object_id = OBJECT_ID(N'dbo.project_tasks')
ORDER BY fk.name, fkc.constraint_column_id;
```

Notice that `parent_side_column` in this catalog query refers to **the column of the table holding the FK** (the child in relational terminology), whereas `referenced_side_column` is the column of the referenced table (the parent). System catalog naming here is easily confused with business "parent table / child table" terminology.

### Oracle: Inspecting Constraint Column Order in Metadata

```sql
-- Oracle Database: constraint columns in the current user's schema.
SELECT
    constraint_name,
    table_name,
    column_name,
    position
FROM user_cons_columns
WHERE constraint_name IN ('FK_PROJECT_TASKS_CODES', 'PK_PROJECT_CODES')
ORDER BY constraint_name, position;
```

Unquoted constraint names are normally stored in uppercase. To see which parent constraint an FK references, also inspect `USER_CONSTRAINTS.R_CONSTRAINT_NAME` and constraint type `R`.

## 13. Designing Multi-Column Keys: Order, Uniqueness Scope, and Tenant Isolation

Choosing a multi-column key should be driven by the **uniqueness scope of the data**, not merely which columns appear in the UI.

### Example 1 — Invoice Numbers Unique Only Within a Store

```sql
CREATE TABLE store_invoices (
    store_id   BIGINT NOT NULL,
    invoice_no VARCHAR(30) NOT NULL,
    issued_at  DATE NOT NULL,
    PRIMARY KEY (store_id, invoice_no)
);
```

The invoice lines table should reference `(store_id, invoice_no)` so that invoice `INV-001` in store 1 is never confused with an invoice of the same number in store 2.

### Example 2 — Invoice Lines Sequenced per Invoice

```sql
CREATE TABLE invoice_lines (
    store_id   BIGINT NOT NULL,
    invoice_no VARCHAR(30) NOT NULL,
    line_no    INTEGER NOT NULL,
    item_name  VARCHAR(100) NOT NULL,

    CONSTRAINT pk_invoice_lines
        PRIMARY KEY (store_id, invoice_no, line_no),

    CONSTRAINT fk_invoice_lines_invoice
        FOREIGN KEY (store_id, invoice_no)
        REFERENCES store_invoices (store_id, invoice_no)
);
```

The child table has a **three-column primary key**, while its **foreign key has only two columns**. No rule requires a child table's PK and its FK to have the same number of columns: they serve **two distinct purposes**.

### Example 3 — Tenant Isolation Even When Using a Surrogate Key

Suppose `projects` has a globally unique `project_id`, and `tasks` also stores `tenant_id`. If the FK is only:

```sql
FOREIGN KEY (project_id) REFERENCES projects(project_id)
```

then the FK **only proves the project exists**; it does not check `tasks.tenant_id = projects.tenant_id`.

To enforce both conditions in the database, `projects` can declare `UNIQUE (tenant_id, project_id)`, and `tasks` can declare:

```sql
FOREIGN KEY (tenant_id, project_id)
REFERENCES projects (tenant_id, project_id)
```

Then a task is only valid if **`project_id` exists under that exact `tenant_id`**. This is a practical use of composite FKs to prevent cross-tenant references.

## 14. Considerations When Changing Schemas or Column Order

If an active table needs to add a column to a key, reorder key columns, or switch from a single-column FK to a composite FK, it is no longer just tidying up a column list:

- **Legacy data:** locate child rows lacking a matching parent key tuple under the new definition.
- **Parent key constraints:** a valid PK/UNIQUE must exist on the referenced column tuple; you may need to create a new constraint or index.
- **Application code:** update `JOIN`s, `INSERT`s, `UPDATE`s, `DELETE`s, ORM mappings, and cross-system payloads.
- **`NULL`:** decide whether each column is mandatory; account for `MATCH SIMPLE`/`MATCH FULL` where supported.
- **ON DELETE/UPDATE actions:** review cascade, restrict, and set-null policies under the new relationship.
- **Indexes and performance:** align column order with real queries and avoid redundant indexes.
- **Rollout order:** if transitioning between old and new application versions, prepare a multi-phase migration; never drop old constraints before new integrity protections are ready.
- **DDL and locking:** lock behavior, transactional DDL/rollback, and online capabilities depend on the DBMS.

In code reviews, a brief checklist template is often very helpful:

```text
Parent table:
Parent candidate key (in order):   (________, ________)
Child table:
Child FK (in order):               (________, ________)
Mapping 1: child.________ -> parent.________
Mapping 2: child.________ -> parent.________
Are both child columns NOT NULL?:
Is a partially missing FK allowed?:
ON DELETE / ON UPDATE:
Child-side index:
Do JOIN queries include all columns?:
```

When modifying multi-column relationships, inspect constraint metadata directly to verify **every column's position**, rather than trusting only a constraint name like `fk_tasks_projects`.

## 15. Common Errors

| Symptom | Likely Cause | Remedy |
| --- | --- | --- |
| FK points to wrong-tenant project yet still gets created | Same-typed columns were swapped on the child side | Check every positional pair in the FK and verify existing data |
| FK/PK column count mismatch error | FK lists 2 columns while target has 1 or 3 | Match the target list to the corresponding candidate key |
| "No unique constraint matching" or referenced key error | Parent lacks a valid PK/UNIQUE on the chosen column tuple | Create the proper candidate key and resolve duplicates first |
| Type or collation mismatch error | Columns at the same position are incompatible per DBMS | Align type definitions and required charset/collation |
| Child row with `(10, NULL)` gets inserted | `MATCH SIMPLE` skips checking when one component is missing | Add `NOT NULL` if all parts are required; consider `MATCH FULL` if supported |
| FK works yet JOIN returns extra rows | `JOIN` omitted one key component | Include the full FK column pair in the `ON` clause |
| Filtering on the second column of a composite index is slow | Index column order does not match the query predicate | Inspect `EXPLAIN` and consider an index matching actual filters |
| Deleting a parent wipes out many child rows | `ON DELETE CASCADE` was declared | Review deletion policy against business rules |
| Adding an FK to an old table fails | Orphaned child tuples or missing parent keys exist | Audit and clean data before adding/validating the constraint |
| Same SQL behaves differently on SQLite/MySQL/PostgreSQL | Different FK, index, `MATCH`, and engine configuration rules | Document DBMS, version, settings, and inspect metadata |

## 16. Practice Exercises

### Exercise 1 — Predicting Tuple Validity

Parent table `projects` has PK `(tenant_id, project_code)` and rows `(1,'A')`, `(1,'B')`, `(2,'A')`. The child table has the matching composite FK with both columns `NOT NULL`.

State whether each child FK tuple is valid or rejected:

1. `(1,'A')`
2. `(2,'B')`
3. `(2,'A')`
4. `(3,'A')`
5. `(1,'B')`

**Hint:** check **both values together in the same parent row**, not each column independently.

### Exercise 2 — Catching a Swapped-Column Bug

Given the parent table:

```sql
CREATE TABLE warehouse_bins (
    warehouse_id BIGINT NOT NULL,
    bin_no       BIGINT NOT NULL,
    PRIMARY KEY (warehouse_id, bin_no)
);
```

A child table declares:

```sql
FOREIGN KEY (bin_no, warehouse_id)
REFERENCES warehouse_bins (warehouse_id, bin_no)
```

Write out the two column pairs the DBMS actually checks and fix the FK according to business intent.

### Exercise 3 — Distinguishing UNIQUE and FOREIGN KEY

A `users` table must allow duplicate usernames across tenants, while forbidding duplicates within the same tenant. A `login_events` table must reference users via `(tenant_id, username)`. Specify the constraints needed on **both tables**, including appropriate `NULL` requirements.

### Exercise 4 — Analyzing NULL Behavior

A two-column FK uses `MATCH SIMPLE`. Why can `(10, NULL)` be inserted even with no matching parent record? If business rules allow "either the whole tuple is absent, or the whole tuple is present," which PostgreSQL option fits? If business rules **require** a project, what must be added?

### Exercise 5 — Index Ordering

An `invoice_lines` table is commonly queried as:

```sql
SELECT *
FROM invoice_lines
WHERE store_id = 7
  AND invoice_no = 'INV-01';

SELECT *
FROM invoice_lines
WHERE store_id = 7;
```

Between `(store_id, invoice_no)` and `(invoice_no, store_id)`, which index order usually fits both filters better? Why is choosing index order different from arbitrarily flipping column order on one side of an FK?

### Exercise 6 — Multi-Column JOIN

Table `employees` has `company_id` and `department_id`; table `departments` has PK `(company_id, department_id)`. Write the correct `JOIN` and explain the risk of joining only on `department_id`.

### Reference Answers

1. Valid: `(1,'A')`, `(2,'A')`, `(1,'B')`. Rejected: `(2,'B')` and `(3,'A')`.
2. The buggy FK maps `child.bin_no -> parent.warehouse_id` and `child.warehouse_id -> parent.bin_no`. Fix it to `FOREIGN KEY (warehouse_id, bin_no) REFERENCES warehouse_bins(warehouse_id, bin_no)`.
3. `users` needs `UNIQUE (tenant_id, username)` or the matching composite PK; `login_events` needs FK `(tenant_id, username)` referencing that pair. Identifying user columns should be `NOT NULL` when every event requires a user.
4. `MATCH SIMPLE` skips tuple checking if any column is `NULL`. PostgreSQL `MATCH FULL` rejects partially missing tuples; `NOT NULL` on each column guarantees the full tuple is always provided.
5. `(store_id, invoice_no)` usually fits better because both queries filter on the leading column `store_id`. In an FK, column order defines **positional relational mapping**, not merely an optimization hint.
6. `JOIN departments d ON d.company_id = e.company_id AND d.department_id = e.department_id`. Joining only on `department_id` can match an employee to a same-numbered department in a different company.

The core principles to hold onto when using multi-column constraints are: **PK/UNIQUE defines uniqueness of the whole tuple; FK checks that exact tuple in the parent table; column order in an FK defines positional pairing**. After declaring them, inspect constraint metadata and test both valid and invalid tuples to confirm the database enforces the intended relationship.
