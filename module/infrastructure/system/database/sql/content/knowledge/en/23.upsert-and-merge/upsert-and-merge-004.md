# MySQL INSERT ON DUPLICATE KEY UPDATE

In real-world applications, a record arriving from an API, import file, or external system can be either **new data** or an **updated version of existing data**. Always running `INSERT` can trigger duplicate key errors. Always running `UPDATE` fails to create records that do not exist yet. A pattern that handles both cases in a single statement is called an **upsert** (*update or insert*).

In MySQL, a primary syntax for performing an upsert is:

```sql
INSERT INTO table_name (key_column, data_column)
VALUES ('K1', 'New value') AS incoming
ON DUPLICATE KEY UPDATE
    data_column = incoming.data_column;
```

If inserting **does not violate a primary key or UNIQUE index**, MySQL inserts the new row. If inserting causes a `PRIMARY KEY` or `UNIQUE` conflict, it switches to executing the assignments in `ON DUPLICATE KEY UPDATE` on the existing row.

However, this statement **is not a promise that MySQL "knows which record is right to update"**. It comes with subtle pitfalls: conflicts triggered by **any matching UNIQUE index**, multiple UNIQUE keys pointing to different rows, resent messages causing repeated updates, affected row counts not equaling record counts, `NULL` differing from omitting a column, and auto-increment IDs producing gaps.

This lesson belongs to **Database SQL → Upsert and MERGE → MySQL INSERT ON DUPLICATE KEY UPDATE**. Content focuses on MySQL 8.x, particularly using **row aliases** in supported versions, while contrasting with legacy `VALUES()` syntax, PostgreSQL `ON CONFLICT`, standard SQL `MERGE`, and certain MariaDB behaviors.

Data-modifying examples run on **MySQL temporary tables** and are typically wrapped in transactions with `ROLLBACK`. The goal is to master the semantics before applying upserts to order, inventory, or customer synchronization.

## 1. What Problem Does Upsert Solve?

Suppose the products table already contains code `BK-01`:

```text
sku    | product_name | unit_price | stock_qty
-------+--------------+------------+----------
BK-01  | Notebook A   |      50.00 |       10
```

The ingestion system receives a message:

```text
sku    = BK-01
name   = Notebook A (new edition)
price  = 55.00
stock  = 12
```

Using only `INSERT`, `BK-01` already exists and triggers a `UNIQUE(sku)` duplicate key error. Using only `UPDATE`, a brand-new SKU like `PEN-02` is never created.

An older application-layer pattern looks like:

```text
SELECT check if SKU exists?
  ├── No  → INSERT
  └── Yes → UPDATE
```

This requires at least two round trips and introduces a race risk: after checking "not present", another transaction could insert the same SKU before yours does.

With an upsert, the **insert vs. update** decision is delegated to MySQL via key constraints inside a single statement:

```text
INSERT ... ON DUPLICATE KEY UPDATE
                │
                ▼
       Attempt inserting new row
                │
       ┌────────┴─────────┐
       │                  │
  No collision     PRIMARY/UNIQUE collision
       │                  │
       ▼                  ▼
     INSERT              UPDATE
       │                  │
       └────────┬─────────┘
                ▼
         Post-statement state
```

**Crucial prerequisite:** there must be a `PRIMARY KEY` or `UNIQUE` constraint matching the **business identifier**. Without the right unique constraint, MySQL cannot deduce that two payloads with the same SKU represent the same product merely from the developer's intent.

## 2. General Syntax in MySQL

A pattern using `VALUES` in `INSERT`:

```sql
INSERT INTO products (
    sku,
    product_name,
    unit_price,
    stock_qty
)
VALUES (
    'BK-01',
    'Notebook A new',
    55.00,
    12
) AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price   = incoming.unit_price,
    stock_qty    = incoming.stock_qty;
```

Each component:

| Component | Role |
| --- | --- |
| `INSERT INTO products (...)` | Specifies the table and columns proposed for insertion |
| `VALUES (...)` | Supplies the new row's data |
| `AS incoming` | Assigns an alias to the **proposed incoming row**, in supported MySQL syntax |
| `ON DUPLICATE KEY UPDATE` | Clause executed when insertion violates a primary key or UNIQUE index |
| `product_name = incoming.product_name` | Assigns the target column from the proposed row's value |
| `unit_price = incoming.unit_price` | On conflict, updates selling price |
| `stock_qty = incoming.stock_qty` | On conflict, **replaces** stock quantity with the incoming value |

If the insert succeeds, the `UPDATE` clause is not used to alter any existing row. If a conflict occurs, the `UPDATE` assignments run against the target row MySQL located via the colliding key.

### Row Aliases Are Version-Dependent

The syntax `VALUES (...) AS incoming ON DUPLICATE KEY UPDATE ...` is supported in modern MySQL 8.0 releases, with row aliases for `VALUES`/`SET` introduced in MySQL 8.0.19. On older MySQL versions, this example may be invalid; use the syntax supported by that version.

MySQL 8.0.20+ deprecates calling the **`VALUES(column_name)` function** on the UPDATE side; details are explained in section 8.

**Do not confuse the two uses of "VALUES":**

- `VALUES (...)` right after `INSERT INTO` supplies the incoming row(s).
- `VALUES(column_name)` inside `ON DUPLICATE KEY UPDATE` is the **legacy way to read proposed values**, deprecated in modern MySQL.

## 3. Practice Table and Initial Data

To avoid touching real data, create an **InnoDB temporary table**. Run all examples in the same MySQL connection; the temporary table persists for that session.

```sql
CREATE TEMPORARY TABLE products_288 (
    product_id   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sku          VARCHAR(40) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    unit_price   DECIMAL(12, 2) NOT NULL,
    stock_qty    INT NOT NULL DEFAULT 0,
    description  VARCHAR(255) NULL,
    updated_at   TIMESTAMP(6) NOT NULL
                     DEFAULT CURRENT_TIMESTAMP(6)
                     ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (product_id),
    UNIQUE KEY uq_products_288_sku (sku)
) ENGINE = InnoDB;
```

Two identifying constraints:

- `product_id` is the **auto-increment primary key**, for internal use.
- `sku` is the **business unique key**, identifying a product across imports.

Load initial data:

```sql
INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty, description
)
VALUES
    ('BK-01',  'Notebook A', 50.00, 10, 'Initial edition'),
    ('PEN-02', 'Blue pen',    5.00, 100, 'Blue ink'),
    ('BAG-03', 'Canvas bag', 120.00, 4, NULL);

SELECT
    product_id,
    sku,
    product_name,
    unit_price,
    stock_qty,
    description
FROM products_288
ORDER BY sku;
```

The table has three products:

| sku | product_name | unit_price | stock_qty | description |
| --- | --- | ---: | ---: | --- |
| BAG-03 | Canvas bag | 120.00 | 4 | `NULL` |
| BK-01 | Notebook A | 50.00 | 10 | Initial edition |
| PEN-02 | Blue pen | 5.00 | 100 | Blue ink |

`AUTO_INCREMENT` IDs can vary across runs and must not be assumed to form a contiguous gapless sequence. Result verification queries in this lesson use `sku` rather than relying on generated ID numbers.

### Why Use a TEMPORARY TABLE?

`CREATE TEMPORARY TABLE` scopes the table to the active MySQL practice session. However, it **does not make operations harmless** if you accidentally substitute a real table name. `INSERT`, `UPDATE`, and `DELETE` are still data-mutating commands.

The update examples below use:

```sql
START TRANSACTION;

-- Test statements on products_288.
-- Verification SELECT.

ROLLBACK;
```

to revert each example's changes. Each standalone example assumes the table starts from its **initial state**.

## 4. Case 1: No Key Conflict, MySQL INSERTs

Starting from initial data, try adding a brand-new SKU:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty, description
)
VALUES (
    'MUG-04', 'Ceramic mug', 80.00, 6, 'White'
) AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price   = incoming.unit_price,
    stock_qty    = incoming.stock_qty,
    description  = incoming.description;

SELECT sku, product_name, unit_price, stock_qty, description
FROM products_288
WHERE sku = 'MUG-04';

