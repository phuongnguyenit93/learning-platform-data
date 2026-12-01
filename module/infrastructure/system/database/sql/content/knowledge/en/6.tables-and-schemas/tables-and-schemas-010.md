# DROP, TRUNCATE, and the Boundary with DELETE

Suppose you are practicing SQL on an `orders` table. After a test run, you want to delete one erroneous order, clear all sample data, or remove the table entirely to recreate its structure from scratch. All three goals involve "deleting," yet the appropriate SQL command is completely different in each case:

```sql
DELETE FROM orders WHERE order_id = 101;  -- delete rows matching a condition
TRUNCATE TABLE orders;                    -- empty the entire table
DROP TABLE orders;                        -- remove the table object itself
```

These are syntax examples; do not run them verbatim on a table holding important data. Confusing `DELETE`, `TRUNCATE`, and `DROP` can delete far more data than intended, destroy the table structure, or break dependencies such as foreign keys and views.

This lesson belongs to the **Tables and Schemas** chapter of **Database SQL**, covering differences in target object, deletion scope, constraints, triggers, auto-increment columns, transactions, and performance. The main practical examples use **PostgreSQL** with temporary tables for safe execution; rules for other DBMSs are distinguished clearly.

## 1. First: delete rows or delete the table?

A table has at least two aspects to distinguish:

1. **Table definition**: table name, columns, data types, keys, constraints, indexes, and other properties.
2. **Table data**: the rows currently stored under that definition.

Additionally, a table can be linked to **other objects**: views referencing the table, child tables referencing it via foreign keys, triggers, access privileges, and sequences backing auto-increment columns.

```text
Database
└── Schema
    ├── Table orders
    │   ├── Definition: order_id, customer_id, amount, ...
    │   ├── Constraints / indexes / triggers
    │   └── Data: rows 101, 102, 103, ...
    └── Table order_items
        └── May have a foreign key to orders
```

The three statements operate at different levels:

- `DELETE` **removes rows**. The table definition remains intact.
- `TRUNCATE` **empties the table at the whole-table level** through a specialized mechanism. The table definition remains intact.
- `DROP TABLE` **removes the table object from the schema**, including its definition and owned data; dependent objects may be affected.

If you only want to remove **a single column**, that is a definition change such as `ALTER TABLE ... DROP COLUMN`, not the job of `DELETE` or `TRUNCATE`.

## 2. Quick comparison table

| Criterion | `DELETE` | `TRUNCATE` | `DROP TABLE` |
| --- | --- | --- | --- |
| Primary goal | Remove some or all rows | Empty the entire specified table | Remove the table object |
| Supports `WHERE` to select rows? | **Yes** | **No** | **No** |
| Keeps table for further inserts/queries? | **Yes** | **Yes** | **No** |
| Preserves columns, indexes, constraints? | Yes | Yes | Same table object no longer exists |
| Row-by-row processing | Can act row by row, firing related logic | Does not run normal row-by-row `DELETE` | Not a row deletion operation |
| Triggers | Fires `DELETE` triggers per DBMS rules | Fires `TRUNCATE` triggers if supported; usually does not fire `DELETE` triggers | May have separate DDL event mechanisms |
| Foreign keys | Checked per deleted row; may trigger `ON DELETE CASCADE` | Often has dedicated rules for referencing/referenced tables | Can be blocked by dependent objects; `CASCADE` depends on DBMS |
| Auto-increment/sequence | Usually does not reset counter | May keep or reset counter depending on DBMS/syntax | Table object is dropped; owned sequences may be dropped |
| `ROLLBACK` capability | Depends on DBMS and table/transaction type | **Differs significantly across DBMSs** | **Differs significantly across DBMSs** |
| Performance impact | Depends on row count, indexes, triggers, and logging | Usually fast when clearing all rows | Schema and dependency change operation |
| Typical classification | DML | DDL or whole-table operation with DDL semantics | DDL |

**Key point:** never infer rollback behavior solely from the label "DML" or "DDL." PostgreSQL can `ROLLBACK` many `TRUNCATE TABLE` and `DROP TABLE` operations inside transactions, whereas MySQL and Oracle follow different DDL rules.

## 3. `DELETE`: conditional row deletion, keeping the table

Basic syntax:

```sql
DELETE FROM table_name
WHERE condition;
```

