# UPDATE from a Subquery or Another Table

A store has a products table. The warehouse team sends a list of **stock quantities to replenish**; suppliers send **new price lists**; and the sales system stores **completed transactions**. Instead of updating each product with hardcoded values, we want to pull **data from another table or a subquery** as the source for the `UPDATE` statement.

For example, business requirements might be:

- Update stock quantities according to an approved replenishment plan.
- Calculate new selling prices from the **most recently approved quote** for each product.
- Record total monthly sales quantity into a statistics column.
- Flag products **without a valid quote** for staff review.

In SQL, each requirement can be expressed in related forms:

1. **`UPDATE ... FROM`**: join the target table with a source table/query to obtain update values.
2. **Subquery in `SET`**: compute a value for each row of the target table, typically correlated.
3. **Subquery in `WHERE`**: use `EXISTS`, `NOT EXISTS`, `IN`, or an aggregate value to decide which rows are modified.
4. **CTE (`WITH`) combined with `UPDATE`**: prepare and control source data prior to updating.

**The hardest part is not the `SET` syntax.** It is ensuring **each target row receives exactly one source value**, avoiding out-of-scope updates, and knowing how missing related records are handled.

This lesson belongs to **Database SQL → Updates and Deletes**, using **PostgreSQL** as the primary DBMS. Differences across MySQL, SQL Server, SQLite, and Oracle are covered separately.

## 1. Core Mindset: Target Rows, Data Sources, and Join Conditions

An update using external data has three components:

~~~text
                        SOURCE DATA
                  (table, CTE, subquery)
                             |
                             | join key / condition
                             v
                        TARGET ROWS
                    (table in UPDATE)
                             |
                             | SET col = new value
                             v
                     ROWS AFTER UPDATE
~~~

| Component | Question |
| --- | --- |
| **Target table** | Which table is actually being modified? |
| **Join key** | Which source belongs to this exact target row? |
| **Source value** | Which column or expression supplies the new value? |
| **Filter condition** | Which target rows are allowed to be updated? |
| **Match cardinality** | Does one target row have **one** source row, **many** source rows, or **no** source row? |
| **Verification method** | Can old rows and proposed values be previewed before modifying? |

In PostgreSQL, the `UPDATE ... FROM` pattern is typically:

~~~sql
UPDATE target_table AS t
SET target_column = s.source_value
FROM source_table AS s
WHERE s.business_key = t.business_key
  AND dieu_kien_cap_nhat;
~~~

Subquery in `SET` pattern:

~~~sql
UPDATE target_table AS t
SET target_column = (
    SELECT mot_gia_tri
    FROM source_table AS s
    WHERE s.business_key = t.business_key
)
WHERE dieu_kien_cap_nhat;
~~~

Both can produce the same post-update values, but they **differ in behavior when the source is missing or returns multiple rows**. Therefore, never swap between them mechanically.

## 2. Creating PostgreSQL Practice Data

This lesson uses four tables: **products**, **restock plan**, **supplier quotes**, and **sales lines**.

Run the setup **once** in a **dedicated practice** PostgreSQL database where no `lab_up274_*` tables exist yet. Avoid using a production database, because `CREATE TABLE`, `INSERT`, and `UPDATE` all mutate real data.

### 2.1. Products Table: Target of the UPDATE Statements

