# Object Qualification and Name Scoping

In SQL, names like `employees`, `hr.employees`, `e.name`, and `company_db.hr.employees` are not merely dotted character strings. Each part of the name specifies the **target object to access** or the **scope in which to locate that object**. Understanding how a DBMS resolves names helps you avoid "table/column not found" errors, prevent reading the wrong data when two objects share the same name, and write queries with multiple tables, subqueries, or CTEs clearly.

This lesson focuses on **syntax and semantics**: when to use unqualified names, qualified names, and aliases; which scopes the DBMS searches for a name; and which names are visible in each part of a query. Primary hands-on examples use **PostgreSQL**, while highlighting key differences with MySQL, SQL Server, Oracle, and SQLite.

## 1. Identifiers, Qualified Names, and Unqualified Names

An **identifier** is a name given by the SQL author to an object: a table, view, schema, column, alias, function, and so on. For example, `employees` is an identifier in:

```sql
SELECT name FROM employees;
```

An **unqualified name** specifies only the object name itself: `employees`, `name`. A **qualified name** prepends one or more scoping parts separated by periods:

```text
hr.employees
│       └── table name
└────────── schema name

e.name
│ └──────── column name
└────────── alias of the data source in the query

company_db.hr.employees   -- example three-part name in DBMSs that support it
```

The period only acquires meaning once SQL is parsed by **syntactic position**. In `FROM hr.employees`, `hr` may be a schema. In `SELECT e.name`, `e` is typically an alias declared in `FROM`. You cannot inspect `a.b` in isolation and conclude that `a` is always a schema.

**Name resolution** is the process by which the DBMS binds each name appearing in SQL to a valid object, column, or expression. Parsing and name binding happen before the DBMS executes data reads or writes. If a name does not exist, matches multiple candidates ambiguously, or is outside the permitted scope, the SQL statement can be rejected during preparation.

### One-, Two-, Three-, and Four-Part Names

| Form | Example | Typical Meaning |
| --- | --- | --- |
| One-part | `employees` | Table name resolved against the default database/schema or search path |
| Two-part | `hr.employees` | Usually `schema.table`; in MySQL, typically `database.table` |
| Two-part in an expression | `e.name` | Column `name` of the data source aliased as `e` |
| Three-part | `SalesDB.hr.employees` | `database.schema.table` in SQL Server |
| Four-part | `RemoteServer.SalesDB.hr.employees` | Linked server + database + schema + object in SQL Server |

This table describes **typical usage**, not a formula that applies identically to every DBMS or object type.

## 2. Name Scoping Has Multiple Layers

Think of an SQL connection as having three context layers:

```text
CONNECTION / SESSION
  └─ Server, connected database, user, and schema search configuration
       └─ QUERY BLOCK
            ├─ Data sources in FROM and their aliases
            ├─ Columns provided by those sources
            └─ Output names created via AS (only usable in permitted positions)
                 └─ NESTED QUERY BLOCK
                      ├─ Local names of the inner block
                      └─ Selected names from the outer block used for correlation
```

Each layer answers a different question:

- **Database/schema scope:** Which table does `FROM employees` point to? Is `FROM hr.employees` unambiguous?
- **Query block scope:** Does `name` belong to table `e` or `d`? Is alias `e` declared in `FROM` of this block?
- **Nested query scope:** Can a subquery see aliases from the outer block? Can the subquery's internal aliases be referenced outside?
- **Output expression scope:** Can an alias defined via `AS` in `SELECT` be used in `WHERE`, `GROUP BY`, or `ORDER BY`?

These rules depend on **name kind**, **syntactic position**, and **DBMS**. There is no single "global namespace" shared by all identifiers in SQL.

## 3. Which Database and Schema Are Searched for Table Names?

Suppose a practice database `training_lab` has two schemas:

```text
training_lab
├── hr
│   └── employees
└── archive
    └── employees
```

Both tables can be named `employees` because they live in different schemas. The names `hr.employees` and `archive.employees` pinpoint the target table. The unqualified name `employees` depends on the session context.

### PostgreSQL: Current Database and `search_path`

PostgreSQL connects to a specific database. Within that database, `search_path` determines the search order for certain object types when you write schema-unqualified names.

```sql
SELECT current_database() AS current_database_name,
       current_schema()   AS current_schema_name,
       current_user       AS current_role_name;

SHOW search_path;

SELECT * FROM hr.employees;  -- schema-qualified name
SELECT * FROM employees;     -- name resolved via search_path
```

These `SELECT` statements assume the tables exist. Never guess the active database from a GUI tab title alone; inspect the actual connection context.

