# Distinguishing Insert, Update, and Skip Operations

When importing a product catalog from an external system, not every row needs to be inserted into the database. A product code that **does not exist yet** needs to be **inserted**; a code that **already exists with newer data** needs to be **updated**; a code that **already holds identical data or comes from an older source payload** should be **skipped**. Sometimes a trickier case appears: two records share the **same version** yet differ in content—these must not overwrite blindly, and instead require **conflict review**.

That is the core problem of **Upsert** (*insert or update*) and **MERGE**. Distinguish two layers:

1. **Business rules:** when do we decide `INSERT`, `UPDATE`, `SKIP`, or route to data review?
2. **SQL mechanisms:** using `INSERT ... ON CONFLICT`, `MERGE`, conditional `UPDATE`/`INSERT`, or equivalent techniques to implement that decision reliably.

A statement "running successfully" does not mean every source row was updated: some rows may have been **intentionally skipped**. Conversely, using an upsert mechanism **without an update guard** can overwrite newer data with stale data.

This lesson belongs to **Database SQL → Upsert and MERGE**. Primary examples use **PostgreSQL**; the final sections explain differences among PostgreSQL, SQLite, MySQL, SQL Server, and Oracle Database.

## 1. Three Core Actions and One State Requiring Review

Suppose each product is identified by a stable `sku`. The internal system has table `catalog`, while the incoming batch has table `incoming`.

~~~text
                      One INCOMING row
                             |
                             v
               Does SKU already exist in CATALOG?
                       /             \
                     No              Yes
                      |               |
                      v               v
                   INSERT      Compare source version
                                     |
                 +-------------------+------------------+
                 |                   |                  |
               Newer               Older              Equal
                 |                   |                  |
                 v                   v                  v
               UPDATE            SKIP_STALE       Compare content
                                                    /      \
                                                Same      Different
                                                  |          |
                                                  v          v
                                             SKIP_DUPLICATE  REVIEW
~~~

This is an **illustrative policy**, not a built-in SQL default. Specifically, this lesson defines:

| Scenario | Action | Meaning |
| --- | --- | --- |
| `sku` not yet in target table | **INSERT** | Create a new product record |
| `sku` exists, source `source_version` **greater** than target | **UPDATE** | Replace information with newer version |
| `sku` exists, source version **smaller** | **SKIP_STALE** | Do not overwrite with outdated data |
| `sku` exists, **equal** version, identical attributes | **SKIP_DUPLICATE** | Skip retransmission of identical data |
| `sku` exists, **equal** version but differing attributes | **REVIEW_CONFLICT** | Anomaly: same version yet mismatched content |

If the source version is higher while price, stock, and name happen to stay identical, this policy still treats it as an **UPDATE** to record the new `source_version`. That updates **version metadata**, not necessarily business values like price or stock.

**Distinguish "SKIP" from "error":** skipping stale or duplicate data can be a **policy-compliant success**. By contrast, `REVIEW_CONFLICT` requires a business decision and should not automatically pass as valid duplicate data.

## 2. A Unique Key Is Needed Before Talking About Upsert

Upsert must answer **"which target row corresponds to this source row?"** In this lesson, the answer is the `sku` column.

If a table allows multiple rows with the same `sku`, "update this product" becomes ambiguous. Therefore, the schema requires a constraint enforcing identity, such as:

~~~sql
sku VARCHAR(20) PRIMARY KEY
~~~

or, if the table uses a separate surrogate key:

~~~sql
sku VARCHAR(20) NOT NULL UNIQUE
~~~

These two declarations differ in key design, yet both enforce that `sku` is unique and non-`NULL` as declared above.

### 2.1. The Matching Key Must Reflect Real Business Scope

If two companies (*tenants*) both have product `PEN`, a single `sku` cannot uniquely identify records in a shared system. The key may need to be **`(tenant_id, sku)`**:

~~~sql
-- Illustrative example, not executed against the lesson's sample tables:
CREATE TABLE tenant_catalog (
    tenant_id INTEGER NOT NULL,
    sku VARCHAR(20) NOT NULL,
    product_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);
~~~

Then upsert must resolve conflicts on **both columns together**, not `sku` alone. Defining **which row counts as "already existing"** starts with key design, not with the `MERGE` or `ON CONFLICT` keyword.

### 2.2. Do Not Use Product Name as a Key If Names Can Change

A name can change from "Ballpoint pen" to "Blue ballpoint pen" while remaining the exact same product. Upserting on `product_name` would **mistakenly insert a new product** instead of updating the name. Use a durable business key or immutable system-managed identifier.

## 3. Hands-On Data: Current Catalog and New Import Batch

We create two PostgreSQL tables:

- `lab_up290_catalog`: **target table**, storing the saved catalog.
- `lab_up290_incoming`: **staging/source table**, holding one batch ready to sync.

Run the setup snippet **once in a dedicated practice database** without conflicting table names. The `UPDATE`, `INSERT`, and `MERGE` examples below are wrapped in `BEGIN ... ROLLBACK` so initial data stays intact after each test.

### 3.1. Target Table