~~~sql
CREATE TABLE lab_up274_products (
    product_id INTEGER PRIMARY KEY,
    sku VARCHAR(20) NOT NULL UNIQUE,
    product_name VARCHAR(80) NOT NULL,
    category VARCHAR(20) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    reorder_level INTEGER NOT NULL CHECK (reorder_level >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('ACTIVE', 'INACTIVE')),
    sold_qty_oct BIGINT NOT NULL DEFAULT 0,
    price_review_required BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

`product_id` is the primary key. `stock_qty` is current stock, and `reorder_level` is the suggested restock threshold. `sold_qty_oct` is an **October 2026 statistics** column used to practice updating from aggregate results; maintaining such summary columns in real systems requires a dedicated synchronization process.

~~~sql
INSERT INTO lab_up274_products (
    product_id, sku, product_name, category,
    unit_price, stock_qty, reorder_level, status
)
VALUES
    (101, 'PEN',      'Bút bi',     'STATIONERY',  12000.00,  4, 10, 'ACTIVE'),
    (102, 'NOTEBOOK', 'Sổ tay',    'STATIONERY',  35000.00, 25, 12, 'ACTIVE'),
    (103, 'BACKPACK', 'Ba lô',     'ACCESSORY',  220000.00,  3,  5, 'ACTIVE'),
    (104, 'MOUSE',    'Chuột',     'ELECTRONIC', 180000.00,  0,  4, 'ACTIVE'),
    (105, 'KEYBOARD', 'Bàn phím',  'ELECTRONIC', 300000.00,  8,  6, 'ACTIVE'),
    (106, 'USB',      'USB',       'ELECTRONIC',  90000.00, 12,  8, 'INACTIVE'),
    (107, 'PRINTER',  'Máy in',    'ELECTRONIC',2200000.00,  2,  2, 'ACTIVE');
~~~

### 2.2. Restock Plan: At Most One Plan per Product

~~~sql
CREATE TABLE lab_up274_restock_plan (
    product_id INTEGER PRIMARY KEY
        REFERENCES lab_up274_products(product_id),
    target_stock INTEGER NOT NULL CHECK (target_stock >= 0),
    approved BOOLEAN NOT NULL,
    plan_note TEXT
);

INSERT INTO lab_up274_restock_plan
    (product_id, target_stock, approved, plan_note)
VALUES
    (101, 18, TRUE,  'Bổ sung bút'),
    (102, 20, TRUE,  'Không cần giảm tồn'),
    (103, 10, TRUE,  'Bổ sung ba lô'),
    (104,  6, TRUE,  'Bổ sung chuột'),
    (105, 20, FALSE, 'Chưa phê duyệt'),
    (106, 30, TRUE,  'Sản phẩm đã ngừng bán');
~~~

`product_id` is both the **primary key** of the plan and a **foreign key** referencing products. Therefore, each product has **at most one plan row**. This is ideal for `UPDATE ... FROM`: it prevents a single target row from matching multiple source rows.

### 2.3. Quotes: One Product Can Have Multiple Source Rows

~~~sql
CREATE TABLE lab_up274_supplier_quotes (
    quote_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL
        REFERENCES lab_up274_products(product_id),
    supplier_name VARCHAR(40) NOT NULL,
    offered_price NUMERIC(12, 2) NOT NULL CHECK (offered_price >= 0),
    valid_from DATE NOT NULL,
    approval_status VARCHAR(12) NOT NULL
        CHECK (approval_status IN ('APPROVED', 'PENDING', 'REJECTED'))
);

INSERT INTO lab_up274_supplier_quotes
    (quote_id, product_id, supplier_name, offered_price,
     valid_from, approval_status)
VALUES
    ( 1, 101, 'NCC-A',  10500.00, DATE '2026-10-01', 'APPROVED'),
    ( 2, 101, 'NCC-B',  10800.00, DATE '2026-10-12', 'APPROVED'),
    ( 3, 102, 'NCC-A',  30000.00, DATE '2026-10-05', 'APPROVED'),
    ( 4, 103, 'NCC-B', 195000.00, DATE '2026-10-08', 'APPROVED'),
    ( 5, 103, 'NCC-C', 190000.00, DATE '2026-10-11', 'APPROVED'),
    ( 6, 104, 'NCC-A', 160000.00, DATE '2026-10-15', 'PENDING'),
    ( 7, 105, 'NCC-B', 265000.00, DATE '2026-10-13', 'APPROVED'),
    ( 8, 105, 'NCC-C', 270000.00, DATE '2026-10-13', 'APPROVED'),
    ( 9, 106, 'NCC-A',  80000.00, DATE '2026-10-01', 'APPROVED'),
    (10, 101, 'NCC-C',  11000.00, DATE '2026-10-20', 'REJECTED');
~~~

A product can have **multiple quotes**, including pending or rejected ones. When picking the "most recently approved quote," we must specify:

1. Consider only `approval_status = 'APPROVED'`.
2. **Latest** effective date `valid_from` comes first.
3. If multiple quotes share the same date, use the **larger** `quote_id` as tie-breaker.

For example, product 105 has **two quotes approved on the same day**, so we must select **quote_id 8**, never arbitrarily picking 7 or 8.

### 2.4. Sales Lines: Source for Aggregation

~~~sql
CREATE TABLE lab_up274_sales (
    sale_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL
        REFERENCES lab_up274_products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    sold_on DATE NOT NULL,
    sale_status VARCHAR(12) NOT NULL
        CHECK (sale_status IN ('POSTED', 'CANCELLED'))
);

INSERT INTO lab_up274_sales
    (sale_id, product_id, quantity, sold_on, sale_status)
VALUES
    (1001, 101, 3, DATE '2026-10-02', 'POSTED'),
    (1002, 101, 2, DATE '2026-10-08', 'POSTED'),
    (1003, 102, 6, DATE '2026-10-04', 'POSTED'),
    (1004, 103, 2, DATE '2026-10-06', 'POSTED'),
    (1005, 103, 5, DATE '2026-10-11', 'CANCELLED'),
    (1006, 104, 1, DATE '2026-10-20', 'POSTED'),
    (1007, 105, 4, DATE '2026-10-10', 'POSTED'),
    (1008, 105, 3, DATE '2026-10-18', 'POSTED'),
    (1009, 106, 8, DATE '2026-10-12', 'POSTED'),
    (1010, 101, 9, DATE '2026-09-30', 'POSTED'),
    (1011, 105, 2, DATE '2026-11-01', 'POSTED');
~~~

The dataset includes test cases: `CANCELLED` rows must not count as completed sales; September and November transactions fall outside **October**; and product 107 has no sales lines.

### 2.5. Checking Initial Data

~~~sql
SELECT
    product_id, sku, unit_price, stock_qty, reorder_level,
    status, sold_qty_oct, price_review_required
FROM lab_up274_products
ORDER BY product_id;
~~~

| product_id | sku | unit_price | stock_qty | reorder_level | status |
| ---: | --- | ---: | ---: | ---: | --- |
| 101 | PEN | 12000.00 | 4 | 10 | ACTIVE |
| 102 | NOTEBOOK | 35000.00 | 25 | 12 | ACTIVE |
| 103 | BACKPACK | 220000.00 | 3 | 5 | ACTIVE |
| 104 | MOUSE | 180000.00 | 0 | 4 | ACTIVE |
| 105 | KEYBOARD | 300000.00 | 8 | 6 | ACTIVE |
| 106 | USB | 90000.00 | 12 | 8 | INACTIVE |
| 107 | PRINTER | 2200000.00 | 2 | 2 | ACTIVE |

`sold_qty_oct = 0` and `price_review_required = FALSE` on all seven rows due to the `CREATE TABLE` defaults.

**Recommended practice workflow:** each `UPDATE` example below is explained **independently from the initial data**. When testing without altering data for subsequent examples, use:

~~~sql
BEGIN;
-- Place the UPDATE statement to test here.
-- You can SELECT inside the same transaction to inspect temporary results.
ROLLBACK;
~~~

In the following examples, blocks wrapped in `BEGIN ... ROLLBACK` are safe practice runs for **one example**. If you intentionally want to keep changes, only `COMMIT` after confirming the right rows, right values, and proper transaction scope.

## 3. UPDATE ... FROM: Pulling Values from Another Table

First requirement: "For **active products**, if there is an **approved plan** and `target_stock` is greater than current stock, update stock to the plan's level."

### 3.1. Previewing the Join and Proposed Values

Before writing `UPDATE`, run a `SELECT` with the same join conditions:

~~~sql
SELECT
    p.product_id,
    p.product_name,
    p.stock_qty AS old_stock,
    r.target_stock AS proposed_stock
FROM lab_up274_products AS p
JOIN lab_up274_restock_plan AS r
    ON r.product_id = p.product_id
WHERE r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
ORDER BY p.product_id;
~~~

Preview result:

| product_id | product_name | old_stock | proposed_stock |
| ---: | --- | ---: | ---: |
| 101 | Bút bi | 4 | 18 |
| 103 | Ba lô | 3 | 10 |
| 104 | Chuột | 0 | 6 |

Row 102 is excluded because `target_stock = 20` is **less than** actual stock 25. Row 105 is not approved; 106 is INACTIVE; 107 has no plan.

### 3.2. UPDATE FROM in PostgreSQL

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET
    stock_qty = r.target_stock,
    updated_at = CURRENT_TIMESTAMP
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
RETURNING
    p.product_id,
    p.sku,
    p.stock_qty AS new_stock;

ROLLBACK;
~~~

The `UPDATE` statement modifies only `lab_up274_products`. `lab_up274_restock_plan` is placed in `FROM` to **supply source data** and is not modified.

The `RETURNING` rows inside the transaction show the new stock values:

| product_id | sku | new_stock |
| ---: | --- | ---: |
| 101 | PEN | 18 |
| 103 | BACKPACK | 10 |
| 104 | MOUSE | 6 |

**Row order returned by `RETURNING` is not guaranteed.** The table above is sorted by ID solely for presentation. If you need ordered display output, a subsequent `SELECT ... ORDER BY` is clearer.

Because of `ROLLBACK`, these three changes **are not persisted after the practice block ends**.

### 3.3. Reading Each Part of the UPDATE Statement

~~~sql
UPDATE lab_up274_products AS p       -- Target table being modified
SET stock_qty = r.target_stock       -- Pull value from source row
FROM lab_up274_restock_plan AS r     -- Source table
WHERE r.product_id = p.product_id    -- Match on key
  AND r.approved = TRUE              -- Approved plans only
  AND p.status = 'ACTIVE'            -- Active products only
  AND r.target_stock > p.stock_qty;  -- Only increase stock, never decrease
~~~

In PostgreSQL, once the target table has alias `p`, expressions in `WHERE` and on the right-hand side of `SET` can reference `p.stock_qty` and `r.target_stock`. However, the **left-hand side** of an assignment in `SET` is written as the **target column name without an alias prefix**:

~~~sql
-- Correct syntax in PostgreSQL:
SET stock_qty = r.target_stock

-- Do not write as a qualified target column in PostgreSQL:
-- SET p.stock_qty = r.target_stock
~~~

In some other DBMSs, table prefixes in `SET` follow different rules; dialect comparisons appear at the end of this lesson.

### 3.4. The Join Condition in WHERE Is Semantically Mandatory

If you omit `r.product_id = p.product_id`, a product can pair with **multiple unrelated plans**. The DBMS can then update target rows using source data from the wrong product.

Watch out especially for this buggy pattern:

~~~sql
-- BUSINESS BUG: missing key join condition.
-- DO NOT RUN.
UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.approved = TRUE;
~~~

This bug may **not trigger a SQL syntax error**, yet it can overwrite many rows with values from unrelated plans. Always verify the join condition when using `UPDATE FROM`.

## 4. Crucial Check: How Many Source Rows Match One Target Row?

`UPDATE FROM` works cleanly when **each target row has at most one matching source row**. In the stock example, `restock_plan.product_id` is `PRIMARY KEY`, so joining on `product_id` guarantees at most one plan per product.

However, `supplier_quotes` has a **one-to-many** relationship: each product can have multiple quotes. Inspect it:

~~~sql
SELECT
    product_id,
    COUNT(*) AS approved_quote_count
FROM lab_up274_supplier_quotes
WHERE approval_status = 'APPROVED'
GROUP BY product_id
ORDER BY product_id;
~~~

| product_id | approved_quote_count |
| ---: | ---: |
| 101 | 2 |
| 102 | 1 |
| 103 | 2 |
| 105 | 2 |
| 106 | 1 |

Products 101, 103, and 105 **each have two approved quotes**.

### 4.1. Multi-Match UPDATE FROM Is Dangerous

Do not run the following statement directly:

~~~sql
-- DO NOT RUN: one product can match multiple quotes.
UPDATE lab_up274_products AS p
SET unit_price = ROUND(q.offered_price * 1.20, 2)
FROM lab_up274_supplier_quotes AS q
WHERE q.product_id = p.product_id
  AND q.approval_status = 'APPROVED'
  AND p.status = 'ACTIVE';
~~~

In PostgreSQL, if a target row matches **multiple rows in `FROM`**, only one joined row is used for the update, and **you must not rely on which source row gets picked**. PostgreSQL does not guarantee that the "latest quote," "first quote," or "lowest price" is selected automatically.

In other DBMSs, how a target row matching multiple source rows is handled also varies. Thus the safe rule is to **reduce the source table to a single row per target key before updating**.

### 4.2. Detecting Non-Unique Sources

~~~sql
SELECT
    q.product_id,
    COUNT(*) AS matches
FROM lab_up274_supplier_quotes AS q
WHERE q.approval_status = 'APPROVED'
GROUP BY q.product_id
HAVING COUNT(*) > 1
ORDER BY q.product_id;
~~~

Result includes **101, 103, 105**. This query only shows source multiplicity; when writing a concrete `UPDATE`, also check against **the exact filter predicates and join keys** to see if multiple rows actually match the same target.

### 4.3. Choosing a Unique, Business-Meaningful Rule

Example: "Use the **APPROVED quote with the latest `valid_from`**; if tied on date, pick the larger `quote_id`."

This is a **total ordering** over each product's quotes because `quote_id` is a unique primary key. Now the query can pick **exactly one source row** instead of arbitrarily taking any quote.

## 5. UPDATE with a Subquery in SET

In PostgreSQL, the right-hand side of `SET` can be a **scalar subquery**: a `SELECT` used as an expression returning **at most one row and one column** per target row.

Structure:

~~~sql
UPDATE target AS t
SET some_column = (
    SELECT value
    FROM source AS s
    WHERE s.target_key = t.target_key
)
WHERE dieu_kien;
~~~

The predicate `s.target_key = t.target_key` makes the subquery **correlated** with the current target row.

### 5.1. Picking the Most Recently Approved Quote with ORDER BY + LIMIT 1

Suppose the desired selling price is **120% of the supplier's offered price**. On the sample data, we want to update **ACTIVE products that have an APPROVED quote**:

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET
    unit_price = (
        SELECT ROUND(q.offered_price * 1.20, 2)
        FROM lab_up274_supplier_quotes AS q
        WHERE q.product_id = p.product_id
          AND q.approval_status = 'APPROVED'
        ORDER BY q.valid_from DESC, q.quote_id DESC
        LIMIT 1
    ),
    updated_at = CURRENT_TIMESTAMP
WHERE p.status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM lab_up274_supplier_quotes AS q
      WHERE q.product_id = p.product_id
        AND q.approval_status = 'APPROVED'
  )