ROLLBACK;
```

Since `MUG-04` does not exist, MySQL **inserts the new row**. `SELECT` result before `ROLLBACK`:

| sku | product_name | unit_price | stock_qty | description |
| --- | --- | ---: | ---: | --- |
| MUG-04 | Ceramic mug | 80.00 | 6 | White |

`ROLLBACK` reverts the insert; afterward `MUG-04` is no longer in the practice table unless committed elsewhere.

**Key takeaway:** when no key conflicts, the statement behaves like `INSERT`. Having `ON DUPLICATE KEY UPDATE` does not mean MySQL runs updates after inserting.

## 5. Case 2: UNIQUE(sku) Collision, MySQL UPDATEs

Starting from the initial state, `BK-01` already exists:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty, description
)
VALUES (
    'BK-01',
    'Notebook A reprint',
    55.00,
    12,
    'Catalog update'
) AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price   = incoming.unit_price,
    stock_qty    = incoming.stock_qty,
    description  = incoming.description;

SELECT sku, product_name, unit_price, stock_qty, description
FROM products_288
WHERE sku = 'BK-01';

ROLLBACK;
```

Because inserting `sku='BK-01'` would violate `UNIQUE(sku)`, MySQL executes the assignments on the **existing** `BK-01` record.

Result inside the transaction:

| sku | product_name | unit_price | stock_qty | description |
| --- | --- | ---: | ---: | --- |
| BK-01 | Notebook A reprint | 55.00 | 12 | Catalog update |

This is **state replacement**: the new stock quantity is 12, not the old 10 plus 12.

If you omit an assignment for `description`, that column **retains its old value** in the UPDATE branch. Upsert does not automatically update every column listed in `INSERT`; only columns assigned in `ON DUPLICATE KEY UPDATE` change on conflict, aside from automatic column behaviors, triggers, or configured table mechanisms.

## 6. PRIMARY KEY and UNIQUE: What Triggers the UPDATE Branch?

MySQL switches from insert to update when an inserted value causes a **primary key collision** or a **unique key collision**. An ordinary `WHERE sku = ...` filter plays no automatic role here, because `INSERT ... ON DUPLICATE KEY UPDATE` has no `WHERE` clause to define conflicts the way `UPDATE` does.

In the sample table:

```sql
PRIMARY KEY (product_id),
UNIQUE KEY uq_products_288_sku (sku)
```

either constraint can trigger a conflict.

### 6.1. Duplicate SKU Even Without Supplying product_id

In the `BK-01` example, we omitted `product_id`; MySQL might intend to generate a new ID, yet `UNIQUE(sku)` detects the SKU already exists. The UPDATE branch therefore runs against the existing product.

### 6.2. Duplicate product_id Even With a New SKU

Look at this illustration—**do not execute** since it requires a real existing ID:

```sql
-- Warning pattern: a colliding product_id also triggers UPDATE,
-- not only a colliding SKU.
--
-- INSERT INTO products_288 (product_id, sku, product_name, unit_price)
-- VALUES (some_existing_product_id, 'NEW-SKU', 'New name', 10.00)
-- AS incoming
-- ON DUPLICATE KEY UPDATE
--     product_name = incoming.product_name;
```

If that ID already exists, MySQL can take the UPDATE branch even when `sku` is brand new. This matters greatly if an application thinks it identifies records solely by SKU while also passing an external ID.

### 6.3. UNIQUE Is Not a Foreign Key

- `PRIMARY KEY` uniquely identifies a row and forbids `NULL`.
- `UNIQUE` prevents duplicate values or value combinations per index and DBMS rules.
- `FOREIGN KEY` validates referential integrity; it is **not** a unique index usable as an upsert trigger unless other constraints exist.

If a table's `sku` column lacks `UNIQUE`, resending the same SKU **inserts duplicate rows** instead of UPDATEing, regardless of the column being named `sku`.

## 7. No Explicit Conflict Target Specified

This is a notable difference between MySQL and several other dialects.

MySQL:

```sql
INSERT INTO products_288 (sku, product_name, unit_price)
VALUES ('BK-01', 'Notebook', 55.00) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price;
```

There is no clause like:

```sql
-- PostgreSQL syntax, NOT MySQL:
ON CONFLICT (sku) DO UPDATE ...
```

In MySQL, the trigger is **any PRIMARY or UNIQUE violation involving the proposed row**. You do not pick one specific unique index as a conflict target in the statement.

### A Table with Two UNIQUEs Can Collide with Two Different Rows

Consider a separate example table:

```sql
CREATE TEMPORARY TABLE customer_keys_288 (
    customer_id BIGINT NOT NULL AUTO_INCREMENT,
    email       VARCHAR(255) NOT NULL,
    username    VARCHAR(100) NOT NULL,
    note        VARCHAR(255),
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customer_email_288 (email),
    UNIQUE KEY uq_customer_username_288 (username)
) ENGINE = InnoDB;

INSERT INTO customer_keys_288 (email, username, note)
VALUES
    ('an@example.test', 'an_user', 'Customer A'),
    ('binh@example.test', 'binh_user', 'Customer B');
```

New incoming row:

```text
email = 'an@example.test'     → collides with Customer A's email
username = 'binh_user'        → collides with Customer B's username
```

Such an INSERT row **conflicts with two distinct rows across two UNIQUE indexes**.

```sql
-- WARNING: do not run as a real sync operation.
-- The proposed row collides with A's email and B's username.
--
-- INSERT INTO customer_keys_288 (email, username, note)
-- VALUES ('an@example.test', 'binh_user', 'New data') AS incoming
-- ON DUPLICATE KEY UPDATE
--     note = incoming.note;
```

MySQL has no business rule stating "email outranks username" expressed in that command. Relying on whichever conflicting row MySQL picks as the UPDATE target is **unsafe**. Moreover, if the UPDATE branch modifies UNIQUE columns, it can trigger a **second key violation** and fail the statement.

**Recommendation:** avoid `ON DUPLICATE KEY UPDATE` on tables with multiple UNIQUEs where one incoming row can collide with **different rows**; otherwise design data, ingestion checks, and identity resolution to eliminate such conflicts before upserting.

## 8. Referencing Proposed Values: Modern Alias vs. Legacy VALUES()

Many older resources use:

```sql
-- Historical MySQL syntax; VALUES(column) in UPDATE
-- is deprecated in MySQL 8.0.20+.
INSERT INTO products_288 (sku, product_name, unit_price)
VALUES ('BK-01', 'Notebook A', 55.00)
ON DUPLICATE KEY UPDATE
    product_name = VALUES(product_name),
    unit_price   = VALUES(unit_price);
```

`VALUES(unit_price)` here is not the target table's existing price. It refers to the **proposed unit_price value for insertion**.

In modern MySQL, use a row alias:

```sql
INSERT INTO products_288 (
    sku, product_name, unit_price
)
VALUES (
    'BK-01', 'Notebook A', 55.00
) AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price   = incoming.unit_price;
```

### Why Switch to an Alias?

- Clearly distinguishes both sides: target column `unit_price` vs. proposed value `incoming.unit_price`.
- Avoids depending on the `VALUES(column)` function deprecated in MySQL as of 8.0.20.
- Reduces confusion between `VALUES` supplying input rows and `VALUES()` reading proposed values.
- Applies consistently across single-row or multi-row `INSERT ... VALUES` forms on supported versions.

### Versions and MariaDB

Do not assume every MySQL or MariaDB version accepts the exact same row alias syntax:

- MySQL prior to 8.0.19 does not support the post-`VALUES` alias form shown here.
- MySQL 8.0.20+ emits a deprecation warning for `VALUES(column)` in this context; prefer the modern reference style.
- MariaDB is a distinct product from MySQL; several MariaDB versions still document `VALUES(column)` inside `ON DUPLICATE KEY UPDATE`. Never apply MySQL's deprecation notices mechanically to all MariaDB versions.

When working on a specific server, check `SELECT VERSION();` to confirm product/version before choosing syntax.

## 9. Replacing Quantity vs. Adding Quantity: Two Different Requirements

This is one of the biggest upsert bugs in inventory applications.

### 9.1. Source Sends **Absolute** Stock Balance

If the message means "confirmed current stock is 12", use **replacement**:

```sql
INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES (
    'BK-01', 'Notebook A', 50.00, 12
) AS incoming
ON DUPLICATE KEY UPDATE
    stock_qty = incoming.stock_qty;
```

Record `BK-01` changes from 10 to **12**.

If the exact same message is resent, the quantity remains 12. This update style approaches **idempotency** for stock values, provided no other mechanism alters unexpected columns.

### 9.2. Source Sends an **Incremental Delta**

