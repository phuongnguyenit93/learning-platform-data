# Renaming Tables, Columns, and Constraints

In **Database SQL**, a database schema is not immutable. When business terminology changes, a data model is normalized, or naming conventions are standardized, you may need to rename a **table**, a **column**, or a **constraint** without changing the meaning of the data. These operations belong to **DDL (Data Definition Language)**: they modify the *schema*, and therefore affect SQL queries, applications, reports, and components depending on the old names.

This lesson explains renaming principles, demonstrates them in PostgreSQL, and introduces the syntax for MySQL/MariaDB, SQLite, SQL Server, and Oracle Database. A key point is distinguishing **renaming an existing object** from **dropping and recreating the object**: they have very different consequences for data, constraints, permissions, locking, and reversibility.

## 1. Three objects you may need to rename

Suppose a sales system has the table `customer_orders`, columns `order_id`, `order_note`, and `order_status`, and primary key constraint `pk_customer_orders`. After standardizing naming conventions, we want:

| Object | Old name | New name | Meaning of change |
| --- | --- | --- | --- |
| Table | `customer_orders` | `purchase_orders` | Table name reflects new business terminology |
| Column | `order_note` | `notes` | Clearer, more concise attribute name |
| Column | `order_status` | `status` | Standardizes status naming within the table context |
| Primary key constraint | `pk_customer_orders` | `pk_purchase_orders` | Constraint name matches the new table name |
| Check constraint | `ck_customer_orders_status` | `ck_purchase_orders_status` | Constraint name reflects current structure |

**Renaming does not mean changing values.** For example, when `order_note` is renamed to `notes`, the note text in each row keeps the same meaning as before. Similarly, renaming a primary key constraint does not change which column is the primary key; constraint names primarily serve administration, error diagnostics, and migrations.

However, names are part of the **interface between the database and applications**. Existing SQL such as:

```sql
SELECT order_id, order_note
FROM customer_orders;
```

will need to be adjusted after the table and column are renamed:

```sql
SELECT order_id, notes
FROM purchase_orders;
```

Old names may also be used in many places beyond this SQL query: views, triggers, procedures, reports, ORM/JPA mappings, APIs, ETL pipelines, access permissions, deployment scripts, and external systems.

## 2. How does RENAME differ from DROP, CREATE, and UPDATE?

A rename operation keeps the **logical object** intact and changes its identifier according to the DBMS's capabilities. When an engine supports direct `RENAME` commands, it is typically far less disruptive to data than rebuilding the table.

| Command / operation | Primary effect | Intended to change row values? |
| --- | --- | --- |
| `ALTER TABLE ... RENAME TO ...` | Renames a table | No |
| `ALTER TABLE ... RENAME COLUMN ...` | Renames a column | No |
| `ALTER TABLE ... RENAME CONSTRAINT ...` | Renames a constraint if supported by DBMS | No |
| `UPDATE ... SET ...` | Changes values inside rows | **Yes** |
| `DROP TABLE` | Removes the table, potentially losing data and relationships | **Risk of data loss** |
| `CREATE TABLE` | Creates a new table | Does not carry over data from an old table automatically |

Do not use "`DROP` the old table and `CREATE` a new one" just to rename, because you would have to manually copy data, indexes, foreign keys, permissions, triggers, and dependent components. Some DBMSs **do not support renaming constraints directly**, making constraint recreation a special case that requires a specific migration procedure.

### Distinguishing table name and schema

In syntax like `public.customer_orders`:

- `public` is the **schema** in PostgreSQL.
- `customer_orders` is the **table name** inside that schema.
- Renaming the table to `purchase_orders` **does not mean** moving the table to another schema.

PostgreSQL example:

```sql
-- Rename the table while keeping it inside the public schema:
ALTER TABLE public.customer_orders
RENAME TO purchase_orders;

-- Moving to another schema is a separate operation (syntax illustration only):
-- ALTER TABLE public.purchase_orders SET SCHEMA archive;
```

To avoid targeting the wrong object when multiple schemas share table names, specify the schema explicitly in DDL where supported by the DBMS. Before renaming, verify the **exact database, schema, and object**.