RETURNING
    p.product_id,
    p.sku,
    p.unit_price AS new_price;

ROLLBACK;
~~~

From the initial data, the new prices are:

| product_id | Selected Quote | Source Price | New Price (* 1.20) |
| ---: | ---: | ---: | ---: |
| 101 | quote 2 | 10800.00 | 12960.00 |
| 102 | quote 3 | 30000.00 | 36000.00 |
| 103 | quote 5 | 190000.00 | 228000.00 |
| 105 | quote 8 | 270000.00 | 324000.00 |

Product **104** has a quote, but it is only PENDING, so it is not updated. **107** has no quote; **106** has an APPROVED quote but the product is INACTIVE, so it is also not updated.

Inside the subquery:

- `q.product_id = p.product_id`: restricts quotes to **that exact product**.
- `q.approval_status = 'APPROVED'`: excludes pending or rejected quotes.
- `ORDER BY q.valid_from DESC, q.quote_id DESC`: picks the latest date, then the largest ID on ties.
- `LIMIT 1`: guarantees **at most one row**, fitting a scalar expression.
- `ROUND(..., 2)`: keeps two decimal places matching the target column's `NUMERIC(12,2)` type.

**Business note:** the formula "selling price = 120% of quote" is only a practice rule. In real systems, selling prices may depend on taxes, discounts, profit margins, currency, and effective periods.

### 5.2. Why Add EXISTS If LIMIT 1 Is Already There?

`LIMIT 1` only guarantees **at most one row**; it **does not** guarantee **at least one row**. If there is no APPROVED quote, the scalar subquery returns zero rows and evaluates to `NULL`.

Because `unit_price` in the products table has a `NOT NULL` constraint, the following statement is **unsafe**:

~~~sql
-- DO NOT RUN: products without an APPROVED quote
-- will receive NULL from the scalar subquery and violate NOT NULL.
UPDATE lab_up274_products AS p
SET unit_price = (
    SELECT q.offered_price
    FROM lab_up274_supplier_quotes AS q
    WHERE q.product_id = p.product_id
      AND q.approval_status = 'APPROVED'
    ORDER BY q.valid_from DESC, q.quote_id DESC
    LIMIT 1
);
~~~

`WHERE EXISTS (...)` in the correct statement updates only products with a valid source. Another option is `COALESCE(subquery, p.unit_price)` if business logic wants to **keep the old price when no quote exists**; however, the two approaches differ in how many rows are actually updated and can affect triggers, timestamps, logs, or row locks differently.

### 5.3. Subquery Returning Multiple Rows Raises an Error

~~~sql
-- DO NOT RUN: products 101, 103, 105 have more than one approved quote.
UPDATE lab_up274_products AS p
SET unit_price = (
    SELECT q.offered_price
    FROM lab_up274_supplier_quotes AS q
    WHERE q.product_id = p.product_id
      AND q.approval_status = 'APPROVED'
);
~~~

In PostgreSQL, a scalar subquery used as a value in `SET` that returns multiple rows fails with an error like **"more than one row returned by a subquery used as an expression"**. You cannot fix this by adding `LIMIT 1` without `ORDER BY` and calling it "the latest quote."

Choose an explicit rule: `MAX`/`MIN` if you genuinely want an extreme value, `ORDER BY ... LIMIT 1` if you want the latest row, or pre-aggregate by key before updating.

## 6. UPDATE FROM a Ranked Source: ROW_NUMBER and CTE

When updating multiple products from a **prepared set of quotes**, we can use the window function `ROW_NUMBER()` to pick one quote per product.

### 6.1. Previewing Selected Quote Rows

~~~sql
WITH ranked_quotes AS (
    SELECT
        q.quote_id,
        q.product_id,
        q.offered_price,
        q.valid_from,
        ROW_NUMBER() OVER (
            PARTITION BY q.product_id
            ORDER BY q.valid_from DESC, q.quote_id DESC
        ) AS rn
    FROM lab_up274_supplier_quotes AS q
    WHERE q.approval_status = 'APPROVED'
)
SELECT
    product_id,
    quote_id,
    offered_price,
    valid_from
FROM ranked_quotes
WHERE rn = 1
ORDER BY product_id;
~~~

The result has one quote per product that has approved quotes:

| product_id | quote_id | offered_price |
| ---: | ---: | ---: |
| 101 | 2 | 10800.00 |
| 102 | 3 | 30000.00 |
| 103 | 5 | 190000.00 |
| 105 | 8 | 270000.00 |
| 106 | 9 | 80000.00 |

Products 104 and 107 have no valid source rows; 106 appears in the source but will be excluded from the update by `p.status = 'ACTIVE'`.

### 6.2. UPDATE FROM a CTE Guaranteed to Have One Row per Key

~~~sql
BEGIN;

WITH ranked_quotes AS (
    SELECT
        q.product_id,
        q.quote_id,
        q.offered_price,
        ROW_NUMBER() OVER (
            PARTITION BY q.product_id
            ORDER BY q.valid_from DESC, q.quote_id DESC
        ) AS rn
    FROM lab_up274_supplier_quotes AS q
    WHERE q.approval_status = 'APPROVED'
),
latest_quotes AS (
    SELECT
        product_id,
        ROUND(offered_price * 1.20, 2) AS proposed_price
    FROM ranked_quotes
    WHERE rn = 1
)
UPDATE lab_up274_products AS p
SET
    unit_price = latest.proposed_price,
    updated_at = CURRENT_TIMESTAMP
FROM latest_quotes AS latest
WHERE latest.product_id = p.product_id
  AND p.status = 'ACTIVE'
  AND p.unit_price IS DISTINCT FROM latest.proposed_price
RETURNING
    p.product_id,
    p.sku,
    p.unit_price AS new_price;

ROLLBACK;
~~~

The updated rows are again **101, 102, 103, 105** with the same new prices as in section 5.

Because `ROW_NUMBER` assigns `rn = 1` to exactly one row per `product_id`, the `latest_quotes` CTE produces **at most one row per product key**. That resolves the multiplicity that raw `UPDATE FROM` cannot handle safely on its own.

### 6.3. IS DISTINCT FROM Helps Avoid Unnecessary Updates

The predicate:

~~~sql
AND p.unit_price IS DISTINCT FROM latest.proposed_price
~~~

means modify only rows whose current price **differs** from the proposed price. In PostgreSQL, `IS DISTINCT FROM` compares `NULL` deterministically: two `NULL`s are considered not distinct; one `NULL` and one non-`NULL` value are distinct.

In the sample table, `unit_price` is `NOT NULL` so `<>` would also compare two non-null numbers properly, yet `IS DISTINCT FROM` is valuable and unambiguous when adapting this pattern to **nullable** columns.

Skipping unchanged rows can also prevent unnecessary side effects, such as modifying `updated_at` or triggering update-tracking mechanisms.