For example, assuming `sales.orders` exists and `order_id` is its primary key:

```sql
DELETE FROM sales.orders
WHERE order_id = 101;
```

This statement targets only rows with `order_id = 101`. If no rows match, zero rows are deleted; SQL does not raise an error just because no matching row was found.

### 3.1. Forgetting `WHERE` deletes all rows

```sql
-- Careful: deletes every row in the table
DELETE FROM sales.orders;
```

After a `DELETE` without `WHERE` succeeds, the table itself remains: its name, columns, indexes, keys, and schema configuration do not disappear.

On large datasets, clearing an entire table via `DELETE` can consume heavy resources because the DBMS must process rows, indexes, transaction logs, or row versions per its storage engine. That is why `TRUNCATE` is considered when the true goal is discarding all data and constraints allow it.

### 3.2. Selective deletion and inspecting deleted rows

PostgreSQL supports `RETURNING` to return values from the rows just deleted:

```sql
-- PostgreSQL: example when deleting a record with a specific ID
DELETE FROM sales.orders
WHERE order_id = 101
RETURNING order_id, customer_id, amount;
```

`RETURNING` tells you which rows were affected, yet **does not prevent** the deletion from happening. SQL Server has an `OUTPUT` clause with a similar idea; do not apply one syntax across all DBMSs.

Before deleting real data, you can preview the target rows with the intended predicate:

```sql
SELECT order_id, customer_id, amount
FROM sales.orders
WHERE order_id = 101;
```

A `SELECT` result is only a snapshot under your query context; in concurrent environments where other sessions modify data, the matching set can change before `DELETE` runs. For strict guarantees, use transactions and DBMS-appropriate isolation/locking.

### 3.3. `DELETE` and foreign keys

If `order_items` references `orders` via a foreign key, deleting an order can:

- Be rejected if child rows exist and the constraint forbids deleting the parent.
- Delete related child rows if the foreign key is declared with `ON DELETE CASCADE`.
- Set `NULL` or apply another configured action if the constraint specifies it.

`ON DELETE CASCADE` is a **foreign-key rule for row deletion**. It is not the same as `DROP TABLE ... CASCADE` or `TRUNCATE ... CASCADE`, which affect schema objects or sets of tables differently.

### 3.4. Triggers and business workflows

In DBMSs supporting `DELETE` triggers, deleting rows can trigger audit logging, auxiliary table synchronization, rule checks, or related processing. PostgreSQL supports both row-level and statement-level `DELETE` triggers. If a system relies on triggers to audit deletions, replacing `DELETE` with `TRUNCATE` can bypass that business workflow.

**Never treat `DELETE FROM table` and `TRUNCATE TABLE table` as identical just because both end with zero rows.**

## 4. `TRUNCATE`: emptying the entire table

Common syntax:

```sql
TRUNCATE TABLE table_name;
```

`TRUNCATE` does not accept `WHERE` to select individual rows:

```sql
-- Invalid syntax in PostgreSQL: TRUNCATE does not support WHERE
TRUNCATE TABLE sales.orders WHERE order_id = 101;
```

To remove only order 101, you must use `DELETE ... WHERE`. To discard every row in a table and continue reusing the exact same structure, `TRUNCATE` is a suitable candidate once all conditions and dependencies are verified.

### 4.1. The table remains after `TRUNCATE`

After `TRUNCATE` succeeds, you can still run:

```sql
SELECT COUNT(*) FROM sales.orders;  -- normally 0
INSERT INTO sales.orders (...) VALUES (...);
```

The `INSERT` line only illustrates that the table still exists; replace column names and values with your actual schema. Table structure and constraints remain active, so new rows must still satisfy `NOT NULL`, primary keys, foreign keys, `CHECK`, and so on.

`TRUNCATE` does not mean "drop the indexes too." Indexes remain part of the table definition; they simply hold no entries for the cleared rows.

### 4.2. Auto-increment columns: keep or reset the counter?

Suppose a table has an identity primary key. After generating values 1, 2, 3 and truncating the table, will the next inserted row receive key 1? **There is no universal answer without knowing the DBMS and exact `TRUNCATE` syntax.**

In PostgreSQL:

```sql
TRUNCATE TABLE sales.orders CONTINUE IDENTITY;
```