In PostgreSQL, a three-part name `database.schema.table` can only refer to the **currently connected database**; it does not provide direct cross-database querying. Accessing data in another database requires a separate connection or an explicitly configured mechanism such as a foreign data wrapper.

### Differences Across DBMSs

| DBMS | Where Unqualified Table Names Are Searched | Qualified Name Example |
| --- | --- | --- |
| PostgreSQL | Currently connected database; schemas according to `search_path` and system rules | `hr.employees` |
| MySQL | Default database of the connection, typically set with `USE` | `training_lab.employees` |
| SQL Server | Current database; user's default schema and related resolution rules | `TrainingLab.hr.employees` |
| Oracle Database | Schema tied to the current user/context, plus cross-schema references when permitted | `HR.EMPLOYEES` |
| SQLite | `main`, `temp`, and databases attached with `ATTACH` per object-lookup rules | `main.employees` |

In standard SQL, `catalog` is an identifier layer above schema, though DBMSs represent and support this layer differently. Do not assume `CREATE SCHEMA` in MySQL is equivalent to `CREATE SCHEMA` in PostgreSQL: MySQL treats `SCHEMA` essentially as a synonym for `DATABASE`.

## 4. Creating Sample Data to Observe Name Resolution

The following example is for **PostgreSQL**. Connect to a practice database where you have permission to create schemas. Run the entire block **once** on a schema that does not yet exist; if `name_scope_lab` already exists, use another practice schema of your own. These statements create tables and insert sample rows.

```sql
CREATE SCHEMA name_scope_lab;

CREATE TABLE name_scope_lab.departments (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE name_scope_lab.employees (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    department_id INTEGER NOT NULL
        REFERENCES name_scope_lab.departments(id),
    manager_id    INTEGER
        REFERENCES name_scope_lab.employees(id),
    salary        NUMERIC(12, 2) NOT NULL
);

INSERT INTO name_scope_lab.departments (id, name)
VALUES (10, 'Engineering'),
       (20, 'Support');

INSERT INTO name_scope_lab.employees
    (id, name, department_id, manager_id, salary)
VALUES
    (1, 'An',   10, NULL, 3000.00),
    (2, 'Binh', 10, 1,    2500.00),
    (3, 'Chi',  20, 1,    2000.00);

SELECT id, name
FROM name_scope_lab.employees
ORDER BY id;
```

This exercise intentionally gives both tables `id` and `name` columns. This makes ambiguity errors immediately visible when joining tables using unqualified column names.

## 5. Column Name Scope: Single Table vs. Multiple Tables

When a query block has only one table in `FROM`, unqualified column names are usually unambiguous:

```sql
SELECT id, name, salary
FROM name_scope_lab.employees
WHERE salary >= 2500;
```

When a query joins multiple tables, each shared column must be qualified with its source. Consider:

```sql
SELECT id, name
FROM name_scope_lab.employees AS e
JOIN name_scope_lab.departments AS d
  ON e.department_id = d.id;
```

In PostgreSQL, this fails with **`column reference "id" is ambiguous`** because both `e` and `d` have an `id` column. The `name` column is likewise ambiguous. The unambiguous version:

```sql
SELECT e.id,
       e.name AS employee_name,
       d.name AS department_name
FROM name_scope_lab.employees AS e
JOIN name_scope_lab.departments AS d
  ON e.department_id = d.id
ORDER BY e.id;
```

Here:

- `name_scope_lab.employees` is a **schema-qualified table name**.
- `AS e` declares a **table alias** within the query block.
- `e.name` is a **column reference** qualified by alias `e`.
- `AS employee_name` names the **output column**; it does not rename the physical table column.

Table aliases `e` and `d` keep SQL concise yet precise. Whenever two joined tables share `id`, write `e.id` or `d.id` according to the intended meaning rather than guessing from `FROM` order.

### Table Aliases Hide the Original Table Name in the Same Query Block

In PostgreSQL, once a table is given an alias in `FROM`, references to that table within the same block must use the alias:

```sql
-- Correct
SELECT e.name
FROM name_scope_lab.employees AS e;

-- Wrong in PostgreSQL: alias e is defined, yet the original table name is referenced
SELECT employees.name
FROM name_scope_lab.employees AS e;
```

An alias used in an SQL expression is **not a schema**. For instance, `e.name` in `SELECT` points to column `name` of source `e`, whereas `name_scope_lab.employees` after `FROM` points to the stored table.

## 6. Output Column Aliases Have Their Own Scope

Compare these two uses of `annual_salary`:

```sql
-- Valid in PostgreSQL: ORDER BY can use an output alias
SELECT e.name,
       e.salary * 12 AS annual_salary
FROM name_scope_lab.employees AS e
ORDER BY annual_salary DESC;

-- Invalid: WHERE cannot reference an output alias defined in SELECT
SELECT e.name,
       e.salary * 12 AS annual_salary
FROM name_scope_lab.employees AS e
WHERE annual_salary > 30000;
```

How to fix the second query:

```sql
SELECT e.name,
       e.salary * 12 AS annual_salary
FROM name_scope_lab.employees AS e
WHERE e.salary * 12 > 30000
ORDER BY annual_salary DESC;
```

The reason is not merely textual position in the statement. In **clause semantics**, `WHERE` filters source rows, while `annual_salary` is an output name created by `SELECT`. PostgreSQL allows output names in `ORDER BY` (and certain `GROUP BY` usages), but not in `WHERE` or `HAVING` in this manner. DBMSs differ in clause-specific exceptions, so write out the underlying expression/source reference when portability matters.

Grouping example:

```sql
SELECT d.name AS department_name,
       COUNT(*) AS employee_count
FROM name_scope_lab.employees AS e
JOIN name_scope_lab.departments AS d
  ON e.department_id = d.id
GROUP BY d.id, d.name
ORDER BY employee_count DESC, department_name;
```

`GROUP BY` specifies source columns `d.id` and `d.name`. `ORDER BY` uses output aliases `employee_count` and `department_name`. Giving an output alias the same name as a source column can trigger different precedence rules between `ORDER BY` and `GROUP BY`, so avoid conflicting alias names unnecessarily.

## 7. Subquery Scope and Correlated Subqueries

Each `SELECT` block has its own data-source scope. An alias declared **inside** a subquery does not automatically exist in the **outer** block.

```sql
SELECT filtered.name
FROM (
    SELECT e.name, e.salary
    FROM name_scope_lab.employees AS e
    WHERE e.salary >= 2500
) AS filtered
ORDER BY filtered.salary DESC;
```

- `e` is only visible inside the subquery (the block in parentheses).
- `filtered` is the alias of the **derived table** in the outer query.
- The outer query sees the columns `name` and `salary` projected by the subquery; it cannot reference `e.name` from the inner block.

A **correlated subquery**, by contrast, intentionally references names from the outer block. For example, finding employees whose salary exceeds their own department's average:

```sql
SELECT e.name, e.salary, e.department_id
FROM name_scope_lab.employees AS e
WHERE e.salary > (
    SELECT AVG(inner_e.salary)
    FROM name_scope_lab.employees AS inner_e
    WHERE inner_e.department_id = e.department_id
)
ORDER BY e.id;
```

Here, `inner_e` belongs to the subquery block; `e.department_id` is resolved in the outer block. With the sample data, `An` has salary `3000`, above the Engineering average of `2750`; `Binh` and `Chi` do not meet the condition.

A good practice is to **use distinct aliases for each block in correlated queries**. Reusing `e` inside the subquery causes the local alias to shadow the outer alias; a condition meant to compare across blocks can silently turn into a self-comparison within the inner block.

### When Can a Subquery Not See Outer Names?

Not every nested SQL position can freely reference outer columns. In PostgreSQL, an ordinary derived table in `FROM` cannot read columns from preceding `FROM` items; to permit that dependency, use `LATERAL`:

```sql
SELECT d.name AS department_name,
       best.name AS highest_paid_employee
FROM name_scope_lab.departments AS d
LEFT JOIN LATERAL (
    SELECT e.name
    FROM name_scope_lab.employees AS e
    WHERE e.department_id = d.id
    ORDER BY e.salary DESC
    LIMIT 1
) AS best ON TRUE
ORDER BY d.id;
```

In this example, `LATERAL` allows the `FROM` subquery to reference `d.id` from the preceding source. SQL Server provides `APPLY` for many similar cases; do not assume `LATERAL` is supported identically across all DBMSs.

## 8. CTE Scope with `WITH`

A **Common Table Expression (CTE)** assigns a name to a temporary query result within the scope of a single statement. A CTE is not a persistent table stored in a schema:

```sql
WITH high_salary_employees AS (
    SELECT e.name, e.salary
    FROM name_scope_lab.employees AS e
    WHERE e.salary >= 2500
)
SELECT h.name
FROM high_salary_employees AS h
ORDER BY h.salary DESC;
```

The name `high_salary_employees` exists only for the statement containing `WITH`, not for subsequent `SELECT` statements. The columns visible to the outer query are those projected by the CTE (`name`, `salary`), not all columns from the underlying base table.

A CTE can **share the same unqualified name as a real table**, causing references in `FROM` to bind to the CTE instead of the physical table within that scope:

```sql
WITH employees AS (
    SELECT name
    FROM name_scope_lab.employees
    WHERE salary >= 2500
)
SELECT name
FROM employees;  -- this name refers to the statement's CTE
```

In PostgreSQL, `name_scope_lab.employees` still refers to the physical table, while unqualified `employees` in the main query's `FROM` refers to the CTE. This is a form of **shadowing**, similar to how a table alias hides the base table name, applied at the CTE level.

CTEs also have visibility rules relative to other CTEs in the same `WITH` clause, and `WITH RECURSIVE` adds further rules. Do not assume any CTE can reference any other CTE regardless of declaration order or DBMS syntax.

## 9. Quotes and Casing Can Change the Resolved Object

Unquoted names and quoted names are not always equivalent.

In PostgreSQL, **unquoted** identifiers are folded to lowercase. **Double-quoted** identifiers preserve exact casing:

```sql
-- Standalone example to illustrate syntax; does not need to run with the sample data
CREATE TABLE name_scope_lab."EmployeeRecords" (
    "EmployeeId" INTEGER PRIMARY KEY
);

SELECT "EmployeeId"
FROM name_scope_lab."EmployeeRecords";
```

Unquoted `EmployeeRecords` would be interpreted as `employeerecords` in PostgreSQL, failing to match the table just created. In standard SQL, double quotes delimit quoted identifiers; single quotes delimit string literals such as `'An'`.

Distinguish **a dot acting as a separator** from **a dot inside a quoted name**:

```sql
-- PostgreSQL: schema name_scope_lab, table named employees
SELECT * FROM name_scope_lab.employees;

-- This would be ONE table name containing a dot if such a table were created:
-- SELECT * FROM "name_scope_lab.employees";
```

The second case is a single quoted identifier, not equivalent to `schema.table`. In practice, use lowercase `snake_case` identifiers such as `employee_records` or `department_id` to minimize quoting.

MySQL commonly uses backticks for identifiers; SQL Server supports brackets `[Name]` and double quotes depending on settings; case-sensitivity rules can also depend on the OS or collation. Never copy quoting conventions from one DBMS to another without checking.

## 10. Name Scope and Access Permissions Are Separate Concerns

A qualified name identifies the target object precisely, but **does not grant permission**. For example, `SELECT * FROM name_scope_lab.employees` may resolve the exact table yet still be denied if the active role lacks privileges.

In PostgreSQL, database connect privileges, schema `USAGE` privileges, and table `SELECT` privileges are separate layers. Setting `search_path` to include a schema does not imply every table in that schema is readable.

Conversely, missing privileges or restricted metadata visibility can hinder object discovery. When encountering an error, separate:

1. **Wrong context:** connected to the wrong database or looking in the wrong schema.
2. **Wrong name/scope:** nonexistent alias, ambiguous column reference, out-of-scope column, or mismatched case/quoting.
3. **Insufficient privileges:** the object was resolved, but the operation is not permitted.

Explicit schema qualification also reduces reliance on session `search_path`. In high-privilege code, carefully controlling identifier sources and search scope is critical to avoid accidentally resolving an identically named object in another schema.

## 11. How to Check How the DBMS Resolves Names

In PostgreSQL, follow these three steps before editing SQL:

### Step 1: Check the Connection Context

```sql
SELECT current_database(), current_schema(), current_user;
SHOW search_path;
```

To test changing unqualified name lookup in the **current session**:

```sql
SET search_path TO name_scope_lab, public;

SELECT name FROM employees ORDER BY id;

RESET search_path;
```

After `SET`, schema-unqualified `employees` can be found in `name_scope_lab` first. `RESET` restores the session's default value, which is not necessarily always `public`. Note that PostgreSQL also has special resolution rules for `pg_catalog`, temporary schemas, and certain object kinds, so `search_path` does not apply identically to every identifier.

### Step 2: Inspect Objects in Metadata

```sql
SELECT table_catalog, table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'name_scope_lab'
ORDER BY table_name;

SELECT table_schema, table_name, column_name, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'name_scope_lab'
  AND table_name = 'employees'
ORDER BY ordinal_position;
```

`information_schema` is an SQL-standard metadata interface; object visibility can depend on user privileges and vary across DBMSs. In PostgreSQL, you can also check how a table name resolves with:

```sql
SELECT to_regclass('name_scope_lab.employees') AS resolved_table;
```

If it returns `NULL`, check spelling, active database, and schema name rather than guessing the object was dropped. `to_regclass` is a PostgreSQL-specific function, not standard SQL.

