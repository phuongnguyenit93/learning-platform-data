# Distinguishing Conflict Handling from Ignoring All Errors

## 1. Data Conflicts Are Not Synonymous with Every INSERT Error

In production systems, an application may submit the same creation request multiple times: a user clicks twice, an import job reruns, or a service retries after a connection drop. When adding a product with the same `sku`, the database raises a **unique key duplicate** error.

A reasonable business requirement is:

> If the product code already exists, do not create a duplicate; or update that record according to defined rules.

That is **conflict handling** (a core piece of `UPSERT`). However, there is a far more dangerous requirement:

> Whatever error occurs during insertion, just ignore it and treat it as success.

These two requirements are **fundamentally different**. Skipping an already-existing record can be completely valid by business rules; swallowing errors for negative numbers, missing foreign keys, `NULL` required columns, or bad data types causes the application to **lose data or report false success**.

Several SQL mechanisms must be distinguished:

| Mechanism | Primary Intent | What Must Never Be Assumed |
| --- | --- | --- |
| PostgreSQL `ON CONFLICT ... DO NOTHING` | Skip inserting on matching uniqueness/exclusion conflict | Not `IGNORE ALL ERRORS` |
| PostgreSQL `ON CONFLICT ... DO UPDATE` | Turn matching uniqueness conflict into an update | Does not validate other constraint errors |
| MySQL `ON DUPLICATE KEY UPDATE` | Update upon primary/unique key violation | Does not let you pick a single arbiter like `ON CONFLICT (sku)` |
| MySQL `INSERT IGNORE` | Ignore/downgrade certain error classes per MySQL rules | Not a "skip SKU duplicates only" or "zero errors can occur" switch |
| SQLite `INSERT OR IGNORE` | Skip rows violating specific constraints | Does not ignore foreign key errors as a general rule |
| SQLite UPSERT `ON CONFLICT ... DO NOTHING/UPDATE` | Handle uniqueness conflicts | Does not handle `NOT NULL`, `CHECK`, or FK |
| SQL `MERGE` on supporting DBMSs | Select INSERT/UPDATE/DELETE based on source match | Does not bypass data validation or guarantee zero races |
| Catching all exceptions in app code | Masks all failure types if misused | Not synonymous with idempotency |

**Lesson goal:** know which errors can be handled intentionally, which errors must be surfaced, how to verify written row counts, and how to design safe create/update operations under concurrency and retries.

## 2. Distinguishing Common Write Error Categories

### 2.1. Uniqueness Error: Value Already Exists

For example, column `sku` has a `UNIQUE` constraint:

~~~sql
CREATE TABLE demo_skus (
    sku VARCHAR(30) PRIMARY KEY,
    label VARCHAR(100) NOT NULL
);

INSERT INTO demo_skus (sku, label)
VALUES ('BK-001', 'Notebook');
~~~

Inserting again:

~~~sql
INSERT INTO demo_skus (sku, label)
VALUES ('BK-001', 'Notebook different edition');
~~~

The DBMS rejects it because key `BK-001` already exists. This is an **identity conflict**: you can decide to skip, update, or return a 409/duplicate error per application contract.

### 2.2. NOT NULL Error: Missing Required Field

~~~sql
-- label is NOT NULL.
INSERT INTO demo_skus (sku, label)
VALUES ('BK-002', NULL);
~~~

This is not a duplicate-key conflict. Swallowing this error causes the application to silently drop `BK-002`, even though a missing label may indicate a serious upstream defect.

### 2.3. CHECK Error: Value Violates Domain Rule

~~~sql
CREATE TABLE demo_stock (
    sku VARCHAR(30) PRIMARY KEY,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

-- Invalid stock domain value:
INSERT INTO demo_stock (sku, stock_qty)
VALUES ('PN-001', -5);
~~~

A "do nothing on duplicate SKU" policy has **no reason** to swallow a negative stock error.

### 2.4. FOREIGN KEY Error: Referenced Entity Does Not Exist

~~~sql
CREATE TABLE demo_vendors (
    vendor_id INTEGER PRIMARY KEY,
    vendor_name VARCHAR(100) NOT NULL
);

CREATE TABLE demo_vendor_items (
    sku VARCHAR(30) PRIMARY KEY,
    vendor_id INTEGER NOT NULL
        REFERENCES demo_vendors(vendor_id)
);

-- vendor_id=999 does not exist in vendors table:
INSERT INTO demo_vendor_items (sku, vendor_id)
VALUES ('KB-001', 999);
~~~

This is a **referential integrity** error, not a duplicate key. A proper import job must verify vendors, stage invalid rows for review, or fail depending on business rules.

### 2.5. Type Errors, Overflows, and System Errors

Other failures include:

- Strings that cannot parse into numbers/dates;
- Values exceeding column width or numeric range;
- Deadlocks, lock timeouts, connection drops;
- Missing write privileges, bad table/column names, syntax errors;
- Exceptions raised by triggers or user-defined functions.

None of these become "record already exists" merely because they happened during an `INSERT`. Proper duplicate handling requires an **explicit error boundary**.

## 3. Hands-On Schema: Products and Vendors

Primary examples in sections 3–9 use **PostgreSQL**. Sections covering MySQL, SQLite, SQL Server, and Oracle are clearly marked.

### 3.1. Creating Tables

~~~sql
CREATE TABLE vendors (
    vendor_id INTEGER PRIMARY KEY,
    vendor_name VARCHAR(100) NOT NULL
);

INSERT INTO vendors (vendor_id, vendor_name)
VALUES
    (10, 'Alpha Supply'),
    (20, 'Beta Supply');

CREATE TABLE catalog_products (
    product_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    external_code VARCHAR(30) UNIQUE,
    product_name VARCHAR(100) NOT NULL,
    category_code VARCHAR(20) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    stock_qty INTEGER NOT NULL DEFAULT 0,
    vendor_id INTEGER NOT NULL REFERENCES vendors(vendor_id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_catalog_category
        CHECK (category_code IN ('BOOK', 'TOOL', 'DEVICE')),
    CONSTRAINT chk_catalog_price
        CHECK (unit_price >= 0),
    CONSTRAINT chk_catalog_stock
        CHECK (stock_qty >= 0)
);
~~~

Seed data:

~~~sql
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES
    ('BK-001', 'ERP-A1', 'Notebook',      'BOOK',   100.00, 10, 10),
    ('PN-002', 'ERP-B2', 'Ballpoint pen', 'TOOL',    20.00,  4, 20),
    ('HD-003', 'ERP-C3', 'Headphones',    'DEVICE', 300.00,  2, 10);
~~~

Initial table:

| SKU | external_code | Name | Category | Price | Stock | vendor_id |
| --- | --- | --- | --- | ---: | ---: | ---: |
| BK-001 | ERP-A1 | Notebook | BOOK | 100.00 | 10 | 10 |
| PN-002 | ERP-B2 | Ballpoint pen | TOOL | 20.00 | 4 | 20 |
| HD-003 | ERP-C3 | Headphones | DEVICE | 300.00 | 2 | 10 |

### 3.2. Constraints Are a Mandatory Guardrail

In this table:

- `product_id` is an identity PK for internal use.
- `sku` is a `UNIQUE NOT NULL` business key.
- `external_code` is **another** `UNIQUE` key; nullable.
- `product_name` and `category_code` are required.
- `unit_price` and `stock_qty` must be non-negative.
- `vendor_id` must exist in `vendors`.

Having **two distinct unique keys** makes the difference between "skip duplicate SKU" and "skip all duplicate errors" crystal clear.

Data-modifying examples should run individually inside transactions with `ROLLBACK` to preserve baseline data for subsequent sections:

~~~sql
BEGIN;

-- Test an INSERT / UPSERT here.

ROLLBACK;
~~~

If a statement errors inside a PostgreSQL transaction, that transaction enters an aborted state. Issue `ROLLBACK` or `ROLLBACK TO SAVEPOINT` appropriately before continuing rather than running further statements as if nothing failed.

## 4. PostgreSQL: What Does ON CONFLICT DO NOTHING Handle?

### 4.1. Choosing the Right Conflict Key

Suppose the system receives existing product `BK-001` again. We want to **skip SKU conflicts specifically**:

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Imported notebook',
    'BOOK', 100.00, 10, 10
)
ON CONFLICT (sku) DO NOTHING
RETURNING product_id, sku;

ROLLBACK;
~~~

Because `BK-001` already exists:

- No duplicate `BK-001` row is created.
- Existing `BK-001` is not updated.
- `RETURNING` **returns zero rows** for the skipped input.

`(sku)` is the **conflict target**: it names the uniqueness arbiter the statement intentionally handles. In PostgreSQL, `ON CONFLICT DO NOTHING` can omit the conflict target, yet when you intend to handle only one business key, stating the target makes intent clear and keeps other conflicts visible.

### 4.2. Multiple UNIQUEs: The Target Matters Greatly

Insert a brand-new SKU while intentionally reusing an existing product's `external_code`:

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-NEW', 'ERP-A1', 'New notebook',
    'BOOK', 120.00, 2, 10
)
ON CONFLICT (sku) DO NOTHING;