~~~sql
CREATE TABLE lab_up290_catalog (
    sku VARCHAR(20) PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    stock_qty INTEGER NOT NULL
        CHECK (stock_qty >= 0),
    source_version INTEGER NOT NULL
        CHECK (source_version > 0),
    updated_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lab_up290_catalog
    (sku, product_name, unit_price, stock_qty, source_version)
VALUES
    ('PEN',   'Blue ballpoint pen',  12000.00, 10, 3),
    ('NOTE',  'Notebook',            35000.00,  8, 2),
    ('MOUSE', 'Wired mouse',        170000.00,  4, 5),
    ('BAG',   'Backpack',           300000.00,  3, 2),
    ('USB',   'USB 32 GB',           80000.00,  6, 2),
    ('BOOK',  'SQL Book',            95000.00, 12, 4);
~~~

`source_version` is the **source version number of the product record**, assumed to increase per `sku`. It is neither the number of SQL executions nor a global batch ID.

### 3.2. Incoming Sync Batch Table

~~~sql
CREATE TABLE lab_up290_incoming (
    sku VARCHAR(20) PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    stock_qty INTEGER NOT NULL
        CHECK (stock_qty >= 0),
    source_version INTEGER NOT NULL
        CHECK (source_version > 0)
);

INSERT INTO lab_up290_incoming
    (sku, product_name, unit_price, stock_qty, source_version)
VALUES
    ('PEN',   'Blue ballpoint pen',  12500.00, 15, 4),
    ('NOTE',  'Notebook',            35000.00,  8, 2),
    ('MOUSE', 'Wired mouse',        160000.00,  6, 4),
    ('BAG',   'Backpack',           300000.00,  3, 2),
    ('USB',   'USB 32 GB',           85000.00,  7, 3),
    ('KEY',   'Keyboard',           240000.00,  5, 1),
    ('PAD',   'Mouse pad',           45000.00,  9, 1);
~~~

**The target set has 6 products**, while **the source batch has 7 rows**. The source table has `PRIMARY KEY(sku)`, so within **this batch** each SKU appears **at most once**. That is an essential condition for set-based upserts without multiple source rows fighting over one target key.

Inspect the data:

~~~sql
SELECT sku, product_name, unit_price, stock_qty, source_version
FROM lab_up290_catalog
ORDER BY sku;

SELECT sku, product_name, unit_price, stock_qty, source_version
FROM lab_up290_incoming
ORDER BY sku;
~~~

| SKU | Target: price | Target: stock | Target: version | Source: price | Source: stock | Source: version |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BAG | 300000 | 3 | 2 | 300000 | 3 | 2 |
| BOOK | 95000 | 12 | 4 | — | — | — |
| KEY | — | — | — | 240000 | 5 | 1 |
| MOUSE | 170000 | 4 | 5 | 160000 | 6 | 4 |
| NOTE | 35000 | 8 | 2 | 35000 | 8 | 2 |
| PAD | — | — | — | 45000 | 9 | 1 |
| PEN | 12000 | 10 | 3 | 12500 | 15 | 4 |
| USB | 80000 | 6 | 2 | 85000 | 7 | 3 |

The **—** dash means **no row exists** in that table, not a row holding `NULL`.

### 3.3. Expected Outcome Under This Lesson's Policy

| Source SKU | Outcome | Reason |
| --- | --- | --- |
| KEY | **INSERT** | Not yet in target |
| PAD | **INSERT** | Not yet in target |
| PEN | **UPDATE** | Version 4 is newer than 3 |
| USB | **UPDATE** | Version 3 is newer than 2 |
| NOTE | **SKIP_DUPLICATE** | Same version 2, identical content |
| BAG | **SKIP_DUPLICATE** | Same version 2, identical content |
| MOUSE | **SKIP_STALE** | Version 4 is older than version 5 |

Product **BOOK** is absent from the incoming batch. Because our policy **syncs only the rows sent by the source**, BOOK is **neither deleted nor updated** solely for missing this batch.

Total: **2 INSERT + 2 UPDATE + 3 SKIP = 7 source rows**. After a successful sync, the target table holds **8 products** due to two newly added SKUs. In this dataset, no rows fall into `REVIEW_CONFLICT`; we will examine how to detect that anomaly shortly.

## 4. Pre-Write Classification: SELECT + LEFT JOIN + CASE

Before running a write statement, you can **preview actions** with a read-only query. This also clarifies business policy independently of `ON CONFLICT` or `MERGE` syntax.

~~~sql
SELECT
    i.sku,
    c.source_version AS stored_version,
    i.source_version AS incoming_version,
    c.unit_price AS stored_price,
    i.unit_price AS incoming_price,
    CASE
        WHEN c.sku IS NULL THEN 'INSERT'
        WHEN i.source_version > c.source_version THEN 'UPDATE'
        WHEN i.source_version < c.source_version THEN 'SKIP_STALE'
        WHEN ROW(
            i.product_name, i.unit_price, i.stock_qty
        ) IS NOT DISTINCT FROM ROW(
            c.product_name, c.unit_price, c.stock_qty
        ) THEN 'SKIP_DUPLICATE'
        ELSE 'REVIEW_CONFLICT'
    END AS proposed_action
FROM lab_up290_incoming AS i
LEFT JOIN lab_up290_catalog AS c
    ON c.sku = i.sku
ORDER BY i.sku;
~~~

Result ordered by SKU:

| sku | stored_version | incoming_version | proposed_action |
| --- | ---: | ---: | --- |
| BAG | 2 | 2 | SKIP_DUPLICATE |
| KEY | `NULL` | 1 | INSERT |
| MOUSE | 5 | 4 | SKIP_STALE |
| NOTE | 2 | 2 | SKIP_DUPLICATE |
| PAD | `NULL` | 1 | INSERT |
| PEN | 3 | 4 | UPDATE |
| USB | 2 | 3 | UPDATE |

### 4.1. Why LEFT JOIN From Source?

The incoming batch is the set needing **row-by-row classification**. So start from `incoming AS i` and `LEFT JOIN` to target. When no target row exists, columns from `c` become `NULL`; since `c.sku` is a primary key **never `NULL` on real rows**, `c.sku IS NULL` identifies rows needing INSERT.

Using `INNER JOIN` from the start would cause new SKUs `KEY` and `PAD` to **vanish from the result**, hiding the rows to insert.

### 4.2. Why Compare Content Using IS NOT DISTINCT FROM?

In PostgreSQL, `IS NOT DISTINCT FROM` tests equivalence **including `NULL`**:

- Two equal values → TRUE.
- Both values `NULL` → TRUE.
- One `NULL`, one non-`NULL` → FALSE.
- Two differing values → FALSE.

In the sample table, the compared attributes are `NOT NULL`, yet this idiom pays off when the schema expands to nullable columns such as descriptions, notes, or delivery dates.

The expression:

~~~sql
ROW(i.product_name, i.unit_price, i.stock_qty)
IS NOT DISTINCT FROM
ROW(c.product_name, c.unit_price, c.stock_qty)
~~~

compares three attributes **positionally**, independent of column names. It is clean in PostgreSQL when checking for "identical content". To check a single column, write `i.unit_price IS NOT DISTINCT FROM c.unit_price`.

### 4.3. Same Version With Differing Content

Suppose an incoming `NOTE` row carries **version 2** matching target, yet its price is **37000** instead of 35000. By policy, this must **not be treated as a newer version**, nor is it a valid duplicate retransmission. It is `REVIEW_CONFLICT`.

Query to detect anomalies:

~~~sql
SELECT
    i.sku,
    c.source_version,
    c.product_name AS stored_name,
    i.product_name AS incoming_name,
    c.unit_price AS stored_price,
    i.unit_price AS incoming_price,
    c.stock_qty AS stored_stock,
    i.stock_qty AS incoming_stock
FROM lab_up290_incoming AS i
JOIN lab_up290_catalog AS c
    ON c.sku = i.sku
WHERE i.source_version = c.source_version
  AND ROW(
      i.product_name, i.unit_price, i.stock_qty
  ) IS DISTINCT FROM ROW(
      c.product_name, c.unit_price, c.stock_qty
  )
ORDER BY i.sku;
~~~

**On the sample data, the result is empty.** If rows appear, the sync pipeline should route them to review or **halt the batch** per business rules. Plain `ON CONFLICT ... WHERE incoming_version > current_version` simply skips equal-version rows **without reporting that content diverged**.

### 4.4. Counting Rows by Action

~~~sql
WITH decisions AS (
    SELECT
        i.sku,
        CASE
            WHEN c.sku IS NULL THEN 'INSERT'
            WHEN i.source_version > c.source_version THEN 'UPDATE'
            WHEN i.source_version < c.source_version THEN 'SKIP_STALE'
            WHEN ROW(
                i.product_name, i.unit_price, i.stock_qty
            ) IS NOT DISTINCT FROM ROW(
                c.product_name, c.unit_price, c.stock_qty
            ) THEN 'SKIP_DUPLICATE'
            ELSE 'REVIEW_CONFLICT'
        END AS action_name
    FROM lab_up290_incoming AS i
    LEFT JOIN lab_up290_catalog AS c
        ON c.sku = i.sku
)
SELECT action_name, COUNT(*) AS row_count
FROM decisions
GROUP BY action_name
ORDER BY action_name;
~~~

| action_name | row_count |
| --- | ---: |
| INSERT | 2 |
| SKIP_DUPLICATE | 2 |
| SKIP_STALE | 1 |
| UPDATE | 2 |

This is an **estimated breakdown based on the snapshot at SELECT time**; it does not prove subsequent write commands executed those exact four actions if data changes concurrently. For accurate audits, record **actual outcomes** inside the transaction workflow.

## 5. Plain INSERT and Why Duplicate Keys Error

When `sku` is absent from the target table, a normal `INSERT` works:

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'KEY', 'Keyboard', 240000.00, 5, 1
)
RETURNING sku, source_version;

ROLLBACK;
~~~

Inside the transaction, this inserts one `KEY` row. After `ROLLBACK`, the new record **is not retained**, so later upsert examples still treat `KEY` as new.

Conversely:

~~~sql
-- DO NOT RUN as a valid insert on baseline data:
INSERT INTO lab_up290_catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
);
~~~

`PEN` already exists and `sku` is `PRIMARY KEY`. A plain `INSERT` triggers a *unique violation*; PostgreSQL **does not automatically convert it to an UPDATE** merely because other attributes have new values.

Upsert supplies **a policy for handling key conflicts**, without altering the meaning of `PRIMARY KEY`.

## 6. INSERT ... ON CONFLICT DO NOTHING: Skip If Already Present

PostgreSQL supports:

~~~sql
INSERT INTO table_name (key_col, col_1, col_2)
VALUES (key_value, value_1, value_2)
ON CONFLICT (key_col) DO NOTHING;
~~~

When a conflict occurs on `key_col`, the statement **does not update the existing row**. It simply **skips inserting that new row**.

### 6.1. Trying an Existing SKU

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO NOTHING
RETURNING sku, unit_price, source_version;

ROLLBACK;
~~~

On baseline data, `RETURNING` **returns zero rows**. `PEN` already exists, so insertion is skipped; price remains **12000** and version stays **3**.

This is a **SKIP due to duplicate key**, not an **UPDATE with newer data**. If the business goal is adopting the source's newer price, `DO NOTHING` does not meet the requirement.

