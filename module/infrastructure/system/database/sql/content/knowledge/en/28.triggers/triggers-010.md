# Creating, Disabling, Dropping, and Testing Triggers by SQL DBMS

A **trigger** is a block of logic automatically fired by the database management system when a matching event occurs on a supported table, view, or object. Triggers can log changes, synchronize auxiliary data, enforce business rules that are difficult to express with simple constraints, or substitute how operations on a view behave.

The challenge does not lie only in the `CREATE TRIGGER` statement. A deployed trigger may:

- Run **once per row** or **once per statement**, depending on the DBMS and its definition.
- Fire at **BEFORE**, **AFTER**, or **INSTEAD OF**, if supported by the DBMS.
- Read old/new values using `OLD`, `NEW`, `:OLD`/`:NEW`, or the virtual tables `inserted`/`deleted`.
- Be **disabled** with DDL in one system while having **no native ENABLE/DISABLE command** in another.
- Write data within the same transaction as the firing statement, so it can be rolled back together with it.
- Be bypassed in certain paths such as `TRUNCATE`, replication, or internal operations, depending on the DBMS.
- Raise errors, block DML, slow down batches, or create recursive firing loops.

This lesson belongs to the **Database SQL** module, chapter **Trigger**, directly covering **“Creating, Disabling, Dropping, and Testing Triggers by DBMS”**. We will use an example tracking **product unit price changes** to walk through the complete trigger lifecycle across **PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite**.

> Primary goal: know how to **create correctly**, **observe**, **test**, **pause and restore in a controlled manner**, and then **drop the right object** without inadvertently bypassing data integrity rules.

Each SQL snippet clearly indicates its DBMS. Run them only on a **learning database** or testing environment; do not copy one DBMS's syntax verbatim to another.

## 1. What Is a Trigger and When Should You Use One?

A sales system stores:

```text
products
  product_id | sku   | unit_price | stock_qty
           1 | A-001 |     100.00 |        10
           2 | A-002 |     200.00 |        20
           3 | A-003 |     300.00 |        30

price_audit
  audit_id | product_id | old_price | new_price | changed_at
```

Requirement: when a product's `unit_price` **actually changes**, automatically insert a record into `price_audit`.

If you rely solely on the application to write the audit:

```text
Application:
    UPDATE products
    INSERT price_audit
```

then another access path (a maintenance script, a second application, an ETL pipeline) might modify prices and forget to write the audit.

A trigger attached to the table ensures the logic executes on **the DML write paths where triggers are actually fired** according to DBMS rules.

Diagram:

```text
UPDATE products SET unit_price = ...
                │
                ▼
       DBMS checks trigger
                │
          AFTER UPDATE
                │
       compare OLD and NEW
                │
        if price changed
                ▼
       INSERT price_audit
                │
                ▼
     transaction continues / ends
```

However, triggers **should not replace all constraints**. Simple rules such as non-negative prices, unique product codes, and foreign keys should prefer:

- `CHECK` for `unit_price >= 0`.
- `UNIQUE` for product SKU.
- `FOREIGN KEY` for relationships between tables.
- `NOT NULL` for mandatory data.

Triggers are better suited for **change-related side actions** or complex rules that standard constraints cannot express directly.

## 2. Six Questions to Answer Before CREATE TRIGGER

| Question | Example decision |
|---|---|
| Firing event? | `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE` if available |
| Firing timing? | `BEFORE`, `AFTER`, `INSTEAD OF` |
| Firing granularity? | Per **row** or per **statement** |
| Firing condition? | Only when the value actually changes, or on any `UPDATE`? |
| Old/new data? | `OLD`/`NEW` or `deleted`/`inserted` |
| Transaction scope? | Should audit changes roll back together with the original DML? |

### 2.1. BEFORE, AFTER, and INSTEAD OF

- **BEFORE:** before the row/table operation takes place; commonly used to normalize `NEW` or reject operations on DBMSs that support it.
- **AFTER:** after the corresponding DML operation within the statement/transaction context; commonly used to write audits or update auxiliary data.
- **INSTEAD OF:** replaces the original operation, especially useful with certain views; you must perform the necessary changes yourself.

Not every DBMS supports all three timings on the same kind of object. For example, **MySQL** primarily has `BEFORE`/`AFTER` row triggers on tables; **SQL Server** has statement-level `AFTER`/`INSTEAD OF` DML triggers; **SQLite** has `INSTEAD OF` on views.

### 2.2. FOR EACH ROW vs. FOR EACH STATEMENT

Suppose the SQL statement:

```sql
UPDATE products
SET unit_price = unit_price * 1.1
WHERE category_id = 5;
```

modifies 100 rows:

- **Row-level trigger:** typically runs 100 times, each time handling the value pair of a single row.
- **Statement-level trigger:** typically runs once for the statement, even when the statement affects multiple rows, and must handle the entire data set.

PostgreSQL supports both levels. MySQL, standard Oracle row triggers, and SQLite support `FOR EACH ROW` (Oracle also supports statement triggers); SQL Server DML triggers fire **per statement** and provide virtual tables containing a **multi-row set**.

**Never write a SQL Server trigger as if `inserted` always has one row.**

### 2.3. Old and New Values

Example updating a price from 100 to 120:

| Operation type | Referencable data |
|---|---|
| INSERT | New row (`NEW`/`inserted`) |
| UPDATE | Before and after rows (`OLD`, `NEW` or `deleted`, `inserted`) |
| DELETE | Old row (`OLD`/`deleted`) |

This is the general model; the exact syntax and when modifying `NEW` is permitted are **DBMS-specific**.

### 2.4. “Updating a Column” Does Not Mean “The Value Changed”

If an application runs:

```sql
UPDATE products
SET unit_price = unit_price
WHERE product_id = 1;
```

a trigger defined for the `UPDATE` event may still fire, even though the before and after prices are **equal**.

When the requirement is to record **actual change history**, you must add a condition comparing the two values, handling `NULL` if the column is nullable.

### 2.5. Triggers Are Not Background Jobs

DML triggers usually execute **synchronously within the SQL statement's context** and transaction; writing audits can increase the duration of an UPDATE statement. Do not use triggers to call slow network services or long-running tasks when offloading to an outbox/queue is safer.

### 2.6. Disabled Triggers vs. Dropped Triggers

- **Disabled:** the definition still exists, but does not fire within the disabled scope.
- **Dropped:** the trigger definition is removed from the schema; to work again it must be recreated or re-applied via migration.
- **Errored/invalid:** a trigger may still be marked enabled yet fail to execute because its definition or dependencies are invalid.

These three states are distinct, especially when troubleshooting post-deployment incidents.

## 3. High-Level Syntax Matrix Across Five DBMSs

| DBMS | Create | Disable / Re-enable | Drop |
|---|---|---|---|
| **PostgreSQL** | `CREATE FUNCTION ... RETURNS trigger` then `CREATE TRIGGER` | `ALTER TABLE table DISABLE TRIGGER name` / `ENABLE TRIGGER name` | `DROP TRIGGER name ON table` |
| **MySQL 8.x / InnoDB** | `CREATE TRIGGER ... BEFORE/AFTER ... FOR EACH ROW` | **No native `DISABLE TRIGGER` command** for this kind of DML trigger; custom design/migration needed | `DROP TRIGGER [IF EXISTS] name` |
| **SQL Server** | `CREATE OR ALTER TRIGGER ... ON table AFTER/INSTEAD OF ...` | `DISABLE TRIGGER name ON table` / `ENABLE TRIGGER name ON table` | `DROP TRIGGER [IF EXISTS] name` |
| **Oracle Database** | `CREATE OR REPLACE TRIGGER ... BEFORE/AFTER ...` | `ALTER TRIGGER name DISABLE` / `ENABLE` | `DROP TRIGGER name` |
| **SQLite** | `CREATE TRIGGER ... BEGIN ... END` | **No native ENABLE/DISABLE**; typically requires drop/recreate or application-designed conditions | `DROP TRIGGER [IF EXISTS] name` |

This is an **orientation table**, not cross-DBMS runnable syntax. Details regarding privileges, versions, and trigger types must be verified against your actual environment.

---

## 4. PostgreSQL — Preparing Tables to Learn the Trigger Lifecycle

The PostgreSQL examples below use two tables prefixed with `lesson358_` to avoid colliding with application tables.

### 4.1. Products Table

```sql
CREATE TABLE lesson358_products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    stock_qty INTEGER NOT NULL
        CHECK (stock_qty >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lesson358_products (
    product_id, sku, unit_price, stock_qty
)
VALUES
    (1, 'A-001', 100.00, 10),
    (2, 'A-002', 200.00, 20),
    (3, 'A-003', 300.00, 30);
```

Data rules:

- `sku` values are unique.
- Price and stock quantity are non-negative.
- Price is required because `unit_price` is `NOT NULL`.

Constraints already enforce these rules **independently of the audit trigger**.

### 4.2. Price Audit Table

```sql
CREATE TABLE lesson358_price_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id INTEGER NOT NULL,
    old_price NUMERIC(12, 2) NOT NULL,
    new_price NUMERIC(12, 2) NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT NOT NULL
);
```

Here we intentionally **omit an FK** to `products` to illustrate an audit pattern that preserves history after the source product is deleted; in real applications, audit retention/deletion policies, sensitive data handling, and regulatory requirements must be aligned.

### 4.3. Verify Initial Data

```sql
SELECT product_id, sku, unit_price, stock_qty
FROM lesson358_products
ORDER BY product_id;

SELECT COUNT(*) AS audit_rows
FROM lesson358_price_audit;
```

Immediately after initial setup, the products table has three rows and the audit table has **0 rows**.

If you ran an earlier lesson or executed scripts multiple times, the audit count may differ; when comparing results, start from a clean test database or inspect **before/after changes within the transaction itself**.

## 5. PostgreSQL — Writing the Trigger Function

In PostgreSQL, the standard pattern is to create a **function returning `trigger`** and attach that function to a table via `CREATE TRIGGER`.