## 3. End-to-end practice with PostgreSQL

This example uses **PostgreSQL** and runs in a **practice database**. Do not apply these creation/rename commands verbatim to a database that already has real tables with matching names.

### Step 1 — Create the table and named constraints

```sql
CREATE TABLE public.customer_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_note VARCHAR(200),
    order_status VARCHAR(12) NOT NULL DEFAULT 'NEW',

    CONSTRAINT pk_customer_orders
        PRIMARY KEY (order_id),

    CONSTRAINT ck_customer_orders_status
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

In this table:

- `order_id` is an auto-generated column protected by **PRIMARY KEY**.
- `customer_id` is the customer ID; this lesson does not create a customers table or declare a **FOREIGN KEY** yet.
- `order_note` holds notes and can be `NULL`.
- `order_status` defaults to `NEW`.
- `ck_customer_orders_status` permits only one of the three listed statuses.

Insert sample data:

```sql
INSERT INTO public.customer_orders
    (customer_id, order_note, order_status)
VALUES
    (101, 'Deliver during business hours', 'NEW'),
    (102, 'Customer paid', 'PAID');

SELECT order_id, customer_id, order_note, order_status
FROM public.customer_orders
ORDER BY order_id;
```

### Step 2 — Rename the table

PostgreSQL syntax:

```sql
ALTER TABLE schema_name.old_table_name
RENAME TO new_table_name;
```

Apply it:

```sql
ALTER TABLE public.customer_orders
RENAME TO purchase_orders;
```

After this command, queries must use the new table name:

```sql
SELECT order_id, customer_id, order_note, order_status
FROM public.purchase_orders
ORDER BY order_id;
```

The table name on the right side of `RENAME TO` is the new name **within the same schema**; do not write `public.purchase_orders` in the new-name position in PostgreSQL.

### Step 3 — Rename columns

Syntax:

```sql
ALTER TABLE schema_name.table_name
RENAME COLUMN old_column_name TO new_column_name;
```

Apply sequentially:

```sql
ALTER TABLE public.purchase_orders
RENAME COLUMN order_note TO notes;

ALTER TABLE public.purchase_orders
RENAME COLUMN order_status TO status;
```

You can now read the same records using the new column names:

```sql
SELECT order_id, customer_id, notes, status
FROM public.purchase_orders
ORDER BY order_id;
```

The column names change, **without changing data types, value positions, nullability, or default values** from the rename itself. PostgreSQL updates internal constraint definitions referencing `order_status` so the CHECK constraint continues validating the renamed `status` column. Its **name** `ck_customer_orders_status`, however, stays unchanged until renamed separately.

### Step 4 — Rename constraints

PostgreSQL provides:

```sql
ALTER TABLE schema_name.table_name
RENAME CONSTRAINT old_constraint_name TO new_constraint_name;
```

Apply it:

```sql
ALTER TABLE public.purchase_orders
RENAME CONSTRAINT pk_customer_orders TO pk_purchase_orders;

ALTER TABLE public.purchase_orders
RENAME CONSTRAINT ck_customer_orders_status
TO ck_purchase_orders_status;
```

Renaming a constraint **does not disable constraint enforcement**. In PostgreSQL, renaming a `PRIMARY KEY` or `UNIQUE` constraint that has a backing index also renames the associated index per PostgreSQL's mechanism. Manually created or independently named indexes still need checking, because **renaming a table or column does not guarantee every index, sequence, trigger, or constraint name follows the new convention automatically**.

### Step 5 — Verify names and data after the changes

Look up table names:

```sql
SELECT
    to_regclass('public.customer_orders') AS old_table,
    to_regclass('public.purchase_orders') AS new_table;
```

In PostgreSQL, `to_regclass(...)` returns `NULL` if no object matches the passed name; `new_table` should resolve to the new table.

Look up column names:

```sql
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'purchase_orders'
ORDER BY ordinal_position;
```

Look up constraint names and types:

```sql
SELECT constraint_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'public'
  AND table_name = 'purchase_orders'