### 6.2. The Same DO NOTHING with a New SKU

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'KEY', 'Keyboard', 240000.00, 5, 1
)
ON CONFLICT (sku) DO NOTHING
RETURNING sku, unit_price, source_version;

ROLLBACK;
~~~

Here `KEY` does not exist yet, so the statement **INSERTs** and `RETURNING` returns one row. The policy of `DO NOTHING` is:

~~~text
No key conflict  -> INSERT
Key conflict     -> SKIP (ignores version, no UPDATE)
~~~

This fits "insert only if absent" workloads like recording unique event IDs, **but is unsuitable** when newer updates must be applied.

### 6.3. DO NOTHING Does Not Ignore Every Error Type

`ON CONFLICT (sku) DO NOTHING` handles conflicts only on the **specified key/constraint**. It does not turn negative prices, type mismatches, `NOT NULL` violations, or foreign key errors into valid data.

PostgreSQL also permits targetless `ON CONFLICT DO NOTHING` in certain contexts; do not abuse that convenience to **hide the fact that an import violates another unique constraint** the business cares about.

**Intentional SKIP** must follow an explicit policy, not "silently swallow all errors".

## 7. ON CONFLICT DO UPDATE: Insert New or Update Existing Rows

Common PostgreSQL syntax:

~~~sql
INSERT INTO target_table AS t (
    business_key, value_col, source_version
)
VALUES (
    key_value, value_value, version_value
)
ON CONFLICT (business_key) DO UPDATE
SET
    value_col = EXCLUDED.value_col,
    source_version = EXCLUDED.source_version;
~~~

`EXCLUDED` is a special alias inside `ON CONFLICT DO UPDATE` representing the **row proposed for insertion** that encountered a conflict. It is **not** a separate stored table.

Comparing both sides:

| Expression | Meaning |
| --- | --- |
| `t.unit_price` | **Stored** price on the conflicting target row |
| `EXCLUDED.unit_price` | **Proposed** price from `VALUES` or `SELECT` |
| `t.source_version` | Stored version |
| `EXCLUDED.source_version` | Incoming source version |

### 7.1. Updating SKU PEN with a Newer Version

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO UPDATE
SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku, unit_price, stock_qty, source_version;

ROLLBACK;
~~~

In baseline data, `PEN` has version **3**, while the proposed row has version **4**. Because `4 > 3` is TRUE, PostgreSQL runs the **UPDATE** branch:

| sku | unit_price | stock_qty | source_version |
| --- | ---: | ---: | ---: |
| PEN | 12500.00 | 15 | 4 |

### 7.2. Skipping an Older Source with the Same Upsert

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'MOUSE', 'Wired mouse', 160000.00, 6, 4
)
ON CONFLICT (sku) DO UPDATE
SET
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku, unit_price, source_version;

ROLLBACK;
~~~

`MOUSE` currently has version **5**, while source sends **4**. `4 > 5` is FALSE so **no UPDATE occurs**. `RETURNING` yields zero rows; stored price remains **170000** and version stays **5**.

Thus, the conditional SQL implements:

~~~text
SKU absent             -> INSERT
SKU present and newer  -> UPDATE
SKU present, not newer -> SKIP
~~~

The `WHERE` inside the **`DO UPDATE` branch** only decides **whether to update the matched row**. When false, the row is neither inserted as a second copy nor modified. That is **SKIP**, not "go back and try INSERT".

### 7.3. Skipping Duplicate Version and Content

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'NOTE', 'Notebook', 35000.00, 8, 2
)
ON CONFLICT (sku) DO UPDATE
SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku;

ROLLBACK;
~~~

`NOTE` has version **2** on both sides; `WHERE` evaluates false, performing **SKIP_DUPLICATE** on the sample data. Note, however, that this SQL also **skips a row with the same version yet different content**. To enforce the `REVIEW_CONFLICT` policy, run the **conflict check** from section 4.3 before accepting the batch.

### 7.4. Key Elements in DO UPDATE

- `ON CONFLICT (sku)`: specifies the **unique key/constraint** used to detect conflicts.
- `DO UPDATE SET ...`: replaces values on the **existing target row** without adding a new row.
- `EXCLUDED.column`: value **proposed for insertion**.
- `WHERE EXCLUDED.source_version > c.source_version`: updates **only when the incoming source version is newer**.
- `RETURNING ...`: returns rows **actually inserted or updated**; skipped rows are omitted.

In PostgreSQL, the **left-hand side** of `SET` takes **unaliased target column names** (e.g., `unit_price = ...`), while the right-hand side can reference `EXCLUDED` and the target alias `c`.

## 8. Upserting an Entire Source Batch via INSERT ... SELECT ... ON CONFLICT

So far each example handled one SKU. In real imports, a batch contains many rows. PostgreSQL lets `INSERT` source from a `SELECT`:

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
SELECT
    i.sku,
    i.product_name,
    i.unit_price,
    i.stock_qty,
    i.source_version
FROM lab_up290_incoming AS i
WHERE TRUE
ON CONFLICT (sku) DO UPDATE
SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_version > c.source_version
RETURNING
    sku,
    product_name,
    unit_price,
    stock_qty,
    source_version;

SELECT
    sku,
    product_name,
    unit_price,
    stock_qty,
    source_version
FROM lab_up290_catalog
ORDER BY sku;

ROLLBACK;
~~~

**Why include `WHERE TRUE` in `SELECT`?** In PostgreSQL, combining `INSERT ... SELECT` with `ON CONFLICT` can benefit from an explicit `WHERE` on `SELECT` to prevent the parser from confusing `ON` with a join clause. `WHERE TRUE` filters out zero rows; it merely makes the syntactic boundary unambiguous—a compatibility tip recommended by PostgreSQL.

### 8.1. Rows Actually Inserted or Updated

`RETURNING` yields **4 rows**:

| sku | Actual outcome | unit_price | stock_qty | source_version |
| --- | --- | ---: | ---: | ---: |
| KEY | INSERT | 240000.00 | 5 | 1 |
| PAD | INSERT | 45000.00 | 9 | 1 |
| PEN | UPDATE | 12500.00 | 15 | 4 |
| USB | UPDATE | 85000.00 | 7 | 3 |

Actual `RETURNING` order **is not guaranteed**; this table is sorted by SKU for readability. The "Actual outcome" column is a **classification derived from baseline data**, not a column generated automatically by the SQL above.

Rows `NOTE`, `BAG`, and `MOUSE` **are absent from `RETURNING`** because `DO UPDATE` was blocked by the version condition. They were not updated yet remain in the target table.

### 8.2. Target Table Inside the Transaction After Upsert

The `SELECT` after upsert (before `ROLLBACK`) sees eight SKUs:

| sku | unit_price | stock_qty | source_version |
| --- | ---: | ---: | ---: |
| BAG | 300000.00 | 3 | 2 |
| BOOK | 95000.00 | 12 | 4 |
| KEY | 240000.00 | 5 | 1 |
| MOUSE | 170000.00 | 4 | 5 |
| NOTE | 35000.00 | 8 | 2 |
| PAD | 45000.00 | 9 | 1 |
| PEN | 12500.00 | 15 | 4 |
| USB | 85000.00 | 7 | 3 |

BOOK did not appear in the batch so it stays untouched. MOUSE retains **version 5** instead of being overwritten by **version 4**.

After `ROLLBACK`, all inserts and updates are undone: the target returns to the **initial six SKUs**, and `incoming` is unchanged.

### 8.3. Distinguishing Source Rows from Affected Rows

| Quantity | Count |
| --- | ---: |
| Rows in source batch | 7 |
| New rows inserted | 2 |
| Target rows updated | 2 |
| Source rows skipped | 3 |
| Rows actually inserted/updated, shown in `RETURNING` | 4 |
| Target rows after upsert | 8 |

**Never deduce "3 rows skipped" solely from `RETURNING`** unless you know the exact count of eligible source rows and that zero errors occurred. `RETURNING` does not state why a row was skipped; to distinguish stale vs. duplicate rows, use a classification query or separate audit log.

### 8.4. INSERT SELECT Fails If Source Contains Duplicate Keys