```sql
CREATE OR REPLACE FUNCTION lesson358_log_price_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson358_price_audit (
        product_id,
        old_price,
        new_price,
        changed_at,
        changed_by
    )
    VALUES (
        NEW.product_id,
        OLD.unit_price,
        NEW.unit_price,
        CURRENT_TIMESTAMP,
        CURRENT_USER
    );

    -- The return value of an AFTER ROW trigger is ignored
    -- for the original operation, but RETURN NEW remains a clear convention.
    RETURN NEW;
END;
$$;
```

Explanation:

- `RETURNS trigger`: designates the function as a trigger body.
- `NEW`: the row after the update.
- `OLD`: the row before the update.
- `CURRENT_TIMESTAMP`: timestamp under PostgreSQL transaction-timestamp semantics.
- `CURRENT_USER`: the database identity used under execution semantics; **not necessarily the application end-user**.
- `RETURN NEW`: a suitable value must be returned from the function; for an **AFTER row trigger**, the return value does not alter the original row.

### 5.1. BEFORE ROW Triggers Have Different RETURN Semantics

In PostgreSQL:

- A `BEFORE INSERT/UPDATE` row trigger can modify fields on `NEW` and then `RETURN NEW`.
- `RETURN NULL` from a **BEFORE ROW trigger** skips the operation for that specific row according to PostgreSQL rules.
- `BEFORE DELETE` typically returns `RETURN OLD` when allowing the deletion.
- In an `AFTER ROW` trigger, the return value does not re-control the already executed DML operation.
- For statement triggers, the return value likewise has no row-modifying meaning.

Therefore, **do not assume `RETURN NEW` has the same meaning across every trigger type**.

### 5.2. A Trigger Function Can Handle Multiple Event Types

PL/pgSQL provides variables such as `TG_OP`, `TG_TABLE_NAME`, `TG_WHEN`, and `TG_LEVEL` so a function can branch by event or firing level.

Conceptual example:

```sql
IF TG_OP = 'INSERT' THEN
    -- Handle insert.
ELSIF TG_OP = 'UPDATE' THEN
    -- Handle update.
ELSIF TG_OP = 'DELETE' THEN
    -- Handle delete.
END IF;
```

In this lesson, we **attach the function only to UPDATE**, avoiding overly generic logic before it is needed.

## 6. PostgreSQL — CREATE TRIGGER Firing Only When Price Actually Changes

```sql
CREATE TRIGGER lesson358_products_price_audit_trg
AFTER UPDATE OF unit_price
ON lesson358_products
FOR EACH ROW
WHEN (
    OLD.unit_price IS DISTINCT FROM NEW.unit_price
)
EXECUTE FUNCTION lesson358_log_price_change();
```

Meaning of each clause:

| Component | Meaning |
|---|---|
| `CREATE TRIGGER ...` | Creates the trigger object with the chosen name |
| `AFTER UPDATE OF unit_price` | UPDATE event where **the `unit_price` column is targeted in `SET`** |
| `ON lesson358_products` | Table to which the trigger is attached |
| `FOR EACH ROW` | Each matching updated row can fire the trigger |
| `WHEN (...)` | Runs the trigger body only when old and new prices actually differ |
| `EXECUTE FUNCTION` | Invokes the trigger function created earlier |

### 6.1. Why Use IS DISTINCT FROM?

In SQL, the `<>` operator evaluates to `UNKNOWN` when either side is `NULL`. PostgreSQL's `IS DISTINCT FROM` treats `NULL` comparisons according to whether two values differ:

| OLD | NEW | `OLD IS DISTINCT FROM NEW` |
|---|---|---|
| 100 | 120 | TRUE |
| 100 | 100 | FALSE |
| NULL | 100 | TRUE |
| NULL | NULL | FALSE |

In our sample table, `unit_price` is `NOT NULL` so `NULL` does not occur, yet this syntax still expresses the goal **“value actually changed”** accurately.

### 6.2. UPDATE OF Depends on Columns Listed in the Statement

`AFTER UPDATE OF unit_price` does not mean the engine automatically checks whether old and new prices differ. It checks whether the column is targeted by the UPDATE statement per PostgreSQL rules.

Thus both parts play distinct roles:

- `UPDATE OF unit_price` narrows the event scope.
- `WHEN (OLD.unit_price IS DISTINCT FROM NEW.unit_price)` filters out updates that leave the price unchanged.

In particular, `UPDATE OF` has nuances when **another BEFORE trigger indirectly modifies the price** even though the price column was not listed in `SET`; do not assume an `UPDATE OF` trigger automatically catches every indirect change.

### 6.3. Trigger Naming and Firing Order

When multiple triggers of the same kind exist on the same table, PostgreSQL applies its ordering rules (typically alphabetical by trigger name for the same event type). Avoid writing logic that relies on implicit ordering when explicit rules and decoupled design are possible.

Names should describe the table, timing/subject, and purpose, for example:

```text
lesson358_products_price_audit_trg
```

Consistent naming simplifies migrations and state inspection.

## 7. PostgreSQL — Testing That the Trigger Fires

### 7.1. Test A: Update Price and Inspect Audit in the Same Transaction

```sql
BEGIN;

UPDATE lesson358_products
SET unit_price = 120.00,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1;

SELECT
    product_id,
    old_price,
    new_price,
    changed_by
FROM lesson358_price_audit
WHERE product_id = 1
ORDER BY audit_id DESC;

ROLLBACK;
```

If product 1's initial price was `100.00` and there were no prior audits, inside the transaction you will see one new row:

| product_id | old_price | new_price |
|---:|---:|---:|
| 1 | 100.00 | 120.00 |

After `ROLLBACK`, **both the product UPDATE and the uncommitted audit INSERT are undone**.

### 7.2. Test B: After Rollback, Data Remains Unchanged

```sql
SELECT product_id, unit_price
FROM lesson358_products
WHERE product_id = 1;

SELECT COUNT(*) AS audit_rows
FROM lesson358_price_audit
WHERE product_id = 1;
```

On a clean test dataset, the price remains `100.00` and product 1 has `0` audit rows.

**Do not rely on consecutive `audit_id` values to prove rollback:** PostgreSQL sequences/identities may allocate values even when a transaction rolls back, leaving ID gaps.

### 7.3. Test C: Commit Persists the Audit

```sql
BEGIN;

UPDATE lesson358_products
SET unit_price = 120.00
WHERE product_id = 1;

COMMIT;

SELECT product_id, unit_price
FROM lesson358_products
WHERE product_id = 1;

SELECT product_id, old_price, new_price
FROM lesson358_price_audit
WHERE product_id = 1
ORDER BY audit_id;
```

If the price before running was 100 and the audit table was empty, after committing:

- Product 1 has price `120.00`.
- One audit row records `100.00 → 120.00`.

To re-run another test starting from price 100, perform a controlled reset **only in a practice database**. An UPDATE resetting the price **also fires the trigger** if it is enabled, so do not unintentionally wipe or overlook audit history while observing.

### 7.4. Test D: Set Price to Its Current Value

```sql
BEGIN;

UPDATE lesson358_products
SET unit_price = unit_price
WHERE product_id = 1;

SELECT COUNT(*) AS audit_rows_now
FROM lesson358_price_audit
WHERE product_id = 1;

ROLLBACK;
```

Because the `WHEN` condition evaluates to FALSE when the price does not change, **no new audit row is produced** by this UPDATE.

If the table already contained prior audit rows before the test, the total count **will not be 0**; compare the before/after delta or filter to the specific event instead of concluding from total `COUNT` alone.

### 7.5. Test E: UPDATE Another Column

```sql
BEGIN;

UPDATE lesson358_products
SET stock_qty = stock_qty + 1
WHERE product_id = 1;

-- The AFTER UPDATE OF unit_price trigger does not fire
-- merely because stock_qty changed.
ROLLBACK;
```

This query targets only `stock_qty` and therefore does not fire the price trigger as declared above.

### 7.6. Test F: A Single UPDATE Changing Multiple Rows

```sql
BEGIN;

UPDATE lesson358_products
SET unit_price = unit_price + 10
WHERE product_id IN (1, 2);

SELECT product_id, old_price, new_price
FROM lesson358_price_audit
WHERE product_id IN (1, 2)
ORDER BY audit_id DESC;

ROLLBACK;
```

If both rows actually change price, **the row trigger runs for both rows**, creating two new audit records within the transaction.

**Multi-row testing is essential conceptually**, because many buggy triggers only work when tested with `WHERE product_id = 1`.

## 8. PostgreSQL — Inspecting Existing Triggers and Status

### 8.1. Query pg_trigger

```sql
SELECT
    t.tgname,
    t.tgenabled,
    t.tgisinternal,
    pg_get_triggerdef(t.oid, TRUE) AS definition
FROM pg_trigger AS t
WHERE t.tgrelid = 'lesson358_products'::regclass
ORDER BY t.tgname;
```

Key columns:

- `tgname`: trigger name.
- `tgenabled`: firing/enabled status.
- `tgisinternal`: distinguishes system-generated triggers from user-defined triggers.
- `pg_get_triggerdef`: SQL reconstructing the trigger definition.

### 8.2. Understanding tgenabled

In PostgreSQL, `tgenabled` values are typically:

| Value | Meaning |
|---|---|
| `O` | Enabled in standard origin/local mode |
| `D` | Disabled |
| `R` | Enabled in replica mode |
| `A` | Enabled always |

Advanced modes relate to `session_replication_role`, replication, and change-application streams. Do not switch triggers to `REPLICA`/`ALWAYS` without understanding their impact on replication, applications, and constraint triggers.

### 8.3. Viewing User Triggers Only

```sql
SELECT
    t.tgname,
    t.tgenabled,
    pg_get_triggerdef(t.oid, TRUE) AS definition
FROM pg_trigger AS t
WHERE t.tgrelid = 'lesson358_products'::regclass
  AND NOT t.tgisinternal
ORDER BY t.tgname;
```

This filter helps prevent confusing system-created constraint triggers with application audit triggers.