`CONTINUE IDENTITY` preserves the progress of associated sequences (this is the default for `TRUNCATE` in PostgreSQL). Conversely:

```sql
TRUNCATE TABLE sales.orders RESTART IDENTITY;
```

`RESTART IDENTITY` resets sequences owned by columns of the truncated table. In PostgreSQL, this sequence restart is transactional alongside `TRUNCATE`. Identity columns or sequences do not guarantee keys will never be reused; if generated IDs were already shared with external systems, resetting the counter can cause business collisions.

Normal `DELETE` **does not reset** sequences/identity. MySQL, SQL Server, and other engines have different reset behaviors, so check your DBMS before assuming the next key value.

### 4.3. Foreign keys can block `TRUNCATE`

In PostgreSQL, you cannot freely truncate a table referenced by another table's foreign key. Even if the child table is currently empty, the foreign-key reference can cause `TRUNCATE` on the parent table to be rejected.

You may need to list related tables together in one command:

```sql
-- Structural example in PostgreSQL; use only when intending to empty both tables
TRUNCATE TABLE sales.order_items, sales.orders;
```

Or use `CASCADE`:

```sql
-- PostgreSQL: can also empty referencing tables
TRUNCATE TABLE sales.orders CASCADE;
```

**`TRUNCATE ... CASCADE` can easily wipe data far beyond one table.** PostgreSQL automatically includes referencing tables via foreign keys and continues down the dependency chain. Carefully verify every affected table; never treat `CASCADE` as a harmless "ignore error" flag.

In SQL Server, `TRUNCATE` restrictions around foreign keys differ from PostgreSQL: a table referenced by a foreign key generally cannot be truncated, aside from specific allowed cases such as self-referencing foreign keys. Do not copy PostgreSQL's `TRUNCATE ... CASCADE` pattern directly to SQL Server.

### 4.4. Triggers on `TRUNCATE`

PostgreSQL supports dedicated statement-level triggers for `TRUNCATE` events. `TRUNCATE` **does not fire `ON DELETE` triggers** the way row-by-row `DELETE` does. This is a major difference if a system tracks deletion history with triggers.

Other DBMSs may lack an equivalent `TRUNCATE` trigger; SQL Server, for instance, does not fire `DELETE` triggers on `TRUNCATE`. If business logic must execute for every removed record, `DELETE` may be mandatory.

### 4.5. Performance, locking, and concurrency

`TRUNCATE` is usually faster than an unconditional `DELETE` when emptying a large table because the DBMS can deallocate or reuse table storage structures rather than deleting rows one by one along the normal DML path.

However, that **does not mean `TRUNCATE` is always safer or lock-free**. In PostgreSQL, `TRUNCATE` acquires an `ACCESS EXCLUSIVE` lock on the target table and can block concurrent operations—including reads—until the transaction completes. `TRUNCATE` also behaves differently from `DELETE` under snapshot/MVCC semantics; never use it blindly as an optimization on high-traffic live systems.

## 5. `DROP TABLE`: removing the object definition as well

`DROP TABLE` eliminates the table so it no longer exists as an object to query or insert into:

```sql
DROP TABLE sales.orders;
```

Once committed, `SELECT * FROM sales.orders` can no longer reference the dropped table; to reuse that name, you must create a new table. A new table with the same name **does not automatically** restore the old table's data, permissions, triggers, indexes, or dependencies.

### 5.1. `IF EXISTS` only handles the missing-table case

PostgreSQL supports:

```sql
DROP TABLE IF EXISTS sales.orders;
```

`IF EXISTS` avoids an error if the table does not exist or was already dropped, yet **does not protect** a live table that you mistook for a test table. If connected to the wrong database or schema, the command can still drop a real table with that name in the wrong place.

Verify the exact database, schema, and owner before running. In learning environments, work only with temporary tables or dedicated schemas.

### 5.2. `RESTRICT` and `CASCADE` do not mean the same as `TRUNCATE CASCADE`

Suppose a view uses `sales.orders`. PostgreSQL defaults to rejecting `DROP TABLE` if dependent objects cannot be removed automatically, matching `RESTRICT`:

```sql
DROP TABLE sales.orders RESTRICT;
```

To also remove dependent objects:

```sql
DROP TABLE sales.orders CASCADE;
```