In PostgreSQL, a single `INSERT ... ON CONFLICT DO UPDATE` cannot **modify the same target row multiple times** in one statement. If `SELECT` emits two rows with the same `sku`, PostgreSQL raises a **cardinality violation**.

Here we defined `incoming.sku PRIMARY KEY`, so the batch has no duplicate keys. When loading from files or staging tables **lacking a unique constraint**, detect and deduplicate upfront—never assume upsert will pick one of two duplicates on its own.

## 9. MERGE: Explicitly Expressing MATCHED, NOT MATCHED, and Actions

`MERGE` is an SQL statement that matches a target table against a source dataset and specifies actions for **matched** or **not matched** cases.

PostgreSQL added `MERGE` in **version 15**.

General skeleton:

~~~sql
MERGE INTO target_table AS t
USING source_table AS s
ON t.business_key = s.business_key
WHEN MATCHED AND update_condition THEN
    UPDATE SET some_value = s.some_value
WHEN NOT MATCHED THEN
    INSERT (business_key, some_value)
    VALUES (s.business_key, s.some_value);
~~~

Reading each branch:

| Branch | When? | Action |
| --- | --- | --- |
| `WHEN MATCHED AND ... THEN UPDATE` | Target row matches key **and** update condition holds | Modify existing row |
| `WHEN NOT MATCHED THEN INSERT` | Source row **does not match** target | Insert new row |
| MATCHED row failing all action conditions | No action applies | **SKIP** |

`MERGE` supports additional capabilities depending on DBMS and version, including deletion where supported. However, this lesson focuses solely on **insert, update, and skip**, without automatically deleting target rows absent from source.

### 9.1. Running MERGE on the Sample Batch

~~~sql
BEGIN;

MERGE INTO lab_up290_catalog AS c
USING lab_up290_incoming AS i
ON c.sku = i.sku
WHEN MATCHED
     AND i.source_version > c.source_version THEN
    UPDATE SET
        product_name = i.product_name,
        unit_price = i.unit_price,
        stock_qty = i.stock_qty,
        source_version = i.source_version,
        updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (
        sku, product_name, unit_price, stock_qty, source_version
    )
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    );

SELECT sku, unit_price, stock_qty, source_version
FROM lab_up290_catalog
ORDER BY sku;

ROLLBACK;
~~~

Inside the transaction, the outcome is **two INSERTs (KEY, PAD), two UPDATEs (PEN, USB), and three SKIPs (BAG, NOTE, MOUSE)**. After `ROLLBACK`, the target returns to baseline.

There is no need to write an explicit "if version is not newer, do what?" branch when the policy is **no action**. MATCHED rows failing the UPDATE condition are simply skipped. PostgreSQL also supports explicit `DO NOTHING` in matching branches, yet **omitting an action branch** cleanly expresses SKIP here.

### 9.2. ON Is an Identity Condition, Not an Update Guard

In the valid query:

~~~sql
ON c.sku = i.sku
WHEN MATCHED AND i.source_version > c.source_version THEN
    UPDATE ...
~~~

`ON` only checks **whether the SKU already exists**. The **newer version** predicate belongs in `WHEN MATCHED AND ...`.

Never move the version check into `ON`:

~~~sql
-- BUSINESS LOGIC BUG: DO NOT RUN.
MERGE INTO lab_up290_catalog AS c
USING lab_up290_incoming AS i
ON c.sku = i.sku
   AND i.source_version > c.source_version
WHEN MATCHED THEN
    UPDATE SET unit_price = i.unit_price
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price, stock_qty, source_version)
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    );
~~~

For example, `MOUSE` **already exists**, yet its incoming version is not newer. With the flawed `ON` above, it is classified as **NOT MATCHED** even though the SKU is present. The `INSERT` branch tries to add a second `MOUSE` and **violates the primary key**.

**Rule:** `ON` defines entity identity; `WHEN MATCHED AND ...` defines the **update eligibility policy**.

### 9.3. Ordering of WHEN Branches Matters

In complex `MERGE` statements, `WHEN` clauses carry varied conditions. When multiple branches cover the same MATCHED/NOT MATCHED category, branch ordering and reachability follow the dialect's rules.

In our lesson's policy, there is only one MATCHED–UPDATE branch and one NOT MATCHED–INSERT branch, keeping logic straightforward. Never put an unconditional MATCHED branch first and expect a conditional MATCHED branch below it to execute.

## 10. MERGE vs. ON CONFLICT: Similarities and Differences

Both solve upsert problems, yet **they are not completely interchangeable drop-in substitutes**.

| Aspect | PostgreSQL `INSERT ... ON CONFLICT` | PostgreSQL `MERGE` |
| --- | --- | --- |
| Starting point | Attempt `INSERT`; handle unique key conflict | Join source and target via `ON` |
| Match detection | Collision on `UNIQUE`/`PRIMARY KEY` or arbiter | `ON` condition |
| When absent | INSERT | `WHEN NOT MATCHED THEN INSERT` |
| When present | `DO NOTHING` or `DO UPDATE` | `WHEN MATCHED THEN UPDATE`, skip, or supported branches |
| Skip update condition | `DO UPDATE ... WHERE ...` | `WHEN MATCHED AND ...` or no matching branch |
| Proposed values | `EXCLUDED.column` | Source alias in `USING` |
| Concurrent conflict handling | `ON CONFLICT DO UPDATE` with unique index gives atomic upsert guarantees in supported cases | Does not automatically switch branches if a concurrent session inserts the key; can hit unique error requiring retry |
| Duplicate keys in source | Fails when touching same target row twice | Cardinality error or unique violation depending on branch |
| Conditional update/delete | Supports INSERT/UPDATE/DO NOTHING only | Expresses richer action branches depending on version |
| Returning changed rows | `RETURNING` | `MERGE` `RETURNING` support depends on PostgreSQL version; examples use in-transaction `SELECT` for compatibility |

### 10.1. Which Tool Should You Choose?

Choosing **`ON CONFLICT`** makes sense when:

- The primary goal is inserting a row, **updating or skipping if the same unique key already exists**.
- A clear unique/primary key constraint exists.
- Concurrent sessions **trying to insert the same key simultaneously** are a major concern.

Choosing **`MERGE`** makes sense when:

- You want to clearly express multiple MATCHED and NOT MATCHED branches in one SQL statement.
- The source is already deduplicated per key and action policies have multiple conditions.
- You are on a dialect supporting `MERGE` with suitable syntax, concurrency behavior, and constraints.

Never pick solely based on "which syntax looks newer". In production data pipelines, **correctness, retry safety, source cardinality, and execution cost** matter far more than syntactic brevity.

## 11. Skipping Does Not Mean Re-Assigning the Old Value

Sometimes developers try to "skip" by running UPDATE anyway and assigning the old value back:

~~~sql
-- NOT EQUIVALENT to actually skipping in all systems.
SET unit_price = c.unit_price
~~~

In terms of **the price column's number**, the outcome looks unchanged. Yet it is still **an actual UPDATE command**, carrying consequences:

- Update triggers may fire.
- `updated_at` may be refreshed.
- The database may write a new row version, WAL/logs, or acquire locks.
- Replication, CDC, or audit systems may record a mutation.

In PostgreSQL, `ON CONFLICT DO UPDATE ... WHERE condition` **skips executing the update branch** altogether when false, rather than reassigning old columns.

The **SKIP_DUPLICATE** policy exists to avoid unnecessary writes, not merely to keep numeric values identical.

### 11.1. Updating Newer Version When Content Is Unchanged

Suppose a source row has `source_version = 7`, target has `source_version = 6`, while `product_name`, `unit_price`, and `stock_qty` are identical.

Under "newer version is always accepted", we **UPDATE `source_version` from 6 to 7**. This records "version 7 was processed", even though visible attributes did not change.

If business logic wants to **skip completely when content is unchanged**, decide whether version metadata should update. Skipping the version bump can cause subsequent batches to treat the same version as "newer" again. There is no universal answer across all systems; **clarify the policy before writing SQL**.

## 12. Preserving Newer Data: Preventing Stale Overwrites

A dangerous case is out-of-order synchronization:

~~~text
Run 1: version 5 arrives -> update to 5
Run 2: version 4 arrives late -> MUST NOT overwrite 5 with 4
Run 3: version 5 resent -> SKIP as duplicate
Run 4: version 6 arrives -> update to 6
~~~