ROLLBACK;
~~~

Result: **unique violation on `external_code`**, because the statement only allows skipping conflicts on `sku`. This is desirable if an ERP code collision signals a defect needing investigation rather than a reason to drop a new SKU.

By contrast, writing:

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-NEW', 'ERP-A1', 'New notebook',
    'BOOK', 120.00, 2, 10
)
ON CONFLICT DO NOTHING
RETURNING sku;

ROLLBACK;
~~~

allows PostgreSQL to **also skip the `external_code` uniqueness collision**, because the conflict target was omitted. Zero rows return, yet if the app merely logs "INSERT succeeded", operators cannot tell **inserted** apart from **skipped**.

**Principle:** when the rule is "skip duplicate SKU", prefer `ON CONFLICT (sku) DO NOTHING`. Never broaden to targetless `ON CONFLICT DO NOTHING` just to silence extra errors if business logic shouldn't ignore other unique constraints.

### 4.3. DO NOTHING Does Not Ignore NOT NULL

~~~sql
-- PostgreSQL: NOT NULL error, not masked by DO NOTHING.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-NNULL', 'ERP-NNULL', NULL,
    'BOOK', 120.00, 1, 10
)
ON CONFLICT (sku) DO NOTHING;
~~~

`product_name` is required. Since `sku='BK-NNULL'` does not exist yet, the row fails `NOT NULL`. `DO NOTHING` is **not a general error filter**.

### 4.4. DO NOTHING Does Not Ignore CHECK

~~~sql
-- PostgreSQL: CHECK (unit_price >= 0) error.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-NEG', 'ERP-NEG', 'Negative price notebook',
    'BOOK', -12.00, 1, 10
)
ON CONFLICT (sku) DO NOTHING;
~~~

Negative price is invalid data and must still be rejected.

Likewise, `stock_qty = -1` or `category_code = 'UNKNOWN'` still triggers the corresponding `CHECK` errors.

### 4.5. DO NOTHING Does Not Ignore FOREIGN KEY

~~~sql
-- PostgreSQL: FK error because vendor_id=999 does not exist.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-FK', 'ERP-FK', 'Vendorless notebook',
    'BOOK', 50.00, 1, 999
)
ON CONFLICT (sku) DO NOTHING;
~~~

`vendor_id=999` must never be treated as "SKU already exists". It is a missing parent reference requiring vendor creation, valid ID mapping, or row rejection.

### 4.6. DO NOTHING Does Not Ignore Data Type Errors

~~~sql
-- PostgreSQL: 'not-a-number' cannot cast to NUMERIC.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-TYPE', 'ERP-TYPE', 'Invalid price',
    'BOOK', 'not-a-number', 1, 10
)
ON CONFLICT (sku) DO NOTHING;
~~~

Type conversion errors remain errors. The exact order in which errors surface when **one row violates multiple constraints simultaneously** depends on evaluation context; never build logic assuming one error check always fires ahead of another on multi-fault rows. In this lesson, each error example uses a fresh SKU so the cause stays unambiguous.

### 4.7. DO NOTHING Does Not Suppress Operational Failures

Connection drops, privilege errors, syntax errors, deadlocks, disk exhaustion, and trigger/function exceptions never turn into successes merely because `ON CONFLICT` is present.

**`ON CONFLICT`'s scope is strictly handling conflicts on valid PostgreSQL unique/exclusion arbiters**, never a blanket "on any exception, keep going".

## 5. PostgreSQL: DO UPDATE and Its Boundaries

### 5.1. UPSERT: Insert If Absent, Update on Duplicate SKU

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 120.00, 3, 10
)
ON CONFLICT (sku)
DO UPDATE SET
    unit_price = EXCLUDED.unit_price,
    stock_qty = catalog_products.stock_qty + EXCLUDED.stock_qty,
    updated_at = CURRENT_TIMESTAMP
RETURNING sku, unit_price, stock_qty;

ROLLBACK;
~~~

Baseline `BK-001` has `unit_price=100`, `stock_qty=10`. The proposed row carries price 120 and quantity 3; on SKU collision, `DO UPDATE` applies:

| SKU | New Price | New Stock |
| --- | ---: | ---: |
| BK-001 | 120.00 | 13 |

Semantics:

- `EXCLUDED` provides values from the **proposed insert row**.
- `catalog_products.stock_qty` reads the **existing row's** stock inside the update branch.
- `DO UPDATE` does not automatically overwrite every column: only columns listed in `SET` are explicitly modified (aside from schema/trigger side effects).

If the SKU did not exist yet, the `INSERT` branch inserts normally and must still pass every constraint check.

### 5.2. DO UPDATE Can Also Fail

For example, an update branch attempting to set negative stock:

~~~sql
-- PostgreSQL: UPDATE branch violates CHECK.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 120.00, 3, 10
)
ON CONFLICT (sku)
DO UPDATE SET stock_qty = -1;
~~~

Even though the SKU conflict was matched, the invalid new value is rejected by the constraint. **Entering `DO UPDATE` does not exempt assignments from constraint validation.**

Likewise, `ON CONFLICT (sku) DO UPDATE` does not waive uniqueness errors caused by changing `external_code`. If the UPDATE collides with another unique constraint, the statement fails.

### 5.3. WHERE in DO UPDATE Is a Business Condition