ORDER BY constraint_name;
```

Finally, read the data and verify the constraint:

```sql
SELECT order_id, customer_id, notes, status
FROM public.purchase_orders
ORDER BY order_id;

-- Insert a valid value to verify CHECK is still active:
INSERT INTO public.purchase_orders
    (customer_id, notes, status)
VALUES (103, 'New order', 'NEW');
```

To test a CHECK failure, only run an invalid `INSERT` in a test environment (and handle transaction state appropriately for testing):

```sql
-- Expected to be rejected by PostgreSQL for violating CHECK.
INSERT INTO public.purchase_orders
    (customer_id, status)
VALUES (104, 'UNKNOWN');
```

The failed command proves the constraint remains active, though inside an open PostgreSQL transaction an error puts the transaction into an aborted state requiring `ROLLBACK`. Do not run intentional error tests inside the same transaction holding uncommitted changes you want to keep.

## 4. Wrapping renames in a single transaction in PostgreSQL

In practice, renaming a table, two columns, and two constraints is often **one logical schema change**. PostgreSQL lets you execute those `ALTER TABLE ... RENAME` operations inside a transaction to avoid leaving a half-renamed state if one step fails.

Assuming you have `public.customer_orders` in its **pre-rename** state (do not re-run if you already completed Section 3):

```sql
BEGIN;

ALTER TABLE public.customer_orders
RENAME TO purchase_orders;

ALTER TABLE public.purchase_orders
RENAME COLUMN order_note TO notes;

ALTER TABLE public.purchase_orders
RENAME COLUMN order_status TO status;

ALTER TABLE public.purchase_orders
RENAME CONSTRAINT pk_customer_orders TO pk_purchase_orders;

ALTER TABLE public.purchase_orders
RENAME CONSTRAINT ck_customer_orders_status TO ck_purchase_orders_status;

-- You can inspect data/metadata under the new names immediately inside the transaction:
SELECT order_id, notes, status
FROM public.purchase_orders
ORDER BY order_id;

COMMIT;
```

If an issue is found **before `COMMIT`**, run `ROLLBACK` to undo all changes in the transaction. Once `COMMIT`ted, reverting requires designing a reverse migration and checking applications/dependencies already updated to the new names.

### Locks and impact under concurrent access

In PostgreSQL, `ALTER TABLE ... RENAME` typically acquires a **strong lock on the table**, which can block concurrent queries for as long as the statement or transaction holds the lock. A transaction kept open for manual checks or waiting on applications can cause substantial disruption even though renaming metadata itself is fast.

Therefore, on active databases, plan for **deployment timing, lock wait timeouts, and behavior of running queries**. PostgreSQL's transactional DDL/rollback capability does not automatically make renaming a "zero-downtime" operation.

## 5. Renaming in MySQL and MariaDB

**MySQL** supports renaming tables using `RENAME TABLE` or `ALTER TABLE ... RENAME TO`:

```sql
-- MySQL:
RENAME TABLE customer_orders TO purchase_orders;