The core guard:

~~~sql
WHERE EXCLUDED.source_version > c.source_version
~~~

or, in `MERGE`:

~~~sql
WHEN MATCHED AND i.source_version > c.source_version THEN
    UPDATE ...
~~~

blocks **stale source records** when the key already exists.

### 12.1. Version Must Be Meaningful Within Each Key's Scope

If `source_version` is a global version of the **entire import file** rather than increasing monotonically per product, comparing `incoming.version > current.version` might not reflect which record is newer. Understand **data ordering guarantees** from the upstream system.

For example, version 6 of SKU A and version 6 of SKU B are not necessarily the same event. Ordering is only meaningful when comparing **versions of the same SKU**.

### 12.2. Timestamps Alone Cannot Replace Reliable Versions

If the source only provides `updated_at`, you may have to compare timestamps; however, check:

- Are clocks synchronized across systems?
- Is timestamp precision fine enough to distinguish rapid updates?
- Does a late-arriving event carry creation time or receipt time?
- What tie-breaker resolves two events with the exact same timestamp?

In this lesson, a monotonic integer version keeps the logic crisp. In production, require a guaranteed ordering protocol or reliable version/queue mechanism.

## 13. Sources with Multiple Rows per Key Must Be Normalized First

Here `incoming.sku` is `PRIMARY KEY`, yet raw feeds from CSVs, message queues, or APIs can look like:

~~~text
sku   version   price
PEN      4       12500
PEN      5       13000
PEN      5       13200   <-- same version, different content
~~~

You cannot pass all three rows into a single upsert hoping SQL guesses the **right record**. First distinguish:

- Multiple **different** versions: pick the highest version per policy.
- Two rows with **same version and identical content**: treat as duplicate retransmission.
- Two rows with **same version yet differing content**: route for source review—never pick randomly.

### 13.1. Finding Duplicate Keys in a Raw Table

Suppose a `raw_import` table holds `sku`, `source_version`, and attributes (this table is **not created in the sample script**):

~~~sql
-- ILLUSTRATIVE TEMPLATE: run only if raw_import exists.
SELECT sku, COUNT(*) AS row_count
FROM raw_import
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY sku;
~~~

This checks multiplicity **on the business key**, unlike `SELECT DISTINCT *`. Two rows with the same SKU at different versions **are not two distinct products**.

### 13.2. Ordering When Source Contains Multiple Versions

Standalone read-only CTE example:

~~~sql
WITH raw_import(sku, source_version, unit_price, event_id) AS (
    VALUES
        ('PEN', 4, 12500::numeric, 1001),
        ('PEN', 5, 13000::numeric, 1002),
        ('USB', 3,  85000::numeric, 1003)
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY sku
            ORDER BY source_version DESC, event_id DESC
        ) AS rn
    FROM raw_import
)
SELECT sku, source_version, unit_price, event_id
FROM ranked
WHERE rn = 1
ORDER BY sku;
~~~

Result selects **PEN version 5** and **USB version 3**. `event_id` is solely a tie-breaker and does not prove equal-version payloads agree. If the highest version has two rows with **conflicting content**, detect the anomaly before selecting.

### 13.3. Never Use LIMIT 1 Without ORDER BY

`SELECT ... LIMIT 1` without `ORDER BY` **does not select the "latest record"**. Physical storage order or file arrival order is not a business ordering guarantee in SQL.

To select one versioned row, always write `ORDER BY source_version DESC` plus a **deterministic tie-breaker**, while still checking ties for conflicting payloads.

## 14. When a Product Has Multiple UNIQUE Constraints

Suppose the products table has both `sku` and `barcode UNIQUE` or `external_id UNIQUE`. A batch brings a new SKU whose barcode collides with a different product.

In that case:

- `ON CONFLICT (sku)` **does not automatically handle other unique errors**.
- Targetless `DO NOTHING` may silently ignore collisions that business rules actually consider **errors**.
- `MERGE ON t.sku = s.sku` classifies the row as NOT MATCHED by SKU, yet INSERT still **violates UNIQUE barcode**.

Therefore, define the **primary entity key**, inspect relationships among secondary identifiers, and never equate "colliding on any unique column" with "same product".

### 14.1. NULL Values in UNIQUE Keys

In PostgreSQL, `PRIMARY KEY` forbids `NULL`. A `UNIQUE` column that **allows `NULL`** follows specific rules for `NULL` uniqueness; modern PostgreSQL adds `NULLS NOT DISTINCT` to adjust certain constraints.

Never design an upsert around a nullable business key assuming all `NULL` rows hit the same conflict. If an identifier is truly required, enforce **`NOT NULL` and uniqueness** accordingly.

## 15. MERGE Does Not Automatically Delete Target Rows Absent from Source

A common misconception: "After MERGE, the target table matches the source set identically."

That is **false for this lesson's MERGE**. It only:

- INSERTs source keys absent from target.
- UPDATEs existing keys when source is newer.
- SKIPs existing keys when source is not newer.

It **does not delete** SKU BOOK simply because BOOK was absent from `incoming`.

If the source delivers a **full snapshot** and business policy removes absent items, that is an **additional sync rule** requiring great care. With a **delta batch containing only changed SKUs**, BOOK's absence is completely normal.

Before adding a deletion branch, confirm:

1. Does the source send the **entire catalog** or only **changes since last run**?
2. Could the file be incomplete due to transfer errors, pagination limits, or truncation?
3. Does "absent" mean physical deletion, deactivation, or simply missing batch data?
4. Are there foreign keys, transaction history, or audit rules to protect?

This lesson intentionally focuses on **INSERT, UPDATE, and SKIP**, without deleting records automatically.

## 16. What Happens When Re-Running the Same Batch?

Upserts frequently run in jobs that **retry** on network errors or re-executions. Under this lesson's version policy:

~~~text
Before run 1: PEN version 3; KEY does not exist
Run 1:
    PEN version 4 -> UPDATE
    KEY version 1 -> INSERT
Run 2 (exact same payload resent):
    PEN version 4 -> SKIP (equal version)
    KEY version 1 -> SKIP (equal version)
~~~

Thus **business numbers are not added or multiplied on replay**, because assignments write **target state**:

~~~sql
SET
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty
~~~

This differs fundamentally from:

~~~sql
-- Caution: every run keeps adding unless replay protection exists.
SET stock_qty = c.stock_qty + EXCLUDED.stock_qty
~~~

When source rows represent **event increments** rather than **final stock balances**, identify each event by a **unique event ID** and apply it once. Never convert an increment event into "absolute balance upsert" or vice versa without an explicit domain model.

### 16.1. Idempotency Does Not Automatically Solve Concurrency

Even when replaying a batch leaves final state unchanged, **concurrent** sessions writing the same key must still be coordinated. Likewise, if two sources send **different versions**, the version predicate must protect the newer version.

Idempotency (re-running identical input causes no further state change after the first run) and concurrency control (coordinating simultaneous writes) are **related but distinct requirements**.

## 17. Concurrency: Why ON CONFLICT Usually Fits Key-Based Upserts

Imagine two sessions:

~~~text
Session A: SELECT PEN -> not found
Session B: SELECT PEN -> not found
Session A: INSERT PEN -> succeeds
Session B: INSERT PEN -> duplicate key error
~~~

That is a **race condition** (*check-then-insert*). If application code writes:

~~~sql
SELECT ... WHERE sku = 'PEN';
-- If absent then INSERT, if present then UPDATE.
~~~

the `SELECT` result can become **stale before the write executes**.

In PostgreSQL, `INSERT ... ON CONFLICT DO UPDATE` leverages **unique-constraint conflict resolution** to execute the insert/update choice atomically in supported scenarios. This is a major advantage over manual `SELECT`-then-branching without concurrency control.

### 17.1. MERGE and ON CONFLICT Do Not Share Identical Concurrency Guarantees

In PostgreSQL, `MERGE` resolves MATCHED/NOT MATCHED via join semantics and its execution model. If another session inserts a matching key **while MERGE is running**, `MERGE` **is not guaranteed by default** to automatically switch to UPDATE the way `ON CONFLICT DO UPDATE` does; `MERGE`'s INSERT can raise a **unique violation**. Pipelines require proper **transactions, retries, or locking/isolation**.