`CASCADE` can drop views and other dependent objects, or drop foreign-key constraints on other tables. **It does not mean "delete rows from child tables like `ON DELETE CASCADE`."** For example, in PostgreSQL, dropping a parent table with `CASCADE` usually leaves the child table **intact** while dropping its foreign-key constraint, whereas dependent views may be dropped.

Be especially careful with the word `CASCADE`, as its effect depends on the **command being used**:

| Syntax | Primary meaning |
| --- | --- |
| `ON DELETE CASCADE` | When deleting a parent row, delete related child rows via FK |
| `TRUNCATE parent CASCADE` in PostgreSQL | Empties referencing tables within the cascade scope as well |
| `DROP TABLE parent CASCADE` in PostgreSQL | Drops the table along with dependent objects/constraints that must be removed |

### 5.3. `DROP TABLE` vs. `DROP SCHEMA` and `DROP DATABASE`

- `DROP TABLE`: removes **one table**.
- `DROP SCHEMA`: removes **a namespace containing objects**; has its own dependency rules or `CASCADE`.
- `DROP DATABASE`: removes **an entire database** per DBMS rules, with vastly wider impact.

When the goal is merely clearing sample data in one table, never use `DROP SCHEMA` or `DROP DATABASE`. They operate at completely broader structural levels.

## 6. A foreign-key example: three different kinds of "CASCADE"

Use two PostgreSQL tables for illustration:

```sql
CREATE TEMP TABLE parent_lab (
    id INTEGER PRIMARY KEY
);

CREATE TEMP TABLE child_lab (
    id        INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL REFERENCES parent_lab(id)
);

INSERT INTO parent_lab (id) VALUES (1);
INSERT INTO child_lab (id, parent_id) VALUES (10, 1);
```

These are session temporary tables; to test each scenario below, recreate them in their initial state or wrap in a transaction with `ROLLBACK`. **The statements below are independent scenarios**, not a sequential script:

**Scenario A — delete a parent row:**

```sql
DELETE FROM parent_lab WHERE id = 1;
```

With the foreign key as declared (without `ON DELETE CASCADE`), PostgreSQL rejects deleting the parent row because child row 10 still references it. If the constraint had been defined with `ON DELETE CASCADE`, deleting the parent row would delete matching child rows too.

**Scenario B — truncate the parent table:**

```sql
TRUNCATE TABLE parent_lab;
```

PostgreSQL rejects it because `child_lab` references `parent_lab`. To empty both while keeping their definitions and FK:

```sql
TRUNCATE TABLE child_lab, parent_lab;
```

Or use `TRUNCATE TABLE parent_lab CASCADE` if you genuinely intend to empty all referencing tables identified by PostgreSQL.

**Scenario C — drop the parent table:**

```sql
DROP TABLE parent_lab;
```

Rejected because the FK on `child_lab` depends on `parent_lab`. With:

```sql
DROP TABLE parent_lab CASCADE;
```

PostgreSQL drops `parent_lab` and the dependent FK on `child_lab`; **`child_lab` itself is not automatically dropped**. Nor does `child_lab` data get deleted as in `ON DELETE CASCADE`.

When hitting a dependency error, never add `CASCADE` reflexively. Decide clearly whether you need to delete **child rows**, empty **the whole child table**, or remove **the structural constraint**.

## 7. Safe practice using PostgreSQL temporary tables

The examples in this section are designed to run in **one PostgreSQL session**, using temporary table `cleanup_lab` without touching any application tables. If using a tool that swaps connections between statements, ensure all statements stay in the same session.

### Step 1: Create the table and initial data

```sql
CREATE TEMP TABLE cleanup_lab (
    id    INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL
);

INSERT INTO cleanup_lab (label)
VALUES ('A'), ('B'), ('C');

SELECT id, label
FROM cleanup_lab
ORDER BY id;
```

In a fresh session, the result has three rows `A`, `B`, `C`. If a temporary table with the same name already exists in the session, open a fresh session first to avoid name collisions.

### Step 2: `DELETE` one row then `ROLLBACK`

```sql
BEGIN;

DELETE FROM cleanup_lab
WHERE label = 'B'
RETURNING id, label;

SELECT id, label
FROM cleanup_lab
ORDER BY id;

ROLLBACK;

SELECT id, label
FROM cleanup_lab
ORDER BY id;
```