-- Alternative syntax; do not run both statements back-to-back:
-- ALTER TABLE customer_orders RENAME TO purchase_orders;
```

MySQL 8.0+ supports `RENAME COLUMN`:

```sql
-- MySQL 8.0+; assuming the table is already renamed:
ALTER TABLE purchase_orders
RENAME COLUMN order_note TO notes;
```

On older versions, you typically use `CHANGE COLUMN` and **restate the full column definition**, for example:

```sql
-- Syntax when CHANGE COLUMN is needed in MySQL:
ALTER TABLE purchase_orders
CHANGE COLUMN order_note notes VARCHAR(200) NULL;
```

`CHANGE COLUMN` does not merely rename: if you accidentally misstate the type, `NULL/NOT NULL`, `DEFAULT`, `COMMENT`, or other properties, you can inadvertently alter the column's definition. Always inspect `SHOW CREATE TABLE purchase_orders;` before choosing this approach. **MariaDB** has its own versions and `RENAME COLUMN` support levels; check your exact version rather than assuming MySQL documentation applies directly.

### Renaming an index vs. renaming a constraint

MySQL supports renaming a regular **index** via:

```sql
-- Run only if an index with the old name actually exists:
ALTER TABLE purchase_orders
RENAME INDEX ux_customer_orders_reference
TO ux_purchase_orders_reference;
```

This is **not** syntax for renaming every kind of constraint. In MySQL, `PRIMARY KEY` has a fixed index name `PRIMARY` and cannot be treated as an arbitrary index to rename like `ux_...`.

For named **FOREIGN KEY** and **CHECK** constraints, MySQL does not offer a general `RENAME CONSTRAINT` syntax like PostgreSQL. Migrations typically need to **drop and recreate the exact constraint under the new name**, preserving columns, expressions, `ON DELETE`/`ON UPDATE` actions, and other rules.

Example in **MySQL 8.0.16+** with a CHECK constraint named `ck_customer_orders_status` on `order_status`:

```sql
-- Apply only if the old CHECK exists and the expression matches the real schema:
ALTER TABLE purchase_orders
    DROP CHECK ck_customer_orders_status,
    ADD CONSTRAINT ck_purchase_orders_status
        CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED'));
```

This is a **constraint replacement** operation, different from merely renaming metadata. Ensure the new CHECK matches the old constraint's semantics and enforcement, validate existing data, and review lock/rebuild requirements. For FOREIGN KEYs, preserve the exact referenced table/columns and update/delete rules. Never blindly `DROP FOREIGN KEY` without confirming recreation is fully prepared.

**Transaction note:** many MySQL/MariaDB DDL commands perform an **implicit commit**, so `BEGIN ... ROLLBACK` does not undo them the way PostgreSQL does. Engine/version **atomic DDL** does not mean a sequence of rename commands can be rolled back together as one unit. Prepare reverse migrations and deployment plans before editing real schemas.

## 6. Renaming tables and columns in SQLite

SQLite supports:

```sql
-- SQLite:
ALTER TABLE customer_orders RENAME TO purchase_orders;

ALTER TABLE purchase_orders RENAME COLUMN order_note TO notes;
```

`RENAME COLUMN` has existed since SQLite **3.25.0**. SQLite stores schema definitions as SQL text; when renaming a column, SQLite attempts to update identifiable references in tables, indexes, triggers, and views. If renaming makes a reference **ambiguous**, the statement fails rather than rewriting incorrectly.

When renaming a table, how trigger/view and FOREIGN KEY references update has changed across SQLite versions. In SQLite **3.26.0+**, updating foreign key references on table rename was improved and typically no longer depends on `PRAGMA foreign_keys` as before; `PRAGMA legacy_alter_table` can re-enable the legacy behavior.

Check version and related settings:

```sql
SELECT sqlite_version();

PRAGMA foreign_keys;
PRAGMA legacy_alter_table;
```

SQLite has no general `ALTER TABLE ... RENAME CONSTRAINT` statement. Changing a constraint name or constraint definition typically requires the **table-rebuild workflow**: create a new table with the desired structure, copy data, recreate required indexes/triggers/views, and swap table names. This workflow must carefully handle foreign keys, dependent objects, and transaction state—never just run `CREATE TABLE new ...; DROP TABLE old;` and consider it done.

Inspect current definitions using:

```sql
SELECT type, name, tbl_name, sql
FROM sqlite_schema
WHERE tbl_name IN ('customer_orders', 'purchase_orders')
ORDER BY type, name;
```

After a migration involving foreign keys, SQLite provides a check to detect referential issues:

```sql
PRAGMA foreign_key_check;
```

If this query returns error rows, review the migration and affected data. Returning zero rows indicates no foreign-key violations were detected within that check's scope.

## 7. SQL Server: renaming with sp_rename

In **Microsoft SQL Server**, the common approach is the system stored procedure `sys.sp_rename`. Example in schema `dbo`:

```sql
-- SQL Server: rename table.
EXEC sys.sp_rename
    @objname = N'dbo.customer_orders',
    @newname = N'purchase_orders',
    @objtype = N'OBJECT';