### Step 3: Narrow Down the Failing SQL

When a multi-table join fails with ambiguity, add explicit aliases to all shared columns. When a subquery reports an unrecognized alias, check **which `SELECT` block** declares that alias. When a `WHERE` clause rejects a name, check whether it is a **source column** or an **output alias**.

| Error Symptom | Question to Check | Resolution |
| --- | --- | --- |
| `relation "employees" does not exist` | Are you in the right database? Is the schema in `search_path`? Is the name quoted/cased specially? | Try `name_scope_lab.employees` and inspect metadata |
| `column reference "name" is ambiguous` | Do multiple sources share a `name` column? | Write `e.name` or `d.name` |
| `missing FROM-clause entry for table "e"` | Is alias `e` declared in the current block? Was it shadowed by another alias? | Inspect `FROM` and outer/inner query scope |
| `column "annual_salary" does not exist` in `WHERE` | Is `annual_salary` only an output alias in `SELECT`? | Repeat the base expression or wrap in an outer query/CTE |
| `permission denied for schema ...` | Does the role have `USAGE` on the schema and permissions on the object? | Verify grants; do not try to work around it with unqualified names |

The error messages in this table reflect typical PostgreSQL output; other DBMSs use different error codes and wording.

## 12. Qualification in Dynamic SQL and Applications

When an application accepts user input, **data values** and **SQL object names** must be handled differently. A bind parameter is for values in conditions, and cannot substitute a table or schema name:

```sql
-- PostgreSQL: a prepared statement with a value parameter
PREPARE find_employee(integer) AS
SELECT e.id, e.name
FROM name_scope_lab.employees AS e
WHERE e.id = $1;

EXECUTE find_employee(2);
DEALLOCATE find_employee;
```

Here, `$1` represents an **id value**, not an identifier. Never build SQL by concatenating a user-entered table name directly into `FROM`. If dynamic table or schema selection is unavoidable, the application must restrict choices to an allowlist of valid names and quote identifiers using the DBMS-specific driver/library mechanism. Writing explicit `schema.table` names remains good practice, though it does not replace input validation.

## 13. Practice Exercises

Use the `name_scope_lab` data created in Section 4 in PostgreSQL. Read each requirement, predict how names will resolve, and only then run valid SQL.

**Exercise 1 — Qualified vs. Unqualified Names.** Run `SELECT * FROM name_scope_lab.employees`. Next, try `SELECT * FROM employees` before and after `SET search_path TO name_scope_lab, public`. Explain why unqualified names depend on context while schema-qualified names identify the table unambiguously.

**Exercise 2 — Two Columns with the Same Name.** Given:

```sql
SELECT name
FROM name_scope_lab.employees AS e
JOIN name_scope_lab.departments AS d
  ON e.department_id = d.id;
```

Why does `name` cause an error? Fix it to return `employee_name` and `department_name`.

**Exercise 3 — Alias Scope.** Why is the statement below invalid in PostgreSQL? Rewrite it correctly.

```sql
SELECT e.name, e.salary * 12 AS annual_salary
FROM name_scope_lab.employees AS e
WHERE annual_salary >= 30000;
```

**Exercise 4 — Correlated Subquery.** In the Section 7 example finding salaries above the department average, identify which alias belongs to the outer query, which belongs to the subquery, and which reference creates the correlation.

**Exercise 5 — CTE Shadowing.** Given `WITH employees AS (...) SELECT ... FROM employees`, what does the final `FROM employees` refer to? How would you reference the physical table instead?

### Suggested Answers

- **Exercise 1:** `name_scope_lab.employees` specifies both schema and table in the connected database; unqualified `employees` relies on `search_path` containing a matching schema or resolves to an identically named object elsewhere.
- **Exercise 2:** Both `e` and `d` have a `name` column. Write `SELECT e.name AS employee_name, d.name AS department_name ...`.
- **Exercise 3:** `annual_salary` is an output alias in `SELECT`, not a source column available in `WHERE`. Replace it with `WHERE e.salary * 12 >= 30000`; `ORDER BY annual_salary` remains valid.
- **Exercise 4:** `e` belongs to the outer block, `inner_e` belongs to the inner block, and `inner_e.department_id = e.department_id` correlates rows between the two scopes.
- **Exercise 5:** Unqualified `employees` refers to the CTE in that statement; `name_scope_lab.employees` refers to the physical table.

When reading a complex SQL statement, trace in order: **which clause the name appears in → what kind of name it is (table, column, alias, CTE) → the nearest scope declaring that name → which database/schema is searched if resolving a stored object**. This habit helps distinguish syntax errors from name-resolution errors and privilege errors.