You can update only when the incoming price differs from the stored price:

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 100.00, 3, 10
)
ON CONFLICT (sku)
DO UPDATE SET
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP
WHERE catalog_products.unit_price
      IS DISTINCT FROM EXCLUDED.unit_price
RETURNING sku, unit_price;

ROLLBACK;
~~~

Both new and old prices are 100, so `DO UPDATE WHERE` is false: **no update occurs** and `RETURNING` emits nothing for this product.

Therefore, an empty `RETURNING` in an UPSERT does not prove "skipped via DO NOTHING due to duplicate SKU". It also happens when `DO UPDATE`'s `WHERE` predicate evaluates false.

### 5.4. One Conflict Key Is Handled, Not All Uniqueness Rules

PostgreSQL `ON CONFLICT DO UPDATE` requires a matching **conflict target** for a valid unique arbiter; it is not a generic "catch any unique error and update something". Exclusion constraints and deferrable constraints also follow specific arbiter rules. Never assume any arbitrary unique/index/constraint works identically in `DO UPDATE`.

When a table has multiple unique keys like `sku` and `external_code`, **define which business key identifies the entity**. If a proposed row simultaneously collides on two keys pointing to **two different products**, "which record should be upserted?" has no valid answer without explicit merge rules.

### 5.5. UPSERT Is Not Automatically Idempotent

The expression:

~~~sql
ON CONFLICT (sku)
DO UPDATE SET
    stock_qty = catalog_products.stock_qty + EXCLUDED.stock_qty
~~~

adds stock on every retry. If one request importing 3 units is sent twice, stock **increases by 6** instead of 3.

Thus:

- `DO NOTHING` on duplicate SKU fits "create once" when duplicate keys truly represent the same request.
- `DO UPDATE SET stock_qty = EXCLUDED.stock_qty` is **value replacement**.
- `DO UPDATE SET stock_qty = old + incoming` is **accumulation**, unsafe under retries without a separate idempotency key or event log.

**UPSERT does not automatically make all updates idempotent.** Consider assignment semantics and request identity.

## 6. MySQL: ON DUPLICATE KEY UPDATE vs. INSERT IGNORE

### 6.1. ON DUPLICATE KEY UPDATE Intentionally Updates on Key Collision

MySQL supports:

~~~sql
-- MySQL: assumes table has UNIQUE/PRIMARY KEY on sku.
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 120.00, 3, 10
)
ON DUPLICATE KEY UPDATE
    unit_price = 120.00,
    stock_qty = stock_qty + 3;
~~~

This modifies the key-conflicting row per MySQL semantics. `ON DUPLICATE KEY UPDATE` **does not let you target a specific arbiter like PostgreSQL's `ON CONFLICT (sku)`**.

If a table has **multiple UNIQUE indexes**, an incoming row can collide on different keys. That creates a hazard: the app expects updates by SKU, yet SQL can trigger the duplicate branch from another unique key. MySQL advises caution when using `ON DUPLICATE KEY UPDATE` on tables with multiple unique indexes.

In newer MySQL releases, certain `VALUES(col)` input-referencing syntax has been deprecated in favor of row aliases. For production MySQL spanning versions, verify syntax for your exact MySQL version rather than copying PostgreSQL `EXCLUDED` mechanically.

### 6.2. INSERT IGNORE Does Not Mean "Skip Existing Records Only"

MySQL provides:

~~~sql
-- MySQL:
INSERT IGNORE INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 100.00, 10, 10
);
~~~

On a duplicate key, MySQL **skips the conflicting row and emits a warning** instead of throwing a fatal error like plain INSERT.

Yet MySQL's `IGNORE` goes far beyond SKU uniqueness. Depending on error type, version, SQL mode, and storage engine, it can:

- Skip an offending row and continue processing remaining rows;
- Downgrade certain data errors into warnings;
- Adjust/coerce invalid values or substitute implicit defaults;
- Still raise fatal errors for conditions that `IGNORE` cannot or does not handle.

**Never claim `INSERT IGNORE` ignores every error.** It alters how MySQL handles **specific classes of errors**, and converting errors to warnings can write coerced data or silently omit rows.

### 6.3. Danger from Invalid Data

Suppose an import batch contains:

~~~text
Row 1: sku = BK-001, already exists
Row 2: sku = BK-NEW, invalid unit_price
Row 3: sku = PN-NEW, valid data
~~~

With `INSERT IGNORE`, rows can be dropped or values coerced by MySQL rules while the import runner sees the statement finish without surfacing upstream bugs.

Consequences can include:

- Missing product names or unwanted coerced defaults;
- Rows reported "processed" despite never entering the table;
- Imported row counts diverging from source row counts;
- Upstream defects going unnoticed because warnings were ignored.

Therefore, never use `INSERT IGNORE` just to "make imports run smoothly" without **collecting warnings, reconciling counts, and logging rejected rows**.

### 6.4. Inspecting Warnings and Status After INSERT IGNORE

In MySQL, check warnings right after the statement in the same session:

~~~sql
-- MySQL:
INSERT IGNORE INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 100.00, 10, 10
);

SHOW WARNINGS;
~~~

Combined with affected row counts and target verification, warnings reveal skipped or coerced rows. Still, warning buffers have limits and client drivers vary, so large import pipelines should rely on **explicit logging and staging** rather than client warning displays alone.

### 6.5. MySQL REPLACE Is Not "Edit Existing Row"

MySQL provides:

~~~sql
REPLACE INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'New notebook',
    'BOOK', 120.00, 1, 10
);
~~~

`REPLACE` **deletes the conflicting row and inserts a new row**, rather than simply `UPDATE`ing supplied columns. Effects can include:

- Losing values of columns omitted from INSERT, since the new row gets defaults;
- Changing auto-increment IDs;
- Firing DELETE/INSERT triggers and cascading foreign key actions;
- Causing unexpected deletions when multiple unique keys collide.

Never substitute `REPLACE` for `ON DUPLICATE KEY UPDATE` without fully understanding delete/reinsert and foreign key effects.

## 7. SQLite: Narrow-Scope UPSERT vs. Broad OR IGNORE

### 7.1. SQLite UPSERT ON CONFLICT Handles Uniqueness

SQLite supports UPSERT syntax on modern versions:

~~~sql
-- SQLite, assumes table has UNIQUE(sku).
INSERT INTO catalog_products (
    sku, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'Notebook', 'BOOK',
    100.00, 10, 10
)
ON CONFLICT(sku) DO NOTHING;
~~~

`ON CONFLICT(sku) DO NOTHING` handles uniqueness conflicts on `sku`, not all errors. `DO UPDATE SET ...` handles updates for supported conflicts.

In SQLite, `ON CONFLICT` appears in two distinct historical contexts. Distinguish **UPSERT `ON CONFLICT` at the end of INSERT** from **`ON CONFLICT` conflict-resolution clauses declared in DDL**.

### 7.2. INSERT OR IGNORE Has a Broader Scope

SQLite supports:

~~~sql
INSERT OR IGNORE INTO catalog_products (
    sku, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'Notebook', 'BOOK',
    100.00, 10, 10
);
~~~