-- After the table is renamed, rename column.
EXEC sys.sp_rename
    @objname = N'dbo.purchase_orders.order_note',
    @newname = N'notes',
    @objtype = N'COLUMN';

-- Rename a named primary key constraint.
EXEC sys.sp_rename
    @objname = N'dbo.pk_customer_orders',
    @newname = N'pk_purchase_orders',
    @objtype = N'OBJECT';
```

`@objname` specifies the old name (usually schema-qualified, and table-qualified when renaming a column); `@newname` is **only the new name**, without a schema prefix. `@objtype` specifies the object category, such as `OBJECT` or `COLUMN`. For constraints, verify the exact name and owning object before running; SQL Server manages constraints as schema objects.

SQL Server also uses `sp_rename` for indexes with `@objtype = N'INDEX'`. Renaming a primary key/unique constraint tied to an index follows specific synchronization rules; never assume renaming a table automatically renames all indexes and constraints.

Inspect after renaming:

```sql
-- SQL Server:
SELECT
    t.name AS table_name,
    c.name AS column_name
FROM sys.tables AS t
JOIN sys.columns AS c
    ON c.object_id = t.object_id
WHERE t.object_id = OBJECT_ID(N'dbo.purchase_orders')
ORDER BY c.column_id;

SELECT name, type_desc
FROM sys.objects
WHERE parent_object_id = OBJECT_ID(N'dbo.purchase_orders')
  AND type IN ('PK', 'UQ', 'F', 'C')
ORDER BY name;
```

**Crucially:** `sp_rename` does not automatically update the definition text of all stored procedures, views, triggers, or SQL embedded in applications. Search dependencies and update modules referencing old names; non-schema-bound views may need metadata refreshed with `sp_refreshview` once their query definitions are valid.

Renaming a table or column does not mean JPA/Entity Framework apps, reporting scripts, or stored procedures are suddenly using the new names.

## 8. Oracle Database: ALTER TABLE RENAME syntax

Oracle Database supports renaming tables, columns, and constraints:

```sql
-- Oracle Database:
ALTER TABLE customer_orders
RENAME TO purchase_orders;

ALTER TABLE purchase_orders
RENAME COLUMN order_note TO notes;

ALTER TABLE purchase_orders
RENAME CONSTRAINT pk_customer_orders TO pk_purchase_orders;
```

In addition to `ALTER TABLE ... RENAME TO`, Oracle has `RENAME old_table TO new_table` in supported object contexts. For a specific table, `ALTER TABLE` makes the association with table structure explicit.

Inspect tables and columns in the current schema via data dictionary views:

```sql
-- Oracle Database:
SELECT table_name
FROM user_tables
WHERE table_name = 'PURCHASE_ORDERS';

SELECT column_name, data_type, nullable
FROM user_tab_columns
WHERE table_name = 'PURCHASE_ORDERS'
ORDER BY column_id;