If the message means "just received 12 more copies", accumulate:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES (
    'BK-01', 'Notebook A', 50.00, 12
) AS incoming
ON DUPLICATE KEY UPDATE
    stock_qty = stock_qty + incoming.stock_qty;

SELECT sku, stock_qty
FROM products_288
WHERE sku = 'BK-01';

ROLLBACK;
```

Starting from 10, the in-transaction result is **22**.

If the same message is sent **twice**, stock increases by **24**, not 12. `ON DUPLICATE KEY UPDATE` **does not automatically prevent duplicate event application**.

### Comparison

| Source Represents | Appropriate Assignment | Resending Same Message |
| --- | --- | --- |
| New stock snapshot | `stock_qty = incoming.stock_qty` | Does not increase again |
| Stock delta | `stock_qty = stock_qty + incoming.stock_qty` | Can add a second time |
| Delta with unique event ID | Needs processed-event tracking mechanism | Can prevent double-counting if transaction is designed properly |

Before choosing `= incoming.value` or `= old + incoming.value`, answer: **does the source send state or events?**

## 10. Upserting Counters and Non-Idempotency Risk

A hit counter table might use a primary key as identifier:

```sql
CREATE TEMPORARY TABLE daily_counters_288 (
    counter_key VARCHAR(100) NOT NULL PRIMARY KEY,
    hit_count   BIGINT NOT NULL DEFAULT 0
) ENGINE = InnoDB;
```

Incrementing by one hit:

```sql
START TRANSACTION;

INSERT INTO daily_counters_288 (counter_key, hit_count)
VALUES ('home:2026-11-14', 1) AS incoming
ON DUPLICATE KEY UPDATE
    hit_count = hit_count + incoming.hit_count;

-- Resending the same operation:
INSERT INTO daily_counters_288 (counter_key, hit_count)
VALUES ('home:2026-11-14', 1) AS incoming
ON DUPLICATE KEY UPDATE
    hit_count = hit_count + incoming.hit_count;

SELECT counter_key, hit_count
FROM daily_counters_288;

ROLLBACK;
```

The in-transaction result is **2**, not 1.

Accumulation is accurate when **each call genuinely represents a new hit**. Yet for messages that can retry due to timeouts, dropped connections, or queue redelivery, design *deduplication* by **event ID**, not just `counter_key`.

A common application solution uses an events table with `UNIQUE(event_id)`, recording processed events and adjusting the counter within the **same transaction**. The implementation must ensure that an already-processed event ID **never increments again**.

**Upsert resolves key conflicts on the target record; it does not by default guarantee exactly-once event processing.**

## 11. Inserting Multiple Rows in One Statement

MySQL supports upserting a batch:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES
    ('BK-01',  'Notebook A new', 55.00, 12),
    ('PEN-02', 'Blue pen new',    6.00, 80),
    ('MUG-04', 'Ceramic mug',    80.00,  6)
AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price   = incoming.unit_price,
    stock_qty    = incoming.stock_qty;

SELECT sku, product_name, unit_price, stock_qty
FROM products_288
ORDER BY sku;

ROLLBACK;
```

In this batch:

- `BK-01` already exists → takes UPDATE branch.
- `PEN-02` already exists → takes UPDATE branch.
- `MUG-04` does not exist → takes INSERT branch.
- `BAG-03` is absent from the batch → left untouched.

When batching, remember **each proposed row** is evaluated individually for key conflicts. There is no rule saying "if one row in a batch collides, all rows UPDATE".

### What Happens If a Batch Contains Two Rows with the Same SKU?

Example:

```sql
-- Warning: source contains two rows with the same business key.
-- Do not use as a product sync pattern.
--
-- INSERT INTO products_288
--     (sku, product_name, unit_price, stock_qty)
-- VALUES
--     ('BK-01', 'Name A', 55.00, 12),
--     ('BK-01', 'Name B', 60.00, 15)
-- AS incoming
-- ON DUPLICATE KEY UPDATE
--     product_name = incoming.product_name,
--     unit_price = incoming.unit_price,
--     stock_qty = incoming.stock_qty;
```

Two messages in the same batch request **two different states** for one SKU. Even if MySQL executes sequential operations on that row during processing, that does not define which value satisfies the business contract.

Always **normalize the source before upserting**: determine which record is approved, which is latest by timestamp/sequence, how ties break, and how conflicts are surfaced.

### Do Not Arbitrarily Use DISTINCT to "Fix" a Batch

`SELECT DISTINCT sku, price, stock_qty` only removes rows that are **identical across all selected columns**, failing to resolve two different prices for the same SKU. To keep one record per SKU, define a clear precedence rule (such as `ROW_NUMBER()` in prepared staging) or reject invalid batches.

## 12. INSERT ... SELECT ... ON DUPLICATE KEY UPDATE

Besides `VALUES`, MySQL allows sourcing rows from a `SELECT` for `INSERT`. Example: syncing product prices from a staging table.

Create the temp table:

```sql
CREATE TEMPORARY TABLE incoming_prices_288 (
    sku        VARCHAR(40) NOT NULL,
    new_price  DECIMAL(12, 2) NOT NULL,
    source_seq BIGINT NOT NULL,
    PRIMARY KEY (sku)
) ENGINE = InnoDB;

INSERT INTO incoming_prices_288 (sku, new_price, source_seq)
VALUES
    ('BK-01', 56.00, 101),
    ('PEN-02',  6.00, 102);
```

Here the source already has one row per SKU thanks to `PRIMARY KEY(sku)`.

### MySQL: SELECT from an Aliased Derived Table

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
SELECT
    src.sku,
    CONCAT('Sync ', src.sku),
    src.new_price,
    0
FROM (
    SELECT sku, new_price, source_seq
    FROM incoming_prices_288
) AS src
WHERE TRUE
ON DUPLICATE KEY UPDATE
    unit_price = src.new_price;

SELECT sku, unit_price, stock_qty
FROM products_288
WHERE sku IN ('BK-01', 'PEN-02')
ORDER BY sku;

ROLLBACK;
```

As a result, both existing SKUs update to prices 56 and 6, while `stock_qty` **stays unchanged** because no assignment touches it in the UPDATE branch.

Note two MySQL-specific details:

1. With `INSERT ... SELECT ... ON DUPLICATE KEY UPDATE`, source value referencing and alias scoping differ from `VALUES (...) AS incoming`. Here we reference `src.new_price` from the derived table.
2. When `INSERT ... SELECT` has no `WHERE`, MySQL's parser can encounter ambiguity between `JOIN ... ON` and `ON DUPLICATE KEY UPDATE`. Adding `WHERE TRUE` is a common idiom to clarify grammar boundaries in such cases.

`WHERE TRUE` here is **not a business filter**; every source row is selected. It merely keeps parsing unambiguous. On real sources, place actual filters there instead of `TRUE`.

### Avoid Feeding Multi-Row Keys Without Defined Resolution

A staging table may contain multiple price updates for the same SKU over time. Feeding all of them into `INSERT ... SELECT` processes one SKU multiple times. It is safer to select **one row per SKU** upfront using timestamp/sequence and tie-breaking rules, or detect duplicates and reject the import.

## 13. Selecting the Latest Staging Data with ROW_NUMBER

Suppose a staging table stores multi-message history rather than one row per SKU:

```sql
CREATE TEMPORARY TABLE catalog_feed_288 (
    feed_id       BIGINT NOT NULL PRIMARY KEY,
    sku           VARCHAR(40) NOT NULL,
    product_name  VARCHAR(200) NOT NULL,
    new_price     DECIMAL(12, 2) NOT NULL,
    source_time   DATETIME(6) NOT NULL
) ENGINE = InnoDB;

INSERT INTO catalog_feed_288 (
    feed_id, sku, product_name, new_price, source_time
)
VALUES
    (10, 'BK-01', 'Notebook v1', 54.00, '2026-10-01 08:00:00'),
    (11, 'BK-01', 'Notebook v2', 58.00, '2026-10-03 08:00:00'),
    (12, 'PEN-02', 'New pen',     6.00, '2026-10-02 09:00:00'),
    (13, 'BK-01', 'Notebook v3', 59.00, '2026-10-03 08:00:00');