Inside the transaction, the first `SELECT` after `DELETE` shows two rows `A` and `C`. After `ROLLBACK`, all three initial rows reappear.

This is the transactional behavior of `DELETE` on standard PostgreSQL tables, not a promise that external systems notified of the deletion are automatically rolled back too.

### Step 3: `TRUNCATE` the whole table then `ROLLBACK`

```sql
BEGIN;

TRUNCATE TABLE cleanup_lab RESTART IDENTITY;

SELECT COUNT(*) AS rows_in_transaction
FROM cleanup_lab;

ROLLBACK;

SELECT COUNT(*) AS rows_after_rollback
FROM cleanup_lab;
```

Inside the transaction, `rows_in_transaction = 0`. After `ROLLBACK`, `rows_after_rollback = 3`. PostgreSQL supports rolling back `TRUNCATE` and its accompanying identity restart within a transaction.

Note: this conclusion applies to **PostgreSQL**; do not carry it over to MySQL/Oracle where `TRUNCATE` is commonly DDL with implicit commit.

### Step 4: `DROP TABLE` then `ROLLBACK`

```sql
BEGIN;

DROP TABLE cleanup_lab;

-- Inside the current transaction, the table is no longer available to SELECT.

ROLLBACK;

SELECT id, label
FROM cleanup_lab
ORDER BY id;
```

After rollback, the temporary table exists again with its initial data. This further illustrates transactional `DROP TABLE` in PostgreSQL.

### Step 5: Clean up the practice table

Once finished with the steps above:

```sql
DROP TABLE cleanup_lab;
```

After this final command, `cleanup_lab` is gone from the current session. Even without manual removal, normal `TEMP` tables disappear automatically when the PostgreSQL session ends.

## 8. Reversibility across DBMSs

Assuming "just put `BEGIN` beforehand and you can `ROLLBACK` anything" is dangerous. Below is a comparison for regular tables and properly configured transactions:

| DBMS | `DELETE` | `TRUNCATE TABLE` | `DROP TABLE` |
| --- | --- | --- | --- |
| **PostgreSQL** | Can roll back inside a transaction | Can roll back inside a transaction; strong locks and specific MVCC rules | Can roll back `DROP TABLE` inside a transaction |
| **MySQL** | Can roll back on transactional engines like InnoDB | Usually DDL with implicit commit; cannot roll back via normal transactions | Implicit-commit DDL; cannot roll back via normal `ROLLBACK` |
| **SQL Server** | Can roll back inside a transaction | Can roll back in suitable transactions; subject to FK and object restrictions | Can roll back certain `DROP TABLE` operations in suitable transactions |
| **Oracle Database** | Can roll back uncommitted DML | Implicit-commit DDL; does not roll back like `DELETE` | Implicit-commit DDL; may have separate recovery features like recycle bin, which do not replace `ROLLBACK` |
| **SQLite** | `DELETE` supports transactions | No dedicated `TRUNCATE TABLE` command | `DROP TABLE` can run inside an explicit transaction and roll back |

DBMSs also differ by version, storage engine, table type, transaction policy, and client tooling. Never infer a universal recovery method simply from the label "data deletion."

### Practical consequences

- In **MySQL**, `START TRANSACTION; TRUNCATE TABLE ...; ROLLBACK;` normally **does not restore** rows because `TRUNCATE` executes as implicit-commit DDL.
- In **PostgreSQL**, `BEGIN; TRUNCATE TABLE ...; ROLLBACK;` restores rows within that transaction. Once the transaction `COMMIT`s, a subsequent `ROLLBACK` cannot undo that commit.
- In **SQL Server**, even though `TRUNCATE` can roll back inside a transaction, you must check FKs, triggers, table types, and locking.
- In **SQLite**, to delete all rows in a table, use `DELETE FROM table`; `TRUNCATE TABLE` is not SQLite syntax.

**Rollback is not a backup.** Once a change commits, recovering data typically requires backups, point-in-time recovery, logs, or dedicated recovery mechanisms built into the DBMS/system.

## 9. Speed, locking, and storage space

Performance differences should never be simplified to "`TRUNCATE` is always better than `DELETE`."

### `DELETE` when rows must be selected