In SQLite, the `IGNORE` conflict resolution algorithm applies to `UNIQUE`, `NOT NULL`, and `CHECK` violations: offending rows are **skipped** instead of aborting the whole statement. It is thus much broader than uniqueness-only UPSERT.

Crucially: **SQLite `OR IGNORE` does not ignore `FOREIGN KEY` errors; on FK errors, IGNORE behaves like ABORT per SQLite rules.** Never infer from the word "IGNORE" that every constraint is disabled.

When schemas include FKs, ensure SQLite foreign key enforcement is enabled on the connection:

~~~sql
PRAGMA foreign_keys = ON;
~~~

When testing SQLite, check active connection settings; having `REFERENCES` in DDL without enabling connection-level enforcement skews FK test results.

### 7.3. Comparing Both Forms via a Missing-Name Error

Suppose `product_name` is `NOT NULL`.

~~~sql
-- SQLite: skips the row violating NOT NULL.
INSERT OR IGNORE INTO catalog_products (
    sku, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-MISSING', NULL, 'BOOK',
    100.00, 1, 10
);
~~~

Whereas:

~~~sql
-- SQLite: UPSERT handles uniqueness only, not NOT NULL.
INSERT INTO catalog_products (
    sku, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-MISSING', NULL, 'BOOK',
    100.00, 1, 10
)
ON CONFLICT(sku) DO NOTHING;
~~~

still raises a `NOT NULL` error when there is no uniqueness conflict to resolve.

**Key takeaway:** seeing `IGNORE` never means the SQL is "safer". It can blind the application to **malformed data rows**.

### 7.4. SQLite OR REPLACE Is Not UPDATE Either

Like MySQL REPLACE, SQLite `INSERT OR REPLACE` deletes uniqueness-conflicting rows and inserts replacement rows (with specific rules for other constraints). It does **not** mean "preserve all existing columns and update only what I sent".

Impacts on primary keys, FKs, triggers, and omitted columns can be severe. When selective updates are desired, prefer UPSERT with `DO UPDATE SET` explicitly naming modified columns.

## 8. MERGE: Choosing Action Branches, Not Swallowing Errors

### 8.1. MERGE Expresses Source-to-Target Relationships

On supporting DBMSs, `MERGE` matches source data against a target table:

~~~text
Source row
   |
   +-- MATCHED (corresponding target row exists)
   |       → UPDATE or supported action
   |
   +-- NOT MATCHED (no target row yet)
           → INSERT or supported action
~~~

Difference from `ON CONFLICT`: `MERGE` picks branches via an explicit **source/target match condition**. It does not mean the database suppresses errors raised while executing INSERT/UPDATE/DELETE branches.

### 8.2. Illustrative PostgreSQL MERGE (Supported Versions)

PostgreSQL has supported `MERGE` since version 15. Example:

~~~sql
-- PostgreSQL 15+, inside a practice transaction.
MERGE INTO catalog_products AS t
USING (
    VALUES
        ('BK-001', 'ERP-A1', 'Notebook', 'BOOK', 110.00, 10, 10),
        ('TL-004', 'ERP-D4', 'Ruler',    'TOOL',  15.00,  5, 20)
) AS s (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
ON t.sku = s.sku
WHEN MATCHED THEN
    UPDATE SET
        unit_price = s.unit_price,
        stock_qty = s.stock_qty,
        updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (
        sku, external_code, product_name, category_code,
        unit_price, stock_qty, vendor_id
    )
    VALUES (
        s.sku, s.external_code, s.product_name, s.category_code,
        s.unit_price, s.stock_qty, s.vendor_id
    );
~~~

Meaning: `BK-001` matches by SKU and updates; `TL-004` is absent and inserts. Every branch must still satisfy `NOT NULL`, `CHECK`, `UNIQUE`, `FK`, and all other constraints.

Run this on a PostgreSQL version supporting `MERGE` with the lesson's seed data; note that older supporting versions may lack extended clauses like `MERGE ... RETURNING`.

### 8.3. MERGE Can Fail on Duplicate Source Data

Suppose source data contains **two rows with SKU `BK-001`**, both matching one target row. `MERGE` generally forbids updating the same target row twice and throws a cardinality/duplicate-update error depending on DBMS.

So `MERGE` sources must be checked:

~~~sql
-- On a hypothetical staging table:
SELECT sku, COUNT(*) AS row_count
FROM staging_products
GROUP BY sku
HAVING COUNT(*) > 1;
~~~

Here `staging_products` is a **hypothetical table** illustrating duplicate-key detection. Create an actual staging table to run it.

If business logic requires picking the latest record by `received_at` or priority, **select a single deterministic winner by rule** rather than throwing `DISTINCT` across all columns hoping SKU duplicates disappear.

### 8.4. MERGE Does Not Replace a UNIQUE Constraint

Suppose two concurrent transactions both observe "SKU does not exist" and both take `MERGE`'s INSERT branch. Depending on DBMS, isolation, locking, and query plan, one transaction can hit a uniqueness error or other concurrency error.

`MERGE` is not a universal guarantee that "duplicate key errors can never happen". You still need:

- Database `UNIQUE`/`PRIMARY KEY` constraints;
- Proper transactions and locking;
- Controlled retries for **retryable** concurrency errors;
- Clear natural keys or idempotency keys.

For instance, PostgreSQL `INSERT ... ON CONFLICT` and `MERGE` do not share identical concurrency guarantees. When the goal is unique-key UPSERT in PostgreSQL, prefer `ON CONFLICT` for explicit conflict resolution rather than assuming every `MERGE` offers equivalent race protection.

### 8.5. SQL Server MERGE Does Not Ignore Errors Either

SQL Server `MERGE` provides `WHEN MATCHED` and `WHEN NOT MATCHED`, and must still satisfy every constraint. Ensure one-to-one source-to-target keys, and manage concurrency, triggers, and version-specific behaviors.

Do not treat `MERGE` as a cure-all for ingestion errors. For simple workloads, transactional `UPDATE` and `INSERT` with clear locking/unique keys are often easier to verify and operate; choose based on DBMS and requirements.

## 9. Why TRY/CATCH Every Error Is Not an UPSERT Strategy

A dangerous pseudocode pattern:

~~~java
try {
    insertProduct(product);
} catch (Exception ignored) {
    // Ignore all errors; assume product already exists.
}
~~~

This snippet hides:

- Truly existing products;
- Negative prices or bad formats;
- Missing vendors;
- Database connection failures;
- Broken SQL after schema upgrades;
- Missing write permissions;
- Deadlocks or timeouts needing retries.

Then the API returns **success** while zero rows were written or existing rows were never updated—a severe operational and data-integrity bug.

### 9.1. Catching Specific Errors Still Requires the Right Business Key

If handling exceptions in application code, PostgreSQL exposes SQLSTATE codes:

| SQLSTATE | Common Error Class | Meaning |
| --- | --- | --- |
| `23505` | `unique_violation` | UNIQUE/PRIMARY KEY constraint violated |
| `23502` | `not_null_violation` | NOT NULL violated |
| `23503` | `foreign_key_violation` | FOREIGN KEY violated |
| `23514` | `check_violation` | CHECK violated |
| `40001` | `serialization_failure` | May require full-transaction retry per policy |
| `40P01` | `deadlock_detected` | May require full-transaction retry per policy |

In PostgreSQL, even `23505` **does not prove** the error came from **`sku`**. It could come from `external_code` or another unique key. If business rules allow skipping only SKU duplicates, inspect the **matching constraint/index name** and request context rather than treating every `23505` as "product already exists".

In most cases, `INSERT ... ON CONFLICT (sku) DO NOTHING` expresses intent far better than trying `INSERT` and catching generic uniqueness exceptions.

### 9.2. Failed PostgreSQL Transactions Need Proper Rollback

In PostgreSQL, once an `INSERT` fails inside a transaction, subsequent statements in that transaction are rejected until you roll back or revert to a savepoint.

Conceptual pattern:

~~~sql
BEGIN;

SAVEPOINT before_insert;

-- Attempt an INSERT that might fail.

-- On error, if client/driver confirms it is an allowed skippable error:
ROLLBACK TO SAVEPOINT before_insert;

-- Continue remaining operations in a valid transaction.
COMMIT;
~~~

`ROLLBACK TO SAVEPOINT` illustrates **error recovery after catching and classifying a failure**; never execute it blindly after a successful INSERT and call it UPSERT.

When `ON CONFLICT` can express the rule directly, avoid deliberately triggering errors and managing savepoints manually. Savepoints remain helpful in row-by-row import flows needing bounded per-row error logging.

### 9.3. Retries Must Be Bounded and Selective

A serialization error or deadlock may warrant retrying the **entire transaction** if the operation is safe to replay. However:

- A `CHECK` violation from a negative price will never pass by retrying the identical payload.
- An `FK` violation from a bad vendor ID needs data correction or ordering fixes, not repeated INSERTs.
- A `UNIQUE` collision may be a valid "create if absent" outcome or a sign of conflicting upstream data.
- Timeouts/disconnects leave commit state **uncertain** to the client; use idempotency keys and reliable status checks before re-issuing commands.

Never write a loop that "catches every exception and retries forever". Retry policies must depend on **error classification and transaction semantics**.

## 10. "Conflict Skipped" and "Success" Are Not a Single State

### 10.1. Three Distinct Outcomes

A create request can result in:

1. **INSERTED:** a new row was created.
2. **SKIPPED_EXISTING:** data stayed unchanged because the key existed and policy allowed skipping.
3. **REJECTED/FAILED:** invalid data or operational failure; reason must be reported.

With `DO UPDATE` UPSERTs, add:

4. **UPDATED:** existing row was updated successfully.
5. **NO_CHANGE:** update branch evaluated, yet `WHERE` was false or no business values changed.

These statuses are vital for audits, APIs, and import pipelines. **Avoid collapsing everything into "success" without counts and reasons.**

### 10.2. PostgreSQL RETURNING Helps Observe Outcomes, Yet Requires Interpretation

~~~sql
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 100.00, 10, 10
)
ON CONFLICT (sku) DO NOTHING
RETURNING product_id, sku;
~~~