SELECT constraint_name, constraint_type, status
FROM user_constraints
WHERE table_name = 'PURCHASE_ORDERS'
ORDER BY constraint_name;
```

Oracle defaults to folding **unquoted** identifiers to uppercase in the data dictionary; hence `'PURCHASE_ORDERS'` is uppercase in the filter examples. If a table was created with a case-sensitive quoted identifier, query using the exact stored casing.

Another difference from PostgreSQL: Oracle DDL typically **auto-COMMITs** before and after succeeding; you cannot use `ROLLBACK` to undo a sequence of rename DDL statements like a PostgreSQL transaction. Prepare reverse migrations and check dependent objects that might become invalid.

## 9. Syntax comparison across DBMSs

| DBMS | Rename table | Rename column | Rename constraint |
| --- | --- | --- | --- |
| **PostgreSQL** | `ALTER TABLE old RENAME TO new` | `ALTER TABLE t RENAME COLUMN old TO new` | `ALTER TABLE t RENAME CONSTRAINT old TO new` |
| **MySQL 8.0+** | `RENAME TABLE old TO new` or `ALTER TABLE old RENAME TO new` | `ALTER TABLE t RENAME COLUMN old TO new` | No general rename; depends on constraint type |
| **MariaDB** | `RENAME TABLE old TO new` (subject to relevant privileges/conditions) | Depends on version: `RENAME COLUMN` or `CHANGE COLUMN` | Depends on type and version; often requires recreating |
| **SQLite 3.25+** | `ALTER TABLE old RENAME TO new` | `ALTER TABLE t RENAME COLUMN old TO new` | No general `RENAME CONSTRAINT`; usually rebuild table |
| **SQL Server** | `sp_rename` with `OBJECT` | `sp_rename` with `COLUMN` | `sp_rename` with `OBJECT` for supported constraints |
| **Oracle Database** | `ALTER TABLE old RENAME TO new` | `ALTER TABLE t RENAME COLUMN old TO new` | `ALTER TABLE t RENAME CONSTRAINT old TO new` |

This table is a syntax map for common versions and does not replace checking **engine, version, and support conditions**. Note that MySQL and MariaDB are separate products; never infer one's capabilities from the other's version.

Principles that apply across every DBMS:

1. Verify the old object exists and the new name is unused and collision-free in the target namespace.
2. Determine whether the rename is a direct metadata operation or requires rebuilding objects.
3. Understand which internal references the engine updates automatically, and verify via metadata.
4. Locate and update **every SQL reference to the old name** outside the DBMS's internal management.
5. Prepare rollback/recovery procedures aligned with the DBMS's transaction behavior.

## 10. Dependencies to check before renaming

A table or column rarely exists in isolation in a real system. Distinguish **references managed by DBMS metadata** from **external SQL text or configuration**.

| Component | How might it be affected? | Action required |
| --- | --- | --- |
| **FOREIGN KEY** | Inter-table key references must stay intact; auto-rewrite differs by engine | Query foreign keys and verify referential data after rename |
| **PRIMARY KEY / UNIQUE / CHECK** | Rules may remain active while old constraint names linger | Verify constraints, backing index names, and valid data |
| **Index / sequence / trigger** | Names or bodies may still use old naming conventions | Inspect catalogs; rename explicitly only if truly needed |
| **View / materialized view** | Some DBMSs update internal bindings; some definitions/queries may break | Check view output and exposed column names |
| **Stored procedure / function** | Definition text may still contain old names | Search for references and update SQL code |
| **Application / ORM** | Annotations, mappings, native SQL, and migrations may point to old names | Update in sync with application releases |
| **Reports / ETL / dashboards** | Queries, scheduled runs, and data sources may break on deployment | Inventory dependent jobs and test queries |
| **Permissions / audit** | Grants may track the object, while name-based rules or scripts may need updates | Verify grants, audit rules, and system configs |
| **Replicas / integrations** | Sync tools may rely on column structures/names | Check mapping rules and schema ingestion compatibility |

**View example:** PostgreSQL can preserve a view's internal binding to a newly renamed column. However, the **output column name exposed by the view** may remain the old alias/name captured when the view was created. Thus, even when `SELECT * FROM view_name` still runs, the interface the view exposes to applications might not have changed as intended.

### Do not confuse a constraint's name with its rule

For example, `ck_customer_orders_status` is the name of a CHECK constraint, whereas `status IN ('NEW', 'PAID', 'CANCELLED')` is the **validation rule**. Renaming a constraint only edits its administrative label, not the set of allowed values.

To change `status IN (...)` to also permit `RETURNED`, that is **changing the constraint definition**, not a simple rename; inspect existing data and use the DBMS's DDL for altering constraints.

Similarly, renaming `fk_orders_customer` **does not change** which table or column the foreign key references. Do not expect a rename to alter relationship semantics.

## 11. Migration order and deployment choices

For schema changes on a system with active users, follow a structured workflow.

### 11.1. Before renaming

1. **Identify inputs:** database, schema, current table/column/constraint names, and target names.
2. **Check collisions:** ensure no other table/column/constraint uses the new name in the DBMS namespace.
3. **Inventory dependencies:** query database catalogs and search application code, scripts, reports, scheduled jobs, and ORM mappings.
4. **Check version compatibility:** DBMS version, whether direct rename is supported or rebuild is needed, lock behavior, and DDL transactions.
5. **Prepare forward/reverse migrations:** ensure safe recovery if steps fail, protect data, and coordinate deployment plans.

### 11.2. During renaming

In a staging/test environment, run the exact DDL on a similar schema and verify:

- The old name is gone from its prior location and the new name is accessible.
- Row counts and critical data values did not change due to the rename.
- `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` still enforce rules as required.
- Views, procedures, and application queries use matching names.
- Logs and runtimes show acceptable locking/rebuild cost for the target environment.

On continuously running systems, **a rename immediately breaks clients still using the old name** once committed. You may need to deploy application and database changes inside a coordinated maintenance window. If old and new application versions must coexist, design a multi-phase migration using compatibility columns/tables, views, or transition layers rather than assuming an instant rename guarantees zero downtime.

### 11.3. After renaming

- Record executed DDL, DBMS version, and verification results.
- Update migration history, schema docs, ER diagrams, ORMs, and deployment scripts.
- Verify background jobs, integrations, and reports when they actually execute.
- If indexes/constraints retain old names, decide whether renaming them is worthwhile; avoid renaming purely for "cosmetics" if it introduces unnecessary risk.
- On DBMSs with implicit commits, treat a reverse migration as a **new change that must be tested**, not a simple `ROLLBACK`.

## 12. Identifiers, case sensitivity, and dynamic SQL

Table, column, and constraint names are **identifiers**. They differ from **string literals**:

```sql
-- PostgreSQL: column name is an identifier; right-hand string is a data literal.
SELECT notes
FROM public.purchase_orders
WHERE status = 'NEW';
```

In PostgreSQL, double-quoted identifiers like `"OrderStatus"` preserve declared case; unquoted identifiers are folded to lowercase. In Oracle, unquoted identifiers fold to uppercase. MySQL behavior varies with OS and `lower_case_table_names` for table names; SQL Server depends on collation/object settings. Therefore, **never change only the casing of a name** and assume every environment treats it as the same identifier.

Prefer clear, consistent names without spaces, insensitive to casing quirks, and avoiding SQL keywords. When quoting identifiers is necessary, use **the DBMS's quoting syntax**: PostgreSQL/Oracle use `"..."`, MySQL commonly uses backticks, and SQL Server supports `[...]` or double quotes when configured.

### Renaming from application input

A `?` or `$1` placeholder in a prepared statement typically **binds data values only** and cannot substitute table or column names in DDL. You cannot treat:

```sql
-- NOT valid placeholder usage for identifiers in standard SQL:
ALTER TABLE ? RENAME TO ?;
```

as a valid renaming approach.

If a migration tool accepts dynamic object names, validate names against an **explicit allowlist**, verify the target schema/object, and use **identifier quoting** appropriate to your driver/DBMS. Never concatenate raw user input into DDL strings, because SQL parsers treat object identifiers and data literals under completely different rules.

## 13. Common errors and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| "table does not exist" after rename | App still queries old name or wrong schema | Check catalog and update dependent SQL |
| "column does not exist" | `SELECT`/`WHERE`/ORM still references old column name | Update mappings, views, procedures, and queries |
| "duplicate relation/name" | New name is already taken or collides in DBMS namespace | Check target name before running DDL |
| `RENAME COLUMN` syntax rejected | DBMS/version does not support that syntax | Use version-appropriate syntax; in older MySQL consider `CHANGE COLUMN` |
| `RENAME CONSTRAINT` rejected | Engine lacks direct constraint rename | Build a migration recreating the constraint properly |
| Constraint violation after migration | Recreated constraint differs from old expression/rule, or invalid data exists | Compare old/new definitions and inspect data |
| `ALTER TABLE` hangs long | Lock contention, or DBMS is rebuilding table | Check blocking sessions, online DDL options, and maintenance window |
| `ROLLBACK` does not undo rename | DBMS uses implicit commit for DDL | Execute a prepared reverse migration |
| View runs yet returns old column names | View retained output column names/aliases from creation time | Verify and adjust the view's exposed interface |
| Errors with uppercase or special-character names | Quoted identifier and case-folding differences | Inspect exact stored name in catalog and quote per dialect |

Especially when an error occurs, **never blindly re-run a rename migration**: the first statement may already have succeeded and the old object no longer exists. Inspect actual database state before deciding to continue, reverse, or edit the script.

## 14. Practice exercises

### Exercise 1 — Choose the right type of change

Given these requirements, choose the appropriate operation:

1. `orders` must be renamed to `purchase_orders`, keeping all data intact.
2. Column `created_time` must be renamed to `created_at`.
3. Constraint `ck_orders_status` is renamed to `ck_purchase_orders_status`, without changing the CHECK expression.
4. Change `status = 'NEW'` to `status = 'PAID'` for a single order.
5. Add `'RETURNED'` to the set of statuses permitted by CHECK.

**Hint:** the first three are object renames; case 4 is a data `UPDATE`; case 5 changes the **rule content** of a constraint and requires the DBMS's constraint-alteration DDL.

### Exercise 2 — Write PostgreSQL DDL

Table `public.sales_orders` has column `memo` and constraint `ck_sales_orders_amount`. Write commands to:

- Rename the table to `invoices`.
- Rename `memo` to `notes`.
- Rename the constraint to `ck_invoices_amount`.

**Suggested answer:**

```sql
ALTER TABLE public.sales_orders RENAME TO invoices;