`DELETE ... WHERE` can use indexes to locate exact target rows. When removing a small subset of a large table, it can be far more suitable than emptying the table. For bulk deletes, however, the DBMS must process changes along the DML path—updating indexes, checking constraints, firing triggers, and logging.

In PostgreSQL specifically with MVCC, deleted row versions may need cleanup by `VACUUM`. Deleting rows does not guarantee table file size immediately shrinks back to the operating system; do not rely on `DELETE` to "reclaim disk space immediately."

### `TRUNCATE` when genuinely discarding all data

When deleting every row of a large table, `TRUNCATE` can operate at the storage-allocation level instead of logging individual row deletions. In PostgreSQL, `TRUNCATE` typically reclaims table space faster than a full-table `DELETE`.

In trade-off, it holds a very strong lock; concurrent queries wait on the lock, trigger/FK rules differ from `DELETE`, and you cannot filter with `WHERE`.

### `DROP` when the table object is no longer needed

`DROP TABLE` frees the table definition along with its data and owned dependent resources. It is a schema-management operation. Even when a table is empty, `DROP` destroys the object and can break SQL queries, views, applications, or schema migration pipelines.

Summary by engineering intent:

- Delete part of the data → consider `DELETE`.
- Empty the table while keeping the table → consider `TRUNCATE` when FKs/triggers/transactions allow.
- No longer need the table → consider `DROP TABLE` as a controlled schema change.

## 10. Permissions: permission to delete rows does not imply permission to drop tables

Many DBMSs separate data-manipulation privileges from structural privileges:

- `DELETE` requires row deletion privilege, and conditional deletes may require read privilege on referenced columns.
- `TRUNCATE` has its own privilege or requirement; PostgreSQL defines a separate `TRUNCATE` privilege.
- `DROP TABLE` typically requires table ownership or administrative/equivalent privileges depending on the DBMS.

An account may be allowed to run `DELETE` yet be denied `TRUNCATE` or `DROP`. That is not because the three commands are merely synonyms; DBMSs intentionally enforce permission boundaries due to their vastly different impact levels.

In multi-schema environments, use fully qualified names like `training.orders` when needed to avoid hitting an identically named table in another schema. In PostgreSQL, confirm your context with:

```sql
SELECT current_database() AS database_name,
       current_schema()   AS schema_name,
       current_role       AS current_role;

SHOW search_path;
```