If `BK-001` exists, `RETURNING` is empty: zero rows **inserted**. Never interpret that as "zero errors anywhere in the pipeline" without checking the rest of the workflow.

Also avoid expecting contiguous auto-generated IDs: PostgreSQL sequences/identities can consume values even when a conflict triggers `DO NOTHING`, creating normal gaps in the ID sequence.

### 10.3. With Multi-Row INSERT, One Statement Does Not Tell the Whole Story

PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES
    ('BK-001', 'ERP-A1',  'Notebook',     'BOOK', 100, 10, 10),
    ('TL-NEW', 'ERP-NEW', '20cm Ruler',   'TOOL',  15,  5, 20)
ON CONFLICT (sku) DO NOTHING
RETURNING sku;

ROLLBACK;
~~~

From baseline data, `BK-001` is skipped while `TL-NEW` is inserted and returned. The statement returns **one row** in `RETURNING` despite two input rows.

What to reconcile:

~~~text
Input rows:        2
Inserted rows:     1
Skipped by policy: 1
Rejected rows:     0  (for this valid sample data)
~~~

However, if another row failed `CHECK` or `FK`, in PostgreSQL the multi-row INSERT fails atomically as one statement—it does not "insert valid rows and skip bad rows" just because `DO NOTHING` is present.

**Never treat `ON CONFLICT DO NOTHING` as a "best-effort" importer for all errors.**

### 10.4. Need to Return Existing Rows?

`ON CONFLICT DO NOTHING RETURNING` omits skipped existing rows. If the API needs the existing record's ID, you can:

- Query back by SKU after INSERT under appropriate transaction/isolation;
- Use dedicated concurrent-insert handling;
- Or run a real `DO UPDATE` if business logic actually requires updating.

Never run a dummy `DO UPDATE SET x = x` solely to populate `RETURNING` without considering write amplification, triggers, locks, and side effects. Even a "no-op value UPDATE" can have operational impact or audit consequences.

## 11. Idempotency: Duplicate Requests Differ from Duplicate Data

### 11.1. Two Requests with the Same SKU May Not Be Identical

Consider two requests:

~~~json
{
  "sku": "BK-001",
  "productName": "Notebook",
  "unitPrice": 100
}
~~~

and:

~~~json
{
  "sku": "BK-001",
  "productName": "Notebook",
  "unitPrice": 9000
}
~~~

They share SKU yet **differ in critical payload**. If the API uses `ON CONFLICT (sku) DO NOTHING`, the second request gets skipped while the caller might mistakenly believe price 9000 was saved.

There are at least two distinct policies:

- **Create if absent:** if SKU exists, return "already exists" without **claiming the new payload was applied**.
- **Idempotent create request:** if the same idempotency key is resent with **identical payload**, return the prior result; if the same key carries a differing payload, report a request conflict instead of silently dropping it.

### 11.2. Designing Idempotency Keys per Domain

A payment or inventory receiving system can maintain an event table:

~~~sql
CREATE TABLE inventory_events (
    event_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(30) NOT NULL,
    quantity_delta INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Recording an event:

~~~sql
INSERT INTO inventory_events (request_key, sku, quantity_delta)
VALUES ('import-2026-11-14-line-42', 'BK-001', 3)
ON CONFLICT (request_key) DO NOTHING
RETURNING event_id, request_key;
~~~

This detects **redelivered requests**, rather than treating every stock increase on the same SKU as a duplicate. Still, to guarantee a request adjusts inventory once, **recording the event and updating stock** must be coordinated in the same transaction or an architecturally sound exactly-once workflow.

Furthermore, verify the stored `request_key` holds **matching event parameters**; if the same key arrives with a different `quantity_delta`, do not silently pass it off.

### 11.3. Duplicate Key Alone Does Not Prove Identical Data

When `sku` already exists, you may also need to verify:

- Does the product name match?
- Is the vendor right?
- Does `external_code` point to the same entity?
- Is this a retry of the prior request or an independent update?
- Does a version/`updated_at` policy guard against overwrites?

Without clear rules, "skip on duplicate key" is merely a **technical choice**, not automatically a valid business policy.

## 12. Data Imports: Use Staging Instead of IGNORE-ing Errors

### 12.1. Requirements of a Reliable Import Pipeline

Suppose a file has 10,000 products. Success is not merely "the SQL finished", you need to know:

- How many **input** rows?
- How many **valid** rows?
- How many **inserted**?
- How many **updated**?
- How many **matched business-key duplicates**?
- How many **rejected**, and why?
- Which rows lacked a valid vendor?
- Which rows had negative prices or missing SKUs?
- If the batch reruns, do outcomes stay unchanged?

A pipeline running `INSERT IGNORE` and reading inserted counts cannot answer these questions.

### 12.2. Staging Schema Example

PostgreSQL example:

~~~sql
CREATE TABLE staging_product_import (
    batch_id VARCHAR(50) NOT NULL,
    source_line_no INTEGER NOT NULL,
    sku_raw TEXT,
    external_code_raw TEXT,
    product_name_raw TEXT,
    category_raw TEXT,
    price_raw TEXT,
    qty_raw TEXT,
    vendor_raw TEXT,
    PRIMARY KEY (batch_id, source_line_no)
);
~~~

Raw fields are intentionally stored as `TEXT` so **bad rows are preserved for inspection**, rather than failing directly against strict production constraints.

Typical pipeline flow:

~~~text
Source file
    |
    v
Staging: retain batch_id, line number, and raw data
    |
    v
Validate formats, required fields, value domains, vendor mapping
    |
    +-- Invalid → error_rows: batch_id, line_no, reason, raw values
    |
    +-- Valid   → normalized_rows with clean business key
                    |
                    v
              Classify: new / existing / payload conflict
                    |
                    v
              INSERT / UPSERT with explicit target & transaction
                    |
                    v
              Reconcile counts + audit + batch summary
~~~

Each step can use CTEs, temp tables, or ETL tooling. `staging_product_import` here is an illustrative structure, not a complete production pipeline.

### 12.3. Checking Duplicates Inside the Import Batch

~~~sql
SELECT
    batch_id,
    sku_raw,
    COUNT(*) AS occurrences
FROM staging_product_import
WHERE sku_raw IS NOT NULL
GROUP BY batch_id, sku_raw
HAVING COUNT(*) > 1;
~~~

A batch with two rows for the same SKU at differing prices may need to **fail the batch** or pick a winner by timestamp/line number. Never let `ON CONFLICT DO NOTHING` or `MERGE` decide arbitrarily.

### 12.4. Staging Does Not Mean Dropping Target Constraints

Staging captures and explains raw errors, yet loading into `catalog_products` must still enforce `NOT NULL`, `CHECK`, `UNIQUE`, FKs, and transaction integrity. That is the strength of the pattern: **bad data is isolated and explained rather than sneaking past constraints**.

### 12.5. Import Reporting Must Avoid Double-Counting

In systems with retries, **attempt counts** do not equal **new products**. A batch might:

- Process 100 source rows;
- Insert 80 products;
- Skip 15 existing SKUs;
- Reject 5 invalid rows.

These numbers must reconcile against per-row logs. Logging those 15 duplicates as "inserted" or silently dropping the 5 bad rows invalidates the report.

## 13. Transactions, Atomicity, and Row-Level Errors

### 13.1. Multi-Row Statements Are Not Best-Effort by Default

In PostgreSQL:

~~~sql
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES
    ('TL-GOOD', 'ERP-GOOD', 'Ruler',         'TOOL', 15, 3, 20),
    ('TL-BAD',  'ERP-BAD',  'Invalid ruler', 'TOOL', -5, 3, 20)
ON CONFLICT (sku) DO NOTHING;
~~~

does **not** "insert the valid row and quietly skip the negative-price row". `CHECK (unit_price >= 0)` makes the **entire INSERT fail** under PostgreSQL's statement atomicity.

For per-row error isolation, build an explicit **validation and error-classification pipeline** with bounded execution scopes; never treat `ON CONFLICT` as a substitute for validation.

### 13.2. Savepoints for Steps That Can Fail Independently

In row-by-row ingestion workflows, you can:

1. Start a transaction.
2. Create a savepoint before inserting a row.
3. Attempt the insert.
4. On error, classify SQLSTATE, roll back to the savepoint, and log the failure to an audit table.
5. On success, proceed.
6. Commit the batch under defined rules.

This must be coded carefully in the app/driver; never issue further commands after a transaction aborts. For thousands or millions of rows, per-row savepoints carry overhead compared to batch staging validation.

### 13.3. "IGNORE" Changes Error Visibility

With `IGNORE` keywords, databases can emit **warnings** instead of exceptions. If an app only catches exceptions, it may **never notice failures** because no exception was thrown.

Therefore:

- Inspect warnings/diagnostics whenever using mechanisms that downgrade errors.
- Record accepted vs. skipped row counts.
- Treat coerced values as trackable anomalies.
- Classify failures and never ignore connection drops, permission errors, constraints, or schema errors.

## 14. Concurrency Guarantees: Uniqueness Constraints Are Foundational

### 14.1. Check-Then-Insert Alone Cannot Prevent Races

A common pattern:

~~~text
1. SELECT whether sku='BK-NEW' already exists.
2. If absent, INSERT sku='BK-NEW'.
~~~

Two concurrent transactions can both observe absence and both try to insert. Without `UNIQUE(sku)`, duplicates are created; with `UNIQUE`, one transaction blocks or errors/resolves per engine rules.

**Never use application-level existence checks to replace a DBMS UNIQUE constraint.**

### 14.2. PostgreSQL ON CONFLICT Ties Resolution to Constraints

~~~sql
INSERT INTO catalog_products (
    sku, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-RACE', 'Concurrent notebook', 'BOOK',
    100, 2, 10
)
ON CONFLICT (sku) DO NOTHING;
~~~

When two sessions simultaneously insert `BK-RACE`, the unique constraint and `ON CONFLICT` handle the collision inside the database per PostgreSQL semantics, without relying on a preliminary `SELECT`.

Still, if another error occurs (`CHECK`/`FK`), concurrency never allows ignoring that violation, nor does `ON CONFLICT` alter transaction boundaries of broader multi-step workflows.

### 14.3. MERGE and SELECT-Then-INSERT Require Separate Concurrency Evaluation

Do not assume every DBMS's `MERGE` resists races like PostgreSQL `ON CONFLICT`. Check isolation/locking and unique constraints. For retryable transactions, design **idempotency keys** so retries never double-credit or double-deduct.

### 14.4. Do Not Infer Results From Contiguous Identity IDs

An attempted INSERT skipped due to a unique conflict can still consume a sequence/identity value depending on DBMS. IDs like 101, 103, 108 do not prove lost records or lost requests. Audit using **event tables, request IDs, and execution status**, never gaps in generated IDs.

## 15. Choosing the Right Mechanism for Each Requirement

| Requirement | Suitable Technique | Caveats |
| --- | --- | --- |
| Create product if SKU absent; leave untouched if present | PostgreSQL `ON CONFLICT (sku) DO NOTHING` or SQLite UPSERT equivalent | Report "already exists" on conflict rather than claiming inserted |
| Update price if SKU already exists | `ON CONFLICT (sku) DO UPDATE` or MySQL `ON DUPLICATE KEY UPDATE` | Constraints still apply; multiple MySQL UNIQUEs carry collision risks |
| Bulk insert and report bad rows | Staging + validation + error reporting | Never use IGNORE as validation |
| Safely retry the same create request | Idempotency key + UNIQUE + payload check | Duplicate SKU does not guarantee identical request |
| Multi-branch source/target sync | `MERGE` on supporting engines | Source must be clean and unique; does not mask errors |
| Import CSV and pinpoint invalid lines | Staging/raw data + error rows table | Never swallow NULL/FK/CHECK |
| Skip conflict on one specific unique constraint only | Explicit conflict target where supported | Catching generic unique errors is insufficient |
| Isolate errors per individual row | Validation or savepoint/transaction orchestration | Keep audit and error states accurate |
| Unsure if prior command committed | Look up by request key and return stored outcome | Blind retries can multiply side effects |

### 15.1. When Is DO NOTHING a Good Choice?

`DO NOTHING` fits when:

- Records are identified by a clear unique key;
- Existing presence already satisfies business intent;
- The incoming record should not overwrite existing data;
- The app distinguishes "created" from "already existed";
- All other errors **still surface loudly**.

### 15.2. When Does DO UPDATE Require Extra Care?

`DO UPDATE` fits when syncing fields by explicit rules. First answer:

- Which columns may be overwritten?
- Are incoming values validated?
- Do version/timestamp checks prevent stale overwrites?
- Is the update replacement or accumulation?
- Are there triggers, audits, or `updated_at` updates?
- With multiple unique keys, can we reliably target the right entity?

### 15.3. When Should You Reject Instead of Skipping?

If two systems send the same `sku` with conflicting vendor, price, or ERP code, `DO NOTHING` hides a serious sync discrepancy. Without an explicit reconciliation rule, **returning a conflict and requiring resolution** is safer than skipping or overwriting.

## 16. Common Misconceptions

| Misconception | Consequence | Reality |
| --- | --- | --- |
| "`ON CONFLICT DO NOTHING` ignores all errors." | Conflates uniqueness with CHECK/FK/NOT NULL | PostgreSQL `ON CONFLICT` handles matching conflict arbiters only |
| "Omitting the conflict target is always safer." | Can skip unrelated unique collisions like external_code | Specify `ON CONFLICT (sku)` when only SKU skips are allowed |
| "Duplicate SKU means identical payload." | Drops updates or masks conflicts | Compare content / enforce idempotency |
| "UPSERT is always idempotent." | `stock_qty = old + incoming` double-counts on retry | Use dedicated event/request keys |
| "`DO UPDATE` avoids constraint errors." | UPDATE can still violate CHECK/UNIQUE/FK | Keep constraints and validate |
| "MySQL INSERT IGNORE skips only duplicate keys." | Can downgrade or coerce other errors | Check warnings and verify rows |
| "MySQL INSERT IGNORE never fails." | Fatal errors can still occur | Never treat IGNORE as catch-all |
| "SQLite OR IGNORE equals UPSERT DO NOTHING." | OR IGNORE covers NOT NULL/CHECK too | Use conflict targets for uniqueness |
| "SQLite OR IGNORE skips FK errors too." | FK violations still ABORT | Enable FK enforcement and handle properly |
| "REPLACE edits only supplied columns." | Deletes and reinserts, altering IDs/FKs | Use `DO UPDATE` for selective updates |
| "MERGE never hits duplicate key errors." | Races or duplicate sources still fail | Use UNIQUE + transactions + clean sources |
| "Catching `23505` always means duplicate SKU." | Could be `external_code` collision | Inspect constraint name |
| "Empty RETURNING = saved successfully." | Zero rows may have been inserted or updated | Separate inserted/skipped/no_change |
| "Multi-row DO NOTHING skips bad rows too." | Statement fails atomically on CHECK/FK | Validate in staging |
| "SELECT absent then INSERT is race-safe." | Two sessions race between SELECT and INSERT | Use UNIQUE + conflict handling/locking |
| "ID gaps prove lost data." | Misinterprets sequence/identity behavior | Audit via request/event tables |
| "Retrying every error fixes everything." | Infinite loops or multiplied side effects | Classify errors, bound retries, enforce idempotency |

## 17. Practice Exercises with Answers

Exercises 1–9 use the PostgreSQL `vendors` and `catalog_products` schema from section 3. Seed data has `BK-001`, `PN-002`, and `HD-003`. When running multiple INSERT exercises, wrap in transactions with `ROLLBACK` or reset sample rows. Error-demonstrating snippets should only run in isolated test sessions.

### Exercise 1 — Skip Only Duplicate SKU

Write SQL to add a product while **skipping only if `sku` already exists**; other errors must fail.

**Answer:**

~~~sql
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 100.00, 10, 10
)
ON CONFLICT (sku) DO NOTHING;
~~~