## 9. PostgreSQL — Disabling and Re-enabling Triggers

### 9.1. Disable a Single Specific Trigger

```sql
ALTER TABLE lesson358_products
DISABLE TRIGGER lesson358_products_price_audit_trg;
```

After this, matching price UPDATEs **do not invoke this audit trigger**.

### 9.2. Re-enable

```sql
ALTER TABLE lesson358_products
ENABLE TRIGGER lesson358_products_price_audit_trg;
```

Once enabled, subsequent qualifying UPDATEs are audited again. **Updates that occurred while disabled are not automatically backfilled**.

### 9.3. Testing Trigger Disable Without Leaving Dirty State

PostgreSQL supports transactional DDL for standard `ALTER TABLE ... DISABLE TRIGGER` operations. Thus, in a test database, you can run within a single transaction:

```sql
BEGIN;

ALTER TABLE lesson358_products
DISABLE TRIGGER lesson358_products_price_audit_trg;

UPDATE lesson358_products
SET unit_price = unit_price + 50
WHERE product_id = 1;

SELECT
    t.tgname,
    t.tgenabled
FROM pg_trigger AS t
WHERE t.tgrelid = 'lesson358_products'::regclass
  AND t.tgname = 'lesson358_products_price_audit_trg';

-- Audit rows do not increase because the trigger is disabled
-- in the current transaction.

ROLLBACK;
```

After rollback:

- The price UPDATE is undone.
- The `DISABLE TRIGGER` status change is also undone.
- The trigger returns to its pre-transaction state, assuming no other changes occurred.

**Do not generalize this pattern to Oracle or MySQL**, where related DDL statements have different implicit commit semantics.

### 9.4. DISABLE TRIGGER USER and ALL

PostgreSQL provides:

```sql
ALTER TABLE lesson358_products
DISABLE TRIGGER USER;
```

to disable user-defined triggers on the table, and:

```sql
ALTER TABLE lesson358_products
ENABLE TRIGGER USER;
```

to re-enable user-defined triggers.

You may also encounter:

```sql
ALTER TABLE lesson358_products
DISABLE TRIGGER ALL;
```

However, `ALL` affects **triggers implementing constraints**, including foreign key mechanisms, and certain operations require elevated privileges. Disabling constraint triggers can leave data in an invalid state.

**Disable only the specific trigger needed for maintenance; do not use DISABLE TRIGGER ALL as a “bulk-load speedup” trick without controlling data integrity.**

### 9.5. Disabling Is a Schema Change, Not a Per-Query Toggle

`ALTER TABLE ... DISABLE TRIGGER` modifies table metadata and acquires DDL locks. Once committed, the disabled state affects **other sessions**, not merely the operator's statements.

Therefore, maintenance procedures should:

1. Identify the exact table and trigger.
2. Notify/coordinate with other writers.
3. Pause or control write traffic.
4. Plan how missed data will be backfilled.
5. Re-enable and verify status before finishing.

Never treat a disable command as a temporary session-local `SET LOCAL`.

## 10. PostgreSQL — Dropping Triggers and Functions

### 10.1. DROP TRIGGER Only Removes the Table Attachment

```sql
DROP TRIGGER IF EXISTS
    lesson358_products_price_audit_trg
ON lesson358_products;
```

This statement removes the trigger from the table. The function `lesson358_log_price_change()` **still exists**, unless dropped separately or affected by another dependency operation.

### 10.2. Drop the Function Only When No Longer Needed

```sql
DROP FUNCTION IF EXISTS lesson358_log_price_change();
```

If the function is still referenced by another trigger or object, PostgreSQL rejects the drop according to dependency rules.

**Do not hastily add `CASCADE`** to bypass a dependency error, as it may drop other dependent objects you did not intend to lose.

### 10.3. Recreating the Trigger

After dropping the trigger while keeping the function:

```sql
CREATE TRIGGER lesson358_products_price_audit_trg
AFTER UPDATE OF unit_price
ON lesson358_products
FOR EACH ROW
WHEN (OLD.unit_price IS DISTINCT FROM NEW.unit_price)
EXECUTE FUNCTION lesson358_log_price_change();
```

Note that DROP/CREATE snippets are standalone lifecycle steps; **do not run them unconditionally while keeping the trigger active for the earlier test sections**.

### 10.4. Changing Logic Does Not Always Require Dropping the Trigger

If you are only updating code inside the function, you can use:

```sql
CREATE OR REPLACE FUNCTION lesson358_log_price_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson358_price_audit (
        product_id, old_price, new_price,
        changed_at, changed_by
    )
    VALUES (
        NEW.product_id, OLD.unit_price, NEW.unit_price,
        CURRENT_TIMESTAMP, CURRENT_USER
    );

    RETURN NEW;
END;
$$;
```

The existing trigger definition bound to that function continues using the updated function. When changing signatures/types or dependencies, handle them according to the applicable rules.

### 10.5. Never Run Uncontrolled DROP and CREATE on a Continuously Written Table

If you DROP the trigger, commit, and only CREATE it again minutes later, writers may modify prices during that “gap” without generating audit rows.

In PostgreSQL, multiple DDL steps and needed operations can be placed inside an appropriate migration transaction to minimize intermediate-state risk; locks, permissions, and runtime impact on active workloads must still be accounted for.

---

## 11. MySQL — CREATE TRIGGER with BEFORE/AFTER FOR EACH ROW

MySQL uses a different trigger syntax from PostgreSQL: **the trigger body is declared inline**, with no need for a separate function returning `trigger`.

Example for MySQL 8.x using InnoDB tables:

```sql
CREATE TABLE lesson358_mysql_products (
    product_id INT PRIMARY KEY,
    unit_price DECIMAL(12, 2) NOT NULL
) ENGINE = InnoDB;

CREATE TABLE lesson358_mysql_price_audit (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    old_price DECIMAL(12, 2) NOT NULL,
    new_price DECIMAL(12, 2) NOT NULL,
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE = InnoDB;

INSERT INTO lesson358_mysql_products (
    product_id, unit_price
)
VALUES (1, 100.00), (2, 200.00);
```

### 11.1. Creating an AFTER UPDATE Trigger

In MySQL CLI/Workbench, `DELIMITER` can be used so the client does not terminate the definition upon seeing semicolons inside the trigger body:

```sql
DELIMITER //

CREATE TRIGGER lesson358_mysql_price_audit_trg
AFTER UPDATE ON lesson358_mysql_products
FOR EACH ROW
BEGIN
    IF NOT (OLD.unit_price <=> NEW.unit_price) THEN
        INSERT INTO lesson358_mysql_price_audit (
            product_id,
            old_price,
            new_price
        )
        VALUES (
            NEW.product_id,
            OLD.unit_price,
            NEW.unit_price
        );
    END IF;
END //

DELIMITER ;
```

Explanation:

- MySQL DML triggers of this form execute **FOR EACH ROW**.
- `OLD.column` and `NEW.column` reference the before/after row.
- `<=>` is MySQL's **NULL-safe equality comparison operator**.
- `NOT (OLD.unit_price <=> NEW.unit_price)` is TRUE only when the two prices differ.
- `DELIMITER` is a client-side directive, **not a server DML or transaction statement**.

In this lesson the price column is `NOT NULL`, so `OLD.unit_price <> NEW.unit_price` would also work. Using `<=>` demonstrates how to handle missing values in nullable columns.

### 11.2. Testing the MySQL Trigger in a Transaction

```sql
START TRANSACTION;

UPDATE lesson358_mysql_products
SET unit_price = 120.00
WHERE product_id = 1;

SELECT product_id, old_price, new_price
FROM lesson358_mysql_price_audit;

ROLLBACK;
```

With InnoDB tables, the audit insert performed by the trigger is transactional and rolls back together with the originating transaction's UPDATE.

**Do not generalize this conclusion to all storage engines.** Verify that the tables in use support transactions, especially when migrating from legacy systems.

### 11.3. Testing Multi-Row Updates

```sql
START TRANSACTION;

UPDATE lesson358_mysql_products
SET unit_price = unit_price + 10
WHERE product_id IN (1, 2);

SELECT product_id, old_price, new_price
FROM lesson358_mysql_price_audit
ORDER BY audit_id;

ROLLBACK;
```

When both rows change price, MySQL invokes the row trigger for each row and generates two new audit records.

### 11.4. Inspecting Triggers in MySQL

```sql
SHOW TRIGGERS LIKE 'lesson358_mysql_products';
```

or:

```sql
SHOW CREATE TRIGGER lesson358_mysql_price_audit_trg;
```

or query metadata:

```sql
SELECT
    TRIGGER_NAME,
    EVENT_MANIPULATION,
    ACTION_TIMING,
    EVENT_OBJECT_TABLE,
    ACTION_STATEMENT
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = DATABASE()
  AND EVENT_OBJECT_TABLE = 'lesson358_mysql_products';
```

Visible output may depend on user privileges and client formatting.

## 12. MySQL — No Direct DISABLE TRIGGER Command

Unlike PostgreSQL, SQL Server, and Oracle, MySQL **does not provide universal native DML trigger syntax** such as:

```sql
-- NOT valid MySQL syntax:
-- ALTER TRIGGER lesson358_mysql_price_audit_trg DISABLE;
-- DISABLE TRIGGER lesson358_mysql_price_audit_trg;
```

To halt trigger logic, options must be explicitly designed:

1. **DROP TRIGGER**, then recreate it after maintenance.
2. Use a **predefined condition** inside the trigger to bypass specific approved business scenarios.
3. Perform migrations under a maintenance mode or controlled write path, with an audit/backfill plan.

### 12.1. Dropping a Trigger in MySQL

```sql
DROP TRIGGER IF EXISTS lesson358_mysql_price_audit_trg;
```

After dropping, subsequent UPDATE statements no longer invoke this trigger. To restore it, the full **CREATE TRIGGER** statement must be executed again.

### 12.2. Warning About Gaps During DROP/CREATE

In MySQL, many DDL operations cause an **implicit commit** and do not behave like an ordinary DML transaction that can roll back cleanly in full. Do not assume that:

```sql
START TRANSACTION;
DROP TRIGGER ...;
-- bulk UPDATE...
CREATE TRIGGER ...;
ROLLBACK;
```

will restore the entire schema and data to its prior state.

While the audit trigger is dropped, changes made during that window **are not audited automatically**. Concurrent writers must be blocked or reconciled from an auditable data source.

### 12.3. “Bypass Trigger” Flags Must Be Strictly Controlled

Some systems build triggers that check configuration tables or session variables to skip auditing. This approach carries risks:

- Developers or privileged accounts might bypass auditing.
- Connection pools reusing connections can retain session variables that were not reset.
- Replication streams or other batch jobs may have different session contexts.
- Business invariants could be disabled unintentionally.

**Do not treat an audit-bypass flag as a safe default**, especially for payments, inventory, and compliance requirements.

### 12.4. MySQL Triggers Cannot Explicitly COMMIT or ROLLBACK

MySQL restricts transaction control inside stored functions and triggers. A trigger body may not use transaction control statements to open or close independent transactions.

If logs must survive even when the originating DML rolls back, that is a different architectural requirement; do not try to solve it by forcing `COMMIT` inside a trigger.

---

## 13. SQL Server — Statement-Level Triggers Using inserted/deleted

SQL Server differs significantly: table DML triggers typically run **once per statement**, not once per row.

When an UPDATE modifies 100 rows, the trigger receives **two datasets**:

- `deleted`: old row images.
- `inserted`: new row images.

You must write **set-based** logic to process the entire set.

### 13.1. Creating Practice T-SQL Tables

```sql
CREATE TABLE dbo.lesson358_products (
    product_id INT PRIMARY KEY,
    unit_price DECIMAL(12, 2) NOT NULL
);

CREATE TABLE dbo.lesson358_price_audit (
    audit_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    product_id INT NOT NULL,
    old_price DECIMAL(12, 2) NOT NULL,
    new_price DECIMAL(12, 2) NOT NULL,
    changed_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

INSERT INTO dbo.lesson358_products (
    product_id, unit_price
)
VALUES (1, 100.00), (2, 200.00), (3, 300.00);
GO
```

`GO` is a batch separator used by tools like SSMS/sqlcmd, **not a SQL Server statement sent to the engine like INSERT or COMMIT**.

### 13.2. CREATE OR ALTER TRIGGER

```sql
CREATE OR ALTER TRIGGER dbo.lesson358_price_audit_trg
ON dbo.lesson358_products
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.lesson358_price_audit (
        product_id,
        old_price,
        new_price
    )
    SELECT
        i.product_id,
        d.unit_price,
        i.unit_price
    FROM inserted AS i
    INNER JOIN deleted AS d
        ON d.product_id = i.product_id
    WHERE i.unit_price <> d.unit_price;
END;
GO
```

Because sample prices are `NOT NULL`, `<>` suffices to detect differing prices. If columns are nullable, use a comparison expression that handles NULLs properly.

### 13.3. Why Must inserted and deleted Be Joined?

`inserted` contains the new rows and `deleted` contains the old rows. Joining on the stable key `product_id` lets you compare each pair.

A common buggy trigger:

```sql
-- DO NOT use for multi-row handling:
-- SELECT @id = product_id FROM inserted;
-- INSERT audit only for @id;
```

That pattern may process only one of many updated rows, resulting in **lost audits**.

### 13.4. Testing SQL Server with a Transaction

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson358_products
SET unit_price = unit_price + 10
WHERE product_id IN (1, 2);

SELECT
    product_id, old_price, new_price
FROM dbo.lesson358_price_audit
ORDER BY audit_id;

ROLLBACK TRANSACTION;
```

Within the transaction, you will see **two new audit rows**. Upon rollback, both the UPDATE and the audit inserts performed by the trigger are undone under standard transaction semantics.

### 13.5. UPDATE(column) Does Not Mean the Price Changed

Inside a SQL Server trigger you may use:

```sql
IF UPDATE(unit_price)
BEGIN
    -- Column appeared in the update operation.
END
```

However, `UPDATE(unit_price)` can be TRUE **even when the price remains identical to before**, and it has nuances with INSERT depending on trigger definition. It does not replace checking differences between `inserted` and `deleted`.

In the example above, comparing `i.unit_price <> d.unit_price` is what determines actual audit recording.

## 14. SQL Server — DISABLE, ENABLE, DROP, and Status Inspection

### 14.1. Disable a Trigger on a Table

```sql
DISABLE TRIGGER dbo.lesson358_price_audit_trg
ON dbo.lesson358_products;
```

### 14.2. Re-enable

```sql
ENABLE TRIGGER dbo.lesson358_price_audit_trg
ON dbo.lesson358_products;
```

### 14.3. Drop Trigger

```sql
DROP TRIGGER IF EXISTS dbo.lesson358_price_audit_trg;
```

### 14.4. Inspect Status

```sql
SELECT
    t.name,
    t.is_disabled,
    t.parent_id,
    OBJECT_DEFINITION(t.object_id) AS definition
FROM sys.triggers AS t
WHERE t.parent_id = OBJECT_ID(N'dbo.lesson358_products');
```

- `is_disabled = 0`: trigger is enabled.
- `is_disabled = 1`: trigger is disabled.

After `DROP TRIGGER`, the metadata row for that trigger disappears.

### 14.5. DISABLE TRIGGER ALL Also Carries Risks

SQL Server allows disabling multiple triggers on an object at once. Doing so can suppress other automatic audits or checks besides the one you intended to disable.

Instead of broad commands like `DISABLE TRIGGER ALL ON ...`, specify the exact trigger name and reason for disabling, and prepare a re-enable and monitoring plan.

### 14.6. AFTER vs. INSTEAD OF Triggers

- `AFTER UPDATE`: executes after the UPDATE operation within the statement's transaction semantics.
- `INSTEAD OF UPDATE`: replaces the original UPDATE operation and requires explicit code to carry out the desired update effect.

Do not change an `AFTER UPDATE` audit trigger to `INSTEAD OF` while keeping only the audit INSERT code: doing so may cause **the products table never to be updated** if the trigger omits the replacement update.

### 14.7. TRUNCATE Does Not Fire DELETE Triggers

In SQL Server, `TRUNCATE TABLE` does not fire DML `DELETE` triggers like a normal `DELETE FROM` statement does.

Therefore, an audit DELETE trigger is not proof that every way of removing data leaves a history row. Operational procedures must restrict bypass paths appropriately.

---

## 15. Oracle Database — CREATE OR REPLACE TRIGGER

Oracle commonly uses PL/SQL for trigger bodies. In row triggers, old/new values are referenced via `:OLD` and `:NEW`.

### 15.1. Prepare Data

```sql
CREATE TABLE lesson358_ora_products (
    product_id NUMBER PRIMARY KEY,
    unit_price NUMBER(12, 2) NOT NULL
);

CREATE TABLE lesson358_ora_price_audit (
    audit_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id NUMBER NOT NULL,
    old_price NUMBER(12, 2) NOT NULL,
    new_price NUMBER(12, 2) NOT NULL,
    changed_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL
);

INSERT INTO lesson358_ora_products (
    product_id, unit_price
)
VALUES (1, 100.00);

INSERT INTO lesson358_ora_products (
    product_id, unit_price
)
VALUES (2, 200.00);

COMMIT;
```

### 15.2. Create an AFTER UPDATE OF Trigger

```sql
CREATE OR REPLACE TRIGGER lesson358_ora_price_audit_trg
AFTER UPDATE OF unit_price
ON lesson358_ora_products
FOR EACH ROW
BEGIN
    IF :OLD.unit_price <> :NEW.unit_price THEN
        INSERT INTO lesson358_ora_price_audit (
            product_id,
            old_price,
            new_price
        )
        VALUES (
            :NEW.product_id,
            :OLD.unit_price,
            :NEW.unit_price
        );
    END IF;
END;
/
```

The `/` is typically a client submission command in Oracle tools like SQL*Plus/SQLcl; **it is not part of the PL/SQL body** and does not perform a `COMMIT`.

Explanation:

- `:OLD.unit_price`: price before update.
- `:NEW.unit_price`: price after update.
- `FOR EACH ROW`: processes each row individually.
- `IF ... THEN`: avoids creating an audit row when price is unchanged.
- `CREATE OR REPLACE`: replaces an existing trigger definition using Oracle syntax.

### 15.3. Test Rollback in Oracle

```sql
UPDATE lesson358_ora_products
SET unit_price = 120.00
WHERE product_id = 1;

SELECT product_id, old_price, new_price
FROM lesson358_ora_price_audit
WHERE product_id = 1;

ROLLBACK;
```

Assuming no other changes are pending, the audit insert and the UPDATE's price change roll back together with the session transaction.

**Note:** this applies to **standard trigger DML**. If a trigger is implemented with `PRAGMA AUTONOMOUS_TRANSACTION` and commits independently, rollback semantics differ completely.

## 16. Oracle — ALTER TRIGGER DISABLE/ENABLE and DROP

### 16.1. Disable

```sql
ALTER TRIGGER lesson358_ora_price_audit_trg DISABLE;
```

### 16.2. Re-enable

```sql
ALTER TRIGGER lesson358_ora_price_audit_trg ENABLE;
```

### 16.3. Drop

```sql
DROP TRIGGER lesson358_ora_price_audit_trg;
```

### 16.4. Inspect Metadata

```sql
SELECT
    trigger_name,
    status,
    triggering_event,
    trigger_type,
    table_name
FROM user_triggers
WHERE table_name = 'LESSON358_ORA_PRODUCTS'
ORDER BY trigger_name;
```

Oracle normally stores unquoted object names in uppercase in the data dictionary.

`STATUS` indicates enabled/disabled; do not confuse enabled status with whether the trigger **compiled successfully**.

### 16.5. Enabled Yet Invalid Triggers

An Oracle trigger can become invalid due to compilation errors or schema dependency changes. Being enabled does not guarantee DML statements invoking the trigger will succeed.

Compilation errors can be checked via `USER_ERRORS`:

```sql
SELECT
    name,
    type,
    line,
    position,
    text