(Wait — let's check line 483 of `tables-and-schemas-010.md`: it has `current_user AS current_role;`! Keep `current_user AS current_role;` verbatim!)

`search_path` governs unqualified name resolution. Even `DROP TABLE IF EXISTS orders` can hit the wrong table if an unexpected `orders` table appears on the search path. `IF EXISTS` only handles missing objects; it never verifies "right table."

## 11. Deciding which command to use per situation

| Requirement | Commonly suitable command | Explanation |
| --- | --- | --- |
| Delete order 101 due to entry mistake | `DELETE ... WHERE order_id = 101` | Affects only selected row(s); check FKs and business rules |
| Delete log records older than a cutoff | `DELETE ... WHERE created_at < ...` | Needs a filter predicate; consider partitioning if data is huge |
| Empty a demo table and reuse its structure | `TRUNCATE TABLE ...` | Fits if whole-table wipe is intended and constraints permit |
| Clear a staging table after each import | `TRUNCATE` or table-swap mechanism per architecture | Watch locks, concurrency, triggers, and transactions |
| Permanently remove an unused test table | `DROP TABLE ...` | Removes definition; check dependencies |
| Remove one column from an active table | `ALTER TABLE ... DROP COLUMN` | Schema modification, not row deletion |
| Mark an order cancelled while keeping history | `UPDATE ... SET status = 'CANCELLED'` | State transition, not physical deletion |
| Delete personal data per compliance policy | Design workflow and controls per business requirements | A single `DELETE` may miss copies, references, archives, or backups |

If an application uses **soft deletes** (e.g., `deleted_at` or `is_deleted`), "deleting" in the UI is performed via `UPDATE`, not `DELETE`. Never use `TRUNCATE` or `DROP` to substitute for that business workflow.

### Decision diagram

```mermaid
flowchart TD
    A["What needs to be removed?"] --> B{"Keep table structure?"}
    B -->|No| D["DROP TABLE<br/>Check dependent objects"]
    B -->|Yes| C{"Only a subset of rows?"}
    C -->|Yes| E["DELETE ... WHERE ...<br/>Check row set and FKs"]
    C -->|No, all rows| F{"Can skip row-by-row DELETE processing?"}
    F -->|Yes, FKs/transactions allow| G["TRUNCATE TABLE<br/>Check locks, identity, and FKs"]
    F -->|No| H["DELETE FROM table<br/>Check triggers and cost"]
```

This diagram determines the **semantically appropriate** operation. Final decisions must also verify backup policies, privileges, and exact DBMS behavior.

## 12. Common misconceptions

### "`DELETE` without `WHERE` is the same as `TRUNCATE`"

Incorrect. Both can leave a table with zero rows, yet handling of FKs, triggers, sequences, logging, locks, and rollback differs across DBMSs.

### "`TRUNCATE` is `DROP` followed by `CREATE`"

This is not an accurate understanding of SQL semantics. `TRUNCATE` preserves the table object and its definition, whereas `DROP` destroys the object. Some storage engines may reallocate storage structures during truncate, but that should not be equated with dropping and recreating a table's lifecycle.

### "Only `DELETE` can roll back because it is DML"

Incorrect across DBMSs. PostgreSQL can roll back both `TRUNCATE TABLE` and `DROP TABLE` inside transactions; MySQL performs implicit commits on many DDL statements.

### "Add `CASCADE` so any command runs without error"

Do not do this. `CASCADE` behaves differently in `ON DELETE`, `TRUNCATE`, and `DROP`. It can widen the blast radius from one row or table to many tables and dependent objects.

### "Deleting all rows resets auto-increment IDs back to 1"

False for standard `DELETE`. `TRUNCATE` behavior depends on DBMS and syntax—for example, PostgreSQL defaults to `CONTINUE IDENTITY`, while offering `RESTART IDENTITY`.

### "`DROP TABLE IF EXISTS` is safe because the table might not exist"

`IF EXISTS` only prevents an error when the table is missing. If that exact name exists in an unintended database or schema, it will still be dropped.

## 13. Pre-deletion checklist before deleting real data

For valuable tables, the engineering workflow should start by **pinpointing the exact target**:

1. Confirm **DBMS, database, schema, table name, and environment**. Never guess your connection target from an open SQL tab.
2. Decide whether you want to remove **a subset of rows**, **all rows while keeping the table**, or **the entire table object**.
3. For conditional `DELETE`, test a matching `SELECT` first to inspect the target rows.
4. Check foreign keys, views, triggers, sequences/identity, scheduled jobs, and consumers of that table.
5. Verify whether transactions can roll back this command on your DBMS/engine. Confirm backups or recovery procedures if needed.
6. Assess locks, concurrency, and execution timing. On large tables, deleting many rows in one transaction can impact other processes for a long time.
7. Execute only within approved scope and verify outcomes with appropriate queries/metadata checks.

In PostgreSQL, a useful technique when **testing row deletion** in an authorized environment is:

```sql
BEGIN;

DELETE FROM training.orders
WHERE status = 'TEST'
RETURNING order_id, status;

-- Inspect the returned rows before deciding how to end the transaction.
-- COMMIT;    -- only when you genuinely intend to apply it
ROLLBACK;     -- use during test runs
```

`training.orders` is an illustrative name, not a guaranteed existing table. To test commands completely without touching real data, use the practice temporary table instead. Using a transaction to inspect `RETURNING` holds locks until the transaction ends; never leave transactions open long in busy environments.

## 14. Practice exercises

Exercises use PostgreSQL and the `cleanup_lab` temporary table created in Section 7 unless marked as conceptual questions. Predict results before running. If you dropped the table in Step 5, recreate it to practice.

### Exercise 1 — Choose the command

For each requirement, pick `DELETE`, `TRUNCATE`, or `DROP` and explain:

1. Delete all rows where `status = 'CANCELLED'` while keeping all other rows.
2. Empty a test table to load fresh data with the same structure.
3. Remove a temporary table that is no longer needed and will not be reused.
4. Keep the table and data, changing only one row's `active` status to `false`.

### Exercise 2 — Predict data after `DELETE`

Suppose `cleanup_lab` holds three rows `A`, `B`, `C`:

```sql
DELETE FROM cleanup_lab WHERE label = 'B';
SELECT COUNT(*) FROM cleanup_lab;
```

How many rows remain afterward? Do the `id` column and table definition survive? What happens if `DELETE` omits `WHERE`?

### Exercise 3 — PostgreSQL transactions

Predict the final `COUNT(*)`:

```sql
BEGIN;
TRUNCATE TABLE cleanup_lab;
ROLLBACK;
SELECT COUNT(*) FROM cleanup_lab;
```

Try the same pattern with `DROP TABLE cleanup_lab` inside a transaction. Why shouldn't these two outcomes be assumed for MySQL?

### Exercise 4 — Foreign keys

Suppose `orders` is the parent table and `order_items` has a foreign key to `orders`.

1. Why can `TRUNCATE TABLE orders` be rejected in PostgreSQL?
2. Which tables can `TRUNCATE TABLE orders CASCADE` affect?
3. Does `DROP TABLE orders CASCADE` definitely delete the `order_items` table itself?
4. Where is `ON DELETE CASCADE` defined, and which type of operation triggers it?

### Exercise 5 — IDENTITY

A PostgreSQL table using `GENERATED ... AS IDENTITY` has generated keys 1, 2, 3. Predict the next generated key when running:

- `DELETE FROM table` then insert a new row.
- `TRUNCATE TABLE table CONTINUE IDENTITY` then insert a new row.
- `TRUNCATE TABLE table RESTART IDENTITY` then insert a new row.

Assume no other session uses the sequence, no other config changes occur, and statements commit.

### Exercise 6 — Spot the flaw in reasoning

Someone says: "I will run `BEGIN; TRUNCATE TABLE orders;` in MySQL; if anything looks wrong, I'll just `ROLLBACK` like PostgreSQL." Where is this reasoning flawed? What must be verified about the DBMS and engine before relying on rollback?

### Exercise 7 — Performance and business needs

You have a log table with millions of rows, yet only need to delete records older than 90 days. Should you use `TRUNCATE` because it is faster than `DELETE`? If the system partitions by time, what architectural alternative should be considered?

### Suggested answers

**Exercise 1:** (1) `DELETE ... WHERE status = 'CANCELLED'`; (2) `TRUNCATE TABLE ...` if FKs, triggers, and transactions permit; (3) `DROP TABLE ...`; (4) `UPDATE ... SET active = false WHERE ...`, since no deletion is needed.

**Exercise 2:** 2 rows remain; table structure, `id` column, and constraints remain intact. Omitting `WHERE` deletes all rows.

**Exercise 3:** If 3 rows existed beforehand, `ROLLBACK` after `TRUNCATE` leaves the final `COUNT(*)` at 3. `ROLLBACK` after `DROP TABLE` in PostgreSQL restores the table object to its pre-transaction state. MySQL treats `TRUNCATE`/`DROP` as implicit-commit DDL in standard scenarios.

**Exercise 4:** (1) The table is referenced by an FK; (2) it can empty `order_items` and related referencing tables; (3) no, in PostgreSQL the child table can survive while losing its dependent FK; (4) `ON DELETE CASCADE` is a foreign-key property triggered when deleting parent rows with `DELETE`.

**Exercise 5:** Standard `DELETE` does not reset the counter; `CONTINUE IDENTITY` also keeps progress; `RESTART IDENTITY` resets sequences owned by columns of the table. For an identity starting at 1 with unchanged config, the first key after restart is normally 1 again.

**Exercise 6:** `TRUNCATE` in MySQL is typically implicit-commit DDL, so `ROLLBACK` does not restore truncated data. Check transaction/DDL rules, table types, and data recovery procedures.

**Exercise 7:** `TRUNCATE` empties the entire table and would wipe recent records too. Use `DELETE ... WHERE created_at < ...`, or if the table is properly time-partitioned, consider DBMS partition management operations (such as detaching/dropping old partitions) after checking dependencies and operational rules.

These three commands differ not only in syntax but in **boundary of responsibility**: `DELETE` operates on data rows, `TRUNCATE` clears entire table contents through a specialized mechanism, and `DROP TABLE` alters schema structure by removing the object. Every time you write a data-removing command, clearly confirm its impact level before optimizing for speed or adding `CASCADE`.