Never treat `MERGE` as an automatic cure-all for race conditions.

### 17.2. Deadlocks, Retries, and Constraint Errors Still Happen

In large upsert batches, sessions can contend over multiple keys. Applications must handle:

- Duplicate key errors from unexpected branches or secondary constraints.
- Serialization failures under stricter isolation levels.
- Deadlocks or lock timeouts.
- Rolled-back transactions needing safe retries.

Retry logic must ensure **no double-counting of incremental events**, and report success only after the transaction truly commits.

### 17.3. Pre-Classification SELECT Does Not Replace Write-Time Constraints

A preflight summary showing 2 INSERT, 2 UPDATE, 3 SKIP is an accurate snapshot **when SELECT ran**. If the target table changes before the write runs, an expected INSERT SKU might already exist, or an expected UPDATE SKU might already hold a higher version.

For strict auditing and policy enforcement, combine **transactions, isolation levels, locks, version guards, and logging**. Never rely solely on an earlier `SELECT`.

## 18. RETURNING, Row Counts, and Result Auditing

In PostgreSQL, `INSERT ... ON CONFLICT DO UPDATE ... RETURNING` returns rows **actually INSERTed or UPDATEd**. When `DO NOTHING` or `DO UPDATE WHERE` skips a row, that row does not appear in the returned set.

### 18.1. RETURNING Does Not Automatically Label INSERT vs. UPDATE

Example:

~~~sql
INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO UPDATE
SET
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku, source_version;
~~~

`RETURNING sku, source_version` only prints post-operation column values; **it has no built-in "INSERT or UPDATE" column**. In modern PostgreSQL, accessing OLD/NEW row images in `RETURNING` varies by version, and relying on system column tricks like `xmax` is **not a durable, portable audit contract across versions and edge cases**.

To track per-action statistics reliably in production, you can:

- Record pre-computed decisions inside a controlled snapshot/transaction and reconcile afterward.
- Separate branches and log audit records within the same transaction where appropriate.
- Use dialect/version action-reporting features, such as SQL Server `MERGE`'s `OUTPUT $action`.
- Maintain an event log keyed by event ID/version to track processed, skipped, and review-needed rows.

### 18.2. Never Conclude "Safely Skipped" From 0 Rows Affected Alone

A command returning 0 rows can occur because:

- The key existed and `DO NOTHING` ran.
- The source had an older/equal version so `DO UPDATE WHERE` was false.
- The source query itself produced zero rows.
- Rows were filtered out by `SELECT`'s `WHERE` before entering upsert.
- Execution took another branch or failed and rolled back.

Always interpret affected row counts **together with policy and transaction status**.

## 19. Invalid Input Data: SKIP Must Not Hide Errors

Valid skip policies rely on **key and version**. Yet a source row can violate **data integrity constraints**:

- `unit_price < 0`.
- `stock_qty < 0`.
- `sku IS NULL`.
- Name exceeding column length.
- Same key and version with conflicting content.
- Different SKU colliding on a secondary unique identifier.

For instance, the sample table defines:

~~~sql
unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
~~~

A negative-price row **must not pass silently simply because its SKU matches an old record**. PostgreSQL enforces table constraints during INSERT/ON CONFLICT; never abuse `DO NOTHING` or `DO UPDATE WHERE FALSE` to filter out malformed input.

When ingesting from untrusted external systems, use a **staging table with validation**, separating valid rows, valid duplicates, and invalid rows before feeding eligible rows into the upsert.

### 19.1. REVIEW_CONFLICT Needs Explicit Handling

Under the lesson's rule:

~~~text
SKU exists
AND incoming_version = stored_version
AND payloads differ
=> REVIEW_CONFLICT
~~~

A system may choose to:

- Halt the entire batch to investigate upstream.
- Route conflicting rows to a quarantine/review table.
- Emit an alert and skip conflicting rows, if policy permits.

No single choice fits every domain. Yet **never silently label REVIEW_CONFLICT as a normal duplicate**, as that hides version consistency anomalies.

## 20. Differences Across SQL Dialects

Not every SQL engine provides both `ON CONFLICT` and `MERGE` with identical syntax. Note carefully that **the examples below are dialect illustrations**, assuming matching tables already exist; do not run non-PostgreSQL syntax verbatim in the lesson's PostgreSQL session.

### 20.1. PostgreSQL: ON CONFLICT and MERGE

PostgreSQL uses:

~~~sql
INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO UPDATE
SET
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > c.source_version;
~~~

and supports `MERGE` from PostgreSQL 15. `EXCLUDED` is a special alias for the upsert statement, not a source table alias declared in `MERGE`.

### 20.2. SQLite: UPSERT with ON CONFLICT

SQLite has supported `ON CONFLICT ... DO UPDATE` UPSERT syntax since version **3.24.0**. Example:

~~~sql
-- SQLite illustration: assumes catalog has UNIQUE(sku).
INSERT INTO catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500, 15, 4
)
ON CONFLICT(sku) DO UPDATE SET
    product_name = excluded.product_name,
    unit_price = excluded.unit_price,
    stock_qty = excluded.stock_qty,
    source_version = excluded.source_version
WHERE excluded.source_version > catalog.source_version;
~~~

SQLite added `RETURNING` in **3.35.0**. Verify the SQLite version **embedded in your application**, since mobile devices or bundled libraries do not always match your dev machine's CLI.

### 20.3. MySQL: ON DUPLICATE KEY UPDATE

MySQL provides:

~~~sql
-- MySQL illustration, catalog table already exists.
INSERT INTO catalog (sku, unit_price)
VALUES ('PEN', 12500) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price;
~~~

This syntax **overwrites on unique key collision** and does **not yet** include a "newer version only" guard. In MySQL, enforcing version precedence requires explicit conditional expressions inside assignments or tailored statement/transaction design.

Specifically:

- Conflicts can trigger on **any unique index**, not strictly `sku` as `ON CONFLICT (sku)` specifies in PostgreSQL.
- In modern MySQL 8.0, `VALUES(col)` in `ON DUPLICATE KEY UPDATE` is deprecated in applicable releases; row alias syntax is the alternative—check your exact version.
- Evaluation order of multiple `SET` assignments and conditional expressions must be checked so updating version first doesn't alter conditions on later columns.
- `INSERT IGNORE` or `REPLACE` are **not equivalent** to controlled upsert policies; `REPLACE` can cause unexpected delete/reinsert effects on foreign keys or triggers.

Never copy PostgreSQL `EXCLUDED` or `MERGE` directly into MySQL expecting it to run.

### 20.4. SQL Server: MERGE and OUTPUT $action

SQL Server implements `MERGE` in T-SQL. Example:

~~~sql
-- T-SQL illustration: dbo.Catalog and dbo.Incoming already exist.
MERGE INTO dbo.Catalog AS c
USING dbo.Incoming AS i
ON c.sku = i.sku
WHEN MATCHED AND i.source_version > c.source_version THEN
    UPDATE SET
        c.product_name = i.product_name,
        c.unit_price = i.unit_price,
        c.stock_qty = i.stock_qty,
        c.source_version = i.source_version
WHEN NOT MATCHED BY TARGET THEN
    INSERT (sku, product_name, unit_price, stock_qty, source_version)
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    )
OUTPUT
    $action AS merge_action,
    INSERTED.sku;
~~~

`OUTPUT $action` reports the executed **INSERT/UPDATE/DELETE** branch in SQL Server. Untouched rows do not appear in `OUTPUT`.

**Concurrency note:** SQL Server `MERGE` carries documented caveats depending on version, indexing, and isolation level. Many teams prefer paired `UPDATE`/`INSERT` statements with appropriate transactions and locking rather than a complex `MERGE`. Consult docs for your running DBMS; never assume shorter syntax means safer race handling.

### 20.5. Oracle Database: MERGE

Oracle commonly uses `MERGE INTO ... USING ... ON ... WHEN MATCHED THEN UPDATE ... WHEN NOT MATCHED THEN INSERT`:

~~~sql
-- Oracle SQL illustration; catalog and incoming already exist.
MERGE INTO catalog c
USING incoming i
ON (c.sku = i.sku)
WHEN MATCHED THEN
    UPDATE SET
        c.product_name = i.product_name,
        c.unit_price = i.unit_price,
        c.stock_qty = i.stock_qty,
        c.source_version = i.source_version
    WHERE i.source_version > c.source_version
WHEN NOT MATCHED THEN
    INSERT (
        sku, product_name, unit_price, stock_qty, source_version
    )
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    );
~~~

Unlike PostgreSQL, Oracle places the **UPDATE filter** inside `WHEN MATCHED ... UPDATE ... WHERE ...` per Oracle syntax. Never transplant Oracle predicate placement or column references verbatim into PostgreSQL.

### 20.6. Quick Selection Table

| DBMS | Common Syntax for Insert/Update | How Skip Is Expressed |
| --- | --- | --- |
| **PostgreSQL** | `INSERT ... ON CONFLICT DO UPDATE`, `MERGE` (15+) | `DO NOTHING`, false `DO UPDATE WHERE`, or MERGE with no matching branch |
| **SQLite** | `INSERT ... ON CONFLICT DO UPDATE` | `DO NOTHING` or false `WHERE` in DO UPDATE |
| **MySQL** | `INSERT ... ON DUPLICATE KEY UPDATE` | Conditional assignments or custom transaction logic; `INSERT IGNORE` has different semantics |
| **SQL Server** | `MERGE`; or transactional UPDATE/INSERT | No qualifying action branch |
| **Oracle** | `MERGE` or conditional statements | `WHERE` inside UPDATE branch or no matching branch |

**Porting warning:** syntax is only part of the picture. Also verify **duplicate keys, `NULL` values, source cardinality, constraints, concurrency, affected row counts, and action-label reporting**.

## 21. Safe Import Batch Deployment Workflow

A production pipeline typically follows these steps:

### Step 1 — Determine Whether Source Is Snapshot or Delta

- **Full snapshot:** source claims to contain every entity's state at a point in time.
- **Delta:** source contains only changed entities/events.

With a **delta**, an absent SKU does not mean it should be deleted. Even with a **full snapshot**, absence alone does not prove deletion unless an explicit policy authorizes it.

### Step 2 — Define Key and Versioning Rules

- Is the key `sku` or composite `(tenant_id, sku)`?
- Can one source key appear multiple times within the batch?
- Which version counts as newer?
- How are equal-version content mismatches handled?

### Step 3 — Validate Before Writing

Check negative prices, negative stock, missing keys, field lengths, intra-batch duplicate keys, and equal-version content conflicts. None of these errors should be disguised as "normal SKIP".

### Step 4 — Preview Actions

Run the `SELECT LEFT JOIN CASE` query from section 4 and verify projected counts. On the practice dataset: 2 INSERT, 2 UPDATE, 2 SKIP_DUPLICATE, 1 SKIP_STALE.

### Step 5 — Execute Inside a Transaction

For example, `BEGIN; ... INSERT ON CONFLICT ...; SELECT ...; ROLLBACK;` while testing. In production, `COMMIT` only when all validation checks and workflow conditions pass.

### Step 6 — Record Results and Track Errors

Know which batch was ingested, which versions were applied, which rows were skipped as stale/duplicate, which had conflicts, and whether the transaction committed. Inspecting `RETURNING` row count alone cannot answer every question.

### Step 7 — Design Controlled Retries

Resending a batch must neither double quantities nor downgrade versions. Version-guarded state replacement naturally achieves this via upsert predicates; stock increment/decrement events require unique event IDs or a ledger.

## 22. Common Mistakes

| Symptom / Pattern | Problem | Remedy |
| --- | --- | --- |
| Plain `INSERT` on existing SKU | Unique key error | Use upsert when appropriate |
| Using `DO NOTHING` for all existing SKUs | Drops genuinely newer updates | Use version-conditioned `DO UPDATE` |
| Using `DO UPDATE` without `WHERE` | Stale data overwrites newer data | Check version/freshness |
| Treating every skipped row as duplicate | Might be stale or equal-version conflict | Classify SKIP_STALE, SKIP_DUPLICATE, REVIEW_CONFLICT |
| No unique key on identifier | Ambiguous which target row represents a product | Add proper primary/unique key |
| `MERGE ON sku = sku AND version_new > version_old` | Existing older target row becomes NOT MATCHED and attempts duplicate INSERT | Keep identity in `ON`, version check in `WHEN MATCHED AND` |
| Source has two rows with same SKU in one command | Cardinality/unique error; ambiguous winner | Validate and deduplicate per policy first |
| Picking one source row with `LIMIT 1` without ORDER BY | Non-deterministic selection | Order by version/time plus tie-breaker |
| Using `SELECT DISTINCT *` to clear all duplicate issues | Fails when same key has different values | Deduplicate by business key |
| Confusing `EXCLUDED` with the old row | `EXCLUDED` is the proposed row | Use target alias for stored values |
| Using `SET x = x` to "skip" | Still executes an actual UPDATE, firing triggers/logs | Use `DO NOTHING` or guard predicates |
| Assuming `RETURNING` lists SKIPs too | Unmodified rows are normally omitted | Keep separate classification/audit tracking |
| Using `MAX(id)` to guess newly inserted row | Unsafe under concurrency | Use `RETURNING` or dialect generated-key API |
| Replaying increment events as absolute state upserts | Corrupts business semantics or double-counts | Separate state updates from event processing |
| Assuming `MERGE` matches `ON CONFLICT` concurrency guarantees | Guarantees and unique-violation handling differ | Use transactions, retries, and right primitives |
| Sending negative price thinking `DO NOTHING` skips it | Data constraints are still enforced | Validate staging and keep constraints |
| Auto-deleting target rows absent from source batch | Batch might be a delta or incomplete | Delete only under verified snapshot rules |
| Using one dialect's syntax across all DBMSs | MySQL, SQLite, SQL Server, Oracle, and PostgreSQL differ | Check exact version, syntax, and behavior |

## 23. Practice Exercises with Answers

Exercises 1 to 11 use `lab_up290_catalog` and `lab_up290_incoming` from section 3. **Each exercise is independent starting from baseline data.** For write exercises, answers wrap in `BEGIN ... ROLLBACK` to avoid altering later exercises. Snippets marked "DO NOT RUN" are for analysis, not execution.

### Exercise 1 — Identifying Rows to Insert

**Task:** retrieve SKUs present only in the incoming batch and absent from the catalog.

**Answer:**

~~~sql
SELECT i.sku, i.product_name
FROM lab_up290_incoming AS i
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_up290_catalog AS c
    WHERE c.sku = i.sku
)
ORDER BY i.sku;
~~~

Output is **KEY** and **PAD**. This checks **existence by key**, without comparing price or stock.

### Exercise 2 — Identifying Rows with Newer Versions

**Task:** list rows already in target where the source version is greater.

**Answer:**

~~~sql
SELECT
    i.sku,
    c.source_version AS old_version,
    i.source_version AS new_version
FROM lab_up290_incoming AS i
JOIN lab_up290_catalog AS c
    ON c.sku = i.sku
WHERE i.source_version > c.source_version
ORDER BY i.sku;
~~~

Output: **PEN (3 → 4)** and **USB (2 → 3)**.

### Exercise 3 — Distinguishing Duplicates from Stale Versions

**Task:** list existing SKUs whose source version does not exceed target version, along with the reason.

**Answer:**

~~~sql
SELECT
    i.sku,
    CASE
        WHEN i.source_version < c.source_version
            THEN 'SKIP_STALE'
        WHEN ROW(
            i.product_name, i.unit_price, i.stock_qty
        ) IS NOT DISTINCT FROM ROW(
            c.product_name, c.unit_price, c.stock_qty
        ) THEN 'SKIP_DUPLICATE'
        ELSE 'REVIEW_CONFLICT'
    END AS reason
FROM lab_up290_incoming AS i
JOIN lab_up290_catalog AS c
    ON c.sku = i.sku
WHERE i.source_version <= c.source_version
ORDER BY i.sku;
~~~

Output: **BAG SKIP_DUPLICATE, MOUSE SKIP_STALE, NOTE SKIP_DUPLICATE**.

### Exercise 4 — Insert New or Skip via DO NOTHING

**Task:** try inserting `PEN` and check whether `DO NOTHING` updates it.