## 7. PostgreSQL DISTINCT ON: Another Way to Pick One Source Record

PostgreSQL provides `DISTINCT ON`, commonly used to select one representative row per group in a deterministic order:

~~~sql
SELECT DISTINCT ON (q.product_id)
    q.product_id,
    q.quote_id,
    q.offered_price,
    q.valid_from
FROM lab_up274_supplier_quotes AS q
WHERE q.approval_status = 'APPROVED'
ORDER BY
    q.product_id,
    q.valid_from DESC,
    q.quote_id DESC;
~~~

The result matches the quotes selected in section 6. `ORDER BY` starts with `product_id` to group rows, then prioritizes newer dates and larger IDs.

You can place this query into `FROM` or a CTE as the source of `UPDATE`:

~~~sql
BEGIN;

WITH latest_quotes AS (
    SELECT DISTINCT ON (q.product_id)
        q.product_id,
        ROUND(q.offered_price * 1.20, 2) AS proposed_price
    FROM lab_up274_supplier_quotes AS q
    WHERE q.approval_status = 'APPROVED'
    ORDER BY
        q.product_id,
        q.valid_from DESC,
        q.quote_id DESC
)
UPDATE lab_up274_products AS p
SET unit_price = l.proposed_price
FROM latest_quotes AS l
WHERE l.product_id = p.product_id
  AND p.status = 'ACTIVE'
  AND p.unit_price IS DISTINCT FROM l.proposed_price
RETURNING p.product_id, p.unit_price;

ROLLBACK;
~~~