FROM user_errors
WHERE name = 'LESSON358_ORA_PRICE_AUDIT_TRG'
ORDER BY sequence;
```

After fixing the issue, recompile or replace the definition using the appropriate tool or procedure.

### 16.6. Critical Warning: Oracle DDL Causes Implicit Commit

`CREATE TRIGGER`, `ALTER TRIGGER`, and `DROP TRIGGER` are **DDL**. In Oracle, many DDL statements cause an implicit commit, committing any open transaction preceding them per DBMS rules.

Therefore, **do not** expect this snippet:

```sql
-- Warning: do not assume this undoes all changes.
UPDATE lesson358_ora_products
SET unit_price = 500.00
WHERE product_id = 1;

ALTER TRIGGER lesson358_ora_price_audit_trg DISABLE;

ROLLBACK;
```

to return everything to the state before the UPDATE. `ALTER TRIGGER` may already have committed the prior transaction.

**This behavior differs from PostgreSQL**: in PostgreSQL, standard `ALTER TABLE ... DISABLE TRIGGER` can roll back as transactional DDL in the learning example.

### 16.7. Autonomous Transactions in Oracle Triggers

Oracle supports `PRAGMA AUTONOMOUS_TRANSACTION` in certain PL/SQL contexts, allowing a sub-unit of work to use an independent transaction.

However, for price auditing, an autonomous transaction may record a change that **the caller rolled back**, causing logs to misrepresent the final persisted data. It can also introduce locking and consistency issues when reading data the caller is modifying.

Do not add an autonomous transaction just to “keep audit logs at all costs”; clarify whether the requirement is an **attempt log** or a **committed-change audit**.

---

## 17. SQLite — CREATE TRIGGER and Testing

SQLite builds trigger syntax directly into its SQL engine, though it does not offer stored procedures like PostgreSQL or Oracle.

### 17.1. Practice Tables

```sql
CREATE TABLE lesson358_sqlite_products (
    product_id INTEGER PRIMARY KEY,
    unit_price NUMERIC NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE lesson358_sqlite_price_audit (
    audit_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL,
    old_price NUMERIC NOT NULL,
    new_price NUMERIC NOT NULL,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lesson358_sqlite_products (
    product_id, unit_price
)
VALUES (1, 100), (2, 200);
```

### 17.2. Create an AFTER UPDATE OF Trigger

```sql
CREATE TRIGGER lesson358_sqlite_price_audit_trg
AFTER UPDATE OF unit_price
ON lesson358_sqlite_products
FOR EACH ROW
WHEN OLD.unit_price IS NOT NEW.unit_price
BEGIN
    INSERT INTO lesson358_sqlite_price_audit (
        product_id,
        old_price,
        new_price
    )
    VALUES (
        NEW.product_id,
        OLD.unit_price,
        NEW.unit_price
    );
END;
```

`OLD.unit_price IS NOT NEW.unit_price` uses SQLite's comparison syntax, distinguishing values even when NULL under `IS NOT` semantics. With `NOT NULL` columns in this lesson, normal price differences are detected as well.

### 17.3. Test Transaction and Rollback

```sql
BEGIN;

UPDATE lesson358_sqlite_products
SET unit_price = 120
WHERE product_id = 1;

SELECT product_id, old_price, new_price
FROM lesson358_sqlite_price_audit;

ROLLBACK;
```

In standard transactional SQLite usage, the audit insert made by the trigger rolls back together with the UPDATE.

### 17.4. Test Multi-Row Updates

```sql
BEGIN;

UPDATE lesson358_sqlite_products
SET unit_price = unit_price + 10
WHERE product_id IN (1, 2);

SELECT product_id, old_price, new_price
FROM lesson358_sqlite_price_audit
ORDER BY audit_id;

ROLLBACK;
```

The SQLite trigger in this lesson operates per row. When both prices change, two new audit records appear inside the transaction.

## 18. SQLite — No Native ALTER TRIGGER ENABLE/DISABLE

Core SQLite has no `ALTER TRIGGER ... DISABLE` or `ENABLE TRIGGER ...` statement like Oracle.

### 18.1. Inspect Triggers

```sql
SELECT
    name,
    tbl_name,
    sql
FROM sqlite_schema
WHERE type = 'trigger'
  AND tbl_name = 'lesson358_sqlite_products'
ORDER BY name;
```

### 18.2. DROP TRIGGER

```sql
DROP TRIGGER IF EXISTS lesson358_sqlite_price_audit_trg;
```

Once dropped, restoring it requires running `CREATE TRIGGER` with the complete definition.

### 18.3. Testing DROP and Schema Rollback in SQLite

SQLite supports transactional DDL within an appropriate transaction. In a test database, you can run:

```sql
BEGIN;

DROP TRIGGER IF EXISTS lesson358_sqlite_price_audit_trg;

UPDATE lesson358_sqlite_products
SET unit_price = unit_price + 1
WHERE product_id = 1;

ROLLBACK;
```

Because both the DDL and UPDATE belong to the same valid transaction here, rollback can restore both the trigger definition and the data to the pre-transaction state.

**Do not assume this works similarly in MySQL or Oracle**, where DDL implicit commits can completely alter the outcome.

### 18.4. PRAGMA recursive_triggers Is Not a Global Disable Switch

SQLite has `PRAGMA recursive_triggers`, which relates to **recursive trigger invocation**. It is **not** a general replacement for `DISABLE TRIGGER`.

Changing recursion settings may affect certain trigger chains, but it does not disable all BEFORE/AFTER triggers on a table.

### 18.5. INSTEAD OF Triggers on Views

SQLite supports `INSTEAD OF INSERT/UPDATE/DELETE` on views to implement the corresponding operations.

Do not equate view triggers with AFTER triggers on tables. With `INSTEAD OF`, the trigger body must carry out the appropriate write logic itself.

### 18.6. Warning on UPDATE OF Column Names

SQLite has a historical quirk: in an `UPDATE OF column_name` list, invalid column names may be silently ignored rather than raising an error in some cases.

So when creating a SQLite trigger:

- Verify column names against the actual schema.
- Include a test updating the target column.
- Include a test updating another column.
- Inspect `sqlite_schema.sql` and resulting data after testing.

Do not conclude a trigger watches the right column merely because `CREATE TRIGGER` succeeded.

## 19. Testing the Full Trigger Lifecycle Using a Matrix

A sound audit trigger should be tested via **data states**, not merely by checking that `CREATE TRIGGER` returned success.

| Scenario | Expected outcome if trigger is enabled and correctly defined |
|---|---|
| UPDATE price 100 → 120 | One audit record per changed row |
| UPDATE price 100 → 100 | No new audit produced when comparison condition is present |
| UPDATE only `stock_qty` | No price audit produced if event is strictly UPDATE OF unit_price |
| UPDATE 100 rows changing price | All 100 audit records per row/set semantics |
| UPDATE `WHERE` matches 0 rows | No new price audit |
| Transaction UPDATE then ROLLBACK | Price and transactional audit roll back together |
| Transaction UPDATE then COMMIT | Price and audit persist |
| Trigger disabled | No audit from this trigger while disabled |
| Trigger re-enabled | Subsequent changes generate audits again |
| Trigger dropped | Trigger absent from metadata and no longer executes |
| Trigger recreated | Definition reappears and relevant tests pass again |
| UPDATE fails constraint | No transactional audit left behind for the failed statement |
| Concurrent UPDATE | No lost or duplicate audits outside concurrency/transaction rules |
| DML via another write path | Still handled if it uses a trigger-firing operation without bypass |
| Bulk load/TRUNCATE/cascade | Verify behavior **per DBMS**, never assume |

### 19.1. Measure Deltas Instead of Total Counts

An audit table may already hold rows from earlier tests. A good verification pattern is:

1. Record the count of matching audit records **before** the test.
2. Run the operation.
3. Record the count of matching audit records **after** the test.
4. Compare the **delta** against the number of rows actually changed.

Example:

```sql
-- PostgreSQL, read before.
SELECT COUNT(*) AS before_count
FROM lesson358_price_audit
WHERE product_id = 1;

-- Run UPDATE inside the test transaction.

-- Read after, then compare the delta rather than asserting COUNT=1.
SELECT COUNT(*) AS after_count
FROM lesson358_price_audit
WHERE product_id = 1;
```

### 19.2. Do Not Measure Using Consecutive audit_id Values

Identity/sequence/auto-increment columns do not guarantee gapless IDs. Rollbacks, errors, or caching can create gaps.

Verify **row counts and OLD/NEW contents**, rather than concluding a trigger failed because an ID skipped.

### 19.3. Transaction-Based Tests Must Respect DBMS DDL Behavior

- PostgreSQL: some trigger-state DDL can roll back inside an appropriate transaction.
- MySQL/Oracle: DDL may implicitly commit; do not wrap DROP/ALTER in BEGIN assuming ROLLBACK restores everything.
- SQL Server: separate DML tests from trigger-state changes, and ensure schemas are not left disabled.
- SQLite: DDL is transactional inside an explicit transaction, though locks and connections still require care.

## 20. Testing Tricky Edge Cases

### 20.1. Updating to the Same Value

```sql
UPDATE lesson358_products
SET unit_price = unit_price
WHERE product_id = 1;
```

The `AFTER UPDATE OF unit_price` trigger qualifies on the **targeted column**, yet `WHEN OLD.unit_price IS DISTINCT FROM NEW.unit_price` suppresses audit insertion.

Omitting `WHEN` risks cluttering history with noisy “100 → 100” records.

### 20.2. A Single Statement Affecting Multiple Rows

```sql
UPDATE lesson358_products
SET unit_price = unit_price + 5
WHERE product_id IN (1, 2, 3);
```

With a PostgreSQL row trigger: 3 changed rows → 3 executions of the trigger body.

With a SQL Server statement trigger: **one trigger execution**, while `inserted`/`deleted` contain 3 rows → the set-based INSERT creates 3 audit records.

**Identical audit results do not imply identical firing models.**

### 20.3. Zero Rows Match WHERE

```sql
UPDATE lesson358_products
SET unit_price = 999.00
WHERE product_id = -1;
```

With a PostgreSQL `FOR EACH ROW` trigger, zero matching rows → zero row-trigger invocations.

A statement-level trigger, where supported and defined by the DBMS, **may still be called for a statement affecting 0 rows**. Do not apply row-trigger assumptions to statement triggers.

### 20.4. An UPDATE Fails a CHECK Constraint

```sql
-- PostgreSQL, non-negative price enforced by CHECK.
BEGIN;

UPDATE lesson358_products
SET unit_price = -10
WHERE product_id = 1;

ROLLBACK;
```

The statement is rejected by `CHECK (unit_price >= 0)`. No transactional audit record may remain for an **uncommitted** price change.

Because a PostgreSQL transaction enters an error state after a failed statement, issue `ROLLBACK` instead of trying to run further queries inside the aborted transaction.

### 20.5. Triggers Writing to the Same Table and Recursion

If an `AFTER UPDATE ON products` trigger executes:

```sql
UPDATE products SET ... WHERE product_id = ...;
```

it may re-trigger itself or another trigger and cause infinite loops, errors, or unintended updates, depending on the DBMS and recursion configuration.

Prefer:

- In PostgreSQL BEFORE ROW triggers, modifying `NEW` directly when appropriate instead of issuing another UPDATE against the same row.
- Defining clear termination conditions.
- Avoiding DML generating the same event on the same table unless explicitly designed.
- Testing recursion/nesting behavior in your actual DBMS.

### 20.6. Audit Triggers Modifying Other Data

If a trigger updates inventory or order tables in addition to inserting into the audit log, tests must verify **all side effects**, not just the audit table.

A trigger might “write audits correctly” while breaking other business rules, causing deadlocks, or lengthening transactions.

## 21. TRUNCATE, Replication, and Special Data Ingestion Paths

### 21.1. TRUNCATE Is Not Automatically Equivalent to DELETE

Many DBMSs treat `TRUNCATE` as a distinct operation that does not fire row-level `DELETE` triggers:

- PostgreSQL offers **statement-level TRUNCATE triggers** if explicitly defined for that event; do not expect row DELETE triggers to capture individual truncated rows.
- SQL Server does not fire `DELETE` triggers for `TRUNCATE TABLE`.
- MySQL `TRUNCATE` does not run through row DELETE triggers row by row.
- Oracle `TRUNCATE` is DDL with its own rules and must not be assumed to fire row DELETE triggers.
- SQLite has no native `TRUNCATE TABLE` statement; deletions use `DELETE` under SQLite semantics.

If the requirement is “every data removal must have history”, **block or govern operations that can bypass triggers** rather than relying solely on a DELETE trigger.

### 21.2. Foreign Key Cascades Do Not Trigger Identically Across Engines

Rows deleted or updated via `ON DELETE CASCADE` or `ON UPDATE CASCADE` can have different trigger-firing behavior across DBMSs.

For example, MySQL has specific limitations where foreign-key cascaded actions do not fire corresponding triggers under its trigger mechanism. Never extrapolate one DBMS's behavior to another.

When auditing parent-child data, test:

- Direct `DELETE` on the child table.
- `DELETE` on the parent table causing `CASCADE`.
- Updating related keys if cascading applies.
- `ROLLBACK`/`COMMIT` of those operations.

### 21.3. Bulk Loads, Replication, and Data Loading Options

Some engines allow disabling triggers during bulk loads, or use replication mechanisms that apply changes differently from standard DML.

For example, PostgreSQL has `ENABLE REPLICA/ALWAYS TRIGGER` states and `session_replication_role`; SQL Server has trigger-related options in certain replication/bulk workflows.

**An audit trigger is not an absolute guarantee of capturing every change when special system modes are used.** Strict auditing requirements call for privilege policies, logging/CDC, and controlled write paths.

### 21.4. ON CONFLICT, MERGE, and DML Branches

An UPSERT or MERGE statement may execute either an INSERT branch or an UPDATE branch, and different triggers may interact with complex ordering and conditions.

Do not assume:

```sql
INSERT ... ON CONFLICT DO UPDATE ...
```

always fires only one trigger type like a plain INSERT. Test the exact execution branches in the DBMS you use.

## 22. Transaction Safety and Audit Triggers

### 22.1. Transactional Audits Roll Back with the Data

In PostgreSQL, SQL Server, MySQL InnoDB, standard Oracle triggers, and SQLite, when the audit insert shares the DML transaction:

```text
BEGIN
  UPDATE products
    └── trigger INSERT audit
ROLLBACK
```

both the price change and the transactional audit normally roll back together.

This is a strength for consistency, though it also means this kind of audit **does not record rolled-back attempts**.

### 22.2. Logging Every Attempt vs. Auditing Committed Changes

- **Auditing committed changes:** rightly belongs in the same transaction as the business change.
- **Logging every attempt including failures/rollbacks:** may require a separate logging system or mechanism, with clear semantics and awareness of external side effects.

Do not conflate the two by adding autonomous transactions or making network API calls from inside a trigger.

### 22.3. A Failing Trigger Can Fail the Original DML

If the trigger's `INSERT` into the audit table hits a constraint error, missing privilege, or invalid data, the product `UPDATE` may be rejected or rolled back per DBMS rules.

This may be desirable when “price cannot be changed if audit fails”; however, it also tightly couples system availability to the audit table.

Decide explicitly:

> Is auditing a **mandatory** part of business consistency, or an observability stream that should not block primary transactions?

The right design varies with product and compliance needs.

### 22.4. Performance and Contention

Triggers running extra SQL statements can:

- Increase write/WAL/redo volume.
- Extend lock hold durations.
- Increase index maintenance overhead on the audit table.
- Cause deadlocks if triggers access tables in conflicting lock orders.
- Slow down bulk DML more than expected.

Test not only audit correctness but also **latency and resource usage** at realistic volumes. Never use triggers as a makeshift substitute for a properly designed distributed batch processor.

## 23. Disabling Triggers During Maintenance: A Controlled Procedure

A recommended workflow for DBMSs supporting DISABLE/ENABLE:

1. **Define scope:** trigger name, table, reason for disabling, and accountable owner.
2. **Check dependencies:** does the trigger enforce invariants or FKs? Are other triggers attached to the same event?
3. **Assess impact:** what DML might run while disabled? Will audits or syncs be missed?
4. **Pause or coordinate writers** if the disabled state is system-wide.
5. **Record prior definitions/states** so restoration is exact.
6. **Disable only the target trigger**, avoiding `ALL` unless necessary.
7. **Perform maintenance** within the appropriate DBMS transaction and scope boundaries.
8. **Re-enable immediately**, without leaving it until the end of an unmanaged manual batch.
9. **Verify metadata** shows enabled.
10. **Run a rolled-back DML test** to confirm the trigger fires again.
11. **Backfill/reconcile** missed audit rows or auxiliary data if required.
12. **Log timestamps and outcomes** per operational runbooks.

### 23.1. Never Confuse “Session Disable” with “Table Disable”

In PostgreSQL, `ALTER TABLE ... DISABLE TRIGGER` is a catalog change; SQL Server and Oracle also provide commands altering trigger state. Assume it affects all connections once committed unless verified otherwise for the specific mechanism.

### 23.2. When the DBMS Lacks DISABLE TRIGGER

MySQL and SQLite do not have equivalent native enable/disable commands for standard DML triggers used here. Dropping and recreating is a **schema migration**, not a risk-free temporary toggle.

You should:

- Save the trigger definition.
- Perform the change only when no uncontrolled writers are active.
- Have a recreation and verification plan.
- Reconcile any window where the trigger was absent.
- Understand whether DDL is transactional or causes implicit commits in that DBMS.

### 23.3. Never Disable Triggers to Hide Design Flaws

If a trigger causes slowdowns or deadlocks, disabling it as a “temporary fix” can corrupt data invariants.

Determine whether you should instead:

- Add or tune indexes.
- Replace row-by-row logic with set-based logic in SQL Server.
- Eliminate unnecessary updates.
- Offload heavy work to an outbox.
- Standardize lock acquisition order.
- Adjust the schema or constraints to fit requirements.

## 24. Versioning and Migrating Triggers

Triggers are **schema objects**, so changing them requires the same rigor as tables, indexes, and functions.

### 24.1. Planning Trigger Logic Changes

A migration may need to:

1. Create or update the audit table.
2. Create or update the helper function (PostgreSQL).
3. Create or alter the trigger.
4. Inspect the active definition.
5. Run key test scenarios.
6. Monitor DML errors after deployment.

In PostgreSQL, editing functions and triggers involves dependencies; in Oracle and MySQL, replace/drop syntax differs. Do not use a single “one-size-fits-all script” across DBMSs.

### 24.2. Stable Naming and Repeatability

- PostgreSQL: `CREATE OR REPLACE FUNCTION` for the body; `DROP TRIGGER IF EXISTS ... ON ...` when recreation is needed, or replacement syntax if supported by your version and migration convention.
- MySQL: `DROP TRIGGER IF EXISTS` followed by `CREATE TRIGGER` when changing definitions cleanly, as there is no simple `CREATE OR ALTER` body replacement.
- SQL Server: `CREATE OR ALTER TRIGGER` reduces the need for DROP/CREATE in many environments.
- Oracle: `CREATE OR REPLACE TRIGGER` updates the body directly.
- SQLite: typically `DROP TRIGGER IF EXISTS` followed by `CREATE TRIGGER`.

An “idempotent migration” script must not be treated as side-effect-free regardless of when it runs. DROP/CREATE can introduce **firing gaps** or schema locks.

### 24.3. Post-Deployment Definition Verification

Do not check only that a trigger name exists. Confirm:

- Correct table and event.
- Correct BEFORE/AFTER/INSTEAD OF timing.
- Correct row/statement granularity.
- Expected enabled status.
- Correct body version.
- Valid dependencies.
- Adequate privileges on the executing account.
- Both zero-row and multi-row cases covered.

### 24.4. Privileges

Creating, altering, disabling, or dropping triggers requires specific schema/table privileges. Routine application accounts **should not have permission to disable audit triggers** unless strictly necessary.

SQL Server, Oracle, PostgreSQL, MySQL, and SQLite differ in permission models; in SQLite, control is primarily at the file, connection, and application levels. Never extrapolate one DBMS's GRANT model to another.

## 25. Common Mistakes When Creating and Testing Triggers

### Mistake 1. Creating a PostgreSQL Trigger Without Creating Its Function

In PostgreSQL, `EXECUTE FUNCTION` requires a proper trigger function. You cannot bind an ordinary function returning `integer` instead of `trigger` to a row trigger using the syntax shown here.

### Mistake 2. Confusing OLD/NEW Conventions Across DBMSs

- PostgreSQL: `OLD.column`, `NEW.column` in PL/pgSQL.
- MySQL: `OLD.column`, `NEW.column`.
- Oracle: `:OLD.column`, `:NEW.column` in PL/SQL bodies.
- SQL Server: `deleted`/`inserted` sets.
- SQLite: `OLD.column`/`NEW.column`.

Similar syntax does not mean identical rules.

### Mistake 3. Writing Audits Even When Price Did Not Change

`AFTER UPDATE` alone does not guarantee values changed. Compare OLD/NEW or inserted/deleted.

### Mistake 4. Writing a SQL Server Trigger That Handles Only One Row from inserted

An UPDATE can modify many rows; triggers must be set-based rather than arbitrarily assigning a single scalar from `inserted`.

### Mistake 5. Assuming MySQL Has ALTER TRIGGER DISABLE

MySQL has no equivalent native DML trigger disable mechanism. Custom migration or design is needed.

### Mistake 6. Thinking SQLite PRAGMA recursive_triggers Disables All Triggers

It controls recursion only, not a global disable switch.

### Mistake 7. Using PostgreSQL DISABLE TRIGGER ALL Without Considering FKs

Constraint triggers can be affected and require elevated privileges. Disabling the wrong triggers can break data integrity.

### Mistake 8. Running Oracle ALTER TRIGGER Then ROLLBACK to “Restore Everything”

Oracle DDL causes implicit commits. Never assume a trailing rollback undoes both trigger state changes and prior DML.

### Mistake 9. Dropping a PostgreSQL Trigger and Forgetting the Function

`DROP TRIGGER` does not automatically drop its helper function. Manage dependencies explicitly.

### Mistake 10. Dropping a Function with CASCADE Without Checking Dependents

`CASCADE` can drop many unrelated objects; never use it blindly just to silence a dependency error.

### Mistake 11. Trigger Is Enabled Yet Invalid

Especially in Oracle, enabled metadata and compilation validity are distinct checks. Verify compile errors and test DML paths.

### Mistake 12. Testing Only Single-Row UPDATEs

Misses single-row assumptions in SQL Server triggers, as well as edge cases with 0 rows and bulk rows.

### Mistake 13. Checking Only Total Audit COUNT

Old audit rows may already exist. Measure transaction deltas or isolate exact events.

### Mistake 14. Relying on Consecutive audit_id Values

Sequences, identities, and auto-increments can produce gaps, including from rollbacks. Never use ID gaps as a correctness check.

### Mistake 15. Trigger Updating the Same Table Without a Stop Condition

Can lead to recursion, trigger loops, or redundant updates. Consider modifying `NEW` in a BEFORE trigger or using a non-recursive design.

### Mistake 16. Assuming TRUNCATE Fires DELETE Row Triggers

Many DBMSs distinguish TRUNCATE from DELETE. Verify each deletion path separately.

### Mistake 17. Assuming FK CASCADE Always Fires Triggers Like Direct DELETE

Behavior varies by DBMS. Avoid cross-engine assumptions.

### Mistake 18. Writing Audits Inside a Transaction While Expecting Them to Survive ROLLBACK

Under transactional auditing, rollback undoes the audit along with the change. Attempt logging is a different requirement.

### Mistake 19. Disabling Triggers for Bulk Load and Forgetting to Re-enable

Causes missed audits or broken invariants for subsequent writers. Procedures must verify status and backfill.

### Mistake 20. Calling Network APIs from Triggers

Causes long transactions, duplicate side effects on retries, and un-rollbackable errors. Evaluate an outbox or proper integration mechanism instead.

### Mistake 21. Ignoring Performance Impact

A functionally correct trigger can still slow down DML or induce deadlocks due to extra writes and locks.

### Mistake 22. Granting Applications Permission to Drop/Disable Audit Triggers

Excessive privileges increase the risk of losing audit coverage. Apply least privilege and dedicated migration accounts.

## 26. Exercises with Answers

These exercises use the practice tables defined earlier; run each DBMS snippet only on its corresponding engine. Exercises involving schema changes should be performed in an **isolated test database**.

### Exercise 1. Which Trigger Suits Post-Update Price Auditing?

**Question:** in PostgreSQL, choose between `BEFORE INSERT`, `AFTER UPDATE OF unit_price`, or `AFTER DELETE`?

**Answer:** `AFTER UPDATE OF unit_price` combined with `WHEN OLD.unit_price IS DISTINCT FROM NEW.unit_price` when auditing price changes.

### Exercise 2. How Many Objects Must Be Created in PostgreSQL?

**Answer:** in the PL/pgSQL example, you need one `RETURNS trigger` function and one `CREATE TRIGGER` object binding that function to the table.

### Exercise 3. Why Use IS DISTINCT FROM?

**Answer:** it compares old/new values including NULLs without returning `UNKNOWN` like `<>`. Even with NOT NULL prices, it works cleanly and clearly expresses “actually differs”.

### Exercise 4. Is Updating Price to Its Existing Value Audited?

```sql
UPDATE lesson358_products
SET unit_price = unit_price
WHERE product_id = 1;
```

**Answer:** with this lesson's PostgreSQL trigger, no new audit is created because `WHEN` evaluates to FALSE.

### Exercise 5. What About Updating Only stock_qty?

```sql
UPDATE lesson358_products
SET stock_qty = stock_qty + 1
WHERE product_id = 1;
```

**Answer:** the `AFTER UPDATE OF unit_price` trigger does not fire because the statement does not target the `unit_price` column.

### Exercise 6. A Single UPDATE Changes Three Product Prices in PostgreSQL

**Answer:** the row trigger fires for the three matching rows; three new audit records are expected if all three prices actually changed.

### Exercise 7. 0-Row UPDATE and Statement Triggers

**Answer:** a row trigger does not execute when zero rows match; a statement trigger on a supporting DBMS may still fire once despite affecting 0 rows.

### Exercise 8. Testing PostgreSQL Rollback

```sql
BEGIN;
UPDATE lesson358_products
SET unit_price = unit_price + 1
WHERE product_id = 1;
ROLLBACK;
```

**Answer:** both the price update and the transactional audit created by the trigger roll back together. Do not draw conclusions from `audit_id` gaps.

### Exercise 9. Disabling One Specific PostgreSQL Trigger

```sql
ALTER TABLE lesson358_products
DISABLE TRIGGER lesson358_products_price_audit_trg;
```

**Answer:** valid syntax for the lesson's table and trigger. You must run `ENABLE TRIGGER` to restore it and handle rows missed while disabled.

### Exercise 10. Enabling the PostgreSQL Trigger

```sql
ALTER TABLE lesson358_products
ENABLE TRIGGER lesson358_products_price_audit_trg;
```

**Answer:** re-enables the named trigger; it does not retroactively generate audits for UPDATEs that occurred earlier.

### Exercise 11. Why Avoid DISABLE TRIGGER ALL?

**Answer:** it can affect other triggers or internal constraint-enforcing triggers, compromising data integrity and unintended functionality.

### Exercise 12. Does DROP TRIGGER Delete the PostgreSQL Function?

**Answer:** it does not automatically drop the underlying trigger function. `DROP TRIGGER ... ON table` and `DROP FUNCTION ...` are two separate operations.

### Exercise 13. Comparing Nullable Prices in MySQL

**Answer:** use `NOT (OLD.unit_price <=> NEW.unit_price)` to detect differing prices including NULLs per MySQL syntax.

### Exercise 14. Can You Disable a MySQL Trigger with ALTER?

**Answer:** there is no Oracle-style native `ALTER TRIGGER ... DISABLE`. You must drop/recreate or use a pre-designed mechanism under a safe maintenance plan.

### Exercise 15. Can a MySQL Trigger Commit Independently?

**Answer:** do not use COMMIT/ROLLBACK to manage independent transactions inside triggers where prohibited by the DBMS. Standard InnoDB audits participate in the originating DML transaction.

### Exercise 16. SQL Server Updates 100 Rows—How Many Times Does the Trigger Run?

**Answer:** a statement-level DML trigger typically runs **once**, while `inserted`/`deleted` can hold **100 rows**. The audit INSERT must be set-based to record all changes.

### Exercise 17. Can SQL Server Use PostgreSQL-Style OLD/NEW?

**Answer:** no. SQL Server DML triggers use `inserted` and `deleted` to access the new and old row sets.

### Exercise 18. Disabling a SQL Server Trigger

```sql
DISABLE TRIGGER dbo.lesson358_price_audit_trg
ON dbo.lesson358_products;
```

**Answer:** valid for the sample trigger; re-enable with `ENABLE TRIGGER ... ON dbo.lesson358_products`.

### Exercise 19. Which SQL Server Metadata Shows Trigger State?

**Answer:** `sys.triggers.is_disabled`, where `0` means enabled and `1` means disabled.

### Exercise 20. Does Oracle Use :OLD or OLD?

**Answer:** inside the lesson's PL/SQL row trigger body, reference `:OLD.unit_price` and `:NEW.unit_price`.

### Exercise 21. Does Oracle ALTER TRIGGER DISABLE Roll Back Like PostgreSQL?

**Answer:** never assume so. Oracle DDL usually causes an implicit commit; separate DML tests from DDL state management.

### Exercise 22. Does an Oracle Autonomous Audit Survive an Outer ROLLBACK?

**Answer:** possibly, if the autonomous transaction commits itself. However, the audit may then fail to reflect actual committed business data, so examine the log's intended purpose carefully.

### Exercise 23. Which Command Inspects Trigger Definitions in SQLite?

```sql
SELECT name, tbl_name, sql
FROM sqlite_schema
WHERE type = 'trigger';
```

**Answer:** query metadata in `sqlite_schema`. Filter by `tbl_name` to target a specific table.

### Exercise 24. Does SQLite PRAGMA recursive_triggers Disable Audit Triggers?

**Answer:** it is not a global switch to disable triggers. It controls recursion rather than replacing native `ENABLE/DISABLE`.

### Exercise 25. Can TRUNCATE Replace a DELETE Trigger Test?

**Answer:** no. Many DBMSs do not fire row DELETE triggers on `TRUNCATE`; PostgreSQL has a separate statement-level TRUNCATE trigger type. Test according to your DBMS.

### Exercise 26. Why Is Multi-Row Testing Important?

**Answer:** it uncovers triggers written with single-row assumptions, especially in SQL Server, and confirms the new audit count matches the rows actually modified.

### Exercise 27. Should You Rely on Consecutive audit_id Numbers?

**Answer:** no. Sequences/identities may allocate values that rollbacks do not reclaim. Check row contents and counts instead.

### Exercise 28. What Happens When an Audit Trigger Fails Its INSERT?

**Answer:** the originating DML operation may fail and roll back together per transaction semantics. Decide explicitly whether “no audit means no price change allowed”.

### Exercise 29. Is Disabling a Trigger for Loading Data and Re-enabling It Enough?

**Answer:** no. Operations occurring while disabled are not automatically audited afterward; reconciliation or backfilling is needed if required by business rules.

### Exercise 30. Matching the Solution to Each DBMS

| DBMS | Core commands / model |
|---|---|
| PostgreSQL | `CREATE FUNCTION` + `CREATE TRIGGER`; `ALTER TABLE DISABLE/ENABLE TRIGGER` |
| MySQL | `CREATE TRIGGER`; no native DISABLE; `DROP TRIGGER` |
| SQL Server | `CREATE OR ALTER TRIGGER`; `DISABLE/ENABLE TRIGGER ... ON table` |
| Oracle | `CREATE OR REPLACE TRIGGER`; `ALTER TRIGGER DISABLE/ENABLE` |
| SQLite | `CREATE TRIGGER`, `DROP TRIGGER`; no native ENABLE/DISABLE |

**Answer:** correct per the table, provided you match the exact DBMS version and object syntax.

## 27. Practical Checklist Before Deploying a Trigger

This checklist helps learners structure their workflow. It **does not replace project-level testing**.

- [ ] Identify the exact table/view and DBMS.
- [ ] Choose the right event (INSERT/UPDATE/DELETE) and timing (BEFORE/AFTER/INSTEAD OF).
- [ ] Distinguish row triggers from statement triggers.
- [ ] Reference `OLD`/`NEW` or `inserted`/`deleted` properly.
- [ ] Suppress audits when data did not actually change, if required.
- [ ] Test single-row, multi-row, and zero-row cases.
- [ ] Test transaction COMMIT and ROLLBACK.
- [ ] Test constraint errors to verify atomicity.
- [ ] Inspect metadata after CREATE.
- [ ] Verify enabled/disabled state per DBMS.
- [ ] Avoid `DISABLE ALL` if constraints or other triggers are at risk.
- [ ] Know whether DDL is transactional or performs an implicit commit.
- [ ] Have a fast rollback plan if migration fails.
- [ ] Have a backfill plan whenever an audit trigger is disabled.
- [ ] Test bulk/cascade/UPSERT write paths if used by the application.
- [ ] Monitor performance and recursion.
- [ ] Apply least-privilege permissions to prevent accidental drop/disable.
- [ ] Document the trigger contract, side effects, and data limitations.

## 28. Quick Reference Sheet

| Concept | Key takeaway |
|---|---|
| Trigger | Logic fired automatically by the DBMS on matching events |
| `BEFORE` | Can validate/modify values prior to DML, depending on DBMS |
| `AFTER` | Commonly used for auditing after the corresponding DML operation |
| `INSTEAD OF` | Replaces the original operation; must execute logic explicitly |
| Row trigger | Executes once per affected row |
| Statement trigger | Executes once per statement, potentially covering multiple rows |
| PostgreSQL `RETURNS trigger` | Separate function bound to a trigger |
| PostgreSQL `WHEN` | Filters firing condition at the trigger level |
| PostgreSQL `IS DISTINCT FROM` | Compares old/new values including NULL |
| PostgreSQL disabled | `ALTER TABLE ... DISABLE TRIGGER name` |
| PostgreSQL enabled | `ALTER TABLE ... ENABLE TRIGGER name` |
| PostgreSQL drop | `DROP TRIGGER name ON table` |
| PostgreSQL metadata | `pg_trigger.tgenabled` |
| MySQL create | `CREATE TRIGGER ... FOR EACH ROW` |
| MySQL NULL-safe compare | `OLD.x <=> NEW.x` |
| MySQL disable | No equivalent native `DISABLE TRIGGER` |
| MySQL drop | `DROP TRIGGER name` |
| SQL Server old/new data | `deleted` / `inserted` |
| SQL Server multi-row | Write set-based logic; never assume a single row |
| SQL Server disable/enable | `DISABLE/ENABLE TRIGGER ... ON table` |
| SQL Server metadata | `sys.triggers.is_disabled` |
| Oracle OLD/NEW | `:OLD` / `:NEW` inside row triggers |
| Oracle disable/enable | `ALTER TRIGGER name DISABLE/ENABLE` |
| Oracle DDL | Usually implicitly commits; be cautious with rollback assumptions |
| SQLite trigger | `CREATE TRIGGER ... BEGIN ... END` |
| SQLite disable | No general native command |
| SQLite metadata | `sqlite_schema` |
| `TRUNCATE` | Not automatically equivalent to a DELETE row trigger |
| Transactional trigger | Audits typically roll back together with the originating DML |
| Disabling audits | Missed changes are not backfilled automatically |
| Proper testing | Single-row, multi-row, unchanged, rollback, disable/re-enable |
| Safe deployment | Recoverable migrations, least privilege, and monitoring |

## 29. Conclusion

Creating a trigger is only the first step. A reliable trigger must **target the right event, follow the right row/statement model, be tested across both old and new data states, and have its lifecycle managed under strict control**.

Key differences across DBMSs:

1. **PostgreSQL** separates trigger functions from trigger objects; provides `ALTER TABLE ... DISABLE/ENABLE TRIGGER`, with many schema changes able to roll back inside a suitable transaction.
2. **MySQL** declares row-level trigger bodies directly; lacks equivalent native disable/enable syntax, so halting triggers requires deliberate design or migration.
3. **SQL Server** runs DML triggers per statement and supplies `inserted`/`deleted` sets; proper multi-row handling is mandatory.
4. **Oracle** uses `:OLD`/`:NEW` in row triggers and supports `ALTER TRIGGER DISABLE/ENABLE`, though DDL can implicitly commit.
5. **SQLite** supports CREATE/DROP triggers and transactional testing, but has no native ENABLE/DISABLE; `PRAGMA recursive_triggers` is not a substitute switch.

Whichever engine you use, always ask: **“If the trigger is disabled, if a transaction rolls back, if a single statement updates 10,000 rows, or if an application uses a different write path, will the final data still remain correct?”**

Until the answer is clear, the trigger should not be considered production-ready.

## References

- [PostgreSQL — CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html): events, timing, level, `WHEN`, and `EXECUTE FUNCTION`.
- [PostgreSQL — Trigger Functions](https://www.postgresql.org/docs/current/plpgsql-trigger.html): `OLD`, `NEW`, `TG_OP`, and return values.
- [PostgreSQL — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): `ENABLE/DISABLE TRIGGER` and trigger modes.
- [PostgreSQL — DROP TRIGGER](https://www.postgresql.org/docs/current/sql-droptrigger.html): removing triggers attached to a table.
- [MySQL — CREATE TRIGGER](https://dev.mysql.com/doc/refman/8.4/en/create-trigger.html): trigger syntax and restrictions.
- [MySQL — DROP TRIGGER](https://dev.mysql.com/doc/refman/8.4/en/drop-trigger.html): dropping triggers.
- [MySQL — Stored Program Restrictions](https://dev.mysql.com/doc/refman/8.4/en/stored-program-restrictions.html): transaction and operation restrictions inside triggers.
- [Microsoft Learn — CREATE TRIGGER (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/statements/create-trigger-transact-sql): DML triggers, `inserted`, and `deleted`.
- [Microsoft Learn — DISABLE TRIGGER](https://learn.microsoft.com/en-us/sql/t-sql/statements/disable-trigger-transact-sql): disabling SQL Server triggers.
- [Microsoft Learn — ENABLE TRIGGER](https://learn.microsoft.com/en-us/sql/t-sql/statements/enable-trigger-transact-sql): re-enabling.
- [Oracle Database — CREATE TRIGGER](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/CREATE-TRIGGER.html): declaring DML triggers.
- [Oracle Database — ALTER TRIGGER](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/ALTER-TRIGGER.html): enable/disable and compile.
- [Oracle Database — DROP TRIGGER](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/DROP-TRIGGER.html): dropping triggers.
- [SQLite — CREATE TRIGGER](https://www.sqlite.org/lang_createtrigger.html): syntax, `OLD`/`NEW`, and `WHEN`.
- [SQLite — DROP TRIGGER](https://www.sqlite.org/lang_droptrigger.html): dropping triggers in SQLite.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): `BEGIN`, `COMMIT`, and `ROLLBACK`.