ALTER TABLE public.invoices RENAME COLUMN memo TO notes;

ALTER TABLE public.invoices
RENAME CONSTRAINT ck_sales_orders_amount TO ck_invoices_amount;
```

Assumes source objects exist and target names are unused. Because the goal is solely renaming, the CHECK expression does not need rewriting.

### Exercise 3 — Understand cross-DBMS limits

A PostgreSQL migration contains:

```sql
ALTER TABLE purchases
RENAME CONSTRAINT ck_purchases_total TO ck_orders_total;
```

You are asked to apply it verbatim on SQLite and MySQL. Why is this not portable SQL? Propose an appropriate strategy for each engine.

**Hint:** SQLite has no general `RENAME CONSTRAINT` and may require rebuilding the table; MySQL typically requires dropping and recreating the constraint according to its type. Each change must preserve business rules and referential integrity.

### Exercise 4 — Verify a completed migration

After renaming `customer_orders` to `purchase_orders` and `order_note` to `notes`, write or describe how to verify:

1. The new table exists and the old table name does not.
2. Column `notes` exists with the expected data type.
3. The two sample records still hold their original notes.
4. Primary key and CHECK constraints remain valid.
5. Clients/applications use the new names.

**Hint:** check system catalogs (`information_schema` or DBMS system tables), `SELECT` rows, constraint lists, and application access paths. Do not treat a single successful `SELECT` as sufficient proof for the entire system.

### Exercise 5 — Sequence a deployment plan

A system has a web API, an overnight batch job, and a reporting view. All three currently use `order_note`. You want to rename the column to `notes`. Propose a task order to avoid overnight batch failures.

**Hint:** inventory dependencies first; update/deploy programs in coordination; test the migration on a staging replica; update and verify the view and batch job; confirm applications switched to the new name; keep an appropriate rollback plan. If simultaneous cutover is impossible, design a compatibility phase instead of an abrupt rename.

## 15. Self-assessment

After this practice lesson, you should be able to explain:

- When to **RENAME** directly versus when the DBMS requires **recreating constraints or tables**.
- Your DBMS's syntax for renaming tables, columns, and constraints.
- Why renaming a table or column does not automatically rename indexes, constraints, or every reference in application code.
- Why **DDL transactions**, locking, and rollback differ across PostgreSQL, MySQL/MariaDB, SQL Server, SQLite, and Oracle.
- How to verify names, column types, constraints, and data after a migration.
- Why a rename change requires **a plan to update dependent components** and real verification.

Renaming tables, columns, and constraints is a normal part of SQL schema evolution. The statements themselves can be very short, yet safe execution requires knowing **which object is changing, what depends on that name, and what the DBMS guarantees during DDL**.