Never drop the conflict target if business rules allow skipping only on SKU.

### Exercise 2 — external_code Collision vs. SKU Collision

Given a new `sku='BK-NEW'` reusing `external_code='ERP-A1'`, what does `ON CONFLICT (sku) DO NOTHING` do?

**Answer:** raises a **duplicate key error on `external_code`**. Conflict target `sku` does not cover the `external_code` unique constraint.

Dropping the target to `ON CONFLICT DO NOTHING` would skip the row due to `external_code`. That is why you must name the exact key allowed to conflict.

### Exercise 3 — DO NOTHING and CHECK

An INSERT has `unit_price = -2`, new SKU, and `ON CONFLICT (sku) DO NOTHING`. Does it insert the row?

**Answer:** no. In PostgreSQL, `CHECK (unit_price >= 0)` is violated so the statement **errors**, rather than "skipping a conflict". A negative price is not a duplicate key.

### Exercise 4 — DO NOTHING and FK

An INSERT has a new SKU and valid price, yet `vendor_id=999` does not exist. Does `DO NOTHING` hide the error?

**Answer:** no. `FOREIGN KEY` still enforces referential integrity; fix vendor mapping or create the vendor validly.

### Exercise 5 — Is Accumulative UPSERT Idempotent?

Initially `BK-001` has stock 10. Run twice an UPSERT with:

~~~sql
ON CONFLICT (sku)
DO UPDATE SET
    stock_qty = catalog_products.stock_qty
                + EXCLUDED.stock_qty
~~~

sending `stock_qty=3` each time. What is stock after two runs?

**Answer:** if both runs succeed, stock becomes **16** (10 + 3 + 3), not 13. Accumulation is not idempotent under retries. Use unique receiving event IDs or non-multiplying designs.

### Exercise 6 — Should MySQL INSERT IGNORE Import Arbitrary CSVs?

Someone suggests using `INSERT IGNORE` so "no errors occur during import", without reading warnings. Evaluate.

**Answer:** bad idea. `INSERT IGNORE` converts some errors into warnings, drops rows, or coerces values depending on version/SQL mode. It **does not fix all errors** and masks corrupted data. Use staging, validation, warning checks, and row reconciliation.

### Exercise 7 — SQLite OR IGNORE vs. UPSERT

If `product_name` is `NOT NULL` and input sends `NULL`, compare SQLite's:

~~~sql
INSERT OR IGNORE INTO catalog_products (...)
VALUES (...);
~~~

and:

~~~sql
INSERT INTO catalog_products (...)
VALUES (...)
ON CONFLICT(sku) DO NOTHING;
~~~