**Answer:**

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO NOTHING
RETURNING sku, unit_price;

SELECT sku, unit_price, source_version
FROM lab_up290_catalog
WHERE sku = 'PEN';

ROLLBACK;
~~~

`RETURNING` returns zero rows; `SELECT` shows price **12000**, version **3** unchanged. `DO NOTHING` skips, **it does not UPDATE**.

### Exercise 5 — Updating Only When Version Is Newer

**Task:** update `PEN` from source version 4, without overwriting if it has already reached version 4 or higher.

**Answer:**

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
VALUES (
    'PEN', 'Blue ballpoint pen', 12500.00, 15, 4
)
ON CONFLICT (sku) DO UPDATE SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku, unit_price, stock_qty, source_version;

ROLLBACK;
~~~

Output: **PEN, 12500, 15, version 4**.

### Exercise 6 — Skipping a Stale Record

**Task:** apply the same policy to `MOUSE` version 4 when target already holds version 5.

**Answer:** replace the `VALUES` clause in Exercise 5 with:

~~~sql
VALUES ('MOUSE', 'Wired mouse', 160000.00, 6, 4)
~~~

and keep `ON CONFLICT ... DO UPDATE ... WHERE EXCLUDED.source_version > c.source_version`. Since `4 > 5` is false, the statement **leaves MOUSE untouched**; target price remains **170000** and version stays **5**. The `VALUES` line above is just the **replacement fragment inside the full INSERT**, not runnable standalone.

### Exercise 7 — Batch Upsert from Staging

**Task:** use one SQL statement to insert new SKUs and update SKUs with newer source versions, without overwriting stale or duplicate rows.

**Answer:**

~~~sql
BEGIN;

INSERT INTO lab_up290_catalog AS c (
    sku, product_name, unit_price, stock_qty, source_version
)
SELECT
    i.sku, i.product_name, i.unit_price, i.stock_qty, i.source_version
FROM lab_up290_incoming AS i
WHERE TRUE
ON CONFLICT (sku) DO UPDATE SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price,
    stock_qty = EXCLUDED.stock_qty,
    source_version = EXCLUDED.source_version,
    updated_at = CURRENT_TIMESTAMP
WHERE EXCLUDED.source_version > c.source_version
RETURNING sku, unit_price, source_version;

ROLLBACK;
~~~

**4 rows return** for KEY, PAD, PEN, USB. MOUSE, NOTE, BAG are skipped; BOOK is absent from the batch so it stays unchanged.

### Exercise 8 — MERGE with the Same Policy

**Task:** rewrite Exercise 7 using `MERGE` in PostgreSQL 15+.

**Answer:**

~~~sql
BEGIN;

MERGE INTO lab_up290_catalog AS c
USING lab_up290_incoming AS i
ON c.sku = i.sku
WHEN MATCHED
     AND i.source_version > c.source_version THEN
    UPDATE SET
        product_name = i.product_name,
        unit_price = i.unit_price,
        stock_qty = i.stock_qty,
        source_version = i.source_version
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price, stock_qty, source_version)
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    );

SELECT sku, unit_price, stock_qty, source_version
FROM lab_up290_catalog
ORDER BY sku;

ROLLBACK;
~~~

Inside the transaction, the target holds eight SKUs; KEY/PAD are inserted and PEN/USB are updated. Target reverts to six SKUs after `ROLLBACK`.

### Exercise 9 — Finding the Bug When Version Check Is Placed in MERGE ON

Given the flawed statement:

~~~sql
-- DO NOT RUN:
MERGE INTO lab_up290_catalog AS c
USING lab_up290_incoming AS i
ON c.sku = i.sku
   AND i.source_version > c.source_version
WHEN MATCHED THEN
    UPDATE SET unit_price = i.unit_price
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price, stock_qty, source_version)
    VALUES (
        i.sku, i.product_name, i.unit_price,
        i.stock_qty, i.source_version
    );
~~~

**Question:** what happens to MOUSE?

**Answer:** because incoming version 4 is not greater than target version 5, `ON` evaluates false. MOUSE is classified as **NOT MATCHED** despite existing in target, and `INSERT` hits a `PRIMARY KEY(sku)` violation. Use `c.sku = i.sku` alone to detect MATCHED, and move the version condition to `WHEN MATCHED AND ...`.

### Exercise 10 — Same Version with Differing Price

**Scenario:** source sends `NOTE` version 2 with price 37000; target holds `NOTE` version 2 with price 35000.

**Question:** is this INSERT, UPDATE, SKIP_DUPLICATE, or something else?

**Answer:** under this lesson's policy, it is **REVIEW_CONFLICT**, because the versions match while the payloads differ. `DO UPDATE WHERE incoming_version > stored_version` will skip this row, yet **skipping does not mean the source data is valid**. Detect it via `source_version = target.source_version` combined with `ROW(...) IS DISTINCT FROM ROW(...)` and route it to review.

### Exercise 11 — Source Containing Duplicate Keys

**Scenario:** a raw staging table holds two `PEN` rows at versions 4 and 5.

**Task:** explain why both should not be passed directly into one PostgreSQL `INSERT ... ON CONFLICT DO UPDATE`.

**Answer:** a single upsert statement would try to **affect the same target row multiple times**, raising a cardinality error. Check multiplicity by SKU and normalize the source. If the rule is highest version wins, use `ROW_NUMBER() OVER (PARTITION BY sku ORDER BY source_version DESC, event_id DESC)` after ensuring no equal-version content conflicts need review.

### Exercise 12 — Distinguishing Delta Batch vs. Snapshot

**Scenario:** SKU BOOK exists in catalog but is absent from incoming. Someone proposes deleting BOOK right after MERGE.

**Answer:** **never infer deletion solely from absence**. The incoming batch may be a **delta** containing only changed products. Even for a full snapshot, deletion depends on business policy, snapshot completeness, and foreign key constraints. Under this lesson's policy, BOOK stays untouched.

### Exercise 13 — Is Re-Running the Batch Safe?

**Question:** if the first sync committed successfully, how many INSERTs, UPDATEs, and SKIPs occur on a second run sending the exact same seven source rows under our version guard?

**Answer:** **0 INSERT, 0 UPDATE, 7 SKIP**. KEY/PAD are now at version 1, PEN is at version 4, USB is at version 3, and NOTE/BAG/MOUSE remain not newer. Skipping avoids doubling prices or stock quantities.

This holds when **source and target data did not change in other ways between runs**, and the upsert writes absolute state. With event-driven stock increments lacking replay protection, this conclusion no longer holds.

## 24. Quick Summary and Decision Guide

| Question | Rule / Syntax to Remember |
| --- | --- |
| "Is this product new or existing?" | Compare **unique identifier key** (`sku` or composite key) |
| "Should it be inserted?" | Key absent → **INSERT** |
| "Should it be updated?" | Key present **and** source is newer → **UPDATE** |
| "Should it be skipped?" | Key present, duplicate data or older source → **SKIP** per policy |
| "Same version, different content?" | **REVIEW_CONFLICT**; do not blindly treat as duplicate |
| "Insert only if absent?" | PostgreSQL: `INSERT ... ON CONFLICT (key) DO NOTHING` |
| "Insert or update only if newer?" | `ON CONFLICT (key) DO UPDATE SET ... WHERE EXCLUDED.version > target.version` |
| "Express explicit MATCHED branches?" | `MERGE ... USING ... ON key ... WHEN MATCHED ... WHEN NOT MATCHED ...` |
| "Source has duplicate keys in one batch?" | Validate/deduplicate **before** upsert or MERGE |
| "Target row absent from source?" | Do not delete without verified **full snapshot** and absence policy |
| "Need exact modified rows?" | Use `RETURNING` or dialect audit mechanism; SKIPs are typically excluded |
| "Need safe retries?" | Design versions, unique keys, transactions, and concurrency handling |

When facing a new import batch, separate **business decisions** from **SQL syntax**. The unique key answers **"is this the same entity?"**; version and content answer **"should we update or skip?"**; and `ON CONFLICT` or `MERGE` implements those branches. A trustworthy upsert pipeline does not just insert and update properly—it also **skips for the right reasons, surfaces anomalous data, and shields newer state from stale overwrites**.