```

SKU `BK-01` has **two records sharing the latest `source_time`**, `feed_id = 11` and `feed_id = 13`.

If business rules agree on using `feed_id` as the tie-breaker, select:

```sql
WITH ranked AS (
    SELECT
        feed_id,
        sku,
        product_name,
        new_price,
        source_time,
        ROW_NUMBER() OVER (
            PARTITION BY sku
            ORDER BY source_time DESC, feed_id DESC
        ) AS rn
    FROM catalog_feed_288
)
SELECT feed_id, sku, product_name, new_price, source_time
FROM ranked
WHERE rn = 1
ORDER BY sku;
```

Result:

| sku | feed_id | product_name | new_price |
| --- | ---: | --- | ---: |
| BK-01 | 13 | Notebook v3 | 59.00 |
| PEN-02 | 12 | New pen | 6.00 |

### Combining Source Selection with INSERT ... SELECT

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
SELECT
    chosen.sku,
    chosen.product_name,
    chosen.new_price,
    0
FROM (
    SELECT
        f.sku,
        f.product_name,
        f.new_price,
        ROW_NUMBER() OVER (
            PARTITION BY f.sku
            ORDER BY f.source_time DESC, f.feed_id DESC
        ) AS rn
    FROM catalog_feed_288 AS f
) AS chosen
WHERE chosen.rn = 1
ON DUPLICATE KEY UPDATE
    product_name = chosen.product_name,
    unit_price   = chosen.new_price;

SELECT sku, product_name, unit_price
FROM products_288
WHERE sku IN ('BK-01', 'PEN-02')
ORDER BY sku;

ROLLBACK;
```

Now each source SKU has **at most one row**, so upsert logic no longer depends on the arbitrary order of multiple updates in a batch.

**Note:** this decides based on **latest staging record**, which does not by itself handle the case where **the target table already holds an even newer version**. Out-of-order feeds or bidirectional sync also require versioning and guards against overwriting newer data with older data.

## 14. Preventing Stale Messages from Overwriting Newer Ones

In a sync pipeline, two messages can arrive out of order:

```text
Message A: SKU BK-01, version 8, price 58
Message B: SKU BK-01, version 7, price 54
```

If B arrives after A and UPDATE unconditionally overwrites price, state **regresses** from version 8 down to version 7.

A table can store the source version:

```sql
CREATE TEMPORARY TABLE versioned_prices_288 (
    sku            VARCHAR(40) NOT NULL PRIMARY KEY,
    unit_price     DECIMAL(12, 2) NOT NULL,
    source_version BIGINT NOT NULL
) ENGINE = InnoDB;

INSERT INTO versioned_prices_288
    (sku, unit_price, source_version)
VALUES ('BK-01', 58.00, 8);
```

Upsert query implementing "accept new price only when incoming version is greater":

```sql
START TRANSACTION;

INSERT INTO versioned_prices_288
    (sku, unit_price, source_version)
VALUES ('BK-01', 54.00, 7) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = IF(
        incoming.source_version > source_version,
        incoming.unit_price,
        unit_price
    ),
    source_version = GREATEST(
        source_version,
        incoming.source_version
    );

SELECT sku, unit_price, source_version
FROM versioned_prices_288;

ROLLBACK;
```

Result retains **58.00 / version 8**.

In MySQL, assignments in a single-table update are generally evaluated left-to-right; placing the `unit_price` assignment **before** updating `source_version` ensures the comparison reads the old version. Never assume assignment evaluation order is identical across all dialects or multi-table updates.

For more complex versioning rules, design a dedicated source version/state column with explicit transaction and locking control. Most importantly, **the definition of "newer" must come from the source contract**, rather than trusting client clocks that may drift.

### MySQL Has No Separate WHERE Clause After ON DUPLICATE KEY UPDATE

You cannot copy PostgreSQL's pattern verbatim:

```sql
-- PostgreSQL, NOT MySQL:
ON CONFLICT (sku) DO UPDATE
SET unit_price = EXCLUDED.unit_price
WHERE EXCLUDED.source_version > target.source_version;
```

into MySQL. In MySQL, conditional updates can be expressed per assignment using `IF`/`CASE`, or handled via separate validation and controlled update steps.

## 15. Affected Row Counts: 1, 2, and 0 Do Not Simply Mean SKU Counts

With `INSERT ... ON DUPLICATE KEY UPDATE`, MySQL typically reports affected rows **per proposed row** with these semantics:

| Outcome | Typical Affected Rows |
| --- | ---: |
| New row inserted | 1 |
| Key collided and values actually changed | 2 |
| Key collided but assigned values were identical to stored values | 0 |

For example, starting from initial state:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES (
    'BK-01', 'Notebook A', 55.00, 10
) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price;

SELECT ROW_COUNT() AS affected_rows_for_statement;

ROLLBACK;
```

`BK-01` already exists and `unit_price` changed from 50 to 55, so standard reporting yields `ROW_COUNT()` = **2**, even though **only one product row** was actually updated.

### CLIENT_FOUND_ROWS and No-Ops

If the connection uses the `CLIENT_FOUND_ROWS` flag, updating an existing row **without changing any data** can report **1** instead of 0. Triggers or auto-updated columns can also affect observed change counts.

Therefore, never write application logic like:

```text
affectedRows == 2 → definitely two products changed
affectedRows == 1 → definitely inserted
affectedRows == 0 → definitely key not found
```

Those conclusions do not hold in general.

### In a Batch, Affected Rows Sum Per Proposed Row

A batch with one new insert, one changed update, and one no-op can return **1 + 2 + 0 = 3** affected rows under standard settings, even though the batch touched **three SKUs**.

When you need **exact counts of inserted vs. updated products** for audit reports, use explicit tracking mechanisms and business queries rather than relying solely on affected row totals.

## 16. AUTO_INCREMENT: No Promise of Contiguous IDs

In `products_288`:

```sql
product_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT
```

even when a proposed row collides on SKU and switches to the UPDATE branch, MySQL/InnoDB may have already allocated an auto-increment value during INSERT processing. This creates **gaps in the product_id sequence**.

Conceptual example:

```text
product_id: 1, 2, 3, 5, 8, ...
```

There is nothing abnormal about ID jumps caused by rollbacks, conflicts, retries, concurrency, or DBMS allocation mechanics.

**Never use AUTO_INCREMENT as a transaction counter, absolute chronological order, or proof that every integer between two IDs must exist.**

### Is LAST_INSERT_ID() a Way to Detect Insert vs. Update?

`LAST_INSERT_ID()` is mainly used to retrieve the auto-increment ID associated with a statement in a connection. However, driver behavior, multi-row statements, and conflict edge cases have subtleties. Never reverse-engineer operation type purely from this ID.

A pattern sometimes used to capture the existing row's ID when the UPDATE branch runs is:

```sql
-- MySQL: advanced pattern; use only when API/driver conventions are clear.
-- INSERT INTO products_288 (...)
-- VALUES (...) AS incoming
-- ON DUPLICATE KEY UPDATE
--     product_id = LAST_INSERT_ID(product_id),
--     unit_price = incoming.unit_price;
```

`LAST_INSERT_ID(product_id)` sets the value returned by `LAST_INSERT_ID()` for the connection per MySQL rules. It is **not a selector deciding which row is matched**, nor does it make conflicting multi-UNIQUE statements safe.

When you need the upserted row's ID afterward, check your connector/driver and MySQL version contract, and avoid conflating "row ID" with "affected row count".

## 17. NULL Values: Omitting a Column vs. Passing NULL

These three situations are distinct:

1. **Omitting a column** in `INSERT`: MySQL uses the column's `DEFAULT` if defined, or applies constraints and SQL mode rules.
2. **Explicitly passing NULL:** proposes a missing value; if the column is `NOT NULL`, this errors or behaves per SQL mode.
3. **In the UPDATE branch, omitting the assignment:** the existing value **is preserved**, aside from auto-updating columns or triggers.

Example with nullable `description`.

### Keeping the Old Description When Source Lacks a Value

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty, description
)
VALUES (
    'BK-01', 'Notebook A', 55.00, 10, NULL
) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price  = incoming.unit_price,
    description = COALESCE(
        incoming.description,
        description
    );

SELECT sku, unit_price, description
FROM products_288
WHERE sku = 'BK-01';

ROLLBACK;
```

Result: `unit_price = 55`, while `description` stays **'Initial edition'** because `incoming.description IS NULL` is interpreted as "no new description to replace it".

### What If You Want to Clear the Old Description?

If the source sends `NULL` meaning **"clear description"**, then `COALESCE(incoming.description, description)` is **wrong**, because it keeps the old text.

In that case you need:

```sql
description = incoming.description
```

to allow updating the column to `NULL`.

**You need an API contract distinguishing "field absent from payload" vs. "field present with null value"** if partial updates are supported. An `INSERT` statement has a fixed column list; mapping payloads to SQL must intentionally preserve that distinction.

### NULL in UNIQUE

In MySQL, a `UNIQUE` index on a **nullable** column normally permits multiple rows containing `NULL` in that column. Two rows with `NULL` in a nullable UNIQUE do not trigger a conflict to invoke an upsert.

By contrast, `PRIMARY KEY` forbids `NULL`.

Example:

```sql
CREATE TEMPORARY TABLE nullable_codes_288 (
    id   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(30) NULL UNIQUE,
    note VARCHAR(100)
) ENGINE = InnoDB;

INSERT INTO nullable_codes_288 (code, note)
VALUES (NULL, 'A'), (NULL, 'B');

SELECT id, code, note
FROM nullable_codes_288
ORDER BY id;
```

Both `code = NULL` rows coexist because a nullable UNIQUE does not treat them as identical codes.

If business logic requires "every entity has one unique code", consider `NOT NULL UNIQUE` or separating uncoded records instead of expecting upsert to match existing rows when `code = NULL`.

## 18. Collations: Differently Cased Strings Can Still Collide on UNIQUE

In MySQL, string comparisons depend on the column/index **collation**. A case-insensitive collation treats:

```text
BK-01
bk-01
```

as the same `UNIQUE(sku)` key.

Depending on collation, accents, trailing spaces, or Unicode equivalence rules can also affect key collision detection.

Therefore:

- Never assume SKUs with different casing will be inserted as two separate rows.
- Never assume all collations treat accents or case identically.
- Choose a collation reflecting your identity policy: are product codes case-sensitive or not?
- During ingestion, normalize SKUs (when specified by business rules) at the right layer and store one consistent representation.
- Before changing a UNIQUE column's collation, check whether previously distinct codes will suddenly collide.

**Upsert relies on the database's key comparison rules, not Java's `String.equals` or whatever comparison a developer assumes mentally.**

## 19. Composite UNIQUE: Identifying Across Multiple Columns

An inventory record may be identified by **(warehouse_id, sku)** rather than SKU alone.

```sql
CREATE TEMPORARY TABLE warehouse_stock_288 (
    warehouse_id INT NOT NULL,
    sku          VARCHAR(40) NOT NULL,
    stock_qty    INT NOT NULL DEFAULT 0,
    PRIMARY KEY (warehouse_id, sku)
) ENGINE = InnoDB;
```

The composite primary key permits:

```text
warehouse_id | sku    | stock_qty
-------------+--------+----------
1            | BK-01  | 10
2            | BK-01  | 20
```

Two distinct rows because they belong to two warehouses.

```sql
INSERT INTO warehouse_stock_288 (
    warehouse_id, sku, stock_qty
)
VALUES
    (1, 'BK-01', 10),
    (2, 'BK-01', 20);
```

Upserting with the **exact composite key**:

```sql
START TRANSACTION;

INSERT INTO warehouse_stock_288 (
    warehouse_id, sku, stock_qty
)
VALUES (1, 'BK-01', 15) AS incoming
ON DUPLICATE KEY UPDATE
    stock_qty = incoming.stock_qty;

SELECT warehouse_id, sku, stock_qty
FROM warehouse_stock_288
ORDER BY warehouse_id, sku;

ROLLBACK;
```

In-transaction result: warehouse 1 has `BK-01 = 15`, while warehouse 2 stays `BK-01 = 20`.

Do not create a separate `UNIQUE(sku)` if a SKU can appear in multiple warehouses. If a table has both `PRIMARY KEY(warehouse_id,sku)` and `UNIQUE(sku)`, an import for warehouse 2 will collide with the wrong constraint, breaking identity semantics.

In multi-tenant systems, `(tenant_id, external_id)` serves the exact same role.

## 20. Conditional Updates Inside the UPDATE Branch

MySQL has no standalone `WHERE` after `ON DUPLICATE KEY UPDATE` to filter which rows may update like a normal `UPDATE ... WHERE`. However, conditional expressions can be placed inside each assignment.

For example, update price only when the new price is non-negative:

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES ('BK-01', 'Notebook A', 65.00, 10) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = CASE
        WHEN incoming.unit_price >= 0
        THEN incoming.unit_price
        ELSE unit_price
    END;

SELECT sku, unit_price
FROM products_288
WHERE sku = 'BK-01';

ROLLBACK;
```

Result: `unit_price = 65`.

**Watch the INSERT branch too:** if the source brings a negative price for a **non-existent** SKU, the INSERT branch will still insert the negative price because the UPDATE-branch condition never runs. Valid data rules should be guarded by pre-statement validation or appropriate **CHECK constraints** in MySQL versions enforcing CHECK (MySQL 8.0.16+), in addition to UPDATE-branch expressions.

To prevent bad data, never guard only the conflict branch while ignoring the insert branch.

## 21. ON DUPLICATE KEY UPDATE Is Not REPLACE INTO

MySQL has a `REPLACE` statement:

```sql
-- MySQL syntax for illustration; DO NOT test on real data.
REPLACE INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES ('BK-01', 'Notebook A', 55.00, 12);
```

The name `REPLACE` can trick readers into thinking it means `UPDATE`. Semantically, when a key conflicts, `REPLACE` **deletes the existing row and inserts a brand-new row**. This can:

- Wipe out columns omitted from `REPLACE` because the new row gets defaults.
- Generate a new auto-increment ID.
- Impact foreign keys, triggers, and `DELETE`/`INSERT` cascades.
- Produce completely different consequences from updating a few columns in place.

Conversely, `INSERT ... ON DUPLICATE KEY UPDATE` keeps the existing target row and updates the specified columns via UPDATE semantics on conflict, while still firing relevant triggers and auto-updating columns per MySQL rules.

**Never use `REPLACE INTO` as shorthand for an updating upsert** when tables have foreign keys, audit trails, stable IDs, or omitted columns.

## 22. ON DUPLICATE KEY UPDATE vs. INSERT IGNORE

`INSERT IGNORE` ignores or downgrades certain errors according to MySQL/SQL mode rules, including duplicate keys. It is **not** a command that updates existing rows with newer data.

Meaning example:

```sql
-- MySQL: duplicate SKU row gets ignored rather than updating price.
-- Do not run if the goal is price synchronization.
--
-- INSERT IGNORE INTO products_288
--     (sku, product_name, unit_price, stock_qty)
-- VALUES ('BK-01', 'Notebook A', 55.00, 12);
```

With upsert:

```sql
INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES ('BK-01', 'Notebook A', 55.00, 12) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price;
```

the existing row updates its price.

Additionally, combining `INSERT IGNORE` with `ON DUPLICATE KEY UPDATE` and multiple UNIQUE indexes can turn certain errors into warnings under MySQL semantics. Never tack on `IGNORE` merely so a batch job "won't stop", as it can silently swallow data defects that need investigation.

### Goal Comparison

| Construct | When Key Does Not Exist | When Key Already Exists |
| --- | --- | --- |
| `INSERT` | Inserts | UNIQUE/PRIMARY duplicate error |
| `INSERT IGNORE` | Usually inserts if valid | Ignores or warns; does not update as requested |
| `INSERT ... ON DUPLICATE KEY UPDATE` | Inserts | Updates specified columns |
| `REPLACE INTO` | Inserts | Deletes old row and inserts new row |
| `UPDATE ... WHERE key=...` | Creates no new row | Updates matching rows |

The right choice depends on business intent: **create only**, **skip if present**, **update if present**, or **replace whole record**.

## 23. Triggers and Side Effects

An upsert can fire triggers attached to the target table. In MySQL, both INSERT and UPDATE triggers may engage during upsert execution, with firing rules depending on the branch taken and how MySQL processes proposed rows.

Accordingly, when a table has triggers:

- Do not assume "the UPDATE branch runs only UPDATE triggers and never touches INSERT triggers" in every phase.
- Inspect active triggers on the table, especially if they write audits, emit events, or mutate values before key checks.
- Avoid building idempotency logic on the assumption that triggers never fire when data is unchanged.
- Do not treat affected row counts as "business event counts" if triggers create side effects.

An upsert can also hit `FOREIGN KEY`, `CHECK`, `NOT NULL`, and `DEFAULT`/`ON UPDATE CURRENT_TIMESTAMP` rules. The UPDATE branch does not exempt post-update data validation.

If the system emits events outside the database, use proper transactional/outbox design so retries or unexpected trigger firings do not emit duplicate external events.

## 24. Concurrency: Two Writers Upserting the Same Key

One advantage of `INSERT ... ON DUPLICATE KEY UPDATE` is that attempting insert and handling collision happen in **one statement** under storage engine locking/constraint control. This avoids unsynchronized two-statement check-then-insert flows.

Yet concurrency still raises key questions:

- If two transactions concurrently send different new prices for one SKU, **which price wins last?**
- If one transaction replaces absolute stock while another adds a delta, which rule governs the outcome?
- Can two batches updating multiple SKUs in different orders trigger a **deadlock**?
- When the DBMS reports deadlock or lock wait timeout, can the app retry and **is retrying safe**?

InnoDB uses locking to maintain operational consistency, but **does not decide which message is business-wise "newer"**.

### Last Write Wins Is Not Always Right

Suppose:

```text
Source B: version 20 → price 100
Source A: version 19 → price 90
```

If Source A arrives afterward and the SQL unconditionally sets `unit_price = incoming.unit_price`, the price regresses to 90. The statement remains completely valid under UNIQUE.

For versioned sync, compare `source_version` as in section 14 or enforce controlled ordered delivery.

### Atomicity Does Not Mean Exactly-Once

An upsert statement executes atomically per InnoDB rules, yet if a client loses connection after sending the command, it may **not know whether the server committed**. Retrying state replacement vs. retrying delta accumulation has very different consequences.

When business rules require "apply an event at most once", use a **unique event ID** and transaction-level confirmation. Upsert alone does not provide that merely by being a single statement.

### Deadlocks, Retries, and Batch Ordering

In multi-key batches, two transactions acquiring locks in opposite orders can form a cycle. Sorting multi-key operations deterministically by business key reduces deadlock risk, though **it does not guarantee zero deadlocks**.

Applications must classify retryable errors, log sufficient context, bound retry attempts, and guarantee retried operations do not multiply business side effects.

## 25. How Do INSERT ... ON DUPLICATE KEY UPDATE and MERGE Differ?

Standard SQL `MERGE` and implementations in other DBMSs express multiple branches: when source matches target, UPDATE/DELETE; when unmatched, INSERT, sometimes with additional predicates.

By contrast, MySQL's `ON DUPLICATE KEY UPDATE` is driven by a **PRIMARY/UNIQUE violation during INSERT**, followed by an UPDATE.

Conceptual comparison:

```text
MySQL:
  Attempt INSERT
    ├── No UNIQUE violation → INSERT
    └── UNIQUE violation    → UPDATE