**Answer:** `OR IGNORE` skips the row violating NOT NULL per SQLite rules; UPSERT `ON CONFLICT(sku) DO NOTHING` does not cover NOT NULL and throws an error. The `...` ellipses are placeholders, not runnable SQL.

### Exercise 8 — RETURNING with DO NOTHING

In PostgreSQL, insert existing `BK-001` with `ON CONFLICT (sku) DO NOTHING RETURNING sku`. How many rows return?

**Answer:** **0 rows**, because no new row was inserted. Distinguish this from "inserted successfully"; the app can report an already-exists status.

### Exercise 9 — UPSERT Updating Price Without Overwriting Name

Write PostgreSQL SQL that updates only `unit_price` and timestamp on duplicate SKU, while inserting full data if absent.

**Answer:**

~~~sql
INSERT INTO catalog_products (
    sku, external_code, product_name, category_code,
    unit_price, stock_qty, vendor_id
)
VALUES (
    'BK-001', 'ERP-A1', 'Notebook',
    'BOOK', 120.00, 10, 10
)
ON CONFLICT (sku)
DO UPDATE SET
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP
RETURNING sku, product_name, unit_price;
~~~

The UPDATE branch omits `product_name`, leaving the stored name intact (barring external triggers).

### Exercise 10 — MERGE with Duplicate Source

A MERGE source has two rows with the same SKU, both matching one target row. Should you expect MERGE to pick the last row automatically?

**Answer:** no. Many DBMSs throw an error when one target row is updated multiple times or follow differing rules. Normalize the source to one row per key with explicit precedence before MERGE.

### Exercise 11 — Is SQLSTATE 23505 Enough?

PostgreSQL returns `23505` on a failed INSERT. Can you conclude immediately that the SKU already exists?

**Answer:** not yet. The table has both `UNIQUE(sku)` and `UNIQUE(external_code)`; the error could come from either constraint. Check the constraint name, or use `ON CONFLICT (sku)` when only SKU conflicts should be handled.

### Exercise 12 — Transaction After Failure

In PostgreSQL, an INSERT fails inside a transaction. The app keeps executing another INSERT in the same transaction without rolling back. What happens?

**Answer:** the transaction is in an aborted state; subsequent statements are rejected until you `ROLLBACK` or roll back to an earlier savepoint. Never swallow exceptions assuming the transaction stayed healthy.

### Exercise 13 — Duplicate Request vs. Duplicate SKU?

Two requests share the same SKU yet carry different prices. Should the second automatically be treated as a valid retry?

**Answer:** no. Duplicate SKU only means the same business key; payloads conflict. Require a request/idempotency key, verify matching payloads, or return an explicit conflict error.

### Exercise 14 — Batch Reconciliation

A batch has 100 rows: 75 inserted, 20 skipped due to existing SKU, 5 rejected for invalid data. Should the API report "100 succeeded" or break down outcomes?

**Answer:** report **100 rows processed**, comprising **75 inserted, 20 skipped_existing, 5 rejected**, with per-row error details for the 5 rejections. Never equate "processed" with "inserted".

### Exercise 15 — REPLACE vs. DO UPDATE?

A table has `created_at` and incoming FKs referencing products. A developer wants to update prices without deleting rows. Should they use MySQL `REPLACE` or SQLite `OR REPLACE`?

**Answer:** do not pick it by default. Replace mechanisms delete and reinsert rows, altering IDs/defaults and impacting FKs/triggers. Use dialect-appropriate `DO UPDATE` UPSERT or targeted `UPDATE` to preserve row identity.

### Exercise 16 — Auditing Inventory Ingestion Policy

An event receiving 5 units retries three times due to timeouts. Which design is safer: UPSERT adding 5 every run, or storing a unique `request_key` and applying the delta once?

**Answer:** storing a **unique `request_key`**, verifying identical payload, and wrapping event logging + stock update in one transaction is far safer. Per-SKU accumulative UPSERTs risk adding 15 instead of 5.

### Exercise 17 — Tool Selection

Pick the right solution for each case:

1. Skip only existing SKUs while surfacing all other errors.
2. Insert or update by key in PostgreSQL.
3. Load a file with many malformed lines and report each line's error.
4. Match source and target tables with multiple action branches.
5. Replay the same payment event without double-charging.

**Suggested answers:**

1. `ON CONFLICT (sku) DO NOTHING`.
2. `ON CONFLICT (sku) DO UPDATE` with explicit update predicates.
3. Staging + validation + error reporting, never IGNORE as validation.
4. `MERGE` on supporting DBMSs, verifying uniqueness and concurrency.
5. Idempotency key + transaction + processed-state check.

## 18. Pre-Deployment Checklist

Before putting UPSERT, MERGE, or conflict-handling INSERTs into production, verify:

1. **Which key identifies the record?** SKU, external ID, email, or request key?
2. **Which conflicts may be skipped?** One specific unique key or all uniqueness conflicts?
3. **On key collision, should we update?** If so, which columns?
4. **How are bad values handled?** Are NOT NULL, CHECK, FK, and type errors still surfaced?
5. **Are there multiple UNIQUE constraints?** Could one row collide with two distinct entities?
6. **Do retried payloads match the original?** How do you catch same-key payload mismatches?
7. **Is `DO UPDATE` idempotent?** Could accumulation double-count?
8. **Is MERGE's source unique per key?** Could multiple source rows hit one target row?
9. **How are transactions and concurrency protected?** UNIQUE constraints, isolation, locking, retries?
10. **Which errors are retried vs. rejected?** Are retry counts bounded?
11. **Are warnings ever hidden?** Especially with `IGNORE` in MySQL/SQLite.
12. **How do you track what was written?** `RETURNING`, row counts, audit/event logs.
13. **On batch errors, is atomic rollback or per-row isolation required?** Do you need staging and error tables?
14. **Do API responses distinguish inserted, updated, skipped, and rejected?**
15. **Do your exact DBMS version and dialect match the syntax and semantics used?**

## 19. Summary

**Conflict handling** is a well-scoped decision: when two operations try to write the same **uniquely constrained key**, the system chooses to **skip**, **update**, or **report a conflict**. It does **not** turn bad data types, `NOT NULL`, `CHECK`, or `FOREIGN KEY` violations, connection drops, or transaction errors into successes.

In PostgreSQL, `ON CONFLICT (sku) DO NOTHING` clearly limits skipping to SKU duplicates; `DO UPDATE` handles updates while enforcing all constraints. MySQL `INSERT IGNORE` and SQLite `INSERT OR IGNORE` carry broader scopes that can suppress or downgrade **errors beyond duplicate keys**, requiring close tracking of warnings and outcomes. `MERGE` expresses matched/unmatched branches, yet never replaces data constraints, single-row-per-key source hygiene, or concurrency safeguards.

A reliable system **reports accurate outcome categories**: inserted, updated, skipped as existing, unchanged, or failed due to invalid data. Under retries, pair operations with **idempotency keys and payload checks** so inventory or payments are never applied twice.

**Core principle:** ignore only **business-authorized key conflicts**, never **arbitrary errors just to keep a statement moving**. Detecting and explaining bad data matters just as much as handling duplicates.
