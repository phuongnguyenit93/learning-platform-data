# Multi-Column Updates and Evaluation Rules by DBMS

## 1. Why Does Evaluation Order in UPDATE Matter?

The `UPDATE` statement modifies existing rows in a table. A single statement can modify multiple columns:

~~~sql
UPDATE inventory_products
SET
    unit_price = 115.00,
    stock_qty = 8,
    product_status = 'ACTIVE'
WHERE product_id = 1;
~~~

This example is straightforward because every right-hand side (RHS) of `SET` is an independent value. A trickier question arises when an assignment expression **references a column modified by another assignment in the same UPDATE statement**:

~~~sql
UPDATE swap_demo
SET
    a = b,
    b = a
WHERE id = 1;
~~~

If the initial values are `a = 10`, `b = 20`, will the result be `a = 20`, `b = 10`?

**There is no single answer across all database management systems.** In PostgreSQL, RHS expressions in `SET` read the row's **pre-update** values, so the statement above swaps them. In MySQL for a **single-table** update, assignments are typically evaluated **left to right**, so the statement above usually yields `a = 20`, `b = 20`. In MySQL **multi-table** updates, assignment evaluation order is **not guaranteed** the way it is in single-table updates.

This is why a SQL statement can run without errors yet silently corrupt data when migrated across DBMSs.

This lesson belongs to the **Database SQL** module, chapter **Updates and Deletes**, focusing on these skills:

1. Writing `UPDATE ... SET` to update multiple columns in a single statement.
2. Understanding old values, new values, and cross-dependencies between assignments.
3. Distinguishing PostgreSQL, MySQL, SQL Server, SQLite, and Oracle in syntax, updating from another source, and limitations.
4. Using `CASE`, `NULL`, `DEFAULT`, and arithmetic expressions properly.
5. Avoiding non-deterministic updates when `UPDATE ... FROM` or `UPDATE ... JOIN` matches multiple source rows.
6. Managing transactions, concurrent updates, constraints, affected row counts, and retrieving data after UPDATE.

## 2. Creating Sample Data

The DDL statements and general examples below use **PostgreSQL**. Examples for other DBMSs will be clearly labeled. Practice on a dedicated database; never run examples arbitrarily against real production data.

### 2.1. Products Table

~~~sql
CREATE TABLE inventory_products (
    product_id     INTEGER PRIMARY KEY,
    sku            VARCHAR(30) NOT NULL UNIQUE,
    product_name   VARCHAR(100) NOT NULL,
    category_id    INTEGER NOT NULL,
    unit_price     NUMERIC(12, 2) NOT NULL,
    previous_price NUMERIC(12, 2),
    stock_qty      INTEGER NOT NULL,
    reorder_level  INTEGER NOT NULL,
    product_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    version_no     INTEGER NOT NULL DEFAULT 1,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_inventory_price CHECK (unit_price >= 0),
    CONSTRAINT chk_inventory_stock CHECK (stock_qty >= 0),
    CONSTRAINT chk_inventory_reorder CHECK (reorder_level >= 0),
    CONSTRAINT chk_inventory_version CHECK (version_no >= 1),
    CONSTRAINT chk_inventory_status CHECK (
        product_status IN (
            'ACTIVE', 'OUT_OF_STOCK', 'ARCHIVED'
        )
    )
);
~~~

Columns to note:

| Column | Meaning |
| --- | --- |
| `product_id` | Primary key, used to update the exact product |
| `unit_price` | Current selling price, must be non-negative |
| `previous_price` | Saved old price; may be `NULL` |
| `stock_qty` | Current stock quantity, non-negative |
| `reorder_level` | Restock alert threshold |
| `product_status` | ACTIVE, OUT_OF_STOCK, or ARCHIVED |
| `version_no` | Version number used for optimistic locking |
| `updated_at` | Timestamp that should be actively updated in `UPDATE` statements |

Insert five products:

~~~sql
INSERT INTO inventory_products (
    product_id, sku, product_name, category_id,
    unit_price, previous_price, stock_qty,
    reorder_level, product_status
)
VALUES
    (1, 'BK-01', 'So A',      10, 100.00, NULL,  5, 2, 'ACTIVE'),
    (2, 'BK-02', 'So B',      10, 200.00, NULL,  0, 3, 'OUT_OF_STOCK'),
    (3, 'PN-01', 'But A',     20,  50.00, NULL, 12, 5, 'ACTIVE'),
    (4, 'KB-01', 'Ban phim',  30, 800.00, NULL,  2, 2, 'ACTIVE'),
    (5, 'PN-02', 'But B',     20,  40.00, NULL,  1, 2, 'ARCHIVED');
~~~

| ID | SKU | Category | Price | Previous Price | Stock | Reorder | Status |
| ---: | --- | ---: | ---: | --- | ---: | ---: | --- |
| 1 | BK-01 | 10 | 100.00 | NULL | 5 | 2 | ACTIVE |
| 2 | BK-02 | 10 | 200.00 | NULL | 0 | 3 | OUT_OF_STOCK |
| 3 | PN-01 | 20 | 50.00 | NULL | 12 | 5 | ACTIVE |
| 4 | KB-01 | 30 | 800.00 | NULL | 2 | 2 | ACTIVE |
| 5 | PN-02 | 20 | 40.00 | NULL | 1 | 2 | ARCHIVED |

### 2.2. Price Adjustment Rules Table

~~~sql
CREATE TABLE price_rules (
    category_id    INTEGER PRIMARY KEY,
    percent_change NUMERIC(7, 2) NOT NULL
);

INSERT INTO price_rules (category_id, percent_change)
VALUES
    (10,  10.00),
    (20, -10.00),
    (30,   5.00);
~~~

The sales department wants to raise prices by 10% for category 10, lower prices by 10% for category 20, and raise prices by 5% for category 30. Accordingly:

~~~text
Category 10: 100 → 110; 200 → 220
Category 20:  50 →  45;  40 →  36
Category 30: 800 → 840
~~~

However, when updating only `product_status = 'ACTIVE'`, products 2 and 5 will **not change**. The primary key `price_rules.category_id` guarantees **at most one rule** per product category.

### 2.3. Avoiding Mutating Data Across Examples

The UPDATE operations in this lesson should be practiced **independently**. In PostgreSQL, you can wrap each example with:

~~~sql
BEGIN;

UPDATE inventory_products
SET unit_price = 115.00
WHERE product_id = 1;

SELECT product_id, unit_price
FROM inventory_products
WHERE product_id = 1;

ROLLBACK;
~~~

Inside the transaction, SELECT observes the changed price; after ROLLBACK, the table data returns to its pre-example state provided there are no out-of-transaction side effects. Do not use this technique in production without considering triggers, transactions, permissions, and concurrent activity. All expected results in this lesson are based on the **initial sample table**, unless noted otherwise.

## 3. Multi-Column SET Syntax

Basic structure:

~~~sql
UPDATE ten_bang
SET
    cot_1 = bieu_thuc_1,
    cot_2 = bieu_thuc_2,
    cot_3 = bieu_thuc_3
WHERE dieu_kien_chon_hang;
~~~

Within a single statement:

- `UPDATE` specifies the target table.
- `SET` lists the columns to change and their new value expressions.
- `WHERE` selects **rows** to update, not columns.
- Columns **not listed in `SET`** generally stay unchanged, except for auto-generated mechanisms, triggers, or related schema rules.
- Every post-update value must satisfy `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and other constraints.

### 3.1. Updating Multiple Independent Constants

~~~sql
BEGIN;

UPDATE inventory_products
SET
    unit_price = 115.00,
    stock_qty = 8,
    product_status = 'ACTIVE',
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1
RETURNING
    product_id, sku, unit_price,
    stock_qty, product_status, updated_at;

ROLLBACK;
~~~

For product 1, the result has `unit_price = 115`, `stock_qty = 8`, `product_status = 'ACTIVE'`. `RETURNING` is PostgreSQL syntax for returning the row's values after UPDATE. The exact timestamp depends on execution time.

You do not have to list columns in `SET` in the same order declared in `CREATE TABLE`.

### 3.2. Self-Referencing Expressions on the Same Column

~~~sql
BEGIN;

UPDATE inventory_products
SET
    stock_qty = stock_qty + 3,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1
RETURNING product_id, stock_qty, version_no;

ROLLBACK;
~~~

Product 1 initially has `stock_qty = 5`, `version_no = 1`, so the result is `8` and `2`. These two assignments **self-reference their own column** and do not read a column modified by another assignment.

### 3.3. Omitting WHERE Can Modify the Whole Table

~~~sql
-- DANGEROUS: can modify all rows!
UPDATE inventory_products
SET
    product_status = 'ARCHIVED',
    stock_qty = 0;
~~~

This is valid syntax if the new values do not violate constraints. Without `WHERE`, the DBMS can update the entire table.

Before modifying data, preview the scope:

~~~sql
SELECT
    product_id, sku, stock_qty, product_status
FROM inventory_products
WHERE category_id = 10
  AND product_status = 'ACTIVE';
~~~

Then use **the exact same condition** in UPDATE. For high-impact operations, use transactions, backups or recovery plans, and monitor the number of rows actually modified.

## 4. Old Values and New Values in SET Expressions

### 4.1. Example: Saving the Old Price and Increasing the Price

Product 1 has old price `100.00`. To store `previous_price = 100.00` and set `unit_price = 110.00`:

~~~sql
BEGIN;

UPDATE inventory_products
SET
    previous_price = unit_price,
    unit_price = ROUND(unit_price * 1.10, 2)
WHERE product_id = 1
RETURNING
    product_id, previous_price, unit_price;

ROLLBACK;
~~~

In PostgreSQL, the result is:

| product_id | previous_price | unit_price |
| ---: | ---: | ---: |
| 1 | 100.00 | 110.00 |

Logical reasoning:

~~~text
Old row:
    previous_price = NULL
    unit_price     = 100

Evaluate RHS expressions from old row:
    new_previous_price = old_unit_price
                       = 100
    new_unit_price     = ROUND(old_unit_price * 1.10, 2)
                       = 110

Row after UPDATE:
    previous_price = 100
    unit_price     = 110
~~~

PostgreSQL does not treat assignments inside one `SET` as mini-UPDATE statements executed sequentially from top to bottom; every ordinary RHS reads the row's **pre-update** data.

### 4.2. Swapping Two Columns in PostgreSQL

Create a test table:

~~~sql
CREATE TABLE swap_demo (
    id INTEGER PRIMARY KEY,
    a INTEGER NOT NULL,
    b INTEGER NOT NULL
);

INSERT INTO swap_demo (id, a, b)
VALUES (1, 10, 20);
~~~

Try swapping:

~~~sql
BEGIN;

UPDATE swap_demo
SET
    a = b,
    b = a
WHERE id = 1
RETURNING a, b;

ROLLBACK;
~~~

PostgreSQL result:

~~~text
Before: a = 10, b = 20
After:  a = 20, b = 10
~~~

The RHS of `a = b` reads the old `b` (20), while the RHS of `b = a` reads the old `a` (10).

PostgreSQL also supports tuple assignment syntax for multiple columns:

~~~sql
BEGIN;

UPDATE swap_demo
SET (a, b) = (b, a)
WHERE id = 1
RETURNING a, b;

ROLLBACK;
~~~

This syntax expresses the swap intent explicitly, though not all DBMSs support it in the same form.

### 4.3. MySQL Single-Table UPDATE: Left-to-Right Assignment in Many Cases

In MySQL, the documentation states that assignments in a **single-table UPDATE** are generally evaluated **from left to right**. Thus the same statement:

~~~sql
-- MySQL single-table, with a = 10 and b = 20.
UPDATE swap_demo
SET
    a = b,
    b = a
WHERE id = 1;
~~~

typically proceeds as:

~~~text
a = b  → a becomes 20
b = a  → b reads the newly assigned a, so it becomes 20

Result: a = 20, b = 20
~~~

This is **not a swap**.

Second example:

~~~sql
UPDATE swap_demo
SET
    a = a + 1,
    b = a
WHERE id = 1;
~~~

Starting from `(a,b) = (10,20)`:

| System | a after UPDATE | b after UPDATE | Explanation |
| --- | ---: | ---: | --- |
| PostgreSQL | 11 | 10 | `b = a` reads old `a` |
| MySQL, single-table update | Usually 11 | Usually 11 | `b = a` may read new `a` |

The key takeaway is **do not assume PostgreSQL rules apply to MySQL**, and vice versa.

### 4.4. MySQL Multi-Table UPDATE Has Different Rules

MySQL supports UPDATE forms with joins or multi-table updates:

~~~sql
UPDATE target_table AS t
JOIN source_table AS s
  ON s.key_id = t.key_id
SET
    t.col_1 = s.value_1,
    t.col_2 = s.value_2
WHERE ...;
~~~

For **multiple-table UPDATE**, MySQL **does not guarantee assignment evaluation order**. Therefore, you should not rely on writing `previous_price` before `unit_price` to reliably capture the old price in an UPDATE with JOIN.

Even when modifying columns of only one target table, consult the MySQL documentation for UPDATE JOIN rather than assuming single-table `UPDATE table SET ... WHERE ...` rules apply.

### 4.5. Distinguishing Assignment Order from Row-Processing Order

These are two different concepts:

- **Order of assignments in SET:** does the RHS of one column see the value just assigned to another column?
- **Order of rows updated:** is the row with a smaller or larger ID processed first?

Some dialects like MySQL support `ORDER BY`/`LIMIT` in single-table UPDATE under certain conditions. That feature is **not a universal mechanism** for controlling `SET` expression semantics across DBMSs.

For cross-DBMS SQL, do not use `ORDER BY` as a workaround for cross-dependencies inside `SET`.

## 5. Designing When Both Old and New Values Are Needed

### 5.1. In PostgreSQL: Use Old Row Values on the RHS

~~~sql
BEGIN;

UPDATE inventory_products
SET
    previous_price = unit_price,
    unit_price = ROUND(unit_price * 1.10, 2),
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1
RETURNING
    product_id, previous_price,
    unit_price, version_no;

ROLLBACK;
~~~

Expected values: `previous_price = 100`, `unit_price = 110`, and `version_no = 2`.

All expressions are valid under PostgreSQL's old-value evaluation rules.

### 5.2. Avoiding Reliance on Assignment Order Across Multiple DBMSs

If a product must be updated on both PostgreSQL and MySQL, a clear strategy is:

1. Select and lock the row inside a transaction using a DBMS-supported mechanism, or use version checking.
2. Read the old data consistently.
3. Compute `new_price` and `old_price` from that snapshot.
4. Execute an UPDATE with **already-determined** values and a lock/version predicate.
5. Check the row count, then commit or rollback.

Conceptual example on PostgreSQL or MySQL with a transaction and `FOR UPDATE`:

~~~sql
BEGIN;

SELECT a, b
FROM swap_demo
WHERE id = 1
FOR UPDATE;

-- Suppose old_a=10, old_b=20 were read.
-- Application binds parameters old_b and old_a:
UPDATE swap_demo
SET a = 20, b = 10
WHERE id = 1;

COMMIT;
~~~

In a real application, `20` and `10` are **parameters read and computed within the transaction**, not hardcoded constants. SQL Server and SQLite have their own locking syntax/models; do not copy `FOR UPDATE` verbatim across all engines.

Using a separate source snapshot also requires guaranteeing **each target row corresponds to at most one source value**, and controlling concurrent updates between read and write.

### 5.3. Avoid Ambiguous Session Variable Tricks

Tricks that store old values in ad-hoc variables directly inside assignments can rely on unguaranteed evaluation order, especially in UPDATE JOIN. When updating money or inventory, do not trade correctness for a shorter statement. Use **transactions, source snapshots, supported row assignments, row locks, or optimistic locking** appropriate to your DBMS.

### 5.4. One Multi-Column UPDATE Differs from Two Separate UPDATEs

~~~sql
-- Single UPDATE statement:
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 9
WHERE product_id = 1;
~~~

is not completely equivalent to:

~~~sql
-- Two separate statements:
UPDATE inventory_products
SET unit_price = 120.00
WHERE product_id = 1;

UPDATE inventory_products
SET stock_qty = 9
WHERE product_id = 1;
~~~

Two separate statements can fire triggers twice, create an intermediate state, have different error/lock boundaries, and be observed interleaved if not enclosed in an appropriate transaction. A single multi-column statement clearly expresses **one unified logical change**. Still, a transaction will not fix **wrong SET logic** on its own.

## 6. Updating Multiple Columns with CASE

`CASE` lets you pick values based on row conditions. Example updating status from stock:

~~~sql
BEGIN;

UPDATE inventory_products
SET
    product_status = CASE
        WHEN product_status = 'ARCHIVED'
            THEN 'ARCHIVED'
        WHEN stock_qty = 0
            THEN 'OUT_OF_STOCK'
        ELSE 'ACTIVE'
    END,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id IN (1, 2, 3, 4, 5)
RETURNING product_id, stock_qty, product_status;

ROLLBACK;
~~~

Following branch order:

- If the product is already `ARCHIVED`, keep it ARCHIVED.
- If not ARCHIVED and stock is 0, choose OUT_OF_STOCK.
- Otherwise choose ACTIVE.

In the sample data, `product_id = 2` is OUT_OF_STOCK, `5` remains ARCHIVED, and products 1, 3, and 4 become ACTIVE.

**The order of WHEN branches has its own semantics**: if you check `stock_qty=0` before ARCHIVED, an ARCHIVED product with 0 stock could be switched to OUT_OF_STOCK. This is condition-evaluation order within `CASE`, distinct from assignment order within `SET`.

### 6.1. Using Post-Update Stock: A Common Mistake

Product 4 has `stock_qty=2`. Sell 2 units, expecting:

~~~text
post stock_qty = 0
post product_status = OUT_OF_STOCK
~~~

Correct PostgreSQL statement:

~~~sql
BEGIN;

UPDATE inventory_products
SET
    stock_qty = stock_qty - 2,
    product_status = CASE
        WHEN stock_qty - 2 = 0 THEN 'OUT_OF_STOCK'
        ELSE 'ACTIVE'
    END,
    version_no = version_no + 1
WHERE product_id = 4
  AND stock_qty >= 2
RETURNING
    product_id, stock_qty, product_status, version_no;

ROLLBACK;
~~~

`CASE` uses `stock_qty - 2` because it reads the **old stock_qty**, then computes the expected stock **after the sale**.

An easily written wrong statement in PostgreSQL:

~~~sql
-- Does not achieve the goal on PostgreSQL:
UPDATE inventory_products
SET
    stock_qty = stock_qty - 2,
    product_status = CASE
        WHEN stock_qty = 0 THEN 'OUT_OF_STOCK'
        ELSE 'ACTIVE'
    END
WHERE product_id = 4
  AND stock_qty >= 2;
~~~

`CASE` reads `stock_qty=2` and yields ACTIVE, even though the resulting stock is 0. When porting this statement to MySQL single-table, reading new vs. old values may differ due to assignment order; never treat a cross-dependent formulation as portable SQL.

### 6.2. Computing the New Value in One Source and Reusing It

In PostgreSQL you can explicitly compute `new_stock`:

~~~sql
BEGIN;

WITH computed AS (
    SELECT
        product_id,
        stock_qty - 2 AS new_stock
    FROM inventory_products
    WHERE product_id = 4
      AND stock_qty >= 2
)
UPDATE inventory_products AS p
SET
    stock_qty = c.new_stock,
    product_status = CASE
        WHEN c.new_stock = 0 THEN 'OUT_OF_STOCK'
        ELSE 'ACTIVE'
    END,
    version_no = p.version_no + 1
FROM computed AS c
WHERE p.product_id = c.product_id
RETURNING
    p.product_id, p.stock_qty, p.product_status;

ROLLBACK;
~~~

Both assignments read the same **source column `c.new_stock`**. This expresses intent clearly, though `WITH ... UPDATE ... FROM` syntax and reading target rows from a CTE are not identical across all DBMSs. Under concurrent writes, appropriate transactions/isolation are still required.

## 7. NULL, DEFAULT, and Constraints in UPDATE

### 7.1. Assigning NULL

`previous_price` allows `NULL`:

~~~sql
BEGIN;

UPDATE inventory_products
SET
    previous_price = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1
RETURNING product_id, previous_price;

ROLLBACK;
~~~

This is valid. However, `unit_price` and `stock_qty` are declared `NOT NULL`:

~~~sql
-- NOT NULL error:
UPDATE inventory_products
SET
    unit_price = NULL,
    stock_qty = 0
WHERE product_id = 1;
~~~

In a DBMS with statement atomicity in transactions, a constraint violation in one assignment usually causes the **entire UPDATE statement to fail**, rather than skipping the failing column and updating the other columns.

### 7.2. SET col = DEFAULT

~~~sql
BEGIN;

UPDATE inventory_products
SET
    product_status = DEFAULT,
    version_no = version_no + 1
WHERE product_id = 2
RETURNING product_id, product_status, version_no;

ROLLBACK;
~~~

In the sample schema, `product_status DEFAULT 'ACTIVE'`. Thus product 2, which is OUT_OF_STOCK, would be reset to ACTIVE even though `stock_qty=0`. The statement may satisfy current schema constraints yet be **wrong in business terms**. `DEFAULT` is merely the schema's default expression, not "the proper status for every kind of update."

When `UPDATE` **omits a column** from SET, that column usually **keeps its old value**. It does not automatically take DEFAULT the way an omitted column in `INSERT` does.

### 7.3. COALESCE and Missing Values

~~~sql
UPDATE inventory_products
SET previous_price = COALESCE(previous_price, unit_price)
WHERE product_id = 1;
~~~

`COALESCE` uses `previous_price` if non-`NULL`, otherwise `unit_price`. This is a row-data calculation, **not** a mechanism that applies the schema's `DEFAULT` value.

### 7.4. Comparing with NULL in WHERE

~~~sql
-- Wrong target: previous_price = NULL is never TRUE.
UPDATE inventory_products
SET previous_price = 0
WHERE previous_price = NULL;
~~~

Write:

~~~sql
BEGIN;

UPDATE inventory_products
SET previous_price = 0
WHERE previous_price IS NULL
RETURNING product_id, previous_price;

ROLLBACK;
~~~

With the initial data, all five rows have `previous_price IS NULL`. Assigning 0 is only for illustration; an unknown price does not automatically mean a price of 0.

### 7.5. CHECK Still Applies to Post-UPDATE Values

Product 4 has stock 2. The statement below attempts to write stock −1:

~~~sql
-- Violates CHECK stock_qty >= 0.
UPDATE inventory_products
SET
    stock_qty = stock_qty - 3,
    product_status = 'OUT_OF_STOCK'
WHERE product_id = 4;
~~~

A protective condition:

~~~sql
UPDATE inventory_products
SET
    stock_qty = stock_qty - 2,
    version_no = version_no + 1
WHERE product_id = 4
  AND stock_qty >= 2;
~~~

If stock is insufficient, the statement updates **0 rows**. The application must inspect the result and handle the "insufficient stock" business case rather than treating a non-error SQL execution as a successful sale.

## 8. Multi-Column UPDATE from Another Table in PostgreSQL

When new values reside in a source table, PostgreSQL supports `UPDATE ... FROM`:

~~~sql
UPDATE target_table AS t
SET
    col_1 = source.expression_1,
    col_2 = source.expression_2
FROM source_table AS source
WHERE t.key_id = source.key_id
  AND dieu_kien_khac;
~~~

### 8.1. Adjusting Prices by Product Category

~~~sql
BEGIN;

UPDATE inventory_products AS p
SET
    previous_price = p.unit_price,
    unit_price = ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    ),
    version_no = p.version_no + 1,
    updated_at = CURRENT_TIMESTAMP
FROM price_rules AS r
WHERE p.category_id = r.category_id
  AND p.product_status = 'ACTIVE'
RETURNING
    p.product_id,
    p.sku,
    p.previous_price,
    p.unit_price,
    p.version_no;

ROLLBACK;
~~~

Result on the base table:

| ID | SKU | Saved Old Price | New Price | New Version |
| ---: | --- | ---: | ---: | ---: |
| 1 | BK-01 | 100.00 | 110.00 | 2 |
| 3 | PN-01 | 50.00 | 45.00 | 2 |
| 4 | KB-01 | 800.00 | 840.00 | 2 |

Products 2 and 5 are unchanged because they are not ACTIVE.

Conditions ensuring correctness:

- `p.category_id = r.category_id` joins products with their category price rule.
- `p.product_status = 'ACTIVE'` restricts target rows.
- `price_rules.category_id PRIMARY KEY` guarantees each target row matches **at most one rule**.
- In PostgreSQL, `p.unit_price` in both the `previous_price` assignment and the price formula reads the **old price**.

**PostgreSQL note:** on the left-hand side of SET, do not write `SET p.unit_price = ...`. Target column names in SET are written **without an alias prefix**, such as `SET unit_price = ...`; RHS and WHERE may reference `p.unit_price`.

### 8.2. Multiple Matching Source Rows: Cannot Arbitrarily Pick One

Create a promotions table:

~~~sql
CREATE TABLE category_promotions (
    promotion_id   INTEGER PRIMARY KEY,
    category_id    INTEGER NOT NULL,
    percent_change NUMERIC(7, 2) NOT NULL
);

INSERT INTO category_promotions (
    promotion_id, category_id, percent_change
)
VALUES
    (1, 10, -5.00),
    (2, 10, -8.00);
~~~

For a category 10 product, the statement below matches **two promotion rows**:

~~~sql
-- SEMANTICALLY UNSAFE:
UPDATE inventory_products AS p
SET unit_price = ROUND(
    p.unit_price * (1 + cp.percent_change / 100.0),
    2
)
FROM category_promotions AS cp
WHERE p.category_id = cp.category_id;
~~~

PostgreSQL does not guarantee which source row is chosen when multiple rows match one target row. You cannot be certain whether it will apply a 5% or 8% discount. Other DBMSs have different rules or errors in similar situations; never rely on arbitrary join outcomes.

### 8.3. Making the Source Single-Valued with GROUP BY

Suppose the policy is "apply the deepest discount," so we pick `MIN(percent_change)` per category:

~~~sql
BEGIN;

WITH chosen_promotion AS (
    SELECT
        category_id,
        MIN(percent_change) AS selected_percent
    FROM category_promotions
    GROUP BY category_id
)
UPDATE inventory_products AS p
SET
    previous_price = p.unit_price,
    unit_price = ROUND(
        p.unit_price * (1 + cp.selected_percent / 100.0),
        2
    )
FROM chosen_promotion AS cp
WHERE p.category_id = cp.category_id
  AND p.product_status = 'ACTIVE'
RETURNING
    p.product_id, p.previous_price, p.unit_price;

ROLLBACK;
~~~

Category 10 picks `MIN(-5,-8) = -8`, so product 1 drops from `100` to `92`.

`GROUP BY category_id` produces **one source row per category**. However, `MIN` is only right because we **defined the business rule** as "deepest discount." If policy uses effective date or priority, you must select according to those criteria.

### 8.4. Selecting One Source Row with ROW_NUMBER

~~~sql
WITH ranked_promotions AS (
    SELECT
        promotion_id,
        category_id,
        percent_change,
        ROW_NUMBER() OVER (
            PARTITION BY category_id
            ORDER BY percent_change ASC, promotion_id ASC
        ) AS rn
    FROM category_promotions
),
chosen_promotion AS (
    SELECT category_id, percent_change
    FROM ranked_promotions
    WHERE rn = 1
)
UPDATE inventory_products AS p
SET unit_price = ROUND(
    p.unit_price * (1 + cp.percent_change / 100.0),
    2
)
FROM chosen_promotion AS cp
WHERE p.category_id = cp.category_id
  AND p.product_status = 'ACTIVE';
~~~

This example picks "smallest percent change, ties broken by smallest promotion ID." `rn = 1` ensures each category has at most one source row. Ensure the tie-breaker matches business rules, rather than using `ROW_NUMBER` merely to mask duplicate data bugs.

## 9. How Does UPDATE FROM Differ from a Scalar Subquery?

### 9.1. UPDATE FROM Only Modifies Matching Rows

In the PostgreSQL statement:

~~~sql
UPDATE inventory_products AS p
SET unit_price = ROUND(
    p.unit_price * (1 + r.percent_change / 100.0),
    2
)
FROM price_rules AS r
WHERE p.category_id = r.category_id;
~~~

a product row whose `category_id` is absent from `price_rules` **does not match the join**, so it is normally not updated.

### 9.2. A Scalar Subquery Can Return 0 or Multiple Rows

Another form:

~~~sql
BEGIN;

UPDATE inventory_products AS p
SET unit_price = (
    SELECT ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    )
    FROM price_rules AS r
    WHERE r.category_id = p.category_id
)
WHERE p.product_id = 1
RETURNING product_id, unit_price;

ROLLBACK;
~~~

Because category 10 has exactly one rule, the result is 110.

However, if the subquery returns **0 rows**, the scalar expression usually evaluates to `NULL`; assigning that to `unit_price NOT NULL` will be rejected. If it returns **more than one row**, many DBMSs raise a multiple-row subquery error rather than picking an arbitrary value.

A PostgreSQL version adding an existence check:

~~~sql
BEGIN;

UPDATE inventory_products AS p
SET unit_price = (
    SELECT ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    )
    FROM price_rules AS r
    WHERE r.category_id = p.category_id
)
WHERE p.product_status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM price_rules AS r
      WHERE r.category_id = p.category_id
  )
RETURNING product_id, unit_price;

ROLLBACK;
~~~

`EXISTS` restricts updates to rows with a matching source. The `PRIMARY KEY` on `price_rules.category_id` ensures the subquery returns at most one value.

### 9.3. Assigning Multiple Columns from a Row Subquery

In PostgreSQL you can use:

~~~sql
BEGIN;

UPDATE inventory_products AS p
SET (previous_price, unit_price) = (
    SELECT
        p.unit_price,
        ROUND(
            p.unit_price * (1 + r.percent_change / 100.0),
            2
        )
    FROM price_rules AS r
    WHERE r.category_id = p.category_id
)
WHERE p.product_id = 1
RETURNING product_id, previous_price, unit_price;

ROLLBACK;
~~~

The left-hand side has two columns; the subquery returns two corresponding expressions and **at most one row**. The result is old price 100 and new price 110.

Do not assume `SET (a,b) = (SELECT ...)` works identically in MySQL, SQL Server, or all DBMS versions. When writing cross-DBMS SQL, separate syntax expressions by dialect.

## 10. Syntax Comparison by DBMS

### 10.1. PostgreSQL

~~~sql
UPDATE inventory_products AS p
SET
    previous_price = p.unit_price,
    unit_price = ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    )
FROM price_rules AS r
WHERE p.category_id = r.category_id
  AND p.product_status = 'ACTIVE'
RETURNING
    p.product_id,
    p.previous_price,
    p.unit_price;
~~~

Key points:

- Supports `UPDATE ... FROM`.
- RHS of SET reads pre-UPDATE row values, making it easy to save the old price.
- Target columns in SET do not use an alias prefix.
- `RETURNING` retrieves post-UPDATE row values.
- When one target row matches multiple source rows, source value selection **must not be assumed deterministic**.

### 10.2. MySQL

MySQL uses `UPDATE ... JOIN ... SET ...` syntax:

~~~sql
-- MySQL: modify only one column to avoid cross-dependency.
UPDATE inventory_products AS p
JOIN price_rules AS r
  ON r.category_id = p.category_id
SET p.unit_price = ROUND(
    p.unit_price * (1 + r.percent_change / 100.0),
    2
)
WHERE p.product_status = 'ACTIVE';
~~~

Key points:

- Single-table `UPDATE` usually evaluates assignments left to right.
- Multiple-table `UPDATE` does not guarantee assignment order.
- Do not assume an `UPDATE JOIN` modifying both `previous_price` and `unit_price` behaves like PostgreSQL.
- If you need to preserve both before and after prices, design a locked/transactional snapshot or an explicit intermediate step.
- MySQL supports `ORDER BY`/`LIMIT` on single-table UPDATE under certain conditions, but do not port those verbatim to other DBMSs.

### 10.3. SQL Server

In T-SQL you can use:

~~~sql
-- SQL Server:
UPDATE p
SET
    previous_price = p.unit_price,
    unit_price = ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    )
FROM dbo.inventory_products AS p
JOIN dbo.price_rules AS r
  ON r.category_id = p.category_id
WHERE p.product_status = 'ACTIVE';
~~~

Differences from PostgreSQL:

- `UPDATE alias ... FROM ... JOIN` is T-SQL-specific.
- `OUTPUT INSERTED...` and `OUTPUT DELETED...` can expose new and old prices.
- Join sources with multiple matches can produce **non-deterministic** update results; ensure single-valued sources.
- Restrictions on targets, triggers, hints, locking, and expressions differ in SQL Server.

### 10.4. SQLite

SQLite supports `UPDATE ... FROM` starting in version **3.33.0**:

~~~sql
-- SQLite versions supporting UPDATE FROM:
UPDATE inventory_products AS p
SET unit_price = ROUND(
    p.unit_price * (1 + r.percent_change / 100.0),
    2
)
FROM price_rules AS r
WHERE p.category_id = r.category_id
  AND p.product_status = 'ACTIVE';
~~~

SQLite generally evaluates SET expressions using pre-write row values, though version/feature details and numeric types differ from PostgreSQL. SQLite has its own behavior when `UPDATE FROM` matches multiple source rows: never rely on an arbitrary row being chosen. Use unique keys or normalized source sets.

### 10.5. Oracle

On traditional Oracle versions, you can use a scalar subquery and `EXISTS`:

~~~sql
-- Oracle approach:
UPDATE inventory_products p
SET p.unit_price = (
    SELECT ROUND(
        p.unit_price * (1 + r.percent_change / 100),
        2
    )
    FROM price_rules r
    WHERE r.category_id = p.category_id
)
WHERE p.product_status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM price_rules r
      WHERE r.category_id = p.category_id
  );
~~~

Oracle also has `MERGE` for updating from another source, subject to rules on matching target rows to sources. Some newer Oracle versions add `UPDATE ... FROM` forms; do not assume all versions share PostgreSQL syntax. Verify the target Oracle Database version before porting SQL.

### 10.6. MariaDB

MariaDB shares syntax and features with part of the MySQL ecosystem, but should not be treated as identical to MySQL on multi-column update details and evaluation order. When relying on specific multi-table UPDATE behavior, check the documentation and version of MariaDB deployed.

### Summary Table

| DBMS | Updating from Another Table | What to Check |
| --- | --- | --- |
| PostgreSQL | `UPDATE ... SET ... FROM ... WHERE ...` | RHS uses old values; no alias prefix on SET target column; source must be single-valued |
| MySQL | `UPDATE ... JOIN ... SET ... WHERE ...` | Single-table usually left→right; multiple-table does not guarantee assignment order |
| SQL Server | `UPDATE alias SET ... FROM target JOIN source ...` | Multiple matching sources cause non-deterministic results; OUTPUT old/new |
| SQLite 3.33.0+ | `UPDATE ... FROM` | Duplicate source behavior, data types, and version |
| Oracle | Scalar subquery/MERGE; extra syntax by version | Guarantee source row count, dialect-specific syntax |
| MariaDB | UPDATE and JOIN per MariaDB dialect | Version, assignment order, and differences from MySQL |

## 11. Triggers, Generated Columns, and Side Effects

### 11.1. Triggers Can Alter Final Values

A `BEFORE UPDATE` trigger can normalize `product_status` or automatically set `updated_at`. Thus stored values may differ from what the author of `SET` directly expects when triggers or other handlers exist.

Distinguish:

- **SET expression semantics** (which state RHS expressions read);
- **Trigger execution** and engine processing order;
- **Constraint checks**;
- **Values actually written** and returned.

Do not infer from "PostgreSQL RHS reads old values" that every trigger or generated column always sees the exact same row version at every stage.

### 11.2. Generated/Computed Columns Are Not Regular SET Columns

Suppose you have:

~~~sql
-- Computed column in an illustrative invoice_lines table:
line_total NUMERIC(14, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
~~~

Do not assign an arbitrary value directly to `line_total` when the DBMS defines it as `GENERATED ALWAYS`. Instead, update the input columns:

~~~sql
-- Assumes table invoice_lines already exists.
UPDATE invoice_lines
SET
    quantity = 3,
    unit_price = 15000.00
WHERE line_id = 1;
~~~

The DBMS recomputes `line_total` per the schema definition. The `invoice_lines` table is only a conceptual example and **is not part of the sample schema created earlier**. Generated column syntax and updatability vary by DBMS.

### 11.3. DEFAULT on updated_at Does Not Run Automatically on Every UPDATE

`updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP` supplies a default **on row insertion**. To record modification time:

~~~sql
UPDATE inventory_products
SET
    unit_price = 125.00,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1;
~~~

Do not assume that declaring DEFAULT makes `updated_at` auto-update on every UPDATE. Some systems use triggers or special attributes for that. `CURRENT_TIMESTAMP` also has different evaluation-time rules depending on DBMS, transaction, and data type.

## 12. Concurrent Updates and Preventing Data Loss

### 12.1. Lost Updates from the Application

Suppose product 1 has stock 5:

~~~text
App A reads stock_qty=5; sells 2 → plans to write 3.
App B also reads stock_qty=5; sells 1 → plans to write 4.

If A writes 3 and then B writes 4 from stale data,
the final result is 4 instead of 2.
~~~

This is a **lost update** caused by computing on a stale client snapshot and overwriting without protection.

### 12.2. Conditional Relative Updates

~~~sql
UPDATE inventory_products
SET
    stock_qty = stock_qty - 2,
    version_no = version_no + 1
WHERE product_id = 1
  AND stock_qty >= 2;
~~~

Computing `stock_qty - 2` directly inside `UPDATE` and checking stock reduces the risk of overwriting with stale client values, under the DBMS's transaction/locking rules. Still, the application must check for **0 rows affected** and handle contention.

### 12.3. Optimistic Locking with a Version Column

If a client read product 1 at `version_no=1`:

~~~sql
UPDATE inventory_products
SET
    unit_price = 115.00,
    stock_qty = 8,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 1
  AND version_no = 1;
~~~

If `version_no` has changed or the row no longer exists, the predicate will not match. The application must detect this case and prompt a reload/conflict resolution instead of silently overwriting.

### 12.4. Pessimistic Locking

In PostgreSQL or MySQL with a supporting transactional engine:

~~~sql
BEGIN;

SELECT
    product_id, stock_qty, version_no
FROM inventory_products
WHERE product_id = 1
FOR UPDATE;

-- Inspect data and run UPDATE within the same transaction.

COMMIT;
~~~

`FOR UPDATE` locks rows according to the DBMS mechanism. SQL Server and SQLite have their own equivalents. Never assume identical syntax, isolation level, or race-condition protection across all engines.

Transactions group changes and help manage concurrency; they **do not fix misunderstandings of SET assignment order**. An UPDATE with wrong expressions can still commit cleanly while persisting bad business data.

## 13. Retrieving Old/New Values After UPDATE

### 13.1. PostgreSQL RETURNING

~~~sql
BEGIN;

UPDATE inventory_products
SET
    previous_price = unit_price,
    unit_price = ROUND(unit_price * 1.10, 2)
WHERE product_id = 1
RETURNING
    product_id, previous_price, unit_price;

ROLLBACK;
~~~

The result includes `previous_price=100` and `unit_price=110`. `RETURNING` in this pattern returns **post-UPDATE values**; `previous_price` holds the old price only because we just assigned it. Do not assume all PostgreSQL versions share the same standalone syntax for accessing both old and new states of every column.

### 13.2. SQL Server OUTPUT INSERTED and DELETED

T-SQL provides a mechanism to read pre- and post-DML values:

~~~sql
-- SQL Server:
UPDATE dbo.inventory_products
SET unit_price = unit_price * 1.10
OUTPUT
    DELETED.product_id,
    DELETED.unit_price AS old_price,
    INSERTED.unit_price AS new_price
WHERE product_id = 1;
~~~

`DELETED.unit_price` represents the pre-UPDATE value and `INSERTED.unit_price` represents the post-UPDATE value under `OUTPUT` rules. Specific restrictions apply with triggers/`OUTPUT INTO` and other DML cases.

### 13.3. JDBC and Affected Row Counts

~~~java
String sql = """
    UPDATE inventory_products
    SET unit_price = ?,
        stock_qty = ?,
        version_no = version_no + 1
    WHERE product_id = ?
      AND version_no = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new java.math.BigDecimal("115.00"));
    ps.setInt(2, 8);
    ps.setInt(3, 1);
    ps.setInt(4, 1);

    int affected = ps.executeUpdate();

    if (affected != 1) {
        throw new IllegalStateException(
            "Row not found or version has changed"
        );
    }
}
~~~

When updating by primary key and version, the expectation is **exactly one row**. Depending on the DBMS/driver, the reported count may reflect **matched rows** or **actually changed rows**, along with configuration/trigger nuances. Never interpret row count as "number of columns modified."

A SQL statement can be valid yet affect 0 rows; the application must still handle not-found/conflict cases. In applications managing transactions manually, handle commit/rollback at the connection layer.

## 14. Performance and Safety in Multi-Column UPDATEs

### 14.1. Defining Scope with WHERE

~~~sql
BEGIN;

UPDATE inventory_products
SET
    unit_price = ROUND(unit_price * 1.05, 2),
    version_no = version_no + 1
WHERE category_id = 10
  AND product_status = 'ACTIVE'
RETURNING product_id, unit_price;

ROLLBACK;
~~~

With the sample data, only product 1 belongs to category 10 and is ACTIVE. Product 2 is in the same category but OUT_OF_STOCK, so it is not updated.

Removing the status condition changes the scope. Never treat `WHERE` as merely a performance optimization: it defines **which entities are allowed to be modified**.

### 14.2. Indexes and Write Overhead

Candidate index for a large table:

~~~sql
CREATE INDEX idx_inventory_category_status
ON inventory_products (category_id, product_status);
~~~

Indexes can help locate rows matching the `UPDATE` filter. However:

- On a five-row table, the DBMS may choose a sequential scan.
- Updating multiple indexed columns increases index maintenance overhead.
- Selectivity, data distribution, row count, and transactions all affect performance.

Do not create indexes indiscriminately from a single example SQL statement. Inspect execution plans and real workloads.

### 14.3. EXPLAIN and the ANALYZE Warning

In PostgreSQL:

~~~sql
EXPLAIN
UPDATE inventory_products
SET unit_price = ROUND(unit_price * 1.05, 2)
WHERE product_id = 1;
~~~

`EXPLAIN` shows the estimated plan; `EXPLAIN ANALYZE` **actually executes the UPDATE**. Never run `EXPLAIN ANALYZE UPDATE` in production without data safeguards and transaction control.

With `UPDATE ... FROM`, pay special attention to joined row counts and **source uniqueness**. If a source has multiple matches for one target row, that is primarily a **semantic bug**, not just an optimization problem.

### 14.4. Batch Updates

Updating millions of rows can hold locks for a long time, generate heavy logs, and cause contention. Batching can help, but requires:

- Selecting ranges using stable keys;
- Managing transactions and retries;
- Avoiding skipped or repeated updates as data changes between batches;
- Ensuring every batch applies the same source rules;
- Not assuming every DBMS supports `ORDER BY`/`LIMIT` in UPDATE.

The order in which rows are modified is not the evaluation order of assignments in SET.

### 14.5. Protecting Inputs and Column Names

In JDBC, use prepared statements:

~~~java
String sql = """
    UPDATE inventory_products
    SET unit_price = ?,
        product_status = ?,
        updated_at = CURRENT_TIMESTAMP
    WHERE product_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new java.math.BigDecimal("125.00"));
    ps.setString(2, "ACTIVE");
    ps.setInt(3, 1);
    ps.executeUpdate();
}
~~~

Never concatenate user input directly into `SET col = ... WHERE id = ...`. If an API lets callers dynamically pick columns to update, use an **allowed column-name whitelist** and still bind values with placeholders. Placeholders represent **values**, never column names or SQL syntax.

In a PATCH API, an **omitted** property may mean "do not modify this column," whereas an explicit `null` may mean "set to NULL." This is an API contract that must be defined explicitly; `UPDATE` cannot guess caller intent.

## 15. Common Errors and Misconceptions

| Misconception or Error | Consequence | Mitigation |
| --- | --- | --- |
| "`SET a=b, b=a` always swaps." | MySQL single-table usually gives (b,b) | Know DBMS rules; use a snapshot when needed |
| "Every RHS reads new values." | Wrong in PostgreSQL | PostgreSQL uses the old row in RHS |
| "Every RHS reads old values." | Wrong in MySQL single-table with cross-dependencies | Do not rely on identical cross-engine behavior |
| Applying MySQL single-table assignment order to UPDATE JOIN | MySQL multiple-table does not guarantee order | Separate old and new value sources |
| Forgetting WHERE | May modify entire table | Preview with SELECT, check affected rows |
| CASE reads old stock thinking it's new stock | Wrong status after sale | Explicitly compute `stock_qty - quantity` |
| Two sources match one row in UPDATE FROM | Non-deterministic value chosen | UNIQUE / GROUP BY / ROW_NUMBER with criteria |
| Scalar subquery returns 0 rows | Assigns NULL or triggers NOT NULL error | EXISTS or ensure matching source |
| Scalar subquery returns multiple rows | Error or non-deterministic behavior depending on form | Constrain source cardinality |
| `= NULL` in WHERE | Fails to find NULL rows | `IS NULL` |
| Assuming SET DEFAULT yields valid business state | Could set ACTIVE despite 0 stock | Verify business rules |
| Omitting a column in UPDATE uses DEFAULT like INSERT | Omitted columns usually keep old values | Write `SET col = DEFAULT` if truly intended |
| Splitting into multiple UPDATEs without considering transactions/triggers | Intermediate states, extra side effects | Consider a single UPDATE and transaction |
| Assuming transactions fix wrong SQL | Wrong UPDATE still commits | Check RHS, dialect, and sources |
| Ignoring lost updates | Concurrent data overwrites | Version column or row locking |
| Ignoring affected row count | Fails to detect not-found rows | Check row count / RETURNING |
| Treating UPDATE output order as guaranteed | Wrong reports | Sort explicitly when querying back |
| Accidentally running EXPLAIN ANALYZE UPDATE | Actually modifies data | Measure only with safeguards |
| Injecting raw input into SQL | SQL injection | Prepared statements and whitelists |

## 16. Practice Exercises

Use tables `inventory_products`, `price_rules`, and `swap_demo` from sections 2 and 4. Each exercise includes a reference answer; for exercises executing UPDATE, use a transaction and `ROLLBACK` to restore initial data before the next exercise.

### Exercise 1 — Update Three Columns

Set product 3 to `unit_price=55`, `stock_qty=15`, and `product_status='ACTIVE'`.

**Answer:**

~~~sql
BEGIN;

UPDATE inventory_products
SET
    unit_price = 55.00,
    stock_qty = 15,
    product_status = 'ACTIVE'
WHERE product_id = 3
RETURNING product_id, unit_price, stock_qty, product_status;

ROLLBACK;
~~~

The statement updates exactly one row by primary key.

### Exercise 2 — Save Old Price, Increase 10%

Product 1 has price 100. Write a PostgreSQL UPDATE to save `previous_price=100` and set the new price to 110.

**Answer:**

~~~sql
BEGIN;

UPDATE inventory_products
SET
    previous_price = unit_price,
    unit_price = ROUND(unit_price * 1.10, 2)
WHERE product_id = 1
RETURNING previous_price, unit_price;

ROLLBACK;
~~~

Both RHS expressions read the old price in PostgreSQL.

### Exercise 3 — Swap in PostgreSQL

With `swap_demo` having `a=10,b=20`, run:

~~~sql
UPDATE swap_demo
SET a = b, b = a
WHERE id = 1;
~~~

**Answer:** `a=20,b=10` in PostgreSQL.

### Exercise 4 — Swap in MySQL

For the same statement in Exercise 3, what is the typical MySQL single-table result?

**Answer:** usually `a=20,b=20` due to left-to-right assignment order. Not a true swap.

### Exercise 5 — Two Cross-Dependent Assignments

With `a=10,b=20`, consider:

~~~sql
UPDATE swap_demo
SET a = a + 1, b = a
WHERE id = 1;
~~~

**Answer:** PostgreSQL yields `(11,10)`; MySQL single-table usually yields `(11,11)`.

### Exercise 6 — Sell Out Product 4

Product 4 has stock 2. Sell 2, setting status to OUT_OF_STOCK if new stock equals 0.

**PostgreSQL Answer:**

~~~sql
BEGIN;

UPDATE inventory_products
SET
    stock_qty = stock_qty - 2,
    product_status = CASE
        WHEN stock_qty - 2 = 0 THEN 'OUT_OF_STOCK'
        ELSE 'ACTIVE'
    END
WHERE product_id = 4
  AND stock_qty >= 2
RETURNING product_id, stock_qty, product_status;

ROLLBACK;
~~~

Result `stock_qty=0`, status OUT_OF_STOCK. The CASE condition uses old stock minus the sold quantity.

### Exercise 7 — Prevent Overselling

You want to sell 3 of product 4, but stock is only 2. Write an UPDATE that never makes stock negative.

**Answer:**

~~~sql
UPDATE inventory_products
SET stock_qty = stock_qty - 3
WHERE product_id = 4
  AND stock_qty >= 3;
~~~

No row matches, so 0 rows are affected. The application must report out-of-stock / insufficient inventory.

### Exercise 8 — Adjust Prices from the Rules Table

Write a PostgreSQL UPDATE to save old prices and apply new percentage changes for ACTIVE products.

**Answer:**

~~~sql
BEGIN;

UPDATE inventory_products AS p
SET
    previous_price = p.unit_price,
    unit_price = ROUND(
        p.unit_price * (1 + r.percent_change / 100.0),
        2
    )
FROM price_rules AS r
WHERE p.category_id = r.category_id
  AND p.product_status = 'ACTIVE'
RETURNING p.product_id, p.previous_price, p.unit_price;

ROLLBACK;
~~~

Results: product 1 `100→110`; 3 `50→45`; 4 `800→840`.

### Exercise 9 — Join Source with Duplicate Keys

Why is using `category_promotions` (which has two rows: -5% and -8% for category 10) in `UPDATE ... FROM` dangerous?

**Answer:** one target row matches multiple source rows. PostgreSQL does not guarantee which promotion row's value will be used. You must select one promotion by criteria or aggregate to one row per category.

### Exercise 10 — Scalar Subquery Matching No Source

If the subquery in `SET unit_price = (SELECT ... FROM price_rules ...)` returns no rows, what can happen?

**Answer:** the scalar subquery can return `NULL`. Since `unit_price` is `NOT NULL`, UPDATE may fail. To modify only rows with a source, add `WHERE EXISTS` or use a semantically valid join.

### Exercise 11 — DEFAULT vs. Omitting a Column

Product 2 is OUT_OF_STOCK with stock 0:

~~~sql
-- A
UPDATE inventory_products
SET unit_price = 210.00
WHERE product_id = 2;

-- B
UPDATE inventory_products
SET unit_price = 210.00,
    product_status = DEFAULT
WHERE product_id = 2;
~~~

**Answer:** A keeps OUT_OF_STOCK, while B resets it to ACTIVE per the schema default; B can be wrong in business logic even though it passes CHECK.

### Exercise 12 — Optimistic Locking

A client saw `version_no=1` for product 1. Write an update setting price to 105 only if the version has not changed.

**Answer:**

~~~sql
UPDATE inventory_products
SET
    unit_price = 105.00,
    version_no = version_no + 1
WHERE product_id = 1
  AND version_no = 1;
~~~

If 0 rows are affected, the client must handle conflict/not-found.

### Exercise 13 — SQL Server OUTPUT

Retrieve prices before and after UPDATE in SQL Server.

**Answer:**

~~~sql
UPDATE dbo.inventory_products
SET unit_price = unit_price * 1.10
OUTPUT
    DELETED.unit_price AS old_price,
    INSERTED.unit_price AS new_price
WHERE product_id = 1;
~~~

`DELETED` and `INSERTED` are T-SQL pseudo-tables, not PostgreSQL.

### Exercise 14 — MySQL UPDATE JOIN

Write a MySQL UPDATE that only updates prices from `price_rules` for ACTIVE products, without cross-dependencies across multiple assignments.

**Answer:**

~~~sql
UPDATE inventory_products AS p
JOIN price_rules AS r
  ON r.category_id = p.category_id
SET p.unit_price = ROUND(
    p.unit_price * (1 + r.percent_change / 100.0),
    2
)
WHERE p.product_status = 'ACTIVE';
~~~

To save the old price at the same time, design a deterministic old-price source and MySQL-appropriate transaction/locking; do not rely on SET assignment order in a multiple-table UPDATE.

### Exercise 15 — Updated Row Count

~~~sql
UPDATE inventory_products
SET unit_price = 999.00
WHERE product_id = 999;
~~~

**Answer:** there is no product_id 999, so 0 rows are updated. The statement does not necessarily raise a syntax error. When expecting to modify one specific product, always check the row count.

### Exercise 16 — Multi-Column UPDATE vs. Multiple UPDATEs

Why aren't two consecutive UPDATE statements automatically equivalent to one UPDATE modifying both columns?

**Answer:** intermediate states may appear, triggers fire multiple times, locking/transaction boundaries differ, and there is a risk one statement succeeds while the next fails. One multi-column UPDATE expresses a single logical change more clearly, though SET expressions must still be written properly.

### Exercise 17 — IS NULL

Write an UPDATE selecting only rows where `previous_price` is unknown.

**Answer:**

~~~sql
BEGIN;

UPDATE inventory_products
SET previous_price = 0
WHERE previous_price IS NULL
RETURNING product_id, previous_price;

ROLLBACK;
~~~

With the initial data, all five rows have previous_price NULL. This is only a filter condition example; never assign 0 to an unknown old price unless 0 is valid in business terms.

### Exercise 18 — Cross-DBMS Design Proposal

An application running on both PostgreSQL and MySQL needs to update prices from a promotions table while preserving the exact old price. What should you do?

**Suggested Answer:** select **at most one promotion** per target row by key/priority; derive old price and new price from a consistent snapshot; use transactions and locking or optimistic versioning; implement dialect-appropriate SQL; and verify affected row counts and returned values. In PostgreSQL, `UPDATE ... FROM` and old-row RHS evaluation support this directly. In MySQL multi-table updates, never rely on assignment order.

## 17. Pre-Deployment Checklist

1. **WHERE:** Which exact rows will be modified? Are tenant/permission/status filters missing?
2. **SET:** Which columns change, and which stay unchanged?
3. **Old/New Values:** Does any RHS read a column just assigned in another expression?
4. **Dialect:** Do PostgreSQL and MySQL share the same assignment-order semantics?
5. **Join Source:** Does each target row have at most one matching source row?
6. **Scalar Subquery:** Could it return 0 or multiple rows? What happens with NULL/NOT NULL?
7. **CASE:** Are WHEN order and referenced values right for business logic?
8. **DEFAULT/NULL:** Are you confusing a default with a valid business status, or NULL with 0?
9. **Constraints:** Do post-UPDATE values satisfy CHECK/NOT NULL/UNIQUE/FK?
10. **Triggers/Generated Columns:** Could anything else alter the final values besides SET?
11. **Concurrency:** Do you have appropriate optimistic versioning, row locks, or transactions?
12. **Observability:** How will you check affected rows, RETURNING, OUTPUT, or API responses?
13. **Performance:** Are indexes supporting WHERE/JOIN, lock duration, and batching appropriate?
14. **Security:** Are parameters bound, identifiers whitelisted, and write permissions checked?
15. **Portability:** Are UPDATE FROM/JOIN, row assignments, ORDER BY/LIMIT, and returning/output supported in the exact DBMS version?

## 18. Summary

A single **`UPDATE ... SET`** statement can modify multiple columns in one operation. Beyond choosing the right rows with `WHERE`, the author must know **which state each right-hand-side expression is evaluated against**.

In PostgreSQL, assignments like `SET a=b, b=a` read pre-update values and can swap two columns. In MySQL single-table UPDATEs, assignments are **usually** processed left to right, so the same statement may fail to swap; in MySQL multi-table UPDATEs, assignment order is **not guaranteed**. Therefore, never port critical SQL across engines assuming identical rules.

When updating prices or inventory from another table, always guarantee **each target row has a clear, single-valued source**. When using `CASE`, evaluate **post-update** values rather than accidentally testing old values. Under concurrency, use transactions, locks, or version columns to prevent overwriting someone else's changes. Finally, verify affected row counts and returned values before confirming the operation.

**Core principle:** before writing a multi-column UPDATE, determine **which rows will change, whether each RHS reads old or new values, whether assignments have cross-dependencies, and how many source rows each target row matches**. Answering these four questions prevents the most dangerous class of bugs: SQL that succeeds cleanly while writing wrong data.