MERGE (conceptual):
  Match source to target via ON condition
    ├── MATCHED             → UPDATE/DELETE/...
    └── NOT MATCHED         → INSERT/...
```

Therefore, do not treat the two constructs as identical:

- `MERGE` matches via an **explicitly written ON condition**, depending on DBMS.
- MySQL upsert has no arbitrary conflict target or ON join predicate like that.
- `MERGE` supports multiple branches and imposes cardinality requirements per target row.
- MySQL upsert can trigger on any UNIQUE index, even if that was not the key the application intended.

In systems that support `MERGE`, handling complex multi-branch rules also comes with multi-row matching caveats; it is not automatically safer if identity and cardinality are wrong.

## 26. PostgreSQL ON CONFLICT: Important Differences

PostgreSQL uses different syntax:

```sql
-- PostgreSQL, does NOT run on MySQL
INSERT INTO products (sku, product_name, unit_price)
VALUES ('BK-01', 'Notebook A', 55.00)
ON CONFLICT (sku) DO UPDATE
SET unit_price = EXCLUDED.unit_price;
```

Differences:

1. `ON CONFLICT (sku)` lets you explicitly name the **conflict target** on `sku` (or a matching unique constraint/index).
2. `EXCLUDED.unit_price` references the proposed value in PostgreSQL syntax.
3. PostgreSQL provides both `DO NOTHING` and `DO UPDATE` with distinct rules and filters.
4. `ON CONFLICT DO UPDATE ... WHERE ...` lets you decide whether to update based on old/new record values.

Never copy:

```sql
ON DUPLICATE KEY UPDATE ...
```

into PostgreSQL, and never use:

```sql
ON CONFLICT (sku) DO UPDATE ...
```

in MySQL.

### SQLite and MariaDB

- **SQLite** provides `ON CONFLICT ... DO UPDATE` upsert syntax under SQLite rules, not identical to MySQL. Data types, UNIQUE handling, and new-value references differ.
- **MariaDB** supports `INSERT ... ON DUPLICATE KEY UPDATE`, yet differs from modern MySQL in version details, alias syntax, and `VALUES()` usage. Always consult docs for the exact MariaDB branch deployed.

Seeing the shared label "upsert" is never enough to copy/paste syntax or assume identical conflict behavior.

## 27. Usage in Java/JDBC and Application Systems

When called from Java, the SQL is typically executed via `PreparedStatement`:

```java
String sql = """
    INSERT INTO products_288
        (sku, product_name, unit_price, stock_qty)
    VALUES (?, ?, ?, ?) AS incoming
    ON DUPLICATE KEY UPDATE
        product_name = incoming.product_name,
        unit_price   = incoming.unit_price,
        stock_qty    = incoming.stock_qty
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, sku);
    ps.setString(2, productName);
    ps.setBigDecimal(3, unitPrice);
    ps.setInt(4, stockQty);

    int affectedRows = ps.executeUpdate();
    // affectedRows does not default to "number of products changed".
}
```

This Java snippet illustrates **parameter binding** only; it omits connection setup, transaction management, validation, and error handling, and assumes a MySQL version supporting `AS incoming`.

### Responsibilities Remaining in the Application Layer

- Validate `sku` is valid and non-empty per business rules.
- Validate non-negative price and valid stock quantities.
- Clarify whether payloads represent absolute state or delta events.
- Handle retries on deadlock/timeout with an idempotent policy.
- Never rely on `affectedRows == 1` to guarantee INSERT, given `CLIENT_FOUND_ROWS` and no-op cases.
- Use proper JDBC/MySQL APIs if record IDs are needed rather than inferring from `AUTO_INCREMENT` order.
- Manage connections and transactions properly, especially when multi-table upserts must commit or roll back atomically.

Prepared statements protect **parameter values**, and do not allow `?` placeholders for table or column names; those belong to schema and identifier handling.

## 28. Error Handling and Avoiding Masked Data Defects

Not every error should turn into an upsert. `ON DUPLICATE KEY UPDATE` defines handling for **key conflicts** only; other failures still occur:

- `NOT NULL`: cannot write missing values into required columns.
- `CHECK`: invalid price or stock (in MySQL versions enforcing CHECK).
- `FOREIGN KEY`: referencing a non-existent parent entity.
- Type conversion failures or numeric overflow.
- Secondary UNIQUE collision when the UPDATE branch modifies data.
- Deadlock or lock wait timeout.
- Insufficient `INSERT`/`UPDATE` or column-level privileges.

When a batch fails, never assume "prior rows definitely committed" or "all rows definitely rolled back" without checking the storage engine, transaction state, statement execution mode, and error policy. With InnoDB tables inside a transaction, rollback is the foundation for safety, though the application must still manage transaction state after errors.

### Transaction Pattern for Related Multi-Step Operations

```sql
START TRANSACTION;

-- 1. Optionally record event_id in a dedup table (if design requires).
-- 2. Upsert product or inventory.
-- 3. Write audit log or update related tables in the same transaction.

-- COMMIT;   -- only when every step succeeds
ROLLBACK;    -- practice example discarding changes
```

When workflows span systems outside MySQL, committing a DB transaction **does not make HTTP calls or message broker publishes atomic**. Robust architectures pair DB transactions with the outbox pattern and idempotent consumers, which is an architectural extension beyond single-table SQL.

## 29. Data Type and Implicit Conversion Pitfalls

A UNIQUE key can use strings, numbers, or multiple columns. MySQL applies **implicit type conversions** and collations depending on SQL mode.

For example, suppose a numeric column receives string codes:

```text
source: '00123'
column: INT
```

Storing into `INT` strips leading zeros, turning `'00123'` and `'123'` into the exact same value. For identifier codes where leading zeros carry meaning, `VARCHAR`/`CHAR` with an appropriate collation is usually right.

For currency, prefer `DECIMAL(p,s)` over binary floating-point types when exact precision to the smallest currency unit is required. Never pass money via `double` expecting exact decimal representation.

### Key Names and Empty Strings

An empty string `''` is not `NULL` in MySQL. If `sku VARCHAR(...) NOT NULL UNIQUE`, an empty string **does not violate NOT NULL**, and can be inserted as a "unique" SKU unless prohibited by explicit rules.

Enforce blank/empty-string checks at the data or validation layer; never rely on `NOT NULL` alone to reject invalid codes.

## 30. Performance and Indexing for Upserts

In MySQL/InnoDB, inserts and conflict checks depend on index layout, key distribution, contention, and batch size.

Key guidelines:

- Place `PRIMARY KEY`/`UNIQUE` **on actual business keys**, not artificial UNIQUEs added just to trigger upserts.
- Every secondary index adds write and maintenance overhead; excessive UNIQUEs multiply conflict checks and collision points.
- Batching reduces network round trips vs. single-row statements, though oversized batches lengthen transactions and hold locks longer.
- Transactions touching hot keys suffer lock contention.
- When sources contain multiple rows per key, **pre-normalizing** avoids redundant repeated updates.
- Even a no-op upsert incurs key-lookup and branch-evaluation cost.
- `AUTO_INCREMENT`, triggers, and secondary indexes impact throughput and logging.

There is no single "universally optimal batch size". Benchmark throughput, latency, deadlock/timeout rates, actual modified rows, and load on source/target tables using representative data.

**Correct semantics first, optimization second.** A blazingly fast batch that updates the wrong price due to UNIQUE confusion is not a successful optimization.

## 31. Common Mistakes

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Inserts duplicate SKU instead of UPDATE | `sku` lacks `UNIQUE`, or collation/normalization mismatch | Define the proper business key |
| Upsert runs yet updates a different product | Multiple UNIQUEs and one row hits different target rows | Eliminate identity conflicts; do not rely on MySQL's choice |
| Price unchanged despite passing new price | UPDATE branch omits `unit_price` assignment | Inspect assignment list |
| Sent stock=12 but stock became 22 | Used `old + incoming` instead of replacement | Clarify absolute state vs. delta |
| Retries double counter values | Non-idempotent accumulation | Use event IDs and transactional dedup |
| Price regresses to older version | Out-of-order messages without version checks | Enforce version/source sequence rules |
| MySQL warns `VALUES()` is deprecated | Using legacy reference syntax | Switch to row alias on supported MySQL |
| `VALUES (...) AS incoming` errors on old server | Server version predates row alias support | Use syntax compatible with server version |
| `INSERT ... SELECT ... ON DUPLICATE` syntax error | Parser `ON` ambiguity | Add `WHERE TRUE` or clarify SELECT structure |
| Batch with multiple rows per SKU yields confusing results | Staging did not select one row per key | Dedup/rank with tie-breaking rules |
| Affected rows = 2 when only one SKU changed | MySQL counts a changed UPDATE as 2 | Do not equate affected rows with SKU count |
| Affected rows = 0 when SKU exists | Key collided with unchanged values | Account for no-ops and `CLIENT_FOUND_ROWS` |
| Gaps in AUTO_INCREMENT IDs | ID pre-allocation, conflicts, rollbacks, concurrency | Never expect contiguous IDs |
| Unintentionally overwrites description to NULL | `description = incoming.description` on omitted fields | Define partial-update contract |
| Fails to update when `code = NULL` | Nullable UNIQUE permits multiple NULLs | Require non-NULL codes or split uncoded flow |
| `REPLACE INTO` drops side column data | REPLACE deletes and reinserts instead of UPDATE | Use targeted upsert |
| `INSERT IGNORE` skips changes | IGNORE is not UPDATE | Use ON DUPLICATE when updates are intended |
| Two tenants with same SKU collide | Defined `UNIQUE(sku)` instead of `UNIQUE(tenant_id,sku)` | Fix business key scope |
| Triggers emit unintended audit entries | Side effects from insert/update branches | Audit triggers and idempotency |
| Throughput drops during large imports | Indexes, long batches, contention, triggers | Measure and tune after logic is sound |

## 32. Practice Exercises

The exercises below use temporary tables `products_288`, `daily_counters_288`, `warehouse_stock_288`, and `catalog_feed_288` created earlier in this lesson. If reading selectively, create the needed tables from the corresponding sections.

Always **predict the outcome before running**. For write exercises, run inside a transaction and `ROLLBACK` so exercises stay independent.

### Exercise 1. Insert or Update?

`products_288` already contains SKUs `BK-01`, `PEN-02`, `BAG-03`. An upsert sends `('MUG-04', 'Ceramic mug', 80.00, 6)`. Which branch runs? How many products are in the table before rollback?

### Exercise 2. Duplicate SKU

Send `BK-01` with price 55 and stock 12 using alias `AS incoming`, updating both price and stock to the proposed values. What are the new price and stock?

### Exercise 3. Omitting Description from UPDATE

An upsert for `BK-01` includes `description='New edition'` in `VALUES`, while the UPDATE clause assigns only `unit_price`. Is the old description kept or replaced?

### Exercise 4. Absolute Stock vs. Delta

Initial stock for `BK-01` is 10. If the source sends 7, compare the outcomes of:

- `stock_qty = incoming.stock_qty`.
- `stock_qty = stock_qty + incoming.stock_qty`.

What happens when the message is resent?

### Exercise 5. Syntax for Referencing New Values

Rewrite `unit_price = VALUES(unit_price)` using the modern MySQL recommended alias syntax. Which versions matter?

### Exercise 6. Affected Rows

Predict the **standard** affected row counts for:

- Inserting a new SKU.
- Updating an existing SKU with a different price.
- Updating an existing SKU where all assigned values are unchanged.

Explain why this number cannot be treated as the count of physical rows created or modified.

### Exercise 7. Multiple UNIQUEs

A table has `UNIQUE(email)` and `UNIQUE(username)`. Incoming data collides with A's email and B's username. Why is `ON DUPLICATE KEY UPDATE` not a valid algorithm to "merge A and B"?

### Exercise 8. Multi-SKU Batch

Write one `INSERT ... VALUES (...), (...), (...) AS incoming ON DUPLICATE KEY UPDATE` statement updating `BK-01`, `PEN-02`, and inserting `MUG-04`. Ensure `BAG-03` remains untouched.

### Exercise 9. Selecting the Latest Price from Staging

`catalog_feed_288` holds multiple rows for `BK-01`, two of which share the same `source_time`. Write `ROW_NUMBER() OVER (PARTITION BY sku ORDER BY source_time DESC, feed_id DESC)` and keep only `rn=1`.

### Exercise 10. INSERT ... SELECT and Parser

Write an upsert from `incoming_prices_288` to update `unit_price` for existing SKUs. Why can `WHERE TRUE` be helpful right before `ON DUPLICATE KEY UPDATE`?

### Exercise 11. NULL and Partial Updates

`BK-01` has `description='Initial edition'`. Source sends `description=NULL`. Write two assignments:

- Keep the old description when source is `NULL`.
- Clear the old description when source is `NULL`.

### Exercise 12. Composite Key by Warehouse

Create two rows `(warehouse_id=1,sku='BK-01')` and `(warehouse_id=2,sku='BK-01')`. Does upserting `(1,'BK-01',15)` affect warehouse 2? Why?

### Exercise 13. Counter Upsert and Retry

Send the statement incrementing `hit_count` by 1 for the same `counter_key` twice. What is the result? If it was actually **one retried event**, what else does the system need?

### Exercise 14. Do Not Overwrite Newer Version with Older Version

A SKU currently has `source_version=8` and price 58. Source sends version 7, price 54. Write `IF`/`GREATEST` in the UPDATE branch so the older record does not roll back data.

### Exercise 15. Comparing REPLACE, IGNORE, and ON DUPLICATE

For an existing SKU, explain the differences among `INSERT IGNORE`, `REPLACE INTO`, and `INSERT ... ON DUPLICATE KEY UPDATE`. Which one risks deleting and reinserting the row?

### Exercise 16. Multi-Tenant Sync Design

A system has `tenant_id` and `sku`, where each tenant may use the same SKU. Which UNIQUE constraint should be used? If only `UNIQUE(sku)` exists, what goes wrong?

### Exercise 17. Architecture Question

One API receives new product state, while another queue receives stock-in events. Which uses **replacement**, and which uses **accumulation**? Why might the two require different version vs. event IDs?

## 33. Solution Hints

### Exercise 1

`MUG-04` does not exist yet, so the **INSERT** branch runs. Inside the transaction there are four products: `BK-01`, `PEN-02`, `BAG-03`, and `MUG-04`. After `ROLLBACK`, it returns to the original three products.

### Exercise 2

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES ('BK-01', 'Notebook A', 55.00, 12) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price,
    stock_qty  = incoming.stock_qty;

SELECT sku, unit_price, stock_qty
FROM products_288
WHERE sku = 'BK-01';

ROLLBACK;
```

Result is **55.00** and **12**; stock is not added onto the old number.

### Exercise 3

In the UPDATE branch, `description` **keeps 'Initial edition'** because no assignment updates it. Columns appearing in `VALUES` but omitted from `ON DUPLICATE KEY UPDATE` are not automatically updated on conflict.

### Exercise 4

- Replacement: `stock_qty = 7`; retrying the same data remains 7.
- Accumulation: `stock_qty = 10 + 7 = 17`; another retry pushes it to **24**.

For deltas, duplicate event protection is required.

### Exercise 5

```sql
INSERT INTO products_288 (
    sku, product_name, unit_price
)
VALUES ('BK-01', 'Notebook A', 55.00) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = incoming.unit_price;
```

Row aliases after `VALUES` require a supported MySQL version, starting at **MySQL 8.0.19**. The `VALUES(column)` function inside UPDATE is legacy and deprecated in MySQL from **8.0.20**.

### Exercise 6

Typically **1 / 2 / 0** respectively for new insert, changed update, and no-op update. With `CLIENT_FOUND_ROWS`, a no-op reports 1. Never use affected rows to deduce exact per-row operation types across a batch.

### Exercise 7

A proposed row matching A's `email` and B's `username` points to **two different target rows**. There is no automatic rule picking the right identity or merging customers. You need source verification, identity resolution rules, and conflict handling before upserting.

### Exercise 8

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
VALUES
    ('BK-01',  'Notebook A new', 55.00, 12),
    ('PEN-02', 'Blue pen new',    6.00, 80),
    ('MUG-04', 'Ceramic mug',    80.00,  6)
AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price = incoming.unit_price,
    stock_qty = incoming.stock_qty;

ROLLBACK;
```

`BAG-03` is not in the batch and remains unmodified.

### Exercise 9

```sql
WITH ranked AS (
    SELECT
        feed_id, sku, product_name, new_price, source_time,
        ROW_NUMBER() OVER (
            PARTITION BY sku
            ORDER BY source_time DESC, feed_id DESC
        ) AS rn
    FROM catalog_feed_288
)
SELECT sku, feed_id, product_name, new_price
FROM ranked
WHERE rn = 1
ORDER BY sku;
```

Results: `BK-01 → feed_id 13` and `PEN-02 → feed_id 12`. `feed_id DESC` breaks ties at equal timestamps.

### Exercise 10

```sql
START TRANSACTION;

INSERT INTO products_288 (
    sku, product_name, unit_price, stock_qty
)
SELECT
    src.sku,
    CONCAT('Product ', src.sku),
    src.new_price,
    0
FROM (
    SELECT sku, new_price
    FROM incoming_prices_288
) AS src
WHERE TRUE
ON DUPLICATE KEY UPDATE
    unit_price = src.new_price;

ROLLBACK;
```

`WHERE TRUE` avoids `ON` syntax ambiguity in `INSERT ... SELECT ... ON DUPLICATE KEY UPDATE` across MySQL parser paths. Prepare the source set properly before upserting.

### Exercise 11

Preserve when source lacks value:

```sql
description = COALESCE(incoming.description, description)
```

Clear on explicit `NULL`:

```sql
description = incoming.description
```

The choice depends on how the API distinguishes "description omitted" vs. "clear description".

### Exercise 12

```sql
PRIMARY KEY (warehouse_id, sku)
```

ensures `(1,'BK-01')` and `(2,'BK-01')` are two separate records. Upserting warehouse 1 does not touch warehouse 2 unless another UNIQUE index collides unexpectedly.

### Exercise 13

Sending `hit_count = hit_count + 1` twice for the same key yields **2**. If it was a retried event, you need a unique `event_id` and transactional tracking so the delta applies only once.

### Exercise 14

```sql
INSERT INTO versioned_prices_288 (
    sku, unit_price, source_version
)
VALUES ('BK-01', 54.00, 7) AS incoming
ON DUPLICATE KEY UPDATE
    unit_price = IF(
        incoming.source_version > source_version,
        incoming.unit_price,
        unit_price
    ),
    source_version = GREATEST(
        source_version,
        incoming.source_version
    );
```

The existing version 8 / price 58 record is preserved. Wrap in a transaction with rollback if you want to leave the practice table untouched.

### Exercise 15

- `INSERT IGNORE`: skips duplicate keys or downgrades errors per MySQL rules without updating existing prices.
- `REPLACE INTO`: **deletes the existing row and inserts a new row**, affecting IDs, foreign keys, triggers, and defaults.
- `ON DUPLICATE KEY UPDATE`: updates specified columns on the existing row upon conflict.

Never treat REPLACE as synonymous with UPDATE.

### Exercise 16

The proper constraint is:

```sql
UNIQUE KEY uq_tenant_sku (tenant_id, sku)
```

or using that pair as `PRIMARY KEY` if suitable. A standalone `UNIQUE(sku)` forbids or collides across tenants sharing a SKU, violating data rules.

### Exercise 17

The API sending **product state** can use:

```sql
unit_price = incoming.unit_price,
stock_qty = incoming.stock_qty
```

when values represent complete snapshots with a version guarding against older overwrites.

The queue sending **stock-in events** can use:

```sql
stock_qty = stock_qty + incoming.stock_qty
```

while guarding against applying any event twice, typically via a unique event ID in the same transaction. Version and event ID solve different problems: **state ordering** vs. **action identity**.

## 34. Pre-Deployment Checklist for MySQL Upsert

Before putting `INSERT ... ON DUPLICATE KEY UPDATE` into production, answer each item in turn:

1. **What is the business identifier?** SKU, external ID, email, or a `(tenant_id, sku)` pair?
2. **Does that column have a real `PRIMARY KEY`/`UNIQUE`?** Without it, duplicates are inserted instead of updated.
3. **What other UNIQUEs exist on the table?** Could one incoming message collide with multiple distinct rows via those UNIQUEs?
4. **Does the source send state or deltas?** Using `= incoming.value` vs. `= old + incoming.value` are two different contracts.
5. **Can the same message be resent?** If so, is the operation idempotent; is an event ID required?
6. **Does the message carry a source version or timestamp?** Do you need to block older messages from overwriting newer ones?
7. **What does NULL mean?** Field omitted, missing data, or instruction to clear the old value?
8. **Can batches hold multiple rows per key?** If so, select one winning row by rule or reject invalid data.
9. **Which MySQL version is running?** Post-`VALUES` row alias syntax and `VALUES(column)` support depend on version.
10. **Are affected row counts used in business logic?** Do not read 2 affected rows as two products.
11. **Are there AUTO_INCREMENT, triggers, foreign keys, or CHECK constraints?** Anticipate side effects and constraint errors.
12. **Must this run atomically with other tables?** A single-table upsert does not make multi-step workflows atomic.
13. **How are concurrency and retries handled?** Design strategies for deadlocks, timeouts, and uncertain outcomes.
14. **Is auditing needed?** Store source ID, version, timestamps, actor, and before/after values when business rules require it.
15. **Do you really need only a wide current-state table?** For history, maintain an event/version table rather than continuously overwriting only the latest row.

### Conclusion

**`INSERT ... ON DUPLICATE KEY UPDATE` is MySQL's upsert mechanism driven by primary key or unique index collisions.** It folds "insert if absent, update if present" into a single statement, yet it does not replace business key design, version precedence, `NULL` handling, or retry protection.

To use it safely, define accurate `PRIMARY KEY`/`UNIQUE` keys, clarify whether incoming values represent **state or deltas**, prefer row aliases in modern MySQL, deduplicate multi-version source sets, and never infer results from affected row counts or implicit ordering. For high-consistency synchronization, pair upserts with **data constraints, transactions, version/event IDs, and concurrency strategies**.