**Dialect note:** `DISTINCT ON` is PostgreSQL-specific and is not supported with the same syntax in other common SQL DBMSs. `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is more portable across engines supporting window functions.

## 8. UPDATE from Aggregate Results: SUM, GROUP BY, and CTE

Requirement: "Record in `sold_qty_oct` the quantity sold in **October 2026**, counting only `POSTED` lines."

Input data has multiple sales lines for the same product, so a direct `JOIN` would produce **multiple source rows**. We must **aggregate down to one row per product** before updating.

### 8.1. Computing the Source Summary with SELECT

~~~sql
SELECT
    s.product_id,
    SUM(s.quantity) AS sold_quantity
FROM lab_up274_sales AS s
WHERE s.sale_status = 'POSTED'
  AND s.sold_on >= DATE '2026-10-01'
  AND s.sold_on < DATE '2026-11-01'
GROUP BY s.product_id
ORDER BY s.product_id;
~~~

Result:

| product_id | sold_quantity |
| ---: | ---: |
| 101 | 5 |
| 102 | 6 |
| 103 | 2 |
| 104 | 1 |
| 105 | 7 |
| 106 | 8 |

Row 1005 for product 103 is excluded because it is `CANCELLED`. Sales on Sept 30 and Nov 01 fall outside October. Product 107 has no transactions, so it **does not appear in the `GROUP BY product_id` result**.

The **half-open** condition:

~~~sql
sold_on >= DATE '2026-10-01'
AND sold_on < DATE '2026-11-01'
~~~

expresses all of October cleanly, which works well even when a date/time column is or becomes `TIMESTAMP`. With the `DATE` column in this lesson, it covers every day from Oct 1 through Oct 31.

### 8.2. UPDATE FROM a GROUP BY Source

~~~sql
BEGIN;

WITH sales_summary AS (
    SELECT
        s.product_id,
        SUM(s.quantity) AS sold_quantity
    FROM lab_up274_sales AS s
    WHERE s.sale_status = 'POSTED'
      AND s.sold_on >= DATE '2026-10-01'
      AND s.sold_on < DATE '2026-11-01'
    GROUP BY s.product_id
)
UPDATE lab_up274_products AS p
SET sold_qty_oct = summary.sold_quantity
FROM sales_summary AS summary
WHERE summary.product_id = p.product_id
RETURNING p.product_id, p.sold_qty_oct;

ROLLBACK;
~~~

Because `sales_summary` has **one row per `product_id`**, each product joins with at most one total. The new values for products 101–106 are **5, 6, 2, 1, 7, 8**, respectively.

**However, product 107 has no source group**, so the `UPDATE FROM` above **does not touch row 107**. If `sold_qty_oct` for 107 is currently 0, the result looks fine. If it previously held a **non-zero value from an earlier calculation**, that old value would remain and become a **stale statistic**.

This is a critical point when updating from aggregated tables: **having no source group does not mean UPDATE automatically resets the target value to 0**.

### 8.3. When You Also Need to Update Products with No Sales

You can use a **correlated subquery** with `COALESCE` to produce 0 for products without sales lines:

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET sold_qty_oct = (
    SELECT COALESCE(SUM(s.quantity), 0)
    FROM lab_up274_sales AS s
    WHERE s.product_id = p.product_id
      AND s.sale_status = 'POSTED'
      AND s.sold_on >= DATE '2026-10-01'
      AND s.sold_on < DATE '2026-11-01'
)
RETURNING
    p.product_id,
    p.sold_qty_oct;

ROLLBACK;
~~~

Result **across all seven products**:

| product_id | sold_qty_oct |
| ---: | ---: |
| 101 | 5 |
| 102 | 6 |
| 103 | 2 |
| 104 | 1 |
| 105 | 7 |
| 106 | 8 |
| 107 | 0 |

`SUM(...)` over an **empty set** returns `NULL`, and `COALESCE(..., 0)` turns it into 0 according to this lesson's reporting rule: **no POSTED transactions in the month means a sold quantity of 0**.

The DBMS optimizer may still optimize execution; describing it as "a subquery per product" explains **correlated semantics**, not a claim that the server must scan the sales table seven times in that literal order.

### 8.4. Using a LEFT JOIN CTE to Guarantee One Source Row for Every Product

Another option is to aggregate first, then **LEFT JOIN from the full product set**:

~~~sql
BEGIN;

WITH sales_summary AS (
    SELECT
        s.product_id,
        SUM(s.quantity) AS sold_quantity
    FROM lab_up274_sales AS s
    WHERE s.sale_status = 'POSTED'
      AND s.sold_on >= DATE '2026-10-01'
      AND s.sold_on < DATE '2026-11-01'
    GROUP BY s.product_id
),
complete_source AS (
    SELECT
        p0.product_id,
        COALESCE(summary.sold_quantity, 0) AS sold_quantity
    FROM lab_up274_products AS p0
    LEFT JOIN sales_summary AS summary
        ON summary.product_id = p0.product_id
)
UPDATE lab_up274_products AS p
SET sold_qty_oct = src.sold_quantity
FROM complete_source AS src
WHERE src.product_id = p.product_id
  AND p.sold_qty_oct IS DISTINCT FROM src.sold_quantity
RETURNING p.product_id, p.sold_qty_oct;

ROLLBACK;
~~~

`complete_source` has a row even for product **107**, with quantity 0. Because in the sample table `sold_qty_oct` for 107 is already 0, `IS DISTINCT FROM` skips row 107 to avoid unnecessary writes; its stored value remains 0. If it held a stale non-zero number, the statement would reset it to 0.

Common thread across correct solutions: **the source must be brought to one-row-per-product granularity**, with an explicit rule for **products lacking sales lines**.

## 9. Subqueries in WHERE: EXISTS and NOT EXISTS

New values do not always come directly from another table. Sometimes external data is only used to determine **whether a target row should be modified**.

### 9.1. EXISTS: Update Only When Related Rows Exist

Illustrative example: flag price review if an ACTIVE product has **at least one PENDING quote**.

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET price_review_required = TRUE
WHERE p.status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM lab_up274_supplier_quotes AS q
      WHERE q.product_id = p.product_id
        AND q.approval_status = 'PENDING'
  )
RETURNING p.product_id, p.price_review_required;

ROLLBACK;
~~~

Only product **104** has a PENDING quote. `EXISTS` merely checks **whether at least one matching source row exists**, without requiring the subquery to return a single scalar value.

### 9.2. NOT EXISTS: Flag Products Without an Approved Quote

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET price_review_required = TRUE
WHERE p.status = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM lab_up274_supplier_quotes AS q
      WHERE q.product_id = p.product_id
        AND q.approval_status = 'APPROVED'
  )
RETURNING p.product_id, p.sku, p.price_review_required;

ROLLBACK;
~~~

The result is **104 (MOUSE)** and **107 (PRINTER)**:

- 104 has a quote, but it is **not approved**.
- 107 **has no quotes**.
- 106 is INACTIVE, so it is not updated despite having a quote.

When the requirement is "no related records exist," `NOT EXISTS` is generally clearer than `NOT IN`, especially if the queried column can be `NULL`. In the sample table `supplier_quotes.product_id` is declared `NOT NULL`, but the safe mindset is to **check existence by meaningful key**, not rely on nullability luck.

### 9.3. Using a Scalar Subquery in WHERE to Filter by Value

Requirement: "Increase prices by **5%** for ACTIVE products whose current price is **below the average price of their own category**."

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET unit_price = ROUND(p.unit_price * 1.05, 2)
WHERE p.status = 'ACTIVE'
  AND p.unit_price < (
      SELECT AVG(p2.unit_price)
      FROM lab_up274_products AS p2
      WHERE p2.category = p.category
        AND p2.status = 'ACTIVE'
  )
RETURNING p.product_id, p.unit_price AS new_price;

ROLLBACK;
~~~

The subquery computes the **average of the category matching the current product**. On the initial data, this selects products **101, 104, and 105**:

- STATIONERY category: prices 12000 and 35000, average 23500 → product 101 is lower.
- ELECTRONIC category: ACTIVE products 104, 105, 107 cost 180000, 300000, 2200000; average about 893333.33 → 104 and 105 are lower.
- ACCESSORY category has only ACTIVE product 103, so its price equals the category average and fails `<`.

This example illustrates a subquery in `WHERE` supplying a **correlated threshold**, while `SET` computes the new value from the **target row's current price**.

**Warning:** `SET unit_price = unit_price * 1.05` is a relative increase. If run **multiple times and committed**, prices will continue rising on subsequent runs whenever the condition still holds; it is **not idempotent** like assigning a fixed target price. For pricing workflows, design conditions and schedules to prevent accidental double increases.

## 10. NULL When Updating from Subqueries and Other Tables

Compare three **missing source row** cases:

| Pattern | Target Row with No Matching Source |
| --- | --- |
| `UPDATE ... FROM src WHERE src.id = dst.id` | Usually **not updated** because no row joins |
| `SET x = (SELECT value FROM src WHERE ...)` | Scalar subquery with 0 rows → expression evaluates to **`NULL`** |
| `SET x = (SELECT COALESCE(SUM(...), 0) ...)` | Un-grouped aggregate returns one row; empty sum becomes **0** via `COALESCE` |

These differences directly affect the resulting data.

### 10.1. Missing Row vs. Existing Row with NULL Value

A scalar subquery can return `NULL` because:

1. **No matching source row exists**.
2. **A matching source row exists**, but the selected column contains `NULL`.

For a `NOT NULL` target column, both cases can cause `UPDATE` to fail. For a nullable target column, `NULL` may be stored, so you must verify that it matches business semantics.

For the price column in this dataset, `supplier_quotes.offered_price` is `NOT NULL`, so only the **no valid quote** case produces an empty scalar subquery in the price example. Real systems may have nullable source columns; in that case, handle both cases.

### 10.2. COALESCE Can Mask Missing Data

~~~sql
SET unit_price = COALESCE(
    (
        SELECT q.offered_price
        FROM lab_up274_supplier_quotes AS q
        WHERE q.product_id = p.product_id
          AND q.approval_status = 'APPROVED'
        ORDER BY q.valid_from DESC, q.quote_id DESC
        LIMIT 1
    ),
    p.unit_price
)
~~~

This expression **retains the old price when no source exists**. That can be useful, yet it does not prove source data is complete: users might still want to **raise an error or flag the missing quote**.

For `sold_qty_oct` statistics, the rule "no POSTED transactions in the month → 0" makes sense in this lesson. For **supplier prices**, "no quote → 0" usually **makes no sense**, because 0 is a business price distinct from **unknown price**.

### 10.3. IS DISTINCT FROM to Avoid Three-Valued Logic Pitfalls

In PostgreSQL:

| Left | Right | `a <> b` | `a IS DISTINCT FROM b` |
| --- | --- | --- | --- |
| 10 | 12 | TRUE | TRUE |
| 10 | 10 | FALSE | FALSE |
| `NULL` | `NULL` | UNKNOWN | FALSE |
| `NULL` | 0 | UNKNOWN | TRUE |
| 0 | `NULL` | UNKNOWN | TRUE |

If a column can be `NULL`, `WHERE old_value <> new_value` can miss changes **from NULL to a value or vice versa**. `IS DISTINCT FROM` cleanly expresses "the two values differ, even when missing data is involved."

## 11. Updating Multiple Columns from the Same Source

One `UPDATE` statement can modify **multiple columns** on a target row:

~~~sql
UPDATE target AS t
SET
    col_a = s.new_a,
    col_b = s.new_b,
    modified_at = CURRENT_TIMESTAMP
FROM source AS s
WHERE s.key = t.key;
~~~

Guaranteeing **one source row per target row** is even more important when updating multiple columns: the new values must come from the **same business-valid source record**, not arbitrarily chosen records.

### 11.1. Extended Example with Restock Plan

Suppose when approving a plan, besides stock we also want to copy the note into a `restock_note` column on the products table. The sample dataset **does not have that column**, so the snippet below is only a **structural pattern**, not to be run verbatim:

~~~sql
-- Illustrative pattern assuming target has a restock_note column.
UPDATE products AS p
SET
    stock_qty = r.target_stock,
    restock_note = r.plan_note
FROM restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE;
~~~

Here `r.target_stock` and `r.plan_note` come from **the same plan row r**. If the plan table did not guarantee one row per `product_id`, you would need to normalize the source first.

### 11.2. Do Not Assume SET Evaluates Like a Sequential Program

When writing:

~~~sql
SET a = b,
    b = a
~~~

the semantics and rules for referencing old/new values depend on the SQL dialect. In PostgreSQL, ordinary assignment expressions use **the target row's pre-update values**, so this pattern can swap two values if the column types are compatible. Do not assume `SET a = b` finishes first and then `b = a` reads the modified `a`.

When complex update formulas are needed, compute the proposed values explicitly in a source query/CTE and verify compatibility rather than relying on intuition about assignment order.

## 12. Unconditional UPDATEs and Dangerous Cases

In SQL, the statement:

~~~sql
UPDATE lab_up274_products
SET price_review_required = TRUE;
~~~

is syntactically valid and **updates all seven rows**. That may be right if the requirement truly says "flag all products," but it is frequently a bug caused by forgetting `WHERE`.

For `UPDATE FROM`, two additional mistakes are easy to make:

1. **Missing the source-to-target join condition**: many products can receive values from unrelated plans.
2. **Having the join condition but missing business filters**: updating INACTIVE products, unapproved plans, or plans whose target is lower than current stock.

Distinguish:

~~~sql
-- JOIN condition:
r.product_id = p.product_id

-- BUSINESS conditions:
r.approved = TRUE
AND p.status = 'ACTIVE'
AND r.target_stock > p.stock_qty
~~~

A correct key join **is not enough** to define the right update scope.

### 12.1. An UPDATE Statement Can Affect 0 Rows

If no rows match `WHERE` or join in `FROM`, the updated row count can be **0**. This may be normal when nothing needs updating, or a warning that source data or join conditions are wrong.

Distinguish between:

- **Nothing needs updating**.
- **Target rows exist, but fail to match source keys**.
- **Filtered out by status/approval predicates**.
- **New value equals old value, so excluded by `IS DISTINCT FROM`**.

Never broaden `WHERE` just to see "rows updated" without understanding why it returned 0.

## 13. Safe Workflow: Preview, Test-Update, Verify, Then COMMIT

For bulk updates—especially when pulling values from another table—use an **observable workflow**.

### Step 1 — Confirm Requirements and Keys

Write down clearly:

~~~text
Target table:    lab_up274_products
Source:          lab_up274_restock_plan
Join key:        product_id
New value:       stock_qty := target_stock
Scope:           approved = true, ACTIVE, target_stock > stock_qty
Expectation:     3 products (101, 103, 104)
~~~

Do not update by **product name** when a stable key exists, since names can duplicate, contain typos, or change over time.

### Step 2 — Use SELECT to Preview Exact Rows That Will Change

~~~sql
SELECT
    p.product_id,
    p.stock_qty AS before_stock,
    r.target_stock AS after_stock
FROM lab_up274_products AS p
JOIN lab_up274_restock_plan AS r
    ON r.product_id = p.product_id
WHERE r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
ORDER BY p.product_id;
~~~

Pay close attention to the row count **of `SELECT` after the join**. If any product appears multiple times, re-check source uniqueness before running `UPDATE`.

### Step 3 — Test UPDATE Inside a Transaction

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
RETURNING p.product_id, p.stock_qty;

SELECT
    product_id, stock_qty
FROM lab_up274_products
WHERE product_id IN (101, 103, 104)
ORDER BY product_id;

ROLLBACK;
~~~

Inside the same transaction, `SELECT` sees the newly updated values. `ROLLBACK` afterward **cancels the table changes**, leaving the dataset ready for the next exercise.

### Step 4 — Persist Only When Authorized

For an approved real-world operation, replace `ROLLBACK` with `COMMIT` **only after confirming** the scope and expected results. Never turn practice examples from this lesson into production updates.

### Step 5 — Keep Appropriate Audit Trails

In business systems, you may need to know **who updated, when, why, before/after values, and decision source**. An `updated_at` column only answers part of that; if full history is needed, use **audit logs / history tables / CDC** by design rather than expecting `UPDATE` to retain old versions automatically.

## 14. RETURNING, Affected Row Counts, and Before/After Values

PostgreSQL supports `RETURNING` after `UPDATE` to retrieve values from the updated rows.

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
RETURNING p.product_id, p.sku, p.stock_qty;

ROLLBACK;
~~~

`RETURNING p.stock_qty` in this pattern returns the **new value**. Do not assume `RETURNING p.stock_qty` automatically returns the old value as well.

If you need both **old stock and new stock**, run a preview `SELECT` inside an appropriate transaction, or use logging/auditing or version-specific `RETURNING` features for your **exact PostgreSQL version**. Syntax for referencing `OLD`/`NEW` in `RETURNING` varies by version, so this lesson uses the standard **`RETURNING` new-value** pattern rather than relying on features that may not exist on every practice server.

### 14.1. Updated Row Count Differs from Source Row Count

If a product has multiple quotes, the source table has multiple rows, but `UPDATE` does not create extra product rows. It **modifies existing rows**, unlike `INSERT`.

Specifically, an affected row count reported by the client or `RETURNING` is not proof that **the source table had only one row per product**: non-deterministic source selection can still happen even when each product appears updated once.

## 15. Correctness on Re-Runs: Idempotency and Synchronization

For recurring sync jobs, distinguish two update styles:

**Target-value assignment:**

~~~sql
SET stock_qty = r.target_stock
~~~

If the source hasn't changed, re-running sets the same `stock_qty`. You can add `WHERE p.stock_qty IS DISTINCT FROM r.target_stock` to avoid redundant writes.

**Relative increment:**

~~~sql
SET stock_qty = p.stock_qty + r.add_qty
~~~

Each execution adds the amount again. If a job restarts and runs the statement twice, the quantity can be doubled. In inventory workflows, you generally must store a **unique transaction/batch ID** or use an inventory ledger model so an event is never applied twice.

Similarly:

~~~sql
SET unit_price = ROUND(unit_price * 1.05, 2)
~~~

can raise prices multiple times if re-run. By contrast:

~~~sql
SET unit_price = latest_quote.offered_price * 1.20
~~~

assigns from a selected source price, which is generally repeatable as long as the source does not change.

**A syntactically valid UPDATE statement does not automatically make a sync job safe to re-run.**

## 16. Transactions, Concurrency, and Changing Source Data

In a multi-user database, data can change between the **preview `SELECT`** and the **actual `UPDATE`**.

Common scenarios:

- Another staff member approves or cancels a restock plan.
- A new quote is approved while the price-update job is running.
- A new sale is posted, changing the monthly summary.
- Two sessions update the same product concurrently, causing lock waits or overlapping edits.

### 16.1. Transactions and Isolation Levels

`BEGIN`/`COMMIT` groups statements into a transaction, but **does not automatically guarantee** that every `SELECT` inside the transaction sees the same snapshot under every isolation level.

In PostgreSQL under the common `READ COMMITTED` level, separate statements normally take their own snapshots; matching rows and predicates can change if another session commits in between. When a workflow needs a consistent snapshot or stricter locking, consider **isolation levels**, row locks, and proper transaction design.

### 16.2. UPDATE Usually Locks Modified Target Rows

PostgreSQL acquires appropriate row locks on target rows being updated. Transactions can **block on each other**, and updating multiple rows in different orders introduces **deadlock** risk.

Do not keep transactions open longer than necessary. When coordinating across multiple tables and business steps, design operation ordering, lock durations, concurrency retry logic, and rollback handling carefully.

### 16.3. SELECT FOR UPDATE Does Not Lock "All Future Source Changes"

When you truly need to prevent concurrent edits, you can acquire explicit locks on selected rows. However, `SELECT ... FOR UPDATE` locks matching rows under DBMS rules; it **does not automatically lock future source records that may be inserted**, nor does it solve every snapshot issue.

In practice exercises, `BEGIN ... UPDATE ... RETURNING ... ROLLBACK` suffices to observe statement behavior; production concurrency strategies must be designed for real system requirements.

## 17. Performance When Updating from Another Table or Subquery

A single `UPDATE` can read many source rows and modify many target rows. Performance depends on join strategy, filters, indexes, aggregation, and number of written rows.

### 17.1. Indexes on Join Keys

In the sample data:

- `products.product_id` is indexed via `PRIMARY KEY`.
- `restock_plan.product_id` is also indexed via `PRIMARY KEY`.
- `supplier_quotes.product_id` is a foreign key, but PostgreSQL **does not automatically create an index just because a column is a foreign key**.
- `sales.product_id` is a foreign key and also is not automatically guaranteed to have an index.

In real workloads, consider indexes such as:

~~~sql
-- Illustrative DDL; unnecessary for small sample tables.
CREATE INDEX lab_up274_quotes_lookup_idx
ON lab_up274_supplier_quotes (
    product_id, approval_status, valid_from DESC, quote_id DESC
);

CREATE INDEX lab_up274_sales_lookup_idx
ON lab_up274_sales (product_id, sold_on, sale_status);
~~~

Indexes should be evaluated against frequent queries, data distribution, and write overhead. **Do not create every index merely because a SQL example uses those columns.**

### 17.2. Pre-Aggregating the Source vs. Correlated Subquery

For millions of products and transactions, `UPDATE FROM` a `GROUP BY product_id` source can express set-based processing cleanly. A correlated subquery may also be transformed by the optimizer or use an index well; you cannot claim one style is **always faster** than the other without inspecting plans and data.

Prioritize **semantic correctness**, controlling source multiplicity and update scope, before tuning.

### 17.3. EXPLAIN on UPDATE

~~~sql
EXPLAIN
UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty;
~~~

In PostgreSQL, `EXPLAIN` **without `ANALYZE`** displays the estimated plan **without executing the UPDATE**. By contrast, **`EXPLAIN ANALYZE UPDATE ...` actually executes the update** within the transaction context; never run it on live data thinking it is a read-only plan inspection.

### 17.4. Avoiding Updating Unchanged Rows

The predicate:

~~~sql
AND p.stock_qty IS DISTINCT FROM r.target_stock
~~~

can reduce the number of target rows written when the goal is synchronization. An `UPDATE` assigning the exact same value can still incur costs and side effects such as new row versions, triggers, or metadata changes depending on the engine. When filtering out unchanged rows, verify whether those side effects are **required** or not.

## 18. Differences Across SQL Dialects

The concept of **updating values from another table** is universal, but join syntax varies across DBMSs. The examples below are **dialect patterns** assuming matching tables and columns exist; not all of them run directly on the PostgreSQL `lab_up274_*` tables.

### 18.1. PostgreSQL: UPDATE ... FROM

~~~sql
UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty;
~~~

In PostgreSQL, the target table follows `UPDATE`; source tables follow `FROM`; and join conditions go in `WHERE`. `RETURNING` can retrieve modified row values.

### 18.2. SQL Server: UPDATE alias ... FROM ... JOIN ...

T-SQL example:

~~~sql
-- T-SQL: assumes dbo.Products and dbo.RestockPlan exist.
UPDATE p
SET p.stock_qty = r.target_stock
FROM dbo.Products AS p
JOIN dbo.RestockPlan AS r
    ON r.product_id = p.product_id
WHERE r.approved = 1
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty;
~~~

SQL Server uses `OUTPUT INSERTED...`/`DELETED...` in appropriate DML contexts instead of PostgreSQL's `RETURNING`.

**Caution:** `UPDATE FROM` with multiple source rows matching one target row does not magically pick "the right row" unless you enforce it. Use aggregated or uniquely ranked sources.

### 18.3. MySQL: UPDATE ... JOIN ... SET

MySQL example:

~~~sql
-- MySQL: assumes products and restock_plan exist.
UPDATE products AS p
JOIN restock_plan AS r
    ON r.product_id = p.product_id
SET p.stock_qty = r.target_stock
WHERE r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty;
~~~

Unlike PostgreSQL, MySQL's `UPDATE JOIN` places the join **before `SET`**. Mechanisms for returning new values and driver APIs differ from `RETURNING`.

### 18.4. SQLite: Version-Dependent UPDATE FROM

SQLite supports `UPDATE ... FROM` starting in **SQLite 3.33.0**. Example:

~~~sql
-- SQLite 3.33+; assumes products and restock_plan exist.
UPDATE products AS p
SET stock_qty = r.target_stock
FROM restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = 1
  AND r.target_stock > p.stock_qty;
~~~

On older SQLite versions or environments lacking `UPDATE FROM`, use a correlated subquery in `SET` and `EXISTS` in `WHERE`. SQLite added `RETURNING` in **3.35.0**; applications embedding SQLite libraries must verify the exact bundled version.

### 18.5. Oracle: Correlated Subquery or MERGE

Common Oracle example using `MERGE`:

~~~sql
-- Illustrative Oracle SQL, not PostgreSQL.
MERGE INTO products p
USING restock_plan r
ON (r.product_id = p.product_id)
WHEN MATCHED THEN
    UPDATE SET p.stock_qty = r.target_stock
    WHERE r.approved = 1
      AND p.status = 'ACTIVE'
      AND r.target_stock > p.stock_qty;
~~~

`MERGE` has specific rules regarding matching keys and rejecting multiple updates to the same target row from one source. Newer Oracle releases introduce additional update syntax options, so **do not assume every Oracle version supports PostgreSQL's `UPDATE FROM`**.

### 18.6. Summary Table

| Need | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Update from another table | `UPDATE ... SET ... FROM ... WHERE ...` | `UPDATE ... JOIN ... SET ... WHERE ...` | `UPDATE alias SET ... FROM ... JOIN ...` | `UPDATE ... FROM` on supported versions | Subquery, `MERGE`, or version-specific syntax |
| Scalar subquery in `SET` | Yes | Yes | Yes | Yes | Yes |
| Filtering with `EXISTS`/`NOT EXISTS` | Yes | Yes | Yes | Yes | Yes |
| Ranking source with `ROW_NUMBER` | Yes | MySQL 8.0+ | Yes | SQLite versions with window support | Yes |
| `DISTINCT ON` | Yes | Not same syntax | Not same syntax | Not same syntax | Not same syntax |
| Return modified data | `RETURNING` | Different API/mechanisms by version | `OUTPUT` | `RETURNING` from 3.35.0 | `RETURNING ... INTO` by context |
| Compare values including `NULL` | `IS DISTINCT FROM` | NULL-safe operator `<=>` | `IS DISTINCT FROM` on supported versions | `IS DISTINCT FROM` on supported versions | Version/expression dependent |

When migrating systems, verify the **actual version, data types, `NULL` logic, duplicate source handling, and transactions**, not just a few keywords.

## 19. Common Mistakes When Updating from External Sources

| Symptom | Cause | Solution |
| --- | --- | --- |
| Multiple products updated with the same plan value | `UPDATE FROM` missing key join condition | Add `source.product_id = target.product_id` |
| New price sometimes takes an old quote, sometimes another | One product matches multiple quotes | Use `ROW_NUMBER`/`DISTINCT ON`/aggregation to pick **one source row** |
| Scalar subquery fails with multiple-row error | `SET col = (SELECT ...)` returns > 1 row | Pick a single-row rule or aggregate |
| `unit_price` gets assigned `NULL` | No matching source row while `SET` uses scalar subquery directly | Use `WHERE EXISTS` or an explicit fallback rule |
| `UPDATE FROM` skips product 107 when computing Oct sales | No matching sales group | Build complete product set with `LEFT JOIN` and `COALESCE`, or use scalar aggregate |
| Total sales quantity higher than expected | `CANCELLED` or out-of-period rows included | Filter status and date range before aggregating |
| INACTIVE products get updated | Missing target table filter | Add `p.status = 'ACTIVE'` when business requires it |
| Stock decreases despite intending only replenishment | Missing `target_stock > stock_qty` check | Add condition requiring target > current stock |
| Counting source rows and assuming that's the updated product count | A source can have multiple rows per key | Check source multiplicity and target row count separately |
| Writing `SET p.stock_qty = ...` in PostgreSQL | Wrong target column syntax for dialect | Write `SET stock_qty = ...` |
| Listing source in `FROM` without correlation predicate | Source not linked properly to target row | Verify join path per key |
| Writing `WHERE old_col <> new_col` and missing NULL transitions | Comparisons with `NULL` yield UNKNOWN | Use `IS DISTINCT FROM` or equivalent NULL-safe check |
| Running percentage increase twice | Relative update lacks duplicate protection | Add run/campaign ID or idempotency check |
| `RETURNING` does not return old price as expected | Standard expressions return post-update state | Use preview step, audit log, or version-specific feature |
| Running `EXPLAIN ANALYZE UPDATE` as a read-only check | `ANALYZE` executes the statement | Use plain `EXPLAIN` without ANALYZE when not updating |
| Continuing in a PostgreSQL transaction after an error | Transaction enters aborted state | `ROLLBACK` or roll back to appropriate savepoint |
| Changing `ROLLBACK` to `COMMIT` before verifying | Changes are persisted permanently | Preview, test, verify, and only commit when authorized |

## 20. Practice Exercises with Answers

Exercises are based on the four `lab_up274_*` tables in section 2. Treat each exercise as **an independent scenario on the initial data**. Solutions containing writes use `BEGIN ... ROLLBACK` so you can observe results without affecting subsequent exercises.

### Exercise 1 — Update Stock from the Plan Table

**Requirement:** update only ACTIVE products with an approved plan where `target_stock` exceeds current stock.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET stock_qty = r.target_stock
FROM lab_up274_restock_plan AS r
WHERE r.product_id = p.product_id
  AND r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
RETURNING p.product_id, p.stock_qty;

ROLLBACK;
~~~

Results are **101: 18**, **103: 10**, **104: 6**. Product 102 does not reduce stock; 105 is unapproved; 106 is INACTIVE.

### Exercise 2 — Preview Rows to Be Updated

**Requirement:** without running `UPDATE`, list old stock and target stock for rows qualifying in Exercise 1.

**Answer:**

~~~sql
SELECT
    p.product_id,
    p.stock_qty AS old_stock,
    r.target_stock AS proposed_stock
FROM lab_up274_products AS p
JOIN lab_up274_restock_plan AS r
    ON r.product_id = p.product_id
WHERE r.approved = TRUE
  AND p.status = 'ACTIVE'
  AND r.target_stock > p.stock_qty
ORDER BY p.product_id;
~~~

There are **three rows**: 101 (4 → 18), 103 (3 → 10), 104 (0 → 6).

### Exercise 3 — Pick Latest Quote in a Scalar Subquery

**Requirement:** update selling price of ACTIVE products to **120% of the most recent APPROVED quote**; on date ties, pick the larger `quote_id`; products without an approved quote remain untouched.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET unit_price = (
    SELECT ROUND(q.offered_price * 1.20, 2)
    FROM lab_up274_supplier_quotes AS q
    WHERE q.product_id = p.product_id
      AND q.approval_status = 'APPROVED'
    ORDER BY q.valid_from DESC, q.quote_id DESC
    LIMIT 1
)
WHERE p.status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM lab_up274_supplier_quotes AS q
      WHERE q.product_id = p.product_id
        AND q.approval_status = 'APPROVED'
  )
RETURNING p.product_id, p.unit_price;

ROLLBACK;
~~~

Updated products: **101, 102, 103, 105**; new prices **12960, 36000, 228000, 324000**, respectively.

### Exercise 4 — Why Is Direct UPDATE FROM Quotes Risky?

Given:

~~~sql
-- Do not execute.
UPDATE lab_up274_products AS p
SET unit_price = q.offered_price
FROM lab_up274_supplier_quotes AS q
WHERE q.product_id = p.product_id
  AND q.approval_status = 'APPROVED';
~~~

**Question:** why can this be wrong even though the key join condition is right?

**Answer:** a product can have **multiple approved quotes**. 101, 103, and 105 each match two source rows. PostgreSQL does not guarantee which quote is chosen when `UPDATE FROM` joins multiple rows for the same target. You must pick one row by an explicit rule such as latest date and largest `quote_id`, using `ROW_NUMBER() ... WHERE rn = 1` or an equivalent technique.

### Exercise 5 — October Sales Total with a Correlated Subquery

**Requirement:** set `sold_qty_oct` for **all products**, including products with no sales lines, to the total `POSTED` quantity in October 2026.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET sold_qty_oct = (
    SELECT COALESCE(SUM(s.quantity), 0)
    FROM lab_up274_sales AS s
    WHERE s.product_id = p.product_id
      AND s.sale_status = 'POSTED'
      AND s.sold_on >= DATE '2026-10-01'
      AND s.sold_on < DATE '2026-11-01'
)
RETURNING p.product_id, p.sold_qty_oct;

ROLLBACK;
~~~

For IDs 101–107, sales are **5, 6, 2, 1, 7, 8, 0**. `COALESCE` gives product 107 (no sales lines) a value of 0.

### Exercise 6 — Why Doesn't UPDATE FROM GROUP BY Modify Every Row?

Suppose we have `sales_summary`:

~~~sql
WITH sales_summary AS (
    SELECT product_id, SUM(quantity) AS sold_qty
    FROM lab_up274_sales
    WHERE sale_status = 'POSTED'
      AND sold_on >= DATE '2026-10-01'
      AND sold_on < DATE '2026-11-01'
    GROUP BY product_id
)
SELECT *
FROM sales_summary
ORDER BY product_id;
~~~

**Question:** why can `UPDATE ... FROM sales_summary` on `product_id` miss product 107?

**Answer:** `sales_summary` contains no row for 107 because that product has no sales lines. `UPDATE FROM` by key only modifies target rows with a matching source row. Use a correlated aggregate with `COALESCE(SUM(...), 0)` or construct a complete source using `LEFT JOIN` from all products if the goal is to reset zero-transaction rows too.

### Exercise 7 — Flag Products Missing an APPROVED Quote

**Requirement:** for ACTIVE products without an approved quote, set `price_review_required = TRUE`.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET price_review_required = TRUE
WHERE p.status = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM lab_up274_supplier_quotes AS q
      WHERE q.product_id = p.product_id
        AND q.approval_status = 'APPROVED'
  )
RETURNING p.product_id, p.price_review_required;

ROLLBACK;
~~~

The result is **104** and **107**. `NOT EXISTS` directly expresses "has no APPROVED quote."

### Exercise 8 — Fix UPDATE to Avoid Updating Unchanged Prices

**Requirement:** use a CTE providing `proposed_price` per `product_id`; update only products whose price differs from the proposal.

**Answer (complete source CTE):**

~~~sql
BEGIN;

WITH ranked AS (
    SELECT
        q.product_id,
        ROUND(q.offered_price * 1.20, 2) AS proposed_price,
        ROW_NUMBER() OVER (
            PARTITION BY q.product_id
            ORDER BY q.valid_from DESC, q.quote_id DESC
        ) AS rn
    FROM lab_up274_supplier_quotes AS q
    WHERE q.approval_status = 'APPROVED'
)
UPDATE lab_up274_products AS p
SET unit_price = r.proposed_price
FROM ranked AS r
WHERE r.product_id = p.product_id
  AND r.rn = 1
  AND p.status = 'ACTIVE'
  AND p.unit_price IS DISTINCT FROM r.proposed_price
RETURNING p.product_id, p.unit_price;

ROLLBACK;
~~~

`r.rn = 1` selects one source row per key. `IS DISTINCT FROM` accepts only rows with a different price, avoiding redundant writes.

### Exercise 9 — Checking a Source with Multiple Rows per Key

**Requirement:** find products that have **more than one APPROVED quote**.

**Answer:**

~~~sql
SELECT
    product_id,
    COUNT(*) AS approved_quotes
FROM lab_up274_supplier_quotes
WHERE approval_status = 'APPROVED'
GROUP BY product_id
HAVING COUNT(*) > 1
ORDER BY product_id;
~~~

Result: **101, 103, 105**, each with 2 approved quotes. This serves as a warning check before designing `UPDATE FROM`.

### Exercise 10 — Using a Subquery Threshold in WHERE

**Requirement:** increase prices by 5% for ACTIVE products priced below their category's average price.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET unit_price = ROUND(p.unit_price * 1.05, 2)
WHERE p.status = 'ACTIVE'
  AND p.unit_price < (
      SELECT AVG(p2.unit_price)
      FROM lab_up274_products AS p2
      WHERE p2.category = p.category
        AND p2.status = 'ACTIVE'
  )
RETURNING p.product_id, p.unit_price;

ROLLBACK;
~~~

Result is products **101, 104, 105**. Since this is a relative increase, it risks compounding increases if re-run and committed unintentionally.

### Exercise 11 — Distinguishing Missing Source from NULL Source

**Question:** when using:

~~~sql
SET some_col = (
    SELECT s.some_value
    FROM source_table AS s
    WHERE s.key = t.key
)
~~~

what happens if no row matches? How does it differ from `UPDATE FROM`?

**Answer:** a scalar subquery with no rows returns **`NULL`**. If `some_col` is `NOT NULL`, the statement may fail; if nullable, `NULL` may be stored. With `UPDATE FROM source_table s WHERE s.key = t.key`, target rows **without a matching source** are **not updated** in that join. Choose based on business requirements, not SQL brevity.

### Exercise 12 — Rewriting Stock Update with EXISTS and a Subquery

**Requirement:** do not use `UPDATE FROM`. Still update ACTIVE rows with an approved plan, only increasing stock to the target level.

**Answer:**

~~~sql
BEGIN;

UPDATE lab_up274_products AS p
SET stock_qty = (
    SELECT r.target_stock
    FROM lab_up274_restock_plan AS r
    WHERE r.product_id = p.product_id
      AND r.approved = TRUE
      AND r.target_stock > p.stock_qty
)
WHERE p.status = 'ACTIVE'
  AND EXISTS (
      SELECT 1
      FROM lab_up274_restock_plan AS r
      WHERE r.product_id = p.product_id
        AND r.approved = TRUE
        AND r.target_stock > p.stock_qty
  )
RETURNING p.product_id, p.stock_qty;

ROLLBACK;
~~~

Result is **101, 103, 104** with new stock **18, 10, 6**. Because `restock_plan.product_id` is a primary key, the scalar subquery matches at most one source row. `EXISTS` filters out ineligible products before the assignment runs.

## 21. Key Takeaways

| Goal | PostgreSQL SQL Pattern | Crucial Point |
| --- | --- | --- |
| Pull value directly from another table | `UPDATE t SET c = s.v FROM source s WHERE s.key = t.key` | **Match on the right key**; source must be unique per target row |
| Compute one value via subquery | `SET c = (SELECT v FROM source WHERE key = t.key)` | Returns **at most one row**; empty set produces `NULL` |
| Update only when source exists | `WHERE EXISTS (SELECT 1 ... WHERE s.key = t.key)` | Avoids updating rows lacking a valid source |
| Update when **no** related record exists | `WHERE NOT EXISTS (SELECT 1 ... )` | Suitable for flagging missing data |
| Pick the latest quote | `ROW_NUMBER() OVER (PARTITION BY key ORDER BY date DESC, id DESC)` | Define tie-breaker rules and keep only `rn = 1` |
| Prepare aggregated source | `WITH summary AS (SELECT key, SUM(...) GROUP BY key) UPDATE ... FROM summary` | One row per key; handle keys with no source group |
| Reset statistic to 0 when empty | `COALESCE(SUM(...), 0)` in scalar aggregate | Use only when **0** is a valid business rule |
| Avoid no-op updates | `WHERE old IS DISTINCT FROM proposed` | Handles nullable values and skips redundant writes |
| View updated results | `RETURNING ...` | Returns modified row values; verify dialect syntax |
| Experiment without saving changes | `BEGIN; UPDATE ...; ROLLBACK;` | Use a practice database; never assume sequences roll back |
| Tune update queries | Inspect source multiplicity, indexes, and `EXPLAIN` | `EXPLAIN ANALYZE UPDATE` **actually executes the UPDATE** |

Before running an `UPDATE` driven by external data, ask yourself:

1. **"Which target rows will be modified?"** — Clearly define `WHERE` predicates and business states.
2. **"Which single source does each target row pull from?"** — Verify join keys and handle multi-row sources via ranking or aggregation.
3. **"What happens if there is no source or a value is NULL?"** — `UPDATE FROM` and scalar subqueries behave differently.
4. **"How will I verify and undo?"** — Preview with `SELECT`, test inside a transaction, inspect `RETURNING`, and commit only when authorized.

Mastering these four questions lets you update data from subqueries or other tables **on the right rows, with the right values, and verifiably**, preventing subtle bugs that valid SQL syntax alone will not catch.
